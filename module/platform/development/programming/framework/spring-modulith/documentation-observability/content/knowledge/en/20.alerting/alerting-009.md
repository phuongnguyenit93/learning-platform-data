# Linking Alerts to Operational Runbooks

## 1. Alerts Should Point Responders to the Next Action

In a Spring Boot application using **Spring Modulith**, modules such as `order`, `payment`, and `inventory` can be observed via module entry spans, event metrics, and distributed tracing. Dashboards show trends; alerts notify when a condition requires attention; **runbooks** guide the on-call engineer through verifying and resolving the incident.

For example, a panel shows the p95 duration of the `inventory` module rising. An alert containing only "High latency" forces the recipient to search for the dashboard, guess the module, and ask whether mitigation instructions exist. A useful alert carries context and direct links to the right runbook:

```text
ALERT: ModuleEntryLatencyHigh
Service: shop-service
Module: inventory
Severity: warning
Observed p95: 820 ms
Threshold: 500 ms for 10 minutes
Runbook: https://runbooks.example.net/spring-modulith/module-entry-latency
Dashboard: https://grafana.example.net/d/module-observability
```

The lesson **"Linking Alerts to Operational Runbooks"** belongs to the **Alerting** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This module covers using Spring Modulith to document application module boundaries and observe interactions across parts of a Spring Boot application via the module graph, Actuator, event metrics, tracing, and context propagation.

After this lesson, you will be able to:

1. Distinguish labels and annotations in an alert rule.
2. Attach runbook and dashboard URLs to Prometheus alerts.
3. Configure Alertmanager routing by service, module, team, and severity.
4. Render runbook links inside notification templates.
5. Configure Runbook URLs and dashboard/panel links for Grafana-managed alerts.
6. Write runbooks with verification, mitigation, recovery, and escalation criteria.
7. Test alerts end-to-end from PromQL to final notification to avoid broken links or missing context.

## 2. Alerts, Runbooks, and Dashboards Serve Different Roles

| Component | Role | Example |
| --- | --- | --- |
| Metric | Measures a quantitative signal | `module.invocations` Timer |
| Alert rule | Evaluates a condition needing attention | p95 module entry duration exceeds 500 ms |
| Alert labels | Classifies, identifies, and routes alerts | `severity=warning`, `module_identifier=inventory` |
| Alert annotations | Describes and provides response context | `summary`, `description`, `runbook_url` |
| Runbook | Guides on-call remediation | Verify latency, check dependencies, rollback |
| Dashboard | Displays trends and related metrics | p95, rate, error ratio per module |
| Trace | Investigates one specific execution | Which child span is slowing down the module? |

**An alert is not a runbook.** The alert defines the condition; the runbook helps the responder act safely. The dashboard shows how metrics evolved; the trace isolates the cause of a specific request.

An alert should quickly answer:

- What is happening?
- Which service/module is affected?
- What is the priority level?
- Which threshold was breached and for how long?
- Who is responsible for handling it?
- Where to open the runbook?
- Where to open the dashboard or trace?

## 3. Labels and Annotations in Prometheus Alert Rules

Prometheus alert rules have two metadata groups:

- **Labels**: key-value pairs attached to an alert instance. They are used to identify, group, route, inhibit, and filter alerts.
- **Annotations**: supplemental content for human understanding, such as summary, description, and runbook URL.

Do not place long URLs, multi-line instructions, or incident narratives into labels. Label values contribute to an alert's identity/fingerprint; changing a label can spawn a distinct alert instance. Guidance text belongs in annotations.

Suitable labels:

| Label | Example | Purpose |
| --- | --- | --- |
| `service` | `shop-service` | Affected service |
| `module_identifier` | `inventory` | Technical module |
| `team` | `commerce-platform` | Responsible team |
| `severity` | `warning` / `critical` | Priority level |
| `environment` | `production` | Environment |

Commonly used annotations:

| Annotation | Example | Purpose |
| --- | --- | --- |
| `summary` | `Inventory module entry latency is high` | Short title |
| `description` | Current p95 and threshold | Quantitative context |
| `runbook_url` | URL of guide page | Open remediation procedure |
| `dashboard_url` | Module-filtered dashboard URL | Investigate trends |
| `panel_url` | Related panel URL | Open the exact chart |

Prometheus does not automatically treat every annotation as a special link type. `runbook_url`, `dashboard_url`, and `panel_url` are annotation names adopted by operations team convention; notification templates must read and render them. Grafana-managed alerts have a dedicated Runbook URL field in the rule creation UI.

### 3.1. Templating in Prometheus Alert Rules

Prometheus supports templating in labels and annotations:

- `{{ $labels.<labelname> }}` retrieves a label value from the alert instance.
- `{{ $value }}` retrieves the expression value at evaluation time.
- Templates are rendered when rule evaluation creates the alert.

Example description containing the module and measured value:

```yaml
annotations:
  summary: "Module {{ $labels.module_identifier }} entry latency is high"
  description: "p95 duration is {{ $value }} seconds for {{ $labels.module_identifier }}."
```

Keep templates concise. Avoid executing heavy template queries when the data can be computed directly in PromQL or viewed on the dashboard.

## 4. Creating a Module Entry Duration Alert

Suppose the application exports the Spring Modulith module entry Timer as a Prometheus histogram:

```text
module_invocations_seconds_bucket
module_invocations_seconds_sum
module_invocations_seconds_count
```

Expected labels include `job`, `module_identifier`, and possibly `module_name` and `module_invocation_type`. Actual metric and label names must be verified from `/actuator/prometheus` and Prometheus before writing rules.

Example rule file:

```yaml
groups:
  - name: spring-modulith-module-alerts
    rules:
      - alert: ModuleEntryLatencyHigh
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, job, module_identifier) (
              rate(module_invocations_seconds_bucket[5m])
            )
          ) > 0.5
        for: 10m
        labels:
          service: shop-service
          team: commerce-platform
          environment: production
          severity: warning
        annotations:
          summary: "Module {{ $labels.module_identifier }} entry latency is high"
          description: "p95 duration is {{ $value }} seconds for {{ $labels.module_identifier }} in {{ $labels.job }}."
          runbook_url: "https://runbooks.example.net/spring-modulith/module-entry-latency"
          dashboard_url: "https://grafana.example.net/d/module-observability?var-module={{ $labels.module_identifier }}"
```

Explanation:

- `histogram_quantile(0.95, ...)` approximates p95 from histogram buckets.
- `sum by (le, job, module_identifier)` preserves bucket boundaries and groups by service/module.
- `rate(...[5m])` uses a 5-minute window to smooth short fluctuations.
- `> 0.5` is a 500 ms threshold when the metric unit is seconds.
- `for: 10m` requires the condition to remain true for 10 full minutes before firing.
- `runbook_url` links to the module latency troubleshooting guide.
- `dashboard_url` directs responders to a module-filtered dashboard if the notification template renders this URL.

This threshold is illustrative, not a default Spring Modulith SLO. Base thresholds on latency baselines, SLOs, and business impact. If histograms are not enabled, p95 rules will have no buckets to calculate.

### 4.1. Do Not Alert on Nonexistent Labels

If Prometheus series lack a `service` label and only expose `job`, do not write queries or annotations referencing nonexistent labels. You can attach fixed labels in the rule or standardize target labels in scrape configurations. Likewise, `module_identifier` must exist on the metric; if your convention or exporter uses a different name, update the rule to match real data.

### 4.2. Using Average When Histograms Are Not Enabled Yet

If only `_sum` and `_count` exist, you can alert on average duration:

```promql
sum by (job, module_identifier) (
  rate(module_invocations_seconds_sum[5m])
)
/
sum by (job, module_identifier) (
  rate(module_invocations_seconds_count[5m])
)
> 0.5
```

Averages can hide a subset of very slow invocations. If your SLO is percentile-based, enable histograms and use p95/p99 instead of treating average as equivalent.

## 5. Alertmanager Must Render Runbook URLs in Notifications

Prometheus evaluates alert rules and sends alert states to Alertmanager. Alertmanager handles grouping, routing, silencing, inhibition, and sending notifications to targets like email, chat, or webhooks.

Putting `runbook_url` in annotations only stores the URL in alert metadata. For responders to see the link, the receiver/template must render that annotation in the notification.

### 5.1. Routing by Labels

Example `alertmanager.yml`:

```yaml
route:
  receiver: default-notifications
  group_by:
    - alertname
    - service
    - module_identifier
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="critical"
      receiver: platform-oncall
      continue: true
    - matchers:
        - team="commerce-platform"
      receiver: commerce-platform

receivers:
  - name: default-notifications
    webhook_configs:
      - url: "https://notifications.example.net/default"
        send_resolved: true

  - name: platform-oncall
    webhook_configs:
      - url: "https://notifications.example.net/oncall"
        send_resolved: true

  - name: commerce-platform
    webhook_configs:
      - url: "https://notifications.example.net/commerce"
        send_resolved: true
```

The webhook URLs above are placeholders. Replace them with your deployment's notification gateway endpoints and configure authentication/TLS per organizational policy.

Meaning:

- `group_by` combines alerts sharing alertname, service, and module; this avoids sending separate notifications for every replica during a single incident.
- `group_wait` lets closely timed alerts batch before sending the initial notification.
- `group_interval` sets the wait time between notifications for the same group when changes occur.
- `repeat_interval` bounds reminder frequency while an alert keeps firing.
- The `severity="critical"` route sends to on-call; `continue: true` allows evaluation to proceed so the service-owning team also gets notified.
- Routing by `team` delivers alerts to the module/service owner.

If you do not need to dispatch the same alert to multiple receivers, omit `continue: true` so the first matching route stops sibling route matching. Test route design against actual order and fallback receivers.

### 5.2. Rendering Annotations in Notification Templates

Alertmanager notification templates use Go templates over alert objects. The syntax here **differs** from Prometheus alert rule templates:

- In Prometheus rules: `{{ $labels.module_identifier }}` and `{{ $value }}`.
- In Alertmanager notifications: `{{ .Labels.module_identifier }}` and `{{ .Annotations.runbook_url }}`.

Example file `/etc/alertmanager/templates/module-alerts.tmpl`:

```gotemplate
{{ define "module.alert.message" -}}
{{ range .Alerts }}
Alert: {{ .Labels.alertname }}
Status: {{ .Status }}
Service: {{ .Labels.service }}
Module: {{ .Labels.module_identifier }}
Severity: {{ .Labels.severity }}

Summary: {{ .Annotations.summary }}
Description: {{ .Annotations.description }}

Runbook: {{ .Annotations.runbook_url }}
Dashboard: {{ .Annotations.dashboard_url }}
{{ end }}
{{- end }}
```

Declare the template in `alertmanager.yml` and reference it in template-capable receivers such as Slack:

```yaml
templates:
  - "/etc/alertmanager/templates/*.tmpl"

receivers:
  - name: commerce-platform
    slack_configs:
      - channel: "#commerce-alerts"
        api_url_file: "/etc/alertmanager/secrets/slack-webhook-url"
        title: "{{ .CommonLabels.alertname }} — {{ .Status }}"
        text: '{{ template "module.alert.message" . }}'
        send_resolved: true
```

These are two illustrative config fragments to combine into your real Alertmanager config; the receiver uses a secret file rather than embedding webhook URLs directly in source. For other receiver types, map `runbook_url` and `dashboard_url` into that receiver's corresponding body fields.

When a notification group holds multiple alerts, the template loops over `.Alerts` to display each module. If you only read `.CommonAnnotations.runbook_url`, that field is populated only when every alert in the group shares the exact same annotation. When modules have different runbooks, render URLs per alert or group by module.

### 5.3. Never Leave Notifications with Blank URLs

Alerts may come from legacy rules or modules without runbooks yet. Templates should display a fallback:

```gotemplate
{{ if .Annotations.runbook_url }}
Runbook: {{ .Annotations.runbook_url }}
{{ else }}
Runbook: not declared — escalate to service owner.
{{ end }}
```

Fallbacks help responders notice missing metadata. However, catch missing runbooks during review/CI before alerts reach production.

## 6. Linking Alerts to Dashboards and Panels

Runbooks explain **how to respond**; dashboards supply **quantitative evidence**. A duration alert should include at least:

1. A general runbook link for module entry latency.
2. An overview duration dashboard link.
3. If possible, a panel link pre-filtered by module identifier.

Example annotations:

```yaml
annotations:
  runbook_url: "https://runbooks.example.net/spring-modulith/module-entry-latency"
  dashboard_url: "https://grafana.example.net/d/module-observability?var-service=shop-service"
  panel_url: "https://grafana.example.net/d/module-observability?viewPanel=12"
```

`dashboard_url` and `panel_url` follow team metadata conventions. Prometheus/Alertmanager does not verify whether dashboards exist; notification receivers must render the links.

When a dynamically module-filtered URL is needed, you can use:

```yaml
annotations:
  dashboard_url: "https://grafana.example.net/d/module-observability?var-module={{ $labels.module_identifier }}"
```

Only interpolate labels that are controlled and drawn from valid value sets. If a label can contain special characters or freeform input, URL-encode it or use a static dashboard link without direct variable interpolation.

### 6.1. Grafana-Managed Alerts

If creating alerts directly in Grafana:

1. Open **Alerting → Alert rules** and create a new rule.
2. Choose the query/datasource and evaluation condition.
3. Set a pending period to avoid firing on brief spikes.
4. Add labels like `service`, `module_identifier`, `team`, and `severity` for notification policy routing.
5. In annotations/message, fill in summary and description.
6. Populate **Runbook URL** with the published runbook address.
7. Link the rule to the related dashboard and panel.
8. Save the rule, check preview/notification policies, and test notifications.

Grafana provides a dedicated Runbook URL field and supports linking dashboards/panels right inside the Grafana-managed alert workflow. When using Prometheus data-source-managed rules, annotations normally come from the datasource rule itself; check how Grafana renders metadata for that rule type.

Do not assume URLs inside custom annotations automatically become clickable links in every notification contact point. Verify final rendering in the actual receiving channel.

### 6.2. Choosing One Alert Management Source

A system may use Prometheus-managed rules or Grafana-managed rules. Avoid creating two identical rules for the same signal without an explicit reason, as they can emit duplicate alerts.

| Criterion | Prometheus-Managed | Grafana-Managed |
| --- | --- | --- |
| Rule definition | YAML files, version control | Grafana UI or provisioning |
| Evaluation | Prometheus rule evaluator | Grafana alert evaluator |
| Runbook metadata | Rule annotations | Runbook URL field / annotations in Grafana |
| Routing | Alertmanager | Grafana notification policies or Alertmanager integration |
| Change validation | File review and `promtool` | Provisioning/API/UI review and preview |

Choose your management source based on existing platform tooling, review workflow, and operational ownership. Whichever you choose, keep the metadata contract consistent so responders always see service, module, severity, runbook, and dashboard.

## 7. Writing a Runbook for Module Latency Alerts

Runbooks should be written for an on-call engineer with zero prior context on the investigation. A page saying only "check Grafana and restart the service" is insufficient for safe remediation.

A strong runbook follows a consistent structure:

| Section | Required Content |
| --- | --- |
| Metadata | Alert name, owner, severity, applicable service/module, last updated date |
| Purpose | Which signal the alert measures and why it matters |
| Impact | Potential user or business impact |
| Trigger | PromQL, threshold, window, and `for` duration |
| Initial checks | Confirm the alert is still firing, right service/module, and right environment |
| Diagnosis | Dashboards, metrics, traces, logs, and deployments to inspect |
| Mitigation | Pre-approved actions to reduce impact |
| Recovery | Criteria confirming the service returned to normal |
| Escalation | Team/person to contact if unresolved |
| Follow-up | Evidence to record and post-incident actions |

### 7.1. Sample Runbook Content

```markdown
# ModuleEntryLatencyHigh

Owner: Commerce Platform
Severity: warning
Applies to: Spring Modulith module entry Timer

## Purpose

Module entry p95 duration exceeded 500 ms continuously for 10 minutes.
This alert may indicate degraded response times for requests passing through the module.

## Initial checks

1. Confirm the alert is firing and check the target environment.
2. Check service, module_identifier, and current p95 value.
3. Check the Prometheus scrape target and latest sample timestamp.
4. Open the module observability dashboard filtered to the alerting module.

## Diagnosis

1. Compare p50, p95, p99, and invocation rate.
2. Inspect error ratios and related dependency metrics.
3. Open a slow trace; identify the module span and slow child spans.
4. Check recent deployment/configuration changes near the alert start time.
5. Cross-check the module graph to identify involved dependencies.

## Mitigation

1. If clearly correlated with a new release, follow the approved rollback procedure.
2. If an external dependency is slow, apply timeouts/circuit breakers or load shedding per that dependency's runbook.
3. Do not restart the entire service or scale resources before scoping the impact.

## Recovery

1. Confirm p95 drops below threshold over the agreed observation window.
2. Verify error ratio and invocation rate have not degraded.
3. Confirm the alert transitions to resolved.
4. Record sample traces, dashboard time range, release version, and actions taken.

## Escalation

Contact Commerce Platform on-call if the alert remains firing after mitigation,
or if business errors or severe user impact occur.
```

The content above is a template. Replace owner, thresholds, dependencies, rollback steps, and escalation channels with your organization's real procedures. Never instruct responders to run destructive data commands or unapproved production changes.

### 7.2. Runbooks Must Match Alert Expressions

If a rule evaluates p95 over a 5-minute window with `for: 10m`, the runbook must state those exact two intervals. If you switch the rule to p99, change modules, or adjust SLO thresholds, update the runbook alongside the change.

Do not instruct responders to check error ratios if that metric is not exported. Do not reference nonexistent labels or dashboard variables. Test every query, dashboard URL, and module name in the runbook against real environment data.

## 8. Designing Labels for Proper Routing and Grouping

Alertmanager relies on labels to route notifications. Labels should be stable and operationally meaningful:

```yaml
labels:
  service: shop-service
  module_identifier: inventory
  team: commerce-platform
  severity: warning
  environment: production
```

### 8.1. Grouping by Service and Module

For duration alerts, grouping by `alertname`, `service`, and `module_identifier` consolidates multiple replicas of the same module into one notification. Adding `instance` to `group_by` sends a separate group per replica; only do that when per-instance investigation is truly needed.

Do not put per-request varying values into alert labels:

- Trace ID/span ID.
- Order ID/event ID/customer ID.
- Exception messages or URLs containing resource IDs.
- Payloads or personal data.

Such values inflate alert instances/fingerprints, create notification noise, and risk leaking data. To inspect a specific request, direct responders to controlled traces or logs.

### 8.2. Severity and Team Conventions

Example:

| Severity | Meaning | Typical Action |
| --- | --- | --- |
| `info` | Signal to watch | Dashboard or periodic ticket |
| `warning` | Risk of SLO impact | Owning team checks during shift |
| `critical` | Severe or active impact | On-call responds immediately |

Severity names and response SLAs are internal policies, not mandatory Prometheus standards. Align with operations and enforce the same conventions in notification policies.

## 9. Avoiding Alert Noise and Handling States

Prometheus alerts have common states:

- **Inactive**: expression returns no alert instances.
- **Pending**: condition is true, but `for` duration has not elapsed yet.
- **Firing**: condition remained true past the hold duration.

Once the condition clears, the alert returns to inactive/resolved and Alertmanager sends a resolved notification if the receiver is configured to do so.

### 9.1. Choosing Windows and `for` Duration

Example:

```yaml
expr: |
  histogram_quantile(
    0.95,
    sum by (le, job, module_identifier) (
      rate(module_invocations_seconds_bucket[5m])
    )
  ) > 0.5
for: 10m
```

`rate(...[5m])` smooths measurements over 5 minutes; `for: 10m` filters brief spikes. Balance detection speed against false positives. If `for` is too long, real outages are detected late; if too short, brief load bursts trigger noisy notifications.

Prometheus supports `keep_firing_for` in supported versions to keep an alert firing briefly after conditions clear, reducing flapping. Check your Prometheus version before using it; do not treat it as a replacement for `for` or grouping.

### 9.2. Distinguishing No Data from Normal Conditions

If PromQL returns no series, the alert rule produces no alert instance. This does not prove the module is healthy: the module may never have been called, metrics may be missing, the scrape target may be down, or the label selector may be wrong.

Create dedicated alerts for lost telemetry, such as checking scrape targets:

```promql
up{job="shop-service"} == 0
```

For specific module metrics, `absent()` or recording rules may help, provided you distinguish valid zero-traffic modules from broken exporters/scrapes. Do not alert on "module duration = 0" when zero invocations actually occurred.

### 9.3. Inhibition and Silences

If an entire service becomes unscrapable, many module latency alerts might fire due to missing data. Inhibition rules can suppress lower-level alerts when an overarching critical alert is active for the same service:

```yaml
inhibit_rules:
  - source_matchers:
      - alertname="ServiceMetricsUnavailable"
      - severity="critical"
    target_matchers:
      - alertname="ModuleEntryLatencyHigh"
    equal:
      - service
      - environment
```

Use inhibition only when the source alert genuinely subsumes the target alert's root cause. If `equal` conditions are too broad, critical alerts for unrelated modules may be masked. Use silences for planned maintenance or known windows, recording author, reason, and expiration time.

## 10. Verifying the Full Path from Rule to Runbook

Valid YAML syntax does not prove links will work. Verify step by step:

1. **Metric**: confirm meters and labels exist on `/actuator/prometheus`.
2. **PromQL**: run the expression in Prometheus UI and inspect values and label sets.
3. **Rule**: check the rule file and pending/firing states.
4. **Annotations**: confirm `runbook_url`, `dashboard_url`, summary, and description resolve cleanly.
5. **Alertmanager**: verify route, grouping, and receiver matching.
6. **Template**: confirm notifications render URLs for each alert in the group.
7. **Access**: open links from the devices/channels responders actually use; verify target page and permissions.
8. **Resolved**: return the condition to normal and verify resolved notifications.

### 10.1. Validating Rule Files

Prometheus provides `promtool` to validate rule syntax:

```bash
promtool check rules rules/spring-modulith-alerts.yml
```

You can write rule unit tests to verify alerts fire against sample input series:

```bash
promtool test rules rules/spring-modulith-alerts.test.yml
```

Validate Alertmanager configuration:

```bash
amtool check-config alertmanager.yml
```

These commands run in pipelines or local environments. They do not verify that runbook URLs are reachable; test HTTP links and real notifications separately.

### 10.2. Testing Notifications in Staging

An end-to-end test should confirm:

- Alert transitions from pending to firing after the exact `for` duration.
- The intended receiver gets the notification.
- Notification includes service, module, severity, and measured value.
- Runbook link opens the right page.
- Dashboard link opens the right dashboard/panel and module filter.
- On-call personnel can access the docs without granting unintended broad access.
- When metrics return to normal, resolved notifications fire as configured.

Never lower thresholds directly in production just to test notifications. Use staging, dedicated test rules, or the system's notification test workflow.

## 11. Managing Runbook URLs and Access Permissions

A link is only useful if responders can open it on time:

1. **Stable URLs:** use canonical paths with redirects when documentation platforms move. Avoid temporary preview-build URLs or personal session links.
2. **Accessible permissions:** responders and on-call engineers must be able to read runbooks from their work devices/channels. Verify SSO, VPN, and group permissions.
3. **No secrets:** never put tokens, passwords, session IDs, or personal data into URLs or query strings.
4. **Clear ownership:** every runbook needs an owning team and a recent review date.
5. **Versioned history:** keep change history so responders know which procedures match which release/environment.
6. **Link checking:** documentation pipelines or periodic reviews should catch 404 URLs, broken redirects, or deleted pages.
7. **No single-person dependency:** docs must live in team-accessible systems when the original author is away.

### 11.1. Shared Link vs. Per-Module Link?

| Organization Pattern | When Appropriate | Notes |
| --- | --- | --- |
| One shared runbook for module entry latency | Modules share the same inspection/mitigation steps | Use module label to scope checks |
| One dedicated runbook per module | Modules have distinct dependencies, SLOs, or recovery steps | Requires maintaining more pages |
| Shared runbook + per-module appendix | Shared workflow with a few exceptions | Main link stays stable; page has clear TOC |

If building URLs dynamically from `module_identifier`, use only controlled identifiers mapped cleanly to existing pages. A template URL like `/runbooks/modules/{{ $labels.module_identifier }}` breaks if a new module lacks docs or uses a different slug. You can fall back to a shared runbook.

### 11.2. Full Runbooks Do Not Belong Inside Alerts

Annotations must be brief enough to read on a phone or notification feed. Do not copy entire runbooks into descriptions:

- Summary: one sentence stating condition and scope.
- Description: current value, threshold, duration, and potential impact.
- Runbook URL: complete procedure.
- Dashboard URL: evidence and trends.

Keep detailed instructions in the runbook so they can evolve without modifying every alert rule.

## 12. Connecting Alerts to Spring Modulith Signals

Spring Modulith provides multiple observability signals. Pick the right signal for each alert:

| Signal | Alert Use Case | What to Verify |
| --- | --- | --- |
| `module.invocations` Timer | Module entry duration increases | Histograms, labels, and independent sampling |
| `module.events.published` Counter | Abnormal surge/drop in publish volume | Counter tracks publishes, does not prove listener completion |
| Event publication backlog | Incomplete publications accumulate | Meter name/data source depends on registry and publication config |
| Module spans | Investigate specific traces | Traces may be sampled |
| Module graph | Inspect static dependencies | Not a per-request runtime alerting signal |

**Never create event failure alerts from the published counter alone.** `module.events.published` records events published per that meter; alerting on stuck publications or failed listeners requires a metric/health signal reflecting actual publication state and verified as exported.

If your application adds a custom backlog metric, e.g.:

```text
shop_event_publications_pending
```

clearly document it as an application/platform-defined metric, not a default meter name guaranteed across every Spring Modulith setup. The backlog alert runbook should guide checking the publication registry, retries, listeners, transactions, and failed-event handling policies.

### 12.1. Each Alert Should Have One Clear Action Target

Do not combine latency, event backlog, and service unavailability into one alert merely because all relate to the `inventory` module. Each alert should have:

- One operationally meaningful expression.
- An appropriate severity and owner.
- A runbook with matching diagnostic steps.
- A supporting dashboard/panel.

Example:

| Alert | Runbook Focus |
| --- | --- |
| `ModuleEntryLatencyHigh` | p95/p99, child trace spans, slow dependencies |
| `ServiceMetricsUnavailable` | scrape target, Actuator, network, exporter |
| `EventPublicationBacklogHigh` | publication registry, listener retries, transactions, consumers |

Alert names are illustrative examples; use them only once corresponding rules/metrics are deployed.

## 13. Workflow from Alert Change to Release

```mermaid
flowchart TD
    A["Define signal and SLO"] --> B["Write PromQL/Grafana condition"]
    B --> C["Add labels and annotations"]
    C --> D["Create or update runbook"]
    D --> E["Attach runbook_url and dashboard/panel links"]
    E --> F["Validate rule, route, and notification template"]
    F --> G["Test firing/resolved in staging"]
    G --> H{"Can on-call open every link?"}
    H -- "No" --> D
    H -- "Yes" --> I["Owner review and release"]
```

During review, check at minimum:

- Alert name accurately describes the condition.
- Query returns the label set needed for routing and runbooks.
- Severity matches impact level.
- `for` and rate windows avoid overly sensitive or delayed alerts.
- Runbook describes the exact metric, threshold, and service/module.
- Notification template renders URLs for each alert.
- Dashboard/panel exists and opens with the right filters.
- Fallback receiver handles alerts not matching specific routes.
- Resolved notifications are enabled if on-call workflows need closure signals.

## 14. Practice Checklist

- [ ] Distinguish alert rules, labels, annotations, notifications, and runbooks.
- [ ] Use stable labels such as service, module identifier, team, environment, and severity.
- [ ] Put summary, description, runbook URL, and dashboard URL in annotations.
- [ ] Verify module entry metric names/labels in Prometheus before writing PromQL.
- [ ] Use p95/p99 histograms when SLOs require percentiles; do not assume buckets exist before enabling histograms.
- [ ] Choose `for` and rate windows fitting latency baselines.
- [ ] Route Alertmanager by labels and test the fallback receiver.
- [ ] Render `runbook_url`/`dashboard_url` in notification templates.
- [ ] Understand that Prometheus and Alertmanager templates use different syntax.
- [ ] For Grafana-managed alerts, fill in Runbook URL and link dashboards/panels.
- [ ] Write runbooks with impact, initial checks, diagnosis, mitigation, recovery, and escalation.
- [ ] Exclude trace IDs, request IDs, and personal data from alert labels.
- [ ] Distinguish event published counters from publication failure/backlog signals.
- [ ] Verify runbook URLs, access permissions, owners, and review dates.
- [ ] Test pending, firing, notifications, links, and resolved states in staging.
- [ ] Run `promtool check rules`, rule tests, and `amtool check-config` in appropriate pipelines.

## 15. References

- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert rule structure, `for`, labels, annotations, and template variables.
- [Prometheus — Notification Template Reference](https://prometheus.io/docs/alerting/latest/notifications/): notification structure, alert annotations, and Alertmanager Go templates.
- [Prometheus — Notification Examples](https://prometheus.io/docs/alerting/latest/notification_examples/): placing summary/description into notification receivers.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): routing, grouping, receivers, inhibition, and silences.
- [Prometheus — Unit Testing Rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): testing alerting/recording rules with `promtool`.
- [Grafana — Configure Grafana-managed Alert Rules](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/create-grafana-managed-rule/): Runbook URL, annotations, and dashboard/panel links.
- [Grafana — Alert Rule Quality](https://grafana.com/docs/grafana/latest/alerting/alerting-rules/alert-rule-quality/): conventions requiring runbook URLs and team labels.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module observability, module spans, and event metrics.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator metrics and Prometheus registry.
