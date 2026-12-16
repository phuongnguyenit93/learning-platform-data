# Verifying Overload Does Not Turn Into Silent Data Corruption

## Objective

Under overload, requests can time out, workers can crash mid-transaction, queues can redeliver messages, and dependencies can return slow or ambiguous results. A system might keep returning HTTP 200 for part of its traffic while dropping records, triggering duplicate side effects, overwriting newer updates with stale data, or marking work complete before data is durably stored. Such failures are dangerous because throughput dashboards can appear normal even as data becomes corrupted.

Reliability testing must verify that overload is handled controlledly without sacrificing data correctness. This entails measuring useful completed work (goodput), tracking backlogs and drain times after load subsides, and reconciling accepted, committed, pending, retried, and unknown-outcome transactions. Goodput is meaningful only when work finishes accurately and durably; accepted requests or acknowledged messages do not prove data correctness on their own.

This lesson belongs to the **Resources and Overload** chapter of module **VALIDATION_TESTING_TYPE_RELIABILITY_TEST**. It guides how to spot overload-induced data corruption, design invariants and reconciliation, distinguish throughput from goodput, estimate backlog drain times, test retries/idempotency/transactions, and verify evidence before, during, and after overload. The goal is proving the system preserves data integrity even while rejecting, deferring, or reprocessing work.

## 1. How Can Overload Cause Data Corruption?

Overload happens when incoming work rates, processing costs, or resource hold times exceed serving capacity over a sustained period. Systems typically respond with queueing, timeouts, retries, shedding, or scaling out. If these mechanisms coordinate poorly, a business operation can pass through inconsistent states.

Common scenarios:

- A request writes to the database yet the response times out; the caller retries and creates a duplicate record or double charge.
- A worker executes a side effect yet dies before ACKing the message; the broker redelivers and the side effect repeats.
- A worker ACKs a message before transaction commit; the process dies and the work vanishes from the queue without persisting data.
- A transaction updates multiple tables yet persists only part due to missing transaction boundaries.
- A retry of an old request overwrites newer data because version or ordering checks are missing.
- A full queue drops messages without recording an explicit rejection state.
- An overloaded consumer processes messages out of order, reverting final state to an older version.
- A gateway timeout is misread as a failed operation while the dependency still commits.
- Autoscaling or worker shutdown causes two workers to execute the same task concurrently.
- Caches or read replicas serve stale data, leading callers to write decisions based on outdated state.

### Why Can Failures Be Silent?

Silent failures happen when a system reports success or keeps operating while business outcomes are wrong. Examples:
- Queue depth drops while valid completed transactions do not increase proportionally.
- An API returns success yet the record is missing from the authoritative data source.
- An order is created twice while both requests return 200.
- Account balances drift from ledger entry sums without any exception.
- An event is ACKed without producing its corresponding business effect.
- A retry overwrites newer state without raising a technical error.

Therefore, tests must reconcile outcomes at the business and durable-data layers rather than relying solely on HTTP statuses, throughput, or queue depth.

## 2. Defining Goodput and Distinguishing It from Throughput

Throughput measures work processed or completed per unit of time. Goodput measures useful work completed accurately per business criteria and verifiable.

For example, a service receives 1,000 requests/second yet:
- 100 requests are rejected.
- 200 requests time out.
- 50 transactions are recorded twice.
- 30 transactions report success yet lack durable records.

Looking only at processed requests or responses makes the system look fast. Goodput must count unique, valid, committed logical operations free of duplicates or invariant violations.

### Conceptual Formula

\[
\text{Goodput} =
\frac{\text{Valid completed logical operations}}
{\text{Measurement duration}}
\]

One logical operation may produce multiple network attempts or worker attempts. Count it only once when its final outcome is verified against business definitions.

Report in parallel:
- Offered load: rate of generated work.
- Admitted rate: rate of work accepted by the system.
- Attempt throughput: processing attempts per second.
- Completion throughput: tasks marked complete per second.
- Goodput: accurately and durably completed logical operations per second.

Never collapse these quantities into one number. As retries climb, attempt throughput can rise while goodput falls.

### Conditional Goodput

Define "valid completion" explicitly. Depending on business rules, an operation counts toward goodput only when:
- A commit result exists in the authoritative data source.
- All mandatory invariants remain satisfied.
- No policy-violating duplicate side effects occurred.
- Final state is resolved, not unresolved.
- For asynchronous operations, the task reached terminal completion per contract.

If an operation is rejected before acceptance, it is not goodput. If accepted yet still queued, it is not goodput yet. If the response timed out yet the database committed, it may represent a completed operation; reconciliation is needed to verify and prevent duplicate retries.

## 3. Defining Data Invariants Before Testing

An invariant is a condition that must always hold for data or business state. Invariants form the foundation for detecting silent errors invisible to infrastructure metrics.

Example invariants:
- One idempotency key produces at most one business side effect.
- Total debits and credits in a ledger transaction must balance.
- A confirmed order must reference a valid payment state.
- Inventory quantity must never go negative if business rules forbid negative stock.
- Object versions must never decrease.
- Every event marked processed must have a corresponding processing outcome.
- Every ACKed message must have a durably stored completion or error-handling state.
- Record counts per partition must match manifests or independent counters.
- Parent-child relationships must satisfy referential integrity.
- A terminal state must never revert to an earlier state without a valid compensating workflow.

### Where to Check Invariants

| Layer | Example checks |
|---|---|
| Request/API | Consistent responses and operation IDs |
| Application | Valid state transitions, idempotency |
| Database | Constraints, transaction atomicity, versions |
| Message broker | ACKs, offsets, redeliveries, and dead-letters |
| Workflow | Completed steps, compensations, and terminal states |
| Reporting/analytics | Aggregations match authoritative data sources |

Every invariant should define:
- Target scope and verification timing.
- Verification formula or query.
- Authoritative data source.
- Allowed tolerance, if any.
- Handling procedure upon violation.
- Evidence ID for traceability.

Never build invariants purely from one aggregate metric. For example, zero queue depth does not prove every message produced valid business outcomes.

## 4. Classifying Logical Operation States

For reconciliation, distinguish operation states. A request may be accepted yet unfinished; a response may time out while the transaction committed.

A reference state model:

~~~text
CREATED
   |
   v
RECEIVED
   |
   v
ACCEPTED
   |
   v
PROCESSING
   |
   +------> REJECTED
   |
   +------> RETRY_PENDING
   |
   +------> COMMITTING
                 |
          +------+------+
          |             |
          v             v
      COMMITTED      FAILED
          |
          v
       VERIFIED
~~~

`ACCEPTED`, `COMMITTED`, and `VERIFIED` mean different things:
- Accepted: the system took responsibility for processing the work.
- Committed: changes were persisted per transaction semantics.
- Verified: outcomes were reconciled against invariants or the authoritative data source.

If a system exposes only one "success" status, clarify which step it represents. A message broker ACK may confirm only receipt of the message, not business commit.

### Unresolved State

An operation is unresolved when its final outcome cannot be determined with certainty—such as a caller timing out after sending a request with no response. Never treat unresolved as failed and resend side-effecting calls blindly. First query state by idempotency key or transaction ID.

## 5. Idempotency and Safe Retry Handling

Retries are common when overload triggers timeouts or dropped connections. However, retries are safe only if the system prevents duplicate side effects.

### Idempotency Keys

The caller sends a unique key representing the logical operation. The server stores the key alongside state and outcome:
- If the key is new, execute the operation.
- If the key already has a final outcome, return the saved outcome.
- If the key is still in progress, return an in-progress status or let the caller poll.
- If the key is reused with a different payload, reject per contract.

Keys need clear scope, retention exceeding the retry horizon, and durable storage. If stored only in short-lived caches, retries after cache expiry can create duplicates.

### Cases to Verify

- Concurrent requests sending the exact same key simultaneously.
- Retry after timeout when the original transaction committed.
- Retry after process restart.
- Retry routed across different instances.
- Key reused with a different payload.
- Key expiring while callers are still retrying.
- One operation triggering multiple external side effects.
- Idempotency results persisted atomically with the business transaction.

API-level idempotency does not automatically make downstream side effects idempotent. If a service writes to a database and then calls a payment provider, use mechanisms like outbox, downstream idempotency keys, or reconciliation to handle crashes between steps.

## 6. Transaction Boundaries and Atomicity

An operation may update multiple records. If overload or timeouts strike mid-flight, the system must guarantee transaction atomicity or provide explicit compensating workflows.

### Atomic Transactions

When changes belong to one database transaction:
- Either all changes commit together,
- Or all roll back.
- Partial state must never be exposed as complete.

Tests must inject faults at:
- Before starting the transaction.
- After partial writes yet before commit.
- During commit or upon connection loss.
- After commit yet before sending the response.
- After commit yet before ACKing the message.

The "commit succeeded yet response lost" case is critical: the caller lacks the result, yet retries must return the saved result instead of creating a new operation.

### Multi-Dependency Workflows

When a single transaction cannot span multiple systems, use sagas or compensating workflows. Document:
- Where each step commits.
- Which steps are retryable.
- Which steps require compensation.
- How workflow state is durably persisted.
- How stuck workflows are detected.
- How reconciliation resolves unknown outcomes.

Never call a workflow atomic if it runs multiple independent side effects without transactions or compensation.

## 7. Message Queues, ACKs, and Redelivery

Queues absorb bursts, yet ACK and redelivery semantics can corrupt data when consumers overload or stop.

### ACK Before or After Commit?

For consumers executing side effects, the standard rule is ACKing only after business outcomes are durably persisted. ACKing before commit risks losing messages on worker crashes before business effects save.

If commit succeeds yet ACK fails, the broker may redeliver. Consumers must therefore be idempotent to handle redelivery without duplicating side effects.

### Scenarios to Test

- Worker dies before starting processing.
- Worker dies after side effect yet before ACK.
- ACK succeeds yet confirmation response is lost.
- Visibility timeout expires while worker is still processing.
- Two workers receive the same message due to lease expiry or partition rebalance.
- Messages expire or move to dead-letter queues.
- Retries exceed allowed limits.
- Consumer restarts during large backlogs.

### Queue Depth Alone Is Insufficient

Queue depth can drop because:
- Messages processed accurately.
- Messages were dropped.
- Messages moved to dead-letter queues.
- Messages were ACKed prematurely.
- Retention or TTL purged messages.
- Consumers read messages without completing side effects.

Always cross-check queue metrics against committed logical operations, dead-letter counts, unresolved tasks, and data invariants.

## 8. Measuring Backlogs and Post-Overload Drain Time

Backlog is accepted work not yet finished. Once load falls, the system must drain backlogs while still serving fresh traffic.

### Defining Variables

- \(Q_0\): backlog at the start of the drain phase.
- \(\lambda\): incoming work rate during drain.
- \(\mu\): valid work completion rate during the same phase.
- \(Q(t)\): remaining backlog over time.

Under steady average conditions, if \(\mu>\lambda\), drain time is approximately:

\[
T_{\mathrm{drain}} \approx \frac{Q_0}{\mu-\lambda}
\]

With no new traffic, \(\lambda=0\), so \(T_{\mathrm{drain}}\approx Q_0/\mu\).

If \(\mu\leq\lambda\), backlog cannot shrink sustainably; queues cannot drain under those conditions. The formula is an approximation assuming fairly steady arrival and completion rates, omitting partition skew, retries, task priorities, and varying processing times.

### Example

At load reduction, 120,000 tasks sit in the queue. During drain:
- New tasks arrive at 200 tasks/second on average.
- Good completion rate is 500 tasks/second.

Net backlog drain rate:

\[
500-200=300\ \text{tasks/second}
\]

Approximate drain time:

\[
T_{\mathrm{drain}}=\frac{120000}{300}=400\ \text{seconds}
\]

If completion throughput is 500 tasks/second yet only 420 tasks/second are valid committed operations, use 420 for a goodput-based drain estimate:

\[
T_{\mathrm{drain}} \approx \frac{120000}{420-200}
\approx 545.5\ \text{seconds}
\]

The gap shows why counting attempts or ACKs as completions yields overly optimistic recovery estimates.

### Measuring Oldest Age Alongside Queue Depth

Shrinking queue depth while oldest message age stays high can indicate:
- A stuck partition.
- A starved low-priority task group.
- Poison messages retrying endlessly.
- Consumers processing newer tasks ahead of older ones.
- A task remaining in-flight excessively long.

Measure depth, oldest age, enqueue/completion rates, in-flight counts, retries, and dead-letters together. For partitioned queues, inspect individual partitions and key distributions.

## 9. Defining Goodput During Drain

During drain, throughput may include many repeated attempts. Goodput should count valid completed logical tasks over the interval based on final state.

A practical formula:

\[
G = \frac{N_{\mathrm{unique,\ verified\ completions}}}{\Delta t}
\]

Where:
- \(N_{\mathrm{unique,\ verified\ completions}}\) is unique logical operations verified complete within the window.
- \(\Delta t\) is window duration.

To compute goodput accurately:
1. Choose logical operation ID or transaction ID.
2. Count each operation at most once.
3. Verify commit status or final outcome.
4. Exclude retry attempts and duplicates from the numerator.
5. Track unresolved operations separately.
6. Specify whether rejected operations are included in the denominator.

### Complementary Ratios

Report:
- Acceptance ratio = accepted / offered.
- Completion ratio = verified completed / accepted.
- Duplicate ratio = duplicate side effects / logical operations.
- Data error ratio = operations violating invariants / inspected operations.
- Retry amplification = total attempts / logical operations.
- Dead-letter ratio = dead-lettered / accepted.
- Unresolved ratio = unresolved / accepted.

Ratios require clear definitions and matching measurement windows. Never add overlapping groups unless mutually exclusive.

## 10. Checking Ordering, Versioning, and Lost Updates

When multiple workers process concurrently, data may persist out of business order.

Example:
1. Event version 10 processes slowly.
2. Event version 11 processes quickly and commits first.
3. Event version 10 finishes later and overwrites version 11's state.

Final state reverts to an earlier version even though every message was ACKed.

### Protective Mechanisms

- Version numbers or sequence numbers.
- Optimistic concurrency control.
- Conditional updates succeeding only when current version matches.
- Partitioning by aggregate key to preserve required ordering.
- Compare-and-swap.
- Deduplication by event ID.
- Transactional outbox/inbox.
- State machines rejecting invalid state transitions.

### Test Scenarios

- Send two updates for the same key with differing processing latencies.
- Delay the older update.
- Restart a worker between two updates.
- Redeliver an old event after a newer event already committed.
- Verify final version never regresses and invariants still hold.

Do not enforce global ordering across the entire system if business logic requires ordering only per key. Scope ordering guarantees accurately to avoid needless throughput loss.

## 11. Post-Overload Data Reconciliation

Reconciliation compares what the system received, processed, and stored against an authoritative source or independent manifest. This catches lost, duplicated, or corrupted data after the system returns to normal.

### ID-Level Reconciliation

For each logical operation:
- Is there an accepted record?
- Is there a corresponding transaction or side effect?
- Is the final state committed, rejected, compensated, or unresolved?
- Are there duplicates?
- Was a newer version overwritten?
- Are there dead-lettered messages needing handling?

### Count and Checksum Reconciliation

Aggregate checks:
- Created operations = operations in terminal states + unresolved count.
- Source and destination transaction counts match.
- Debit/credit totals balance.
- Per-partition checksums or hashes match the manifest.
- Published event counts match consumed or remaining events.
- Pre/post inventory totals match recorded movements.

Aggregate counts can miss one lost record and one duplicate canceling each other out. Combine counts with ID-level reconciliation, checksums, or business invariants.

### Authoritative Data Sources

Clearly define what serves as truth:
- Primary database or ledger.
- Event store with durable sequences.
- Transaction journal.
- Audit logs.
- Manifest generated by the workload generator.

Never compare two replicas sharing the same write fault and conclude data is accurate. Use independent sources or multi-layer verification whenever possible.

## 12. Designing Fault Injection to Expose Data Corruption

Inject faults at boundaries capable of leaving outcomes ambiguous or disrupting execution order.

| Fault | Injection point | Risk to verify |
|---|---|---|
| Process kill | Post-commit, pre-response | Retries creating duplicates |
| Worker kill | Post-side-effect, pre-ACK | Redelivery and idempotency |
| Network timeout | During commit | Caller unsure if transaction committed |
| Database latency | During peak load | Timeouts, retry amplification, partial workflows |
| Connection reset | While sending/receiving results | Unknown transaction outcome |
| Queue rebalance | While consumer is processing | Message delivered concurrently |
| Disk pressure | Writing logs/journals or data | Commit/flush failures and durability |
| Limiter/queue full | During intake | Silent drops or unclear acceptance state |
| Clock skew | Between producer and consumer | Incorrect ordering and expiry |
| Replica lag | On read-after-write | Read-after-write returning stale data |

Fault injection requires scope, duration, stop conditions, and cleanup. Use tagged test datasets; never cause side effects outside permitted environments.

### Fault Points Around Transactions

Specifically test:
- Before transaction.
- After partial write.
- Immediately before commit.
- Immediately after commit.
- Before response.
- Before ACK.
- After ACK.
- During retry.

Every test point needs a clear expected outcome. When the caller cannot determine the outcome, reconciliation must resolve it without creating duplicate side effects.

## 13. Designing Workloads and Overload Tests

A good test combines steady load, bursts, peaks, and recovery. Sending only a brief burst may fail to build backlogs or trigger error paths.

### Workload Profile

Record:
- Offered request/task rate.
- Concurrency and payload size.
- Read/write operation ratio.
- Key count and key distribution.
- Tenant mix and skew levels.
- Timeout/retry/cancellation rates.
- Producer and consumer rates.
- Peak duration.
- Post-reduction load level.
- Dataset size and logical operation count.

Include both steady and burst workloads to distinguish throughput limits from spike absorption capacity.

### Phases

1. Baseline: measure goodput and invariants at normal load.
2. Ramp-up: step up load.
3. Overload: exceed identified capacity within safe bounds.
4. Hold: sustain long enough to accumulate backlog and trigger retries/timeouts.
5. Reduction: lower offered load to target level.
6. Drain: observe backlog and valid goodput.
7. Reconciliation: audit every logical operation.
8. Cleanup: clear test tasks and restore environment.

Never apply unsafe loads solely to force data errors. Set stop conditions on memory, disk, error ratio, queue age, and dependency impact.

## 14. Metrics to Monitor

### Load and Throughput

- Offered rate.
- Admitted rate.
- Attempt throughput.
- Completion throughput.
- Verified goodput.
- Rejection and shedding rates.
- Retry amplification.

### Backlog and Background Processing

- Queue depth per queue/partition.
- Oldest message age.
- Enqueue/dequeue/completion rates.
- In-flight messages and tasks.
- Consumer lag.
- Retry counts and dead-letter counts.
- Estimated and observed drain time.

### Data Correctness

- Unique logical operation count.
- Duplicate side effect count.
- Missing operation count.
- Unresolved transaction count.
- Invariant violation count.
- Version regression/lost update count.
- Reconciliation mismatches.
- Commit/ACK ordering violations.

### Resources and Dependencies

- CPU, memory, GC pauses.
- Active/idle/pending connections.
- Thread/worker counts.
- Database lock waits and transaction latency.
- Disk I/O, fsync/commit latency.
- Circuit breaker states.
- Replica lag and storage health.

### Correlating Metrics

Tag every measurement with Experiment ID, Run ID, workload profile, build/config version, and fault timeline. Keep logical operation IDs in logs/traces or reconciliation datasets; avoid high-cardinality unique IDs in metric labels.

## 15. Pass/Fail Criteria

Criteria must be defined pre-run and grounded in data contracts, SLOs, and resource limits.

| Category | Pass condition | Fail condition |
|---|---|---|
| Data integrity | All mandatory invariants hold | Disallowed missing, duplicate, or invalid states |
| Goodput | Verified goodput meets target within committed load region | High attempt throughput yet low goodput |
| Backlog | Drain time and oldest age within deadlines | Backlog fails to shrink or tasks expire |
| Idempotency | Retries create no duplicate side effects | Duplicate transactions or duplicate writes |
| Durability | Confirmed commits survive restarts/failovers | ACKed/committed data lost beyond RPO |
| Ordering | Versions/state transitions obey contract | Stale updates overwrite newer state |
| Error handling | Rejected/unresolved states clearly recorded | Silent drops or untraceable false successes |
| Recovery | SLIs and queues return to bounds post-reduction | Persistent resource/queue degradation |
| Observability | Every logical operation is reconcilable | Missing IDs or telemetry leave outcomes unknown |

### Distinguishing Data Errors from Service Errors

A request cleanly rejected before acceptance can be valid overload behavior. An accepted request lost without a terminal state is a reliability failure. An operation that timed out yet reconciliation proves committed is an unknown outcome for the caller rather than data loss; the system still needs lookup and idempotent retry support.

Reports must categorize:
- Rejected before acceptance.
- Accepted and pending.
- Committed and verified.
- Failed and compensated.
- Dead-lettered with owner/action.
- Unresolved.
- Data integrity violations.

Do not collapse everything into a single error rate.

## 16. Hands-On Example: Backlog Shrinks While Data Gets Duplicated

An order-processing system receives 500 messages/second during peak. The database slows down, causing workers to time out. The broker redelivers messages after the visibility timeout expires.

### Initial Symptoms

- Queue depth starts falling after producer load drops.
- Completion counters climb rapidly.
- HTTP/API success ratios look normal.
- Yet payment transactions in the ledger outnumber unique logical orders.
- Certain message IDs appear in logs of two different workers.
- Retry counts spike in the same window.

### Investigation

1. The team joins message IDs to order IDs and transaction IDs.
2. Traces show worker A called the payment provider yet missed the response before timeout.
3. Worker A did not persist the terminal outcome in the inbox/idempotency store.
4. The broker redelivered the message to worker B.
5. Worker B called the payment provider again.
6. Both side effects were recorded.
7. Queue depth dropped yet valid goodput lagged behind completion counters due to duplicates.

### Verifying the Fix

- Persist durable idempotency keys per logical order.
- Save keys and results atomically with business state where possible.
- If downstream supports idempotency APIs, forward the same key.
- Where cross-system transactions are impossible, use outbox/inbox and reconciliation.
- Repeat fault injection post-side-effect, pre-ACK.
- Verify one logical order creates only one payment effect.
- Reconcile ledger against order IDs and manifests.
- Measure goodput using unique verified orders.
- Measure backlog drain using valid completion rate, not ACK rate alone.

### Conclusion

A queue can drain fast while duplicating data. Queue and completion throughput metrics must be paired with goodput and invariants. A fix passes only when backlog, task states, and business effects are all accurate.

## 17. Handling Unknown Outcomes and the Reconciliation Process

When a caller times out, never guess the operation failed. Follow this procedure:
1. Look up by logical operation ID or idempotency key.
2. Check commit status at the authoritative source.
3. Check downstream side effects.
4. If already committed, return the saved result.
5. If uncommitted and retrying is safe, proceed per policy.
6. If state cannot be determined, keep unresolved and route to reconciliation.
7. Record evidence, owner, and resolution deadline.

Never delete or blindly retry unresolved transactions. For financial, inventory, or real-effect state, enforce controlled remediation workflows and audit trails.

### Reconciliation Is Not Tweaking Numbers to Match

Reconciliation must uncover discrepancies and explain root causes. Never edit counts, delete duplicates, or inject compensating entries just to turn dashboards green without evidence and approved procedures.

Each correction requires:
- Reference ID.
- Root cause.
- Before/after data.
- Person or automation executing it.
- Source evidence.
- Post-fix invariant check results.

## 18. Common Mistakes

**Using HTTP success as goodput.** Responses may not reflect commits or terminal outcomes. Count verified logical operations.

**Using ACK rate as completion rate.** ACKs can happen before commits. Verify ACK/commit ordering.

**Assuming shrinking queue depth means valid processing.** Messages may be dropped, dead-lettered, or prematurely ACKed. Reconcile IDs and invariants.

**Retrying side-effecting operations without idempotency.** Timeouts do not tell whether operations committed. Query state before retrying.

**Checking only total record counts.** One missing record and one duplicate can cancel out. Combine ID-level reconciliation, checksums, and invariants.

**Measuring drain time via attempt throughput.** Retries inflate throughput artificially. Use verified goodput.

**Adding workers infinitely to drain backlogs.** Dependencies can overload and cause new data bugs. Keep concurrency caps and step capacity carefully.

**Not checking update ordering.** Stale events can overwrite newer ones. Use versions/sequences and conditional writes.

**Ignoring unresolved outcomes.** Timed-out operations may have committed. Look up by ID and keep states explicit.

**Testing only happy paths.** Bugs often hide post-commit, pre-ACK, or during retries. Inject faults around transaction boundaries.

**Not defining authoritative data sources.** Comparing two identically flawed replicas gives false matches. Pick truth and independent sources.

**Adjusting acceptance criteria after viewing results.** Destroys objectivity. Define invariants, goodput targets, and drain deadlines pre-run.

## 19. Checklist for Verifying Overload Does Not Cause Silent Data Corruption

### Before Running

- [ ] Logical operation IDs, transaction IDs, and message IDs defined.
- [ ] Data invariants and authoritative sources identified.
- [ ] Goodput defined as valid completed logical operations.
- [ ] Baseline, offered load, admitted rate, and completion targets documented.
- [ ] Queue, retry, ACK, and transaction semantics described.
- [ ] Idempotency keys and retention horizons verified.
- [ ] Stop conditions and fault injection points defined.
- [ ] Test dataset supports independent reconciliation.

### During Overload and Drain

- [ ] Offered rate, attempt throughput, and verified goodput measured separately.
- [ ] Queue depth, oldest age, enqueue/completion rates, and in-flight counts tracked.
- [ ] Drain time estimated and measured via valid completions.
- [ ] Retry amplification and duplicates tracked.
- [ ] Permits, connections, workers, and dependencies stay within safe limits.
- [ ] ACKs occur strictly per defined semantics.
- [ ] Faults around commit/response/ACK tested.
- [ ] Ordering/versioning and concurrent updates verified.

### After Load Reduction

- [ ] Experiment backlog drained or explicitly categorized.
- [ ] Dead-letters and expired tasks assigned owners/actions.
- [ ] Every logical operation has a terminal state or is marked unresolved.
- [ ] No disallowed duplicate side effects exist.
- [ ] No missing records or invariant violations exist.
- [ ] Transactions and data reconciled against authoritative sources.
- [ ] Goodput and drain time meet targets.
- [ ] SLIs and resource metrics return to acceptable ranges.
- [ ] Corrections, if any, have audit trails.
- [ ] Evidence linked to Experiment ID, Run ID, build/config, and fault timeline.

Verifying that overload does not turn into silent data corruption requires tracking a logical operation from creation through verified final outcome. When goodput counts valid work, backlogs are measured by net valid completion rate, retries and ACKs obey idempotency/transaction semantics, and data is audited against independent invariants, the team can prove the system recovers from overload without hiding data loss, duplication, or corrupted business state.
