# SLOWLOG, LATENCY, and Diagnosing Redis Performance Bottlenecks

A Java API normally returns in 8 ms, yet occasionally spikes to 500 ms. Operators see Redis receiving heavy traffic, yet `SLOWLOG GET` shows zero slow commands. Is Redis broken, or is measurement looking in the wrong place? Conversely, one `HGETALL` on a huge Hash shows up in SLOWLOG; can every slow request in the system immediately be blamed on that single command?

To diagnose accurately, separate **Redis command execution time**, **internal server latency**, **client wait and network transfer time**, and **final end-to-end latency observed by the business**. Redis offers complementary tools:

- **`SLOWLOG`:** records commands whose server-side execution time exceeded a threshold, helping find CPU-heavy or high-complexity commands.
- **`LATENCY`:** tracks latency spikes and internal events; Redis 7+ adds per-command latency histograms.
- **`INFO`, `CLIENT LIST`, `MEMORY STATS`, `SLOWLOG`, CLI, and app metrics:** put a latency sample into context across CPU, memory, persistence, network, replication, client counts, and load shape.

This lesson belongs to the **Performance** chapter of the Redis module. It connects to key design, String/Hash/Set/Sorted Set/Streams, TTL, eviction, pipelining, Lua/Functions, replication, Redis Cluster, and Java Lettuce. The goal is not memorizing a few monitoring commands, but **building an investigation workflow with hypotheses, evidence, mitigations, and post-optimization verification**.

> **Warning:** `CONFIG SET`, `SLOWLOG RESET`, `LATENCY RESET`, `MONITOR`, and benchmark commands should only run in labs or under approved change procedures. Production Redis may expose sensitive data in command arguments and logs. Numbers and outputs in this lesson are **illustrative**, not measurements from a live instance.

## 1. Learning Objectives

After completing this lesson, you can:

1. Distinguish server command execution latency, internal event latency, network RTT, queueing, Java GC, and end-to-end request latency.
2. Read `SLOWLOG GET`, `SLOWLOG LEN`, configure `slowlog-log-slower-than` and `slowlog-max-len`; understand **microsecond (µs)** units and retention limits.
3. Use `LATENCY LATEST`, `LATENCY HISTORY`, `LATENCY DOCTOR`, `LATENCY GRAPH`, and understand `latency-monitor-threshold` in **milliseconds (ms)**.
4. Understand `LATENCY HISTOGRAM` and `INFO latencystats` on supporting versions, distinguishing them from traditional event monitors.
5. Combine `INFO commandstats` call counts and cumulative execution times to locate costly command groups.
6. Identify common causes: big keys, O(N) commands, long Lua scripts, oversized pipelines, server CPU saturation, persistence fork/fsync, eviction/expiration, client output buffers, and network issues.
7. Distinguish a **hot key**, **hot slot**, or imbalanced node in Redis Cluster from global Redis slowness.
8. Analyze cases where Java sees high latency while Redis SLOWLOG stays empty.
9. Set up a controlled lab experiment to generate SLOWLOG samples, inspect latency histograms, and compare end-to-end latency.
10. Write a Java Lettuce probe measuring client-side RTT and fetching INFO without confusing RTT with server execution time.
11. Build dashboards and runbooks tracking p95/p99, command rate, rejected calls, CPU, memory, network, replica lag, and error rate.
12. Choose optimizations based on diagnostic evidence, then re-measure to verify system correctness remains intact.

## 2. Sketch the Request Path Before Checking SLOWLOG

An application request typically crosses multiple layers:

```mermaid
flowchart LR
    HTTP["HTTP/API request"] --> JVM["Java thread + queues"]
    JVM --> Pool["Redis connection / event loop"]
    Pool --> Net1["Network request"]
    Net1 --> Server["Redis command execution"]
    Server --> Net2["Network response"]
    Net2 --> Decode["Codec + Java callback"]
    Decode --> HTTP2["HTTP response"]
```

A useful approximation:

\[
T_{\mathrm{client\_observed}}
\approx
T_{\mathrm{client\_queue}}
+
T_{\mathrm{network\_request}}
+
T_{\mathrm{server\_wait}}
+
T_{\mathrm{server\_execute}}
+
T_{\mathrm{network\_response}}
+
T_{\mathrm{client\_decode}}
\]

At an HTTP endpoint, you also have business logic, caches, databases, downstream services, and HTTP response framing.

Therefore:

- **SLOWLOG measures part of `T_server_execute`**, not the full response time seen by Java.
- **LATENCY monitor** records server spike categories Redis instruments, not every OS or network delay.
- **Client-side latency** includes queueing, network, and response handling; it can be high even when command execution is tiny.
- **End-to-end latency** is what reflects the user's SLA.

### 2.1. Example of Two Incidents with Identical Symptoms

**Scenario A:**

```text
HTTP p99:           450 ms
Java Redis GET p99: 420 ms
SLOWLOG:            HGETALL large-hash = 350 ms
Redis CPU:          high
```

Very likely at least one expensive server-side command is contributing to the bottleneck.

**Scenario B:**

```text
HTTP p99:           450 ms
Java Redis GET p99: 420 ms
SLOWLOG:            no entries over 10 ms
Redis GET command:  normally fast
Java GC pauses:     250 ms
Network RTT:        spiking
```

Raising `maxmemory` or optimizing `GET` will likely not solve the issue. Inspect client queues, GC, event loops, network, and response sizes.

**Principle:** before applying fixes, always confirm **where latency was measured** and **which timestamps match across metrics**.

## 3. Overview of Tools and Observability Scope

| Tool | Unit / subject | Question answered | Does not prove |
| --- | --- | --- | --- |
| `SLOWLOG GET` | Command execution, µs | Which commands ran slowly inside Redis? | Total client RTT |
| `SLOWLOG LEN` | Retained entry count | How many samples are in the buffer? | Total slow commands ever executed |
| `LATENCY LATEST` | Event latency, ms | What internal spikes has Redis seen recently? | Every request was slow |
| `LATENCY HISTORY event` | Event samples over time | How are spikes distributed over time? | Infinite history |
| `LATENCY DOCTOR` | Diagnosis from event monitor | What direction does Redis suggest? | Verified root cause |
| `LATENCY HISTOGRAM` | Command time distribution in µs (supported versions) | p95/p99 for this command type? | Network RTT / JVM latency |
| `INFO commandstats` | Calls, usec, usec/call | Which command groups consume server time? | Per-key tail latency distribution |
| `INFO latencystats` | Command percentiles when tracking | Server command p50/p99? | API p99 |
| `INFO memory/stats/clients` | Server overview | How are RAM, eviction, clients, throughput? | Root cause from one snapshot |
| `SLOWLOG + latency tracking + JVM telemetry` | Multi-layer correlation | What happened simultaneously? | Exactly-once / eventual consistency |
| `redis-cli --latency` | PING RTT between CLI and Redis | Are there spikes on the network/client path? | Real workload or CPU of all commands |
| App metrics / tracing | End-to-end request/operation | What latency do users actually suffer? | Automatic breakdown of every layer |

A complex incident usually requires **at least three metric sources:** application/client, Redis server, and infrastructure/network.

## 4. What Is SLOWLOG and What Does It Measure?

**Redis Slow Log** stores information about commands whose **execution time on the Redis server** exceeded a configured threshold. It uses a bounded in-memory buffer rather than writing every request to disk like an audit log.

What it targets is **the time needed to execute the command**, excluding network communication with the client (specifically reading the request and sending the reply over the socket).

### 4.1. Why Does This Matter?

For instance, `GET` on a 40 MB String can make the client spend a lot of time downloading/decoding the response while the key lookup itself is fast. When slowness comes primarily from **data transfer**, `SLOWLOG` may not reflect Java's wait time.

Conversely, `HGETALL` on a Hash with hundreds of thousands of fields spends heavy server time reading/building the reply, and a Lua script with a huge loop ties up Redis noticeably.

### 4.2. Not Every Command in SLOWLOG Is "Wrong"

An intentional `HGETALL` in an admin job or a scheduled migration script may appear in the log. Only when it violates SLAs, consumes disproportionate resources, or impacts other requests does it require remediation.

The goal is **reducing impact on valid workloads**, not forcing SLOWLOG empty by raising the threshold arbitrarily.

## 5. Configuring SLOWLOG: Microsecond Units

Two key settings:

```bash
redis-cli CONFIG GET slowlog-log-slower-than
redis-cli CONFIG GET slowlog-max-len
```

| Setting | Unit | Meaning |
| --- | --- | --- |
| `slowlog-log-slower-than` | **µs** | Log only commands whose execution time exceeds threshold |
| `slowlog-max-len` | **Entry count** | Cap on entries retained in Slow Log |

Examples:

```text
slowlog-log-slower-than 10000
=> 10,000 µs threshold = 10 ms

slowlog-log-slower-than 1000
=> 1,000 µs threshold = 1 ms

slowlog-log-slower-than 0
=> log every command subject to slowlog tracking

slowlog-log-slower-than -1
=> disable Slow Log
```

**Classic mistake:** setting `slowlog-log-slower-than 100` thinking it means "100 ms". Actually `100` here means **100 microseconds = 0.1 ms**.

### 5.1. Lab Configuration

```bash
redis-cli CONFIG SET slowlog-log-slower-than 1000
redis-cli CONFIG SET slowlog-max-len 256

redis-cli CONFIG GET slowlog-log-slower-than
redis-cli CONFIG GET slowlog-max-len
```

These values are illustrative for experiments. In production, setting the threshold too low rotates entries quickly, adds overhead, and risks logging more command arguments. To catch commands slower than 10 ms, start near 10000 µs and tune per SLA and traffic.

### 5.2. Raising max-len Does Not Infinitely Improve Visibility

`slowlog-max-len` is an **entry count cap**, not a time-based retention window in hours. When many commands exceed the threshold, older entries are evicted from the ring buffer.

- An empty log may mean the threshold is too high or no command crossed it.
- A short log does not prove only that many slow commands happened all day.
- Growing the buffer consumes extra memory without replacing long-term metric collection.

For multi-hour/multi-day analysis, periodically scrape SLOWLOG samples into a secure observability system, mask sensitive data, and deduplicate by entry ID.

## 6. Reading SLOWLOG GET and Understanding Each Field

```bash
redis-cli SLOWLOG GET 10
redis-cli SLOWLOG LEN
```

An entry has these main components:

```text
id:              monotonically increasing slowlog sample ID
timestamp:       Unix timestamp when the sample was logged
duration:        microseconds Redis spent executing the command
command/argv:    command name and logged arguments
client address:  client IP:port, if supported by version
client name:     client name, if supported by version
```

Redis CLI typically prints entries as nested arrays. Do not write parsers tightly coupled to an old display layout; inspect the protocol/driver API.

### 6.1. Meaning of Duration

Suppose output shows:

```text
duration = 28750
```

The unit is **µs**, so:

\[
28750\ \mu s = 28.75\ ms
\]

Not 28,750 ms and not 28,750 seconds.

### 6.2. ID Is Not a Transaction ID

The slowlog ID identifies **an entry in the log buffer**, not an order ID, distributed tracing ID, or global client request order.

To correlate commands with HTTP requests, use Java telemetry, appropriate key/operation IDs, and client names (when safe). Never rely on SLOWLOG alone to reconstruct an entire business transaction.

### 6.3. Security and Argument Completeness

Command arguments can include key names, values, or protected data, even though Redis may truncate or mask parts depending on logging/command behavior. **Never assume SLOWLOG automatically redacts all secrets.** Restrict log read permissions, mask exported telemetry, and enforce retention policies.

Arguments can be truncated, so never use SLOWLOG as a command-replay source or exact audit log.

## 7. SLOWLOG LEN and RESET: Observing vs. Clearing Data

Commands:

```bash
redis-cli SLOWLOG LEN
redis-cli SLOWLOG GET 128
redis-cli SLOWLOG RESET
```

- `LEN`: counts **currently retained** entries, not all slow commands in history.
- `GET count`: retrieves up to `count` recent entries, not necessarily all of them.
- `RESET`: clears the current slow log buffer—**does not delete Redis keys**, yet erases uncollected diagnostic evidence.

**Never run `SLOWLOG RESET` in production just to "measure fresh"** without an approved collection plan, change approval, or clear operational need. For before/after comparisons, record the starting ID, timestamp, and entry count and filter rather than wiping shared history.

## 8. LATENCY Monitor: Detecting Internal Spikes in Redis

Redis provides a **latency monitoring framework** to record latency events crossing a threshold. Unlike SLOWLOG, which focuses on **commands**, the latency monitor can track internal operations such as fork, AOF, expiration/eviction, or command events depending on version and event type.

Key setting:

```bash
redis-cli CONFIG GET latency-monitor-threshold
```

Unit: **milliseconds (ms)**.

Lab example:

```bash
redis-cli CONFIG SET latency-monitor-threshold 5
```

`5` means Redis records latency events **starting at 5 ms** per its instrumentation. `0` typically disables event latency monitoring. Check running configurations since defaults and capabilities vary across versions and managed Redis offerings.

### 8.1. Threshold Comparison Table

| Setting | Value | Unit | Interpretation |
| --- | ---: | --- | --- |
| `slowlog-log-slower-than` | 10000 | µs | Log commands taking over 10 ms |
| `latency-monitor-threshold` | 10 | ms | Track event spikes from ~10 ms |
| `slowlog-log-slower-than` | 1000 | µs | Log commands taking over 1 ms |
| `latency-monitor-threshold` | 1 | ms | Track events from ~1 ms |

They are not identical even at the same numeric threshold. One records **command entries**, while the other records **event time series**.

### 8.2. Missing Events When the Monitor Is Disabled

If `latency-monitor-threshold=0`, `LATENCY LATEST`/`HISTORY` will lack event data. **Never** conclude Redis had zero spikes simply because LATENCY output is empty without checking configuration.

## 9. LATENCY LATEST, HISTORY, GRAPH, and DOCTOR

Core commands:

```bash
redis-cli LATENCY LATEST
redis-cli LATENCY HISTORY command
redis-cli LATENCY GRAPH command
redis-cli LATENCY DOCTOR
```

Note that `command` in `LATENCY HISTORY command` is **the latency monitor event name**, not a specific Redis command like `GET` or `HGETALL`. Actual event names depend on version and instrumented events.

### 9.1. How to Read LATENCY LATEST

An event typically shows:

- **Event name:** e.g., `command`, `fork`, or another internal event name.
- **Timestamp of the latest sample.**
- **Latency of the latest sample**, in ms.
- **Max latency** recorded for that event in the monitor.

Do not confuse max event latency with the p99 of all commands or the highest latency users saw. The latency monitor holds **bounded event samples**, not one row per request.

### 9.2. LATENCY HISTORY

```bash
redis-cli LATENCY HISTORY fork
redis-cli LATENCY HISTORY command
```

If an event has history, correlate timestamps with:

- Background RDB snapshots or AOF rewrites.
- Application-reported p99 surges.
- Shifts in client counts, timeouts, or evictions.
- Deployments or traffic pattern changes.

For events that never triggered, the command returns empty; never assume every event name appears in every Redis release.

### 9.3. LATENCY GRAPH

```bash
redis-cli LATENCY GRAPH command
```

Displays event history in the terminal as an ASCII chart. Handy for quick spot checks; for long-term multi-node comparisons, export metrics/histograms to your monitoring stack.

### 9.4. LATENCY DOCTOR

```bash
redis-cli LATENCY DOCTOR
```

Redis analyzes captured monitor events to output diagnostic hints/recommendations. **DOCTOR is not proof of root cause**; suggestions miss network/JVM latency and are unhelpful if monitoring is off, thresholds are too high, or no qualifying events occurred.

### 9.5. LATENCY RESET

```bash
redis-cli LATENCY RESET
```

Resets event monitor history (optionally scoped to specific events per CLI syntax), **without deleting keyspace data**. Since it wipes in-memory diagnostics, use it only in labs or agreed measurement windows.

`LATENCY RESET` **does not reset `INFO commandstats` or command latency-tracking histograms**; those belong to separate mechanisms.

## 10. LATENCY HISTOGRAM and INFO latencystats

Redis 7.0+ includes **command latency tracking** for histograms and percentiles. Commands/configs:

```bash
redis-cli CONFIG GET latency-tracking
redis-cli CONFIG GET latency-tracking-info-percentiles
redis-cli LATENCY HISTOGRAM
redis-cli LATENCY HISTOGRAM GET
redis-cli INFO latencystats
```

**Crucial distinction:**

- `LATENCY HISTORY command`: shows samples of the **monitor event** named `command`, governed by `latency-monitor-threshold`.
- `LATENCY HISTOGRAM GET`: shows the execution latency distribution of **the GET command** accumulated by command-latency tracking per version.
- `INFO latencystats`: command execution percentiles when tracking is enabled, per configured percentile list.

Do not see an empty `LATENCY HISTORY` and assume `LATENCY HISTOGRAM` is also empty: the two mechanisms are configured independently.

### 10.1. Reading and Interpreting Histograms

Histogram data shows command latency sample counts across **buckets** in the tracking system. It helps spot:

- Most GETs are fast yet a long tail exists.
- HGETALL is costlier than HMGET for the workload.
- EVAL/scripts occasionally run long.
- A command group behaves abnormally across versions/deployments.

Server-side histograms **exclude full network RTT and Java GC**, so never equate them with API p99.

### 10.2. INFO latencystats

```bash
redis-cli INFO latencystats
```

On supporting versions, output contains fields like:

```text
latency_percentiles_usec_get:p50=...,p99=...,p99.9=...
latency_percentiles_usec_hgetall:p50=...,p99=...
```

These strings are **format examples**, not live measurements. The unit in the field name is **µs**. If fields are missing, verify `latency-tracking`, Redis version, and whether that command type actually received samples.

### 10.3. One Percentile Never Tells the Whole Story

If `GET` p99 is 200 µs while Java client p99 is 80 ms, the gap likely comes from queueing/network/response transfer/JVM. If `HGETALL` p99 is high yet rarely called, check whether it aligns with spikes and hits critical requests.

**Always evaluate histograms alongside call counts, payloads, concurrency, and observation duration.**

## 11. INFO commandstats: Which Commands Consume Server Time?

```bash
redis-cli INFO commandstats
```

Redis tracks command groups with fields such as:

```text
cmdstat_get:calls=...,usec=...,usec_per_call=...
cmdstat_hgetall:calls=...,usec=...,usec_per_call=...
cmdstat_eval:calls=...,usec=...,usec_per_call=...
```

| Field | Meaning |
| --- | --- |
| `calls` | Command invocations in the stats period |
| `usec` | Total microseconds spent executing the command |
| `usec_per_call` | Average microseconds per call |
| Error/rejected fields if present | Distinguish commands that failed to complete normally |

`usec_per_call` is in **µs/call**, not ms. A command averaging 50 µs called 100 million times still consumes huge aggregate CPU/time. Conversely, a 5 ms command called once might represent a single spike needing context.

### 11.1. From Cumulative Counters to Windowed Rates

`INFO commandstats` is cumulative. To see the last 5 minutes, compute deltas:

\[
\text{calls/s}
=\frac{\text{calls}(t_2)-\text{calls}(t_1)}{t_2-t_1}
\]

\[
\text{server-usec/s}
=\frac{\text{usec}(t_2)-\text{usec}(t_1)}{t_2-t_1}
\]

Condition: `t_1` and `t_2` belong to the same counter epoch. Redis restarts or `CONFIG RESETSTAT` reset counters downward; monitoring must handle resets rather than emitting negative throughput.

### 11.2. Good Average Does Not Mean Good Tail

Suppose 999 GETs take 50 µs and one takes 100 ms. The average stays relatively low while **a critical request** suffers a 100 ms spike and potential head-of-line blocking.

Therefore, combine:

- `INFO commandstats` to locate commands driving **total cost**.
- `LATENCY HISTOGRAM` to inspect **distribution/tail**.
- `SLOWLOG` to catch **specific slow invocations**.
- Client tracing to see **which requests were affected**.

## 12. INFO stats, memory, clients, and persistence

Not every bottleneck shows up as an obviously slow command.

### 12.1. INFO stats

```bash
redis-cli INFO stats
```

Key fields depending on version:

- `instantaneous_ops_per_sec`: recent estimated ops/sec.
- `total_commands_processed`: cumulative processed commands.
- `keyspace_hits`/`keyspace_misses`: Redis-side cache hit/miss behavior.
- `expired_keys`/`evicted_keys`: expiration/eviction activity.
- `rejected_connections` and error replies: signs of overload or connection limits.
- Network input/output bytes reported in `INFO`.

High ops/s **alone** does not prove Redis is slow. Compare against CPU, command mix, payload size, queues, and SLOs.

### 12.2. INFO memory

```bash
redis-cli INFO memory
redis-cli MEMORY STATS
```

Commonly useful fields:

- `used_memory`, `used_memory_rss`, `maxmemory`.
- `mem_fragmentation_ratio` and allocator stats.
- `lazyfree_pending_objects`: objects queued for background freeing.
- Overheads/buffers depending on version.

When `evicted_keys` surges, cache hit rate drops, and p99 rises, suspect **memory pressure + cache stampede** rather than slow `GET` lookups.

### 12.3. INFO clients and CLIENT LIST

```bash
redis-cli INFO clients
redis-cli CLIENT LIST
```

Inspect total clients, blocked clients, input/output buffers, and connection states where exposed. A slow-reading client swells output buffers; opening new connections per request burns resources.

`CLIENT LIST` can expose internal IPs/metadata. Keep raw output out of public tickets/logs if sensitive.

### 12.4. INFO persistence

```bash
redis-cli INFO persistence
```

Check RDB background saves, AOF rewrite/fsync status, I/O errors, and persistence progress. Spikes when Redis `fork`s a child process or AOF fsync stalls appear in the latency monitor while SLOWLOG records zero slow commands.

**Never disable production persistence just to improve p99** without evaluating data-loss/RPO risk.

## 13. Bottleneck #1: O(N) Commands, Big Keys, and Returning Too Much Data

Many Redis commands are fast, yet not all are O(1), and **scanned/returned element counts** make commands expensive.

### 13.1. Commands to Audit

| Pattern | Risk | Alternative to evaluate |
| --- | --- | --- |
| `KEYS *` on large keyspace | Scans entire keyspace in one call | Cursor-based `SCAN` in batches |
| `HGETALL hugeHash` | Returns all fields/values | `HMGET` needed fields, `HSCAN` when iterating |
| `SMEMBERS hugeSet` | Returns entire Set | `SSCAN` or paginated design |
| `LRANGE list 0 -1` | Returns very long List | Bound ranges and paginate |
| `ZRANGE zset 0 -1` | Returns many Sorted Set members | Small pages/rank ranges |
| `SORT` on large data | Heavy CPU/memory work | Maintain fitting Sorted Set/index |
| `SUNION` / `SINTER` on large Sets | Heavy CPU/memory in element count | Shrink operands/batches, change query model |
| Multi-command `EVAL`/Function | Long logic executing on Redis | Bound work, move non-atomic work outside |
| `DEL` on large objects | Freeing many allocations | Evaluate `UNLINK` and lazy freeing |

This list provides **investigation leads**, not a claim every call to these commands is slow. Verify actual data sizes and call rates.

### 13.2. The HGETALL Case

Originally the app runs:

```bash
redis-cli HGETALL account:42:metadata
```

Yet Java only needs two fields:

```bash
redis-cli HMGET account:42:metadata name tier
```

If the Hash holds hundreds of thousands of fields, switching that workload to `HMGET` slashes server work, network payload, and Java decoding. Still, never swap an intentional full-export `HGETALL` with an arbitrary `HMGET` that drops needed business fields.

### 13.3. SCAN Is Not an Atomic Snapshot

`SCAN` breaks iteration into chunks, yet can return duplicates and obeys specific guarantees when keys mutate mid-scan. When used for cleanup/diagnostics, manage cursors, batches, and concurrency. Redis Cluster requires scanning each primary appropriately.

## 14. Bottleneck #2: Lua Scripts, MULTI/EXEC, and Blocking Commands

Lua scripts or Redis Functions run multiple steps in one execution context. They protect atomicity, yet **long-running scripts tie up Redis**.

### 14.1. Symptoms

- `SLOWLOG` contains long `EVAL`, `EVALSHA`, or `FCALL` calls.
- Other commands see latency spikes at the exact same timestamps.
- High Redis CPU or `command` events in the LATENCY monitor.
- Java traces show many requests waiting on Redis even for tiny GETs.

### 14.2. Mitigations

1. Count commands invoked inside the script and elements scanned.
2. Avoid looping over hundreds of thousands of keys in a single EVAL.
3. Keep the **atomic read-check-write** core as short as possible.
4. Move non-atomic work into batches or background tasks.
5. Use built-in multi-element commands when semantics fit.
6. Test latency under realistic concurrency and measure other clients' p99.

**Never** "optimize" by breaking atomicity on inventory, quota, or payment logic. Optimize slow scripts **while preserving strict consistency**.

### 14.3. Blocking Commands

`BLPOP`, `BRPOP`, and `XREAD BLOCK` are designed to **wait for data** per command semantics. One client waiting on `BLPOP` does not mean "Redis is executing slowly and blocking everyone" like a long Lua script.

Distinguish:

- **Protocol blocking wait for data** (waiting for an item/stream entry).
- **Server execution blocking** caused by a CPU-heavy command.
- **Client timeout** while waiting per application timeout config.

Inspect `blocked_clients`/client state alongside command semantics rather than blaming every long BLPOP duration on a performance bug.

## 15. Bottleneck #3: Deep Pipelining, Many Connections, and Output Buffers

Pipelining cuts round-trips for independent commands, yet overly large batches still create pressure.

### 15.1. Observable Effects

- Many commands queued on one connection.
- Redis builds many replies, growing output buffers.
- Java holds thousands/millions of incomplete futures.
- Sockets/network saturate, triggering read/write backpressure.
- One huge reply delays subsequent replies on the wire.
- Throughput rises while latency-sensitive p99 degrades.

```text
Batch 16 commands  -> lower RTT overhead than sequential
Batch 256 commands -> throughput may increase
Batch 100k commands -> can trigger queue/RAM spikes
```

These illustrate trends, **not benchmarks**. Optimal batch size depends on RTT, response size, concurrency, client/server hardware, and SLA limits.

### 15.2. SLOWLOG Can Stay Empty When Wait Happens Outside Server Execution

If individual `GET`s take tens of microseconds while Java spends 200 ms waiting to receive 50,000 replies, SLOWLOG may show nothing slow. Inspect queue depths, connection flushing, network bytes, output buffers, and decode times.

### 15.3. Operational Mitigations

- Cap `maxCommandsPerBatch` and `maxInFlight`.
- Estimate **total response bytes**, not just command count.
- Enforce backpressure when Java queues or Redis output buffers grow.
- Isolate heavy commands from latency-sensitive request paths.
- Evaluate multi-item commands `MGET`/`HMGET` when fitting.
- Never blindly retry batches containing `INCR`/`LPUSH` after unknown-outcome timeouts.

## 16. Bottleneck #4: Memory, Eviction, Expiration, and Lazy Freeing

A cache nearing `maxmemory` looks different from an instance slowed by HGETALL:

- `evicted_keys` surges, cache hit rate drops.
- Requests fall back to the database, raising end-to-end latency.
- Memory fragmentation or Redis RSS nears OS limits.
- Synchronized TTL expiries trigger cache stampedes.
- Synchronous `DEL`, expiration, or eviction of giant objects spikes latency.
- Large lazyfree backlogs keep memory high even after keys vanish from the keyspace.

### 16.1. Read Each Metric Accurately

| Metric | Indication | Do not conclude |
| --- | --- | --- |
| `used_memory` near `maxmemory` | Redis approaching memory limit | All commands are CPU-slow |
| `evicted_keys` climbing rapidly | Cache pressure/eviction | Caused by one `GET` command |
| `expired_keys` surging | Heavy key expiration | Redis has an exact real-time TTL scheduler |
| `lazyfree_pending_objects` high | Objects queued for freeing | OS RAM will drop immediately |
| `used_memory_rss` > `used_memory` | Resident/allocator overhead | Definite memory leak |
| `keyspace_misses` rising | High cache miss rate | Backend database is unaffected |

### 16.2. UNLINK Does Not Solve Every Bottleneck

Replacing `DEL bigKey` with `UNLINK bigKey` keeps freeing off the main thread, yet background RAM/CPU work still happens. If the main bottleneck is **the database choking on thousands of cache misses**, you need TTL jitter, single-flight, prewarming, and capacity—not just UNLINK.

## 17. Bottleneck #5: Fork, RDB, AOF, and Infrastructure

Redis can experience latency spikes due to:

- `fork` spawning a background child for RDB/AOF rewrite.
- Copy-on-write swelling RSS during heavy writes.
- Slow disk fsync/I/O for AOF.
- Swap/page faults or OS memory pressure.
- Host CPU contention from co-located processes/containers.
- Network packet loss, retransmissions, TLS, or bandwidth caps.

### 17.1. Correlate LATENCY Events with INFO persistence

```bash
redis-cli LATENCY LATEST
redis-cli LATENCY HISTORY fork
redis-cli INFO persistence
redis-cli INFO memory
redis-cli INFO cpu
```

If `fork` events spike right when p99 rises and RDB background save / AOF rewrite is active, that is a **plausible hypothesis** to verify via fork duration, COW, disk/host metrics, and workload shifts.

**Never** conclude fork is root cause just because an event occurred the same day. Require aligned timestamps, event ordering, and measurable tests/mitigations.

### 17.2. Host Intrinsic Latency

Redis CLI offers `--intrinsic-latency` to detect pauses caused by **the scheduler/host** on the machine running the CLI:

```bash
redis-cli --intrinsic-latency 15
```

`15` is the measurement duration in seconds per CLI syntax. It **makes no network requests to Redis** and actively consumes CPU while running, so execute only on test hosts or under proper diagnostic procedures. Never confuse it with `redis-cli --latency`, which measures PING round-trips to a Redis server.

### 17.3. Redis Is Fast Yet the Container Is Still Slow

A CPU-throttled or cgroup-constrained container can starve the event loop of CPU cycles. SLOWLOG/LATENCY data are only part of the picture; also inspect cgroup CPU throttling, host load, memory pressure, and pod/container networking.

## 18. Bottleneck #6: Redis Cluster and Replication

In Redis Cluster, an API can hit multiple primaries, each keeping its **own `SLOWLOG` and `LATENCY`**. Cluster averages may look healthy while one shard burns hot.

### 18.1. Never Inspect Only One Seed Node

```text
Primary A: 80,000 ops/s, high CPU, high GET p99
Primary B: 10,000 ops/s, healthy
Primary C: 12,000 ops/s, healthy

Checking only B falsely suggests Redis is healthy.
```

You must:

- Collect `INFO`, SLOWLOG, and LATENCY from **every relevant primary**.
- Inspect slot ownership and hot keys/hash tags.
- Separate client `MOVED`/`ASK` redirects during reshard/failover from slow server commands.
- Monitor individual shards and replicas, not just aggregate ops.

### 18.2. Cross-Slot and Topology Refresh

`CROSSSLOT` errors stem from **key naming** in multi-key commands, not slow servers needing more CPU. `MOVED`/`ASK` are redirects during topology shifts; excessive redirects and retries raise Java latency even when Redis commands execute quickly.

Lettuce Cluster needs proper topology refresh/redirect handling; never point a standalone `RedisClient` at one IP and claim you measured Redis Cluster.

### 18.3. Replica Lag and Stale Reads

If an API reads from replicas, requests may see stale data when replicas lag. That is a **consistency/replication lag** problem that does not appear in the primary's SLOWLOG.

Full synchronization consumes heavy network/CPU/RAM and raises latency; monitor `INFO replication`, offsets, RDB sync progress, and network stats.

## 19. Redis CLI Practice: A Minimal Diagnostic Command Set

When Redis seems slow, first confirm the right endpoint and run non-destructive read commands:

```bash
redis-cli -h 127.0.0.1 -p 6379 PING
redis-cli -h 127.0.0.1 -p 6379 INFO server
redis-cli -h 127.0.0.1 -p 6379 INFO stats
redis-cli -h 127.0.0.1 -p 6379 INFO commandstats
redis-cli -h 127.0.0.1 -p 6379 INFO latencystats
redis-cli -h 127.0.0.1 -p 6379 INFO memory
redis-cli -h 127.0.0.1 -p 6379 INFO clients
redis-cli -h 127.0.0.1 -p 6379 INFO persistence

redis-cli -h 127.0.0.1 -p 6379 SLOWLOG GET 10
redis-cli -h 127.0.0.1 -p 6379 LATENCY LATEST
redis-cli -h 127.0.0.1 -p 6379 LATENCY DOCTOR
redis-cli -h 127.0.0.1 -p 6379 LATENCY HISTOGRAM
```

### 19.1. Record Measurement Context

Every capture should record:

```text
timestamp UTC / timezone
Redis node address + role
Redis version
command/latency configuration
p50/p95/p99 client request latency
ops/s, command mix, error rate
memory/RSS/maxmemory, CPU
replication/persistence/failover state
recent deploy/config changes
```

Without timestamps and node identity, a SLOWLOG line from node A at 10:00 cannot be aligned with API p99 on node B at 10:20.

### 19.2. Security Notes

`SLOWLOG GET` and `CLIENT LIST` can expose command arguments or client addresses. Enforce least-privilege read ACLs, mask sensitive keys/values, and never paste raw output into public tickets.

`CONFIG SET` may be disabled on managed Redis; do not mistake a permission error for a performance bug.

## 20. Docker Lab: Generating SLOWLOG Samples Safely Without Touching Real Data

Run this lab on a host with Docker, completely isolated from application Redis instances. Image `redis:7.4` is a fixed illustrative version, not a claim it is the newest release.

### Step 1. Start an Isolated Container

```bash
docker run -d --name redis-perf-lab \
  -p 127.0.0.1:6392:6379 \
  redis:7.4 redis-server --save "" --appendonly no
```

Do not expose the Redis port to the Internet; this lab disables security/persistence, so **never store important data in it**.

### Step 2. Verify Version and Thresholds

```bash
docker exec redis-perf-lab redis-cli INFO server
docker exec redis-perf-lab redis-cli CONFIG GET slowlog-log-slower-than
docker exec redis-perf-lab redis-cli CONFIG GET slowlog-max-len
docker exec redis-perf-lab redis-cli CONFIG GET latency-monitor-threshold
docker exec redis-perf-lab redis-cli CONFIG GET latency-tracking
```

### Step 3. Lab-Only: Log Every Command to Inspect Entry Structure

```bash
docker exec redis-perf-lab redis-cli CONFIG SET slowlog-log-slower-than 0
docker exec redis-perf-lab redis-cli CONFIG SET slowlog-max-len 256
docker exec redis-perf-lab redis-cli CONFIG SET latency-monitor-threshold 1
```

`slowlog-log-slower-than 0` is **extremely verbose**; use only in low-load labs. Never copy this setting to production.

### Step 4. Seed Data and Run Sample Commands

```bash
docker exec redis-perf-lab redis-cli SET demo:perf:greeting hello
docker exec redis-perf-lab redis-cli HSET demo:perf:profile:42 \
  name Linh tier gold points 100
docker exec redis-perf-lab redis-cli HMGET demo:perf:profile:42 name tier
docker exec redis-perf-lab redis-cli GET demo:perf:greeting
docker exec redis-perf-lab redis-cli PING
```

To build a moderate Hash on the **Redis lab**:

```bash
docker exec redis-perf-lab redis-cli EVAL \
  "for i=1,2000 do redis.call('HSET',KEYS[1],'field:'..i,'value:'..i) end; return redis.call('HLEN',KEYS[1])" \
  1 demo:perf:large-hash

docker exec redis-perf-lab redis-cli HGETALL demo:perf:large-hash
```

`HGETALL` prints thousands of lines to the terminal; redirect output in the lab shell if desired. Never expand the EVAL loop to millions of items on a shared Redis. Lua scripts running many commands block the server while executing.

### Step 5. Read SLOWLOG

```bash
docker exec redis-perf-lab redis-cli SLOWLOG GET 20
docker exec redis-perf-lab redis-cli SLOWLOG LEN
```

Because threshold = 0, eligible commands are logged, even very fast ones. Inspect IDs, timestamps, durations in µs, and arguments. Do not assume a fixed duration, as lab hardware and load vary.

### Step 6. Read LATENCY and Histograms

```bash
docker exec redis-perf-lab redis-cli LATENCY LATEST
docker exec redis-perf-lab redis-cli LATENCY DOCTOR
docker exec redis-perf-lab redis-cli LATENCY HISTOGRAM GET HGETALL EVAL
docker exec redis-perf-lab redis-cli INFO latencystats
docker exec redis-perf-lab redis-cli INFO commandstats
```

If `LATENCY LATEST` is empty while command histograms have data, there is no contradiction: no instrumented event exceeded the monitor threshold during the test.

### Step 7. Observe Network RTT via redis-cli

Run from the **host machine** with `redis-cli` or using the CLI inside the container:

```bash
redis-cli -h 127.0.0.1 -p 6392 --latency
```

The tool runs until stopped with `Ctrl+C`. This measures CLI PING RTT, not `HGETALL` p99 or Java endpoint SLAs.

### Step 8. Clean Up Lab

```bash
docker rm -f redis-perf-lab
```

Run only if you own this container and no other tasks rely on it.

## 21. Benchmarks: Turning Hypotheses into Measurements

Every optimization needs **before-and-after** measurements under conditions as close to reality as possible.

### 21.1. Basic Redis Benchmark

Lab-only:

```bash
redis-benchmark -h 127.0.0.1 -p 6392 \
  -n 100000 -c 50 -P 1 -t get,set -q

redis-benchmark -h 127.0.0.1 -p 6392 \
  -n 100000 -c 50 -P 16 -t get,set -q
```

- `-n`: target total test requests.
- `-c`: concurrent benchmark clients/connections.
- `-P`: pipelining depth, illustrating RTT impact.
- `-t`: benchmark command group; does not simulate an entire app automatically.
- `-q`: quiet summary output.

**Never run a 100,000-request benchmark on production Redis or shared instances.** Benchmarks generate real load and can cause SLA violations.

### 21.2. Which Variables Must Stay Constant?

- Same dataset, key sizes, and data types.
- Same request concurrency, RTT, network region.
- Same Redis version, persistence/replication mode, and CPU quota.
- Same cache hit rate when benchmarking read-through paths.
- Same payloads and Java serialization path.
- Same warm-up duration and p95/p99 collection method.
- No two competing benchmarks running simultaneously.

### 21.3. Key Measurements

| Metric | Meaning |
| --- | --- |
| Throughput ops/s | Command completion rate under load |
| App requests/s | Real API capacity, distinct from Redis ops/s |
| Client p50/p95/p99 | Application-side experience |
| Server command p50/p99 | Redis processing time per histogram |
| Error/timeout/retry rate | Result reliability |
| Bytes in/out | Network/serialization impact |
| CPU user/system | Redis and host busyness |
| Memory/RSS/eviction | Headroom and pressure |
| Replication/persistence spikes | Background load affecting latency |
| GC pause/event-loop lag | Java-side bottlenecks |

Never pick a "best" config solely for highest throughput if p99 or error rate violates SLAs.

## 22. Java Lettuce: Measuring Client RTT and Reading INFO

This Java 17/Lettuce snippet fetches a few `INFO` sections and measures **100 `PING` round-trips from Java**. It illustrates separating client metrics from server metrics—not a capacity-planning benchmark.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class RedisLatencyProbe {
    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create("redis://127.0.0.1:6392");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            // Warm-up: avoid mixing initial connection/JIT with samples.
            for (int i = 0; i < 20; i++) {
                redis.ping();
            }

            List<Long> roundTripsMicros = new ArrayList<>(100);
            for (int i = 0; i < 100; i++) {
                long begin = System.nanoTime();
                redis.ping();
                long elapsedNanos = System.nanoTime() - begin;
                long elapsedMicros =
                        TimeUnit.NANOSECONDS.toMicros(elapsedNanos);
                roundTripsMicros.add(elapsedMicros);
            }

            Collections.sort(roundTripsMicros);
            System.out.println("PING client RTT p50 (us) = " +
                    percentile(roundTripsMicros, 0.50));
            System.out.println("PING client RTT p95 (us) = " +
                    percentile(roundTripsMicros, 0.95));
            System.out.println("PING client RTT p99 (us) = " +
                    percentile(roundTripsMicros, 0.99));

            // INFO observes server-side state, not HTTP latency.
            System.out.println(redis.info("commandstats"));
            System.out.println(redis.info("latencystats"));
            System.out.println(redis.info("memory"));
            System.out.println(redis.info("clients"));
        } finally {
            client.shutdown();
        }
    }

    private static long percentile(List<Long> sorted, double quantile) {
        int index = Math.max(
                0,
                (int) Math.ceil(quantile * sorted.size()) - 1
        );
        return sorted.get(Math.min(index, sorted.size() - 1));
    }
}
```

### 22.1. Reading the Results Properly

- `PING` RTT covers Java → network → Redis → network → Java, not server GET latency.
- `100` samples over loopback **cannot** represent production, and p99 is overly sensitive to one outlier.
- `TimeUnit.NANOSECONDS.toMicros` truncates down to microseconds; very fast samples may print 0 µs, which does not mean literally zero time elapsed.
- Measure from the real host/region/service; local containers differ from production topology.
- To measure GET/HMGET, replace PING with commands matching real key sizes, cache hit rates, and codecs; never extrapolate `PING p99` to every operation.
- Collect Redis histograms concurrently per node and compare against Java RTT to pinpoint where gaps arise.

### 22.2. SLOWLOG in Java and Large Environments

Lettuce exposes APIs for many admin commands, though return types and support vary across versions/drivers. In production, use a **least-privilege read collector** and metric exporter rather than having every HTTP request invoke `SLOWLOG GET` and parse entries.

Never enable `MONITOR` or SLOWLOG threshold 0 from an application server whenever requests slow down: that is invasive diagnostics and can slow the system down further.

## 23. Case Study A: HGETALL Driving Up p99

**Symptoms:**

- Java endpoint `GET /user/42` occasionally takes 180 ms.
- `SLOWLOG GET` shows `HGETALL user:42:full` running for tens of milliseconds.
- `INFO commandstats` shows elevated total usec and mean for `hgetall`.
- Outbound network rises because replies contain tens of thousands of fields.

### 23.1. Hypothesis

The app requests the entire Hash despite using only a few fields; server processing and payload scale with element count.

### 23.2. Mitigations

- Switch to `HMGET` if the business logic needs only specific fields.
- Maintain a dedicated materialized view/projection cache for the endpoint.
- For admin tasks needing every field, use cursor-based `HSCAN` in batches.
- Add size caps/alerts for big Hashes so one record cannot grow unboundedly.
- Re-measure Redis command and Java endpoint p99.

### 23.3. What Not to Do

Simply raising `slowlog-log-slower-than` from 10 ms to 100 ms so entries disappear. That **only alters observability**, not execution time.

## 24. Case Study B: Fast Redis Command, Slow Java Redis GET

**Symptoms:**

```text
Redis GET histogram p99: 120 us
SLOWLOG: no GET > 10 ms
Java GET p99: 70 ms
Java event loop lag: rising
Network/response volume: rising
```

### 24.1. Priority Hypotheses

1. Java event loop or callbacks blocked by heavy synchronous logic.
2. Connection pool/queue overloaded or constantly opening new connections.
3. Network/TLS/packet loss along the service-to-Redis path.
4. Client receives huge replies whose decoding burns CPU/GC.
5. Overly deep pipelining forcing clients to wait on many replies.
6. One specific Cluster node is slow while the dashboard inspects a different node.

### 24.2. Verification Steps

- Measure PING RTT from **the same network** as the Java service.
- Inspect Java GC pauses, thread dumps, event-loop lag, and Netty queues.
- Read Redis `INFO clients`, output buffers, and `INFO stats`.
- Compare Redis command p99 on **the exact node** with Java p99 for **the exact command and time window**.
- Test capping concurrency/batch sizes and see if latency improves.
- Verify the service isn't pointing a standalone client at Redis Cluster.

### 24.3. Conclusion

**An empty SLOWLOG does not prove Redis is unrelated**, yet it rules out "a single GET command itself burned 70 ms of Redis CPU" when histograms and supporting evidence confirm low server execution time.

## 25. Case Study C: Spikes from Fork/AOF, Not HGETALL

**Symptoms:**

- Periodic 200 ms spikes on some requests.
- `LATENCY HISTORY fork` or persistence events align closely with spike timestamps.
- `INFO persistence` shows `rdb_bgsave_in_progress`/`aof_rewrite_in_progress` active during those windows.
- SLOWLOG shows no corresponding long-running command.

### 25.1. Diagnosis

Verify:

- RDB/AOF rewrite schedule and fork duration.
- Redis free/used/RSS/COW memory.
- Host CPU, disk I/O, cgroup throttling.
- Write frequency while the child process runs.
- Replica network/disk if full syncs also trigger.

### 25.2. Candidate Mitigations

- Add RAM headroom, reduce fragmentation/COW, or reschedule heavy background jobs.
- Tune persistence in staging aligned with RPO goals.
- Shrink oversized data, split workloads/shards where needed.
- Avoid triggering simultaneous full syncs / RDB rewrites during peak traffic.
- Re-measure **app p99 and durability metrics**.

**Never disable production AOF/RDB just to erase latency events** while ignoring data-loss risks.

## 26. Decision Diagram: Layered Investigation

```mermaid
flowchart TD
    Start["App reports Redis slow"] --> Client["Measure Java p95/p99<br/>by command/node"]
    Client --> Slow{"Does SLOWLOG show commands<br/>taking many ms at same time?"}
    Slow -->|"Yes"| Cmd["Check data size, big keys,<br/>O(N), Lua, blocking"]
    Slow -->|"No or unclear"| Hist{"Does server command histogram<br/>have a high tail?"}
    Hist -->|"Yes"| Server["Check CPU, queueing,<br/>persistence, memory, hot shard"]
    Hist -->|"No"| Network["Check network RTT,<br/>Java GC, event loop,<br/>pools/queues/output buffers"]
    Cmd --> Evidence["Gather INFO/LATENCY<br/>and traces at exact timestamp"]
    Server --> Evidence
    Network --> Evidence
    Evidence --> Fix["Change one factor with control"]
    Fix --> Verify["Compare p99, throughput,<br/>errors, and correctness before/after"]
```

### 26.1. Questions Never to Skip

1. Which command, key, node, and timestamp exhibited the latency?
2. Did Redis/driver versions, Java deploys, or traffic shift?
3. Is Redis CPU high, or is host CPU throttling?
4. Are there O(N) commands, big keys, or long-running scripts?
5. Did fork/RDB/AOF/repl full sync happen at the exact time?
6. Did memory hit `maxmemory`, or did eviction/expired/misses climb?
7. Does Java have GC/event-loop lag or backed-up pipeline queues?
8. Did network RTT or retransmits rise between service and Redis?
9. Does Cluster show hot shards/slots or unusual MOVED/ASK/retries?
10. Does the proposed fix preserve correctness, TTLs, transactions, and durability?

## 27. Recommended Dashboard and Runbook

### 27.1. Minimum Metric Table

| Group | Metric / unit | Question asked |
| --- | --- | --- |
| API | request p50/p95/p99 ms, error % | What are users experiencing? |
| Java Redis client | per-command RTT ms, queue depth, timeouts | Is time lost before/after the server? |
| Redis command | SLOWLOG µs, histogram µs, INFO usec/call | Which command groups are slow? |
| Redis workload | ops/s, calls/s per command | How did the workload shift? |
| Network | bytes/s, RTT, retransmits | Is the network saturated or payload huge? |
| CPU | Redis/host CPU, throttling | Does the event loop get enough CPU? |
| Memory | used_memory, RSS, maxmemory, eviction | Is there RAM pressure or cache miss surges? |
| Persistence | fork/AOF/RDB events, COW/disk | Do spikes align with background tasks? |
| Replication | link, lag, full/partial sync | Are read replicas stale or generating load? |
| Cluster | per-primary p99/CPU/slots/hot keys | Is any shard imbalanced? |
| JVM | GC pauses, event loop lag, connection pool | Is the bottleneck inside the client? |

Retain **node labels, Redis role, environment, timestamps, and versions** so incompatible samples are never mixed.

### 27.2. Writing an Incident Report

A report should include:

```text
Impact:
  Which API? p99 rose from what to what? error rate?
Timeline:
  Since when? Any deploys/failovers/resharding/persistence?
Evidence:
  SLOWLOG IDs + duration, LATENCY events, INFO deltas
  Java RTT/GC, network, CPU, memory, command mix
Hypothesis:
  Why does evidence support this root cause?
Mitigation:
  What changed, what are stop/rollback conditions?
Validation:
  p95/p99/throughput/errors after change
  Were correctness/durability/TTL/consistency preserved?
```

Never take one SLOWLOG screenshot and declare a confirmed root cause without checking the other layers.

## 28. Common Diagnostic Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| `SLOWLOG` is empty so Redis has zero latency | Excludes network/queues and uses a threshold | Check LATENCY, histograms, client/host metrics |
| Setting slowlog threshold 100 expecting 100 ms | Actual unit is µs | Convert 100 ms = 100000 µs |
| Setting latency monitor 1000 expecting 1000 µs | Unit is ms | 1000 means 1 second |
| Using `LATENCY HISTORY command` like `LATENCY HISTOGRAM GET` | Event history differs from command histograms | Check event names vs. commands |
| Comparing Java GET p99 with HGETALL histogram | Different workloads/measurement boundaries | Match command, node, and time window |
| Treating INFO `usec_per_call` as p99 | It is a mean | Use histograms and SLOWLOG |
| Setting SLOWLOG 0 in production for hours | Overhead, rapid ring wrap, data exposure risk | Set threshold per SLA, control scraping |
| Running `MONITOR` on busy production | Heavy cost/volume, leaks sensitive data | Use INFO/SLOWLOG/metrics |
| Checking only a Cluster seed node | Hot shards elsewhere go unnoticed | Collect from all relevant primaries/replicas |
| Treating waiting BLPOP like a CPU-heavy script | Blocking wait differs from server execution | Inspect command semantics and `blocked_clients` |
| Optimizing p99 by disabling AOF | Risks losing durability | Measure and decide per RPO/RTO |
| Raising `maxmemory` to cure every slow request | Many bottlenecks are unrelated to memory | Check eviction/RSS/CPU/network |
| Retrying every Redis timeout | Side effects may have executed | Idempotency/reconciliation |
| Benchmarking 10-byte String and extrapolating to 1 MB Hash | Unrepresentative workload | Test matching key size/type/codec |
| Using SLOWLOG output as an audit log | Bounded buffer, argv can truncate | Maintain a dedicated durable audit system |
| Skipping measurement after optimizing | Misses regressions | Compare SLO, throughput, errors, CPU, and correctness |

## 29. Self-Check Questions with Answers

**Q1.** How many milliseconds is `slowlog-log-slower-than 2000`?

**Answer:** 2000 µs = **2 ms**.

**Q2.** Does `latency-monitor-threshold 20` mean 20 microseconds?

**Answer:** No. The latency monitor threshold unit is **20 ms**.

**Q3.** Java client GET takes 120 ms while SLOWLOG shows no GETs. Can we conclude Redis could never be involved in the slowdown?

**Answer:** No. SLOWLOG only logs command execution above threshold; network, queues, GC, output buffers, and internal events can all raise RTT.

**Q4.** Are `LATENCY HISTORY command` and `LATENCY HISTOGRAM GET` the same measurement?

**Answer:** No. `HISTORY command` is an event monitor series, while `HISTOGRAM GET` is the execution time distribution of GET in latency tracking.

**Q5.** `INFO commandstats` shows HGETALL `usec_per_call = 500`. Is p99 500 ms?

**Answer:** No. That is an average of ~**500 µs** per HGETALL over the stats interval.

**Q6.** SLOWLOG duration = 34000. How long did Redis spend executing the command?

**Answer:** 34000 µs = **34 ms**.

**Q7.** A Hash has 500,000 fields; Java only needs `name` and `tier`. Which option is worth trying?

**Answer:** `HMGET hash name tier` instead of `HGETALL`, if business logic only needs those two fields.

**Q8.** `SLOWLOG LEN` returns 128; have there only been 128 slow commands since server startup?

**Answer:** No. It counts currently buffered entries, bounded by `slowlog-max-len` and ring buffer eviction.

**Q9.** `LATENCY LATEST` is empty when `latency-monitor-threshold=0`. Is Redis guaranteed spike-free?

**Answer:** No. The event monitor is likely disabled.

**Q10.** Why can Java GET p99 be high while Redis GET histogram p99 is low?

**Answer:** Time is spent outside server execution: network RTT, Java queues/event loop/GC, payload decoding, or misrouted nodes.

**Q11.** Redis Cluster has A/B/C and primary A is hot. Is checking INFO on B enough?

**Answer:** No. Per-primary metrics, slot/hot-key mapping, and client routing checks are required.

**Q12.** You see `fork` spikes aligning with p99 surges. Should you disable AOF/RDB immediately?

**Answer:** No. Verify the correlation with persistence, OS/CPU/RSS/COW, and evaluate durability before any change.

**Q13.** `BLPOP` waits 5 seconds before returning an item; was the Redis main thread necessarily blocked for 5 seconds?

**Answer:** No. That is client blocking wait per data-wait semantics, unlike a CPU-heavy script holding the server busy.

**Q14.** What does setting `SLOWLOG` threshold 0 in a lab help demonstrate?

**Answer:** Inspecting entry structure even for fast commands; unsuitable as a busy-production default due to overhead and log volume.

**Q15.** Redis GET p99 dropped from 180 µs to 80 µs, yet HTTP p99 stayed unchanged. Was the optimization successful?

**Answer:** Server GET improved, yet HTTP SLO did not because the bottleneck lies elsewhere; analyze the request end-to-end.

**Q16.** Pipelining raised throughput yet also raised Java p99; what should you do?

**Answer:** Bound batches/in-flight work, measure response bytes, queues, output buffers, and errors; tune thresholds by SLO, not throughput alone.

**Q17.** Does `LATENCY RESET` erase all `commandstats` and the keyspace?

**Answer:** No. It resets latency monitor event history; it does not delete keys and does not reset all statistics systems.

**Q18.** An `INCR` command times out when the app calls Redis; is retrying definitely safe?

**Answer:** No. The command may have executed while the reply was lost. Use idempotency or reconciliation to prevent double increments.

## 30. Checklist for Deploying Redis Performance Monitoring

Before declaring latency diagnostics sufficient, confirm:

1. **SLA/SLO targets:** measure p95/p99 at Java endpoints and key Redis operations.
2. **Units:** every dashboard clearly distinguishes µs, ms, seconds, and bytes.
3. **Redis server:** include `INFO server`/version/node/role in every metric set.
4. **Slow Log:** threshold tuned to load; record `max-len` and scraping interval.
5. **Latency monitor:** verify `latency-monitor-threshold` and version-appropriate events.
6. **Histograms:** where supported, collect command percentiles via `INFO latencystats`/`LATENCY HISTOGRAM`.
7. **Command stats:** capture windowed call rates, total usec, and means, handling counter resets.
8. **Latency timeline:** synchronize timestamps across Java, Redis, host, and tracing.
9. **Network:** measure RTT from the actual service region, byte throughput, and retransmits.
10. **Clients:** monitor connection counts, blocked clients, and output buffers.
11. **Memory:** monitor `used_memory`/`maxmemory`/RSS/fragmentation/eviction/expired/misses.
12. **Persistence:** track RDB/AOF/fork/COW and p99 impact.
13. **Replication:** track lag, full syncs, failovers, and read-from-replica policies.
14. **Cluster:** collect metrics per primary/replica, never just one seed node or cluster averages.
15. **Hot keys:** maintain a safe big/hot-key survey plan without reckless `KEYS *`.
16. **Lua:** track `EVAL`/`FCALL`, bound work per invocation, and preserve atomicity.
17. **Pipelines:** enforce max batch size/in-flight caps and backpressure.
18. **Java:** track GC pauses, event-loop lag, connection timeouts, and codec/serialization.
19. **Security:** enforce ACLs and mask sensitive fields in Slow Log/`CLIENT LIST`/telemetry.
20. **Interventions:** govern `MONITOR`, benchmarks, and `CONFIG SET/RESET` with clear runbooks and permissions.
21. **Hypotheses:** pair every incident with falsifiable hypotheses and confirming/refuting metrics.
22. **Rollback:** have a clear path back if config or code changes worsen p99/errors.
23. **Verification:** compare p99, throughput, errors, CPU/memory, **and correctness** before/after.
24. **Capacity:** test peak load, persistence windows, and failovers—not just idle loopback.
25. **Retention:** keep monitoring data long enough to investigate intermittent spikes.

## 31. Key Takeaways

- **`SLOWLOG` measures command execution time inside Redis**, not full Java request RTT. Configuration and duration units are **microseconds**.
- **`LATENCY monitor` tracks event spikes** with a **millisecond** threshold; `LATENCY DOCTOR` offers hints based only on captured events.
- **`LATENCY HISTOGRAM` and `INFO latencystats`** on supporting Redis versions reflect server command time distributions; they differ from event history and app p99.
- **`INFO commandstats`** reveals which command groups consume total server time, yet averages never replace histograms/tails.
- **An empty Slow Log does not mean the system is fast**: queues, network, Java GC, output buffers, replication, and persistence still create latency.
- **O(N) commands, big keys, and long scripts** keep the server busy; optimize by shrinking returned data, paginating, and picking semantically fitting commands.
- **Overly deep pipelining** can boost throughput while degrading p99 via queues/buffers and oversized replies.
- **Memory pressure/eviction/expiration** drives cache misses and backend load, which cannot be cured solely by `UNLINK` or raising `maxmemory`.
- **Redis Cluster requires per-primary and per-slot metrics**; never declare a Cluster healthy from one seed node.
- **Optimizations must never break correctness:** especially around TTLs, transactions, Lua, replication, idempotency, and persistence.
- **Evidence-driven diagnosis:** align timestamps, nodes, commands, and workloads; change one variable and re-measure.

Mastering SLOWLOG, LATENCY, and surrounding metrics turns the vague claim "Redis is slow" into verifiable questions: **which command, at what timestamp, on which node, caused by server execution or network/client, and which fix genuinely improves the SLO**.

### Redis References

- [Redis Slow Log](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [SLOWLOG command](https://redis.io/docs/latest/commands/slowlog/)
- [LATENCY command](https://redis.io/docs/latest/commands/latency/)
- [LATENCY HISTOGRAM](https://redis.io/docs/latest/commands/latency-histogram/)
- [INFO command](https://redis.io/docs/latest/commands/info/)
- [Redis latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis pipelining](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis command reference](https://redis.io/commands/)
