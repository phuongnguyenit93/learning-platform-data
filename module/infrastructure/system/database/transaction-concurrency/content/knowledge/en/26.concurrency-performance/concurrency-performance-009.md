# Evaluating the Cost of Blocking Upfront, Detecting Conflicts, and Retrying

When multiple transactions modify the same data concurrently, an application chooses among three primary approaches. **Blocking upfront** via pessimistic locking acquires needed access rights before processing. **Detecting conflicts** via optimistic concurrency control lets transactions work in parallel and checks at write time whether the data still matches the version originally read. **Retrying** is a recovery policy after an attempt fails due to a transient conflict.

These three approaches are not mutually exclusive. Optimistic locking often pairs with retries or returns conflicts when versions mismatch; pessimistic locking can also hit deadlocks or lock timeouts and require retries. The real design question is: where and when should you pay the cost? Wait for a lock before doing work, detect a conflict after computing, or discard the current attempt and re-execute the entire transaction?

No single option fits every workload. The decision depends on contention probability on the same data, lock hold duration, pre-write computation cost, transaction length, latency tolerated by the caller, and whether the operation can be safely repeated.

## 1. Three Strategies and Where They Pay Their Cost

### Blocking Upfront: Lock First, Then Work

With pessimistic locking, a transaction requests locks on a row or data range before performing the protected work:

```sql
BEGIN;

SELECT balance
FROM accounts
WHERE id = :accountId
FOR UPDATE;

-- Check conditions and compute while holding the lock.
UPDATE accounts
SET balance = balance - :amount
WHERE id = :accountId;

COMMIT;
```

Other transactions wanting to update the same row typically wait. Cost is paid early as lock wait time and lock hold duration. In return, the transaction avoids doing substantial work based on stale data only to discover later that the data changed.

### Detecting Conflicts: Work First, Check at Write Time

With optimistic locking, a transaction reads data along with its version, computes in the application, and performs a conditional update:

```sql
UPDATE accounts
SET balance = :newBalance,
    version = version + 1
WHERE id = :accountId
  AND version = :expectedVersion;
```

If one row updates, the version matched and this attempt won. If zero rows update, the data changed or no longer meets the condition. The transaction holds no exclusive lock while a user edits or the application computes; cost is paid when a conflict is detected and prior work may be discarded.

### Retrying: Recovering After a Failed Attempt

Retry is not an independent locking mechanism. It is a policy for re-running logic after a deadlock, serialization failure, optimistic conflict, or other transient error:

```text
BEGIN new transaction
  read latest state
  re-check business conditions
  recompute result
  write changes
COMMIT
```

Retries can pair with either optimistic or pessimistic control. However, retries must start a fresh transaction after the old one rolls back or is marked uncommittable; never simply re-run the final SQL statement with values computed from an old snapshot.

### Initial Comparison Table

| Strategy | Primary Cost | Primary Benefit | Primary Risk |
|---|---|---|---|
| Pessimistic locking | Lock waits, lock hold time, reduced parallelism on hot data | Avoids multiple transactions doing conflicting update work simultaneously | Blocking, deadlocks, long transactions pinning resources |
| Optimistic detection | Reading versions, checking on write, discarding losing attempt work | Allows independent work to proceed in parallel | High conflict rates waste CPU and increase failure rates |
| Retry | Re-running logic, re-reading data, backoff, extra resource usage | Automatic recovery from transient conflicts | Retry storms, rising latency, duplicate side effects if not idempotent |

## 2. Modeling the Cost of a Transaction

For a fair comparison, examine the full lifecycle of a logical operation rather than timing only the `UPDATE` statement.

A logical operation may spend time on:

- Waiting to acquire a connection from the pool.
- Reading data and establishing a snapshot.
- Application CPU computation.
- Waiting on locks or other transactions.
- Executing SQL statements and maintaining indexes/constraints.
- Rolling back when an attempt fails.
- Backoff before the next attempt.
- Re-reading and recomputing in subsequent attempts.
- Logging, tracing, retry coordination, and error handling overhead.

Costs fall into two buckets:

1. **Useful work cost:** work required to produce the final business outcome.
2. **Contention/recovery cost:** lock waits, wasted work, rollbacks, retries, backoff, and extra coordination.

One strategy may shrink one bucket while growing the other. For instance, locking upfront reduces recomputation at the cost of making other transactions wait longer. Optimistic locking avoids blocking during computation at the risk of discarding all completed work.

### Key Variables

For analysis, define:

| Symbol | Meaning |
|---|---|
| `T` | Useful processing time of one attempt without contention. |
| `H` | Lock hold time on the contended resource. |
| `p` | Probability that an attempt encounters a conflict preventing normal completion. |
| `Cw` | Cost of work already done and discarded when an attempt fails. |
| `Cr` | Overhead of initializing and repeating an attempt, beyond useful work. |
| `B` | Backoff duration between attempts. |
| `D` | Overall deadline of the logical operation. |
| `λ` | Arrival rate of transactions targeting a resource or resource group. |

These variables form a mental model only. `p` is not constant across all loads; as worker count climbs or a row heats up, conflict probability can grow with load and strategy.

## 3. Cost of Blocking Upfront with Pessimistic Locking

### Waiting Before Performing Locked Work

When a transaction requests an exclusive lock held by another transaction, it must wait. If the row is accessed frequently, requests line up behind one another.

For example, 10 workers concurrently update one inventory row. If each holds the lock for `20 ms`, updates on that row serialize. The first transaction finishes quickly, while later ones wait longer. If one transaction holds the lock for `2 seconds` due to an external service call or heavy computation, the queue can grow rapidly.

### Lock Hold Time Governs Service Capacity

For a fully serialized resource with average lock hold time `H`, a rough theoretical ceiling on completed updates per second on that resource is approximately:

\[
throughput_{max} \approx \frac{1}{H}
\]

If `H = 20 ms`, the rough ceiling is about 50 updates/second on that resource. If `H = 200 ms`, it drops to roughly 5 updates/second. This is not an exact database predictor; engines also have scheduling, group commit, multiple locks, CPU, I/O, and parallelism. The formula simply highlights that lengthening a critical section directly throttles hotspot throughput.

### Queueing and Tail Latency Costs

When requests arrive faster than a hot row drains, queues grow. Average wait time may still look tolerable at low load, yet p95/p99 latency typically climbs sharply as the system nears capacity.

A blocked transaction may also hold a connection, a snapshot, or locks acquired earlier. Thus blocking on one row can ripple across other resources, raising deadlock and pool-exhaustion risk.

### Deadlocks and Victim Cost

Pessimistic locking does not eliminate deadlocks. When two transactions acquire multiple locks in opposite orders, the database can detect a cycle and roll back a victim. The victim's work is discarded, the application may retry, and the failed attempt still consumed resources before aborting.

Hence, pessimistic locking cost includes both ordinary wait time and deadlock/timeout recovery cost. Enforcing consistent lock order, locking exact scopes, keeping transactions short, and avoiding external service calls while holding locks all help lower these costs.

## 4. Cost of Optimistic Conflict Detection

### Reading and Computing Without Long Write Locks

Optimistic control fits when most transactions touch non-overlapping data. Multiple clients read and compute in parallel. Only at write time does the database verify versions or compare-and-set predicates.

When conflicts are rare, most attempts succeed immediately. Applications avoid holding locks during user edits or lengthy computations.

### Cost of a Losing Attempt

When versions mismatch, the transaction may have already:

- Read multiple rows.
- Run CPU-heavy calculations.
- Invoked business logic.
- Built payloads or intermediate results.
- Executed earlier statements in the transaction before detecting the conflict.

If the attempt rolls back, that work may have to be redone. The higher `Cw`, the more expensive optimistic control becomes as conflict rates rise.

For example, a document-editing screen stays open for 15 minutes. Holding an exclusive lock for 15 minutes is unreasonable; optimistic versioning fits because the user only needs to know at save time if the document changed. Conversely, running a heavy calculation against a hot row and checking the version only at the end can waste huge CPU when many workers contend.

### Conflicts Are Not Necessarily System Errors

A conditional update affecting `0` rows can be a normal business outcome: someone else edited the document, another worker claimed the job, or the order transitioned state. Track conflicts separately from unexpected database errors.

Do not log every `row count = 0` as a critical exception. Distinguish:

- Version conflict requiring user reload or merge.
- Source state no longer valid as an expected business outcome.
- Missing row as not found.
- Failing authorization or tenant check as a security/permission outcome.

### Version Scope Affects Conflict Rate

If a row-level version increments whenever any field changes, two users editing independent fields still conflict. This simplifies protection while raising business-level false conflicts.

Versions can be scoped per aggregate, per row, or per sub-section, though finer scopes complicate merging and invariant enforcement. Narrow version scope only when you can prove edits are independent and related constraints stay protected.

## 5. Cost of Retrying

Retrying turns a failed attempt into another shot at completing the logical operation, yet each retry adds extra work.

Costs include:

- Rolling back and releasing locks from the previous attempt.
- Borrowing a connection and opening a new transaction.
- Re-reading data and re-checking conditions.
- Recomputing results.
- Backoff and jitter wait time.
- Higher end-to-end latency.
- More transaction attempts hitting the database.
- Risk of duplicate side effects if operations are not idempotent.

### Expected Attempts in a Simple Model

Suppose each attempt independently fails with probability `p`, retries are unlimited, and attempts share the same distribution. The expected number of attempts until the first success is:

\[
E[A] = \frac{1}{1-p}
\]

Examples:

| Conflict probability `p` | Expected attempts `E[A]` |
|---:|---:|
| 1% | 1.010 |
| 5% | 1.053 |
| 10% | 1.111 |
| 20% | 1.250 |
| 40% | 1.667 |
| 60% | 2.500 |

This is only a simplified mathematical model, not a direct forecast for real workloads. Database conflicts are rarely independent: an immediate retry can collide with the same rival transaction, and rising load increases `p`. With bounded attempts, the probability of succeeding within at most `N` independent attempts is:

\[
P(success\ within\ N) = 1 - p^N
\]

If `p = 0.2` and `N = 3`, success probability within three attempts is `1 - 0.2^3 = 99.2%`. However, this calculation excludes deadlines, backoff, non-retryable errors, extra load, and ambiguous commit outcomes.

### Retries Can Amplify Load

When many requests fail and retry immediately, they can stampede the exact same hot row together. Attempt counts rise, connection pools fill further, and the database takes extra work while already overloaded. This is a retry storm.

To curb it:

- Cap `maxAttempts` and enforce a total deadline.
- Use exponential backoff with jitter.
- Never retry validation, constraint, or permanent failures.
- Retry the entire transaction inside a new transaction.
- Designate a single retry-owning layer per error class to avoid multiplying retries across layers.
- Consider retry budgets or circuit breakers when dependencies overload.

## 6. Cost Comparison by Conflict Probability

Qualitatively:

| Contention Level | Pessimistic Locking | Optimistic Detection | Retry |
|---|---|---|---|
| Very low | Pays lock acquisition cost despite almost zero contention | Usually efficient: most attempts succeed on first try | Rarely triggered, minimal cost |
| Low to moderate | Suitable when state must be guarded throughout the transaction | Usually still effective if discarded work is cheap | Bounded retries handle occasional conflicts |
| High on the same row | Queues and tail latency climb; critical section must be tiny | Many attempts lose, wasting work and CPU | Can amplify load if repeatedly hitting the same hotspot |
| High across independent rows | Row-level locks can still parallelize well | Optimistic usually works well too | Few retries when keys are well distributed |
| Long human edits | Holding locks across edits is prohibitively expensive | Ideal for detecting stale reads at save time | Use only when re-application or merging is possible |
| Heavy work before write | Early locking pins resources too long | Late conflicts waste substantial computation | Full retries can be very costly |

What matters is **conflict frequency on the same resource**, not total transaction count alone. One million transactions across one million distinct accounts may contend far less than one thousand transactions updating one hot account.

## 7. Comparing by Lock Hold Time and Discarded Work Cost

Two workloads with identical conflict rates can still demand different strategies.

### Case A: Short Work, Tiny Critical Section

A transaction reads one row, checks status, and updates within a few milliseconds. Pessimistic locking can be sensible if contention is frequent and an irreversible decision needs protection. Because lock hold time is brief, blocking cost stays acceptable.

### Case B: Long User Editing Session

A user opens a profile, edits several fields, and clicks save minutes later. Holding a database lock the entire time ties up resources and blocks others. Optimistic versioning fits: load the version on open, re-check on save, and return a conflict or merge prompt if the version changed.

### Case C: Heavy Computation, Frequent Conflicts

A worker runs a model or batch job for several seconds before updating a hot row. Optimistic locking can burn massive CPU across workers when only one commits. Move coordination/claiming to a short pessimistic lock, a queue, or key partitioning so workers do not duplicate wasted work.

### Case D: Rare Conflicts, Safe Retries

A transaction updates lightly contended data, recomputes cheaply, and emits no pre-commit side effects. Optimistic control plus bounded retries is usually simple and fast.

## 8. Expected Cost Models for Comparison

No general formula accurately predicts database performance, yet simple models guide what to measure.

### Optimistic Control with Retries

Assume:

- `T` is attempt duration without conflict.
- `p` is attempt conflict probability.
- `Cw` is cost spent before discovering the conflict.
- `B` is average backoff before retry.
- Independent, unbounded retries in the theoretical model.

Expected time cost can be conceptualized as:

\[
E[C_{opt}] \approx \frac{T + p(C_w + B)}{1-p}
\]

This approximation highlights three drivers: the longer the attempt, the more frequent the conflicts, and the larger the wasted work, the costlier optimistic + retry becomes. In real systems, `p`, `Cw`, and `B` shift with load, attempts are bounded, and permanent failures exist.

### Pessimistic Locking

With pessimistic locks, a transaction may wait before entering its critical section. Expected cost includes:

\[
E[C_{pess}] \approx T + E[W_{lock}] + C_{lock\ overhead}
\]

Where `W_lock` is lock wait time. This formula omits queuing ripples on other requests, deadlock victims, or transactions holding multiple locks. It shows that pessimistic locking shifts cost into waiting and reduces concurrency on hot resources.

### Never Use Formulas Instead of Benchmarks

These models rely on simplifying assumptions. In reality:

- Conflict probability varies with worker count, key distribution, and transaction length.
- Lock waits are heavily skewed; p99 can dwarf the average.
- Deadlock victims incur rollbacks and retries unlike simple version conflicts.
- Databases differ across MVCC, row locks, predicate locks, and range locks.
- Pools, CPU, I/O, and networks can bottleneck before lock contention appears.
- Retries alter offered load and drive conflict rates even higher.

Use models to form hypotheses, then benchmark on a representative workload.

## 9. Cost Is More Than Single-Transaction Duration

One strategy can make individual requests faster while lowering system-wide throughput. Evaluate cost at three scopes:

### Latency of a Logical Operation

Measure from request start to final response, including pool waits, lock waits, all attempts, backoff, and response handling—not just the final statement.

### Throughput of the Hot Resource

Count completed updates per second on a single row/aggregate or partition. If pessimistic locking serializes a row, that key's throughput is capped by lock hold duration. If optimistic retries cause many losing attempts, the database burns CPU on rejected updates.

### System-Wide Efficiency

Track:

- Successful request throughput.
- Database and application CPU.
- Active/pending pool connections and acquisition latency.
- Transaction attempts per logical operation.
- Lock wait and transaction duration.
- Rollback, deadlock, and serialization failure rates.
- p50/p95/p99 latency and deadline exhaustion.
- I/O and log/redo generation on write-heavy workloads.

A system achieving a 99.99% success rate via retries may still burn double the CPU and connections compared to low contention. Watching only final error rates hides that cost.

## 10. Choosing a Strategy by Workload Pattern

### Read-Heavy, Write-Light Workloads

When most transactions are read-only and writes are relatively rare, MVCC and optimistic approaches usually fit well. Readers hold no write locks; writers detect conflicts on update. Pessimistic locks on ordinary reads create unnecessary blocking.

### Write-Heavy with Distributed Keys

When each transaction updates different accounts or aggregates, contention can stay low despite high aggregate throughput. Optimistic locking or atomic updates generally work well. Row-level pessimistic locks also work if critical sections are short.

### Workloads with a Few Hot Keys

When many transactions continuously update the same account, counter, or inventory row, both strategies pay a price:

- Pessimistic: requests queue on the hot key's lock.
- Optimistic: multiple transactions compute concurrently, yet few commit; losers retry or fail.

In this situation, consider changing the model:

- Shard or partition data by key if business rules permit.
- Use atomic updates such as `counter = counter + delta`.
- Batch multiple changes together.
- Use a queue to intentionally serialize per aggregate.
- Dedicate a coordinator row or actor owning the hot key.
- Reduce updates to the same row by appending events and aggregating later.

Swapping locking strategies without addressing the hotspot often just shifts cost from lock waits to retries.

### Long Interactive User Flows

Use optimistic versions/ETags to detect stale reads at save time. Never hold a transaction or connection while a user has a form open. On conflict, show diffs or prompt a reload.

### Claiming Jobs or Scarce Resources

When only one worker may claim a job, short locking reads like `FOR UPDATE SKIP LOCKED` or conditional updates fit well. Claim and commit quickly, then process the job outside the transaction. Never hold database locks across long processing.

### Financial Transactions or Strict Invariants

Choose mechanisms around invariants and required semantics—not throughput benchmarks alone. Use conditional updates, unique/check constraints, locks, or Serializable isolation when needed. Retry the full transaction on transient failures; guarantee idempotency for side effects and never accept a result merely because it was fast.

## 11. Combining Strategies Rather Than Enforcing One System-Wide

An application can pick different strategies per operation:

| Operation | Potentially Suitable Approach |
|---|---|
| User editing a profile over several minutes | Optimistic versioning, conflict UI, or merge |
| Deducting inventory | Conditional atomic update, constraints, and transactions |
| Worker claiming a job | Short pessimistic claim or compare-and-set |
| Incrementing/decrementing counters | Atomic arithmetic update or event aggregation |
| Transferring money between two accounts | Atomic transaction, consistent lock order or conditional update; retry transient errors |
| Low-contention config updates | Optimistic versioning |
| Multi-table writes with short critical sections | Transaction with needed locks and consistent access order |

A common hybrid pattern:

1. Use optimistic checks to avoid long locks during computation.
2. When the final step guards a hot resource, take a short lock or execute an atomic conditional update.
3. If the database reports a deadlock/serialization conflict, roll back the entire transaction.
4. Retry with bounds, re-reading data and recomputing.
5. If conflicts persist, return a conflict or offload work to a per-key queue.

Do not force every operation through a single abstraction when concurrency needs differ. However, document protected invariants and retry ownership clearly so layers do not multiply retries on the same operation.

## 12. Factors That Shift Costs

### Conflict Detection Timing

The later an optimistic conflict is caught, the larger the discarded work. Checking versions early before heavy computation trims wasted work—though early checks never replace the atomic version predicate on the final write.

### Lock and Version Granularity

Overly coarse locks block unrelated transactions. Overly coarse versions trigger false conflicts across independent edits. Narrowing granularity raises concurrency at the price of more complex merging and invariant logic.

### Transaction Lifetime

Longer transactions hold locks longer, pin snapshots longer, and raise collision odds. Prepare inputs beforehand, avoid HTTP calls inside transactions, commit early, and hold only necessary resources.

### Isolation Level

Higher isolation levels detect more conflicts or force transactions to abort to preserve serializability. Do not weaken isolation solely to cut errors if business invariants require stronger semantics. Fair comparisons must hold consistency requirements constant.

### Indexes and Query Scope

Proper indexes shrink scanned rows and lock footprints. Secondary indexes also raise write cost and can introduce extra lock targets. Benchmarks must mirror production schemas and indexes.

### Key Distribution

Uniform distributions create fewer hotspots than skewed ones. A workload with a low global conflict rate can still have a few aggregates under severe contention. Measure per normalized operation and key group, not just database-wide averages.

## 13. Measuring to Make Decisions

Do not choose pessimistic vs. optimistic purely on theory. Build a representative benchmark and compare metrics under identical conditions.

### Preparing the Workload

Specify:

- Concurrent workers/clients.
- Read/write ratio.
- Key distribution: uniform or skewed/hotspot.
- Rows and indexes accessed per transaction.
- Pre-write computation duration.
- Critical section length and transaction duration.
- Isolation level and database engine/version.
- Pool size, CPU, I/O, and network.
- Retry policy, max attempts, and deadlines.

Run at least these scenarios:

1. No contention or well-distributed keys.
2. Moderate contention on a subset of keys.
3. Hot key updated concurrently by many workers.
4. Short transactions vs. transactions with heavy computation.
5. Ramping load to locate where throughput begins degrading.

### Metrics to Compare

| Group | Metrics |
|---|---|
| Throughput | Successful logical operations/sec, transaction attempts/sec |
| Latency | End-to-end p50/p95/p99, lock wait, attempt duration, backoff |
| Contention | Deadlocks, serialization failures, optimistic conflicts, lock timeouts |
| Retries | Retry rate, attempts/logical operation, recovery rate, exhaustion |
| Resources | DB/app CPU, active/pending connections, I/O, memory |
| Correctness | Post-test invariants, lost updates, duplicate side effects, final state |

### Keeping Comparisons Fair

- Use the same database engine, schema, indexes, and dataset.
- Keep the same isolation semantics or explain differences explicitly.
- Keep the same worker counts and key distributions.
- Separate warm-up from measurement windows.
- Run long enough to observe tail latency and steady-state queues.
- Measure both logical operations and attempts.
- Confirm no connection leaks or leftover open transactions remain from prior runs.
- Repeat runs and report variance rather than cherry-picking the best run.

Never compare an unbounded-retry approach against a short-deadline approach and declare higher throughput the winner. Both must honor equivalent deadlines and success contracts for the same logical operation.

## 14. Benchmark Example: A Single Hot Row

Suppose 50 workers concurrently increment one counter. Consider three options:

### Option A: Read-Then-Write with Optimistic Version

```sql
SELECT counter_value, version
FROM counters
WHERE id = 1;

UPDATE counters
SET counter_value = :oldValue + 1,
    version = version + 1
WHERE id = 1
  AND version = :expectedVersion;
```

If many workers read the same version, only a few updates succeed. Losing workers must re-read and retry or fail. As hotspot intensity rises, attempts per successful increment can climb dramatically.

### Option B: Atomic Update

```sql
UPDATE counters
SET counter_value = counter_value + 1
WHERE id = 1;
```

The database still serializes writes on the same row and may incur lock waits, yet each statement expresses a relative increment intent. The application avoids reading an old snapshot and retrying on version changes. When the operation is simply incrementing a counter, this is usually simpler and less wasteful.

### Option C: Lock Before Reading and Updating

```sql
BEGIN;

SELECT counter_value
FROM counters
WHERE id = 1
FOR UPDATE;

UPDATE counters
SET counter_value = counter_value + 1
WHERE id = 1;

COMMIT;
```

Transactions queue before reading and updating. Workers do not compute from stale versions, yet key throughput remains capped by lock hold time. For a simple increment, a conditional/atomic update requires fewer round trips and less code.

Benchmarks must verify the final value equals `initial + successful increments`, then compare latency and throughput. Do not count only conflicts: Option B has lock waits without optimistic version conflicts—those are two different cost categories.

## 15. Benchmark Example: Collaborative Document Editing

Suppose 100 users can open the same document, while only a small fraction save edits concurrently.

### Long-Held Pessimistic Locks

If each user holds a lock upon opening the document until clicking save or closing the tab, other users wait minutes. Connections and transactions stay open far too long, making this unsuitable for interactive editing.

### Optimistic Versioning

Everyone reads version `7`. The first saver bumps it to `8`; the second saver sending expected version `7` receives a conflict. The application fetches the latest version, displays a diff, and lets the user decide how to merge.

Here, the cost of a conflict is asking the user to review and possibly re-edit. In exchange, no database locks are held during reading/editing. This is usually the better trade-off for long interactive sessions.

### Automatic Retries May Be Unsafe

For free-form text, resending the old payload after a version mismatch would overwrite someone else's edits. Safe retries require a three-way merge or re-applying a clearly expressed intent. Without merge rules, returning the conflict to the user beats blind automatic retries.

## 16. Retry Rules Affect Benchmark Comparisons

When benchmarking optimistic control, explicitly define post-conflict policy:

- **No retry:** return conflict immediately. Lower latency and database load, potentially higher caller error rates.
- **Bounded retries:** re-read and recompute within limits. Higher success rate at the cost of added latency and attempts.
- **Merge:** combine changes when provably non-conflicting semantically. Cuts user rework at higher CPU and logic cost.
- **Per-key queue:** serialize hot work on one worker or partition. Raises queue wait latency while cutting repeated retries.

With pessimistic locking, define policies for lock timeouts and deadlocks too. A transaction waiting past its deadline must fail or undergo bounded retries—never hang indefinitely.

### Retries Must Account for Failed-Attempt Cost

If an operation spends `200 ms` computing before conflicting on the final update, two retries cost nearly `600 ms` plus backoff. Locking upfront so only one transaction runs the computation after acquiring the lock may burn less total CPU while making rival transactions wait longer.

Fair comparisons must track CPU, lock waits, transaction duration, and end-to-end latency together—never conclude from a single `UPDATE` duration.

## 17. Retry Safety and Side Effects

Retries are valid only when operations can safely repeat. A database rollback undoes database changes, yet cannot unsend emails, reverse successful HTTP calls, or recall broker messages.

Example funds transfer:

```text
BEGIN
  write ledger
  debit account A
  credit account B
COMMIT
Send transfer notification
```

If a deadlock hits before commit, rolling back and retrying a new transaction can be safe if logic re-reads balances and re-checks rules. However, sending an email or calling a payment gateway before commit risks repeating external side effects on retry.

Safeguards:

- Use idempotency keys on APIs that may receive duplicate requests.
- Write a transactional outbox in the business transaction and publish post-commit.
- Use inbox/deduplication on message consumers.
- Design sagas and compensating actions for multi-service workflows.
- Never retry validation, constraint, or deterministic business errors that cannot succeed by repeating.

Retries must execute a brand-new transaction, read fresh data, and re-evaluate conditions. Re-running only the last statement using values computed from an old snapshot can reintroduce lost updates or invariant violations.

## 18. Deadlocks, Serialization Failures, and Optimistic Conflicts Carry Different Costs

Do not collapse every conflict into a single count:

| Type | What Happened? | Dominant Cost |
|---|---|---|
| Lock wait | Transaction waited on an incompatible resource | Wait latency, pinned connection, queuing |
| Deadlock victim | Wait cycle detected and one transaction rolled back | Discarded work, retry or caller error |
| Serialization failure | Database aborted transaction to preserve serializability | Attempt's reads/compute/writes discarded, requires fresh transaction |
| Optimistic version conflict | Conditional update failed expected version match | Computation from stale version discarded or requires merge |
| Lock timeout | Lock wait exceeded time cap | Attempt failed after waiting; may retry or return error |

A system can suffer heavy lock waits with few deadlocks. A Serializable system can hit serialization failures with zero deadlocks. An optimistic conflict may surface as `0` rows affected rather than a database error. Instrumentation must separate these cases to compare strategies accurately.

## 19. Signs Your Current Strategy No Longer Fits

### Pessimistic Locking May Be Too Costly When

- Lock wait p95/p99 grows with worker count.
- Transactions hold locks long due to computation or external service calls.
- Connection pool has many waiting requests while database CPU stays low.
- Deadlocks spike as threads lock multiple rows in varying orders.
- Independent operations block due to overly wide lock scopes.

Remediation: shorten transactions, lock exact rows, standardize lock order, use atomic updates, move long work outside transactions, or consider optimistic control.

### Optimistic Control May Be Too Costly When

- Conflict rates climb with worker count.
- Attempts per logical operation rise steadily.
- Application CPU spikes from recomputation.
- Many transactions roll back after finishing most of their work.
- Retry exhaustion and p99 latency climb.
- One or a few hot keys cause most conflicts.

Remediation: use short pessimistic locks/claims before expensive work, atomic updates, per-key queues, data partitioning, or write-model redesign.

### Retrying May Be Too Costly When

- Multiple layers retry simultaneously, multiplying calls.
- Backoff plus attempts exceed caller deadlines.
- Retry storms appear during dependency overload.
- Recovery rate is low while attempts keep climbing.
- Side effects duplicate or commit outcomes become unknown.

Remediation: classify errors, cap attempts and deadlines, add backoff + jitter, enforce idempotency, add retry budgets and circuit breakers; fix root contention rather than merely raising retry counts.

## 20. Decision Workflow

When choosing among blocking upfront, detecting conflicts, and retrying, walk through these questions:

1. **Which invariant needs protection?** One row, multiple rows, a unique key, business state, or a multi-service workflow?
2. **Which resource is actually hot?** Contention concentrated on one row, an index range, or spread across keys?
3. **How frequent are conflicts?** Measure per transaction attempt and logical operation, not only DB totals.
4. **How expensive is pre-write work?** If an attempt loses, is discarded cost `Cw` large or small?
5. **How long is the critical section?** How long would a pessimistic lock hold resources and impact queues?
6. **Can intent be expressed as an atomic update?** For instance, relative increment/decrement instead of writing an absolute value from an old snapshot.
7. **Can conflicts resolve automatically?** Can you safely retry, merge, or must the user decide?
8. **Are retries idempotent?** Are there external side effects or ambiguous commit outcomes?
9. **How many attempts do deadlines and SLOs permit?** Account for pool wait, lock wait, backoff, and fresh transactions.
10. **Which metrics prove the choice is better?** Throughput, tail latency, conflict rate, lock waits, CPU, attempts, and final invariants.

A sensible mix might use pessimistic locks for short claim steps, optimistic versions for long user edits, atomic updates for counters, and bounded retries for deadlocks/serialization failures. Pick per use case and define clear ownership boundaries.

## 21. Conclusion

Blocking upfront with pessimistic locks pays costs in lock waits and lock hold times; it fits frequent contention, short critical sections, and cases needing state protection before work begins. Optimistic conflict detection allows parallel execution and checks versions only at write time; it fits rare conflicts or long read/edit intervals, yet wastes prior work when attempts lose. Retries enable recovery from transient conflicts while adding attempts, latency, and load; they must enforce caps, backoff, deadlines, and idempotency.

Evaluate by logical operation rather than isolated statements: measure throughput, p95/p99 latency, lock waits, conflict rates, deadlocks/serialization failures, attempts per operation, retry recovery/exhaustion, and resource usage. For hotspots, consider atomic updates, per-key queues, batching, or data-model changes instead of merely swapping lock types. The best strategy protects the required invariants at the lowest combined cost of waiting, discarded work, and recovery for your real workload.
