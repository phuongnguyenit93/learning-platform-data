# Distinguishing Identifying Labels from Display Annotations

An alert typically carries both information used for routing and information that helps on-call responders understand the incident. These two types of information serve different roles. **Labels** form the alert's identity and are used for route matching, grouping, inhibition, or silences. **Annotations** describe the meaning, observed values, and remediation steps for display in notifications. Putting continuously changing data into labels can cause a single incident to repeatedly turn into new alerts, breaking grouping, silences, and deduplication.

In **DEVOPS_ALERTING_STRATEGY**, alert identity must remain stable enough for the system to manage its lifecycle and route it to the right on-call team. Annotations need to be rich in context so recipients know what is happening, the severity of impact, and where to start. This lesson explains the difference between the two, how to choose appropriate fields, and how to test them in Prometheus and Alertmanager.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how labels participate in alert identity while annotations provide descriptive content.
2. Recognize that changing a label can generate a new fingerprint and cause the old alert to be treated as ended.
3. Choose stable, cardinality-controlled labels for routing, grouping, inhibition, and silences.
4. Place dynamic values, descriptions, dashboard links, and runbooks into annotations.
5. Write Prometheus alert rules with appropriate labels and annotations.
6. Test behavior when labels change, annotations change, and alerts are sent through Alertmanager.

## 1. Two Distinct Roles

An alert can be thought of as having two layers of information:

| Component | Role | Example |
|---|---|---|
| **Labels** | Identify the alert and provide attributes for system matching, grouping, routing, or applying silences/inhibition | `alertname`, `service`, `environment`, `team`, `severity`, `region` |
| **Annotations** | Explain the alert for humans or notification presentation systems | `summary`, `description`, `runbook_url`, `dashboard_url`, measured value at evaluation time |

Labels should answer: "What type of alert is this, which service/environment does it belong to, and who is responsible?" Annotations should answer: "What is happening, what are the current numbers, and what should the recipient inspect or do?"

For example, an alert for a high error ratio might look like:

```yaml
labels:
  alertname: ServiceErrorRatioHigh
  service: checkout
  environment: production
  team: commerce-platform
  severity: page

annotations:
  summary: "Checkout error request ratio is rising"
  description: "Current error ratio is {{ $value | humanizePercentage }} over the evaluation window."
  runbook_url: "https://runbooks.example/checkout/errors"
```

In this example, labels identify the alert type and routing attributes. Annotations present the symptom, observed value, and guidance documentation. The URL here is only an example; in deployment, replace it with the organization's actual link.

## 2. Labels Contribute to Alert Identity

In Prometheus, an alert instance is identified by the alert name together with its label set. Alertmanager also uses the label set to compute the alert's fingerprint. Therefore, if a label changes, the system may treat it as a different alert instance.

Suppose a rule generates an alert with these labels:

```yaml
labels:
  service: checkout
  environment: production
  severity: page
```

If `severity` changes from `page` to `ticket`, the label set changes and the fingerprint changes as well. The alert instance carrying the old labels may be considered resolved when it is no longer sent to Alertmanager, and a new instance with the new labels appears. This can trigger additional notifications and cause existing silences or groupings to stop matching as intended.

Conversely, if only annotation content such as `description` or `runbook_url` changes, the alert identity does not change. The alert remains the same instance because the label set is unchanged. Alertmanager can update notification content according to configured resend or group-update behavior; changing an annotation does not by itself generate a new fingerprint.

### Example of Identity Change

Suppose a rule has `service="checkout"` and `severity="page"`.

| Evaluation | Labels | Annotations | Identity Result |
|---|---|---|---|
| T1 | `service=checkout`, `severity=page` | `description=error ratio 4%` | Alert instance A |
| T2 | `service=checkout`, `severity=page` | `description=error ratio 6%` | Still alert instance A |
| T3 | `service=checkout`, `severity=ticket` | `description=error ratio 6%` | Different label set; may become alert instance B |

Measured values like 4% or 6% belong in annotations. Putting that value in a label means every metric fluctuation can create a new identity, causing alerts to constantly replace each other instead of maintaining a clear lifecycle.

## 3. Choosing Stable Labels with Reasonable Cardinality

Labels should reflect attributes useful for handling alerts. Generally, they should have a finite domain, remain stable throughout the alert's lifecycle, and be meaningful for routing or analysis.

Commonly suitable labels include:

- `alertname`: unique, understandable name for the alert type.
- `service`: stable identifier of the service.
- `environment`: environment such as `production`, `staging`.
- `team`: owning or receiving team.
- `severity`: response level such as `page`, `ticket`, `warning` per organizational convention.
- `region` or `cluster`: governed region/cluster values, when scope-based investigation or routing is needed.
- `operation`: standardized operation name, if each operation has a distinct alert policy.

Avoid using values that vary per evaluation or per request as labels:

- Continuous measurements like current latency, error ratio, or CPU percentage.
- Timestamps, incident start times, or current retry counts.
- `request_id`, `trace_id`, `user_id`, email, or session ID.
- Free-form error messages, URLs containing dynamic IDs, or descriptions changing per evaluation.
- Ephemeral pod/container IDs when instance replacement should not create a new alert identity.

These values can be helpful during investigation, but belong in annotations or log/trace queries. Putting them in labels increases cardinality, creates many alert instances, reduces grouping effectiveness, and makes silences difficult to apply reliably.

### When Should Region or Instance Be Kept in Labels?

Not every partitioning label is wrong. If each region has its own SLO or routes to a separate on-call team, `region` can be a reasonable part of identity. If separate alerts are needed per shard with a stable lifecycle, a shard label can also be appropriate.

Consider three questions:

1. Does the on-call responder need to receive and handle alerts separately for each value?
2. Is the value stable and drawn from a controlled finite set?
3. Will including it in identity cause the number of alerts to grow unmanageably?

If the answer to the first question is no, keep the attribute in investigation data or annotations and keep alert identity at the service/workload level.

## 4. Using Annotations for Dynamic Content and Guidance

Annotations are meant for descriptive information that can change without altering alert identity. A useful annotation should be concise, contextual, and help the recipient start taking action.

Commonly used fields:

| Annotation | Recommended Content |
|---|---|
| `summary` | Primary symptom, service, and easily recognizable scope |
| `description` | Current value, threshold, window, timing, or observed impact |
| `runbook_url` | Guide for verification, mitigation, and recovery |
| `dashboard_url` | Dashboard related to SLIs/SLOs and telemetry |
| `query_url` | Query link or investigation page if supported by the system |
| `impact` | Brief description of the functionality or user group potentially affected |

Prometheus template example:

```yaml
annotations:
  summary: "{{ $labels.service }} has a high error ratio"
  description: >-
    Error ratio is {{ $value | humanizePercentage }}.
    Environment: {{ $labels.environment }}.
    Check the SLO dashboard and related dependencies.
  runbook_url: "https://runbooks.example/services/checkout/error-ratio"
  dashboard_url: "https://monitoring.example/d/checkout-slo"
```

`$labels` provides the labels of the time series firing the rule; `$value` is the expression value at evaluation time. These dynamic values belong in annotations so responders see live metrics without creating a new identity whenever the value changes.

Never put secrets, tokens, personal data, or sensitive content into annotations. Notifications may be sent to multiple channels and stored in ticketing/chat systems; display only the information necessary for remediation.

## 5. Prometheus Alert Rule: Labels for Routing, Annotations for Description

The following example illustrates a high error ratio alert:

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum by (service, environment) (
            rate(http_server_requests_total{
              service="checkout",
              environment="production",
              outcome="bad"
            }[5m])
          )
          /
          sum by (service, environment) (
            rate(http_server_requests_total{
              service="checkout",
              environment="production"
            }[5m])
          ) > 0.02
        for: 3m
        labels:
          team: commerce-platform
          severity: page
          service: checkout
          environment: production
        annotations:
          summary: "Checkout error ratio exceeds 2%"
          description: >-
            Current error ratio is {{ $value | humanizePercentage }}
            over a 5-minute window and has persisted for at least 3 minutes.
          runbook_url: "https://runbooks.example/checkout/errors"
```

The `team`, `severity`, `service`, and `environment` labels are stable attributes for routing and grouping. `summary`, `description`, and `runbook_url` help recipients understand and handle the alert. In actual configurations, verify metrics, labels, thresholds, and links against the service catalog and SLO policy.

### Do Not Attach `$value` to a Label

An approach to avoid:

```yaml
labels:
  service: checkout
  current_error_ratio: "{{ $value }}"
```

When the error ratio changes, the `current_error_ratio` label changes with it. Prometheus/Alertmanager may treat every value as a different alert identity. The result can be a stream of continuously appearing new alerts, repeated notifications, and broken silences.

Move this value into annotations instead:

```yaml
annotations:
  current_error_ratio: "{{ $value }}"
```

## 6. Labels Impact Routing, Grouping, Inhibition, and Silences

Labels are not just for display. Alertmanager uses them to decide where an alert goes and which other alerts it is processed with.

### Routing

Routes typically match labels such as `team`, `service`, `environment`, or `severity`. Example:

```yaml
route:
  receiver: default-notifications
  routes:
    - matchers:
        - team="commerce-platform"
        - severity="page"
      receiver: commerce-oncall
```

The `summary` annotation is not a suitable field for routing. Summary text can be edited or contain dynamic values; routing should rely on standardized labels.

### Grouping

Alertmanager can group alerts sharing the same values for labels listed in `group_by` into one notification group. Example:

```yaml
route:
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

If an unstable label is added to identity, alerts can be split into multiple instances or multiple groups. Choose `group_by` according to remediation context: grouping by service may be appropriate when multiple replicas hit the same issue; grouping by region may be necessary if each region requires independent action.

### Inhibition

Inhibition uses matchers on labels of a source alert and a target alert. For example, a service outage alert can suppress dependency alerts within the same service/environment. Labels used in matchers must be consistent across both alert types. Annotations are not suitable keys for defining inhibition relationships.

### Silences

Silences use label matchers to select alerts whose notifications should be paused. If labels change continuously or contain dynamic values, silences may stop matching new alerts. When creating maintenance silences, choose stable labels such as `service`, `environment`, `cluster`, or `alertname` within the approved scope.

## 7. External Labels and Labels Added at Different Layers

In Prometheus, labels can come from time series in the expression, the `labels` block of the alerting rule, and external labels configured on Prometheus. Understand their origin and precedence in your deployment to avoid collisions or unintended overrides.

External labels are typically used to identify the Prometheus source or monitoring cluster, such as `cluster`, `replica`, or `monitor`. They are helpful when sending alerts from multiple Prometheus servers to a single Alertmanager or federated system. Choose meaningful, stable names; avoid adding continuously changing information.

Do not assume every label in a metric needs to appear on the alert. A PromQL expression may return multiple dimensions such as `instance`, `pod`, `path`, or `method`. If you do not need to handle each series individually, aggregate in the expression to retain only the labels actually needed for alert identity. Retaining a dynamic label can turn a single service-level incident into hundreds of alert instances.

## 8. Designing a Consistent Schema for Labels and Annotations

A module or organization should standardize naming conventions and meanings so rules from multiple teams can be routed and presented consistently.

Example minimal schema:

| Field | Type | Convention |
|---|---|---|
| `alertname` | Label | PascalCase or unified convention; describes the detected condition |
| `service` | Label | Stable service ID from the service catalog |
| `team` | Label | Standardized team/route owner name |
| `environment` | Label | Finite set of values such as production, staging |
| `severity` | Label | Defined set of values tied to response policies |
| `region` | Conditional label | Retain only when regional handling or regional SLOs are needed |
| `summary` | Annotation | One sentence stating the primary symptom |
| `description` | Annotation | Value, threshold, window, and impact to know |
| `runbook_url` | Annotation | Maintained runbook link |
| `dashboard_url` | Annotation | Relevant dashboard link |

Avoid using multiple different names for the same meaning, such as `owner`, `team`, and `squad` across different rules if all mean the alert-receiving team. Likewise, do not use the same label name for different concepts. Consistent conventions keep routing, silences, grouping, and reporting working reliably.

## 9. Common Mistakes

| Design Mistake | Consequence | Fix |
|---|---|---|
| Putting `$value` in a label | Changing values create new identities | Move measured values to annotations |
| Putting timestamp or request ID in a label | Cardinality and alert count spike | Use annotations or look up logs/traces |
| Putting free-form descriptions in a label | Hard to route, hard to silence, and prone to change | Use standardized labels; keep descriptions in annotations |
| Routing on annotations | Routes lack stable matching keys | Use labels like `team`, `service`, `severity` |
| Putting runbook URL in a label | Link updates change alert identity | Use `runbook_url` in annotations |
| Keeping all labels from PromQL output | One incident spawns unnecessary per-pod/per-instance alerts | Aggregate expressions and retain useful dimensions |
| Dynamically changing severity from values | Old/new alerts may appear as labels change | Choose severity per rule or static tiered rules |
| Grouping by too many labels | Notifications split up, making it hard to see the same incident | Choose `group_by` based on remediation action |

## 10. Alert Identity Verification Process

Before promoting a rule to production, check in order:

1. List the final labels the alert will emit, including labels from the expression and rule.
2. Mark which labels are used for routing, grouping, inhibition, or silences.
3. Confirm label values are stable, bounded, and contain no per-request identifying data.
4. Check that annotations include necessary summary, description, runbook, and dashboard links.
5. Vary measured values in test data; confirm the fingerprint does not change when only annotations change.
6. Intentionally change a label; confirm the system creates a new identity and handles the old alert as expected.
7. Verify silences and inhibition still match properly when alerts update or transition states.
8. Verify notification templates render annotations properly and do not expose sensitive information.

With Prometheus, `promtool check rules` validates rule syntax and `promtool test rules` unit-tests evaluation results against test fixtures. These commands do not replace testing fingerprints, routing, and notifications in Alertmanager; test the integrated delivery path in an appropriate environment.

## 11. Example: Testing Label and Annotation Changes

Suppose the `CheckoutErrorRatioHigh` alert is firing with labels:

```yaml
alertname: CheckoutErrorRatioHigh
service: checkout
environment: production
team: commerce-platform
severity: page
```

Perform three checks:

| Change | Identity Expectation | What to Verify |
|---|---|---|
| `description` changes from 3% to 5% | Unchanged | Alert keeps the same fingerprint; notifications update per send configuration |
| `runbook_url` updated to a new URL | Unchanged | Responders see the new link in subsequent notifications |
| `severity` changes from `page` to `ticket` | Changed | Old alert is handled as the old instance; new instance routes per new severity |

Severity changes should be designed intentionally, such as transitioning between defined rules or policies. Do not use a single expression to derive the `severity` label from a continuous metric value. If multiple severity tiers are needed, create separate rules with static conditions and labels so each alert type's lifecycle remains predictable.

## 12. Pre-Release Checklist for Alert Rules

- [ ] `alertname`, `service`, `team`, `environment`, and `severity` follow clear conventions.
- [ ] Labels contain only attributes needed for identity, routing, or grouping.
- [ ] No `$value`, timestamps, request IDs, user IDs, or free-form error text appear in labels.
- [ ] Dimensions like `region`, `cluster`, and `operation` are kept only when separate handling is needed.
- [ ] Summary, description, runbook, and dashboard are placed in annotations.
- [ ] Annotation templates provide useful context and contain no sensitive data.
- [ ] Routes, `group_by`, inhibition matchers, and silence matchers use the right standard labels.
- [ ] Fingerprint behavior has been tested when labels change and when annotations change.
- [ ] Prometheus rules have been tested and notifications verified through Alertmanager.
- [ ] An owner is assigned to maintain the schema and keep runbook/dashboard links updated.

## Conclusion

Labels identify the alert instance and provide keys for routing, grouping, inhibition, and silences. Therefore, they must be stable, have controlled cardinality, and reflect attributes genuinely needed for handling. Annotations carry descriptive content such as current values, symptoms, impact, and runbook links; they can change without altering alert identity. Properly separating these two roles gives alerts a predictable lifecycle, avoids duplicate notifications, and delivers sufficient context to the right on-call team.
