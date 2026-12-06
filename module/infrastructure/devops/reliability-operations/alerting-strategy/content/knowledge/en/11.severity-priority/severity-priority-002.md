# Building a User-Impact Classification Matrix

In **DEVOPS_ALERTING_STRATEGY**, an alert's severity must describe the degree of impact that users or business operations are experiencing. A good classification matrix helps teams make consistent decisions: which incidents require an immediate page, which need handling during the shift, and which issues can be monitored or put into the backlog.

Do not assign severity based solely on metric names, CPU utilization, or pod restart counts. A component may show red while users are still served through redundancy; conversely, a bug affecting just one tenant can cause severe data loss. Start from what users cannot accomplish, the extent of the damage, and how long they can tolerate it.

## 1. Distinguishing Severity and Priority

The two concepts are often used together, but they answer different questions:

- **Severity:** how large the incident's impact is on users, data, functionality, and service operations.
- **Priority:** how urgently the team needs to handle this work ahead of other tasks, considering severity, deadlines, trends, operational obligations, and resources.

For example, a bug corrupting data for a small customer group may have narrow reach but high severity because the consequences are hard to reverse. A performance improvement request with wide reach that has not yet degraded user experience may have a lower priority. Do not use priority to downplay severity, nor use severity as the sole work-ordering mechanism.

The matrix in this lesson determines severity from user impact. Operations teams can then combine severity with response timeframes, business deadlines, dependencies, and remediation feasibility to order priority.

## 2. Gathering Evidence of Impact

Before choosing a level, describe the incident with verifiable data. Key evaluation dimensions include:

| Impact Dimension | Question to Answer | Common Evidence |
|---|---|---|
| Reach | How many users, tenants, regions, or transactions are affected? | Unique affected users/tenants, request volume, regional error ratio, failed transaction count |
| Severity of effect | Are users slowed down, completely blocked, or receiving wrong results? | Availability, latency percentiles, business success rate, wrong/lost/duplicate data |
| Feature criticality | Is the affected feature a core flow or time-sensitive? | Login, checkout, order placement, data processing, reporting, or secondary feature |
| Duration and trend | How long has it lasted, is it spreading, or is it self-recovering? | Duration, burn rate, error growth rate, number of newly affected regions/tenants |
| Workarounds | Can users continue their work another way? | Fallback, safe retries, region failover, manual process, guidance notice |
| Data and safety risk | Is there risk of data loss, corruption, exposure, or erroneous transactions? | Reconciliation, audit logs, integrity checks, security signals, business processing outcomes |

Describe impact in terms of user behavior. "Queue depth increased by 40,000" is a technical metric; "transactions are waiting to be processed, with the oldest job delayed 15 minutes against a 2-minute commitment" makes the consequence much clearer.

### Measuring Reach Correctly

Whenever possible, state both the percentage and the absolute count. For example: 6% across 50,000 valid requests in 5 minutes equals roughly 3,000 failed requests within the same scope. In multi-tenant systems, state the number of affected tenants and whether a single large tenant accounts for most of the traffic.

Do not equate failed request counts with unique users. One user can send multiple requests; one request can serve a business operation of varying value. If reliable user identification data is unavailable, clearly note the known scope and the unconfirmed portion.

Choose a consistent denominator aligned with the SLI: the same service, environment, endpoint, region, and time window. An endpoint's error ratio must not be multiplied by total system-wide traffic if the two datasets do not share the same scope.

## 3. Defining Impact Levels

Before building the P1–P4 matrix, classify user impact into four levels. This is a reference scale; organizations should adjust it to match their product, SLOs, and service commitments.

| Impact Level | Description | Example |
|---|---|---|
| **Critical** | Users cannot complete core functionality; data may be lost/corrupted or there is severe security risk; no safe workaround | Unable to check out, widespread login block, transactions recorded incorrectly or data corrupted |
| **Major** | Critical functionality is significantly degraded or a large user group is blocked; workarounds are limited or insufficient | One region cannot process orders, high failed transaction rate, latency causes main flows to time out frequently |
| **Moderate** | A portion of functionality or a user group is affected; most operations continue or an acceptable workaround exists | A secondary endpoint is slow, a group of tenants encounters errors that can be safely retried |
| **Minor** | Small, temporary impact or no evidence of user impact yet; core functionality operates normally | One replica restarts while traffic is served by other replicas; an internal dashboard renders slowly |

Reach and impact level are not the same thing. A Critical incident in a single tenant may still need urgent handling if it causes data loss or blocks an essential business process. A widespread issue in a secondary feature may have lower severity than a narrow issue in a core feature.

## 4. Severity Matrix by Reach and Impact Level

Use two axes for an initial decision:

- **Vertical axis:** impact level on functionality or user outcomes (Critical, Major, Moderate, Minor).
- **Horizontal axis:** reach of impact (Wide, Limited, Small/Unknown).

| Impact Level \ Reach | Wide: multiple regions/tenants or majority of traffic | Limited: one region/large group/critical flow | Small: narrow group or no evidence of spreading yet |
|---|---|---|---|
| **Critical** | P1 | P1 | P1 if data loss/corruption, safety/security risk, or irreplaceable core feature; if unverified, assign temporary level and investigate urgently |
| **Major** | P1 | P2 | P2, may escalate if spreading trend or no workaround |
| **Moderate** | P2 | P3 | P3 |
| **Minor** | P3 | P4 | P4 |

The matrix is a starting point, not an automatic calculation. Before finalizing severity, apply the adjustment factors in the next section. If there is a serious risk to data integrity, security, or safety, do not downgrade simply because the observed user count is currently small.

## 5. Level Adjustment Rules

After consulting the matrix, consider factors that may raise or hold the severity level:

- **Core functionality:** login, checkout, order creation, or critical data processing generally requires a higher response level than secondary features that can be delayed.
- **Irreversibility:** data loss, incorrect transaction recording, or information exposure may require P1 even if initial reach is small.
- **Workarounds:** a workaround only counts as effective if users can actually complete their work safely and within an acceptable timeframe. A manual workaround that is too slow or error-prone does not significantly reduce severity.
- **Trend:** rapidly growing reach, newly affected regions/tenants, or a very high SLO burn rate can raise the response level.
- **Deadlines:** incidents close to accounting cutoffs, settlement, or key SLAs may need higher priority even if severity has not changed.
- **Recoverability:** if no safe rollback, failover, or mitigation exists, earlier coordination is required.

Do not mechanically score and average the factors. A single factor with severe consequences like corrupted data or security risk can dominate the decision even if other factors are low. Document the reason when raising or lowering from the initial matrix level.

## 6. Defining P1–P4 and Corresponding Responses

A reference policy:

| Severity | Typical Criteria | Operational Response | Handling Channel |
|---|---|---|---|
| **P1 – Critical** | Critical impact; or Major across wide reach; data loss/corruption, severe security/safety risk | Immediate page, appoint incident commander as needed, begin mitigation and provide incident cadence updates | 24/7 on-call, incident channel/bridge |
| **P2 – High** | Major within limited scope; wide Moderate; trend that could quickly become P1 | On-call team prioritizes within shift, assesses scope, and monitors escalation | On-call or high-priority queue |
| **P3 – Medium** | Limited Moderate or wide Minor with workaround | Create ticket with owner and due date; track during business hours | Ticket/operations group |
| **P4 – Low/Info** | Minor, no significant impact, or merely an observation signal | Log, dashboard, or improvement backlog; no page | Dashboard/logs/standard ticket |

Acknowledgement and resolution timeframes must be specified separately according to on-call policy. Do not assume P1–P4 labels mean the same thing across every organization. Clearly state which P1/P2 alerts require after-hours paging and who is responsible for receiving them.

## 7. Separating Severity from Priority When Queuing Work

After classifying severity, determine priority to choose execution order. Consider:

1. Severity and the number of currently affected users/transactions.
2. Approaching business deadlines or SLAs about to be breached.
3. Rate of spread and error budget consumption potential.
4. Dependencies: whether the incident could degrade many other services.
5. Effort and safety of mitigation measures.

Examples:

| Work Item | Severity | Possible Priority | Reason |
|---|---|---|---|
| Payments recording duplicate transactions for a small tenant group | P1 | Immediate P1 | Irreversible data/financial risk despite narrow reach |
| Site-wide slow search with cache fallback and primary SLO still met | P3 | P2 if major business event is approaching | Wide reach but mitigated; deadline increases urgency |
| One replica restarts while service is healthy with spare capacity | P4 | P4 | No user impact; continue observing |
| Invoice processing backlog will miss send deadline in 30 minutes | P2 | P1/P2 depending on obligations and processing capacity | Imminent deadline may push handling ahead |

Priority can change when deadlines or resources shift. Severity changes only when evidence of impact or risk changes; do not raise or lower severity merely to reorder the backlog.

## 8. Examples of Applying the Matrix

### Example A: Checkout Outage Across Multiple Regions

Users cannot complete payments in three regions; failed request rate climbs rapidly, no workaround exists, and SLO burn rate is very high. Impact is Critical, reach is wide: classify as P1. Page Commerce On-call, open an incident, and evaluate rollback/failover.

### Example B: One Tenant Cannot Export a Key Report

Reporting for an enterprise tenant fails, but source data is intact and can be safely re-run the next day. Impact is Moderate or Major depending on contractual deadlines; reach is small. Typically P2 or P3 based on criticality and deadline, not automatically P1 just because the tenant is high-value.

### Example C: One Region Loses Login Functionality

Users in one region cannot log in, but they can fail over to another region without losing sessions or data. Impact is Major, reach is limited: typically P2. If failover stops working, affected user count rises rapidly, or that region serves an entire critical user group, escalate to P1.

### Example D: High CPU While Experience Remains Good

CPU on one node reaches 95%, but request success rate, latency, and spare capacity remain within bounds. This is an infrastructure signal that may warrant monitoring, with no user impact yet: P4. If capacity drains quickly and threatens imminent disruption, reassess based on impending risk.

### Example E: Data Discrepancy in a Small Batch of Transactions

Some transactions are recorded with an incorrect status. Even though the percentage is low and only a small group is affected, data/financial consequences may be hard to reverse: classify as P1 until isolated and prevented from generating further errors. Remediation may require a separate reconciliation process once the bug is stopped.

## 9. Handling Incomplete Data

The system cannot always measure unique users or full reach immediately. When data is missing:

- State what is known: service, endpoint, region, error ratio, transaction count, or duration.
- Record what is unknown: tenant count, unique users, spread, or root cause.
- Use proxy signals such as synthetic checks, gateway metrics, business events, and customer support feedback.
- Set a reassessment time and assign responsibility for updating severity.
- If there are signs of risk to data, security, or core functionality, pick a temporary level protective enough for users while verifying.

Do not assume "no data" means "no users affected." Also do not keep P1 indefinitely solely due to missing telemetry; take concrete action to gather evidence and review by a deadline.

## 10. Operational Workflow for Using the Matrix

When an alert fires or an incident is reported, the on-call responder can follow this sequence:

1. **Identify symptoms:** which alert is firing, which SLI is breached, start time, and whether the signal is reliable.
2. **Identify users/flows:** which service, region, endpoint, tenant, or business action is affected.
3. **Measure impact and reach:** counts, ratios, duration, trend, data integrity, and workaround feasibility.
4. **Consult the matrix:** select an initial level from impact × reach.
5. **Apply adjustment factors:** core functionality, irreversible risk, deadlines, and spreading trend.
6. **Choose priority and route:** page or ticket to the right owner, set ACK and escalation timeframes.
7. **Record rationale:** save evidence, assumptions, unknowns, and reasons for upgrading/downgrading severity.
8. **Reassess:** update when reach, impact, or recoverability changes; notify alerted teams.

Severity must be reassessed throughout an incident. An initial P2 bug can become P1 as it spreads; a P1 can be lowered once a safe workaround is active and impact is contained. Record timestamps and evidence for every change to keep the timeline consistent.

## 11. Severity Decision Record Template

Use the following template in an incident or ticket:

```text
Service:
Environment / region:
Observed symptom:
Affected user journey:
Affected users / tenants / transactions:
Scope and denominator:
Impact level: Critical / Major / Moderate / Minor
Reach: Wide / Limited / Small / Unknown
Workaround:
Data integrity / security risk:
Duration and trend:
Initial matrix result: P1 / P2 / P3 / P4
Severity adjustment and reason:
Final severity:
Priority / response deadline:
Owner / on-call route:
Next reassessment time:
Evidence links:
```

This template helps different on-call shifts make explainable and auditable decisions. Do not fabricate user numbers if no reliable data source exists; enter `Unknown` and assign someone to verify.

## 12. Matrix Quality Checklist

Before rolling out broadly, review:

- [ ] Each impact level is described by user outcomes, not just technical metrics.
- [ ] The matrix considers both severity of effect and user/flow reach.
- [ ] Specific rules exist for data corruption/loss, security, and core functionality.
- [ ] Workarounds only count when safe and genuinely usable.
- [ ] Ratios and counts use the same denominator, filters, and time window.
- [ ] Severity is separated from priority and handling deadlines.
- [ ] Each level has a clear route, ACK timeframe, and escalation path.
- [ ] There is a way to record unknown data and reassessment times.
- [ ] Real examples exist for teams to calibrate thresholds per product and SLO.
- [ ] Decisions to raise/lower severity carry evidence and are stored in the incident timeline.

After operating with the matrix, compare severity decisions across teams, P1/P2 page rates, misclassification counts, ACK times, and actual impact levels. If teams frequently disagree, clarify Critical/Major definitions, reach thresholds, and workaround examples. If many P1s require no urgent action, review impact evaluation; if severe incidents are frequently ranked P3/P4, improve signals and escalation rules.

A useful severity matrix must help on-call responders answer: what capability users have lost, how extensive the damage is, which scope is affected, and how fast a response is required. When grounded in evidence and calibrated per service, the matrix produces consistent decisions and helps operations prioritize the incidents that truly threaten user experience.
