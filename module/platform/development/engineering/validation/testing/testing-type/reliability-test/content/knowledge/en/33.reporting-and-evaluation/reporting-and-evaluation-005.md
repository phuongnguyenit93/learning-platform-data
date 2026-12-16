# Distinguishing Full Recovery from Remaining Backlogs or Pending Data

After an incident, dashboards may turn green and new requests may begin succeeding again, yet the work is not necessarily finished. Queues may still hold old messages, catch-up batch jobs may not have run, some transactions may have undetermined outcomes, data across replicas may not have converged, and failed records may still await reconciliation. Declaring the system fully recovered solely because an endpoint responds can conceal lingering risks in the report.

In reliability testing, you must distinguish **service serving capacity restored**, **system stabilized post-incident**, and **backlog and pending data fully processed**. These three milestones can occur at different times. This lesson guides how to define criteria for each milestone, measure backlogs and unprocessed data, reconcile in-flight transactions, evaluate RTO/RPO, and present conclusions genuinely supported by evidence.

## 1. Three Recovery States to Distinguish

### 1.1. Service Serving Capacity Restored

A service reaches restored serving state when essential operations can execute and key SLIs return within defined bounds. For example:

- New requests succeed at target rates.
- Latency p95/p99 stays within limits.
- Essential dependencies are reachable.
- Health checks and readiness pass.
- Reads and writes obey invariants required for active serving flows.

This is typically the milestone used to evaluate RTO, if the organization defines RTO as the time to restore service to committed serving levels. State the exact criteria and stability confirmation window. A single passing probe or isolated request is insufficient to prove service restoration.

### 1.2. System Stabilized Post-Incident

After new requests resume working, the system may still be in an unstable recovery state:

- Queue depth remains elevated or backlog continues growing.
- Retries generate extra load.
- Replicas are still catching up on data.
- Caches remain cold or require warm-up.
- Consumers, workers, and batch jobs have not reached normal processing rates.
- Resources remain strained, circuit breakers remain open, or connection pools have not settled.
- Alerts and telemetry do not yet accurately reflect post-failover topology.

The system should be considered stable only once key operational indicators return inside control bounds without continuing degradation trends. This milestone typically lags behind when new requests begin succeeding.

### 1.3. Backlog and Pending Data Processed

Full business recovery further requires verifying that:

- Messages and jobs remaining in queues have been processed, routed to dead-letter queues per policy, or explicitly determined unnecessary.
- Confirmed transactions were not lost.
- Transactions with undetermined outcomes were queried, replayed, or reconciled.
- Data across replicas converged per the consistency contract.
- No records are missing, duplicated, out of order, or violating constraints.
- Checkpoints, offsets, and job states accurately reflect completed work.
- Cases needing data repair have documented results and approval evidence.

This milestone may follow service recovery and system stabilization. Some systems can serve new requests while draining old backlogs, yet are considered fully recovered only once backlogs and pending data satisfy predefined criteria.

### 1.4. State and Evidence Table

| State | Key Conditions | Typical Evidence |
|---|---|---|
| Serving restored | Essential flows work and SLIs meet bounds | Business probes, request success rate, p95/p99, dependency health |
| Operationally stable | Resources, queues, retries, and replication inside control bounds | Queue trend, worker throughput, resource utilization, replication lag |
| Pending work complete | Backlog processed or given valid disposition; data reconciled | Queue inventory, job ledger, transaction reconciliation, checkpoints |
| Fully recovered | All serving, stability, and data criteria satisfied | Consolidated evidence pack with timestamps, owners, and acceptance criteria |

Not every system must wait for every queue to hit zero. A queue may continuously receive new work or hold scheduled delayed messages. What must be proven is that incident-induced backlog was handled per SLA, no undetermined backlog remains, and processing rate matches or exceeds arrival rate under normal operation.

## 2. Why a Green Endpoint Does Not Prove Full Recovery

Health checks usually inspect only a small portion of a system. An endpoint can return HTTP 200 while:

- Consumers fail to read older messages.
- Job schedulers have not caught up on missed schedules.
- Partial data committed to the database without publishing corresponding events.
- Messages were sent without consumers recording outcomes.
- Read replicas still serve stale data.
- Client-timed-out transactions committed without reconciliation.
- Dead-letter queues hold unprocessed business work.
- Certain tenants or routes still fail despite passing aggregate probes.

End-to-end checks should cover critical business paths. For example, for an order service, do not check only the homepage or list API; verify order creation, payment confirmation, inventory updates, and event emission per contract.

Health checks must also separate liveness from readiness. Liveness indicates a process is running; readiness indicates it can accept traffic. Neither necessarily reflects backlog state or pending data. Dedicated checks are needed for workers, queues, replicas, and reconciliation status.

## 3. Identifying Backlogs and Distinguishing Pending Work Types

### 3.1. What Is Backlog?

Backlog is work created or accepted that has not reached business completion. It can reside in many places:

- Message brokers or queues.
- In-application internal queues.
- Database job tables.
- Batch files awaiting processing.
- Unpublished outboxes.
- Incomplete inboxes or deduplication tables.
- Dead-letter queues.
- Retry lists or scheduled retries.
- Uncaught-up stream checkpoints.
- Pending reconciliation or repair records.

Do not rely on a single queue depth number to describe the entire backlog. A message may have left the broker while still executing in a worker; a job may sit in a database table; an event may be published without consumers finishing it. Inventory every work source.

### 3.2. Classifying Pending Work

| Category | Example | Verification Method |
|---|---|---|
| Not yet picked up | Messages still in queue | Queue depth, oldest message age, partition offsets |
| Picked up, in progress | Worker executing job | In-flight count, leases, heartbeats, job state |
| Processed, unacknowledged | Consumer wrote data without ack | Transaction ledger, message redelivery, idempotency records |
| Failed, awaiting retry | Scheduled retry job | Retry count, next attempt, last error |
| Cannot auto-process | Message in DLQ | DLQ inventory, reason, owner, and disposition |
| Technically done, business incomplete | Event emitted without completed reconciliation | Business transaction status and reconciliation |
| Intentionally skipped | Expired or invalidated work | Policy, audit records, and approval evidence |

Every pending group needs an explicit status and disposition. Do not treat DLQ messages as complete just because the main consumer no longer sees them in the primary queue. Nor delete backlog items to turn dashboards green without assessing business impact and retaining valid disposition evidence.

### 3.3. Measuring Backlog Size, Age, and Rate

Useful metrics:

- **Queue depth:** count of waiting items.
- **Oldest message age:** age of the oldest incomplete item.
- **Arrival rate:** rate of incoming new work.
- **Completion rate:** rate of completed items.
- **Retry rate:** rate of items re-entering processing.
- **In-flight count:** count of items actively executing.
- **DLQ count:** count of items moved to the error queue.
- **Backlog growth:** net change in backlog over an interval.
- **Drain rate:** backlog reduction rate after subtracting incoming new work.

If backlog is B, arrival rate is lambda, and completion rate is mu, over a short interval you can estimate:

\[
\Delta B \approx (\lambda - \mu)\Delta t
\]

If mu exceeds lambda, the backlog trends downward. If mu is less than or equal to lambda, the backlog cannot drain while load persists at that level.

Assuming relatively stable arrival and completion rates, approximate drain time with no new work is:

\[
T_{\text{drain}} \approx \frac{B}{\mu}
\]

While new work continues arriving and mu exceeds lambda:

\[
T_{\text{drain}} \approx \frac{B}{\mu-\lambda}
\]

This is a simplified estimate. It ignores varying work sizes, retries, partition skew, dependency limits, or traffic fluctuations. Measure actual drain rate and update projections as conditions shift.

For example, a backlog has 120,000 messages, consumers complete 900 messages/second, and 300 new messages/second arrive. Net drain rate is 600 messages/second; estimated drain time is roughly 200 seconds if rates hold steady. If consumers complete only 250 messages/second, backlog keeps growing by 50 messages/second even though the service accepts new requests normally.

### 3.4. Backlogs May Contain Expired or Invalid Work

Not every old message should be replayed. A transient price notification may have expired; a report-generation job may have been superseded; a payment event or inventory update may still be mandatory to process.

For each work type, define:

- TTL or deadline.
- Whether skipping after expiry is permitted.
- Whether multiple items can be coalesced into one.
- Whether processing order is required.
- Whether replay is safe.
- Whether manual approval is needed.
- Which data source confirms final state.

Expiration policies must be business-driven. Purging old messages by age without checking work type can drop essential transactions.

## 4. Verifying Data After Recovery

### 4.1. Reconciling Against Authoritative Sources

Reconciliation compares data sources or states to identify missing, duplicate, erroneous, or undetermined records. Do not use application logs as the sole source of truth. Logs can be dropped, duplicated, or delayed.

Select authoritative sources per business domain:

- Primary database or ledger for transaction states.
- Broker offsets or event logs for processed event positions.
- External payment systems for charge/refund outcomes.
- Inventory ledger for stock quantities.
- Job ledger or checkpoints for batch progress.
- Outbox/inbox for event emission and receipt status.

Cross-check via business keys, transaction IDs, event IDs, idempotency keys, versions, and timestamps. Do not compare only row totals; two datasets with identical counts can still contain different records.

### 4.2. Classifying Transaction Outcomes

After an incident, transactions typically fall into one of these groups:

1. **Confirmed complete:** commit evidence and terminal business outcome exist.
2. **Not started:** no business effect occurred; can be reprocessed if still valid.
3. **In progress or undetermined outcome:** must query the authoritative source before retrying.
4. **Committed without next step:** e.g., database persisted yet outbox not published.
5. **Side effect executed without acknowledgment:** e.g., payment gateway charged yet the application missed the response.
6. **Permanently failed or invalidated:** requires policy disposition and audit logging.

The “undetermined outcome” group is critical. Automatically retrying a transaction that committed before its response was lost can cause duplicate side effects. Skipping an uncommitted transaction leaves business state missing. Query status or enforce idempotency keys before deciding.

### 4.3. Checking Business Invariants

Checklist of invariants after restore, failover, or replay:

- A payment operation is never charged twice.
- Total debits and credits within a transaction balance.
- PAID orders have corresponding payment evidence.
- Inventory does not go negative unless permitted by business rules.
- Each business key has the exact entity count required by rules.
- Events are neither skipped nor applied twice.
- Foreign key and referential integrity are intact.
- Versions or sequences do not regress.
- Checkpoints do not advance past durably processed data.
- Replicas converge within defined consistency bounds.

Total-count checks can spot massive loss yet miss offsetting missing and duplicate records. Use ID lists or per-partition/range checksums, then drill into mismatched groups.

### 4.4. Handling Discrepancies and Repairs

When discrepancies appear, classify them:

- Safe to auto-replay.
- Reconstructible from authoritative sources.
- Requires manual repair with approval.
- Requires rollback or business compensation.
- Undetermined and requires further investigation.

Every repair requires a pre-execution plan: target record set, selection criteria, intended operation, idempotency, rollback or compensation path, approver, and post-repair verification check.

Do not run broad data-fix scripts solely to shrink backlog counts. First test on a copy or limited subset, take required snapshots, verify impact, and confirm results.

## 5. Distinguishing RTO, RPO, and Backlog Processing Time

### 5.1. RTO Does Not Necessarily Equal Backlog Drain Time

RTO targets service restoration time after disruption. Its end point must be defined by practical serving ability—such as essential business flows operating and SLIs returning within thresholds.

If the service can safely handle new requests while workers drain old backlog, RTO may be met before backlog reaches zero. Still, backlog requires separate targets such as maximum drain time, oldest message age, or transaction processing SLA. If backlog blocks critical transactions or leaves data inconsistent, the service cannot be considered recovered under that criterion.

Therefore, reports should state separately:

- When the service met serving criteria.
- When the system stabilized operationally.
- When incident backlog finished processing or received valid disposition.
- When data reconciliation completed.

### 5.2. RPO Is Not Queue Message Count

RPO bounds maximum acceptable data loss, usually expressed in data time. Queue depth does not indicate how much data was lost. A queue with 10,000 messages may simply be unprocessed backlog; an empty queue does not prove zero lost messages either.

To verify RPO:

1. Identify transactions confirmed prior to the incident.
2. Record the timestamp or sequence of the last confirmed transaction.
3. After recovery, query the authoritative datastore.
4. Reconcile confirmed transactions against surviving data.
5. Identify lost time windows or sequence gaps.
6. Separate unconfirmed transactions from confirmed-but-lost transactions.

If evidence cannot determine whether a transaction was confirmed, mark it undetermined rather than automatically counting it as lost or succeeded.

### 5.3. Additional Backlog Objectives

Beyond RTO/RPO, you can define:

- Incident backlog drains within a maximum duration.
- Oldest message age does not exceed SLA.
- Zero DLQ items lacking owners or disposition.
- Retry rate returns to baseline.
- Replica lag returns within bounds.
- Missed jobs are caught up or confirmed obsolete.
- All in-scope incident transactions have reconciled terminal states.

These objectives do not replace RTO/RPO. They describe completing pending work and data integrity after serving resumes.

## 6. Defining “Complete” Criteria by Component Type

| Component | Serving Restored | Stabilized | Post-Incident Complete |
|---|---|---|---|
| API | New requests meet SLI | Latency, error rate, and dependencies stable | Undetermined requests queried; transactions reconciled |
| Message broker | Producers/consumers reconnected | Throughput and replication normal | Incident backlog processed; DLQ has disposition |
| Database | Reads/writes meet criteria | Replication, connections, and resources stable | Transactions, sequences, and data invariants reconciled |
| Batch scheduler | New jobs execute | Schedule and duration return to normal | Missed jobs caught up or validly retired |
| Object storage | New object reads/writes work | Replication and request rates stable | Missing/duplicate objects verified; manifest/checksums pass |
| Search/index | Queries operate | Indexing lag drops | Index caught up to source and query results verified |
| Payment integration | New requests connect | Timeouts/retries controlled | Unknown-outcome transactions reconciled with provider |
| Cache | Cache serves requests | Hit rate and warm-up stable | Cache refreshed from authoritative source; no dangerous stale state |

Do not apply a uniform “queue equals zero” rule to every component. Continuous event streams always receive new messages. Criteria should focus on lag, message age, drain rate, and eliminating incident-era backlog.

## 7. Designing Recovery and Backlog-Processing Tests

### Step 1: Capture Pre-Incident State

Generate clearly identifiable test data. Record queue depths, offsets, checkpoints, job states, transaction counts, replication lag, and business invariants. Without a baseline, isolating incident-induced backlog is difficult.

### Step 2: Inject a Reproducible Incident

Pick an appropriate fault: stop workers, drop broker connectivity, fail over the database, restart a zone, or slow a dependency. Record start timestamp and fault type. During the incident, generate workload containing confirmed requests, timed-out requests, and in-flight messages to exercise different states.

### Step 3: Restore Serving Capacity

Restore the dependency, shift traffic, or restart components per runbook. Measure when the service meets defined SLI criteria. Do not stop recording when the process comes online; run business probes and verify essential data.

### Step 4: Inventory the Backlog

Collect backlogs across all sources: brokers, job tables, retry stores, outboxes, inboxes, DLQs, batch schedulers, and manual tasks. Record counts, ages, work types, states, owners, and deadlines.

### Step 5: Decide Handling per Group

Classify into replay, retry, resume, reconcile, repair, expire, or discard per policy. Identify which groups can be handled automatically, which need approval, and which require querying external sources.

### Step 6: Process Under Control

Scale consumers or workers according to dependency capacity. Apply rate limits, concurrency caps, and retry backoff to avoid overwhelming freshly recovered systems. Monitor arrival and completion rates; if backlog rises again, halt scaling and diagnose.

### Step 7: Reconcile Post-Processing

Check business keys, transaction IDs, event IDs, checkpoints, record counts, and invariants. Confirm no loss, duplication, or out-of-order effects beyond accepted rules. Items that cannot auto-resolve must have disposition, owner, and deadline.

### Step 8: Confirm Full Recovery

Confirm completion only when:

- Serving SLIs satisfy criteria over the stability window.
- Resources and queues show no degrading trend.
- Incident backlog is processed or given valid disposition.
- DLQs and retry stores have been inspected.
- Data and transactions are reconciled.
- Residual discrepancies are quantified, owned, and accepted via process.
- Evidence and timestamps allow independent verification.

## 8. Example: Order Service After Database Failover

An order service experiences a database incident. After failover, the API begins returning success again. However, during the outage:

- 8,000 `OrderCreated` messages remain in the broker.
- 600 messages were consumed without acknowledgment.
- 120 payment transactions timed out at the application layer.
- 35 scheduled reconciliation jobs were missed.
- Read-only replicas still lag behind the new primary.

Looking only at API success rate might lead operations to conclude the service recovered. Yet substantial work remains.

An evaluation plan can define distinct milestones:

| Milestone | Condition | Evidence |
|---|---|---|
| T1: Service recovery | Order create/read API meets SLI; primary DB ready | Business probes, p99, error rate |
| T2: Operational stabilization | Replica lag and resource pressure within bounds; retries not rising | Replication lag, CPU, queue trend, retry rate |
| T3: Backlog completion | Incident messages and jobs processed or given disposition | Broker inventory, job ledger, DLQ |
| T4: Data reconciliation | 120 timed-out payments reconciled; order and payment records consistent | Payment provider references, transaction ledger, business keys |

Suppose the API meets serving criteria after 90 seconds. Replicas catch up after 7 minutes. Message backlog drains after 14 minutes. Undetermined payment transactions finish reconciliation after 35 minutes. The report should record RTO per the service recovery definition as 90 seconds, stabilization time as 7 minutes, backlog drain time as 14 minutes, and reconciliation completion at 35 minutes.

If one of the 120 transactions was charged without updating the order, handle it via reconciliation or compensation. Never resend a charge merely because the application missed the initial response. If a transaction is confirmed uncharged, retry using the idempotency key or defined procedure.

Concluding “fully recovered after 35 minutes” is valid only if all data groups were reconciled and any remaining items hold approved dispositions. If 2 messages sit in the DLQ with unknown impact, report the status as having pending work despite the small count.

## 9. How to Report Status and Completion Levels

A report should separate milestones rather than applying a single “recovered” label across all stages.

### 9.1. Suggested Status Labels

| Label | Meaning |
|---|---|
| SERVICE_RESTORED | Essential serving flows meet criteria |
| OPERATIONALLY_STABLE | Resources, queues, retries, and dependencies stabilized |
| BACKLOG_RECONCILED | Incident backlog processed or given valid disposition |
| DATA_RECONCILED | In-scope transactions and data reconciled |
| FULLY_RECOVERED | All serving, stability, and data criteria satisfied |
| RECOVERY_INCOMPLETE | Remaining backlog, discrepancies, or unknown states exceed acceptance criteria |

These labels illustrate report organization; actual status names should align with your system and operational processes. Do not mark `FULLY_RECOVERED` while important work lacks an owner or data outcomes remain unknown.

### 9.2. Recording Timestamps per Phase

Record at minimum:

- Incident start time.
- Detection and recovery start time.
- Time when service met serving SLIs.
- Time when system reached operational stability.
- Time when incident backlog finished draining or triaging.
- Time when data reconciliation completed.
- Time when remaining repair actions closed.

Clearly define whether clocks use UTC or business timezone, how clock skew is handled, and timestamp sources. When steps run in parallel, record actual start/end times rather than summing durations as if they were sequential.

### 9.3. Explicitly Listing Unfinished Work

If full recovery cannot be confirmed, the report must state:

- Count and type of remaining items.
- Oldest item age and deadline.
- Undetermined data or transactions.
- Risk of continuing to serve in the current state.
- Responsible owner and next steps.
- Conditions required to transition to completed status.

Do not hide discrepancies behind a single total backlog count. One undetermined payment message can matter far more than thousands of non-essential notifications.

## 10. Common Evaluation Mistakes

- **Equating green endpoints with full recovery:** health checks miss queues, jobs, and data invariants.
- **Inspecting only queue depth:** overlooks in-flight items, retry stores, outboxes, DLQs, and job tables.
- **Assuming zero queue is sufficient:** items may have been dropped, mis-expired, or moved elsewhere.
- **Replaying every message:** can cause duplicate side effects or process expired work.
- **Retrying undetermined transactions:** can charge, create orders, or emit events twice.
- **Ignoring the DLQ:** work routed to error queues lacks a business decision.
- **Skipping checkpoint checks:** consumers may report processed while checkpoints outrun durable data or regress.
- **Comparing only total record counts:** missing and duplicate records can cancel out numerically.
- **Using RTO to describe all remaining work:** blurs the line between service recovery and backlog completion.
- **Lacking backlog deadlines:** systems can carry persistent backlogs indefinitely without alerting.
- **Unleashing max workers immediately post-incident:** overloads newly recovered dependencies again.
- **Closing incidents before reconciliation completes:** leaves undetermined transactions orphaned without tracking.

## 11. Recovery Report Checklist

| Group | Verification Questions |
|---|---|
| Service recovery | Have essential business flows met SLIs/SLOs and held steady across the confirmation window? |
| System stability | Have CPU, memory, connections, dependencies, retries, and replication returned inside control bounds? |
| Backlog inventory | Were brokers, job tables, retry stores, outboxes, inboxes, DLQs, and in-flight work inspected? |
| Backlog age | Do oldest message age and pending deadlines sit within SLA? |
| Drain capacity | Does completion rate exceed arrival rate long enough for backlog to shrink? |
| Transaction status | Are confirmed, unstarted, and undetermined transactions classified? |
| Data integrity | Were IDs, versions, relations, checksums, and business invariants reconciled? |
| Replay/repair | Does each work group have clear retry, replay, repair, expire, or disposition policies? |
| RTO/RPO | Were serving and data milestones measured separately per definitions? |
| DLQ | Does every critical item have an owner, cause, and handling decision? |
| Evidence | Are timestamps, data sources, queries, before/after counts, and verifiers preserved? |
| Closure | Are there any unresolved discrepancies or un-dispositioned work before closing the incident? |

## 12. Conclusion Template

**Incident and scope:** [service, region, timestamps, dependencies, and affected data types].

**Service recovery:** [time criteria met, SLIs/SLOs, and confirmation window].

**Operational stabilization:** [time queues, retries, resources, and replication returned inside control bounds].

**Backlog:** [sources, counts, oldest age, arrival/completion rates, processed count, DLQ, and disposition].

**Data reconciliation:** [confirmed, undetermined, missing/duplicate/corrupt counts, and repair outcomes].

**RTO/RPO:** [milestone definitions, actuals, and targets].

**Final status:** [SERVICE_RESTORED, OPERATIONALLY_STABLE, BACKLOG_RECONCILED, DATA_RECONCILED, or FULLY_RECOVERED].

**Remaining work:** [owner, deadline, risks, and completion criteria].

**Evidence:** [dashboards, queries, transaction IDs, queue inventories, audits, and timestamps].

A conclusion can state “service restored and draining backlog” if new requests meet criteria while pending work remains incomplete. Use “fully recovered” only when data and backlog criteria are verified or all remaining items have policy-approved dispositions.

## 13. Takeaways

Service recovery, operational stabilization, and backlog/data completion are distinct milestones. RTO usually measures time to return the service to defined serving levels; backlog drain and reconciliation require separate targets and evidence. A queue depth of zero does not by itself prove zero data loss, and a green endpoint does not prove all transactions completed.

To conclude accurately, inventory every place work can queue up, measure item age and processing rates, classify confirmed versus undetermined transactions, reconcile against authoritative sources, and verify business invariants. Reports must record separate timestamps for service recovery, system stabilization, backlog completion, and data reconciliation. Only when these milestones have explicit criteria, owners, and evidence can operations know whether the service is merely serving again or truly recovered in full.
