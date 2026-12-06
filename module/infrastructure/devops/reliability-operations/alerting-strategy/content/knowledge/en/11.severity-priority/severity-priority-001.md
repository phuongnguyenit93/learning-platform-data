# Distinguishing Severity, Urgency, and Priority

When the system detects an issue, the operations team needs to decide two things: how severe an impact this situation is causing, and how soon action needs to be taken. Only then does the team rank it in the processing queue alongside existing work. These three decisions are related, but they are not synonymous.

- **Severity:** describes the level of damage or degradation that users, the business, or data are experiencing.
- **Urgency:** describes the time remaining before the impact escalates or the window for safe remediation narrows.
- **Priority:** determines which work should be handled first when compared against other tasks, based on severity, urgency, and operational policy.

In **DEVOPS_ALERTING_STRATEGY**, properly distinguishing these three concepts ensures alerts reflect actual user impact, trigger the right level of response, and help the on-call team allocate resources. A high metric does not automatically have high severity; a severe issue does not always require immediate urgent action; and priority can change as new evidence or mitigations emerge.

## 1. Severity: How Severe Is the Situation's Impact?

Severity answers the question: **If this situation continues, how much damage or service degradation occurs?**

When evaluating severity, look at the outcome experienced by users or the business, rather than looking only at technical values. High CPU may not cause any impact yet if sufficient spare capacity remains. Conversely, an error in the authentication service can prevent users from logging in even when CPU and memory appear normal.

Factors commonly used for evaluation:

- **User scope:** a single user, a tenant, a customer cohort, a region, or all customers.
- **Affected functionality:** a secondary feature, part of a business flow, or core functionality.
- **Level of degradation:** slower performance, partial errors, inability to complete tasks, or complete service outage.
- **Business impact:** failed transactions, revenue affected, internal operations stalled, or customer commitments breached.
- **Integrity and safety:** risk of data loss, data corruption, unauthorized access, or security impact.
- **SLO and error budget:** whether the degradation rapidly consumes the error budget or threatens SLO targets.

You do not necessarily need complete data before classifying. When information is incomplete, record the confirmed scope, the assumptions being used, and the time when reassessment is needed.

### Example Severity Scale

An organization may use names like S1–S4, Critical–Low, or P1–P4. The example below uses S1 as the most severe:

| Level | Impact Description | Example |
|---|---|---|
| **S1 – Critical** | Core functionality is down across a wide scope; risk of severe data loss or corruption; many customers cannot use the primary service | Most payment transactions fail; widespread authentication system outage |
| **S2 – High** | A critical feature is significantly degraded; many users or a large partition are affected; limited workarounds exist | One region cannot create orders; high latency causes many customers to abandon actions |
| **S3 – Moderate** | Impact is limited to one group, one tenant, or a secondary feature; the primary service remains usable | One reporting group updates slowly, but primary transactions continue working |
| **S4 – Low** | Minor impact, no significant effect on users or the business yet; mainly a signal to monitor | A standby worker has high CPU, but the queue is still processed on time |

Thresholds for user count, transaction rate, or duration must be defined per service. Do not use a single universal number for all products. A single tenant may represent a strategic customer or an essential workflow; in that case, a narrow scope does not mean low severity.

## 2. Urgency: How Much Time Before Action Is Needed?

Urgency answers the question: **If not handled immediately, how fast will the impact grow, and how much time remains to intervene safely?**

Urgency depends on the rate of progression and the tolerance of the system or business. An incident can have high severity but lower urgency if it has been isolated and has a stable workaround. An issue can have moderate severity but very high urgency if it is spreading and about to cross an unrecoverable limit.

Consider:

- Is the impact stable, increasing linearly, or growing exponentially?
- How soon will the remaining error budget be exhausted if the trend continues?
- Is there a business deadline or processing cutoff that cannot be missed?
- Are there maintenance windows, standby replicas, or temporary mitigations available?
- If we wait another 15 minutes or an hour, what will worsen?
- Will acting early significantly reduce the damage?

### Example Urgency Scale

| Level | Meaning | Reference Response |
|---|---|---|
| **U1 – Immediate** | Requires immediate action; delaying a few minutes may cause impact to escalate sharply or lose recovery opportunity | Immediate paging and acknowledgment |
| **U2 – Soon** | Needs handling soon within a short timeframe; can wait for a brief verification or coordination step | Assign to the responsible team with a clear deadline |
| **U3 – Planned** | Can be scheduled within the next shift or maintenance cycle without significantly increasing impact | Ticket or backlog item with a deadline |

Specific timeframes must follow on-call policy and service characteristics. Do not arbitrarily assign "U1 = 5 minutes" for every organization without agreeing on response targets.

## 3. Priority: Deciding the Order of Execution

Priority combines severity and urgency to decide which work gets handled first. Priority can also consider factors such as:

- Confidence in the evidence and level of uncertainty.
- Whether a temporary mitigation exists.
- Inter-service dependencies and potential for cascading spread.
- Required resources, specialized skills, and coordination capacity.
- Customer commitments or business deadlines.

Priority is a resource allocation decision. Two issues with the same severity can still have different priorities if one requires immediate action while the other can wait. Conversely, an issue with lower severity may be prioritized first if it has an approaching deadline or blocks many other services.

### Severity and Urgency Matrix

The matrix below is an example for an organization to establish priority conventions:

| Severity \ Urgency | U1 – Immediate | U2 – Soon | U3 – Planned |
|---|---|---|---|
| **S1 – Critical** | P1 | P1 | P2 |
| **S2 – High** | P1 | P2 | P3 |
| **S3 – Moderate** | P2 | P3 | P4 |
| **S4 – Low** | P3 | P4 | P4 |

In this example, P1 is the highest priority and P4 is the lowest. This is not a universal standard. One organization may decide that every S1 is P1 regardless of urgency; another may use a more detailed matrix. Publish the criteria, who has authority to change priority, and when reassessment is required.

Do not turn the matrix into a mechanical calculation. If there is a risk of data loss or security breach, policy may require raising priority even when the number of affected users is still small. If an alert has been mitigated, priority can be lowered, but the reason and evidence must be recorded.

## 4. Distinguishing the Three Concepts Through Scenarios

### Scenario A: Widespread Payment Disruption

Most customers cannot complete payments. The impact is huge, so severity is S1. If the failure is ongoing and more transactions fail every minute, urgency is U1. According to the illustrative matrix, priority is P1 and requires immediate paging, along with considering declaring an incident.

### Scenario B: A Single Tenant's Reports Update Slowly

One tenant cannot view reports during business hours, but primary transactions still work and no data has been lost. Severity may be S3. If reports can be re-run before the end-of-day deadline, urgency may be U2 or U3 depending on remaining time. Priority may be P3, handled promptly during business hours.

### Scenario C: High CPU on a Standby Worker

CPU spikes to 95% for a few minutes, but the worker remains healthy, the queue does not grow, and tasks complete on time. Severity may be S4. If there are no signs of spreading, urgency is U3. This can be a monitoring alert or a P4 ticket, with no paging needed.

### Scenario D: Certificate Expiring Soon

A certificate for a critical endpoint will expire in 36 hours. Currently the service is still operating, so current severity may be low or moderate. However, if no one is handling it and it cannot renew automatically, urgency increases because the remaining time is short. Priority needs to be raised to complete renewal before the deadline, even though no outage has occurred yet.

| Scenario | Severity | Urgency | Illustrative Priority |
|---|---|---|---|
| Widespread payment disruption | S1 | U1 | P1 |
| Single tenant report slow | S3 | U2/U3 | P3 |
| High standby worker CPU, no impact | S4 | U3 | P4 |
| Critical certificate expiring soon | S3 or S2 depending on scope | U1/U2 depending on remaining time | P2 |

The levels in this table must be confirmed against organizational policy and actual impact.

## 5. Alert Severity and Incident Priority Are Not Always the Same

An alert rule can attach an expected severity based on a defined condition. However, when an on-call responder verifies it, the actual scope and impact may differ from the initial prediction.

For example, a rule detecting elevated p95 latency might carry the label `severity: warning`. Upon investigation, the team discovers all users in one region cannot complete transactions; the incident may be classified as S1 and P1. Conversely, a `critical` alert might be verified as a test probe failure with no real users affected; the incident does not necessarily have to retain a high priority.

Distinguish between:

- **Alert severity:** static or semi-static classification of the alert condition, used for routing and selecting the initial response channel.
- **Incident severity:** verified or currently estimated impact level during incident response.
- **Incident priority:** coordinated handling order and speed based on severity, urgency, and policy.

Alert metadata can use values like `info`, `warning`, `page`, or `critical`, provided the organization clearly defines their meanings and mappings. In the incident management system, S1–S4 can be used for severity and P1–P4 for priority. Avoid using the same field to represent both concepts.

## 6. Impact and Urgency Must Be Reassessed Throughout an Incident

Severity and urgency are not labels assigned once and kept unchanged. They can shift as scope is verified, impact spreads, or mitigations take effect.

Moments to reassess:

- When new evidence emerges about the number of affected users, tenants, or regions.
- When SLIs/SLOs continue degrading or the error budget is consumed faster.
- When data loss, data corruption, or security risk is discovered.
- When rollback, failover, or a workaround reduces the impact.
- When a new dependency is identified as a common cause.
- When the time remaining before a deadline or expiration changes.

Each level change should record the decision-maker, timestamp, evidence, and reason. This helps the next shift understand why the incident was escalated or downgraded.

### Do Not Downgrade Just Because a Graph Just Recovered

A metric may return to normal while queues still hold a backlog, failed transactions need reconciliation, or data requires verification. Before lowering severity or closing an incident, confirm:

1. Critical user functionality is operating again.
2. Backlogged tasks have been processed or have a clear plan.
3. New errors are no longer occurring at an abnormal rate.
4. SLIs/SLOs have remained stable long enough per recovery criteria.
5. Remaining risks have an assigned owner and deadline.

## 7. Mapping Priority to Response and Routing

Priority is only useful if it leads to clear operational action. A policy might map P1–P4 as follows:

| Priority | Response | Channel and Coordination |
|---|---|---|
| **P1** | Immediate response, acknowledgment, and incident coordination | Page on-call team; appoint an incident commander if multiple teams are needed |
| **P2** | Urgent handling within the shift or defined short timeframe | Page or high-priority notification; has an owner and deadline |
| **P3** | Handle during business hours or the next cycle | Ticket with assignee and due date |
| **P4** | Plan, monitor, or batch into routine work | Backlog or dashboard; scheduled review |

Response time and resolution time are two different targets. Acknowledgement confirms someone has picked it up; it does not prove the issue is resolved. For P1, acknowledgement may be required within minutes, while recovery time depends on incident type and runbook.

When routing alerts:

- Use `team` or service owner to select the responsible team.
- Use alert severity to select the initial response channel.
- Use incident priority after triage to coordinate resources and deadlines.
- Use escalation if there is no acknowledgement within the timeframe.
- Have a fallback route for alerts missing an owner or with invalid metadata.

Do not send every P3/P4 alert through paging. If every anomaly wakes the on-call engineer, the emergency channel loses meaning and alert fatigue increases.

## 8. Metadata Example and Triage Workflow

An alert about checkout error rate may carry initial metadata:

~~~yaml
labels:
  service: checkout
  team: payments
  environment: production
  severity: page
  runbook_id: OPS-RUN-042
annotations:
  summary: "Checkout error rate exceeded threshold"
  description: "HTTP 5xx rate exceeded 2% for 5 minutes."
  runbook_url: "https://docs.example.invalid/runbooks/OPS-RUN-042"
~~~

This is the alert rule's initial classification. Upon receiving the notification, the on-call responder needs to:

1. Verify the error rate, total volume, and start time.
2. Check successful transactions and the scope of affected users.
3. Cross-reference SLOs, burn rate, and remaining error budget.
4. Determine actual severity and urgency.
5. Assign or confirm incident priority.
6. Execute the runbook, coordinate related teams, and update levels as new evidence arrives.

If only a test tenant is affected and there are no real transactions, the incident can be downgraded after verification. If multiple regions are failing and the error budget is draining rapidly, severity and priority must be raised.

Do not put frequently changing priority into alert labels if doing so changes the alert instance identity on every update. Priority generally fits better in the incident record or work tracking system. If the organization must send priority via alerts, clearly define the data source, update timing, and impact on grouping/deduplication.

## 9. Triage Process: From Signal to Priority Decision

When a new alert arrives, you can apply this sequence:

1. **Confirm validity:** verify the query, data, timing, and firing/resolved state.
2. **Determine scope:** affected service, environment, region, tenant, and functionality.
3. **Assess impact:** can users complete tasks; is data safe; which SLOs are threatened?
4. **Assign severity:** choose a level based on known impact and note uncertainties.
5. **Evaluate urgency:** determine rate of progression, time to deadline, or when damage escalates sharply.
6. **Assign priority:** apply the matrix and published exceptions.
7. **Route and assign:** confirm the owner, coordinator, and supporting teams.
8. **Set reassessment time:** especially when initial information is incomplete or a mitigation is being tested.

If severity is unclear, do not default to a low level just because data is lacking. You can use a temporary level matching the highest reasonable risk while setting a short deadline for verification. Also do not always default every alert to the highest severity; use independent signals and concrete criteria to confirm.

## 10. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Severity based only on CPU, memory, or error count | Fails to reflect user impact | Link technical signals to SLIs, functionality, and scope |
| Using severity and urgency interchangeably | Hard to distinguish severe issues that can wait from issues needing immediate action | Record two separate assessments |
| Priority hardcoded in alert rules | Fails to reflect triage and changing impact | Use alert severity as input; determine incident priority after verification |
| No criteria for S1–S4 or P1–P4 | Each team classifies differently | Publish a matrix and service-specific examples |
| Not reassessing after mitigation | Incident stays high despite reduced impact, or closes too early while backlog remains | Set reassessment times and criteria |
| Treating acknowledgement as resolution | Incidents may be forgotten after pickup | Track acknowledgement, mitigation, and recovery separately |
| Paging on every P2/P3 | On-call responders get overloaded | Map priority to clear channels and deadlines |
| Missing owner or escalation | Valid alert fires but no one acts | Verify owners and fallback routes |

## 11. Validating the Severity and Priority Policy

Before putting rules into production, the team needs to agree on:

- Is severity defined in terms of user, data, and business impact?
- Are urgency criteria based on time and rate of progression?
- Is the priority matrix published and consistent across teams?
- Is it clearly stated who has authority to raise or lower severity/priority?
- Which channel does each alert severity map to?
- Can incident priority change after triage?
- Are there timeframes for acknowledgement, escalation, and reassessment?
- Are there appropriate runbooks and owners for each level?
- Are there examples for low-user-count but high-impact scenarios?
- Are alerts that paged without requiring action reviewed?

Test the policy using simulated scenarios: widespread outage, single-tenant failure, resource alert with no impact, approaching deadline, data at risk of loss, and mitigated incident. If two teams classify differently, clarify the criteria before automating routing.

## 12. Self-Check Exercise

A platform has three simultaneous issues:

- **A:** Most customers cannot log in; the failure started 3 minutes ago and is spreading to other regions.
- **B:** One tenant's report is slow; it can be re-run before end of day and does not affect transactions.
- **C:** A standby worker has 92% CPU, but the queue is not growing, heartbeat is normal, and tasks complete on time.

**Question 1:** Distinguish the severity and urgency of A, B, and C.

**Suggested Answer:** A has severity S1 because core functionality is impacted across a wide scope, and urgency U1 because the issue is actively spreading. B has severity S3 and urgency U2 or U3 depending on time remaining before the deadline. C has severity S4 and urgency U3 if there are no signs of impact.

**Question 2:** According to the illustrative matrix, which priority fits each?

**Suggested Answer:** A is P1; B is typically P3; C is typically P4 or monitor-only. Adjust according to policy and actual evidence.

**Question 3:** If A has failed over and users can log in again, but some tasks are not yet synchronized, should the incident be closed immediately?

**Suggested Answer:** No. Confirm backlogged tasks are processed, data is consistent, and no new errors occur. Severity or priority may be lowered after mitigation, but the incident should only be closed when recovery criteria are met.

**Question 4:** If C rises to 99% and the queue starts growing rapidly, what needs to change?

**Suggested Answer:** New evidence indicates a risk of service impact. Reassess severity and urgency, check backlog/deadlines, and raise priority if handling time becomes urgent.

## Key Takeaways

Severity describes the level of impact; urgency describes the time remaining before action is needed; priority determines the order of execution. Evaluate severity by users, functionality, data, and SLOs; evaluate urgency by rate of progression, deadlines, and opportunity to reduce damage; then apply the published priority matrix. Alert severity is only an initial classification. Incident severity and priority must be verified, updated when new evidence or mitigation arrives, and tied to clear owners, response channels, escalation paths, and runbooks.
