# Correlating Client, Redis, and OS Metrics

A Java API backed by Redis can report a **p99 of 120 ms** while Redis `SLOWLOG` is nearly empty and Redis CPU looks low. There is no contradiction: client-observed latency includes connection wait, serialization, application queuing, network RTT, Redis server execution, response reading, and deserialization. Conversely, Redis CPU can spike without slowing the API yet if a local cache or pipelining temporarily masks part of the impact.

Reliable Redis performance diagnosis requires **correlating across the same time window and exact target** among three layers: **the client (Java/Lettuce/Jedis/Spring Data Redis)**, **the Redis instance or shard**, and **the OS/container/network infrastructure**. Reading a single chart in isolation invites misdiagnosis—like raising Java timeouts when Redis lacks RAM, or scaling server CPU when the real bottleneck sits in the connection pool.

This lesson belongs to the **Monitoring and Observability** chapter of the Redis module, tying together key design, TTL/eviction, caching, replication, Redis Cluster, Java clients, and performance tuning. The focus is building **verifiable evidence**: measuring with exact definitions, aligning time windows, mapping requests/commands to exact nodes, checking clock skew, ruling out noise, and only then changing configuration.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **end-to-end client latency**, **server execution time**, and **network/queuing time**.
2. Read Redis telemetry via **INFO**, **LATENCY**, **SLOWLOG**, **CLIENT LIST**, and **COMMANDSTATS**.
3. Correlate host/container CPU, RAM/RSS, disk I/O, network throughput, and TCP retransmissions.
4. Compute rates from **delta counters** without confusing cumulative totals with per-minute rates.
5. Compare **p50/p95/p99** validly and avoid invalid arithmetic on percentiles.
6. Attach **node, shard, primary/replica, command, connection, and failover** labels so series never get spliced incorrectly.
7. Distinguish HTTP requests, Redis commands, and cache lookups.
8. Diagnose bottlenecks in connection pools, networks, Redis CPU, large keys, evictions, fork/fsync, or replication.
9. Explain why an **empty SLOWLOG does not prove low end-to-end latency**.
10. Build dashboards and alerts combining user impact with root-cause indicators.
11. Instrument Java/Spring Data Redis without creating high-cardinality labels.
12. Write diagnostic runbooks and repeatable exercises for local/staging Redis.

## 2. Three Layers That Must Be Observed Together

~~~mermaid
flowchart LR
    U["HTTP request / job"] --> J["Java client: pool, queue, serializer"]
    J --> N["TCP/TLS/network"]
    N --> R["Redis server: event loop, commands"]
    R --> S["OS/container: CPU, RAM, disk, NIC"]
    R --> N
    N --> J
    J --> U
~~~

| Layer | Question to Answer | Example Telemetry |
| --- | --- | --- |
| **Java application** | How long do users wait, and where? | API latency, Redis call timers, pool wait, timeouts/retries, in-flight count |
| **Redis** | What is the server executing, under what pressure, with what result? | `INFO`, `commandstats`, `SLOWLOG`, `LATENCY`, `connected_clients`, hits/misses |
| **Operating system** | Is the process starved for resources or capped by network/disk? | Per-core CPU, run queue, RSS/cgroup, disk await, NIC drops/retransmits |
| **Coordination / topology** | Which node handled the operation? Any failover or reshard? | Node ID, role, slot, topology, deployment events |

A single **Redis `instantaneous_ops_per_sec`** chart does not reflect total API throughput. Conversely, API p99 alone cannot tell which Redis command slowed down.

### 2.1. Identify Exact Measurement Targets

A Redis deployment may involve:

- Multiple **Java pods** with separate pools.
- Redis primaries and replicas serving different read workloads.
- Multiple **Cluster shards** with skewed load.
- Managed Redis offering different host telemetry than local Redis.
- Sidecars, proxies, or TLS gateways between the app and Redis.
- Failovers or config changes occurring mid-investigation.

Every sample requires minimal context: **environment, cluster, node, role, availability zone, timestamp, version**, and request path.

### 2.2. Temporal Coincidence Does Not Prove Causation

If p99 rises at the exact moment Redis CPU rises, verify whether those requests actually hit the high-CPU node, whether API latency rose before or after CPU, whether traffic shifted, and whether a deployment just rolled out.

**Correlation suggests a hypothesis; tracing, controlled tests, and independent metrics confirm root cause.**

## 3. Decomposing Latency from the Client Perspective

A Redis call can be approximated as:

\[
T_{\mathrm{client}}\approx
T_{\mathrm{pool}}+
T_{\mathrm{serialization}}+
T_{\mathrm{network\ request}}+
T_{\mathrm{server}}+
T_{\mathrm{network\ response}}+
T_{\mathrm{decode}}+
T_{\mathrm{other}}
\]

This is a **diagnostic model**, not an automatic breakdown emitted by a Redis command. Stages can overlap under event loops, async APIs, or pipelining.

Example Java `GET`:

~~~text
Connection pool wait:         35 ms
Serialization / key build:     2 ms
Network + proxy/TLS:          14 ms
Redis server execution:        0.2 ms
Decode / processing:           1 ms
Other scheduling:              4 ms
Total client-observed:       ~56.2 ms
~~~

Focusing only on server execution (**0.2 ms**) makes it easy to dismiss Redis while the client actually waited over 50 ms elsewhere on the path.

### 3.1. Wrapping RedisTemplate Alone Does Not Separate Stages

~~~java
long start = System.nanoTime();
String value = redis.opsForValue().get(key);
long nanos = System.nanoTime() - start;
~~~

This timer captures multiple client and network stages together. It **does not measure pure Redis `GET` execution time**; finer attribution requires driver metrics, pool wait, network stats, and server telemetry.

### 3.2. API Latency Can Diverge Widely from Redis Latency

An HTTP request may validate a token, call Redis `GET`, miss cache and query SQL, call a downstream service, and serialize JSON. If Redis `GET` takes 2 ms while the database fallback takes 200 ms, high HTTP p99 is not caused by Redis execution.

Conversely, an HTTP handler making 100 sequential 2 ms Redis calls adds ~200 ms of cumulative waiting even though no single command was slow.

### 3.3. Never Subtract Percentiles to Infer Remaining Latency

Invalid:

~~~text
p99(client) = 100 ms
p99(Redis execution) = 5 ms
=> p99(network) = 95 ms
~~~

**Statistically invalid:** the p99 of a sum does not equal the sum of component p99s; percentiles can come from **completely different requests**. To break down components properly, use spans/timelines from the same call or explicitly bounded estimates.

## 4. Choosing a Minimal Metric Set in Java

| Category | Metric / Attribute | Purpose |
| --- | --- | --- |
| End-to-end | HTTP request duration histogram | User impact |
| Redis client | Duration by command/call | Which Redis path is slow |
| Errors | Timeouts, resets, `MOVED`/`ASK`, protocol/auth errors | Classify failures |
| Retries | Retry count and duration | Surfaces pain hidden by eventual successes |
| Connections | Active/idle/pending, acquire wait | Pool health |
| Concurrency | In-flight commands, event-loop queue | Client-side pressure |
| Data | Payload bytes, key group, cache hit/miss | Big values and cache storms |
| Routing | Node, role, AZ, slot group | Shard attribution |
| JVM | GC pauses, heap/off-heap, CPU | Avoid blaming Redis for JVM pauses |

### 4.1. Tag by Command/Key Group, Never by Key

Good labels:

~~~text
command=GET
key_group=profile-cache
result=hit
node_role=primary
~~~

Harmful labels:

~~~text
key=user:549823234:profile
request_id=fa92...
email=person@example.com
~~~

Never put raw keys or user IDs into **metric labels**, as they cause extreme cardinality and data leaks. Keep granular identifiers in access-controlled logs/traces with appropriate sampling.

### 4.2. Separate Redis GET from Database Fallback

Measure at minimum:

1. Redis `GET` duration.
2. SQL/database fallback duration on cache miss.
3. HTTP handler duration.
4. Call counts per branch.

If you instrument only Redis calls, cache misses make Redis look super fast while total request latency stays terrible.

### 4.3. Timeouts Need Context

A Java timeout can stem from pool exhaustion, TCP connect/TLS handshakes, slow Redis replies, packet loss, blocked event loops, failovers, or retries. Never label every timeout generically as **redis_server_slow**.

## 5. Redis INFO: Server-Side Telemetry Source

~~~bash
redis-cli INFO
redis-cli INFO server
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO keyspace
redis-cli INFO latencystats
~~~

Sections and fields vary across Redis versions and managed services. Never assume every server exposes the exact same field set.

### 5.1. Mapping Symptoms to Sections and External Metrics

| Symptom | Redis INFO to Inspect | Non-Redis Telemetry |
| --- | --- | --- |
| `GET` p99 rises | `stats`, `commandstats`, `latencystats`, `clients` | Java timer/pool, RTT, CPU |
| Timeouts rise | `clients`, `stats`, `replication`, `cpu` | TCP retransmits, JVM event loop |
| Cache misses rise | `stats`, `keyspace`, `memory` | App hit/miss, SQL QPS, TTL |
| Redis CPU rises | `cpu`, `commandstats`, `stats` | Host CPU, run queue, traffic |
| High RSS | `memory`, `clients` | cgroup limits, fragmentation |
| Periodic write stalls | `persistence`, `cpu`, `memory` | Disk await/fsync, fork/CoW |
| Stale replicas | `replication`, `stats` | Network, read routing |
| One shard degraded | Per-node `INFO`, Cluster topology | Shard routing/node metrics |

### 5.2. INFO Evolves Across Versions

Parsers must look up **field names**, never fixed line offsets. Missing fields should report **UNKNOWN**, never default silently to `0`.

### 5.3. Permissions and Security

`INFO`, `LATENCY`, and `SLOWLOG` require appropriate Redis/ACL permissions. Never grant broad admin privileges to application accounts just for scraping, and never store credentials in scripts or public logs.

## 6. Counters, Gauges, Histograms, and Units

| Type | Examples | Proper Reading |
| --- | --- | --- |
| **Counter** | `total_commands_processed`, `keyspace_misses`, `evicted_keys` | Compute delta/rate |
| **Gauge** | `connected_clients`, `used_memory`, `master_repl_offset` | Inspect current level/trend |
| **Histogram** | Client duration buckets | Compute percentiles/SLOs over matching windows |

### 6.1. Turning Counters into Rates

\[
r\approx\frac{C(t_2)-C(t_1)}{t_2-t_1}
\]

Example:

~~~text
total_commands_processed at 10:00 = 5,000,000
total_commands_processed at 10:01 = 5,180,000
Delta = 180,000 commands / 60 seconds
=> 3,000 commands/s
~~~

Never misread **5,180,000** as 5 million commands/s.

### 6.2. Counter Resets After Redis Restarts

After a restart, counters reset to 0. Never report negative deltas as negative traffic; flag restarts/role changes and use reset-aware rate functions.

### 6.3. Gauges Must Stay Scoped to Nodes

Summing `used_memory` across both primaries and replicas double-counts the dataset. That total still helps estimate fleet RAM footprint, yet is not the unique dataset size of a Cluster.

### 6.4. Verify Units Before Correlating

- **`aof_current_size`**, **`total_net_input_bytes`**: bytes.
- **`instantaneous_input_kbps`**: kilobytes/s per Redis convention—do not assume kilobits/s.
- **`SLOWLOG` execution duration**: microseconds.
- **`LATENCY` event monitor**: typically milliseconds.
- **Java/Micrometer `Timer`**: depends on API/exporter; Prometheus convention is seconds.
- **100% CPU**: often equals one logical core depending on tool, not the whole host.

## 7. Aligning Timestamps and Windows

~~~text
10:15:00    Java GET p99 starts rising
10:15:02    Redis fork event appears
10:15:04    OS run queue climbs
10:15:06    Disk await jumps
10:15:20    Java timeouts surge
~~~

Always confirm timezones, clock skew, and sampling intervals before inferring causal order.

### 7.1. Clock Synchronization

- Run NTP/chrony or cloud clock synchronization.
- Store timestamps consistently, usually in UTC.
- Ensure logs include explicit timezones and adequate precision.
- Include request/span IDs and accurate timestamps in traces.
- Annotate deployments, failovers, GC pauses, and config changes.

### 7.2. Coarse Scrape Intervals Hide Brief Spikes

A 2-second spike may vanish between 60-second gauge scrapes. `SLOWLOG` and `LATENCY` logs help catch discrete events, though no tool reconstructs every individual request.

Choose scrape intervals sufficient for your SLOs without inflating collection cost unreasonably.

### 7.3. Matching Windows Still Fail If Sample Sets Differ

Java p99 over 100,000 `GET`s cannot be compared directly against aggregate Redis `commandstats` mixing `MGET`, `HGETALL`, and `SET`. Whenever possible, filter by **command, node/shard, and operation** over the same interval.

## 8. One HTTP Request Does Not Equal One Redis Command

Suppose one API handler issues:

~~~text
1 GET session
1 MGET 20 product keys
1 HGETALL user profile
2 SET cache updates
~~~

Redis processes **5 commands**, yet looks up far more than 5 keys. With client-side caching, some requests skip Redis completely.

| Quantity | Measurement Layer | Do Not Equate With |
| --- | --- | --- |
| HTTP RPS | Gateway / Java | Redis ops/s |
| Redis commands/s | `INFO stats` | Key lookups/s |
| Redis keyspace hits/misses | Redis lookup stats | HTTP cache hit ratio |
| Java Redis calls/s | Client code | Server commands/s during retries |
| Socket packets/s | OS | Commands/s |
| Reply bytes/s | Redis / OS | Requests/s |

### 8.1. Pipelining and Batching

Pipelining sends multiple commands without waiting between replies to cut RTT. It does not turn 100 `GET`s into one server command: Redis still executes all 100 commands.

`MGET` is **one command** returning multiple values, raising CPU and reply bytes compared to a single-key `GET`.

### 8.2. Retry Storms

An HTTP request timing out and retrying `GET` three times multiplies Redis attempts. Redis QPS climbs without more users. Track **attempts, retries, success rates, and logical request IDs**.

### 8.3. Cache Misses Lighten Redis While Overloading the Database

Evicted keys let Redis return `nil` almost instantly while SQL fallback gets hammered. Always inspect Redis misses, app cache misses, and DB QPS together.

## 9. Percentiles, Histograms, and SLOs

~~~text
GET p50  = 1.5 ms
GET p95  = 8 ms
GET p99  = 90 ms
GET mean = 4 ms
~~~

A 4 ms mean hides that the slowest 1% of requests are dramatically slower.

### 9.1. p99 Is Not the Slowest Request

Across 10,000 calls, p99 marks roughly the 9,900th fastest sample; roughly 100 requests are slower still.

### 9.2. Small Sample Sizes Make p99 Noisy

If a shard serves 30 calls/minute, p99 nearly equals the maximum outlier. Pick sensible windows and always display **sample counts**.

### 9.3. Redis Server Percentiles Differ from Client Percentiles

Redis `INFO latencystats` and `SLOWLOG` measure inside the server; client histograms measure from Java. Because **measurement boundaries differ**, large gaps are normal rather than a telemetry bug.

### 9.4. Never Average p99 Across Shards

~~~text
Shard A: p99 = 5 ms,   100 calls
Shard B: p99 = 80 ms, 100000 calls
~~~

Averaging two p99 values does not give Cluster-wide p99. Aggregate **histograms or raw samples with matching labels and definitions**; standalone percentiles cannot be combined accurately.

## 10. LATENCY Monitor: Evidence of Server-Stalling Events

Redis includes a **latency monitor** capturing internal stalls exceeding a threshold—such as forks and persistence work depending on version.

~~~bash
redis-cli CONFIG GET latency-monitor-threshold
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR
redis-cli LATENCY HISTORY fork
~~~

### 10.1. latency-monitor-threshold

Configured in **milliseconds**. **`0`** disables the classic event monitor. Too high a threshold misses smaller stalls that still break tight p99 SLOs.

In production, never change thresholds via `CONFIG SET` ad-hoc. Record the active setting, Redis version, and observation window.

### 10.2. LATENCY LATEST Is Not a GET Histogram

`LATENCY LATEST` reports event categories, timestamps, and recorded spike durations; it is **not the p99 of all `GET`/`SET` calls**. Empty history never proves Java calls were fast.

### 10.3. LATENCY DOCTOR Offers Hypotheses

`LATENCY DOCTOR` analyzes event history and suggests likely causes. Confirm them using `INFO persistence`, host CPU/disk, `SLOWLOG`, and traces rather than treating suggestions as proven root cause.

### 10.4. Never Reset Metrics Mid-Incident

Resetting latency history or `SLOWLOG` destroys evidence. Run resets only after preserving diagnostics under an approved test/investigation plan.

## 11. SLOWLOG: Server Execution Time, Not RTT

`SLOWLOG` logs commands whose **Redis execution time** exceeds threshold, excluding network I/O and Java pool wait.

~~~bash
redis-cli CONFIG GET slowlog-log-slower-than
redis-cli CONFIG GET slowlog-max-len
redis-cli SLOWLOG LEN
redis-cli SLOWLOG GET 20
~~~

### 11.1. Threshold Uses Microseconds

~~~conf
slowlog-log-slower-than 10000
~~~

Usually means **10,000 microseconds = 10 ms**—never confuse with 10 seconds. `-1` disables logging; `0` logs every command and adds heavy overhead.

### 11.2. Why Is SLOWLOG Empty While Java p99 Hits 80 ms?

~~~text
Java client duration:      80 ms
Redis command execution: 0.2 ms
Slowlog threshold:         10 ms
Slowlog entries:           none
~~~

Delays may sit in pools, networks, proxies, JVM scheduling, or decoding. An empty `SLOWLOG` rules out **server commands exceeding the threshold**, not other bottlenecks.

### 11.3. SLOWLOG Misses Non-Command Stalls

Forks, fsyncs, CPU scheduling, network output buffers, and client deserialization can stretch tail latency without appearing as slow commands. Combine with `LATENCY` monitor and OS metrics.

### 11.4. Securing SLOWLOG

Logged command arguments can expose keys, tokens, or sensitive payloads. Never paste raw logs into public tickets; enforce ACLs, redaction, and retention limits.

### 11.5. Avoid Routine Production MONITOR

**`MONITOR`** streams every command continuously and adds heavy load on busy Redis instances. It is not a permanent tracing tool; rely on `commandstats`, sampled traces, and app telemetry. If strictly needed, restrict to labs or approved maintenance windows.

## 12. COMMANDSTATS and LATENCYSTATS: Which Commands Drive Load?

~~~bash
redis-cli INFO commandstats
redis-cli INFO latencystats
redis-cli CONFIG GET latency-tracking
redis-cli CONFIG GET latency-tracking-info-percentiles
~~~

Hypothetical `INFO commandstats` excerpt:

~~~text
cmdstat_get:calls=500000,usec=950000,usec_per_call=1.90
cmdstat_hgetall:calls=15000,usec=360000,usec_per_call=24.00
cmdstat_set:calls=300000,usec=810000,usec_per_call=2.70
~~~

Subfields include **calls**, **usec**, **usec_per_call**, **rejected_calls**, and **failed_calls** depending on version.

### 12.1. Microseconds per Call Is Mean, Not p99

A command averaging 2 µs can still occasionally stall for 20 ms. Use histograms, slowlogs, and timelines to see the tail.

### 12.2. Total Command CPU Effort per Window

\[
\Delta\mathrm{usec}_{command}=
\mathrm{usec}_{t_2}-\mathrm{usec}_{t_1}
\]

A rare slow command may consume less total CPU than millions of tiny `GET`s. Inspect both total command microseconds and call rates.

Never equate summed command microseconds with total process CPU time: Redis also runs background tasks, I/O, expiration, and housekeeping.

### 12.3. latencystats Has Its Own Scope

In supported versions, **INFO latencystats** exposes server-side per-command percentiles when **latency-tracking** is active. These are **not** client end-to-end percentiles.

### 12.4. Rejected vs. Failed Commands

Commands can be rejected pre-execution or fail mid-execution. Rising Java error rates with low Redis CPU point toward ACLs, `WRONGTYPE`, OOM, or Cluster state rather than slow server execution.

## 13. CLIENT LIST and Connection Pools

~~~bash
redis-cli INFO clients
redis-cli CLIENT LIST TYPE NORMAL
redis-cli INFO stats
~~~

Hypothetical line:

~~~text
id=101 addr=10.0.1.5:42138 age=100 idle=0
flags=N db=0 qbuf=0 obl=0 oll=4 omem=98304
cmd=get
~~~

| Field | Meaning |
| --- | --- |
| **id/addr** | Connection ID and client endpoint |
| **age/idle** | Connection lifetime and idle seconds |
| **flags** | Connection type/state flags |
| **qbuf** | Input query buffer |
| **obl** | Fixed output buffer usage |
| **oll** | Output list node count |
| **omem** | Output buffer memory |
| **cmd** | Most recent command |
| **tot-mem** | Total client memory when supported |

### 13.1. High connected_clients Is Not Automatically a Leak

Multiple Java pods, each holding a pool, plus replication and monitoring sockets naturally yield large connection counts. Compare against architectural sizing and **`maxclients`** rather than judging from one raw count.

### 13.2. Output Buffers Grow When Clients Read Slowly

If a client drains replies too slowly, Redis queues them. **Persistently rising `omem`/`oll`** suggests network, driver, or reply-size bottlenecks—such as huge `HGETALL` responses.

Sample buffers **over multiple timestamps**, correlating reply bytes, routing, and network; a single high `omem` snapshot is only a clue.

### 13.3. Java Pool Waits Are Invisible to Redis

If Java keeps 8 connections while 200 threads wait to borrow one, Redis sees 8 calm clients while Java acquire-wait p99 explodes. Only JVM instrumentation exposes active/idle/pending/acquire latency.

### 13.4. New-Connection Failures

Check:

~~~bash
redis-cli CONFIG GET maxclients
redis-cli INFO clients
redis-cli INFO stats
~~~

Correlate **rejected_connections**, TCP connect errors, file descriptor caps, listen backlogs, and TLS handshake failures. Raising `maxclients` does not raise OS open-file limits or RAM.

## 14. Network: RTT, Bandwidth, and Packet Drops

Small `GET`s are sensitive to RTT and round-trip counts. Multi-MB `MGET`s are sensitive to bandwidth, TCP buffers, serialization, and decoding.

~~~bash
redis-cli INFO stats
redis-cli INFO clients
~~~

Typical fields:

| Field | Meaning |
| --- | --- |
| **total_net_input_bytes** | Total bytes Redis received |
| **total_net_output_bytes** | Total bytes Redis sent |
| **instantaneous_input_kbps** | Redis-estimated inbound rate |
| **instantaneous_output_kbps** | Redis-estimated outbound rate |
| **rejected_connections** | Rejected connections |
| **total_connections_received** | Cumulative accepted connections |

### 14.1. Redis Bytes Differ from NIC Bytes

OS NIC counters include TCP/IP headers, packet retransmits, unrelated services, proxies, and TLS framing—not identical to Redis `INFO` payload counters.

### 14.2. RTT Differs from Throughput

~~~text
Network RTT = 15 ms
100 sequential GETs, each needing one round trip
Theoretical RTT budget ≈ 1,500 ms
~~~

Pipelining cuts sequential waits, yet oversized batches stress memory, output buffers, and tail latency. Never maximize batch size blindly for peak throughput.

### 14.3. Inspecting OS Networking When Permitted

Read-only Linux commands:

~~~bash
ss -ti
ip -s link
sar -n DEV,TCP,ETCP 1 5
~~~

Containers or managed Redis may restrict these tools; use node exporters, cloud network telemetry, or metrics from both endpoints instead.

### 14.4. Interpreting Retransmissions

Java p99 rising alongside TCP retransmissions and RTT while Redis execution stays flat strongly supports a network hypothesis. Check the full path—routing, proxies, hosts—rather than assuming the Redis node itself dropped packets.

## 15. CPU: One Core Hot While the Host Looks Idle

Redis executes most commands on a main execution thread. Depending on version, I/O threads and background tasks/processes also run, so Redis is not strictly single-core for every activity.

~~~bash
redis-cli INFO cpu
redis-cli INFO stats
redis-cli INFO commandstats
~~~

### 15.1. CPU Counters

Common fields:

~~~text
used_cpu_sys
used_cpu_user
used_cpu_sys_children
used_cpu_user_children
~~~

Compute interval deltas. **Children counters** reflect background tasks like RDB/AOF; never lump them into command execution time.

### 15.2. 20% Host CPU Can Still Mean a Saturated Main Thread

An 8-core host at 20% overall CPU can have Redis's main thread pegged at 100% of one core. A single big command or hot key queues every other request behind it.

Correlate per-thread/process CPU, Redis `commandstats`, and p99. Adding more CPU cores does not linearly scale single-thread command throughput.

### 15.3. Read-Only Linux CPU Tools When Permitted

~~~bash
top -H -p <redis-pid>
pidstat -u -t -p <redis-pid> 1 5
vmstat 1 5
~~~

Containers or managed offerings may lack access; rely on host/cloud telemetry.

### 15.4. Container CPU Throttling

A Redis pod with a tight CPU quota suffers **CFS throttling** even when the underlying node has idle cores. Compare container CPU throttling against Redis command latency rather than host CPU alone.

### 15.5. Command Mix Matters More Than Ops/s

30,000 tiny `GET`s/s and 500 giant `HGETALL`s/s have totally different CPU, network, and output-buffer profiles. Track command mix, payloads, and latency together.

## 16. Memory, RSS, Eviction, and OOM

~~~bash
redis-cli INFO memory
redis-cli MEMORY STATS
redis-cli INFO stats
redis-cli INFO keyspace
~~~

| Field | Question |
| --- | --- |
| **used_memory** | How many bytes is Redis's allocator holding? |
| **used_memory_rss** | How much resident RAM does the OS process hold? |
| **maxmemory** | Redis eviction threshold? |
| **maxmemory_policy** | `allkeys`/`volatile`/`noeviction` policy? |
| **mem_fragmentation_ratio** | Abnormal RSS-to-allocator divergence? |
| **mem_not_counted_for_evict** | Buffers excluded from eviction checks? |
| **mem_clients_normal** | Is client buffer memory climbing? |
| **mem_total_replication_buffers** | Replication buffer usage when supported? |
| **evicted_keys/expired_keys** | Are keys disappearing due to RAM or TTL? |
| **keyspace_hits/keyspace_misses** | How are lookup hits/misses shifting? |

### 16.1. maxmemory Is Not an RSS Ceiling

Redis also uses RAM for buffers, fragmentation, background fork/CoW, and overhead:

~~~text
maxmemory               = 2 GiB
used_memory             = 1.95 GiB
used_memory_rss         = 2.70 GiB
container memory limit  = 3 GiB
~~~

Actual container RAM is nearly exhausted even though `used_memory` sits below `maxmemory`. Correlate `cgroup memory.current`, host pressure, and `OOMKill` counts.

### 16.2. Application Consequences of Eviction

When **`evicted_keys` rises alongside cache misses, DB QPS, and API p99**, suspect memory pressure -> eviction -> slow SQL refills. Confirm matching key groups and timestamps.

If misses rise without evictions, check TTLs, cold starts, key format changes, or app logic.

### 16.3. noeviction/volatile Can Trigger OOM Errors

~~~text
OOM command not allowed when used memory > 'maxmemory'.
~~~

`volatile-*` policies find no candidates if most keys lack TTLs. Instrument **Redis OOM errors** in Java rather than just generic timeouts. Never switch blindly to `allkeys-lru` if Redis stores Streams or idempotency keys that cannot be dropped.

### 16.4. Large Keys Stress Multiple Layers

`HGETALL` on a massive Hash spikes Redis CPU, network bytes, output buffers, and Java decoding. Use bounded `MEMORY USAGE`/key-size sampling—never `KEYS *` on busy production nodes.

### 16.5. RSS Does Not Always Drop Immediately After Eviction

Allocators retain freed pages, and fragmentation keeps RSS above `used_memory`. Evaluate trends over an appropriate window instead of a single snapshot.

## 17. Persistence: Fork, Fsync, and Disk I/O

Redis operates primarily in RAM, yet RDB/AOF can cause fork/CoW, CPU, and disk contention.

~~~bash
redis-cli INFO persistence
redis-cli INFO cpu
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR
~~~

| Field | Meaning |
| --- | --- |
| **rdb_bgsave_in_progress** | Is `BGSAVE` currently running? |
| **aof_rewrite_in_progress** | Is an AOF rewrite currently running? |
| **aof_last_bgrewrite_status** | Outcome of previous rewrite |
| **aof_delayed_fsync** | Delayed AOF fsync count |
| **latest_fork_usec** | Most recent fork duration when present |
| **aof_last_cow_size/rdb_last_cow_size** | Recent CoW memory when supported |

### 17.1. Background Does Not Mean Zero Impact on p99

~~~text
T0: aof_rewrite_in_progress = 1
T0: host disk await rises
T0: aof_delayed_fsync rises
T0: Java SET p99 jumps
T1: rewrite finishes, latency drops
~~~

This supports a contention hypothesis, though you must still rule out co-located backups, cloud disk throttling, network spikes, or CPU throttling.

### 17.2. Inspecting OS Disk I/O When Permitted

~~~bash
iostat -xz 1 5
pidstat -d -p <redis-pid> 1 5
~~~

Inspect disk await, queue depth, throughput, utilization, and competing processes on the volume. OS **`iowait`** has specific CPU-accounting semantics and does not equal exact Redis command wait time on fsync.

### 17.3. Never Weaken appendfsync Hastily

`always`/`everysec`/`no` trade latency against durability. Relaxing fsync solely to cut p99 widens the data-loss window on crashes; verify RPO, backups, failover, and storage capacity first.

## 18. Replication/Cluster: Matching Exact Node, Role, and Slot

Redis replication is usually asynchronous; replicas can lag or trigger full resyncs. Redis Cluster shards keys by hash slots across primaries.

~~~bash
redis-cli INFO replication
redis-cli INFO stats
redis-cli CLUSTER INFO
redis-cli CLUSTER SHARDS
~~~

`CLUSTER` commands apply only to Redis Cluster and depend on version/ACLs; managed services may require provider APIs.

### 18.1. Key Fields

| Field | Meaning |
| --- | --- |
| **role** | Primary/replica per Redis |
| **connected_slaves** | Connected replicas per compatible field |
| **master_repl_offset** | Primary's byte offset |
| **slave_repl_offset** | Replica's byte offset per version |
| **master_link_status** | Link to primary `up`/`down`? |
| **master_sync_in_progress** | Full sync currently running? |
| **repl_backlog_histlen** | History retained in backlog |
| **sync_full/sync_partial_ok/sync_partial_err** | Synchronization counters |

### 18.2. Offset Gap Is Not Staleness in Seconds

Offsets measure **replication stream bytes**, not time. Freshness requires ACKs, stream rates, client routing awareness, and application data checks.

### 18.3. Averages Hide One Failing Shard

Seven healthy primaries mask one primary sitting at 200 ms p99 if dashboards plot Cluster averages. Always display **worst shards**, max per-shard p99, errors, and routing metadata.

### 18.4. MOVED/ASK/TRYAGAIN Slow Down Clients

During reshards or failovers, Cluster-aware drivers redirect and refresh topology. Individual server `GET` executions stay fast while Java retries drive p99 up. Measure redirect counts, retry durations, reconnects, and topology updates.

### 18.5. Full Syncs of Large Datasets Consume Heavy Resources

If `sync_full` rises alongside Redis forks, outbound network traffic, and p99, suspect full syncs competing for CPU/RAM/I/O. Verify on **that specific node** and inspect replica network/loading before tweaking settings.

## 19. Symptom-to-Root-Cause Investigation Workflow

Steps:

1. **Define the symptom:** which endpoint, command, SLO, error types, and p99?
2. **Lock the time window:** start/end, UTC, scrape interval, clock skew.
3. **Lock the scope:** Java pods, Redis node/shard, role, AZ, proxies, versions.
4. **Separate layers:** HTTP -> Java Redis call -> Redis server -> network/OS.
5. **Compute counter deltas:** commands, misses, evictions, `sync_full`, retries, retransmits.
6. **Find concurrent events:** deploys, failovers, forks, AOF fsyncs, hot keys, JVM GC, OOMs.
7. **State a falsifiable hypothesis:** predict which metrics shift if true.
8. **Test safely and re-measure:** success/error latency, downstream load, resource headroom.

### 19.1. Evidence-Based Report Template

~~~text
Incident: profile GET p99 jumped 8 -> 90 ms
Window:   10:12–10:20 UTC
Scope:    Java pod profile-7 -> Redis shard-2 primary
Facts:
  - Java pool acquire p99: 2 -> 70 ms
  - Redis cmdstat_get usec_per_call: ~2 usec, virtually unchanged
  - Slowlog: no slow GETs
  - TCP retransmits: steady
Hypothesis: Java connection pool contention
Next checks: active/pending pool counts, event loop, thread dumps
~~~

Far more actionable than declaring "Redis is slow."

### 19.2. Treating Symptoms Is Not Fixing Root Cause

Raising Java timeouts from 100 ms to 2 seconds lowers timeout counts while forcing users to wait longer. Evaluate p99, error rates, retries, and downstream effects together.

## 20. Case A: p99 Spikes Due to Java Connection Pool

~~~text
HTTP requests/s:              1,000
Redis GETs per request:           2
Pool max active:                  8
Java pool acquire p99:          75 ms
Java GET duration p99:         100 ms
Redis execution GET p99:       0.5 ms
TCP retransmits:               steady
~~~

### 20.1. Analysis

Redis `GET` executes fast and networking shows zero errors, yet Java waits heavily for pooled connections. Check:

- Threads holding connections too long.
- Pool size undersized for concurrency.
- Application synchronization or GC pauses.
- Blocked async/event-loop threads.
- Connections leaked or not closed/returned cleanly.

### 20.2. Do Not Try to Fix This by Raising Redis maxmemory

Adding RAM to Redis will not reduce pool wait. Fix connection lifecycles, use the right pooling model, cut synchronous round trips, or resize the pool **after load testing** so you do not open excessive connections.

### 20.3. Verification

Watch pool pending/acquire p99, API p99, Redis `connected_clients`, timeout rate, and client buffer memory.

## 21. Case B: Redis Server Executing Heavy Commands

~~~text
Java HGETALL p99:                 180 ms
Redis HGETALL execution p99:       75 ms
Slowlog: many HGETALL > 50 ms
Redis main execution thread: near saturation
Reply bytes/s: surging
Client output buffers: rising
~~~

### 21.1. Bounded Conclusion

There is clear evidence Redis execution accounts for a major chunk of latency, while huge replies also inflate network and decode costs. Still, do not blame the entire 180 ms solely on server execution.

### 21.2. Reducing Load

- Replace `HGETALL` with `HMGET`/`HGET` when only specific fields are needed.
- Split keys or redesign structures around actual access patterns.
- Bound payload and response sizes.
- Review serialization, compression, and write amplification.
- Test on representative datasets before rolling out.

### 21.3. Adding Shards Will Not Split One Large Key

One hot key hashes to one slot on one primary. Adding more primaries without changing data design will not distribute `HGETALL` load on that key.

## 22. Case C: Slow Network While Redis Executes Fast

~~~text
Java GET p99:                95 ms
Redis server GET p99:       0.8 ms
Java pool acquire p99:       2 ms
TCP RTT p95:                45 ms (previously 2 ms)
TCP retransmits/min:        up 10×
Redis CPU and commandstats:  steady
~~~

### 22.1. Hypothesis

The app -> proxy -> Redis network path suffers high RTT or packet loss. Redis processes commands fast yet cannot control the network path.

### 22.2. Evidence to Collect

- RTT and retransmissions on app pods, proxies, and Redis hosts.
- Network quotas, cross-AZ routing, NAT/firewall logs.
- Redis network input/output rates and output buffers.
- TLS handshake times and new connection rates.
- Client timeouts/retries per pod and AZ.

### 22.3. Do Not Rely on a Single PING

One fast `PING` does not rule out burst congestion or large-reply stalls. Measure RTT distributions across the exact window of slow `GET`s.

### 22.4. Post-Change Verification

Confirm falling retransmissions/RTT, Java call p99, and retries while server execution percentiles stay flat. Raising timeouts without dropping RTT leaves the root cause unfixed.

## 23. Case D: Evictions Rise, Redis Is Fast Yet API Slows Down

~~~text
Redis used_memory near maxmemory
evicted_keys:               up 5,000/min
Redis GET execution p99:   under 1 ms
Redis keyspace_misses:     up 4×
Java cache misses:         up 3×
PostgreSQL QPS:            up 5×
HTTP API p99:              40 -> 350 ms
~~~

### 23.1. Causal Chain to Verify

Memory pressure -> key evictions -> fast `nil` replies from Redis -> slow SQL refills -> SQL overload -> HTTP p99 spikes.

Redis can degrade application performance severely without a single slow Redis command through **cache misses**.

### 23.2. Eviction Differs from Expiration

If `expired_keys` climbs while `evicted_keys` stays flat, check batch TTL expirations. If misses climb while both stay flat, check cold starts, key-builder changes, or workload shifts.

### 23.3. Remediation Options

- Measure memory, eviction policy, TTLs, and large keys.
- Isolate rebuildable caches from critical state.
- Throttle refill concurrency (single-flight / bounded queues).
- Consider TTL jitter within freshness bounds.
- Add RAM, reshard, or tune eviction policy after benchmarking.
- Verify SQL QPS and API p99 drop afterward.

Do not assume switching to `noeviction` is automatically better: it converts cache misses into write OOM failures.

## 24. Case E: Fork/Fsync and Tail Latency

~~~text
10:00:00  BGREWRITEAOF starts
10:00:01  latest_fork_usec spikes
10:00:02  Disk await rises
10:00:02  aof_delayed_fsync rises
10:00:03  Java SET p99 4 -> 80 ms
10:03:00  Rewrite finishes, disk latency drops
~~~

### 24.1. Checking Alternative Causes

Concurrent backups, cloud disk throttling, or network spikes can overlap. Inspect per-process disk I/O, disk queues, Redis `LATENCY` events, and `commandstats` before concluding.

### 24.2. Correlating the Right Metrics

- **`aof_rewrite_in_progress`**: task state gauge.
- **`aof_delayed_fsync`**: counter—use deltas.
- **`latest_fork_usec`**: latest fork duration.
- **`aof_last_cow_size`/`rdb_last_cow_size`**: CoW memory if supported.
- **Disk await/IOPS/throughput**: host/cloud storage.
- **Java `SET` p99/timeouts**: application impact.

### 24.3. Never Reduce Durability Uncontrolled

Relaxing `appendfsync` cuts write stalls while widening crash data-loss exposure. Validate RPO, storage capacity, and restore tests before altering durability settings.

## 25. Case F: One Shard and One Pod Slow Down

A Cluster has eight primaries; dashboard average CPU looks low, yet one segment of users hits slow shopping-cart APIs.

~~~text
Redis shard-5 CPU:       high
Shards 1..4, 6..8:       normal
MOVED/ASK rate:         normal
Keys cart:{promo}:*     map to one slot
Java checkout pod-3:    heavy traffic to shard-5
~~~

### 25.1. Investigating by Slot / Key Group

A shared hash tag `{promo}` forces all promotional carts onto one hash slot. Adding more primaries never splits that hotspot.

### 25.2. Three Layers of Evidence

1. **Client**: timers per key group and pod, routing/slot info where available.
2. **Redis**: CPU, commands, memory, key count, and latency on `shard-5`.
3. **OS**: thread CPU saturation, NIC, memory, or CPU throttling on that node.

### 25.3. Remediation

Revisit hash-tag granularity per aggregate, bound payload/round trips, or perform controlled key migration. Never alter a production key builder assuming Redis automatically migrates existing keys and TTLs.

## 26. Three-Layer Dashboard: From User Impact to Root Cause

Effective dashboards start with user experience and drill down into Java, Redis, and the OS.

~~~text
Users:
  API RPS / error rate / p50 p95 p99

Java:
  GET/SET/MGET duration histograms
  Connection pool wait / active / pending
  Timeouts / retries / redirects
  Cache misses / SQL fallback
  JVM GC, event-loop queue

Redis:
  Commands/s and commandstats/latencystats
  Connected/blocked clients and output buffers
  Memory/RSS/maxmemory/evictions
  SLOWLOG/LATENCY events
  Replication and AOF/RDB

OS/cloud:
  CPU per process/core, cgroup throttling
  RSS, memory pressure, OOMKill
  Disk await/IOPS/fsync
  TCP RTT/retransmits, NIC throughput
~~~

### 26.1. Executive Overview

- User-facing p99 and error budget.
- Redis client success/error/timeout rates.
- Redis commands/s and worst shards.
- Cache hit/miss and database fallback.
- Deploy/failover/restart/rewrite annotations.
- Top 5 impacted services/pods.

**Never show only Cluster-wide average CPU.**

### 26.2. Per-Node Redis Panels

Align on one timeline: role, CPU, commands/s, command execution, `used_memory`/RSS, `maxmemory`, evictions/expirations, network in/out, fsync delays, replication offsets, and Redis latency events.

### 26.3. Per-Pod Java Panels

Call duration histograms, acquire wait, in-flight counts, errors/retries, payload bytes, cache misses, SQL fallback, JVM GC, and event-loop queues.

Recommended labels: **service, pod, command, key_group, node/shard, role**. Never use raw keys or user IDs as time-series labels.

### 26.4. Operational Annotations

~~~text
10:10 UTC  app deploy
10:12 UTC  Redis failover
10:15 UTC  AOF rewrite
10:30 UTC  cache TTL policy changed
~~~

Timestamps are illustrative; annotations suggest hypotheses rather than proving causality on their own.

### 26.5. Do Not Force Identical Resolutions

10-second client histogram scrapes and 1-minute cloud disk metrics can still sit on the same dashboard. Note their resolutions explicitly and avoid claiming millisecond-level causal ordering from 1-minute averages.

## 27. Alerting on Combined Impact and Causes

| Signal | Priority | What to Inspect |
| --- | --- | --- |
| Redis-related API errors | High when users impacted | Timeouts/OOM/ACLs/routing |
| Java Redis call p99 | SLO breach with enough samples | Pool/Redis/network |
| Pool acquire timeouts | Application bottleneck risk | Active/idle/pending |
| Redis write OOM | Business failure risk | `maxmemory`, policy, buffers |
| Surging evictions | Cache refill pressure | TTL, memory, DB QPS |
| Replica link down/stale | Read correctness & failover | PSYNC, network, backlog |
| AOF write/fsync errors | Data durability | Disk, RPO, restores |
| Container memory pressure | `OOMKill` risk | RSS/CoW/cgroup |
| Rising TCP retransmissions | Network fault | RTT, route, proxies |

### 27.1. Thresholds Depend on SLOs

A 20 ms `GET` p99 is catastrophic for a 5 ms SLO service yet fine for batch processing. 10% free disk is unsafe if an AOF rewrite needs tens of GiB for temporary files.

### 27.2. Multi-Signal Alerts Cut False Positives

Escalate severity when:

~~~text
Java Redis call p99 breaches SLO
AND Redis-related HTTP errors rise
AND request count in window is sufficient
~~~

High CPU with zero user impact warrants a capacity warning rather than an outage page.

### 27.3. Grouping Alerts

A single Redis restart can simultaneously trigger link-down, retries, p99 spikes, and full-sync alerts. Use grouping/inhibition so on-call receives one correlated incident instead of an alert storm.

## 28. Illustrative PromQL: Counters, Hit Ratios, and Histograms

**Exact metric names depend on exporter and application setup.** Examples below show common patterns—Redis does not emit Prometheus metrics under these exact names natively. Inspect `HELP`/`TYPE` metadata, labels, and units on your live exporters first.

### 28.1. Redis Commands/s

~~~promql
sum by (cluster, node) (
  rate(redis_commands_processed_total[5m])
)
~~~

Units are Redis **commands/second**, not HTTP RPS. Ensure `cluster` and `node` labels exist or are added via relabeling.

### 28.2. Evictions/s and Expirations/s

~~~promql
sum by (cluster, node) (
  rate(redis_evicted_keys_total[5m])
)
~~~

~~~promql
sum by (cluster, node) (
  rate(redis_expired_keys_total[5m])
)
~~~

These two counters track separate mechanisms. Correlate with cache misses and `maxmemory`.

### 28.3. Redis Keyspace Hit Ratio

~~~promql
sum(rate(redis_keyspace_hits_total[5m]))
/
clamp_min(
  sum(rate(redis_keyspace_hits_total[5m]))
  + sum(rate(redis_keyspace_misses_total[5m])),
  1e-9
)
~~~

Scope to the right cluster/instance. This reflects server-recorded Redis lookups, **not HTTP cache hit rate**.

### 28.4. Memory Used / maxmemory

~~~promql
redis_memory_used_bytes
/
clamp_min(redis_memory_max_bytes, 1)
~~~

Valid as a utilization ratio only when **`maxmemory > 0`**. When `maxmemory=0`, Redis enforces no logical cap—do not treat clamped output as % full.

### 28.5. Java Client p99 from Histograms

Assuming Java emits histogram **`app_redis_call_seconds_bucket`** with `command` and `key_group` labels:

~~~promql
histogram_quantile(
  0.99,
  sum by (le, command, key_group) (
    rate(app_redis_call_seconds_bucket[5m])
  )
)
~~~

Output is in **seconds**. If Java `Timer` does not publish buckets, `histogram_quantile` cannot run; averaging per-pod p99 summaries is also invalid.

### 28.6. OS Network Bytes/s

~~~promql
sum by (instance) (
  rate(node_network_transmit_bytes_total[5m])
)
~~~

This measures OS interface traffic—including other services and retransmits—and need not match Redis `total_net_output_bytes`. Filter interfaces/hosts and understand topology before comparing.

### 28.7. Keep Cardinality Bounded

If `key_group` held 100,000 user IDs, metric storage would explode. Use coarse logical groups like **profile, cart, session, leaderboard**; keep trace IDs in tracing, not metric labels.

## 29. Measuring Java Redis Calls with Micrometer / Spring Data Redis

Goal: measure call duration **from the JVM**, distinct from server-only metrics. Java example using **`StringRedisTemplate`** and **`MeterRegistry`**:

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class TimedProfileCache {
    private final StringRedisTemplate redis;
    private final MeterRegistry registry;

    public TimedProfileCache(
            StringRedisTemplate redis,
            MeterRegistry registry) {
        this.redis = Objects.requireNonNull(redis);
        this.registry = Objects.requireNonNull(registry);
    }

    public String getProfile(String userId) {
        if (userId == null
                || !userId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid userId");
        }

        String key = "cache:profile:" + userId;
        Timer.Sample sample = Timer.start(registry);
        String outcome = "success";

        try {
            return redis.opsForValue().get(key);
        } catch (RuntimeException error) {
            outcome = "error";
            throw error;
        } finally {
            Timer timer = Timer.builder("app.redis.call")
                    .description("Redis calls from JVM")
                    .tag("command", "GET")
                    .tag("key_group", "profile")
                    .tag("outcome", outcome)
                    .register(registry);
            sample.stop(timer);
        }
    }
}
~~~

### 29.1. Measurement Boundaries

The timer wraps `StringRedisTemplate` from before `GET` until response or exception. It includes serialization, client connection/queuing, network, and deserialization; **it is not Redis server execution time**.

### 29.2. Separating Hits and Misses for Cache-Aside

In callers of `getProfile`, if `null` returns, increment **`cache_miss`** and time the database fallback separately. Never turn a normal `null` cache miss into an exception.

### 29.3. Histograms Require Explicit Configuration

By default, `Timer` may not publish Prometheus histogram buckets; enable SLO-aligned buckets via Micrometer/Actuator configuration. Never assume `app_redis_call_seconds_bucket` exists automatically just from creating a `Timer`.

### 29.4. Low-Cardinality Labels

This example uses only **`command=GET`**, **`key_group=profile`**, and **`outcome=success/error`**. Never pass `userId` as a tag, as key names carry sensitive data and explode time-series counts.

### 29.5. Do Not Hide Retries Inside One Timer

If driver/framework retries happen inside the call, one outer timer hides attempt counts. Add retry counters or per-attempt spans to spot when logical calls succeed only after multiple failures.

### 29.6. Leverage Native Client Metrics When Available

Lettuce and Jedis expose built-in command latency and connection metrics depending on version. Prefer integrating native metrics over hand-wrapping every call, while still documenting boundaries, buckets, and labels explicitly.

## 30. Quick Correlation Matrix: Client, Redis, OS, and Hypotheses

| Client Signal | Redis | OS / Network | Priority Hypothesis |
| --- | --- | --- | --- |
| High `GET` p99, high acquire wait | Fast server commands | CPU/network healthy | Pool contention or long connection holds |
| High `GET` p99, many `SLOWLOG` `GET`s | High command execution | Main-thread CPU high | Redis server execution bottleneck |
| High `GET` p99, fast Redis commands | `LATENCY` clean | TCP RTT/retransmits rising | Network / proxy bottleneck |
| High `MGET` p99, rising `omem` | High output bytes | High NIC throughput | Large replies, slow client consumer |
| High HTTP p99, very fast `GET` | Misses/evictions rising | SQL CPU rising | Cache miss / DB refill bottleneck |
| Periodic `SET` timeouts | Rising `aof_delayed_fsync` | High disk await | Fsync / storage contention |
| Occasional fleet-wide timeouts | `LATENCY` `fork` events | CoW/RSS spikes | Fork / memory pressure |
| Single pod slow | All Redis nodes normal | High JVM GC / pool pending | Client-local bottleneck |
| Single shard slow | One primary high CPU/RAM | That node throttled | Hot key / hot slot |
| Stale replica reads | Link/offset gap rising | Low link throughput | Replica lag |
| Errors post-reshard | `MOVED`/`ASK`/`TRYAGAIN` rising | Network looks healthy | Topology / driver retries |
| Client connect errors | Rising `rejected_connections` | FDs / TCP backlog | Connection admission limits |

### 30.1. Do Not Force One Symptom to One Cause

Multiple causes often overlap. For instance, a huge `HGETALL` reply raises Redis CPU, saturates the NIC, and slows Java decoding simultaneously. Quantify **each layer's contribution** where measurable.

### 30.2. Change One Variable at a Time to Measure Impact

Changing 5 settings at once (pool, timeout, `maxmemory`, TCP, eviction) makes it impossible to tell what helped. Use canary rollouts, incremental changes, and consistent before/after metrics.

### 30.3. Do Not Confuse Traffic Growth with Broken Instrumentation

When traffic doubles, Redis CPU, network bytes, pool wait, and p99 climb together. Root cause may simply be demand exceeding capacity rather than a fault. Check request rates and command distributions before tuning isolated parameters.

## 31. Runbook for High Redis p99 Incidents

### Step 1 — Confirm Impact and Priority

Record:

~~~text
Incident start/end
Service / route / environment
HTTP p99, error rate, request count
Redis client command / key group
Scope: one pod, one AZ, one shard, or whole Cluster
Impact class: cache-only, write durability, stale reads?
~~~

Never run benchmarks, `DEBUG`, `MONITOR`, or `FLUSHALL` in production before understanding impact.

### Step 2 — Fix the Time Window

Convert all timestamps to UTC and note clock skew/scrape intervals. Mark deploys, failovers, reshards, backups, AOF rewrites, and JVM GC events.

### Step 3 — Read Non-Mutating Redis Metrics

~~~bash
redis-cli INFO server
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO latencystats
redis-cli INFO memory
redis-cli INFO cpu
redis-cli INFO persistence
redis-cli INFO replication
redis-cli LATENCY LATEST
redis-cli SLOWLOG GET 20
~~~

Note that `INFO latencystats` may be absent on older Redis versions, and `SLOWLOG` requires permissions and can expose sensitive data—never post raw logs unvetted to wide channels.

### Step 4 — Collect Client Telemetry Over the Same Window

- Redis client p50/p95/p99 by command.
- Pool wait, active, and pending counts.
- TCP connect timeouts vs. command timeouts.
- Retries, redirects, and error classes.
- Cache hits/misses and database fallbacks.
- JVM CPU, GC, and event-loop metrics.

Where instrumentation is missing, use existing logs/traces, note gaps explicitly, and never assume unmeasured metrics are zero.

### Step 5 — Collect OS/Cloud Metrics

- Per-thread process CPU, host run queue, CPU throttling.
- RSS/cgroup memory, `OOMKill`.
- Disk await, fsync latency, storage quotas.
- NIC throughput, RTT, TCP retransmissions.
- CPU/memory/network on proxies and fallback databases.

Do not seek shell access for telemetry already exposed by provider exporters; avoid touching hosts without operational authorization.

### Step 6 — Isolate Where Time Is Spent

| Observation | Investigation Direction |
| --- | --- |
| High Java acquire wait | Client pool / JVM |
| High Java call, tiny Redis execution, high RTT | Network / TLS / proxy |
| High Redis execution and `SLOWLOG` | Command mix / large keys / CPU |
| Redis fork + disk await | Persistence / CoW / I/O |
| Cache misses + DB load | TTL / eviction / cache stampede |
| One very hot shard | Hot keys, hash tags, slot distribution |
| Timeouts around failover | Topology / replicas / redirects |

### Step 7 — Form a Falsifiable Hypothesis

Example: "Redis server is not the main bottleneck; Java pool acquisition drives most of the wait. Raising pool size conservatively without overloading Redis connections should drop acquire p99 alongside `GET` p99 while server p99 stays unchanged."

### Step 8 — Apply a Bounded Change

- Assign a clear owner and verify change authority.
- Test via canary or traffic-representative staging.
- Never run data-deleting commands or disable persistence to experiment.
- Prepare an explicit rollback plan.
- Never alter durability or memory policies on critical state without assessing risk.

### Step 9 — Compare Before and After

Verify user p99/errors, Redis client timeouts/retries, Redis command execution, CPU/RAM/disk/network, and effects on SQL/replicas.

### Step 10 — Write an Evidence-Backed Postmortem

Include:

1. Observed symptoms and real impact.
2. UTC timeline.
3. Metrics with exact sources and definitions.
4. Hypotheses tested and outcomes.
5. Confirmed root cause and contributing factors.
6. Mitigation and canary results.
7. Preventive actions and missing telemetry gaps.
8. Open uncertainties needing follow-up.

## 32. Safe Hands-On Exercises

Run exercises strictly on local/staging Redis, test Java apps, and synthetic data. Never alter production settings or run full-load benchmarks against production.

### Exercise 1 — Three-Layer Baseline

Set up standalone Redis and a Java test client. Collect:

~~~bash
redis-cli INFO server
redis-cli INFO stats
redis-cli INFO memory
redis-cli INFO cpu
~~~

Record hostname/Redis version, client calls/s, `total_commands_processed`, RSS, and `used_memory`. Explain why these figures alone do not prove performance health.

### Exercise 2 — Counters to Rates

Measure `total_commands_processed` at `T0` and `T0+60s`. Calculate commands/s. Restart the test Redis and measure again; explain why counter resets must be handled explicitly.

### Exercise 3 — Client Timer vs. Redis commandstats

Use `TimedProfileCache` from Section 29 or Lettuce latency metrics. Measure `GET` duration and read `INFO commandstats`. Compare the divergence even when Redis executes rapidly.

### Exercise 4 — Empty SLOWLOG While Client Is Slow

Introduce artificial network RTT **in an authorized lab** (or via a test proxy) and measure Java `GET` p99 alongside `SLOWLOG`. Explain why `SLOWLOG` misses network waiting.

Never alter production network namespaces or `sysctl` settings.

### Exercise 5 — Sequential GETs vs. Pipelining

Send 100 sequential `GET`s, then compare against small-batch pipelining on local Redis. Measure total duration, `total_commands_processed`, network bytes, and p99. Why does Redis still process ~100 commands?

### Exercise 6 — Contended Pool

Configure a small pool and run concurrent read tasks against test Redis. Collect active/pending/acquire wait, client timeouts, `connected_clients`, and Redis execution. Identify signals separating pool saturation from Redis CPU saturation.

### Exercise 7 — Large HGETALL

Create a controlled test Hash. Compare `HGETALL` with `HMGET` for a few fields. Measure payload bytes, `SLOWLOG` (with an appropriate lab threshold), client duration, and Redis CPU.

### Exercise 8 — Cache Misses After TTL

Create short-TTL cache keys and let them expire. Collect deltas for `expired_keys`, `keyspace_misses`, `databaseLookup` counts, and Java p99. Explain why misses rise even while `evicted_keys` stays flat.

### Exercise 9 — Eviction Under Memory Pressure

On a **disposable test Redis**, configure `maxmemory` and an eviction policy; populate cache entries and measure `evicted_keys/s`, misses, DB refill QPS, and `used_memory_rss`.

Never trigger OS OOM kills or touch shared Redis instances.

### Exercise 10 — AOF Rewrite and Disk Metrics

On lab Redis with AOF enabled and adequate headroom, run `BGREWRITEAOF`. Collect `INFO persistence`, `LATENCY` events, OS disk await, and Java `SET` p99. Distinguish correlation from proof that fork/fsync caused tail latency.

### Exercise 11 — Redis Cluster One-Shard Hotspot

In staging Cluster, create keys sharing a hash tag vs. per-aggregate tags. Collect per-primary CPU, memory, and commands/s. Explain why Cluster averages hide a hot shard.

### Exercise 12 — Histogram p99 and Sample Size

Generate 990 `GET`s at 1 ms and 10 `GET`s at 100 ms; compute p50/p95/p99 clearly and compare against mean. Split into two pods with very different traffic counts and explain why you cannot average their p99s.

### Exercise 13 — OS Network vs. Redis Bytes

Over one measurement window, capture `total_net_output_bytes` and OS NIC bytes. Explain differences from replication, TLS/proxies, protocol overhead, retransmissions, or other traffic.

### Exercise 14 — Building a Dashboard

Create four panel groups: HTTP, Java Redis, Redis node, OS/cloud. Add deploy/failover/backup annotations and node/shard labels. Choose three multi-signal alerts tied to hypothetical SLOs.

### Exercise 15 — Writing an Incident Report

Given:

~~~text
App Redis GET p99:       100 ms
Pool wait p99:            82 ms
Redis GET server p99:    0.6 ms
TCP RTT:                  2 ms
Cache miss ratio:        unchanged
Redis CPU:               normal
~~~

Write a report with status, evidence, hypothesis, next checks, one canary change, and post-canary verification. Avoid concluding "Redis server overloaded" when evidence points to pool wait.

## 33. Self-Assessment Questions

1. At which boundaries does client Redis latency differ from server execution time?
2. Why can Java p99 be high even when `SLOWLOG` is empty?
3. Does API p99 equal the sum of component p99s?
4. Why can you not compute network p99 by subtracting Redis p99 from client p99?
5. If Redis CPU is low while Java acquire wait is high, where should you investigate first?
6. How do connection-pool timeouts differ from timeouts waiting for a Redis reply?
7. What does `INFO commandstats` reveal that `instantaneous_ops_per_sec` does not?
8. Is `usec_per_call` command execution p99?
9. Does `LATENCY LATEST` measure every `GET`?
10. Which unit does `latency-monitor-threshold` use?
11. Which unit does `slowlog-log-slower-than` use?
12. Why should `MONITOR` not run long-term on busy Redis instances?
13. How must counters and gauges be processed differently?
14. When Redis restarts, how must counter deltas be handled?
15. Do Redis commands/s equal HTTP RPS?
16. How many Redis commands does `MGET` on 20 keys count as?
17. How can retries inflate Redis QPS?
18. How does network RTT differ from throughput?
19. Does rising TCP retransmissions prove the fault originates on the Redis host itself?
20. Do idle host CPU cores rule out Redis main-thread saturation?
21. Why does cgroup CPU throttling matter for Redis in Kubernetes?
22. Is `maxmemory` a hard ceiling on RSS?
23. How can `mem_not_counted_for_evict` contribute to `OOMKill`?
24. Are rising `keyspace_misses` always caused by eviction?
25. How should `evicted_keys` and `expired_keys` be read using deltas?
26. Why can an HTTP API slow down when cache misses rise even while Redis `GET` stays fast?
27. Which OS metrics should be paired with `aof_delayed_fsync`?
28. How can background `BGREWRITEAOF` affect latency?
29. Should primary and replica metrics be summed as a single unique dataset?
30. Is replication offset gap measured in bytes or seconds?
31. Why can a single hot shard be hidden by Cluster averages?
32. Can `MOVED`/`ASK`/`TRYAGAIN` raise client latency even when server `GET`s are fast?
33. Which labels should and should not be used in Prometheus metrics?
34. What requirement must a histogram meet before running `histogram_quantile`?
35. Why should you never average two pods' p99s to compute service-wide p99?
36. Which signals distinguish a pool bottleneck from a Redis server bottleneck?
37. How do you show that merely raising a timeout hides symptoms rather than fixing root cause?
38. When should disk I/O of Redis child processes be measured separately?
39. Why do read replicas not guarantee read-your-writes?
40. What evidence and explicit uncertainties belong in a solid postmortem?

## 34. Summary: Correlate All Three Layers—Never Blame One Chart

Keep a short checklist for every Redis incident:

1. **Client:** how long did users and Java actually wait—in pools, networks, Redis commands, or DB fallbacks?
2. **Redis:** which commands burn CPU, and are there slowlogs, latency events, memory/evictions, persistence, or replication anomalies?
3. **OS:** is the Redis process experiencing CPU throttling, RSS/CoW pressure, disk fsync stalls, or TCP packet loss?
4. **Topology:** do metrics match the right primary/replica, shard, AZ, and failover/reshard window?
5. **Statistics:** same time window, consistent units, valid counter deltas, sufficient samples, and properly merged distributions?
6. **Hypothesis:** is there a testable prediction and controlled verification plan?
7. **Outcome:** after changes, did p99, errors, retries, SQL fallbacks, RAM/disk/network, and data durability all improve?

**Key Takeaway:** **You cannot diagnose Redis root cause from a single Redis CPU chart, one `SLOWLOG` line, or one Java p99 figure.** Client latency spans multiple layers, while Redis and the OS measure different boundaries. Join telemetry by **timestamp, node/shard, command, connection, and outcome**, compute deltas from counters, aggregate histograms properly, watch network/CPU/memory/disk together, and change configs only after gathering strong evidence.

Official references: [Redis INFO](https://redis.io/docs/latest/commands/info/), [Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/), [Redis LATENCY](https://redis.io/docs/latest/commands/latency/), [Redis CLIENT LIST](https://redis.io/docs/latest/commands/client-list/), [Redis latency troubleshooting](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/).
