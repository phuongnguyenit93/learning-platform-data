# Re-Measuring After Changes and Avoiding Single-Metric Optimization in Redis

## 1. Why Can a "Faster" Optimization Make the System Worse?

Redis sits directly on the hot path of Java applications: reading lesson caches, updating sessions, counting views, ranking with Sorted Sets, processing Redis Streams, and serving multiple tenants. Seemingly reasonable changes—like raising pipeline depth, packing keys into a Hash, enabling client-side caching, or altering persistence policies—can improve one metric while causing side effects elsewhere.

Three illustrative scenarios:

- Raising pipeline depth from 1 to 32 commands/batch boosts **commands/s by 60%**, yet swells end-to-end p99 and output buffers; real-time interactive apps can slow down.
- Packing fields into a Hash cuts **`used_memory` by 25%**, yet turns the key hot, complicates per-entity TTLs, and raises p99 on large reads.
- Switching AOF from `everysec` to `no` lowers write latency, yet widens the **crash data-loss window** beyond business tolerance.

Therefore, a change only qualifies as an improvement when **it achieves a predefined goal, violates no critical constraints, and is verified through before-and-after measurement**.

> Core rule: never optimize p99, throughput, RAM, or CPU in isolation. Measure a **balanced metric set** and verify **correctness, data safety, and recoverability**.

### Learning Objectives

After this lesson, learners can:

1. Establish a reproducible baseline and benchmark dataset before modifying Redis/Java.
2. Select metrics across p50/p95/p99 latency, successful throughput, error rate, memory, CPU, I/O, replication lag, and correctness.
3. Run single-variable experiments controlling warm-up, duration, workload, noise, and sampling bias.
4. Compare two configurations using absolute deltas, percentage change, and SLO constraints.
5. Spot when improving one metric masks timeouts, inconsistency, queue backlogs, or RPO/RTO risks.
6. Re-measure across Redis CLI, `redis-benchmark`, and Java Jedis; decide rollout, canary, and rollback based on evidence.
7. Present objective conclusions distinguishing `PASS`, `FAIL`, and `INCONCLUSIVE`.

## 2. Start from Business Objectives, Not a Single Benchmark Number

Consider a Redis deployment serving three traffic classes: a course-reading API, a session-update API, and an email-task Stream. Each has distinct priorities:

| Feature | Primary objective | Guardrails to preserve |
| --- | --- | --- |
| Lesson metadata cache | API p99 and hit rate | Database load, RAM, staleness |
| Login sessions | Read/write latency and consistency | Accurate TTLs, error rate, session-loss risk |
| ZSET leaderboards | Fast top-N queries | Score/rank accuracy, key count, CPU |
| Email-task Stream | Completed-job throughput | Pending lag, duplicates, ACK/retry, memory/retention |
| Rate limiting | Deadlines and quota accuracy | Failover behavior, atomicity, unknown writes |

A sample read-API SLO (strictly illustrative) might be: **at least 8,000 successful requests/s**, **HTTP p99 ≤ 120 ms**, and **error rate ≤ 0.1%** under the defined workload. A change boosting Redis GET throughput while pushing API p99 past 120 ms **fails the SLO**, even if the Redis commands/s chart looks great.

An **improvement goal** differs from **non-negotiable guardrails**. For example, the goal may be cutting Redis RAM by 15%; guardrails are zero error-rate increase, p99 ≤ 25 ms, intact TTL/tenant isolation, and zero lost Stream jobs. Publish both before testing so criteria are never moved after seeing results.

## 3. Build a Balanced Set of Metrics

| Group | Metrics to measure | Question answered |
| --- | --- | --- |
| Client latency | p50, p95, p99, max, sample count | What latency do Java callers experience? |
| Redis latency | Command execution histogram, slowlog | Which commands keep the server busy/blocked? |
| Throughput | Successful Redis ops/s, HTTP rps, processed jobs/s | How much **valid work** completes? |
| Availability | Attempts, successes, timeouts, error rate, retry count | Was speed traded for failures? |
| Client pressure | Pool wait, in-flight commands, pipeline queues, JVM GC | Is the bottleneck in Java or Redis? |
| Redis CPU | User/sys CPU, command rates, event-loop pressure | Is CPU saturating? |
| Memory | `used_memory`, RSS, buffers, fragmentation, evictions | Are we exceeding RAM or `maxmemory`? |
| Network/disk | RTT, bytes/s, retransmits, AOF fsync, I/O latency | Where is infra constraining us? |
| Replication/Cluster | Replica lag, reconnects, MOVED/ASK, slot load | Are HA/Cluster healthy? |
| Queues/Streams | Pending count/age, end-to-end job time, DLQ | Is backlog building or duplicating? |
| Correctness | Checksums, TTLs, stale reads, `operationId`, reconciliation | Are results still right? |
| Recoverability | Observed RPO/RTO, restore drills | Did data-loss risk rise? |
| Cost | vCPU/RAM/disk/network and ops overhead | Is net resource usage lower? |

**Do not sum overlapping measurements:** `used_memory` already includes many structures and buffers accounted by Redis. For capacity planning, inspect RSS/OS/container usage plus corresponding breakdowns rather than summing every line of `MEMORY STATS` as independent pools.

### Picking a "North-Star Metric" Never Means Dropping Guardrails

An experiment might pick "job completion time" as its primary target, yet still enforce guardrails on error rate, data loss, duplicate effects, and RAM. No single metric captures every dimension of system quality.

## 4. Separate "Measuring Redis" from "Measuring an App Using Redis"

One command traverses multiple layers:

```text
HTTP request
  |
  v
Java thread / event loop
  |
  +-- borrow from connection pool
  +-- encode command / serialize
  +-- send request over network/TLS
  |
  v
Redis server: queue / execute command / build reply
  |
  v
network -> Java deserialize/callback
  |
  +-- business logic / SQL / other HTTP calls
  v
HTTP response
```

Measurements span different scopes:

- **Redis execution time:** server processing only, e.g., from `INFO commandstats` or `LATENCY HISTOGRAM` per version.
- **Client round-trip time:** from Java call to reply arrival, covering network, client, queues, and server.
- **End-to-end API time:** includes app logic and other dependencies.
- **Queue latency:** from task enqueue until worker completes the side effect, unlike just `XREADGROUP` delivery time.

Cutting Redis execution from 200 µs to 100 µs may **hardly move API p99** if most time is spent in network/SQL/Java GC. Conversely, cutting pool wait improves the API even if Redis server execution stays identical.

**Whenever reporting "p99 dropped", specify which segment and which request population were measured.**

## 5. Baseline: Capture Current State Before Changing Anything

Without a baseline, you cannot prove whether a change improved or degraded the system.

### Minimum Baseline Profile

```text
Run ID             : redis-opt-2026-11-29-baseline
Git commit / config: <commit-and-config-id>
Redis version      : <observed-version>
Topology           : standalone / Sentinel / Cluster
Java client/version: <observed-client-and-version>
Load generator     : <tool-version-and-host>
Dataset            : key cardinality, types, TTL, value sizes, hit ratio
Workload           : read/write ratio, arrival model, concurrency, key hotness
Warm-up            : <duration>
Measurement window : <duration>
Persistence        : RDB/AOF policy and snapshot/rewrite phase
Timeout/retries    : <configured-values>
Metrics            : p50/p95/p99, throughput, errors, CPU, RSS, network
Business guardrails: TTL correctness, job backlog, RPO/RTO as relevant
```

Replace placeholders with values **actually measured or read** from the environment. Never guess Redis versions from directory paths, or call a test machine's numbers a production SLO.

### Read-Only Commands in Authorized Redis Instances

```redis
INFO server
INFO stats
INFO commandstats
INFO clients
INFO memory
INFO persistence
INFO replication
SLOWLOG LEN
LATENCY LATEST
```

In Redis Cluster, `INFO` reports **the queried node's state**, not an automatic sum across primaries. Collect per node and aggregate appropriately per metric type.

**Never alter configs or generate load with read-only inspection.** When running benchmarks, use authorized lab/staging instances because many `redis-benchmark` modes write data.

## 6. Characterize the Real Workload Before Writing Benchmarks

If a system mostly runs `HGET` on large Hashes and `XREADGROUP`, a 100% empty-key `GET` benchmark is unrepresentative.

A complete workload profile specifies:

1. Ratios of `GET`, `SET`, `HGET`, `HSET`, `ZADD`, `ZRANGE`, `XADD`, `XREADGROUP`, etc. from telemetry.
2. Key and tenant distribution: uniform vs. hot-key skewed (Zipf-like).
3. Key/value sizes and hit/miss ratios, not just key count.
4. TTLs, expiration rates, and `maxmemory`/eviction pressure.
5. Request batch sizes, pipeline depth, multi-key ops, and Cluster slot locality.
6. Connection counts, pools, threads, pending commands, and network RTT/TLS.
7. Concurrency or arrival rates, burst profiles, and run duration.
8. Background load: replication, persistence, background jobs, and Java GC.

```text
Illustrative example — Learning application:
  65% GET/HGET course metadata
  15% SET/HSET/EXPIRE sessions
  10% ZADD/ZRANGE leaderboards
  10% XADD/XREADGROUP/XACK events
  Value size: 100 B - 8 KiB
  Key cardinality: 2 million
  30% of reads hitting top 1% hot keys
  Redis Cluster: 3 primaries, 3 replicas
```

This is a hypothetical profile for design guidance. When actual telemetry exists, **use the real distribution or document any deviations**.

### Never Change Workloads Between Baseline and Candidate

Do not compare "before" with 100,000 keys and 10 users against "after" with 1 million keys and 100 users and credit a single config line. To test scaling across dataset sizes or concurrency, define those levels as **pre-planned test pairs**.

## 7. Controlled Experimental Design

Simple structure:

```text
Baseline A: current config/code
Candidate B: only the proposed change

Both hold constant:
  dataset and key distribution
  hardware/network
  offered load and client configuration
  warm-up and measurement duration
  persistence / snapshot phase
  timeout/retry policy
  metrics and aggregation method
```

**Changing one variable at a time** clarifies causality. Changing pipelining, Hash schema, TLS, and Redis version together may look better, yet you cannot attribute gains to any individual factor; when bundled changes are unavoidable, treat them as **one treatment package** and avoid crediting single variables.

### A/B, A/A, and Paired Runs

- **A/A:** run two tests with identical configs to gauge background noise and validate the load generator.
- **A/B:** compare baseline against candidate under matching conditions.
- **Paired runs:** run A and B repeatedly under nearby conditions, ideally alternating/randomizing order to cut time-of-day bias.
- **Canary:** roll out to a small slice of real traffic with metrics/guardrails after passing lab benchmarks.

If running on a shared host with uncontrolled background load and noise is high, report **INCONCLUSIVE** instead of turning a noisy spike into solid proof.

## 8. Warm-Up, Steady State, Cold Start: Measure According to Purpose

### Before Measuring

- Preload representative keyspace and data structures.
- Warm connection pools, TLS sessions if applicable, and Java JIT.
- Let Redis allocator, dictionaries, and caches reach relative stability.
- Note when RDB `BGSAVE` or AOF rewrites might occur.
- Synchronize clocks/units between load generator and monitoring.

Example plan:

```text
Preload dataset      -> 2 minutes
Warm-up              -> 3 minutes (excluded from steady-state report)
Steady-state         -> 10 minutes
Controlled burst     -> 2 minutes
Recovery/observation -> separate per scenario
```

**This is not a universal standard duration.** If AOF rewrites happen every 20 minutes, a 10-minute test misses rewrite impact. Choose windows long enough to catch significant operational cycles, and test cold starts and failovers separately when users experience them.

### Avoid "Prettying Up" Results by Stripping Outliers

Do not delete spikes claiming they were "just GC" or "just a snapshot". GC and snapshots are **real production states**. If splitting phases for analysis, report both combined totals and per-phase numbers with reasons.

## 9. p50, p95, p99 After Changes: Compare the Full Distribution

Percentiles are not averages. Given N sorted latency observations in ascending order:

```text
nearest-rank p-th percentile:
  rank = ceil(N × p / 100)
  value = sorted[rank - 1]
```

Hypothetical before/after table under identical workload:

| Java GET latency metric | Baseline A | Candidate B |
| --- | ---: | ---: |
| p50 | 1.2 ms | 1.0 ms |
| p95 | 4.0 ms | 5.0 ms |
| p99 | 12.0 ms | 22.0 ms |
| Max | 300 ms | 500 ms |

Here **p50 improved 16.7%**, yet **p95 worsened 25%** and **p99 worsened 83.3%**. If the requirement is p99 ≤ 15 ms, the candidate **fails**, even with a better median.

### Percentiles Do Not Average or Add Directly

Never compute system-wide p99 by averaging per-JVM p99s, or average p99 across multiple minutes. To aggregate p99:

- Merge raw samples and recompute; or
- Merge histogram bucket counts sharing identical definitions/boundaries and derive quantiles from the combined distribution.

Include sample count, units, histogram resolution, and time window. With small sample counts, p99 swings heavily on just a few samples.

### Better Comparisons: Variance Ranges

One run with A=12 ms and B=11 ms does not prove improvement. Run repeated/paired trials and check variance and confidence intervals where appropriate. If uncertainty exceeds the expected gain, evidence is insufficient.

## 10. Never Let Timeouts Vanish from the p99 Table

A common pitfall:

```text
Baseline A:
  Attempted: 100,000
  Succeeded: 99,950
  Timed out/failed: 50
  p99 successful: 10 ms

Candidate B:
  Attempted: 100,000
  Succeeded: 98,000
  Timed out/failed: 2,000
  p99 successful: 8 ms
```

Candidate B has lower p99 over **successful samples**, yet error rate jumped from **0.05%** to **2%**. Never call B "faster overall" or "SLO-compliant" based solely on success-only p99.

Report at least: `attempted`, `completed`, `successful`, `timeouts`, `errorRate`, `successfulThroughput`, and latency calculation method. With retries, **user-perceived latency** must cover all attempts and backoffs, not just the final successful attempt.

### Coordinated Omission

Closed-loop load generators send the next request only after the previous finishes; when Redis pauses 500 ms, the generator stops issuing load and **misses arrivals that should have occurred**. Open-loop/fixed-rate tests tracking scheduled/accepted/rejected counts reveal tail latency under true offered load. Never rely solely on closed-loop p99 to certify fixed arrival rates without checking this bias.

## 11. Throughput and Latency Must Be Measured at Matching Load

Define throughput clearly:

```text
successful throughput = successful work / elapsed time
offered load          = intended/submitted work / elapsed time
```

For example, a pipeline reaches 60,000 commands/s, yet the API needs only 15,000 commands/s with strict p99. If the candidate has worse p99 at 15,000 commands/s, **higher peak throughput brings no business value**.

A load curve needs multiple operating points:

| Offered load | Baseline p99 | Candidate p99 | Candidate success rate |
| ---: | ---: | ---: | ---: |
| 5,000 ops/s | 3 ms | 3 ms | 100% |
| 15,000 ops/s | 7 ms | 5 ms | 100% |
| 30,000 ops/s | 15 ms | 12 ms | 99.99% |
| 50,000 ops/s | 50 ms | 120 ms | 98% |

At 15,000 ops/s the candidate wins; at 50,000 ops/s it loses, especially as errors climb. **A "winner" depends on the target load**, not an absolute label.

### Concurrency Is Not Fixed Arrival Rate

`redis-benchmark -c 50` uses 50 concurrent connections, not automatically 50,000 requests/s. When the server slows, closed-loop throughput drops as clients wait on replies. To verify SLOs at a fixed rate, use a generator supporting arrival schedules and report backlogs/rejections.

## 12. Memory, CPU, Disk, Network: Hidden Costs of Optimizations

Picking a config solely for p99 also fails if RAM/RSS breaches container limits or disk IOPS saturates later.

| Change | Observable benefit | Downsides to measure |
| --- | --- | --- |
| Deep pipelining | Higher commands/s, amortized network RTT | Pending requests, reply buffers, and p99 |
| Packing keys into Hashes | Fewer keys and less metadata RAM | Large/hot Hash, per-item TTL loss, encoding CPU |
| Client-side caching | Fewer Redis GETs, lower API median | JVM heap, stale data, invalidation/reconnects |
| AOF `appendfsync always` | Narrower write-loss window in crashes | Write p99, disk fsync, throughput |
| More frequent RDB snapshots | Closer backup points | Fork/COW RAM peak, disk I/O, latency |
| Replica reads | Offloads primary | Stale reads, consistency, replication lag |
| Raising `maxmemory` | Fewer evictions at a threshold | RSS/COW may breach container RAM |
| Lua/Functions batching ops | Fewer round-trips, atomic execution in scope | Command blocking, CPU, worst-case runtime |

### Useful Redis Metrics to Cross-Check

```redis
INFO commandstats
INFO stats
INFO memory
INFO clients
INFO replication
INFO persistence
LATENCY LATEST
LATENCY HISTOGRAM
SLOWLOG GET 20
```

- `INFO commandstats` reports calls and average execution time, **not Java p99**.
- `LATENCY HISTOGRAM` (where supported) captures server-side execution histograms, excluding full network/client waits.
- `used_memory_rss` is the Redis process RSS, **not total host/container RAM**.
- `INFO persistence` gives BGSAVE/AOF rewrite/fsync context for tail spikes.
- `INFO replication` reveals replica lag or full syncs triggered by policy changes.

## 13. Correctness Is a Guardrail, Not an Optional Goal

An optimization that breaks correctness is unacceptable regardless of throughput:

- Merging String keys into a Hash while breaking expected per-item TTLs.
- Enabling replica reads to cut p99 while returning revoked permissions.
- Lengthening cache TTLs for higher hit rates while serving lessons edited hours ago.
- Running `allkeys-lru` on a Redis instance holding critical Stream jobs that get evicted.
- Switching `XREADGROUP` + `XACK` to ACK immediately upon delivery to "boost throughput", losing jobs if workers crash before side effects.
- Retrying `INCR`/`XADD ... *` without an `operationId` on timeouts, causing double counts or duplicate events.
- Altering AOF policies to cut disk I/O without measuring observed RPO and failover behavior.

**Mandatory guardrails:** key/value checksums, business invariants, TTLs, tenant isolation, expected ordering, idempotency, Stream pending/recovery, persistence/replica failover, and backup/restore aligned with data criticality.

These checks must **PASS** or have explicitly evaluated impact before calling any change an improvement.

## 14. Example 1: Re-Measuring When Increasing Pipeline Depth

On an **authorized isolated Redis lab**, start with two commands:

```bash
redis-benchmark -h 127.0.0.1 -p 6379 -t get -n 200000 -c 50 -P 1
redis-benchmark -h 127.0.0.1 -p 6379 -t get -n 200000 -c 50 -P 16
```

Watch closely:

- Same Redis instance, dataset, key distribution, and clients.
- Hold `-n`, `-c`, payload/key sizes identical.
- Report tested command, commands/s, and p50/p95/p99 per version output; `-q` hides details.
- Collect `INFO clients`, output buffers, CPU, network, and Java caller p99 outside the benchmark.
- Repeat runs with warm-up and alternate A/B order to reduce noise.
- Built-in Redis benchmarks write/access test keys; **never run on production**.

**Interpretation:** if pipeline 16 raises commands/s while pushing buffer memory or Java p99 past guardrails, pick a modest pipeline depth or tune batching/concurrency. Never assume 16 is universally better than 1.

### Percentage Change Formula

```text
delta% = (candidate - baseline) / baseline × 100%

Throughput A = 40,000 ops/s
Throughput B = 60,000 ops/s
delta throughput = +50%

p99 A = 8 ms
p99 B = 12 ms
delta p99 = +50% (worse, because lower latency is better)
```

Both show `+50%`, yet **one improved and one degraded**. Define desired direction and acceptance thresholds for every metric.

## 15. Example 2: Moving Multiple String Keys into a Hash

Suppose each profile uses three String keys:

```text
profile:42:name   -> "An"
profile:42:status -> "active"
profile:42:level  -> "5"
```

Alternative design:

```text
profile:42 -> Hash {name:"An", status:"active", level:"5"}
```

The goal may be reducing key/dictionary entries and `used_memory`. However, if the app sets independent TTLs per String key, packing into **one Hash key** changes expiration granularity. Never declare victory on memory savings if sessions or profiles expire incorrectly.

### Two Independent Lab Tests

```redis
SET lab:opt:A:42:name An
SET lab:opt:A:42:status active
SET lab:opt:A:42:level 5

HSET lab:opt:B:42 name An status active level 5

GET lab:opt:A:42:status
HGET lab:opt:B:42 status

MEMORY USAGE lab:opt:A:42:status
MEMORY USAGE lab:opt:B:42
OBJECT ENCODING lab:opt:B:42
```

**Do not compare `MEMORY USAGE` of one String directly against the whole Hash and claim B uses more RAM.** Measure **total bytes across all keys/schema** for the same record count, subtracting baseline allocator overhead in the test environment. Also measure p95/p99 across real operations (GET/HGET/HSET, multi-field reads).

### Guardrails Beyond Memory

- TTL contract: is profile-wide TTL allowed, or is field-level expiry mandatory?
- Update contention: will concurrent threads updating one Hash create a hot key?
- Redis Cluster: which keys must share a slot? Will a hash tag create a hot shard?
- Data encoding: small Hashes use compact encodings like listpack, whereas growing Hashes switch encodings and change CPU/memory.
- Correctness: fields, serialization, defaults, and tenant isolation must remain intact.
- Rollback: can you revert from Hash back to Strings without losing updates written post-migration?

Conclusions must weigh **memory + latency + correctness + operations**, not just "saved N MB".

## 16. Example 3: Enabling Client-Side Caching and Checking Downsides

Client-side caching in Java or Redis client tracking reduces round trips to Redis. As hit rate rises, API median improves by skipping network RTT. Risks include:

- Cached data goes stale if invalidations drop or lag.
- Local JVM heap/GC grows from retained objects.
- Lost tracking/reconnects require full local invalidation or rebuilds.
- Hot keys and cache stampedes on synchronized expiration.
- Remaining Redis GETs become **cache misses**, shifting the sample mix of the Redis client p99 histogram.

### Verification Metric Set

| Before/after caching | Why needed? |
| --- | --- |
| HTTP p50/p95/p99 | Are users genuinely faster? |
| Redis round-trips/request | Did load actually drop? |
| Cache hit/miss rate | Is it worth the cache cost? |
| Staleness/correctness tests | Are stale contract-breaking values served? |
| JVM heap/GC pauses | Did memory pressure shift from Redis to JVM? |
| Redis ops/s and CPU | How much relief did Redis get? |
| Reconnect/invalidation errors | Do failures happen on network drops? |
| Cold-cache API p99 | Do deploys/failovers trigger request storms? |

If local caching cuts API p50 while serving stale permissions for 1 second when security demands immediate revocation, the change is **unacceptable**. Never use cache hit rate as a proxy for correctness.

## 17. Example 4: Changing AOF Policy and Checking RPO/RTO

Suppose a team proposes switching `appendfsync always` to `everysec` to lower write p99. Testing must cover:

1. Write p50/p95/p99, successful throughput, and error rate.
2. Disk fsync latency, AOF backlog/size, rewrites, and CPU.
3. Observed **RPO** across authorized failure tests (clean restart, process crash, lab-simulated OS/power loss, failover).
4. Observed **RTO** until app reads/writes and workers resume.
5. Integrity of ACKed writes after restore; backup and recovery plans.
6. Business contracts: is Redis a rebuildable cache or the sole authoritative store for jobs/sessions?

Redis AOF `everysec` attempts to fsync roughly every second—**not a hard RPO ≤ 1 second guarantee** across all environments and failure modes. Standard Redis replication is asynchronous; a primary ACK does not prove a promoted replica holds every write.

### Measure Lost Data with Independent Evidence

Maintain an **external ACK ledger** recording `writeId`, checksum, and `ackAt` outside the Redis under test, then reconcile every ACKed write after failure. Never keep the sole verification ledger inside the same Redis instance; if markers vanish too, the measurement deceives you.

**Never inject faults on production or shared Redis.** Node kills, power-loss tests, and AOF corruption drills belong strictly to isolated runbooks.

If a policy improves p99 while violating business RPO, never deploy it just for a nicer latency chart.

## 18. Java Jedis: Scoped Before–After Measurement

This Java snippet compares two ways of reading `status` from **preloaded** test data: String key vs. Hash field. It runs **A → B → B → A** to limit time-drift bias. It is not a full production workload; it demonstrates re-measuring and reporting full metrics.

```java
import java.util.Arrays;
import java.util.function.Supplier;
import redis.clients.jedis.Jedis;

public class RedisBeforeAfterMeasure {
    private static final int WARMUP = 2_000;
    private static final int SAMPLES = 20_000;
    private static final String EXPECTED = "active";

    private static double millis(long nanos) {
        return nanos / 1_000_000.0;
    }

    // Nearest-rank percentile, for p in (0, 100].
    private static long percentile(long[] sorted, double p) {
        if (sorted.length == 0) {
            throw new IllegalArgumentException("No successful samples");
        }
        int rank = (int) Math.ceil(p * sorted.length / 100.0);
        int index = Math.max(0, Math.min(sorted.length - 1, rank - 1));
        return sorted[index];
    }

    private static void measure(String label, Supplier<String> readOperation) {
        for (int i = 0; i < WARMUP; i++) {
            String value = readOperation.get();
            if (!EXPECTED.equals(value)) {
                throw new IllegalStateException("Warmup data mismatch");
            }
        }

        long[] samples = new long[SAMPLES];
        int successes = 0;
        int failures = 0;
        long wallStart = System.nanoTime();

        for (int i = 0; i < SAMPLES; i++) {
            long started = System.nanoTime();
            try {
                String value = readOperation.get();
                long elapsed = System.nanoTime() - started;

                if (EXPECTED.equals(value)) {
                    samples[successes++] = elapsed;
                } else {
                    failures++;
                }
            } catch (RuntimeException ex) {
                failures++;
            }
        }

        double totalSec = (System.nanoTime() - wallStart)
                / 1_000_000_000.0;
        double successfulOpsPerSecond = successes / totalSec;
        double errorRate = 100.0 * failures / SAMPLES;

        long[] valid = Arrays.copyOf(samples, successes);
        Arrays.sort(valid);

        System.out.println("=== " + label + " ===");
        System.out.printf(
                "attempted=%d success=%d failed=%d errorRate=%.3f%%%n",
                SAMPLES, successes, failures, errorRate);
        System.out.printf("successful throughput=%.1f ops/s%n",
                successfulOpsPerSecond);
        if (valid.length > 0) {
            System.out.printf(
                    "p50=%.3f ms p95=%.3f ms p99=%.3f ms max=%.3f ms%n",
                    millis(percentile(valid, 50)),
                    millis(percentile(valid, 95)),
                    millis(percentile(valid, 99)),
                    millis(valid[valid.length - 1]));
        }
    }

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            // ONLY use lab key prefixes on authorized test Redis.
            jedis.set("lab:opt:A:42:status", EXPECTED);
            jedis.hset("lab:opt:B:42", "status", EXPECTED);

            Supplier<String> a =
                    () -> jedis.get("lab:opt:A:42:status");
            Supplier<String> b =
                    () -> jedis.hget("lab:opt:B:42", "status");

            measure("A1 GET String", a);
            measure("B1 HGET Hash", b);
            measure("B2 HGET Hash", b);
            measure("A2 GET String", a);

            // Never delete keys outside the example's lab scope.
            jedis.del("lab:opt:A:42:status", "lab:opt:B:42");
        }
    }
}
```

### Interpreting the Java Results Accurately

- `System.nanoTime()` measures elapsed intervals, avoiding wall-clock skew.
- The timer wraps `get/hget` on the **client**, covering network, decoding, and command execution; it excludes connection pool borrowing because the connection was created beforehand.
- Only calls returning `EXPECTED` enter the percentile array; failures are counted **separately**.
- Successful throughput divides successes by total wall time of the measurement loop, including time burned by errors/timeouts.
- One connection running sequential closed-loop calls **does not measure peak cluster throughput**; never size 100 Java workers from it.
- If an exception occurs due to Redis disconnecting, the loop does not reconnect/recover. Warm-up failure aborts the run—record that as a failed test result rather than forcing a PASS.
- A1 and A2 can differ due to JIT, GC, caches, and external noise; repeat runs in controlled environments.
- This test **does not verify TTL changes, key counts, or total memory**; run separate correctness/memory tests before migrating String → Hash.

Never run this snippet against production schemas. For Redis Cluster, use a cluster-aware client, multiple seed nodes, topology refresh, and per-primary metrics—never one standalone `Jedis` to measure a cluster.

## 19. Comparing Metrics Across Repeated Runs

Suppose paired runs under identical workloads yield p99 (ms):

| Run | A (baseline) | B (candidate) | B − A |
| ---: | ---: | ---: | ---: |
| 1 | 9.8 | 9.2 | -0.6 |
| 2 | 10.3 | 9.4 | -0.9 |
| 3 | 9.7 | 9.6 | -0.1 |
| 4 | 10.0 | 9.3 | -0.7 |
| 5 | 10.2 | 9.5 | -0.7 |

These **hypothetical numbers** show why you inspect **differences and stability across runs**, not a single best run. Mean difference is -0.6 ms; that summarizes **cross-run p99 deltas**, **not a pooled p99 across all requests**.

### When Deeper Rigor Is Needed

- Save per-run histograms/raw samples tagged with run ID and window.
- Quantify uncertainty/intervals for **A–B effect** using appropriate statistical methods (e.g., paired bootstrap or repeated-trial analysis).
- Check sample sizes and multiple offered load levels, not just one point.
- Confirm **practical significance** (is saving 0.1 ms worth +20% RAM?).
- Never compare B's best run against A's worst run.

**Beware autocorrelation:** requests inside one run are not independent due to queueing, shared GC, or network bursts. Never treat millions of sequential samples as independent trials to claim artificially narrow confidence intervals.

## 20. When the Load Generator or Environment Distorts Measurements

A benchmark might end up measuring **load generator limits** instead of Redis:

- Load generator CPU hits 100%, failing to deliver offered load.
- Generator Java GC pauses while retaining huge sample arrays/logs.
- Generator NIC saturates on large payloads.
- Co-locating generator and Redis on the same host causes CPU contention.
- Container throttling, noisy neighbors, or sibling VMs steal resources.
- Unlogged disk snapshots/rewrites or OS page-cache shifts distort runs.
- DNS/TLS handshakes counted in one config yet skipped in the other.

### Check Before Concluding

1. Compare planned arrival rate against actual sent/accepted/completed counts.
2. Monitor generator CPU, GC, network, and pending requests.
3. Confirm identical TTLs/schemas/key distributions and request sizes.
4. When throughput stalls while generator CPU is saturated, **you have not proven Redis hit its ceiling**.
5. If comparing configs run at different times on shared infra, repeat/alternate order or mark inconclusive.
6. Log every canary/deploy/maintenance event occurring in the window.

An **INCONCLUSIVE** result beats a false conclusion produced by an underpowered measurement setup.

## 21. Redis Cluster: Optimizing One Shard Can Hurt Another

Redis Cluster partitions keys across 16,384 hash slots. If a candidate adds `{all}` hash tags to colocate keys for multi-key commands, **one primary becomes a hot shard** even while total cluster RAM stays plentiful.

```text
Baseline:
  Primary A: 20k ops/s, p99=4 ms
  Primary B: 22k ops/s, p99=5 ms
  Primary C: 18k ops/s, p99=4 ms

Candidate (skewed key tagging):
  Primary A: 45k ops/s, p99=75 ms
  Primary B:  8k ops/s, p99=2 ms
  Primary C:  7k ops/s, p99=2 ms
```

The candidate offloads two nodes while badly slowing users routed to A. Never cite **cluster-wide average CPU or throughput** as proof all shards improved.

### Per-Shard / Per-Node Checks

```redis
CLUSTER INFO
CLUSTER NODES
CLUSTER SHARDS
INFO commandstats
INFO memory
INFO replication
```

`INFO` hits **one specific node**, not the whole Cluster. Use cluster-aware tools/Java probes to track primaries by role, key class, and slot mapping.

### Failover and Resharding Tests

Changing key patterns or shard counts can trigger `MOVED`/`ASK`, reconnects, and latency during resharding. Benchmark:

- Stable topology before and after.
- Migration/reshard window under representative traffic.
- Primary failover and replica data consistency.
- API p99, error rate, `operationId`, and observed RPO/RTO where business rules require.

Never sacrifice Cluster availability just to raise one ops/s metric.

## 22. Checking Correctness When Optimizing Streams and Job Queues

A worker reading 100 entries/sec can be "optimized" to 1,000 entries/sec by ACKing immediately upon read; yet if the worker crashes before completing the side effect, jobs vanish from a business standpoint. Therefore **processed jobs/s** must count **validly completed jobs**, not just delivered `XREADGROUP` calls.

### Balanced Queue Metrics

| Metric | Trap if optimized alone |
| --- | --- |
| Delivered messages/s | Can rise even if handlers do nothing. |
| ACKs/s | Can rise by ACKing early or skipping validation. |
| Processed jobs/s | Requires defining committed side effects and idempotency. |
| Pending count/age | Can grow despite high message delivery throughput. |
| Retry/DLQ counts | Exposes poison messages and retry loops. |
| Duplicate effect rate | Retries can trigger unintended duplicate side effects. |
| RPO/data retention | Aggressive trimming/deletion drops unprocessed payloads. |
| End-to-end job p99 | Can be terrible even when `XREADGROUP` itself is fast. |

After tuning `COUNT`, `BLOCK`, batch ACKs, or concurrency, measure backlogs, idle pending entries, DLQ, CPU, RAM, and actual task execution latency. If the objective is **time until an email sends**, measuring Stream read latency alone targets the wrong boundary.

## 23. Canary, Staged Rollouts, and Rollback

Passing a lab benchmark does not guarantee safety on real traffic. Rollouts need layered gates:

```text
Design & SLO/guardrails
        |
        v
Lab baseline A/A and A/B
        |
        v
Staging representative load + correctness
        |
        v
Canary on traffic slice with matching control
        |
        v
Audit p50/p95/p99, throughput, errors, RSS, consistency
        |
        +-- Guardrail FAIL -> Rollback per runbook
        |
        v
Controlled rollout expansion
        |
        v
Full re-measurement, archive report and config baseline
```

### Caveat When Canary Shares a Redis Instance

If Java canary and control pods hit **the same Redis instance**, server-wide changes like `appendfsync` or `maxmemory-policy` hit the control group too; that is **not an isolated server-level A/B test**. To measure server causal impact, separate clusters/instances or use proper experimental isolation.

A Java-layer canary (e.g., client-side caching enabled for 5% of users) also requires balanced user/tenant and request-mix sampling so the canary does not accidentally receive only light traffic.

### Rollback Must Be Designed Upfront

- **Code-only**: revert binary/config if schemas and contracts stayed unchanged.
- **Key schema migration**: rollback may require dual-reads/dual-writes, backfills, and avoiding loss of post-deploy writes.
- **Redis persistence policy**: reverting config does not recover writes lost during the test.
- **Eviction policy**: evicted keys do not magically return on rollback; rebuild from source of truth.
- **Cluster resharding**: moving slots back needs a runbook, not a one-line YAML revert.
- **Streams**: mistaken ACKs or trims cannot be undone merely by redeploying older code.

Any optimization lacking a safe rollback and reconciliation plan must undergo risk review before rollout.

## 24. Avoid Local Optimizations That Harm the Overall System

An optimization inside Redis may simply **shift cost** onto another component:

| Local "improvement" | Shifted cost | Must re-measure |
| --- | --- | --- |
| Cache more | JVM RAM, stale data, invalidation | API correctness, GC, cache hit/miss |
| Send huge batches | Network/reply buffers, user wait time | p99, client memory, backpressure |
| Shrink Redis TTL to save RAM | More cache misses, SQL load | Database p99, API rps, CPU |
| Read replicas to save primary CPU | Data staleness, read-your-writes breaks | Replica lag, consistency violations |
| Compress payloads | Encode/decode CPU | End-to-end p99, throughput, RSS both sides |
| Add parallel workers | Downstream DB/API overload | Overall throughput, retry storms, queue age |
| Move logic into Lua | Redis main-thread CPU, blocking | Server execution histogram, sibling command p99 |
| Relax AOF fsync | Durability / observed RPO | Crash/restore drills, business data loss |

Draw the **service boundary** accurately: to speed up lesson loading on a learning platform, API latency, DB stability, Redis correctness, and memory headroom all matter—not GET latency alone.

## 25. Decision Scorecard: PASS, FAIL, or INCONCLUSIVE?

Lock thresholds **before running**. Hypothetical example:

- Goal: successful throughput at 20,000 ops/s offered load rises ≥ 10%.
- Guardrail 1: client GET p99 ≤ 15 ms.
- Guardrail 2: error rate ≤ 0.1%.
- Guardrail 3: Redis peak RSS increases ≤ 10%.
- Guardrail 4: all correctness/TTL/tenant-isolation tests PASS.
- Guardrail 5: durability stays within approved RPO.

After measurement:

| Criterion | Baseline | Candidate | Evaluation |
| --- | ---: | ---: | --- |
| Successful throughput | 18,000 ops/s | 21,000 ops/s | +16.7%, goal met |
| Client p99 | 9 ms | 14 ms | Meets cap, though clearly higher |
| Error rate | 0.02% | 0.06% | Meets cap |
| Peak RSS | 2.0 GiB | 2.4 GiB | +20%, **violated** |
| Correctness | PASS | PASS | Met |
| Durability | Unchanged | Unchanged | Met |

**Verdict: FAIL**, because the RAM guardrail failed despite higher throughput and compliant p99. Never loosen the guardrail to 25% after seeing results just to force a PASS.

### When Is It INCONCLUSIVE?

- Failed to deliver the target offered load.
- Datasets or configs differed across the two runs.
- Too few samples for p99 stability.
- Observed difference falls within background noise.
- Unattributed GC/maintenance/network event interfered.
- Missing critical measurements like error rate, memory, or correctness.

**INCONCLUSIVE is not a candidate FAIL**, yet neither does it prove improvement. Fix test conditions/metrics and rerun.

## 26. Diagnostic Checklist After a Change Worsens p99

When p50 drops yet p99 jumps:

1. **Verify sample definition:** does p99 cover the exact same endpoint/command and success/error set?
2. **Inspect errors/timeouts:** did slow requests time out and drop out of the histogram?
3. **Separate client vs. server:** compare `LATENCY HISTOGRAM`/`SLOWLOG`/`INFO commandstats` against Java client RTT.
4. **Check pools/in-flight:** did pipeline depth or concurrency create longer queues/pool waits?
5. **Check Java heap/GC:** did client-side caching or serialization spike allocations/GC pauses?
6. **Check Redis memory/CPU:** RSS, fragmentation, `maxmemory`, evictions, command mix, hot keys.
7. **Check persistence/network:** BGSAVE, AOF rewrite/fsync, replica sync, packet loss, cross-zone RTT.
8. **Check Cluster:** hot primary, `MOVED`/`ASK`, or constant topology refreshes?
9. **Test controlled revert:** if reverting to baseline under identical conditions restores p99, that supports the hypothesis without being sole proof.
10. **Document root cause and re-measurement results** before attempting rollout again.

Never run `KEYS *` on production to "find the cause"; it worsens load. Use rate-limited `SCAN`, telemetry, slowlogs, and test data as needed.

## 27. Auditable Before/After Report Template

Concise yet evidence-complete template:

```text
CHANGE_ID: perf-redis-011
GOAL: cut API p99 / cut memory / raise successful throughput
GUARDRAILS: p99, error rate, RSS, correctness, durability
BASELINE_VERSION: <git-sha-or-config-id>
CANDIDATE_VERSION: <git-sha-or-config-id>
REDIS_VERSION: <observed-server-version>
CLIENT_VERSION: <observed-client-version>
TOPOLOGY: standalone / Sentinel / Cluster + node count
HARDWARE: CPU/RAM/disk/network/zone
DATASET: key types/cardinality/value bytes/TTL/key distribution
WORKLOAD: read/write, concurrency, arrival rate, pipeline depth
TEST_PHASES: preload, warm-up, steady, burst, failover (if relevant)
TIMEOUTS_RETRIES: <values>
ATTEMPTED_SUCCESS_FAILED: <counts>
LATENCY: p50/p95/p99, scope, units, histogram method, samples
THROUGHPUT: successful operations/s, API requests/s
RESOURCES: CPU/RSS/buffers/network/disk/GC
CORRECTNESS: tests, stale reads, pending, duplicates, TTL
DURABILITY: observed RPO/RTO if relevant
RUNS: A/A, A/B repetitions, timestamps and variation
DECISION: PASS | FAIL | INCONCLUSIVE
ROLLBACK: exact conditions and owner/runbook
```

Archive the report tagged with **run ID** and benchmark/metrics artifacts in an approved store so operations teams can audit why a config was chosen. Never treat results from Redis hosts with differing versions/hardware as an exact comparison.

## 28. Practice Exercises: Re-Measuring and Selecting Configurations

### Exercise A — Reading Multi-Dimensional Tables

A candidate increases successful throughput from 30,000 to 45,000 ops/s, lowers p50 from 2 ms to 1.5 ms, raises p99 from 12 to 28 ms, and raises error rate from 0.05% to 1%.

1. Calculate throughput percentage gain (**50%**).
2. Calculate p99 percentage increase (**~133.3%**).
3. With guardrails p99 ≤ 20 ms and error rate ≤ 0.1%, verdict is **FAIL**.
4. Can you report the candidate "improved performance" showing only throughput? Why or why not?

### Exercise B — Redesigning a Pipeline Benchmark

In a Redis lab, test pipeline depths 1, 4, 16, and 64 at fixed concurrency and dataset. Collect:

- Commands/s and client p50/p95/p99.
- Pending requests, output buffer bytes, Redis CPU, RSS memory.
- Error/timeout rates and batch durations.
- Target offered load the app must sustain.

Pick **the smallest pipeline depth meeting targets** without violating guardrails, instead of the depth with max commands/s.

### Exercise C — Hash Memory Optimization

In an isolated Redis lab, store 100,000 identical profiles using individual String keys vs. Hashes. Measure total allocation with baseline subtraction, p95/p99 GET/HGET/HSET, TTL correctness, and Redis Cluster slot distribution.

**Question:** why can RAM savings from compact encoding on small Hashes vanish as field/value sizes grow and encoding converts?

### Exercise D — Local Caching

Suppose enabling a local cache cuts Redis GET/s by 80%, yet JVM GC pause p99 rises from 20 to 70 ms; during a disconnect, 3 calls returned revoked access permissions.

1. List which metrics improved and which degraded.
2. How can access-control correctness be violated?
3. Design a reconnect/invalidation test and source-of-truth recovery flow.
4. Which metrics decide whether rollout is allowed?

### Exercise E — Persistence and Data Loss

Configure two AOF settings in an authorized lab and measure write p99 and fsync pressure. In a dedicated crash/restore harness:

1. Record `writeId`/checksum/`ackAt` in an independent store.
2. Verify all ACKed writes after recovery.
3. Calculate observed loss count and observed RPO time.
4. Compare against business requirements, not write latency alone.
5. Never simulate power loss on production nodes.

### Exercise F — Canary and Rollback

A Redis key schema change introduces dual-read/dual-write at 5% canary traffic. Plan:

- Grouping canary/control by tenant and endpoint.
- Thresholds for p99, error rate, memory, stale data, and duplicate effects.
- Detecting workload/seasonality shifts.
- When a guardrail fails, how rollback preserves newly written data.
- Conditions making the test INCONCLUSIVE rather than PASS.

### Exercise G — Redis Cluster Hot Shard

After changing a hash tag, total Cluster commands/s rose 10%, while primary A p99 jumped from 8 to 100 ms. Analyze slot distribution, hot keys, pipeline routing, and per-tenant API latency; propose a revised key design and re-benchmark.

### Exercise H — Running A/A Before A/B

Run two identical baseline trials on the same workload, host, and version. If p99 diverges by 40% or throughput by 25%, list candidate causes across load generator, GC, noisy neighbors, snapshots, network, and sample counts before judging any candidate.

## 29. Self-Assessment Questions

1. Why can improving one isolated metric worsen the overall system?
2. Distinguish an optimization goal from non-negotiable guardrails.
3. Why do Redis server p99 and Java client p99 differ?
4. When running A/B comparisons, which variables must stay fixed?
5. Why run an A/A experiment before trusting a small A/B difference?
6. Can you average per-JVM p99s to compute system-wide p99?
7. When must an experiment be marked INCONCLUSIVE?
8. Why can lower success-only p99 alongside higher error rate represent a severe regression?
9. How does a concurrency-based benchmark differ from fixed arrival rate?
10. How can coordinated omission hide slow requests?
11. How do Redis commands/s and successful API rps differ?
12. Why can deep pipelining swell output buffers and hurt p99?
13. Besides memory, what must you check when migrating String keys into a Hash?
14. Client-side caching improves p50 yet can introduce what correctness bugs?
15. Why might faster replica reads fail sensitive business workflows?
16. How do AOF fsync policies affect both latency and RPO?
17. Why is `maxmemory` not a strict ceiling on RSS/COW?
18. In Redis Cluster, why do cluster-wide averages mask hot shards?
19. Why are ACKs/s insufficient to measure Stream worker effectiveness?
20. Can a Java canary sharing one Redis instance independently test a server-wide config change?
21. Why does rolling back code not automatically restore evicted or trimmed data?
22. When should you trade slightly higher p50 to protect p99 and error rates?
23. How do you compute percentage change for a "lower is better" metric?
24. Why do benchmarks require multiple runs and variance tracking?
25. Which fields are mandatory in a reproducible before-and-after report?

## 30. Conclusion

**Redis performance optimization does not end when you edit code or tweak configs.** The decisive step is **re-measuring under identical conditions**, comparing against the baseline, explaining every divergence, and confirming the change **never weakens business constraints**.

Measure **p50/p95/p99, successful throughput, attempts/errors/timeouts, CPU/RSS/buffers, disk/network, replication/queue backlogs, and correctness** together. For persistence, replication, or Cluster changes, also measure **RPO/RTO** and post-crash survival of ACKed writes. Explicitly record sample sets, measurement windows, warm-up, arrival models, concurrency, key/value distributions, and uncertainty bounds.

An optimization worth shipping is one that **hits its target under the real user workload**, repeats cleanly under controlled conditions, passes all guardrails, and deploys via canary with rollback ready. When evidence is lacking, choose **INCONCLUSIVE and re-measure** rather than chasing the prettiest chart.

### References

- Redis Docs — [Benchmark Redis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/): benchmarking methodology, concurrency, and pipelining.
- Redis Docs — [Latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/): Redis server, network, OS, and latency analysis.
- Redis Docs — [Latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/): diagnosing latency spikes.
- Redis command reference — [INFO](https://redis.io/docs/latest/commands/info/), [LATENCY HISTOGRAM](https://redis.io/docs/latest/commands/latency-histogram/), [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/).
- Redis Docs — [Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/), [Client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/).
- Redis Docs — [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/), [Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/), [Key eviction](https://redis.io/docs/latest/develop/reference/eviction/).
