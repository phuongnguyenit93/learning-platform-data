# Service Restoration and User Protection Goals During Incidents

Suppose a payment system is returning errors to many customers. Engineering has found a suspicious configuration change and can roll it back in a few minutes. However, it is unclear whether several earlier payment requests were successfully processed by the provider. If traffic is restored without checking transaction statuses, users could be double-charged or receive wrong orders. If the team focuses solely on investigating root cause without reducing ongoing errors, more users continue to be impacted.

This scenario illustrates two inseparable goals of **incident management**:

1. **Restore service capability:** bring the service and critical user journeys back to an acceptable operating state quickly and safely.
2. **Protect users throughout the process:** reduce ongoing harm, prevent impact from spreading, safeguard data and transaction correctness, communicate transparently, and handle lingering consequences.

In the **DEVOPS_INCIDENT_MANAGEMENT** module—from detection, impact classification, and Incident Command to investigation, mitigation, recovery validation, emergency communication, blameless postmortems, runbook improvements, and drills—everything serves these two goals. An incident is not a success just because servers are running again or alert graphs turned green.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Identify **what needs protection** and **priority goals** right from incident declaration.
- Distinguish milestones: **mitigation**, **service restoration**, **full recovery**, and **permanent fix**.
- Use user experience, service metrics, and data risks to choose appropriate recovery actions.
- Establish measurable recovery criteria before declaring the service stable.
- Weigh trade-offs such as rollback, feature toggles, load shedding, failover, or data recovery.
- Craft incident communications and support actions that help users act safely.
- Hand off remaining impact, write a blameless postmortem, and turn lessons into verifiable improvements.

## 2. What Needs to Be Restored?

**Service restoration** is re-establishing the ability to deliver critical outcomes users expect, at an acceptable level of quality and correctness. Infrastructure components running again is a supporting condition, insufficient on its own to conclude the job is done.

For example, on an e-commerce platform, users need to:

- Accurately view cart and order statuses.
- Place orders and clearly know payment outcomes.
- Avoid duplicate orders, duplicate charges, or lost transactions.
- Receive reliable information if an action has not completed.

Checkout servers might return HTTP 200 without creating orders; a database might be up while data lags 20 minutes; a login page might load while users fail to receive valid tokens. All of these can represent an **unrecovered service from the user's perspective**.

### 2.1. Shifting from Component State to User Journeys

| Technical Observation | Additional Question Before Concluding |
|---|---|
| CPU and memory across all pods are normal | Can users complete primary transactions? |
| API returns HTTP 200 | Is payload valid, business outcome correct, and persisted? |
| Database connectivity is restored | Is data consistent, fresh enough, and free of failover loss? |
| 5xx error rate dropped | Are there business errors, client timeouts, or requests excluded from samples? |
| Queues are accepting new messages | Are older messages backlogged, double-processed, or failing? |
| Alert resolved | Have user flows, data consequences, and stability been verified? |

During response, express goals in terms of **"what users can do, with what correctness and quality,"** such as "customers can complete a single payment and receive accurate order status," rather than "get pods back to Ready."

### 2.2. What Does Protecting Users Entail?

Depending on the system, types of harm to prevent or reduce include:

1. **Loss of usability:** users cannot log in, place orders, view data, or complete tasks.
2. **Incorrect or ambiguous outcomes:** system reports success before persistence, or returns errors when a transaction actually executed.
3. **Data loss, corruption, or duplication:** often harder to recover from than initial downtime.
4. **Financial and business obligation impacts:** double charges, missed deadlines, extra costs, or wrong reports.
5. **Security/privacy risks:** leaked data, misconfigured permissions, or communications logs containing sensitive data.
6. **Harm from bad responses:** telling users to retry an unsafe action, rerouting that causes duplicate writes, or rollbacks breaking data compatibility.

Therefore, "recover as fast as possible" must be understood under the constraint **do not cause greater harm**. An option slower by a few minutes that keeps data accurate and has a clear backout path can be better than a fast option leaving transactions irreconcilable.

## 3. Four Commonly Confused Milestones During Recovery

| Milestone | Question Answered | Example | What Cannot Yet Be Inferred |
|---|---|---|---|
| **Mitigated** | Has current impact been significantly reduced? | Disable faulty feature; most payment flows work again | Not guaranteed all flows work or data is reconciled |
| **Restored** | Have critical services met operational and stability criteria? | New transactions process properly, SLIs recover, end-to-end tests pass | Not guaranteed all consequences generated during the outage are resolved |
| **Recovered** | Have backlogged work, data, and remaining impacts been resolved acceptably? | Stuck orders reconciled; customers guided | Not guaranteed the underlying cause is permanently fixed |
| **Permanently fixed** | Have the defect and recurrence conditions been resolved and verified? | Fix timeout, add load and canary tests, deploy safely | Does not replace handling individual user consequences |

The terms *restored* and *recovered* may be defined differently by tools or policies. More important than terminology is **declaring with explicit scope, timestamp, and concrete evidence**.

Accurate example: "As of 10:42, new payment flows are stable across all tested regions; 120 transactions from the error window are under reconciliation and will be updated separately." This is far more accurate than "incident resolved" while transactions remain in unknown states.

### 3.1. Recovery Does Not Have to Wait for Root Cause

A recent change may correlate strongly with failures. If rollback is safe and can restore service, responders can execute it even before detailed root cause is clear. Root-cause investigation continues after users face less impact.

Conversely, if rollback risks breaking a new schema, deleting data, or causing duplicate transactions, consider alternatives like feature disabling, throttling, or read-only mode. **Speed matters, but safety and correctness are non-negotiable constraints.**

## 4. Setting Priorities Based on Real Impact

Before deep investigation, the Incident Commander (IC) and engineering team need a continuously updatable **impact picture**:

- **Who is affected?** All users, one region, one account tier, key customers, or internal users?
- **Which flow is broken?** Login, payment, search, writes, reporting, data export?
- **How is it broken?** Down, slow, wrong results, unknown status, risk of data loss?
- **Since when?** Distinguish between impact start, detection, and declaration times.
- **Scale and trend?** Are error rates, transaction counts, backlog, affected regions, or error budget burn rising?
- **Any safe temporary workaround?** Can users continue their journey another way without higher risk?
- **What could worsen next?** Cascading to dependent services, capacity exhaustion, data drift, or retry storms?

Never define severity solely from a single host or alert threshold. A bug affecting 1% of overall traffic yet blocking an entire customer group from submitting reports on time may require escalation. Nor should support ticket counts serve as the denominator instead of total affected users.

### 4.1. Tying SEV Classification to Action

Each organization must define its own criteria and mobilization authority. The table below is an **illustrative reference**:

| Level | Typical Signals | Coordination Goal |
|---|---|---|
| **SEV1 – Critical** | Broad disruption to essential functionality; major data risk or business impact | Activate IC, technical lead, communications lead; mobilize cross-team and update frequently |
| **SEV2 – High** | Significant degradation of an important segment/feature; workaround may exist | Coordinate owner, monitor trend and escalation milestones; inform affected parties |
| **SEV3 – Limited impact** | Narrow scope, lower urgency, handled via on-call at normal cadence | Ensure ownership, monitor, and upgrade SEV if risk changes |

SEV can move up or down as new data arrives. If data integrity risk is high while exact user count is unknown, explicitly note uncertainty and consider **declaring early** rather than waiting for spread.

### 4.2. Never Rely on a Single Metric to Conclude

An SLI (Service Level Indicator) describes measured quality, such as transaction success rate, high-percentile latency, or data freshness. An SLO (Service Level Objective) is the target for an SLI over a time window. *Error budget* is the allowable deviation from the SLO.

For instance, a **99.9% 30-day success-rate SLO** allows at most **0.1% of eligible requests** to fail within the measurement scope. However:

- Some business logic bugs do not manifest as HTTP 5xx.
- Aggregate metrics can hide a single region losing availability.
- Excluded requests must be rigorously defined.
- In low-traffic systems, percentages from small sample sizes carry high uncertainty.

To decide on recovery, combine **SLIs, end-to-end journey checks, data evidence, and real-world reports**.

## 5. Building Concrete, Verifiable Recovery Goals

Saying "fix checkout ASAP" does not tell the team when it is done. Translate goals into observable conditions:

> In affected regions, customers can create orders and pay once with confirmed results; valid transaction success rates and latency return to acceptable operating levels for the agreed observation window; no new duplicate transactions occur; transactions during the disruption window are recorded for reconciliation.

A strong recovery goal has four parts:

1. **Scope:** services, journeys, regions, user segments, data types.
2. **Quality thresholds:** SLIs and business checks to meet, anchored to normal operating levels or appropriate SLOs.
3. **Safety conditions:** no bad data writes, no expanding losses, no side effects from retries.
4. **Evidence and approver:** dashboards, safe test transactions, reconciliation checks, observation duration, and decision role.

The illustrative thresholds below are **not universal standards for every service**:

| Journey | Example Recovery Criteria | Evidence |
|---|---|---|
| Login | Test login succeeds with valid test accounts in affected regions; success rate returns to internal threshold | Synthetic checks, secret-free audit logs, regional SLIs |
| Order creation | Each valid request creates exactly one order; new orders do not stall | End-to-end tests, order metrics, idempotency key checks |
| Payment | Each request returns clear status; no duplicate confirmations | Safe checks in appropriate environment, reconciliation counts, provider status |
| Queue processing | New messages processed; old backlog drains at expected pace | Queue age, throughput, retry/dead-letter queues, outcome checks |
| Reporting | Outputs meet acceptable freshness and correctness | Timestamps, source-record comparisons, customer-group checks |

**A "restored" milestone must specify what has been achieved and what remains under monitoring.**

### 5.1. RTO, RPO, and Usage Limits

In services with business continuity/disaster recovery plans, you may encounter:

- **RTO (Recovery Time Objective):** target duration to restore a function/service after disruption, as defined by the organization.
- **RPO (Recovery Point Objective):** maximum acceptable data loss **measured in time** when restoring data to a pre-incident point.

For example, a 30-minute RTO and 5-minute RPO are **planning targets** for a specific scenario—not automatic guarantees, nor permission to lose arbitrary transaction data. For money and regulated data, systems may require fuller recovery, reconciliation, or reconstruction than a generic RPO suggests.

RTO/RPO do not replace SEV, SLIs/SLOs, or user experience verification: they answer different questions. Never promise a public recovery time just because a document lists an RTO without real progress evidence.

## 6. Action Order to Reduce User Harm

A useful response decision framework is:

1. **Stop ongoing harm:** isolate failing components, pause operations that corrupt data, block unsafe automatic retries.
2. **Keep safe functions running:** preserve valid read paths, display statuses, apply controlled graceful degradation.
3. **Reduce impact scale:** roll back, disable feature flags, reroute traffic, shed load, or scale capacity after risk assessment.
4. **Restore critical journeys:** verify end-to-end transactions, SLIs, write outcomes, and returned responses.
5. **Handle remaining impacts:** reconcile data, safely replay jobs, support customers, and fix root causes long-term.

Steps can run in parallel. Engineering investigates rollback while the communications lead sends updates and support collects affected cases. **Do not delay notifications just because root cause is unknown.**

### 6.1. Trade-Off Matrix for Choosing Mitigations

| Measure | How Can It Help? | Checks Required Before and After |
|---|---|---|
| **Version/config rollback** | Return to stable behavior prior to change | Schema/data compatibility, dependency shifts, backout path, SLIs, and business flows |
| **Feature flag / disable branch** | Isolate failing feature to protect main flow | Impact on access rights, data state, and user messaging |
| **Rate limiting / load shedding** | Prevent cascading collapse, reserve capacity for critical requests | Fair priority rules, error codes and retry guidance, risk of dropping wrong traffic |
| **Failover to backup region/provider** | Restore capacity when primary dependency fails | Data freshness, split-brain prevention, backup capacity, cutover sequence |
| **Read-only mode / pause writes** | Prevent further data corruption when consistency is uncertain | Blocked actions, user notice experience, criteria to reopen writes |
| **Pause workers or retries** | Stop loops worsening the incident | Will messages expire/drop, ability to reprocess once per business semantics |
| **Restore data from backup** | Recover after data loss/corruption | Restore point, RPO, subsequent records, restore order, and reconciliation checks |

Before any major operation, engineers should state: **expected impact reduction, how soon results are observable, new risks, stop/reversal triggers, and decision authority**. Afterward, compare before/after signals instead of relying on a gut feeling that things "look fine."

### 6.2. The Fastest Measure Is Not Always Best

Suppose payments hang and the team has two options:

- **Option A:** Tell all customers to click pay again right away. Apparent completion rates might rise, but earlier ambiguous transactions risk double charges.
- **Option B:** Temporarily block automatic retries on ambiguous transactions, show users "verifying," query provider status by transaction ID, and allow retries only when safe.

If the system lacks idempotency guarantees or cannot verify old transaction states, **Option B protects users better**, even if initial progress looks slower. Only reopen normal payment retries once ambiguity is resolved.

## 7. Protecting Data and Transaction Correctness

A performance incident can turn into a data incident through uncontrolled reactions. Distinguish three cases:

1. **Confirmed failed request:** produced no side effects; safe to retry under verified rules.
2. **Confirmed succeeded request:** outcome verified; do not repeat side effects.
3. **Unknown-status request:** client timed out, yet backend or provider may have completed it; **never infer failure solely from a client timeout**.

In the third case, users clicking again or automated retries can create duplicates. Safeguards depend on architecture:

- Use an **idempotency key** for side-effecting operations and ensure handlers preserve consistent outcomes for identical requests within design scope.
- Store correlation IDs/transaction IDs to query outcomes and join records across services.
- Configure bounded retries with exponential backoff, retrying only safe error classes.
- Maintain **reconciliation** workflows against authoritative sources, such as payment providers.
- Inspect DLQs, backlogs, and "pending" or "unknown" transactions post-recovery.
- Preserve audit logs per policy for investigation without pasting personal data into public incident channels.

**Idempotency does not automatically make every side effect safe:** define key scope, result retention TTL, uniqueness, and behavior when the same key arrives with a different payload. For money movement or high-impact transactions, adhere strictly to system and partner guarantees.

### 7.1. When to Gracefully Degrade Functionality?

Sometimes full restoration takes time. Rather than letting users receive bad results, an organization can choose to:

- Allow **order viewing only**, temporarily locking new order creation.
- Allow login and lookups while pausing high-risk write operations.
- Queue requests in a **processing** state without claiming success prematurely.
- Temporarily hide secondary features to free resources for critical paths.

Degraded modes need **clear boundaries**, understandable user messages, exit criteria, and dedicated monitoring. If disabling a feature alters contractual or regulatory expectations, coordinate with authorized stakeholders per company process.

## 8. Protecting Information and Privacy During Response

Urgency often tempts responders to share raw logs, screenshots, or customer records to debug faster. This can create a secondary harm beyond the initial outage.

Practical rules:

- Never post tokens, passwords, API keys, payment details, or personal data in broad incident channels.
- Restrict dashboard, ticket, and dump access by role; share only the minimum data needed to decide.
- Use anonymized reference IDs/correlation IDs when discussing customer cases.
- If data exposure, misconfigured permissions, or intrusion is suspected, trigger security response workflows in parallel and preserve evidence under authorized guidance.
- Avoid "clearing logs," purging queues, or deleting records just to clean up metrics before assessing evidence loss or user impact.

Transparency with users **does not require publishing sensitive internal details**. State verified scope and consequences, handling status, and when new information will arrive.

## 9. Incident Command Keeps Recovery Goals Aligned

When multiple teams engage, the IC must keep one shared question in focus: **"Which action right now reduces user risk and moves the service toward the safest state?"**

| Role | Contribution to Recovery Goals |
|---|---|
| **Incident Commander (IC)** | Set priorities, assign SEV, delegate roles, set review cadence, coordinate escalation, make authorized decisions |
| **Technical/Operations Lead** | Evaluate technical options, design verification, report risks, and coordinate executors |
| **Communications Lead** | Turn verified facts into consistent updates; align on next update times |
| **Scribe/Timeline Keeper** | Record timestamps, facts, decisions, changes, outcomes, and open uncertainties |
| **Support/Customer Liaison** | Aggregate user symptoms, supply test cases, track individual support/reconciliation |
| **SME (domain expert)** | Investigate and execute assigned tasks, spot hidden risks, report verification signals |

In small teams, one person may hold several roles, provided ownership is explicitly recorded. If the IC gets bogged down debugging one branch, they risk missing escalations, communications, or conflicting actions from another team.

### 9.1. Setting Guardrails and Decision Checkpoints

One effective coordination cadence:

1. IC states **current state and desired outcome** in user terms.
2. Technical lead proposes at most a few viable options with expected effect, risks, and needed evidence.
3. IC or authorized decision-maker selects the course per policy; record **who does what** and when to review.
4. Team executes one controlled change, watching before/after data.
5. IC updates status; if targets aren't met, adjust hypothesis or plan based on evidence.

This process **reduces overlapping changes**, preventing multiple engineers from tweaking production at once and obscuring which change caused what observation.

## 10. Communication Is Also a User Protection Measure

Wrong or late information causes users to repeat harmful actions, miss switching to backups, or falsely assume data was saved.

A good update typically covers:

1. **Status:** investigating, mitigation identified, verifying recovery, partially restored, or restored.
2. **Confirmed impact:** features, user groups, approximate start time; state explicitly if scope is still under assessment.
3. **Safe guidance:** whether to retry or pause, and any verified workaround.
4. **Actions underway:** describe at a useful level without speculating on root cause.
5. **Next update time:** when news will follow, even without a recovery ETA.

### 10.1. Example Message When Transaction Status Is Unknown

> **10:18 (UTC+7) — Investigating / In Progress.** We have confirmed that some payment transactions may not display immediate results. If your transaction shows as "processing," please **do not place the same order again** until its status updates or support confirms. Our engineering team is working to mitigate the issue and verify transaction outcomes with linked systems. We will update again at **10:33 (UTC+7)**.

Only advise "do not reorder" when verified appropriate for the actual product behavior. If universal advice isn't possible, clearly describe the affected group and support channel so unaffected users aren't blocked needlessly.

### 10.2. Example Update When Service Resumes

> **10:52 (UTC+7) — Payment functionality restored.** We have confirmed via monitoring and end-to-end checks that new transactions are processing normally. Some transactions created during the disruption window are still undergoing reconciliation; their statuses will be updated via your account or appropriate support channels. We continue to monitor service stability.

**Do not state "all transactions completed" while data remains unprocessed.** If scope or timestamps remain uncertain, use qualified wording and keep investigating.

### 10.3. Coordinating with Support and Stakeholders

Support needs a single source of truth to answer individual customers; they also help catch lingering failures after dashboards look healthy. For business teams, updates should specify what workflows can resume, what stays paused, and who handles fallout. For customers, prioritize actionable facts and safe guidance; avoid publishing raw logs or unverified technical hypotheses.

## 11. Mitigation and Recovery Validation Loop

~~~mermaid
flowchart TD
    A["Detect impact or risk"] --> B["Assess impact and immediate protective measures"]
    B --> C["Declare incident, assign SEV, assign roles"]
    C --> D["Define goals, recovery criteria, and risk limits"]
    D --> E["Select and execute controlled measure"]
    E --> F["Measure SLIs, verify journeys, and check data correctness"]
    F --> G{"Recovery criteria met?"}
    G -- "No" --> H["Update hypotheses, scope, and plan"]
    H --> E
    G -- "Yes" --> I["Observe stability, confirm with IC"]
    I --> J{"Unresolved user consequences remain?"}
    J -- "Yes" --> K["Assign owner, reconcile, and track support"]
    J -- "No" --> L["Notify and close per process"]
    K --> L
    L --> M["Blameless postmortem, improvements, and drills"]
~~~

This diagram is a guiding framework; in reality investigation, communication, and data protection run **in parallel**. If lingering consequences remain severe or keep degrading service, the IC may need to **keep the incident open** rather than merely handing off. Closure decisions must follow organizational incident governance criteria, not simply ticket assignment.

### 11.1. How Long Should "Stability" Be Observed?

No single duration fits every system. Observation windows should reflect:

- Latency from request to final business outcome.
- Retry, batch, queue, and cache cycles that can delay failure visibility.
- Self-healing or oscillation behaviors of recently applied changes.
- Scale, severity, and cost of closing an incident too early.

For instance, a synchronous real-time API shows effects almost immediately, whereas a 15-minute batch reporting pipeline needs verification across at least one full cycle. **Stability windows should be defined and recorded**, not picked arbitrarily once a chart looks pretty.

### 11.2. Evidence to Declare Recovery

An evidence package can include:

| Evidence Type | Specific Checks |
|---|---|
| SLIs/monitoring | Success ratio, latency, throughput, saturation, errors by region/feature, and trends |
| User journeys | Safe end-to-end tests across affected paths; real behavior and business outcomes |
| Data | No new data loss/duplication; check pending transactions, consistency, or freshness |
| Queues and jobs | Backlog, message age, DLQ, safe replayability, and completion rates |
| Dependencies | Providers, backup regions, database replication, sufficient headroom |
| Real-world reports | Incoming tickets, affected customer segments, support verification |
| Changes made | Deployment/rollback IDs, executor, timestamps, and before/after results |

Not every type of evidence is mandatory in every incident. Pick indicators reflecting **the ways the service could still be harming users**.

## 12. Case Study: Payments Restored Yet Transactions Still Need Reconciliation

**Hypothetical context:** Checkout calls a payment provider. A timeout change causes many client requests to terminate early, while some payments may have succeeded at the provider. All timestamps, counts, and values below are illustrative learning data.

### 12.1. Progression and Decisions

| Time (UTC+7) | Evidence / Decision | User Protection Goal |
|---|---|---|
| **10:00** | Rollout of new timeout configuration | Record change for timeline correlation |
| **10:05** | Users hit timeouts; some orders have unclear results | Recognize duplicate transaction risk on retry |
| **10:09** | Failure rate alert fires and support receives matching tickets | Verify impact via SLIs, end-to-end checks, tickets |
| **10:12** | Declare SEV1 per hypothetical criteria as core payments broadly affected | IC assigns roles, unifies status, prioritizes harm reduction |
| **10:18** | Notify customers about pending transactions and verified safe guidance | Prevent repeated clicks risking duplicate charges |
| **10:23** | Technical lead selects rollback after evaluating data compatibility | Restore new transactions via reversible action |
| **10:28** | Rollback completes, error rate begins dropping | Do not declare recovery yet; still need flow & data checks |
| **10:39** | New transactions pass end-to-end checks; regional SLIs acceptable | Verify critical functionality works correctly |
| **10:45** | Identify 120 transactions in error window with unreconciled statuses | Build tracking list; do not advise bulk retries |
| **10:50** | IC confirms new payment flow restored after observation | Publish status with clear scope limits |
| **11:10** | Reconciliation team queries provider outcomes by transaction ID | Reduce wrong/duplicate transaction risk; identify users needing help |
| **Post-incident** | Analyze root cause, review alerts/canary/runbooks | Prevent recurrence and shorten next response |

Notice that the same incident yielded at least three distinct outcomes:

1. **New payment flows worked again** at 10:50 per hypothetical criteria.
2. **120 older transactions needed reconciliation**, so all users could not yet be declared impact-free.
3. **Root cause and contributing conditions** still needed post-incident fixes via bug/problem and change request.

Whether to close the incident at 10:50 or hold it open until reconciliation completes depends on remaining impact severity and company policy. Either way, **never let those 120 transactions vanish from work tracking**.

### 12.2. If the Team Only Optimized One Metric

Looking only at HTTP 5xx, the team might declare victory once rollback succeeded. Looking only at recovery speed, they might tell users to retry every transaction. Both ignore **payment state correctness**.

A better goal explicitly states:

> "Restore new transactions to acceptable quality without increasing duplicate transaction risk, and reconcile all unknown-status transactions with specific owners."

### 12.3. Choosing Post-Incident Improvements

From the hypothetical scenario, action items could include:

| Action | Role Owner | Completion Evidence |
|---|---|---|
| Test timeouts against realistic backend latency distributions | Checkout team | Test fails with faulty config under representative load |
| Canary and auto-halt rollout when payment failure rate exceeds threshold | Release team | Canary fault drill triggers rollout halt per rule |
| Runbook for "payment status unknown" with reconciliation queries | Operations and payments team | Drill processes a pending transaction without duplicates |
| Improve business error monitoring segmented by region | Observability/on-call | Hypothetical failure detected before target threshold |
| Notification templates and support handoff workflow | Communications/support | Drill shows support delivers consistent, timely guidance |

Never replace a postmortem with "the deployer picked the wrong timeout." Analyze **why that config was approved, what tests and guardrails were missing, and whether detection/comms lagged**, then assign verifiable actions.

## 13. Short Runbook Template for Recovery Goals

A runbook must contain actionable steps, links to data sources, and warnings on risky actions. Below is an **illustrative framework** to adapt to real systems:

~~~text
RUNBOOK: Failed or unknown-status payment transactions

Triggers:
- Failure/timeout SLI exceeds internal threshold; or
- Support confirms multiple cases unable to complete payment.

Goals:
- Reduce failed transaction rate while keeping prior transactions safe.
- Prevent duplicate charges/orders from uncontrolled retries.
- Declare restored only when new flow and data have proper evidence.

Triage:
1. Record detection time, estimated impact start, affected regions and segments.
2. Check payment SLIs, logs/traces, provider status, queues, DLQ.
3. Assess data risk and assign IC if declaration criteria met.

Mitigation:
4. Identify most recent changes; evaluate rollback/feature flag/load shedding.
5. For unknown-status transactions, verify idempotency and reconciliation plan.
6. Record executor, timestamp, goal, risks, and action rollback plan.

Validation:
7. Run safe end-to-end payment checks, regional SLIs, and stability check.
8. Identify count of pending/unknown transactions, owner, and reconciliation plan.
9. IC confirms true status, communications, and next update time.

Stop / escalation points:
- Risk of duplicate transactions, data loss, ledger mismatch
  => halt risk-increasing actions; contact data/reconciliation owner.
- Mitigation does not improve metrics or risk spreads
  => re-evaluate SEV, resources, and options.

Links to populate: Dashboard / Trace / Deployment / Idempotency / Provider / Support
Verifier and last updated timestamp: ...
~~~

Do not paste production commands into a runbook without execution preconditions, access permissions, verification steps, and backout paths. Runbooks must be **drilled and updated** as system architecture evolves.

## 14. Measuring Response Outcomes to Reflect User Protection

An organization can track:

| Metric | Purpose | Caveats |
|---|---|---|
| **Time to detect** | From impact start to detection, per agreed definition | Distinguish impact start from alert firing |
| **Time to acknowledge** | From actionable signal to responder pickup | Does not directly measure harm reduction speed |
| **Time to mitigate** | From impact start until impact drops significantly | Clearly define "significantly" and data source |
| **Time to restore** | From impact start until service meets recovery criteria | Not synonymous with completing root-cause fix |
| **User impact** | Failed transaction count/rate, duration, segments, blocked flows | Avoid treating ticket count as total scale |
| **Remaining consequences** | Pending orders/transactions, backlog size, reconciliation time, open tickets | Prevents forgetting harm after APIs recover |
| **Communication quality** | Time to first update, consistency, on-cadence updates | Discourage publishing ungrounded ETAs |
| **Improvement effectiveness** | Verified post-incident actions, successful drills, reduced recurrence | Avoid counting only written postmortems/runbooks |

**MTTR** has multiple expansions (*mean time to restore/repair/recover*). Reports should state the exact definition and milestone rules rather than using the acronym standalone. Metrics serve system improvement—**never use them to blame individuals** or incentivize hiding incidents to polish numbers.

### 14.1. Does Error Budget Dictate How to Respond?

Error budget burn rate helps gauge deviation from SLO and prioritize reliability work. However, when facing data corruption, financial loss, or critical obligation breaches, never cite "remaining error budget" to delay response. **Error budget is a long-term engineering decision tool, not a license to harm users.**

## 15. Scenario Drill Exercises

### Scenario A — Green API, Wrong Data

After recovering a reporting service, the HTTP 5xx dashboard drops to 0. However, data freshness for one customer group lags 45 minutes against a 10-minute internal commitment.

**Question:** Can restored be announced? What else needs checking?

**Suggested answer:** Full recovery of the reporting service cannot yet be claimed. Check freshness SLIs, affected user scope, backlog, and sync progress. If lookup features work with stale data, communicate **remaining degradation** and the remediation plan clearly; confirm restored once freshness criteria are met.

### Scenario B — Fast Rollback with Potential Data Loss

A new release altered schema and caused write errors. Operations can roll back the old app in two minutes, but the old version cannot read newly written database fields.

**Question:** Should you roll back immediately?

**Suggested answer:** Assess compatibility risk and data impact first. You may need to lock writes, disable the faulty feature, deploy a forward-compatible build, or choose another recovery path. Record decision-maker, stop conditions, and verification method. Never sacrifice data just for a short recovery time without evaluating consequences.

### Scenario C — Users Advised to Retry Payment

Clients time out, yet the provider may have processed funds. Support plans to send "please click pay again immediately."

**Question:** What is the main risk and what should be done?

**Suggested answer:** Risk of duplicate transactions or orders. Verify status from the authoritative source, idempotency mechanisms, and safe guidance first. Support uses messaging confirmed by incident/communications lead, prioritizing notice of uncertain status and how to monitor current transactions.

### Scenario D — Service Running Again, Backlog Remains

After restarting workers, new requests succeed. 50,000 old messages sit in the queue, estimated to take hours to drain; part of customer dashboard data is still missing.

**Question:** Is recovery complete? What tasks must be assigned?

**Suggested answer:** Only partial service capability is restored. Monitor queue age and drain rate, prioritize safe processing, inspect retries/DLQ, and ensure no duplicate processing. If impact remains major, keep the incident open; if eligible for handoff, assign an owner, completion criteria, and update affected customers.

### Scenario E — Trading Off Uptime vs. Correctness

A storage cluster hits a sync failure. Failing over to the backup region can quickly restore write APIs, but replication lag is unknown, risking loss of latest records.

**Question:** Which goal takes priority and what facts must be gathered?

**Suggested answer:** Evaluate data consistency and restore points before enabling writes in the backup region. Check RPO, reconciliation feasibility, split-brain risk, and business data requirements. Read-only mode may prevent divergence while verifying. High-data-impact decisions require proper approval authority.

## 16. Recovery Validation Checklist for ICs and Operations Teams

Before declaring restored or closing an incident, verify:

- [ ] **Users:** Which segments/journeys are working normally? Which remain impacted?
- [ ] **Correctness:** Is there evidence of no new wrong/duplicate/lost data?
- [ ] **SLIs and business checks:** Have key metrics and end-to-end checks met appropriate thresholds?
- [ ] **Stability:** Observed long enough given retry, batch, cache, and dependency behaviors?
- [ ] **Dependencies:** Are any services/regions/providers still degraded and risking recurrence?
- [ ] **Backlog and consequences:** Do all unknown transactions, tickets, and backlogged jobs have scope, owners, and remediation plans?
- [ ] **Technical decisions:** Are changes recorded on the timeline, verified before/after, with backout plans if needed?
- [ ] **Communication:** Are stakeholders updated on true status, remaining scope limits, and next update time?
- [ ] **Closure/handoff:** Did the IC confirm per policy; are unfinished tasks protected across shift changes or incident closure?
- [ ] **Improvement:** Are blameless postmortem, runbooks, drill lessons, and action items planned with verification criteria?

Close a response by asking three pragmatic questions:

> **Can users complete their tasks properly again?**  
> **Have we prevented and managed all newly created or lingering harms?**  
> **Do we have clear evidence for the current status and clear owners for what comes next?**

Reliability is measured not only by how fast a system comes back online, but by **safe recovery, harm minimization, and preserving user trust**. When response goals center on business outcomes, accurate data, clear communication, and verified evidence, DevOps teams make better decisions even in the tensest minutes of an incident.
