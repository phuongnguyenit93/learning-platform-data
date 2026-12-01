# Separating data correctness results from fast performance results

A Java endpoint reading an order from NoSQL in just **5 ms** is not automatically a good endpoint. It could be reading from an uninvalidated cache or a lagging replica that has not caught up with the just-completed write. Conversely, a write returning in **200 ms** can be the right choice if it enforces version checks, preserves inventory invariants, and guarantees contracted durability. **Fast** and **correct** are two orthogonal properties; they require separate measurements, separate evidence sources, and separate acceptance gates.

Imagine this experiment:

```text
10:00:00.000  API writes order O1: status=PAID, revision=7.
10:00:00.050  API returns HTTP 200.
10:00:00.060  User reads O1 via read endpoint.
10:00:00.065  Read endpoint returns status=PENDING, revision=6.
```

The read path shows a gorgeous p99, zero HTTP errors, and high throughput. Yet if the contract promises that the writer sees their own write, the test **failed data correctness**. If the system only promises eventual consistency within a published freshness window, the read may be valid **within that budget**, provided tests assert the actual contract rather than silently tightening or loosening it.

This lesson in **NoSQL Databases → Correctness Testing**, titled **Separating data correctness results from fast performance results**, walks through designing an evaluation process where:

1. **Correctness** checks state, operation histories, invariants, consistency, access control, and business effects.
2. **Performance** measures throughput, latency, resource cost, and SLO compliance under a defined workload.
3. **Decisions** approve a change only when both mandatory gates pass—or when explicit exceptions are formally approved rather than buried in a composite score.

Crucially, both must be measured over **identical semantics and scope**. Speeding up an endpoint by removing a transaction, lowering write concern, dropping an authorization predicate, or serving stale cache is not a valid performance optimization if it breaks the contract.

> **Principle:** A fast benchmark never serves as proof of correct data. Equally, a data-correctness test does not prove production capacity. Measure independently, keep thresholds transparent, and document full load, consistency, retry, environment, and oracle conditions.

---

## 1. Correct results and fast results are two distinct dimensions

**Data correctness** answers:

- Did the query return the exact set of records and values allowed at the valid read point?
- Did the write protect business invariants?
- Did a timed-out request truly not commit?
- Did retries or CDC redeliveries duplicate side effects?
- Are deletes observed and protected against resurrection by stale events?
- Can one user read another tenant's data?
- Were all promised consistency guarantees upheld?

**Performance** answers:

- How long does each operation class take (p50/p95/p99)?
- How many *logical operations* per second does the system complete?
- How much CPU, memory, IOPS, network, RCU/WCU, or storage is consumed?
- How do retries, queues, hot partitions, and lock/CAS contention inflate latency?
- Under traffic spikes or node failures, do SLOs still hold?

Any combination is possible:

```text
CORRECT but SLOW
FAST but INCORRECT
CORRECT and FAST
INCORRECT and SLOW
```

There is no valid reason to rank `FAST but INCORRECT` ahead of `CORRECT but SLOW` in systems with strict data requirements.

## 2. Two-axis acceptance gate table

| Data correctness | Performance | Engineering conclusion |
| --- | --- | --- |
| PASS | PASS | Eligible for release if other safety conditions pass |
| PASS | FAIL | Keep correctness; optimize access path, resources, or workload before releasing |
| FAIL | PASS | **Reject** regardless of stellar latency |
| FAIL | FAIL | Reject; prioritize restoring safety first |
| INCONCLUSIVE | PASS | Insufficient evidence; never assume correct |
| PASS | INCONCLUSIVE | Missing capacity/SLO proof |
| RECOVERING | PASS on one sample | Not yet ready to declare full system health |

**Never average two scores into one number.** For instance, `Correctness 0/1` and `Latency 100/100` cannot be blended into `overall=99%` and shipped.

## 3. Define test contracts before writing tests

Every operation must carry both a **behavior contract** and a **performance contract**.

Example `GET /orders/{orderId}`:

```yaml
operation: "orders.get"
dataContract:
  identity: "tenantId + orderId"
  authority: "orders source or approved revisioned view"
  authorization: "user must belong to tenant"
  readConsistency: "read-your-writes for owner session"
  fields: ["status", "amountMinor", "revision"]
  missingRecord: "404 only when absence is authoritative"
performanceContract:
  workloadClass: "single-order lookup"
  targetP99: "<product-approved-threshold>"
  minCompletedLogicalRps: "<capacity-target>"
  maxErrorRate: "<approved-budget>"
  measurementWindow: "<declared>"
```

This is an illustrative manifest, not an official configuration for a specific framework. Product/SLOs define real thresholds; never treat placeholder values as universal NoSQL standards.

Without an explicit contract, benchmarks easily get “optimized” simply by doing less work.

## 4. A valid contract may permit stale data

**Eventual consistency** does not mean broken; nor does it mean “arbitrarily stale forever”.

Example contract:

```text
After an acknowledged write:
    authoritative GET by operation ID reflects it.

Materialized search view:
    may lag source, but freshness age must stay below
    product-approved bound under declared conditions.
```

Under that contract:

- An authoritative `GET` returning a stale revision after ACK is likely wrong.
- A `SEARCH` projection showing an old revision 200 ms after ACK may be valid.
- A `SEARCH` view holding an old revision for 20 minutes likely violates the freshness SLO.
- A cache still serving a deleted record can violate privacy rules even under generally eventual consistency.

Tests must **separate consistency classes by endpoint** instead of applying one uniform rule.

## 5. What makes an independent source of truth — an oracle?

A **test oracle** determines expected outcomes independently of the implementation under test.

Sources:

- A verified sequential business reference model.
- An invariant/unique operation ledger.
- Authoritative receipts and commit positions.
- A consistent snapshot at a fixed cut.
- A simple reference implementation not using the candidate optimization algorithm.
- Independent payment/inventory provider receipts.
- Property-based invariants.
- A linearizability/serializability history checker aligned with the contract.

Avoid:

```text
expected = result of the same NoSQL query under test
```

because if that query omits a filter, both expected and actual will match on the exact same wrong output.

Neither is an arbitrary backup or secondary replica an automatic oracle: you must know what point in time it reflects, whether it is complete, and how it was produced.

## 6. Bad example: fast SQL/NoSQL query missing a tenant filter

An API:

```java
findOrdersByStatus("PAID")
```

gets “optimized” by dropping the `tenantId` predicate from the index query.

Result:

```text
Before:
    p99 = 40ms
    returned only T1 orders

After:
    p99 = 8ms
    returned some T2 orders
```

This is a **security correctness failure**. Despite an 80% p99 drop, the change must be rejected.

Mandatory checks:

- Positive: user T1 sees T1's exact orders.
- Negative: user T1 cannot point-lookup T2's orders.
- Negative: list/search/export/pagination endpoints never leak T2.
- Authorization checks rely on verified server-side tenant context.
- Never trust a client-supplied `tenantId` without membership verification.

Measure performance **only on valid, authorized responses**—never celebrate the speed of serving unauthorized data.

## 7. Bad example: dropping CAS to boost throughput

Originally:

```text
UPDATE inventory
WHERE sku=S1 AND version=7
IF available >= 1
```

after “optimization”:

```text
available = available - 1
```

with no version or availability guard. Under concurrency:

```text
Two writers:
    both see available=1
    both reserve 1
```

This causes overselling or lost updates depending on operation semantics.

A benchmark claiming:

```text
100k successful update requests/second
```

proves nothing about invariants. Ask instead:

```text
How many unique reservations committed?
What is ledger balance?
Did any stock become negative?
Were conflicts rejected correctly?
Were any commits duplicated?
```

Legitimate optimizations include better partitioning, contract-safe batching, reducing hot-key contention, or ledger design—never stripping safety predicates.

## 8. Bad example: ACKing early before meeting durability contracts

An API responds:

```text
HTTP 200 at T1
```

the instant the request enters a local queue, even though the contract promised `200` means durable replicated persistence. When the node crashes at T2:

```text
request acknowledged
write disappears
```

Latency looks great while semantics silently broke.

You *can* adopt `202 Accepted` for asynchronous workflows **when explicitly contracted**:

```text
202 = command accepted durably into queue under stated contract.
200/201 = business operation committed under stated contract.
```

Status codes alone create no durability; measure the real commit/ACK boundary.

## 9. What counts as a “successful operation”?

Benchmarks should never merely tally `HTTP 2xx`.

Classify outcomes accurately:

```text
CORRECT_SUCCESS
CORRECT_REJECTION
BUSINESS_CONFLICT
UNAUTHORIZED_EXPECTED
SERVER_ERROR
TIMEOUT_UNKNOWN
STALE_RESULT
WRONG_RESULT
DUPLICATE_EFFECT
MISSING_EFFECT
INVARIANT_VIOLATION
```

For example, `409 version conflict` can be a **correct outcome** for optimistic concurrency, yet it is not a completed purchase. A `200` carrying wrong state is a correctness failure. A write `timeout` does not automatically mean failed effect because commit may have preceded the dropped ACK.

**Never redefine “success” just to inflate throughput numbers.**

## 10. Logical operations differ from physical attempts

One business request:

```text
POST /orders with operationId O-123
```

can produce:

```text
1 logical business operation
3 client attempts
3 database commands
1 actual durable business effect
```

Track separately:

- `logicalRequests`
- `physicalAttempts`
- `acksReceived`
- `confirmedApplied`
- `confirmedRejected`
- `unknown`
- `duplicatesSuppressed`
- `correctResponses`
- `wrongResponses`

If reported `DB ops/s` spikes due to a retry storm, **business throughput did not necessarily grow**.

## 11. Separating response rate from verified completion rate

Suppose:

```text
Request rate:                1000 logical ops/s
HTTP 200 responses:           980 ops/s
Timeouts:                      20 ops/s
Business receipts committed:  970 ops/s
```

You cannot conclude:

```text
Throughput = 980 correct ops/s
```

before resolving the 20 timeouts and receipt gap. Possible causes:

- Some `200` responses had not actually committed per contract.
- Some timed-out writes had committed.
- Some double effects occurred.
- Receipts lagged behind the read view.
- Measurement windows used mismatched commit boundaries.

Reports should track `verifiedBusinessCompletionsPerSecond` alongside the authoritative source and its measurement lag.

## 12. Common correctness properties

| Property | Question | Example failure |
| --- | --- | --- |
| Uniqueness | One business ID → one effect? | Duplicate payment capture |
| Atomicity | Group of writes commits all-or-nothing? | Order PAID without receipt |
| Durability | ACKed writes survive node loss? | Confirmed write vanishes |
| Isolation | What state do concurrent txns observe? | Write skew |
| Lost-update safety | Do writers blindly overwrite each other? | Stale version overwrites newer |
| Idempotency | Do retries/redeliveries double effects? | Stock deducted twice |
| Read-your-writes | Does the writer see its own update? | Reads stale revision |
| Monotonic reads | Can a session move backwards in revision? | Later read returns older state |
| Consistent prefix/ordering | Are updates seen in valid causal order? | PAID reverts to PENDING |
| Eventual convergence | Do replicas/projections catch up? | Unbounded lag growth |
| Delete semantics | Can deletes resurrect? | Old event revives deleted record |
| Tenant authorization | Enforced scopes and roles? | T1 sees T2 |
| Schema/codec | Do values preserve exact meaning? | Decimal scale corruption |
| Referential/business invariant | Do cross-record rules hold? | Refund > captured amount |

Not every store offers every property at the same strength. **Specify the exact contract first**, then verify it.

## 13. Linearizability and serializability are not speed metrics

**Linearizability** requires every operation to appear to take effect instantaneously between invocation and response while preserving the real-time order of non-overlapping operations.

History:

```text
W(7) invoked -------- returns SUCCESS
                              R invoked ---- returns 6
```

If `R` targets the same key, does not overlap `W`, and the contract is linearizable, `R=6` violates it.

**Serializability** guarantees transaction outcomes match some valid serial execution order without necessarily preserving real-time ordering across non-overlapping transactions. **Strict serializability** combines serializability with real-time order.

Never measure linearizability by “p99 < 10ms”. Use a history checker with invocation/response records and an oracle/state model.

## 14. Eventual consistency tests must check convergence, not a single read

Experiment:

```text
Write revision 10 committed at W.
Poll projection until revision >=10.
```

Measure:

- `visibilityDelayMs` for revision 10.
- Fraction of updates meeting the freshness bound.
- Fraction failing to converge before the deadline.
- Lag distribution by tenant/partition.
- Delete visibility latency.
- Read-model gaps or poison events.
- Behavior across failovers/replays.

When a contract allows eventual visibility, a stale read immediately post-ACK need not be a correctness failure. Failing to converge—or staying stale indefinitely—*is* a failure.

Never patch flaky eventual tests with `Thread.sleep(5000)` and a single final assert: that discards the freshness distribution.

## 15. Always record where reads were served

Results may come from:

```text
Primary
Replica
Multi-Region replica
Materialized view
Secondary index
Search engine
Redis cache
Application in-memory cache
```

Each read path carries different consistency guarantees.

Example:

```text
Write source at revision 20.
Read API uses cache revision 18.
```

If the API carries `minRevision=20`, the cache must:

- Serve a record with revision ≥ 20; or
- Fall back to an authority that can satisfy it; or
- Explicitly indicate not-yet-ready per contract.

Never count `cache hit = success` if the cached entry violates revision/freshness requirements.

## 16. Read-your-writes and session tokens

Design pattern:

```text
POST /orders/O1
-> committed revision 12
-> returns minRevision=12

GET /orders/O1 with minRevision=12
-> must return revision >=12 or explicit incomplete status
```

Requirements:

- Authoritative, trusted tokens/sequences from the source.
- Clients must not spoof higher versions to bypass checks.
- Scope tokens by tenant, key, and session.
- Define timeouts/fallbacks when replicas lag behind.
- Test across network failovers and caches.
- Never conflate per-collection local revisions with globally comparable timestamps.

If the database engine provides native causal session tokens, use the supported API instead of inventing unenforced custom string tokens.

## 17. Monotonic reads under load balancing

Within one session:

```text
Read 1 via replica A: revision 9.
Read 2 via replica B: revision 7.
```

If the contract guarantees monotonic reads, this is a bug even if both requests finished in 4 ms.

Checks:

- Attach session IDs / `minObservedRevision`.
- Track read sequences per session.
- Log target replica/region/route.
- Test across failovers and reconnects.
- Verify cache invalidation behavior.
- Separate cross-user eventual staleness from same-session monotonic guarantees.

Never rely solely on aggregate replica p99s; inspect **per-session histories**.

## 18. Transaction correctness differs from raw command throughput

A transaction doing:

```text
Debit account A.
Credit account B.
Record transferId.
```

where a benchmark reports only:

```text
2 updates completed in 1ms each
```

proves none of:

```text
A+B balance conserved.
transferId exactly once.
Either both effects committed or neither.
```

Systems lacking cross-partition transactions require different workflows (ledgers, sagas, outboxes, compensation) and matching oracles. **Never benchmark transaction success by summing primitive write throughput.**

## 19. Unknown commit outcome is a normal distributed-system state

Timeline:

```text
Client sends PUT operationId=O-9.
DB commits.
Connection drops before ACK.
Client sees timeout.
```

From the client's perspective, the outcome is **UNKNOWN**, not definitely failed.

Proper tests must:

1. Keep `operationId` stable.
2. Record every attempt and timeout.
3. Query the authoritative receipt/ledger.
4. Classify `APPLIED`, `NOT_APPLIED_CONFIRMED`, `UNKNOWN`.
5. Avoid non-idempotent retries carrying a brand-new `operationId`.
6. Assert exactly one business effect occurred.
7. Track reconciliation latency instead of hiding it inside successful request latency.

Reporting only requests that received an ACK creates **survivorship bias**.

## 20. Fast failures are still failures

A cache layer might return:

```text
404 NOT_FOUND in 1ms
```

while the record already exists at the authority. Another service might return:

```text
429 THROTTLED in 2ms
```

while effective completions drop near zero.

Report explicitly:

```text
latency by outcome class
logical completion rate
error/reject/timeout ratios
correctness violations
```

Never report p99 of only `HTTP 200` responses as “API p99” when significant traffic rejects or times out. Track **full logical-request latency** and **time-to-resolve UNKNOWN** alongside fast-path metrics.

## 21. Fast success rates do not replace freshness

A pipeline:

```text
Write source -> outbox -> CDC -> read model.
```

might exhibit:

```text
Source write p99 = 10ms.
Read model query p99 = 5ms.
CDC lag = 45min.
```

Both individual p99s look healthy while the UI serves 45-minute-old state. Track at least three metric groups:

1. Source write latency and correctness.
2. Projection visibility/freshness latency.
3. Read-model query latency and correctness.

**Per-service latency never tells you end-to-end commit-to-visible latency.**

## 22. Dual-gate targets by operation

| Operation | Correctness gate | Performance gate |
| --- | --- | --- |
| Get order by ID | Valid tenant, valid revision/freshness | p99 per request cohort |
| List orders | Zero missing/duplicate errors, stable sort/page | p99 and read amplification |
| Create order | Unique business ID, durable receipt | Confirmed completions/s |
| Reserve inventory | No overselling, no duplicate reservations | p99 and conflict rate |
| Capture payment | Unique provider/ledger ID | Completion time + reconciliation |
| Delete user data | Delete/tombstone never resurrects | Time-to-invisible + propagation |
| Consume CDC event | Idempotent effect, zero gaps | Lag/drain rate |
| Update projection | Source revision ordering | Visibility delay distribution |
| Restore backup | Exact data + business invariants | RTO and verification duration |
| Failover | Zero lost acknowledged writes | Recovery latency/availability |

Every row carries **two distinct acceptance columns**. Neither column substitutes for the other.

## 23. A “fast” benchmark may simply be testing the wrong dataset

Example:

```text
Before: 10M records, 10 tenants, realistic skew.
After: 100k records, one tenant, all fits in cache.
```

Lower latency here proves nothing about production improvement.

Hold constant or explicitly record:

- Dataset size/cardinality.
- Key distribution and hot partitions.
- Tenant mix.
- Document/record sizes.
- Index selectivity.
- Read/write ratios.
- Think time, concurrency, and arrival pattern.
- Cache warm/cold state.
- Background compaction/CDC/backup activity.
- Replica topology, regions, and network latency.
- Consistency and durability flags.

Before/after comparisons are meaningful only when these variables are controlled or explicitly documented.

## 24. Correctness evidence does not always live in the HTTP response body

A `POST` endpoint can reply:

```json
{"status":"SUCCESS"}
```

while the outbox never committed or the PSP charged twice.

Correlate across:

```text
HTTP response
authoritative DB receipt
unique business operation ID
source record state/revision
outbox event
external provider receipt
consumer applied marker
```

In eventually consistent pipelines, inspect **the same logical cut/checkpoint** before comparing, so legitimate propagation lag does not trigger false mismatches.

## 25. Keep test oracles free of shared SUT bugs

Risk:

```text
App writes amountMinor using a buggy decimal converter.
Test oracle uses the same converter library.
Expected and actual both wrong.
```

Mitigations:

- Build a simple, independent reference model.
- Derive golden vectors directly from business specs.
- Cross-check round-trips using an alternate representation.
- Compare against independent ledger/provider receipts.
- Write constrained property-based generators.
- Maintain versioned schemas and golden fixtures.
- Cross-verify sums/IDs with separate tooling when warranted.
- Review canonicalization logic carefully.

An oracle must be independent enough to catch implementation bugs rather than echoing them.

## 26. Verify both layers: value equality and invariant equality

**Value equality:** source and target agree on every logical record:

```text
O1 amount=10000, status=PAID, revision=8
```

**Invariant equality:** collections of records collectively obey business laws:

```text
captureIds unique.
refundSum <= capturedSum.
inventory available is derived consistently from ledger.
```

Two datasets might match hashes on a subset of fields while missing ledger rows. Conversely, matching total counts or sums can mask two canceling errors.

Verify:

```text
identity set
canonical content
uniqueness
cross-record business rules
```

with explicit dataset scopes and consistency cuts.

## 27. Data correctness with deletes and TTLs

A fast `DELETE`:

```text
DELETE accepted in 3ms
```

is incomplete if caches, search indexes, or replicas continue serving the deleted record.

Depending on contract:

- Create tombstones/deletion generations.
- Verify authoritative delete commits.
- Verify old CDC events never resurrect deleted rows.
- Measure time-to-invisible across every read path.
- Permit eventual lag strictly within approved bounds.
- Verify TTL/retention policies.
- Test privacy erasure workflows specifically.
- Never benchmark delete speed by counting queued delete commands.

Physical tombstones may validly linger; oracles must separate **logical visibility** from **physical garbage collection**.

## 28. Throughput formulas need the right denominator

If within window \(\Delta t\), \(N\) logical operations are **verified correct**:

\[
\mathrm{Goodput} = \frac{N_{\mathrm{correct,confirmed}}}{\Delta t}
\]

Never report:

\[
\frac{\text{all DB attempts}}{\Delta t}
\]

as “business throughput” in the presence of retries, conflicts, and duplicate attempts.

Report side by side:

```text
offered logical requests/s
completed logical requests/s
correct verified business effects/s
database physical attempts/s
incorrect/duplicate/unknown outcomes/s
```

Here **Goodput** strictly means useful work meeting the contract—not every raw database operation that avoided an error.

## 29. Latency measurements must state exact boundaries

A request traverses distinct hops:

```text
T0 client dispatch
T1 load balancer accepted
T2 app dequeued
T3 driver pool acquired
T4 DB executed
T5 DB ACK received
T6 app response written
T7 client response received
T8 authoritative/projection state verified
```

Distinct latencies:

- `client end-to-end latency = T7 - T0`
- `app processing latency = T6 - T2`
- `driver pool wait = T3 - T2` (when timestamps share clock discipline)
- `DB command latency = T5 - T3` (including network round-trip)
- `time to business-confirmed effect` may include reconciliation
- `time to visible projection` spans up to `T8`

Never compare a “5ms DB command” against a “120ms user-visible projection” as the same metric. Benchmarks must name exact start/end timestamps and event definitions.

## 30. p99 cannot replace max, timeout, and failure counts

Histogram:

```text
99% read operations: 10ms.
1% operations: timeout after 30s.
```

Computing p99 only over completed HTTP responses ignores timeouts and reports `10ms`, while 1% of users waited 30 seconds.

Report:

- Attempted, completed, and timed-out logical request counts.
- Timeout latencies recorded as censored values or at the deadline.
- Separate histograms for successes vs. failures.
- Tail percentiles with sufficient sample sizes.
- Maximum/extreme tail and error-budget burn.
- Resolution status of `UNKNOWN` operations.
- Time windows, labels, and sample coverage.

Never hold up `p99=10ms` as proof of system health while error budgets are burning.

## 31. Coordinated omission in load testing

A **closed-loop** load generator sends the next request only after the previous finishes:

```text
send request
wait response
send next
```

When the server stalls for 5 seconds, the generator slows itself down; requests that “should have arrived” never get sent. Resulting latency histograms severely **underestimate** real user pain under fixed offered demand.

An **open-loop** generator with controlled arrival schedules reveals queuing backlogs and true tail latency, provided safety limits and dropped requests are tracked.

Report:

- Offered load schedule.
- Actual dispatched and completed request counts.
- Queue delay.
- Client generator saturation.
- Rate-limiter behavior.
- Coordinated-omission compensation method.
- Timeouts and cancellations.

Never claim “the system sustains 10k RPS” just because the generator targeted 10k when only 4k were actually sent or completed.

## 32. Warm cache vs. cold cache are two different workloads

Benchmark:

```text
Run A: cold cache -> p99 300ms.
Run B: warm cache -> p99 20ms.
```

Concluding index B beats index A without matching cache state is invalid.

Account systematically for:

- Proper warm-up intervals.
- Intentional cold-cache runs where relevant.
- Hot vs. cold key distributions.
- Cache hit ratios.
- OS page cache and object caches.
- JIT/JVM warmup.
- Background compaction.
- GC and memory pressure.
- Search index refresh / read-model lag.

Every optimization must uphold **data freshness and security semantics**; a fast cache hit serving an outdated revision never passes correctness.

## 33. Correctness gates must stay load-independent

Some bugs surface only under high concurrency or pressure, yet correctness criteria must never relax under load.

Example:

```text
At 100 RPS:
    all reservations unique.
At 10,000 RPS:
    one reservation applied twice.
```

A failure under load is still a correctness failure—never reclassify it as “p99 degradation” just because it happened under stress.

Verify the exact same invariants across:

1. Single-threaded unit tests.
2. Real-database integration tests.
3. Controlled concurrent histories.
4. Load/stress/soak runs.
5. Fault injection and failovers.
6. Recovery and replays.

**Passing while idle does not guarantee safety under contention; a short stress test does not prove races cannot exist.**

## 34. Measuring before/after changes with dual gates

Pattern:

```text
Change: add cache for orders.get.

Baseline:
    correctness: PASS
    p99: 120ms

Candidate:
    correctness: FAIL (3.1% reads violate minRevision)
    p99: 8ms
```

Decision:

```text
REJECT candidate.
```

Next steps:

- Implement `minRevision`-aware cache keys or fallbacks.
- Test stale reads under replication lag.
- Re-run correctness suites.
- Once correctness is `PASS`, compare performance to decide on the candidate.

Never silently weaken `minRevision` requirements just to accommodate a cache unless the product contract itself is explicitly revised.

## 35. Configuration selection principle

Given two configs:

```text
Config A: writeConcern stronger, p99 35ms, no acknowledged-loss observed.
Config B: writeConcern weaker, p99 8ms, acknowledged-loss under failover.
```

If the product contract requires Config A's durability, Config B **is outside the feasible optimization space**.

Formalized:

\[
\min_{\theta \in \Theta_{\mathrm{valid}}} \mathrm{Latency}(\theta)
\]

where \(\Theta_{\mathrm{valid}}\) is the set of configurations **satisfying correctness, security, and durability gates**, not every runnable config.

In short: **correctness is a hard constraint**, and performance is optimized strictly within that valid region.

## 36. Different testing levels serve distinct roles

| Level | Primary question | Evidence produced |
| --- | --- | --- |
| Unit test | Do isolated state transitions/rules hold? | Assertions and pure models |
| Property-based test | Do rules hold across generated inputs? | Seeds, minimal counterexamples |
| Integration test | Do driver, schema, indexes, and auth work? | Real database execution |
| Concurrency test | Do races/atomicity preserve invariants? | Interleaving histories, receipts |
| Consistency test | Do session/read guarantees hold? | Invocation/response histories |
| Migration/restore test | Do before/after datasets match? | Counts, hashes, business ledgers |
| Load test | Do SLOs hold under target workload? | Histograms, goodput, resource usage |
| Stress test | How does overload shed/degrade safely? | Error rates, safety checks, recovery |
| Soak test | Do leaks, compaction, or lag accumulate over time? | Long-horizon time series, invariants |
| Chaos/fault test | Do node/network crashes preserve safety? | Durable receipts, recovery proofs |

Never use a fast p99 load run to replace concurrency/consistency tests, nor unit tests alone to claim multi-node failover safety.

## 37. Test datasets must challenge invariants

A dataset containing only:

```text
tenant=T1
status=ACTIVE
amount=100
```

misses most real defects.

Include representative cohorts:

- Multiple tenants, including colliding keys across tenant namespaces.
- Tiny and near-limit large documents.
- `null`, missing, and unknown fields.
- Multiple historical schema versions.
- Decimal and currency rounding edge cases.
- Hot partitions alongside long-tail keys.
- Tombstones, soft deletes, and TTL-expired items.
- Multi-record transactions.
- High-revision entities alongside stale replays.
- Canceled, refunded, and partially fulfilled workflows.
- Unicode, binary IDs, and mixed timestamp precisions.
- Expected authorization-denial cases.

Use seeded generation for reproducibility. Correctness datasets must deliberately pack **hard edge cases** even when rare in live traffic; performance benchmarks may use realistic traffic distributions as long as both are documented.

## 38. Keep business oracles topology-independent

Suppose one service deploys as:

```text
Single node in dev.
Three replicas in staging.
Sharded multi-Region in production.
```

The business rule:

```text
one operationId -> at most one payment capture
```

does not change across topologies. Business invariant oracles must hold regardless of replica count.

By contrast, consistency contracts may vary with topology:

- Session read-your-writes holds only when session tokens accompany requests on supporting paths.
- Cross-region reads may be eventual.
- Transaction scopes may remain bounded by collection/partition.

Record the exact **active topology and contract** on every report—never assume single-node passes imply multi-node safety.

## 39. Model-based testing

Define a clean reference model:

```text
Order state:
    CREATED -> CONFIRMED -> PAID -> FULFILLED
    CREATED/CONFIRMED -> CANCELED under allowed conditions
```

Across a command trace:

```text
create(O1)
confirm(O1)
pay(O1, opPay1)
retryPay(O1, opPay1)
ship(O1)
```

the model predicts expected outcomes and receipts while the NoSQL SUT executes the same steps. Compare:

- Final state.
- Accepted vs. rejected transitions.
- Unique operation receipts.
- External side effects.
- Per-entity revisions.
- Business balances.
- Error classifications.

Models must encode business-approved semantics rather than mirroring production query code line for line.

## 40. Property-based testing

Instead of hardcoding ten scenarios, generate valid and invalid command sequences:

```text
create
reserve
confirm
cancel
retry
timeout
replay
delete
read
```

Assert universal invariants:

```text
same operationId never contributes twice
available inventory never negative under no-oversell policy
revision never decreases
deleted generation rejects stale upserts
one tenant cannot mutate another tenant's key
```

Preserve on failure:

- Random seed.
- Generator version.
- Shrunk minimal failing sequence if supported.
- Database and driver versions.
- Concurrency schedule or event order.
- Starting state and expected oracle.
- Redacted error/timeout messages.

Random failures lacking saved seeds and traces are notoriously difficult to reproduce, especially in distributed systems.

## 41. Metamorphic testing when exact oracles are hard

Sometimes computing exact expected sets is impractical, yet relational transformations remain known.

Examples:

```text
Reordering requests for disjoint keys
    should not change final state of each key
```

or:

```text
Replay the same idempotent event twice
    should have same business effect as once
```

or:

```text
Query pages concatenated
    should match the full ordered result at same snapshot cut
```

Ensure preconditions hold:

- Reorder only **disjoint/independent** operations.
- Compare on the same snapshot/logical cut.
- Use deterministic pagination tie-breakers.
- Exclude concurrent TTL/background writes from frozen-cut checks.
- Verify transformations stay valid under business invariants.

Metamorphic tests excel on huge datasets while complementing—not replacing—explicit invariant assertions.

## 42. Differential testing between two implementations

Compare:

```text
Implementation A = existing trusted path.
Implementation B = candidate optimized path.
```

Pairs include:

- Old query vs. new index-backed query.
- Authority store vs. materialized read model.
- Old driver vs. new driver.
- Single-key update vs. batched write.
- MongoDB vs. DynamoDB migration adapters.
- Old cache vs. revision-aware cache.

Compare canonicalized **logical outputs**:

```text
keys, values, versions, ordering, authorization, semantics
```

and benchmark performance separately.

Remember A is not infallible: if both A and B omit the same business invariant, differential equality stays silent. Always pair with independent invariant tests.

## 43. Query equivalence must verify ordering and pagination

Suppose an “optimization” changes sorting:

```text
Before: sort createdAt DESC, orderId DESC
After:  sort createdAt DESC
```

With few ties, outputs appear identical. Once paginated with tied `createdAt` values, bugs appear:

- Duplicate items across pages.
- Skipped items.
- Unstable cursors.
- Tenant leaks via fallback scans.
- Wrong total counts.

Verify:

- Identical filters and tenant scopes.
- Deterministic sort tie-breakers.
- Compatible snapshot/cursor semantics.
- Valid page tokens after index changes.
- Zero duplicates or omissions across full pagination.
- Correct empty and final-page behavior.
- Documented behavior under concurrent inserts/deletes.

A “faster” query returning fewer records by dropping pages is not an optimization.

## 44. Aggregate correctness goes beyond global totals

A count query:

```text
SELECT count by tenant, status
```

can yield the right total while misattributing groups:

```text
Source: T1 PAID=100, T2 PAID=100
Target: T1 PAID=150, T2 PAID=50
```

Global sum equals 200, yet tenant reporting/isolation is broken.

Verify:

- Per-tenant, per-status, and per-time buckets.
- Deduplication on unique business IDs.
- Grouping key encodings.
- `null` vs. missing group semantics.
- Late events and window boundaries.
- Currency/decimal scaling.
- Delete/retraction handling.
- Consistent source aggregation cuts.

For sampled or approximate aggregates, specify explicit error bounds and confidence intervals instead of asserting exact equality.

## 45. Approximate queries: accurate within promised quality bounds

Approximate counts or vector similarity searches do not return exact deterministic matches.

Example ANN search:

```text
Contract: recall@10 >= approved threshold
          under representative labeled evaluation set.
```

Correctness here requires:

- Zero unauthorized records returned.
- Mandatory hard filters always enforced.
- Revisions fresher than the allowed window.
- Recall/precision meeting thresholds on labeled ground truth.
- Deterministic safety invariants always upheld.
- Bounded tie-breaking rules.

Measure performance separately:

```text
query p99, QPS, CPU/IO/compute cost
```

Do not fail approximate features merely for not being 100% exact when contracted as approximate—yet **never relax authorization or hard safety invariants under the banner of approximation**.

## 46. Correctness testing using operation histories

Example history entry:

```json
{
  "operationId": "op-321",
  "client": "worker-2",
  "key": "T1:O1",
  "invokeNs": 1000000,
  "completeNs": 1200000,
  "operation": "write",
  "input": {"revision": 12},
  "outcome": "ACKED",
  "observedRevision": 12
}
```

Record:

- Reliable invocation and completion timestamps.
- Client/session IDs.
- Operation types, inputs, and outputs.
- Stable logical keys.
- Server/client attempt correlation.
- Explicit unknown/timeout outcomes (never auto-marked failed).
- Read consistency class.
- Source/replica routes where needed.

Few distributed clusters share synchronized nanosecond clocks across hosts; rely on per-client monotonic clocks, correlation markers, and explicit uncertainty intervals when cross-host skew exists.

## 47. How linearizability checkers handle `UNKNOWN`

A write timeout:

```text
invoke write(7)
no confirmed response
```

may or may not have committed. Checkers must never force it to `failed` just to make a history linearize easily.

Valid checker strategies:

- Treat pending operations as potentially having taken effect under model constraints.
- Reconcile via authoritative receipts.
- Encode uncertainty explicitly in history logs.
- Bound conclusions strictly to observed operations.

Dropping timed-out writes from the history produces **false PASSes** because committed writes vanish from analysis.

## 48. Never confuse linearizability with serializability

A serializable transaction history can legitimately invert real-time ordering across non-overlapping transactions in ways strict serializability forbids.

Conversely, a linearizable single-key register test does not prove multi-key transaction serializability.

Match the checker to the scope:

```text
Single-key register -> linearizability model.
Multi-key transfer -> serializability / strict serializability model.
Event-sourced projection -> ordering/convergence/invariant model.
Eventually consistent cache -> bounded staleness / monotonic session model.
```

Never claim strong consistency guarantees in a report based only on a few reads after `sleep()`.

## 49. Histories under faults outweigh idle-only tests

Some defects emerge only when:

- Primary election hits between write and ACK.
- Network partitions isolate a replica.
- Reconnects route to a stale secondary.
- Clock skew perturbs TTLs/LWW.
- Consumers crash between target commit and offset ACK.
- Prolonged timeouts outlive idempotency markers.
- Cache generations rotate.
- GC pauses outlast leases.
- Schema migrations run mid-backfill.
- Disks fill up on a node.
- Reads fail over across regions.

Fault-injection suites must log the **fault timeline**, request histories, and verification verdicts—not merely HTTP 500 counts.

## 50. Fault injection must operate inside safe blast-radius bounds

Never run:

```text
Delete production database.
Kill all quorum nodes.
Disable encryption.
Break IAM policy globally.
```

to chase benchmark metrics.

Execute fault drills in:

- Isolated test clusters.
- Representative staging topologies.
- Controlled production game days only with formal approval and automatic abort/rollback triggers.
- Tightly scoped cohorts and risk caps.
- Dedicated synthetic keys and test identities.

Pre-fault checklist:

```text
owner, approval, scope
expected safety property
starting health
backup/recovery
fault duration
blast radius
abort condition
verification method
```

A “successful” fault test preserves **correctness** and verifies **recovery**, rather than merely showing the cluster broke on cue.

## 51. Failover tests: two separate stopwatches

During node/leader failover:

**Availability:**

```text
time to reconnect
error-rate duration
recovered throughput
p99 during and after election
```

**Safety:**

```text
acknowledged writes preserved
UNKNOWN outcomes reconciled
no duplicate effects
no stale authority/leader writes
no tenant or authorization regressions
```

A rapid 2-second failover that loses one acknowledged payment is a **`DATA_CORRECTNESS_FAIL`**, never a “minor availability hiccup”.

## 52. Throttling tests: never confuse proper rejection with data loss

An overloaded system may return `429` within 2 ms.

If the contract allows throttling:

- `429` can be proper behavior when quotas saturate.
- Clients must know retry policies and `Retry-After`.
- Uncommitted writes must never report `200`.
- Timed-out writes that might have committed still require receipts.
- Idempotency/queue rules must remain clear.
- Neither silent data loss nor unbounded queues may happen.
- Measure goodput and rejection rate separately.

A run showing `100k requests/s` where 90% return `429` proves nowhere near `100k business transactions/s`.

## 53. Idle/read-only benchmarks differ from continuous production load

Read-only runs ignore:

- Write-triggered cache invalidation.
- Index maintenance overhead.
- Compaction pauses.
- Replication lag.
- CDC/outbox pressure.
- Hot-key contention.
- TTL expirations.
- Online index builds.
- Backup/repair I/O.
- Concurrent schema evolutions.

When real traffic contains 30% writes, read-only p99 is unrepresentative. Test across explicit workload mixes: read-heavy, write-heavy, mixed, burst, hot-key, and restore/replay.

## 54. Baseline comparisons must hold semantics equivalent

Compare:

```text
Baseline: readConcern/consistency strong, 5 replicas.
Candidate: eventual read, 1 replica.
```

Because both consistency and topology changed, claiming “the new index reduced p99” is invalid. If testing a deliberate consistency trade-off, **explicitly document the contract change** and route it through business review—do not pass off a contract downgrade as a pure optimization.

Every benchmark table must log:

```text
engine/build/edition
driver/JDK
cluster topology/Region
read/write concerns or consistency levels
retry policy
schema/indexes
dataset and skew
cache state
load generator mode
duration, warmup, sample size
background tasks
correctness oracle/result
```

## 55. Measuring p95/p99 accurately requires proper histograms and sample sizes

Computing p99 from 20 requests yields unstable noise unusable for capacity planning.

Ensure:

- Adequate sample counts per cohort.
- Stable measurement windows.
- Appropriately fine histogram resolution.
- Isolated warmup vs. steady-state phases.
- Explicit error/timeout categorization.
- Confidence intervals or multi-run variance when needed.
- Never lump vastly skewed tenants into one blended p99.
- Never average per-node p99 values as a cluster-wide p99.

Aggregate percentiles come only from **properly merged latency distributions**, never arithmetic averages of percentiles.

## 56. Common benchmark biases

| Bias | Symptom | Prevention |
| --- | --- | --- |
| Cache bias | Candidate warm, baseline cold | Equal warmup and traffic distribution |
| Coordinated omission | Generator throttles arrival when server slows | Measure offered vs. completed + queue delay |
| Survivorship bias | Aggregating completed responses only | Include errors, timeouts, and unknowns |
| Sampling bias | Testing only hot keys or tiny tenants | Use representative cohorts |
| Generator bottleneck | Client CPU/network saturates | Monitor generator headroom |
| Retry inflation | Physical ops rise while business effects stall | Count logical operations |
| Background task skew | Compaction/backup active in only one run | Log and control background jobs |
| Schema/index drift | Runs differ in indexes | Use versioned schema manifests |
| Hidden consistency downgrade | Candidate reads stale replica | Enforce identical contract + correctness gate |
| Missing verification | Relying solely on `2xx` status | Check authoritative oracles/receipts |
| Metric aggregation bias | Invalid averaged p99s | Merge raw histograms |
| Omitted resource cost | Lower p99 at 10× RCU/IO | Track cost per correct operation |

Rigorous reports document which confounders were controlled and which remain uncontrolled.

## 57. Resource cost per **correct** operation

Useful formula:

\[
\mathrm{CPUCostPerCorrectOp} =
\frac{\mathrm{CPUSecondsConsumed}}{\mathrm{CorrectConfirmedOps}}
\]

Similarly track:

- Read capacity units per correct query.
- Write capacity units per confirmed business mutation.
- Network bytes per correct response.
- Storage/write amplification.
- JVM allocated bytes per operation.
- Database documents examined vs. returned.
- Energy/infrastructure cost where applicable.

A faster query scanning 10× more data and returning wrong results is inefficient, not optimal. When a query is already correct yet suffers high read amplification, tuning the access path inside correctness bounds makes full sense.

## 58. Latency SLOs must bind to valid responses

Example:

```text
Objective:
    99% of authorized logical reads
    return correct data within 150ms
    under declared traffic/load/consistency assumptions.
```

Notice five simultaneous conditions:

- Authorized caller.
- Logical request denominator.
- Data correct under contract.
- Latency bound met.
- Declared workload scope.

You can track **separate SLIs** for clarity:

```text
correctnessViolationRate
successfulCorrectReadLatency
logicalRequestAvailability
projectionFreshnessDelay
```

yet evaluate **the full bundle** at decision time—never cite raw p99 alone as SLO compliance.

## 59. Zero violations in a sample does not prove zero failure probability

Observing zero failures across 10,000 requests does not prove defects are impossible.

For independent, identically distributed Bernoulli trials with zero observed failures, a common heuristic is the **rule of three**:

\[
p_{\mathrm{upper,approx}} \approx \frac{3}{N}
\]

At \(N=10000\), that yields an upper bound of roughly `0.0003` (`0.03%`) at ~95% confidence **strictly under those statistical assumptions**.

In distributed systems, concurrency and failover bugs correlate strongly rather than being independent; this formula is **never safety proof**. Combine model checking, invariant analysis, targeted fault tests, and production observability.

## 60. Why rarity does not downgrade correctness severity

Consider:

```text
Duplicate payment effect in 1 / 1,000,000 operations.
```

Even a tiny rate remains unacceptable when:

- Financial amounts are material.
- Legal/regulatory compliance applies.
- Customers suffer double charges.
- Mutations cannot auto-remediate cleanly.
- Tenant privacy is breached.
- Transaction volume is huge.

Severity policies depend on **impact and business rules**—never accept an arbitrary “0.01% error rate is fine” threshold in exchange for lower p99.

## 61. Combined load tests still produce two-part reports

A single load run can emit two distinct evidence streams:

```text
Correctness evidence:
    generated operation IDs
    authoritative receipts
    final ledger state
    mismatch counts
    consistency histories
    violating traces

Performance evidence:
    offered/completed logical RPS
    latencies by outcome
    retry and timeout counts
    p50/p95/p99
    CPU/disk/network
    cost per correct effect
```

Running both together reveals load-induced races. Still, **in reporting and gating**, correctness remains an independent gate.

## 62. Java 17: data model for reporting both dimensions

A record classifying logical operations:

```java
public record LogicalOperationObservation(
    String operationId,
    String tenantId,
    String resourceTenantId,
    long expectedMinRevision,
    long observedRevision,
    int httpStatus,
    boolean expectedAuthorized,
    boolean timedOut,
    long latencyMillis
) {}
```

Those fields are a compact illustration. Real systems also capture:

- Operation type (read/write/delete/transaction).
- Business-specific expected state.
- Consistency class.
- Attempt count and target route.
- Receipt/commit outcome.
- Request/response correlation IDs.
- Schema version and data source.
- External-effect references.
- Verification completion flag.

**Never log raw PII, credentials, or query literals in observation logs.** Use IDs or access-controlled hashes/correlation keys.

## 63. Java 17 runnable demo: fast yet wrong still gets rejected

The following program compiles standalone on Java 17 with zero external dependencies. It models read requests under **tenant authorization** and **minimum revision** contracts, reporting correctness separately from latency:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class CorrectnessVsPerformanceDemo {

    enum Verdict {
        CORRECT,
        INCORRECT,
        UNKNOWN
    }

    record ReadObservation(
            String requestId,
            String requestTenant,
            String documentTenant,
            boolean authorized,
            long minimumRevision,
            long returnedRevision,
            int statusCode,
            boolean timeout,
            long latencyMillis) {
    }

    static Verdict check(ReadObservation o) {
        if (o.timeout()) {
            return Verdict.UNKNOWN;
        }

        if (!o.authorized()) {
            // This demo assumes the endpoint denies unauthorized
            // access using HTTP 403 or 404 without exposing data.
            return o.statusCode() == 403 || o.statusCode() == 404
                    ? Verdict.CORRECT
                    : Verdict.INCORRECT;
        }

        boolean tenantMatches =
                o.requestTenant().equals(o.documentTenant());

        boolean revisionSatisfied =
                o.returnedRevision() >= o.minimumRevision();

        return o.statusCode() == 200
                && tenantMatches
                && revisionSatisfied
                ? Verdict.CORRECT
                : Verdict.INCORRECT;
    }

    static long nearestRankPercentile(
            List<Long> latencies, double percentile) {

        if (latencies.isEmpty()) {
            throw new IllegalArgumentException("No samples");
        }

        List<Long> sorted = new ArrayList<>(latencies);
        sorted.sort(Comparator.naturalOrder());

        int rank = (int) Math.ceil(
                (percentile / 100.0) * sorted.size());
        int index = Math.max(0,
                Math.min(sorted.size() - 1, rank - 1));

        return sorted.get(index);
    }

    public static void main(String[] args) {
        List<ReadObservation> samples = List.of(
            new ReadObservation(
                "fast-stale", "T1", "T1", true,
                5, 4, 200, false, 2),
            new ReadObservation(
                "slow-correct", "T1", "T1", true,
                5, 5, 200, false, 45),
            new ReadObservation(
                "fast-tenant-leak", "T1", "T2", false,
                0, 8, 200, false, 3),
            new ReadObservation(
                "correct-denial", "T1", "T2", false,
                0, 0, 403, false, 5),
            new ReadObservation(
                "correct-cache", "T1", "T1", true,
                7, 7, 200, false, 4),
            new ReadObservation(
                "timeout", "T1", "T1", true,
                7, 0, 0, true, 1000)
        );

        long correct = 0;
        long incorrect = 0;
        long unknown = 0;

        List<Long> completedResponseLatencies =
                new ArrayList<>();

        for (ReadObservation o : samples) {
            Verdict verdict = check(o);

            switch (verdict) {
                case CORRECT -> correct++;
                case INCORRECT -> incorrect++;
                case UNKNOWN -> unknown++;
            }

            if (!o.timeout()) {
                completedResponseLatencies.add(
                        o.latencyMillis());
            }

            System.out.printf(
                "%-18s latency=%4dms verdict=%s%n",
                o.requestId(),
                o.latencyMillis(),
                verdict);
        }

        long p95 = nearestRankPercentile(
                completedResponseLatencies, 95);

        System.out.println("correct=" + correct);
        System.out.println("incorrect=" + incorrect);
        System.out.println("unknown=" + unknown);
        System.out.println("completedResponseP95Ms=" + p95);

        if (incorrect > 0 || unknown > 0) {
            System.out.println(
                "CORRECTNESS_GATE=FAIL_OR_UNRESOLVED");
        } else {
            System.out.println("CORRECTNESS_GATE=PASS");
        }
    }
}
```

Expected output by logic:

```text
fast-stale         latency=   2ms verdict=INCORRECT
slow-correct       latency=  45ms verdict=CORRECT
fast-tenant-leak   latency=   3ms verdict=INCORRECT
correct-denial     latency=   5ms verdict=CORRECT
correct-cache      latency=   4ms verdict=CORRECT
timeout            latency=1000ms verdict=UNKNOWN
correct=3
incorrect=2
unknown=1
completedResponseP95Ms=45
CORRECTNESS_GATE=FAIL_OR_UNRESOLVED
```

Key point: the fastest responses can contain **stale revisions** or **cross-tenant leaks**. A clean p95 over completed HTTP responses must never conceal those errors.

**Demo limitations:**

- Observations are hardcoded rather than driven against a real database benchmark.
- `UNKNOWN` here covers read ambiguity; write timeouts require dedicated receipt/commit reconciliation.
- Lacks real clocks, causal tokens, authorization oracles, and multi-operation histories.
- Proper denials must not count as successful business reads; production reports split those buckets.
- `nearestRankPercentile` illustrates small samples, not production HDR histograms or telemetry pipelines.
- Real API contracts may specify other status codes; match the oracle to the contract upfront.
- Payload field corruption paired with a valid revision is not checked here; integration suites need canonical content and domain assertions.

## 64. Java 17: proving CAS cannot be traded away without lost updates

The following program highlights a race easily missed by latency benchmarks. Two threads both reserve one unit from initial stock of 1.

The unsafe version performs read-then-write **without CAS**, using a barrier to trigger the interleaving deterministically:

```java
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public final class InventoryRaceDemo {

    static final class UnsafeStore {
        final AtomicInteger available = new AtomicInteger(1);
        final AtomicInteger accepted = new AtomicInteger();
        final CyclicBarrier afterRead = new CyclicBarrier(2);

        void reserve() throws Exception {
            int seen = available.get();

            // Both workers read stock=1 before either writes.
            afterRead.await();

            if (seen > 0) {
                available.set(seen - 1); // Lost update.
                accepted.incrementAndGet();
            }
        }
    }

    static final class SafeStore {
        final AtomicInteger available = new AtomicInteger(1);
        final AtomicInteger accepted = new AtomicInteger();

        void reserve() {
            for (;;) {
                int before = available.get();

                if (before <= 0) {
                    return;
                }

                if (available.compareAndSet(
                        before, before - 1)) {
                    accepted.incrementAndGet();
                    return;
                }
            }
        }
    }

    static void runPair(ThrowingAction action)
            throws InterruptedException {

        CountDownLatch done = new CountDownLatch(2);

        for (int i = 0; i < 2; i++) {
            Thread thread = new Thread(() -> {
                try {
                    action.run();
                } catch (Exception e) {
                    throw new RuntimeException(e);
                } finally {
                    done.countDown();
                }
            });
            thread.start();
        }

        done.await();
    }

    interface ThrowingAction {
        void run() throws Exception;
    }

    public static void main(String[] args)
            throws InterruptedException {

        UnsafeStore broken = new UnsafeStore();
        runPair(broken::reserve);

        SafeStore guarded = new SafeStore();
        runPair(guarded::reserve);

        System.out.println(
            "unsafe accepted=" + broken.accepted.get()
            + ", available=" + broken.available.get());

        System.out.println(
            "safe accepted=" + guarded.accepted.get()
            + ", available=" + guarded.available.get());

        boolean brokenInvariant =
            broken.accepted.get()
            + broken.available.get() != 1;

        System.out.println(
            "unsafe invariant violated=" + brokenInvariant);
    }
}
```

Expected output:

```text
unsafe accepted=2, available=0
safe accepted=1, available=0
unsafe invariant violated=true
```

Notice carefully: `available` in the buggy run is **non-negative**, yet **two reservations were accepted for a single stock unit**. Asserting only `available >= 0` misses the bug; you must check accepted reservation counts / ledger entries.

**Limitation:** this demonstrates single-JVM concurrency. `AtomicInteger` does not enforce CAS across multiple instances or database documents. Real NoSQL stores require conditional updates/LWT/versions, idempotent receipts, and explicit transaction boundaries. The demo also avoids timing benchmarks—reinforcing **separating correctness from speed**.

## 65. Java: a test contract yielding two explicit verdicts

Results can be modeled as:

```java
public record TrialGate(
    String trialId,
    String workloadName,
    boolean allRequiredCorrectnessChecksPassed,
    boolean allRequiredPerformanceChecksPassed,
    boolean coverageComplete,
    String correctnessEvidenceUri,
    String performanceEvidenceUri
) {
    public boolean releasable() {
        return allRequiredCorrectnessChecksPassed
            && allRequiredPerformanceChecksPassed
            && coverageComplete;
    }
}
```

In real pipelines:

- Evidence URIs must point to immutable, provenance-verified artifacts.
- Never populate booleans manually without automated test evidence.
- Unknown/incomplete correctness coverage **cannot pass**.
- Security and operational gates add further mandatory checks.
- Business owners must explicitly approve any policy exceptions.

A simple `both true` check does not replace full QA discipline, yet it blocks **score averaging** from masking a correctness failure.

## 66. Separate reports across unit, integration, and performance pipelines

Example pipeline:

```text
Build
  |
  +--> Unit/property/business model checks
  |
  +--> Integration with NoSQL engine and auth
  |
  +--> Concurrent consistency/history checks
  |
  +--> Fault injection and recovery checks
  |
  +--> Load/stress/soak with ongoing invariant checks
  |
  v
Evidence aggregation
  |
  +--> CORRECTNESS_GATE
  +--> PERFORMANCE_GATE
  +--> SECURITY_GATE
  +--> COVERAGE_GATE
  |
  v
Release decision
```

Stages can run in parallel to save wall time, yet **never release before all mandatory gates complete**. Any stage blocked by environment errors records `INCONCLUSIVE`/`BLOCKED`, never `PASS`.

## 67. MongoDB: audit correctness across read/write concerns

MongoDB provides configurable read concerns, write concerns, sessions, and transactions depending on deployment/version. Benchmarks must log exact flags used.

Test matrix:

| Scope | Correctness check | Performance check |
| --- | --- | --- |
| Point find | Valid key, tenant, and revision | p99 and index keys/docs examined |
| Retryable write | Zero duplicate business effects | Retry count and completion time |
| CAS/versioned update | Lost updates prevented | Conflict rate and p99 |
| Multi-doc transaction | Atomicity and invariants | Commit latency, abort/retry rates |
| Replica reads | RYW/causal session contract | Replica lag and read p99 |
| Change streams | Zero gaps or duplicate effects | Source-to-projection lag |
| Sharded query | Zero missed/duplicated shards | Scatter-gather overhead |
| TTL/indexes | Delete visibility and constraints | Maintenance IOPS and index size |

**Never assume a fast secondary `find()` satisfies the same contract as an authoritative primary read**, nor that `matchedCount` alone proves every updated field holds the right business value.

## 68. MongoDB: `explain` proves access plans, not correctness

Example:

```javascript
db.orders.find(
  { tenantId: "T1", status: "PAID" }
).sort({ createdAt: -1, orderId: -1 })
 .limit(25)
 .explain("executionStats");
```

Depending on version, this exposes:

```text
index selection
keys examined
documents examined
returned rows
sort/fetch stages
shard targeting
```

This reveals why a query is fast or slow. Yet `explain` never proves:

- User T1 is authorized to see those documents.
- The query returned the exact complete set required.
- Multi-page pagination has zero skips or duplicates.
- Replicas returned fresh revisions.
- Downstream indexes are synced after writes/Change Streams.
- Returned documents obey domain invariants.

Pair `explain` with golden/differential datasets and security tests. A query scanning fewer documents because **someone dropped a filter** runs fast and fails correctness.

## 69. MongoDB: benchmarks must capture full driver context

Settings shaping both latency and semantics:

- Java driver version.
- `retryReads` / `retryWrites`.
- Connection pool max size and wait queue limits.
- Connect and server-selection timeouts.
- Read concern and read preference.
- Write concern.
- Transactions and client sessions.
- TLS and authentication.
- Indexes and collations.
- BSON date/decimal codecs.
- Replica elections and retryable error labels.

Measure:

```text
request logical latency
driver pool wait
server operation latency
errors/retries
query plan
correctness receipts
```

Never benchmark a weaker `writeConcern` and claim pure performance optimization when durability guarantees changed.

## 70. DynamoDB: strongly consistent vs. eventually consistent reads

In DynamoDB, strongly consistent reads depend on API, resource, and Region. For example, base-table `GetItem` supports `ConsistentRead=true`, whereas **Global Secondary Index (GSI) reads do not support strongly consistent reads** under service semantics.

Sequence:

```text
Write table item revision 10.
Query GSI immediately.
GSI may still show revision 9 or no item.
```

If an API promises immediate RYW yet queries a GSI without a freshness guard or fallback, it violates its contract.

Tests:

- Compare base-table point lookups against GSI projections.
- Track source item revisions and expected keys.
- Measure visibility delay distributions.
- Check pagination, filters, and tenant attributes.
- Compare `Query` vs. `Scan`, checking `Count` vs. `ScannedCount`.
- Measure throttling, retries, and consumed capacity.
- Never treat `ConsumedCapacity` as proof of data correctness.

## 71. DynamoDB: conditional writes and transactions

DynamoDB offers conditional write predicates and `TransactWriteItems` within documented limits. Workflow:

```text
Update inventory item
    only if version=7 and available>=1
```

Correctness checks:

- Does exactly one request win when `available=1`?
- Are conflicts/condition failures reported properly?
- Do retries carry idempotency keys?
- Did `TransactWriteItems` commit/abort per contract?
- Are `UNKNOWN` timeouts reconciled?
- Does GSI/read-model visibility stay within bounds?

Performance metrics:

- Write latency.
- Conditional failure rate.
- Consumed WCUs/RCUs.
- Partition throttling.
- Retry amplification.
- Hot-key skew.
- Transaction overhead.

Never “optimize” by replacing a `ConditionExpression` with an unconditional `PutItem` when that predicate guards an invariant.

## 72. DynamoDB: GSI/capacity benchmarks easily mislead

A benchmark measuring:

```text
Query one hot partition key -> 15ms.
```

does not prove the table scales across all tenants. Include:

- Representative key distributions.
- GSI write amplification.
- Hot-partition throttling.
- On-demand vs. provisioned capacity modes.
- Request concurrency levels.
- `FilterExpression` and `Scan` costs.
- GSI replication staleness.
- Streams consumer lag.
- PITR/backup impacts when relevant.
- IAM identity/tenant scoping.

Tests running under an admin role hide authorization bugs; test using real workload principals plus explicit deny cases.

## 73. DynamoDB Streams and derived projections

A successful source `PutItem` proves nothing about downstream projection currency.

Correctness:

```text
event observed
event applied idempotently
target revision >= committed source revision
delete propagated
no cross-tenant mapping
```

Performance:

```text
stream lag
consumer throughput
DLQ backlog
projection update latency
query p99
```

Source writes may stay sub-10ms while consumer lag piles up indefinitely. Acceptance gates must reflect the **end-to-end product contract**, not isolated components.

## 74. Cassandra/ScyllaDB: consistency levels belong inside every benchmark

In wide-column stores like Cassandra and ScyllaDB, behavior hinges on replication factor, consistency level, topology, query shape, and engine/version.

Record in every run:

```text
replication factor/topology
read consistency level
write consistency level
driver protocol/retry policy
LWT/CAS usage
data model and partition keys
repair/anti-entropy state
```

Never compare a `ONE` query against a `QUORUM` query as if they offered the same contract. Remember quorum semantics and fault tolerance also depend on replica placement—never assume “100% safety” from consistency-level names alone.

## 75. Cassandra/ScyllaDB: LWT and contention

LWT/CAS enforces single-partition conditional invariants within engine bounds, at higher latency cost under contention.

Correctness:

```text
Only one writer wins conditional insert.
Old version cannot overwrite newer revision.
Timeout LWT classified UNKNOWN when necessary.
No duplicate business effect.
```

Performance:

```text
p99 conditional write
successful vs rejected CAS
contention per partition
coordinator/replica load
timeouts and retries
```

If dropping LWT to raise throughput allows duplicate keys or lost updates, the candidate fails the correctness gate.

Note `IF NOT EXISTS` enforces uniqueness strictly within its key/partition scope—not arbitrarily across distinct partitions.

## 76. Cassandra/ScyllaDB: tombstones and compaction

A query running fast on fresh test tables degrades in production due to:

- TTL expiration waves.
- Heavy tombstone accumulation.
- Large partitions.
- SSTable overlap and compaction backlogs.
- Repair lag.
- Read amplification.
- Cross-DC latency.
- Secondary index / materialized view overhead.

Correctness checks:

- Deleted rows never resurrect.
- TTL visibility and retention hold.
- Paged `SELECT` queries skip zero rows.
- Concurrent writes avoid stale overwrites.
- Partition/clustering key identities hold.

Performance benchmarks must include “dirty” aged datasets containing tombstones and active compaction, not just freshly loaded empty-tombstone tables.

## 77. Cassandra/ScyllaDB: never use full-table `COUNT(*)` as a general benchmark

Running:

```sql
SELECT COUNT(*) FROM orders_by_customer;
```

is resource-intensive and unrepresentative of real request paths. Across large multi-partition tables, it is not an O(1) metadata read.

Verification jobs should instead:

- Scan deterministically over bounded token/key ranges.
- Enforce read budgets and checkpoints.
- Use consistent cuts where exact equality matters.
- Compare exact keys, digests, or ledgers.
- Protect cluster headroom.
- Never cite fast `COUNT(*)` on a tiny sample table as proof of production query speed.

## 78. Redis: a 1ms `GET` does not prove fresh data

Redis may act as a cache, source of truth, session store, or stream. When used as a cache:

```text
Source order rev 20.
Redis entry rev 18.
GET latency = 1ms.
```

If the API promises RYW/`minRevision=20`, this is a fast-but-wrong read.

Depending on contract, apply:

- Versioned cache entries.
- Epoch/generation-based invalidation.
- Authority fallback when cached revisions lag.
- Bounded negative-cache TTLs.
- Single-flight coalescing on cache misses.
- Rate-limited fallbacks.
- Strict tenant scoping on all cache keys.

Track simultaneously:

```text
cache hit ratio
stale hit ratio
fallback rate
source overload
end-to-end latency
freshness delay
```

High cache hit ratios never substitute for correctness.

## 79. Redis: command atomicity and Lua/functions

Redis executes single commands and Lua scripts atomically within server/slot scopes, yet cannot automatically span external systems atomically.

Suppose a Lua script performs conditional counter decrements, cutting network round trips. Verify:

- Does the script actually enforce invariants or merely shave latency?
- Are multi-key/cluster hash-slot assumptions valid?
- Does the script deduplicate repeated `operationId` calls?
- Are timeout/network failures handled as `UNKNOWN`?
- Does script CPU/blocking time inflate server-wide p99?
- Are ACL/module permissions configured accurately?
- Are script retries/idempotency sound?

Measuring script latency alone misses correctness: a sub-millisecond script mis-updating 100k counters is still a correctness `FAIL`.

## 80. Redis Streams: fast delivery does not equal proper processing

A stream consumer:

```text
XREADGROUP returns message.
Consumer updates business projection.
Consumer XACKs message.
```

must be tested for crashes between target mutation and ACK.

Correctness:

- Stable event IDs.
- Applied-event deduplication receipts.
- Zero lost messages beyond policy.
- Proper pending-entry reclaim behavior.
- Idempotent sink effects.
- Stream `MAXLEN`/trimming never discards unprocessed critical events.
- Partition/key ordering preserved.

Performance:

- Delivery/processing rate.
- Consumer lag.
- Pending entry age.
- Per-message apply latency.
- Retry/redelivery rate.
- Memory/persistence costs.

Calling `XACK` **before the business effect is durable** makes backlog dashboards look clean while silently losing data—a classic fast-but-wrong optimization.

## 81. Search/graph NoSQL: separating quality/correctness from speed

Search/graph engines often involve:

- Approximate relevance/ANN rankings.
- Eventual index refreshes.
- Mandatory tenant/ACL filters.
- Ranking and pagination.
- Multi-hop graph traversals.

Define correctness explicitly per feature:

```text
all results authorized
data version/freshness within bound
required filters honored
recall/ranking quality thresholds where approximate allowed
no duplicate/missing due to pagination
bounded traversal semantics
```

Track performance separately:

```text
p99 query time
QPS
visited nodes/edges
fan-out
index/cache cost
resource budgets
```

Never drop `tenantId` filters or cap graph traversals arbitrarily just to shrink p99 and pretend outputs are equivalent.

## 82. Measure result quality separately for approximate/vector search

For similarity search, evaluate:

```text
recall@k
precision@k
nDCG@k
authorized-result fraction
freshness bound
p95/p99 query latency
cost per correct query
```

Where the business accepts ANN recall under 100%, define explicit quality thresholds and labeled ground-truth datasets. A fast index with high recall that leaks another tenant's documents still **fails security correctness**.

Keep evaluation sets separate from tuning/index-building data to avoid overfitting.

## 83. When two NoSQL engines return different results

During migration A→B, distinguish carefully:

- Intentional, approved data-model changes.
- Serialization, default, and null differences.
- Sort and collation variations.
- TTL/tombstone representations.
- Numeric precision differences.
- Transaction guarantee boundaries.
- Read-consistency rules.
- Query predicate semantics.
- Index and partition coverage.

Do not compare raw JSON/BSON/CQL strings blindly and mark every syntactic diff a bug; canonicalize against a **versioned business contract**. Equally, never strip important fields just to force hashes to match.

Performance comparisons become valid only after business semantics and coverage match.

## 84. Migration scenario: B is faster yet returns fewer records

Example:

```text
Source A:
    GET orders for T1 returns 1000 unique authorized orders.

Target B:
    GET orders for T1 returns 980 orders.
    Query latency falls 120ms -> 25ms.
```

Potential root causes:

- Lagging GSI/secondary index.
- Broken filter mapping.
- Flawed pagination cursor handling.
- Migration backfill skipped records.
- Hardcoded page/result limit.
- Stale replica read.
- Divergent soft-delete semantics.

Never report B as “4.8× faster on the **same workload**” when B is simply doing incomplete work.

Steps:

1. Fix completeness/correctness first.
2. Freeze a common data cut and re-run differential checks.
3. Verify zero cross-tenant leakage.
4. Only then compare latencies and access paths.

## 85. Consistency settings: stronger guarantees may trade latency

A system offers:

```text
Read weak/replica:
    p99 = 10ms
    may return older revision.

Read stronger/authority:
    p99 = 35ms
    honors minRevision on same session.
```

If the UI tolerates eventual reads, `10ms` may be right for **that endpoint**. If checkout requires read-your-writes, `35ms` may be the sole valid option.

The goal is not “always enforce the strongest setting everywhere”, but **optimizing performance strictly within options meeting each endpoint's agreed contract**.

## 86. Failover scenario: protecting durability

Sequence:

```text
Acknowledge write W1.
Crash primary.
Elect new primary.
Read W1 through authorized path.
```

Correctness gate:

- W1 persists with exact value/revision per durability contract.
- Zero duplicate external effects.
- `UNKNOWN` writes classified and reconciled.
- Zero split-brain or stale-leader commits.
- Security credentials/policies remain enforced.

Performance gate:

- Outage/unavailability duration.
- p99 during recovery.
- Retry burst volume.
- Recovery throughput.
- Replica catch-up duration.

A rapid failover that loses acknowledged write `W1` must be marked **`DATA_CORRECTNESS_FAIL`**, never “minor availability blip”.

## 87. Hot partition scenario: throughput vs. invariants

One hot item partition:

```text
10,000 concurrent reservation attempts.
Available stock = 100.
```

Correctness goals:

```text
At most 100 reservations accepted.
No accepted reservation missing its receipt.
No duplicate reservations by operationId.
Available derived from ledger consistent.
```

Performance metrics:

```text
Confirmed reservations/s
p99 accepted and rejected attempts
contention/lock wait
retry amplification
partition CPU/IO
```

Expect 9,900 legitimate rejections. Counting all 10,000 responses as “sales throughput” makes dashboards lie.

## 88. CDC backlog scenario: fast on paper, wrong in reality

Suppose a consumer drops slow events:

```text
skip poison event and commit offset
```

Lag drops to zero and throughput jumps—while projections miss state updates.

Do instead:

- Route poison events to DLQ/quarantine per policy, **never marking them applied**.
- Track checkpoints and gap coverage transparently.
- Provide safe recovery/replay paths.
- Classify schema/payload errors clearly.
- Cross-check source vs. target revisions.
- Measure time-to-recovery and end-to-end freshness.
- Gate endpoints needing up-to-date projections when gaps remain open.

**Low lag achieved by silently dropping records is never a valid performance gain.**

## 89. Restore scenario: great read throughput with missing data

After restore:

```text
Cluster UP.
Read p99 = 4ms.
Count mismatch 2%.
Payment ledger has missing committed receipts.
```

Never reopen traffic just because reads respond quickly. Verify:

- Target restore point / RPO alignment.
- Exact record counts and unique keys per tenant/partition.
- Canonical data checksums.
- Tombstones and deletes.
- Business ledger reconciliation.
- Schemas, indexes, and ACLs.
- CDC and projection catch-up.
- Sign-off approvals and audit evidence.

An operational mode might allow quarantined inspection, yet never report `CORRECTNESS_PASS` while ledger receipts are missing.

## 90. Performance tweaks that silently alter correctness

Watch closely whenever a change proposes:

```text
Enable aggressive cache.
Switch reads from primary to replicas.
Lower read/write consistency.
Remove conditional update or transaction.
Batch independent operations without preserving order.
Enable async ACK before durable commit.
Increase retry count.
Change idempotency marker TTL.
Skip CDC events under lag.
Change index/filter/projection.
Use approximate query instead of exact.
Remove tenant filters to improve selectivity.
```

Every performance PR must carry an explicit **correctness impact assessment**. Do not wait until production to discover the benchmark ran faster by skipping required guarantees.

## 91. Split SLIs to prevent misleading averages

Separate telemetry cleanly:

**Correctness/safety:**

```text
incorrect_authorized_read_total
wrong_revision_read_total
duplicate_business_effect_total
acknowledged_write_missing_total
invariant_violation_total
unauthorized_data_exposure_total
cdc_gap_or_skipped_effect_total
unresolved_write_outcome_total
delete_resurrection_total
```

**Performance/availability:**

```text
logical_request_latency_ms
correct_business_completion_latency_ms
physical_db_attempts_total
logical_requests_total
confirmed_correct_business_ops_total
retry_amplification_ratio
read_amplification_ratio
api_timeouts_total
query_p95_p99_ms
cpu_io_network_capacity
```

**Freshness/replication:**

```text
source_to_projection_visibility_ms
replica_lag_by_partition
read_model_checkpoint_distance
cache_stale_hit_total
oldest_unapplied_event_age
```

Metric names are illustrative, not built into every driver by default. Never let a `p99 high` alert swallow or substitute for an `invariant violation` alert—they demand separate severities and playbooks.

## 92. Goodput and verified effect ratios

Over a steady measurement interval:

\[
\mathrm{VerifiedGoodput} =
\frac{N_{\mathrm{confirmedCorrectBusinessEffects}}}{\Delta t}
\]

\[
\mathrm{RetryAmplification} =
\frac{N_{\mathrm{physicalAttempts}}}{N_{\mathrm{logicalOperations}}}
\]

\[
\mathrm{CorrectnessViolationRate} =
\frac{N_{\mathrm{confirmedViolations}}}{N_{\mathrm{verifiedOpportunities}}}
\]

Key rules:

- Define the violations denominator explicitly.
- Never fold `UNKNOWN` into confirmed correct.
- Never use average correctness rates to “dilute” a critical defect.
- Track expected business rejections separately.
- Goodput can be zero even while raw DB ops/s surges.
- Group metrics by logical operation ID rather than TCP attempts.
- If asynchronous verification lags, report **verification coverage and age**.

A metric without a well-defined denominator and coverage percentage misleads even when its name sounds authoritative.

## 93. Latency breakdown vs. single aggregate numbers

A 500 ms request can break down as:

```text
Client queue            100ms
App processing           40ms
Driver pool wait        180ms
DB command              100ms
Network/retry            80ms
```

If DB execution takes 100 ms while driver connection pooling stalls 180 ms, index tuning helps very little.

Conversely, if a query runs in 5 ms by serving stale cache data, chasing those 5 ms targets the wrong problem entirely.

Instrument:

- Trace ID context propagation.
- Queue and deadline timestamps.
- Attempt/retry counts.
- Server-side DB execution timings.
- Route taken (primary/replica/cache).
- Query shape/plan fingerprints.
- Correctness verdict and expected revision.
- Unresolved/in-flight request counts.

Keep PII and secrets out of distributed traces; correlate via protected keys.

## 94. Correlation vs. causation in A/B experiments

Suppose a candidate shows:

```text
Latency decreases after deploying a new index.
```

Simultaneously, any of these may have shifted:

- Caches warmed up.
- Traffic dropped.
- Hot tenant shards changed.
- Background backups finished.
- Driver pools grew.
- Replication lag rose.
- Read consistency relaxed.

To attribute gains accurately to the index:

1. Hold workload, dataset, and context constant.
2. Inspect before/after query execution plans.
3. Measure index maintenance and write-amplification costs.
4. Assert correctness on the exact same source cut.
5. Repeat runs and use balanced canary cohorts.
6. Document remaining confounders.
7. Never treat one isolated p99 chart as conclusive proof.

## 95. Empirical comparison table

Illustrative **hypothetical** figures:

| Metric | Baseline A | Candidate B |
| --- | ---: | ---: |
| Offered logical RPS | 5,000 | 5,000 |
| Returned HTTP 2xx RPS | 4,950 | 4,975 |
| p99 returned responses | 80 ms | 20 ms |
| Confirmed correct business completions/s | 4,945 | 4,920 |
| Wrong-revision reads | 0 | 30 |
| Cross-tenant leaks | 0 | 1 |
| Unresolved outcomes | 5 | 25 |
| Retry amplification | 1.05 | 1.80 |
| CDC visibility p99 | 120 ms | 1,800 ms |
| Resource cost per correct op | 1.0× | 1.2× |

Baseline A is not necessarily releasable as-is because 5 unresolved outcomes still require classification per contract. Candidate B, however, is **unequivocally rejected** due to wrong-revision reads and a cross-tenant leak, regardless of higher 2xx RPS and 20 ms p99.

Notice how **one change can improve one metric while degrading others**. Separate explicit decision gates prevent hiding failures inside composite scores.

## 96. Tag results with full version and scope metadata

Evidence manifest:

```yaml
experimentId: "EXP-NOSQL-CORRECTNESS-PERF-001"
application:
  build: "<immutable-image-digest>"
  jdk: "<approved-version>"
database:
  engine: "<product>"
  serverVersion: "<build>"
  topology: "<replica-shard-region-layout>"
  driverVersion: "<build>"
data:
  fixtureVersion: "<fixture-id>"
  keyDistribution: "<defined>"
  schemaVersion: "<version>"
  snapshotCut: "<checkpoint>"
contracts:
  consistency: "<per-operation>"
  durability: "<per-operation>"
  authorization: "<verified-tenant-policy>"
load:
  generatorMode: "<open-or-closed-loop>"
  offeredRate: "<RPS>"
  duration: "<measurement-window>"
  warmup: "<duration>"
results:
  correctness: "INCONCLUSIVE"
  performance: "PASS"
  security: "PASS"
  coverage: "<evidence>"
decision: "DO_NOT_RELEASE"
```

This is an illustrative schema. Real reports must link artifacts, histograms, histories, redacted mismatch samples, and named approvers.

## 97. Calibrate thresholds by business criticality

No single p99, freshness, or consistency threshold fits all workloads.

Examples:

- Catalog search tolerates eventual freshness within a bounded window.
- Payment status requires authoritative receipts before proceeding.
- Inventory reservations prohibit overselling.
- Analytics aggregates may tolerate bounded approximate error.
- User deletion and tenant isolation carry non-negotiable security/privacy mandates.

Document for each endpoint:

```text
Operation class
Data criticality
Consistency/durability promise
Allowed staleness or approximation
Latency/availability SLO
Cost budget
Fault behavior
Escalation/approval
```

If product teams want to trade data freshness or consistency for lower latency, treat it as an explicit **contract change** requiring business and security review—never disguise it as an internal tweak.

## 98. Should a candidate deploy when correctness is inconclusive?

Risk policies vary, yet general production rollout must remain blocked.

States:

```text
PASS:
    required oracle/invariants/coverage verified.

FAIL:
    confirmed behavior violates contract.

INCONCLUSIVE:
    missing oracle or incomplete test coverage.

RECOVERING:
    replicas/projections catching up under stated limit.
```

When `INCONCLUSIVE`, safe options include:

- Shadow traffic only.
- Synthetic test datasets.
- Tightly bounded non-sensitive read-only trials.
- Expanding test coverage first.
- Deferring rollout.
- Time-boxed policy exceptions formally signed by risk owners when permitted.

Never treat “zero observed failures” as `PASS` when a substantial fraction of writes lack verified receipts.

## 99. Even “purely performance” tweaks need correctness tests

Examples:

```text
Increase pool size.
Change retry/backoff.
Add index.
Change partition key.
Enable query cache.
Compress payload.
Move reads to another Region.
Batch writes.
Change TTL.
Change concurrency level.
```

Every one of these can subtly alter semantics around:

- Ordering.
- Reconnects and in-flight writes.
- Stale reads.
- ACK handling.
- Duplicate retries.
- Pagination.
- Schema/codec behavior.
- Security context propagation.
- Tombstones.
- Resource pressure driving CDC lag.

Therefore every performance optimization needs a **minimal correctness regression suite** matched to its blast surface—never just a load run.

## 100. Recommended evaluation sequence

```mermaid
flowchart TD
    A[Define business and consistency contracts] --> B[Build independent oracle]
    B --> C[Run correctness tests on representative data]
    C --> D{Correctness pass?}
    D -->|No or unknown| E[Fix or investigate before optimizing]
    E --> C
    D -->|Yes| F[Measure controlled baseline]
    F --> G[Apply one candidate optimization]
    G --> H[Run correctness under concurrency and faults]
    H --> I{Correctness pass?}
    I -->|No or unknown| J[Reject/contain candidate]
    I -->|Yes| K[Measure latency, goodput, cost]
    K --> L{Performance and SLO pass?}
    L -->|No| M[Iterate optimization with same gates]
    M --> G
    L -->|Yes| N[Canary and production evidence]
```

Correctness and performance tests can execute concurrently to save calendar time, yet the **decision logic** stays strict: reject any candidate failing contracts.

## 101. Runbook before optimizing a query or cache

### Step A — Lock down the contract

1. Document endpoint/query shape and business purpose.
2. Document tenant/authorization scope.
3. Map source of truth, indexes, caches, and projections.
4. State consistency, freshness, and durability guarantees.
5. Specify results, pagination, sorting, and fields.
6. Build an independent correctness oracle.
7. Set performance budgets and benchmark scope.

### Step B — Capture baseline

8. Pin driver, server, schema, and index versions.
9. Lock a seeded dataset and logical cut.
10. Run positive and negative correctness suites.
11. Capture histories under concurrency.
12. Measure p50/p95/p99 and goodput.
13. Record retries, errors, and unknown outcomes.
14. Log resources, cost, and CDC lag.
15. Verify cache warmth and load-generator headroom.

### Step C — Test the candidate

16. Apply one deliberate optimization at a time.
17. Re-run correctness at both low and high load.
18. Test failovers, lost ACKs, and replica lag where relevant.
19. Verify cross-tenant isolation and deleted-record invisibility.
20. Diff result sets, hashes, and invariants on the same logical cut.
21. If `FAIL`, stop and reject the candidate.
22. If `PASS`, run load, stress, and soak suites.
23. Compare latency, goodput, and cost against baseline.
24. Document confidence, limitations, and final decision.

## 102. Runbook when p99 drops yet data defects appear

**Symptom:**

```text
Candidate p99 improved.
Correctness oracle finds wrong revision or wrong business effect.
```

**Response:**

1. Mark `CORRECTNESS_FAIL` separately; never blend with latency.
2. Halt candidate rollout per policy.
3. Preserve experiment IDs, commits, queries, and histories.
4. Scope affected tenants, keys, time windows, and defect class.
5. Disable candidate feature/canary safely if rollback is sound.
6. Check whether persisted records require repair.
7. Distinguish allowable stale reads from genuine contract violations.
8. Reconcile `UNKNOWN` writes via authoritative receipts.
9. Audit cache invalidation, indexes, CDC, and driver retry configs.
10. Verify security isolation remains intact.
11. Fix root cause and add a deterministic regression test.
12. Re-pass correctness gates before re-evaluating p99.
13. Trigger a data incident / reconciliation if production data was touched.
14. Write a postmortem for severe incidents.

**Never:** accept bad data because it is “only 0.01%”, prune failing generator cases, lengthen `sleep()` to pass, or loosen baselines to force green runs.

## 103. Runbook when correct yet slow

**Symptom:**

```text
Business oracle/invariants PASS.
p99 exceeds latency SLO.
```

**Diagnosis:**

- Isolate the slow query shape or call path.
- Separate driver pool wait, network, and TLS overhead.
- Inspect indexes, examined-vs-returned ratios, filters, and sorts.
- Check hot partitions and write contention.
- Check compaction, repair, and GC pauses.
- Measure retry amplification.
- Inspect cache miss rates and authority fallbacks.
- Inspect CDC backpressure.
- Check resource quotas and throttling.
- Verify offered load and generator saturation.

**Safe candidate improvements:**

- Index/query rewrites preserving exact filter semantics.
- Partition-key/bucketing adjustments for hot keys.
- Bounded version-guarded caching.
- Connection pool, concurrency, and backoff tuning.
- Access-pattern projections paired with freshness contracts.
- Background job scheduling adjustments.
- Capacity scaling.
- Invariant-preserving batching.
- Revisit business SLOs/architecture when demands exceed engine limits.

After every tweak, **re-run correctness gates**—never accept speedups that quietly drop safety properties.

## 104. Runbook when load tests look great yet production fails

1. Compare synthetic workload shapes against real production traffic.
2. Compare dataset size, skew, tenant mix, and hot partitions.
3. Check cache warmth and active index definitions.
4. Compare consistency and driver configuration flags.
5. Check whether p99 excluded timeouts or errors.
6. Check generator mode (open/closed loop, coordinated omission).
7. Check whether backups, CDC, or compaction run concurrently in production.
8. Verify credentials and IAM differ cleanly from staging.
9. Collect failing operation IDs, traces, and histories.
10. Reproduce inside an isolated representative environment.
11. Promote the uncovered failure mode into regression suites.
12. Retire stale benchmarks whenever contracts or traffic shapes shift.

## 105. Runbook for write timeouts and retry storms

A request:

```text
operationId = reserve-123
```

may have committed even though the caller timed out.

Actions:

1. Preserve identical `operationId` across all retries.
2. Track physical attempts per logical operation.
3. Temporarily throttle concurrency/retries if policy allows.
4. Query authoritative receipts.
5. Classify `APPLIED`, `NOT_APPLIED_CONFIRMED`, `UNKNOWN`.
6. Never mint a fresh reservation ID accidentally.
7. Verify ledger and idempotency marker retention.
8. Reconcile accepted reservations against remaining stock.
9. Measure time-to-confirm latency, not merely raw client timeout values.
10. Tune retry/backoff only after confirming zero duplicate effects occur.

Never confuse transport timeouts with CAS/business rejections: CAS rejection is often a definitive final outcome that must not trigger blind retry storms.

## 106. Runbook when a read model is fast yet stale

```text
Source revision = 100
Projection revision = 92
Read p99 = 3ms
```

Actions:

- Measure source-to-projection lag by key and partition.
- Inspect CDC/outbox checkpoints for gaps.
- Inspect poison messages and DLQs.
- Check sink worker write errors.
- Identify which index or cache served the query.
- Compare revision/freshness against endpoint contract.
- When `minRevision=100`, fall back to authority or return an explicit pending state per contract.
- Never log `200 correct` when fresh revisions were mandated.
- Never jump checkpoints forward to fake low lag.
- Track catch-up duration and verifier coverage.
- Test late deletes to block resurrection.
- Alert on fast-but-stale contract violations.

A read model can still serve endpoints permitting eventual reads while strongly consistent endpoints read from authority; separate routes by explicit contract.

## 107. Negative test suite for security and data integrity

Do not verify only valid access:

```text
T1 can read O1 of T1.
```

Also verify every forbidden action stays blocked:

```text
T1 cannot read O2 of T2.
T1 cannot guess a valid T2 pagination cursor.
T1 cannot scan unrelated collection via debug endpoint.
Read-only workload cannot DELETE.
Old revision cannot overwrite new revision.
Duplicate operationId cannot capture twice.
Deleted record cannot reappear from stale replay.
Expired/unauthorized session cannot access cache.
```

Any optimization failing negative tests is a correctness/security regression regardless of speed gains.

Run destructive permission checks inside isolated environments or approved policy simulators—never execute real deletes against production just to “test deny”.

## 108. 48-scenario evaluation matrix

| Code | Scenario | Correctness oracle | Performance evidence |
| --- | --- | --- | --- |
| T01 | Point lookup by valid key | Exact expected record | p99 per key |
| T02 | Query drops tenant filter | Negative authorization | Fast query p99 cannot rescue fail |
| T03 | Cache returns stale revision | `minRevision`/RYW | Cache hit rate and p99 |
| T04 | Replica reads regress within session | Monotonic history | Per-route latency |
| T05 | Eventual projection lag | Freshness bound/convergence | Visibility p95/p99 |
| T06 | GSI read right after write | Resource consistency contract | GSI latency and lag |
| T07 | Pagination with tied timestamps | Zero missing/duplicate keys | Per-page p99 |
| T08 | Aggregate matches total, wrong buckets | Per-tenant/group oracle | Aggregate latency |
| T09 | Approximate ANN query | Recall@k + tenant filter | Query p99 and cost |
| T10 | Full scan instead of index | Exact result set | Examined vs. returned |
| T11 | Debit/credit transaction | Conserved total balance | Commit p99 |
| T12 | Two writers on same inventory | Zero overselling/unique receipt | CAS contention rate |
| T13 | Optimistic lock retries | Zero lost updates | Attempts and p99 |
| T14 | Redis Lua conditional counter | Invariant under concurrency | Script CPU/latency |
| T15 | ACK lost after durable commit | Reconciled receipt | Time-to-confirm |
| T16 | Duplicate HTTP retry | Single business effect | Retry overhead |
| T17 | CDC redelivery | Idempotent sink effect | Consumer throughput |
| T18 | Consumer crash after effect before ACK | Valid dedupe marker | Catch-up duration |
| T19 | CDC skips poison event | Gap/coverage proof fails | Lag vs. completeness |
| T20 | Stale event arrives after delete | Zero resurrection | Delete visibility delay |
| T21 | TTL marker expires early | Zero duplicate replay | Retention/storage |
| T22 | Quorum loss | Acknowledged writes retained | Outage duration |
| T23 | Primary election mid-write | `UNKNOWN` classified accurately | Retry/recovery time |
| T24 | Network partition | Zero split-brain dual writes | Availability duration |
| T25 | Cross-Region read | Contracted staleness bound | Cross-Region p99 |
| T26 | Cache stampede | Zero stale/wrong responses | Authority load and fallback |
| T27 | Redis outage | Safe fallback/degradation | p99 and error breakdown |
| T28 | Hot partition load | Zero duplicate/lost writes | Throttling and queues |
| T29 | Compaction backlog | Accurate reads/tombstones | Read amplification |
| T30 | Cassandra LWT timeout | Outcome not auto-marked failed | LWT p99 |
| T31 | Cassandra paging during writes | Snapshot/paging contract | Page/scan latency |
| T32 | Mongo `retryWrites` behavior | Business operation idempotent | Attempt latency |
| T33 | Mongo Change Stream resume | Zero lost events | Lag/catch-up |
| T34 | DynamoDB conditional write | Accurate conflict/rejects | WCU and p99 |
| T35 | DynamoDB `Scan` with filter | `Count` vs. `ScannedCount` accurate | RCU/read amplification |
| T36 | Schema decimal conversion | Exact currency minor units | Serialization overhead |
| T37 | Null/missing/default changes | Schema semantics preserved | Query p99 |
| T38 | Binary/Unicode serializer | Canonical equality holds | Codec latency |
| T39 | Read-only cache optimization | Authorization enforced | Hit rate and p99 |
| T40 | Wrong read path after failover | RYW/session guarantees | Failover latency |
| T41 | Restore matches count, wrong keys | Digest/identity mismatch | Restore duration |
| T42 | Restore missing ledger receipt | Business invariant violation | Separate RTO tracking |
| T43 | Backfill source/target diff | Identical logical cut | Migration throughput |
| T44 | Zero HTTP errors yet high `UNKNOWN` | Incomplete receipts/coverage | Request latency |
| T45 | 90% fast 429 throttles | Valid rejection semantics | Goodput vs. offered load |
| T46 | 1% timeouts dropped from histogram | Zero false PASSes | Tail latency tracking |
| T47 | Load generator saturated | Correctness measured independently | Offered vs. actual load |
| T48 | Short benchmark passes, soak leaks | Invariants hold over duration | Resource trendlines |

Not every test applies to every engine. Pick rows matching your data model, consistency/durability contract, and change blast radius while preserving a core smoke/invariant baseline.

## 109. Acceptance criteria for a combined correctness + performance report

| Code | Criterion | Required evidence |
| --- | --- | --- |
| AC-01 | Correctness and performance hold separate verdicts | Dual-gate report |
| AC-02 | Query/business contracts specified upfront | Contract spec |
| AC-03 | Oracle independent of implementation | Reference model/golden sets |
| AC-04 | Exact schema, version, and logical cut logged | Evidence manifest |
| AC-05 | Authorization and tenant scope tested | Positive/negative suites |
| AC-06 | Correctness suites cover concurrency | Concurrent histories |
| AC-07 | ACK-loss/`UNKNOWN` resolved accurately | Receipt reconciliation |
| AC-08 | Idempotency holds across retries/redeliveries | Operation ledger |
| AC-09 | Duplicate business effects never hidden | Invariant assertions |
| AC-10 | Read consistency checked per endpoint | Session/RYW suites |
| AC-11 | Eventual freshness measured/bounded | Lag distributions |
| AC-12 | Stale cache hits never pass correctness | Versioned cache tests |
| AC-13 | Deletes/tombstones never resurrect | Replay tests |
| AC-14 | Business transactions/ledgers verified | Domain oracle |
| AC-15 | Pagination/filters/sorting verified | Full result-set diffs |
| AC-16 | Approximate features meet quality bounds | Labeled evaluation sets |
| AC-17 | Fault tests carry safety evidence | Chaos histories |
| AC-18 | Benchmarks use representative load/data | Fixture/traffic manifests |
| AC-19 | Engine, driver, config, topology logged | Runtime inventory |
| AC-20 | Read/write consistency and durability aligned | Config diff |
| AC-21 | Logical RPS separated from physical attempts | Distinct counters |
| AC-22 | Goodput counts only verified correct effects | Business receipts |
| AC-23 | Errors, timeouts, and `UNKNOWN` included | Full outcome breakdown |
| AC-24 | Histograms/p99 carry sample counts and windows | Raw histogram metadata |
| AC-25 | No cross-cohort averaging of percentiles | Histogram merge method |
| AC-26 | Coordinated omission and generator caps checked | Load tool telemetry |
| AC-27 | Retry amplification and throttling tracked | Per-operation counters |
| AC-28 | Cost per correct operation reported | CPU/IO/RCU/WCU metrics |
| AC-29 | Hot partitions and tenant skew represented | Cohort breakdowns |
| AC-30 | CDC/cache/replica lag measured under load | Freshness telemetry |
| AC-31 | Any data defect blocks release | Policy-as-code gate |
| AC-32 | Missing oracle/coverage never passes | Inconclusive policy |
| AC-33 | Seeds and failing histories reproducible | Saved artifacts |
| AC-34 | Evidence redacted and access-controlled | Artifact RBAC |
| AC-35 | A/B runs control confounders | Experiment logs |
| AC-36 | New optimizations re-run correctness suites | Regression runs |
| AC-37 | Canaries enforce data/security abort rules | Rollout plan |
| AC-38 | Business/data owners sign off invariant scope | Recorded approval |
| AC-39 | SLO/correctness thresholds never relaxed silently | Contract revision log |
| AC-40 | Limitations and residual risks documented | Signed decision |

**Avoid setting every threshold blindly to zero**: product contracts may validly permit bounded staleness or approximation, whereas critical harms (lost ACKed writes, duplicate charges, tenant leaks) must remain strict blockers as defined by owners.

## 110. Exercise 1: fast yet stale read API

System behavior:

```text
POST order -> acknowledged revision 10.
GET immediately returns revision 9 in 4ms.
GET after 800ms returns revision 10.
```

Tasks:

1. Write two distinct contracts: strict RYW vs. eventual within 2 seconds.
2. Evaluate correctness under each contract.
3. Separate read p99 measurement from visibility delay measurement.
4. Design a `minRevision`/fallback token flow.
5. Distinguish cache hits from contract-valid responses.
6. Design a test where leader failover happens between the two requests.

## 111. Exercise 2: benchmark that dropped the tenant predicate

Before:

```text
Query tenant=T1/status=PAID
    returns 100 correct rows, p99 100ms.
```

After:

```text
Query status=PAID
    returns 200 rows (includes T2), p99 10ms.
```

Tasks:

- Explain why this is an invalid optimization.
- Design the result-set oracle and negative access checks.
- Propose an index or query rewrite that preserves the tenant predicate.
- Identify which performance metrics remain valid for diagnosing latency.
- State the release decision.

## 112. Exercise 3: retries creating phantom throughput

Observed:

```text
1,000 logical requests/s
1,900 DB attempts/s
900 confirmed unique business effects/s
50 correct rejections/s
50 unresolved outcomes/s
```

Tasks:

1. Compute retry amplification.
2. Compute verified goodput as defined in this lesson.
3. Explain why reporting `1,900 operations/s` as business throughput is invalid.
4. Specify how the 50 `UNKNOWN` outcomes must be resolved.
5. Propose retry budgets, backoff, and idempotency controls.
6. List which distinct latency metrics both users and data owners need.

## 113. Exercise 4: benchmarking with CAS vs. without CAS

An item starts with `stock = 100`. `1,000` concurrent reservation requests fire simultaneously.

Test results:

```text
Variant A (CAS):
    100 accepted
    900 rejected
    no oversell
    p99 60ms

Variant B (no CAS):
    300 accepted
    700 rejected
    ledger indicates only 100 stock
    p99 8ms
```

Tasks:

- Classify correctness vs. performance for both variants.
- Explain why B fails despite achieving more “completed orders”.
- Propose an optimization reducing contention while keeping invariants intact.
- Design a fault test covering retries and lost ACKs.
- Specify which ledger records `accepted` must reconcile against.

## 114. Exercise 5: eventual indexes

DynamoDB writes to the base table succeed immediately, while a GSI or search projection lags by 5 seconds. Product promises 10-second search freshness, yet the order-details endpoint promises RYW.

Tasks:

- Design the read paths for each endpoint.
- Clarify whether the GSI supports strongly consistent reads under service semantics.
- Measure visibility delay.
- Verify source data with an authoritative read.
- Design a fallback or explicit pending response.
- Write tests for late deletes and tenant isolation.

## 115. Exercise 6: MongoDB replicas and transactions

Application flow:

```text
Order source + outbox in a transaction.
Read API routes to secondary.
```

Tasks:

1. Define the durability and visibility contract.
2. Test transaction commit and outbox atomicity.
3. Test secondary lag under failover.
4. Choose an oracle for RYW.
5. Measure p99 split by primary vs. secondary.
6. Assess whether lowering read concern for speed is permissible.
7. Handle write timeouts using receipts/`operationId`.

## 116. Exercise 7: Cassandra/ScyllaDB LWT and hot partitions

100 clients concurrently write to one key using LWT/CAS.

Tasks:

- Specify expected accepted vs. rejected outcomes.
- Assert uniqueness and lost-update prevention.
- Measure CAS contention and p99 latency.
- Separate timeouts from confirmed conditional rejections.
- Assess what breaks if consistency levels are lowered.
- Design partitioning or key-level serialization strategies.
- Pick targeted fault-injection scenarios.

## 117. Exercise 8: Redis Streams fast processing with data loss

A consumer:

```text
Read event E.
XACK E immediately.
Update target database later.
```

If the consumer crashes before updating the database:

- Which effects can be lost?
- Will the backlog dashboard detect the loss?
- Design event receipts and idempotency.
- When must checkpoints/`XACK` commit per contract?
- When the target lacks shared transactions with Redis, what recovery model works?
- Track processing rate separately from time-to-business-effect.
- Write a test crashing between target effect and ACK.

## 118. Exercise 9: biased load generator

A benchmark configures 10k offered RPS with a closed-loop generator; as the server slows down, it sends only 4k RPS and measures 30 ms p99 over completed responses.

Tasks:

- Pinpoint every measurement distortion.
- Propose tracking offered, actual, and completed load.
- Account for timeouts, drops, and queue wait time.
- Verify generator CPU/network headroom.
- Select proper histogram and aggregation rules.
- Can you conclude the system handles 10k RPS?
- Show how correctness receipts integrate into the report.

## 119. Exercise 10: go/no-go decision

Two candidates:

```text
A:
    all critical invariants pass
    500 RPS goodput
    p99 100ms
    product target p99 <=150ms

B:
    one duplicate payment effect observed
    800 RPS observed HTTP successes
    p99 20ms
```

Questions:

- Which candidate is eligible for release?
- Can one payment bug be averaged out proportionally?
- If A still has unresolved unknown outcomes, what is its status?
- What extra evidence or approvals are required?
- How do you structure the report without composite scores?
- What safe techniques could optimize A further without violating invariants?

## 120. Dual-gate independent report template

```markdown
# NoSQL Correctness and Performance Experiment

## Identity and scope
- Experiment ID:
- Application / driver / server / topology:
- Workload class and traffic shape:
- Dataset schema and fixture version:
- Consistency / durability / auth contracts:
- Test environment and timestamp:
- Owner / reviewer:

## Correctness methods
- Independent oracle / reference model:
- Invariants and negative tests:
- Histories collected:
- Faults injected:
- Snapshot/commit cut:
- Operations verified:
- Unresolved / unknown:
- Missing, duplicate, changed business effects:
- Tenant and deletion checks:
- Coverage and limitations:

## Correctness result
- PASS / FAIL / INCONCLUSIVE:
- Violating trace IDs:
- Business impact:
- Corrective actions:

## Performance methods
- Offered workload and generator mode:
- Warmup / duration / sample size:
- Logical vs physical attempts:
- Success/reject/error/timeout denominators:
- Histogram and aggregation:
- Resource metrics and background load:

## Performance result
- Latency p50 / p95 / p99 by outcome:
- Correct confirmed goodput:
- Rejection / timeout / retry amplification:
- Cost per correct business operation:
- Freshness/CDC/cache delays:
- PASS / FAIL / INCONCLUSIVE:

## Decision
- Are both required gates PASS?
- Security / data / SLO sign-off:
- Canary and stop conditions:
- Evidence artifact links and hashes:
- Residual risks and next actions:
```

Populate templates using real measured telemetry. Never export raw user records, credentials, or sensitive tenant identifiers into public reports.

## 121. Compact decision log template

```yaml
changeId: "PERF-OPT-EXAMPLE"
operation: "orders.get"
candidate: "revision-aware-cache"
correctness:
  status: "PASS"
  oracleEvidence: "<restricted-link>"
  securityEvidence: "<restricted-link>"
  sampleAndCoverage: "<declared>"
performance:
  status: "PASS"
  benchmarkEvidence: "<link>"
  goodput: "<confirmed>"
  p99Ms: "<measured>"
  resourceCost: "<measured>"
limitations:
  - "<remaining-uncertainty>"
decision:
  release: false
  reason: "Pending production canary gate"
  approver: "<owner>"
```

`release: false` here indicates waiting for the production canary gate rather than contradicting the two passed evaluations. Final release still awaits operational/security sign-offs and rollout windows.

## 122. Misconceptions to eliminate

**“Low p99 means the query is correct.”** No; data can be stale, incomplete, or unauthorized.

**“HTTP 200 means the transaction committed.”** Only true when explicitly backed by API, driver, and DB contracts.

**“A timeout means the write rolled back.”** It may have committed right before the ACK dropped.

**“A query returning the right result once is enough.”** Concurrency and failovers surface hidden bugs.

**“All-green unit tests prove cluster safety.”** Distributed systems require integration, history, and fault testing.

**“Passing correctness tests proves the system is fast.”** No; realistic load benchmarks are still required.

**“A fast benchmark proves concurrency safety.”** No; invariant checks and receipts are required.

**“Every stale read is a bug.”** Valid under eventual consistency contracts within bounds—except where hard invariants forbid it.

**“Eventual means waiting arbitrarily long.”** Meaningful liveness/freshness bounds must exist.

**“Lowering consistency is a harmless optimization.”** It changes data guarantees.

**“A GSI must return fresh writes immediately.”** False by default for eventual indexes.

**“High cache hit rates prove correct data.”** Caches may serve stale revisions.

**“A CAS failure is a critical DB outage.”** Often expected contention rejection; classify properly.

**“More retries are always better.”** Can cause storms or duplicate side effects.

**“Every DB attempt counts as business throughput.”** Logical operations differ from physical attempts.

**“Returning `429` in 1ms is a successful completion.”** It may be valid throttling, not business completion.

**“Measuring latency only on 200 responses is fine.”** Dropping errors, timeouts, and `UNKNOWN` biases stats.

**“Averaging pod p99s gives cluster p99.”** Statistically invalid.

**“Closed-loop load generators guarantee offered load.”** Coordinated omission hides saturation.

**“Run B is faster purely because of the optimization.”** May be warm cache or JIT warmup.

**“Matching counts imply matching result sets.”** Missing and extra rows can cancel out.

**“Matching hashes prove business invariants.”** Hashing only verifies the selected fields at one cut.

**“Comparing current snapshots against old backups proves data loss.”** Compare strictly at equal logical cuts.

**“Delivering an outbox event once guarantees one effect.”** Delivery and effect are distinct.

**“Zero event backlog means zero missing data.”** Consumers may have skipped events silently.

**“Fast delete ACKs mean data vanished from all views.”** Check visibility and privacy propagation contracts.

**“Dropping the tenant filter is safe because the frontend filters anyway.”** DB/API boundaries must enforce isolation—never trust UI filters.

**“Approximate search is broken if not exact.”** Valid when approximate quality thresholds and security hold.

**“Zero errors in 10,000 trials proves zero defects.”** Finite statistics and fault coverage always leave uncertainty.

**“A tiny duplicate-payment rate can be offset by high throughput.”** Never trade invariants for raw score averages.

**“Experiment reports need one unified score.”** Maintain independent pass/fail gates.

**“Correctness belongs only to QA; performance belongs only to DevOps.”** Both span data models, drivers, APIs, and product contracts.

## 123. Pre-approval optimization checklist

```text
[ ] Operation/access pattern and business purpose clear.
[ ] Data consistency, durability, freshness contracts documented.
[ ] Tenant/authorization scope defined with negative tests.
[ ] Independent source of truth / oracle established.
[ ] Fixed fixtures, schemas, and canonical versions locked.
[ ] Full tests for keys/values, filters, sorting, pagination.
[ ] Appropriate CAS, atomicity, uniqueness, and idempotency tests.
[ ] Timeouts and UNKNOWN writes reconciled properly.
[ ] Read-your-writes, monotonic reads, and freshness match endpoint rules.
[ ] Deletes, tombstones, and TTLs never fail or resurrect.
[ ] CDC, outbox, and projection consistency verified.
[ ] External business effects and ledgers reconciled if present.
[ ] Faults, replication, and failovers tested at appropriate scope.
[ ] Expected conflicts/denials separated from system errors.
[ ] Performance benchmarks use representative workload/dataset/skew.
[ ] Driver, server, index, and consistency flags logged.
[ ] Cache warmth and background tasks controlled/documented.
[ ] Offered vs. completed load and generator headroom measured.
[ ] Timeouts, errors, and unknowns kept in proper denominators.
[ ] p95/p99 computed from merged histograms, never averaged.
[ ] Logical requests separated from physical attempts and confirmed effects.
[ ] Goodput counts only verified correct effects.
[ ] CPU/IO/network/RCU/WCU cost per correct operation evaluated.
[ ] Zero correctness/security violations masked by p99.
[ ] Business SLOs and consistency never relaxed silently.
[ ] Canary configured with explicit data-safety stop conditions.
[ ] Evidence stamped with timestamps, scope, seeds, and tool versions.
[ ] Correctness and performance reported separately (PASS/FAIL/INCONCLUSIVE).
[ ] Data/product owners signed off any approved exceptions.
```

## Conclusion

**Separating data correctness results from fast performance results** is a foundational principle in NoSQL testing. A result counts as **correct** only when it satisfies contracts on data values, access control, consistency, commit/ACK durability, idempotency, and business invariants. A result counts as **fast** only when latency, goodput, and resource efficiency are measured accurately against representative workloads, denominators, and reproducible methods. Neither property implies the other.

Across MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and derived read models, tuning indexes, caches, consistency levels, retries, transactions, CDC, or routing shifts latency **while simultaneously altering data visibility and safety**. Therefore, always start with **independent oracles, concurrent and fault-injected histories, authoritative receipts, and exact result-set/domain checks**, then evaluate **p95/p99 latency, logical goodput, retry amplification, resource cost, and freshness**. A fast `HTTP 200` does not prove a durable commit; a 2 ms stale query fails if read-your-writes was promised; and high throughput carrying duplicate charges is never acceptable.

Reliable engineering gates treat **correctness, security, and safety as hard mandatory constraints**, optimizing performance strictly inside the configurations that uphold them. When data breaks, the verdict is **FAIL** no matter how low the p99 sits; when oracles or coverage are missing, the verdict is **INCONCLUSIVE**; only when data is verified correct and performance meets SLOs under explicit conditions should release move forward. The ultimate goal is not **answering as fast as possible**, but **delivering the right answer to the right caller, preserving every promised effect, and doing so fast and efficiently enough for the product**.
