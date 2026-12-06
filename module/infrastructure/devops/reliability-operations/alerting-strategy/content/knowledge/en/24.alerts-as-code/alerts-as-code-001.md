# Managing Rules, Routing, and Notification Templates in Version Control

When alert rules, routing, and notification templates are edited directly on monitoring servers, the live configuration easily diverges from what the team thinks is running. A threshold change might go unreviewed, a route might be placed in the wrong order, or a new template could break notifications during a real incident. Without knowing who changed what and when, investigation and rollback also become difficult.

Managing alerts as code puts configuration components into a repository with clear history, review, testing, and deployment workflows. With `DEVOPS_ALERTING_STRATEGY`, this approach makes every alert traceable from its operational intent to its rule, receiver, recipient, and notification content. Configuration becomes a controllable part of the service rather than a collection of manual edits on individual servers.

This lesson belongs to the **Alerts as Code** chapter. After this lesson, you will be able to:

- Distinguish between Prometheus alert rules, Alertmanager routing, receivers, and notification templates.
- Organize a repository to manage alerting configuration by service and environment.
- Write rules with labels, annotations, owners, runbooks, and dashboard context.
- Manage route ordering, grouping, inhibition, and receivers through controlled configuration.
- Design readable templates that handle both firing and resolved alerts.
- Use pull requests, reviews, and CODEOWNERS to govern changes.
- Automate configuration checks with `promtool`, `amtool`, and scenario testing.
- Deploy incrementally, detect configuration drift, and roll back safely.
- Protect secrets and sensitive data from leaking into repositories and notifications.

## 1. Why manage alerts as code?

An alerting system typically consists of multiple interconnected components:

- Prometheus rules define what conditions generate an alert.
- Alert labels describe the service, environment, severity, team, and scope.
- Alertmanager routes select receivers based on labels.
- Grouping and inhibition reduce duplicate or redundant notifications.
- Receivers integrate with chat, email, webhooks, or on-call platforms.
- Notification templates format the content received by the on-call engineer.
- A deployment pipeline delivers validated configuration to the runtime environment.

If each part is edited manually, a change in one place may not be reflected in another. For example, a team changes a label from `team=payments` to `team=checkout` without updating the route. The alert still fires in Prometheus, but Alertmanager might send it to the default receiver or fail to reach the right team.

Managing as code creates a reviewable source of truth. Every change can answer:

- Who proposed it and who approved it?
- Which alerts were added, modified, or removed?
- Why did the threshold or severity change?
- Which receiver will receive notifications?
- Did the notification content change?
- Which tests ran?
- Which version is currently deployed?
- How can we revert to the previous version?

The benefit is not just storing YAML files in Git. You need an end-to-end workflow from change to validation, deployment, observation, and rollback. A repository without CI or that does not reflect live configuration can still suffer from drift.

## 2. Distinguishing configuration layers

Do not lump everything into one giant file. Separate by responsibility so readers understand the impact of each change.

| Component | Responsibility | Example content |
|---|---|---|
| Prometheus alert rules | Define firing conditions and confirmation duration | `expr`, `for`, `labels`, `annotations` |
| Recording rules | Precompute reusable aggregated expressions | SLI ratio, request rate, saturation |
| Alertmanager routes | Select receivers based on labels | Team, severity, environment |
| Grouping | Bundle related alerts into a notification | `group_by`, `group_wait`, `group_interval` |
| Inhibition rules | Suppress secondary notifications when a matching source alert is firing | `source_matchers`, `target_matchers`, `equal` |
| Receivers | Connect to notification channels or services | Chat, webhook, email, on-call integration |
| Notification templates | Format title and body | Summary, impact, labels, runbook, status |
| Deployment configuration | Define version, environment, and config loading method | Image, config path, reload process |

Prometheus creates alert instances based on expressions and label sets. Alertmanager receives alerts, applies routing, grouping, and inhibition, and sends notifications to receivers. Templates specify how content is presented. The three layers—rules, routing, and templates—are interconnected but should be reviewed according to their respective scopes.

A change to an alert rule can alter its fingerprint if labels change. A route change can shift recipients without altering firing conditions. A template change can affect every notification using that template. Pull requests must clearly state which layers are impacted.

## 3. Organizing the repository

The repository should help readers locate configuration by service, environment, and responsibility. An example structure might look like:

    observability-config/
      prometheus/
        rules/
          platform/
            availability.yml
            capacity.yml
          checkout/
            sli.yml
            dependencies.yml
        tests/
          checkout-alerts.test.yml
      alertmanager/
        alertmanager.yml
        templates/
          notifications.tmpl
        tests/
          notification-cases/
      environments/
        staging/
          values.yml
        production/
          values.yml
      docs/
        alert-catalog.md
        routing-ownership.md
      CODEOWNERS
      README.md

This is a reference layout. An organization may use per-service repositories, a centralized repository, Helm charts, Kustomize, or a GitOps system. What matters is:

- Having one clearly designated source of truth.
- Having an owner for each group of rules and routes.
- Not duplicating the same rule across multiple places when shared configuration can be used.
- Separating common configuration from environment-specific overrides.
- Keeping tests alongside rules or configuration groups.
- Documenting label schemas, owners, severities, and naming conventions.
- Having a way to identify the currently running configuration version.

Do not place secret files or tokens in configuration directories simply because it is convenient for the pipeline. The repository must enforce clear policies on secrets, access control, and commit history.

### Every rule needs an owner and context

Filenames alone are not enough to determine responsibility. Every alert should have a stable `team` or owner in its labels and explanatory context in its annotations. Catalog documentation can link `alertname` to the service, SLO, runbook, dashboard, and escalation policy.

Do not put personal email addresses or phone numbers in alert labels. Route to a team or schedule, and let the on-call platform resolve who is currently on duty.

## 4. Writing reviewable Prometheus alert rules

An alert rule typically contains:

- `alert`: a unique, recognizable name.
- `expr`: the PromQL expression defining the condition.
- `for`: how long the condition must persist before firing.
- `labels`: metadata used for classification and routing.
- `annotations`: summary, description, and links to runbooks or dashboards.

Example:

    groups:
      - name: checkout-sli
        rules:
          - alert: CheckoutHighErrorRatio
            expr: |
              (
                sum by (service, region) (
                  rate(http_requests_total{
                    service="checkout",
                    environment="production",
                    code=~"5.."
                  }[5m])
                )
                /
                sum by (service, region) (
                  rate(http_requests_total{
                    service="checkout",
                    environment="production"
                  }[5m])
                )
              ) > 0.03
            for: 5m
            labels:
              service: checkout
              team: checkout-oncall
              environment: production
              severity: page
            annotations:
              summary: Checkout error ratio is above the service threshold
              description: |
                Error ratio is {{ $value | humanizePercentage }}.
                Verify request volume, affected region and dependencies.
              runbook_url: https://runbooks.example.invalid/checkout/high-error-ratio
              dashboard_url: https://monitoring.example.invalid/d/checkout-sli

The `example.invalid` URLs are placeholders and must be replaced with internal addresses. The expression assumes the metric has the corresponding labels. In practice, you must check the denominator, zero traffic, missing series, and status code classification. Never copy a rule without verifying the metric schema.

### Labels and annotations serve different purposes

Labels identify an alert instance and are typically used for routing, grouping, inhibition, or deduplication. Changing a label can generate a new fingerprint.

Annotations describe human-readable context for responders: summary, description, runbook, and dashboard. Changing an annotation usually does not create a new alert instance identity.

Key principles:

- Only set labels with stable values and controlled domains.
- Do not add `request_id`, `trace_id`, or `user_id` to labels.
- Use route templates instead of URLs containing dynamic IDs.
- Use `severity` according to your organization's taxonomy and routing conventions.
- Keep `summary` short and descriptive of the specific symptom.
- Have `description` state the observed value, threshold, window, and verification steps.
- Ensure runbooks and dashboards have appropriate access permissions.
- Never let annotations contain secret data or user payloads.

### Choosing operationally meaningful alert names

Alert names should clearly state the condition or impact, such as `CheckoutHighErrorRatio`, `DatabaseReplicationLagHigh`, or `QueueOldestMessageTooOld`. Avoid generic names like `Alert1` or `ServiceIssue`.

Alert names must remain stable because they can appear in dashboards, silences, routing matchers, documentation, and incident history. If renaming an alert, review all dependencies and describe the migration in the pull request.

## 5. Managing recording rules and alert dependencies

Recording rules save the result of a PromQL expression as a new time series for reuse by dashboards or other alerts. They are useful when complex SLI expressions are referenced in multiple places.

Example:

    groups:
      - name: checkout-recording
        interval: 30s
        rules:
          - record: service_region:http_requests:rate5m
            expr: |
              sum by (service, region) (
                rate(http_requests_total{
                  service="checkout",
                  environment="production"
                }[5m])
              )
          - record: service_region:http_errors:ratio5m
            expr: |
              sum by (service, region) (
                rate(http_requests_total{
                  service="checkout",
                  environment="production",
                  code=~"5.."
                }[5m])
              )
              /
              service_region:http_requests:rate5m

Recording rule names must follow your naming convention and preserve semantics. When renaming or changing label sets, find all dependent alerts and dashboards before removing the old series.

Never let an alert rule depend on a recording rule that has not been deployed yet. The pipeline should validate all rule files together and deploy a compatible version atomically.

## 6. Managing ordered Alertmanager routes

The Alertmanager route tree determines which receiver gets an alert. Child routes are evaluated in configuration order; attributes like `continue` affect whether evaluation proceeds to subsequent matching routes. A default route should always exist so unclassified alerts do not disappear.

Example:

    route:
      receiver: default-notifications
      group_by:
        - alertname
        - service
        - environment
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 4h
      routes:
        - matchers:
            - 'team="checkout-oncall"'
            - 'severity="page"'
          receiver: checkout-pager
        - matchers:
            - 'team="checkout-oncall"'
          receiver: checkout-chat
        - matchers:
            - 'severity="ticket"'
          receiver: operations-ticket

    receivers:
      - name: default-notifications
      - name: checkout-pager
      - name: checkout-chat
      - name: operations-ticket

This is an illustrative skeleton; actual receivers must configure their corresponding integrations. Specific routes should precede broader routes. If an alert needs to traverse multiple matching branches simultaneously, explicitly use `continue` and test the behavior. Do not assume all matching routes will be evaluated automatically.

### Routing review rules

When modifying routes, answer:

1. Which alerts match the new matcher?
2. Are any alerts that previously went to the default receiver now routed elsewhere?
3. Could a broader route intercept alerts before a more specific route?
4. Is `continue` needed to send to multiple receivers?
5. Does the default receiver still catch unclassified alerts?
6. Are the labels used by matchers actually produced by alert rules?
7. Does the target team or service owner have an active on-call schedule and escalation policy?

Do not add a route simply because a label appears in an example. Verify actual labels and ownership before deployment.

## 7. Managing grouping, inhibition, and repeat behavior

Routing decides where to send; grouping decides how to bundle alerts into notifications; inhibition decides when a target notification is suppressed by a source alert.

Common grouping parameters:

- `group_by`: labels defining a notification group.
- `group_wait`: wait time before the initial notification to batch alerts arriving close together.
- `group_interval`: interval between update notifications for a group.
- `repeat_interval`: interval before resending a notification for a group that is still firing.

Example:

    route:
      receiver: platform-oncall
      group_by:
        - alertname
        - service
        - cluster
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 4h

These durations are examples only. Balance notification latency, alert volume, and the team's response capacity. `repeat_interval` is not an escalation policy; it only controls re-notifying based on group state.

Inhibition rules should also be managed in the repository:

    inhibit_rules:
      - source_matchers:
          - 'alertname="ClusterUnavailable"'
          - 'severity="critical"'
          - 'cluster=~".+"'
        target_matchers:
          - 'alertname=~"^(NodeNotReady|PodPending)$"'
          - 'severity="warning"'
          - 'cluster=~".+"'
        equal:
          - cluster
          - environment

Verify that labels exist on both source and target, restrict the target with an allowlist, and write negative test cases. An overly broad inhibition rule can hide independent alerts. Changes to `equal` or matchers must be reviewed as operational logic changes.

## 8. Notification templates must be clear and testable

Templates determine what responders see when a notification arrives. Content must distinguish between firing and resolved states and provide service, severity, impact, owner, and next steps.

Go template example:

    {{ define "notification.title" -}}
    [{{ .Status | toUpper }}] {{ .CommonLabels.alertname }}
    {{- end }}

    {{ define "notification.body" -}}
    Service: {{ .CommonLabels.service }}
    Environment: {{ .CommonLabels.environment }}

    Firing alerts:
    {{ range .Alerts.Firing }}
    - {{ .Labels.region }}: {{ .Annotations.summary }}
      Started: {{ .StartsAt }}
      Runbook: {{ .Annotations.runbook_url }}
    {{ end }}

    Resolved alerts:
    {{ range .Alerts.Resolved }}
    - {{ .Labels.region }}: {{ .Annotations.summary }}
      Ended: {{ .EndsAt }}
    {{ end }}
    {{- end }}

This is a structural example; available template functions and fields depend on Alertmanager and the receiver. `CommonLabels` only holds labels shared across the entire group. If alerts have different `service` or `severity` values, those fields may be absent from `CommonLabels`. Templates must read labels on individual alerts when needed.

### Designing templates to preserve context

- Distinguish firing and resolved states.
- Display individual alerts within a group, not only `CommonLabels`.
- Include `severity`, `service`, `environment`, and relevant scope.
- State observed values, thresholds, and timestamps when available.
- Provide runbook and dashboard links.
- Do not assume every alert has `region`, `owner`, or optional annotations.
- Handle empty fields gracefully so notifications do not render broken strings.
- Never print tokens, passwords, personal data, or sensitive payloads.
- Keep titles short enough for push/SMS; detailed context can live in chat or the incident platform.

If a receiver has length limits or specific Markdown syntax, verify the actual rendered output. A template that compiles without error does not guarantee readable output across every channel.

## 9. Separating shared configuration from environment overrides

Staging and production may differ in receivers, thresholds, or maintenance windows. However, duplicating the entire configuration into two independent copies easily leads to drift over time.

One approach is keeping rule logic and templates shared while passing environment differences through controlled values or overlays. Only override what truly needs to differ.

Example policy table:

| Attribute | Staging | Production |
|---|---|---|
| Default receiver | Team chat | Operations receiver |
| `page` severity | Can be restricted | Follows production taxonomy |
| Threshold | Based on test traffic | Based on SLO and production baseline |
| Runbook | Test runbook | Operational runbook |
| Silence/maintenance | Test schedule | Approved change window |

Do not downgrade production severity just to match staging. Each environment has different traffic, SLOs, and impact. Document why differences exist and who approved them.

If using Helm, Kustomize, or another rendering tool, CI should validate both the input configuration and the final rendered output. A valid chart can still produce broken configuration due to values or overlays.

## 10. Git-based change workflow

An alert change should follow a workflow similar to software changes:

1. Create a branch from the main version.
2. Edit rules, routes, or templates in the appropriate files.
3. Update tests and owner/runbook documentation if behavior changes.
4. Run local validation with compatible tool versions.
5. Open a pull request detailing intent, impact, and test evidence.
6. Request review from relevant service owners and observability/on-call owners.
7. Address feedback and rerun CI.
8. Merge according to branch protection policies.
9. Deploy the validated artifact.
10. Observe reload status and notifications post-deployment.
11. Record the running version and rollback plan.

A pull request should describe changes in terms of behavior:

- Which alerts will fire under what conditions?
- Do recipients change?
- Does grouping or inhibition change?
- Does notification content change?
- Is there any risk of increasing page volume or missing alerts?
- Which scenarios were tested?
- How do we roll back if notifications misroute or rules fail?

Do not merge a routing change just because the YAML is valid. Confirm that recipients, escalation policies, and receivers exist in the target environment.

## 11. CODEOWNERS and review permissions

Alerting files directly affect on-call responders and service reliability. Use `CODEOWNERS` or an equivalent mechanism to require review from people who understand the service and those who maintain the alerting platform.

Example:

    /prometheus/rules/checkout/   @checkout-service-owners
    /alertmanager/                @observability-owners
    /alertmanager/templates/      @oncall-experience-owners

The group names above are examples. Real repositories must use valid organizational teams or accounts.

You can require:

- Service owners review thresholds, SLIs, and runbooks.
- Observability owners review PromQL, labels, routing, and inhibition.
- On-call owners review receivers, escalation, and notification content.
- Security owners review changes involving secrets or sensitive data.

Not every minor change needs approvals from multiple groups. Define ownership by file path and risk level so reviews remain fast while preserving accountability.

## 12. Automated checks in CI

CI should validate both syntax and expected behavior. A minimal pipeline might include:

1. Format checking and YAML parsing.
2. Validating Prometheus rules with `promtool`.
3. Running unit tests for alert rules.
4. Validating Alertmanager config with `amtool`.
5. Rendering templates with firing/resolved fixtures.
6. Verifying route and receiver mapping against test cases.
7. Running secret scanning and policy checks.
8. Building a versioned artifact or bundle for deployment.

Common commands:

    promtool check rules prometheus/rules/checkout/sli.yml
    promtool test rules prometheus/tests/checkout-alerts.test.yml
    amtool check-config alertmanager/alertmanager.yml

Use `promtool` and `amtool` versions compatible with the running Prometheus/Alertmanager versions. Syntax and features can differ across versions.

### Syntax checks are not enough

`promtool check rules` confirms that structure and expressions can be parsed, but does not prove thresholds match SLOs or real metrics. `amtool check-config` validates Alertmanager syntax, but does not prove routes send to the right team or that templates produce useful notifications.

Behavioral testing is also needed:

- Which input metrics cause the alert to fire?
- Does the alert fire accurately after the `for` duration?
- When metrics return to normal, does the alert resolve?
- Do output labels match the expected `service`, `team`, and `severity`?
- Which receiver does the alert go to?
- Does the default route catch unclassified alerts?
- Does grouping bundle by the right scope?
- Does inhibition block intended targets while keeping independent alerts?
- Do templates display firing and resolved alerts separately?
- Do missing optional fields break template rendering?

## 13. Unit testing Prometheus alert rules

Prometheus supports rule unit tests via test files and `promtool test rules`. Tests can describe input series, evaluation timestamps, and expected alerts.

Condensed test structure example:

    rule_files:
      - ../rules/checkout/sli.yml

    evaluation_interval: 1m

    tests:
      - name: checkout error ratio fires
        interval: 1m
        input_series:
          - series: 'http_requests_total{service="checkout",environment="production",code="200"}'
            values: '0+100x10'
          - series: 'http_requests_total{service="checkout",environment="production",code="500"}'
            values: '0+10x10'
        alert_rule_test:
          - eval_time: 10m
            alertname: CheckoutHighErrorRatio
            exp_alerts:
              - exp_labels:
                  service: checkout
                  team: checkout-oncall
                  environment: production
                  severity: page

This is an illustrative example that must be adapted to actual expressions, metric schemas, and `for` durations. Test data must be sufficient for expressions to have valid denominators and produce the right state at `eval_time`.

Include both positive and negative cases:

- Error ratio exceeds threshold long enough.
- Error ratio spikes shorter than `for`.
- Zero traffic or missing series.
- Only one region affected.
- Non-matching `service` or `environment` labels.
- Metric recovery and alert resolution.
- Stale metrics or missing data according to policy.

Unit tests catch regressions when editing expressions or labels, but do not replace integration tests against the monitoring system.

## 14. Testing routing and notification templates

Routing needs tests using a representative set of alert fixtures with labels. For example:

| Alert fixture | Key labels | Expected receiver |
|---|---|---|
| Checkout page | `team=checkout-oncall`, `severity=page` | `checkout-pager` |
| Checkout ticket | `team=checkout-oncall`, `severity=ticket` | `checkout-chat` or ticket |
| Platform critical | `team=platform-oncall`, `severity=page` | `platform-pager` |
| Unknown team | `team` has no dedicated route | default receiver |
| Production warning | `environment=production`, `severity=warning` | Receiver per production policy |

Tests must verify both specific routes and fallback behavior. If `continue` is used, verify whether alerts intentionally reach multiple receivers.

Template tests need fixtures for:

- A single firing alert.
- Multiple alerts in the same group.
- A group containing both firing and resolved alerts.
- An alert missing optional annotations.
- Alerts with differing labels.
- `severity` or `service` absent from `CommonLabels`.
- Strings containing special characters or long text.
- Content truncated for push/SMS.

Templates can be rendered using a test harness or tool matching your stack. What matters is checking the rendered output, not merely verifying that the template file parses cleanly.

## 15. Secret checks and repository security

Alertmanager integrations may require webhook URLs, routing keys, API tokens, or credentials. Never commit secret values directly into Git, even in private repositories.

Core principles:

- Use a secret manager or the deployment platform's secret injection.
- Reference secret files or environment variables via supported mechanisms.
- Never print secrets in CI logs or debug output.
- Never put tokens in annotations, labels, or notification templates.
- Scan for secrets in pull requests and commit history.
- Rotate credentials if exposed; deleting them in a new commit does not remove them from history.
- Restrict read and write access to repositories, pipelines, and production secrets.
- Use integration accounts with least-privilege permissions.

Notifications can also contain internal data. Templates should display only actionable information and link to authenticated systems. Never send user data, transaction payloads, or sensitive information into broad chat rooms.

## 16. Safe deployment and reload verification

A merged configuration is not guaranteed to be running yet. The pipeline must deploy the exact artifact validated by CI and verify that the system loaded that version.

Reference deployment workflow:

1. Build a configuration bundle from the approved commit.
2. Tag the artifact with its commit SHA or version.
3. Validate the final artifact, including environment overlays.
4. Deploy to staging or a canary environment.
5. Verify Prometheus and Alertmanager load the configuration successfully.
6. Check rule, route, and receiver status.
7. Send a synthetic alert or run integration tests.
8. Expand rollout to production according to plan.
9. Monitor reload errors, alert delivery, and page volume.
10. Record the running version.

Never overwrite live production configuration files with untested edits. Use a rollout mechanism that identifies versions, checks health, and provides a rollback path.

### Reload and system status

Prometheus and Alertmanager support configuration reloads, though triggers depend on deployment method and version. The pipeline must confirm reload success via logs, endpoints, or platform status checks. Never treat sending a reload signal as proof that the new configuration is working properly.

If reload fails, retain the currently running configuration per the system's safe-failure behavior, fire an alert for the config deployment failure, and halt further rollout. Do not proceed with deploying components that depend on an unloaded configuration.

## 17. Configuration drift and GitOps

Configuration drift occurs when live configuration differs from what is stored in the repository. This can happen due to manual server edits, a pipeline deploying an old artifact, or out-of-sync environments.

Ways to reduce drift:

- Allow only pipelines or controllers to update production configuration.
- Restrict direct editing permissions on servers.
- Attach version/commit SHA metadata to deployed artifacts.
- Periodically compare desired configuration with live configuration.
- Maintain audit logs for reloads and changes.
- Alert when live configuration does not match the repository.
- Maintain an emergency change process and backport urgent changes to Git.

GitOps helps by having a controller continuously reconcile desired state against live state. However, you must govern data sources, write permissions, and handling of manual changes. If someone edits directly in the cluster, the controller may overwrite the edit or auto-sync; operations teams must understand this behavior beforehand.

## 18. Rolling back when rules or routes cause incidents

An alerting change can trigger a page storm, drop alerts, or misroute notifications to the wrong team. Rollbacks must be fast and traceable.

Workflow:

1. Identify the configuration version immediately preceding the faulty change.
2. Verify the rollback will not revert other urgent fixes merged afterward.
3. Revert the commit or deploy the previous artifact version per procedure.
4. Confirm Prometheus and Alertmanager have loaded the previous configuration.
5. Verify alert firing, receivers, templates, and delivery.
6. Notify owners and the incident commander if notification failures impacted response.
7. Create a follow-up to fix root causes on a new branch and add missing tests.

Never edit production directly to stop a page storm and leave the repository out of sync. If an emergency change is unavoidable, record the change, actor, reason, and expiration; then reconcile it back into Git to prevent drift.

## 19. Pull request checklist

An alerts-as-code pull request should answer the following:

- [ ] Operational goal and affected alerts/services are clearly described.
- [ ] Thresholds, range windows, and `for` durations are grounded in SLIs/SLOs or baselines.
- [ ] Labels have a stable schema and accurate owner.
- [ ] Annotations include appropriate summary, description, runbook, and dashboard links.
- [ ] Specific routes and default receiver have been verified.
- [ ] Grouping and inhibition have positive/negative test cases.
- [ ] Templates were rendered with firing, resolved, and multi-alert group fixtures.
- [ ] No secrets or sensitive data committed.
- [ ] `promtool check rules` passed.
- [ ] `promtool test rules` passed if any alert rules changed.
- [ ] `amtool check-config` passed when Alertmanager config changed.
- [ ] CI validated final per-environment artifacts.
- [ ] Service owner and observability/on-call owner reviewed.
- [ ] Deployment, verification, and rollback plans are stated.

Checklists assist reviews; they do not replace understanding the service. If an item does not apply, state why instead of checking it off blindly.

## 20. Measuring alerts-as-code process quality

Track these metrics to verify the workflow genuinely improves reliability:

- Percentage of alert rules with valid owners, runbooks, and dashboards.
- Percentage of configuration changes with tests and reviews.
- Number of configuration errors caught by CI before production.
- Number of failed reloads or rollouts.
- Number of routes delivering to wrong receivers.
- Number of notification template rendering failures or missing-context cases.
- Number of unactionable pages following changes.
- Lead time from pull request to production.
- Number of drift incidents between Git and live configuration.
- Time to roll back when a change causes an incident.

Do not optimize solely for pull request count or merge speed. The goal is configuration that is understandable, verifiable, consistently deployed, and enables responders to act accurately.

## 21. Common pitfalls

- **Storing YAML in Git without CI.** Syntax errors and regressions surface only during production reload.
- **Editing configuration directly on servers.** The repository no longer reflects live state.
- **Combining rules, routes, and templates in one massive file.** Reviewers struggle to assess impact scope.
- **Ignoring route ordering.** Broader routes intercept alerts before specific ones.
- **Lacking a default receiver.** Unclassified alerts fail to reach anyone.
- **Changing labels without updating routing.** Alerts continue firing but reach the wrong team.
- **Testing only PromQL syntax.** Thresholds, labels, and recipients may still be wrong.
- **Skipping resolved notification tests.** Templates only work when alerts are firing.
- **Treating `CommonLabels` as uniform across all group alerts.** Per-alert details get lost.
- **Committing webhook tokens or routing keys.** Secrets persist in Git history and CI logs.
- **Deploying a different artifact than the one tested.** CI results do not represent live configuration.
- **Lacking versioned rollbacks.** During a page storm, the team does not know which version to restore.
- **Failing to sync emergency changes back to Git.** Drift persists after urgent mitigation.

## 22. Self-check

1. How do Prometheus alert rules and Alertmanager routes differ in responsibility?
2. Why can labels affect alert fingerprints and routing?
3. What information should annotations contain so on-call responders can act?
4. Where should specific routes be placed relative to broad routes, and when is `continue` used?
5. How do `group_interval` and `repeat_interval` differ?
6. Why must templates handle firing and resolved alerts separately?
7. What do `promtool check rules`, `promtool test rules`, and `amtool check-config` check?
8. Why is syntax checking insufficient to prove a route reaches the right person?
9. How do you protect routing keys and webhook credentials?
10. What is configuration drift and how can it be detected?
11. What must be verified after deploying configuration?
12. What must a rollback procedure guarantee?

**Answer key:** Prometheus rules detect conditions; Alertmanager routes select receivers and manage grouping, inhibition, and notifications. Labels identify alerts and drive routing, so changing them can create new fingerprints or redirect recipients. Annotations should include summary, impact, values/thresholds, owner, runbook, and dashboard. Specific routes are typically placed before broad routes; `continue` allows evaluating subsequent matching routes by design. `group_interval` controls update notifications for a group, while `repeat_interval` resends notifications for a still-firing group. Templates must separate firing and resolved alerts and display individual alerts when a group contains mixed states. `promtool check rules` validates rules; `promtool test rules` runs behavioral tests; `amtool check-config` validates Alertmanager config. Correct routing requires testing against real labels and receivers. Secrets must be injected via a secret manager or secure mechanism, never committed to Git. Drift is divergence between desired and live configuration; it can be detected via version metadata, audits, and periodic comparisons. Post-deployment requires verifying reload, rules, routes, receivers, and notification delivery. Rollback must restore a known artifact, verify system loading, and validate post-rollback delivery.

Managing rules, routing, and notification templates in version control establishes a reviewable, reproducible change chain. When rules have owners, routes have fallbacks, templates are tested, secrets are protected, and deployed artifacts are versioned, operations teams can evolve alerting systems under control and recover quickly when behavior deviates from expectations.
