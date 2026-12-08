# redis-benchmark and the Limits of Synthetic Benchmark Results

When evaluating Redis, we often start with a short question: **"How many requests per second can this Redis machine handle?"** The `redis-benchmark` tool included in the Redis ecosystem helps generate load, measure command execution rates, and observe response times under specific test conditions. It is a useful starting point for finding raw limits of CPU, network, connections, or a group of Redis commands.

However, a result like **"300,000 requests/second"** does not mean a Java application achieves 300,000 business operations per second, nor does it prove p99 is always low, Redis Cluster is balanced, data will not be lost, or the system preserves performance during AOF rewrite/failover. Results from `redis-benchmark` are only meaningful when we know **which commands were tested, what dataset was used, how many clients, whether pipelining was enabled, how long it ran, where load originated, and what state the server was in**.

This lesson belongs to the **Performance** chapter of the `DATABASE_ENGINE_KEY_VALUE_REDIS` module, in the context of using Redis with String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, Redis Cluster, and Java clients. The focus is not running as many commands as possible and picking the prettiest number, but **designing repeatable experiments, reading metrics accurately, and recognizing the limits of a *synthetic benchmark***.

**Learning objectives:**

1. Use key `redis-benchmark` flags: `-n`, `-c`, `-P`, `-d`, `-r`, `-t`, `-q`, and output modes supported by your tool version.
2. Explain throughput, request latency, p50/p95/p99, tail latency, concurrency, pipelining, and RTT impact.
3. Distinguish **benchmarking a single Redis command** from **benchmarking an end-to-end Java/Spring Boot business operation**.
4. Understand why keyspace, hot keys, hit/miss, TTL, eviction, network, persistence, replication, and Cluster topology alter results.
5. Design A/B benchmarks with warmup, explicit measurement windows, multiple runs, baselines, and resource recording.
6. Avoid turning a laptop RPS number into an SLA or production capacity plan.
7. Build a runbook from synthetic benchmarks to application load testing and bottleneck diagnosis.

## 1. What Is redis-benchmark?

`redis-benchmark` is a **client-side load generator** that sends Redis commands to a server and measures response times. Redis provides built-in tests for common commands; users can also test custom commands if supported by the tool version.

```text
Benchmark client
    ├─ Create multiple connections (concurrency)
    ├─ Send Redis commands or pipelines
    ├─ Receive and check replies per tool mechanism
    └─ Compute throughput/latency statistics
                    |
                    v
                Redis server
```

Each request in the measurement typically corresponds to one **Redis command** in the benchmark scenario. It is not automatically equivalent to an HTTP request, a database transaction, or an order-processing operation.

### 1.1. Redis CLI vs. redis-benchmark

| Tool | Primary purpose | Does not provide on its own |
| --- | --- | --- |
| `redis-cli` | Send commands, inspect config, investigate Redis | Large-scale load simulation with comprehensive benchmark stats via ad-hoc commands |
| `redis-benchmark` | Generate repeated commands over multiple connections and measure load | Full Java logic, cache fallback, DB, HTTP, broker |
| Java load test / HTTP load generator | Measure the actual service/application path | Exact per-node Redis breakdown without instrumentation |
| `INFO`/`SLOWLOG`/`LATENCY` | Observe Redis and diagnose symptoms | User-representative workload generation |

These tools should **complement** one another rather than relying on a single RPS table to draw system-wide conclusions.

### 1.2. Check Tool Version Before Use

```bash
redis-benchmark --help
redis-cli INFO server
```

Flag lists, percentile formatting, TLS/Cluster support, and statistic output can vary across Redis releases or distributions. Any example command in this lesson must be verified against `redis-benchmark --help` **on the exact machine running the test**, rather than inferred from the Java client version.

## 2. How to Read a Basic redis-benchmark Command Line

Example testing `SET` and `GET` on an isolated local Redis:

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t set,get -n 50000 -c 16 -P 1 -d 128
```

| Component | Meaning |
| --- | --- |
| `-h 127.0.0.1` | Target Redis host |
| `-p 16379` | Target Redis port |
| `-t set,get` | Select built-in tests for SET and GET |
| `-n 50000` | Total target requests **for each test** |
| `-c 16` | Number of concurrent connections/clients created by the benchmark |
| `-P 1` | Pipeline depth of one command, close to unpipelined request–response |
| `-d 128` | Sample data payload size in bytes, for tests using that parameter |

The command generates **real read/write load** on the target Redis. Only run against a lab environment or authorized endpoint; do not treat `redis-benchmark` as a safe read-only observation command.

### 2.1. Why -n Is Not Seconds

`-n 50000` specifies **request count**, not a 50,000 ms run duration. Completion time depends on server, network, concurrency, and pipelining.

When using `-t set,get`, the tool may run each test separately, each with its target request count. Do not assume the combined total across both tests is still 50,000 operations.

### 2.2. Why -c Differs from -P

`-c` controls **how many client connections generate load simultaneously**. `-P` controls **how many commands can be pipelined on one connection** before waiting for replies.

```text
-c 16 -P 1:
  16 connections, each connection up to ~1 outstanding request

-c 16 -P 8:
  16 connections, each connection can pipeline multiple commands
```

These two tests **do not share the same load model**. Comparing RPS while ignoring `-P` can be deeply misleading.

## 3. Important Options and Usage Pitfalls

| Option | Effect | Interpretation pitfall |
| --- | --- | --- |
| `-n N` | Number of requests in a test | Too small N makes results depend on warmup |
| `-c N` | Number of parallel client connections | Does not mean N Java threads or N real users |
| `-P N` | Pipeline depth | Higher RPS, but the request/response pattern has changed |
| `-d N` | Data payload size for applicable tests | Does not reflect large JSON/List/Stream payloads in your system |
| `-r N` | Random key range per test/custom command mechanism | Does not automatically create production-like key skew |
| `-t set,get` | Filter built-in tests | Does not represent the full command mix |
| `-q` | Print brief summary | Easily hides latency distribution and context |
| `--csv` | Export CSV if supported by version | Formatting only, does not create representativeness |
| `-k 1` / `-k 0` | Keep/do not keep connections alive per tool support | Alters connection setup, handshake, and TLS costs |
| `--threads N` | Use additional threads where supported | Generator thread count differs from connection count |
| `--cluster` | Redis Cluster-aware mode where supported | Must verify command/key-slot distribution and client routing |

**Rule:** record the **exact full command** plus tool/server versions in reports. Never save only a screenshot of the throughput line.

### 3.1. When to Use -q?

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t get -n 50000 -c 16 -P 1 -q
```

`-q` is handy for a quick throughput check, but **should not be the sole evidence** when evaluating p95/p99 SLOs. Run a measurement with detailed latency output or use a separate latency measurement system before drawing conclusions.

### 3.2. -r and Random Key Distribution

In workloads supporting key randomization, `-r` adjusts the value range the tool can use to substitute the random portion of key names. With custom commands, the `__rand_int__` placeholder string is commonly paired with `-r`:

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 50000 -c 16 -P 1 -r 100000 \
  SET perf:003:object:__rand_int__ payload
```

In this example, keys in the range can be picked repeatedly. **50,000 SETs do not automatically create 50,000 unique keys**; random draws collide. Furthermore, uniform randomness does not resemble hot-key/skew patterns of real traffic.

### 3.3. Never Leak Credentials in Benchmark Reports

If Redis requires ACL/TLS, use configuration methods supported by the Redis client and platform. Never write real passwords into Markdown, terminal screenshots, shell history, shared CI logs, or command-line arguments visible in process lists. Also do not disable TLS just to produce a pretty RPS number and present it as capacity for TLS-enabled production.

## 4. What Is Requests Per Second?

Throughput is commonly reported as **requests per second (RPS)** or operations/second:

\[
\text{Throughput (ops/s)}
=
\frac{\text{completed operations in the measurement window}}
{\text{measurement duration (seconds)}}
\]

**Hypothetical mathematical example, not measured Redis data**: completing 100,000 operations in 2 seconds corresponds to an average of 50,000 ops/s.

Yet this number alone does not tell you:

- Whether each operation was `PING`, `GET`, `SET`, or `XADD`?
- A tiny key or a huge Hash?
- How many clients and what pipeline depth?
- How many requests failed, timed out, or redirected?
- Whether p99 latency increased alongside throughput?
- Whether the Redis server still has enough RAM/CPU for other systems?
- Whether the system sustains that throughput for hours or only during a brief burst?

### 4.1. RPS Is Not Business Operations Per Second

A `POST /orders` API might include:

```text
1. HTTP authentication
2. Database SELECT
3. Redis GET for cache/config
4. Database transaction write
5. Redis SET or XADD
6. Publish notification
7. Return JSON HTTP response
```

Thus **one HTTP request may correspond to many Redis commands or none at all**. A standalone `GET` benchmark does not measure DB transactions, ORM, ingress TLS, JSON serialization, or error handling.

### 4.2. Benchmarks Do Not Always Reach Maximum Server Speed

Observed RPS is the result of **both the load-generating client and the server**, including the network. If the client machine only uses a small CPU, cannot open enough connections, or is throughput-limited, saturation may happen on the load generator **before the Redis server hits its true limit**.

## 5. Average Latency and Tail Latency

**Latency** is the duration a request takes from the chosen start point to completion. Common statistics:

| Metric | Meaning | What is easily missed |
| --- | --- | --- |
| Mean/average | Average response time | A few very slow requests can be hidden by many fast ones |
| Median/p50 | 50% of requests do not exceed this level | Does not reflect the experience of slow requests |
| p95 | 95% of requests do not exceed this level | The remaining 5% can affect a large service |
| p99 | 99% of requests do not exceed this level | A 1% tail is severe at high QPS |
| Max | Slowest observed sample | Sensitive to sample count, random events, and duration |

**Illustrative distribution example, not measured data**:

```text
10,000 requests:
  9,500 requests finish <= 1 ms
    400 requests finish between 1 and 10 ms
    100 requests finish between 10 and 100 ms
```

Median can look great while the 1% tail suffers high latency. If an app makes 10 sequential Redis calls per request, the probability of hitting at least one tail call can be substantial; **do not** estimate HTTP p99 simply by multiplying Redis p99 by 10.

### 5.1. Identify Where Latency Is Measured

`redis-benchmark` generally reflects time seen from the benchmark tool's perspective, **not equivalent to**:

- Pure internal Redis server processing time.
- Java HTTP API latency.
- Lettuce/Jedis connection pool wait time.
- DB query time on Redis cache miss.
- Business transaction commit time.

In production apps, measure **client-side Redis command latency** and **application end-to-end latency** separately.

### 5.2. p99 Must Be Accompanied by Duration and Sample Count

With 100 requests, p99 is easily skewed by one observation. With millions of requests across multiple runs, numbers stabilize, but you must still examine workload shifts and time correlation.

Do not report "p99 = 1 ms" from a tiny benchmark without stating load level, error checks, and repeated runs.

## 6. Relationship Between Concurrency, Latency, and Throughput

In a stable system, Little's Law gives intuition:

\[
L \approx \lambda W
\]

Where `L` is work items in the system, `λ` is average completion rate, and `W` is average residence time in the system, under appropriate measurement conditions.

In a closed request–response workload with multiple clients, increasing `-c` can keep the server busier instead of waiting on RTT between requests. However, increasing concurrency **does not automatically make one Redis primary's CPU faster**:

```text
Low concurrency:
    server may sit idle while clients wait on network

Moderate concurrency:
    server stays busier, throughput rises

Excessive concurrency:
    queues, context switching, buffers, and contention grow
    throughput stops scaling proportionally
    p95/p99 can degrade
```

### 6.1. The Throughput–Latency Curve Matters More Than One Point

Instead of one `-c 50` run, test multiple load levels under identical conditions:

```text
-c 1, 8, 16, 32, 64, 128
```

For each level, record throughput, p50/p95/p99, errors, CPU, network, RSS, and client utilization. The useful operating point is where latency stays within SLO and the server retains **headroom**, not necessarily where RPS peaks.

### 6.2. Do Not Apply Little's Law Using p99

`L = λW` relates **average values** in steady state. Substituting `W` with p99 to claim a "guaranteed capacity" is statistically invalid. Use p99 to evaluate tail SLOs, and use separate queueing/capacity models when needed.

## 7. Pipelining: Why Does RPS Surge?

Without pipelining, a client typically sends a command and waits for the reply before sending the next on a connection. Each round incurs network RTT.

With Redis pipelining, the client **sends multiple consecutive commands without waiting for each reply**. Redis processes them sequentially on the connection, cutting round trips and improving network efficiency.

```mermaid
sequenceDiagram
    participant C as Benchmark client
    participant R as Redis
    Note over C,R: P = 1
    C->>R: GET key1
    R-->>C: reply1
    C->>R: GET key2
    R-->>C: reply2
    Note over C,R: P = 4
    C->>R: GET key3
    C->>R: GET key4
    C->>R: GET key5
    C->>R: GET key6
    R-->>C: reply3
    R-->>C: reply4
    R-->>C: reply5
    R-->>C: reply6
```

### 7.1. Two Commands Generating Different Load

```bash
# Low-pipelining model.
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t get -n 100000 -c 32 -P 1

# Model allowing deeper pipelining.
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t get -n 100000 -c 32 -P 16
```

The second test **may** reach higher RPS by cutting RTT wait time, but it does not prove a Java API issuing only one `GET` per request will reach similar RPS.

### 7.2. A Pipeline Is Not an Atomic Transaction

```text
SET k1 v1
SET k2 v2
INCR counter
```

Sending three commands via pipeline **does not** automatically create a `MULTI`/`EXEC` transaction. If the second command returns `WRONGTYPE` or OOM, the other two may still execute in order. Dropping the connection before replies arrive leaves some commands with an **UNKNOWN outcome**.

### 7.3. Risks of Overly Deep Pipelining

- Output buffers grow as unconsumed replies accumulate.
- Completion latency of a single batch can be high despite high throughput.
- The blast radius of commands with unknown outcomes grows on disconnect.
- Both server and JVM hold more in-flight payload/bytes.
- Redis Cluster must handle routing and responses across multiple primaries.

Thus `-P 64` is not inherently better than `-P 8` for every workload. Measure tail latency, memory/buffers, and per-command error handling.

## 8. Keep-Alive, TLS, and Connection Lifecycle

Benchmarks typically reuse long-lived Redis connections. If a Java application opens a new TCP/TLS connection per request, `redis-benchmark` numbers with keep-alive omit real setup costs.

### 8.1. Connection Reuse

```bash
# Example when the redis-benchmark version supports -k.
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t ping -n 30000 -c 16 -k 1
```

Comparing against non-reused connections where supported in a lab reveals how heavy connection setup overhead can be, especially with TLS.

### 8.2. TLS Can Change the CPU Equation

When production uses TLS, benchmarks should use matching TLS/certificates/authentication. Handshakes, encryption, record sizes, crypto CPU, and proxy/load balancer hops can all change results.

**Do not report a plaintext localhost measurement as the capacity of production Redis over TLS and multiple network hops.**

### 8.3. Connection Pools in Java

Lettuce can multiplex commands over one connection in many cases, whereas Jedis/other client abstractions may pool differently. Pool sizing, event-loop threads, bounded in-flight requests, and retries all influence throughput.

Do not equate `-c 100` to Java having 100 HTTP threads or 100 Redis TCP connections: I/O architectures can differ drastically.

## 9. Payload Size and Data Structures

A `SET` with a 3-byte payload is not equivalent to `SET` of a 32 KiB JSON, `HGETALL` of a 1,000-field Hash, or `ZRANGE` returning 10,000 members.

### 9.1. Testing Value Sizes

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t set,get -n 50000 -c 32 -P 1 -d 64

redis-benchmark -h 127.0.0.1 -p 16379 \
  -t set,get -n 50000 -c 32 -P 1 -d 4096
```

Hold other factors equal and measure throughput/latency/network bytes. Built-in tests may handle payloads/GETs differently across versions; verify the actual commands/objects used rather than blindly relying on `-d`.

### 9.2. Testing Business-Like Custom Commands

Suppose a Redis String key has been prepared:

```bash
redis-cli -p 16379 SET perf:003:hot "cached-value"

redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 50000 -c 32 -P 1 GET perf:003:hot
```

This measures a **hot GET on one fixed key**. It can help find an upper bound for one access pattern, but does not represent a system with millions of keys, varying hit/miss ratios, and uneven payload sizes.

For Hash/Sorted Set/Streams, run custom commands against seeded data/keys. For instance, `HGETALL` on a small Hash **fundamentally differs** from `ZRANGE` returning a large slice. Do not equate all Redis commands with a simple O(1) `GET`.

### 9.3. Command Complexity Matters

| Command/group | Primary workload drivers |
| --- | --- |
| Small String `GET` | Key lookup, reply size, network |
| `HGET` | Hash field lookup and Hash encoding |
| `HGETALL` | Number of fields/values returned |
| `SMEMBERS` | Set size and reply |
| `ZRANGE` | Returned member count and query mode |
| `LRANGE` | Length of slice returned |
| `XADD` | Stream storage, indexing, trimming, and persistence |
| `XREADGROUP` | Consumer group/pending state, blocking, and workload |
| Lua/Functions | Logic, command count, key count, and server hold time |

A synthetic benchmark should mirror **the real commands and reply sizes**, not just default test outputs.

## 10. Small Keyspaces and Hot Keys Make Benchmarks Look Unusually Fast

Repeated GETs on a single key behave very differently from GETs spread across a large keyspace:

```text
Case A: GET perf:003:hot
        1 key, ~100% hit, tiny working set

Case B: GET user:{userId}:profile
        5,000,000 keys, varying payloads, fluctuating hit/miss
```

Case B also involves network, serialization, expiry, eviction, and DB access on misses. Therefore, Case A results **do not speak for** Case B.

### 10.1. Uniform Random vs. Zipfian

Many production workloads follow a **Zipfian** distribution: a few very hot keys and many rarely accessed keys. Uniform `-r` randomness creates a different pattern, altering LFU/LRU behavior, hot slots, and hit rates.

To benchmark representatively, learners can build a load generator driven by anonymized production key/payload histograms instead of forcing `redis-benchmark` to fake a distribution it lacks.

### 10.2. Random GETs May Mostly Measure Cache Misses

If only 20,000 random keys are loaded across a 200,000-key range and random GETs span the full range, many GETs return `nil`. A `GET` returning nil has different reply size and timing than a `GET` returning real JSON. Never call that a "100% cache hit" benchmark.

**Always document the dataset hit ratio before comparing policies or clients.**

## 11. Datasets Must Be Prepared Intentionally

A credible benchmark generally involves:

1. **Seeding data** to build the desired working set.
2. **Warming up** the system, especially JIT/connection pools/client caches in end-to-end tests.
3. **Stabilizing state**: Redis memory usage, replica sync, and background jobs.
4. **Measuring an isolated window** with suitable request counts and duration.
5. **Capturing before/after counters** instead of reading cumulative totals since server startup.
6. **Resetting the initial dataset** before testing a different policy/configuration.

### 11.1. Read-Only Benchmarks Are Not Automatically Impact-Free

GET increments counters, updates recency/frequency metadata used by LRU/LFU, and consumes CPU/network. Millions of GETs can **alter cache heat**, affecting future evictions.

`redis-benchmark` can create disruptive load on shared systems even when running only GETs. Never benchmark production during peak hours without an approved operational plan.

### 11.2. Write Benchmarks Mutate the Dataset

SET with new keys can:

- Increase `used_memory` and RSS.
- Trigger eviction if `maxmemory` is reached.
- Grow AOF and trigger RDB/AOF rewrites.
- Increase replication backlog/lag.
- Change hit/miss rates of subsequent GET tests.

Thus running SET then GET **in one benchmark pass** does not guarantee GET sees production-like data or the same state as a previous run.

## 12. How TTL, Eviction, and Cache Misses Skew Results

`maxmemory-policy` strongly shapes benchmark metrics when the working set exceeds dataset RAM:

| Case | Observable effect |
| --- | --- |
| `allkeys-lru` | SETs evict older keys, GET misses rise, backend DB load rises |
| `allkeys-lfu` | Hot keys may stay cached better on matching workloads, without absolute guarantees |
| `volatile-lru` | Only keys with TTL are eligible; non-TTL keys occupying RAM can cause write OOMs |
| `noeviction` | Writes needing memory return OOM; GETs may still run |
| Short TTL | Expiration-driven cache misses rise during the run |

### 12.1. Never Report RPS Alone When Errors Occur

A run achieving high RPS while 10% of writes fail with OOM **is not equivalent** to a lower-RPS run with 100% successful writes. Report:

```text
offered requests/s
completed-success requests/s
errors/s and error breakdown
timeouts/s
latency distribution for both successful and failed requests
cache hit/miss if testing a cache workload
```

Do not strip failed requests and report only success latencies to claim the system meets SLOs.

## 13. RDB/AOF and Replication Change Results

A Redis lab with persistence disabled can show pristine latency. Production Redis with AOF enabled, snapshots, and replication has different I/O and network load.

### 13.1. AOF

With AOF:

- Writes incur append costs and the `appendfsync` policy.
- `always`, `everysec`, and `no` trade off durability vs. I/O cost.
- `BGREWRITEAOF` consumes CPU, I/O, and copy-on-write memory.
- Latency can show periodic spikes rather than staying flat.

Never assume "AOF everysec loses strictly 1 second of data" or "disabling AOF in benchmarks still represents AOF-enabled production".

### 13.2. RDB

`BGSAVE` triggers fork and copy-on-write, impacting RSS and tail latency. A test run that happens to avoid snapshots misses persistence-induced latency spikes.

### 13.3. Replication

A primary with two replicas must stream replication updates; weak networks or slow replicas cause lag or buffer growth. Benchmarking a standalone primary misses:

- Replication network overhead.
- Online/full-sync replica states.
- Performance when `WAIT` or `WAITAOF` is used.
- Whether data survives failover.

### 13.4. Do Not Confuse Throughput with Durability

`redis-benchmark` does not prove a `SET` was fsynced or replicated to every node. RPS/p99 and RPO/RTO are **different categories of evidence**; test durability/failover with dedicated scenarios and data reconciliation.

## 14. Redis Cluster: Benchmark the Right Slots and Topology

Redis Cluster divides 16,384 slots across primaries. A Cluster-aware Redis client routes commands by key slot; however, if a benchmark repeats a single key, the entire run hits **one primary only**.

```mermaid
flowchart TD
    C["Benchmark generator"] --> K{"Key distribution"}
    K -->|"Single key or same hash tag"| A["Primary A hot"]
    K -->|"Distributed across many slots"| B["Primary A/B/C by slot owners"]
    A --> MA["Metrics mostly reflect one primary"]
    B --> MB["Metrics can reflect multiple primaries"]
```

### 14.1. Cluster-Aware Mode Must Be Verified

Some `redis-benchmark` versions support `--cluster`. Before using:

```bash
redis-benchmark --help
```

If supported, test on a **lab Cluster** with a wide random keyspace, inspect key/request distribution across slots, and check per-primary stats. Never assume adding `--cluster` automatically balances workloads perfectly or makes every multi-key command valid.

### 14.2. Hot Hash Tags

```text
user:{tenant42}:cache:1
user:{tenant42}:cache:2
user:{tenant42}:cache:3
```

All these keys share the `{tenant42}` hash tag and therefore map to the same slot. A benchmark touching millions of keys under one hash tag still loads only **one shard**, not the whole cluster.

### 14.3. Multi-Key Commands and CROSSSLOT

`MGET`, `MSET`, transactions, and multi-key Lua/Functions often require keys to share a slot. Cross-slot benchmarks may trigger `CROSSSLOT` errors instead of measuring valid command performance; never count error RPS as business throughput.

### 14.4. Resharding and Failover

When slot ownership moves, clients can receive `MOVED`/`ASK`/`TRYAGAIN`. Benchmarking a healthy, static cluster misses:

- Topology refresh.
- Retries and UNKNOWN request outcomes on disconnect.
- Client reconnect times.
- Potential loss of unreplicated writes.

To evaluate availability, run dedicated chaos/failover tests in staging—never run `CLUSTER FAILOVER` or `CLUSTER RESET` in production just to test.

## 15. Do Not Benchmark Redis Lua and Business Transactions with GET

A Lua script checking inventory, updating a counter, and writing an idempotency marker uses different CPU and memory than a simple `SET`.

```lua
-- Illustrative script within one hash slot:
-- KEYS[1]: stock:{tenant42:sku9}
-- ARGV[1]: quantity
local stock = tonumber(redis.call('GET', KEYS[1]) or '0')
local quantity = tonumber(ARGV[1])
if not stock or not quantity or quantity < 1 then
    return redis.error_reply('ERR invalid input')
end
if stock < quantity then
    return 0
end
redis.call('DECRBY', KEYS[1], quantity)
return 1
```

Meaningful script benchmarks require seeding realistic stock, SKU distributions, in-stock/out-of-stock ratios, and contention—not firing a million scripts at one key with low initial stock (after a few requests it only executes the fast "out of stock" branch).

**Note:** Redis Lua on Cluster requires declaring `KEYS`/`ARGV` properly, keeping keys in the same slot, and proper client routing. Atomic script execution on one node **does not guarantee** durability across all failovers.

## 16. Closed-Loop Load Tests and Coordinated Omission Bias

Many classic benchmark tools operate **closed-loop**: a client issues a request, waits for progress or a reply, and only then sends the next request. When Redis suddenly stalls, the load generator also slows down, causing **offered load to drop right while the server is congested**.

```text
Target load: 10,000 requests/s continuously

Server stalls for 2 seconds:
  closed-loop generator slows down sending requests
  -> fewer requests actually sent during the 2-second stall
  -> latency stats can miss the queueing wait
     that users under an independent arrival load would suffer
```

This bias is widely discussed as **coordinated omission**. Its severity depends on how the tool schedules requests and records latency—not every `redis-benchmark` run errs by the exact same margin.

### 16.1. Open-Loop Answers a Different Question

An **open-loop / constant arrival rate** load generator attempts to dispatch requests on schedule regardless of completion time. When the server falls behind, backlogs and wait times become clearly visible.

To know whether an app meets SLOs at a given arrival rate, use an appropriate load tool/methodology that measures **time from scheduled request start to completion**, failed-to-start requests, and client-side queueing.

### 16.2. Given This Limit, What Is redis-benchmark Good For?

`redis-benchmark` is very useful for:

- Relative comparisons of Redis configs under matching workloads.
- Testing impacts of pipelining/concurrency/payload size.
- Finding coarse CPU, network, and buffer bottlenecks.
- Exploring simple individual commands.

However, **it should not be used alone** to guarantee API tail latency under production arrival rates and burst distributions.

## 17. Be Careful Reading p99 in Pipelined Benchmarks

When pipelining multiple commands, **send timestamps** and **reply timestamps** are tracked according to how the tool manages in-flight requests. Latency figures no longer directly match a Java request sending a command and waiting for its own reply.

### 17.1. Questions to Ask

- Does the tool report latency per command or per batch?
- Is time spent waiting in the client queue included?
- Were concurrency and pipeline depth held identical between two runs?
- Are reconnects/handshakes included?
- Were incomplete or failed requests excluded from the report?

If you do not know how your tool version handles these details, avoid stating "production Redis p99 is X ms" from benchmark output.

### 17.2. p99 at Peak Load Differs Sharply from Normal Load

Near saturation, tiny increases in arrival rate or drops in CPU quota trigger steep queueing delays. Capacity reports should identify **the load point where p99 still satisfies the SLO**, rather than taking the highest RPS after p99 has exploded.

## 18. Localhost Benchmarks Differ from Real Network Benchmarks

A local test:

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t get -n 50000 -c 32 -P 1
```

can skip:

- Network RTT across availability zones.
- NAT, proxies, service meshes, TLS termination.
- Packet loss, jitter, MTU, bandwidth caps.
- Container networking and CNI.
- Subnet/firewall policies.

### 18.1. Do Not Co-Locate Benchmark and Server on the Same CPU and Misread Results

When Redis and the load generator run on the same laptop, they compete for CPU. Another machine over a good LAN drives different load; a host across multiple network zones with high RTT yields yet another result.

Measure at least three layers:

1. Client and Redis on the same host (microbenchmark).
2. Client along the application's actual network path (realistic command benchmark).
3. End-to-end load through the Java service/API.

These three layers answer **three different questions**. Do not expect them to yield the exact same number.

## 19. Observing Redis During Benchmarks with INFO

Watching only the benchmark console is not enough. Collect server stats **before, during, and after** the test using authorized monitoring access.

```bash
redis-cli -p 16379 INFO stats
redis-cli -p 16379 INFO commandstats
redis-cli -p 16379 INFO cpu
redis-cli -p 16379 INFO memory
redis-cli -p 16379 INFO clients
redis-cli -p 16379 INFO persistence
redis-cli -p 16379 INFO replication
```

| Source | Primary question |
| --- | --- |
| `INFO stats` | Commands processed, hits/misses, expired/evicted keys, counters |
| `INFO commandstats` | Which commands consume processing time per Redis stats? |
| `INFO cpu` | How do Redis user/system CPU change? |
| `INFO memory` | What are `used_memory`, RSS, buffers, and fragmentation? |
| `INFO clients` | Are connection counts, blocked clients, or client buffers growing? |
| `INFO persistence` | Did RDB/AOF/rewrite/fsync interfere during the test? |
| `INFO replication` | Are replicas keeping up, and how are backlog/lag and link status? |

### 19.1. Read Deltas Instead of Cumulative Counters

For example, `total_commands_processed` and `evicted_keys` are cumulative process counters. To find how many evictions happened during a 60-second benchmark:

```text
evictions_in_window =
    evicted_keys_after - evicted_keys_before
```

If Redis restarted between snapshots, counters reset: negative or anomalous deltas must be handled per process lifecycle rather than subtracted blindly.

### 19.2. Server Command Time vs. Client Latency

`INFO commandstats` reflects **server-side** command execution statistics as accounted by Redis. It does not automatically include network RTT, Java connection pool waits, payload serialization, or application callbacks.

If `commandstats` shows low average command duration while benchmark latency is high, investigate network, client, queueing, and response sizes before blaming Redis commands.

## 20. SLOWLOG, LATENCY, and Observability Caveats

Useful diagnostic commands in authorized environments:

```bash
redis-cli -p 16379 SLOWLOG GET 10
redis-cli -p 16379 LATENCY DOCTOR
redis-cli -p 16379 CONFIG GET latency-monitor-threshold
```

### 20.1. SLOWLOG Does Not Measure End-to-End Requests

`SLOWLOG` records commands whose execution time on Redis exceeds the configured threshold. It generally excludes full network RTT and client queue waiting.

No `GET` entries in SLOWLOG **does not prove** users lack high p99. Bottlenecks can sit outside Redis command execution.

### 20.2. LATENCY DOCTOR Depends on Configuration

`LATENCY DOCTOR` summarizes latency monitor events captured by Redis when configured. If monitoring is off or the threshold misses events, empty/sparse output **does not prove** there were no spikes.

Do not enable heavy logging/monitoring in production without evaluating overhead.

### 20.3. Do Not Use MONITOR as a Default Benchmark Tool

`MONITOR` can generate massive data volume, consume CPU/network, and expose sensitive payloads. Never leave `MONITOR` running in production just to inspect commands during a high-load benchmark.

## 21. Measuring Java Latency: From Redis Command to HTTP Request

Java/Spring Data Redis applications add several layers:

```mermaid
flowchart LR
    H["HTTP request"] --> J["Java thread/event loop"]
    J --> SER["Serialization + validation"]
    SER --> POOL["Lettuce/Jedis connection/queue"]
    POOL --> NET["Network/TLS"]
    NET --> R["Redis command"]
    R --> NET
    NET --> DEC["Decode response"]
    DEC --> DB["DB fallback on cache miss"]
    DB --> RESP["Business processing + HTTP response"]
```

A `redis-benchmark` run close to the Redis command excludes all of those layers. An API sustaining 2,000 RPS can easily run on a Redis instance that reaches 100,000 GET/s in a microbenchmark; **there is no contradiction**.

### 21.1. Break Down Java Metrics

Measure separately:

- HTTP request rate, error rate, p50/p95/p99.
- Redis command rate/latency per `GET`, `SET`, `HGET`, `XADD`, etc.
- Redis connection acquisition/wait, reconnects, timeouts.
- Serialization/deserialization time and payload bytes.
- Cache hit/miss, fallback DB QPS/latency.
- JVM CPU, GC pauses, threads, in-flight operations.
- Business transaction success/rollback and idempotency/retries.

### 21.2. Java Example Measuring a Simple GET

```java
import java.util.Optional;
import java.util.concurrent.TimeUnit;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class RedisReadProbe {
    private final StringRedisTemplate redis;

    public RedisReadProbe(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public Optional<String> readOnce(String key) {
        long started = System.nanoTime();
        try {
            return Optional.ofNullable(
                redis.opsForValue().get(key)
            );
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            long elapsedMicros =
                TimeUnit.NANOSECONDS.toMicros(elapsedNanos);
            // Illustrative: emit histogram metric per command.
            // Avoid logging every request or using PII keys as labels.
            recordRedisGetLatencyMicros(elapsedMicros);
        }
    }

    private void recordRedisGetLatencyMicros(long micros) {
        // Integrate Micrometer/OpenTelemetry in real apps.
    }
}
```

**Limitations:** this snippet only illustrates where to place call start/end timing. It captures many client-side costs without separating internal phases, lacks specific error classification, has no real histogram, and does not replace load testing. In production, never use raw Redis keys as metric labels due to **cardinality explosion** and data leakage risks.

### 21.3. Do Not Use System.currentTimeMillis for Very Short Requests

`System.nanoTime()` is better suited for measuring **elapsed duration** within a JVM. Never subtract absolute wall-clock timestamps across two machines in a latency test unless clocks are synchronized and tooling is explicitly built for it.

## 22. Why Multiple Benchmark Runs Are Needed for Trustworthy Results

A single run might accidentally execute when:

- Redis just finished loading a dataset.
- Host CPU had temporary turbo boost.
- The Docker container had not yet hit throttling.
- AOF rewrite had not triggered yet.
- Network traffic was unusually quiet.
- JVM load generator had cold JIT vs. warm JIT.
- OS page cache was in a different state.

### 22.1. Repeated Run Procedure

1. Record versions, hardware, CPU quotas, cgroups, topology, and persistence settings.
2. Prepare equivalent datasets before each configuration.
3. Warm up properly and exclude warmup from main metrics if required by methodology.
4. Run multiple independent iterations long enough to reveal variance.
5. Report median across runs, range/variance, and p95/p99 of each run.
6. Flag all special events (fork, failover, CPU throttling, OOM, packet loss).
7. Re-test under peak traffic shapes or production-like resource limits.

### 22.2. Do Not Cherry-Pick the Best Run

```text
Run 1: normal
Run 2: CPU throttling
Run 3: AOF rewrite
Run 4: normal
Run 5: packet loss
```

Picking only Run 4 because it had the highest RPS hides the exact issues production will face. Report **the distribution across multiple runs and the conditions that produced outliers**.

## 23. Fairness When Comparing Two Configurations

In A/B evaluations, **change only one key variable**, or explicitly document experimental design when multiple changes are unavoidable.

For example, comparing `-P 1` with `-P 8` must keep constant:

- Same Redis/tool/client versions.
- Same keyspace, payload, read/write ratio.
- Same `-c`, `-n`, or matching measurement window.
- Same network path, TLS, CPU quota.
- Same AOF/RDB/replication state.
- Same Redis maxmemory/eviction and baseline.

### 23.1. Pipelining Changes the Workload, So It Is Not Strictly Apples-to-Apples

Keeping everything else equal evaluates **the effect of pipeline depth**. Yet those are still **two workloads with different in-flight patterns**. Results answer "how does throughput shift when pipelining increases", not "system B is faster than A under the app's existing usage" if app B does not pipeline.

### 23.2. Test Order Bias

If you run `allkeys-lru` first and switch to `allkeys-lfu` on the same warmed dataset, the second run inherits altered keyspace/counters. Reset/seed and warm up using the same protocol, or randomize/alternate run order to reduce ordering bias.

## 24. Isolated Lab: Local Redis with Resource Limits

This section is a **learner practice guide**, not a requirement to run Docker/Gradle/Python or create files in the authoring workspace. Run only on an authorized lab machine and ensure container names/ports do not collide with environments serving important data.

### 24.1. Start the Lab Redis

```bash
docker run -d --name redis-perf-003 \
  --cpus 2 --memory 512m \
  -p 127.0.0.1:16379:6379 \
  redis:7.4 redis-server \
    --save "" \
    --appendonly no \
    --maxmemory 256mb \
    --maxmemory-policy allkeys-lru
```

`redis:7.4` is just an example Redis 7.x lab image, not a claim that it is the latest release. The lab disables RDB/AOF, has no replication, and sets `maxmemory 256mb` inside a 512 MiB container to reduce out-of-memory risks under light load. **These headroom figures are not production recommendations.**

Verify:

```bash
redis-cli -p 16379 PING
redis-cli -p 16379 INFO memory
redis-cli -p 16379 INFO stats
redis-benchmark --help
```

### 24.2. Baseline: GET and SET with Low Pipelining

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -t set,get -n 50000 -c 16 -P 1 -d 128
```

Record throughput, latency, errors, and Redis CPU/memory. The `SET` test modifies data and can affect subsequent `GET`s; avoid drawing hit-ratio conclusions without inspecting the dataset.

### 24.3. Hot GET Benchmark

```bash
redis-cli -p 16379 SET perf:003:hot "cached-value"

redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 100000 -c 16 -P 1 GET perf:003:hot
```

Repeat with `-c 1`, `-c 32`, `-c 64`; keep payload, key, and pipeline constant. Record RPS/p99 trends and server CPU. This is a **hot-key benchmark**, not a diverse-keyspace benchmark.

### 24.4. Measure Pipelining Impact

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 100000 -c 32 -P 1 GET perf:003:hot

redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 100000 -c 32 -P 8 GET perf:003:hot

redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 100000 -c 32 -P 32 GET perf:003:hot
```

The goal is observing **how pipelining alters in-flight workload**, throughput, and tail latency. Do not force a one-sided conclusion that `-P 32` must be fastest: it can introduce buffer overhead or variance if the bottleneck is already saturated.

### 24.5. Measure Random Keys

```bash
redis-benchmark -h 127.0.0.1 -p 16379 \
  -n 100000 -c 32 -P 1 -r 100000 \
  SET perf:003:random:__rand_int__ value
```

Also inspect `INFO memory`, `INFO stats`, and key counts if needed. Repeated SETs may overwrite existing keys due to random collisions; **do not** assume 100,000 unique keys exist.

To test GET on random keys, you must know the actually seeded key range, access distribution, and miss rate. Never compare 100%-hit `GET perf:003:hot` against miss-heavy `GET random` and conclude cache policy A is slower.

### 24.6. Observe Server Before/After

```bash
redis-cli -p 16379 INFO commandstats
redis-cli -p 16379 INFO cpu
redis-cli -p 16379 INFO memory
redis-cli -p 16379 INFO stats
redis-cli -p 16379 SLOWLOG GET 10
```

Record counter **deltas** over the window and note any server restarts. Specifically, do not use `used_memory_peak` from an earlier run to evaluate a new test without accounting for process lifetime.

### 24.7. Clean Up Lab

```bash
docker stop redis-perf-003
docker rm redis-perf-003
```

Only stop/remove **lab containers you own**. Never run `FLUSHALL`/`FLUSHDB` or alter production Redis policies to "reset" a dataset for benchmarking.

## 25. Template for a Proper Benchmark Report

Do not just write:

```text
Redis: 300,000 RPS
```

A report can follow this structure:

| Category | Information to record |
| --- | --- |
| System | Redis version, standalone/Cluster mode, primary count, replicas |
| Environment | CPU/vCPU, quota, RAM/cgroup, network RTT, TLS, client host |
| Configuration | maxmemory, eviction, RDB/AOF, appendfsync, replication |
| Workload | Commands, key distribution, payload sizes, read/write ratio, TTL/hit rate |
| Generator | redis-benchmark version, full command, `-n`, `-c`, `-P`, `-r`, threads |
| Timing | Warmup, measurement duration, run count, timestamps, and events |
| Throughput | Offered/completed-success ops/s, failed ops/s |
| Latency | Mean, p50/p95/p99/max, histogram if available |
| Server | CPU, RSS, used_memory, commandstats, eviction/expiration, replication lag |
| Application | HTTP p99, DB fallback, JVM GC, error rate if applicable |
| Conclusion | Which workloads meet SLO at what load, remaining headroom, what remains untested |

### 25.1. Result Table to Fill After Measurement

| Test | Clients | Pipeline | Successful ops/s | p95 | p99 | Errors/s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hot GET | 16 | 1 | *Measure* | *Measure* | *Measure* | *Measure* |
| Hot GET | 32 | 1 | *Measure* | *Measure* | *Measure* | *Measure* |
| Hot GET | 32 | 8 | *Measure* | *Measure* | *Measure* | *Measure* |
| Random SET | 32 | 1 | *Measure* | *Measure* | *Measure* | *Measure* |

Cells intentionally say **"Measure"**: never invent RPS/p99 values and present them as real measurements from the learner's system.

### 25.2. Sample Responsible Conclusion

> Under Redis 7.x standalone in the lab with 32 connections, pipeline depth 8, GET on one fixed key, and a warmed dataset, the test achieved the throughput and latency shown in the table. Results only represent **small hot GETs in this environment**; they do not include Redis Cluster routing, AOF, replica sync, production TLS, network errors, cache misses, or HTTP/Java business logic. End-to-end load testing is required before setting SLOs.

## 26. Criteria for a Sufficiently "Representative" Benchmark

A representative benchmark does not need to include every conceivable scenario. It should capture **the decisive drivers** of application performance:

1. Accurate command mix, e.g., `GET`/`SET`/`HGETALL`/`XADD` and Lua.
2. Keyspace distribution, hot keys, and hit/miss ratio close to observed workloads.
3. Realistic payload/response sizes (p50/p95/max).
4. TTL/eviction, memory pressure, and warming duration.
5. Redis Cluster slot topology, replica count, AOF/RDB.
6. Network/TLS and Java client connection reuse/pooling.
7. Arrival rate, burst patterns, concurrency, and test duration.
8. Error/retry/fallback paths.
9. HTTP SLOs and Redis command p99, not just max RPS.

### 26.1. Separate Three Types of Tests

| Type | Question | Tool |
| --- | --- | --- |
| **Redis microbenchmark** | How fast does a group of Redis commands run under controlled conditions? | `redis-benchmark` |
| **Component benchmark** | What level do Java client + Redis + serializer/connection pool reach? | Java test harness/instrumentation |
| **End-to-end load test** | Do users/APIs/business workflows meet SLOs with DB, cache, and network? | HTTP/load generator + tracing/metrics |

The three types should **connect through evidence**, not replace one another. If E2E is slower than the microbenchmark, that is a signal to decompose latency—not immediate proof that Redis is "broken".

## 27. Runbook When Benchmarks Are Fast but Production Is Slow

**Step 1 — Identify the metric:** is production slow in Redis command p99, HTTP p99, cache miss rate, or error/timeout rate? Do not confuse RPS with latency.

**Step 2 — Check the workload:** does production have a different payload/keyspace/command ratio than the benchmark? Are there hot keys, large `HGETALL`s, or server-blocking Lua scripts?

**Step 3 — Check network path and client:** does the Redis endpoint traverse TLS/proxies/cross-zone links, is the connection pool exhausted, is an event loop blocked, or are there Java GC pauses?

**Step 4 — Read Redis INFO:** CPU, commandstats, clients, memory, keyspace hits/misses, expired/evicted keys, OOM, persistence/replication.

**Step 5 — Check background activity:** AOF rewrite, RDB snapshot, fork copy-on-write, replica full sync, failover/reshard.

**Step 6 — Compare configurations:** Redis version, maxmemory, eviction policy, pipelines, `-c`, `-P`, keyspace, TTL, and TLS.

**Step 7 — Measure tail latency:** per-minute p95/p99, request failures, and offered load; never rely solely on averages.

**Step 8 — Isolate the bottleneck:** strip one layer of overhead in staging when authorized, e.g., test localhost to estimate RTT, then re-test the real network path.

**Step 9 — Tune safely:** change one variable and run repeated benchmarks with a rollback plan; never tweak production blindly.

**Step 10 — Verify user experience:** after improving a Redis microbenchmark, re-run the API/Java load test and observe DB fallback and cost.

### 27.1. Some Symptoms and Candidate Causes

| Symptom | Likely areas to check |
| --- | --- |
| RPS jumps when `-P` increases | RTT/pipelining dominated the earlier test |
| RPS stalls despite raising `-c` | Server CPU, network, client load generator, or contention saturated |
| Low server CPU yet high latency | Network RTT, pool waits, client throttling, blocked replies |
| Fast Redis GET yet slow HTTP | DB fallback, serialization, authentication, downstream services |
| Periodic p99 spikes | RDB/AOF, GC, host scheduling, network interference |
| Cache misses rise alongside DB QPS | TTL/eviction, working set larger than RAM, shifted access distribution |
| One hot primary in Redis Cluster | Hash tags/hot slot, imbalanced routing |
| Frequent `MOVED`/`ASK` | Resharding/failover/stale topology cache |
| SET fails with OOM while RPS looks high | maxmemory-policy/eligible keys; inspect successful ops/s |
| Benchmark varies across runs | Warmup, dataset, CPU quota, background job timing, noise |

## 28. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "redis-benchmark measures Java app performance." | Primarily measures the Redis command path under synthetic load |
| "Highest RPS is the best configuration." | Must evaluate p99, error rate, headroom, and SLOs |
| "-n 100000 runs for 100 seconds." | `-n` is the request count |
| "-c 100 means 100 business transactions." | It is the connection/concurrency level generating load |
| "-P 16 keeps the same workload as -P 1." | Pipelining changes in-flight commands/RTT behavior |
| "A pipeline is an atomic transaction." | No, each command still has its own reply/error |
| "GET on one key equals GET across millions of keys." | Hit distribution, memory/eviction/slots differ |
| "-r creates exactly N unique keys." | Random draws collide; N is not the distinct key count |
| "Using -q is enough to evaluate latency." | Must examine p95/p99 distributions and errors |
| "Average 1 ms means every request is under 1 ms." | Tail latency can still be high |
| "p99 over 100 requests is a reliable SLA." | Sample count and window may be insufficient |
| "RPS of PING equals RPS of XADD." | Commands, payloads, and complexities differ |
| "Local plaintext benchmark represents TLS production." | Lacks crypto/network/proxy overhead |
| "The benchmark client cannot be the bottleneck." | Load generators have CPU, network, and thread limits |
| "10 Redis primaries scale one hot key 10x." | One key/slot is still handled by one primary |
| "--cluster automatically spreads all requests evenly." | Must check key distribution and topology |
| "Benchmarks don't alter data because it's just a test." | SET creates/overwrites keys; GET also updates recency metadata |
| "High RPS even with write OOMs is a good result." | Must measure successful throughput and error rate |
| "High evictions always mean Redis is broken." | For RAM-bounded caches, eviction can be expected behavior |
| "Disabling AOF in tests still measures AOF production accurately." | Changes I/O, durability, and copy-on-write |
| "Empty SLOWLOG means zero latency." | Network/client queueing does not appear in SLOWLOG |
| "Empty LATENCY DOCTOR means p99 is always good." | Monitor may not be configured or no events recorded |
| "One good run proves everything." | Requires warmup, repeated runs, and variance reporting |
| "Every benchmark must increase RPS when concurrency rises." | Can saturate and degrade p99 |
| "No need to report errors if p99 is shown." | Success-only tail does not replace the error budget |
| "WAIT reaching ACK yields higher throughput." | Waiting for replicas can increase latency and alter durability tradeoffs |
| "Throughput benchmarks prove zero data loss." | Persistence/failover must be tested separately |
| "Raising -P makes the Java API faster proportionally." | Must verify Java actually pipelines/batches in production |
| "Increasing timeouts to eliminate errors fixes the server." | May merely mask overload and raise time-to-fail |
| "Numbers from different environments can be compared directly." | Must normalize hardware, workload, network, and config |

## 29. Self-Check Questions and Exercises

1. What does `redis-benchmark` measure, and which Java/Spring Boot API components does it omit?
2. Write a benchmark command for `GET` with 50,000 requests, 16 clients, and pipeline depth 1.
3. How do `-n`, `-c`, and `-P` differ?
4. Why does `-t set,get -n 50000` not mean only 50,000 total Redis commands?
5. What effect do `-d 64` and `-d 4096` help test?
6. Do `-r` and `__rand_int__` guarantee creating that exact number of unique keys?
7. Why does a single-key hot GET test fail to represent a multi-million-key cache system?
8. How is RPS/ops/s calculated? Why must errors be excluded or categorized separately?
9. What aspects do mean, p50, p95, and p99 capture?
10. Why can Redis p99 not be equated directly to HTTP API p99?
11. When does raising `-c` improve throughput? When does it worsen p99?
12. What overhead does pipelining reduce? What memory/in-flight and error-handling risks increase?
13. Why does pipelining not replace `MULTI`/`EXEC`?
14. Explain coordinated omission bias in closed-loop benchmarks.
15. When is a constant-arrival-rate load generator needed instead of a closed benchmark alone?
16. How do Redis command latency and `commandstats` time differ?
17. Why does `redis-cli SLOWLOG GET` not reflect full network RTT?
18. Which issues do `INFO stats`, `INFO cpu`, and `INFO memory` help diagnose?
19. Does a GET benchmark returning mostly nil represent a 99% cache-hit workload?
20. Which workload characteristics must be held constant when comparing `allkeys-lru` and `allkeys-lfu`?
21. Why can RDB snapshots and AOF rewrites cause benchmark results to fluctuate?
22. Is a benchmark with AOF disabled sufficient to infer the speed of production with AOF `always`?
23. Redis Cluster has multiple primaries, yet the benchmark uses a single hash tag: what happens?
24. How should `CROSSSLOT`, `MOVED`, and `ASK` be interpreted differently during measurements?
25. Why does `redis-benchmark --cluster` still require checking per-primary distribution?
26. How does Java Lettuce connection reuse differ from opening a connection per request?
27. Why can TLS, service meshes, and cross-AZ hops raise latency even when Redis CPU is low?
28. When is rising `evicted_keys` acceptable? When is it a symptom of SLO violation?
29. When Redis returns OOM yet total throughput looks high, what extra metrics must the report include?
30. Design an A/B experiment comparing `-P 1` and `-P 8` with all other variables controlled.
31. Build a Java metric setup capturing Redis command histograms and HTTP p99 without using raw Redis keys as labels.
32. For a Redis Stream with consumer groups, why does benchmarking `GET` fail to reveal `XREADGROUP` and pending recovery performance?
33. Design a lab comparing a hot key vs. a random keyspace; specify seeding and hit-ratio tracking.
34. A GET run reaches high RPS while client CPU hits 100% and server stays mostly idle: where is the bottleneck?
35. Define a **capacity point** criterion based on throughput, error budget, p99, and headroom rather than max RPS.
36. Why do multiple runs, warmup, and dataset resets increase conclusion reliability?
37. Build a report containing Redis version, command mix, payload, `-c`, `-P`, p50/p95/p99, errors, and CPU/RSS.
38. Write a runbook for when production is slow despite Redis GET being super fast on a laptop benchmark.
39. Distinguish performance testing from durability/failover testing: what evidence does each require?
40. For a system with Redis cache + DB + Java HTTP API, propose three test layers from microbenchmark to end-to-end.

**Key takeaway:** `redis-benchmark` is a **synthetic load tool at the Redis command level**, not an automatic measurement of an entire Java application. RPS and latency are only meaningful alongside **command mix, `-n`/`-c`/`-P`, payload, keyspace/hit rate, network/TLS, Redis version, persistence, replication, memory/eviction, and errors**. Pipelining increases in-flight commands and can boost throughput, yet **does not** create transactions or guarantee single-request latency. A "blazing fast GET" on localhost/hot key does not represent a multi-shard Cluster, DB-fallback APIs, or workloads enduring AOF/failovers. Read **p95/p99, successful throughput, errors, CPU/RSS, INFO commandstats, and multi-run results**, control warmup/datasets, and pair with **Java component tests + HTTP end-to-end load tests** to validate real SLOs. A benchmark is **evidence under one test condition**, not a performance promise for all operating conditions.
