# Testing Idempotence, Convergence, and Data Partitioning

A declarative program is often executed repeatedly: requests may be retried, streams may replay, workers may receive duplicate messages, reconcilers may run periodically, and a computation may be split across partitions. For a system to remain correct under these conditions, three properties must be tested: **idempotence**, **convergence**, and **partition correctness/invariance**.

Idempotence states that repeating the same operation under the same conditions does not change the resulting state after the first execution. Convergence states that repeating a corrective process moves the system toward a stable state satisfying the desired specification. Partition correctness states that splitting data or work into multiple parts, processing them separately, and combining results preserves the semantics committed by the program.

These three properties are related yet do not substitute for one another. An operation can be idempotent yet fail to converge if it always forces the wrong state. A reconciler can converge even if individual steps are non-idempotent, yet error retries may emit duplicate side effects. An aggregation can converge per worker yet return wrong totals if partitioning drops data or merges partial results improperly.

## 1. Why Test These Properties?

In real-world systems, a task rarely executes cleanly once in a completely stable environment.

- Clients retry after missing a response even though the server may already have finished processing.
- Message brokers redeliver messages after timeouts or worker crashes.
- Streams replay a data segment from a checkpoint.
- Controllers periodically compare desired state against observed state.
- Databases split tables into partitions, or query engines split data across workers.
- Batch jobs restart after part of the output has already been written.
- Distributed tasks split into subtasks, run in parallel, and aggregate outcomes.

If a design works only when every command executes exactly once without errors or shifting data, the system easily creates duplicate records, increments counters twice, sends repeated emails, misses partitions, or never converges.

Testing these properties confirms the system preserves invariants across retries, duplicates, partial failures, repartitioning, concurrency, and drift.

## 2. Distinguishing Idempotence, Determinism, Repeatability, and Convergence

These terms are frequently confused:

| Property | Key Question | Meaning |
|---|---|---|
| Idempotence | Does repeating the same operation alter state further? | Re-applying creates no additional observable state changes after the first run |
| Determinism | Do identical inputs/contexts give identical outputs? | Outcomes do not depend on uncontracted randomness |
| Repeatability | Can a run be reproduced reliably? | Requires fixing data, versions, clock, seeds, and relevant context |
| Convergence | Does repeated adjustment progress toward stability? | Discrepancies shrink or eventually reach the target state |
| Partition invariance | Does splitting inputs differently change results? | Partitioning schemes do not alter results under committed semantics |

For instance, `set status = 'PAID'` may be idempotent yet non-deterministic if it also writes the current timestamp into `updated_at`. A random function can be deterministic given a fixed seed yet non-idempotent if each call advances an internal counter. A reconciler can converge to the desired configuration while still emitting multiple side effects on the first attempt.

## 3. Formal Definition of Idempotence

For a state transition \(f\), idempotence is commonly expressed as:

\[
f(f(x)) = f(x)
\]

After applying once, applying again leaves the final result unchanged.

Example:

```text
setEnabled(true)
setEnabled(true)
```

The final state remains `enabled = true`.

Conversely:

```text
incrementRetryCount()
incrementRetryCount()
```

The counter increments twice, so increment is not idempotent.

### 3.1. Define the Comparison Scope Properly

Specify what `x` includes. Comparing only resource state may show two `PUT` calls are idempotent. Including audit logs, metrics, notifications, and response timestamps may show the two calls differ.

A practical contract typically identifies the business state that must remain idempotent, while documenting auxiliary events permitted to emit and how they are deduplicated.

### 3.2. Idempotent Results Do Not Require Identical Responses

A `PUT` API may return `200` on the first request and `204` or another response subsequently. HTTP idempotence refers to intended effects on the resource, not identical response bytes.

### 3.3. Idempotence Can Depend on Context

`setExpiration(now + 1 day)` is non-idempotent if every retry reads a fresh `now`. If the timestamp is computed once and passed as a fixed parameter, writing the same expiration can be idempotent. Tests must freeze the clock or pin inputs when checking this rule.

## 4. Idempotent Commands vs. Non-Idempotent Commands

Compare several operations:

| Operation | Idempotent? | Reason |
|---|---|---|
| `set status = PAID` | Usually yes | Repeatedly assigning the same value keeps the same state |
| `ensure index exists` | Yes if designed right | If already present, no duplicate index is created |
| `DELETE resource by ID` | Yes for target state | After the first run, the resource is absent; status code may differ |
| `increment balance by 10` | No | Each call adds another 10 |
| `append event` | No without deduplication | Each call appends another event |
| `create resource with stable ID if absent` | Yes if atomic | Retries do not create a second resource |
| `send email` | Not by default | Each invocation can send another email |

### 4.1. Declarative "Ensure" Instead of Imperative "Increment"

If the target is for a counter to equal 5, the specification should state `desiredCount = 5`, letting a controller read current state and set it to 5. Issuing `increment()` five times easily breaks under retries or concurrent runs.

### 4.2. Upserts and Unique Constraints

`INSERT ... ON CONFLICT DO UPDATE` can support safe repeated operations when keys and update expressions are carefully designed. Unique constraints prevent duplicate records with the same identifier, yet do not automatically make every update idempotent. For instance, `counter = counter + 1` in the update branch still increments on every retry.

## 5. Retries, At-Least-Once Delivery, and Idempotency Keys

In distributed systems, timeouts never prove an operation did not occur. The server may have committed while the response got lost. Client retries can resend the exact same command.

A common pattern attaches a stable idempotency key to one business intent:

```text
POST /payments
Idempotency-Key: order-812-payment-attempt-1
```

The server persists the key alongside the processing outcome inside a transaction or atomic mechanism. Upon receiving an already-processed key, the server returns the stored result instead of creating a new payment.

### 5.1. Keys Must Represent One Intent

Keys must not be regenerated randomly on each retry. They must be created at the boundary of the business operation and remain stable across retries. Distinct intents must use distinct keys.

### 5.2. Payload Conflicts

If the same key arrives with a different payload, the server should reject it or follow a clear conflict policy. Never silently return the old payload's outcome for a new command.

### 5.3. Store Idempotency Records and Side Effects in the Same Boundary

If the server records the idempotency key yet crashes before committing payment, or commits payment before saving the key outcome, retries cause inconsistent state. Use transactions or an appropriate outbox/inbox workflow to record both command and effect atomically within the system's capabilities.

### 5.4. Retention and Key Expiration

Purging idempotency records too early lets late retries duplicate side effects. Key retention must match the retry window, message processing latency, and audit requirements.

## 6. Testing Idempotence of APIs and Command Handlers

A basic test:

1. Set up initial state \(x\).
2. Apply the command once, capturing state \(x_1\).
3. Apply the exact same command again, capturing state \(x_2\).
4. Compare the state contracted to be idempotent: \(x_1 = x_2\).
5. Verify events, notifications, and audits against their own contract.

Do not assert only on HTTP status codes. Read back the resource or inspect the database to verify real effects.

### 6.1. Testing Retries When Server Committed but Response Was Lost

This case is more critical than retrying before the server runs:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant DB as Database
    C->>S: Command + idempotency key K
    S->>DB: Commit effect and result for K
    DB-->>S: Commit OK
    Note over S,C: Response lost on the network
    C->>S: Retry command with same K
    S->>DB: Lookup K
    DB-->>S: Existing result
    S-->>C: Return stored result
```

Tests must prove only one business payment/order/event is created, even when the request executes more than once.

### 6.2. Concurrent Duplicate Requests

Send two simultaneous requests sharing the same key. Only one request may perform the effect; the other must wait, receive the saved result, or receive an in-progress status per contract. Tests must run against a real database/locking mechanism or a test double modeling equivalent atomicity; single-threaded mocks cannot catch race conditions.

## 7. Idempotence in Desired-State Reconciliation

A declarative controller receives desired state, reads observed state, and issues actions to reduce discrepancies.

Example:

```yaml
deployment:
  name: billing-api
  replicas: 3
  image: billing-api:v4
```

The reconciler may:

1. Read the current deployment.
2. Compare replica count and image against desired state.
3. Update only differing fields.
4. Wait for the controller/runtime to observe changes.
5. Re-read and continue if drift remains.

Once state is accurate, subsequent reconciles should become no-ops or read-only checks. This is state-level idempotence.

### 7.1. Reconciliation Is Adjustment, Not a One-Shot Script

An imperative script says "create three replicas." A reconciler says "three replicas are desired." If two currently exist, scale up by one; if four exist, scale down by one; if three exist, change nothing. The same desired state can be reapplied repeatedly to cure drift.

### 7.2. Modify Only Owned Fields

If a controller owns only `replicas`, it must not overwrite `image` managed by another controller. Field ownership and conflict policies are part of semantics; without them, multiple reconcilers can endlessly overwrite each other and never converge.

## 8. Defining Convergence and Fixed Points

A state \(x^*\) is a fixed point of an adjustment operator \(R\) if:

\[
R(x^*) = x^*
\]

The system has reached stability: further reconciles do not alter target state.

Convergence is stronger than a single successful run. A controller might succeed once while state still lags because the API server has not applied it yet, dependencies are unready, or another actor keeps introducing drift.

### 8.1. Convergence Toward Desired State

Given desired state \(D\) and observed states \(O_n\), convergence forms a sequence:

\[
O_0 \rightarrow O_1 \rightarrow O_2 \rightarrow \cdots \rightarrow D
\]

Not every step monotonically shrinks a simple metric. Intermediate states, retries, rollouts, or dependency waits can occur. Define the terminal condition and time/progress bounds clearly.

### 8.2. Idempotence Does Not Guarantee Convergence

A reconciler hardcoded to set `replicas = 2` is idempotent, yet if desired state demands 3, it settles in the wrong state. A reconciler setting the right desired state while emitting a duplicate audit resource on every pass may converge on workload state yet remain non-idempotent system-wide.

### 8.3. Convergence Requires Environmental Preconditions

Convergence generally assumes stable desired state, eventually available dependencies, non-permanent permission denials, continuous controller execution, and absence of endlessly conflicting actors. Tests must document assumptions and verify failure modes when those assumptions break.

## 9. Testing Convergence Across Multiple Reconcile Rounds

Do not call `reconcile()` once and assert success. Simulate multiple rounds:

1. Initialize drifted observed state.
2. Run reconcile.
3. Apply actions against a fake API or test environment.
4. Update observed state with simulated realistic delay.
5. Run the next cycle.
6. Verify desired state is eventually reached within cycle/time limits.
7. Run one extra cycle and verify no uncontracted changes occur.

Pseudocode test example:

```java
for (int attempt = 0; attempt < 10; attempt++) {
    ReconcileResult result = controller.reconcile(desired, fakeCluster);
    fakeCluster.apply(result.actions());

    if (controller.isConverged(desired, fakeCluster.observe())) {
        break;
    }
}

assertTrue(controller.isConverged(desired, fakeCluster.observe()));
```

This is a simple model test. For asynchronous systems, control schedulers/clocks and wait on conditions using bounded polling with deadlines rather than assuming synchronous immediate effect.

### 9.1. Testing No-Op Behavior After Convergence

After reaching desired state, run reconcile several more times. Verify no new resources are created, generations do not bump needlessly, duplicate notifications are not sent, and timestamps are not continually rewritten unless required.

### 9.2. Testing Drift After Convergence

Mutate observed state externally, such as scaling a deployment down to 1 replica. The reconciler must detect drift and restore 3 per policy. Once recovered, subsequent rounds must stabilize again.

## 10. Eventual Consistency and Observation Conditions

In distributed systems, a successful write does not imply every read replica or controller cache observes the update immediately. A reconciler reading stale state might repeat an action already sent.

Tests should simulate:

- Confirmed writes where read models lag behind.
- Events arriving before or after state updates.
- Caches returning stale versions.
- API timeouts despite server-side commits.
- Controllers receiving the same event repeatedly.
- Two overlapping reconcile cycles.

### 10.1. Versions, Generations, and Resource Versions

Using versions or compare-and-set detects state changes since the last read. If an update based on a stale version is rejected, the controller must re-read and compute new actions instead of blindly overwriting newer state.

### 10.2. Never Use Fixed Sleeps as Proof of Convergence

A `sleep(5 seconds)` may pass on a fast machine and fail in slow CI. Use condition polling with deadlines, fake clocks, or events/latches to await desired conditions.

## 11. Partitioning: What Does Splitting Data Change?

Partitioning divides a dataset or workload into segments for parallel, distributed, or isolated processing. Splitting can be by:

- Key hash.
- Value ranges (range partitioning).
- Time (time partitions/windows).
- Tenant or geographic region.
- Batch size or element count.
- Storage-defined shards.

A partition-correct computation defines how records map to partitions, how boundary records behave, and how partial results combine.

### 11.1. Partitioning Is Not Just a Performance Optimization

If stateful operators maintain state per partition key, changing the partition key or partition count can route keys to different workers. Migration/checkpoints and state-transfer rules are required, not just changing worker counts.

### 11.2. Logical Partitions vs. Physical Shards

A logical partition is how a specification divides the data domain. A physical shard is how the engine stores or places data. One logical partition can span multiple shards, and physical layout can change while query semantics stay intact.

## 12. Partition Invariance: Re-Partitioning Does Not Change Results

For decomposable computations, the global result can be computed as partial results per partition and then merged.

Sum example:

\[
\operatorname{sum}(A \cup B) = \operatorname{sum}(A) + \operatorname{sum}(B)
\]

This assumes A and B form a proper partition: zero dropped elements and zero double-counted elements.

Partition invariance demands results remain unaffected by valid partitioning choices within committed semantics. It does not mean every algorithm can be split arbitrarily.

### 12.1. Associative Operations

Associativity allows regrouping partial results flexibly:

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Non-overflowing integer sum, min, max, and count are common examples. If the merge operation is non-associative, altering reduction trees can change outcomes.

### 12.2. Commutative Operations

When partition or merge order varies, commutativity ensures results stay order-independent:

\[
a \oplus b = b \oplus a
\]

Not every associative operation is commutative. String concatenation is associative but non-commutative; merging must therefore preserve order.

### 12.3. Ordered Results Require Order-Aware Merging

If a specification demands sorting, each partition can produce sorted runs merged via a global comparator. Concatenating partition outputs in completion order is wrong. Keys, tie-breakers, and ordering contracts must be preserved.

## 13. Choosing Partition Keys and Stability

Partition keys dictate where records travel. A good key typically:

- Remains stable across runs and versions.
- Distributes load evenly enough for expected workloads.
- Colocates records that benefit from local coordination.
- Avoids exposing sensitive data in partition names or routing.
- Has explicit semantics when null or missing.

### 13.1. Hash Partitioning

Hash partitioning routes using a key hash. Tests must confirm identical keys always route consistently within a hash version/configuration. If the hash algorithm or partition count changes, records may shift shards; systems need migration or dual-read/write strategies.

### 13.2. Range Partitioning

Range partitioning splits by value intervals. Test lower/upper bounds, inclusivity, timezones for time keys, and gaps/overlaps between partitions. A record exactly on a boundary must be assigned precisely once.

### 13.3. Composite Keys

Partitioning by `(tenantId, customerId)` prevents mixing tenants while colocating customer data. Define canonical encoding and field ordering; naive string concatenation can collide, such as `("ab", "c")` vs. `("a", "bc")`.

## 14. Boundaries, Nulls, Empties, and Duplicates Under Partitioning

Many partitioning bugs hide in edge cases:

- Empty input datasets.
- Empty partitions or single-element partitions.
- Null or missing keys.
- Values sitting right on range boundaries.
- Duplicate keys or duplicate events.
- Late records arriving after windows/partitions close.
- One partition holding data while another loses connectivity.
- Partition IDs shifting after scale-out.

Tests must verify each record is assigned the exact contracted number of times: once for exclusive partitions, or deliberately replicated if replication is declared.

### 14.1. Empty Partitions and Identity Elements

Reductions require appropriate identity elements. Sum has identity 0; product has 1; concatenation has an empty sequence. If an operator has no identity, the API must handle empty inputs explicitly rather than fabricating dummy values.

### 14.2. Duplicate Inputs

Under at-least-once sources, the same event can appear multiple times. Proper partitioning alone does not deduplicate. Event IDs, deduplication state, or idempotent operations are needed per business requirements.

## 15. Partial Aggregation and Merging Results

Some aggregations compute locally before merging:

| Output | Partial State | Merge Strategy |
|---|---|---|
| Count | Local count | Sum counts |
| Sum | Local sum | Sum partial sums |
| Min/Max | Local min/max | Take global min/max |
| Average | `(sum, count)` pair | Sum totals and counts, then divide |
| Exact distinct count | Value set or dedup structure | Union and deduplicate |
| Exact median | Full order/distribution info or exact algorithm | Cannot simply take median of medians |

### 15.1. Averages Cannot Merge by Averaging Averages

If partition A has 2 values averaging 10 and partition B has 100 values averaging 20, the global average is not `(10 + 20) / 2`. Merge `(sum, count)` pairs to compute the weighted average.

### 15.2. Distinct and Median Need Special State

Counting distinct values locally and summing overcounts keys appearing across partitions. Local medians cannot yield the exact global median. Global shuffles, mergeable sketches with published error bounds, or exact algorithms are required.

### 15.3. Floating-Point and Reduction Order

Floating-point addition is not strictly associative. Repartitioning or reordering merges can alter low-order bits. If the contract accepts tolerances, test with appropriate absolute/relative bounds. If exact/reproducible results are required, use decimals/fixed-point or a deterministic reduction order.

## 16. Testing Partition Invariance Across Multiple Splits

A strong strategy executes the exact same input across multiple partition layouts:

1. Run a single partition as the baseline.
2. Split evenly into 2, 3, 7, or random partition counts.
3. Reverse partition order and merge order.
4. Create empty partitions and heavily skewed partitions.
5. Compare outputs per contract: exact equality, multiset equality, or tolerance.
6. Repeat with duplicates, nulls, and boundary values.

If a computation is declared partition-invariant, all valid splits must produce equivalent results. Otherwise, tests must confirm the engine rejects unsupported splits or demands specific ordering/state keys.

### 16.1. Metamorphic Relation for Partitioning

A metamorphic test takes input X, creates distinct partitions `P1(X)` and `P2(X)`, and checks:

```text
merge(map(localAggregate, P1(X)))
    == merge(map(localAggregate, P2(X)))
```

This relation holds only when local aggregates and merges are properly designed for that decomposition.

### 16.2. Test Coverage for Partition Boundaries

For range partitioning, place data right before, exactly at, and right after every boundary. For hash partitioning, test diverse keys, hash collisions, and hash version changes. For time partitioning, test timezones, daylight saving transitions where applicable, missing timestamps, and late events.

## 17. Java Streams and Spliterators: Testing Source Splitting

Java Streams can run sequentially or in parallel. Parallel streams typically divide sources via `Spliterator.trySplit()`; split behavior depends on source characteristics.

A source declaring `SIZED`/`SUBSIZED` with balanced splitting supports efficient parallelism. Sources hard to split or order-dependent may parallelize poorly.

Example reduction:

```java
long total = values.parallelStream()
    .mapToLong(Integer::longValue)
    .sum();
```

Within non-overflowing ranges, the sum stays independent of splitting. Custom reductions must use identities and accumulators/combiners with proper associative semantics.

### 17.1. Never Mutate Shared Mutable State in Parallel Pipelines

The following is unsafe:

```java
List<Integer> output = new ArrayList<>();
values.parallelStream().forEach(output::add);
```

Multiple workers may call `add` concurrently on `ArrayList`. Use proper collectors or appropriately designed concurrent structures. Collectors must also declare accurate characteristics.

### 17.2. Ordered vs. Unordered Streams

Some operations preserve encounter order; others can relax order via `unordered()` to enable optimizations. If the output contract demands order, tests must assert ordered equality. If only a multiset is required, never assert incidental parallel execution ordering.

## 18. Stateful Streams and Repartitioning

Operators like windows, sessions, deduplication, stream-stream joins, and running aggregates keep state by key or time. Repartitioning can migrate keys across workers.

For stateful operators to remain correct across scaling or restarts, ensure:

- Stable key serialization and partition mapping.
- State checkpoints paired with source offsets/positions.
- State restoration and migration rules when partition counts change.
- Watermark/event-time contracts for late events.
- Deduplication horizons and retention policies.
- Coordination during key handoff from old to new workers.

If two workers process the same key simultaneously during a rebalance, non-atomic handoffs can duplicate updates or lose state.

## 19. Data Skew, Hot Keys, and Stragglers

Partition correctness and partition balance are distinct concerns. A calculation can be accurate yet painfully slow because one partition holds most of the data.

For instance, 90% of orders belong to one tenant. Hash partitioning by tenant routes most workload to a single worker.

### 19.1. Detecting Skew

Measure:

- Records/bytes per partition.
- Processing time per partition.
- Queue depth and spills.
- CPU/memory per worker.
- Most frequent keys.
- Wait time for the slowest worker (*straggler*).

### 19.2. Salting and Two-Stage Aggregation

You can salt keys to spread a hot key across subgroups, compute partial results, and then merge by the original key. This works only for combinable aggregates and requires accurate final merging.

### 19.3. Never Trade Away Semantics for Balance

Never split a key that carries sequential state or order-dependent side effects unless the engine provides proper merge/ordering protocols. Load balancing must preserve per-key semantics.

## 20. Exactly-Once, At-Least-Once, and Idempotence

Delivery guarantees are not synonymous with idempotence.

- **At-most-once:** messages may be lost but are not redelivered under chosen semantics.
- **At-least-once:** messages may arrive multiple times; consumers must deduplicate or execute idempotent effects.
- **Exactly-once processing/effect:** some systems provide guarantees within a specific transaction/state boundary; check the guarantee's exact scope carefully.

End-to-end exactly-once across external systems outside a shared transaction generally requires extra protocols such as transactional outbox/inbox, idempotency keys, or sinks supporting coordinated commits. A configuration flag labeled "exactly once" does not magically make email, payment gateways, and databases commit atomically together.

### 20.1. Testing Duplicate Delivery

Emit the same event ID multiple times, both concurrently and across restarts. Verify the business effect executes once per contract while offsets/acks/checkpoints advance properly.

### 20.2. Testing Crashes Between Effect and Acknowledgement

Simulate a worker committing an effect and crashing prior to acknowledgment. Upon redelivery by the broker, the consumer must recognize the already-processed event or the sink must ensure idempotent writes.

## 21. Property-Based Testing for Idempotence and Partitioning

Property-based testing generates varied inputs to verify invariants instead of relying solely on a few fixed examples.

### 21.1. Idempotence Property

For command \(c\) and state \(s\):

\[
apply(c, apply(c, s)) = apply(c, s)
\]

Generators should span diverse states: existing/absent resources, null fields, old/new versions, duplicate events, and boundary payloads.

### 21.2. Partition Property

Generate input X, generate diverse valid splits into partitions, execute local computation and merge, and compare against a reference implementation over all of X.

### 21.3. Convergence Property

Generate desired state D and observed state O. Iterate reconcile inside a stable environment model, apply actions, and verify a fixed point is reached within bounds. Run an extra round to confirm no-op behavior.

### 21.4. Shrinking and Bug Reproduction

When a property fails, the framework can minimize the failing input. Save seeds and minimized cases to turn bugs into permanent regression tests.

## 22. Model-Based and Stateful Testing

Reconcilers or message consumers can be tested via a state machine model:

```mermaid
stateDiagram-v2
    [*] --> Drifted
    Drifted --> Reconciling: reconcile
    Reconciling --> PartiallyApplied: transient failure
    PartiallyApplied --> Reconciling: retry
    Reconciling --> Converged: desired state reached
    Converged --> Drifted: external mutation
    Converged --> Converged: no-op reconcile
```

A test generator emits action sequences: update desired state, mutate observed state, API timeout, duplicate event, worker restart, checkpoint replay, and reconcile. After every step, verify invariants such as zero duplicate resource IDs, staying within quotas, and eventual convergence once transient errors stop.

### 22.1. Concurrent State Machines

Run two reconcilers or two consumers concurrently on the same key. Verify optimistic locking, leases, or compare-and-set prevent invalid overwrites. If the contract specifies last-writer-wins, verify that policy without assuming completion order.

### 22.2. Linearizability vs. Eventual Consistency

An API may require each operation to have a linearization point, or require only eventual convergence. Tests must match the contracted consistency level. Never use immediate assertions on an eventually consistent system; conversely, never use eventual polling to mask linearizability violations.

## 23. Failure Injection and Chaos Testing

These properties are truly verified only when faults happen at awkward moments:

- Crash before writing state.
- Crash after commit but before response/ack.
- Network timeout with ambiguous commit outcome.
- Worker disconnecting mid-partition.
- Concurrent retries with the same idempotency key.
- Rebalance while a stateful operator is mid-processing.
- One partition slowing down or temporarily losing data.
- Reconciler restarting repeatedly.
- Desired state changing between two reconcile rounds.
- Cleanup/compensation failing.

Failure injection should use seeds, bounded scope, and clean test teardown. Chaos testing on real environments needs explicit blast radius limits and kill switches.

## 24. Measuring Convergence and Partition Quality

A test suite may pass correctness while the system converges too slowly or partitions skew badly.

Metrics to track:

- Reconcile cycles to fixed point.
- Time from desired-state update to convergence.
- Retry counts and transient/permanent errors.
- Repeated actions producing no change.
- Duplicate events deduplicated.
- Record/byte skew between largest and average partition.
- Fastest vs. slowest worker runtime.
- Shuffle bytes, spills, and state sizes.
- Hot key counts and queue lag.
- Checkpoint/restore duration and state migration failures.

### 24.1. Set Thresholds by Workload

Convergence latency or partition skew thresholds must match SLAs and realistic data distributions. A partition twice the average size may be harmless for one workload and dangerous for another.

### 24.2. Correctness and Performance Are Separate Gates

Never treat fast performance benchmarks as proof of partition correctness. Conversely, accurate outputs stalled indefinitely by one worker on a hot key remain an operational failure. Report both groups separately.

## 25. Testing Matrix by Declarative System Type

| System | Idempotence | Convergence | Partition Correctness |
|---|---|---|---|
| SQL/data pipeline | Upserts, transaction retries, event dedup | Incremental materialization catches up to accurate state | Partial aggregates, shuffles, range/hash partitions |
| Java Stream | Pure mappers/reducers, no repeated side effects | Finite pipelines finish; stateful processes checkpoint | Parallel split/merge, ordering, associative combiners |
| Logic/rule engine | Rule firings avoid unintended duplicate facts | Forward/backward chaining reaches closure or fixed point | Splitting facts/rules by dependency, merging facts and conflicts |
| Constraint solver | Repeated solves with same model do not corrupt state | Solver finds solutions or UNSAT/UNKNOWN within bounds | Splitting search spaces and merging solutions/bounds accurately |
| Desired-state controller | Repeated apply/ensure creates no duplicate resources or effects | Reconcile heals drift and achieves desired state | Partitioning resources/keys while respecting dependencies and ownership |

Each engine type has distinct semantics. Do not blindly apply a "call twice" test across every system without clarifying state, effects, partition contracts, and convergence preconditions.

## 26. Design and Testing Checklist

1. Which state is contracted to be idempotent: resource state, database state, or also events/effects?
2. Which inputs/contexts must stay fixed when testing idempotence?
3. Can retries occur after commit but before response/ack?
4. Are there stable idempotency keys and payload-conflict policies?
5. Do deduplication records share transaction/effect boundaries with adequate retention?
6. Does the reconciler have a clear fixed point and stable desired state?
7. Which environmental preconditions are needed for convergence: dependencies, permissions, schedulers, and other actors?
8. After convergence, do extra reconciles become no-ops?
9. Is drift detected and repaired per ownership policy?
10. Are partition keys stable and reasonably balanced?
11. Is every record routed the contracted number of times; how are boundaries, nulls, and empty partitions handled?
12. Do local aggregates and merges have proper associativity, commutativity, and identities?
13. Are averages, distincts, medians, ordering, and floating-point values merged accurately?
14. Does repartitioning require state migration/checkpoints?
15. Do hot keys and stragglers have metrics, mitigations, and limits?
16. Have duplicate delivery and crashes between effect and ack been tested?
17. Are property-based, metamorphic, and model-based tests in place?
18. Is failure injection covering timeouts, retries, restarts, and concurrency?
19. Are single-boundary exactly-once guarantees distinguished from end-to-end side effects?
20. Are correctness, convergence latency, and partition balance reported separately?

Testing idempotence, convergence, and data partitioning confirms that a declarative specification stays accurate under repeated application, crash recovery, or distributed execution across workers. Idempotence protects state against retries; convergence ensures reconcilers reach fixed points matching desired state; partition correctness guarantees local work and merges preserve semantics across splits. Explicitly verify side effects, duplicate delivery, consistency, boundaries, ordering, and non-associative aggregations. Combining property-based testing, model-based testing, failure injection, and operational metrics catches both logical bugs and stability failures under realistic workloads.
