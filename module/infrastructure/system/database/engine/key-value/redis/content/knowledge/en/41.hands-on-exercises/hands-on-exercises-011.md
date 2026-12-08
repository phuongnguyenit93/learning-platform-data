# Evaluating Designs by Latency, Durability, Consistency, and Cost

A Redis design can respond very quickly while warm yet generate heavy source load after a restart. Another design keeps extra replicas and persistence yet still returns stale data because read paths use replicas or slow invalidation. To choose, you must evaluate the same business contract across multiple dimensions rather than comparing a single latency number or RAM size.

This hands-on exercise builds a repeatable evaluation process: lock down requirements, construct alternatives, measure baselines, inject controlled faults, reconcile data, and calculate cost. The final output is an evidence-backed design decision along with its untested limitations.

Redis behaviors are discussed at the Redis 7.2 baseline. Server, Java client, and framework versions must be locked and recorded in each test run's report.

## 1. Choosing One Common Business Operation Across All Options

Use an order-status reading service:

```text
GET order status by ID
UPDATE status with a stable operation ID
```

Each status has:

```text
orderId
status
monotonically increasing version per order
updatedAt
```

The source of truth is kept independent of Redis within the exercise's Redis-fault scope. Cache-enabled options must return the same API semantics, enforce the same authorization checks, and use the same source data.

Do not compare an option that only reads cache against an option that also commits business writes and conclude the first is more efficient. If responsibilities differ, numbers cannot be used for direct selection.

A fake Map can help test logic, yet cannot prove durability if the process holding the Map dies. When evaluating durability, you need an appropriate durable store or clearly stated fault scope, plus a reconciliation journal outside the failing Redis.

## 2. Writing the Contract and Mandatory Criteria

An illustrative set of requirements:

| Dimension | Exercise Criterion |
|---|---|
| Latency | p95/p99 at target load within the team's chosen budget |
| Data correctness | Never return wrong-schema status or mix up orders/tenants |
| Read-your-write | Flows requiring update confirmation must not read a version lower than the just-received token |
| Normal staleness | Bounded, defined, and verified per business rules |
| Business durability | Redis-only failures must not lose updates committed to the source of truth |
| Recovery | API returns to stability within the chosen RTO for each fault type |
| Cost | Fits within the defined resource and operational budget |

Learners must fill in thresholds before running tests. For example, p99 of 100 ms or RTO of 30 seconds only has meaning when tied to fault type, load, and environment scope; they are not universal Redis defaults.

RPO is acceptable data loss. RTO is recovery time for a defined function. In this exercise, separate the RPO of cache entries from the RPO of order data in the source.

Do not use a weighted total score to excuse violating a mandatory invariant. A cheap option that drops committed updates outside commitment must be marked failing before comparing optimization scores.

## 3. Options to Compare

Choose at least three of the following options:

| Option | Structure | Hypothesis to Measure |
|---|---|---|
| A | Direct reads from source of truth, no Redis cache | Fewer layers, yet source load and latency may be high |
| B | Cache-aside on standalone Redis, rebuildable cache | Reduces source reads; must tolerate cold starts and Redis outages |
| C | Cache-aside with replica and Sentinel, configured persistence | May reduce disruption/warm-up; increases resources and operations |
| D | Cache-aside on Cluster with replicas | Can distribute dataset/load; increases node count and topology requirements |

Every option commits business updates to the source per contract. Cache is strictly a read layer in this scenario.

Cache persistence does not automatically make order data more durable if the source of truth already holds it under another guarantee. Its benefit may lie in reload time and post-fault source load. The exercise must measure that benefit rather than awarding higher durability points merely for enabling AOF.

Similarly, Cluster is not automatically better for a small dataset or a single hot key. You must measure the actual bottleneck.

## 4. Keeping Comparisons Explainable

Record for each option:

- Node count, roles, CPU, RAM, disk, and container limits.
- Maxmemory, eviction policy, positive/negative TTLs, and serializer.
- RDB/AOF, replication, Sentinel, or Cluster topology.
- Primary/replica read paths and how clients discover endpoints.
- Timeouts, pools, retries, in-flight command caps, and stampede protection.
- Connections to the source of truth, connection pools, and source load limits.
- Payload, keyspace, hash tags, and application versions.

You may deliberately vary one factor to test a hypothesis, but you must record it in the comparison. If B and C differ in TTL, source budget, cache loader, and payload all at once, you cannot attribute all improvements to adding a replica.

Total cost must include source resources. A cheaply configured Redis that forces the database to double its capacity is not necessarily the cheaper option.

## 5. Building a Shared Workload

An illustrative profile, scalable down to fit the test environment:

```text
100,000 orders in the dataset
average payload around 2 KiB, with larger tail sizes
95% read calls, 5% updates
a hot-key group receiving a substantial share of traffic
increasing load levels, such as 100 -> 500 -> 1,000 requests/second
```

These numbers are exercise inputs, not claimed capacity of any system.

Include at least:

| Profile | Purpose |
|---|---|
| Warm cache | Measure normal operation |
| Cold cache | Measure source load and warm-up duration |
| Hot key | Observe concentrated load on one key/shard |
| Large tail payload | Measure transfer, decoding, buffers, and GC |
| Many non-existent IDs | Evaluate negative cache and validation |
| Concurrent updates with reads | Evaluate versioning and staleness |

Use the same seed or event set so runs receive equivalent inputs. If key distributions change across options without documentation, hit rate and latency can differ simply because the workload differed.

## 6. Measuring Latency by Business Request

Measurement should start when the business request is issued until the final outcome is received by the caller, including policy retries.

Record separately:

- End-to-end latency.
- Wait time on executor/concurrency limits.
- Connection borrow wait time when pooled.
- Client-side Redis command latency.
- Source load time.
- Encoding/decoding time and critical callbacks.

Use a monotonic clock for durations within one process. When comparing timestamps across machines, account for clock skew.

Do not report only latency of successful requests while dropping all timeouts from the table. You need error rates, timeout counts, and their deadlines as well. An option rejecting most requests might show very low p99 for successes yet fail business needs.

Do not average pod p99s to produce a service-wide p99. Aggregate distributions or histograms using a proper mechanism, with consistent buckets and measurement scopes.

## 7. Load Generation That Avoids Hiding Wait Time

A client that sends a new request only after the previous one completes automatically throttles down when the system slows. It is useful for some functional tests yet does not fully represent an arrival stream at a target rate.

The load generator should know:

```text
offered request rate
accepted rate
in-flight count
rejected or unscheduled counts
per-request outcome and latency
```

Bound in-flight requests so the load generator itself does not run out of memory. When hitting that limit, record overload rather than silently dropping samples and still claiming target throughput.

Check the load generator host's own resources. Saturated client CPU or a misconfigured connection pool can make results reflect the test harness rather than the Redis design.

Each profile needs clear warm-up and measurement windows. Do not mix startup class loading with steady state without classifying them.

## 8. Operation Journal for Measuring Durability

Each update uses a stable operation ID, preserved across retries. The journal outside Redis records:

```text
operationId
orderId
expected version/outcome
request and response timestamps
explicit success, explicit failure, or indeterminate outcome
```

After a fault, reconcile against the source of truth and the API path being evaluated.

Distinguish:

| Observation | Meaning |
|---|---|
| Cache entry lost, source intact | Lost cache/warm state, not yet business loss |
| Source committed yet cache returns stale version | Read-layer consistency bug/lag |
| Operation got success response yet missing from source | Durability issue within scope needing investigation |
| Timeout yet source applied it | Previously indeterminate outcome; must prevent duplicate side effects |
| Same operation applied twice | Idempotency bug even without data loss |

Do not use the highest ACKed sequence number to infer all prior numbers succeeded in a concurrent workload. You need the concrete set of operations and the outcome of each attempt.

If the source of truth also undergoes faults, expand the durability test scope accordingly. The baseline exercise states commitments only for Redis-specific faults and does not guarantee arbitrary database or storage failures.

## 9. Checking Consistency by Version, Not Just Value Presence

A response with the right `orderId` yet an old `status` can still violate the contract. Each update must produce a version sufficient to compare ordering per order.

Two basic cases:

### Read-your-write

```text
UPDATE order -> receive version V after commit
GET order in flow needing update confirmation
result must not be lower than V per API contract
```

If cache or replica has a lower version, you may need an appropriate source-read bypass or another mechanism. Do not treat replica reads as having the same semantics as primary/source reads.

### Observing Post-Update Staleness

```text
write new version and note commit timestamp
stop further updates to the test entity during observation window
read from instances on a bounded schedule
measure until all required read paths see the matching version
```

This isolation measures the staleness window without confusing a concurrent update that occurred after the read started.

In continuous-update workloads, correlate responses with versions committed prior to the appropriate boundary. Comparing solely against a later source GET can wrongly attribute a newer update to a read that started earlier.

## 10. Cache-Aside Race Must Be in the Evaluation

Actively orchestrate one scenario:

```text
A misses cache, reads version 1 from source
B commits version 2 and invalidates cache
A publishes version 1 after invalidation
```

TTL can partially bound how long a stale entry persists, yet does not create immediate consistency. A five-second TTL measured from publish time differs from promising "every source update is visible within five seconds of commit".

Evaluation output must state:

- Does the baseline accept this race?
- Is there a separate read-your-write path?
- Is there a generation/version check or ordered invalidation?
- If invalidation is lost after commit, who retries and reconciles?

An outbox or durable intent-recording mechanism can protect invalidation emission, yet ordering and convergence time still need evaluation. Do not award consistency points merely because code carries a `CacheEvict` annotation.

## 11. Scoped Fault-Injection Plan

| Fault | What to Measure |
|---|---|
| Stop standalone Redis cache | API/fallback, source peak load, warm-up |
| Primary failover in Sentinel | Client switches endpoint properly and read/write recovery time |
| One Cluster shard failover | Affected slots, routing, and availability scope |
| App-to-Redis path lost, source still up | Deadlines, fallback caps, and retries |
| Redis rejects writes due to memory | Failed cache puts/invalidations and business outcomes |
| Old node returns | Final role, stale connections, and resync |

Each case needs a healthy baseline, start timestamp, max duration, and cleanup. Do not inject multiple indistinguishable faults at once and blame a single cause.

A PING to a surviving node does not prove the API function recovered. Conversely, the API may serve via fallback before Redis fully recovers. Measure service RTO and Redis/cache warm-up time separately.

## 12. Evaluating Redis Durability by Data Role

In this scenario, Redis holds rebuildable cache. Therefore:

- RDB/AOF can affect restart speed and how much warm data is retained.
- Replication/failover can reduce certain interruptions.
- Losing cache is not losing updates committed at the source.
- Stale cache can still violate consistency requirements.

If changing the scenario so Redis holds jobs or authoritative source data, criteria must be rewritten. Normal Redis replication is asynchronous; a primary replying does not prove every replica received that write.

WAIT can support a replication confirmation policy within the command and connection's scope, yet does not turn Redis into a strongly consistent system or prevent all write loss. Persistence and failover must be tested under the exact configuration.

Do not take one zero-loss failover to conclude RPO is zero across all fault windows.

## 13. Calculating Cost Across the Entire Serving Path

A cost framework:

```text
total cost
    = Redis compute/RAM
      + persistence storage and I/O
      + network/replication
      + source compute/database share
      + observability, backups, and operations
```

Unit prices can come from internal data or be filled with explicitly documented dummy units. Do not pull an old remembered price and present it as a provider's current pricing.

Components to measure:

| Component | Input Evidence |
|---|---|
| Dataset and overhead | Used memory, sampled MEMORY USAGE, key counts, and payloads |
| Headroom | Peak RSS, buffers, fork/copy-on-write, and traffic spikes |
| Replicas | Actual copy count of the dataset and per-node resources |
| Storage | RDB/AOF, rewrites, and spare capacity |
| Network | Read/write bytes, replication, and resyncs |
| Source | QPS, latency, connections/concurrency, and needed capacity headroom |
| Operations | Expected deployment, investigation, recovery, and maintenance effort |

One primary with two replicas holds roughly three copies of the dataset under that topology. A three-shard Cluster with one replica per shard does not mean six nodes each hold the whole dataset: data is sharded and then replicated accordingly. However, overhead and headroom are still needed on every node.

Sentinel also uses management resources yet does not hold a copy of the dataset like data nodes. Do not calculate cost merely by multiplying process count by total dataset size.

## 14. Cache Hit Rate Must Connect to Source Load

A high hit rate can help yet is insufficient to conclude savings:

- Very large cached payloads can burn network/CPU.
- Even a small miss fraction can stampede onto the source.
- Negative caching can cut non-existent queries yet delay visibility of new data.
- Retries can push source attempts higher than business misses.
- Redis outages can shift nearly all load onto the source.

Report source calls/second, source concurrency, and source latency during steady state, cold start, and faults, alongside cache hits/misses.

Use the same negative-caching contract across options when it is not the variable actively being studied. Otherwise, an option may look better simply by skipping more source reads via a longer negative entry.

## 15. Organizing the Measurement Table

A template table for each profile:

| Metric | A | B | C | D |
|---|---|---|---|---|
| Offered requests/second | Fill measured | Fill measured | Fill measured | Fill measured |
| Success per contract | | | | |
| End-to-end p50/p95/p99 | | | | |
| Timeout/error rate | | | | |
| Source attempts/second | | | | |
| Redis CPU/RSS/network | N/A if unused | | | |
| Staleness/version violations | | | | |
| Service RTO | | | | |
| Cache/topology RTO | | | | |
| Missing/duplicate ops after reconciliation | | | | |
| Cost in chosen units | | | | |

Leave blank or mark unmeasured when evidence is missing. Do not enter 0 for "no metric" or "test not run".

Record request count, measurement duration, and repetition count. A handful of samples at p99 cannot establish stable tail latency. Repeated runs should have equivalent conditions rather than picking only the best run.

## 16. Filter Out Violating Options First, Then Seek Good Trade-Offs

The first step is checking mandatory criteria. Only options passing within required bounds proceed to optimization comparison.

Then you can use a Pareto view: if one option is no better on any dimension of interest while worse on at least one dimension, it has no clear advantage within that measurement set.

If using weighted scoring, you must:

- Choose weights beforehand or explain reasons for changes.
- Normalize scales so milliseconds and cost units are not added arbitrarily.
- Never let high scores mask mandatory data violations.
- Keep the raw measurement table so reviewers can re-evaluate.
- Check whether the decision flips if weights or measurement error shift slightly.

An option faster by a few milliseconds yet needing more nodes and operational effort may or may not fit depending on requirements. There is no universal "Cluster is always best" or "cache without persistence is always cheapest" answer for every workload.

## 17. Writing a Reviewable Design Decision

The decision record must state:

1. Business operation and committed fault scope.
2. Mandatory criteria and budgets.
3. Options tested, configurations, and workloads.
4. Key measurements alongside consistency/durability outcomes.
5. Chosen option and accepted trade-offs.
6. Conditions requiring the decision to be revisited.
7. Untested areas.

For example, a valid conclusion might say standalone cache meets current load when the source has sufficient fallback and cache data is rebuildable, yet must be revisited if hot keys or cold-start source load exceed budgets. That conclusion must rest on the exercise's measurements, not a canned recommendation.

Another decision might choose Sentinel because better RTO was measured for a required primary failure. The reason should not simply be having more nodes.

## 18. Traps That Skew Evaluations

| Trap | Why It Is Wrong |
|---|---|
| Measuring only warm cache | Ignores warm-up, expiration, and incidents |
| Measuring only PING | Does not represent payloads, serializers, and source path |
| Reporting only successful request latency | Hides timeouts and rejected requests |
| Averaging pod p99s | Does not yield accurate service-wide percentiles |
| Equating cache loss with business loss | Conflates cache role with source of truth |
| Adding replicas and scoring full consistency | Replication is asynchronous and read paths can still be stale |
| Omitting database fallback | Misses a large part of cost and load risk |
| Using mocks to prove failover | Lacks real topology, sockets, and replication |
| Comparing configs with different responsibilities | Latency/cost lack a common business denominator |
| Running tests without an operation journal | Cannot reconcile missing or duplicate data |

These traps are not fixed merely by running benchmarks longer. You must fix the question, measurement boundaries, and evidence collection.

## 19. Deliverables and Acceptance Checklist

Deliverables include option configurations, repeatable workloads, operation journals, result tables, and the design decision.

| Criterion | Evidence |
|---|---|
| Shared contract | API, source, and data responsibilities locked down |
| Scoped latency | Histograms/percentiles, errors, and full offered load |
| Reconciled durability | Acked/indeterminate operations checked at source and read layer |
| Consistency scenarios | Read-your-write, stale window, and load/update race |
| Orchestrated faults | Baseline, fault, deadline, restore, and final state |
| Full-system cost | Redis, source, storage, network, and operations |
| Conditional decision | Filter violations first, keep raw metrics, and state limits |
| Reproducibility | Versions, seeds, datasets, and configs recorded |

An extension exercise can change one assumption: tenfold larger dataset, slower source, one very hot key, or tighter staleness requirements. Predict which option will swap places before rerunning, then verify the prediction with measurements.

A Redis design evaluation is valuable when it connects speed to data responsibilities and the real cost of the serving path. A good choice does not need to top every metric; it must satisfy all mandatory commitments, have evidence for its chosen trade-offs, and know clearly when it must be revisited.