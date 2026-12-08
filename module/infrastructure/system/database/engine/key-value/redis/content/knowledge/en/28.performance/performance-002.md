# Designing Benchmarks That Reflect Real Business Workloads on Redis

## 1. Why a Fast Benchmark Does Not Guarantee the System Meets User Needs

A learning platform development team runs `redis-benchmark` and sees Redis handling hundreds of thousands of simple operations per second. Based on this result, the team predicts the system will sustain tens of thousands of concurrent students. When live classes open, API p99 spikes sharply, cache misses cascade, a massive Sorted Set is queried heavily, Redis Cluster develops a hot shard, and the Java connection pool runs out of connections.

The contradiction is only superficial: the benchmark measured a **different workload** from the actual business workload. A benchmark is only useful when it answers: *"Given the expected operation mix, data sizes, concurrency, key lifetimes, and operating conditions, does the user experience still meet requirements?"*

This lesson belongs to the **Performance** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, where learners understand Redis String, Hash, Set, Sorted Set, Streams, TTL, persistence, key design, caching, transactions, replication, clustering, Java clients, and performance diagnosis. The focus is on **designing measurements that reflect business workloads**; do not turn a single QPS number into a production capacity promise.

### Learning Objectives

After this lesson, you can:

1. Translate API/user journey behaviors into a Redis operation matrix and distinguish *business requests* from *Redis commands*.
2. Collect distributions for read/write ratios, payloads, key cardinality, hot keys, TTL, cache misses, and existing data volume.
3. Choose an *open-loop* or *closed-loop* load generation model and understand coordinated omission.
4. Design comparable warmup, steady-state, spike, soak, and failure scenarios.
5. Measure end-to-end latency, Redis command latency, throughput, errors, p50/p95/p99, queue wait, and tail amplification.
6. Separate app/client/network costs from Redis server, persistence, replication, and Redis Cluster routing costs.
7. Define SLO criteria, capacity headroom, and pass/fail gates after an experiment.
8. Write a repeatable benchmark plan without exposing real data or impacting production.

## 2. Start from Business Behavior, Not from SET/GET Commands

An online learning API may consist of multiple operations:

```text
Student opens course page
    |
    v
GET /api/courses/42
    |
    +--> GET cache:course:42             (Redis)
    |      |
    |      +--> HIT: deserialize -> response
    |      |
    |      +--> MISS: query database
    |                 |
    |                 +--> SET cache:course:42 EX 300 (Redis)
    |
    +--> HINCRBY stats:course:42 views 1 (Redis)
    |
    v
HTTP response
```

An **HTTP request** is not equivalent to one Redis GET. On a cache hit, the request may invoke GET + HINCRBY; on a miss, it adds a DB query + SET. If the application uses pipelining, the request still generates multiple Redis commands, though network round-trips differ. If an error occurs, the client may retry or fall back, altering command ratios.

### 2.1. Two Commonly Confused Counting Units

| Unit | Example | Meaning |
|---|---|---|
| Business operations/s | 5,000 course page opens per second | Real product traffic |
| Redis commands/s | 7,000 GET + 5,000 HINCRBY + 700 SET/s | Actual command load hitting Redis |

What needs forecasting is **the relationship between the two units**, not choosing one to replace the other.

### 2.2. Each User Journey Can Have Fan-Out

Suppose the dashboard displays:

- Course info: 1 `GET`.
- Access permissions: 1 `HGET`.
- Student leaderboard: 1 `ZRANGE ... REV`.
- Progress scores: 1 `HMGET`.
- Recent notifications: 1 `XREVRANGE`.

One HTTP request can trigger **five Redis commands** and multiple round trips, or fewer if served by an application-level cache. Running a benchmark of 5,000 GET/s and reporting "ready for 5,000 dashboard requests/s" is wrong if a real dashboard generates 25,000 commands/s with different payload sizes and complexities.

### 2.3. Distinguish Command Count, Work, and Bytes

A `GET` returning 50 bytes, a `GET` returning 1 MiB, an `HGETALL` on a large Hash, a `ZRANGE` returning thousands of elements, and an `EVAL` running a long loop **do not have the same cost**. Even O(1) commands incur byte transmission, memory allocation, serialization, and network costs.

The minimum workload unit must specify **command + number of keys/elements touched + request/response sizes + access distribution + concurrency**.

## 3. Define SLOs Before Pressing Start

A good benchmark starts with a verifiable question:

> "At an expected peak of 3,000 requests/s, does the course page maintain p99 under 200 ms, HTTP errors under 0.1%, cache hits at least 90%, and enough remaining resources if one replica is lost?"

These figures are **study assumptions**, not fixed requirements for every Redis deployment.

### 3.1. Separate User SLOs from Redis Budgets

| Level | Example criterion | Why separate? |
|---|---|---|
| HTTP request | p99 under 200 ms, availability at least 99.9% | What the user observes |
| Service processing | p99 under 80 ms excluding Redis/DB | Serialization, business rules, thread scheduling |
| Redis command | p99 under 10 ms for small GETs in specified topology | Dependency tracking |
| Cache hit ratio | At least 90% on a defined GET group | Misses shift load to DB, inflating the tail |
| Redis error rate | Below acceptable threshold | Timeouts/READONLY/MOVED/failover all impact |
| Resource headroom | Spare CPU/network/memory capacity | Absorbs spikes, resyncs/failovers |

Do not set a goal like "Redis GET p99 under 1 ms" without specifying whether it is measured at the **server**, at a **same-AZ Java client**, or from an **HTTP gateway over TLS and cross-region links**. The three measurement points yield different numbers.

### 3.2. Latency Budget Is Not the Sum of p99s

A request has multiple steps:

```text
L_http =
  L_queueing_at_app
  + L_business
  + L_redis
  + L_db_if_miss
  + L_serialize
  + L_network_and_client
```

This represents timing along the processing path, but **you cannot add individual component p99s to obtain the overall request p99**: component distributions and correlations make the overall percentile differ from the sum of percentiles. Measure both **end-to-end** and **dependency spans** to pinpoint tail-latency contributors.

### 3.3. SLIs Require a Denominator

Definition:

\[
\text{errorRate}=
\frac{\text{failed requests}}{\text{total attempted requests}}
\]

In load tests, you must explicitly report **offered requests**, requests actually started, succeeded, timed out, dropped at the client, and in-flight requests unfinished at test end. Dividing only `errors / successfulRequests` underestimates or misrepresents the error rate when the system saturates.

## 4. Collect a Realistic Workload Profile

Before testing, gather data (anonymized or aggregated) across representative windows: normal hours, peak hours, post-deploy, concurrent class start times, and batch job execution windows.

### 4.1. Business Behavior Matrix

Hypothetical workload example for a learning system:

| Behavior | HTTP share | Common Redis commands | Special conditions |
|---|---:|---|---|
| Open course page | 45% | GET; SET EX on miss; HINCRBY | Very high key count, Zipf |
| View student profile | 20% | HMGET/HGET | Small Hash, data must be fresh |
| View leaderboard | 10% | ZRANGE ... REV WITHSCORES | Large Sorted Set, varying responses |
| Update progress | 15% | HSET; EXPIRE; possibly EVAL | Session-scoped writes, concurrency |
| Load notifications | 5% | XREVRANGE/XREAD | Read a few up to hundreds of entries |
| Emit lesson event | 5% | XADD; possibly trim | Concurrent bursts |

**Shares in this table are hypothetical for learning how to design workloads.** On a real system, derive them from filtered traces, logs, or APM of the application itself—do not guess solely from endpoint names.

### 4.2. Distribution Dimensions to Record

1. **Arrival rate:** average, per-minute peak, per-second peak, spikes/slopes, and diurnal pattern.
2. **Concurrency:** active in-flight requests, connections in use, queue length, and think time.
3. **Operation mix:** GET/SET/HGET/INCR/ZRANGE/XADD, share of commands with scripts/transactions.
4. **Key cardinality:** total accessible keys, active "hot" working set, new keys created/s.
5. **Access skew:** cold keys, hot keys, percentage of traffic hitting the top 1% of keys.
6. **Payload:** request and response bytes at p50/p95/p99, Hash fields, Sorted Set cardinality.
7. **Data state:** dataset size, memory fragmentation, expired/evicted key rates, TTL histogram.
8. **Cache dynamics:** hit/miss, stampede, negative caching, TTL expiry bursts.
9. **Client topology:** Java instance count, pools/connections, async/sync, TLS, network RTT, Redis Cluster/Sentinel.
10. **Background jobs:** replica sync, AOF rewrite, RDB snapshot, evictions, backups, and batch analytics.
11. **Failure states:** steady, primary loss, network jitter, replica lag, retry storms.

### 4.3. Do Not Use Payloads Containing PII in Simulations

Test data should be **synthetic/anonymized** while preserving distributions:

- Realistic key lengths and prefix/hashing structure.
- Value byte sizes, Hash field counts, Stream entry counts.
- Share of "hot" users, progress update frequency.
- TTLs and key creation/deletion patterns.

Never copy real login tokens, phone numbers, student content, emails, or payment data into benchmark environments. If production statistics must be used, export approved **histograms/aggregates** rather than identifiable raw traces.

## 5. Translate the Business Profile into a Weighted Command Sequence

Suppose peak hour has 2,000 HTTP requests/s:

```text
Course page:        900/s
Profile reads:      400/s
Leaderboard reads:  200/s
Progress updates:   300/s
Notification reads: 100/s
Event publishes:    100/s
Total:             2000/s
```

Assume each course page runs one GET and one HINCRBY with a 90% hit rate; the 10% miss adds a SET and one DB query:

```text
900 page/s -> 900 GET/s
            + 900 HINCRBY/s
            + 90 SET EX/s (miss path)
            + 90 DB queries/s
```

The remaining groups generate:

```text
400 HMGET/s
200 ZRANGE/s
300 HSET/s + 300 EXPIRE/s (assuming two separate commands)
100 XREVRANGE/s
100 XADD/s
```

Expected total Redis command rate:

\[
900+900+90+400+200+300+300+100+100
=3290\ \text{commands/s}
\]

**2,000 requests/s translates to 3,290 Redis commands/s**, before counting retries, cache refresh jobs, and invalidation. This result is illustrative and must be adjusted from real code/tracing. Note that `HINCRBY` and `HSET` are writes and must be routed to the corresponding primary in Cluster.

### 5.1. Conditional Weighting, Not Just Flat Command Ratios

If the 10% misses are concentrated on keys with 300 KiB values, a test issuing 10% random SETs with 32-byte values will not reproduce real network, serialization, Redis memory, or DB fallback behavior.

A good workload generator models **conditional behavior**:

```text
on course request:
  GET cache key
  if HIT: render
  if MISS:
      DB read
      serialize value with realistic size
      SET key EX ttl
  update view count according to product logic
```

If a benchmark only counts Redis commands, it will fail to measure **the cost the system pays for cache misses at the API/DB layer**. That is why you need both **Redis command microbenchmarks** and **application-level load tests**.

### 5.2. Client Retries Increase Offered Work

When Redis times out 2% of the time, Java may retry some commands. Example:

```text
Original requests:       2,000/s
Extra Redis retries:        100/s
Background reconciling:      50/s
```

During an incident, total Redis traffic is not just user traffic. If a load generator omits retries, the test underestimates load. If the load generator retries infinitely, the test turns into a self-DDoS stress test rather than reflecting the intended policy.

## 6. Key Distribution: Uniform vs. Hot-Key and Zipf

Sending uniform random requests across 1 million keys gives every key roughly equal access probability. Many real applications have skewed distributions: one popular course takes 20% of views, and the top 1% of courses draw 70% of traffic.

### 6.1. Uniform Workloads Can Be Too Easy

```text
Keys: course:1 ... course:1000000
Uniform: P(course:i) ~ 1 / 1,000,000
```

When keys span many Cluster slots, uniform workloads balance well across shards; this can hide hot shards/hot keys.

### 6.2. Zipf / Power-Law Is More Realistic for Many Products

For rank-ordered access:

\[
P(k)\propto \frac{1}{k^\alpha}
\]

where `k` is the key rank and `α` controls concentration. Do not pick α arbitrarily; calibrate it so the traffic share of top keys matches application statistics.

**Not every workload is Zipf**: a stream writing new session keys may be nearly uniform, while a single course's leaderboard can be extremely concentrated. Model each key family separately.

### 6.3. Hot Keys Are the True Unit of the Problem

```text
GET course:popular:42  -> 40,000/s
GET course:rare:*      -> 10,000/s total
```

In Redis Cluster, one hot key maps to **one hash slot and one primary**; sharding does not automatically split it. If a hot key receives excessive reads/writes, that shard's p99 can degrade severely while average cluster CPU stays low.

Mitigations must fit the workload: local caching, precomputed views, split counters/buckets where appropriate, smaller payloads, rate limiting, or changing the data model. Adding nodes without moving keys/slots or addressing the hot key itself will likely not improve things.

### 6.4. Key Cardinality and Working Set

A benchmark creating only 100 keys can produce CPU/L3 cache hits and allocator behavior completely different from production with 50 million keys. Define:

- **Total keyspace** at steady state.
- **Active working set** over 1/5/60 minutes.
- **New key creation rate**, update/delete/expire rates.
- Key/value encoding: small Hash/List/Set vs. large objects.
- Stratified value sizes in bytes and object lifetimes.

You do not always need to recreate the production dataset 1:1 if lab resources are constrained, but you must document the **scale factor** and its impact on the external validity of results.

## 7. How Strongly Do Data State, TTL, and Cache Hits Affect Results?

A benchmark on an empty Redis differs from a Redis holding tens of GiB of data, memory near `maxmemory`, many keys nearing expiration, and AOF rewrite running.

### 7.1. Cold, Warming, and Steady Cache

| State | Phenomenon | Impact |
|---|---|---|
| Cold cache | Most GETs miss, DB receives heavy queries | API p99 may be dominated by DB |
| Warming | Hit rate rises gradually, many SET/EXPIREs appear | Read/write mix shifts over time |
| Warm steady state | Working set has most hot keys cached | Redis throughput/CPU often differs from cold |
| Expiration wave | Many keys expire close together | Miss spike, DB burst, memory/CPU churn |
| Eviction pressure | maxmemory near threshold, keys evicted | Hit rate drops, churn increases |

If a team tests GET on preloaded keys and publishes a throughput number, they must state it is the **warm-cache hit path**. It cannot be used directly to predict user experience after a failover that forces cache rebuilding.

### 7.2. TTL Distribution Must Exist in the Workload

Example dataset for a learning platform:

```text
cache:course:*        TTL 300–900 s (jitter)
cache:catalog:*       TTL 30–120 s
session:*             TTL ~30 minutes, updated per policy
rate-limit:*          TTL per rate-limit window
leaderboard:*         Very long TTL or periodically refreshed
```

These are **example categories**; actual TTLs depend on business rules. Specifically:

- `SET ... EX` can refresh TTL.
- `HSET` on an existing key **does not automatically extend the key's TTL**; verify whether real code calls `EXPIRE` separately.
- Fixed-boundary TTLs (e.g., everything expiring at 00:00) can trigger a herd.
- Lifetimes determine steady-state cardinality and memory usage.

### 7.3. Estimating Concurrent Key Count

Given a steady new-key creation rate `λ` keys/s and average TTL `T` seconds, assuming keys are not updated/evicted early and workload is near steady state:

\[
N_{\mathrm{active}}\approx \lambda T
\]

Example with 500 new session keys/s and TTL 1,800 s:

\[
N_{\mathrm{active}}\approx500\times1800=900{,}000\ \text{keys}
\]

This is an **approximation**; many sessions extend TTL upon interaction, so the active working set may be higher or fluctuate differently. A benchmark creating only 10,000 keys does not represent a workload with nearly 900,000 session keys.

### 7.4. Eviction Is Part of the Workload

When using Redis as a cache with `maxmemory` and an eviction policy, measure:

```text
used_memory
used_memory_peak
used_memory_rss
mem_fragmentation_ratio
evicted_keys
expired_keys
keyspace_hits
keyspace_misses
```

These fields in `INFO memory`/`INFO stats` reflect different aspects. Rising `evicted_keys` does not automatically mean the application has failed, but if cache miss rate and DB load breach SLOs, it becomes a business performance issue. Use **deltas/rates over intervals**, not standalone cumulative counters.

## 8. Value Size Distribution and Command Complexity

A proper benchmark must simulate both **request and response bytes**. Do not just set `-d 100` across all key types.

### 8.1. Example Payload Histogram

| Data type | p50 response | p95 response | p99 response | Structure |
|---|---:|---:|---:|---|
| Course cache | 2 KiB | 20 KiB | 150 KiB | String JSON |
| Profile | 300 B | 1 KiB | 3 KiB | Hash fields |
| Leaderboard | 1 KiB | 8 KiB | 60 KiB | Sorted Set range |
| Stream events | 500 B | 4 KiB | 20 KiB | Streams entries |

These numbers are **hypothetical data for guidance**, not measured Redis benchmarks. If p99 response is 150 KiB and fans out across multiple Java instances, network/TLS/serialization can become the bottleneck even when Redis core commands are fast.

### 8.2. Separate Input Size and Output Size

```text
GET short-key            small request, response can be very large
HGETALL giant-hash       small request, very large response
ZRANGE rank 0 9          small request, small response
ZRANGE rank 0 99999      small request, massive response
XREAD COUNT 100          response depends on entries and blocking behavior
SET large-value          large request, small "OK" response
```

When comparing two approaches using Hash/JSON/Sorted Set, keep **the returned data serving the same business result** consistent. Do not compare `GET` of an entire 100 KiB JSON against `HGET` of one 100 B field and claim Redis Hash is faster for all tasks.

### 8.3. Use Appropriate Command Variants

Commands reading sorted data can use:

```redis
ZRANGE leaderboard:course:42 0 9 REV WITHSCORES
```

Assume the Sorted Set is populated and the environment supports the `REV` argument. Never use `KEYS *` to simulate listing keys for a normal API: that pattern can scan the entire keyspace. In real apps, design indexes/`SCAN` carefully and verify workloads against real access patterns.

### 8.4. Measure Expensive Operations Under Normal Load

A rare but time-consuming command can dictate p99:

- `HGETALL` on a Hash with thousands of fields.
- `SMEMBERS` on a giant Set.
- `ZRANGE` over a wide range.
- Lua scripts/Redis Functions with unbounded loops.
- `SUNION` or operations across multiple large collections.
- `EVAL` touching too many keys/data on a single Redis node.

A benchmark running only small O(1) commands misses these long-tail operations. In Redis, one expensive command can prolong processing for other requests sharing the same event loop; this effect is invisible when running a heavy command in isolation.

## 9. Load Generation Models: Open-Loop and Closed-Loop

### 9.1. Closed-Loop: A User Waits for a Response Before Sending Next

```text
Virtual user:
  send request
  wait response
  think time 1 second
  send next request
```

If the server slows down, virtual users naturally send fewer requests because they are waiting; **offered load drops with latency**. Closed-loop suits simulating concurrent user counts and sequential user journeys, but easily masks real load when production sees independent arrivals.

### 9.2. Open-Loop: Arrivals Scheduled Independently of Responses

```text
Schedule:
  t=0 ms   request A
  t=5 ms   request B
  t=10 ms  request C
  ...
Each request has its own deadline starting from its scheduled time.
```

If Redis slows down, requests keep arriving at the target rate, so queues/timeouts grow; this tests **traffic absorption capacity** and reveals the saturation point.

### 9.3. Both Have Their Place

| Goal | Suitable approach | What must be reported |
|---|---|---|
| Experience of 500 active app users | Closed-loop with realistic think time | Active users, actual throughput, latency |
| Peak 4,000 requests/s independent of response | Open-loop/timestamp schedule | Offered vs. achieved rate, queue, dropped |
| Load beyond capacity to saturation | Stepped open-loop ramp | Point where errors/latency erupt |
| Flow "open lesson → take quiz → save progress" | Virtual user journey | Session state, think time, branch ratios |
| Stress testing circuit breaker response | Open-loop or mixed | Retry rate, failure budget |

Do not run a closed-loop benchmark with 100 clients firing continuously and extrapolate that the system will handle 20,000 real users if think times, networks, and command mixes differ.

## 10. Coordinated Omission: The Dangerous p99 Trap

**Coordinated omission** happens when a load generator only measures requests actually sent, while **failing to properly account for requests that should have been issued but were delayed in scheduling because the server/driver was busy**. Results can severely underestimate tail latency and real-world traffic impact.

### 10.1. Simple Example

A sequential generator plans to send 100 requests/s, i.e., one request every 10 ms. Redis stalls for 1 second:

```text
Expected arrivals:  100 requests in 1 second
Actual generator:     1 request waiting + 99 requests not generated
Recorded sample:      1 latency sample ~1000 ms
Missing:              99 requests that would have waited, omitted from stats
```

If the system runs fast afterward, p99 over sent requests may look fine even though expected traffic was severely delayed.

### 10.2. Fixing It in Test Design

- Use an open-loop generator with **scheduled arrival timestamps**.
- Measure latency from **scheduled start** to completion/failure when testing response under incoming load.
- Record dropped/late arrivals and queue wait rather than discarding them silently.
- If using a histogram tool with coordinated omission correction, understand the correction's assumptions and publish the config.
- Measure both p99 of **observed requests** and p99/latency of the **offered schedule** when possible.

**Histogram software alone cannot fix everything** if the generator lacks the CPU/network to issue load on schedule. Load generator saturation must be monitored independently.

### 10.3. "All Requests Succeeded" Can Still Be a Flawed Measurement

If a closed-loop generator stops creating new requests when the server slows, the error rate can be 0% while throughput is 10x lower than required. The valid conclusion is **the system has not proven it can sustain the offered rate**, not "PASS because there were zero errors".

## 11. Arrival Patterns: Steady, Ramp, Spike, Soak, and Burst

An operational day does not have a single constant QPS:

```text
Requests/s
  8000 |                 /\       /\
  6000 |                /  \_____/  \__
  4000 |          _____/
  2000 |_________/
        +---------------------------------> time
        baseline  ramp   class start  burst
```

### 11.1. Scenarios to Separate

| Scenario | Design | Question |
|---|---|---|
| Baseline | Low load, warm cache | Are there config/baseline latency bugs? |
| Steady peak | Stable offered QPS for sufficient duration | Are p99/error SLOs met? |
| Ramp | Increase QPS in small steps | At what level does the knee/break point appear? |
| Spike | Sharp surge over a few seconds | Do queues/circuit breakers protect the system? |
| Soak | Extended representative load | Memory leaks, fragmentation, connection leaks? |
| Cold start | Unwarmed cache/database | How severe are the miss storm and DB pressure? |
| TTL wave | Many keys expire simultaneously | Does a cache stampede occur? |
| Failover | Primary fails, replica promoted | RTO, RPO, routing, retry storm? |
| Background maintenance | AOF rewrite/RDB/resync | How is p99 affected? |

### 11.2. Ramp to Find the Curve, Not to Chase a Single Record

Example:

```text
500 -> 1000 -> 1500 -> 2000 -> 2500 -> 3000 req/s
```

At each step, wait for stabilization and record metrics plus configuration. **Max sustainable throughput** is the load level still meeting error/latency/SLO targets under defined conditions—not the highest QPS sustained for a few seconds before timing out.

### 11.3. Soak Tests Must Measure Drift

A 1–4 hour soak (or longer if the workload requires) should track:

- Java heap, GC pauses, event-loop utilization.
- Redis RSS memory, fragmentation, client buffers.
- Connected clients and reconnects.
- Cache hit/miss drift, expired/evicted rates.
- CPU/network trends, AOF/RDB, and replication.
- Per-window p99, not just a single session-wide percentile.

If a test shows good p99 for 2 minutes but degrades after 30 minutes due to cache churn or GC, a "quick 2-minute benchmark" does not represent operational load.

## 12. Warmup, Steady State, and Sampling Methodology

### 12.1. Structure of a Test Session

```text
1. Sanity check: right cluster/DB/permissions, zero prod traffic
2. Preload data: matching cardinality, sizes, TTL histogram
3. Warmup: trigger JIT, pools, connections/TLS, target cache state
4. Stabilize: rates/memory/cache hits no longer drifting significantly
5. Measurement window: record timestamps + all success/error metrics
6. Cooldown: inspect background jobs and resource recovery
7. Archive: configs, dataset seed, results, diff, versions
```

Note that **warmup must not erase the cold-start scenario**: if measuring cold cache, make that a separate test with a controlled reset of initial state rather than folding it into warm steady state.

### 12.2. Never Rely on a Single Run

Repeat runs using the same config and workload seed (e.g., 3–5 runs at key load levels), reporting cross-run variance and environmental drifts. For A/B optimization comparisons:

1. Hold workload mix, key distribution, payloads, dataset, and offered rate constant.
2. Hold instance size, CPU pinning/limits, zone, network, and Redis version constant unless version is the variable under test.
3. Never run two benchmarks sharing the same Redis concurrently unless deliberately testing contention.
4. Alternate A/B run order to reduce cache/thermal/background maintenance bias.
5. Report p50/p95/p99/errors/capacity with variance, not just median QPS.

### 12.3. Verify Load Was Actually Delivered

```text
target_offered_rate
actual_scheduled_rate
actual_started_rate
completed_success_rate
completed_error_rate
timeouts
generator_dropped_requests
generator_cpu/network_usage
```

If the target is 10,000/s but the generator only sends 7,000/s, the test does not prove Redis sustains 10,000/s. The bottleneck may be the load generator, kernel sockets, TLS handshakes, or generator code rather than Redis.

## 13. Concurrency, Connection Pool, Pipelining, and Batch Size

### 13.1. Concurrency Is Not Throughput

In steady state, assuming quantities are measured across the same boundary and the system is not accumulating an unbounded queue, **Little's Law** applies:

\[
N\approx \lambda W
\]

Where `N` is the number of requests in the system, `λ` is completion throughput (requests/s), and `W` is time spent in the system (seconds).

Example: 2,000 requests/s with 40 ms average response time:

\[
N\approx 2000\times0.040=80
\]

That does not mean you always need exactly 80 Redis connections: one request may execute multiple commands in parallel, spend time in app queues/think time, and connection pools are a distinct resource. **Do not substitute p99 for W** in Little's Law and treat the result as an exact sizing theorem.

### 13.2. Pool Size Is an Experimental Variable, Not a Magic Recipe

Java with async Lettuce can multiplex many requests over one connection depending on API and protocol; using sync/pools/transactions/blocking commands imposes different constraints. Increasing connections indefinitely can:

- add TCP/TLS overhead, server client buffers, and descriptors;
- increase client-side context switching/queueing;
- mask slow processing instead of reducing latency;
- trigger a reconnect storm during failover.

Benchmarks must explicitly record:

```text
Java instances = 8
Connections/instance = per client behavior
Max pending commands = explicit bound
Client timeout = e.g., 150 ms
Network path = same AZ / cross AZ
Serialization = actual JSON/codec
Command execution model = sync / async / reactive
```

These values are parameters **to gather**, not mandatory production settings.

### 13.3. Pipelining Changes the Problem

Pipelining sends multiple Redis commands without waiting for individual responses; it can raise throughput and cut round-trip costs, but:

- increases in-flight work and client/server buffers;
- large batches can raise individual request tail latency;
- many commands targeting one hot shard will congest that shard;
- in Cluster, commands across different slots may hit different connections/nodes;
- commands depending on previous results may not be pipelined depending on semantics.

Do not compare `P=64` with a real app using `P=1` and assume the system will hit benchmark QPS. Measure with **realistic batch sizes and request fan-out**.

### 13.4. Example Test Matrix

| Config | Concurrency | Pipeline depth | p99 | Throughput | Error |
|---|---:|---:|---|---|---|
| A | 16 | 1 | to measure | to measure | to measure |
| B | 64 | 1 | to measure | to measure | to measure |
| C | 64 | 8 | to measure | to measure | to measure |
| D | 256 | 16 | to measure | to measure | to measure |

Run a controlled matrix to map the **throughput-vs-latency tradeoff curve**, rather than picking whichever config yields one peak QPS figure. Runs that fail because the generator cannot sustain the load must be marked invalid.

## 14. Collecting Latency Properly: p50, p95, p99, and p99.9

Latency is a **distribution**. A low average does not rule out a heavy tail:

```text
99 requests finish in 2 ms
1 request finishes in 500 ms
Average = (99*2 + 500)/100 = 6.98 ms
```

An average around 7 ms can hide a 500 ms incident on one request. Yet you also shouldn't cite a single extreme outlier and claim the system's p99 is always 500 ms: percentile estimates depend on definition and sample size.

### 14.1. Meaning of Percentiles

| Metric | Explanation |
|---|---|
| p50 | Roughly 50% of samples have latency at or below this level |
| p95 | Roughly 95% of samples have latency at or below this level |
| p99 | Roughly 99% of samples have latency at or below this level |
| p99.9 | Roughly 99.9% of samples have latency at or below this level |
| max | Highest value observed in the test window, highly sensitive to outliers |

Reliably estimating p99.9 typically requires a large sample count, accurate histogram precision, and a suitable measurement window; with 1,000 samples, the 0.1% tail is roughly one observation, making conclusions volatile.

### 14.2. Never Average Per-Minute p99s into an Hourly p99

If one minute has 1 million requests and another has only 1,000 requests, taking an equally weighted average of the two p99s misrepresents the overall request distribution. Store weighted histograms/latency samples to aggregate properly, or report p99 per individual time window.

### 14.3. Categorize Latency Along the Request Path

```text
HTTP end-to-end
 ├── inbound queue
 ├── Java validation, business logic
 ├── Redis client pending queue
 │    ├── encode/serialize
 │    ├── network RTT/TLS
 │    ├── Redis server execute
 │    └── decode/deserialization
 ├── database if cache miss
 └── response encoding/egress
```

Do not subtract `Redis SLOWLOG duration` from HTTP latency to infer exact network time: SLOWLOG measures **server command execution time**, excluding queueing/network/client costs and having specific thresholds/sampling rules.

### 14.4. Timeouts Must Count Toward the SLO

If a request times out after 200 ms, do not discard it from latency samples and compute p99 only on successful requests. Report the success latency distribution **and** timeout/error rate separately, along with scheduled/started request counts. If tracking a "time until failure" metric, record timeout durations as a separate outcome class instead of mixing them arbitrarily into success percentiles.

## 15. Distinguishing CPU-Limited, Network-Limited, and Memory-Limited

### 15.1. CPU-Limited

Signs:

- CPU of one Redis primary/core is high; throughput stops rising as clients increase.
- Command latency/tail grows on CPU-intensive operations.
- `INFO commandstats` highlights expensive command groups.
- Hot keys/scripts/wide ranges cause contention.

**Caution:** Redis has I/O threads and background threads, yet much command execution remains expensive on the main processing thread; never look at low aggregate CPU on a multi-core host and assume Redis is unsaturated.

### 15.2. Network-Limited

Signs:

- Response bytes/s surge rapidly when changing payload from 1 KiB → 100 KiB.
- Redis CPU is moderate while NIC/gateway/TLS saturates.
- Inbound/outbound queues or TCP retransmits climb.
- Latency rises when Java ↔ Redis span different AZs/VPCs.

A test running client and Redis on the same host over loopback can yield much better results than cross-AZ production with TLS. Always disclose network topology.

### 15.3. Memory-Limited

Signs:

- `used_memory` approaches `maxmemory`; `evicted_keys` rises.
- RSS and allocator fragmentation exceed expectations.
- Full sync/RDB fork drives up copy-on-write memory.
- Redis may return OOM errors or reject certain writes when the memory policy disallows eviction.

If a benchmark runs for only 2 minutes on a small dataset, it will miss multi-day steady-state churn/fragmentation/eviction. Design soak tests and scale datasets accordingly.

### 15.4. Benchmarks Must Pinpoint the *True Bottleneck*

| Observation | Initial hypothesis | How to verify |
|---|---|---|
| High app p99, quiet Redis SLOWLOG | Network, queue, GC, connection pool, DB misses | Distributed tracing + Java metrics |
| One Redis shard has high CPU | Hot key / uneven slot usage | Per-shard key access, traffic distribution |
| Throughput stalls as response bytes rise | Network/TLS/serialization | Measure bytes/s, NIC, client CPU |
| Hit rate drops then API p99 rises | Eviction/TTL wave/DB bottleneck | Cache hit/miss + DB latency |
| p99 rises during AOF rewrite | Persistence resource contention | INFO persistence, disk I/O, fork metrics |
| More clients worsen performance | Queue/backpressure/circuit breaker | Concurrency sweep + pending queue |

**Hypotheses do not replace evidence**: optimize only after isolating measurements per layer and repeating with a fixed workload.

## 16. What Redis Tools Help Explain the Numbers?

There is no single Redis command returning "business p99 latency for all users". Combine Redis metrics with app telemetry.

### 16.1. INFO Across Key Dimensions

In a lab environment or with an authorized monitoring account:

```bash
redis-cli -p 16379 INFO stats
redis-cli -p 16379 INFO commandstats
redis-cli -p 16379 INFO memory
redis-cli -p 16379 INFO clients
redis-cli -p 16379 INFO cpu
redis-cli -p 16379 INFO persistence
redis-cli -p 16379 INFO replication
```

Available fields vary by Redis version. Record the measurement interval, convert **cumulative counters into rates**, and collect from every node in Cluster deployments:

| Group | Example fields/meaning | Notes |
|---|---|---|
| stats | `instantaneous_ops_per_sec`, `total_commands_processed` | OPS counts commands, not HTTP requests |
| stats | `keyspace_hits`, `keyspace_misses` | Distinguish command groups/read modes and counter resets |
| stats | `expired_keys`, `evicted_keys` | Cumulative; compute deltas and correlate with misses |
| commandstats | `cmdstat_get`, `cmdstat_hgetall` with calls/usec | Redis execution cost, not end-to-end |
| clients | `connected_clients`, `blocked_clients` | Connection count does not fully reflect in-flight demand |
| memory | `used_memory`, `used_memory_rss`, fragmentation | Account for maxmemory, COW, and buffers |
| persistence | Background save/AOF rewrite states/last status | Spot tail spikes during maintenance |
| replication | role, replica lag, backlog | Failover/full resync can impact performance |

### 16.2. What Does SLOWLOG Measure?

```bash
redis-cli -p 16379 SLOWLOG LEN
redis-cli -p 16379 SLOWLOG GET 20
```

SLOWLOG logs commands whose **execution time on the Redis server** exceeded the configured threshold, excluding full network I/O or client queue wait time. No commands in SLOWLOG **does not mean** Redis client latency is low.

Watch for:

- Threshold and retention: `slowlog-log-slower-than`, `slowlog-max-len`.
- Long commands like `HGETALL`/wide `ZRANGE`/scripts.
- Fast commands queued on the client side will not appear.
- Do not paste raw keys/payloads containing sensitive data into shared tickets/logs.

### 16.3. LATENCY MONITOR and Latency Doctor

Redis includes a latency monitoring subsystem to record specific **internal server latency events** (depending on threshold config):

```bash
redis-cli -p 16379 LATENCY LATEST
redis-cli -p 16379 LATENCY DOCTOR
redis-cli -p 16379 LATENCY HISTOGRAM
```

Depending on Redis version, `LATENCY HISTOGRAM` may be unavailable on older releases; it provides per-command latency histograms instrumented inside Redis and **does not replace client histograms**. `LATENCY DOCTOR` summarizes events collected by the latency monitor; if the threshold isn't enabled/recording metrics, output may be incomplete.

### 16.4. redis-cli --latency and --intrinsic-latency

You can use `redis-cli --latency` to measure PING round-trips over a Redis connection for a period. `--intrinsic-latency` evaluates **intrinsic scheduling latency of the host running the command** (and can consume CPU); it is not a Redis throughput test or HTTP p99 test.

Run in authorized labs/hosts, limit duration, and record network path and process placement. **Do not** use loopback PING results to represent data-heavy HMGET or cross-AZ traffic.

### 16.5. Why Should MONITOR Not Be Used as a Primary Measurement Tool?

`MONITOR` streams every command received by the server and can cause substantial overhead, expose sensitive keys/payloads, and alter the very system being measured. Do not run it routinely in production to infer traffic mix. Prefer application telemetry and appropriate metrics/commandstats; if MONITOR is needed for diagnostics, enforce scope, permissions, TTL, and data protection.

## 17. Where Is redis-benchmark Useful and Where Is It Insufficient?

`redis-benchmark` is a **Redis command microbenchmark** tool. It is useful for baselining and comparing connection/TLS/pipeline/payload effects in the same environment, but cannot model an entire business journey.

### 17.1. A Lab Test Only Exercises the Command Path

**Only on an isolated Redis lab** at 127.0.0.1:16379, you can run:

```bash
redis-benchmark -h 127.0.0.1 -p 16379 -t get,set -n 20000 -c 50 -d 1024 -q
```

Typical meaning:

- `-h`/`-p`: Redis endpoint.
- `-t get,set`: select built-in test command group.
- `-n 20000`: number of requests per test type in the benchmark suite (check your tool version's semantics).
- `-c 50`: 50 concurrent benchmark clients.
- `-d 1024`: ~1024-byte data/payload size in applicable tests.
- `-q`: quiet output format.

**Do not conclude** that 1 KiB `GET/SET` results with 50 clients equal your application's capacity for HGETALL/ZRANGE/XADD plus SQL miss paths.

### 17.2. Pipeline Depth Is a Separate Variable

```bash
redis-benchmark -h 127.0.0.1 -p 16379 -t get,set -n 20000 -c 50 -d 1024 -P 16 -q
```

`-P 16` enables pipeline depth 16 per the tool. Throughput often rises compared to `-P 1`, but the test **changes concurrency/in-flight work** and does not reflect the app if real Java code does not pipeline. Place p99 and memory/queues alongside throughput.

### 17.3. Key Randomization Can Alter Hit Rate

`redis-benchmark` has random-key options (such as `-r` for supported tests). **Do not** run random GETs on an unpopulated keyspace and call it a "cache hit test": most GETs may return nil, transferring fewer bytes and costing far less than hits returning real JSON.

To benchmark cache hits, preload the proper keyspace/payloads and verify the hit ratio during the measurement window. To benchmark misses, simulate **DB + SET** and the business response, not just nil Redis GETs.

### 17.4. redis-benchmark Is Not an Open-Loop Business Generator

In many configurations, `redis-benchmark` keeps a pool of clients sending commands continuously, so the offered rate depends on completion speed; it also lacks think time, journeys, conditional misses, or a source of truth. Use it for microbenchmarks, then use API load tools supporting arrival schedules like k6/Gatling/JMeter or a custom harness for end-to-end tests.

When using another tool, verify the script's **actual load-generation mode**: some tools support both closed-loop and open-loop depending on executor/config—do not assume from the tool's name alone.

### 17.5. Measurement Comparison Table

| Question | Simple redis-benchmark | API/business load test |
|---|---|---|
| What is the max QPS for small GETs? | Suitable for baselining | Can measure indirectly |
| Do cache misses bottleneck the DB? | No | **Yes**, if modeled realistically |
| Are Java serialization/circuit breakers slow? | No | Yes |
| Redis Cluster MOVED during failover? | Requires specific setup, still partial | Yes, with real Cluster-aware app |
| Multi-endpoint user journeys? | No | Yes |
| End-to-end HTTP p99 SLO? | No | **Yes** |
| Impact of pipeline depth? | Yes, quick and clean | Yes if matched to client workload |
| Cross-AZ load with TLS and real data sizes? | Possible depending on infra | Possible and more representative |

## 18. Instrumenting Java Apps to Measure End-to-End and Redis Spans

In Java platforms using Lettuce/Jedis/Spring Data Redis, service-observed latency typically includes **pool/queue wait, encode/decode, event loop, network, Redis processing, and callback scheduling**. Do not substitute Redis `commandstats` for this metric.

### 18.1. Measurement Pattern Using System.nanoTime()

```java
import java.util.concurrent.TimeUnit;

// Hypothetical method example inside a service:
String loadCourse(String courseId) {
    long startedNanos = System.nanoTime();
    boolean success = false;
    try {
        String value = redisCommands.get("cache:course:" + courseId);
        success = true;
        return value;
    } finally {
        long elapsedNanos = System.nanoTime() - startedNanos;
        metrics.recordRedisLatency(
                "GET",
                TimeUnit.NANOSECONDS.toMicros(elapsedNanos),
                success);
    }
}
```

**This is a snippet meant for an existing class**, not a standalone compilable Java file: `redisCommands` and `metrics` are project-defined. Use the monotonic clock `System.nanoTime()` to measure duration rather than subtracting wall-clock timestamps. The snippet has an intentional limitation: on timeout/exception, `success=false`; real instrumentation should classify errors in detail.

If code is async/reactive, **capture the end timestamp when the final completion/callback finishes**, not right when the command future is created. If you only measure:

```java
long start = System.nanoTime();
var future = asyncCommands.get(key);
metrics.record(System.nanoTime() - start); // WRONG: only measures submit time.
```

then the numbers will be tiny even when Redis takes hundreds of milliseconds to reply.

### 18.2. Async Completion Measurement Pseudocode

```java
long startNanos = System.nanoTime();
var future = asyncCommands.get(key);

future.whenComplete((value, error) -> {
    long latencyNanos = System.nanoTime() - startNanos;
    redisMetrics.record(
        "GET", latencyNanos, error == null, classify(error));
});
```

This is also **an illustrative snippet** without defining the metric objects. Ensure callbacks do not perform blocking I/O that stalls Redis client threads. Use tracing frameworks like OpenTelemetry and Micrometer (where appropriate) to link HTTP spans, Redis spans, and DB spans, with sampling/budgets to bound observability overhead.

### 18.3. Do Not Use Keys and userId as Metric Labels

**Avoid**:

```text
redis_latency{key="session:student:real-id-234",user="234"}
```

This can leak sensitive data and cause unbounded cardinality explosion. Instead use labels like:

```text
redis_command_latency{command="GET",data_family="course_cache",result="hit"}
redis_command_latency{command="HGET",data_family="profile",result="ok"}
redis_command_latency{command="XADD",data_family="events",result="error"}
```

If hot-key analysis is needed, follow an approved diagnostic process, hash/anonymize keys, and aggregate top-N; never expose raw PII keys on dashboards.

### 18.4. Classifying Errors by Layer

| Group | Example | What to measure |
|---|---|---|
| Network | TCP reset, connection timeout, DNS/TLS | Duration, reconnect count |
| Redis server | OOM, READONLY, CLUSTERDOWN, TRYAGAIN | Error type, node/shard |
| Application | Serialization, invalid payload, GC stall | Java exceptions, GC, CPU |
| Pool/backpressure | Queue timeout, pending command rejected | Pending queue length, saturation |
| DB fallback | Cache miss, DB timeout | Miss ratio, DB latency |
| Unknown write result | Write command may have executed before disconnect | Count needing reconciliation/idempotency |

An HTTP 500 caused by a DB query after a cache miss **should not** be blamed solely on "slow Redis GET"; likewise, a fast nil Redis GET does not prove the overall HTTP response is fast.

## 19. Redis Cluster/Sentinel Requires Per-Node/Per-Shard Measurement

In Cluster, keys are routed by hash slot. A total of 100,000 commands/s may not be evenly distributed across three primaries:

```text
Primary A: 72,000 commands/s   <-- hot shard
Primary B: 18,000 commands/s
Primary C: 10,000 commands/s
```

If a report only displays the average CPU of the three nodes, it may hide that A is saturated.

### 19.1. Group Traffic by Shard/Slot Ownership

Track:

- command rate, client bytes/sec, and CPU of **each primary**;
- p95/p99 Redis client latency split by **key family/shard**;
- hot keys, large/expensive keys, and record/field counts;
- `MOVED`/`ASK`, topology refreshes during migrations/failovers;
- replica read lag and read preferences;
- cluster bus traffic if global Pub/Sub or topology changes add load.

Do not create a Prometheus label per **every hash slot on every request** if cardinality is too high; group by shard/slot range and controlled categories.

### 19.2. During Shard Failover

A steady-state peak test looks completely different when Primary A dies and Replica A is promoted:

1. Commands targeting A may encounter timeout/READONLY/MOVED/CLUSTERDOWN.
2. Client topology caches must refresh/reconnect.
3. Retry traffic may surge into the new primary.
4. The newly promoted replica may now serve double its previous load.
5. Cross-AZ paths/RTTs change.
6. SLOs may only be breached for keys belonging to A's slots.

Therefore, run **steady peak** and **peak + failover** tests separately, measuring client RTO, unknown writes, replica lag, and error budgets. Do not promise RPO=0 just because Cluster elects a new primary automatically: replication is asynchronous by default.

### 19.3. Benchmarking Sentinel

Sentinel primarily coordinates primary discovery/failover for a primary–replica group. In tests, measure client transition time to the new primary endpoint, `READONLY` errors, and topology refresh—not just steady-state GET speed. Clients use Sentinel-aware connectors rather than Cluster-aware connectors.

## 20. Persistence, Replication, and Background Tasks

### 20.1. RDB Snapshots and Fork/Copy-on-Write

Depending on version/config, `BGSAVE` and snapshot processes can trigger forks, copy-on-write memory growth, disk I/O, and CPU pressure. With large datasets and high write rates, Redis p99 can spike during this window.

**Run tests under at least two conditions** if production uses snapshots:

- Steady workload outside snapshot windows.
- The same workload while snapshot/rewrite actually runs.

Do not disable persistence to get higher benchmark numbers and compare directly against AOF/RDB-enabled production without noting the difference.

### 20.2. AOF fsync and Rewrite

```text
appendonly yes
appendfsync everysec
```

This is a common example AOF policy, **not an absolute recommendation**. Depending on durability needs, `appendfsync always/everysec/no` trades off cost against data-loss risk. Results with AOF disabled do not directly represent an AOF-enabled deployment.

Monitor:

```text
aof_enabled
aof_rewrite_in_progress
aof_last_bgrewrite_status
rdb_bgsave_in_progress
rdb_last_bgsave_status
used_memory_rss
disk_io/utilization
```

Fields may vary by version; record timestamps and correlate with latency spikes.

### 20.3. Full Replication Resync

When a replica disconnects for too long and reconnects after the backlog is overwritten, the primary may perform a full sync. Sending a large snapshot and applying buffered writes alters network, memory, and CPU usage. A benchmark of "two stable online Redis nodes" misses this load pattern.

Performance scenarios should cover:

- baseline with synced replica;
- brief network drop followed by partial resync;
- controlled full resync in a staging environment;
- failover/promotion if production uses Sentinel/Cluster.

**Do not drop replicas or force full syncs on production Redis just to measure.** Execute according to test environment runbooks and specific resource budgets.

### 20.4. Redis Streams and Pub/Sub

Streams `XADD/XREADGROUP/XACK` incur storage, consumer group state, and trimming costs. Pub/Sub fan-out generates network traffic proportional to subscriber count and has no durable backlog. Benchmarking only `PUBLISH` does not represent Streams workflows requiring ACK/retry and business logic.

When a module uses Strings, Hash, Set, Sorted Set, and Streams together, **keep the real business data structures** in the workload rather than replacing everything with GET/SET just for load generation convenience.

## 21. Controlled A/B Benchmarks to Prove Optimizations Work

### 21.1. Form a Falsifiable Hypothesis

Example:

> Replacing `HGETALL profile` with `HMGET profile name avatar level` reduces response bytes by at least 70% and reduces HTTP profile endpoint p99 by at least 20% at peak workload without changing the business response.

Design:

1. **A (baseline):** API uses HGETALL; production-like payloads/responses.
2. **B (candidate):** API uses HMGET; still returns all fields required by the UI.
3. **Identical workload:** offered QPS, Zipf keys, Hash field cardinality, TLS/zone, cache/data state, and duration.
4. **Metrics:** Redis command p99, HTTP p99, bytes/s, CPU, errors, and DB calls.
5. **Decision:** accept improvement only if p99 latency drops meaningfully without increasing errors/side effects.

Do not compare A on a cold cache against B on a warm cache and credit the code change.

### 21.2. An Optimization Can Improve Throughput While Hurting p99

Example moving pipeline depth 1 → 64:

```text
Throughput 20k -> 75k commands/s
p99 8 ms -> 45 ms
```

If the business target is p99 under 20 ms, B **fails** despite higher throughput. Multi-objective evaluation must adhere to defined SLOs rather than picking the best number on a single metric.

### 21.3. Identifying Confounding Factors

| Factor | How to control |
|---|---|
| JIT/GC, warm cache | Equivalent warmup, measure GC, preserve data distribution |
| Cloud noisy neighbors | Multiple runs, equivalent hosts/instances |
| Automatic AOF rewrite or backup | Record state; repeat equivalent scenarios |
| Different network hops/TLS | Keep topology and security config constant |
| Saturated load generator | Measure generator CPU, missed schedules, NIC |
| Different Redis version | Only change version if it is the variable being compared |
| Different dataset cardinality | Preload same seed/size, same TTL |
| Different retry policy | Keep policy constant or report change cost separately |

### 21.4. State the Scope of Conclusions

A proper result statement describes:

> "On Redis 7.x standalone lab, 2 GiB dataset, warm cache, 80% GET and 20% HGET, client-side p99 4 ms at 4,000 requests/s, without AOF rewrite or failover, over 30 minutes; not extrapolated to production 3-AZ Cluster with TLS and Streams."

**Not every measurement has to simulate all of production**, but it must state what it represents and what it does not.

## 22. Reproducible Workload Specification Template

Instead of sending the test team a one-liner "benchmark Redis 10k QPS", use a versioned specification:

```yaml
workload_id: learning-course-peak-v1
environment: staging-isolated
entrypoint: http-api
arrival:
  model: open-loop
  rate_per_second: 2000
  duration_minutes: 30
  warmup_minutes: 10
  spike_multiplier: 2
mix:
  course_page: 0.45
  profile_read: 0.20
  leaderboard_read: 0.10
  progress_update: 0.15
  notification_read: 0.05
  event_publish: 0.05
dataset:
  key_cardinality: 1500000
  payload_profile: synthetic-histogram-v1
  access_distribution: zipf-calibrated
  ttl_profile: ttl-with-jitter-v1
  initial_cache_state: warm
  target_cache_hit_ratio: 0.90
topology:
  redis_mode: cluster
  primary_shards: 3
  replica_per_primary: 1
  tls: true
  client_placement: same-region-cross-az
redis_client:
  implementation: lettuce
  routing: cluster-aware
  retry_policy: bounded-classified
measurement:
  report: [http_p50, http_p95, http_p99, http_errors,
           redis_p99_by_family, miss_rate, node_cpu,
           shard_bytes_out, offered_vs_completed]
acceptance:
  http_p99_ms_max: 200
  http_error_rate_max: 0.001
  redis_data_loss_acceptable: false_for_authoritative_workflows
```

This is a **sample specification template**, not a native k6/JMeter schema or Redis configuration file. Fields like `synthetic-histogram-v1` and `false_for_authoritative_workflows` are team-defined identifiers/policies, not keywords automatically understood by a load tool.

### 22.1. Required Fields for Reproducibility

| Category | What to record |
|---|---|
| Tooling | Generator version, code/script commit, RNG seed |
| Redis | Version, modules, standalone/Sentinel/Cluster, persistence |
| Client | Java runtime/JVM flags, Lettuce/Jedis version, pool/codec |
| Infrastructure | CPU/RAM, NIC, disk class, AZ, TLS, container limits |
| Dataset | Cardinality, payload distribution, TTL, eviction, working set |
| Arrival | Open/closed, rate, think time, ramp/spike, concurrency cap |
| Timing | Warmup, measurement duration, clock/timezone, run IDs |
| Data hygiene | Synthetic/anonymous; test key prefixes; cleanup |
| SLO | Target percentile/error/throughput/headroom |
| Failure | With/without failover, replica resync, background persistence |

For key cardinality and Zipf, keep a fixed pseudo-random seed so tests are reproducible. When comparing A/B candidates, prevent one side from accidentally receiving more hot keys due to a different seed.

### 22.2. Sample Test Matrix

| Run | Load | Cache | Persistence | Topology | Expectation |
|---|---|---|---|---|---|
| R1 | 0.5 × peak | warm | like prod | healthy | Baseline |
| R2 | 1.0 × peak | warm | like prod | healthy | Meets SLO |
| R3 | 1.5 × peak | warm | like prod | healthy | Headroom |
| R4 | 1.0 × peak | cold | like prod | healthy | DB fallback |
| R5 | 1.0 × peak | TTL wave | like prod | healthy | Stampede control |
| R6 | 1.0 × peak | warm | AOF rewrite | healthy | Maintenance tail |
| R7 | 1.0 × peak | warm | like prod | one replica resync | Resource budget |
| R8 | 1.0 × peak | warm | like prod | primary failover | Client RTO/RPO |

You do not need to run every combination; prioritize high-probability/high-impact scenarios based on product needs.

## 23. Reading Results and Making Evidence-Based Capacity Decisions

### 23.1. Sample Workload Report Table (Hypothetical Numbers)

Suppose business requirements are: peak 2,000 req/s, HTTP p99 ≤ 200 ms, error rate < 0.1%, with headroom for a +30% peak surge.

| Offered req/s | Completed req/s | HTTP p50 | HTTP p95 | HTTP p99 | Error | Assessment |
|---:|---:|---:|---:|---:|---:|---|
| 1,000 | 997 | 32 ms | 85 ms | 130 ms | 0.05% | Meets target |
| 1,500 | 1,495 | 36 ms | 95 ms | 158 ms | 0.06% | Meets target |
| 2,000 | 1,989 | 45 ms | 124 ms | 190 ms | 0.09% | Barely within threshold |
| 2,400 | 2,350 | 70 ms | 220 ms | 410 ms | 0.8% | Violates p99/errors |
| 3,000 | 2,450 | 115 ms | 600 ms | 1,500 ms | 6% | Saturated |

**Table data is fabricated for illustration, not real benchmark results.** The fact that offered, completed, and error counts do not reconcile strictly by row is not a ratio calculation bug from the table; real reports must also record scheduled-but-not-started, in-flight, and timed-out requests and define the denominator clearly before analysis. If a table mixes two throughput definitions, unify them in real reports.

The correct conclusion is **not** "Redis maxes out at 2,450 QPS": completed req/s is measured at HTTP/API, and at 3,000 offered req/s the system returns massive errors and tail latency. At 2,000 req/s it barely meets p99 and **has not proven +30% spike tolerance**; add headroom or adjust SLO/architecture and re-test.

### 23.2. Confirm Where the Measurement Limit Lies

Before blaming Redis:

1. Did the generator emit the full offered arrivals?
2. Did generator CPU/NIC still have headroom?
3. Were Java request queues, GC, connection pools, or pending commands saturated?
4. Did Redis server execution p99 degrade on individual nodes?
5. Did network TLS/RTT/retransmits increase?
6. Did cache miss rate, DB latency, and TTL expiry shift?
7. Did Redis AOF/RDB/replica sync run right when p99 rose?
8. In Cluster, did one shard experience a hot key or slot migration?

A sound capacity decision always includes a **bottleneck hypothesis and data ruling out other causes**, not just a single Redis OPS chart.

### 23.3. Define the Safe Operating Region

Service capacity is not a single immutable number. Identify the **safe operating region**:

```text
0 -> load A: healthy, large headroom
     load B: still meets SLO, headroom remains
     load C: near p99 threshold / queues growing
     load D: p99 exceeds SLO, retries rise
     load E: saturation, heavy errors
```

If expected business peak sits at C, the configuration is **not safe enough** even though it returns 200 OK while healthy. When a replica starts resyncing or an AZ loses capacity, C can turn into D/E. Capacity planning must account for **failure states**, not just healthy states.

### 23.4. What Sections Should a Test Report Contain?

| Report section | Required content |
|---|---|
| Goal | Business request, peak, SLO, and critical behaviors |
| Workload | Journey mix, Redis commands, hot keys, payloads, TTL, misses |
| Environment | Infra, versions, client, TLS, persistence, replicas |
| Method | Open/closed, offered rate, warmup, duration, seeds, repeats |
| Evidence | Histograms, error breakdown, bytes/s, CPU/GC, server metrics |
| Anomalies | Generator saturation, failures, noisy neighbor, data drift |
| Conclusion | Pass/fail per SLO criterion; applicability limits |
| Next actions | Optimizations needed, re-test plan, owners |

Never paste a dashboard screenshot without a traffic profile: a 5 ms p99 chart lacking command mix and dataset details is not reproducible or credible.

## 24. Practical Exercises and Applied Problems

The exercises below use **hypothetical scenarios/values** or an isolated Redis lab. They do not require stress-testing production Redis. Only run load-generating commands when authorized in an isolated environment, with bounded duration and CPU/memory budgets.

### Exercise 1 — Calculate Command Fan-Out

An API handles 1,500 requests/s. Each request calls 2 GETs and 1 HGET. 20% of requests miss, and each miss triggers 1 SET.

**Task:** calculate the command rate before retries.

**Answer:** GET=3,000/s, HGET=1,500/s, SET=300/s; total **4,800 commands/s**, not 1,500. DB calls caused by misses must be counted separately.

### Exercise 2 — Calculate Live Session Keys

An average of 200 new session keys/s, TTL=900 s; assume steady state without TTL renewal.

**Answer:** roughly `200 × 900 = 180,000` active keys. If TTL resets on every request, the model changes.

### Exercise 3 — Compare Two Cache Scenarios

Team A preloads enough keys for 100% GET hits; Team B uses an empty keyspace with 100% GET misses.

**Task:** can you compare the two teams' throughput and pick the faster approach for production?

**Answer:** no; response byte load and miss paths differ. To represent business traffic, simulate the real hit/miss ratio along with DB fallback.

### Exercise 4 — Why Is HTTP p99 High Even Though Redis GET Is Fast?

At peak, Redis client GET p99=5 ms while HTTP p99=350 ms; cache hit rate dropped from 95% to 60%; DB p99 rose to 500 ms.

**Answer:** the miss-path/DB is likely dominating the HTTP tail. Inspect cache miss timeline, TTL/evictions, and DB query latency; do not optimize GET alone.

### Exercise 5 — Identify a Hot Shard

Redis Cluster has 3 primaries; commands/s are 50,000, 10,000, and 10,000. Total 70,000.

**Task:** why can the average of 23,333 commands/s/node be misleading?

**Answer:** one primary carries over 70% of traffic and can saturate while the other two primaries sit mostly idle. Measure CPU/p99 and key distribution per shard.

### Exercise 6 — Distinguish 100 Virtual Users from 5,000 Arrivals/s

A closed-loop generator with 100 users, each request taking an average of 200 ms with zero think time.

**Task:** approximate maximum throughput assuming sequential requests per user?

\[
100/0.2=500\ \text{requests/s}
\]

**Answer:** about 500/s under ideal conditions, completely different from open-loop 5,000 arrivals/s. With think time, throughput drops further.

### Exercise 7 — Coordinated Omission

A generator plans 200 requests/s but blocks for one second and only records in-flight requests.

**Task:** what is omitted from the histogram and why?

**Answer:** requests that **should have arrived** during the block were neither issued nor timed. Use scheduled timestamps, track missed arrivals, and measure from scheduled time.

### Exercise 8 — Percentiles Cannot Be Arbitrarily Added

A request calls Redis and DB. Redis p99=40 ms; DB p99=120 ms.

**Task:** is HTTP p99 always =160 ms?

**Answer:** no. The sum distribution and correlation between the two spans determine p99; measure the full request histogram instead of adding independent percentiles.

### Exercise 9 — Pipeline Tradeoff

At concurrency=64, pipeline=1 achieves 20,000 commands/s, p99=8 ms. Pipeline=16 achieves 50,000 commands/s, p99=35 ms. Redis p99 SLO must be under 20 ms.

**Answer:** pipeline=16 **fails the SLO**, despite higher throughput. If the product allows different batching, adjust the benchmark to match true request semantics.

### Exercise 10 — Controlled redis-benchmark Run

On an isolated Redis lab, compare:

```bash
redis-benchmark -h 127.0.0.1 -p 16379 -t get,set -n 10000 -c 20 -d 512 -q
redis-benchmark -h 127.0.0.1 -p 16379 -t get,set -n 10000 -c 20 -d 512 -P 8 -q
```

**Task:** record QPS/latency and list factors held constant.

**Guidance:** endpoint, initial dataset, payload, client count, iterations, and load generator host must remain equivalent; the intentional variable is pipeline depth. Do not assume production API achieves matching throughput.

### Exercise 11 — Reading Redis INFO

Over a 60-second window, `evicted_keys` rises from 1,000 to 4,000; `keyspace_misses` rises from 100,000 to 142,000.

**Task:** compute average evictions/s and misses/s in the interval.

**Answer:** (4,000−1,000)/60=50 evictions/s; (142,000−100,000)/60=700 misses/s. Cross-check with hits and business QPS before concluding the cause.

### Exercise 12 — AOF Rewrite Causing Tail Spike

HTTP p99 spikes while `aof_rewrite_in_progress=1`, disk I/O saturates, and Redis SLOWLOG adds slow commands.

**Task:** state a hypothesis and controlled test.

**Answer:** persistence contention is a candidate; run A/B with identical workload/dataset with/without rewrite running, measure CPU/disk/Redis latency, and do not turn off production AOF just to optimize a chart.

### Exercise 13 — Testing Failover

The new primary is promoted at T+8 seconds, and Java succeeds on writes at T+22 seconds.

**Task:** what is the client recovery time? Diagnose the gap?

**Answer:** 22 seconds from failure; the 14 seconds post-promotion may stem from topology refresh, connect/TLS, pools/stale sockets, and backoff. Measure actual events rather than guessing.

### Exercise 14 — Selecting a Provable Optimization

Hypothesis: switching profile page from HGETALL 100 fields to HMGET 5 fields will reduce response bytes and HTTP p99.

**Task:** design independent variable, controlled variables, and acceptance criteria.

**Answer:** change only command/payload selection; hold key distribution/Hash sizes/offered load/TLS/cache constant; measure response bytes, command + HTTP p99, errors, client CPU. Reject if business response misses required fields or errors rise.

### Exercise 15 — Reading a Saturation Table

At offered rate 2,000/s, p99=190 ms, error=0.09%; at 2,400/s, p99=410 ms, error=0.8%; product requires 2,000/s peak plus a 30% surge (2,600/s) while meeting SLO p99 ≤ 200 ms.

**Answer:** current results **fail the headroom requirement**, requiring optimization or scaling before re-benchmarking at 2,600/s and failure states. Do not label 2,400 completed throughput as safe capacity.

### Exercise 16 — Building a Realistic Scenario with Redis Streams

An app processes 500 events/s via `XADD` and a consumer group; each event needs ACK and retries if a worker crashes.

**Task:** why is benchmarking just 500 XADD/s insufficient?

**Answer:** you must include `XREADGROUP`, `XACK`, pending/reclaim, payload sizes, worker processing latency, retries/duplicates, and backlog growth; XADD throughput does not equal completed business events.

### Exercise 17 — Validating the Workload Generator

Open-loop target is 8,000 requests/s, but generator CPU is 100%, actually emitting 5,000/s. Redis CPU is 40%.

**Answer:** test is **invalid for proving Redis sustains 8,000/s**. Increase generator capacity/distribute load nodes, inspect clocks/scheduled starts, and rerun.

### Exercise 18 — Multi-AZ Load

Loopback GET benchmark p99 is 0.5 ms; production Java connects via TLS cross-AZ and sees GET p99 8 ms.

**Task:** is there a contradiction?

**Answer:** no. Network RTT/TLS/client codec/queue/placement differ. Simulate production topology before using results for SLOs.

### Exercise 19 — TTL Expiry Wave

100,000 cache keys are created around the same time with TTL=300 s, and students open the page at expiration time.

**Answer:** can trigger a miss storm/DB load spike. Test TTL jitter, refresh-ahead, and app single-flight/stampede protection; measure hit ratio, DB p99, and HTTP p99.

### Exercise 20 — Writing a Test Plan Outline

**Task:** design a benchmark for a course page API with 70% cache hit, GET value p99 80 KiB, 10% hot keys taking 60% of traffic, Redis Cluster 3 primaries + replicas, Java Lettuce, AOF on, peak 3,000 req/s, max HTTP p99 250 ms.

**Guidance:** define HTTP→Redis command fan-out, preload key cardinality & Zipf, payload histogram, TTL/miss/DB fallback, open-loop rate and warmup, baseline/peak/spike/failover, HTTP/Redis/DB/Cluster metrics, repeats, and SLO gates. You cannot rely solely on `redis-benchmark -t get` to sign off.

## 25. Self-Check Questions

1. Why does a small-GET result of 200,000 ops/s not prove a learning API handles 200,000 requests/s?
2. How do business request rate and Redis command rate differ?
3. Name three cases where one HTTP request triggers more than one Redis command.
4. How do cache misses alter the command mix and DB workload?
5. Why must you measure both request size and response size?
6. Do two GETs with the same O(1) complexity always have identical latency?
7. How do user SLOs and Redis command SLOs differ?
8. Why can you not add Redis p99 and DB p99 to deduce HTTP p99?
9. How does offered rate differ from achieved/completed rate?
10. When the load generator fails to send the scheduled arrival rate, can you claim Redis reached the target rate?
11. When is a closed-loop model appropriate?
12. When is an open-loop model appropriate?
13. By what mechanism does coordinated omission occur?
14. Why can measuring only successfully completed requests make p99 look artificially good?
15. What sample-count consideration applies to p99.9?
16. Why should you not take the arithmetic mean of per-minute p99s as the daily p99?
17. How do warm cache and cold cache differ in cost?
18. What is a TTL expiry wave and how does it affect Redis/DB/HTTP?
19. When `HSET` modifies a field on a Hash that already has a TTL, is the key's TTL automatically extended?
20. Under what conditions does Little's Law apply, and why must you not substitute p99 for mean W?
21. When hot-key skew is high, what bottlenecks can a uniform benchmark hide?
22. Why does arbitrarily changing Zipf alpha destroy representativeness?
23. How do key cardinality, working set, and key creation rate affect memory?
24. How does a Sorted Set with millions of members differ from one with 100 members during `ZRANGE`?
25. Why can testing `HGETALL` only on small Hashes miss production costs of large Hashes?
26. Can pipelining raise throughput while worsening p99 at the same time?
27. What problems can unbounded growth of Java Redis connections cause?
28. Which latency segments inside the Java client are invisible to Redis `SLOWLOG`?
29. Does `INFO stats instantaneous_ops_per_sec` count Redis commands or HTTP requests?
30. When computing the rate of `evicted_keys`, how must you handle cumulative counters?
31. Does `LATENCY DOCTOR` replace end-to-end distributed tracing?
32. Why can `MONITOR` in production distort measurements or expose data?
33. Which quantity does the `-P` option in `redis-benchmark` change?
34. Why do random GETs on unpopulated keys fail to represent a cache hit path?
35. If Redis server p99 is good while Java HTTP p99 is poor, which layers should you inspect?
36. Why should an app record Future latency at completion rather than at submission?
37. Why must raw userId/keys not be used as Prometheus labels?
38. When benchmarking Redis Cluster, why must metrics be broken down per primary/shard?
39. Does a hot key automatically split across primaries simply by adding Redis Cluster nodes?
40. When a replica is promoted, what error/redirect types might a Java client observe?
41. Does asynchronous replication guarantee every ACKed write before failover survives?
42. If production enables AOF but a benchmark disables AOF, which conclusions are invalid?
43. During a full replica sync, what additional resources are consumed?
44. Why does benchmarking `PUBLISH` not substitute for benchmarking Streams consumer groups?
45. How can differing cache warmth confound an A/B test?
46. When should you use multiple runs and alternate A-B order?
47. How does "max throughput" differ from "max sustainable throughput meeting SLOs"?
48. Why is capacity headroom needed for losing an AZ/primary?
49. When might a cache system tolerate partial availability whereas order processing cannot?
50. What limitations must a benchmark report disclose so readers do not over-extrapolate?

## 26. Checklist for Implementing Business-Workload Measurements

### 26.1. Pre-Run Checklist

| Category | What to confirm |
|---|---|
| **Goal** | Business problem and end-to-end SLOs clearly written |
| **Traffic** | Peak/average/burst rates backed by evidence |
| **Journey mix** | API shares and Redis command fan-out match real code |
| **Distribution** | Uniform/Zipf/hot keys/working set calibrated |
| **Payload** | Representative p50/p95/p99 request/response sizes |
| **Dataset** | Cardinality, TTL, eviction policy, key lifetime, and initial state |
| **Cache** | Hit/miss ratio; cold vs. warm separated |
| **Client** | Java/Jedis/Lettuce version, codec, pool, async, timeouts |
| **Network** | AZ, TLS, DNS, RTT, firewall, Redis ports explicit |
| **Redis topology** | Standalone/Sentinel/Cluster, primary/replica placement |
| **Persistence** | Production-matching AOF/RDB/snapshot/rewrite where needed |
| **Load generation** | Open/closed loop, think time, jitter, offered schedule |
| **Safety** | Isolated lab/staging, synthetic data, TTL, and cleanup |
| **Observability** | HTTP+Redis+DB metrics, resource snapshots, timestamps |
| **Generator headroom** | Load generator CPU/NIC/memory unsaturated |
| **Run metadata** | Script version, seed, run ID, start/end, owner |

### 26.2. During Measurement Window Checklist

```text
[ ] Offered rate matches target within acceptable tolerance
[ ] Scheduled, started, completed, failed, and dropped requests all tracked
[ ] HTTP p50/p95/p99 and Redis command p50/p95/p99 measured separately
[ ] Timeouts/unknown-result writes recorded, not excluded from report
[ ] Observed command mix aligns with defined workload
[ ] Cache hit/miss and TTL churn stay within target bounds
[ ] Redis CPU, memory/RSS, network, evictions, slowlog monitored
[ ] Java GC, pool queue, pending commands, codec CPU observed
[ ] Redis Cluster split per primary/shard when applicable
[ ] AOF/RDB/replication state recorded
[ ] No heavy diagnostic commands or PII exposure used
[ ] Per-window traces/histograms captured to detect spikes
```

### 26.3. Post-Run Checklist

```text
[ ] Workload spec, environment, tool versions, and dataset seed archived
[ ] No generator saturation invalidated the measurement
[ ] Errors inspected by category, not just aggregate rate
[ ] p99 and sustained throughput at peak determined
[ ] Evaluated against SLOs and headroom, not peak QPS alone
[ ] Variance across repeated A/B runs reviewed
[ ] Cold-cache, maintenance, or failover effects tested (if required)
[ ] Bottleneck hypothesis proven/refuted with evidence
[ ] PASS/FAIL conclusion recorded per criterion with applicability scope
[ ] Test keys/processes cleaned up strictly within authorized lab scope
```

### 26.4. Tool Selection Table

| What you want to know | Method to use |
|---|---|
| Does the GET/SET command path have a basic issue? | `redis-benchmark`/latency microbenchmark in lab |
| Can the course-open API handle peak hour? | HTTP journey load test + Redis/DB tracing |
| Do cache misses overload the DB? | Cold/mixed cache scenario and DB metrics |
| Do hot keys/hot shards inflate p99? | Skewed key-distribution workload + per-shard telemetry |
| Is optimizing pipeline depth beneficial? | Controlled concurrency/pipeline sweep |
| How much does AOF rewrite increase p99? | Compare same workload during maintenance vs. non-maintenance |
| How long is downtime during replica failover? | Staging fault-injection + Java first-success metric |
| Does a code change genuinely improve perf? | Repeated A/B runs, fixed seed, SLO gates |
| Can 10,000 req/s actually be sustained? | Open-loop offered schedule, generator validation |
| Can the system survive losing one AZ? | N-1 capacity + chaos testing in approved environment |

**Conclusion:** Designing Redis performance measurements begins with **business journeys, operation distributions, and SLOs**, not with a single `redis-benchmark` figure. You must accurately model command fan-out, key cardinality/hot keys, payloads, TTLs, miss paths, arrival schedules, concurrency, and Redis persistence/replication/Cluster conditions. Measure **end-to-end HTTP**, **Redis client**, **Redis server**, and **resource usage** concurrently; verify offered load was truly sent, avoid coordinated omission, and evaluate against p99/errors/headroom. Only then can measurements guide optimization, scaling, and deployment decisions instead of merely producing context-free QPS records.

### Official References and Background Reading

- [Redis benchmarking](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/) — notes on benchmark design and using `redis-benchmark`.
- [Redis latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/) — detecting latency events inside Redis.
- [Redis latency troubleshooting](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/) — distinguishing CPU, OS, persistence, and jitter sources.
- [Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/) — command execution time inside Redis.
- [Redis INFO](https://redis.io/docs/latest/commands/info/) — client, memory, stats, commandstats, and persistence metrics.
- [Redis LATENCY HISTOGRAM](https://redis.io/docs/latest/commands/latency-histogram/) — Redis server latency histogram.
- [Redis MEMORY USAGE](https://redis.io/docs/latest/commands/memory-usage/) — per-key memory inspection.
- [Redis performance tuning](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/) — operations/performance documentation group.
- [Redis data types](https://redis.io/docs/latest/develop/data-types/) — choosing among String, Hash, Set, Sorted Set, Streams.
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — slots, routing, failover, and async limits.
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) and [persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/) — resources for replication and durability.
- [Lettuce](https://redis.io/docs/latest/develop/clients/lettuce/) and [Jedis](https://redis.io/docs/latest/develop/clients/jedis/) — Java clients for testing with realistic routing/connections.
