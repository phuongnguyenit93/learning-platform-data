# Pre-Production Readiness Checklist for Non-Relational Access Layers

A NoSQL access layer is ready for production when the team holds evidence that it upholds business invariants, handles target load, fails per contract, and has a tested recovery path. Connecting to a database or passing a happy-path smoke test is insufficient.

This lesson provides a checklist for Java applications accessing MongoDB, Redis, Cassandra, and Neo4j. Few projects use all four stores. Apply each criterion according to the store's actual role: authoritative source, cache, query projection, or recommendation graph.

The running scenario is an online store: MongoDB holds products, inventory, and orders; Redis caches catalog data; Cassandra can hold order history projections; Neo4j can serve customer relationship queries. A system using only MongoDB can still apply this checklist, marking inapplicable items explicitly with reasons.

## 1. How to Use This Checklist

Every item needs four fields:

| Field | What to record |
|---|---|
| Status | Pass, fail, or not applicable |
| Evidence | Verified config, test output, query plans, or recovery drill logs |
| Owner | Role or person able to explain and resolve issues |
| Follow-up condition | Remaining work, due date, or trigger for re-evaluation |

Never mark "pass" merely because code exists or a doc mentions it. For instance, "retries enabled" is only an implementation note; evidence must prove retries do not duplicate writes, exceed budgets, or amplify overload.

"Not applicable" is also a decision requiring justification. Writing "Cassandra not used in this release" is valid; writing "not applicable" for source-data recovery simply because no time remained to test is not.

### Distinguishing Release Blockers from Tracked Improvements

Defects that corrupt data, bypass authorization, leave write outcomes unresolvable, or prevent recovering critical sources are release blockers. Optimizations that leave measured contracts intact can be tracked post-release with clear scope and owners.

Never use high pass counts to offset a single blocker. Passing 49 checks while failing double-deduction protection on inventory still leaves checkout unsafe.

A checklist is a point-in-time snapshot. Changing drivers, shard keys, consistency levels, graph structures, cache policies, or traffic expectations can invalidate earlier evidence.

## 2. Are Data Scope and Access Contracts Clear?

First, assign ownership for every fact and invariant. Without clear authoritative sources, criteria for retries, caching, and recovery cannot be evaluated properly.

| Criterion | Required evidence | Risk if missing |
|---|---|---|
| Every data group has an authoritative source | Diagram of sources, caches, projections, and sync paths | Two stores both treated as truth while holding diverging data |
| Every endpoint has concrete access patterns | Keys, filters, sorting, bounds, frequency, and concurrency | Fetching entire sets and filtering in Java |
| Freshness of each output is published | Read-after-write contract, projection lag, allowed cache staleness | User places an order yet is told no order exists |
| Write invariants are enumerated | Dedup order creation, non-negative stock, valid state transitions | Individual commands succeed while overall business state breaks |
| Tenant and permissions span every adapter | API contract, queries, and authorization checks | Data leaks across tenants or users |
| Every query bounds total work | Page size, traversal hops, partition count, timeouts | Small requests trigger unbounded backend work |
| Behavior on not-found, timeout, and dependency failure is defined | Error codes/statuses and reconciliation lookup paths | Timeouts mistaken for cancelled operations |

Reference role matrix:

| Access group | Example store | Guarantees to evaluate |
|---|---|---|
| Place orders and reserve stock | Source MongoDB | Deduplication, business atomicity, write acknowledgment durability |
| View product cards | Redis cache, source MongoDB | Allowed staleness, miss load, re-verification at checkout |
| View order history | Projection Cassandra if used | Sync lag, ordering, pagination, reading newly placed orders |
| Customer recommendations | Projection Neo4j if used | Traversal hops, load bounds, source-level permission checks |

Never use cached values for stock or permission checks merely because reads are faster. If a projection is promoted to make authoritative business decisions, re-evaluate it under authoritative-source standards and guarantees.

## 3. Java Drivers and Resource Lifecycles

Select drivers from execution models and real compatibility rather than merely checking the dependency tree. Record JDK, driver, server, and topology versions in deployment records; verify compatibility docs when pinning versions.

| Criterion | How to verify |
|---|---|
| Driver matches server, JDK, and required features | Project compatibility matrix; run real tests with transactions, routing, or clusters if used |
| Sync vs. reactive chosen intentionally | Threading diagram; never block event loops with blocking drivers |
| Clients/drivers reused as recommended | Actual instance counts and connection counts under load |
| Sessions, transactions, and dedicated connections closed cleanly | Lifecycle checks and repeated-request leak tests |
| Non-thread-safe objects never shared across requests | Scope checks on sessions/transactions and concurrency tests |
| Serialization explicitly defined | Mapping for IDs, datetimes, money, versions, nulls, and missing fields |
| Prepared/bound queries used appropriately | User input never concatenated into query syntax |
| Effective runtime configuration observable | Secret-redacted config snapshot; not just sample files |

### Driver-Specific Notes

- **MongoDB:** reuse clients; scope sessions and transactions to active work; verify effective read/write concerns, read preferences, and timeouts. Transaction callbacks may re-execute under driver retry rules, so omit external side effects.
- **Redis:** evaluate Lettuce or Jedis for concurrency and topology. Never assume every connection shares safely across all commands; blocking commands, Pub/Sub, transactions, and pipelines carry scoping requirements.
- **Cassandra:** reuse sessions appropriately; prepare statements and bind inputs per call; verify consistency levels, paging, retries, speculative execution, and business idempotency flags.
- **Neo4j:** reuse drivers; scope sessions/transactions to units of work and close cleanly; never share sessions across concurrent tasks. When read-after-write across routed cluster nodes is needed, pass causal contexts/bookmarks properly.

Some libraries pool explicitly; others multiplex requests over connections. Never apply a blanket "one physical connection per request" mental model across all drivers.

### Boundary Type Checks

Money needs exact arithmetic representations and explicit units; never casually store totals in binary floating-point types. Timestamps need clear timezone and precision conventions. Optimistic locking versions must preserve exact precision through serializers and drivers.

Test boundary values: empty IDs, Unicode strings, negative quantities, huge numbers, identical timestamps, and fields absent after schema upgrades. One wrong mapping can silently break cursors, version comparisons, or deduplication keys.

## 4. Timeouts, Concurrency Limits, and Retries

Every request shares an overall budget covering resource waits, driver calls, backoff, and response handling. Per-component timeouts must fit inside that budget.

| Criterion | Required evidence |
|---|---|
| Overall deadline exists for requests or jobs | Effective settings and remaining-budget logs |
| Pool/queue waiting is bounded | Overload tests; requests never hang indefinitely |
| Each downstream call has matching bounds | Slow-store and blackhole tests; distinguish caller timeout from server abort |
| In-flight concurrency is capped | Behavior at saturation, connection counts, and memory |
| Retries have max attempts, backoff, and jitter | Attempt traces during fault scenarios |
| Business or permanent input errors never retry | Insufficient stock, auth failures, invalid payloads |
| Multi-layer retries never amplify load unexpectedly | Dispatch counts across HTTP, service, driver, and consumer |
| Cancellations and interrupts honored | Cancelled requests; never swallow interrupts and keep looping |
| Load shedding exists when dependencies fail | Bounded load and contract-compliant errors |

Name stable business intents with `operationId` and individual tries with `attemptId`. After timeouts with unknown outcomes, retry using the same `operationId` rather than minting a new intent to dodge errors.

A "2-second timeout" line in a config file does not prove the full request stops in 2 seconds. Drivers have separate connect, execute, retry, and server-selection timers. Measure end-to-end paths and cross-check docs for your exact version.

Backoff spaces out retries yet never replaces concurrency limits and bounded queues. Under overload, unchecked retries turn localized hiccups into cascading outages.

## 5. Write Correctness, Transactions, and Deduplication

This group is critical for authoritative sources. Never pass it solely because a single command is atomic.

| Criterion | Minimum verification case |
|---|---|
| Deduplication keys have clear scope and TTL | Same key/same payload; same key/different payload; late arrival |
| Receipts coordinate with business effects | Crash after write before reply; retry creates no second effect |
| Unique constraints exist before taking traffic | Inspect metadata and run racing requests |
| Conditional updates protect versions/states | Concurrent edits on same version; only valid transitions apply |
| Stock or bounds checked atomically with writes | Two distinct operations race for final stock |
| Transactions span proper boundaries on supporting topology | Mid-flow fault; all changes commit/abort per contract |
| Retryable callbacks avoid external side effects | Callback re-runs never double-send emails/payments |
| Unknown write outcomes have resolution paths | Lookup operation/receipt under fitting consistency |
| State transitions and compensations are idempotent | Repeated cancel/expire never double-refunds stock |
| Outbox coordinates with source writes if emitting events | Source commits while relay is paused; events still publish later |

A unique key guards only its declared uniqueness. If inventory and receipt updates happen in two non-atomic steps, crash gaps persist even with unique `operationId`s.

### Store-Specific Confirmations

**MongoDB:** document and transaction boundaries, read/write concerns, read-after-write semantics, unique constraints under sharding. MongoDB transactions do not cover external payment HTTP calls.

**Redis:** atomic commands, scripts/functions, `MULTI/EXEC`, and pipelines carry different semantics. Scripts execute atomically yet never roll back prior writes on runtime errors. Multi-key cluster scripts must satisfy hash-slot rules. TTLs or evictions must never silently drop still-needed dedup proof.

**Cassandra:** consistency levels are not general cross-partition business transactions. LWTs require unknown-outcome handling and cost evaluation. Marking statements idempotent guides drivers; it does not make counters or unsafe commands safe.

**Neo4j:** graph transactions and constraints must reflect real identities. `MERGE` over patterns with changing properties fails to match prior intents. Managed transaction callbacks must tolerate re-execution.

## 6. Queries, Indexes, and Scalability

Indexes must derive from real queries and be verified on representative data. Test data must include skew: hot products, heavy-order customers, giant tenants, and high-degree graph nodes.

| Criterion | Required evidence |
|---|---|
| Critical queries have reviewed execution plans | Plans captured on representative data, not empty collections |
| Indexes align with filters and ordering | Keys/rows scanned vs. returned; no unexpected expensive sorts/scans |
| Pagination has tie-breakers and mutation contracts | Equal prices/timestamps; inserts/updates/deletes mid-pagination |
| No unbounded N+1 queries in Java | DB query counts per request as page size grows |
| Batch and result sizes are bounded | Memory, execution time, and payload bytes |
| Index write overhead measured | Write latency and storage before/after adding indexes |
| Distribution keys evaluated under skew | Hot partitions/shards/keys/nodes, not just averages |
| Capacity and growth plan exists | Data, indexes, logs, connections, and headroom |

### MongoDB

For catalogs keyed by tenant, primary category, and currency, test queries must reflect full predicates:

```javascript
db.products.find({
  tenantId: "shop-a",
  primaryCategoryId: "keyboard",
  status: "ACTIVE",
  currency: "VND"
})
.sort({ priceMinor: 1, _id: 1 })
.limit(24)
.explain("executionStats")
```

Inspect keys/docs examined, returned counts, and plan stages—not merely `executionTimeMillis` from one warm run. Test page one and deep cursor pages, optional filters, and skewed datasets.

If documents embed arrays, assess growth bounds and multikey index impact. Under sharding, verify shard keys route key queries cleanly instead of scattering everywhere. Adding indexes never rescues a shard key funneling one massive tenant onto one shard.

### Redis

- Key/value sizes, key counts, TTLs, and eviction policies are estimated.
- Hot keys and large batches are tested under realistic load.
- Hit ratios pair with miss latency and source load; never judge caching by hit ratio alone.
- Request paths never scan entire keyspaces to filter by attributes.
- Admin key-scanning jobs are bounded and scheduled; scanning is not a consistent snapshot unless guaranteed.

Under eviction, the app must separate harmless cache loss from losing business state. If `noeviction` rejects writes on full memory, test those write-failure paths; never assume every Redis issue turns into a benign cache miss.

### Cassandra

- Partition keys derive from access patterns with bounded growth.
- Clustering keys support required ordering and pagination.
- Partition sizes, tombstone counts, and load skew are measured.
- Regular traffic never relies on unindexed broad filtering.
- TTLs, deletes, compaction, and repairs align with read and recovery needs.
- Tables keyed for "customer orders per month" are never abused for arbitrary global scans.

Time buckets cap partition growth yet increase partitions touched per read. Measure long-tenured customers and bursty-bucket customers. Never rely on average order counts to assume partitions stay small.

### Neo4j

- Query entry points are indexed via suitable properties/constraints.
- Hop counts, edge types, and directions follow business specs.
- Test datasets include cycles and high-degree nodes.
- Plans reviewed via `EXPLAIN`; use controlled `PROFILE` in test environments.
- Timeouts and traversal work limits exist beyond final output limits.

`LIMIT 20` caps returned rows only; queries can still traverse huge subgraphs before emitting 20 results. If sampling or pruning intermediate sets, document clearly that outcomes become approximate.

## 7. Caches and Derived Projections

Caches and projections lower read latency while introducing stale, incomplete, or lagging states. Those states require explicit contracts and recovery paths.

| Criterion | Evidence or test case |
|---|---|
| Exact replicated fields are known | Projection schema and source mapping per field |
| Acceptable staleness defined by business | Measured end-to-end from source commit to visible read, not just consumer lag |
| Cache keys include tenant, schema version, and scope | Cross-tenant ID collisions; schema upgrades; permission-dependent views |
| Refill stampedes prevented | Hot key expiry; simultaneous misses across instances |
| Cache-bypass paths have load budgets | Redis down under heavy traffic; source protected from unbounded spikes |
| Cache-aside invalidation races handled per contract | Stale load overwriting after invalidation |
| Consumers handle duplicates and out-of-order events | Old version replayed after newer version |
| Deletes never resurrect stale records | Tombstones or post-delete version guards |
| Checkpoints never skip incomplete work | Partial batch failures or parallel partition workers |
| Rebuild and route cutover tested | Tested bootstrap, replay, reconciliation, cutover, and rollback |

TTLs do not guarantee readers see updates immediately upon source edits. Post-update cache invalidation can also race with stale refills. Evaluate real staleness and re-verify sensitive actions at the source.

### Evaluating True End-to-End Lag

```text
source commit
  -> outbox published
  -> event reaches consumer
  -> projection written
  -> query/cache observes new state
```

A consumer caught up to the stream tail does not prove the source outbox is empty. Monitor each stage separately plus oldest unpublished event age.

When invalid events enter dead-letter queues, never advance checkpoints claiming completeness. Track exact drift, block cutovers if needed, and provide replay procedures post-fix.

If a projection joins products, orders, and graph scores, a single version cannot describe all sources. Store per-dependency versions or define an enrichment aggregate lifecycle; never compare independent counters as one total order.

## 8. Security and Data Governance

Security verification checks live data paths: authentication, service-account grants, query binding, and what gets copied or logged.

| Criterion | How to verify |
|---|---|
| TLS and server identity verification enforced | Test mismatched certs/hostnames; never disable checks to bypass errors |
| Secrets absent from code and logs | Audit configs, exceptions, and redacted observability outputs |
| Service accounts follow least privilege | Read accounts cannot mutate data; app accounts lack admin grants |
| Credential/certificate rotation tested | Rotate secrets in test env; verify reconnects and in-flight requests |
| User inputs bound and bounded | Test strings with operators, special chars, oversized inputs, bad collection names |
| Tenant and authorization enforced on every path | Direct ID reads, caches, batches, graphs, and receipt lookups |
| Projections copy only needed fields | Audit schemas, event logs, and cached values |
| Admin actions separated from request paths | Callers cannot inject arbitrary collection, keyspace, database, or generation names |
| Deletion and retention scopes mapped | Inventory of source, caches, projections, event logs, and backups |

In MongoDB, never let clients submit raw arbitrary BSON filters straight to repositories. In Cypher or CQL, parameter binding does not replace restricting which query structures callers may invoke. In Redis, construct key namespaces and tenant scopes deterministically server-side.

Authorization projections or recommendation graphs can lag. When privacy changes must take effect immediately for sensitive actions, check the authoritative source. Never expose private data merely because a stale copy still shows an edge.

## 9. Observability, Health Checks, and Incident Runbooks

### Observability Sufficient to Explain Outcomes

| Criterion | Required evidence |
|---|---|
| Traces link endpoints to store calls | Call counts, waits, and retries visible per operation |
| Metrics separate waits from execution | Pool/queue wait, server selection, execution, backoff where supported |
| Data correctness and lag metrics exist | Duplicate ops, version conflicts, outbox lag, projection lag, cache misses |
| Alerts tie to impact and action | Contract-based thresholds, owners, and runbooks |
| Logs carry error codes/phases without leaking payloads | Real timeout incidents are diagnosable |
| Metric cardinality bounded | Never put `operationId` or raw query strings in unbounded metric tags |
| Dashboards capture normal baselines | Can distinguish anomalies from routine behavior |

`operationId` fits controlled logs/traces, yet explodes time-series counts in metric labels. Keep metric labels low-cardinality: operation type, store, and error class.

### Health Checks Must Not Cause Outages

Distinguish clearly:

- **Liveness:** process remains alive per system definition.
- **Readiness:** instance can currently serve its assigned traffic types.
- **Background functional probes:** deeper checks on queries, read/write health, or projection lag on bounded schedules.

Never let a brief hiccup in an optional dependency trigger cascading restarts across all instances. Conversely, never report ready for checkout if required authoritative sources are unreachable and no safe durable intake exists.

Frequent probes must be lightweight and time-bounded. Never run full scans, heavy graph traversals, or uncleaned writes inside probes. Startup checks should verify schemas/constraints before accepting load without turning every probe into a migration.

### Runbooks Must Answer Concrete Questions

```text
Is failure in source, cache, projection, or network?
Are any writes left in unknown-outcome state?
Which read path resolves status by operationId?
Which endpoints shed load or degrade gracefully?
Can we bypass cache without overwhelming the source?
Is projection lag in outbox, stream, consumer, or target store?
When do we halt cutover, roll back, or rebuild?
Who owns escalation and what proves recovery?
```

Runbooks saying only "restart the service" without checking data state fail on unknown write outcomes.

## 10. Backups, Recovery, and Rebuilds

Sources require backup/restore policies; caches and projections need tested rebuild paths or matching backups. Never treat non-source stores as casually wipeable without proven rebuild procedures.

| Criterion | Required evidence |
|---|---|
| Business-driven RPO/RTO | Acceptable data loss and outage window with clear scope |
| Backups include data plus required metadata | Source records, constraints/indexes, schemas, restart config |
| Restore rehearsed in separate environment | Measured duration and post-restore data reconciliation |
| Restore credentials/permissions ready | Process independent of unavailable staff or trapped secrets |
| Post-restore outbox/checkpoint rules defined | No dropped changes or contract-breaking duplicate effects |
| Projections have protected baseline/replay paths | Sufficient retention, start watermarks, version rules |
| Headroom exists for dual generations during rebuilds | Disk, I/O, connections, and impact on live traffic |
| Restored state verified via business assertions | Orders, stock, edges, and permissions accurate—not just booting processes |

Taking a backup cleanly does not prove restores work. Recovery time includes restoring data, building indexes if needed, catching up sync, reconciling, and resuming traffic.

If Redis is purely a cache, test booting cold while the source absorbs refill traffic. If Redis holds unique state like in-flight operation locks, it is no longer harmlessly evictable; re-evaluate durability and recovery.

If Cassandra or Neo4j holds projections, test wiping a test generation and rebuilding from source plus change stream. Retain versions/tombstones so old events never resurrect deleted data. If stream retention expired, detect and restart bootstrap rather than silently skipping ahead to live tail.

## 11. Controlled Schema Changes and Deployments

| Criterion | How to verify |
|---|---|
| Old and new code interoperate during transitions | Mixed-version reads/writes per rollout plan |
| Index/constraint builds planned before load | Size, build duration, handling existing constraint violations |
| Backfills bounded and resumable | Stop mid-run and resume without corrupting data |
| Change streams cover backfills gap-free | Snapshots/baselines aligned with events and versions |
| Route switches conditional and observable | Route version, active generation, and linked caches |
| Rollbacks compatible with new schemas | Never roll back old code onto data shapes it cannot parse |
| Legacy data cleaned up on schedule | Zero readers, requests, or caches targeting old generation |
| Rollouts tested under load and dependency faults | No simultaneous pool saturation or total readiness loss |

Adding fields typically needs dual-reading code, backfills, and verification before dropping old support. Changing shard keys, partition models, or graph shapes is a data migration, not just editing Java annotations.

If keeping an old generation for rollback, keep feeding it live changes or plan catch-up before switching back. Fast route flips do not make stale rollback targets fresh.

## 12. Pre-Production Verification Suite

Java contract tests catch mapping and retry bugs. Guarantees relying on transactions, consistency, constraints, clustering, or failovers require evidence on matching integration environments; mocked passes prove nothing about server semantics.

| Code | Scenario | Expected evidence |
|---|---|---|
| W1 | Re-sent `operationId`, identical payload | One business effect and stable receipt |
| W2 | Same `operationId`, different payload | Conflict detected; no new effect |
| W3 | Two operations race for final stock | Non-negative stock; both outcomes explainable |
| W4 | Commit succeeds yet reply hidden once | Retrying same key avoids double write; outcome resolvable |
| W5 | Failure mid-multi-step write | Entire operation honors declared atomic/compensation bounds |
| Q1 | Equal sort keys across multiple pages | Tie-breakers prevent drift; mid-browse edits match contract |
| Q2 | Large tenant, hot key, giant partition, high-degree node | Load and latency bounded; no runaway work |
| C1 | Redis down or cold cache stampede | Source and queues remain within policy limits |
| P1 | Duplicate, out-of-order, and delete-then-stale events | Zero duplicates, zero version regressions, zero resurrections |
| P2 | Consumer or backfill crashes mid-way | Resumes/replays gap-free; checkpoints stay accurate |
| S1 | Caller requests another tenant's ID | Zero leaks across source, cache, graph, or receipts |
| S2 | Credential/certificate rotation | Fresh connections and failure behavior match procedure |
| F1 | Store slow, unreachable, or topology shifts | Retries, timeouts, and unknown states match config contract |
| R1 | Source restore or projection rebuild | Duration, completeness, and business state reconciled |
| D1 | Mixed old/new code and rollback | Schema, route, and projection compatibility proven |

Make fault schedules reproducible whenever possible. For example, injecting a one-shot failure right after transaction commit and before returning replies exercises unknown-outcome paths deterministically without waiting on flaky networks. Label service-boundary hooks clearly; real driver timeout/failover tests remain a separate required suite.

For concurrency, synchronize threads with barriers or latches. Set finite cleanup timeouts and release hooks in `finally` so failed assertions never hang suites. With randomized fault tests, save seeds and key schedules; seeds alone do not lock down all thread interleavings.

### Test Report Contents

```text
Scenario code:
Contract and invariants under test:
JDK / driver / server / topology:
Consistency, timeout, retry, pool configs:
Dataset scale and distribution:
Initial state:
Fault schedule and sync points:
Caller outcomes:
Final authoritative source state:
Attempt counts vs. business effect counts:
Latency, resource usage, and discrepancies if any:
PASS/FAIL verdict and conclusion boundaries:
```

Never write simply "all tests green". Reviewers need to know which cluster shape, data volume, and failure branches remain untested.

## 13. Readiness Decisions by Business Flow

Long checklists can blur priorities. Structure sign-off reviews around four decision pillars backed by prior evidence.

### 13.1. Correctness and Access Control

Confirm authoritative sources, invariants, deduplication, transactions/conditional updates, and tenant isolation. Any known flaw capable of double-applying effects, corrupting counts, or leaking data must be fixed within launch scope.

### 13.2. Load Capacity

Check p50/p95/p99 latencies, error rates, query counts, and resource usage against load contracts. Verify skewed data, not only uniform sets. Sum connections across all app instances, consumers, and background jobs; modest per-instance pools can overwhelm databases when replicas scale out.

Isolate or budget resources between core flows and optional features where needed. Slow graph recommendations must never exhaust worker pools and time out order placement when architecture defines separate criticality tiers.

### 13.3. Failure Behavior and Recoverability

Confirm the system knows when to return business rejections, degrade gracefully, or report unknown outcomes. Fallbacks must be benchmarked. Bypassing a failed cache to read the source works only when source capacity and rate limits support that load.

Prove restores or rebuilds finish within target windows. Unmeasured targets fail automatically; never substitute guesses like "this store usually recovers fast".

### 13.4. Operational Change Readiness

Verify startup/readiness, observability, migrations, rollouts, rollbacks, and runbooks. On-call operators must hold sufficient permissions and docs to handle known incidents without relying on the original adapter author's memory.

Evaluate criteria per endpoint and store role. Optional dependencies may fail while the system honors degraded contracts. Critical dependencies must never be labeled "optional" merely to wave away missing evidence.

## 14. Example of Interpreting Checklist Outcomes

Suppose a team collects these results. This example illustrates decision reasoning, not measurements from a live system.

| Item | Hypothetical outcome | Assessment |
|---|---|---|
| Order after lost reply | Stable receipt, stock reserved once | Pass for tested case; archive config record |
| Same operationId, altered payload | Untested and no fingerprint check visible | Fail; missing proof for dedup invariant |
| Redis down | Fallback traffic saturates source pool | Fail for current load contract |
| Neo4j down | Recommendations omitted, core endpoints stay in budget | Pass for tested degradation path |
| Source restore | Backups exist yet restore untested | Fail; RTO and completeness unproven |

This example's verdict is Not Ready for intended scope. Recommendations need not stay up during every fault if contracts allow degradation; however, violations of invariants, load budgets, and recoverability must be fixed or scoped down explicitly.

After adding payload verification, rate-limiting fallbacks, and executing restore drills, re-run affected scenarios and update evidence. Unrelated measurements need not repeat if configs and scopes stayed intact; explain why prior evidence still holds.

### Final Sign-Off Record Template

```text
Release scope:
Endpoints and stores actively going live:
Authoritative sources:
JDK / driver / server versions:
Load, latency, and freshness contracts:
Correctness and security evidence:
Load and dependency-fault evidence:
Restore / rebuild evidence:
Open release blockers:
Tracked improvements, owners, and due dates:
Rollout / rollback plan:
Verdict: READY or NOT READY for the scope above
Date and sign-off owner:
```

A Ready verdict does not claim every future edge case was tested. It certifies the active scope, configurations, and evidence-backed assumptions at go-live time.

## 15. Lab Deliverables

Learners complete the lab by delivering:

1. Completed checklist with status, evidence, and owners; every "not applicable" justified.
2. Source/cache/projection matrix detailing consistency, authorization, and recovery contracts.
3. Effective configs for Java, drivers, pools/concurrency, timeouts, and retries.
4. Query plans and load test outputs on representative plus skewed datasets.
5. Verification reports for duplicates, post-timeout unknown outcomes, contention, cache/projection failures, and tenant isolation.
6. Evidence of restore or rebuild, reconciliation, and traffic resumption; data-compatible rollout/rollback plan.
7. Scoped readiness verdict listing open blockers or tracked follow-ups.

Tables and scenarios in this document guide evidence gathering rather than representing pre-executed tests. A checklist's value lies in tying every promise of the access layer to concrete verification and a response plan when that promise comes under threat.