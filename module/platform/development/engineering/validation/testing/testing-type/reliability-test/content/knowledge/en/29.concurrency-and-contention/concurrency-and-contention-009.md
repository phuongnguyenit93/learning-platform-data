# Reconciling Correctness Alongside Continued Service After Contention

When multiple requests concurrently read or update a resource, the system must resolve contention to protect data. Yet handling conflicts properly is only half the requirement. The service must also continue serving valid operations within committed bounds, release resources once contention ends, and recover without leaving corrupted data or stuck work.

A reliability test must therefore answer two questions simultaneously:

- **Correctness:** do all committed outcomes obey business invariants and the chosen consistency guarantee?
- **Continued service:** while contention occurs, are requests processed, rejected, or deferred under a bounded, predictable policy?

A system can keep data accurate by locking every operation for a long time, yet users cannot complete work. Conversely, a system can maintain high throughput by ignoring conflicts, yet produce negative balances, overbooked inventory, or overwritten updates. Testing aims to validate behavior that both safeguards data and sustains controlled forward progress.

This lesson belongs to the **Concurrency and Contention** chapter of the **Reliability Testing** module, focusing on **Reconciling Correctness Alongside Continued Service After Contention**. It combines data invariants, consistency models, conflict handling, SLI/SLO measurement, fault injection, and recovery evidence aligned with RTO/RPO.

## 1. Two evaluation axes must be tested together

### 1.1. Data and business correctness

Correctness does not merely mean the database threw no errors. Outcomes after concurrent operations finish must satisfy business rules.

Inventory examples:
- Reserved quantity does not exceed sellable stock.
- Each reservation is confirmed only once.
- Cancelling a reservation returns the exact reserved quantity.
- Total available, reserved, and sold stock reconcile according to the data model.
- A request that times out and retries must not create two orders.

Account examples:
- Debits and credits of a transfer must balance.
- No double debit for the same logical transfer.
- Balances do not breach business limits.
- Committed transactions do not vanish after a lost response.

These rules are called **invariants**. Invariants must be written as automatically verifiable checks, not merely prose descriptions.

### 1.2. Continued service

Continued service does not mean every request must succeed regardless of load. A service needs explicit policies when contention exceeds capacity:
- Requests are served within latency bounds.
- Requests may wait in bounded queues.
- Unprocessable requests are rejected early with clear, actionable errors.
- Retries are bounded and do not amplify load infinitely.
- One tenant or request class cannot monopolize shared resources.
- Once contention subsides, backlogs drain and throughput recovers.
- Important operations do not starve beyond wait budgets.

A system rejecting a portion of requests per admission policy may be operating correctly. A system returning quick successes while corrupting data fails.

### 1.3. Outcome matrix

| Correctness | Continued service | Interpretation |
|---|---|---|
| Pass | Pass | Desired target: accurate data and steady progress |
| Pass | Fail | Data is safe, yet contention stalls or excessively degrades service |
| Fail | Pass | Throughput looks good, yet lost updates, duplicates, or invariant violations occur |
| Fail | Fail | Both corrupted data and loss of service |

Never blend both axes into one average score. A critical invariant violation cannot be offset by high throughput.

## 2. Defining invariants before generating load

An invariant is a condition that must always hold in observable valid states, especially after commit and recovery. Classify invariants by scope.

### 2.1. Single-record invariants

Examples:
- Quantity is non-negative.
- Version increases monotonically.
- State transitions follow valid edges only.
- One record cannot sit in two conflicting terminal states.
- Owner and fencing token must match on writes.

### 2.2. Multi-record invariants

Examples:
- Total debits equal total credits within a transfer.
- An order references only one valid payment authorization.
- Total reservations do not exceed inventory capacity.
- A user does not hold two active leases on the same resource if policy mandates exclusive ownership.
- Parent records and child records are created or updated per defined transaction boundaries.

### 2.3. Temporal and historical invariants

Some rules cannot be verified solely by inspecting final state:
- An operation that returned success must have durable results per contract.
- After a client reads a newer version, subsequent reads must not revert to older versions if monotonic reads are guaranteed.
- A committed operation must not re-execute side effects on message redelivery.
- Two operations cannot be ordered in a history if they violate promised real-time ordering.

Capture operation history to check order-dependent invariants.

### 2.4. Example checkable invariants

~~~python
def assert_inventory_invariants(stock, reservations, sold):
    assert stock >= 0
    assert reservations >= 0
    assert sold >= 0
    assert reservations + sold <= stock

def assert_transfer_invariants(debits, credits, transfer_id):
    assert debits[transfer_id] == credits[transfer_id]
~~~

These are illustrative examples. In real systems, clarify whether `stock` means total capacity or remaining quantity, whether reservations expire, and whether ledgers include offsetting entries. Oracles must match exact business semantics.

## 3. Choosing the right consistency guarantee

Concurrent outcomes cannot be judged without knowing what consistency level the system promises.

### 3.1. Atomicity

An operation or transaction must appear to complete entirely or commit nothing within its atomic boundary. When operations span multiple systems, end-to-end atomicity is not automatic; workflows, sagas, outbox/inbox, or compensation are needed.

### 3.2. Isolation and serializability

Isolation governs how concurrent transactions observe one another's effects. Serializable isolation requires outcomes equivalent to some valid serial ordering of the transactions, even though they ran concurrently.

Serializable does not automatically mean every request reads the newest real-time state across replicas. Distinguish transaction isolation from distributed read consistency.

### 3.3. Linearizability

Linearizability requires every operation to appear to take effect at a single atomic moment between its invocation and response, while preserving real-time ordering: if A finishes before B begins, A must precede B in the equivalent serial history.

This guarantee suits counters, locks, reservations, leader state, or APIs needing strict update ordering. It may require coordination and impact availability under partitions.

### 3.4. Eventual consistency

Eventual consistency allows replicas or projections to diverge temporarily, yet absent new updates and once healed, copies eventually converge per defined semantics.

Testing eventual consistency requires:
- Convergence bounds or target convergence time.
- Rules for permissible stale reads.
- Write conflict resolution rules.
- Guarantees that acknowledged writes are not lost per durability contract.
- Verification of monotonicity or read-your-writes if promised by the API.

Do not label a stale read a bug if allowed by contract, yet verify it remains within bounds and breaks no business invariants.

### 3.5. Re-read the contract before concluding

| Guarantee | Verification question |
|---|---|
| Read-your-writes | Does a client see its own updates immediately after successful write? |
| Monotonic reads | Can a client regress to an older version than previously observed? |
| Monotonic writes | Do a client's writes preserve submission order? |
| Causal consistency | Are causal relationships between operations preserved? |
| Linearizability | Can history be ordered respecting real-time constraints? |
| Eventual consistency | Do replicas converge within defined bounds? |
| Serializable transaction | Are outcomes equivalent to a serial transaction order? |

An API may enforce different guarantees across endpoints. Document the contract for each critical operation.

## 4. Common data errors under contention

### 4.1. Lost updates

Two requests read the same old version and write back full records. The later write overwrites the earlier write's changes.

Example:
- Initial quantity is 10.
- Request A reads 10 and subtracts 2.
- Request B also reads 10 and subtracts 3.
- A writes 8.
- B writes 7.
- Correct result should be 5, yet the system stores 7.

Protections:
- Atomic updates in the database.
- Optimistic concurrency with versions/compare-and-set.
- Pessimistic locks in short transactions.
- Single owner per key if semantics allow.

### 4.2. Write skew

Two transactions read different values and update separate records. Each sees initial conditions holding, yet the combined writes violate a global invariant.

For instance, policy mandates at least one doctor on call. Two transactions both see two doctors on call and each takes one off duty. Locking only each individual doctor's record lets both commit, leaving nobody on call.

Use appropriate isolation, locks, or constraints representing the global invariant.

### 4.3. Duplicate side effects

A client times out after the server already committed, then resends the operation. If the server fails to recognize the original logical operation, side effects repeat.

Example:
- Payment authorization succeeds.
- Response is lost.
- Client retries.
- Payment is authorized a second time.

Use idempotency keys, unique constraints, or deduplication records where side effects commit.

### 4.4. Partial commits across multiple systems

One service writes its database successfully while event publishing fails. Other consumers never learn of the change. Or payment succeeds while order status fails to update.

Use transactional outbox/inbox, sagas, reconciliation, and explicit intermediate states. Never assume a local database transaction spans network calls.

### 4.5. Stale reads and read-after-write

A write is confirmed on the primary, yet the next read hits a lagging replica. The client sees old data.

If the API promises read-your-writes, this is a bug. If the API allows eventual consistency, verify stale windows and convergence. Record versions or commit tokens for reconciliation.

## 5. Distinguishing properly handled conflicts from hidden bugs

Conflicts are not inherently bugs. Optimistic concurrency can reject an update with a version conflict; a database can abort a deadlock victim transaction. That is valid behavior if the caller gets a clear outcome and can retry safely.

Outcomes to distinguish:
- **Committed:** operation committed with durable evidence.
- **Rejected:** operation refused before commit per policy.
- **Aborted:** transaction rolled back leaving no partial state.
- **Conflict:** version/lock conflict clearly reported.
- **Timed out, outcome unknown:** caller does not know whether the server committed.
- **Compensated:** side effect occurred and was offset per workflow.
- **Duplicate suppressed:** retry recognized as the same logical operation.
- **Pending:** operation still running with queryable state.

Timeout does not equal aborted. When outcomes are unknown, callers should look up the operation ID or idempotency key before retrying.

## 6. Contention coordination mechanisms

### 6.1. Optimistic concurrency control

Applications read records with a version and write conditioned on the version remaining unchanged. If changed, the update is rejected and the caller re-reads or returns conflict.

Strengths:
- Avoids holding locks during computation.
- Suited when conflicts are relatively rare.
- Scales well across independent operations.

Risks:
- Retry storms when conflicts are frequent.
- Repeated recomputation work.
- Hot keys causing many callers to lose continuously.
- Retries must preserve idempotency and deadlines.

### 6.2. Pessimistic locking

Transactions lock resources before updating. Competing callers wait or time out.

Strengths:
- Reduces multiple callers computing on stale state.
- Suits invariants requiring strict serialization.
- Conflicts surface as waits/lock timeouts.

Risks:
- Lock waits increase latency.
- Deadlocks when lock order is inconsistent.
- Long transactions block many callers.
- Lock contention caps throughput.

Keep transactions short, standardize lock order, and avoid calling external dependencies while holding locks whenever possible.

### 6.3. Atomic primitives and compare-and-set

Counters, reservations, or state transitions can execute via atomic updates, compare-and-set, or conditional writes at storage. Condition and update must share a single atomic operation.

Do not read to the client, compute, and write back if an atomic operation can express the invariant. However, a single-field atomic update does not automatically maintain invariants across multiple records.

### 6.4. Leases and fencing tokens

Leases grant resource ownership for a bounded period. When expired, a new owner can be granted authority. Yet an old owner can resume after pauses or network partitions still believing it owns the resource.

Fencing tokens are monotonically increasing numbers tied to ownership. Target resources reject operations carrying stale tokens. TTL expiration alone cannot prevent stale owners from writing data.

## 7. Maintaining continued service as contention rises

Services must define behavior when waiters, conflicts, or lock durations grow.

Measures:
- **Bounded queues:** cap waiting work count and age.
- **Admission control:** reject early when capacity is exhausted.
- **Per-key serialization:** serialize operations on hot keys.
- **Bulkheads:** isolate resources across workloads or tenants.
- **Fair scheduling:** prevent starvation of request groups.
- **Backpressure:** throttle producers to consumer pace.
- **Load shedding:** drop or reject non-critical work per policy.
- **Deadline propagation:** avoid holding resources past request expiration.
- **Retry budgets:** bound load generated by conflicts or timeouts.

Never inflate queues infinitely to hide contention. Deep queues retain expired requests, burn memory, and lengthen recovery.

### 7.1. Degraded mode

A service can continue partial functionality under resource contention:
- Permit reads while temporarily rejecting writes to hot keys.
- Pause non-essential background tasks.
- Lower concurrency toward a dependency.
- Prioritize urgent deadlines or high-criticality requests per policy.
- Return queryable `pending` states instead of holding connections open excessively.

Degraded modes must be designed upfront and instrumented. Never silently skip business steps or report success when side effects have not committed.

### 7.2. Fairness and wait bounds

Aggregate throughput may look healthy while one tenant or request class starves. Monitor wait age by:
- Tenant.
- Priority class.
- Endpoint.
- Resource key.
- Reader/writer.
- Foreground/background work.

Set wait budgets or aging policies. Overdue work must have deterministic handling: prioritized, rejected, expired, or moved to another queue.

## 8. Retries and idempotency under contention

Conflicts commonly trigger retries, yet uncontrolled retries escalate contention.

A safe retry policy must:
1. Retry only errors classified as transient or conflicts resolvable by re-reading.
2. Cap attempt counts.
3. Apply backoff and jitter to avoid synchronization.
4. Honor overall deadlines.
5. Keep logical operation IDs stable.
6. Apply idempotency to side effects.
7. Log attempt IDs separately.
8. Stop retrying once budget expires or unknown outcomes require reconciliation.

Pseudocode example:

~~~python
def update_with_retry(operation_id, deadline, max_attempts):
    for attempt in range(max_attempts):
        remaining = deadline.monotonic_remaining()
        if remaining <= 0:
            raise TimeoutError("operation deadline exhausted")

        current = read_state()
        try:
            return compare_and_set(
                expected_version=current.version,
                new_value=calculate(current),
                operation_id=operation_id,
                timeout=remaining,
            )
        except VersionConflict:
            if attempt + 1 == max_attempts:
                raise
            sleep(backoff_with_jitter(attempt, deadline))
~~~

This is pseudocode. In real implementations, ensure compare-and-set and deduplication execute at the authoritative tier; never generate new operation IDs on retries.

### 8.1. Do not confuse attempts with logical operations

One logical operation can span multiple attempts. Reports must separate:
- Logical operations accepted.
- Attempts sent.
- Conflicts.
- Aborts.
- Retries.
- Logical operations committed.
- Logical operations rejected.
- Operations with `outcome unknown`.

Counting only attempts lets a retry storm inflate apparent throughput even while completed business work stalls.

## 9. Verifying correctness with history and oracles

To validate concurrent behavior, log invocation/response histories for every operation.

A history record can include:
- Logical operation ID.
- Attempt ID.
- Operation type and input.
- Invocation timestamp.
- Response timestamp.
- Result/status.
- Before and after versions.
- Updated resource/key.
- Transaction/commit ID.
- Masked/aliased idempotency key.
- Instance/region and config version.

### 9.1. Sequential reference model

Write a simple sequential model capturing true business semantics. After concurrent testing finishes, compare actual history against valid sequential orderings.

Inventory example:
- `reserve(qty)` succeeds only if `available >= qty`.
- `release(reservation_id)` executes at most once.
- `confirm(reservation_id)` transitions one valid reservation to `sold`.
- Total `reserved + sold` never exceeds capacity.

The reference model is an independent oracle; never reuse the service's own implementation code if that could repeat the same bug.

### 9.2. Linearizability checking

If the API promises linearizability, verify operations can be arranged in a sequential order satisfying:
- Reference model semantics.
- Real-time order: if operation A finished before B began, A precedes B.
- Every response matches a valid outcome.

Checking only final state can miss invalid intermediate histories masked by later updates. History checkers uncover ordering bugs.

### 9.3. Serializable history

For database transactions, verify histories equate to serial execution per the isolation contract. Serializability does not automatically guarantee linearizability; linearizability also enforces real-time operation order.

### 9.4. Eventual convergence

For eventually consistent systems, verify:
- Zero acknowledged updates lost outside durability contracts.
- Replicas converge once writes pause.
- Convergence time stays within bounds.
- Invariants remain unbroken across observable states.
- Read-your-writes/monotonic reads hold if promised by the API.

Do not run a linearizability checker against APIs designed for eventual consistency unless promised by contract; pick an oracle matching the consistency model.

## 10. Creating reproducible contention

Useful tests must control contention intensity and be repeatable.

### 10.1. Hot keys and load distributions

Common profiles:
- **Uniform:** requests distribute roughly evenly across keys.
- **Zipf/skewed:** a small subset of keys receives most traffic.
- **Single hot key:** many workers contend on one resource.
- **Burst:** many requests arrive simultaneously.
- **Mixed workload:** reads, writes, background jobs, and retries run concurrently.
- **Long holder:** one operation holds locks or connections abnormally long.

Uniform load may miss hot-key contention entirely. Test both realistic skew and controlled worst-case scenarios.

### 10.2. Synchronizing start times

Barriers or coordinated starts can force many workers to begin simultaneously, widening race windows. However, never rely exclusively on barriers to judge production; also test continuous arrival-rate profiles and sustained bursts.

Illustrative harness example:

~~~python
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

workers = 32
start_gate = Barrier(workers)

def contender(operation_id, resource_id):
    start_gate.wait()
    return service.update(
        resource_id=resource_id,
        operation_id=operation_id,
    )

with ThreadPoolExecutor(max_workers=workers) as pool:
    futures = [
        pool.submit(contender, f"op-{i}", "hot-resource")
        for i in range(workers)
    ]
    results = [future.result() for future in futures]
~~~

Adapt the harness for real clients. Record latency, responses, operation IDs, and outcomes; then query authoritative state and run the invariant checker. Ensure the load generator's thread pool does not become the bottleneck.

## 11. Fault injection during active contention

Fault injection verifies behavior when resource holders, coordinators, or dependencies fail right amid active contention.

| Fault | Injection point | Question to verify |
|---|---|---|
| Process crash | After acquiring lock, before commit | Is lock released? Does transaction roll back? |
| Network timeout | After server may have committed | Does client look up outcome before retrying? |
| Database failover | While multiple transactions wait | Do acknowledged writes and recovery meet contract? |
| Lock holder pause | Inside critical section | Do leases/fencing stop stale owners from writing? |
| Connection reset | During transaction or commit response | Are unknown outcomes reconciled? |
| Queue consumer restart | After side effect, before ack | Is redelivery idempotent? |
| Retry burst | As conflict rate climbs | Do retry budgets/backoff bound load? |
| Hot partition | One key/partition receives burst | Do other keys continue being served? |
| Partial dependency failure | One dependency slows while others stay healthy | Do bulkheads isolate contention? |
| Clock/timer disturbance | Lease or deadline paths | Do durations and expiry use appropriate clocks? |

Inject individual faults separately first before combining contention and faults if needed. Each run needs targets, duration, Run ID, stop conditions, and fault removal steps.

## 12. Test procedure from baseline to recovery

### Step 1: Define the contract

Document consistency guarantees, invariants, logical operations, retry semantics, idempotency, and conflict behavior.

### Step 2: Record baseline

Capture logical operation throughput, latency, error rates, lock waits, pool utilization, queue age, conflict rates, and resource saturation.

### Step 3: Build workloads

Run uniform, hot-key, burst, and mixed workloads. Start low to validate oracles, then step up concurrency.

### Step 4: Induce contention

Have many operations read/write the same key or related resource set. Record complete history and ensure the harness can reconcile everything.

### Step 5: Inject faults

Restart processes, pause lock holders, slow dependencies, or fail over stores at selected points. Monitor both resource owners and waiters.

### Step 6: Verify correctness

Run invariant checkers, history checkers, or reconciliation. Distinguish committed, aborted, rejected, and unknown outcomes. Never infer solely from HTTP statuses.

### Step 7: Verify continued service

Measure success rates, logical throughput, p95/p99, wait age, rejections, queue drain, and per-group fairness. Confirm degraded modes or admission control enforce policies properly.

### Step 8: Remove faults and recover

Verify locks/connections are released, no orphaned transactions remain, retries subside, queues drain, and service returns to the stable window. Measure time from detection to stable recovery.

## 13. Metrics and evidence to collect

| Group | Metric/evidence | Meaning |
|---|---|---|
| Logical throughput | committed operations/sec | How much business work actually completes? |
| Attempt volume | attempts per logical operation | Are retries amplifying load? |
| Correctness | invariant violations, duplicate/missing operations | Does data remain valid? |
| History | invocations/responses, versions, commit order | Is history valid under consistency model? |
| Conflict | version conflicts, serialization aborts, deadlock victims | How intense is contention? |
| Lock | wait/hold duration, owner, waiter count | How long are resources held? |
| Queue | depth, oldest age, rejected/expired work | Is work piling up? |
| Resource | threads, connections, semaphores, CPU, memory | Which resource bottlenecks? |
| Availability | successful critical requests, rejections, timeouts | Are users still being served? |
| Fairness | wait age and throughput by tenant/class | Is any group starving? |
| Recovery | first progress, queue drain, stable window | When does service recover stably? |
| Durability | acknowledged writes, recovery point, reconciliation | Is RPO met? |

Tag metrics with Run ID, operation ID, attempt ID, tenant/test class, aliased resource key, version, and timestamps. Use monotonic clocks for in-process durations and UTC timestamps to correlate events across systems.

### 13.1. Measure two separate SLIs

Never use one combined SLI to represent both correctness and continued service.

Examples:
- Correctness SLI: fraction of logical operations committing without invariant violations.
- Service SLI: fraction of valid requests completing within latency budget or receiving controlled rejections.
- Recovery SLI: elapsed time from fault removal until throughput and error rates sustain within the stable window.

Critical invariant violations may be treated as absolute fail conditions even at tiny rates.

## 14. Verifying recovery after contention

Once contention eases or faults are removed, the system must return to stable serving health.

Check:
- Locks, leases, and semaphores hold no orphaned owners.
- Aborted transactions rolled back and released resources.
- Connection pools return to normal levels.
- Queue backlogs drain at a safe pace.
- Retry rates return to baseline.
- Operations with `outcome unknown` are reconciled.
- Idempotency records persist long enough to block duplicates during retry windows.
- Replicas or projections converge per contract.
- Zero stale writers continue writing.
- Fairness and wait age return within limits.
- Critical SLIs sustain inside the stable window.

### 14.1. RTO and RPO under contention

RTO is the target duration to restore service after disruption. For contention, the endpoint should not be the very first successful request; define service restored as critical operations sustaining SLIs inside the stable window.

RPO is acceptable data loss after an incident. If a write was acknowledged as succeeded, durability contracts dictate whether it may be lost on failover. Record commit positions, acknowledged operation IDs, and reconciliation to prove compliance.

If contention only aborts uncommitted transactions, RPO may incur zero loss of acknowledged data; still check unknown outcomes, external side effects, and unpublished events.

## 15. Example: multiple requests reserving inventory

Suppose a product has 5 units remaining. Twenty concurrent requests each attempt to reserve 1 unit.

Invariants:
- Successful reservations do not exceed 5.
- Available quantity is non-negative.
- Each logical request creates at most one reservation.
- Rejected requests create zero reservations.
- After retries or message redeliveries, reservations do not duplicate.

Scenario:
1. Initialize `stock = 5`.
2. Synchronize 20 workers to begin reserving simultaneously.
3. Record operation IDs, attempt IDs, and responses.
4. Some workers succeed; others receive conflicts or insufficient stock.
5. Inject several timeouts after server commit but before client response.
6. Retry with identical logical operation IDs.
7. Reconcile reservation ledger against stock counter.

Valid outcome:
- At most 5 reservations committed cleanly.
- Retries of committed operations return original results or recognize duplicates.
- Remaining operations are rejected in a controlled manner.
- Zero locks or queues remain stuck after contention subsides.
- Independent requests for other products keep being served.

If throughput is low yet invariants hold, investigate lock scope, hot-key serialization, and queue policies. If throughput is high yet more than 5 reservations exist, the system violated correctness.

## 16. Example: contention on balance updates

Two concurrent logical transfers use the same source account. One transaction reads balance, verifies sufficient funds, and writes a debit. If check and update do not share one atomic boundary, both can observe sufficient funds and both commit.

Verify:
- Balance check and debit execute atomically.
- Ledger entries carry unique transfer IDs.
- Debits and credits balance.
- Retries never create a second debit.
- Aborted transactions leave no one-sided entries.
- After failover, acknowledged transfers persist per durability contract.
- Unrelated requests are not blocked indefinitely by a long lock-holding transaction.

A conditional update like "debit only if balance suffices" helps protect single-record invariants; multi-record ledgers still require transactions or workflow reconciliation.

## 17. Pass criteria and stop conditions

### Pass criteria

- Zero invariant violations or invalid operation histories per contract.
- Zero duplicate/missing side effects after retries, aborts, or redeliveries.
- Conflicts are returned or retried per defined semantics.
- Logical throughput and latency meet SLOs at tested contention levels.
- Queues, lock waits, and resource utilization stay bounded.
- No workload class/tenant starves past wait budgets.
- Degraded modes/admission control operate properly when capacity exhausts.
- Post-fault, transactions and resources are released.
- Backlog drains and retry rates return to stable regions.
- RTO/RPO are verified by commit history and recovery evidence.

### Stop conditions

- Any critical invariant is violated.
- Duplicate or missing side effects cannot be reconciled.
- Multiple owners/stale writers are accepted concurrently.
- Lock wait or queue age breaches safety thresholds.
- Retry amplification breaches guardrails.
- Critical SLIs cross stop thresholds.
- Faults spill beyond test resources or tenants.
- Test harness loses ability to generate load or record reliable histories.

Stop the test immediately when business data risks corruption or faults escape scope. Never keep ramping concurrency merely to record a higher throughput number.

## 18. Reading results and classifying causes

- **Correctness pass, service pass:** contention and capacity policies meet targets.
- **Correctness pass, service degraded:** lock scope, hot keys, queues, or fairness need optimization.
- **Correctness fail, service pass:** missing atomicity, idempotency, version checks, or consistency guarantees.
- **Correctness fail, service fail:** possible deadlock, resource exhaustion, recovery defect, or cascading fault.
- **High conflict rate with valid invariants:** likely hot-key load; evaluate throughput, retry cost, and admission policy.
- **Timeouts with unknown outcomes:** look up commit records before retrying.
- **Backlog fails to drain post-fault:** look for orphaned workers, unreleased locks, or retry loops.
- **Replicas fail to converge:** check replication, event loss, conflict resolution, and recovery processes.

Reports must explicitly state the contract used, load profiles, logical operation counts, attempt counts, invariant checker outputs, and stable recovery windows. Never declare an overall "pass" based solely on HTTP success rates.

## 19. Experiment specification template

~~~yaml
experiment_id: REL-CONTENTION-CORRECTNESS-009
scenario: concurrent-reservation-with-intermittent-timeout
objective: Verify data invariants and bounded service progress under contention

scope:
  environment: isolated-reliability-test
  resource: inventory-item-test-009
  consistency_contract: atomic-reservation
  run_id: REL-CONTENTION-CORRECTNESS-009-R01

initial_state:
  stock_capacity: 5
  reserved_quantity: 0
  sold_quantity: 0

workload:
  concurrent_workers: 20
  logical_operations: 20
  operation: reserve-one-unit
  start_mode: synchronized-burst
  retry_policy:
    max_attempts: 3
    backoff: exponential-with-jitter
    stable_operation_id: true

faults:
  - type: response-timeout-after-commit
    target: reservation-response-path
    duration_seconds: 10
  - type: short-database-latency
    target: test-database
    duration_seconds: 15

invariants:
  - reserved_quantity >= 0
  - sold_quantity >= 0
  - reserved_quantity + sold_quantity <= stock_capacity
  - one_reservation_per_logical_operation
  - committed_operation_is_not_lost

observations:
  - logical_operations_accepted
  - logical_operations_committed
  - attempts_per_operation
  - conflict_count
  - transaction_abort_count
  - lock_wait_p95
  - queue_oldest_age
  - critical_request_success_rate
  - p95_latency
  - invariant_violation_count
  - duplicate_side_effect_count
  - unknown_outcome_count
  - recovery_stable_window

acceptance:
  - All invariants remain valid
  - No logical operation creates duplicate reservation
  - Unknown outcomes are reconciled before retry
  - Service remains within approved latency and progress budgets
  - Other resource keys remain serviceable
  - Backlog and retry rate return to baseline after fault removal

stop_conditions:
  - Any inventory invariant is violated
  - Duplicate or missing committed operation is detected
  - Fault escapes the isolated test resource
  - Critical SLI exceeds stop threshold
  - Evidence collection becomes unreliable

recovery:
  - Remove injected faults
  - Reconcile operation IDs and reservation ledger
  - Confirm locks and connections are released
  - Drain bounded queues
  - Verify stable throughput and correctness window

evidence:
  - Operation invocation/response history
  - Database transaction and commit records
  - Conflict and retry logs
  - Invariant checker output
  - Queue, lock and resource metrics
  - UTC timeline and run manifest
~~~

Values are illustrative examples. Capacity, concurrency, latency budgets, retry counts, and stop thresholds must reflect the test environment's workload and SLOs.

## 20. Common mistakes

- **Measuring throughput only:** misses lost updates or duplicates.
- **Checking final state only:** invalid operation histories can be masked by later updates.
- **Not defining consistency contracts:** calls valid stale reads bugs or blindly accepts corrupt data.
- **Treating timeout as rollback:** the server may have committed.
- **Creating new operation IDs for retries:** deduplication fails to recognize the same logical operation.
- **Retrying infinitely on conflict:** escalates contention and hurts continued service.
- **Using overly broad locks:** correctness holds while throughput and fairness suffer.
- **Holding locks across network calls:** makes resource hold times unpredictable.
- **Testing only uniform distributions:** misses hot keys and tenant skew.
- **Testing only bursts:** misses chronic starvation or steady-state backlogs.
- **Using the same implementation as the oracle:** tests can repeat the exact same logic bug.
- **Ignoring unknown outcomes:** retries can duplicate side effects.
- **Not measuring stable recovery windows:** one initial success does not prove the service recovered.
- **Not reconciling acknowledged writes:** misses data loss after failover.
- **Skipping fairness checks:** aggregate throughput looks good while one request group makes no progress.

## 21. Checklist for testing correctness and continued service

- [ ] Invariants are defined at record, transaction, business, and history levels.
- [ ] Consistency guarantees are documented per critical operation.
- [ ] Logical operation ID, attempt ID, and idempotency key are defined.
- [ ] Distinguished committed, aborted, rejected, conflict, and unknown outcomes.
- [ ] Independent reference model/oracle exists to validate results.
- [ ] History checker matches linearizability, serializability, or eventual consistency.
- [ ] Tested uniform, hot-key, burst, skewed, and mixed workloads.
- [ ] Tested optimistic conflicts, pessimistic locks, and retry behaviors appropriately.
- [ ] Checked timeouts, cancellation, lease expiry, and fencing.
- [ ] Injected faults before/after commit and before response/ack.
- [ ] Measured logical throughput separately from attempt throughput.
- [ ] Measured lock waits, queue age, resource utilization, and fairness.
- [ ] Admission control, bounded queues, backpressure, and degraded modes have clear policies.
- [ ] Zero invariant violations, duplicate, or missing side effects.
- [ ] Post-fault, locks/connections are released and backlogs drain.
- [ ] Acknowledged writes, RPO/RTO, and stable recovery windows are verified.
- [ ] Stop conditions, Run IDs, timelines, and traceable evidence are present.

## 22. Takeaways

Contention testing must prove two distinct things: data stays accurate and service keeps making progress. Correctness is evaluated using invariants, consistency contracts, and operation histories; continued service is evaluated using logical throughput, latency, controlled rejections, fairness, and recovery capability.

Generate reproducible contention, test hot keys and retries, inject faults at commit boundaries, and reconcile history against a reference model. After removing faults, confirm transactions, locks, connections, and queues are released; acknowledged operations are neither lost nor duplicated; SLIs/SLOs return to the stable window; and RTO/RPO meet defined targets.
