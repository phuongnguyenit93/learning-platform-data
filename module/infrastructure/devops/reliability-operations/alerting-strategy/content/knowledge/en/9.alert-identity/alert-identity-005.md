# Choosing the Label Set That Defines an Alert Instance

A single rule can detect the same condition across multiple services, regions, or instances. The system needs to know whether each result is a separate alert instance or part of the same issue. The label set determines the identity of each alert instance. Choosing the right labels keeps firing/resolved states stable, routes accurately, and reduces duplicate notifications; missing or overly granular labels can mistakenly merge distinct problems or spawn too many individual alerts.

In **DEVOPS_ALERTING_STRATEGY**, alert identity must reflect the scope an on-call responder needs to recognize and act upon. This lesson explains how alert identity is formed, how to select labels from query expressions and rules, how to distinguish identity from grouping/deduplication/inhibition, how to handle dynamic labels, and how to test behavior when label sets change.

## 1. Alert Instances and Label Sets

An alert rule does not necessarily produce a single alert. When an expression returns multiple time series, each result can become a separate alert instance. For example, a rule checking error rates by service and region can generate one alert for each service/region pair breaching the threshold.

In Prometheus, an alert instance is identified by its label set. The label set typically includes:

- **alertname:** the alerting rule's name, automatically added by Prometheus.
- Remaining labels from the time series returned by the expression.
- Labels declared in the alert rule's `labels` block; these can add to or override same-named labels from the expression.
- External labels added when alerts are sent to Alertmanager, if configured and not dropped or replaced.

Annotations such as summary, description, and runbook URL provide context for recipients but do not participate in alert instance identity.

The identity flow can be visualized as follows:

~~~mermaid
flowchart TD
    A[PromQL expression] --> B[Vector result labels]
    B --> C[Add alertname and rule labels]
    C --> D[Final alert label set]
    D --> E[Alert fingerprint]
    E --> F[Alertmanager]
    F --> G[Group notifications]
    F --> H[Deduplicate notifications]
    F --> I[Apply inhibition and routing]
~~~

A fingerprint is a value computed from the label set to identify an alert. Operators should design and test the labels that generate the fingerprint rather than manually crafting or storing fingerprints with a custom formula. When a label or label value changes, the label set changes and the alert is treated as a different instance.

### Simple Example

Suppose a rule returns two results:

| alertname | service | environment | region | severity |
|---|---|---|---|---|
| HighErrorRate | checkout | production | ap-southeast-1 | page |
| HighErrorRate | catalog | production | ap-southeast-1 | page |

The two rows have different label sets because `service` differs, so they are two alert instances. If the same service fires alerts in two regions, the `region` label distinguishes the two instances when each region may require separate investigation or mitigation.

## 2. Choosing Labels by Actionable Scope

The most important question when choosing labels is: which cases must responders distinguish in order to take the right action? Every label retained in alert identity should have a concrete operational reason.

| Label | When to Use | Question It Helps Answer |
|---|---|---|
| service | Alert is tied to a specific service or workload | Which service is having an issue? |
| environment | Need to separate production, staging, and other environments | Which environment is the incident occurring in? |
| region or cluster | Regional/cluster scope may change remediation | Which infrastructure scope is affected? |
| team | Need to identify the owning team and route alerts | Who is responsible for responding? |
| severity | Response level varies by alert type | Does this need a page, a ticket, or just logging? |
| route or operation | User journeys have distinct owners or SLOs | Which API or business operation is affected? |
| instance or pod | Instance-level incident requires targeted investigation | Which machine or pod shows the symptom? |
| alertname | Distinguish the type of condition detected | Which symptom occurred? |

Not every alert needs every label. A service-level SLO alert may only need `alertname`, `service`, `environment`, `region`, `team`, and `severity`. A hung-process alert may also need `instance` or `pod` so responders can locate the exact workload.

Keep labels at a level sufficient to determine actionable scope. If responders always handle errors per service, there is no need to create an alert identity per request or per container. If a region can fail independently and must route to a different team, `region` is a useful distinguishing dimension.

### Choosing Labels by Examining Action Questions

Before adding a label, ask yourself:

1. If this label's value differs, must the responder take a different action?
2. Does the label have stable, finite, or controlled values?
3. Is the label needed for routing, grouping, inhibition, dashboards, or traceability?
4. If the label is omitted, would distinct cases be merged into one hard-to-handle alert?
5. If the label is retained, will it create too many alert instances or notification groups?

If no operational decision changes when the label's value differs, that label may not belong in identity. Information meant solely for description or detailed investigation usually belongs in annotations, logs, or traces.

## 3. Labels from Expressions vs. Labels from Alert Rules

The final label set is formed from query results combined with labels configured in the alert rule. Distinguish these two sources to avoid accidentally overwriting labels or altering identity.

PromQL example producing one result per `service`, `environment`, and `region`:

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{
    code=~"5..",
    environment="production"
  }[5m])
)
/
sum by (service, environment, region) (
  rate(http_requests_total{
    environment="production"
  }[5m])
) > 0.05
~~~

If the expression returns a result for `checkout` in `ap-southeast-1`, the vector's labels contain `service`, `environment`, and `region`. The alert rule can add owner and severity:

~~~yaml
groups:
  - name: service-error-alerts
    rules:
      - alert: HighErrorRate
        expr: |
          (
            sum by (service, environment, region) (
              rate(http_requests_total{
                code=~"5..", environment="production"
              }[5m])
            )
            /
            sum by (service, environment, region) (
              rate(http_requests_total{
                environment="production"
              }[5m])
            )
          ) > 0.05
        for: 5m
        labels:
          team: commerce-platform
          severity: page
        annotations:
          summary: "High error rate on {{ $labels.service }}"
          description: "5xx errors exceeded 5% in {{ $labels.region }}."
          runbook_url: "https://runbooks.example/services/http-errors"
~~~

In this example:

- `service`, `environment`, and `region` come from the expression result.
- `team` and `severity` come from the rule.
- `alertname` comes from the alert rule name.
- `summary`, `description`, and `runbook_url` are annotations and do not participate in identity.

If a rule declares a label with the same name as a label in the expression, the rule's value can overwrite the expression's value. For example, if the expression returns multiple teams but the rule hardcodes `team: commerce-platform`, results can lose per-team distinction. Avoid overwriting labels that the expression uses to define alert scope.

### Routing Labels Are Also Part of Identity

Labels like `team` and `severity` are commonly used for routing. Because they are alert labels, changing their values also changes the label set and fingerprint. If a firing alert changes owner from `team-a` to `team-b`, the system may treat the old instance as resolved and create a new instance.

This can be desirable when ownership genuinely changes, but you must understand its impact on state, history, and notifications. Keep ownership stable in rules and manage ownership changes intentionally. If information is purely descriptive, place it in annotations instead of labels.

## 4. Keeping Identity Stable Across Evaluations

Alert rules are evaluated repeatedly. While a condition remains true, the same issue should produce the exact same label set on every evaluation. If labels change from run to run, the system may continuously create new alert instances.

Labels that should stay stable:

- Service names taken from a standard naming catalog.
- Environment from an agreed set of values.
- Region/cluster as stable infrastructure identifiers.
- Team as a clearly defined owner.
- Severity defined by the rule or categorized tier.
- Operation/route using standardized names without dynamic values.

Commonly unstable labels:

- Timestamps or current time.
- Current metric values such as `0.073` or `cpu=92.4`.
- Request ID, trace ID, session ID, or user ID.
- Exception text or error messages containing changing values.
- URLs/paths containing resource IDs, such as `/orders/12345`.
- Random strings generated on each evaluation.

Do not put measured values into labels if they change on each evaluation. Place those values in annotations so responders still see them without changing identity.

Approach to avoid:

~~~yaml
labels:
  severity: page
  current_error_ratio: "{{ $value }}"
  team: checkout
~~~

Every time the error ratio changes, `current_error_ratio` can change too, altering the label set and fingerprint. A better approach:

~~~yaml
labels:
  severity: page
  team: checkout
annotations:
  current_error_ratio: "{{ $value }}"
  summary: "High error rate on {{ $labels.service }}"
~~~

Annotations can change without creating a new alert identity. Notification content can still update according to Alertmanager's notification delivery policy.

## 5. Aggregation Determines the Number of Alert Instances

How you write aggregations in PromQL determines which labels remain in the result. Therefore, choosing `by` or `without` directly impacts alert identity and count.

If you want one alert per service and region:

~~~promql
sum by (service, environment, region) (
  rate(http_requests_total{code=~"5.."}[5m])
) > 10
~~~

If you want one alert per instance:

~~~promql
sum by (service, environment, instance) (
  rate(http_requests_total{code=~"5.."}[5m])
) > 10
~~~

If you drop all labels with an ungrouped aggregation without `by`, the result may collapse to a single series and one alert for the entire query scope. That can erase the `service` or `region` context responders need to act.

| Goal | Labels to Keep in Result | Outcome |
|---|---|---|
| Service-level alerting | `service`, `environment` | One alert per service/environment |
| Regional alerting | `service`, `environment`, `region` | One alert per service/environment/region |
| Per-instance alerting | `service`, `environment`, `instance` | One alert per instance |
| Per-route alerting | `service`, `route`, `environment` | One alert per operation/route |

Note that vector operations between two expressions have their own label-matching rules. If numerator and denominator are not aggregated to the same label set, division may fail to match or yield unexpected results. Inspect the vector result directly in Prometheus before putting an expression into an alert rule.

### Choosing Service Level vs. Instance Level

SLO alerts like error rate or latency are usually meaningful at the service/route/region level. A single instance can spike while overall service traffic remains well-served by other replicas. Service-level alerts assess overall user impact; instance-level alerts detect localized failures and aid diagnosis.

Both levels can coexist if they lead to different actions. For example, a service-level alert pages on-call when users are impacted; an instance alert files a ticket for the platform team when a pod keeps restarting while the service still has sufficient capacity.

## 6. Distinguishing Alert Identity from Grouping

Alert identity and notification grouping are two different concepts.

- **Identity** identifies each alert instance via its label set.
- **Grouping** bundles multiple alert instances into one notification group according to labels configured in Alertmanager.
- **Deduplication** prevents resending notifications for the same state/group via the notification log mechanism.
- **Inhibition** suppresses notifications for target alerts when a source alert is firing and label conditions match.
- **Routing** selects receivers based on labels and the route tree.

For example, three alert instances have the following labels:

| alertname | service | region | instance |
|---|---|---|---|
| HighCpu | checkout | ap-southeast-1 | pod-a |
| HighCpu | checkout | ap-southeast-1 | pod-b |
| HighCpu | checkout | ap-southeast-1 | pod-c |

If Alertmanager groups by `alertname`, `service`, and `region`, the three alerts remain three distinct identities yet can appear in the same notification group. Recipients can see a single aggregated notification listing all three member alerts.

Illustrative grouping configuration:

~~~yaml
route:
  receiver: default-notifications
  group_by: [alertname, service, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
~~~

You do not need to strip `instance` from identity just to reduce notification count. You can keep instance-level identity for investigation and group at the service/region level to reduce message volume. Conversely, if every instance requires a separate responder, overly broad grouping can make notifications hard to triage.

## 7. How Label Sets Affect Deduplication

Alertmanager receives alerts with their label sets and uses fingerprints to identify them. When an alert is re-sent across evaluation cycles, a stable identity lets the system recognize it as the same ongoing alert instance.

If labels change continuously—for example, by adding `current_value` or a timestamp—Alertmanager can receive many different fingerprints. This makes it difficult for the notification log to deduplicate and generates repeated notifications or unwanted resolved/firing transitions.

Distinguish two forms of duplication:

1. **Duplicate alert instance:** the exact same label set is re-sent; a stable fingerprint identifies the same instance.
2. **Multiple alert instances for the same problem:** for example, each pod generates a separate alert; grouping can bundle them into one notification, but they remain separate instances.

To address the second form, choose aggregation and `group_by` suited to how the on-call team consumes alerts. Do not alter identity by adding an arbitrary label or deleting an important diagnostic label without understanding the impact.

## 8. Label Sets in Inhibition

Inhibition uses a source alert to suppress notifications for target alerts when matcher conditions and `equal` labels align. The labels chosen for matching must represent the same incident scope.

For example, when `ServiceDown` is firing, you can inhibit `HighLatency` for the same `service`, `environment`, and `region`:

~~~yaml
inhibit_rules:
  - source_matchers:
      - alertname="ServiceDown"
    target_matchers:
      - alertname="HighLatency"
    equal:
      - service
      - environment
      - region
~~~

If `ServiceDown` fires in region A, it should only inhibit `HighLatency` in the same `service`, `environment`, and region A. Alerts in region B still notify normally.

Note that labels listed in `equal` must be present and have consistent values. In Alertmanager, if a label in `equal` is absent from both the source alert and target alert, the equality condition can still be satisfied. That can make inhibition broader than intended. Verify that required labels are present or add matchers ensuring source and target belong to the right scope.

Inhibition does not change the target alert's identity. The alert can still exist and fire; only its notifications are suppressed while the rule applies. Once the source alert resolves, the target alert can notify according to its current state.

## 9. Labels in Prometheus HA Environments

In a Prometheus HA setup, two replicas may evaluate the same alert rule and send the same alert to Alertmanager. If each replica attaches a distinct external label, such as `prometheus_replica: prom-a` and `prometheus_replica: prom-b`, the emitted label sets can differ. Alertmanager then sees two fingerprints instead of one identical alert.

The standard approach is to retain external labels identifying the cluster or region while dropping labels used solely to distinguish replicas before sending alerts to Alertmanager, using Prometheus alert relabeling. Keep labels that genuinely distinguish environments or data sources.

Conceptual example:

~~~yaml
global:
  external_labels:
    cluster: prod-ap-southeast-1
    prometheus_replica: prom-a

alerting:
  alert_relabel_configs:
    - action: labeldrop
      regex: prometheus_replica
~~~

This is an abbreviated configuration illustrating how to drop the replica label from outgoing alerts. In HA deployments, both replicas must have equivalent configurations differing only in the replica label value. Do not drop `cluster`, `environment`, or labels needed to distinguish independent sources; dropping too much can cause alerts from different clusters to collide under the same identity.

## 10. Naming Conventions and Cardinality Control

An operable label set needs consistent label names and a controlled set of values.

| Convention | Good Example | Example to Avoid |
|---|---|---|
| Service | `checkout`, `catalog-api` | `Checkout API Production Instance 4` |
| Environment | `production`, `staging` | `prod-new`, `prod-new2`, `live-final` |
| Region | `ap-southeast-1` | Free-form strings outside the catalog |
| Team | `commerce-platform` | Individual on-call names or personal emails |
| Route | `/orders/{order_id}` | `/orders/938472` |
| Severity | `page`, `ticket`, `info` | `high-now`, `urgent-new`, `almost-critical` |

Cardinality is the number of distinct label value combinations that can generate time series or alert instances. Any label with many values, when combined with other labels, can multiply the combination count rapidly. Labels like request ID, user ID, or dynamic URLs are generally unsuitable for alert identity.

Standardize labels at instrumentation or in recording rules. For routes, use normalized route templates instead of paths containing raw IDs. For teams, use team names from the owner catalog. For environment and region, use a unified value set.

Not every high-cardinality label is automatically wrong; some instance-level alerts require `instance` or `pod`. However, there must be an operational justification and lifecycle control over those values. If an alert instance changes on every request, it is usually unsuitable as an operational alert requiring on-call response.

## 11. Label Changes That Alter the Alert Lifecycle

Because the label set determines identity, changing labels can trigger state transitions:

| Change | Impact on Identity | Observable Behavior |
|---|---|---|
| Changing severity from `ticket` to `page` | Fingerprint changes | Old instance ends, new instance appears |
| Changing `team` during ownership transfer | Fingerprint changes | Resolve/firing events and new routing may occur |
| Adding `pod` to the expression | One service-level alert becomes many pod-level alerts | Instance count increases |
| Adding a timestamp to a label | Fingerprint changes on every evaluation | Alert churn and repeated notifications |
| Editing the `summary` annotation | Identity unchanged | Same alert instance, description content updates |
| Editing the `runbook` annotation | Identity unchanged | Same alert instance, guidance link updates |

Before changing labels in production rules, predict the count of new alert instances, how old alerts will resolve, and impacts on grouping/routing. If the change is intentional, document it in code review so on-call responders understand why resolved/firing transitions occur during cutover.

## 12. Process for Designing a Label Set for a New Alert

You can follow this process:

1. **Identify the unit of action:** Do responders act per service, route, region, cluster, or instance?
2. **Choose distinguishing dimensions:** Keep labels whose differing values lead to different actions or owners.
3. **Identify label sources:** Distinguish labels from vector results, rule-added labels, and external labels.
4. **Check for overrides:** Ensure rule labels do not overwrite essential distinguishing labels from the expression.
5. **Keep values stable:** Never put timestamps, measured values, request IDs, or dynamic data in labels.
6. **Verify identity:** Inspect the final label set and confirm alert instances stay stable across evaluations.
7. **Design grouping:** Choose `group_by` to bundle notifications the way the on-call team wants to receive them.
8. **Design inhibition:** Choose `equal` labels reflecting exact scope and test missing-label cases.
9. **Check HA:** Confirm replica external labels do not unintentionally create distinct fingerprints.
10. **Record evidence:** Save query results, sample label sets, routing, grouping, and test scenarios.

One alert condition may require more than one level of identity. For example, a service-level SLO alert for user impact and an instance-level CPU alert for infrastructure investigation. These two rules should have separate goals, labels, and severities rather than trying to force one label set to serve every kind of action.

## 13. Alert Identity Test Scenarios

Label set testing should verify both cases where identity stays unchanged and cases where identity changes intentionally.

| Scenario | Expected Outcome | What to Verify |
|---|---|---|
| Same condition, same label set across multiple evaluations | Same alert instance keeps firing | Stable fingerprint |
| Two different services breach threshold together | Two alert instances | `service` label is preserved |
| Same service across two regions | Two instances if regions require separate handling | `region` is not stripped by aggregation |
| Multiple pods fail together and grouped by service | Multiple identities inside one notification group | Grouping does not drop member alerts |
| Metric value changes while labels stay constant | Identity does not change | Dynamic value lives in annotation |
| Summary or runbook URL changes | Identity preserved | Annotations do not participate in fingerprint |
| Severity or team changes | New identity created per new label set | Resolve/firing and routing behave as expected |
| A required label is missing | Rule or quality check detects missing label | No out-of-scope inhibition/routing |
| Two Prometheus HA replicas send the same alert | Alert is deduplicated per HA config | Replica-specific label handled properly |
| Request ID label added | Test detects abnormal surge in alert instances | High-cardinality label removed from identity |

Use the Prometheus expression browser or alert rule testing tools to inspect vector results and labels. In a test environment, send sample alerts to Alertmanager to verify fingerprints, grouping, inhibition, and receivers. Record the full label set rather than only the alert name; identical alert names do not mean identical alert instances.

## 14. Pre-Production Checklist for Alerts

- [ ] Unit of action is defined: service, route, region, cluster, or instance.
- [ ] Sources of labels are clear: expression, rule, and external labels.
- [ ] Final label set retains dimensions needed to distinguish incidents.
- [ ] `alertname`, `service`, `environment`, `team`, and `severity` labels are standardized.
- [ ] Rule labels do not overwrite essential distinguishing labels from the expression.
- [ ] No timestamps, metric values, request IDs, user IDs, or dynamic paths are in labels.
- [ ] Label values stay stable across evaluations while the same issue persists.
- [ ] Alert identity is clearly distinguished from notification grouping, deduplication, inhibition, and routing.
- [ ] Grouping bundles notifications properly while preserving the list of alert instances.
- [ ] Inhibition uses sufficiently tight scope labels and missing-label cases have been tested.
- [ ] HA setup prevents replica labels from creating unintended separate identities.
- [ ] Label changes, annotation changes, firing/resolved transitions, and receivers have been tested.

A well-chosen label set produces the exact number of alert instances an operations team needs to handle. Labels must be sufficient to identify service, scope, and owner while staying stable across evaluations. By cleanly separating identity from grouping and inhibition, on-call teams receive concise notifications while preserving full traceability for each individual alert instance.
