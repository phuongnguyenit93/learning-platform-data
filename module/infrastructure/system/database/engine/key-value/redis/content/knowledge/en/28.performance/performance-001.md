# Measuring Median, p95, p99 Latency, and Throughput in Redis

## 1. Why Can "Redis Is Very Fast" Still Make an API Slow?

Redis is a high-performance key-value database supporting String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, and Redis Cluster. In a learning platform, a Java request might read course metadata, update counters, query a leaderboard, or write queue state. These operations are usually small, yet **actual performance is not just the execution time of a single command inside Redis**.

Consider two scenarios:

- An API reading `GET course:42:title` completes in 1 ms for most calls, but some requests take 200 ms due to a GC pause, network retransmission, or pool waiting for a connection.
- Redis achieves 100,000 commands/second in a benchmark using pipelining, but the real application only sends sequential commands over a high-latency network, resulting in lower throughput and higher p99.

A single number like "average 2 ms" does not show what users in the **tail of the latency distribution** experience. Conversely, a result of "500,000 ops/s" is also insufficient if the error rate rises and p99 exceeds the target.

This lesson focuses on four core metrics:

1. **Median / p50:** the typical latency level of half of the requests.
2. **p95:** 95% of observations fall at or below the computed threshold according to the percentile definition.
3. **p99:** shows the slow tail, which is critical for low-latency APIs.
4. **Throughput:** the number of requests/operations completed per second under defined load conditions.

To make measurements meaningful, you must record **the observation set, time window, load pattern, error rate, data, and measurement scope**. All numerical examples in this article are illustrative, not Redis performance guarantees.

## 2. Defining "Latency" Before Measuring

A Redis operation has at least three perspectives:

```text
Java thread
  |
  | A. Wait to acquire a connection from the pool
  |
  | B. Encode command / serialize payload
  |
  | C. Network RTT to Redis
  |          |
  |          v
  |       Redis event loop / queue / command processing
  |          |
  |          v
  |       Build reply + send over socket
  |
  | D. Receive reply, deserialize, callback / scheduling
  |
  v
Java receives result to continue business logic
```

**Client-observed end-to-end latency** is usually measured from right before the client call until the reply is received and processed within the caller's scope. Depending on where the timer is placed, it may or may not include pool wait; state this explicitly.

**Server-side command execution latency** only measures the time Redis spends processing the command on the server according to the corresponding tool, **excluding the entire network path, pool, or Java GC**.

**Business/API latency** may also include SQL queries, HTTP calls, Java computation, and multiple Redis commands within one request.

| Measurement boundary | Measured from where to where | When to use |
| --- | --- | --- |
| Redis command runtime | Command execution time on Redis per server instrumentation. | Finding heavy/slow commands. |
| Redis client round-trip | From before sending Redis command until client receives/decodes reply. | Measuring Redis + network + client impact. |
| Pool wait | From requesting to borrow a connection until a connection is acquired. | Detecting pool resource starvation. |
| Cache lookup latency | Local cache hit/miss until a result is returned. | Comparing local cache against Redis round-trip. |
| API request latency | Receiving HTTP request until response completes. | User-experience-based SLO. |
| Queue/job processing latency | From enqueue/receive until side effect/ACK completes. | Streams, List reliable queue, async workflows. |

If a dashboard says "Redis p99 = 15 ms", you must ask **15 ms of which segment?** You cannot compare server command p99 with end-to-end request p99 while ignoring measurement differences.

## 3. Latency Distribution: More Than Just the Average

Suppose we measure 1,000 successful Redis calls, with hypothetical data:

| Count | Latency per call |
| ---: | ---: |
| 500 | 1 ms |
| 450 | 3 ms |
| 40 | 10 ms |
| 9 | 50 ms |
| 1 | 500 ms |
| **Total** | **1,000 calls** |

The total duration of all observations is:

```text
500 × 1 + 450 × 3 + 40 × 10 + 9 × 50 + 1 × 500
= 3,200 ms

Mean = 3,200 / 1,000 = 3.2 ms
```

Illustrative results:

| Metric | Value |
| --- | ---: |
| Mean | 3.2 ms |
| p50 by nearest-rank | 1 ms |
| p95 | 3 ms |
| p99 | 10 ms |
| p99.9 | 50 ms |
| Maximum | 500 ms |

A mean of 3.2 ms **does not reflect** the fact that 10 requests were slower than 10 ms, including one request taking 500 ms. The mean is still needed for estimating resource demand and observing trends, but it is **insufficient** as the sole metric for tail experience.

With these exact 1,000 samples, position 990 is 10 ms, positions 991–999 are 50 ms, and position 1,000 is 500 ms. Therefore, p99 = 10 ms under the nearest-rank convention; the maximum value is not p99.

## 4. How Are Median, p50, p95, and p99 Calculated?

### 4.1. Percentile with the Nearest-Rank Method

Given N latency observations sorted in ascending order:

```text
x(1) <= x(2) <= ... <= x(N)

rank(p) = ceil((p / 100) × N)
p-th percentile = x(rank(p))
```

Where p is 50, 95, 99, ... and rank uses **1-based indexing**.

Example with 100 observations:

- p50 takes the 50th observation.
- p95 takes the 95th observation.
- p99 takes the 99th observation.

This is **one specific percentile rule**, easy to verify. Tools may use interpolation, histograms, or streaming/approximation techniques, so p99 across two dashboards may differ slightly even on the same dataset. When comparing results, standardize the algorithm and precision.

### 4.2. Median of an Even-Sized Set

In traditional statistics, the **median** of an even N is usually the average of the two middle values, i.e., `(x(N/2) + x(N/2+1)) / 2`. Meanwhile, nearest-rank p50 takes `x(N/2)`. If the two middle values differ, the traditional median and nearest-rank p50 **do not exactly coincide**.

In monitoring, the terms "p50/median" are often used interchangeably, but when writing verifiable tests, state the **calculation method** explicitly.

### 4.3. Correctly Interpreting "p99 = 20 ms"

Under the nearest-rank definition, p99 = 20 ms means roughly **99% of observations are at or below 20 ms**, not "every request is under 20 ms" and not "1% of requests are guaranteed to be exactly 20 ms".

If the data contains millions of requests, the 1% tail can affect a substantial number of users. With 2 million reads/hour, 1% corresponds to **20,000 reads**, not a rare edge case that can be ignored.

### 4.4. p99 Requires Enough Samples

With only 50 observations, nearest-rank p99 selects position `ceil(0.99 × 50)=50` — which is the maximum value itself. A p99 computed from a few dozen samples per window can fluctuate wildly.

You must also examine:

- Total sample count in the window.
- Duration and load distribution.
- Clock/histogram resolution.
- Confidence intervals, or at least multiple benchmark runs.
- Whether timed-out and rejected requests are recorded.

**Do not conclude that a deployment is better simply because p99 dropped during a window with very few requests.**

## 5. Throughput: requests/s, commands/s, and work/s Are Different Units

**Throughput** is the rate of completing work over a period of time:

```text
throughput = successfulOperations / elapsedSeconds
```

For example, a test successfully completes 80,000 `GET` calls in 4 seconds:

```text
successful GET throughput = 80,000 / 4 = 20,000 GET/s
```

However, distinguish between:

| Unit | What does it count? |
| --- | --- |
| Commands/s or ops/s | Number of Redis commands completed/second. |
| API requests/s | Number of HTTP requests completed/second; each request may send multiple Redis commands. |
| Transactions/s | Number of work units/transactions as defined by the test. |
| Messages/s | Number of Stream/PubSub/queue entries delivered or processed/second. |
| Batches/s | Number of batches completed/second; each batch may contain multiple commands. |
| Bytes/s | Data bandwidth sent/received/second. |

If one HTTP request runs three Redis commands, 10,000 HTTP rps can generate **30,000 Redis commands/s** (excluding retries, cache hits, and background jobs). If using a pipeline of 10 commands/batch and executing 5,000 batches/s, the nominal throughput is **50,000 commands/s**, not 5,000 Redis commands/s.

### Successful Throughput and Offered Load

- **Offered load:** the number of requests the workload generator attempts to send/second.
- **Completed throughput:** the number of requests actually finishing/second.
- **Successful throughput:** the number of valid completions/second, excluding errors.

If the generator attempts to send 50,000 requests/s but only 35,000 succeed, 10,000 time out, and 5,000 are rejected, then **do not report successful throughput = 50,000**. Report the error rate and backlog/timeouts.

## 6. Latency and Throughput Are Not Two Independent Dimensions

A system can increase throughput when adding concurrency or batching, up to the point where CPU, network, disk, queues, or client pools saturate. Beyond that threshold, increasing load can cause **p95/p99 to spike sharply** while successful throughput barely grows or even drops.

```text
Throughput
  ^
  |                  .___________
  |              .--'
  |           .-'
  |        .-'
  |_____.-'________________________> Offered load
               near saturation point

p99 latency
  ^
  |                         /
  |                       /
  |                   .-'
  |_______________.-'___________> Offered load
               near saturation point
```

### Little's Law for Sanity Checking

In a stable system, under appropriate assumptions:

```text
L = λ × W
L = number of requests currently in the system (average)
λ = steady completion rate (requests/second)
W = time a request spends in the system (seconds, average)
```

If an application holds an average of 50 in-flight requests and completes 10,000 requests/s, the average residence time is approximately:

```text
W = 50 / 10,000 = 0.005 seconds = 5 ms
```

This is a **relationship between averages in a steady state**, **not a formula to derive p99** and not a performance guarantee when there are timeouts, unbounded growing backlogs, or workload generator limits.

### The Saturation Point Must Be Measured

Measure across multiple levels of concurrent clients or arrival rates, then plot **throughput versus p95/p99**, while recording Redis CPU, Java CPU, network bandwidth, pool wait, disk/fsync, and error rate. The deployment target should leave **headroom** before p99 spikes steeply, rather than picking the single highest ops/s point from the benchmark.

## 7. Scope of Measurement: Redis Server, Network, or Java?

A test measuring `SET`/`GET` on the same host can have very low RTT. Production Java in another zone must traverse a load balancer, TLS, VPC network, or NAT; p99 can differ substantially.

To avoid confusion, isolate the measurements:

1. **Intrinsic host latency:** does the OS have slow pauses/scheduling delays?
2. **Redis command execution:** are there blocking or long-running commands?
3. **Network/client RTT:** how long do connection, TLS, and request/reply over the network take?
4. **Pool wait + Java scheduling:** do threads have to wait for a connection, GC, or callbacks?
5. **End-to-end API:** what other databases, business logic, serialization, and dependencies exist?

Do not guess the root cause solely from "Redis has high p99". An application calling `Thread.sleep` or experiencing client-side GC pauses can increase client-observed p99 while server execution remains virtually unchanged.

## 8. Redis Benchmarks Must Define the Workload, Not Just Run Default Commands

Factors that must be stated before comparing:

| Component | Questions to lock down |
| --- | --- |
| Redis version/edition | Which Redis Open Source, Stack/Cloud version, and which modules? |
| Topology | Standalone, Sentinel, Cluster, primary/replica, node count? |
| Persistence | RDB, AOF everysec/always, is rewrite or BGSAVE running? |
| Server hardware | CPU, RAM, allocator, disk, hypervisor, network bandwidth/RTT? |
| Client hardware | Does the load generator have enough CPU/network to drive the load? |
| Key/value size | Are key names, value bytes, cardinality, and distribution realistic? |
| Data structures | String, Hash, ZSET, Stream have different command costs. |
| Read/write ratio | 95% GET/5% SET differs greatly from 50%/50%. |
| Key distribution | Uniform random, Zipf/hot keys, one hot tenant or many tenants? |
| TTL/eviction | Cache hit/miss, expiration, memory pressure, eviction rate? |
| Connections | Concurrency, keepalive, client pool, and TLS. |
| Pipelines/batching | Requests/batch and pending in-flight operations. |
| Warm-up | Have keyspace, JIT, connection pool, and allocator been warmed up? |
| Test duration | Long enough to observe GC, snapshot/rewrite, and network jitter? |
| Errors/timeouts | Are failed requests excluded from the latency report? |
| Metrics | p50/p95/p99, throughput, CPU, bytes/sec, errors, pool wait, and latency hist? |

A test suite with only a single 3-byte key and one connection usually does not reflect **course metadata, leaderboards, or Stream workloads** in a real Java service.

## 9. redis-benchmark: Measuring a Configurable Baseline

Redis ships with the `redis-benchmark` tool to generate workloads. Example on a **Redis lab** at localhost:

```bash
redis-benchmark -h 127.0.0.1 -p 6379 \
  -t get,set -n 100000 -c 50 -d 128 -q
```

Key options:

| Option | Meaning |
| --- | --- |
| `-h`, `-p` | Host/port of the Redis instance under test. |
| `-t get,set` | Run the corresponding command tests; reported per type according to the tool. |
| `-n 100000` | Number of requests in **each** corresponding benchmark test. |
| `-c 50` | Number of concurrent connections created by the benchmark. |
| `-d 128` | Data payload size of 128 bytes in supported tests. |
| `-q` | Print quiet summary output, which may omit percentile details needed for analysis. |
| `-P 16` | Number of commands pipelined per connection in supported modes. |
| `-r 100000` | Vary keys across a keyspace range (per tool/test semantics). |
| `--csv` | Export in CSV format for storage/comparison depending on version capabilities. |

**Data safety warning:** built-in tests may create/write benchmark keys into Redis. Only run against a lab instance/dataset, never production Redis or a shared namespace.

### Detailed Baseline to Inspect Distribution

```bash
redis-benchmark -h 127.0.0.1 -p 6379 \
  -t get,set -n 100000 -c 50 -d 128
```

Omit `-q` to view detailed output provided by your tool version, which may include completion percentages across buckets/percentiles. **Output formats change across versions**, so do not write parsers that rely on a fixed line layout.

### Does Data Exist Before GET?

Depending on the test type and key distribution, GET may hit or miss the cache/keyspace. Benchmarking GET on non-existent keys **is not equivalent** to GET on large existing Hash/JSON objects. If measuring a production-like hit ratio, prepare a representative keyspace beforehand, or use custom commands / a proper generator with a load phase.

### Running Multiple Concurrency Levels

```bash
redis-benchmark -t get -n 100000 -c 1   -d 128 -q
redis-benchmark -t get -n 100000 -c 10  -d 128 -q
redis-benchmark -t get -n 100000 -c 50  -d 128 -q
redis-benchmark -t get -n 100000 -c 200 -d 128 -q
```

Measure rps and percentiles at each level in **the same controlled environment**. Note that `-n` is the total requests in the test, so as concurrency rises, run time may become so short that results are noisy; use a sufficiently long test duration and repeated runs.

## 10. Pipelining: Throughput Increases, but Latency Semantics Can Change

A pipeline sends multiple commands before waiting for replies:

```text
Without pipelining:
  SEND GET A -> WAIT REPLY
  SEND GET B -> WAIT REPLY
  SEND GET C -> WAIT REPLY

Pipelining:
  SEND GET A; SEND GET B; SEND GET C
                 |
         WAIT FOR REPLIES
```

Reducing sequential round-trip wait time can significantly boost throughput on high-RTT networks. However:

- **Redis still has to execute the commands.** Pipelining does not eliminate CPU/server work.
- Client and server must hold more requests/replies **in-flight**, increasing buffer memory.
- The latency of a single command from when it is enqueued until the callback receives the result can differ from how a benchmark times individual replies.
- A pipeline **is not a transaction**; commands may encounter interleaved changes according to Redis semantics.
- An overly large pipeline can increase p99, memory pressure, or error rates.

Compare two tests on a Redis lab:

```bash
redis-benchmark -t get -n 100000 -c 50 -P 1  -q
redis-benchmark -t get -n 100000 -c 50 -P 16 -q
```

Report **commands/s**, request/batch size, p50/p95/p99, and buffers/CPU. Do not simply say "pipelining is 10x faster" if that number came from only one hypothetical condition.

### Pipelining and Redis Cluster

With Cluster, a pipeline containing keys across multiple slots may need to be split by node/slot, handle redirects, or face client API constraints. With many keys sharing a hash tag, load distribution structure can change. Benchmarking with a standalone Redis connection does not represent real cluster routing.

## 11. redis-cli --latency: Simple Round-Trip Measurement

In authorized environments, Redis CLI has latency inspection modes:

```bash
redis-cli -h 127.0.0.1 -p 6379 --latency
redis-cli -h 127.0.0.1 -p 6379 --latency-history
redis-cli -h 127.0.0.1 -p 6379 --latency-dist
```

They use ping/round-trip measurements per tool mode, useful for observing latency to a Redis endpoint over time. **These are not percentiles of real application queries** such as `ZRANGE` or Lua scripts with large payloads.

- `--latency` gives an overview of probing RTT/latency.
- `--latency-history` helps observe latency across time intervals (configurable per tool capability).
- `--latency-dist` displays latency distribution using characters/colors, depending on terminal and version.

Some modes run continuously; use Ctrl+C to stop. Do not open dozens of test sessions against production just to collect more numbers.

### --intrinsic-latency: Measuring Baseline OS Latency on the Host Running the Command

```bash
redis-cli --intrinsic-latency 30
```

This command measures **local OS pause/scheduling latency on the host running `redis-cli`**, over a duration (30 seconds in this example). It **does not send GET over the network and does not measure Redis itself**.

To detect OS impact on the server, run it on the **Redis host** when authorized; if run on another laptop, it measures the laptop's OS. Do not take intrinsic-latency = 2 ms and claim Redis command execution = 2 ms.

## 12. INFO commandstats and LATENCY: Where Is the Server Spending Time?

Redis provides multiple observability capabilities, though they do not all report the same kind of latency.

### INFO commandstats

```redis
INFO commandstats
```

Fields such as `cmdstat_get:calls=...,usec=...,usec_per_call=...` (along with other fields depending on version) show the total call count and accounted execution time of commands.

**`usec_per_call` is an average**, not p95/p99. It is useful for spotting commands that tend to be slow or heavily called, but **do not infer tail latency from an average**.

### LATENCY LATEST and LATENCY DOCTOR

```redis
LATENCY LATEST
LATENCY DOCTOR
```

The latency monitor records **latency events** belonging to Redis event classes when appropriately configured. The relevant setting is usually `latency-monitor-threshold` (milliseconds); if the threshold is 0 on a Redis instance, the corresponding monitor feature may be disabled.

Check first:

```redis
CONFIG GET latency-monitor-threshold
```

In an authorized lab, you can adjust the threshold via configuration; **do not change production settings on your own** just to try an example. `LATENCY LATEST` is not a direct query for Java API p99.

### LATENCY HISTOGRAM

On Redis 7.0+, there is a **per-command latency tracking/histogram** mechanism:

```redis
LATENCY HISTOGRAM
LATENCY HISTOGRAM GET SET
```

Output typically shows the distribution of **Redis server-side command execution time**, recorded as cumulative histograms/buckets per supported configuration. You can estimate percentile ranges, but **do not treat bucket bounds as RTT latency measured in Java**.

Check `latency-tracking`/version settings before assuming histograms are complete; statistics may be reset or missing after server restarts or different configs.

### SLOWLOG

```redis
SLOWLOG GET 10
SLOWLOG LEN
```

Slow Log records commands whose server execution time exceeds the configured threshold; **it does not include network time to send/receive replies**. An empty slowlog does not prove Java p99 is low: pool wait, network, and application runtime can still be slow.

## 13. Network Latency, Connection Pool, and Client-Side Caching

A Java service typically has three high-impact layers:

1. **Connection management:** pool wait, timeouts, reconnects, TLS handshakes if new connections are opened frequently.
2. **Network:** RTT, packet loss, retries, endpoint/zone, payload segmentation, load balancers.
3. **Client-side caching:** a local cache hit can avoid a Redis read altogether; a cache miss still incurs network RTT.

```text
HTTP GET /courses/42
       |
       v
Local cache lookup
       |
       +-- HIT -> fast response, no Redis GET sent
       |
       +-- MISS -> wait pool -> Redis GET -> parse reply
                       |
                       +-- cache fill -> HTTP response
```

When comparing Redis p99 "before and after enabling caching", you may be comparing two different populations: after caching, reads still hitting Redis are mostly **cache misses or invalidated hot keys**, not the original workload distribution. Meanwhile, end-to-end API p99 may improve even if the p99 of cache misses rises slightly.

Therefore, monitor **two levels**:

- Redis command/round-trip histogram for all commands actually sent to Redis.
- HTTP/API histogram of all successful and failed requests, along with cache hit rate.

Do not conclude that client-side caching "reduced Redis p99 by 90%" just because 90% of requests no longer call Redis without examining the measured sample population.

## 14. Timeouts and Errors: Do Not Exclude Them from the p99 Story

Suppose requests slower than 2 seconds time out, and the measurement tool only keeps successful requests:

```text
1000 request attempts
980 successful in 1–20 ms
20 timed out after 2 seconds
```

If the report only shows the latency of the 980 successes, p99 may look very low, yet **users still experience a 2% failure rate**. This is a form of *survivorship bias* in latency measurement.

You must clearly report:

- Counts of attempted, completed, successful, failed, and timed-out requests.
- **Which set** the percentiles belong to: successful only, all completed, or all attempted with timeouts represented separately.
- Timeout deadline, retry count/backoff, cancellation.
- Error rate, successful throughput, in-flight/backlog.

Do not arbitrarily assign 0 ms latency to timed-out requests. You can report **timeout rate alongside successful p99**, or use appropriate censored-sample methods if statistical goals require it; document the method clearly.

### Retries Can Mask Errors and Lengthen the Tail

A retried GET after a timeout may make the final response succeed, but **user-perceived API latency** must include the total wait and retry time (plus backoff), not just the final attempt's duration. For `INCR`/`XADD ... *`, timeouts also create unknown outcomes; blind retries can corrupt data, not merely slow down the benchmark.

## 15. Warm-Up, Steady-State, and Benchmark Duration

A test running for only a few seconds is easily skewed by unstable factors:

- Java JIT has not optimized hot code paths.
- Connection pool/TLS is not fully initialized.
- Redis allocator just performed initial allocations or the dictionary is rehashing.
- Dataset is not loaded; GET mostly returns nil instead of real values.
- RDB/AOF rewrite, GC, or network jitter did not occur during the measurement window.
- OS page cache or module indexes are still warming up.

A reasonable test structure:

```text
Phase A: prepare representative dataset
        |
Phase B: warm-up excluded from main metrics
        |
Phase C: steady-state measurement 5–15 minutes or as required
        |
Phase D: short controlled burst / spike / overload
        |
Phase E: recovery/cooldown, record metadata
```

**These durations are examples, not mandatory standards.** For a system with long GC cycles or RDB running every 15 minutes, a 5-minute test will **not** observe snapshot impact. Choose duration based on significant infrastructure load cycles.

### Do Not Use Warm-Up Results to Promise SLOs

During warm-up, throughput may be lower or latency higher than steady state; if warm-up is excluded from the report, state so clearly. However, if **real users experience cold starts** after deploys or failovers, you must still measure and publish **cold-start latency** in a separate scenario rather than hiding it completely.

### Repeated Runs and Comparison Conditions

Measure at least several times under equivalent conditions; change **one intentional factor** at a time (e.g., pipeline depth). Always record Redis/Java versions, CPU/RAM, network RTT, dataset, read/write ratio, config files, and measurement timestamps. Comparing benchmarks run at different times on a shared environment can be skewed by third-party workloads.

## 16. Closed-Loop vs. Open-Loop Load: Two Different Models

### Closed-Loop

A client/thread sends the next request **after the previous request completes** or maintains a fixed number of in-flight requests:

```text
Thread 1: SEND -> WAIT -> SEND -> WAIT -> ...
Thread 2: SEND -> WAIT -> SEND -> WAIT -> ...
Concurrency is typically fixed
```

When Redis slows down, the incoming request rate **automatically drops** because threads are blocked. This helps measure throughput saturation by concurrency, but can **mask the latency experienced by a workload arriving on a fixed schedule**.

### Open-Loop

An independent generator creates arrivals according to a defined schedule or rate, e.g., 20,000 requests/s:

```text
Arrival schedule: | | | | | | | | | |
Request completion:
                   |  |   |      |         |
```

When the server slows down, backlog/in-flight requests grow. The generator must have safe bounds; if the rate exceeds capacity, queues can swell and time out. Open-loop helps observe the system under a **realistic arrival rate** and detect queueing/bursts.

### Key Takeaway

**`redis-benchmark -c 50` is a concurrency-based benchmark**, not automatically equivalent to a 50,000 requests/s arrival schedule. To test a system at a specific arrival rate, use a generator supporting proper rate control, or a verified Java harness with a load schedule. If the generator becomes CPU-bound, it cannot maintain the target arrival rate and the numbers become unreliable.

## 17. Coordinated Omission: A Dangerous Bias When Measuring p99

**Coordinated omission** occurs when the system slows down, yet the measurement tool **stops sending or stops recording requests that should have arrived during that slowdown**. Recorded latency distributions can then look far better than the experience at the target arrival rate.

Example:

```text
Generator intends to send 1 request every 10 ms.

Server pauses for 1,000 ms.

Closed-loop:
  send 1 request -> wait 1,000 ms -> only then send next request
  => only 1 long latency recorded

Open-loop (if sufficient resources and bounded queue):
  arrivals are still scheduled every 10 ms
  => many requests wait, distribution captures the latency tail
```

Simply using open-loop is not automatically accurate: if the generator drops requests when the queue is full and **omits them from samples**, bias still occurs. You must track scheduled arrivals, accepted, rejected, timeouts, queue wait, and how unserved requests are accounted for or recorded.

Some histogram libraries support **coordinated omission correction** when the expected interval is known, but you must disclose **arrival process assumptions** and distinguish raw metrics from corrected ones. Do not arbitrarily adjust p99 by a factor.

### Two Parallel Views

- Closed-loop benchmarks to map the throughput curve against concurrent clients.
- Fixed-rate/open-loop tests at business arrival rates, reporting end-to-end p99 and error rates.

A large discrepancy between the two methods is a signal to investigate, not a reason to discard one because the results look worse.

## 18. Java Jedis: Measuring Client-Side p50, p95, p99, and Throughput

The example below measures **client-observed latency of sequential GETs** using `System.nanoTime()`, storing each successful sample and computing nearest-rank. This is an **illustrative microbenchmark**; because it uses a single Jedis connection, it is not a measurement of Redis peak throughput.

```java
import redis.clients.jedis.Jedis;
import java.util.Arrays;

public class RedisLatencyBenchmark {
    private static final int WARMUP = 2_000;
    private static final int REQUESTS = 20_000;

    private static long percentile(long[] sorted, double p) {
        if (sorted.length == 0) {
            throw new IllegalArgumentException("No successful samples");
        }
        // nearest-rank; p is in [0, 100]
        int rank = Math.max(1,
                (int) Math.ceil((p / 100.0) * sorted.length));
        int index = Math.min(rank - 1, sorted.length - 1);
        return sorted[index];
    }

    private static double nanosToMillis(long nanos) {
        return nanos / 1_000_000.0;
    }

    public static void main(String[] args) {
        String key = "lab:performance:demo";
        long[] elapsedNs = new long[REQUESTS];
        int successes = 0;
        int errors = 0;

        try (Jedis jedis = new Jedis("localhost", 6379)) {
            jedis.set(key, "course-metadata-demo");

            // 1. Warm-up: excluded from main percentiles.
            for (int i = 0; i < WARMUP; i++) {
                jedis.get(key);
            }

            // 2. Measure each call end-to-end on the Java side.
            long wallStart = System.nanoTime();
            for (int i = 0; i < REQUESTS; i++) {
                long requestStart = System.nanoTime();
                try {
                    String value = jedis.get(key);
                    long duration = System.nanoTime() - requestStart;

                    if (!"course-metadata-demo".equals(value)) {
                        errors++;
                        continue;
                    }
                    elapsedNs[successes++] = duration;
                } catch (RuntimeException ex) {
                    errors++;
                }
            }
            long wallElapsedNs = System.nanoTime() - wallStart;

            // 3. Sort only the successful samples.
            long[] samples = Arrays.copyOf(elapsedNs, successes);
            Arrays.sort(samples);

            double wallSeconds = wallElapsedNs / 1_000_000_000.0;
            double successThroughput = successes / wallSeconds;
            double errorRate = errors / (double) REQUESTS;

            System.out.println("attempted=" + REQUESTS);
            System.out.println("successful=" + successes);
            System.out.println("errors=" + errors);
            System.out.printf("error rate=%.2f%%%n", errorRate * 100);
            System.out.printf("throughput=%.1f successful GET/s%n",
                    successThroughput);

            if (successes > 0) {
                System.out.printf("p50=%.3f ms%n",
                        nanosToMillis(percentile(samples, 50)));
                System.out.printf("p95=%.3f ms%n",
                        nanosToMillis(percentile(samples, 95)));
                System.out.printf("p99=%.3f ms%n",
                        nanosToMillis(percentile(samples, 99)));
                System.out.printf("max=%.3f ms%n",
                        nanosToMillis(samples[samples.length - 1]));
            }

            // 4. Only delete the test key if this Redis belongs to a lab.
            jedis.del(key);
        }
    }
}
```

### What Does This Code Actually Measure?

- Time source `System.nanoTime()` measures relative elapsed time, which is more suitable than wall-clock time for elapsed duration.
- The timer starts **right before `jedis.get`** and stops when the call returns; it includes network + server + client decode/Java execution within the call scope.
- It **does not include acquiring a connection from a pool**, because the connection was created before the measurement loop.
- Percentiles cover **successful GETs returning the expected value**; error rate is reported separately.
- Successful throughput equals successful GETs divided by total wall time of **the entire measurement loop**, including time spent on errors; do not inflate throughput by subtracting timeout durations.

### Why Is This Not Enough for a Production Benchmark?

1. One hot key and one connection is an overly simplistic workload.
2. It uses sequential closed-loop execution without a fixed arrival rate.
3. It lacks realistic keyspace bounds or read/write ratios.
4. It does not simulate pool wait, TLS, Cluster redirects, persistence, or replica lag.
5. It does not measure HTTP API p99, only GET.
6. Storing every sample in an array does not scale; tests with millions of requests require bounded histograms to control Java heap usage.
7. Timeouts are not captured in the latency histogram; error rate and deadlines must be reported separately.

**Next step:** move to multiple worker threads, each using its own connection or a properly designed pool; use a barrier to synchronize start, apply rate limits, record latency/CPU/GC, and merge histograms weighted by sample counts. Do not share a single Jedis connection concurrently across threads if the client version does not guarantee thread safety.

## 19. Histograms and Aggregating Percentiles Across Multiple JVMs

A system has 20 Java instances, each emitting a per-minute p99 metric. **You must not take the arithmetic mean of the 20 p99 values** and call it the "system-wide p99".

Example:

```text
Instance A: 100 requests, p99 = 10 ms
Instance B: 100,000 requests, p99 = 30 ms

(10 + 30) / 2 = 20 ms   <-- NOT the global p99
```

Similarly, p95 for 10:00–10:01 and p95 for 10:01–10:02 cannot be averaged to find the 2-minute p95. Percentiles **are not linearly additive**.

### Two Valid Methods

1. **Merge raw observations** and compute the percentile once.
2. **Merge histogram buckets/counts** sharing the same boundaries/measurement definitions, then compute the quantile from the combined histogram.

For Prometheus-style histograms, the standard rule is to use **cumulative buckets** and compute quantiles over the **rate of bucket count increase** within the measurement window per your tooling. Boundaries must match; do not merge histograms with different units (ms vs. µs) or measuring different latency segments.

Histograms have **bounded resolution**; p99 calculated from buckets is an approximation. If buckets are too sparse around SLO thresholds, dashboards can be misleading. Choose denser buckets near business latency thresholds.

### Why Does p99 Fluctuate Across Windows?

A 1-minute window with 200 samples and a 1-hour window with 1 million samples do not have the same statistical stability. During low traffic, percentiles and error rates should be displayed alongside sample count/volume and use alerting rules that prevent false positives.

## 20. Designing SLOs for Median, p95, p99, and Throughput

An **SLO (Service Level Objective)** describes the quality level users or dependent services expect over a time period.

Example for a course read API (illustrative scenario):

| Target | Example |
| --- | --- |
| Availability | At least 99.9% of valid requests succeed every 30 days. |
| p50 | Less than or equal to 20 ms at the HTTP API. |
| p95 | Less than or equal to 75 ms at the HTTP API. |
| p99 | Less than or equal to 150 ms at the HTTP API. |
| Successful throughput | Supports at least 8,000 HTTP rps at the defined traffic profile. |
| Redis GET p99 | Less than or equal to 8 ms at the Java Redis client in the same zone (hypothetical). |
| Recovery | Failovers/restarts stay within error budget / DR targets. |

These numbers are **examples for exercise design**, not default Redis SLOs. Depending on the endpoint, a 150 ms p99 may be great or terrible; product owners must decide based on actual impact.

### "p99 Under 150 ms" Is Not a Complete Specification

You must specify:

- At which service boundary is it measured—client or server?
- Unit and quantile algorithm.
- Which request set is included (successful/all/canceled)?
- Evaluation window: 5 minutes, 1 hour, 30 days?
- Minimum sample count for evaluation?
- Associated arrival rate/throughput and error rate?
- Are cold-start/failover conditions included in the SLO?

**Do not use a low median to justify p99 breaches** if many critical requests are slow; conversely, do not optimize the tail infinitely at the cost of dropping throughput below real demand.

## 21. Benchmarking Under Mixed Load, Not Just GET/SET

A learning platform might concurrently run:

- 70% GET or HGET to fetch metadata.
- 10% MGET/Hash multi-field reads.
- 10% INCR/EXPIRE for metrics/sessions.
- 5% ZADD/ZRANGE for leaderboards.
- 5% XADD/XREADGROUP/XACK for event queues.

These ratios are illustrative; **count from production telemetry** if available before designing the workload.

### Sample Scenario

```text
Dataset:
  2,000,000 course metadata keys
  300,000 session Hashes with TTL
  20 leaderboards / Sorted Sets
  10 active Stream queues

Load:
  80% read, 20% write
  25% reads hitting 1% hot keys
  Random key length: 16-80 bytes
  Value size: 100 bytes - 8 KiB
  Concurrency: 10, 50, 100, 200
  Network: same zone and cross zone (two separate scenarios)
```

Measure:

1. p50/p95/p99 by **command and endpoint**.
2. Redis commands/s and successful API rps.
3. Errors/timeouts and retries.
4. Hit/miss/expired/evicted keys if Redis acts as a cache.
5. Java heap/GC, Redis CPU/memory/RSS, network throughput, disk I/O.
6. Stream lag and consumer processing latency when workers exist.
7. Key distribution, slot hotness, and MOVED/ASK in Redis Cluster.

**Do not mix GET and Lua/Streams results into one percentile and conclude all Redis commands are fast.** A service-level aggregate can be useful for SLOs, but during diagnosis you must break metrics down by operation and workload.

## 22. RDB, AOF, and Eviction Affect Tail Latency

Redis running real workloads also performs background work:

- **RDB BGSAVE**: fork, copy-on-write, disk I/O; can cause pauses/CPU/RAM pressure.
- **AOF fsync**: especially with `always` policy or slow disks, write latency can increase.
- **AOF rewrite**: consumes CPU, I/O, RAM/COW, affecting p99.
- **Expiration/eviction**: deleting many keys / freeing large objects can affect latency.
- **Replication/full resync**: network and snapshot load can affect stability.
- **Lazy free/defragmentation**: offloads some background work but still consumes CPU/memory resources.

### Measure by Phase

| Phase | What to report |
| --- | --- |
| Normal, no snapshot/rewrite | Baseline p50/p95/p99 and throughput. |
| RDB BGSAVE | p99 spike, fork time, COW memory, disk I/O. |
| AOF fsync/rewrite | Write p99, fsync backlog/delay, CPU/disk. |
| Near maxmemory | Eviction rate, noeviction errors, p99, hit rate. |
| Replica reconnect/full sync | Replication lag, bus/network saturation, and latency. |
| Failover | Error rate, reconnect time, API business RTO, and lost ACKed writes. |

A benchmark run only under ideal conditions is insufficient to choose persistence/eviction policies. Conversely, when measuring p99 while BGSAVE is running, record that event to understand the cause rather than deleting "outlier" data to report lower latency.

## 23. Redis Cluster and Per-Primary / Per-Slot Latency

Redis Cluster partitions keys across 16,384 hash slots across multiple primaries. A key is routed to the primary holding that slot, so latency is affected by:

1. Is the client's slot map cache up to date?
2. Network path to the target node (is it cross-zone)?
3. Does that primary have hot keys, CPU/memory, or AOF pressure?
4. Is there resharding, MOVED/ASK, replica failover, or reconnect?
5. Does reading from replicas introduce replication lag or consistency tradeoffs?

Example:

```text
Primary A: GET p99 = 2 ms, 20k ops/s
Primary B: GET p99 = 80 ms, 35k ops/s (hot shard)
Primary C: GET p99 = 3 ms, 22k ops/s

Cluster-wide ops/s does not show that users on shard B suffer poor p99.
```

You must analyze **per-node, per-command, per-key-class**, and API SLOs. Do not conclude a hot shard cannot be bottlenecked just because the cluster has plenty of free RAM overall; memory, CPU, and network can be heavily skewed.

### MOVED and ASK

Redirects when the client has stale topology or during resharding add round-trips. A cluster-aware client should refresh its slot map appropriately; do not write infinite retry loops or replay the same non-idempotent request across multiple nodes without outcome control.

### Replica Reads

Reading from replicas can offload primaries, but data may be stale due to asynchronous replication. A low p99 is insufficient if results violate business correctness; measure **correctness/lag** alongside latency.

## 24. Lua, Redis Functions, and Heavy Commands Increase p99

Some commands have costs scaling with the number of elements or data processed, for example:

- `KEYS *` on a large keyspace, instead of rate-limited `SCAN`.
- `LRANGE list 0 -1` or `ZRANGE` fetching an entire huge collection.
- `HGETALL` on a large Hash, returning a huge payload in bytes.
- Long-running Lua scripts/Functions, large loops, or many internal command calls.
- Deleting keys containing very large structures if freed synchronously.
- Commands/transactions whose complexity scales with cardinality/element size.

Redis handles most command execution on the main thread, so one heavy command can delay other lightweight commands. Redis has background/IO threading mechanisms in specific versions, but **do not assume multiple CPU cores will automatically resolve long-running Lua scripts**.

### How to Diagnose

```redis
SLOWLOG GET 20
INFO commandstats
LATENCY LATEST
LATENCY HISTOGRAM
```

When you see a p99 spike, correlate timestamps with slowlog, CPU, disk I/O, GC, network, and recent deploys. **Do not run `KEYS *` in production to count keys**; use telemetry/bounded SCAN, or measure in a lab.

### Usage-Based Optimization

- Bound ranges, batches, and reply sizes.
- Split large full-scan tasks into controlled steps.
- Use appropriate data structures instead of encoding everything into a String and deserializing in Java.
- Check key/slot distribution and hot keys.
- For scripts/functions, establish complexity, worst-case behavior, and timeout policies before deployment.

## 25. An Investigation Workflow When p99 Spikes

Suppose API p99 jumps from 80 ms to 900 ms while p50 stays unchanged.

### Step 1 — Identify Metric and Scope

- API p99 or Redis client p99?
- One endpoint or multiple endpoints?
- How many samples in the window, and what are the error/timeout rates?
- Were there traffic shifts, deploys, GC pauses, or failovers?

### Step 2 — Break Down Time

```text
HTTP latency
   |-- Java filter/auth/serialization
   |-- connection pool wait
   |-- Redis client RTT
   |-- DB/other service latency
   |-- retries/backoff
```

Use distributed tracing/metrics with adequate resolution rather than relying on one lucky request.

### Step 3 — Correlate Redis and OS

```redis
INFO commandstats
INFO stats
INFO clients
INFO memory
INFO persistence
INFO replication
LATENCY LATEST
LATENCY HISTOGRAM
SLOWLOG GET 10
```

Look for signs of fork, AOF rewrite, replication lag, eviction/noeviction errors, client buffers, blocked operations, or slow commands. With Redis Cluster, compare each primary.

### Step 4 — Distinguish Slow Server from Slow Client/Network

- Low server execution p99 but high Java RTT p99: inspect network, pool wait, GC, and scheduling.
- Slowlog shows large commands matching the spike: optimize commands/command complexity.
- RTT rises alongside packet loss or cross-zone routing: investigate network infrastructure.
- Pool wait rises at high throughput: evaluate pool sizing, in-flight limits, and client call patterns.

### Step 5 — Verify with Controlled Benchmarks

Reproduce representative load in staging with matching versions and datasets. Change one factor at a time: batch/pipeline, key size, data structure, AOF policy, concurrency, locality. Compare p95/p99, successful throughput, errors, and CPU/memory, not just the mean.

### Step 6 — Confirm Correctness Is Preserved

If optimizing with replica reads or longer cache TTLs, evaluate staleness/consistency. If optimizing by dropping ACKs or raising timeouts, you might merely **hide errors** or cause duplicate data. Never trade away correctness for a pretty p99 on a dashboard.

## 26. Minimum Dashboard for Redis + Java

| Dashboard panel | What it should include |
| --- | --- |
| API latency | p50/p95/p99 per endpoint and instance, sample counts. |
| Redis client latency | p50/p95/p99 per command, instance, primary/slot class. |
| Throughput | Successful API rps, Redis commands/s, batch/pipe sizes. |
| Errors | Timeouts, connection errors, redirects/reconnects, OOM errors, retry count. |
| Queuing | Pool wait histogram, in-flight requests, pending requests/batch queue. |
| Redis CPU | Command processing pressure, event loop utilization per supported metrics. |
| Memory | used_memory, RSS, maxmemory, eviction/expired keys. |
| Persistence | BGSAVE/rewrite, AOF fsync delays, fork/COW memory. |
| Replication | Replica lag, link state, full resync. |
| Cluster | Slot coverage, per-node command load, MOVED/ASK/failovers. |
| JVM | GC pause duration, heap allocation, thread pool backlog. |
| Cache | Local/Redis cache hit rate, miss latency, key invalidation rate. |

**Two mandatory items alongside percentiles:** **sample count** and **error rate**. A very low p99 on 5 samples is not as trustworthy as p99 on 500,000 samples; a low p99 when 5% of requests time out also does not prove the SLO is met.

### Alerting Recommendations

- Error rate exceeds the error budget over short/long windows.
- API/Redis client p99 exceeds threshold with sufficient samples.
- Pool wait p95 rises or pending requests grow persistently.
- Redis successful throughput fails to keep up with offered load.
- Reconnects, MOVED/ASK, replica lag, fsync delay, memory/eviction spikes.

Do not alert on p99 for every key with tiny sample counts; group by endpoint/command and use confidence thresholds to avoid alert fatigue.

## 27. Reproducible Benchmark Report

A standard report should contain:

```text
Run ID: redis-perf-lab-20261129-01
Redis version: 7.x/8.x (record exact observed version)
Java/Jedis/Lettuce version: ...
Topology: standalone | Sentinel | Cluster (...)
Hardware: CPU, RAM, disk, network
Payload/key schema: ...
Dataset/cardinality/TTL: ...
Load model: closed-loop c=50 or fixed-rate=.../s
Read/write ratio: ...
Warm-up: ...
Measurement interval: ...
Timeout/retries: ...
Success/error/timeouts: ...
Throughput: ...
Latency p50/p95/p99/max (unit, algorithm, scope): ...
CPU/memory/network/GC/pool wait: ...
Persistence/failover events: ...
Result vs SLO: PASS | FAIL | INCONCLUSIVE
```

Classify as **INCONCLUSIVE** when the load generator lacks CPU, lacks samples, or suffers uncontrolled interference. Do not force a PASS when the target offered load cannot be generated accurately.

### A **Hypothetical** Example Table

| Concurrency | Successful GET/s | p50 | p95 | p99 | Error |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 8,000 | 0.9 ms | 1.5 ms | 2.5 ms | 0% |
| 50 | 35,000 | 1.1 ms | 2.4 ms | 5.0 ms | 0% |
| 100 | 55,000 | 1.5 ms | 5.5 ms | 18.0 ms | 0.1% |
| 200 | 58,000 | 3.2 ms | 22.0 ms | 110.0 ms | 2.0% |

The example shows that raising concurrency from 100 to 200 barely improves throughput while severely degrading p99 and error rate. **This is hypothetical data**, not an official Redis benchmark or an actual measurement in this workspace.

If the SLO requires p99 ≤ 20 ms and error rate ≤ 0.5%, concurrency 200 fails, even though it has the highest ops/s. Sizing also needs headroom for workload bursts and persistence phases.

## 28. Verifiable Practice Exercises

**Only run on an authorized Redis lab/staging instance.** Do not generate heavy request volume, run `redis-benchmark`, or enable `MONITOR` on production/shared Redis without a clear runbook. The following exercises use the `lab:performance:` key prefix and may require an isolated environment.

### Exercise A — Calculating Percentiles by Hand

Given a set of 1,000 requests like the table in Section 3:

1. Compute the sum and mean.
2. Compute p50/p95/p99/p99.9 using nearest-rank.
3. Explain why maximum = 500 ms does not make p99 equal to 500 ms.
4. If 100 requests time out after 2 seconds and only the 1,000 successful requests are kept, what additional metrics must the report include?

**Reference outcome:** mean 3.2 ms; p50=1 ms; p95=3 ms; p99=10 ms; p99.9=50 ms; the 100 timeouts must be included in attempted/error rate.

### Exercise B — Comparing Concurrency

On a Redis lab, run:

```bash
redis-benchmark -t get -n 100000 -c 1 -q
redis-benchmark -t get -n 100000 -c 10 -q
redis-benchmark -t get -n 100000 -c 50 -q
redis-benchmark -t get -n 100000 -c 100 -q
```

Record successful throughput, CPU, error rate, and detailed latency using the appropriate output mode. Explain why speed does not scale linearly as c increases.

### Exercise C — How Far Does Pipelining Increase Throughput?

```bash
redis-benchmark -t get -n 100000 -c 50 -P 1
redis-benchmark -t get -n 100000 -c 50 -P 16
```

Measure under identical conditions, comparing throughput/p95/p99. Explain why increasing pipeline depth can increase output buffers and why a GET command still requires server processing.

### Exercise D — Distinguishing Server from Network

1. Run `redis-cli --latency` from a host near Redis (lab).
2. Run `redis-cli --intrinsic-latency 30` on that host.
3. Read `INFO commandstats`, `LATENCY HISTOGRAM GET`, and `SLOWLOG GET 10` from Redis.
4. Explain why the four measurements can differ without contradicting each other.

### Exercise E — Java Jedis End-to-End

Run the `RedisLatencyBenchmark` class from Section 18 against localhost Redis; then test from a VM in the same zone, and another network RTT (only if authorized).

- Compare p50/p95/p99, successful GET/s, and error rate.
- Explain why single-connection results do not represent throughput of 50 concurrent clients.
- Add 10 large keys and randomized `GET`s, then re-measure.
- Separate Java decode time from server command execution if telemetry is available.

### Exercise F — Designing an SLO

An API needs at least 5,000 rps, p99 under 80 ms, and error rate no higher than 0.1% over a defined measurement window. A benchmark produces two configurations:

| Config | Throughput | p99 | Error |
| --- | ---: | ---: | ---: |
| X | 8,000 rps | 120 ms | 0.01% |
| Y | 6,000 rps | 65 ms | 0.05% |

Which configuration meets all three requirements **simultaneously**? **Y** meets them per these numbers. Discuss further why measurement duration, sample count, headroom, and failover scenarios are needed before deciding on production.

### Exercise G — Preventing Coordinated Omission

A generator sends the next request only after receiving a reply and encounters a 500 ms pause. Draw the closed-loop timeline. Then design a fixed-rate generator targeting 1,000 rps with a bounded queue, reporting scheduled/accepted/rejected/completed/timeouts.

**Question:** why can recording only 1 latency = 500 ms during the pause underestimate the total number of affected user requests?

### Exercise H — Cluster Hot Primary

A three-primary Cluster has the following load:

```text
Primary A: 20k ops/s, p99=3ms
Primary B: 55k ops/s, p99=80ms
Primary C: 18k ops/s, p99=4ms
```

1. Why does total Cluster throughput fail to represent the user experience on B?
2. How should hash tags, hot keys, slot distribution, and network be inspected?
3. Propose a before/after resharding benchmark and explain why moving slots triggers MOVED/ASK.
4. Ensure atomicity is preserved for multi-key workflows that must share the same slot.

## 29. Self-Check Questions

1. Why is average latency insufficient to evaluate an API with a strict SLA?
2. How do p95, p99, and maximum differ?
3. Using nearest-rank, which position is p99 of 100 observations?
4. How can the traditional median of an even N differ from nearest-rank p50?
5. Why does p99 over 50 samples fluctuate heavily?
6. Are commands/s and API requests/s always equal?
7. How does successful throughput differ from offered load?
8. Are 50 concurrent clients equivalent to a 50,000 rps arrival rate?
9. Under what conditions is Little's Law meaningful?
10. Why can you not derive p99 from average/throughput using Little's Law?
11. How does Redis command execution latency differ from Java client RTT?
12. Is `INFO commandstats usec_per_call` a p99 value?
13. Does `LATENCY HISTOGRAM` measure on the Redis side or at the Java caller?
14. Why does SLOWLOG not detect every cause of high API p99?
15. Which host does `redis-cli --intrinsic-latency` measure?
16. Why can pipelining increase throughput while also increasing buffer pressure?
17. Why should warm-up be separated from steady-state measurements?
18. How can closed-loop testing create coordinated omission?
19. Why must timed-out requests be reported in the error rate?
20. Can retries increase API p99 even when the final retry attempt is fast?
21. Why should you not average p99 across 20 JVMs to compute global p99?
22. How do you properly merge histogram buckets?
23. How can the p99 of a cache hit/miss workload shift due to composition?
24. When Redis runs BGSAVE/AOF rewrite, which metrics should be measured alongside p99?
25. In Cluster, why must latency be observed per primary?
26. When can replica reads reduce latency yet produce incorrect business results?
27. Does a Redis benchmark with only nil GETs represent GETs of large Hashes?
28. Why might a benchmark with high peak ops/s but 2% timeouts fail an SLO?
29. Which tool groups distinguish network slowness from server slowness?
30. What information does a performance report need so others can reproduce it?

## 30. Conclusion

**Measuring Redis performance is meaningful when examining both latency distribution and load-handling capacity together.** Median/p50 describes the typical request; p95/p99 describes the slow tail; throughput describes the amount of successful work per second. Metrics must clearly state **units, sample sets, percentile algorithm, time window, error rate, and offered load**.

Use `redis-benchmark` for baselines by client count and pipeline depth, `redis-cli --latency` to observe RTT, `--intrinsic-latency` to inspect OS pauses, and `INFO commandstats`/`SLOWLOG` and `LATENCY HISTOGRAM` to study Redis processing time. With Java Jedis/Lettuce, measure **client-observed latency** using an appropriate timer and further separate pool wait, network, GC, and API response.

Benchmarks must include **warm-up, realistic datasets, multiple load levels, and testing under persistence/eviction/failover**. Avoid coordinated omission, do not ignore timeouts, and do not average p99 values across multiple JVMs. Choose Redis configurations based on **p99 and error rate at the required throughput**, with headroom and preserved data correctness — do not chase the highest ops/s number at all costs.

### References

- Redis Docs — [Redis latency monitoring](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/): latency monitor, `LATENCY`, and diagnosis.
- Redis Docs — [Redis latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/): server, network, and operating system latency causes.
- Redis Docs — [Benchmark Redis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/benchmarks/): workload configuration, pipelining, and concurrency.
- Redis command reference — [LATENCY HISTOGRAM](https://redis.io/docs/latest/commands/latency-histogram/), [INFO](https://redis.io/docs/latest/commands/info/), [SLOWLOG](https://redis.io/docs/latest/commands/slowlog/).
- Redis command reference — [LATENCY LATEST](https://redis.io/docs/latest/commands/latency-latest/), [LATENCY DOCTOR](https://redis.io/docs/latest/commands/latency-doctor/).
- Redis Docs — [Pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/), [Client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/).
