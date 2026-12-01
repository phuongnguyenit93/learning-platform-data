# Starvation, Livelock, and Fairness

In a database system with many concurrent transactions, a transaction may have to wait for locks, get aborted and re-run, or repeatedly lose the opportunity to use a contended resource. Not every such situation is a deadlock. Sometimes the system keeps processing plenty of other transactions while one specific transaction almost never completes; other times transactions continuously react to one another without making useful progress.

Three concepts must be distinguished:

- **Starvation:** a transaction or request is repeatedly denied a needed resource while other transactions continue making progress.
- **Livelock:** transactions or processes remain active—repeatedly yielding, aborting, retrying, or changing state to avoid conflicts—yet complete no useful work.
- **Fairness:** a policy for distributing resource access opportunities among requests, aimed at preventing any transaction from being starved or subjected to prolonged disadvantage.

These phenomena relate to lock queues, priority policies, deadlock recovery, optimistic concurrency control, and how applications retry transactions. A high-throughput system can still be unfair if certain transactions wait indefinitely. Conversely, a strictly fair policy can lower throughput by enforcing rigid queue ordering.

## 1. What Is Starvation?

Starvation occurs when a request is repeatedly delayed or bypassed by other requests, leaving the transaction unable to finish within a finite time. Meanwhile, the system remains active and other transactions continue being processed.

For example, T1 needs an exclusive lock X on resource A. Many read transactions keep arriving and acquiring shared locks S. If the lock manager lets new S requests jump ahead of the waiting X request, T1 may wait forever because there is always a new reader holding S on A.

```text
Resource A

Currently held:
  T2: S(A)

Queue:
  T1: X(A)  [waiting earlier]
  T3: S(A)  [allowed to bypass T1]
  T4: S(A)  [allowed to bypass T1]
  T5: S(A)  [allowed to bypass T1]
  ...
```

Each new reader may hold S only briefly, yet if the stream of readers is continuous, T1 never sees a moment with zero S locks to acquire X. The system completes many read queries; only T1 is starved.

Starvation differs from a transaction waiting long because the lock-holding transaction runs too long. A long wait may simply be temporary blocking. Starvation refers to scheduling policies or contention patterns that continually deny a request the opportunity to progress.

## 2. Distinguishing Blocking, Deadlock, and Starvation

All three phenomena can prevent a transaction from finishing immediately, but their structures and remedies differ.

| Phenomenon | Mechanism | Does the System Progress? | Common Remedies |
|---|---|---|---|
| Blocking | A transaction waits for a lock held by another transaction in a conflicting mode | Potentially yes; the lock holder can commit and release | Find blocker, shorten transactions, reduce lock contention |
| Deadlock | A group of transactions forms a mutual wait cycle | Transactions in the cycle cannot resolve on their own | Detect cycle, pick victim, roll back, and retry |
| Starvation | A request is continually delayed or bypassed | Other transactions continue making progress | Fairness policies, aging, queue-bypass limits, priority tuning |

Simple blocking example:

```text
T1 holds X(A)
T2 needs S(A), so it waits for T1
T1 COMMITs and releases X(A)
T2 receives S(A) and proceeds
```

Deadlock example:

```text
T1 holds X(A), waits for X(B)
T2 holds X(B), waits for X(A)

T1 -> T2 -> T1
```

Starvation example:

```text
T1 waits for X(A)
T2, T3, T4, ... continuously acquire S(A)
Readers finish, yet a new reader always arrives before T1 gets X(A)
```

A transaction can experience blocking without starvation; if it eventually gets the lock, the request made progress. A transaction can suffer starvation even without a deadlock, since no wait cycle exists. Deadlock detection does not automatically solve all forms of starvation.

## 3. Common Causes of Starvation

### 3.1. Reader-Preference or Writer-Preference Policies

If a system favors readers, writers can starve when read queries arrive continuously. If a system favors writers, readers can starve when the writer queue always has new arrivals.

No single priority policy fits every workload. The system must balance read latency, write latency, throughput, and desired fairness.

### 3.2. New Requests Continuously Bypassing Older Requests

Some lock managers allow new compatible requests to be granted immediately even when an incompatible request is waiting ahead. This can boost throughput because resources do not sit idle. Yet if new requests keep arriving, older requests can starve.

For example, a new S is compatible with a currently held S, while an older X waits at the head of the queue. If the lock manager always lets new S requests bypass X, the writer may wait indefinitely.

### 3.3. A Transaction Repeatedly Chosen as the Deadlock Victim

A DBMS typically picks one transaction as a victim to break a deadlock cycle. If the victim selection algorithm is unbalanced, one transaction can be repeatedly rolled back while other transactions finish.

For example, if T1 always has the lowest rollback cost, it may be chosen as the victim across multiple deadlocks. T1 repeatedly loses its work and never finishes.

### 3.4. Hot Rows or High-Contention Resources

A row updated frequently by many transactions becomes a hotspot. Transactions queue up for locks on the same row. With priorities, batching, or unbalanced retries, certain requests can continuously fall behind.

Common examples:

- A counter row used to track total requests.
- A balance record updated by many transactions.
- A status row representing an entire batch of work.
- An index key or lock range accessed simultaneously by many transactions.

### 3.5. Using `SKIP LOCKED` Without Progress Guarantees

`SKIP LOCKED` lets workers avoid waiting on locked rows, intentionally skipping them. An older job can be repeatedly skipped if it is frequently locked by other workers or runs into issues causing leases to expire and be reclaimed repeatedly.

If high-priority rows stay locked, other workers may keep picking up lower-priority rows. Throughput stays high while older rows wait very long. Queues using `SKIP LOCKED` must monitor job age, leases, claim counts, and starvation.

## 4. What Is Livelock?

Livelock occurs when components remain active and continually react to one another, yet their actions produce no useful outcome. Unlike deadlock, transactions do not necessarily sit frozen waiting on each other; they may continuously roll back, retry, yield, or change states.

A clear example is two transactions needing both A and B, but to avoid deadlock they use non-blocking locks and release all held locks if they fail to acquire the second lock. T1 acquires A while T2 acquires B. When each tries to acquire the remaining resource, both fail. Both release their held locks and retry nearly simultaneously. If the schedule repeats at the same cadence, T1 grabs A and T2 grabs B again, and both release again. The transactions stay active and yield to each other, yet neither completes.

```text
Round 1:
  T1 acquires A            T2 acquires B
  T1 tries B -> fails      T2 tries A -> fails
  T1 releases A            T2 releases B

Round 2 (same cadence):
  T1 acquires A again      T2 acquires B again
  T1 tries B -> fails      T2 tries A -> fails
  T1 releases A            T2 releases B

Round 3: repeats; neither transaction completes.
```

This is livelock: transactions do not sit stalled waiting for one another, instead continuously acquiring, releasing, and retrying without making progress. Under optimistic concurrency control, a synchronized retry pattern can also create livelock or cause a transaction to starve. Thus, starvation describes a request failing to be served; livelock describes a repeating loop of activity without completing useful work. Both phenomena can occur together.

### 4.1. Livelock in Deadlock Avoidance Strategies

A deadlock avoidance algorithm may force a transaction to yield resources or roll back upon detecting conflict. If multiple transactions repeatedly react under the same rule without a stable tie-breaker, they may continuously yield to each other or retry without finishing.

Timestamp strategies like wait-die and wound-wait direct waiting or rollback by transaction age to avoid cycles. They reduce livelock risk by establishing a stable priority rule, though younger transactions can still roll back repeatedly. Preserving timestamps across retries and priority policies affect progress guarantees.

### 4.2. Synchronized Retries Repeating Collisions

If all clients fail together and retry after a fixed interval, they can return at the exact same instant and collide again. This is frequently seen in optimistic updates, unique-key races, queue consumers, or services writing to the same hot resource.

```text
T0: 20 clients all read version 12
T1: one client updates successfully; 19 clients fail
T2: all 19 clients immediately retry together
T3: one client wins; 18 clients fail again
T4: the group continues retrying in lockstep
```

The system stays busy yet wastes CPU, round trips, and logs on failed attempts. Backoff with jitter, retry limits, and key-based work partitioning can reduce this effect.

## 5. Fairness in Lock Management

Fairness describes how evenly a policy grants requests access to resources. A fair policy generally tries to prevent older requests from being bypassed indefinitely by newer requests.

Commonly referenced properties:

- **FIFO fairness:** processes requests in queue arrival order.
- **Bounded waiting:** a request can be bypassed only a finite number of times before being served.
- **Starvation freedom:** if resources keep being released and other conditions hold, a valid request will eventually have an opportunity to progress.
- **Priority fairness:** respects priority levels while preventing low-priority requests from starving indefinitely.

Fairness does not mean all transactions finish in the exact same duration. Larger transactions may require more resources; high-priority transactions may be served earlier within policy limits. The goal is ensuring predictable allocation rules and preventing any group of requests from being neglected forever.

## 6. FIFO and Head-of-Line Blocking

A FIFO policy grants locks in request arrival order. When a conflicting request sits at the head of the queue, requests behind it may have to wait even if they are compatible with currently held locks.

Example:

```text
Currently held: T1 holds S(A)

FIFO queue:
  T2 requests X(A)  [head of queue, conflicts with T1]
  T3 requests S(A)  [compatible with T1]

T3 still waits behind T2.
```

This is called **head-of-line blocking**. FIFO protects T2 from being bypassed forever by new readers, yet reduces resource utilization because T3 could have been granted immediately if allowed past T2.

Some lock managers use an intermediate policy: granting a contiguous group of compatible requests at the front of the queue, while preventing newer requests from jumping ahead of an older conflicting request. This balances fairness and throughput better than strict FIFO on some workloads.

## 7. Reader Preference and Writer Preference

Reader-preference and writer-preference policies illustrate the trade-off between fairness and throughput.

### 7.1. Reader Preference

Reader preference admits new readers whenever currently held locks remain compatible. This helps concurrent reads and lowers read latency. However, if readers arrive continuously, a writer needing X can starve.

```text
Reader R1 holds S
Writer W1 requests X and waits
Reader R2 arrives, granted S
Reader R3 arrives, granted S
Reader R4 arrives, granted S
... writer W1 keeps waiting
```

### 7.2. Writer Preference

Writer preference stops new readers from bypassing a waiting writer. Once active readers release S, the writer is granted X first. This limits writer starvation, though it can make new readers wait longer if writers keep arriving.

```text
Reader R1 holds S
Writer W1 requests X and waits
Reader R2 arrives, must wait behind W1
Reader R3 arrives, must wait behind W1
R1 releases S -> W1 receives X
```

Writer preference does not automatically guarantee fairness among writers themselves. With importance priorities or old/new transaction ordering, a writer can still be delayed.

### 7.3. Compatible-Group Fairness

Another policy processes in batches/groups: when current locks release, grant a batch of compatible requests at the head of the queue, stopping before the next conflicting request. For instance, a group of readers can share S together, after which a waiting writer is served ahead of later-arriving readers.

This policy limits starvation while still letting compatible operations run concurrently. Exact behavior depends on the lock manager implementation; do not assume every DBMS uses the exact same FIFO or reader/writer preference rules.

## 8. Aging: Increasing Priority Over Wait Time

**Aging** is a technique that gradually raises a request's priority the longer it waits. Its goal is preventing low-priority requests from being bypassed indefinitely by newly arriving high-priority requests.

For example, adding one priority point per second waited:

```text
effective_priority = base_priority + wait_seconds * aging_rate
```

An initially low-priority request can gradually reach the priority of newer requests. Once it reaches the threshold, scheduling selects it next.

Aging is useful when a system has multiple priority classes, such as urgent jobs and normal jobs. However, DBMSs do not necessarily provide aging for every type of lock request. Applications can implement aging in their own queues by boosting priority based on wait age.

Do not let aging alter ordering unpredictably. Define:

- Initial and maximum priority levels.
- Rate of priority increase.
- When priority is recalculated.
- Tie-breaking when multiple requests reach equal priority.
- Whether an urgent new request may still bypass an old request that has already waited very long.

## 9. Fairness and Deadlock Victim Selection

When a deadlock is detected, the DBMS must choose one transaction as the victim to break the cycle. Victim selection often weighs rollback cost, work already done, priority, or other internal metrics.

Always picking the lowest rollback-cost transaction can repeatedly abort a small transaction. Always picking the youngest transaction can abort a new transaction multiple times when contending against older ones. Thus, victim selection algorithms must balance recovery cost against starvation risk.

Ways to reduce starvation:

- Track how many times a transaction or job type has been selected as a victim.
- Boost priority for transactions rolled back multiple times.
- Preserve transaction age or timestamp across retries if the algorithm allows.
- Avoid synchronized immediate retries that repeatedly collide with the same opponent.
- Design consistent lock ordering to reduce how many deadlocks arise in the first place.

A DBMS may not strictly guarantee that a transaction will never be chosen as victim repeatedly. Applications should catch deadlock errors, retry the entire transaction, and monitor recurring cases.

## 10. Backoff and Jitter to Reduce Livelock

When a transaction fails due to conflict, retrying immediately can collide again with the same other transaction. Backoff makes the transaction wait before retrying; jitter adds randomness so transactions do not retry in unison.

A bounded exponential backoff strategy:

```text
base_delay = 50 milliseconds
max_delay  = 2 seconds

for attempt in 1..MAX_RETRIES:
    try transaction
    if success:
        return success

    if retryable_conflict:
        cap = min(max_delay, base_delay * 2^(attempt - 1))
        delay = random(0, cap)  # full jitter
        sleep(delay)

return retryable_failure
```

Backoff reduces concurrent client collisions, though it does not solve the root cause by itself. If a row stays hot or lock ordering keeps creating deadlocks, the system can still fail after waiting.

When designing retries, keep in mind:

- Retry only errors explicitly classified as retryable, such as deadlock victims or serialization failures.
- Roll back the old transaction before starting a new one.
- Retry the entire transaction if decisions depend on previously read data.
- Bound total retry attempts or total retry duration.
- Use idempotency for side effects outside the database.
- Log attempt counts, delays, and failure causes to detect livelocks.

## 11. Short Transactions and Consistent Lock Ordering

Shortening lock hold time is one of the most practical ways to reduce blocking and starvation risk. Transactions should include only operations requiring atomicity; avoid holding locks while waiting on users, calling HTTP APIs, sending emails, or processing large files.

If multiple transactions lock A and B, acquire locks in a consistent order, such as ascending ID. This reduces deadlocks from reverse lock order and reduces how often transactions must roll back and retry.

For a hot resource, consider:

- Sharding or partitioning counters if invariants permit.
- Batching multiple updates within bounds to reduce round trips.
- Using atomic updates instead of application-level read-modify-write.
- Using optimistic concurrency when conflicts are rare and safe retries exist.
- Using pessimistic locks when conflicts are frequent and update rights must be held.
- Splitting queues by tenant or job type to prevent one group from starving all workers.

Do not split a hot row into multiple counters if doing so compromises aggregate invariants. Throughput optimizations must preserve business correctness.

## 12. Starvation in Queues Using `SKIP LOCKED`

`SKIP LOCKED` lets workers skip locked rows and pick up other rows. This increases worker progress but does not guarantee strict FIFO or strict priority processing for every job.

For example, job 101 has high priority yet is frequently locked by worker A. Worker B keeps skipping 101 and picking up jobs 102, 103, and 104. If 101 keeps getting locked or its lease keeps getting renewed without completing, it can starve.

To reduce this risk:

- Keep claim transactions short and commit immediately after updating ownership state.
- Use time-bounded leases to recover jobs abandoned by dead workers.
- Use lease tokens or fencing tokens so stale workers cannot overwrite newer claims.
- Monitor age of READY and RUNNING jobs, claim counts, and lease expirations.
- Apply priority aging or a dedicated queue for jobs waiting too long.
- Have manual handling for stuck jobs or jobs exceeding retry limits.

If business logic requires strict FIFO, `SKIP LOCKED` may be unsuitable because skipping a locked head row is intentional behavior. A dispatcher or another serialization mechanism is needed, accepting potentially lower throughput.

## 13. Does MVCC Eliminate Starvation?

MVCC lets many reads see an appropriate data version without waiting for every writer. That reduces some forms of reader-writer blocking, but it does not eliminate all contention.

Cases that can still wait or fail:

- Two transactions updating the same row concurrently.
- Transactions needing explicit locks such as `SELECT FOR UPDATE`.
- DDL or administrative operations requiring table locks.
- Serializable transactions hitting dangerous dependencies and aborting.
- Writers contending on indexes, unique constraints, or shared resources.
- A transaction pinning an old snapshot too long, delaying version cleanup and increasing storage pressure.

MVCC changes how reads and versions are managed; it is not a fairness policy for all locks or transactions. An unblocked reader can still encounter serialization failures, and writers on hot rows still require coordination.

## 14. Priority Inversion

Priority inversion occurs when a high-priority transaction must wait for a resource held by a low-priority transaction. A medium-priority transaction can keep running and prevent the low-priority transaction from finishing, indirectly delaying the high-priority transaction.

Example:

```text
T_low holds lock X(A)
T_high needs X(A), must wait for T_low
T_medium does not need A, yet continually consumes CPU or processing resources
T_low finishes slowly
T_high keeps waiting
```

In operating systems, priority inheritance can temporarily boost the priority of a lock-holding process so it finishes faster. DBMSs do not necessarily apply OS-style priority inheritance at the transaction level. Therefore, applications should not assume a high-priority transaction automatically accelerates the lock holder.

You can reduce priority inversion by shortening lock-holding transactions, keeping external work out of transactions, managing queue priorities, and avoiding letting low-priority transactions hold hot resources for long periods.

## 15. Measuring Starvation and Livelock

Looking only at overall throughput can hide a starved subset of requests. Monitor wait-time distributions and retry counts per transaction or job type.

Useful metrics:

| Metric | Meaning | Warning Sign to Investigate |
|---|---|---|
| Lock wait time p50/p95/p99 | Distribution of lock wait duration | p99 or max spikes even while p50 stays low |
| Longest wait age | Oldest currently waiting request | One request is far older than the rest |
| Retry attempts per transaction | How many times transactions must retry | One transaction group has abnormally high retry counts |
| Deadlock victim count | How many times transactions become victims | One transaction type is repeatedly rolled back |
| Serialization failure rate | Abort rate due to Serializable | Spikes after query or load changes |
| Queue oldest-ready age | Age of the oldest READY job | Old jobs stay waiting while new jobs continually finish |
| Lease expiration/reclaim count | How often ownership expires and jobs are reclaimed | Dead workers, too-short leases, or hung processing |
| Useful completion per retry | Completed work relative to attempts | Many retries yet few committed transactions |

Also inspect lock graphs, transaction ages, statements holding locks, execution plans, and worker states. A high p99 can stem from long transactions, hot rows, queue policies, or deadlock recovery; identify the cause before changing policies.

## 16. Investigation Workflow for a Starved Transaction

When a transaction or job waits unusually long, systematically determine:

1. **What is the request waiting for?** Identify the lock, row, key range, connection, worker slot, or logical resource.
2. **Is there a direct blocker?** Find the resource-holding transaction and check how long it has held it.
3. **Is there a wait cycle?** If yes, it is a deadlock; if not, continue analyzing blocking/starvation.
4. **Are older requests being bypassed?** Inspect queue order and newer requests granted ahead of it.
5. **Is the transaction being repeatedly rolled back?** Classify deadlock victim, serialization failure, optimistic conflict, or timeout.
6. **Are retries synchronized?** Check delay intervals, jitter, and attempt counts.
7. **Is there a hot resource?** Inspect access frequency, indexes, counters, and representative rows.
8. **Are jobs skipped long-term by `SKIP LOCKED`?** Check job age, leases, and claim counts.
9. **What is the current fairness policy?** Identify reader/writer preference, FIFO, priority, or custom application rules.
10. **Can the transaction be shortened or access model changed?** Evaluate atomic updates, lock ordering, partitioning, and queues.

Before concluding starvation, gather evidence that the request continually fails to progress while other requests continue being served. A single long-waiting transaction alone is insufficient proof; it might simply be blocked by a long lock holder or waiting on I/O.

## 17. Example: Designing Fair Retries for Optimistic Updates

Suppose the `account` table has a `version` column. The application reads balance and version, computes, and issues a conditional update:

```sql
UPDATE account
SET balance = :new_balance,
    version = version + 1
WHERE account_id = :account_id
  AND version = :observed_version;
```

If affected rows equals 0, another transaction modified the row after the read. The application must re-read data and recompute business logic. To prevent clients from retrying in lockstep, use bounded exponential backoff with jitter:

```text
attempt = 0

while attempt < MAX_ATTEMPTS:
    begin transaction
    read balance, version
    calculate new balance
    update where version = observed_version

    if one row updated:
        commit
        return success

    rollback
    attempt += 1
    wait random(0, min(MAX_DELAY, BASE_DELAY * 2^attempt))

return retryable_conflict
```

If the same account continually conflicts, backoff lowers retry cadence but may not suffice. You can switch to pessimistic locking on the account row, serialize operations through a queue keyed by `account_id`, or serialize updates to the hot resource.

## 18. Key Takeaways

- Starvation means a request goes unserved for a prolonged or indefinite time while the system keeps processing other requests.
- Livelock means repeated activity, yielding, or retrying without producing useful progress; a livelocked request can also suffer starvation.
- Deadlock involves a wait cycle; starvation does not require a cycle and is not solved by deadlock detection alone.
- FIFO and writer preference can reduce starvation for one group while introducing head-of-line blocking or starvation for another group.
- Aging, bounded waiting, and wait-time-based priority help balance fairness across multiple priority classes.
- Unbalanced deadlock victim selection and retries can cause a transaction to roll back repeatedly.
- Exponential backoff with jitter reduces synchronized retries, yet still requires retry limits and addressing the underlying contention.
- `SKIP LOCKED` boosts throughput by skipping locked rows; monitor old jobs and lease behavior to prevent starvation.
- MVCC reduces some reader-writer blocking but does not eliminate write-row contention, explicit locks, or serialization failures.
- Measure p95/p99/max waits, retry counts, victim counts, and job age to catch problems masked by aggregate throughput.

A well-behaved concurrent system must preserve both correctness and progress opportunities across transactions. Whenever you see a transaction waiting or retrying repeatedly, classify whether it is blocking, deadlock, starvation, or livelock; then adjust queues, priorities, retries, and access patterns to fit your workload's fairness requirements.
