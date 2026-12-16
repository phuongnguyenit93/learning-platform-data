# Deadlock, Livelock, and Starvation

A system can still have running processes, threads, and nodes yet fail to complete work. A group of threads may wait on one another indefinitely; multiple workers may continuously yield, retry, or change state without anyone getting closer to a result; a request may repeatedly be bypassed by other requests and never receive resources. These three situations are **deadlock**, **livelock**, and **starvation** respectively.

All three degrade forward progress, though their mechanisms and mitigations differ. Deadlock is a wait cycle that cannot resolve itself; livelock is an active system continuously performing actions that yield no useful progress; starvation is a task delayed indefinitely or excessively because resources are repeatedly awarded to other work. Monitoring CPU or process liveness alone can miss all three failure modes.

In reliability testing, you must prove that critical operations continue completing under concurrent load, contention, timeouts, retries, and dependency failures. This lesson belongs to the **Concurrency and Contention** chapter of the **Reliability Testing** module, focusing on **Deadlock, Livelock, and Starvation**. The objective is to identify conditions causing stalls, measure progress and fairness, design controlled fault injection, and verify that the system releases resources and recovers in line with SLI/SLO and RTO/RPO targets.

## 1. Three forms of lost progress

### 1.1. Deadlock

Deadlock occurs when two or more processes hold resources needed by other processes while waiting for resources held by the other side. The participants form a wait cycle; none can proceed without external intervention or a deadlock detection and breaking mechanism.

Example:
- Thread A holds lock L1 and waits for L2.
- Thread B holds lock L2 and waits for L1.
- A cannot acquire L2 because B holds it.
- B cannot acquire L1 because A holds it.

Both threads are waiting. CPU may be low, queues may still hold work, and health endpoints may still respond, yet any function requiring both locks cannot complete.

### 1.2. Livelock

Livelock occurs when components remain active and change state, yet their actions continuously block one another from making progress. Unlike deadlock, the system is not idle: threads may release locks, retry, switch paths, or back off; however, no useful work finishes.

For example, two workers both detect a conflict, both release their resources to yield to the other, and then both retry at the exact same moment. The yield-and-retry cycle repeats continuously. CPU may be high and logs full of activity, while throughput of important operations stays near zero.

### 1.3. Starvation

Starvation occurs when a job is not allocated resources or scheduled within the required time because other jobs continually take precedence. A starved job may remain runnable or queued yet fail to receive enough CPU, locks, connections, worker slots, or quota to finish.

For example, a low-priority request repeatedly sits behind high-priority requests. The system processes thousands of other requests, while that request waits endlessly. This is a fairness and scheduling problem, not necessarily a deadlock.

### 1.4. Quick comparison

| Property | Deadlock | Livelock | Starvation |
|---|---|---|---|
| Do components stay active? | Participants are typically blocked/waiting | Yes, continuously changing state | Rest of the system makes progress |
| Does the affected work complete? | No, unless the cycle is broken | No, or very little | Specific work is delayed indefinitely |
| CPU | Can be low | Can be high | Can be normal or high |
| Core symptom | Resource wait cycle | Repeated activity with no progress | Lack of opportunity to acquire resources |
| Scope | Usually involves a resource group and waiters | Usually involves coordination/retries | Can affect a priority class or single request |
| Primary mitigation | Break wait cycle, timeouts, detection/recovery | Randomization, backoff, coordination | Fair scheduling, aging, quotas, wait bounds |

A system can experience multiple forms at once. For instance, a deadlock in one transaction group can force other transactions to wait and starve; automatic retries after deadlocks can create livelock at the application layer.

## 2. Deadlock and the four Coffman conditions

Classical deadlock can occur when four conditions hold simultaneously:

1. **Mutual exclusion:** a resource cannot be used simultaneously by multiple parties in the requested mode.
2. **Hold and wait:** a party holds at least one resource while waiting for another resource.
3. **No preemption:** resources cannot be safely forcibly reclaimed; the holder must release voluntarily.
4. **Circular wait:** a wait cycle exists where each party waits for a resource held by the next.

These four are commonly known as the Coffman conditions. To prevent deadlock, a design can eliminate at least one condition. In practice, the right approach depends on resource semantics and synchronization overhead.

### 2.1. Mutual exclusion

Locks, mutexes, row locks, file locks, or exclusive leases ensure only one party accesses a resource at a time. When a resource truly requires exclusivity, mutual exclusion is hard to eliminate.

Lock scope can be narrowed by:
- Splitting resources or narrowing lock granularity.
- Using immutable data or copy-on-write.
- Using atomic operations instead of broad locks.
- Locking only the state that requires protection.
- Separating reads and writes when semantics permit.

Never remove mutual exclusion if doing so corrupts data invariants.

### 2.2. Hold and wait

A thread holding lock A while waiting for lock B satisfies hold-and-wait. Risk can be reduced by:
- Acquiring all required resources before starting, if feasible.
- Never holding locks during network calls or waiting for user input.
- Releasing resources before waiting on dependencies.
- Using short transactions and clear commit boundaries.
- Separating lock-free computation from critical sections.

This may reduce concurrency or require workflow redesign. Measure trade-offs rather than applying rules mechanically.

### 2.3. No preemption

Some resources cannot be reclaimed mid-operation without corrupting state. However, timeouts, cancellation, or transaction aborts can compel holders to release voluntarily.

Examples:
- A database can choose one transaction as a deadlock victim and roll it back.
- A lock can use lease expiry, though fencing is needed so the old owner stops writing.
- A request can be cancelled when its deadline expires, provided cancellation propagates to the operation holding the resource.

Reclaiming locks solely by deleting keys or expiring leases without fencing can leave two owners believing they both hold rights.

### 2.4. Circular wait

A common way to prevent circular wait is enforcing a global lock acquisition order. If every code path always acquires L1 before L2 before L3, no wait cycle can form in reverse order among those locks.

Example:
- Define order: account lock before inventory lock.
- Every transaction must follow that order.
- Any code path needing multiple locks sorts them into the same order.
- Any new lock must be placed in the global order and all callers reviewed.

Lock ordering should be documented as a verifiable convention. One exceptional code branch acquiring locks in reverse order can still create a deadlock.

## 3. Wait-for graphs and reading wait cycles

A wait-for graph represents waiting relationships among transactions or threads. Each node is an execution unit; an edge `A → B` means A is waiting for a resource held by B.

If the graph contains a cycle, a deadlock may exist in the corresponding lock model. Example:

~~~text
Transaction A holds Lock-1, waits for Lock-2
Transaction B holds Lock-2, waits for Lock-1

A -> B
B -> A

Cycle: A -> B -> A
~~~

With many transactions, cycles can span more than two nodes. You must know precisely what edges represent: lock ownership, resource waits, dependency waits, or lease ownership. A graph lacking resource and mode details can lead to false conclusions.

### 3.1. Wait-for graphs in databases

Databases can track lock owners and waiters. When detecting a cycle, the engine can select a transaction as a victim, roll it back, and let the remaining transaction proceed.

Collect:
- Transaction IDs and session IDs.
- Locked resource/table/row/index.
- Lock mode and wait mode.
- Transaction age.
- Executing query or statement.
- Deadlock graph provided by the database.
- Selected victim and rollback outcome.
- Application-layer retries.

The deadlock victim is not necessarily the newest transaction in every database. Selection depends on the engine, rollback cost, and configuration.

### 3.2. Wait-for graphs in processes

Inside an application, thread dumps or lock monitors can reveal:
- Which thread holds which monitor/mutex.
- Which threads are waiting on locks.
- Stack traces at wait points.
- Owner threads and waiter threads.
- How long threads have been blocked.
- Relationships between locks and call stacks.

A single point-in-time thread dump is just a snapshot. To confirm deadlock, capture multiple snapshots over time or use a runtime deadlock detector if the platform supports it.

## 4. Deadlocks in multithreaded applications

### 4.1. Example of two locks acquired in reverse order

~~~java
// Thread A
synchronized (accountLock) {
    synchronized (inventoryLock) {
        updateOrder();
    }
}

// Thread B
synchronized (inventoryLock) {
    synchronized (accountLock) {
        updateInventory();
    }
}
~~~

If Thread A holds `accountLock` and Thread B holds `inventoryLock`, each waits on the other's lock. Neither reaches its update.

A common fix is unifying lock acquisition order:

~~~java
// Both paths acquire accountLock before inventoryLock.
synchronized (accountLock) {
    synchronized (inventoryLock) {
        performUpdate();
    }
}
~~~

This example illustrates ordering only. In real code, inspect all callers, nested calls, callbacks, and indirectly acquired locks.

### 4.2. Locks in callbacks and re-entrancy

A callback can re-enter code that acquires the same lock or another lock. If a lock is non-reentrant or a callback calls into a component with a different lock order, deadlocks can emerge even when each function looks safe in isolation.

Review:
- Are callbacks invoked while holding locks or after releasing them?
- Do listeners call back into the event-emitting object?
- Are locks held across future/promise awaits?
- Is there synchronization between an event loop and a thread pool?
- Do two code paths lock the same objects in opposite orders?

Avoid calling external code while holding locks whenever possible, because execution time and lock ordering inside callbacks are difficult to control.

### 4.3. Deadlocks from waiting on futures or executors

A frequent bug occurs when tasks run on a bounded executor, submit subtasks to the same executor, and block waiting for results. If every worker does this, subtasks have no workers available to run.

Example:
- Pool has 4 workers.
- 4 parent tasks occupy all 4 workers.
- Each parent submits a child task to the same pool and calls wait.
- 4 child tasks sit in the queue, unable to start.
- 4 parent tasks wait forever.

This is structural executor thread starvation/deadlock. Mitigations include avoiding blocking waits, using async composition, separating executors, guaranteeing capacity, or designing tasks not to occupy workers while awaiting child tasks.

## 5. Deadlocks in databases and transactions

Transactions can hold locks across multiple rows or tables. Two transactions updating the same resource set in different orders can deadlock.

Example:
- Transaction A locks customer row then waits for account row.
- Transaction B locks account row then waits for customer row.

Both transactions hold a lock needed by the other. The database may detect the cycle and roll back one transaction.

Factors making deadlocks more likely:
- Long transactions.
- Updating multiple tables in varying orders.
- Indexes or foreign keys creating implicit locks.
- Range-scan queries or predicate locks.
- Large batch updates.
- Isolation levels and access patterns.
- Concurrent jobs operating on the same data.
- Retrying entire transactions without jitter.

Mitigations:
- Standardize row/table update order.
- Keep transactions short.
- Use appropriate indexes to narrow scan/lock scope.
- Avoid network or user-input waits inside transactions.
- Chunk batches sorted by key order.
- Retry deadlock victims with limits and backoff.
- Use idempotency to protect external side effects.

Never lower isolation levels solely to eliminate deadlocks if doing so breaks required consistency. Define data invariants before changing isolation.

## 6. Distributed deadlocks and dependency cycles

Deadlocks are not limited to mutexes inside a single process. Services can form wait cycles across the network.

Example:
- Service A holds a reservation and waits for Service B to confirm.
- Service B holds another resource and calls back into Service A.
- Each service waits for the other's response without releasing the resource it already holds.

Another pattern occurs when two workflows hold leases or semaphores across different services in reverse order. Network timeouts do not automatically break deadlocks if the server keeps holding resources after the client gives up.

Check:
- Distributed lock or lease owners.
- Request/response dependency graphs.
- Transactions holding resources across RPCs.
- Timeout propagation and cancellation.
- Saga/workflow states.
- Fencing tokens and lease expiry.
- Orphaned operations after client disconnect.

Designs are generally safer when they avoid holding exclusive resources across long network calls. When multi-service coordination is required, use workflow state, TTL-bounded reservations, idempotency, and explicit compensation.

## 7. Livelock: continuous activity with no progress

Livelock commonly appears when components react to each other under the same policy. Each side tries to yield or retry to avoid conflict, yet synchronized actions cause the conflict to recur.

Example:
- Workers A and B both see the lock is busy.
- Both release resources and wait a fixed duration.
- Both wake up simultaneously and contend for the lock.
- One yields again, and the other yields by the same policy.
- The cycle repeats.

Livelock can cause high CPU, heavy logging, excessive retries, and network traffic while throughput stays low.

### 7.1. Common causes

- Immediate retries or identical fixed backoff.
- Two clients synchronized on the same timer.
- Contention algorithms lacking randomization.
- Two workers repeatedly rolling back and retrying in the same order.
- Circuit breakers or leader elections oscillating against each other.
- Lock acquisition policies causing all parties to yield simultaneously.
- Optimistic concurrency conflicts retried immediately without jitter.

### 7.2. Backoff and jitter

Backoff increases wait time between attempts. Jitter adds randomness so clients do not re-synchronize.

Bounded exponential backoff example:

~~~python
import random

def retry_delay(attempt, base_seconds=0.05, cap_seconds=2.0):
    exponential = min(cap_seconds, base_seconds * (2 ** attempt))
    return random.uniform(0, exponential)
~~~

This is a simple example. In production systems, retries must have:
- Attempt limits.
- Overall deadline.
- Retry budget.
- Classification of retryable errors.
- Idempotency for side effects.
- Metrics per logical operation and attempt.
- Circuit breakers or load shedding when dependencies degrade.

Backoff does not solve every livelock. If two sides keep incompatible states or the protocol lacks a coordinator, the coordination algorithm itself must change.

### 7.3. Randomization and tie-breaking

If two nodes always pick the same action on conflict, they can repeat the same outcome. Randomized delays, deterministic tie-breakers by node ID, or an authoritative coordinator can break symmetry.

In leader election, randomized election timeouts reduce the likelihood of multiple candidates contending simultaneously. However, quorum, terms/epochs, and fencing must still be preserved; random delays do not replace consensus.

## 8. Starvation: a task never gets enough resources

Starvation can happen even when overall system throughput is good. One request class can complete quickly while another class starves due to priority, locks, or resource pools.

Examples:
- High-priority threads are continually picked by the scheduler; low-priority threads never run.
- Short requests continually jump ahead of long requests in a queue.
- A worker continuously drains new messages without fairness across partitions.
- A long transaction repeatedly becomes the victim of shorter transactions.
- One tenant consumes nearly the entire connection pool.
- Continuous reader preference prevents writers from acquiring locks.

### 8.1. Starvation from priority scheduling

Priority scheduling protects latency for critical work, yet if high-priority work keeps arriving, low-priority work may never run.

Mitigations:
- Aging: gradually increasing priority with wait time.
- Weighted fair queueing.
- Resource share caps per class.
- Deadline-aware scheduling.
- Admission control by tenant or workload class.
- Reserving a share of workers/connections for essential background work.

Check both fairness and SLOs. Strict equality is not always the goal; however, low-priority work needs bounded wait limits or an explicit drop/expiry policy.

### 8.2. Starvation from locks

An unfair lock can repeatedly grant access to newly arriving threads while older waiters wait forever. A writer can starve if readers are continuously favored.

Options:
- Fair locks or FIFO queue locks.
- Reader-writer locks with policies preventing writer starvation.
- Bounded lock hold durations.
- Shrinking critical sections.
- Monitoring wait age and bypass counts.
- Designing read/write paths to match workload ratios.

Fair locks can reduce throughput or raise contention; measure on realistic workloads.

### 8.3. Starvation from connection pools and tenant contention

If one request group holds connections long or consumes concurrency limits, other tenants can wait excessively. The overall pool may not even appear full at all times, yet one group hogs shared slots.

Approaches:
- Separate pools or semaphores per dependency/workload class.
- Per-tenant concurrency limits.
- Fair queues.
- Request deadlines and expiry.
- Connection hold duration limits.
- Admission control when a group exceeds quota.

Do not inspect only aggregate pool utilization; break down by tenant, endpoint, and class.

## 9. Distinguishing starvation from legitimately slow operations

A slow job is not necessarily starved. A transaction may perform heavy computation and require time; a queue message may carry a heavy payload. Starvation is a lack of opportunity to receive resources or progress because of policy/contenders.

To distinguish them, track:
- Wait time before resource allocation.
- Execution time after allocation.
- How many times the task was overtaken by other work.
- Priority and scheduling decisions.
- Whether resources were granted to other classes during the same interval.
- Whether the task progresses once allocated or waits on another dependency.

If wait time increases while execution time stays stable, scheduling/queue contention is likely. If execution time increases, dependencies or the task itself may be slow. If both rise, multiple causes may exist.

## 10. Timeouts, cancellation, and resource recovery

Timeouts cap waiting time but do not automatically release resources. When a caller times out, the server-side operation may keep running, holding locks, connections, or workers.

Verify:
- Are deadlines propagated to lower layers?
- Are queries cancelled when requests expire?
- Is cancellation acknowledged or merely signaled?
- Do transactions roll back and release locks?
- Are connections returned to the pool?
- Do workers drop expired tasks from queues?
- Do retries start before old attempts finish?
- Are operations orphaned after client disconnect?

A system may appear timed out to the client while still holding server-side resources. This can turn a brief overload into prolonged starvation or deadlock.

### 10.1. Deadlines instead of independent timeouts

A logical request should carry an overall deadline. Each layer uses the remaining time rather than granting a fresh full timeout on every call.

~~~text
deadline = monotonic_now() + request_budget

before_each_wait:
    remaining = deadline - monotonic_now()
    if remaining <= 0:
        cancel_or_abort_operation()
    else:
        wait_for_resource(timeout = remaining)
~~~

Monotonic clocks are suited for measuring elapsed time and computing deadlines within the same process. Do not subtract wall-clock timestamps for durations because system clocks can jump.

## 11. Detecting and resolving deadlocks

### 11.1. Detection

Deadlocks can be detected using:
- Runtime deadlock detectors.
- Thread dumps and lock ownership.
- Database deadlock graphs.
- Wait-for graphs.
- Lock wait timeouts.
- Transaction age and blocked session monitoring.
- Distributed tracing to expose call cycles.
- Alerts when progress rate drops to zero while queues still have work.

Timeouts are helpful signals but do not prove deadlock. A slow dependency can also trigger wait timeouts. Combine wait-for graphs/ownership with progress evidence.

### 11.2. Recovery

Options:
- Abort one transaction and safely retry.
- Cancel a task and release locks.
- Restart a stuck worker if state is recoverable.
- Reclaim leases via protocol and fencing.
- Split or fix lock ordering.
- Compensate side effects already committed in external systems.

Victim selection should consider rollback cost, priority, elapsed runtime, and side effects. Do not kill processes arbitrarily if state is unsaved or split-brain could occur.

### 11.3. Deadlock victims and retries

If a database selects a transaction as a victim, the application can retry. However, retrying every victim immediately can induce livelock: transactions contend on the same resources and repeat the same sequence.

Retries should have:
- Attempt limits.
- Backoff and jitter.
- Overall deadline.
- Idempotency.
- Separate classification of deadlock errors.
- Metrics by transaction ID and attempt.

## 12. Detecting and resolving livelock

Signs of livelock:
- High CPU or network activity paired with low useful throughput.
- Abnormal spikes in retries, rollbacks, or lock releases.
- Same logical operation repeating the same state.
- Two or more nodes alternating yielding to each other.
- Rapid state transitions with no completions.
- Circuit breakers, elections, or routes flapping continuously.

Resolutions:
- Add jitter or randomized tie-breakers.
- Cap retries and enforce deadlines.
- Introduce a coordinator or progress token.
- Vary backoff by identity.
- Desynchronize timers.
- Separate transient errors from non-retryable errors.
- Place progress metrics and circuit breakers at proper boundaries.

Do not increase delays indefinitely. Excessive backoff can turn livelock into starvation or cause RTO to exceed targets.

## 13. Detecting and resolving starvation

Monitor wait age by request class, tenant, priority, lock, and resource pool. If one group's wait age grows continuously while other groups continue being served, investigate fairness.

Mitigations:
- Aging to boost priority with wait time.
- Fair queues or weighted scheduling.
- Minimum guaranteed quotas for essential work classes.
- Per-tenant isolation.
- Caps on critical-section duration.
- Adjusting reader/writer preference.
- Bounded queues and expiry policies.
- Admission control to prevent one class from monopolizing capacity.

Define explicit behavior when work expires: serve, reject, drop, move to a separate queue, or return an error. Never leave work waiting infinitely without metrics or policy.

## 14. Designing reliability tests

A test should begin with a measurable hypothesis, for example:

"When concurrent requests update two resources in different orders, the system does not produce sustained deadlocks; if the database aborts a transaction, retries are bounded and do not create duplicate side effects; every eligible request has bounded wait time."

Define upfront:
- Critical journeys and operation IDs.
- Contended resources: locks, rows, connections, workers, queues, or leases.
- Worker count and concurrency.
- Workload mix and arrival rate.
- Timeouts/deadlines, retry policy, and lock policy.
- Data invariants.
- SLIs/SLOs and stop conditions.
- Run ID, trace ID, and evidence sources.

Keep the load generator independent from the system under test. If the generator starves or overloads, issued request counts and throughput results become untrustworthy.

## 15. Fault injection scenarios for deadlocks

| Scenario | How to induce in test environment | What to verify |
|---|---|---|
| Two locks in reverse order | Two workers acquire the same two locks in opposite order | Detector spots cycle; no infinite hang |
| Transaction row-lock cycle | Two transactions update two rows in opposite order | Database picks victim; remaining transaction completes |
| Long transaction | Hold a transaction/lock long in a controlled way | Wait times, timeouts, and cancellation work |
| Executor self-wait | Parent task blocks waiting on child task in same bounded pool | Detects worker starvation/deadlock |
| Distributed lease cycle | Two workflows hold leases in reverse order | Timeouts/fencing break cycle safely |
| Cancellation failure | Caller times out while underlying operation keeps holding lock | Resource is released or orphan alert triggers |
| Retry after deadlock | Create repeated contention across multiple transactions | Backoff/jitter prevents synchronized retries |

Induce intentional deadlocks only in isolated environments using test resources and clear stop timeouts. Never hold production locks or shared data to reproduce bugs.

## 16. Fault injection scenarios for livelock

| Scenario | How to induce in test environment | What to verify |
|---|---|---|
| Two workers yielding | Synchronize two workers to release/retry together | Jitter or tie-break yields forward progress |
| Synchronized retries | Multiple clients time out and retry on the same schedule | Backoff/jitter spreads attempts |
| Optimistic conflict loop | Multiple writers update the same version | Conflicts stay bounded and commits eventually succeed |
| Circuit breaker oscillation | Dependency alternates success and failure | Half-open and retry policies avoid looping |
| Repeated leader election | Heartbeat jitter around election timeout | Quorum and election policies stabilize |
| Lock reacquisition race | Waiter repeatedly loses lock to newcomers | Fairness or aging prevents zero progress |

Livelock must be measured by progress, not merely activity counts. A system with many retries that still achieves completions may be degraded rather than livelocked.

## 17. Fault injection scenarios for starvation

| Scenario | How to induce in test environment | What to verify |
|---|---|---|
| Priority starvation | Sustain high-priority stream alongside low-priority work | Aging or quotas let low-priority work progress |
| Reader-writer contention | Continuously add readers while a writer waits | Writer acquires lock within bounds |
| Tenant monopolization | One tenant generates high concurrency | Per-tenant quotas protect other tenants |
| Queue head-of-line blocking | Place long tasks ahead of short tasks | Queue policy and deadlines behave as designed |
| Connection pool contention | One workload holds connections long | Other groups still retain adequate capacity |
| CPU scheduling pressure | Spawn continuous high-priority runnable threads | Critical workers do not starve outside SLOs |
| Consumer partition skew | One partition receives significantly higher load | Fair assignment and lag alerts detect skew |

Scenarios should define fairness targets per workload. Not every request must have identical latency; the requirement is that important groups do not starve beyond accepted bounds.

## 18. Metrics and evidence to collect

| Group | Metric/evidence | Meaning |
|---|---|---|
| Progress | completed operations/sec, progress per logical operation | Is work actually completing? |
| Lock | lock wait time, hold time, owner, waiter count | Who holds and who waits on resources? |
| Deadlock | deadlock count, cycle graph, victim count | Are wait cycles confirmed? |
| Thread | blocked/waiting/runnable count, thread dumps | Where are workers stuck? |
| Executor | active workers, queue depth, task age, rejections | Is there worker starvation or queue backlog? |
| Database | transaction age, lock wait, deadlock graph, rollbacks | Which transactions cause contention? |
| Retry | attempts/logical operation, retry reason, backoff delay | Is there livelock or a retry storm? |
| Fairness | wait age p50/p95/p99/max by class/tenant | Is any group starving? |
| Resource | connection utilization, CPU, memory, semaphore permits | Which resource limits progress? |
| Cancellation | cancel requested/acknowledged, orphan task count | Do timeouts actually free resources? |
| Business | success rate, duplicate/missing side effects | Does recovery preserve business correctness? |
| Recovery | first progress, last fault, stable window, RTO | When does service recover stably? |

Record UTC timestamps, Run ID, operation ID, thread/transaction ID, resource ID, owner/waiter, and version. For durations within the same process, use a monotonic clock. Never compare monotonic timestamps directly across different hosts.

### 18.1. Measuring fairness

A straightforward measure is maximum or p99 wait time per group. You can supplement this with the number of times a task is overtaken by later arrivals.

Fairness metrics such as Jain's fairness index can be used when non-negative throughput/share values exist:

\[
J(x_1,\ldots,x_n)=\frac{(\sum_i x_i)^2}{n\sum_i x_i^2}
\]

Values close to 1 indicate relatively even allocation across compared groups. This index does not replace SLOs: an even allocation can still be too slow for everyone, and desired fairness may differ across priority classes.

## 19. Pass criteria and stop conditions

### Pass criteria

- No undetected deadlocks exceed the detection budget.
- Deadlock victims roll back and release locks within bounds.
- Remaining transactions or operations continue to completion.
- Retries are bounded, use backoff, and create no duplicate side effects.
- Livelock scenarios resume useful progress within target time.
- No request class or tenant starves beyond its wait-time budget.
- Locks, connections, workers, and queues are released after cancellation.
- Data invariants hold after aborts, retries, and recovery.
- Critical SLIs/SLOs are met or degraded modes operate properly.
- After fault removal, throughput, queue age, and wait times return to the stable window.
- RTO/RPO are measured from evidence and fall within approved targets.

### Stop conditions

- Deadlocks spill outside test resources.
- Transactions or side effects cannot be reconciled.
- Data invariants are violated.
- Wait age exceeds safety thresholds.
- Retry amplification or CPU/network activity exceeds guardrails.
- Critical SLIs breach stop thresholds.
- Cancellation fails to release resources and the fault cannot be safely removed.
- The test harness loses the ability to generate load or collect reliable evidence.

Stop the experiment before issues spread out of scope. Do not wait until every worker or pool is locked up.

## 20. Example: deadlock in money transfers

A money transfer workflow updates two accounts. Transaction A transfers from account 10 to account 20; Transaction B transfers from account 20 to account 10.

If each transaction locks the source account first:
- A locks account 10.
- B locks account 20.
- A waits for account 20.
- B waits for account 10.

The database may detect the deadlock and roll back one transaction. However, the application must verify:
- The rolled-back transaction leaves no partial debit.
- The remaining transaction completes.
- Retries do not duplicate the transfer.
- The idempotency key is bound to the logical transfer.
- Ledger debits/credits balance.
- Final balances match the commit order.

One way to prevent circular wait is always locking accounts in ascending ID order, regardless of transfer direction. Both transactions will acquire the lock on account 10 first and account 20 second.

## 21. Example: livelock from optimistic concurrency

Two workers simultaneously read record version 12. Both compute updates and attempt writes conditioned on version still being 12. Worker A writes successfully, advancing version to 13; worker B receives a conflict. If B re-reads immediately, A may also have read the new version and tried writing at the same time. Both workers repeatedly conflict in a synchronized cadence.

Mitigations:
- Exponential backoff with jitter.
- Bounded retries and deadlines.
- Partitioning ownership by key when appropriate.
- Using a serial queue for high-contention keys.
- Measuring conflict rate alongside successful commit rate.
- Never retrying non-idempotent operations when the previous outcome is unknown.

The metric to track is completed logical operations, not the number of compare-and-set attempts made.

## 22. Example: writer starvation

A system uses a reader-writer lock with reader preference. Under continuous read traffic, a writer may never acquire the lock because new readers keep arriving.

Test scenario:
1. Maintain a continuous stream of readers.
2. Enqueue a writer.
3. Keep issuing new readers during the observation window.
4. Measure writer wait age and how many readers are granted the lock after the writer started waiting.
5. Verify that a fairness policy or writer preference bounds wait time.
6. After load stops, verify the writer completes with zero data loss.

Do not assume writer preference is always better than reader preference. If writers arrive continuously, readers may starve. Choose policies based on workload and per-class wait limits.

## 23. Experiment specification template

~~~yaml
experiment_id: REL-CONCURRENCY-004
scenario: deadlock-livelock-starvation-under-contention
objective: Verify bounded waiting and forward progress under concurrent resource contention

scope:
  environment: isolated-reliability-test
  workload: account-transfer-and-background-jobs
  resource_set: test-accounts-and-test-locks
  run_id: REL-CONCURRENCY-004-R01

workload:
  concurrent_workers: 32
  logical_operations_per_second: 120
  operation_mix:
    - transfer
    - read-balance
    - background-reconcile
  duration_minutes: 15

contention:
  lock_order_variants: enabled
  hot_key_ratio: 0.20
  reader_writer_mix: 0.80
  queue_capacity: 500

faults:
  - type: controlled-lock-hold
    target: test-lock-set
    duration_seconds: 3
  - type: retry-conflict
    target: optimistic-update-path
    backoff: exponential-with-jitter

observations:
  - completed_logical_operations
  - lock_wait_p95
  - lock_wait_max
  - deadlock_cycle_count
  - deadlock_victim_count
  - blocked_thread_count
  - executor_queue_age
  - retry_attempts_per_operation
  - optimistic_conflict_rate
  - fairness_by_workload_class
  - duplicate_transfer_count
  - ledger_invariant_violations
  - recovery_stable_window

acceptance:
  - No unresolved deadlock remains after the detection budget
  - Aborted transactions release all held resources
  - Retry does not duplicate a logical transfer
  - Every eligible workload class progresses within its wait budget
  - Useful throughput recovers after fault removal
  - Ledger invariants remain valid
  - Critical SLI and recovery targets are met

stop_conditions:
  - Any ledger invariant is violated
  - Deadlock escapes the test resource set
  - Wait age exceeds the safety limit
  - Retry or CPU guardrail is exceeded
  - Fault cannot be removed safely

recovery:
  - Stop fault injection
  - Abort or resolve test transactions
  - Verify lock and connection release
  - Reconcile logical operation IDs
  - Confirm queue drain and stable progress window

evidence:
  - Thread dumps and lock ownership
  - Database deadlock graph
  - Transaction and retry logs
  - Queue and fairness metrics
  - Ledger reconciliation
  - UTC event timeline and run manifest
~~~

Values are illustrative examples. Concurrency, arrival rate, lock duration, queue capacity, wait budgets, and stop thresholds must be grounded in the test environment's capacity and SLOs.

## 24. Common mistakes

- **Monitoring CPU only:** deadlocks can happen at low CPU; starvation can be masked by aggregate throughput.
- **Treating every timeout as a deadlock:** slow dependencies also cause timeouts.
- **Capturing only one thread dump:** a single snapshot does not always prove a persistent wait cycle.
- **Retrying immediately after deadlock:** transactions can contend on the same resources and repeat the conflict.
- **Fixed backoff without jitter:** multiple workers stay synchronized and induce livelock.
- **Increasing worker pools to fix deadlocks:** can increase waiters and resource pressure.
- **Not standardizing lock order:** a new code path can reintroduce circular wait.
- **Holding locks across network calls:** makes hold times unpredictable and raises dependency cycles.
- **Timing out without cancelling:** operations keep holding locks, connections, or workers.
- **Using unfair locks without measuring wait age:** a group may silently starve.
- **Looking only at average throughput:** one tenant or priority class may make zero progress.
- **Using a fairness index alone:** even distribution does not ensure latencies meet SLOs.
- **Killing processes to break deadlocks without checking state:** can leave unknown side effects or partial data.
- **Not reconciling after retries:** operations may complete twice even though only one response was received.

## 25. Deadlock, livelock, and starvation test checklist

- [ ] Identified all contendable resources: locks, rows, connections, workers, queues, leases, or quotas.
- [ ] Identified logical operations, data invariants, and failure domains.
- [ ] Reviewed the four Coffman conditions and lock acquisition ordering.
- [ ] Able to capture wait-for graphs, thread dumps, or database deadlock graphs.
- [ ] Checked transaction age, lock hold time, and wait time.
- [ ] Retries have limits, deadlines, backoff, jitter, and idempotency.
- [ ] Progress metrics exist to distinguish activity from useful completions.
- [ ] Fairness/wait-age metrics exist per tenant, priority, and workload class.
- [ ] Cancellation propagates to resource-holding layers and is verified.
- [ ] Tested lock-order inversion, executor self-wait, and transaction cycles.
- [ ] Tested synchronized retries, optimistic conflicts, and coordinated yielding.
- [ ] Tested priority, reader-writer, and tenant starvation.
- [ ] Stop conditions and isolated fault scope are defined.
- [ ] Zero duplicate/missing side effects or invariant violations.
- [ ] Queues, locks, connections, and workers return to steady state after faults.
- [ ] SLIs/SLOs, RTO/RPO, and stable recovery windows are verified.
- [ ] Evidence includes Run ID, operation IDs, owners/waiters, timestamps, and related traces.

## 26. Takeaways

Deadlock is a resource wait cycle preventing participants from proceeding; livelock is repeated activity generating no forward progress; starvation is work failing to receive resource opportunities within required limits. These can arise in threads, database transactions, executors, queues, leases, and distributed communication.

Inspect lock ordering and the four Coffman conditions, use wait-for graphs to confirm deadlocks, use progress metrics to spot livelock, and use wait-age/fairness metrics to uncover starvation. Timeouts must pair with cancellation; retries need deadlines, backoff, jitter, and idempotency. Declare the system recovered only when logical operations continue completing, resources are released, data invariants hold, and critical work groups meet SLIs/SLOs alongside RTO/RPO targets.
