# Distinguishing Rule Labels from Notification Annotations

In Prometheus, both labels and annotations carry information about an alert, but they serve different purposes. Labels identify what type of alert it is, which service and team own it, and determine the alert's identity as well as how Alertmanager routes, groups, or inhibits it. Annotations provide context so the on-call engineer understands what is happening and what to do—such as a summary, a description with current values, or a runbook link.

If continuously changing information is placed in labels, a single alert can be treated as many distinct alerts, degrading grouping and deduplication or creating unnecessary cardinality. If routing information is placed in annotations, Alertmanager cannot use it as a label to match routes. Rule authors must therefore separate machine-processed metadata from human-readable explanatory content.

Within `DEVOPS_ALERTING_STRATEGY`, operational alerts must be actionable based on service health signals, SLOs, and user impact. This lesson explains the roles of labels and annotations in Prometheus alerting rules, how they flow through Alertmanager, how to use templates in notifications, and how to validate content before shipping to production.

## Learning Outcomes

After this lesson, you will be able to:

- Explain the difference between labels and annotations in a Prometheus alert.
- Choose stable metadata for identification, routing, grouping, and inhibition.
- Put summaries, descriptions, observed values, and runbook links in annotations.
- Understand the impact of high-churn labels on fingerprints, deduplication, and cardinality.
- Use Prometheus alerting rule template variables in the proper context.
- Distinguish `CommonLabels`, `CommonAnnotations`, `GroupLabels`, and `Alerts` in Alertmanager notification templates.
- Design notifications that remain useful even when a group contains multiple distinct alerts.
- Validate rules and templates with appropriate tools before deployment.

## 1. Two Types of Metadata, Two Purposes

### Labels describe an alert's identity and classification attributes

A label is a key/value pair attached to an alert. Labels typically describe:

- Which alert is firing, via the alert name.
- The related service, environment, region, or operation.
- Severity or response tier.
- Owning team.
- Workload group or component meaningful for routing.

Labels are used by the system to distinguish alerts and enforce policies. In Prometheus, the label set of an alert determines its fingerprint. When a label changes, the alert can be treated as a different alert instance. Alertmanager also relies on labels for grouping, route matching, and inhibition matching.

Example labels:

~~~yaml
labels:
  severity: page
  service: checkout
  team: commerce
  environment: production
  region: ap-southeast-1
~~~

These values are relatively stable, come from a bounded set, and help identify the proper owner and operational scope.

### Annotations explain the situation and guide action

An annotation is a key/value pair intended for descriptive content. It can contain:

- A concise summary so recipients understand the issue.
- A description with measured values, thresholds, and timing.
- A runbook URL or dashboard URL.
- The first action to take.
- Dynamic context rendered from metric values or labels.

Example annotations:

~~~yaml
annotations:
  summary: "Checkout error ratio is above the SLO guardrail"
  description: >-
    The 5xx ratio is {{ $value | humanizePercentage }} in
    {{ $labels.region }}. Check the SLI dashboard and follow the runbook.
  runbook_url: "https://runbooks.example.invalid/checkout/high-error-ratio"
~~~

These annotations help responders understand the situation and locate remediation steps. They do not replace labels for selecting routes, groups, or inhibitions.

### Quick comparison

| Criterion | Labels | Annotations |
|---|---|---|
| Purpose | Classification, identification, and policy enforcement | Explanation and context |
| Affects fingerprint | Yes | No |
| Route matching | Can be used | Not used directly |
| Grouping | Can be included in group key | Cannot be used as group key |
| Inhibition | Can be used as source/target/equal matchers | Cannot be used as matchers |
| Dynamic content | Should be stable with low variability | Can hold metric values, timestamps, or descriptions |
| Primary audience | Alerting pipeline and operators | Notification recipients |
| Examples | `service`, `team`, `severity`, `region` | `summary`, `description`, `runbook_url` |

A helpful rule of thumb: labels answer "what is this alert and which policy applies to it?"; annotations answer "what is happening and what should the recipient inspect or do?"

## 2. How Labels Affect Alert Identity

### Label sets define an alert instance

An alert instance is identified by its label set, including the alert name and all remaining labels. When a label changes, the fingerprint changes. This can cause Prometheus and Alertmanager to treat the alert as a separate instance even when the underlying issue is the same.

For example, if you put a metric value in a label:

~~~yaml
labels:
  severity: warning
  current_error_ratio: "{{ $value }}"
~~~

Suppose the value changes from `0.051` to `0.054`. The label changes with the value, so the fingerprint changes too. Instead of updating one ongoing alert, the pipeline may see multiple alert instances. This disrupts grouping, deduplication, history, and notifications.

Put the current value in an annotation instead:

~~~yaml
annotations:
  current_error_ratio: "{{ $value }}"
~~~

When the metric fluctuates, the annotation content updates without creating a new alert identity solely because the measured value changed.

### Labels should have low cardinality and operational meaning

A well-chosen label typically has:

- A bounded or controlled set of values.
- Clear meaning for routing, ownership, grouping, or analysis.
- A stable value throughout the alert instance's lifecycle.
- No personal data, secrets, or per-request identifiers.

Sensible labels usually include `service`, `environment`, `region`, `team`, `severity`, `cluster`, or a standardized `operation`. Avoid adding request IDs, trace IDs, user IDs, emails, timestamps, exception messages, or metric values to alert labels.

High cardinality increases the number of series and alert instances, consuming resources and complicating management. Per-request details belong in logs or traces, where they can be searched without turning each request into an alert identity.

### Do not turn every attribute into a label

An attribute should only be a label if it helps the system classify alerts or enforce policies. If information only helps explain the issue to responders, place it in an annotation.

Examples:

| Information | Where should it go? | Reason |
|---|---|---|
| `service = checkout` | Label | Routes to the owning team |
| `severity = page` | Label | Selects receiver and escalation |
| `region = ap-southeast-1` | Label | Groups or routes by region |
| `error ratio = 7.2%` | Annotation | Value changes continuously |
| `runbook URL` | Annotation | Guidance content |
| `deployment version` | Depends on purpose | Label if routing/analyzing by stable version; annotation if providing context only |
| `request ID` | Should not be an alert label | Very high cardinality; use logs/traces |
| `customer email` | Do not put in alert metadata | Personal data; unnecessary for routing |

If an attribute is needed both for routing and display, use a standardized label for classification and an annotation for detailed explanation. Avoid copying dynamic values into labels solely for display.

## 3. Declaring Labels and Annotations in Prometheus Alerting Rules

An alerting rule typically consists of:

- `alert`: rule name.
- `expr`: PromQL expression generating alert instances.
- `for`: duration the condition must remain true before transitioning to `firing`.
- `labels`: labels added to or overriding those on the generated alert.
- `annotations`: descriptions attached to the alert.

Example:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum by (service, environment, region) (
            rate(http_requests_total{
              service="checkout",
              code=~"5.."
            }[5m])
          )
          /
          sum by (service, environment, region) (
            rate(http_requests_total{service="checkout"}[5m])
          ) > 0.05
        for: 5m
        labels:
          severity: page
          team: commerce
          service: checkout
          environment: production
        annotations:
          summary: "Checkout error ratio is above 5%"
          description: >-
            Error ratio is {{ $value | humanizePercentage }}
            in {{ $labels.region }} for the last 5 minutes.
            Check the checkout SLI dashboard and runbook.
          runbook_url: "https://runbooks.example.invalid/checkout/high-error-ratio"
~~~

Metric names and URLs in this example are illustrative. URLs using `.example.invalid` must be replaced with real runbook links before deployment.

In the example above:

- PromQL returns labels by `service`, `environment`, and `region`.
- The rule adds `severity` and `team` for routing.
- Annotations describe the condition with the measured value and affected region.
- `runbook_url` directs responders to remediation steps.

### Expression labels vs. rule-declared labels

PromQL returns a vector of samples and label sets. Labels from the expression result help identify each alert instance. The rule's `labels` section appends or overrides labels on the generated alert.

If an expression uses aggregation, labels omitted from the grouping clause are dropped. For instance, if you need alerts per region, you must preserve `region` in the expression output by grouping by `region`. You cannot restore regional information that was dropped during aggregation simply by adding a static label or annotation.

Avoid overwriting a critical dynamic label with a static value. If PromQL returns a dynamic `region` but the rule's `labels` sets `region` to a generic value, regional context is lost and routing/grouping break.

### Label values can be templated

Prometheus allows templating inside both `labels` and `annotations` of an alerting rule. However, because labels contribute to fingerprints, only template labels from stable classification attributes such as standardized `region` or `service`.

Example dynamic label from region:

~~~yaml
labels:
  region: "{{ $labels.region }}"
~~~

Example annotation using observed value:

~~~yaml
annotations:
  description: "Current value is {{ $value }}"
~~~

Do not use label templates to inject metric values, timestamps, or free-form error strings into an alert's identity.

## 4. Template Variables in Prometheus Alerting Rules

In alerting rule templates, common variables include:

| Variable | Meaning |
|---|---|
| `$labels` | Labels present on the expression's sample |
| `$externalLabels` | External labels configured in Prometheus |
| `$value` | Sample value from the expression triggering the alert |

Example:

~~~yaml
annotations:
  summary: "High latency for {{ $labels.service }}"
  description: >-
    p95 latency is {{ $value | humanizeDuration }} in
    {{ $labels.region }} on cluster {{ $externalLabels.cluster }}.
  dashboard_url: "https://grafana.example.invalid/d/service-overview"
~~~

Functions such as `humanize`, `humanizePercentage`, and `humanizeDuration` make values easier to read. Verify which functions are supported in your Prometheus version and ensure data types match.

### Distinguishing `$labels` from labels added by the rule

In alerting rule templates, `$labels` represents the sample's label set from the expression. Do not assume every label added in the rule's `labels` block is present in `$labels` when templates are rendered. If you need to display a static value added by the rule, write appropriate text directly in the annotation or verify behavior for your version and template context.

For example, `service` can be stated explicitly in the summary:

~~~yaml
labels:
  service: checkout
annotations:
  summary: "Checkout service has elevated errors"
  description: "Observed in {{ $labels.region }}."
~~~

Do not build templates that rely on a label absent from the expression. When a key is missing, the rendered output can be empty or unexpected.

### Avoiding overly long templates or missing fallbacks

Notifications should remain useful even if an optional label is absent. For critical fields like `service`, `team`, or `region`, standardize labels at the metric/rule level and verify with tests. Annotations should clearly handle missing values rather than rendering confusing sentences.

## 5. How Does Alertmanager Use Labels?

Prometheus sends alerts to Alertmanager along with their labels and annotations. Alertmanager applies its route tree, grouping, inhibition, and notification policies based on that metadata.

### Routing uses labels

Example route configuration:

~~~yaml
route:
  receiver: default-notifications
  group_by: ["alertname", "service", "environment"]
  routes:
    - matchers:
        - severity="page"
        - team="commerce"
      receiver: commerce-oncall
    - matchers:
        - severity="warning"
      receiver: team-chat
~~~

An alert with `severity=page` and `team=commerce` matches the corresponding route. Annotations like `summary` or `runbook_url` cannot be used in place of route matchers.

If you need to route by team, make `team` a stable label. Do not merely write "Owner: Commerce" in the description and expect Alertmanager to interpret it.

### Grouping uses labels

Alertmanager grouping bundles alerts sharing the same group key into one notification. The group key is configured via `group_by`, for example:

~~~yaml
route:
  group_by: ["alertname", "service", "environment", "region"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

Only labels included in `group_by` define the group. Annotations cannot serve as group keys. If `group_by` is too broad, alerts from different regions or services may merge and become hard to distinguish. If too narrow, notifications fragment into too many groups.

### Inhibition uses labels

Inhibition rules select source and target alerts using label matchers; the `equal` field specifies labels that must share identical values across both sides.

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="ServiceUnavailable"
    target_matchers:
      - severity="warning"
    equal:
      - service
      - environment
~~~

This example illustrates suppressing certain warnings for the same `service`/`environment` while a `ServiceUnavailable` source alert is firing. Production configurations need narrower conditions so independent warnings or critical security/data alerts are not suppressed.

Do not use annotations to define inhibition relationships. If a relationship depends on `service` or `environment`, those values must exist as labels.

## 6. Alertmanager Notification Templates

When Alertmanager sends a notification, templates can access fields on the notification data object. Common fields include:

| Field | Meaning |
|---|---|
| `.Status` | `firing` or `resolved` for the group notification |
| `.Receiver` | Name of the active receiver |
| `.GroupLabels` | Labels used to define the group |
| `.CommonLabels` | Labels sharing the same name and value across all alerts in the group |
| `.CommonAnnotations` | Annotations sharing the same name and value across all alerts in the group |
| `.Alerts` | List of alerts in the group |
| `.ExternalURL` | Alertmanager URL |

### `CommonLabels` and `CommonAnnotations` do not contain every field

If a group contains two alerts for the same service in different regions, `service` will appear in `CommonLabels`, whereas `region` will not. Similarly, if two alerts have different summaries, `summary` will not appear in `CommonAnnotations`.

Do not assume `.CommonLabels` or `.CommonAnnotations` contain all data for an arbitrary alert. When displaying per-alert details, iterate over `.Alerts` and read each element's labels and annotations.

### Example notification template

~~~gotemplate
{{ define "alert.title" -}}
[{{ .Status | toUpper }}] {{ .CommonLabels.alertname }}
{{- end }}

{{ define "alert.message" -}}
Receiver: {{ .Receiver }}
Group:
{{ range .GroupLabels.SortedPairs -}}
- {{ .Name }}: {{ .Value }}
{{ end }}

Common labels:
{{ range .CommonLabels.SortedPairs -}}
- {{ .Name }}: {{ .Value }}
{{ end }}

Alerts:
{{ range .Alerts -}}
- Name: {{ .Labels.alertname }}
  Service: {{ .Labels.service }}
  Severity: {{ .Labels.severity }}
  Summary: {{ .Annotations.summary }}
  Description: {{ .Annotations.description }}
  Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{- end }}
~~~

This is an illustrative Go-style Alertmanager template. When deploying in a live environment, check template syntax and function names for your version. Some fields may be absent; templates should handle empty values gracefully and avoid assuming all alerts share identical annotations.

### Using `CommonAnnotations` only when content is truly shared

A notification can display a common summary if every alert in the group shares the same summary:

~~~gotemplate
{{ with .CommonAnnotations.summary }}
Summary: {{ . }}
{{ else }}
Summary: {{ len .Alerts }} alerts in this group; see individual alert details below.
{{ end }}
~~~

If there is no common summary, display each alert or a safe aggregate message. Do not grab the first alert's annotation and present it as if it applied to the entire group.

### Making notifications actionable

A good notification should include:

1. Alert name and `firing`/`resolved` status.
2. Service, environment, severity, and impact scope.
3. Readable summary.
4. Description with values, thresholds, and observation window.
5. Runbook/dashboard links.
6. First action or owner.

Labels enable the pipeline to pick the right receiver; annotations help recipients understand the situation. Both types of metadata complement each other.

## 7. Designing Naming Conventions for Labels and Annotations

### Standardizing labels

A typical label schema for the module might include:

| Label | Example values | Purpose |
|---|---|---|
| `severity` | `page`, `warning`, `info` | Response level |
| `team` | `commerce`, `platform`, `data` | Owner and routing |
| `service` | `checkout`, `catalog`, `orders` | Affected service |
| `environment` | `production`, `staging` | Environment scope |
| `region` | `ap-southeast-1`, `eu-west-1` | Regional scope |
| `cluster` | `prod-a`, `prod-b` | Infrastructure cluster if needed |
| `operation` | `place-order`, `search` | Meaningful user journey |

Choose consistent enums and casing. Do not let the same team appear under inconsistent values like `commerce`, `CommerceTeam`, and `team-commerce`. If the `team` label varies, routing and ownership break down.

Do not attach a label merely because it exists on the underlying metric. Verify whether the label is actually needed for identity or policy.

### Standardizing annotation keys

Commonly useful annotation keys:

- `summary`: one short sentence describing the symptom.
- `description`: details, current value, and scope.
- `runbook_url`: remediation instructions.
- `dashboard_url`: SLI or service dashboard.
- `action`: first step to execute.
- `impact`: description of verified user impact.

Key names can follow your organization's conventions, but keep them consistent so notification templates do not have to handle multiple variants.

### Content to avoid

Do not put the following into labels or annotations:

- Passwords, tokens, API keys, or secrets.
- Unnecessary personal data.
- Raw log snippets that may contain sensitive data.
- URLs with query parameters containing credentials.
- Long stack traces that make notifications hard to read.
- Request IDs or trace IDs in label sets.

For detailed investigation, include a link to access-controlled logs/traces and show only safe correlation IDs in annotations.

## 8. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Putting `current value` in a label | Fingerprint changes with metric; creates new alert instances | Move value to an annotation |
| Putting `team` in an annotation | Routes cannot match on team | Promote `team` to a label |
| Using runbook URL as a label | Unhelpful for identity; destabilizes metadata | Use a `runbook_url` annotation |
| Grouping by `summary` | Impossible because grouping operates on labels | Choose appropriate `group_by` labels |
| Using annotations for inhibition | Matchers do not evaluate annotations | Promote classification attribute to a label |
| Grouping too broadly | Alerts across distinct regions/services merge | Add meaningful labels to `group_by` |
| Grouping too narrowly | Many small fragmented notifications | Trim group key to shared attributes |
| Using request ID as a label | Cardinality explodes | Keep in logs/traces |
| Treating `CommonAnnotations` as per-alert annotations | Content vanishes when alerts in a group differ | Iterate over `.Alerts` |
| Template assumes label always exists | Blank fields or template errors in notifications | Standardize labels and handle missing values |
| Overly long description | Responders struggle to find the first action | Short summary, structured description, link to details |

## 9. Complete Example: Rule, Route, and Notification

The following example combines labels for routing with annotations for content:

~~~yaml
# Prometheus alerting rule
groups:
  - name: payment-slo
    rules:
      - alert: PaymentSuccessRatioLow
        expr: |
          payment:transaction_success_ratio:5m < 0.995
        for: 3m
        labels:
          severity: page
          team: payments
          service: payment-api
          environment: production
        annotations:
          summary: "Payment transaction success ratio is below target"
          description: >-
            Success ratio is {{ $value | humanizePercentage }}.
            Review the payment SLI dashboard and recent dependency errors.
          runbook_url: "https://runbooks.example.invalid/payment/success-ratio"
          dashboard_url: "https://grafana.example.invalid/d/payment-sli"
~~~

~~~yaml
# Alertmanager route
route:
  receiver: default-notifications
  group_by: ["alertname", "service", "environment"]
  routes:
    - matchers:
        - severity="page"
        - team="payments"
      receiver: payments-oncall
    - matchers:
        - severity="warning"
      receiver: engineering-chat
~~~

In this configuration:

- `severity` and `team` determine routing.
- `service` and `environment` form the group key.
- `summary`, `description`, `runbook_url`, and `dashboard_url` provide context.
- Current SLI value lives in the `description` annotation and does not alter the fingerprint.
- If routing by region is required, preserve `region` in alert labels and add corresponding matchers/`group_by` keys.

Recording rule names, receivers, and URLs are illustrative. Before deploying, verify actual metric names, semantics, labels, endpoints, and access permissions.

## 10. Testing Labels, Annotations, and Templates

### Checking Prometheus rules

Use `promtool` to validate rule file syntax:

~~~bash
promtool check rules alerts.yml
~~~

This command catches syntax and some structural errors. It does not prove that alerts capture real impact, labels match routing, or notification templates render as expected.

### Checking Alertmanager configuration

Use `amtool` to validate Alertmanager configuration for your deployed version:

~~~bash
amtool check-config alertmanager.yml
~~~

Then test routes and templates using a test environment or appropriate preview tools. Do not rely solely on YAML parsing cleanly.

### Test matrix

| Scenario | What to verify | Expected outcome |
|---|---|---|
| Labels `severity=page`, `team=payments` | Route matching | Reaches `payments-oncall` |
| Only annotation current value changes | Fingerprint | Alert identity stays unchanged when only annotations change |
| `region` label changes | Alert identity and group | Instance/group changes per designed semantics |
| Same group, differing summaries | `CommonAnnotations` | Summary is not falsely shown as shared content |
| Alert missing `runbook_url` | Notification template | Template shows a fallback or controlled blank field |
| Alerts with different regions | Grouping | Group key merges or separates regions as intended |
| Source and target alerts on same service | Inhibition | Only target alerts matching the matcher are suppressed |
| `request_id` label appears | Schema review | Flagged as an improper label |
| Template uses `$labels.region` while vector lacks `region` | Rule/template test | Test catches missing content or rule is corrected |
| Alert transitions to resolved | Notification | Resolved state renders accurately |

### Testing notification content with multi-alert groups

Construct a test group containing at least two alerts:

- Same `service`/`team`/`severity` but different `region`.
- Same group key but different `summary`.
- One alert with a runbook URL and one without.

Verify that `CommonLabels` and `CommonAnnotations` display only values genuinely shared across all alerts, while `.Alerts` preserves per-alert details. This prevents notifications from attributing one alert's runbook or impact to an entire group.

## 11. Checklist Before Promoting Rules to Production

- [ ] Labels contain only classification attributes required for identity, routing, grouping, or inhibition.
- [ ] No metric values, timestamps, request IDs, trace IDs, or personal data appear in labels.
- [ ] `team`, `severity`, `service`, `environment`, and `region` follow unified conventions.
- [ ] Labels needed for routing/grouping survive PromQL aggregation.
- [ ] Annotations include concise `summary`, helpful `description`, and valid runbook/dashboard links.
- [ ] Template variables match their evaluation context and handle missing labels gracefully.
- [ ] Notification templates do not assume `CommonAnnotations` contains every annotation.
- [ ] Alertmanager route matchers evaluate labels, not annotation text.
- [ ] `group_by` and inhibition use only meaningful labels.
- [ ] Tested multi-alert groups with differing annotations.
- [ ] Ran `promtool check rules` and validated Alertmanager config.
- [ ] Previewed both firing and resolved notifications in a test environment.

## 12. Practice Exercise

You are given an API latency alert with the following initial metadata:

~~~yaml
labels:
  severity: warning
  current_p95: "1.2s"
  service: catalog
  owner_text: "Catalog team"
  request_id: "req-8f23..."

annotations:
  region: "ap-southeast-1"
  message: "Latency is high"
~~~

Redesign it:

1. Move attributes needed for routing or grouping into appropriate labels.
2. Move the p95 value, summary, and runbook link into annotations.
3. Remove `request_id` from the label set and explain how to query logs/traces using a correlation ID.
4. Write a Prometheus alert rule with `service`, `team`, `environment`, `region`, and `severity`.
5. Write a `description` annotation using `$value` and the `region` label.
6. Design the Alertmanager route and `group_by`.
7. Write a notification template displaying `CommonLabels` and each alert in `.Alerts`.
8. Test the case where two alerts share a group but differ in `region` or runbook URL.

Ask another engineer to read the rendered notification. Can they identify the service, severity, scope, symptom, and next step without guessing? If not, refine the labels or annotations accordingly.

Labels and annotations together make an alert useful, yet they serve two distinct functions. Labels maintain stable identity and policy enforcement; annotations carry explanatory details that change with observed values. When separated cleanly, Prometheus preserves consistent alert identities, Alertmanager routes and groups accurately, and responders receive clear, actionable notifications.
