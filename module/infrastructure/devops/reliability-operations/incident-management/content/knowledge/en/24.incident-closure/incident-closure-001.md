# Fully Verifying Incident Closure Criteria

A service may stop reporting errors after a rollback, failover, or load shedding, but **that is not yet enough to close an incident**. A group of users may still be affected by old sessions; timed-out transactions may have already been charged without updating their status; a queue may still hold thousands of jobs about to expire; or a temporary feature flag may still disable a feature users need. Closing an incident too early leaves these after-effects without an accountable owner, distorts the recovery timestamp, and causes support teams to communicate inaccurate information.

**Fully verifying incident closure criteria** is the activity of collecting evidence, checking each termination condition against the organization's process, identifying residual risks, and assigning accountability before the Incident Commander (IC) or an authorized role decides to transition the incident out of active response. Closing an incident is **an evidence-backed operational decision**, not merely changing a ticket status to tidy up a queue.

In the **Incident Closure** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module, this skill follows detection, impact severity classification, investigation and mitigation, Incident Command organization, emergency communications, and recovery verification. A high-quality incident closure record also provides reliable input for blameless postmortems, runbook improvements, and response drills.

**Learning Objectives**

After this lesson, learners can:

1. Distinguish *mitigated*, *core service recovered*, *fully restored*, *resolved*, and *closed* by operational meaning; recognize that specific status names depend on each organization's process.
2. Build an incident closure criteria matrix with evidence for user impact, data, pending work, dependencies, observability, and communications.
3. Choose an appropriate verification window, traffic segmentation, and SLI calculation method, avoiding false conclusions from green dashboards or overly small samples.
4. Decide when an incident must not be closed yet, and when it can be closed with accepted residual risk and a clear owner.
5. Coordinate confirmation with the IC, technical lead, data/business owners, Communications, and Customer Support.
6. Finalize logs, timelines, decisions, follow-ups, and accurate, traceable closing announcements.

## 1. How Is Closing an Incident Different from a Service Looking Healthy?

Throughout the response lifecycle, states may pass through the following milestones. **This is a conceptual model**, not a mandatory state diagram for every incident management tool.

| Milestone | Meaning | Key Evidence | What Is Not Yet Proven |
|---|---|---|---|
| **Active incident** | Significant impact is ongoing or not yet controlled | Failing user SLIs, data safety unclear, options still being tested | Not yet ready to terminate |
| **Mitigated** | Current impact is lowered to a temporarily acceptable level via a workaround | Core flow improves, error propagation is blocked | All features are back and backlog is cleared |
| **Core recovered** | Users can complete critical journeys correctly and safely enough | End-to-end success, latency, correctness, sufficient capacity | Secondary features and pending work are complete |
| **Fully restored** | Features and data within the service scope are returned to the defined service level | No degradation beyond commitments, processing debt controlled | Root cause has been permanently fixed |
| **Resolved/closed** | Per organizational policy, active response ends, evidence and ownership handoff are complete | Closure checklist, IC confirmation, communications, and record | No remaining improvement work exists |
| **Long-term fix verified** | Root cause or recurrence condition has been addressed and verified | Fix/test/rollout, monitoring, action items passing acceptance | No similar incident will ever occur again |

**Closing an incident does not necessarily have to wait for every long-term action item to finish**, such as architectural redesign, adding load tests, or completing a scheduled postmortem. However, remaining work must be triaged with an owner, due date, and tracking channel. Conversely, an incident must not be closed just because a ticket was created for a hazard **that is still corrupting data or preventing users from completing critical flows**.

### Distinguishing Four Types of Post-Mitigation Outcomes

1. **Symptoms relieved:** 5xx dropped or CPU decreased; does not yet prove user outcomes.
2. **Users recovered:** business journeys verified as working properly; partial degradation of secondary features may remain.
3. **Residual consequences verified:** transactions with unknown status reconciled, pending work processed or safely handed off, data meets criteria.
4. **Eligible for closure per process:** authorized confirmation, communications, timeline, and follow-ups recorded.

In situations with high data risk, the sequence may not be linear: a service may have to pause writes after appearing to recover. When new evidence emerges, **returning to active incident response** is the right action, not a process failure.

## 2. Incident Closure Criteria Must Be Based on Users and Risk Level

There is no single number like "5 minutes without alerts" or "all pods Ready" that works for all services. Brief network outages, corrupted financial data, delayed emails, and replication lag have very different risk mechanisms.

A robust set of criteria typically needs to examine **seven closure gates**:

| Gate | Mandatory Question | Example Evidence |
|---|---|---|
| **G1 — User impact** | Do core journeys complete correctly across the affected scope? | Success SLI, latency, rejected/pending requests, end-to-end checks |
| **G2 — Technical stability** | Are there no signs of recurring errors or imminent overload? | Error/latency per hop, retries, queues, saturation, health by region |
| **G3 — Data and safety** | Are there no uncontrolled risks of wrong writes, lost/duplicate transactions, or broken authorization? | Reconciliation, idempotency, replication/writer status, audits |
| **G4 — Pending work and degradation** | Are queues, workarounds, disabled features, and deferred obligations handled or on a safe handoff path? | Backlog age, DLQ, SLA, owner, deadline, and resume plan |
| **G5 — Recurrence detection** | Can alerts, dashboards, and on-call detect returning impact? | Active monitoring, alert routes, runbook/handoff, watch window |
| **G6 — Stakeholder communications and confirmation** | Have customers, support, and required parties received accurate status? | Recovery notice, status page update, required confirmations |
| **G7 — Record and handoff** | Have timeline, SEV, scope, decisions, evidence, risks, and follow-ups been recorded? | Incident record, IC approval, ticket owners, postmortem plan |

**G1–G3 are usually hard conditions for service, data, and safety.** For G4–G7, an organization may allow closure while some long-term work remains open if proper approval and a clear consequence-management path are in place. Do not use paperwork completion to legitimize an unresolved dangerous data state.

## 3. G1 — Verifying That User Journeys Have Truly Recovered

### 3.1. Measure by Business Outcomes, Not Just HTTP

Metrics like CPU, container readiness, and HTTP 5xx help diagnose issues, but **do not replace user outcomes**. A request returning HTTP 200 can still carry an "order pending" state or wrong data; HTTP 202 often only means the request was accepted for later processing; 429/503 may be intentional rejections during a load-shedding mode.

For an e-commerce system, look at least at these journeys: viewing products with accurate prices, verifying inventory, creating valid orders, receiving payment results, and checking order status. For an analytics SaaS, exporting reports may be a core flow; for an authentication service, permission checks and re-login are mandatory. **Select journeys based on product commitments, not on an engineer's perception of which features are "secondary".**

### 3.2. The Denominator Must Represent User Demand

Suppose after rate limiting, the application admits 700 out of 1,000 original checkout requests and successfully processes 690. The success rate *on admitted requests* is about 98.6%, but *on original demand* it is 69%; 300 users were still rejected. Application metrics alone cannot be used to declare checkout recovered.

You should distinguish:

- **Original user attempts:** number of actions initiated by users, when reliably measurable.
- **Backend attempts:** number of calls after fan-out/retries; may exceed actual demand.
- **Admitted / rejected:** requests admitted vs. rate-limited/load-shed.
- **Completed correctly / pending / failed:** final business outcomes.
- **Unknown:** cases where side effects were sent but the outcome is not yet known.

If you cannot directly measure the denominator at the edge or client, explicitly document the measurement scope and sources of bias instead of treating backend data as total demand.

### 3.3. Inspect by Affected Segment

An overall dashboard can be green while 1% of traffic for a strategic tenant or distant region is still failing. Check at least the slices relevant to the incident:

- Affected regions, clusters, AZs, network paths, and deployed versions.
- Critical endpoints/journeys and client types with different retry behaviors.
- Tenants/customer segments, where security policy and telemetry allow.
- Traffic shifted away from the faulty version and remaining long-lived connections.
- Features operating under fallback or intentional degraded mode.

**Do not draw conclusions from a group that no longer receives traffic.** For example, region A's 5xx dropping to 0 after failover may simply be because all new requests went to B; you must measure the new destination and the state of users still holding old connections.

### 3.4. The Verification Window Must Be Representative Enough

"Seeing no errors" across 10 requests at midnight has completely different confidence than 10,000 requests over a peak cycle. There is no fixed duration applicable to every service. The technical lead must check:

1. Is there **sufficient sample volume and request diversity** representing the initial impact?
2. Have routing/config propagation and cold-start periods passed?
3. Do errors recur periodically with batches, cron jobs, autoscalers, cache TTLs, session expiry, or peak traffic?
4. Are signals delayed, sampled, or experiencing data loss after the incident?
5. Are requests still being served from an old version or region?

When traffic is low, **synthetic checks** and controlled business checks can be added, but do not treat a synthetic pass as absolute proof for all user flows. If waiting for an infrequent cycle is required, the organization may transfer post-incident monitoring responsibility to a clear owner rather than assuming full testing was completed; this must align with risk level and process.

## 4. G2 — Verifying the System Is Stable, Not Just Temporarily Silent on Errors

A service that recovers for a few minutes and fails again when the backlog drains does not meet the stability goal. After reducing impact, observe the **resources actually bottlenecked** along with signals leading to recurrence.

| Layer | Metrics to Inspect | Condition Not Yet Sufficient to Close |
|---|---|---|
| **Application** | p95/p99 by operation, useful throughput, in-flight, error causes | Latency drops because timed-out/rejected requests are excluded from the sample |
| **Resilience** | Retry amplification, circuit-breaker rejects, rate-limit/shedding, per-hop timeouts | Upstream 5xx is low because the breaker is blocking all requests |
| **Database/cache** | Connection pool, lock waits, IOPS, read/write pressure, cache miss | Adding app replicas pushes the database near its ceiling |
| **Queue/worker** | Enqueue/dequeue, backlog age, DLQ, consumer lag, task completion | Queue shrinks due to drops or TTL, not completed jobs |
| **Infrastructure** | Ready **and Serving** replicas, node capacity, quota, storage, network | Controller reports scale success while pods are Pending or cache is cold |
| **External dependencies** | Vendor API quota/latency, 429/503, callback errors, webhook lag | Vendor remains unstable and retries continue rising |
| **Multi-region** | Load distribution, region headroom, sessions, replication, lingering traffic | Target region is overloaded or faulty source still holds many connections |

### Avoid Confusing "Workaround Is Protecting" with "Cause Is Gone"

If a circuit breaker is Open or a feature flag is still OFF, downstream resources may look healthy because **no new requests are arriving**. Closure may be allowed by policy if remaining degradation is acceptable with a clear owner and boundaries; however, do not record "dependency fixed" when it has not been verified.

### Checking Sustainability After Handoff

An on-call shift may have been manually watching every few minutes; upon closure, this manual watching stops. Before ending Incident Command, confirm that alert routes, dashboards, on-call permissions, and incident reopen criteria are **sufficient to detect errors if they recur**. Do not close an incident by muting noisy alerts without creating suitable replacement signals.

## 5. G3 — Verifying Data Correctness and Safety

**This is the group of conditions that cannot be compensated for by a green latency dashboard.** A low HTTP error rate cannot justify duplicate charges, lost orders, wrong permissions, or two database writers writing simultaneously.

### 5.1. Classifying Post-Incident Data Risks

| Risk | Why Does It Appear During Response? | Appropriate Verification Method |
|---|---|---|
| **Duplicate side effects** | Client timed out and retried order creation/payment capture | Idempotency records, unique business keys, vendor lookup and reconciliation |
| **Missing tasks** | Worker ACKed early, queue hit TTL, pipeline paused improperly | Match accepted–completed–failed, DLQ, source event check |
| **Unknown status** | External operation succeeded but response/webhook was delayed | Status lookup by transaction ID, reconcile when webhook arrives |
| **Stale data** | Failover to lagging replica, expired cache snapshot | Freshness, replication lag, read-after-write per commitment |
| **Inconsistent writes** | Writer failover without fencing or incompatible schema | Writer ownership, logs/quorum, data and version checks |
| **Access control errors** | Fallback/bypass enabled to rescue service | Verify authentication, authorization, audit records, and tenant isolation |
| **Loss of recoverability** | Backup/CDC/cleanup paused for too long | RPO/RTO, backup status, log retention, storage exhaustion risk |

### 5.2. Temporary Stabilization Is Different from Full Reconciliation

After a Payment Gateway outage, users may be able to pay again, yet hundreds of earlier transactions remain in **unknown** status. You must not simply flip all of them to "failed" or retry charging them. You need to:

1. Compile transaction IDs in unknown status from a trusted source.
2. Cross-check against the provider, events/webhooks, and internal state ledgers.
3. Classify into succeeded, genuinely failed, needing investigation, or requiring compensating actions.
4. Ensure retry or compensating operations have idempotency/business approval mechanisms.
5. Record the count and owner of remaining open exceptions, along with resolution deadlines.

If a risk is **continuing to create duplicate payments or new inconsistencies**, it cannot simply be turned into an administrative backlog item for closure. If only a safely isolated set of exceptions remains, a separate handoff approval process may be needed; the decision depends on organizational policy and risk level.

### 5.3. "No Errors Observed" Is Different from "Proven Error-Free"

A finding of "0 duplicates detected" is limited by log completeness, sampling, and webhook delay. Explicitly record **reconciliation sources, scope, data cutoff timestamp, and what could not be verified**. For sensitive data, specific transactions should be handled in access-controlled tools; the incident record only stores aggregates, restricted links, and necessary decisions.

### 5.4. Stateful Systems Require Dedicated Confirmation

After a database failover, checking HTTP 200 alone is insufficient:

- Is there strictly **one writer** permitted to write, with fencing/ownership evidence?
- Have replica lag, RPO, and writes ACKed before the outage been evaluated?
- Are the serving schema and code compatible with the new data state?
- Is there replication or CDC backlog impacting DR?
- Is the failback plan safe, or should the new region remain primary?

Do not flip DNS or revert the writer without verifying consistency. **Closing the incident does not require immediate failback** if the serving region is already safe and failback is managed as a separate change; however, risks, owner, and execution conditions must be recorded.

## 6. G4 — Verifying Residual Consequences, Deferred Work, and Workarounds

A system can serve new requests normally while **work debt from the incident window** continues to grow. When closing an incident, you must know where accepted work resides, which deadlines are approaching, and who manages the deferred portion.

### Inventory Checklist

- Queues with pending, in-flight, or DLQ messages; oldest message age and retention/TTL.
- Batch jobs, scheduled jobs, or missed runs; is there a risk of a thundering herd on resume?
- Emails, notifications, reports, loyalty points, invoices, and syncs accepted but not yet completed.
- Feature flags kept OFF, tightened rate limits, forced circuit breakers, or traffic shifted off the old region.
- Sessions/connections still pinned to an old revision, cold caches, or lagging replica data.
- Transactions in unknown status, records needing repair/compensation, or pending customer responses.
- Temporary adjustments to quotas, autoscalers, retries, timeouts, or backup/CDC/replication.

### Calculating Backlog Drain Capability Using Net Capacity

For a queue with backlog \(B\), incoming arrival rate \(\lambda\), and safe completion rate \(\mu\), if \(\mu > \lambda\), the time to drain the backlog alone under a simple model is:

\[
T_{\mathrm{drain}}\approx\frac{B}{\mu-\lambda}.
\]

Hypothetical example: a queue has 90,000 jobs remaining, producers continue creating 150 jobs/second, and workers safely process 300 jobs/second. Net capacity is 150 jobs/second; time to clear the existing backlog is approximately 600 seconds, **not accounting for retries, heavy jobs, errors, peak hours, and quotas**. If \(\mu\leq\lambda\), the backlog will not shrink under those assumed conditions.

To verify closure, do not only ask "is queue depth low yet?", but also:

- Is oldest message age below retention limits and business commitments?
- Are jobs completing **with the right effect** or merely being ACKed/dropped/sent to DLQ?
- Do durable source events and replay/idempotency mechanisms still exist?
- Will the drain rate disrupt the recovering core flow?
- Are there an owner, deadline, dashboard, and escalation conditions for the backlog?

### Can You Close While Backlog Remains?

**Yes**, depending on organizational policy, if the remainder is properly classified, no longer causes an ongoing incident, stays within safety/commitment limits, and has an owner and strong monitoring. **You should not** close when queue age is about to exceed TTL, messages are being lost, or customer entitlements continue to be violated without protection.

"Moving to a ticket" does not automatically make a consequence safe. The ticket must have **an expected outcome, deadline, alert conditions, and an assignee capable of executing it**.

## 7. G5 — Confirming Recurrence Detection and Monitoring Handoff

After mitigation, responders often still watch via chat channels and temporary dashboards. Before closure, verify:

1. **Valid alerts are active:** alerts are not muted indefinitely, thresholds are appropriate, and off-hours routing works.
2. **User SLIs are still measured:** metrics are not lost when disabling a secondary pipeline or shifting traffic.
3. **Weak dependencies are monitored:** retries, breaker rejects, DB pools, vendor errors, queue age, and data reconciliation.
4. **A clear watch regime exists:** post-closure check milestones, owner, and criteria to reopen/escalate if risk is not fully gone.
5. **A response path exists on recurrence:** versions, feature flags, routing, rollback/failback, and runbooks are usable.

A service can report zero alerts because **all requests were rejected at the gateway** or because the metric collector stopped running. Therefore, you must verify that **monitoring signals remain trustworthy**, rather than treating alert silence as certification.

### Watch Period and Reopen Policy

Many organizations enforce an enhanced monitoring period before or after closure. **Do not blindly apply a universal duration** such as "30 minutes" to every failure; the duration must be long enough to cover the relevant failure cycle. If recurrence is detected, decide whether to *reopen the incident* or create a new incident and link the records per internal process. What matters is **re-activating coordinated response**, not arguing over ticket labels while users are impacted.

## 8. G6 — Stakeholder Communications and Confirmation

Technical recovery and **the end of the customer's incident experience** do not always coincide. If the service recovers while Customer Support still sends "currently broken" notices, or the status page displays "Resolved" while a feature is still missing, users will not know the true state.

### Minimum Alignment Required

| Stakeholder | Information to Provide | Notes |
|---|---|---|
| **Users/customers** | Which features work again, which remain slow/limited, what they need to do | Do not declare "completely normal" while significant degradation remains |
| **Customer Support** | Affected customer cohorts, how to look up unknown transactions, FAQs, and escalation channel | Avoid instructing users to blindly retry payment commands |
| **Engineering/on-call** | System state, workarounds, watch metrics, owners, and recurrence conditions | Hand off before disbanding Incident Command |
| **Product/Business** | Impact on revenue, loyalty points, reports, SLAs, and obligations to fulfill | Distinguish accepted tasks from genuinely completed tasks |
| **Security/Compliance/Data** | Data discrepancies, potential permission exposure, notification duties, and reconciliation | Specialized processes may require separate sign-off |
| **Leadership/dependent units** | Scope, recovery time, residual risks, prevention plan | Do not replace unverified results with optimistic ETAs |

Not every incident needs sign-off from every department. Only obtain **role-appropriate confirmation per policy and severity**, but if a data owner identifies an unsafe state, their concern cannot be overridden just because the app dashboard is green.

### Sample External Closing Announcement

> "Order placement and payment functions have been verified to be operating stably again within our current monitoring scope. Some reports generated during the disruption may update slowly; we are continuing to process and monitor outstanding items. Customers with transactions of uncertain outcome should check status through official support channels before resubmitting."

Only make statements the team has verified; the "continuing to process" part must have a real owner and plan. Do not promise a specific completion time without basis. When all functionality has recovered and no relevant residual impact remains, a shorter message can be used.

## 9. G7 — Record, Timeline, Decisions, and Follow-Up Work

A complete incident record is not a narrative written to find someone to blame. It is **auditable evidence** of incident severity, the mitigation process, recovery timing, and remaining obligations.

### Fields That Should Be in the Record

| Content | What to Record |
|---|---|
| **ID and scope** | Incident ID, service, environment, region/tenant/endpoint, applied SEV |
| **Timeline** | Impact onset, detection, incident declaration, mitigation, recovery, closure; timestamps with timezone |
| **Actual impact** | Affected journeys, user/request volume, duration, verified degradation level |
| **Hypotheses and interventions** | What change, when, operator, rationale, effectiveness, and side effects |
| **Recovery evidence** | Dashboards/queries, before–after SLIs, traces, functional checks, and data reconciliation |
| **Risks and exceptions** | Active workarounds, backlog, unknown transactions, unverifiable items |
| **Decisions** | IC or authorized delegate confirming which conditions passed and which exceptions were accepted |
| **Communications** | Final updates, status page/Customer Support, announcement links |
| **Follow-up** | Action items, owner, priority, due date, and acceptance criteria |
| **Post-incident review** | Postmortem/review milestone if required; record links |

**Do not alter the timeline to make MTTR or reporting metrics look better.** User recovery time, root-cause fix time, and coordination closure time can differ; keep separate timestamps to reflect reality. If a milestone is only inferred from metrics, mark it as **estimated from evidence**, rather than presenting it as a directly observed event.

### Must the Postmortem Be Completed Before Closure?

It depends on policy. In many organizations, you can **close active response after stabilization** and schedule the postmortem afterward, rather than keeping the incident "active" until the analysis document is finished. The condition is that the record is sufficient to reconstruct decisions and the postmortem has an owner, deadline, scope, and appropriate participants. The write-up must be **blameless** and focus on system conditions, tooling, signals, and processes.

## 10. Coordinating Responsibilities in Incident Command

In a major incident, roles can be clearly separated:

| Role | Responsibility for Closure | Should Not Assume |
|---|---|---|
| **Incident Commander** | Synthesize evidence, check gates, approve or delegate closure decision per policy, confirm residual risks are assigned | IC personally runs every measurement and data reconciliation |
| **Technical Lead/On-call** | Prove service stability, change effectiveness, sufficient dashboards/traces, and recurrence handling path | "Pods Ready" equals recovery |
| **Data/Domain Owner** | Verify data invariants, transactions, replication, compensation, and remaining safety conditions | Low error rate proves no data loss |
| **Operations/SRE** | Check capacity, alerts, queues, on-call readiness, and handoff | Alerts can be turned off without replacement |
| **Communications Lead** | Announce recovery, remaining impact, update status page, and coordinate with support | Can publish "resolved" before IC verification |
| **Scribe/Incident Recorder** | Finalize timeline, evidence sources, and decisions; ensure traceable links | Independently decides technical status |
| **Business/Product/Support** | Assess service commitments, customer entitlements, backlog, and support needs | A customer-facing workaround needs no owner |

In small teams, one person may wear multiple hats, but it must still be **clear who provides evidence and who has authority to approve closure**. For legal, security, payment, or data risks, specialized procedures may require additional review and sign-off.

### When There Is Disagreement About Closing

For example, the IC sees SLIs back to normal, while the Data Owner does not yet have transaction reconciliation results. Do not vote by headcount of those favoring closure. Ask: **which invariant lacks evidence, can it continue causing harm, what checks are needed, and is there a safe isolation plan with an owner?**

If the risk has not been proven controlled, keep appropriate coordination active or escalate per policy. If only safely isolated post-verification work remains, it can transition to a separate track with explicit approval. Record the rationale for approving or rejecting closure in the incident record.

## 11. Verification and Closure Decision Workflow

```mermaid
flowchart TD
    A["Impact mitigation has evidence"] --> B["IC locks scope and closure gates to check"]
    B --> C["Technical Lead verifies user SLI and stability"]
    C --> D["Data/Domain Owner verifies data and safety"]
    D --> E["Inventory backlog, workarounds, dependencies, and residual risks"]
    E --> F["Confirm monitoring, handoff, notices, and record"]
    F --> G{"Is any mandatory gate unmet or harm ongoing?"}
    G -->|Yes| H["Keep response active, contain harm, continue investigating"]
    H --> C
    G -->|No| I{"Do residual risks have valid owner, deadline, and monitoring?"}
    I -->|No| J["Assign owner, build plan, re-check"]
    J --> E
    I -->|Yes| K["IC or authorized role confirms closure"]
    K --> L["Update status, announce, hand off"]
    L --> M["Monitor recurrence, postmortem, and action items"]
```

### Step 1 — Lock the Scope to Verify

The IC identifies which services, customer journeys, regions, tenants, and data types were initially impacted. A multi-region incident needs evidence across **both the failed region and the failover destination**; a payment outage must include transactions submitted before rollback whose callbacks arrived afterward.

Do not expand closure into checking every system in the company, nor restrict it to a single service's dashboard if the blast radius extended beyond that service.

### Step 2 — Select Standards and Verification Windows

Use SLOs/SLAs, data invariants, and capacity thresholds **accepted by the organization**. Choose the window based on load cycles, sessions, caches, queues, data replication, and monitoring detection lag; record the rationale if samples are insufficient, especially during nighttime/off-peak hours.

The goal is **representative evidence**, not necessarily waiting for every metric to hit 0 or "100% request success". Some baseline error rate may exist in a healthy service; distinguish baseline levels from incident symptoms.

### Step 3 — Gather Evidence Gate by Gate

Assign owners to check G1–G7, linking dashboards/queries, functional tests, reconciliations, and logs. Each gate can be marked:

- **PASS:** sufficient evidence meeting criteria.
- **FAIL:** fails criteria or ongoing impact detected.
- **UNKNOWN:** lacks reliable evidence or has not passed the required window.
- **ACCEPTED RESIDUAL:** remaining portion approved for safe handoff per policy; do not use this label to bypass a hard gate.

Do not change `UNKNOWN` to `PASS` simply because the team looked at a dashboard and saw no errors. If a core signal is missing, add instrumentation, run controlled tests, or keep the state unverified.

### Step 4 — Evaluate Residual Risks and Handoff Conditions

For every issue not fully closed, record **impact, urgency, owner, deadline, safety limits, monitoring method, escalation criteria, and restoration path**. For example, Recommendation is OFF: this may be temporarily acceptable if the core flow works properly, users are informed, and someone owns testing re-enablement. However, if fallback disabled authentication altogether, prioritize containment rather than marking it accepted.

### Step 5 — Make Closure Decision and Publish

The IC or process-designated role reviews the gate table and records the decision: timestamp, evidence confidence, approved exceptions, handoff owners, and published message. Only update ticket/status page status **after the corresponding recovery level is verified**.

### Step 6 — Post-Closure Monitoring and Postmortem

Once closure is complete, monitoring/automation/watch checks and follow-up owners must remain active. If the incident recurs, re-activate response per the reopen/new-incident policy. The blameless postmortem uses the timeline and evidence to improve detection, coordination, runbooks, testing, and resource allocation.

## 12. End-to-End Example: Checkout Recovers While Loyalty Queue Still Waits

**Hypothetical scenario:** An e-commerce platform experiences checkout timeouts during a promotional peak. Responders roll back a faulty deployment and reduce loyalty worker concurrency to protect the database. Afterward checkout stabilizes, but a portion of loyalty point events remain queued and some payments have delayed callbacks.

The following milestones and figures are **learning examples only**, not standard closure thresholds.

| Time | Observation | Appropriate Status |
|---|---|---|
| 13:05 | Checkout 5xx spikes, order creation fails; Incident Command opens | Active incident |
| 13:12 | Roll back faulty version, shed loyalty worker load | Mitigation in progress |
| 13:17 | 5xx drops but some clients retain old connections; database pool still high | Insufficient recovery evidence |
| 13:25 | Valid checkout completion and p95 return to acceptable range, no retry storm | Core recovery evidenced |
| 13:30 | Found 8,000 pending loyalty events; durable queue, oldest age below limit | Manageable residual consequence, needs plan |
| 13:34 | Payment callbacks confirm some pre-outage transactions; 12 unknown remain | Data gate not PASS; needs reconciliation |
| 13:50 | Unknown payment states classified and safely isolated; no signs of duplicate charges from checked sources | Data condition can be evaluated if owner confirms |
| 14:00 | Loyalty points draining within DB quota, projected deadline safe; owner, alerts, and notices recorded | Sufficient basis to propose closure **under policy allowing residual risk** |
| Post-closure | Workers continue draining backlog, gradually re-opening concurrency; postmortem proceeds as scheduled | Follow-up has owner, no active Incident Command |

### Building the Gate Table for the Scenario

| Gate | Evidence to Record | Illustrative Assessment |
|---|---|---|
| G1 — User | Valid checkout completion over original requests, p95, and errors by region/client over representative window | PASS if service targets are met |
| G2 — Technical | Database pool, retries, old-version errors, lingering sessions, post-rollback capacity | PASS when no uncontrolled recurrence risk remains |
| G3 — Data | Reconciliation of 12 unknown payments, duplicate/missing checks, customer entitlements | **BLOCK** until evidence or proper isolation/approval exists |
| G4 — Pending work | 8,000 durably stored events, oldest age, drain capacity, and deadline | ACCEPTED RESIDUAL when approved by owner/authority per policy |
| G5 — Observability | Queue age alerts, pending payments, checkout SLI with owner | PASS after handoff |
| G6 — Communications | Customers informed of delayed loyalty updates, support has lookup guidance | PASS after truthful update |
| G7 — Record | Rollback timeline, incident log, IC decision, action owners, and postmortem plan | PASS upon completion |

### Two Different Closure Approaches That Can Both Be Policy-Compliant

**Policy A — Requires fully restored:** the organization keeps the incident in recovering/open state until loyalty points finish draining and all features return. The team continues monitoring, avoiding heavy response roles if unnecessary while accurately reflecting system state.

**Policy B — Allows closure with accepted residual:** the organization closes active response once checkout/data are safe, backlog is managed within deadline with clear owner and monitoring, and remaining degradation is disclosed. This does not mean reporting "all functions completed".

The shared rule for both: **never ignore corrupted data or ongoing harm**. The difference lies in the management boundary for non-urgent backlog items.

## 13. Tricky Situations: System Looks Green but Must Not Close

### 13.1. Open Circuit Breaker Makes Upstream 5xx Equal Zero

The breaker blocks 100% of Inventory calls; upstream receives no requests so its error rate drops to 0, but checkout must reject orders because inventory cannot be verified.

**Conclusion:** G1 fails even though G2 looks good on the upstream dashboard. Restore the core flow or obtain a business-approved degraded decision; do not close by renaming errors as "protection".

### 13.2. Region Failover Succeeds but Writer Ownership Is Unclear

Customers can read data from region B, yet region A may still be accepting writes; fencing has not been verified.

**Conclusion:** G3 fails. Must protect consistency, block unsafe writes, and follow the DR runbook. Do not let an HTTP 200 check override split-brain risk.

### 13.3. Workers Resume but Many Messages Expire by TTL

Queue depth drops from 50,000 to 0. Worker dashboard reports far fewer completions than received requests; DLQ rises and some messages expired.

**Conclusion:** G4 and possibly G3 fail. Must reconcile accepted–completed–lost, assess business impact and compensation/replay; an empty queue **does not** prove work finished.

### 13.4. Code Rollback Stabilizes but Old Version Is Schema-Incompatible

The new app wrote records in the new schema before rollback; old code misreads some orders, surfacing only on rare request types.

**Conclusion:** Short smoke tests are insufficient verification. Check data compatibility, errors by payload type, and rare paths before closure; if data discrepancy exists, handle it immediately.

### 13.5. A Customer Cohort Remains Heavily Rate-Limited

Platform-wide 99.9% of requests succeed, yet one tenant behind a shared NAT suffers 60% HTTP 429 due to an IP-based rate-limit policy.

**Conclusion:** Segmented G1 fails. Adjust the policy or establish acceptable degradation per commitments with communication; do not let the global average mask concentrated impact.

## 14. How to Evaluate Evidence Sufficiency

Every conclusion should answer **data source, observation period, scope, and what cannot be inferred**.

| Claim | Corresponding Evidence | Common Pitfalls |
|---|---|---|
| "Traffic left the faulty version" | Actual RPS/in-flight to revision, live connections, direct routes | Checking only routing weights, ignoring WebSockets/sticky sessions |
| "Checkout recovered" | Valid completed orders/original attempts, p95/p99, errors by region | Measuring only 200s on admitted requests |
| "Payments have no duplicates" | ID/idempotency and provider reconciliation within defined scope | Checking only app logs when webhooks arrive late |
| "Queue finished processing" | Accepted vs. completed, DLQ, oldest age, missing/duplicate count | Looking only at queue depth |
| "New region has sufficient capacity" | Throughput, CPU/IOPS, DB, cache, quota at peak, trends | Measuring only 5 minutes during low traffic |
| "Alerting is back to normal" | Metric collector healthy, alert rules unmuted, notification routes | Zero alerts because telemetry stopped |
| "Users have been notified" | Final announcement or support status, timestamp, scope | Sent internally while status page remained unchanged |

### Statistical Window Quality

Do not require "p99 below X" when the window only has a handful of requests without stating the limitation. Synthetic checks, direct transaction queries, and observation across an appropriate load cycle can be used. For risks not immediately observable, the post-closure watch plan must define clear criteria for escalation or reopening.

### Evidence Links Must Be Traceable

Attach dashboard links with fixed time ranges, query/metric names, timestamps, and config versions. A "current dashboard" link without a frozen time window may no longer show what the system looked like then. For sensitive information, store evidence in access-controlled repositories and place only references in the incident record.

## 15. Gate-Based Closure Record Template

The YAML template is an **illustrative record structure**, not the configuration of a specific incident management platform. Values such as thresholds or monitoring hours must be filled from actual policy and data.

```yaml
incident_id: "INC-EXAMPLE-2401"
service: "checkout-platform"
language: "en"
phase: "closure-verification"
severity: "Per internal SEV scale"
incident_commander: "On-duty IC"
technical_owner: "Checkout on-call"
data_owner: "Order/Payment owner"
communications_owner: "Communications lead"
scope:
  affected_journeys: ["Checkout", "Payment status", "Loyalty updates"]
  affected_regions: ["Region A"]
  affected_period: "Record start/end and timezone"
timeline:
  started: "Verified timestamp or mark as estimated"
  detected: "Timestamp"
  declared: "Timestamp"
  mitigated: "Timestamp"
  core_recovered: "Timestamp"
  fully_restored: "Fill only when verified"
  closed: "Fill only after closure decision"
gates:
  user_journeys:
    status: "PASS"
    evidence: "Dashboard valid checkouts/original attempts, time range, region"
    observation_window: "Representative window per actual SLO"
    owner: "Checkout on-call"
  technical_stability:
    status: "PASS"
    evidence: "5xx, latency, DB pool, retries, downstream headroom"
    owner: "SRE/on-call"
  data_and_safety:
    status: "PASS"
    evidence: "Reconciliation, pending transactions, idempotency verification"
    owner: "Order/Payment owner"
  backlog_and_workarounds:
    status: "ACCEPTED_RESIDUAL"
    evidence: "Durable queue, oldest age, drain capacity, and deadline"
    owner: "Loyalty owner"
  monitoring_and_handoff:
    status: "PASS"
    evidence: "Alert route, dashboard, escalation, next review"
    owner: "On-call"
  communications:
    status: "PASS"
    evidence: "Public/internal update, Customer Support handoff"
    owner: "Communications lead"
  record_and_follow_up:
    status: "PASS"
    evidence: "Timeline, incident log, action items, postmortem plan"
    owner: "IC/scribe"
residual_risks:
  - description: "Loyalty points may update with delay"
    impact: "Record customer cohort and acceptance limits"
    safety_boundary: "Durable source events, no lost entitlements"
    owner: "Loyalty owner"
    due_at: "Actual deadline"
    detection: "Queue oldest age and DLQ alert"
    escalation: "Milestone or threshold to reactivate coordination"
closure_decision:
  authorized_by: "IC/authorized delegate per policy"
  status: "PENDING_UNTIL_ALL_REQUIRED_GATES_VERIFIED"
  rationale: "Evidence and approved exceptions"
  approved_at: "Timestamp after confirmation"
  communication: "Link to final announcement"
post_incident:
  postmortem_owner: "Assigned owner"
  review_due_at: "Per organizational policy"
  actions: "Ticket links with owner/deadline/acceptance criteria"
```

This template uses `PENDING_UNTIL_ALL_REQUIRED_GATES_VERIFIED` to emphasize **not marking "CLOSED" before an authorized person confirms**. In real use, avoid free-text states that confuse the incident management tool; use the organization's exact enums/field names and official definitions.

### Exception Status Is Not a Waiver from Verification

`ACCEPTED_RESIDUAL` is only valid if permitted by the organization, the risk is bounded, owner and detection paths are clear, and no safety invariant is being violated. If telemetry is missing to tell whether jobs were lost, mark `UNKNOWN` instead of promoting it to "accepted residual".

## 16. Sample Incident Closure Decision Record

A concise internal message that can be used as a structure when wrapping up Incident Command:

> **Incident:** INC-EXAMPLE-2401 — checkout timeouts and delayed reporting.
>
> **Scope:** Region A, checkout and loyalty pipeline within the recorded time window.
>
> **Evidence:** Checkout completion and latency meet approved criteria over the observation window; database and retries are stable; unknown payment transactions have been classified and reconciled; dashboards/alerts are active.
>
> **Remaining:** Loyalty points update slowly for a durably stored batch of events, under deadline; Loyalty owner is accountable for processing and watching queue age and DLQ.
>
> **Communications:** Customer Support has lookup instructions; service status update accurately reflects remaining slow functionality.
>
> **Decision:** IC confirms mandatory gates pass, residual is accepted per policy, active response phase closes; action items and postmortem assigned owners/deadlines. **If queue exceeds limits, transactions misbehave, or checkout errors recur, re-activate response per procedure.**

Actual decision records must include timestamps, evidence, and the identity of the authorized approver—not just "everything looks fine".

## 17. Common Mistakes in Closing Incidents

| Mistake | Consequence | Better Practice |
|---|---|---|
| "No more 5xx means close." | Breakers/rate limits may block users or return wrong outcomes | Measure business journey completions, rejections, and pending |
| "No more alerts means healthy." | Metric pipeline died or alerts are muted | Check the observability system itself, metric sources, and alert routing |
| "All pods Ready means recovered." | Pods not serving traffic or downstream still bottlenecked | Check Serving state, completed requests, and dependent resources |
| "Rolled back, no need to check data." | Committed transactions, new schema, or old-version jobs still impacted | Reconcile data, check schema compatibility and side effects |
| "Empty queue means jobs finished." | Jobs were dropped/expired by TTL/moved to DLQ | Match accepted–completed, DLQ, and customer entitlements |
| "Core journey recovered means all features are back." | Loyalty points, reports, or read data remain slow | Distinguish core recovered from fully restored, communicate accurately |
| "Creating a follow-up ticket is enough to close." | Nobody tracks backlog or data risk | Owner, deadline, detectability, escalation conditions, and approval |
| "Must fix every root cause before closing." | Keeps Incident Command active too long even when service is safe | Separate completed response from long-term action items per policy |
| "Only verify in the healthy region." | Originally failing region/tenant or lingering connections missed | Check full blast radius and failover destinations |
| "Close early to make MTTR look good." | Inaccurate reporting, recurrence treated as unrelated incident | Record onset/mitigated/recovered/closed timestamps honestly |
| "Everyone will automatically know once closed." | Support and customers lack info; on-call loses context | Final update, handoff, and record links |
| "0 duplicate transactions in logs proves no duplicates." | Webhooks/external events may arrive late | Document reconciliation scope and confidence; follow up on exceptions |

## 18. Scenario Exercises

**Scenario A — Green dashboard because traffic is blocked.** The Inventory circuit breaker stays open for 20 minutes. Upstream errors drop to 0, yet 65% of checkouts cannot check inventory and are rejected. Someone proposes closing because "inventory service has no more 5xx".

*Hint:* G1 fails; measure original checkout attempts, breaker rejections, and valid completions. Upstream error drop cannot serve as proof of user recovery.

**Scenario B — Backlog remains but deadline is safe.** Non-urgent reports were paused for 15 minutes to protect the DB. Core API then stabilizes; 40,000 durable jobs remain in queue with oldest age below limit, owner and alerts in place. Policy allows accepted residual.

*Hint:* Closure can be considered after verifying core flow, data, drain projection, degradation notice, and obtaining policy approval. Do not state "reports are complete" before they finish.

**Scenario C — Uncertain payments.** After an outage, checkout accepts new requests normally, but 25 older transactions have unknown capture status at the provider. No one owns reconciliation yet.

*Hint:* G3 lacks sufficient evidence; do not close on latency alone. Assess ongoing risk, guard against blind retries, assign reconciliation, and get authorized safety approval.

**Scenario D — Failover succeeded but replica lags.** Region B serves well after A lost network; monitoring shows the DR replica still lags and cannot be used for failback yet. A has come back online.

*Hint:* Immediate failback is not mandatory to close if B serves safely per policy with clear writer ownership and accepted/handed-off DR risk; however, if uncontrolled split-brain or data loss risk exists, G3 fails. Follow dedicated stateful runbook.

**Scenario E — Low nighttime traffic.** After a rollback at 02:00, only 30 valid requests appear with zero errors. The original issue only triggered during the 08:00 batch run.

*Hint:* Observation window is unrepresentative; consider controlled/batch testing, cause verification, and planning a watch across the relevant cycle. Do not conclude "bug gone" from nighttime samples alone.

**Scenario F — Monitoring muted.** The service recovered, but several alerts were silenced during response; it is unclear when silences expire or whether the new on-call channel receives notifications.

*Hint:* G5 fails. Restore or replace alerts, test notification paths where appropriate, and complete handoff before closure.

**Scenario G — Postmortem not done yet.** All technical, data, user, and communication gates PASS. A high-SEV postmortem is scheduled for two days later with a clear owner; policy permits closure before postmortem.

*Hint:* Active response can close after approval; keep owner/deadline for postmortem and action items. Closure does not mean all improvements are complete.

**Scenario H — Public update mismatches reality.** The status page says "Resolved", yet Customer Support still gets calls about delayed loyalty points and that feature has no owner.

*Hint:* G4/G6/G7 are incomplete. Correct the messaging for accuracy, establish obligations and ownership, verify impact level and policy-permitted status; do not cling to the resolved label just because it was posted.

## 19. Pre-Closure Shift Checklist

**Users and Stability**

- [ ] Core functions produce valid business outcomes, not merely HTTP 200.
- [ ] SLIs/SLOs observed over a representative window; denominator includes rejections, pending, and retries as appropriate.
- [ ] Checked affected regions/tenants/clients/revisions and failover traffic destinations.
- [ ] Downstream capacity, retries, circuit breakers, DB/queues, and autoscalers carry no uncontrolled instability risk.
- [ ] Error reduction from rejecting requests is not mistaken for real recovery.

**Data and Residual Consequences**

- [ ] Uncertain transactions checked/reconciled, with scoped evidence on duplicates/missing items.
- [ ] Auth/authorization, customer data, writer ownership, backup/replication meet safety criteria.
- [ ] Queues, DLQ, missed jobs, oldest age, TTL, deadlines, and accepted/completed states inventoried.
- [ ] Feature flags, quotas, rate limits, temporary routing, worker pauses, and workarounds recorded.
- [ ] All unfinished items have owners, deadlines, safety limits, monitoring, and escalation criteria; risks approved where policy requires.

**Coordination, Communications, and Record**

- [ ] Alerting/telemetry active, watch period and reopen/escalation triggers clear.
- [ ] Customer Support, stakeholders, and status page receive accurate recovery level.
- [ ] Timeline includes start/detect/declare/mitigate/recover/close and timezone; metrics not altered to look better.
- [ ] Key changes and evidence linked, keeping sensitive data out of public logs.
- [ ] IC/authorized delegate reviewed FAIL/UNKNOWN/ACCEPTED RESIDUAL gates and finalized per policy.
- [ ] Follow-ups, blameless postmortem, runbook updates, and drills have appropriate owners/deadlines.
- [ ] Closure decision and final notice recorded; handoff no longer depends on a private chat thread.

## 20. Takeaways

**An incident should only be closed when there is evidence that ongoing impact is controlled to an acceptable level, data and safety are protected, residual consequences are transparently managed, and accountability has been handed off.** Never substitute a green chart, a successful rollback command, or an ownerless follow-up ticket for proper verification.

A mature closure process combines **user outcomes + technical stability + data correctness + backlog/workarounds + recurrence monitoring + communications + decision records**. The Incident Commander synthesizes evidence and approves per policy; technical/data/business owners verify their respective domains. Residual risks must have clear limits, owners, and escalation signals.

After closure, the blameless postmortem, improvement actions, and drills continue. That is how to end an incident responsibly: **neither dragging out active response needlessly, nor abandoning unprotected users, data, or unfinished work**.
