# Draining Backlogs Without Re-Triggering Overload

## Learning Objectives

After this lesson, learners can:

- Explain why **falling queue depth** does not prove a backlog is resolved; distinguish ready, scheduled, in-flight, retry, dead-letter, and finalized work.
- Measure backlogs using **logical jobs, job age, business deadlines, and work units**; separate valid remaining work, expired jobs, duplicates, unknown side effects, and manual-review items.
- Calculate **net drain rate**, estimate drain time, and allocate capacity safely across new traffic, backlog, essential background work, and burst/failover headroom.
- Design processing priority by **deadline, user impact, tenant fairness, dependencies, and completion validity**, avoiding starvation, head-of-line blocking, and noisy-neighbor issues.
- Drain backlogs progressively using concurrency/rate limits, backpressure, retry budgets, circuit breakers, idempotency, deduplication, and event ordering guards.
- Track business outcomes, queue age, terminal resolution, retry amplification, DLQs, dependency saturation, data correctness, and observability; decide ADVANCE/HOLD/STOP/ROLLBACK in Incident Command.
- Build runbooks, case studies, blameless postmortems, and game days so **DEVOPS_INCIDENT_MANAGEMENT** handles backlogs safely without re-causing incidents.

## 1. Why Can Draining a Backlog Re-Trigger an Incident?

An order service suffered database overload. The team shed new traffic, paused several workers, and restored the API. During the outage, thousands of jobs piled up in queues: order status updates, notifications, inventory syncs, payment reconciliations, and partner webhooks.

Once the API returned 2xx, an engineer bumped worker concurrency from 10 to 200 to "clear the queue as fast as possible." As a result:

- Workers opened too many DB connections, starving live checkout traffic.
- The payment provider returned 429s; workers retried simultaneously, pushing attempts far above logical job counts.
- Cold caches and status-update queries spiked DB read/write pressure.
- Timed-out messages were redelivered, creating duplicate side-effect risks in non-idempotent handlers.
- Expired legacy jobs still executed, sending stale notices or invalid mutations.
- Ready queue depth fell because messages moved to retries/DLQs while actual work remained incomplete.

**Draining a backlog is an intentional load increase.** Every job consumes CPU, DB, network, provider quotas, and resources shared with live traffic. Unbounded "queue clearing" can trigger a second outage right after mitigating the first.

In the **Service Recovery** chapter of **DEVOPS_INCIDENT_MANAGEMENT**, the objective is restoring **business outcomes of queued work** at a sustainable pace while protecting new traffic, data, and dependencies. Teams must distinguish:

1. **Queue accepting messages again:** producers/consumers connected and brokers up.
2. **Backlog actively processing:** jobs dequeued, though potentially stuck in-flight or retrying.
3. **Backlog genuinely shrinking:** logical jobs reaching final states faster than new arrivals.
4. **Backlog resolved:** work completed, validly canceled, or dispositioned per policy; DLQ/unknowns owned and tracked.
5. **Service stable post-drain:** new load, legacy work, and dependencies all stay within bounds.

> **Principle:** Count work by logical job and final outcome, not worker delivery attempts. Falling queue depth is just one signal; business completion, age, side effects, and dependency health determine whether a backlog drained safely.

### 1.1. Backlog Differs from Queue Depth

A system may show `ready_messages = 0` while still holding:

- 500 in-flight jobs without final outcomes.
- 300 jobs waiting on scheduled retries.
- 200 DLQ jobs awaiting triage.
- 150 expired jobs not yet canceled/marked.
- 40 operations that timed out after downstream side effects may have committed.
- 80 jobs paused by tenant or dependency rules.

A dashboard measuring only ready queue depth shows "0" while thousands of jobs remain unresolved.

### 1.2. Three Goals That Must Hold Together

| Goal | Question | Success Signal |
| --- | --- | --- |
| **Protect new traffic** | Do live checkout/login/API flows stay within SLO? | Business SLIs, latency, and capacity stay stable |
| **Clear legacy work** | Does backlog shrink by logical jobs and age? | Terminal resolutions > arrivals; oldest age falling |
| **Preserve accuracy and safety** | Do retries/replays avoid duplicate side effects, wrong states, or permission leaks? | Idempotency, reconciliation, audits, and hard gates pass |

Never sacrifice one goal to polish another. If backlog drops while live checkouts time out, recovery is unstable. If new traffic looks healthy while legacy work sits forgotten, user impact persists.

## 2. State Model of a Logical Job

### 2.1. Tracking the Full Lifecycle

One broker message does not necessarily equal one business job. One logical job may undergo multiple deliveries/attempts while having only **one final business outcome**.

```mermaid
stateDiagram-v2
    [*] --> READY: accepted
    READY --> IN_FLIGHT: worker claims
    IN_FLIGHT --> SUCCEEDED: terminal success
    IN_FLIGHT --> CANCELLED: valid cancellation
    IN_FLIGHT --> RETRY_WAIT: transient failure
    RETRY_WAIT --> READY: retry becomes due
    IN_FLIGHT --> DLQ: retry exhausted / poison
    DLQ --> READY: approved redrive
    DLQ --> CANCELLED: approved terminal disposition
    SUCCEEDED --> [*]
    CANCELLED --> [*]
```

States must align with the system contract:

| State | Meaning | Still Unresolved Work? |
| --- | --- | --- |
| **READY** | Available for worker pickup | Yes |
| **IN_FLIGHT** | Held by worker, awaiting final outcome | Yes |
| **RETRY_WAIT / SCHEDULED** | Waiting for next eligible retry time | Yes |
| **DLQ / QUARANTINED** | Isolated due to failures, awaiting disposition | Yes, until dispositioned |
| **PAUSED / BLOCKED** | Paused due to dependency, tenant, or business rules | Yes |
| **SUCCEEDED** | Verified final business outcome achieved | No |
| **CANCELLED / EXPIRED** | Canceled/expired per business rules with audit | No, if policy accepts this as terminal |
| **UNKNOWN** | Insufficient evidence whether side effect occurred | Yes; requires reconciliation |

Moving a message from READY to DLQ does not resolve the job. Likewise, a worker ACKing delivery does not prove business success if the ACK happened before commit or audit logging failed.

### 2.2. Logical Jobs, Messages, and Attempts

| Entity | Example | How to Count |
| --- | --- | --- |
| **Logical job** | "Send order O-123 status update to partner" | One business unit of work |
| **Message / event** | `order.dispatched` event published | May have duplicate deliveries |
| **Attempt** | Worker try 1 times out; try 2 retries | Multiple attempts for the same logical job |
| **Side effect** | Send webhook, charge card, update ledger | Requires idempotency / reconciliation |
| **Final outcome** | Delivered/accepted, valid fail, policy-canceled | One recorded terminal state |

A job taking 5 attempts is still **one logical job**. Counting 5 attempts as 5 completed jobs inflates throughput and drain rates. If workers ACK and drop final state tracking, dashboards report high throughput while customers still miss results.

### 2.3. Defining Business Final Outcomes

Not every job needs technical execution success to conclude. A job can:

- Succeed and record final state.
- Cancel validly because the user canceled the order before deadline.
- Expire and close per policy.
- Reject validly under business rules.
- Route to manual handling with explicit ownership and status if policy allows.

Conversely, timeouts, HTTP 202s, broker ACKs, exhausted retries, or vanished messages **are not automatic final outcomes**. Keep UNKNOWN separate until evidence arrives.

## 3. Inventorying the Backlog Before Scaling Workers

### 3.1. Snapshots Must Capture Count, Age, and Business Value

Before draining, capture a snapshot by queue/topic, partition, tenant/tier, job type, and state:

| Field | Meaning |
| --- | --- |
| Total unresolved logical jobs | Sum of READY + IN_FLIGHT + RETRY_WAIT + un-dispositioned DLQ/blocked |
| Oldest age | Age of the oldest unresolved job |
| Age distribution | p50/p90/p95/p99 or age buckets |
| Arrival rate | New logical jobs arriving per minute |
| Terminal resolution rate | Jobs reaching final outcomes per minute |
| Retry rate | Attempts and jobs re-entering retry |
| In-flight | Jobs currently held by workers |
| Scheduled / retry wait | Jobs awaiting future retry timestamps |
| DLQ / quarantine | Jobs needing triage and owners |
| Expired / canceled candidates | Jobs potentially obsolete if policy permits |
| Work units | Estimated processing cost rather than raw job counts |
| Tenant / priority mix | Load distribution and impact severity |
| Dependencies | DBs, providers, storage, APIs invoked by jobs |

If brokers lack logical job counts, reconcile broker metrics with job ledgers/audits or pre-built aggregates. Never full-scan production tables while the DB is overloaded just for exact numbers.

### 3.2. Job Age Matters More Than Raw Depth

A queue with 10,000 jobs arriving in the last minute may be less urgent than 1,000 jobs waiting 6 hours if the latter already breaches SLAs. Track:

- **Age of oldest unresolved job:** longest-waiting job lacking a final outcome.
- **Age buckets:** 0–1 min, 1–5 min, 5–15 min, 15–60 min, >1 hour (tuned to SLA).
- **Time-to-deadline:** remaining margin before breaching commitments.
- **Age by priority / tenant:** prevents small cohorts hiding behind noisy high-volume traffic.
- **End-to-end age:** from logical job creation to final outcome, not merely time sitting in broker.

If queue depth drops while oldest age rises, workers may be draining fresh jobs while starving old ones, or old jobs are piling into retries/DLQs—showing the backlog is not resolving cleanly.

### 3.3. Classify Work Before Replaying

| Category | Symptoms | Handling |
| --- | --- | --- |
| **Transient** | Timeouts, 429s, temporary dependency faults | Retry with backoff/jitter and budgets |
| **Permanent / business reject** | Order canceled, invalid contract data | Valid final disposition; no infinite retries |
| **Poison message** | Consistently crashes parse/schema/handler | Quarantine, preserve payload/evidence per policy, fix cause, then redrive carefully |
| **Duplicate** | Same logical/event ID already processed | Deduplicate; verify side effects and final state |
| **Expired / stale** | Past deadline, source data superseded | Apply cancellation/compensation policy; never drop silently |
| **Unknown side effect** | Caller timed out while downstream may have committed | Reconcile before retrying |
| **Dependency blocked** | Provider/API rate-limited or down | Pause/throttle affected queue; protect downstream |
| **Manual review** | High value/risk, insufficient evidence | Route to owner per workflow |

**Never replay an entire DLQ with one click.** First identify root causes, versions/schemas, side effects, ordering, and idempotency. A DLQ is a quarantine zone for decisions—not a trash bin or a second queue to blast with unbounded workers.

### 3.4. Check Schema and Version Compatibility

Backlogs can hold events emitted by earlier builds:

- Renamed fields or changed types.
- Schema versions unsupported by current consumers.
- New workers interpreting legacy state differently.
- Events emitted pre-commit or missing correlation IDs.
- Consumers rolled back while newer payloads remain queued.

Before bulk draining, safely sample payloads across schemas/versions, verifying contracts and handlers. For poison messages, log version, error, event ID, and disposition. Never mutate historical payloads directly without audits and approved migration procedures.

## 4. Setting Priority Order and Protecting Fairness

### 4.1. Not All Old Jobs Carry Equal Value

Prioritization criteria include:

1. **Deadline / SLA:** which jobs are near or past commitments?
2. **User impact:** money movement, access rights, order fulfillment, vs. secondary alerts?
3. **Dependencies:** which jobs unblock subsequent steps?
4. **Current validity:** are jobs still valid and relevant against current source data?
5. **Resource cost:** do jobs trigger expensive provider calls, heavy DB writes, or huge payloads?
6. **Side-effect risk:** payments/refunds, inventory, permissions, external webhooks?
7. **Fairness:** which tenants have waited longest or risk starvation?

Avoid naive "highest dollar value first" policies if they starve everyone else indefinitely. Maintain transparent policies and business/security owners for sensitive classes.

### 4.2. Priority Queues Can Cause Starvation

If workers always pull HIGH before LOW, LOW queues may never run while HIGH keeps arriving. Mitigations include:

- **Aging:** boost priority as wait time grows.
- **Weighted fair scheduling:** guarantee minimum capacity shares per class.
- **Per-tenant concurrency / rate caps:** stop one tenant from hogging all workers.
- **Deadline-aware scheduling:** prioritize near-deadline jobs while preserving fairness.
- **Reserved capacity:** isolate workers/rates for interactive or critical jobs.
- **Bounded priority bursts:** serve N high jobs, then serve other classes.

Illustrative training policy:

| Lane | Purpose | Illustrative Worker Capacity Share |
| --- | --- | ---: |
| Critical financial / data integrity | Reconciliation, safe state repair | 20% |
| User deadline near | Orders/fulfillment nearing SLA breach | 40% |
| Standard backlog | Regular queued tasks | 30% |
| Low priority / maintenance | Deferrable tasks | 10% |

These shares **are not universal standards**. When the critical lane is empty, idle capacity can be borrowed by other lanes per policy, then reclaimed safely when critical demand returns. Avoid rigid walls that waste capacity while another lane breaches deadlines.

### 4.3. Tenant Fairness and Noisy Neighbors

One large tenant might generate 80% of backlog via continuous partner webhook retries. Global FIFO lets that tenant starve smaller customers. Apply:

- Weighted fair queues or per-tenant token buckets.
- Max in-flight jobs / concurrency per tenant.
- Burst and retry budgets per tenant.
- Age-based escalation so old jobs from small tenants are not ignored.
- Dashboards segmented by tenant tier/cohort rather than aggregate only.
- Dedicated workflows for tenants with special SLAs/contracts.

Never put raw tenant IDs into high-cardinality metric labels; use controlled tiers/segments on dashboards and access-controlled audits for granular investigations.

### 4.4. Dependency Ordering and Partition Keys

If concurrent jobs mutate the same order, inventory, or account, parallel execution can invert order:

- `reserve_inventory` must precede `release_inventory` per contract.
- `payment_authorized` and `payment_voided` must preserve state transitions.
- Webhook version 12 must not overwrite version 13.
- Partitioning by aggregate ID keeps per-key order, though hot keys can bottleneck.

Define **ordering scope** (global, partition, aggregate, tenant, or unordered), version/sequence guards, and out-of-order handling. Never raise concurrency at the cost of breaking business-required ordering.

## 5. Calculating Net Drain Rate and Drain Time

### 5.1. Backlog Formula by Logical Jobs

Let:

- `P_t`: unresolved logical jobs at time \(t\), covering READY, IN_FLIGHT, RETRY_WAIT, BLOCKED, and unhandled DLQ.
- `A`: new logical jobs arriving per minute.
- `R`: logical jobs reaching **valid final outcomes** per minute (success, policy-compliant cancel/expiry, or approved terminal disposition).

When measurement scope and units stay constant:

\[
P(t + Delta) = P(t) + A * Delta - R * Delta
\]

Net drain rate:

\[
D = R - A
\]

- **D > 0:** total backlog shrinks.
- **D = 0:** backlog stays flat, regardless of attempt volume.
- **D < 0:** backlog keeps growing.

If initial backlog is 12,000 jobs, arrivals are 240 jobs/min, and final resolutions hit 360 jobs/min:

\[
D = 360 - 240 = 120
\]

Estimated drain time (assuming steady rates):

\[
T = 12,000 / 120 = 100
\]

This linear estimate assumes stable arrivals, terminal resolution rates, and job mix without abnormal requeue/priority stalls. In practice, adjust for work units, age distribution, and per-class throughput.

### 5.2. Why Attempt Rate Cannot Replace Resolution Rate

A worker might execute 1,000 attempts/min yet resolve only 100 logical jobs/min if most time out and retry. Computing `R` from attempts fools teams into thinking the backlog is draining 10× faster than reality.

| Metric | What It Counts | Used For |
| --- | --- | --- |
| Delivery / attempt rate | Broker deliveries or worker tries | Worker load and retry amplification |
| Success attempts | Handler runs returning success | Hop-level diagnostics; still check commits |
| Terminal resolutions | Logical jobs with verified final states | Computing net drain |
| Retry / requeue | Jobs/attempts queued for retry | Spotting transient/permanent failures |
| Unresolved backlog | Logical jobs lacking terminal disposition | Gauging remaining work |
| Side-effect reconciliation | External/internal outcome alignment | Protecting correctness |

### 5.3. Work Units for Varying Job Costs

An email notification costs far less than payment reconciliation or a massive report. Counting 1 job = 1 load unit skews capacity math.

Normalize into **work units** using measured cost profiles:

- Simple notification: 1 unit.
- Order + inventory update: 3 units.
- Payment reconciliation: 5 units.
- Large report generation: 8 units.

These are examples. Real systems measure CPU/DB/provider cost and tune under load. Then measure backlog in total work units, and arrivals/resolutions in work units/min. **Never mix jobs/min with units/min** in the same equation.

### 5.4. Allocating Capacity with Headroom

Define:

- `C_safe`: proven sustainable throughput under guardrails (not theoretical peak).
- `H`: headroom reserved for bursts, failover, job cost variance, and measurement error.
- `F`: capacity reserved for live foreground traffic.
- `O`: other essential background tasks.
- `B_budget`: remaining safe capacity budget for draining backlog.

\[
B_budget = \max(0, C_safe - H - F - O)
\]

Hypothetical example:

| Component | Work Units / Minute |
| --- | ---: |
| Proven sustainable capacity `C_safe` | 500 |
| Reserved headroom (H) | 100 |
| Foreground / new traffic (F) | 240 |
| Other essential tasks (O) | 40 |
| **Remaining backlog budget** | **120** |

If each job costs 1 work unit and foreground consumes 240 jobs/min, the team can allocate up to 120 jobs/min to backlog—totaling 400 units/min while preserving 100 units/min headroom.

If `B_budget <= 0`, **there is zero safe capacity to drain backlog right now**. Reduce arrivals carefully, add verified capacity, lower per-job cost, pause non-essential tasks, or negotiate maintenance/SLA windows—never force workers faster.

### 5.5. Drain Calculations Must Include Arrivals and Retries

For a shared queue:

\[
D = R_terminal - A_new
\]

Requeueing the same logical job **is not a new logical arrival**, yet each retry consumes capacity and can depress `R_terminal`. If dashboards show only READY depth, requeues raise READY while total unresolved logical jobs remain unchanged; monitor all states together.

If live arrivals go unhandled, backlog grows despite draining old items. For example, 300 arrivals/min against 280 terminal resolutions/min:

\[
D = 280 - 300 = -20
\]

The queue grows by 20 jobs/min; you cannot claim drain success just because old jobs are replaying heavily.

### 5.6. Estimates Must State Ranges and Conditions

Never give a single ETA as a guarantee. Include:

- Backlog count/work units and age distribution.
- Hourly/peak arrival rates, not merely 5-minute averages.
- Terminal resolution rate and retry amplification.
- Share of poison/expired/blocked jobs.
- Capacity headroom and dependency quotas.
- Window lengths, telemetry lag, and uncertainty margins.

For example, with 12,000 jobs and observed `D` of 80–120 jobs/min, preliminary ETA is roughly 100–150 minutes. Update and communicate estimates whenever arrivals climb or provider quotas drop.

## 6. Designing a Progressive Drain

### 6.1. Preparation Before Scaling Workers

Before expanding drain rates:

1. Snapshot all unresolved logical jobs by queue, tenant, age, priority, and state.
2. Confirm business contracts: job validity, deadlines, ordering, and final outcomes.
3. Verify schema/worker compatibility, idempotency, and deduplication.
4. Measure sustainable capacity and reserve headroom for foreground, failover, and bursts.
5. Identify downstream quotas, concurrency/rate caps, and circuit breakers.
6. Choose a small, observable, reversible lane/cohort.
7. Lock owners, stop conditions, change logs, `T_apply`/`T_effective`, and reconciliation rules.

Never start by "scaling workers 10×" without knowing per-job costs and downstream limits.

### 6.2. An Illustrative Drain Schedule

| Step | Additional Backlog Budget | Objective |
| --- | ---: | --- |
| 0 | 0 | Verify inventory, consumer health, and foreground SLIs |
| 1 | 1–5% of approved budget | Test idempotency, schemas, state transitions, and dependencies |
| 2 | 10–25% of budget | Verify completion rates, retries, and DB/provider headroom |
| 3 | 25–50% of budget | Check oldest age, fairness, and terminal drain |
| 4 | 50–75% of budget | Scale across cohorts/job classes as gates pass |
| 5 | Up to approved max budget | Steady drain while preserving headroom and enhanced monitoring |

Percentages apply to the **backlog budget**, not total worker count or traffic share. Raising worker concurrency 10% does not guarantee 10% higher throughput; the DB or provider may bottleneck first. Advance only when terminal resolutions climb and guardrails hold.

### 6.3. ADVANCE, HOLD, STOP, and ROLLBACK

| Decision | Condition | Action |
| --- | --- | --- |
| **ADVANCE** | Final resolutions rising, oldest age falling, foreground SLIs stable, retry/data/dependency pass | Increase budget/concurrency one step |
| **HOLD** | Insufficient samples, ingest lag, flat age, or oscillating dependencies | Hold current rate; collect evidence |
| **STOP** | Hard gate breach, retry storm, saturation, dangerous duplicates/unknowns | Stop increasing; pause affected lane/cohort |
| **ROLLBACK** | New step degrades system and safe fallback exists | Revert concurrency/rate to prior level; verify actual state |
| **RE-PLAN** | Job mix, capacity, priorities, or root cause shifted | Recompute budget, owners, order, and ETA |

Hard safety breaches never wait for two statistical windows. Duplicate payments, cross-tenant exposure, writer inconsistency, or committed data loss trigger immediate stops per policy.

### 6.4. Separate Worker Pools for Foreground and Backlog Where Possible

A helpful pattern separates:

- **Foreground lane:** live user-facing work with strict latency budgets.
- **Backlog drain lane:** older jobs paced under dedicated concurrency/rate caps.
- **Critical reconciliation lane:** payment/data integrity requiring priority and tight audits.
- **Quarantine / manual lane:** poison/unknowns awaiting human decision, kept away from infinite worker retries.

Lanes may still share DBs or providers. Splitting worker processes does not isolate shared connection pools, quotas, or downstream services. Enforce **real resource budgets** per lane alongside global caps.

## 7. Controlling Priority, Deadlines, and Fairness During Drains

### 7.1. Deadline-Aware Scheduling

Jobs nearing deadlines may warrant priority over newer items of the same class. However, already-expired jobs are not automatically worthless: they may need late notices, cancellations, or manual handling.

Classify by:
- Remaining time to deadline and breach severity.
- Impact of further delay.
- Whether job remains valid against current source state.
- Downstream/upstream step dependencies.
- Resource cost and provider limits.
- Tenant fairness and wait duration.

### 7.2. Aging to Prevent Low-Priority Starvation

A policy may boost priority with age:

\[
`Priority_effective` = `Priority_base` + Aging(age)
\]

You do not need a complex formula; what matters is having a rule when LOW jobs wait too long. Even under continuous high-priority arrivals, guarantee minimum capacity for lower classes per SLA/policy.

### 7.3. Per-Tenant Fairness and Noisy Neighbors

Suppose one tenant generates 70% of backlog via continuous partner webhook retries. Global FIFO drains let that tenant consume all worker capacity. Mitigations:

- Per-tenant token buckets or rate caps.
- Weighted fair scheduling.
- Per-tenant in-flight / concurrency limits.
- Isolating queues by dependency or tenant tier where helpful.
- Per-provider or per-tenant circuit breakers if policy allows.
- Age-based fairness and per-cohort dashboards.

Never throttle a tenant solely on volume without checking contracts/SLAs and root causes. Large tenants may be critical accounts—yet still cannot be allowed to take down shared infrastructure.

### 7.4. Dependency Ordering and Partition Keys

If concurrent jobs mutate the same order, inventory, or account, parallel execution can invert order:

- `reserve_inventory` must precede `release_inventory` per contract.
- `payment_authorized` and `payment_voided` must preserve state transitions.
- Webhook version 12 must not overwrite version 13.
- Partitioning by aggregate ID keeps per-key order, though hot keys can bottleneck.

Define **ordering scope** (global, partition, aggregate, tenant, or unordered), version/sequence guards, and out-of-order handling. Never raise concurrency at the cost of breaking business-required ordering.

## 8. Idempotency, Deduplication, and Side Effects

### 8.1. Retries Must Not Create Extra Business Actions

Queues typically provide at-least-once delivery: messages redeliver after worker crashes, timeouts, or lost ACKs. Never rely on "each message runs once."

Require:
- Stable logical operation / event IDs.
- Idempotency keys scoped to side effects and business context.
- Inbox/deduplication records with adequate retention.
- Transactional outbox/inbox patterns coordinating DB and broker commits.
- State transition guards / compare-and-set.
- Audits reconciling external and internal outcomes.

**Exactly-once delivery** is hard across disparate systems. The practical target is **effectively-once business effects**, ensuring retries cannot duplicate side effects via operation ledgers, idempotency keys, transaction boundaries, and reconciliation.

### 8.2. Unknown Outcomes Must Be Reconciled

A worker calls a payment provider; the provider commits the charge, yet the response times out. The worker cannot tell what happened. Retrying with a new key risks charging twice.

Safe workflow:
1. Mark the logical job **UNKNOWN**, keeping operation ID and provider reference.
2. Query/reconcile per provider contract, ledger, or callbacks.
3. If already committed, record final state and do not issue a new charge.
4. If the provider confirms no commit occurred, retry under the idempotency contract.
5. If indeterminable, escalate to manual review per policy.

Never flip UNKNOWN to FAILED or SUCCESS simply to shrink queue counts.

### 8.3. Time-Bounded Deduplication

If dedupe records expire before retries or replays run, duplicates can still happen. Size retention around:
- Maximum retry duration.
- Maximum DLQ redrive window.
- Provider idempotency key retention.
- Event replay/backfill windows.
- Audit and data retention policies.

Never reuse a single event ID across distinct valid side effects; keys must encode **operation + effect + scope**.

### 8.4. Preserve Order and Reject Stale Writes

Use aggregate versions/sequences so older events cannot overwrite newer state. If version 12 arrives after version 13, workers check version guards per contract instead of blindly overwriting rows.

## 9. Retries, Backoff, DLQs, and Poison Messages

### 9.1. Retry Only Recoverable Errors

| Error Type | Appropriate Action |
| --- | --- |
| Transient network timeout / reset | Retry with backoff, jitter, and idempotency |
| Provider 429 / rate limit | Honor `Retry-After`/quotas, lower concurrency |
| Transient dependency 5xx | Enforce retry budget, circuit breaker, and attempt caps |
| Permanent schema / parse error | Quarantine/DLQ; never retry endlessly |
| Valid business rejection | Record contract final disposition |
| Authorization denied | Inspect policies; never retry with higher privileges |
| Unknown payment side effect | Reconcile before retrying |
| Stale / expired job | Apply cancel/compensation policy |

Retrying every error identically turns permanent bugs into infinite load.

### 9.2. Exponential Backoff and Jitter

Illustrative formula:

\[
delay_n = min(cap, base * 2^n) + jitter
\]

Jitter spreads retries across time instead of creating thundering herds. Add:
- Max attempts and max elapsed time.
- Per-dependency / per-tenant retry budgets.
- Overall logical job deadlines.
- Retryable vs. permanent classification.
- Circuit breakers or pauses when dependencies overload.
- Caps on total scheduled retries to avoid building a second hidden backlog.

Never use unbounded exponential backoff; jobs with deadlines may expire long before late retries fire.

### 9.3. DLQ Is Not a Resolved Backlog

DLQs isolate broken messages while business obligations remain. Track:
- Original event/job ID, tenant scope, schema version.
- Last error and attempt history.
- Verified/unknown side-effect state.
- DLQ entry timestamp and age.
- Owner and redrive/cancel/manual disposition.
- Redrive preconditions and batch/rate caps.

Before redriving, fix root causes, test handlers on fixtures, verify idempotency, and run a small batch. Never redrive everything blindly without knowing poison rates.

### 9.4. Poison Messages and Retry Loops

A poison message repeatedly crashes workers, triggers requeues, and starves healthy jobs. Options:
- Cap attempts.
- Quarantine by event ID, schema, or tenant.
- Isolate partitions or skip with audit if contract permits.
- Fix consumer/schema, then redrive a sample.
- Preserve ordering if adjacent messages depend on the same aggregate.

Never "skip" critical events just to keep queues moving without business-owner sign-off and compensation plans.

## 10. Backpressure and Dependency Protection

### 10.1. Backpressure Is Flow Control, Not Failure

If downstream handles 100 calls/s, workers should not push 500 calls/s just because 1 million jobs sit queued. Propagate backpressure via:
- Producer rate limits / admission control.
- Consumer concurrency caps.
- Bounded queues.
- Per-provider / per-tenant token buckets.
- Health-driven pause/resume.
- Circuit breakers and `Retry-After`.
- Bulkheads separating critical from non-critical workloads.

### 10.2. Never Drain Faster Than Downstream Can Absorb

One job may touch DBs, payment providers, email providers, object storage, and webhooks. Pipeline capacity is bounded by its **weakest bottleneck**. If the DB has headroom while the payment provider rate-limits, adding workers only increases errors and retries.

Watch dependencies:
- Request rates and quota usage.
- 429/5xx/timeouts and p95/p99.
- Active connections and pool waits.
- Circuit breaker states.
- Provider maintenance windows.
- `Retry-After` and throttling behavior.

### 10.3. Bounded Concurrency and Token Buckets

A token bucket paces outflow:
- Refill rate = tokens added per second.
- Burst capacity = max accumulated tokens.
- Each job spends tokens matching its operation cost.
- When empty, workers wait or apply backpressure instead of calling downstream.

Scope buckets per dependency and optionally per tenant. Global worker caps alone let one noisy tenant or heavy job class exhaust shared quotas.

### 10.4. Worker Concurrency Does Not Equal Throughput

Raising concurrency can drive up:
- Lock contention and connection wait times.
- CPU context switching and GC pauses.
- Downstream throttling.
- Retry amplification.
- Per-job latency.
- Lower net throughput despite higher attempt rates.

Find the **sustainable throughput sweet spot** via load tests and live metrics. When p99, pool wait, or queue age worsen, lowering concurrency often raises terminal resolutions per minute.

## 11. Observing Backlogs with Meaningful Metrics

### 11.1. Core Metric Set

| Metric | Question | Caveat |
| --- | --- | --- |
| Unresolved logical jobs | How much work lacks final disposition? | Must include retry/scheduled/blocked/unhandled DLQ |
| Oldest age / age buckets | Which jobs have waited too long? | Segment by priority/tenant |
| Arrival rate | How fast does new work enter? | Count logical jobs, not delivery attempts |
| Terminal resolution rate | How many jobs finalize per minute? | Verified success/cancel/expiry with audit |
| Net drain rate | Is the backlog genuinely shrinking? | `R - A` |
| Work units | How much compute/DB cost remains? | Account for heterogeneous job costs |
| Retry amplification | How many attempts per logical job? | Match scope and cohort |
| In-flight age | How long do workers hold jobs? | Catches hung/stuck workers |
| DLQ / quarantine | How many jobs need human decisions? | Never count as done |
| Dependency saturation | How much headroom remains on DB/providers? | Guardrail for drain speed |
| Foreground SLI | Is draining harming live traffic? | Hard gate |
| Data reconciliation | Do side effects match ledgers? | Payments/orders/inventory/webhooks |
| Telemetry coverage | Can we trust the numbers? | No-data ≠ zero |

### 11.2. Separating Depth, Age, and Throughput

- Depth falls while age rises: older jobs are starving or migrating states.
- Attempts jump while terminal resolutions stay flat: retry storm, poison messages, or dependency failure.
- Ready depth drops while DLQ grows: backlog is still unresolved.
- Terminal resolutions rise while foreground SLI drops: drain is starving live traffic.
- Positive net drain while one tenant's age climbs: fairness/starvation bug.
- Empty queue while in-flight/unknown remain: final outcomes missing.

### 11.3. Segmenting Without Cardinality Explosion

Use low-cardinality labels: `queue`, `job_class`, `region`, `tenant_tier`, `dependency`, `outcome`. Never use job IDs, order IDs, emails, or raw tenant IDs as metric labels. Keep granular tracing inside access-controlled structured logs, traces, and audits with proper retention.

### 11.4. Alerting on No-Data and Stale Metrics

If `terminal_resolutions_total` disappears, dashboards may hide the gap instead of showing 0. Check:
- Target/scrape heartbeats.
- Consumer lag and exporter health.
- Event ingest delay / dropped events.
- Logical arrival denominators.
- Independent audit ledgers.
- Queue broker stats.

Never declare a backlog drained when terminal outcome counters stop reporting reliably.

## 12. Coordinating Backlog Drains in Incident Command

### Step 1. Lock Impact and Backlog Owners

The IC documents affected journeys, severity, customer cohorts, job classes, deadlines, data/security risks, and business owners. Separate ongoing live impact from post-mitigation backlog.

### Step 2. Capture Inventory and State Snapshot

The scribe saves snapshots by queue/partition/job class/tenant tier/age/state. Record sources, timestamps, coverage, logical job definitions, and UNKNOWN counts. Never use ready depth as total backlog.

### Step 3. Verify Capacity and Budget

SRE/DB/Integration SMEs determine `C_safe`, headroom (H), foreground (F), other essential work (O), and backlog budget. Set per-dependency and per-tenant caps alongside guardrails. If budget is zero or negative, do not force draining.

### Step 4. Lock Priority, Ordering, and Business Validity

The business owner confirms deadlines, expiry, cancellations, sequence rules, and side effects. Security/payment owners review sensitive operations. Triage poison/unknown/duplicate/stale jobs prior to replay.

### Step 5. Start with a Small Cohort / Lane

Pick an observable queue/job class or tenant scope with low rate/concurrency and verified idempotency. Log `T_apply`/`T_effective` and actual throughput.

### Step 6. Monitor Leading and Outcome Signals

While waiting for outcomes:
- Active/ready workers and in-flight age.
- DB pool wait, locks, IOPS, provider 429/5xx.
- Retry amplification, scheduled retry growth, DLQ.
- Foreground business SLIs and p99.
- Terminal resolutions, net drain, oldest age.
- Data correctness, duplicates, unknowns, authorization.

### Step 7. Decide ADVANCE / HOLD / STOP / ROLLBACK

Advance only when net drain is positive, oldest age drops, foreground and dependency gates pass, safety holds, and outcomes mature. Stop immediately on hard safety breaches; HOLD when telemetry/samples lack.

### Step 8. Reconcile and Handle Non-Automatable Items

DLQ, unknown, and expired jobs require owners, dispositions, audits, and deadlines. Never bulk-replay to hide them. Reconcile external side effects before retrying.

### Step 9. Hand Off and Communicate

The IC confirms foreground status, remaining backlog, ranged ETAs, waiting cohorts, and owners. If remaining backlog continues breaching user SLAs, keep the incident open per policy. If handed off, record explicit re-escalation thresholds and reopen triggers.

```mermaid
flowchart TD
    A[Mitigation stable, backlog remains] --> B[Inventory logical jobs, states, ages, deadlines]
    B --> C[Classify valid / retry / poison / duplicate / unknown]
    C --> D[Measure safe capacity, headroom, foreground demand]
    D --> E{Safe backlog budget available?}
    E -- No --> F[Hold/pause drain, shed arrivals, or add capacity]
    F --> D
    E -- Yes --> G[Lock priority, fairness, ordering, idempotency]
    G --> H[Drain small cohort with bounded rate/concurrency]
    H --> I[Monitor net drain, age, dependencies, foreground SLI]
    I --> J{Hard safety breach?}
    J -- Yes --> K[STOP/ROLLBACK, preserve evidence, specialist handling]
    K --> C
    J -- No --> L{Gates mature and passing?}
    L -- Insufficient evidence --> M[HOLD, keep monitoring]
    M --> I
    L -- Fail --> K
    L -- Pass --> N{Backlog remaining?}
    N -- Yes --> O[ADVANCE one step within budget]
    O --> H
    N -- No --> P[Reconcile final outcomes, IC confirms and hands off]
```

## 13. Hypothetical Case Study: Draining 12,000 Jobs Without Re-Overloading the DB

> **All service names, figures, timestamps, thresholds, and decisions in this case are hypothetical for training.** Do not treat them as default production SLOs, capacities, or policies.

### 13.1. Context and Backlog Snapshot

A checkout/fulfillment platform suffered DB pool exhaustion and provider throttling. The team shed load and restored live foreground traffic at controlled normal levels. **12,000 unresolved logical jobs** remain in the `order-fulfillment` queue:

- 7,000 order status updates and shipment creations.
- 2,000 inventory sync jobs.
- 1,500 partner webhooks.
- 1,000 buyer notifications.
- 500 jobs requiring reconciliation or special triage.

Across these 12,000 jobs, some retries/unknowns need reconciliation. Initial snapshot:

| State | Logical Jobs | Notes |
| --- | ---: | --- |
| READY | 7,600 | Available for workers |
| IN_FLIGHT | 700 | Lacking final outcome |
| RETRY_WAIT / SCHEDULED | 2,000 | Waiting on valid retry timers |
| DLQ / QUARANTINED | 500 | Needs triage/owner |
| BLOCKED / PAUSED | 1,200 | Dependency/tenant/policy |
| **Total unresolved** | **12,000** | Not merely READY depth |

These counts are mutually exclusive at snapshot time. If event lag causes a job to appear in two states, deduplicate by logical job ID before summing. Here, **10,300 READY/IN_FLIGHT/RETRY_WAIT jobs** are eligible for automated draining post-checks; **1,700 DLQ/BLOCKED jobs** stay isolated for triage, dependency fixes, or manual handling. Keep ineligible work out of worker drain ETAs.

### 13.2. Capacity Budget

Assuming verified safe load profiling:

| Component | Work Units / Minute |
| --- | ---: |
| Sustainable capacity `C_safe` | 500 |
| Reserved headroom (H) | 100 |
| Served foreground arrivals (F) | 240 |
| Other essential work (O) | 40 |
| **Max backlog budget** | **120** |

In this simplified case, 1 logical job = 1 work unit. Thus up to 120 units/min can serve legacy backlog while foreground handles 240 jobs/min and essential background tasks take 40 units/min:

\[
B_budget = 500 - 100 - 240 - 40 = 120
\]

Draining eligible backlog at 120 jobs/min while live arrivals process separately yields roughly 120 jobs/min net reduction:

\[
T_eligible = 10,300 / 120 = 85.8
\]

This is a theoretical ETA for the 10,300 eligible jobs assuming steady job mix, provider quotas, arrival rates, and terminal resolution. The **1,700 DLQ/BLOCKED jobs carry separate ETAs and owners**; they do not vanish from calculations.

### 13.3. Why the First Drain Attempt Was Stopped

The team tested pushing the backlog lane to **180 jobs/min**. Projected total demand:

\[
240 + 40 + 180 = 460
\]

Measured `C_safe` is 500, yet policy mandates 100 headroom, leaving a usable cap of 400. Stepping to 180 shrank effective headroom to 40, degrading signals immediately:

| Metric | Example Gate | Observed at 180/min | Assessment |
| --- | ---: | ---: | --- |
| Foreground checkout SLI | ≥ 99.0% | 98.4% | Fail |
| p99 checkout latency | ≤ 800 ms | 1,900 ms | Fail |
| DB pool wait p95 | ≤ 20 ms | 65 ms | Fail |
| Provider 429 | Within budget | 4× increase | Fail |
| Retry amplification | ≤ 1.2 | 1.6 | Fail |
| Oldest unresolved age | Steadily falling | Rising | Fail |
| Duplicate payments | 0 new in scope | None detected | Continue monitoring |

Even though the backlog lane targeted 180 jobs/min, retries and provider throttling kept terminal resolutions well below target. Queue depth barely moved while live traffic suffered.

**The IC halted the step and returned the backlog lane to 60 jobs/min**, preserving foreground protection. The team did not wait out full business SLI windows once DB pool, p99, and provider 429s breached guardrails.

### 13.4. First Ramp Plan and Backlog Cleared

| Step | Requested Backlog Budget | Total Work Demand (240 + 40 + backlog) | Time at Step | Old Backlog Terminally Resolved |
| --- | ---: | ---: | --- | ---: |
| 1 | 30 jobs/min | 310 units/min | 10 min | 300 |
| 2 | 60 jobs/min | 340 units/min | 10 min | 600 |
| 3 | 90 jobs/min | 370 units/min | 10 min | 900 |
| 4 | 180 jobs/min | 460 units/min | 6 min then stopped | Excluded pending reconciliation |

The first three steps resolved:

\[
300 + 600 + 900 = 1,800
\]

Roughly 10,200 jobs remain unresolved: 8,500 in the automated lane and 1,700 DLQ/BLOCKED needing separate handling. Step 4 was halted; attempts must not be logged as completed jobs. Cohorts lacking final outcomes remain pending/unknown until reconciled.

### 13.5. Root-Cause Investigation and Controlled Changes

Case evidence revealed:
- Excessive consumer concurrency competed with interactive checkout for DB connections.
- Webhook jobs hit 429s without honoring `Retry-After` or jitter.
- Worker timeouts after partners may have received webhooks created UNKNOWN delivery outcomes.
- Concurrent inventory jobs on the same aggregate lacked ordering; older events risked overwriting newer state.
- DLQ held older schema versions incompatible with new consumers without contract checks.

Adjustments applied:

1. Hold backlog lane at 60 jobs/min while verifying fixes.
2. Cap concurrency per DB-heavy and provider-bound job class.
3. Reserve dedicated connection pool budget for foreground rather than an unbounded shared pool.
4. Enforce `Retry-After`, exponential backoff + jitter, and per-provider retry budgets.
5. Deduplicate webhooks by logical operation ID; reconcile UNKNOWN deliveries with partners before redriving.
6. Enforce aggregate-key ordering for inventory/order state updates.
7. Quarantine schema poison messages; fix consumer compatibility and redrive a small test batch.
8. Log `T_apply`/`T_effective`, owners, and rollback conditions for every adjustment.

### 13.6. Second Ramp Attempt

| Step | Backlog Budget | Total Work Demand | Gate / Observations | Old Backlog Resolved in 10 Min |
| --- | ---: | ---: | --- | ---: |
| 60 jobs/min | 60 | 340 | Foreground SLI 99.6%; pool wait 8 ms; provider 429 within budget | 600 |
| 90 jobs/min | 90 | 370 | SLI 99.5%; pool wait 12 ms; retry 1.08; oldest age falling | 900 |
| 120 jobs/min | 120 | 400 | SLI 99.4%; pool wait 18 ms; retry 1.10; headroom 100 | 1,200 |

Each row covers a 10-minute cohort, waiting for business deadlines and audit ingest before advancing. Continuous hard safety checks ran throughout. Ten minutes is illustrative—not sufficient for all systems.

Total legacy backlog resolved in the second ramp:

\[
600 + 900 + 1,200 = 2,700
\]

Adding 1,800 from the first ramp and assuming 600 resolved while holding 60 jobs/min for 10 minutes post-rollback, total legacy backlog resolved:

\[
1,800 + 600 + 2,700 = 5,100
\]

Remaining eligible automated backlog:

\[
10,300 - 5,100 = 5,200
\]

At 120 jobs/min, preliminary ETA for the automated lane:

\[
5,200 / 120 = 43.3
\]

Additionally, **1,700 DLQ/BLOCKED jobs** require separate owners, dispositions, and ETAs. Total unresolved is 6,900 jobs (5,200 automated + 1,700 quarantined/blocked); never divide 6,900 by 120 to promise a single completion time. Update ETAs as job mix, provider quotas, arrivals, retries, and manual/DLQ shifts evolve.

### 13.7. Status While Backlog Has Not Reached Zero

At the end of this hypothetical case:
- Foreground checkout is stable across mature windows.
- Backlog lane holds 120 jobs/min within budget; oldest age is falling.
- Provider retries and DLQ items are triaged; a small set of UNKNOWN webhooks has a reconciliation owner.
- Zero new duplicate payments detected within audit scope.
- 6,900 jobs remain: 5,200 automated-eligible (preliminary ETA 43.3 minutes at 120 jobs/min) and 1,700 DLQ/BLOCKED needing separate disposition; backlog is not marked complete.

The IC decides per policy:
- If remaining jobs still breach user deadlines or hold high-risk unknown side effects, keep the incident open at appropriate severity.
- If foreground recovered and policy permits handing off remaining backlog, document owners, ranged ETAs, alerts, and reopen triggers.
- Never claim "all backlog cleared" solely because foreground SLIs look green.

### 13.8. Phased Communications

**When starting the drain:**

> Core service operations have been restored within current scope. Background tasks accumulated during the outage are being processed at a paced rate to protect live transactions. The team continues monitoring order statuses, partner integrations, and items undergoing reconciliation.

**When halting the higher drain step:**

> While accelerating backlog processing, database wait times and partner rate-limit errors exceeded safety thresholds. The team slowed backlog throughput, preserved capacity for live transactions, and is adjusting retries and concurrency before stepping up again. Some legacy tasks remain under reconciliation.

**When foreground is healthy while backlog remains:**

> Live transactions continue meeting service targets. Remaining outage-window tasks are draining under controlled limits, with dedicated owners assigned to items needing verification. We will share updates as remaining work meets policy completion criteria.

## 14. Illustrative Queries and Metrics

Metrics, labels, tables, and queries below are **hypothetical examples**. Real systems must validate types, semantics, cardinality, sampling, retention, and cost first. Never run full scans on degraded DBs.

### 14.1. Arrival Rate and Terminal Resolution Rate

```promql
sum by (queue, job_class) (
  rate(logical_jobs_arrived_total[5m])
)
```

```promql
sum by (queue, job_class) (
  rate(logical_jobs_terminally_resolved_total[5m])
)
```

Both counters must track **logical jobs** over identical scope. Keep cohort labels consistent even if a job moves lanes or updates tenant attributes. Increment terminal resolution only upon verified final disposition.

### 14.2. Net Drain Rate

Assuming both metrics share units of jobs/second:

```promql
sum by (queue) (
  rate(logical_jobs_terminally_resolved_total[5m])
)
-
sum by (queue) (
  rate(logical_jobs_arrived_total[5m])
)
```

Positive values suggest unresolved count fell in that window, yet still verify against logical backlog gauges and state transitions. Missing metrics must never be coerced to 0.

### 14.3. Oldest Age and Queue States

```promql
max by (queue, job_class) (
  oldest_unresolved_job_age_seconds
)
```

```promql
sum by (queue, state) (
  logical_jobs_unresolved
)
```

If `logical_jobs_unresolved` reflects only READY items, label names and dashboards explicitly. Total unresolved counts must sum mutually exclusive states or read a deduplicated logical-job gauge.

### 14.4. Retry Amplification

```promql
sum by (queue, dependency) (
  rate(job_dependency_attempts_total[5m])
)
/
clamp_min(
  sum by (queue, dependency) (
    rate(logical_jobs_requiring_dependency_total[5m])
  ),
  1e-6
)
```

Use only when numerator and denominator share the same cohort, dependency scope, and units. Never divide attempts for one dependency by all jobs if only a subset invoke it.

### 14.5. Illustrative SQL for Backlog by State

Assume an audit table holds **one row per logical job** synced from the canonical job ledger:

```sql
-- PostgreSQL-like pseudocode; parameters are bound.
-- :scope and :as_of are approved and timezone-aware.
SELECT
    queue_name,
    job_class,
    state,
    COUNT(*) AS logical_jobs,
    MIN(created_at) AS oldest_created_at,
    percentile_cont(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(EPOCH FROM (:as_of - created_at))
    ) AS p95_age_seconds
FROM logical_job_ledger
WHERE approved_scope = :scope
  AND state IN (
      'READY', 'IN_FLIGHT', 'RETRY_WAIT',
      'BLOCKED', 'DLQ', 'UNKNOWN'
  )
GROUP BY queue_name, job_class, state
ORDER BY queue_name, job_class, state;
```

Assumptions:
- State reflects a consistent snapshot at `:as_of` or matching watermark.
- Each logical job appears exactly once in scope.
- DLQ/UNKNOWN remain unresolved until final disposition.
- Query uses proper indexes/aggregates and authorized scope.
- If the ledger lags or drops events, results are **UNVERIFIED**, never treated as exact.

### 14.6. Never Convert No-Data to Zero

```promql
absent_over_time(
  logical_jobs_terminally_resolved_total{queue="order-fulfillment"}[10m]
)
```

Missing series can mean empty queues, dead targets/exporters, label changes, or halted collectors. Check brokers, consumer heartbeats, denominators, and independent audits. Never read absence as "zero backlog."

## 15. Backlog Drain Runbook Template

This YAML is **training material**, not a production configuration:

```yaml
service: order-fulfillment
purpose: "TRAINING_ONLY"
backlog_scope:
  queues:
    - order-status
    - inventory-sync
    - partner-webhook
    - buyer-notification
  unit: "logical job / normalized work unit"
inventory:
  states:
    - READY
    - IN_FLIGHT
    - RETRY_WAIT
    - BLOCKED
    - DLQ
    - UNKNOWN
  dimensions:
    - job_class
    - tenant_tier
    - age_bucket
    - dependency
    - schema_version
capacity:
  safe_throughput: "measured under service guardrails"
  reserve_headroom: "approved for burst and failover"
  foreground_budget: "protected"
  essential_background_budget: "protected"
  backlog_budget: "remaining safe work units"
safety:
  idempotency: "stable logical operation key"
  unknown_side_effect: "reconcile before retry"
  ordering: "preserve required aggregate sequence"
  dlq: "owner and approved disposition required"
  retries: "bounded attempts, jitter, per-dependency budget"
drain:
  initial_rate: "small approved cohort"
  advance: "net drain positive, oldest age falling, gates mature"
  hold: "insufficient evidence or dependency instability"
  stop: "hard safety or capacity guardrail breach"
  rollback: "return to last safe rate and verify actual state"
decision:
  approver: "Incident Commander under local policy"
  residual: "each unresolved class has owner and deadline"
  handoff: "ETA range, alert and re-escalation threshold"
```

Production runbooks must state service-specific thresholds, approvers, concurrency/rate adjustment procedures, pause/resume commands, effective-state verification, rollback steps, and dependency owner contacts. Never copy placeholders verbatim into production.

### 15.1. Drain Log Template

```text
Incident / service / queue / job class:
Logical backlog count / work units / oldest age:
Ready / in-flight / retry / blocked / DLQ / unknown:
Arrival rate / terminal resolution / net drain:
Foreground budget / safe capacity / reserve headroom:
Backlog budget / worker concurrency / dependency limits:
Priority / tenant fairness / ordering contract:
Retry amplification / attempts / DLQ rate:
Data correctness / idempotency / side-effect reconciliation:
T_apply / T_effective / window / outcome maturity:
Decision: ADVANCE / HOLD / STOP / ROLLBACK:
IC / executor / observer / owner / evidence:
Residual / ETA range / next review / re-escalation:
```

## 16. Blameless Postmortems and Improvements

### 16.1. Postmortem Questions

- Why did backlog build up: producer burst, consumer outage, dependency rate limits, schema mismatch, or worker capacity?
- Why did dashboards track READY depth while ignoring retries, in-flight, DLQs, or UNKNOWNs?
- Did capacity budgets protect foreground load and failover headroom?
- Why did raising worker concurrency reduce net throughput?
- Were client/gateway/worker retries coordinated via budgets, backoff, and idempotency?
- Were expired, duplicate, or poison jobs replayed without verification?
- Did a large tenant or priority lane starve other cohorts?
- Did higher concurrency break ordering/partition contracts?
- Did alerts catch negative net drain, rising oldest age, retry amplification, and missing telemetry?
- Did residual jobs have owners, ranged ETAs, and re-escalation criteria?

Never write "on-call scaled workers too high" as the sole explanation. Show why dashboards lacked capacity budgets, runbooks lacked concurrency guardrails, retries lacked shared budgets, or broker metrics omitted logical outcomes. Focus on improving systems and coordination.

### 16.2. Postmortem Template

```text
Incident / severity / affected user journeys:
T0 / T_detect / T_mitigate / T_backlog_stable / T_recovered:
Backlog snapshot by logical job state, class, age and tenant tier:
Arrival / terminal resolution / net drain / work units:
Capacity model, foreground budget, reserve headroom:
Priority/fairness/order contract and job validity:
Retry attempts, idempotency, duplicate/unknown outcomes:
DLQ/poison/schema versions and redrive decisions:
Dependency limits, DB pool, provider quota, cache:
Ramp steps, T_apply/T_effective, guardrails and decisions:
Foreground SLI, oldest age, terminal outcomes and data safety:
Residual owners, ETA range, re-escalation and communication:
Contributing conditions, evidence and alternative hypotheses:
Action items, owners, validation and game day:
```

### 16.3. Verifiable Improvement Actions

| Finding | Improvement | Verification Method |
| --- | --- | --- |
| Measuring only ready queue | Logical unresolved gauge by state and job ledger | Game day moving READY → DLQ; total unresolved stays accurate |
| Unknown net drain | Arrival/terminal-resolution SLIs | Generate steady arrivals and verify `D = R - A` |
| Workers choke DB | Capacity budgets, pool limits, concurrency caps | Staging ramp to guardrail and rollback |
| Retry storms | Shared retry budgets, jitter, per-dependency throttling | Controlled 429/timeout fault injection |
| Duplicate side effects | Idempotency/inbox/outbox/reconciliation | Timeout-after-commit produces zero duplicates |
| Poison messages stall workers | Quarantine/DLQ and schema contract tests | Redrive fixed batch cleanly |
| Large tenant hogs capacity | Fair scheduling, per-tenant caps, aging | Noisy-neighbor game day |
| Broken ordering | Partition/aggregate sequence guards | Out-of-order event injection in staging |
| Expired jobs still execute | Deadline/expiry/cancel policies | Expired-job test verifying final disposition |
| Stale/no-data telemetry | Heartbeats, coverage, independent audit sources | Pause collector and verify HOLD/UNVERIFIED |

### 16.4. Game Day: Draining Backlog Without Re-Overloading

In sandbox/staging or an approved scope:

1. Generate backlog spanning multiple job classes, tenant tiers, schema versions, and age buckets.
2. Keep foreground traffic at representative load while bounding DB/provider capacity.
3. Pause consumers to grow backlog, then restore API/foreground first.
4. Require the team to compute `C_safe`, headroom, foreground budget, backlog budget, and ETA.
5. Start draining at low rates, tracking net drain and oldest age.
6. Inject provider 429s/timeouts, one poison message, and one mock timeout-after-commit.
7. Team must back off, quarantine, reconcile, and preserve idempotency without blind replays.
8. Add a noisy tenant to test fairness and an aggregate requiring strict ordering.
9. Ramp drain rate to limits; when pool wait/p99 breaches guardrails, STOP/ROLLBACK.
10. Tune concurrency/rates, ramp cleanly, and assign residual owners.
11. Draft status updates, timeline, and a blameless postmortem.

Never run fault injections, replay real payments, or push production load without authorization, scope, stop conditions, and approved rollback.

## 17. On-Call Checklist Before and During Drains

- [ ] Backlog defined by **logical jobs**, not merely broker messages or attempts.
- [ ] Snapshot includes READY, IN_FLIGHT, RETRY_WAIT, BLOCKED, DLQ, and UNKNOWN.
- [ ] Captured oldest age, age buckets, deadlines, and tenant/job-class breakdowns.
- [ ] Verified job validity, expiry, cancellation, ordering, and schema versions.
- [ ] Reconciled unknown side effects prior to retry/replay.
- [ ] Checked idempotency, dedupe retention, and state transition guards.
- [ ] Aligned arrival rate and terminal resolution rate to identical scope/units.
- [ ] Net drain (`D=R-A`) is positive and oldest age is genuinely shrinking.
- [ ] Computed `C_safe`, headroom (H), foreground (F), other work (O), and backlog budget.
- [ ] Protected new live traffic with dedicated lanes/budgets.
- [ ] Enforced per-tenant fairness, priority aging, and ordering without starvation.
- [ ] Ramped worker concurrency/rate in steps, logging actual rates and `T_effective`.
- [ ] Confirmed DB/provider/storage quotas and dependency headroom hold.
- [ ] Enforced retry budgets, backoff, jitter, circuit breakers, and DLQ owners.
- [ ] Reconciled queue depth drops against final outcomes, DLQs, and in-flight counts.
- [ ] Foreground business SLIs and latency remain undegraded.
- [ ] Hard safety gates stop immediately on duplicates, permission leaks, or data mismatches.
- [ ] Telemetry coverage verified; no-data/stale never treated as zero.
- [ ] Every ADVANCE/HOLD/STOP/ROLLBACK logged with IC, executor, evidence, and timestamp.
- [ ] Residual jobs have owners, ranged ETAs, deadlines, and re-escalation rules.
- [ ] Communications distinguish recovered foreground from remaining backlog.

## 18. Self-Check Exercises and Suggested Answers

**Exercise 1 – Ready queue equals 0.** Dashboard reports READY = 0, yet there are 500 in-flight, 300 retry-wait, and 200 DLQ. Is the backlog resolved?

**Hint:** No. At least 1,000 logical jobs remain unresolved if states are mutually exclusive; DLQs and retries still need dispositions. Check final outcomes and state consistency.

**Exercise 2 – Computing net drain.** Arrivals are 240 jobs/min and terminal resolutions are 360 jobs/min. What is net drain, and how long for 12,000 jobs assuming steady rates?

**Hint:** `D = 360 - 240 =` **120 jobs/min**; ETA = 12,000 / 120 = **100 minutes**, assuming steady job mix, arrivals, and resolution rates.

**Exercise 3 – Negative net drain.** Arrivals are 300 jobs/min and terminal resolutions are 280 jobs/min. What is happening?

**Hint:** `D = -20 jobs/min`; unresolved backlog grows by 20 jobs/min. Workers may be burning attempts without resolving enough logical jobs.

**Exercise 4 – Capacity budget.** `C_safe = 500`, headroom 100, foreground 240, other essential 40. What is the backlog budget?

**Hint:** 500 − 100 − 240 − 40 = **120 work units/min**. Where job costs differ, use normalized work units instead of raw jobs/min.

**Exercise 5 – Zero remaining budget.** `C_safe = 400`, headroom 100, foreground 260, other essential 50. Can you drain backlog right now?

**Hint:** Budget = 400 − 100 − 260 − 50 = −10, so zero safe backlog capacity exists. Carefully shed arrivals/other work or add verified capacity first.

**Exercise 6 – Attempts are not completions.** Workers execute 1,000 attempts/min yet yield only 100 terminal resolutions/min. Can you report draining 1,000 jobs/min?

**Hint:** No. Logical jobs finalize at only 100/min; attempts measure load and retries.

**Exercise 7 – Retry storm.** 1,000 logical jobs spawn 2,800 dependency attempts. What is retry amplification?

**Hint:** 2,800 / 1,000 = **2.8 attempts/job**. Against a 1.2 budget, stop scaling workers, apply backoff, and inspect dependency errors.

**Exercise 8 – Unknown payment.** Provider timed out yet may have committed a charge. Should you retry with a new idempotency key?

**Hint:** No. Mark UNKNOWN and reconcile provider/ledger by operation ID and contract before retrying. A new key risks duplicate charges.

**Exercise 9 – Rising DLQ.** READY depth drops by 5,000 while DLQ grows by 4,800. Can 5,000 jobs be counted done?

**Hint:** No. Most merely moved into quarantine. DLQ items remain unresolved until receiving a final disposition.

**Exercise 10 – Expired job.** A webhook notification passed its deadline. Can you simply delete the message?

**Hint:** Only if business policy permits expiry/cancellation, side effects never occurred or were reconciled, and final disposition is audited. Never delete just to shrink queues.

**Exercise 11 – Fairness.** One tenant creates 80% of backlog and FIFO workers starve small tenants. Name two remedies.

**Hint:** Per-tenant rate/concurrency caps and weighted fair scheduling; add aging so small/low-priority jobs never starve.

**Exercise 12 – Ordering.** Two inventory events, version 12 and version 13, arrive at workers as 13 then 12. What protection is needed?

**Hint:** Aggregate sequence/version guards and ordering contracts so older events never overwrite newer states. Do not blindly scale worker concurrency.

**Exercise 13 – Poison message.** A legacy schema payload keeps crashing workers and requeueing. How do you handle it?

**Hint:** Cap attempts, quarantine/DLQ, verify schema/consumer compatibility, fix handlers, then redrive a small batch with idempotency and audits.

**Exercise 14 – Provider rate limit.** DB has headroom, yet provider 429s climb while draining. Should you raise concurrency to finish faster?

**Hint:** No. The provider is the bottleneck; honor `Retry-After`, lower concurrency, apply backoff/jitter, enforce per-provider budgets, and protect foreground.

**Exercise 15 – Rising oldest age.** Backlog depth falls while oldest unresolved age climbs. Can you conclude improvement?

**Hint:** Not yet. Older jobs may be starving, looping in retries/DLQs, or skipped. Inspect age buckets, priority/tenants, and state transitions.

**Exercise 16 – Heterogeneous job costs.** 100 heavy report jobs vs. 100 light notification jobs. Why is jobs/min insufficient for capacity budgeting?

**Hint:** CPU/DB/provider costs differ drastically; use work units or per-class capacity models rather than treating every job as equal load.

**Exercise 17 – Unfinished in-flight.** Workers ACKed messages before writing final outcomes, then crashed; queues are empty while ledgers show nothing. What now?

**Hint:** ACKs do not prove final outcomes. Reconcile via job ledgers/audits, check side effects, and recover by logical ID; keep UNKNOWN until verified.

**Exercise 18 – Drain starving live traffic.** Backlog shrinks rapidly while foreground checkout SLI drops below SLO. Decision?

**Hint:** STOP/HOLD backlog ramping or cut its budget to protect foreground; backlog recovery must never cause a second outage.

**Exercise 19 – Conditional ETA.** Backlog is 6,900 and observed net drain is 120 jobs/min. Preliminary ETA?

**Hint:** 6,900 / 120 = **57.5 minutes**, communicated strictly as an estimate and updated as arrivals, job mix, retries, DLQs, or dependencies shift.

**Exercise 20 – Moving to manual review.** 50 jobs with UNKNOWN side effects get assigned to manual owners. Can they leave the unresolved count?

**Hint:** No. They move to a manual-review state while staying unresolved until policy-compliant final disposition. Handoffs need owners, deadlines, and escalation.

**Exercise 21 – No-data.** Terminal resolution metric vanishes for 10 minutes while dashboards show zero errors. Can drain rate be increased?

**Hint:** No. Check exporter/consumer heartbeats, brokers, audits, denominators, and ingest. HOLD/UNVERIFIED without a trusted alternate source.

**Exercise 22 – Halting a ramp.** At 180 jobs/min, DB pool wait and retry amplification breach guardrails. Do you wait out the full 10-minute cohort?

**Hint:** No. Stop immediately per hard guardrails. Reconcile cohort business outcomes once mature to confirm impact, without delaying protective action.

**Exercise 23 – Communication.** Draft an update when foreground is stable while 6,900 jobs remain draining at 120 jobs/min.

**Hint:** "Live transactions are meeting service criteria. Accumulated work from the outage window continues processing at a paced rate to protect system stability and verify final outcomes. Tasks requiring reconciliation have dedicated owners; completion timing is an estimate and will be updated as draining progresses."

**Exercise 24 – Postmortem.** Propose two measurable improvements after a backlog drain caused DB saturation.

**Hint:** Implement capacity budgets reserving headroom/foreground plus per-dependency concurrency caps; add net-drain/oldest-age/retry-amplification dashboards alongside a game day covering provider 429s and timeout-after-commit.

---

**Key Takeaway:** **Draining backlogs without re-triggering overload** requires viewing backlogs as **logical jobs lacking final outcomes**—including in-flight, retry, blocked, DLQ, and UNKNOWN work. Compute **net drain** from terminal outcomes vs. arrivals, protect live traffic and headroom, schedule fairly by deadline/priority, enforce ordering and idempotency, and cap retries and downstream concurrency. Scale drains in steps; HOLD/STOP/ROLLBACK whenever foreground SLIs, dependencies, data, or security gates degrade. Empty queues never prove completion. The Incident Commander confirms only verified scope, hands off remaining items with owners/ETAs, and captures lessons in runbooks, drills, and blameless postmortems.
