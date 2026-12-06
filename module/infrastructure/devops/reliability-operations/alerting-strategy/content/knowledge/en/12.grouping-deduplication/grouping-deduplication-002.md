# Choosing Grouping Keys by Service, Region, and Failure Condition

When an incident causes multiple instances to fire alerts simultaneously, the on-call engineer usually needs one aggregated notification rather than dozens of nearly identical messages. However, grouping all alerts into an overly broad group can obscure which service or region is affected; splitting groups too finely generates too many notifications and increases noise. A grouping key must represent the exact scope that one person or one team can acknowledge and handle together.

In the **DEVOPS_ALERTING_STRATEGY** module, grouping reduces notification volume while preserving context on service health, SLOs, and user impact. This lesson guides you through choosing grouping keys by service, region, and failure condition; distinguishing Alertmanager grouping from PromQL aggregation and deduplication; designing group hierarchies; and testing to ensure aggregated notifications still lead to clear action.

## 1. What Problem Does Grouping Solve?

A shared-layer failure can produce multiple alert instances. For example, a service runs 40 pods and each pod fires a high CPU alert. If each alert is sent separately, the on-call engineer has to read 40 notifications to realize they may stem from a single traffic surge. Grouping combines matching alerts into one notification group, helping the recipient see the broader picture.

Grouping is helpful when multiple alerts:

- Belong to the same service or business flow.
- Occur within the same region or failure domain.
- Share the same symptom type or require the same action.
- Are handled by the same on-call team.
- Can be acknowledged and investigated in a single handoff.

Grouping should not erase information about member alerts. The on-call engineer still needs to see the affected service, region, failure type, and related instances if they are necessary for investigation.

A practical rule of thumb is: **group alerts that can be acknowledged and handled together; separate alerts that require different recipients, urgency levels, or actions.**

## 2. Distinguishing Aggregation, Grouping, and Deduplication

These three mechanisms are often confused, yet they operate at different layers:

| Mechanism | Where It Operates | Function |
|---|---|---|
| Aggregation | PromQL / recording rules | Combines metric time series and determines which labels remain on the result |
| Grouping | Alertmanager | Combines multiple alert instances into a notification group by route and group labels |
| Deduplication | Alertmanager notification pipeline and/or receiver | Limits resending the same group state or duplicate processing on the receiving system |

For example, in PromQL:

```promql
sum by (service, region) (
  rate(http_requests_total{outcome="bad"}[5m])
)
```

This query sums failed requests across instances into one series per service/region. It transforms the data and the resulting label set. An alert rule may produce one alert instance per service/region pair.

Alertmanager can then use:

```yaml
group_by: ["alertname", "service", "region"]
```

to group alerts sharing the same `alertname`, `service`, and `region` into a notification group. This is notification grouping, not metric summation.

Deduplication handles repeated notification deliveries based on group state and delivery schedule. Receivers may need their own idempotency because timeouts or retries can still cause a notification to be delivered multiple times.

You must solve the problem at the right layer. If a PromQL query aggregates away `region`, Alertmanager cannot recover that dimension to separate notifications. If PromQL preserves many alert instances while `group_by` is too broad, Alertmanager may combine unrelated situations into a single notification.

## 3. Which Set of Labels Forms the Grouping Key?

In Alertmanager, a route defines the alert handling policy. The `group_by` property on a route specifies the labels used to partition alerts into notification groups within that route. Alerts passing through the same route and having identical values on those group labels are placed in the same group.

For example:

```yaml
route:
  receiver: platform-oncall
  group_by: ["alertname", "service", "region"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

With this configuration, alerts sharing `alertname`, `service`, and `region` are grouped together. An alert for `CheckoutHighErrorRatio / checkout / ap-southeast-1` belongs to a different group than an alert for `CheckoutHighErrorRatio / checkout / ap-southeast-2`.

Operationally, a group key is typically understood as the combination of the route and the label values selected in `group_by`. This is an internal key for managing notification groups; you should not construct a group key yourself by concatenating label strings and treating it as the alert's fingerprint.

Key points to note:

- Labels omitted from `group_by` do not split groups; alerts differing on those labels can still land in the same notification group.
- Labels included in `group_by` split groups whenever their values differ.
- If a selected label does not exist on an alert, the missing value does not create a useful distinguishing dimension; multiple alerts missing the same label can be grouped together.
- The same alert can traverse different routes and receive different grouping policies.
- Changing `group_by` can create new notification groups even when individual alert fingerprints remain unchanged.

## 4. Choosing Grouping Keys by Service

`service` is usually the foundational dimension because it ties alerts to SLOs, owners, dashboards, and runbooks. If multiple services are grouped together solely because they share a severity or metric type, the notification may lack a single accountable team.

For example:

```yaml
route:
  receiver: default
  group_by: ["alertname", "service"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

This key groups alerts of the same type for the same service. It fits when a service's alerts are received by one team and the on-call engineer wants an aggregated notification per service.

However, grouping solely by `service` can combine very different failure conditions: rising latency, payment errors, disk filling up, or dependency disconnects. If those conditions require different runbooks, severities, or owning teams, keep `alertname` in the key or use a stable symptom classification label.

Do not remove `service` from the grouping key just to reduce notification count when services have different owners and SLOs. A notification spanning multiple services may work for an overview dashboard or a platform-wide outage with a shared owner, but it is not a good default for operational paging.

## 5. Choosing Grouping Keys by Region and Failure Domain

`region` is an important dimension when availability, routing, capacity, or response teams differ across regions. If one region is failing while others are healthy, the notification must clearly indicate the affected region.

For example:

```yaml
route:
  receiver: service-oncall
  group_by: ["alertname", "service", "region"]
```

This key creates separate notifications per alert type, service, and region. It is appropriate when:

- Traffic can be shifted between regions.
- Each region has distinct capacity and dependency states.
- The on-call engineer needs to evaluate regional failover or routing.
- SLOs or impact are tracked separately by region.

Some systems need `cluster` or `availability_zone` as well. Add these dimensions only if the team takes specific action per cluster/zone. If all pods in a zone experience the same outage and the on-call team mitigates at the zone level, `zone` is a valuable dimension. If an instance is merely a deployment detail, do not put pod UIDs into the group key.

Distinguish between the region serving users and the region where the metric is collected. Labels must have consistent meaning. If a request enters a gateway in region A but is processed in region B, determine which dimension reflects the failure domain where the operations team can take action.

## 6. Choosing Grouping Keys by Failure Condition

Service and region define the scope; the failure condition distinguishes the action. `alertname` is typically the natural dimension for separating different alert conditions.

For example:

| Alert | Service | First Action |
|---|---|---|
| CheckoutHighErrorRatio | checkout | Check failed transactions and payment provider |
| CheckoutLatencyHigh | checkout | Isolate latency by dependency and route |
| CheckoutQueueAgeHigh | checkout | Check workers, backlog, and deadlines |
| CheckoutDiskFilling | checkout | Check growth rate and remaining disk capacity |

If `group_by` only contains `service` and `region`, the four alerts above can fall into the same notification group. This can confuse the on-call engineer as to why they received one notification containing both a latency issue and a full-disk risk. If conditions require different actions, keep `alertname` or a `symptom`/`failure_class` label with a stable value set in the key.

For example:

```yaml
route:
  receiver: checkout-oncall
  group_by: ["service", "region", "failure_class"]
```

This approach works if multiple alert rules describe the same failure category and can be handled together. If each `alertname` corresponds to a different runbook or severity, keeping `alertname` is usually clearer and safer.

Do not use free-form summary text as a classification label. Use stable codes such as `dependency_failure`, `capacity_pressure`, or `user_impact`; keep detailed descriptions in annotations.

## 7. Comparing Common Grouping Keys

| Grouping Key | When Appropriate | Risks to Control |
|---|---|---|
| `[alertname, service]` | One team handles alerts by service without needing regional separation | Merges regions requiring different actions |
| `[alertname, service, region]` | Handling needed per service and region | More notifications when many regions are affected |
| `[service, region]` | Alert types within the same service/region usually require the same response | Mixes different failure conditions |
| `[alertname, region]` | A platform ops team responds by error type and region | May group multiple services/owners into one group |
| `[alertname, service, region, cluster]` | Cluster is a failure domain with its own action | Group count grows with cluster count |
| `[...]` | Want to keep every label as a grouping dimension | Very high notification cardinality, practically losing grouping benefits |

In Alertmanager, `group_by: ["..."]` declares that all labels are used for grouping. This is usually unsuitable for noise reduction because labels like `instance` or `pod` can split every alert into its own group. Use it only with clear intent and after evaluating group volume.

No single grouping key fits every module. Choose the key based on the recipient, action scope, and differences between failure conditions.

## 8. Designing Route Hierarchies and Grouping Keys

Alertmanager allows nested routes to apply different receivers and grouping policies to different alert types. For example, pages for payment services may need splitting by service/region, while infrastructure warnings can be grouped more broadly for the platform team.

```yaml
route:
  receiver: default
  group_by: ["alertname", "service"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - 'team="payments"'
        - 'severity="page"'
      receiver: payments-oncall
      group_by: ["alertname", "service", "region"]
      group_wait: 10s
      group_interval: 2m
      repeat_interval: 1h

    - matchers:
        - 'team="platform"'
        - 'severity="warning"'
      receiver: platform-ticket
      group_by: ["alertname", "service", "cluster"]
      group_wait: 2m
      group_interval: 10m
      repeat_interval: 8h
```

This example illustrates the hierarchy concept, not a default configuration. Actual matchers and alert labels must be verified. Child routes inherit certain attributes from the parent route unless overridden. If an alert can match multiple sibling routes, understand `continue` behavior; by default, the first matching route stops evaluation of sibling routes, whereas `continue: true` allows further matching routes to be evaluated.

Do not add child routes solely to create multiple grouping keys if those routes do not differ in owner, receiver, urgency level, or delivery schedule. Every branch must have a clear operational purpose.

## 9. Grouping and Notification Delivery Timing

The grouping key decides which alerts belong to the same notification group; timing parameters decide when and how often notifications are sent for the group.

| Parameter | Meaning | Trade-offs |
|---|---|---|
| `group_wait` | Wait after a new group is created before the first notification | Gives related alerts time to arrive and be grouped |
| `group_interval` | Wait before sending the next notification when the group changes | Balances timely updates against send frequency |
| `repeat_interval` | Interval for resending reminders if the group is still firing | Reminds often enough not to be forgotten, avoiding overly frequent repeats |

For example, when an incident causes 20 alerts for the same service/region to appear within seconds, `group_wait: 30s` gives Alertmanager a window to bundle them into the first notification. If a new alert joins the group afterward, `group_interval` controls when the next update is sent. If nothing changes and the group remains firing, `repeat_interval` determines when a reminder is sent.

These intervals do not replace the `for` duration in Prometheus. `for` determines when an alert transitions from Pending to Firing; `group_wait` determines when Alertmanager sends the notification for a new group. Total time until the on-call engineer receives a page also depends on scrape interval, evaluation interval, `for`, `group_wait`, and receiver latency.

For urgent pages, `group_wait` usually needs to be short. For alerts where multiple instances appear together and second-by-second response is unnecessary, waiting slightly longer helps gather context. Select timings based on impact and required response time.

## 10. When to Group Broadly vs. Split Groups?

Broad grouping works when multiple alerts point to one incident with a shared owner and action. For example, multiple checkout pods lose connectivity to one database; a single notification per service/region helps the on-call engineer see the scale and focus on the dependency.

Splitting groups is appropriate when:

- Regions require independent failover or handling.
- Services have different owners or on-call rotations.
- Error types require different runbooks or severities.
- One alert requires an immediate page while another only requires a ticket.
- Large groups push notifications past display limits or obscure important member alerts.

A decision matrix:

| Question | If Yes | Direction |
|---|---|---|
| Same responsible team? | Yes | Can group under the same route branch |
| Same initial action? | Yes | Can share a failure class |
| Needs independent handling per region? | Yes | Keep `region` in `group_by` |
| Different severity or destination channel? | Yes | Separate route/notification policy |
| Needs per-instance investigation? | Yes | Keep details in alert members/dashboards, do not default to grouping by pod |
| Too many member alerts? | Yes | Review aggregation layer, content limits, and drill-down dashboards |

Do not optimize strictly for notification count. Fewer notifications that force the on-call engineer to spend extra time triaging can increase total incident resolution time.

## 11. Preserving Context in Notification Groups

When multiple alerts are grouped, some labels and annotations only appear as common values if every alert in the group shares the exact same value. Alertmanager templates expose fields such as:

- `.GroupLabels`: labels used to define the group.
- `.CommonLabels`: labels sharing the same value across all alerts in the group.
- `.CommonAnnotations`: annotations identical across all alerts in the group.
- `.Alerts`: list of member alerts.
- `.Alerts.Firing` and `.Alerts.Resolved`: member alerts filtered by state.

If `group_by` is `[alertname, service]` and a group spans multiple regions, `.CommonLabels.region` may not exist as a common value. The template must iterate over `.Alerts` to list regions and per-alert details.

For example:

```gotemplate
{{ define "group.title" -}}
[{{ .Status | toUpper }}]
{{ .GroupLabels.alertname }} / {{ .GroupLabels.service }}
{{- end }}

{{ define "group.body" -}}
Firing: {{ len .Alerts.Firing }}
Resolved: {{ len .Alerts.Resolved }}

{{ range .Alerts.Firing -}}
- {{ .Labels.service }} / {{ .Labels.region }}
  Alert: {{ .Labels.alertname }}
  Summary: {{ .Annotations.summary }}
  Runbook: {{ .Annotations.runbook_url }}
{{ end }}
{{- end }}
```

This illustrative template assumes alerts carry the corresponding labels and annotations. In production configurations, provide fallbacks for missing fields and validate rendered payloads on the receiver. If a group spans multiple services, do not place a single service name in the title using `.CommonLabels.service`; use a general title and list each service in the body.

Grouping only reduces notification count; it does not automatically produce a root-cause summary. Do not label a group of multiple symptoms as "a database outage" without evidence. Summaries should accurately describe the alert group and its members.

## 12. Distinguishing Grouping from Inhibition

Grouping combines alerts into a single notification; inhibition suppresses notifications of secondary alerts when a source alert meets conditions. The two mechanisms complement each other.

For example, when an entire region becomes unavailable, per-instance alerts may be less helpful than the region-down alert. You can:

- Group instance alerts by service/region to reduce notifications.
- Use inhibition to suppress instance-level warnings when a region-level critical alert is firing, provided the scope and causal relationship are clearly defined.

Inhibition example:

```yaml
inhibit_rules:
  - source_matchers:
      - 'alertname="RegionUnavailable"'
      - 'severity="critical"'
    target_matchers:
      - 'severity="warning"'
    equal: ["service", "region"]
```

This rule only makes sense if both source and target alerts share the same `service` and `region`. If labels are missing or inconsistent, inhibition may fail to trigger or match more broadly than intended. Grouping does not remove member alerts; inhibition blocks notifications for target alerts while the alerts themselves remain active.

Do not use inhibition as a substitute for a grouping key. If two alerts need to be displayed together, grouping is the right mechanism. If a higher-level alert makes a lower-level warning redundant within the same failure domain, inhibition may be appropriate.

## 13. Grouping and Deduplication Do Not Guarantee Exactly-Once Delivery

Alertmanager manages notifications by group, state, and delivery schedule. When a new alert enters a group, the group state changes and may trigger an update notification after `group_interval`. While the group stays firing, `repeat_interval` can trigger reminders. If the `group_by` configuration changes, the same alert may belong to a different group and be sent as a new notification group.

On the receiver side, a timeout can occur after the receiving system has processed the request but before the sender receives the response. A retry can produce a second delivery. Therefore, if a receiver creates incidents or runs automated actions, it must support idempotency/deduplication using an appropriate business key.

Distinguish between:

| Concept | Identifier |
|---|---|
| Alert fingerprint | Set of labels of the alert instance |
| Notification group | Route and group labels |
| Receiver idempotency key | Key defined by the integration/receiving system |

Changing `group_by` does not necessarily change an alert's fingerprint. Changing a label on an alert can change its fingerprint, yet if that label is not in `group_by`, the group key may remain unchanged. A single notification group can also contain multiple distinct alert fingerprints. Understanding these three layers makes investigating duplicate notifications much more accurate.

## 14. Common Grouping Key Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Grouping only by severity | Multiple services and owners get mixed | Add `service` or owner dimension |
| Omitting `alertname` when symptoms differ | Different failure types requiring different actions get grouped | Keep `alertname` or `failure_class` |
| Omitting `region` when regional failover is needed | Geographic scope disappears from notifications | Keep `region` in `group_by` |
| Grouping by `pod`/`instance`/`request ID` | Too many groups and notifications | Aggregate at service/region level; keep details in alert members |
| Using dynamic labels in `group_by` | Group key changes continuously | Move dynamic data to annotations |
| Keeping too many labels | Notification cardinality increases | Keep only actionable dimensions |
| Using grouping to hide repeated errors | Member alerts persist, but on-call misses relationships | Add conditional inhibition or improve rules |
| Displaying only `.CommonLabels` | Non-common `region`/`service` values are lost | Iterate over member alerts |
| Changing `group_by` without testing | Notification groups unexpectedly split or merge | Roll out gradually and monitor new groups |

A grouping key should be reviewed whenever new services are added, systems become multi-region, on-call rotations change, or alerts requiring different actions are routed into the same branch.

## 15. Process for Designing Grouping Keys

You can apply the following steps to each route branch:

1. Identify who receives notifications and what scope they own.
2. List the alerts that may fire together during an incident.
3. Identify dimensions that must be separated: `service`, `region`, `alertname`/`failure_class`, `cluster`, or `route_group`.
4. Determine which alerts share the same action and can be grouped.
5. Select `group_by` containing only stable, bounded, and consistently present labels.
6. Choose `group_wait`, `group_interval`, and `repeat_interval` according to urgency.
7. Design templates displaying group labels and individual member alerts.
8. Check whether routes, inhibition, silences, and receiver deduplication depend on those labels.
9. Test across multiple services, multiple regions, multiple failure types, and staggered arrival times.
10. Monitor group counts, notification counts, acknowledgment times, and on-call feedback post-rollout.

Document the rationale for your grouping keys and the scenarios requiring separation. Whenever label schemas or routing change, review `group_by` alongside inhibition rules and templates; do not change one component in isolation and assume notification behavior stays intact.

## 16. Testing Grouping Keys with Realistic Scenarios

A test matrix should cover:

| Scenario | Expected Grouping Key | What to Verify |
|---|---|---|
| Multiple pods failing in one service/region | Same `alertname`, `service`, `region` | One aggregated notification, member pods still visible if needed |
| Two regions failing | Two groups if `region` is in `group_by` | No loss of regional scope |
| Two services failing | Two groups if `service` is in `group_by` | Correct owner and receiver |
| Two alert types in the same service | Split if `alertname`/`failure_class` is in `group_by` | No mixing of runbooks/actions |
| Alerts arriving staggered within `group_wait` | Same group | First notification includes alerts that arrived within the wait window |
| New alert arriving after first notification | Same group if key labels match | Updated according to `group_interval` |
| Alert resolved within group | Same group identity by labels | Template accurately displays resolved status |
| Missing `group_by` label | Explicitly anticipated behavior | Does not accidentally merge undefined scopes |
| Changing `group_by` during rollout | New groups monitored | Does not trigger unexpected duplicate pages |

You can use a test receiver and synthetic alerts to verify behavior. Confirm notification count, group labels, member alert list, firing/resolved statuses, and actual recipients. Do not rely solely on YAML syntax validation; observe actual grouping behavior in Alertmanager.

## 17. Evaluating Effectiveness After Deployment

Post-rollout, track both notification volume and operational actionability:

- Number of alert instances per notification group.
- Number of notifications sent by `service`/`region`/`alertname`.
- Number of newly created groups following configuration changes.
- Percentage of notifications deduplicated by receivers.
- Time from first notification to acknowledgment.
- Rate at which member alerts are missed during on-call investigation.
- How often engineers have to open extra dashboards just to identify the service or region.
- On-call feedback on whether groups are too broad or too narrow.

If notification volume decreases while acknowledgment or mitigation time increases, grouping may be too broad. If on-call engineers still receive many similar notifications, the grouping key may preserve too many dimensions or rules may emit redundant alert instances. If a service or region fails to appear in notifications, check both PromQL aggregation and `group_by` to locate where the dimension was dropped.

A well-chosen grouping key enables the on-call engineer to receive one notification at the right scope, see related alerts, and select a shared course of action. When service, region, and failure condition are chosen deliberately; when aggregation, grouping, and deduplication are clearly distinguished; and when templates retain per-alert context, the system reduces noise while still catching and resolving localized incidents effectively.
