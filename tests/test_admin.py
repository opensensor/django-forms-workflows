"""
Tests for django_forms_workflows.admin configuration.
"""

import pytest
from django.contrib import admin
from django.core.management import call_command

from django_forms_workflows.models import (
    FormDefinition,
    NotificationRule,
    WorkflowDefinition,
)


def test_admin_checks_pass():
    """Django's admin system checks (``admin.E*``) cover list_display,
    list_filter, search_fields, and autocomplete_fields wiring."""
    call_command("check")


class TestNotificationRuleAdmin:
    """A parent workflow and its sub-workflow share a form name, and for
    workflow-level rules the Stage column reads "— (all stages)" on both. The
    workflow column has to carry ``name_label`` or the flat rule list can't
    tell them apart."""

    @pytest.fixture
    def form(self, db):
        return FormDefinition.objects.create(
            name="Course Development Request", slug="cdr"
        )

    def _column(self, rule):
        model_admin = admin.site._registry[NotificationRule]
        return model_admin.workflow_form(rule)

    def test_column_includes_name_label(self, form):
        sub = WorkflowDefinition.objects.create(
            form_definition=form, name_label="Payment"
        )
        rule = NotificationRule.objects.create(
            workflow=sub, event="workflow_approved", notify_submitter=True
        )

        assert self._column(rule) == "Course Development Request — Payment"

    def test_column_falls_back_to_form_name(self, form):
        wf = WorkflowDefinition.objects.create(form_definition=form)
        rule = NotificationRule.objects.create(
            workflow=wf, event="workflow_approved", notify_submitter=True
        )

        assert self._column(rule) == "Course Development Request"

    def test_name_label_is_searchable(self):
        model_admin = admin.site._registry[NotificationRule]
        assert "workflow__name_label" in model_admin.search_fields
        # Needed for the ``workflow`` autocomplete widget on the rule form to
        # match on the label rather than only the form name.
        wf_admin = admin.site._registry[WorkflowDefinition]
        assert "name_label" in wf_admin.search_fields
