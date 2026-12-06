# Finalizing the Timeline and Known Impact Scope

Once users are back on the service and the on-call team prepares to close the incident, unanswered inconsistencies often remain: **When did the incident actually begin?** Did alerts fire before or after customer reports? Rollback ran at 09:12, yet when did user requests truly recover? Which tenants, regions, features, and transactions were affected? How much work is delayed or still has an unknown outcome?

**Finalizing the timeline and known impact scope** is the process of building an *evidence-based* narrative containing the timestamp, source, and confidence level of each conclusion, while quantifying or describing affected subjects with **clear denominators and measurement boundaries**. This is not rewriting logs to make the story look neat. A solid finalized record preserves what is known, marks what is only estimated, and hands off unresolved exceptions.

In the **Incident Closure** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module, this skill connects detection, impact severity classification, *Incident Command*, investigation, mitigation, and recovery verification to closing announcements, blameless postmortems, runbook improvements, and drills. A unified timeline and impact scope ensure that the same incident has **a single verifiable set of facts**, rather than each team remembering a different version.

**Learning Objectives**

1. Distinguish **impact onset, detection, incident declaration, mitigation, recovery, incident closure**, and command execution timestamps.
2. Synthesize events from monitoring, logs, traces, audit/change records, tickets, customer reports, and data reconciliation without turning hypotheses into facts.
3. Attach timestamps, timezones, precision, sources, and confidence levels to each milestone; recognize clock skew, event-time, and ingestion-time.
4. Define impact scope by user journey, API, tenant, region, client, time range, and data impact.
5. Quantify business outcomes, rejections, delays, pending items, and lost/duplicate events; avoid double-counting from retries or dropping samples that skew conclusions.
6. Lock a snapshot at closure with approval authority, preserving unknowns and an amendment mechanism when late evidence arrives.

## 1. What Does "Finalizing" Mean—and What Does It Not Mean?

**Finalizing the timeline** means confirming a version of the record with sufficient evidence for the on-call team to announce status, report impact, and hand off to post-incident analysis. At minimum, a finalized record contains:

- Consistently defined milestones ordered by normalized timestamps.
- Descriptions of **what was observed** separated from **causal hypotheses** and **team decisions**.
- Evidence sources, applicable scope, precision, and the person responsible for verification.
- User/service impact estimates along with calculation methodology and data limitations.
- Unknowns, potential late-arriving consequences, owners, and next check milestones.
- Version tag, finalization timestamp, approver, and procedures for subsequent additions/amendments.

It does **not** mean every event has been discovered, root cause has been proven, or every off-system impact has an exact number. If additional affected transactions are discovered after closure, the record should be **updated in a controlled manner preserving version history**, rather than silently editing the old record to pretend everything was known from the start.

### Three Layers of Information That Must Not Be Mixed

| Layer | Example | How to Record |
|---|---|---|
| **Observed event** | "09:06 UTC, alert checkout-success-rate transitioned to firing." | Timestamp, source, metric/rule, scope |
| **Hypothesis or interpretation** | "Errors may stem from deploy v2 at 09:00." | Label as *hypothesis*, supporting/contradicting evidence, and confidence |
| **Decision and action** | "09:12 UTC, IC approved rollback; 09:13 controller received command." | Approver, operator, before–after change, verification result |

A sentence like "deploy broke checkout at 09:00" can be wrong about both **causality** and **impact onset** if deployment happened at 09:00 but the first error was observed at 09:03 and other hypotheses remain. Keep events separate until linking evidence exists.

## 2. A Set of Milestones Requiring Consistent Definitions

Organizations may use different status names. Before calculating duration metrics, the Incident Commander (IC) should confirm the **official definitions** in the current process. The table below is a reference set of milestones.

| Milestone | Working Definition | Common Evidence | Should Not Be Confused With |
|---|---|---|---|
| **Impact onset** | Earliest time with reliable evidence that users/data began experiencing impact within the defined scope | Failed requests, business SLIs, corroborated tickets, anomalous transactions | Deploy time or internal error start |
| **Detection** | When the team/system receives a signal of impact needing attention | Firing alert, customer report, on-call acknowledgment | When alert was configured or metric written late |
| **Triage/declare** | When the team verifies and declares an incident per process | Incident record, SEV assignment, chat/audit | First occurrence of an error |
| **Coordination started** | Incident Command is active, roles assigned, and objectives aligned | IC log, response channel, role assignments | Detection if coordination had not yet begun |
| **Mitigation started** | Command/proposal is executed | Change ticket, flag revision, deploy/audit | When the change actually takes effect |
| **Mitigation effective** | Routing, feature, worker, or actual traffic changes | Traffic telemetry, config propagation, serving replicas | Control-plane API returning success |
| **Mitigated** | Evidence shows damage level is controlled to a temporarily acceptable state | User SLI, error drop, data safety, guardrails | System is fully restored |
| **Core recovered** | Critical journeys operate correctly and stably within an appropriate window | Valid completions, p95/p99, reconciliation, downstream load | No secondary jobs/features affected |
| **Fully restored** | Remaining features/impact have returned to the defined service level | No degradation, backlog and data handled per policy | All long-term improvements completed |
| **Closure** | Authorized role locks the record, residual risks and responsibilities handed off | Closure decision, minutes, status update | Impact end or root-cause fix time |

**A milestone may not be known precisely.** When exact impact onset cannot be found, record an interval, such as "between 09:02 and 09:04 UTC, estimated from 1-minute monitoring buckets", rather than fabricating 09:02:00 as a second-precision confirmed event.

### 2.1. Release Time Is Not Automatically Incident Onset

A release may finish before traffic hits the buggy feature, or a bug may only surface with a rare payload. Conversely, an incident may have started before deploy because a dependency was degrading. Record separately:

- When the deploy/feature flag changed.
- When the first erroneous request behavior was observed.
- When the SLI crossed a meaningful threshold.
- When the team received the signal and declared the incident.
- The final verification milestone confirming impact ended within that scope.

In the postmortem, this sequence serves as investigation input; do not use chronological order alone to assert causality.

### 2.2. Rollback Time Does Not Equal Recovery Time

The controller may receive the rollback command at 09:12, new pods become Ready at 09:15, new requests shift to the healthy revision at 09:18, yet old WebSockets/sessions persist until 09:22. If checkout only meets business thresholds and data safety from 09:24, record **all of those milestones**, rather than reporting "resolved 09:12" simply because the rollback command succeeded.

### 2.3. Duration Formulas Must Include Definitions

For example, in a system defining:

\[
T_{\mathrm{detect}} = t_{\mathrm{detect}} - t_{\mathrm{impact\ onset}},
\]
\[
T_{\mathrm{restore}} = t_{\mathrm{core\ recovered}} - t_{\mathrm{impact\ onset}}.
\]

If outage impact began at 09:03, was detected at 09:06, and core flow recovered at 09:24, detection delay is 3 minutes and time from impact to core recovery is 21 minutes, **under the illustrative definition**. Different organizations define MTTD, MTTR, and TTR using different start/end points; reports must state definitions and avoid using such acronyms carelessly as if they were universal.

## 3. Normalizing Time: UTC, Timezones, Clock Skew, and Ingestion Delay

### 3.1. Use Timestamps with Explicit Timezones

Prefer ISO 8601 format with offsets, such as `2026-11-20T09:06:00Z` or `2026-11-20T16:06:00+07:00`. Both values denote the exact same instant in the example. When finalizing a cross-region timeline, use **one standard reference** (usually UTC) and optionally display local time in user-facing announcements.

Never write simply "09:06" across multiple regions or shifts. Never mix local machine time with Slack, job scheduler, and cloud console times without checking timezone/daylight-saving offsets. **Event ordering can appear falsely inverted** if sources log with different offsets.

### 3.2. Distinguishing Timestamp Types

| Type | Meaning | Risk When Treated as Occurrence Time |
|---|---|---|
| **Event time** | When the event actually occurred at the source | Source clock drift, timestamp stamped at an unintended point |
| **Ingestion/received time** | When the collector/broker received the event | Logs/telemetry buffered, queued, batched, or delayed by network |
| **Observed time** | When a human/tool observed and logged it | May lag behind the event, imprecise due to human reaction |
| **Decision time** | When the IC approved an option | Does not equal when the change was applied |
| **Applied/effective time** | When config/actual behavior changed | May differ across instances/regions/clients |
| **Recorded/edited time** | When someone updated the incident record | Not the actual impact time |

For instance, logs arriving at a collector 4 minutes late will make "first log received" appear after the impact. To infer onset from logs, use **event timestamps** when the source is reliable, inspect event IDs/traces, and attach uncertainty bounds when exact measurement is impossible.

### 3.3. Handling Clock Skew and Missing Data

In multi-region systems, client devices and some services may have skewed clocks. When a trace shows a response arriving before a request or a webhook bears a mismatched timestamp, do not rush to reorder by intuition. Instead:

1. Compare source clocks against time synchronization systems or reliable log milestones.
2. Use causal ordering from request IDs/traces, queue offsets, event sequences, or change revisions when timestamps lack precision.
3. Record **estimated precision** and error margins, such as ±30 seconds, when justified.
4. Use **time intervals** when you only know an event happened between two measurements.
5. Do not fabricate second-level precision from 5-minute metric buckets or human-recalled timestamps.

**The goal is trustworthy ordering and bounded error**, not forcing all sources into an artificial, perfectly exact second-by-second chain.

## 4. Collecting Evidence Without Mixing Observation and Interpretation

Incident data sources are often incomplete, have differing latencies, and cover different scopes.

| Source | Good For Confirming | Limitations to Record |
|---|---|---|
| **Edge SLIs/metrics** | Timing and rate of incoming requests, admitted/rejected, errors by route/region | May miss users unable to reach the edge |
| **Application logs** | API behavior, app errors, operation IDs, processing states | Sampling, dropped logs, clock skew, missing client-side failures |
| **Distributed traces** | Call chains, slow hops, retries, specific timestamps | Does not cover all requests; sampling may be biased |
| **Deployment/config audit** | Who changed flag/route/revision, when controller accepted it | Command acceptance does not prove traffic shifted |
| **Queue/broker** | Enqueue/dequeue, offsets, ACKs, DLQ, oldest age | Shrinking queue depth does not necessarily mean successful processing |
| **Database and reconciliation** | Transaction states, replication lag, writer ownership, duplicates/missing | Reconciliation may lag, requires restricted access |
| **Vendor status/webhooks** | External gateway transactions, callback events, quotas | Event time and delivery time may diverge |
| **Support tickets/status page** | User experience, reported regions/tenants, sent notices | Self-selected sample, reports arrive late or lack detail |
| **Incident chat/voice notes** | Decision milestones, hypotheses, responder observations | Manual notes may be incomplete/ambiguous; do not prove machine state |

### 4.1. Using a Traceable Evidence Table

Each milestone should include **event, timestamp/precision, source, evidence status, scope, and verifier**. Example:

| ID | UTC Time | Description | Evidence | Confidence |
|---|---|---|---|---|
| E01 | 09:00:20 | Revision v2 rollout reached deploy completed | Deployment audit, revision | High for deployment; insufficient for impact |
| E02 | 09:02–09:04 | Checkout errors began rising in region A | 1-min edge metrics bucket, sampled traces | Interval estimate; exact second unknown |
| E03 | 09:06:10 | Alert checkout-success-rate firing | Alert log | High for detection at alerting system |
| E04 | 09:09:00 | IC declared SEV per policy | Incident channel/record | High |
| E05 | 09:12:30 | IC approved rollback and executed change | Change audit | High for action |
| E06 | 09:18–09:19 | New requests left revision v2 | Routing telemetry and traces | High within scope of new requests |
| E07 | 09:24–09:26 | Checkout valid completions met recovery threshold | Regional SLI, business checks | Dependent on window and methodology |

Values merely illustrate formatting. **Do not automatically infer that E01 caused E02** without evidence distinguishing competing hypotheses.

### 4.2. Recording Evidence-Backed Confidence Levels

Avoid assigning "high" by gut feeling. A simple scheme:

- **Confirmed:** timestamp and content come from a reliable direct source or consistent independent sources.
- **Estimated:** inferred from bucketed metrics, bounded between two observations, or derived from sampled data; must state error margin/range.
- **Unknown:** lacks sufficiently reliable sources, sources conflict, or depends on late-arriving reconciliation.
- **Hypothesis:** unverified causal explanation; do not count as a confirmed fact.

Specific definitions vary across organizations. The key is **separating timestamp certainty from causal certainty**: deployment time may be confirmed while the deploy → outage link remains uncertain.

## 5. Building a Unified Timeline from Multiple Sources

A practical workflow when preparing for closure:

1. **Lock incident scope:** services, journeys, regions/tenants, initial search window, and data types to inspect.
2. **Build response milestone list:** detection, declare/SEV, changes, mitigation, recovery, handoff from the incident record.
3. **Add impact milestones:** from SLIs, request/transaction logs, customer reports, and reconciliation; trace backward before the alert to find onset.
4. **Normalize timestamps:** to a single timezone/format; distinguish event-time, ingestion-time, and observed-time.
5. **Attach evidence IDs/links:** do not just paraphrase; save queries, time ranges, and sources.
6. **Resolve conflicts:** prioritize the source suited to the question; note limitations instead of deleting conflicting evidence.
7. **Tag phases and certainty:** impact onset, escalation, mitigation applied/effective, recovered, closure.
8. **Obtain relevant owner confirmations:** app, SRE, data, Customer Support, and IC per incident severity.
9. **Freeze version and unknowns:** lock snapshot with owners for items needing follow-up checks.

### General Workflow

```mermaid
flowchart TD
    A["Gather logs, metrics, audits, tickets, incident notes"] --> B["Normalize timezone and timestamp types"]
    B --> C["Separate FACT / HYPOTHESIS / DECISION"]
    C --> D["Attach source, certainty level, and time range"]
    D --> E["Build timeline: onset → detect → declare → mitigate → recover → close"]
    E --> F["Verify impact by user journey, region, tenant, and data"]
    F --> G{"Conflicting sources or unclear scope?"}
    G -->|Yes| H["Preserve uncertainty range, assign owner for evidence, do not guess"]
    H --> I["IC/owner review and record exceptions"]
    G -->|No| I
    I --> J["Freeze closure version with provenance"]
    J --> K["Controlled amendments when late evidence arrives"]
```

### Handling Two Sources Showing Different Times

For example, the deploy audit shows 09:11:50 UTC while chat says "rolled back" at 09:11. The responder may have announced **intent or start of action**, whereas the audit marks **completion**—neither source is necessarily wrong. Separate the event types:

- Rollback decision: chat/incident log 09:11.
- Command sent: tool audit 09:11:30.
- Controller acknowledged: audit 09:11:50.
- New requests actually shifted to old revision: routing metrics 09:13–09:14.

The timeline only needs to explain decisions and impact cleanly, without forcing these four timestamps into a single number.

## 6. Defining Impact Scope: "Who, What, Where, When?"

Saying "5xx spiked for 20 minutes" does not reveal which customers failed to complete their tasks. **Impact scope** (*blast radius/impact scope*) should describe at least:

| Dimension | What to Clarify | Example |
|---|---|---|
| **Service/feature** | Broken/degraded components and user journeys | Checkout, order status lookup, report generation |
| **Impact type** | Hard error, latency, stale data, intentional rejection, pending, wrong result | 503, timeout, pending order, delayed loyalty points |
| **Geography/infra** | Affected regions, AZs, clusters, routes, revisions | Region A, one AZ, canary v2 |
| **Customers** | Tenants, tiers, client types, app versions, accounts if permitted | A tenant cohort, older mobile app versions |
| **Time range** | Start/end of impact for **each feature/group** | Checkout errors 21 mins; reports delayed 45 mins |
| **Magnitude** | Count or rate of affected real operations | X failed transactions, Y pending, rate over original requests |
| **Data** | Duplicate/missing/unknown transactions, lag, data freshness | 12 payment statuses awaiting reconciliation |
| **Dependencies/propagation** | External services, queues, downstream, or failover regions | Writer DB, reporting workers, region B |
| **Post-recovery state** | Workarounds, backlog, customers still needing support | Feature flag OFF, queue still draining |

### 6.1. "Deployed in Region A" Does Not Mean "Everyone in A Was Affected"

A bug appearing only in checkout v2 for a subset of requests has a smaller scope than all region A traffic. Conversely, a shared database writer can cause region B to fail even if only one app canary in A changed. Evaluate **actual dependency paths and traffic distribution**, not just where the faulty resource sits.

### 6.2. Direct and Indirect Scope

- **Direct:** checkout requests failing, timing out, rejected, or returning wrong results during the incident window.
- **Indirect:** backed-up report jobs, support tickets handled, stale caches, delayed notifications.
- **Late-arriving:** payment confirmation webhooks, expired queue messages, callbacks arriving after core recovery.

Groups may **overlap**. A customer experiencing both a checkout timeout and delayed loyalty points should not automatically count as two unique customers; you can report **impacted occurrences** and **unique customers** separately if valid identifiers exist.

### 6.3. "Known" Scope Has Boundaries

Sometimes telemetry cannot determine users who never reached ingress or clients that abandoned locally. An honest report should read:

> "Confirmed impact on 510 operations with failed outcomes out of 2,400 deduplicated operations recorded at the edge. Operations that failed to reach the edge are unmeasured; supplementary checks with client-side telemetry and support reports are underway."

Do not turn "510 recorded failures" into "exactly 510 affected users" if one user can make multiple operations or unmeasured requests exist.

## 7. Choosing the Right Denominator and Impact Unit

### 7.1. Non-Interchangeable Measurement Units

| Unit | Meaning | Misinterpretation Error |
|---|---|---|
| **HTTP request** | A call at a single layer | Retries generate multiple requests per user action |
| **Logical operation** | A business operation with a stable ID or key | Not every user performs only one operation |
| **Unique user/tenant** | Count of identifiers with at least one verified impact | Requires privacy handling, missing IDs, multi-device/accounts |
| **Session** | A user session or connection | Sessions can span multiple journeys or outlast the incident |
| **Transaction** | Business transaction, typically with a final outcome | Pending or committed with late callback requires reconciliation |
| **Message/job** | Asynchronous work accepted/processed | Queue depth shrinking does not mean jobs succeeded |
| **User-minute / affected-minute** | Aggregate impact duration metric when data supports it | Easily misestimated when users are not continuously active |

Depending on the goal, you may report **request error rate**, **incomplete logical operations**, and **confirmed affected tenants** together. Always state the **unit, source, and time window** for each metric.

### 7.2. Classifying Business Outcomes to Avoid Double-Counting

At a specific snapshot timestamp, each original operation should fall into one state per the business contract:

1. **Completed correctly:** business side effect confirmed complete and valid.
2. **Failed definitively:** confirmed final failure.
3. **Pending/unknown:** accepted/sent without a reliable final outcome yet.
4. **Rejected/not admitted:** refused before the system accepted processing responsibility.
5. **Indeterminate/unobserved:** insufficient telemetry to classify into the above.

States can **transition over time**. A payment pending at 09:24 may become completed at 09:40 via callback; reports must include the **snapshot timestamp**. Never add pending to failed and then later also add completed as if they were two separate transactions.

### 7.3. Illustrative Calculation Example

Suppose during an incident window, edge and order systems identify **2,400 unique logical checkout operations** by verified key. At the 09:24 UTC snapshot:

| Outcome | Operations |
|---|---:|
| Completed validly | 1,590 |
| Failed definitively | 510 |
| Pending/unknown | 300 |
| **Total observed and classified** | **2,400** |

The valid completion rate **within the observed set** is \(1{,}590/2{,}400=66.25\%\); definitive failures are \(510/2{,}400=21.25\%\); unknown is \(300/2{,}400=12.5\%\). Do **not** call the remaining 33.75% "permanent failures", since 300 operations are still pending. These figures also do **not** reflect users unable to reach the edge if the data source does not observe them.

By the 10:05 UTC snapshot, suppose all 300 pending items are reconciled: 280 completed validly, 20 failed definitively. With no new operations in the original cohort, the final tally is:

| Post-Reconciliation Outcome | Operations |
|---|---:|
| Completed validly | 1,870 |
| Failed definitively | 530 |
| Remaining pending | 0 |
| **Total in same original cohort** | **2,400** |

Impact does **not vanish** when an operation completes late: users may still have endured waits exceeding commitments, which should be recorded as **delayed completion** when data allows. The finalized record should keep both the **recovery snapshot** and the **reconciliation result**, rather than overwriting the earlier snapshot as though known from the start.

### 7.4. Rate Formulas and Impact Area

For a defined cohort and time period:

\[
\text{Valid completion rate} =
\frac{\text{correctly completed logical operations}}{\text{observed original logical operations}}.
\]

If only gateway request counts exist, label it **request success rate**, not user success rate. If load exists per interval \(i\), affected operations can be estimated by summing confirmed-failed items across buckets, provided you **deduplicate retries** and use matching windows.

When measuring "impact duration", specify **when a user or operation starts and stops being counted**; never sum 5xx counts across minutes and call that unique customers. Aggregate measures like affected-user-minutes are only useful when cohort, impact state, and approximation method are clearly defined.

## 8. Determining Impact Start and End per Cohort

An incident does not necessarily have a single uniform impact interval.

### Example of Two Groups Recovering at Different Times

| Group/Journey | Impact Start | Core Impact End | Remainder |
|---|---|---|---|
| New checkout requests in region A | Estimated 09:03 UTC | 09:24 UTC once valid completions stabilize | Some older operations pending reconciliation |
| Clients holding old sessions/revision | 09:03 UTC for active connections | 09:28 UTC when reconnect/drain confirmed | Subset of clients lacking direct telemetry |
| Loyalty points pipeline | 09:12 UTC when concurrency was reduced | 10:05 UTC or later per queue progress | Clearly report backlog and deadline |
| Payment-related support | When users start contacting | As individual cases/reconciliations close | API health should not be treated as end of support |

**Finalizing a "core recovered" milestone remains valid** if the main flow meets criteria, provided the report distinguishes late-arriving consequences. Do not stretch the checkout outage window until all background analytics finish if the two impact types have different commitments and definitions; equally, do not erase the backlog from the impact scope.

### Determining Onset Without the First Failed Request

If the 09:00–09:05 SLI bucket shows errors without identifying which request failed first, record **onset within that bucket** and use reliable traces/logs to narrow it if available. If a customer ticket at 09:01 states transactions have failed since 08:55, treat it as a lead to investigate rather than declaring 08:55 confirmed onset without supporting logs or state records.

## 9. Building an Impact Scope Table Instead of a Vague Aggregate Number

For multi-region/multi-tenant systems, a scope table is usually far more useful than "roughly 20% of customers affected".

| Segment | Verified Impact | Time Range | Evidence Source | Unknowns |
|---|---|---|---|---|
| Region A / checkout v2 | Elevated timeouts and operation failures | 09:03–09:24 UTC (estimated onset) | Edge, traces, operation ledger | Requests not reaching edge |
| Region A / old sessions | Requests could still hit faulty revision post-rollback | Until 09:28 UTC | LB connection metrics, client reconnect logs | Some clients do not emit telemetry |
| Region B / checkout | No elevated errors in measured sample; received failover load if applicable | Per recorded observation window | Region dashboard, DB capacity | Synthetic/client coverage |
| Reporting/loyalty jobs | Delayed processing due to reduced concurrency | 09:12–verified resume milestone | Queue, scheduler, DLQ, job records | Late outcomes under reconciliation |
| Payment callbacks | Some operations remained pending | Until reconciled | Ledger, vendor status, webhooks | Unreceived callbacks if any |

Note: **"no error increase observed" applies only within the stated monitoring scope**; it does not prove zero users in region B were affected. When publishing an affected-tenant count, verify the definition of "impacted tenant": at least one failed operation, error rate above threshold, or feature degradation?

### Concentrated Impact vs. System-Wide Average

A 1% system-wide error rate can be 100% failure for a tenant representing 1% of traffic. Reporting only 1% obscures that tenant's experience. Do this instead:

- Break down by **justified cohorts**: tenant/region/version/operation.
- Report both **rate** and **denominator**, especially for low-traffic groups.
- Avoid exposing identifying customer data without authorization; use aggregates/cohorts and access-controlled links.
- State how cross-region operations or retried operations routed elsewhere are handled to prevent double-counting.

## 10. Reconciling Scope Against User Reports and Non-HTTP Impact

Users do not always generate HTTP requests logged where responders are watching. Possibilities include:

1. DNS failures preventing clients from reaching ingress.
2. Mobile apps losing connectivity, failing on-device, or masked by SDK retries.
3. Browsers hanging until users abandon before an operation ID is created.
4. Provider webhooks arriving outside the incident window.
5. Batches or queues accepted before the outage whose business effects occur later.
6. Support systems logging errors missing from backend logs due to sampling/dropped telemetry.

Therefore, scope reporting should have **two tiers**:

- **Confirmed by direct data:** behavior backed by records reliable enough to count and identify safely.
- **Suspected or unmeasured:** credible reports lacking sufficient data for exact counts.

If extrapolating from sampling, state the method, sample rate, assumptions, and confidence interval rather than presenting it as an exact census. Specifically avoid estimating lost revenue solely from an HTTP error rate without conversion baselines, order values, and appropriate business data.

## 11. End-to-End Scenario: Finalizing Timeline for Checkout Errors

**Purely illustrative context:** On 2026-11-20, an e-commerce platform releases revision `checkout-v2` in region A. The new version adds a synchronous call to the recommendation service during checkout; a slow dependency causes requests to hold connections longer and trigger retries. On-call rolls back, monitors the core flow, reconciles transactions, and prepares for closure.

All timestamps below are in **UTC**; figures only illustrate documentation methodology, not production data or default SEV thresholds.

### 11.1. Observation and Decision Timeline

| UTC Time | Event | Type | Source/Certainty |
|---|---|---|---|
| 09:00:20 | Revision v2 marked completed by rollout controller | Technical observation | Deployment audit; confirmed |
| 09:02–09:04 | Checkout failures in region A begin rising, onset estimated around 09:03 | Impact, interval | Edge buckets + traces; estimated |
| 09:06:10 | Checkout completion rate alert fires | Detection | Alert history; confirmed |
| 09:09:00 | On-call verifies, IC declares incident and SEV per policy | Decision | Incident record; confirmed |
| 09:10:30 | Traces show many checkouts waiting on Recommendation path | Diagnostic evidence | Sampled traces; strong but not sole root-cause proof |
| 09:12:30 | IC approves v2 rollback and reducing retries on optional branch | Decision | Change log; confirmed |
| 09:13:10 | Rollback command accepted by controller | Action | Audit; confirmed |
| 09:18–09:19 | New requests mostly stop reaching v2; some old sessions remain | Effective behavior | Routing metrics; confirmed within scope |
| 09:24–09:26 | Valid checkout completions return to acceptable threshold in locked window | Core recovered | SLI/transaction check; window-bounded precision |
| 09:28 | Old session connections to v2 drained per available telemetry | Residual impact end | LB connection metrics; measurement scope limit |
| 09:31 | Team confirms list of 300 pending operations from earlier snapshot | Data consequence | Operation ledger; confirmed at snapshot |
| 10:05 | 300 pending operations classified via reconciliation: 280 completed, 20 failed | Reconciliation | Ledger + vendor; confirmed by matched sources |
| 10:20 | IC finalizes timeline/impact snapshot and hands off controlled follow-ups | Closure decision | Incident record; confirmed |

### 11.2. Why Are There Multiple "End" Milestones?

- **09:18–09:19:** route shift effective for new requests, *not* all users healthy.
- **09:24–09:26:** core checkout flow meets recovery criteria within the observation window.
- **09:28:** lingering old connections drained within available telemetry.
- **10:05:** backlog of *uncertain transactions* in the reconciled set classified.
- **10:20:** closure decision approved after handoff and communications.

If the organization marks "resolved" at 09:24 and "closed" at 10:20, explicitly state these are **two states with different definitions**, not conflicting numbers. Every duration report must specify the exact pair of milestones used.

### 11.3. Calculating Impact by Logical Operation

Suppose 2,400 deduplicated original operations were recorded by the edge and order system in the defined impact window. The 09:24 snapshot shows 1,590 completed, 510 failed definitively, 300 pending. After reconciliation at 10:05, 280 pending became completed and 20 became failed. The finalized record should report:

- **2,400 observed original operations** in the defined cohort and time range.
- **530 definitive failed operations** in the cohort after reconciliation.
- **1,870 final completed operations**, of which **280 completed late** relative to the recovery snapshot.
- Operations unmeasured because they never reached the edge or lacked telemetry listed as **data limitations**, without adding arbitrary guesses.
- Total **does not equal 2,400 unique users**, and 530 failed operations do not equal 530 unique customers.

If the 280 late-completing operations exceeded latency commitments, they still represent **latency impact**. An additional statistic for delayed completions can be reported when accurate deadline data exists, avoiding lumping them all into "unaffected".

### 11.4. Analyzing Secondary Impact

After rollback, a loyalty pipeline also had its concurrency reduced to protect the database. If the backlog stays within retention and has an assigned owner, **loyalty updates delayed** can be recorded as an indirect impact, along with duration, job count, oldest age, deadline, and tracking path. Never assume checkout completion means loyalty entitlements are already updated.

### 11.5. How to Write the Finalized Summary

> "The incident primarily affected checkout in region A from approximately 09:03 UTC (onset estimated from 1-minute metrics) until the core flow met recovery criteria in the 09:24–09:26 UTC window. Alert fired at 09:06, incident declared at 09:09. Rollback was accepted at 09:13, and new requests left revision v2 around 09:18–09:19. Among 2,400 observed and deduplicated logical operations, 530 ended in definitive failure; 280 completed after the recovery snapshot and should be reflected as delayed experience. Impact not reaching the edge is unmeasured. Payment data has been reconciled for the recorded cohort; remaining loyalty backlog has been handed off with an owner and deadline. IC closed active coordination at 10:20 UTC per confirmed criteria and process."

This summary clearly states **what is confirmed, what is estimated, which cohort was measured, and what remains unknown**, without forcing a single-cause claim from the timeline alone.

## 12. Pseudocode to Deduplicate Retries Before Counting Impact

The Python snippet below only illustrates **how to think about aggregation**; it does not run on real data and is not a production library. In practice, operation states must come from trusted business sources, handling late-arriving events and policy time boundaries.

```python
from collections import defaultdict

# Each row is an attempt/event linked to a logical operation.
# Only use operation_id when designed to be stable across retries.
rows = [
    {"operation_id": "op-101", "attempt": 1, "status": "timeout"},
    {"operation_id": "op-101", "attempt": 2, "status": "completed"},
    {"operation_id": "op-102", "attempt": 1, "status": "failed"},
    {"operation_id": "op-103", "attempt": 1, "status": "pending"},
]

attempts_by_operation = defaultdict(list)
for row in rows:
    attempts_by_operation[row["operation_id"]].append(row)

summary = {"completed": 0, "failed": 0, "pending": 0}
for operation_id, attempts in attempts_by_operation.items():
    states = {attempt["status"] for attempt in attempts}

    # Minimal model: real systems must reconcile final outcome, not
    # infer solely from response ordering or client status.
    if "completed" in states:
        summary["completed"] += 1
    elif "pending" in states or "timeout" in states:
        summary["pending"] += 1
    else:
        summary["failed"] += 1

print("logical_operations", len(attempts_by_operation))
print("classified", summary)
```

**Important caveat:** in real systems, "prioritize completed if completed exists" **does not automatically guarantee data correctness**. Two attempts may cause *two duplicate side effects*; a "completed" response might mismatch the final transaction ledger; a timeout might have committed. Therefore, final outcomes must rely on **ledger/source-of-truth, idempotency, reconciliation, processing contracts**, and snapshot timestamps—not just log status sets. The example only illustrates that two attempts are not necessarily two operations.

### Do Not Count Unique Users by Request ID

Request IDs usually differ across retries; operation IDs must be stable per business semantics. To count unique users/tenants, you need valid identifiers, access permissions, and dedicated deduplication rules. **Never** put user IDs, emails, card numbers, or personal data in public reports; reconcile in access-controlled tools and put aggregates and references in the record.

## 13. Incident Command: Who Verifies What Before Finalizing?

| Role | Timeline Responsibility | Impact Scope Responsibility |
|---|---|---|
| **Incident Commander** | Lock milestone definitions, resolve key conflicts, approve snapshot and exceptions | Confirm report scope, reasonable completeness, owners for unknowns |
| **Scribe/Incident Recorder** | Capture decision/command timestamps, normalize timezones, cite sources, maintain versions | Assemble impact table and link evidence |
| **Technical Lead/Service On-call** | Confirm deploy, routing, effective config, recovery SLIs | APIs/regions/revisions, requests/retries, latency, capacity |
| **Data/Domain Owner** | Verify transaction and webhook times, reconciliation lag | Pending, duplicates, missing items, consistency, backlog, stale data |
| **Communications Lead** | Cross-check notice times against reality; avoid timezone mistakes | Accurately describe affected user groups/features, curb speculation |
| **Product/Support** | Provide customer tickets/reports with receipt timestamps | Impact on journeys, entitlements, obligations, off-telemetry cases |
| **SRE/Observability** | Check alert firing, collector lag, query time ranges | Metric coverage, sampling, telemetry loss, edge outages |

In small teams, one person may hold multiple roles. What matters is **who verifies facts and who has authority to finalize**, rather than demanding gut-feel consensus when evidence sources diverge.

### Short Pre-Closure Review Procedure

1. IC reiterates the active definitions of **onset, mitigated, recovered, closed**.
2. Scribe presents the timeline tagged **confirmed/estimated/unknown/hypothesis**.
3. Technical lead verifies config timestamps and effective behavior are not conflated.
4. Data/Business owner verifies impact scope and transaction/job outcomes within their domain.
5. Communications lead checks public statements do not overclaim beyond evidence.
6. IC records **snapshot version, as-of timestamp, approver, uncertainty bounds, and remaining owners**.

If an unknown **materially changes impact severity, customer entitlements, or notification obligations**, do not force closure just to finish paperwork. Escalate to verify or approve limitations per policy.

## 14. When Evidence Sources Conflict

A conflict-resolution table prevents circular debates in the incident channel:

| Conflict | Possible Cause | How to Handle |
|---|---|---|
| Alert fired 09:06, customer reported errors at 09:01 | Detection lagged onset; ticket may be delayed/misremembered | Search edge/traces pre-alert, keep onset range if unconfirmed |
| Deploy "done" 09:00, v2 requests rose from 09:02 | Propagation, canary weights, warm-up | Record deploy done and traffic effective as two milestones |
| App log timestamp later than broker enqueue | Clock skew, log buffering, event/ingestion-time | Check clocks, event IDs/offsets, record uncertainty |
| HTTP errors dropped, Support still gets error reports | Rate limits, old sessions, client-side errors | Measure admitted/rejected, clients/regions, and business outcomes |
| Queue depth dropped, completed jobs did not rise | TTL, DLQ, early ACK, purged messages | Reconcile accepted–completed, maintain data alerts |
| Vendor says transaction succeeded, app logged timeout | Request committed before delayed response | Look up ID/idempotency, process final state with audit |
| One dashboard shows p95 400 ms, another 2 s | Different percentile, scope, query, time range, sampling | Document definition, denominator, window, source; never pick the prettier number |

Do not enforce one rigid **source hierarchy** for every question. Audits prove who changed config; edge metrics check user-facing errors; ledgers are more reliable than HTTP logs to confirm committed transactions. Finalized records must pair **the right source with each type of claim**.

## 15. Late-Arriving Events and Post-Closure Consequences

After closure, you may discover:

- A delayed payment or refund callback webhook.
- Users filing tickets with error evidence inside the incident window missing from logs.
- A missed batch or scheduled run causing missing report data hours later.
- A low-traffic tenant hitting errors hidden by the overall dashboard.
- A data analysis showing an earlier onset than initially recorded.

**Do not silently edit the finalized timeline/impact scope.** Follow these rules:

1. Preserve finalized v1 with its timestamp and approval.
2. Create an updated v2 or amendment recording **new facts, source, changed fields, and rationale**.
3. Assess impact on SEV level, duration, customer notices, legal obligations, and operational metrics.
4. Notify stakeholders per policy when changes are material.
5. If there is **ongoing impact or data risk**, reactivate response per procedure—not merely edit the document.
6. Link the postmortem and action items to the active version while maintaining traceability to the old version.

**Finalizing does not promise the record will never change.** Finalizing means having an accountable snapshot and a clear process when evidence evolves.

## 16. YAML Runbook Template: Timeline and Impact Snapshot

The template below is an **illustrative documentation structure**, not an executable config file. Timestamps, thresholds, and sources must come from real systems; avoid copying example numbers into production reports.

```yaml
incident_id: "INC-EXAMPLE-2402"
service: "checkout-platform"
phase: "incident-closure"
language: "en"
chapter: "Incident Closure"
subject: "Finalizing the timeline and known impact scope"
record:
  version: 1
  status: "DRAFT_PENDING_IC_APPROVAL"
  timezone: "UTC"
  as_of: "2026-11-20T10:20:00Z"   # Illustrative snapshot timestamp
  prepared_by: "Incident recorder"
  approved_by: "Fill only when IC/authorized role approves"
  previous_version: null
definitions:
  impact_onset: "Start of impact proven/estimated via SLI"
  detected: "When first alert or report was received by team"
  mitigated: "Impact lowered to temporarily acceptable threshold"
  core_recovered: "Core flow recovered per service criteria"
  closed: "Decision to end coordination approved"
timeline:
  - id: "E01"
    time: "2026-11-20T09:00:20Z"
    event: "Revision v2 rollout completed"
    kind: "OBSERVATION"
    source: "Deployment audit link and revision"
    confidence: "CONFIRMED"
  - id: "E02"
    time_range_utc:
      from: "2026-11-20T09:02:00Z"
      to: "2026-11-20T09:04:00Z"
    event: "Checkout impact onset estimate"
    kind: "IMPACT"
    source: "Edge SLI 1-minute buckets and sampled traces"
    confidence: "ESTIMATED"
  - id: "E03"
    time: "2026-11-20T09:06:10Z"
    event: "Checkout SLI alert fired"
    kind: "DETECTION"
    source: "Alert history"
    confidence: "CONFIRMED"
  - id: "E04"
    time: "2026-11-20T09:09:00Z"
    event: "Incident declared by IC"
    kind: "DECISION"
    source: "Incident record"
    confidence: "CONFIRMED"
  - id: "E05"
    time: "2026-11-20T09:13:10Z"
    event: "Rollback command accepted"
    kind: "CHANGE"
    source: "Controller audit"
    confidence: "CONFIRMED"
  - id: "E06"
    time_range_utc:
      from: "2026-11-20T09:24:00Z"
      to: "2026-11-20T09:26:00Z"
    event: "Core checkout recovery verified"
    kind: "RECOVERY"
    source: "Valid operations SLI and data guardrails"
    confidence: "CONFIRMED_WITH_WINDOW"
  - id: "E07"
    time: "2026-11-20T10:20:00Z"
    event: "Closure decision subject to final approval"
    kind: "CLOSURE"
    source: "Incident record"
    confidence: "PENDING_APPROVAL"
impact_scope:
  cohort: "Logical checkout operations recorded at edge"
  dedup_key: "Operation ID consistent across retries"
  affected_journey: "Checkout / order placement"
  affected_region: "Region A"
  suspected_other_segments:
    - "Clients holding old sessions"
    - "Operations not reaching edge: unmeasured"
  observed_original_operations: 2400
  snapshot_at_core_recovery:
    completed_correctly: 1590
    failed_definitively: 510
    pending_unknown: 300
  reconciled_snapshot:
    as_of: "2026-11-20T10:05:00Z"
    completed_correctly: 1870
    failed_definitively: 530
    pending_unknown: 0
  note: "Do not equate logical operations with unique users"
  other_effects:
    - "Some operations completed late"
    - "Loyalty pipeline concurrency reduced, backlog present"
  methodology: "Deduplicate retries by operation ID, reconcile ledger and vendor"
  exclusions:
    - "Requests not reaching edge due to lack of client telemetry"
    - "Customer reports lacking IDs to merge"
  data_owners:
    checkout: "Checkout on-call"
    payments: "Payment/Data owner"
    loyalty: "Loyalty owner"
confidence_and_gaps:
  - "Onset is an estimated interval, not second-precise"
  - "Client-side impact outside edge not fully confirmed"
  - "Root-cause hypothesis not promoted to FACT from timeline alone"
handoff:
  residual_work: "Loyalty points and late-arriving reports"
  monitoring: "Queue age, DLQ, business completion, and payment status"
  owner: "Owner recorded in incident record"
  review_at: "Milestone per IC procedure"
closure:
  gates_reviewed: "Reference organization closure checklist"
  decision: "PENDING_UNTIL_APPROVAL"
  communication: "Link to properly versioned status update"
post_incident:
  postmortem_owner: "Assigned owner"
  evidence_location: "Access-controlled dashboard/audit links"
  amendment_policy: "New version includes delta, source, and approval"
```

**Note:** `CONFIRMED`/`ESTIMATED` values and fields only illustrate how to structure the record; do not assume an organization's tool supports these exact enums. Timelines, counts, and sources must be filled with real evidence. The document must never contain tokens, personal emails, card numbers, secret IDs, or customer data outside authorized bounds.

## 17. Writing Summaries for Three Audiences

A single timeline can generate multiple messages, yet **facts must not change per audience**.

### 17.1. For Engineering and On-Call

Needs execution and effective timestamps, routing/flag/deploy revisions, per-hop SLIs, metric/trace sources, unknowns, and recurrence detection plans. The technical version must help responders **reconstruct decisions** and trace evidence.

Example:

> "v2 rollout completed 09:00:20 UTC; checkout onset estimated 09:02–09:04 via edge SLI. Alert 09:06:10, IC declared 09:09. Rollback accepted 09:13:10; new requests left v2 09:18–09:19. Valid checkout completion met threshold in the 09:24–09:26 window; continuing to monitor lingering connections and transaction reconciliation."

### 17.2. For Product, Support, and Related Teams

Prioritize **user journeys, impact duration, affected cohorts, uncertain transactions, and remaining obligations**, avoiding technical metrics that do not help support customers.

Example:

> "During the verified impact window in region A, some checkout operations failed or took longer than expected. The team has restored the core ordering flow and is completing reconciliation for late-outcome operations. For customers uncertain of payment status, verify through official support channels before creating a new transaction."

When publishing counts, state the exact unit: "530 definitive failed logical operations in the observed cohort", **not** "530 customers" without reliable unique-user data.

### 17.3. For Status Page or Public Notices

Keep messages short, with **timezones**, scope, and verification level. Do not publish unverified hypotheses as official causes. If significant residual impact remains, state it rather than using an absolute "service operating normally".

Example:

> "We have confirmed that core order placement is operating again following a disruption affecting a subset of requests in region A. Some status updates may arrive late; our team continues reconciling and supporting outstanding items. Timestamps and scope in this update reflect currently available data and will be supplemented if additional impact is identified."

Actual announcements must follow disclosure policies, security guidelines, and customer-friendly language; only state "restored" once sufficient evidence exists.

## 18. Common Mistakes When Finalizing Timeline and Scope

| Mistake | Why Harmful | Right Practice |
|---|---|---|
| **Using deploy time as onset** | Deploy may take effect slowly, or errors occur after or before deploy | Record deploy and onset separately, with sources for each |
| **Using alert time as impact start** | Alerts often have evaluation lag or sampling | Trace SLI and user evidence back before the alert |
| **Using rollback click time as resolved** | Config propagation, old sessions, and jobs may still fail | Record command, effective, core recovered, and closure separately |
| **Mixing timezones without offsets** | Wrong event sequence, wrong durations | Standard ISO timestamps with offset/UTC |
| **Using ingestion time as event time** | Logs/webhooks/queues can be delivered late | Check source semantics and record delay uncertainty |
| **Writing second-level timestamps from 5-min metric buckets** | False precision without evidence | Use time ranges or supported estimates |
| **Counting every HTTP attempt as a user** | Retries/fan-out multiply request counts | Deduplicate by logical operation, separate users/tenants if data permits |
| **Excluding pending from stats** | Masks latency impact and unknown outcomes | Report completed/failed/pending at each snapshot |
| **Treating empty queue as zero impact** | Messages may have dropped, expired by TTL, or gone to DLQ | Match accepted–completed, entitlements, and deadlines |
| **Checking only the failed region after traffic shift** | Target region may overload, old sessions still fail | Measure both source and target, plus downstream capacity |
| **Using averages that hide small failing cohorts** | Low-traffic tenants/versions go unnoticed | Segment data, report denominators and scope |
| **Cherry-picking evidence matching hypothesis, dropping conflicts** | Distorts timeline and misleads postmortem | Record conflicting sources, resolve or leave marked unknown |
| **Treating correlation as root cause** | Deploy near failure time does not prove causation | Separate FACT, HYPOTHESIS, DECISION |
| **Not recording "as-of" for impact** | Pending counts shift as late callbacks arrive, contradicting reports | Lock snapshot and reconciliation results with separate timestamps |
| **Forbidding updates after closure despite new evidence** | Report retains lasting inaccuracies | Amendment/versioning, preserving history and notifying appropriately |
| **Putting sensitive info in shared incident logs** | Leaks customer/transaction data | Aggregate and link to access-controlled sources |

## 19. Practice Exercises

**Scenario A — Distinguishing onset and detection.** Alert "checkout latency high" fires at 11:08. Dashboard 5-minute buckets show error counts rising in the 11:00–11:05 window; a customer reports failed transactions "around 11:02".

*Hint:* 11:08 is alert detection, not onset. Inspect requests/traces and tickets to narrow down; if insufficient, onset should only be the 11:00–11:05 range at estimated confidence, rather than arbitrarily picking 11:02:00.

**Scenario B — Requests tripled due to retries.** Edge sees 1,200 logical operation IDs; backend service logs 3,100 HTTP calls due to retries. 200 operations fail definitively.

*Hint:* Do not report "3,100 users affected". Final failure rate in the observed operation set is \(200/1{,}200\approx16.7\%\), assuming all other states are classified; unique users remain unknown without valid mapping.

**Scenario C — Finalizing impact interval post-rollback.** Rollback command accepted 10:10; config effective 10:13; old traffic hits faulty revision until 10:18; checkout completion meets SLO at 10:22.

*Hint:* Record all four milestones; do not use 10:10 as recovery time. If asked "user impact end", verify SLIs and segments; 10:22 can be chosen under the appropriate definition, noting verified lingering connections.

**Scenario D — Overall system dashboard is green.** Aggregate error rate is 0.2%; one tenant has 100/120 failed operations while other tenants are healthy.

*Hint:* Averages conceal concentrated impact. Report affected tenant/cohort (within permitted scope), its \(100/120\approx83.3\%\) rate, and denominator; do not describe it as "no significant customer impact" from the overall average alone.

**Scenario E — Payment callback arrives post-closure.** Finalized record lists 50 pending operations. Two hours later the vendor confirms 48 completed, 2 failed; one callback actually arrived early but ingestion was delayed.

*Hint:* Preserve old snapshot, create an amendment with timestamp and source, distinguish event-time/received-time; check whether impact, support guidance, or transaction risk needs updating. If ongoing data corruption exists, trigger incident response rather than just editing charts.

**Scenario F — Queue hit zero.** After resuming consumers, queue depth drops to 0, yet accepted jobs were 80,000 and completed records only 77,500, while DLQ grew.

*Hint:* Cannot say 80,000 jobs completed. Reconcile the 2,500-job gap against DLQ/TTL/retries and in-flight items; document scope and business impact against accepted work.

**Scenario G — Timezone mismatch.** Audit records `2026-11-20T09:00:00Z`, chat says "16:05" in ICT, and another log records "09:04" without a timezone.

*Hint:* 16:05 ICT equals 09:05 UTC. The "09:04" log timestamp lacks enough info to order definitively until its timezone/clock is verified. Document source and uncertainty instead of assuming every log is UTC.

**Scenario H — Two conflicting sources.** Edge reports zero errors in region B, while Customer Support has 15 tickets from region B customers. App B logs have low sampling.

*Hint:* Do not dismiss tickets because the dashboard is green. Check transactions/traces, routing source, timestamps, and client-side errors; describe region B as "unconfirmed impact in current telemetry, reports under investigation" until evidence suffices.

**Scenario I — Root cause still uncertain.** Incident eased after both rolling back and disabling heavy jobs. Postmortem has not yet proven which action drove the main improvement.

*Hint:* The timeline can still lock observed events and verified impact. Record both changes with timestamps, keep causal hypotheses separate, and note attribution limits. Do not credit one command entirely just because it occurred right before the chart turned green.

## 20. Pre-Finalization Shift Checklist

**Timeline**

- [ ] Clearly defined onset, detection, declaration, mitigation applied/effective, core recovery, full restoration if applicable, and closure.
- [ ] Normalized timezone/UTC, timestamp format, and clarified event-time vs. ingestion-time.
- [ ] Evidence IDs/links for key milestones; separated FACT, HYPOTHESIS, DECISION.
- [ ] Imprecise milestones carry uncertainty intervals/confidence levels; no fabricated precision.
- [ ] Clock skew, log lag, missing telemetry, and conflicting sources checked or noted.
- [ ] Timeline includes change timestamps, intervention order, and accountable individuals.

**Impact Scope**

- [ ] Listed journeys, APIs, regions, tenants/clients/revisions, and impact types matching blast radius.
- [ ] Measured on proper denominator; separated original operations from retry attempts and unique users.
- [ ] Completed/failed/pending/rejected captured at timestamped snapshots; no double-counting late outcomes.
- [ ] Checked failover target region, lingering connections, queues/DLQ, and unreconciled data.
- [ ] Evaluated indirect impacts, delayed completions, and customer obligations.
- [ ] Unobserved or estimated data annotated with limitations, without guessing exact figures.
- [ ] Key numbers reconciled by Data/Business/Service owners per responsibility.

**Finalizing the Record**

- [ ] IC or authorized delegate reviewed milestones, impact, sources, and material unknowns.
- [ ] Snapshot version, as-of timestamp, metric definitions, and approver recorded.
- [ ] Technical/internal/customer messages do not conflict on status or scope.
- [ ] All exceptions have owner, deadline, monitoring source, and escalation criteria.
- [ ] Amendment policy in place to incorporate late events/callbacks/impacted customers.
- [ ] Evidence stored in access-controlled locations; no sensitive data in shared reports.
- [ ] Blameless postmortem plan, runbook updates, and drill items handed off.

## Takeaways

**Finalizing the timeline** means confirming what was observed, what decisions were made, and when impact actually changed—with timestamps, timezones, sources, and certainty levels. **Finalizing the impact scope** means describing who and which journeys were affected, where, for how long, at what magnitude, in what unit, and what could not be measured. Both must reinforce one another without turning config-change times into recovery times or request counts into unique user counts.

In Incident Command, keep the timeline **event-based**, separate causal hypotheses from facts, calculate business outcomes by cohort/snapshot, check late-arriving consequences, and document limitations transparently. Once closure is approved, keep versions traceable and amend in a controlled manner if new evidence emerges. This honesty makes closing announcements, blameless postmortems, runbooks, and response drills trustworthy.
