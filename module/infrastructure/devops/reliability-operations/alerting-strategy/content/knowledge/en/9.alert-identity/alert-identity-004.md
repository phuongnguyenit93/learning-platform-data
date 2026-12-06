# Attaching Owner, Urgency Level, and Runbook ID

An alert can accurately detect an anomalous condition and still fail operationally if the recipient does not know which team is responsible, how fast to respond, or where to start investigating. A message saying only "High CPU" fails to tell responders which service the host belongs to, who owns it, whether to wake someone up on call, or which runbook guides remediation.

Alert identity is the stable set of information that helps systems and humans recognize, classify, route, group, and handle an alert. Within the **DEVOPS_ALERTING_STRATEGY**, good identity must clarify three things: **who owns it**, **what response level is required**, and **which remediation document applies**. Metadata must remain consistent across rules, routing configuration, notifications, and runbooks.

## 1. Questions Alert Identity Must Answer

When receiving an alert, the on-call responder needs to quickly determine:

1. What is anomalous? The alert name and symptom must be specific.
2. Which service or component is affected? Related service, environment, region, or cluster must be clear.
3. Who is responsible? Is there a clear owning team and an appropriate on-call contact path?
4. How quickly must we respond? Does the alert require immediate paging, ticket creation, or dashboard-only visibility?
5. Where do we start handling it? Are the runbook, dashboard, and relevant evidence provided?
6. Is this a repeated notification for the same event? Is metadata stable enough for deduplication and grouping?

An alert can have accurate technical data yet lack actionability. For instance, an alert named `HighLatency` without `service` and `team` may fail to route. An alert with `severity: critical` that fails to indicate impact or required action may wake an on-call team unnecessarily. An alert with an outdated or unrelated runbook URL wastes responders' time searching for instructions.

## 2. Distinguishing Labels and Annotations

In Prometheus, labels and annotations serve two distinct purposes:

- **Labels** are structured metadata. They participate in identifying the alert instance, route matching, grouping, inhibition, and query filtering.
- **Annotations** are descriptive content for humans. They typically contain summaries, symptom details, dashboard links, and runbooks.

Example:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout",status=~"5.."}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total{service="checkout"}[5m])
          ) > 0.02
        for: 2m
        labels:
          service: checkout
          team: payments
          environment: production
          severity: page
          runbook_id: OPS-RUN-042
        annotations:
          summary: "Checkout HTTP 5xx ratio exceeds threshold"
          description: "Current error ratio exceeds 2% over a 5-minute window."
          dashboard_url: "https://monitoring.example.invalid/d/checkout"
          runbook_url: "https://docs.example.invalid/runbooks/OPS-RUN-042"
~~~

The URLs above are illustrative placeholders. When deploying, replace them with links managed by your organization and verify access permissions.

In this example:

- `service`, `team`, `environment`, and `severity` are labels for identification and routing.
- `runbook_id` is a stable code for looking up the right remediation document.
- `summary`, `description`, `dashboard_url`, and `runbook_url` are annotations serving the recipient.

Do not put long descriptive text in labels. Content that changes on every evaluation, such as the current metric value or a description containing a timestamp, generally belongs in annotations. Labels should maintain a stable set of values with controlled cardinality.

## 3. Designing a Stable Identity for Alert Instances

In Prometheus, an alert instance is identified by the alert name together with its label set. If a label or label value changes, the system may treat it as a different alert instance. Therefore, metadata should stay stable throughout the lifecycle of the same alert condition.

A baseline label set typically includes:

| Label | Purpose | Example |
|---|---|---|
| `service` | Affected service | `checkout` |
| `team` | Owning and handling team | `payments` |
| `environment` | Operational environment | `production` |
| `severity` | Required response level | `page`, `ticket`, `warning` |
| `region` | Geographic scope if needed | `ap-southeast-1` |
| `cluster` | Related infrastructure cluster if needed | `prod-a` |
| `runbook_id` | Stable remediation document ID | `OPS-RUN-042` |

Not every alert needs all of these labels. Retain only labels meaningful for identification, routing, grouping, inhibition, or investigation. A service-wide alert may not need `instance`; a region-specific failure alert must retain `region` so the scope is not obscured.

### Avoid Labels That Cause High Cardinality or Identity Churn

Avoid putting continuously changing values in labels:

- Request ID, trace ID, or transaction ID.
- User ID, email, or session ID.
- Exact timestamps or current metric values.
- Free-form error messages.
- URLs with per-request dynamic query strings.

These values can generate a massive number of alert instances, increase system load, and split a single issue into many alerts. If they need to be shown for investigation, place them in annotations, logs, or linked traces.

Alert names should stably describe the condition and subject, such as `CheckoutHighErrorRatio` or `PaymentsQueueBacklogGrowing`. Avoid overly generic names like `Alert1`, `Problem`, or names containing live measurements.

## 4. Assigning a Clear Owner and Fallback Mechanism

The `team` label should point to the team responsible for handling the service or component. The owning team must have a maintained on-call schedule, receiving channel, and escalation process.

When choosing an owner, distinguish:

- **Service owner:** the team responsible for the service's behavior and quality.
- **Platform owner:** the team managing shared platforms or infrastructure.
- **Dependency owner:** the team owning a dependent system that may be causing the symptom.
- **Incident coordinator:** the coordinator when an incident requires cross-team collaboration.

A checkout alert may be routed to the payments team because they own checkout payment functionality. If evidence points to DNS failure or a shared Kubernetes cluster issue, the platform team can join the investigation. Do not assign ownership solely based on which host emits the metric; assign based on first-response actionability.

### Never Leave Alerts Ownerless

If the `team` label is missing or matches no route, Alertmanager may send the alert to the default route. The default route configuration must have a clear recipient or team, such as a central operations queue. Alerts landing on the default route should be monitored so source metadata can be fixed.

Fallback rules must define:

1. Which default route receives alerts missing an owner?
2. Who reviews and reassigns them?
3. After how long is escalation triggered if unacknowledged?
4. How are invalid `team` labels or teams without an active on-call schedule detected?

Do not hard-code an individual's name as a long-term owner. On-call schedules and responsible groups change; use a team or service ownership registry to resolve the current on-call responder.

## 5. Distinguishing Severity, Urgency, and Priority

Organizations may name these fields differently, but three concepts should be separated:

- **Severity:** the degree of impact or damage of the situation on users, data, functionality, and SLOs.
- **Urgency:** the time remaining before action is needed to prevent impact from escalating.
- **Priority:** the processing order when comparing multiple work items, usually combining severity, urgency, and available capacity.

A high-severity error that has already been mitigated may no longer require immediate paging. A medium-severity alert that is growing rapidly and about to breach an SLO budget may require urgent handling. If there is only a single `severity` label, clearly define which response tier it drives; do not use the same value inconsistently for both impact and timing.

### Example Response Levels

| Level | Operational Meaning | Typical Channel |
|---|---|---|
| `info` | Helpful information, no immediate investigation needed | Dashboard or digest |
| `warning` | Anomaly requiring monitoring or business-hours investigation | Team chat or dashboard |
| `ticket` | Requires assigned work with a deadline, without waking someone immediately | Ticket or work queue |
| `page` | Requires prompt on-call response due to significant impact or risk | Paging to on-call schedule |
| `critical` | Severe impact, usually requiring incident response procedures | Urgent paging and incident coordination |

This is an illustrative convention. Some organizations use P1–P4 or critical/high/medium/low. What matters is having clear definitions and corresponding actions for each level.

### Building an Impact-Based Severity Matrix

When defining severity, consider:

- Number of affected users or tenants.
- Whether core functionality remains usable.
- Whether there is data loss, data corruption, or security risk.
- Which SLIs/SLOs are degrading and how much error budget remains.
- Whether impact is spreading or accelerating.
- Whether a safe mitigation is available.

Do not make 90% CPU or 85% memory high severity by default. The same resource level may be normal for a batch workload yet dangerous for a latency-sensitive service. Severity should reflect service impact or risk.

## 6. Attaching Runbook ID and Remediation Document Links

A runbook is a guide that helps responders begin investigation and take safe actions. An alert must reference the document tailored to its specific condition.

Two forms of reference should be included:

- **Runbook ID:** a stable, searchable identifier usable in document management systems or an ownership registry.
- **Runbook URL:** a direct link to the guide page, convenient to open straight from notifications.

The runbook ID should stay stable across title edits or folder moves. URLs can change with documentation platforms; therefore, maintain redirects or link checks during migrations.

A good alert runbook should cover:

1. Symptom and meaning of the alert.
2. Affected service scope, components, and potential impact.
3. Dashboards, queries, and logs to check.
4. Initial verification steps in order.
5. Approved mitigation or recovery actions.
6. Escalation criteria and collaborating teams.
7. How to confirm recovery and close the alert.
8. Document owner, review date, and version.

Avoid runbooks containing only "check the dashboard." Specify which dashboard, which panel, which query, and which indicators determine the next step.

### Runbook Metadata in an Alert

~~~yaml
labels:
  service: checkout
  team: payments
  severity: page
  runbook_id: OPS-RUN-042
annotations:
  summary: "Checkout has a high error ratio"
  runbook_url: "https://docs.example.invalid/runbooks/OPS-RUN-042"
  dashboard_url: "https://monitoring.example.invalid/d/checkout"
~~~

If the organization tracks multiple document versions, version or revision can be placed in an annotation. Avoid creating a new label for every runbook content edit if doing so changes the alert instance identity without an operational reason.

## 7. Combining Metadata with Routing

Alertmanager typically selects routes based on labels. Therefore, labels must align with routing configuration conventions.

Illustrative route structure example:

~~~yaml
route:
  receiver: operations-default
  group_by: [alertname, service, environment, severity]
  routes:
    - matchers:
        - team="payments"
        - severity="page"
      receiver: payments-oncall
    - matchers:
        - team="payments"
        - severity="ticket"
      receiver: payments-work-queue
    - matchers:
        - team="platform"
      receiver: platform-oncall
~~~

This is a conceptual example; actual configuration must follow the syntax of the Alertmanager version in use. The default route `operations-default` acts as a fallback when labels are missing or do not match specific routes.

When designing routes:

- Use `team` and `severity` to select recipients and channels.
- Use `service`, `environment`, `region`, or `cluster` to identify scope.
- Use `group_by` to bundle alert instances that should be handled together.
- Check route ordering and `continue` behavior if an alert needs to traverse multiple branches.
- Ensure the default route has an assigned owner.
- Configure escalation if an alert is not acknowledged within the deadline.

Do not put every label into `group_by`. If `group_by` includes `instance`, `pod`, or a high-cardinality request path, a single incident can create hundreds of notification groups. Select fields representing the same operational event—typically `alertname`, `service`, `environment`, and sometimes `region` or `severity`.

## 8. Impact of Labels on Grouping and Inhibition

Grouping bundles multiple alert instances sharing the same grouping labels into one notification. Inhibition suppresses secondary alerts when a root-cause alert is already active. Both mechanisms rely on stable metadata.

For example, when all of checkout loses database connectivity, multiple alerts for timeouts, connection pools, and query failures may fire together. Grouping by `service` and `environment` gives responders a single notification group with shared context.

An inhibition rule can use the service-level alert as the source to temporarily suppress secondary alerts in the same `service` and `environment`. Ensure:

- Source and target share labels matching the exact scope.
- Inhibition only applies when a logical causal/dependency relationship exists.
- Independent alerts or alerts with different impact are not masked.
- Metadata is neither missing nor changing values in ways that break inhibition matching.

Do not use `severity` as the sole label to group all alerts. Two `page` alerts can belong to completely different services and teams. Likewise, do not use `runbook_id` as a group key if different alerts need to be grouped under the same incident.

## 9. Common Metadata Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Missing `team` | Alerts fall into the default route or go unassigned | Enforce required owner checks in CI and define a default receiver |
| Wrong `severity` | Over-paging or failing to page when needed | Use a defined enum and validate against schema |
| `team` does not match route names | Misrouting or falling into fallback | Use a canonical team catalog rather than free-text names |
| Non-existent runbook ID | Responders cannot find instructions | Validate document IDs and links periodically |
| Runbook URL lacks permissions or moved | Responders cannot open documentation | Verify access permissions and maintain redirects |
| Putting request ID in a label | Cardinality and alert instance count spike | Put dynamic values in annotations or logs |
| Continuously changing labels | Alert instance identity churns, grouping becomes unstable | Use only stable metadata |
| Overly generic summary | Recipients do not know the symptom | State the service, symptom, and condition |
| Runbook lacks verification steps | Wrong actions or wasted time | Write concrete verification steps and decision criteria |

## 10. Reviewing Alert Identity Quality

Before deploying a rule, verify metadata as part of rule quality:

1. **Alert name:** Does it clearly describe the symptom and scope?
2. **Owner:** Is there a valid team and active on-call schedule or receiving queue?
3. **Severity:** Is the value within the allowed catalog and mapped to the right channel?
4. **Service/environment:** Are labels sufficient to identify scope and avoid mixing production with staging?
5. **Runbook ID:** Does the ID exist, match the alert, and have an owner?
6. **Runbook URL:** Can the link be opened from the on-call responder's environment?
7. **Annotations:** Do summary and description explain the condition, observed value, and first step?
8. **Cardinality:** Do labels contain any dynamic values or sensitive information?
9. **Grouping/inhibition:** Does metadata create reasonable groups without masking independent alerts?
10. **Fallback:** If team or route is missing, where does the alert go and who handles it?

Schema validation, rule linting, or CI checks can catch missing labels, invalid severities, and non-existent runbook IDs before deployment. With Prometheus, `promtool check rules` validates rule syntax; it does not automatically verify owners, URLs, or runbook content quality. Metadata checks must be supplemented with custom rules.

After deployment, fire a test alert for each severity and team. Verify recipients, content, grouping, escalation, and runbook links work as expected. A syntactically valid rule can still fail if the receiver does not exist or the team is no longer on call.

## 11. Complete Example: Payments Queue Alert

Suppose the payments queue grows continuously and the oldest task age exceeds the threshold. Responders need to know that the payments team owns the alert, the response level is `page`, and the remediation document covers queue backlog.

~~~yaml
groups:
  - name: payments-queue
    rules:
      - alert: PaymentsQueueBacklogGrowing
        expr: |
          max by (service) (
            queue_oldest_message_age_seconds{service="payments"}
          ) > 300
        for: 3m
        labels:
          service: payments
          team: payments
          environment: production
          severity: page
          runbook_id: OPS-RUN-057
        annotations:
          summary: "Payment tasks are waiting too long"
          description: "Oldest task age exceeded 300 seconds for at least 3 minutes."
          dashboard_url: "https://monitoring.example.invalid/d/payments-queue"
          runbook_url: "https://docs.example.invalid/runbooks/OPS-RUN-057"
~~~

The 300-second threshold and 3-minute duration are examples only. Choose them based on business deadlines and task processing SLOs. Metadata identifies service, team, environment, severity, and runbook ID; annotations provide the symptom and supporting links.

Upon receiving the alert, the responder can:

1. Open the dashboard to inspect backlog, task age, and throughput.
2. Open runbook OPS-RUN-057 to check consumers, brokers, and dependency errors.
3. Verify whether tasks are accumulating, retrying, or moving to dead-letter queues.
4. Execute the runbook-approved mitigation action.
5. Escalate to the platform team if evidence indicates broker or shared infrastructure failure.
6. Confirm task age drops and throughput recovers before closing the alert.

## 12. Self-Check Exercise

An API latency alert has the following metadata:

~~~yaml
labels:
  service: catalog
  severity: critical
  request_id: "req-7f91..."
annotations:
  summary: "Latency high"
  runbook_url: "https://docs.example.invalid/runbooks/old-catalog"
~~~

**Question 1:** What metadata is missing for routing and handling?

**Answer:** It needs a `team` owner, `environment`, and a stable `runbook_id`. The summary should specify the latency metric, scope, and threshold; description can include the observed value and window.

**Question 2:** Why should `request_id` not be a label?

**Answer:** Request IDs change with every request, creating high cardinality and turning each event into a separate alert instance. If tracing is needed, put the ID in an annotation or trace link.

**Question 3:** Does `critical` necessarily mean `page`?

**Answer:** No, not unless the organization has defined that mapping. Severity describes impact level; routing needs clear conventions specifying which values trigger pages, tickets, or dashboards. If `critical` is used for paging, there must be explicit impact criteria.

**Question 4:** If the runbook URL is outdated while the runbook ID is still valid, how should it be handled?

**Answer:** Update the URL or add a redirect, verify access permissions, and keep the ID stable so responders can still look up the correct documentation.

## Key Takeaways

Alert identity must clarify what happened, which service is affected, which team owns it, how fast to respond, and which runbook guides remediation. Use stable labels for owner, service, environment, severity, and routing keys; use annotations for symptoms, dashboards, and runbook links. Clearly define severity levels and corresponding actions, maintain an assigned fallback route, avoid dynamic high-cardinality labels, and verify metadata and runbooks before paging.
