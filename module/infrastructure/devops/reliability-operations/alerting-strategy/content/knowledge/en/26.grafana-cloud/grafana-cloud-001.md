# Distinguishing Grafana-Managed Rules and Data Source-Managed Rules

In **DEVOPS_ALERTING_STRATEGY**, Grafana can display, manage, and send notifications for many types of alert rules. However, where operators view a rule is not necessarily where the rule is stored and evaluated. The two models to distinguish are **Grafana-managed alert rules** and **data source-managed alert rules**.

The most important difference lies in rule lifecycle ownership and where evaluation is executed:

- **Grafana-managed:** the rule is stored and evaluated by Grafana Alerting. Grafana runs queries against the data source, processes results/expressions, maintains alert state, and feeds alert instances into Grafana's notification flow.
- **Data source-managed:** the rule is stored and evaluated by the data source system or a compatible rule evaluator, such as Prometheus, Mimir, or the Loki ruler. Grafana can provide a UI to view or manage the rule if the integration supports it, but the evaluation engine still resides in the data source.

Therefore, when designing or investigating alerts, you must clearly identify who the source of truth is, where the rule is evaluated, where the state is stored, and which Alertmanager routes the notifications. Without making this distinction, operations teams can create two identical rules, edit the wrong place, or look for alert state in the wrong system.

## 1. Two Rule Management Models

| Criterion | Grafana-managed | Data source-managed |
|---|---|---|
| Where rule definitions are stored | Grafana (Grafana Alerting configuration/provisioning) | Data source or backend rule store |
| Where rules are evaluated | Grafana Alerting evaluation engine | Data source engine/ruler |
| Queries | Can combine queries and expressions from multiple data sources in one rule | Typically uses the native language and capabilities of one data source/rule engine |
| Alert state | Managed by Grafana evaluation | Managed by the data source/ruler; Grafana reads or integrates state |
| Recording rules | Does not replace the backend's native recording rule mechanism | Can use recording rules if supported by the backend |
| Notification path | Usually goes through Grafana Alertmanager and notification policies | Depends on the backend and Alertmanager connection; may use the source's Alertmanager or Grafana integration |
| Evaluation dependencies | Grafana scheduler, data source connectivity, and Grafana state | Backend availability, scheduler, and rule storage |
| Best suited when | Needing to combine multiple sources, Grafana expressions, or centralized management in Grafana | Needing native rules close to the data, PromQL/LogQL, and backend-executed recording rules |

The word "managed" describes where the rule is managed and evaluated, not merely where a user clicks the Save button. A data source-managed rule can appear in the Grafana UI while still being evaluated by the backend.

## 2. How Grafana-Managed Alert Rules Work

With a Grafana-managed rule, Grafana Alerting is responsible for running evaluation on a schedule. A rule can contain one or more queries to data sources, and then use expressions such as Reduce, Math, or Threshold to construct the alert condition.

High-level flow:

```mermaid
flowchart LR
    DS1[Prometheus / Mimir] --> Q[Grafana queries]
    DS2[Loki / SQL / other source] --> Q
    Q --> E[Grafana expressions]
    E --> R[Grafana rule evaluation]
    R --> S[Alert instances and state]
    S --> AM[Grafana Alertmanager]
    AM --> NP[Notification policies]
    NP --> C[Contact points]
```

For example, a rule can fetch error rate from Prometheus and the number of successful transactions from another data source, then combine the two results to determine an alert condition. This is useful when the logic needs to aggregate data that no single backend holds alone.

Grafana-managed rules are typically organized by folder and evaluation group. Properties such as evaluation interval, pending period/for duration, labels, annotations, and notification behavior must be managed intentionally. Menu names and configuration details may vary by Grafana version and rule type.

### Conceptual Configuration Example

A Grafana-managed rule can represent logic as follows:

```text
Query A: error rate of checkout from Prometheus
Query B: request volume of checkout from Prometheus
Expression C: Reduce(A) to get current value
Expression D: Threshold(C > 0.05) and check B is sufficiently large
Pending period: 3m
Labels: service=checkout, team=commerce, severity=page
Annotations: summary, description, runbook_url, dashboard_url
```

This is a logical description, not a complete provisioning file. When deploying via the Grafana UI, Terraform, or provisioning API/files, preserve the datasource UID, folder, rule UID, evaluation group, and expression references in the format supported by your Grafana version.

### Strengths

- Can combine multiple data sources within the same rule.
- Can use Grafana expressions to reduce, transform, or compare results.
- Manage alert rules, folders, labels, and notification policies in a centralized UI.
- Suitable for alerts that need to correlate metrics, log-derived queries, or business data from multiple systems.
- Can use Grafana's contact points and notification policies to route by labels.

### Limitations and Risks

- Evaluation depends on the Grafana Alerting scheduler and connectivity from Grafana to the data sources.
- A rule with many queries can increase query load or evaluation duration.
- If Grafana or the data source connection fails, the rule may not evaluate on schedule even though the metrics backend is still collecting data.
- Does not automatically replace Prometheus/Mimir recording rules or native backend query optimizations.
- Requires managing Grafana state, HA, provisioning, and version compatibility.

## 3. How Data Source-Managed Alert Rules Work

With a data source-managed rule, the definition and evaluation process live in the backend. Grafana can query, list, or provide an editing UI for rules if supported by the data source plugin/API, but the backend is where execution happens.

High-level flow:

```mermaid
flowchart LR
    M[Metrics / Logs] --> DS[Prometheus, Mimir, Loki]
    DS --> RE[Source rule evaluator / ruler]
    RE --> AS[Alert state in source]
    AS --> AM[Source Alertmanager or configured integration]
    AM --> N[Receivers / notifications]
    AS -. read / display .-> G[Grafana UI]
```

For example, with Prometheus, alerting rules and recording rules can be defined in rule files, loaded by Prometheus, and evaluated at the evaluation interval. In environments using the Mimir or Loki ruler, rules are stored and evaluated by the corresponding ruler. Deployment methods, APIs, and notification paths depend on the specific backend.

### Prometheus Rule File Example

```yaml
groups:
- name: checkout-service-alerts
  interval: 30s
  rules:
  - alert: CheckoutHigh5xxRate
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
      ) > 0.05
    for: 3m
    labels:
      team: commerce
      severity: page
    annotations:
      summary: "Checkout 5xx rate exceeds 5% in {{ $labels.region }}"
      description: "Check checkout error breakdown, rollouts, and dependencies."
      runbook_url: "https://runbooks.example.invalid/checkout-5xx"
  - record: checkout:http_5xx_ratio:rate5m
    expr: |
      sum by (service, region) (
        rate(http_requests_total{service="checkout",code=~"5.."}[5m])
      )
      /
      sum by (service, region) (
        rate(http_requests_total{service="checkout"}[5m])
      )
```

This is an example Prometheus rule file; you must verify actual labels and metrics, zero-denominator handling, minimum traffic, and recording rule naming conventions. Both alerting rules and recording rules are evaluated at the backend. A recording rule produces derived time series for dashboards or other alerts to consume; it does not send notifications on its own.

### Strengths

- Rules run close to the data system, directly using PromQL/LogQL or native backend capabilities.
- Can continue evaluating without the Grafana UI being open or dashboards being actively accessed.
- Easy to share rules with other tools that read state from the backend.
- Well suited for recording rules, large-scale alerting rules, and logic that should live close to the data.
- Can be managed via files, GitOps, operators, or backend APIs depending on the platform.

### Limitations and Risks

- Combining multiple data sources in a single rule is generally more limited than with Grafana-managed rules.
- Syntax, features, and behavior depend on the backend; Prometheus, Mimir, and Loki are not necessarily identical across all versions/configurations.
- Notification routing may belong to the backend's Alertmanager. Operators must know clearly whether Grafana Alertmanager participates or only displays state.
- The rule store and evaluator require backups, access control, and tested deployments.
- Editing rules in the Grafana UI may not be supported or may not be the canonical configuration source if rules are provisioned via GitOps/API.

## 4. Do Not Confuse the Management UI with Where Execution Happens

A data source-managed rule can appear in the Grafana Alerting UI. That does not turn it into a Grafana-managed rule. Determine the rule type through source and backend information:

| Question | Grafana-managed | Data source-managed |
|---|---|---|
| Who runs evaluation? | Grafana Alerting | Backend/ruler |
| Where are the rule UID and configuration owned? | Grafana | Data source/rule store |
| Primary query language/logic | Data source queries combined with Grafana expressions | Native rule language of the backend |
| Where to find evaluation logs? | Grafana Alerting/evaluation diagnostics | Backend ruler/Prometheus logs and metrics |
| Where to check alert state? | Grafana Alerting | Backend and its corresponding display integration |
| Where to make GitOps changes? | Grafana provisioning/Terraform/API | Backend rule files/operator/API |

During an investigation, check the rule type and datasource/ruler identifier rather than relying only on the folder or UI page currently open.

## 5. Separating Rule Evaluation from Notification Routing

Where a rule is evaluated and where notifications are sent are two related decisions, but they are not identical.

- Grafana-managed rules typically generate alert instances in Grafana Alertmanager, which are then processed by Grafana's notification policies and contact points.
- Data source-managed rules can send alerts to Prometheus/Mimir's Alertmanager or integrate with another Alertmanager/Grafana Alertmanager depending on configuration.
- An organization can use a backend for evaluation while using a centralized Alertmanager to group, silence, inhibit, and route.
- Multiple independent Alertmanagers may also exist; in that case, avoid sending the same alert through multiple paths unintentionally.

Before changing a receiver, identify which Alertmanager the alert is going to, whether labels are preserved, and where silences/inhibitions are applied. Do not assume editing a contact point in Grafana will change the notification path of every data source-managed rule.

## 6. Choosing a Model Based on Need

| Need | Typically Suitable Model | Reason |
|---|---|---|
| Alert using a single Prometheus metric and needing recording rules | Data source-managed | Rule lives close to the data, using PromQL and the backend evaluator |
| Alert combining metrics from Prometheus and data from SQL/API | Grafana-managed | Grafana can combine queries and expressions from multiple sources |
| Organization manages rules via Prometheus Operator/GitOps | Data source-managed | Rule lifecycle stays alongside backend configuration and code review |
| Operations team wants centralized notification policies in Grafana | Grafana-managed or intentionally integrated data source rules | Must clearly define the alert path to Grafana Alertmanager |
| System needs recording rules to reduce query cost | Data source-managed recording rules | Backend generates derived series periodically |
| Alert based on complex Grafana expression calculations | Grafana-managed | Expression logic is evaluated inside Grafana |
| Backend requires evaluator/HA independent of Grafana | Data source-managed | Evaluation does not depend on the Grafana scheduler |

There is no single best model for every alert. Both can be used in the same system, but each rule needs one clear owner and one clear execution location.

## 7. Factors to Evaluate Before Choosing

### Evaluator Location and Availability

For Grafana-managed rules, evaluate Grafana HA and scheduler behavior, datasource connection state, evaluation delay, and behavior during Grafana restarts or failovers. For data source-managed rules, evaluate ruler/Prometheus availability, rule loading, sharding/HA, and the ability to send alerts when the backend experiences issues.

Ask explicitly: if the Grafana UI is unreachable while the backend is healthy, will alerts continue firing and notifications continue to be delivered? If the backend cannot evaluate while Grafana is still up, dashboards may still display stale data while rule state is not updated.

### Scale and Query Load

Estimate:

- Number of rules and number of alert instances.
- Evaluation interval and p95/p99 query duration.
- Number of series read, cardinality, and query cost.
- Number of data sources called in a single rule.
- Impact of interactive dashboards/queries on the same backend.
- Feasibility of using recording rules or pre-aggregation.

Do not set an overly short evaluation interval if the query is expensive or data is scraped more slowly. A rule evaluated every 10 seconds adds no extra accuracy if the metric is only updated once per minute.

### Governance and Auditability

Determine who is allowed to create, edit, delete, and provision rules; whether changes go through code review; and whether version history, rollback, and audit logs exist. Manual UI configuration can be fast, but production rules need a canonical configuration source and a repeatable change process.

## 8. Labels, Annotations, and Naming Conventions

Regardless of where a rule is managed, labels and annotations must be consistent for routing and for on-call responders to understand the alert.

Commonly used labels:

- `service`: the affected service.
- `team`: the responsible owner.
- `severity`: `page`, `warning`, `ticket`, or your organization's convention.
- `environment`: production, staging, or another environment.
- `region`/`cluster`: deployment scope.
- `alert_scope`: dependency, service, cluster, or workload if categorization is needed.

Annotations typically contain summary, description, dashboard URL, runbook URL, query context, and observed value. Avoid putting timestamps, request IDs, or continuously changing values into labels because they alter the fingerprint and break grouping.

Name alerts to describe the symptom and scope, such as `CheckoutHigh5xxRate`, `KubernetesNodeNotReady`, or `PaymentGatewayHighLatency`. Do not name them after an unverified root-cause hypothesis.

## 9. Managing Rules with Provisioning and GitOps

For production, there should be a single canonical configuration source and a reproducible deployment method.

| Rule Type | Common Management Method |
|---|---|
| Grafana-managed | Grafana provisioning files, Terraform provider, Grafana API, or controlled CI/CD pipeline |
| Prometheus-managed | Rule files loaded by Prometheus, Prometheus Operator resources, or GitOps controller |
| Mimir-managed | Rule groups provisioned via tools/APIs compatible with the Mimir ruler |
| Loki-managed | Rule groups provisioned via Loki's ruler mechanism |

Do not edit directly in the UI if GitOps will overwrite changes on the next reconcile. Conversely, do not modify provisioning files when the organization uses API/Terraform as the source of truth without updating the process.

The change workflow should include:

1. Edit the rule in the repository or canonical configuration source.
2. Validate syntax and datasource/folder/namespace references.
3. Run rule tests or verify expressions with representative data.
4. Review labels, annotations, owner, severity, and notification path.
5. Deploy to staging or a canary group.
6. Confirm evaluation, alert state, and notification delivery to the right receiver.
7. Roll out to production in waves and monitor for evaluation errors.
8. Retain versioning and a rollback plan.

## 10. Avoiding Duplicate Rules When Switching Models

When migrating a rule from data source-managed to Grafana-managed or vice versa, both versions can accidentally end up firing at the same time. Before cutover:

- Record the current rule UID/name, labels, query, evaluation interval, `for`, annotations, and receiver.
- Confirm whether the rule is currently evaluated by the backend or Grafana.
- Create the new rule in a state that does not page production, or point it to a test receiver.
- Compare output and alert state between the two models during a shadow period.
- Choose the cutover window, confirm the new notification path, and disable the old rule.
- Verify that old alert instances are resolved/retired and no duplicate notifications occur.
- Keep a rollback plan if the new evaluator does not function.

Do not simply rename the rule to avoid duplication. If labels or alert identity change, Alertmanager may treat it as a different alert instance; on-call responders may receive both old and new firing notifications.

### Cutover Checklist

- [ ] A single owner exists for the rule after migration.
- [ ] The new rule has been tested with real data or representative staging data.
- [ ] Evaluation interval and pending period are equivalent or have an approved change.
- [ ] Labels/annotations and runbook are not lost.
- [ ] Notification path, grouping, silence, and inhibition have been tested.
- [ ] A shadow/canary period and test receiver are in place.
- [ ] A plan exists to disable the old rule and handle currently firing alert states.
- [ ] Rollback plan and cutover approver are in place.

## 11. HA, Duplicate Evaluation, and Alert State

In an HA deployment, you need to understand how each model handles evaluators and alert state. Grafana-managed alerting can run across multiple Grafana instances in an HA setup; a data source-managed rule engine can also run multiple replicas or rulers. Rule distribution, deduplication, and notification dispatch depend on the product, version, and configuration.

Questions to verify:

- Is the rule evaluated by a single evaluator or multiple evaluators?
- If two evaluators run concurrently, what HA/deduplication mechanism prevents duplicate notifications?
- Is alert state persisted durably and synchronized across restarts/failovers?
- Where are delayed or missed evaluations surfaced/monitored?
- When the backend loses connectivity, does the rule transition to Error, No Data, or keep its previous state?
- When Grafana or Alertmanager is unavailable, are alerts buffered/retried or dropped?

Do not infer HA simply from replica count. Check the documentation for the version in use and rehearse failover in an appropriate environment.

## 12. No Data, Error, and Data Source Disconnection

A rule having no data is not equivalent to the alert condition being false. Distinguish:

- **Normal:** query succeeds and condition is not met.
- **Alerting:** query succeeds and condition is met for the required duration.
- **No Data:** query returns no data in the way the evaluator classifies as no data.
- **Error:** query or evaluation encounters an error.

Grafana-managed rules have No Data/Error handling policies per rule configuration and version. Data source-managed rules have backend-specific semantics; Prometheus may evaluate an expression returning an empty vector without creating an alert instance, while a lost scrape target must be detected by a separate rule. Do not assume both models handle No Data identically.

Design behavior explicitly:

- Separate alerts for target down, scrape failure, or missing metric.
- Alert on datasource connection/evaluation errors.
- Distinguish true zero from nonexistent series.
- Maintain a runbook to determine whether the telemetry pipeline or the service itself is actually failing.
- Never auto-resolve an incident merely because the alert source disappeared.

## 13. Example: Choosing a Rule Type for Three Cases

### Case A — Error Rate from Prometheus

A rule uses a single Prometheus metric `http_requests_total`, applies PromQL, `for: 3m`, service/team/severity labels, and is managed with GitOps via the Prometheus Operator. Data source-managed is usually appropriate because the rule lives in the metric ecosystem and is evaluated by the backend.

### Case B — Combining Metrics and Business Data

An alert needs to compare the error ratio from Prometheus with the count of successful payment transactions from a SQL data source, then apply an expression to decide whether to page. Grafana-managed can be suitable because it requires combining queries from multiple sources in one rule. Query latency, datasource availability, and No Data handling must be evaluated.

### Case C — Log Pattern Alert in Loki

An alert detects a log error pattern or log-derived metric using LogQL. If the organization wants the rule evaluated by the Loki ruler and managed via Loki GitOps, data source-managed fits. If Loki results need to be combined with queries from another source in a Grafana expression, consider Grafana-managed.

Do not choose solely based on UI convenience. Choose based on data ownership, evaluator capabilities, multi-source requirements, deployment model, HA, and notification routing.

## 14. Runbook for Identifying Where a Rule Executes

When an alert is not firing or notifications are not arriving, follow this sequence:

1. Identify the rule type: Grafana-managed or data source-managed.
2. Locate the source of truth for the rule definition: Grafana provisioning/API or backend rule store.
3. Check whether the corresponding evaluator is running and the evaluation group is active.
4. Re-run the query against the correct data source, time range, and labels.
5. Check for No Data/Error, datasource permissions, timeout, and query latency.
6. Check the rule state and timestamp of the most recent evaluation.
7. Identify which Alertmanager receives the alert: Grafana or backend/external Alertmanager.
8. Inspect labels, notification policies, grouping, silences, inhibitions, and receiver.
9. Send a test notification to an approved receiver to verify delivery.
10. Document the owner, rule UID, evaluator, Alertmanager, and remediation steps.

If the Grafana UI shows a rule that does not exist in the backend ruler, you may be looking at a Grafana-managed rule or a different cache/representation. If the backend has a rule that Grafana does not display, check datasource permissions, API integration, and metadata sync capability.

## 15. Testing Before Promoting a Rule to Production

| Scenario | What to Verify |
|---|---|
| Query returns normal values | Rule stays Normal and sends no notification |
| Query exceeds threshold | Correct evaluator transitions alert to Pending/Firing per `for` |
| Query returns empty vector | No Data/empty vector behavior matches rule type and backend |
| Data source timeout | Evaluation Error/No Data is recognized; pipeline alert exists |
| Grafana restart or failover | Grafana-managed rule continues or recovers evaluation per HA design |
| Backend ruler restart | Data source-managed rule reloads and resumes evaluation |
| Alert fires then resolves | State transitions and resolved notifications are correct |
| Alert has labels missing owner | Fallback route receives it and someone monitors it |
| Silence/inhibition is applied | Notification is suppressed for the right scope while rule evaluation continues |
| Two rules coexist during migration | Duplicate pages are caught and cutover is verified |
| Receiver error or timeout | Retry/fallback and delivery failure are observed |

Release checklist:

- [ ] Rule type and source of truth are documented in operations docs.
- [ ] Rule owner and data source/evaluator owner are identified.
- [ ] Query, expression, and evaluation interval are verified.
- [ ] Labels, annotations, severity, and runbook are complete.
- [ ] No Data/Error behavior is defined.
- [ ] Alertmanager and notification route are clearly identified.
- [ ] HA, state persistence, and duplicate evaluation have been tested.
- [ ] Provisioning/GitOps has review, versioning, and rollback.
- [ ] No unintended duplicate rules exist.
- [ ] Test notification reaches the right receiver and on-call confirms receipt.

## 16. Monitoring the Health of the Alerting System

Do not monitor only business services; monitor the alerting pipeline itself:

- Number of loaded rules and number of rules with evaluation errors.
- Evaluation duration and evaluation failures per group.
- Gap between scheduled evaluation and actual evaluation time.
- Data source query latency, timeouts, and error rate.
- Number of alert instances by state and rule type.
- Notification delivery failures, retries, and receiver latency.
- Number of alerts routed to fallback or missing an owner.
- Number of duplicate notifications during migration or HA failover.

If the alerting pipeline is unhealthy, there must be an independent alerting path or monitoring from an external platform. Do not rely on a Grafana-managed rule itself as the sole signal that the Grafana evaluator has stopped working.

## 17. Decision and Operations Workflow

When creating a new alert rule:

1. Identify the metric/log/data and where the data is owned.
2. Determine whether the rule needs a single source or multiple sources.
3. Check whether the backend has native alerting/recording rules and a suitable evaluator.
4. Choose Grafana-managed if Grafana expressions or multi-data-source combinations are needed; choose data source-managed if you want native rules evaluated and managed by the backend.
5. Clearly record the source of truth, owner, evaluator, and Alertmanager.
6. Design labels/annotations, severity, grouping, silence/inhibition, and runbook.
7. Provision through the canonical configuration source and test in staging.
8. Verify HA, No Data/Error, delivery, and rollback.
9. Monitor evaluation health and notification quality after deployment.

When investigating an alert:

1. Identify the rule type and evaluation location.
2. Verify the query and evaluator status.
3. Check alert state in the system that owns the state.
4. Identify the Alertmanager and actual notification path.
5. Check routing, receiver, and confirm delivery to on-call responders.

Grafana-managed and data source-managed are two different ways of dividing responsibility, not two levels of alert severity. When the operations team knows where a rule is stored, who evaluates it, where state is managed, and which Alertmanager handles notifications, they can choose the right model, avoid duplicate rules, and troubleshoot alerting failures faster.
