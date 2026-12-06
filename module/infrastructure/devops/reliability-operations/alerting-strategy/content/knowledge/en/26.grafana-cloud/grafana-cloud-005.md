# Managing Grafana Alerting Configurations as Code

As the number of services, dashboards, and on-call teams grows, editing alerts directly in the Grafana UI easily leads to inconsistent configurations across environments. A rule may exist in production while missing in staging; a contact point may still point to an old channel; a notification policy may be altered without anyone knowing who changed it. When recovering or rebuilding a stack, UI-only changes are also difficult to audit and reproduce.

Managing alerts as code (alerting as code) puts alerting resources into configuration files or infrastructure code, stores them in version control, and deploys them through a controlled workflow. This enables change review, cross-environment comparison, pre-release validation, reproducible setup, and full history traceability. However, simply storing YAML in Git is not enough: you must manage UIDs, datasources, folders, contact points, notification policies, secrets, access permissions, and drift detection processes.

This lesson belongs to the **Grafana and Cloud** chapter of the **DEVOPS_ALERTING_STRATEGY** module. The module teaches how to design actionable operational alerts from service health signals, SLOs, and user impact; set thresholds; reduce noise with grouping and inhibition; route to on-call teams; build runbooks; and test alert delivery paths. Managing Grafana configurations as code ensures those rules can be reviewed, deployed consistently, and maintained long term.

## 1. What Is Alerting as Code?

Alerting as code is the practice of defining and managing alerting resources using version-controlled files or infrastructure code. Rather than editing individual rules manually in the UI, operations teams declare the desired state, review changes, and deploy via the appropriate tooling.

Resources commonly managed include:

| Resource | Role |
|---|---|
| Alert rules | Metric/log queries, conditions, pending durations, and alert labels |
| Rule groups | Grouping rules evaluated on the same interval and scope |
| Folders | Organizing rules and access permissions by service or team |
| Contact points | Defining notification destinations such as email, Slack, PagerDuty, or webhook |
| Notification policies | Routing alerts by labels, grouping, and receivers |
| Notification templates | Standardizing notification message formatting |
| Mute timings / time intervals | Defining quiet windows or notification time restrictions |
| Data sources | Identifying data sources and UIDs queried by rules |
| Permissions / teams | Controlling who can view or modify resources |

Grafana Unified Alerting provides a common model for alert rules, contact points, and notification policies. These resources can be managed via provisioning files, the HTTP API, or the Grafana Terraform provider. Choose one primary management mechanism per resource type so multiple systems do not overwrite each other.

## 2. Choosing the Right Management Mechanism

### 2.1. File Provisioning

Grafana supports provisioning alerting resources using YAML in the instance's provisioning directory, typically the `alerting` subdirectory under the provisioning config, for example:

~~~text
/etc/grafana/provisioning/alerting/
~~~

File provisioning fits when a team wants to package configuration alongside Grafana deployment or manage per-environment configuration with Git and host configuration management.

Advantages:

- Easy to review diffs and retain change history.
- Rebuilds resources automatically when spinning up new instances.
- Well suited for relatively stable configurations deployed alongside Grafana.
- Supports splitting declarations across multiple purpose-based files.

Limitations:

- Requires understanding the provisioning schema of the running Grafana version.
- Some complex fields, especially the query model, can be hard to read in YAML.
- Requires clear rules on handling UI edits and updating files.
- Certain resources or features differ across Grafana versions, editions, and Grafana Cloud.

### 2.2. HTTP API

The Grafana Alerting HTTP API allows creating, reading, updating, and deleting alerting resources. The API is suitable when pipelines need conditional deployment, multi-workspace synchronization, or integration with existing automation systems.

Advantages:

- Enables step-by-step deployment pipelines.
- Easy to read back live state after applying changes.
- Supports programmatic verification and reconciliation.
- Useful for synchronizing resources across multiple Grafana organizations or stacks.

Limitations:

- Requires managing tokens, permissions, and API versions.
- Must handle partial failures, retries, rate limits, and idempotency.
- Must verify endpoint schemas match the target Grafana version.
- If a pipeline only writes without reading back state, drift can still occur.

### 2.3. Terraform Provider

The Grafana Terraform provider lets you describe resources in HCL and manage their lifecycle through state. You can use the corresponding resources for folders, rule groups, contact points, notification policies, templates, and mute timings depending on the provider version.

Advantages:

- Provides plans to review changes before applying.
- Manages dependencies and resource ordering.
- Integrates smoothly with existing IaC workflows.
- Can manage multiple stacks or organizations using provider aliases.

Limitations:

- State must be stored securely and locked during concurrent runs.
- Resource schemas depend on the provider version.
- Sensitive fields or fields not returned by the API may need special handling.
- Importing existing resources and handling drift require clear procedures.

### 2.4. Choosing a Single Source of Truth

| Scenario | Approach to Consider |
|---|---|
| Self-hosted Grafana with configuration deployed alongside the server | File provisioning |
| Infrastructure already uses Terraform to manage services | Terraform provider |
| Need API-based sync or custom deployment workflows | HTTP API |
| Multiple workspaces and multiple owning teams | Terraform or an API pipeline with state verification |

Do not allow the same alert rule to be managed by Terraform while also being edited manually in the UI or overwritten by another provisioning job. Pick one source of truth, assign ownership, and define how approved changes flow back into the repository.

## 3. Organizing the Configuration Repository

A review-friendly structure can be split by service and environment:

~~~text
observability/
  grafana/
    alerting/
      checkout/
        rules.yml
        contact-points.yml
        notification-policies.yml
        templates.yml
      platform/
        rules.yml
        notification-policies.yml
      shared/
        mute-timings.yml
    environments/
      staging/
        values.yml
      production/
        values.yml
    README.md
~~~

This is an example repository layout, not a mandatory Grafana directory structure. Pipelines can merge or render files per environment and feed them into the chosen provisioning/API/Terraform mechanism.

Organization principles:

- Separate resources by service or owning domain.
- Isolate values that differ between staging and production.
- Share templates and label conventions wherever possible.
- Avoid copying entire configs across environments and manually editing them.
- Use stable file and resource naming conventions.
- Document the owner, purpose, and runbook for each alert group.
- Never store tokens, passwords, webhook secrets, or plaintext credentials in Git.

Example metadata to standardize:

| Field | Example Convention | Purpose |
|---|---|---|
| `service` | `checkout` | Service identifier |
| `team` | `payments-platform` | Owning team |
| `environment` | `production` | Environment |
| `severity` | `warning` / `critical` | Response urgency |
| `runbook_url` | Real runbook URL | Guidance for on-call responders |
| `dashboard_uid` | Dashboard UID | Investigation context |

Use labels with stable values and bounded cardinality. Do not attach transaction IDs, user emails, or continuously changing data to alert labels.

## 4. Defining Alert Rules via Provisioning

An alert rule typically requires queries, conditions, pending duration, folder, rule group, datasource, labels, and annotations. Exact fields may change across Grafana versions; verify against the official schema for your deployed version.

Abbreviated illustrative example of an alert rules provisioning file:

~~~yaml
apiVersion: 1

groups:
  - orgId: 1
    name: checkout-slo
    folder: Checkout
    interval: 1m
    rules:
      - uid: checkout-high-error-rate
        title: Checkout error rate is high
        condition: C
        for: 5m
        noDataState: NoData
        execErrState: Error
        labels:
          service: checkout
          team: payments-platform
          environment: production
          severity: critical
        annotations:
          summary: Checkout error rate is above the SLO threshold
          description: Investigate failed requests and payment dependencies.
          runbook_url: https://runbooks.example.invalid/checkout/errors
        data:
          - refId: A
            datasourceUid: prometheus-main
            relativeTimeRange:
              from: 600
              to: 0
            model:
              datasource:
                type: prometheus
                uid: prometheus-main
              expr: |
                sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
                /
                sum(rate(http_requests_total{service="checkout"}[5m]))
              instant: true
              refId: A
          - refId: C
            datasourceUid: __expr__
            model:
              type: threshold
              expression: A
              conditions:
                - evaluator:
                    type: gt
                    params: [0.02]
                  operator:
                    type: and
                  query:
                    params: [A]
                  reducer:
                    type: last
                    params: []
                  type: query
              refId: C
~~~

This example illustrates the core components; the query model and condition expression must be tailored to your Grafana version, datasource, and rule creation method. Never copy raw model JSON from another environment without verifying datasource UID, query type, and expression references.

Key decisions when authoring rules:

- **UID:** assign a stable UID so the same rule is updated across deployments.
- **Folder and rule group:** organize by ownership and evaluation interval.
- **`for`:** require the condition to persist long enough before transitioning to firing.
- **`noDataState`:** decide how missing data is handled; do not default NoData to OK.
- **`execErrState`:** define state when query execution fails.
- **Labels:** support routing, grouping, and filtering.
- **Annotations:** provide summary, description, dashboard, and runbook.
- **Datasource UID:** must be stable and exist in the target environment.

Note that the example metric requires a non-zero denominator. In production, add handling for zero-request windows or missing series; otherwise, the expression may return NoData or unexpected values.

## 5. Managing Contact Points as Code

Contact points define notification destinations. Contact point names are referenced by notification policies, so they must remain stable and follow a naming convention.

Abbreviated illustrative provisioning example:

~~~yaml
apiVersion: 1

contactPoints:
  - orgId: 1
    name: payments-oncall
    receivers:
      - uid: payments-oncall-webhook
        type: webhook
        settings:
          url: https://notify.example.invalid/grafana
          httpMethod: POST
        disableResolveMessage: false
~~~

The URL above is purely illustrative. In real deployments, the endpoint must be an approved webhook and credentials must be managed via an appropriate secret mechanism. Never commit webhook tokens, SMTP passwords, or API keys into files.

Principles:

- Separate contact points by team or recipient purpose.
- Validate receiver types and settings fields against your Grafana version.
- Use stable UIDs for receivers if required by the management mechanism.
- Test both firing and resolved notifications.
- Verify recipients have channel access and valid on-call schedules.
- Run end-to-end tests to prove notifications actually reach the destination.

A contact point existing in config does not prove delivery works. Send a controlled test alert and confirm recipients receive actionable content.

## 6. Routing with Notification Policies

Notification policies decide which contact point receives an alert based on labels and route structure. Organize them by service, team, environment, and severity.

Illustrative policy structure example:

~~~yaml
apiVersion: 1

policies:
  - orgId: 1
    receiver: platform-default
    group_by:
      - grafana_folder
      - alertname
      - service
    group_wait: 30s
    group_interval: 5m
    repeat_interval: 4h
    routes:
      - receiver: payments-oncall
        object_matchers:
          - ["team", "=", "payments-platform"]
          - ["severity", "=", "critical"]
        continue: false
~~~

Route and matcher structures must be verified against the schema of your Grafana version. Every alert needs sufficient labels to route; if `team` or `severity` is missing, the alert may fall back to the default receiver.

When designing policies:

1. Define a default receiver so alerts are never dropped.
2. Create specific routes for owning teams and severities.
3. Choose `group_by` to batch alerts from the same incident while preserving service/region distinctions.
4. Set `group_wait` and `group_interval` appropriate to incident speed.
5. Set `repeat_interval` to remind while still firing, without reminding too aggressively.
6. Review route ordering and `continue` behavior.
7. Test missing labels, invalid labels, and unmatched routes.

Do not group exclusively by `alertname` if multiple services share a rule name. Likewise, do not group too narrowly by instance if that generates a separate notification for every replica.

## 7. Templates and Mute Timings

### 7.1. Notification Templates

Templates standardize content across contact points. Messages should quickly answer:

- Which service and environment are impacted?
- Which condition triggered?
- What is the severity and start time?
- What is the blast radius or related signals?
- What should the recipient do first?
- Where are the dashboard and runbook?

Illustrative template content example:

~~~text
{{ define "ops.alert.title" }}
[{{ .Status | toUpper }}] {{ .CommonLabels.alertname }}
{{ end }}

{{ define "ops.alert.message" }}
Service: {{ .CommonLabels.service }}
Environment: {{ .CommonLabels.environment }}
Severity: {{ .CommonLabels.severity }}

{{ range .Alerts }}
Summary: {{ .Annotations.summary }}
Description: {{ .Annotations.description }}
Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{ end }}
~~~

Template functions and objects may differ based on Grafana notification template context. Verify via template preview or test notifications before production use. Avoid assuming every alert has identical labels or annotations; provide defaults when fields might be absent.

### 7.2. Mute Timings and Time Intervals

Mute timings define scheduled periods during which notifications are muted per configuration. They can be used for approved maintenance windows or clearly scheduled operational periods.

Do not use mute timings as an arbitrary way to silence alerts. For each mute schedule:

- Specify the timezone.
- Document the purpose, service, and owner.
- Restrict the scope to affected policies.
- Set explicit start and end times.
- Keep other critical alerts active if they fall outside maintenance scope.
- Verify after the window ends that notifications resume properly.

If using silences for a specific incident, separately manage expiration, matchers, and justification. Scheduled mute timings and event-driven silences are two distinct mechanisms; pick the right one for the need.

## 8. Secret Management and Access Control

Managing configuration as code does not mean every value lives in the repository. Contact points can contain webhook URLs, SMTP passwords, tokens, or external service credentials.

Protection rules:

- Never commit plaintext secrets to Git, even in private repositories.
- Use a secret manager, CI/CD secret store, or Grafana-supported secure fields.
- Separate non-sensitive configuration from secret values.
- Restrict deployment tokens to least privilege.
- Isolate credentials between staging and production.
- Rotate tokens and revoke old credentials when teams or endpoints change.
- Never print tokens or secure field contents into pipeline logs.
- Control who can view plans, state files, and artifacts that may contain sensitive data.

With Terraform, protect the state backend and read access because state can contain sensitive data. With the API, use a service account or token scoped to the required permissions. With file provisioning, inject secrets via secure mechanisms supported by your deployment environment and carefully test environment variable substitution behavior in your Grafana version.

Access control must also govern who can edit rules and policies in the UI. If users have direct edit access, establish a workflow to sync changes back to Git or restrict UI permissions to prevent uncontrolled drift.

## 9. CI/CD Pipeline for Alerting as Code

A pipeline should validate configurations before applying them to live environments.

### 9.1. Static Checks

- Parse YAML/HCL to catch syntax errors.
- Validate schemas against the target Grafana or provider version.
- Check for duplicate UIDs within the organization.
- Verify referenced folders, datasource UIDs, and receivers exist.
- Check mandatory labels such as `service`, `team`, `environment`, and `severity`.
- Check annotations for `summary`, `description`, and `runbook`.
- Scan for secrets to block committed credentials.
- Check matchers and routes to confirm expected alerts are covered.

Successful YAML parsing only proves syntax, not that Grafana accepts the configuration or that the rule works properly.

### 9.2. Review and Testing

Each change should go through a pull request containing:

- Reason for the change and affected services.
- Diff of rules, contact points, and policies.
- Service owner and receiving team.
- Expected impact on notification volume.
- Rule or query test results.
- Rollout and rollback plan.

Test queries against the right datasource; check NoData/Error states; verify rule transitions from Normal to Pending and Firing; test routes with representative label sets; preview templates and send test notifications.

### 9.3. Environment-by-Environment Rollout

A practical deployment sequence:

1. Validate configuration and secret references.
2. Deploy to staging or a sandbox workspace.
3. Read back resources via API/UI and compare against desired state.
4. Send a test alert to a test contact point.
5. Verify grouping, routing, templates, and resolved notifications.
6. Obtain production change approval.
7. Deploy to production in appropriate batches.
8. Read back state, check for provisioning errors, and observe initial notifications.

Staging needs datasources and labels closely resembling production for tests to be meaningful. If staging data is not representative, a rule that passes in staging can still fail in production.

## 10. Managing Drift and UI Changes

Drift happens when actual state in Grafana diverges from the repository configuration. Common causes:

- Users edit rules or policies directly in the UI.
- A deployment pipeline fails partway through.
- A resource is created manually outside the managed source.
- Providers or schemas change after an upgrade.
- Secrets or datasource UIDs differ across environments.
- Resources are deleted or renamed unexpectedly.

Controls:

- Periodically export or read resources from the API to compare.
- With Terraform, review plans and state before applying.
- With file provisioning, check provisioning logs and read back resources after reload/restart per your version's mechanism.
- Inventory unmanaged resources and decide whether to import, manage, or remove them.
- Assign an owner for each resource group.
- Agree on an emergency-change process: quick UI fixes are allowed during incident response, but approved changes must be reconciled back into the repository immediately afterward.

Never automatically delete every resource missing from Git without understanding its origin and usage. Reconciliation requires review, scoping, and safeguards against accidentally deleting contact points or policies serving on-call teams.

## 11. Testing the Alert Delivery Path

Good configuration management is still insufficient if alerts do not reach the right responder. Test the full chain:

    Metric / Log
        |
        v
    Alert rule evaluation
        |
        v
    Pending -> Firing
        |
        v
    Notification policy
        |
        v
    Contact point
        |
        v
    On-call / Team channel
        |
        v
    Acknowledge and action

For every change, verify:

- The rule loads and queries execute cleanly.
- Firing conditions trigger in a test environment.
- Labels route to the right policy branch.
- The contact point receives the payload.
- Templates display complete information and valid links.
- Resolved notifications are sent when the alert returns to Normal.
- Grouping and repeat intervals behave as intended.
- Alerts are not unexpectedly muted or silenced.

You can use a test alert or test rule with dedicated labels, a test receiver, and automatic cleanup. Never trigger fake alerts on production contact points that wake on-call responders without an explicit drill plan.

## 12. Example Workflow for Modifying an Alert Rule

Suppose the Payments team wants to change the checkout error-rate alert threshold from 2% to 3% after validating a new baseline and updating the SLO policy.

Recommended workflow:

1. Edit the rule in the repository, documenting the reason and scope.
2. Verify query, denominator, labels, and pending duration.
3. Run validation and review the diff.
4. Deploy to staging, simulate traffic exceeding 3%, and confirm Pending/Firing transitions occur on time.
5. Verify notification delivery to the test receiver, including message content and runbook link.
6. Put the PR through review by the service owner and on-call team.
7. Deploy to production.
8. Read back the rule via Grafana API to confirm UID and configuration match.
9. Monitor error rates, alert volume, and incident detection impact.
10. If the rule causes false negatives or unexpected notifications, roll back to the previous commit and investigate.

Never raise thresholds solely to reduce page counts. Re-verify SLOs, traffic, sample request counts, and user impact. For error ratios, a small denominator can cause wide fluctuations; consider a minimum-request condition or burn-rate rules over appropriate windows.

## 13. Pre-Merge and Pre-Deploy Checklist

- [ ] Source of truth clearly defined: provisioning, API, or Terraform.
- [ ] Rule and receiver UIDs are stable and non-colliding.
- [ ] Folder, rule group, and datasource UID exist in the target environment.
- [ ] Queries and expressions tested with representative data.
- [ ] `noDataState` and `execErrState` chosen intentionally.
- [ ] Labels are sufficient for routing, grouping, and severity classification.
- [ ] Annotations include summary, description, dashboard, and runbook.
- [ ] Contact points contain no plaintext secrets in the repository.
- [ ] Notification policy has a default receiver and specific routes.
- [ ] Grouping, repeat interval, mute timings, and silences are verified.
- [ ] Service account/token and secret store permissions follow least privilege.
- [ ] CI checks syntax, schemas, secrets, and references.
- [ ] Staging verified firing, routing, templates, and resolved notifications.
- [ ] Production has a rollout plan, post-deploy state verification, and rollback plan.
- [ ] Process exists to detect and reconcile out-of-repo drift.

## 14. Common Mistakes

**Storing YAML files in Git and assuming that equals alerting as code.** You need a deployment pipeline, live-state verification, and a drift-handling process.

**Failing to keep UIDs stable.** Changing a UID can cause the system to treat the resource as a new object, causing duplicates or broken links. Use predictable UID conventions and verify during imports.

**Blindly copying query models across environments.** Datasource UIDs, query types, or expressions may differ. Parameterize per environment and verify actual queries.

**Leaving secrets in files.** Credentials can leak through Git history, artifacts, or logs. Use secret managers and least-privilege permissions.

**Testing only rules while forgetting notification policies.** A firing rule with broken routing or a non-functional receiver still causes alerting to fail. Test end-to-end.

**Editing in the UI without bringing changes back to the repository.** The next provisioning run or apply can overwrite them. Record emergency changes and reconcile promptly.

**Grouping too broadly or muting too long.** Alerts for other services or regions can be hidden. Bound matchers and durations, and verify after maintenance.

**Skipping post-deployment read-back.** A green pipeline does not prove every resource reached its desired state. Read back via the API or management tool and compare.

## 15. Principles to Remember

Managing Grafana alerting configurations as code starts with choosing one source of truth per resource type, defining stable UIDs and labels, securing secrets and permissions, and deploying through a validated CI/CD pipeline. Alert rules, contact points, notification policies, templates, and mute timings must be reviewed just like infrastructure code.

After deployment, read back live state, test the delivery path from rule to on-call responder, verify resolved notifications, and detect drift. A configuration is reliable only when it is reproducible, routes accurately, and gives on-call responders enough context to act.
