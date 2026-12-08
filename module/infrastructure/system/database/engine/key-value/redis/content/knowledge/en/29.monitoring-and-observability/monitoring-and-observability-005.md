# Commands per Second, Network Throughput, and Application Latency

When a Java application uses Redis for caching, session storage, queues, or String, Hash, Set, Sorted Set, and Streams data structures, three signals are typically checked first: **Redis commands per second**, **network data throughput**, and **the latency the application actually experiences**. All three are related yet non-interchangeable: Redis can execute high commands/s while an HTTP API stays slow due to large payloads, connection pool waits, or JSON decoding; conversely, Redis may show low ops/s while a single heavy command drags up the P99 of every other request.

This lesson belongs to the **Monitoring and Observability** chapter of the Redis module, focusing on turning signals from `INFO`, `SLOWLOG`, latency monitoring, the OS, and Java clients into **actionable operational evidence**. Numerical examples are **hypothetical illustrative figures**, not benchmark results or universal default thresholds.

## 1. Learning Objectives

After this lesson, you can:

1. Interpret `instantaneous_ops_per_sec` and calculate commands/second from `total_commands_processed`.
2. Distinguish *counter*, *gauge*, *rate*, *histogram*, and *percentile*; detect counter resets after restarts or failovers.
3. Use `total_net_input_bytes`, `total_net_output_bytes`, `instantaneous_input_kbps`, and `instantaneous_output_kbps` with accurate units.
4. Separate **client traffic** from **replication traffic** when investigating network load.
5. Read `INFO commandstats` to pinpoint load-driving commands and understand `calls`, `usec`, `usec_per_call`, and `rejected_calls`.
6. Read `INFO latencystats`, `SLOWLOG`, and `LATENCY DOCTOR`, knowing what is **excluded** from these server metrics.
7. Design measurements for **end-to-end Redis command latency** in Java alongside HTTP service **request latency**.
8. Explain P50/P95/P99, divergence between mean and tail latency, and pitfalls of aggregating percentiles.
9. Diagnose delays caused by network RTT, TLS, payload size, connection pools, server queuing, big keys, and JVM GC.
10. Build dashboards correlating throughput, bytes/s, command mix, errors, latency, and resources per Redis node.
11. Design reliable alerts grounded in SLOs, sustained duration, and missing-data detection.
12. Practice safe experiments distinguishing network-bound, client-bound, and Redis command-bound bottlenecks.

## 2. Observing the Full Path of a Redis Request

```mermaid
flowchart LR
    A["HTTP request"] --> B["Java handler"]
    B --> C["Connection pool / queue"]
    C --> D["Serialization / Redis client"]
    D --> E["TLS + network RTT"]
    E --> F["Redis event loop / command"]
    F --> G["Reply bytes"]
    G --> H["JVM decode / application logic"]
    H --> I["HTTP response"]
    S["INFO / SLOWLOG / LATENCY"] -.-> F
    M["App metrics + tracing"] -.-> B
    M -.-> C
    M -.-> D
    M -.-> H
    N["Host/network metrics"] -.-> E
```

A single HTTP request can call Redis **multiple times**, so one `GET` duration does not equal total API duration:

\[
T_{\mathrm{HTTP}}\approx T_{\mathrm{app\_before}}
+T_{\mathrm{pool}}+\sum_{i=1}^{k} T_{\mathrm{RedisCall}_i}
+T_{\mathrm{app\_after}}+T_{\mathrm{other\ dependencies}}
\]

This is a **mental model**; with asynchronous calls, pipelining, or concurrency, you cannot simply sum all sub-durations because intervals can overlap.

### 2.1. Three Distinct Questions

| Question | Appropriate Measurement Point | Do Not Confuse With |
| --- | --- | --- |
| How many commands/sec is Redis processing? | `INFO stats`, exporter | HTTP requests/s or business transactions |
| How many bytes/sec is Redis receiving/sending? | `INFO stats`, OS NIC | HTTP JSON response bytes or RDB bytes on disk |
| How slow is a command inside Redis? | `INFO latencystats`, `SLOWLOG` | End-to-end client latency |
| How long does Java wait on a Redis call? | Client timer wrapping Redis operation | Pure server execution time |
| How long does the API take? | HTTP request metric / APM trace | Redis latency alone |

### 2.2. One Redis Command Does Not Equal One Request

An application might handle a single HTTP request using `HMGET`, `TTL`, and `EXPIRE`—that is **3 Redis commands**. A batch job might send 200 Redis commands yet count as **one job**. A pipeline carrying many commands is still executed command-by-command by Redis.

Thus, if an API serves 2,000 requests/s averaging 5 Redis commands per request, Redis load is around 10,000 commands/s **before counting** background workers, Pub/Sub, replication traffic, client health checks, and other sources. This is an illustrative example, not a guaranteed ratio when client caching or branching logic is present.

## 3. Metric Classification: Counter, Gauge, Rate, and Histogram

| Type | Examples | How to Read |
| --- | --- | --- |
| **Counter** | `total_commands_processed`, `total_net_output_bytes` | Cumulative; primarily used via time deltas |
| **Gauge** | `connected_clients`, `used_memory`, `blocked_clients` | State at sample time |
| **Rate** | Commands/s, bytes/s | Derived from counters or Redis's instantaneous estimate |
| **Histogram** | Java/Prometheus latency buckets | Observation counts per latency range; validly aggregatable |
| **Percentile/quantile** | P50, P95, P99 | Latency distribution quantiles, not sums/counts |

A frequent mistake is displaying `total_commands_processed` directly as "ops/s." It is a **cumulative total**; only the delta between two samples yields an average rate for that interval.

### 3.1. Rate Formula

Given two samples at times \(t_1\) and \(t_2\):

\[
\mathrm{OPS}_{[t_1,t_2]}=
\frac{C_2-C_1}{t_2-t_1}
\]

where \(C\) is `total_commands_processed` and \(t\) is measured in **seconds**.

Example:

```text
09:00:00  total_commands_processed = 10,000,000
09:00:10  total_commands_processed = 10,080,000
delta = 80,000 commands / 10 sec = 8,000 ops/s
```

If using millisecond timestamps, divide the millisecond delta by 1,000 before computing the rate. Never mix mismatched time units.

### 3.2. Counter Resets Do Not Mean Negative Load

`total_commands_processed` resets to a low value after a **Redis restart** or administrative stats reset. If:

```text
Sample 1 = 15,000,000
Sample 2 =    200,000
```

then `(C2 - C1) / dt` becomes negative. That is **not "-1 million ops/s."** Rate exporters must detect resets, use counter-aware functions like Prometheus `rate()` or `increase()`, and correlate with `uptime_in_seconds`, `run_id`, and restart events.

### 3.3. Missed Samples and Sampling Intervals

Two samples taken 30 seconds apart give a **30-second average**, which can miss a sharp 1-second burst. Redis's `instantaneous_ops_per_sec` is also an internal windowed estimate, not nanosecond-accurate per-request metering.

When investigating bursts, increase sampling resolution **in a controlled way** and rely on application metrics/histograms rather than polling Redis thousands of times per second from multiple exporters.

## 4. INFO stats: The Big Picture for ops/s and bytes/s

Command:

```redis
INFO stats
```

A **hypothetical** response excerpt:

```text
# Stats
total_commands_processed:50000000
instantaneous_ops_per_sec:7200
total_net_input_bytes:110000000000
total_net_output_bytes:780000000000
instantaneous_input_kbps:950.50
instantaneous_output_kbps:5820.10
total_net_repl_input_bytes:0
total_net_repl_output_bytes:180000000000
instantaneous_input_repl_kbps:0.00
instantaneous_output_repl_kbps:1400.25
total_connections_received:45000
rejected_connections:2
total_error_replies:360
```

Redis documentation defines these fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `total_commands_processed` | Counter | Total commands processed by the server |
| `instantaneous_ops_per_sec` | Rate estimate | Commands processed per second near sample time |
| `total_net_input_bytes` | Byte counter | Total bytes Redis read from the network |
| `total_net_output_bytes` | Byte counter | Total bytes Redis wrote to the network |
| `instantaneous_input_kbps` | KB/s rate | Inbound network rate near sample time |
| `instantaneous_output_kbps` | KB/s rate | Outbound network rate near sample time |
| `total_net_repl_input_bytes` | Byte counter | Input bytes for replication |
| `total_net_repl_output_bytes` | Byte counter | Output bytes for replication |
| `instantaneous_input_repl_kbps` | KB/s rate | Replication inbound rate |
| `instantaneous_output_repl_kbps` | KB/s rate | Replication outbound rate |
| `total_connections_received` | Counter | Total connections accepted |
| `rejected_connections` | Counter | Connections rejected due to `maxclients` |
| `total_error_replies` | Counter | Total error replies emitted by Redis |

Some fields were added in newer releases; export metrics only when supported by the running node rather than forcing older Redis instances to emit every field in the table.

### 4.1. instantaneous_ops_per_sec Is Not HTTP Request Count

`instantaneous_ops_per_sec:7200` means Redis estimates around **7,200 commands per second** on the queried instance. It does not mean 7,200 active users, 7,200 successful HTTP requests, or 7,200 committed transactions.

`PING` health checks, monitoring `INFO` calls, and background worker commands also contribute to command traffic. Use ops/s as a **volume indicator**, and cross-check `INFO commandstats` and app metrics to understand the workload.

### 4.2. High Ops/s Is Not Necessarily Bad

Redis handling 50,000 tiny `GET`s/s can maintain low latency with proper resources, whereas 200 `HGETALL`s/s on massive Hashes can saturate CPU, network, and output buffers. Big-O complexity, response sizes, contention, and command mix determine actual load.

### 4.3. Low Ops/s Is Not Necessarily Healthy

During an incident:

- The Redis process may be blocked by a long command or script.
- TCP connections may be hanging or timing out.
- Much of the application may be waiting on the connection pool.
- Load balancers may have shifted traffic to another node.

`instantaneous_ops_per_sec` can **drop** while user error rates and latency climb. Read ops/s alongside errors/timeouts, Redis event loop health, and network metrics.

## 5. Input/Output Rates and Units

From counters:

\[
\text{Input bytes/s}=\frac{\Delta\text{total\_net\_input\_bytes}}{\Delta t}
\]

\[
\text{Output bytes/s}=\frac{\Delta\text{total\_net\_output\_bytes}}{\Delta t}
\]

For example, if `total_net_output_bytes` increases from 2,000,000,000 to 2,050,000,000 over 10 seconds:

\[
\frac{50{,}000{,}000}{10}=5{,}000{,}000\ \mathrm{bytes/s}
\]

In SI units, 5,000,000 bytes/s ≈ **5 MB/s**. In MiB/s (\(2^{20}=1{,}048{,}576\)), the result is ≈ **4.77 MiB/s**. Never mix MB (\(10^6\)) with MiB (\(2^{20}\)), or kb/s (kilobits) with KB/s (kilobytes).

### 5.1. KB/s vs. kbit/s

Redis names `instantaneous_output_kbps` to represent **KB per second** per its documentation, not network **kilobits/s** (even though "kbps" elsewhere usually means kilobits/s). To convert bytes/s to bits/s mathematically, multiply by **8**.

For consistent dashboards, prefer reading byte counters and calculating `bytes/s` in one standardized unit rather than assuming every tool's `kbps` suffix means the same thing.

### 5.2. Low Input Rate, High Output Rate

Example pattern:

```text
Input:   200 KB/s
Output:  12,000 KB/s
```

This occurs when:

- Many `GET`s fetch small keys with large values.
- `HGETALL`, `SMEMBERS`, `ZRANGE`, or `XRANGE` return large collections.
- Many subscribers receive Pub/Sub broadcasts.
- A primary streams replication updates or performs a full resync.

Do not conclude Redis is under attack solely from a high output/input ratio; inspect **workload, recipients, and replication**.

### 5.3. High Input Rate, Low Output Rate

Possible causes:

- Many `SET`/`HSET` calls with large payloads returning only `OK` or integers.
- High-volume `XADD` event writes.
- Bulk data imports/loads.
- A replica receiving the replication stream from a primary.

Correlate `INFO commandstats`, `INFO replication`, `INFO persistence`, and bytes per command to tell them apart.

## 6. Replication Traffic Is Not Application Traffic

Redis `INFO` provides separate replication fields:

```text
total_net_repl_input_bytes
total_net_repl_output_bytes
instantaneous_input_repl_kbps
instantaneous_output_repl_kbps
```

These highlight bytes Redis attributes to **replication**. On a primary with multiple replicas, replication output can surge even when Java traffic is unchanged. On a replica, replication input can be high while the server receives almost no direct application writes.

### 6.1. Do Not Subtract Counters Without Confirming Definitions

Redis versions expose both total and replication counters; before subtracting to isolate "client-only bytes/s," verify **whether and how `total` includes replication traffic in your Redis version and exporter**.

Do not blindly compute:

```text
client_output = total_net_output_bytes - total_net_repl_output_bytes
```

assuming it holds universally across every release. Check version docs/outputs and compare with OS network metrics. Similarly, do not sum all traffic counters if one is already included in the total.

### 6.2. Full Resynchronization Can Spike Network Usage

When a replica cannot perform a partial resync, the primary may transfer an RDB snapshot followed by the replication stream. Relevant signals:

```redis
INFO replication
INFO stats
INFO persistence
```

Watch:

- `sync_full`, `sync_partial_ok`, `sync_partial_err`.
- Replication link up/down, offset gap, `master_link_status`.
- `rdb_bgsave_in_progress`/fork/CoW.
- Network bytes/s and application request latency.

If output surges during a full sync, extra CPU/RAM/bandwidth pressure on the primary may stem from replication rather than **the HTTP API suddenly returning bigger JSON**.

### 6.3. Primaries and Replicas Must Be Observed Separately

`INFO stats` reports numbers **for the queried Redis process**, not summed across a Cluster or replication topology. A primary can show high output while a replica shows high input; aggregating without node and role labels causes miscounts.

In Cluster mode, include instance/node ID/role/shard labels and specify whether a metric measures **physical network total** (all processes) or **logical application workload** (API-serving traffic only).

## 7. Computing Bytes per Command—Without Treating It as Exact Payload Size

A useful ratio over the same interval:

\[
\mathrm{bytesPerCommand}_{out}
= \frac{\Delta\text{total\_net\_output\_bytes}}
{\Delta\text{total\_commands\_processed}}
\]

If 10 seconds see 50,000 Redis commands and 500 MB of output, the ratio is roughly **10 KB/command** (under your chosen unit convention).

However, this is an **aggregate anomaly-detection ratio**:

- Pub/Sub fan-out, replication, and push messages may be included.
- Replies vary widely: `PING` is a few bytes, while `HGETALL` can be megabytes.
- Network traffic can occur without a corresponding new "business command."
- Some commands are pipelined, and slow clients can stall or disconnect.

If bytes/command jumps 10×, inspect command mix, per-API response sizes, and replication traffic rather than assuming every Redis key grew 10×.

### 7.1. Separating "Operations" from "Bytes" in Capacity Reporting

| Experiment | Ops/s | Output/s | Likely Bound |
| --- | ---: | ---: | --- |
| A: `GET` 100 B value | 30,000 | Low | Primarily execution / network RTT bound |
| B: `GET` 1 MiB value | 600 | High | Potentially network / serialization bound |
| C: `HGETALL` large Hash | 100 | High, CPU rises | Potentially command CPU + response bound |

These figures are **visual examples only, not real benchmarks**. Measure latency, CPU, bytes, and command characteristics to confirm the true bottleneck.

## 8. INFO commandstats: Command Mix and Execution Time by Command Type

```redis
INFO commandstats
```

An **illustrative** example:

```text
# Commandstats
cmdstat_get:calls=100000,usec=300000,usec_per_call=3.00,rejected_calls=0,failed_calls=0
cmdstat_hgetall:calls=100,usec=250000,usec_per_call=2500.00,rejected_calls=0,failed_calls=0
cmdstat_set:calls=20000,usec=120000,usec_per_call=6.00,rejected_calls=2,failed_calls=1
```

Meaning:

| Field | Type | Interpretation |
| --- | --- | --- |
| `calls` | Counter | Number of commands of this type that entered execution |
| `usec` | Microsecond counter | Total time Redis recorded processing this command type |
| `usec_per_call` | Average (µs) | Mean `usec/calls` |
| `rejected_calls` | Counter | Commands rejected prior to execution |
| `failed_calls` | Counter | Commands that encountered an error during execution |

Newer Redis versions add per-command slowlog fields such as `slowlog_count`/`slowlog_time_ms_max`; **never write a parser expecting a rigid fixed subfield list**.

### 8.1. Infrequent Commands That Dominate Execution Time

In the example above:

- 100,000 `GET` calls took 300,000 µs total.
- 100 `HGETALL` calls took 250,000 µs total.

`HGETALL` represents only 0.1% of `GET`'s call count, yet its total execution time **nearly matches** the massive `GET` workload. Ranking only by call count misses expensive commands.

To rank contributors during a recent incident window, sort by **delta `usec`** across samples rather than cumulative `usec` since process start.

### 8.2. Computing Per-Command Rates

\[
\mathrm{GET/s}=\frac{\Delta \mathrm{cmdstat\_get.calls}}{\Delta t}
\]

\[
\mathrm{HGETALL\ CPU\ time/s}
=\frac{\Delta \mathrm{cmdstat\_hgetall.usec}}{\Delta t}
\]

The second expression has units of **microseconds of command execution per second**, not overall server CPU%. Converting to CPU utilization requires accounting for CPU/thread budgets, Redis version, and non-command work; never present this single ratio as complete "Redis server CPU%."

### 8.3. A Low Average Can Still Hide Outliers

`usec_per_call=20` means an average of 20 µs, **not** that P99 ≤ 20 µs. Millions of tiny fast calls can mask a handful of extremely slow outliers. Always check `INFO latencystats`, `SLOWLOG`, and application histograms.

### 8.4. total_commands_processed Does Not Always Match Sum of calls

When comparing `total_commands_processed` against the sum of `cmdstat_*.calls`:

- Metrics have different semantics for rejected commands, command subtypes, and internal operations.
- Counters can be reset at different times.
- Multiple `INFO` calls are not atomic snapshots of the same instant.

Do not expect an exact one-to-one match on a live, busy server.

## 9. INFO latencystats: Execution Percentiles Inside Redis

```redis
INFO latencystats
CONFIG GET latency-tracking
CONFIG GET latency-tracking-info-percentiles
```

When enabled, Redis reports **command execution duration** percentiles per command type, for example:

```text
# Latencystats
latency_percentiles_usec_get:p50=2.000,p99=16.000,p99.9=50.000
latency_percentiles_usec_hgetall:p50=200.000,p99=6000.000,p99.9=15000.000
```

This is a **hypothetical output**. Percentile names commonly include `p50`, `p99`, `p99.9`, measured in **microseconds**. `p99=6000` equals **6 ms**, not 6 seconds.

### 9.1. Default Percentiles and Configuration

Redis documentation specifies default percentiles of **P50, P99, and P99.9** in `INFO latencystats` when latency tracking is enabled. Inspect with:

```redis
CONFIG GET latency-tracking
CONFIG GET latency-tracking-info-percentiles
```

Modification example (run only on test Redis or via approved change control):

```redis
CONFIG SET latency-tracking yes
CONFIG SET latency-tracking-info-percentiles "50.0 95.0 99.0 99.9"
```

Do not treat this as a blanket recommendation to change production settings. Verify Redis version, exporter compatibility, and metric storage before modifying.

### 9.2. INFO latencystats Is Not HTTP P99

Redis may execute `HGET` in 30 µs while the application sees 8 ms due to network RTT, connection pooling, TLS, request scheduling, deserialization, or GC. If `INFO latencystats` P99 is low while the Java command timer P99 is high, **investigate stages outside Redis execution first**.

### 9.3. Never Sum or Average P99 Values

Suppose node A has `p99=1 ms` and node B has `p99=20 ms`. Averaging `(1 + 20) / 2 = 10.5 ms` is **not the cluster-wide P99**. You must merge raw distributions or weighted histograms by observation count, or measure end-to-end across all requests at the application layer.

Likewise, an HTTP endpoint's P99 does not equal the sum of the P99s of two Redis calls inside it. Tail events rarely occur simultaneously on the same request, and calls may execute concurrently.

## 10. SLOWLOG: Catching Slow Commands on the Redis Server

```redis
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
SLOWLOG LEN
SLOWLOG GET 10
```

`slowlog-log-slower-than` is measured in **microseconds**:

```text
10000 µs = 10 ms
1000  µs =  1 ms
-1        = disable slowlog recording
0         = log every command (very expensive in production)
```

If an entry shows `HGETALL` took 70,000 µs (70 ms), that duration reflects **Redis command execution**, excluding client I/O transfer time. If a Java `GET` takes 200 ms due to a huge payload or slow network, `SLOWLOG` will not capture that full 200 ms.

### 10.1. Correlating Timestamps

Each slowlog entry contains a timestamp, execution duration, command/arguments (possibly truncated), and client details depending on version. During investigation:

1. Convert timestamps to the incident timeline's timezone.
2. Compare against app P99 spikes, CPU, network, and persistence activity.
3. Identify the key, data type, and cardinality involved in the logged command.
4. Measure the command in a test environment with a representative dataset before altering code.

### 10.2. SLOWLOG Limitations

- Retains only up to `slowlog-max-len` entries.
- Too high a threshold misses 2–5 ms events that still violate strict SLOs.
- A threshold of 0 or very low values increases overhead and captures sensitive arguments.
- Many client-side errors produce no slowlog entry.
- An empty slowlog **does not prove** the Java -> Redis path is fast.

### 10.3. Protecting Sensitive Data

`SLOWLOG GET` can expose command arguments, key names, and client metadata. Never expose raw slowlogs in HTTP APIs or public logs. Restrict ACL permissions, redact sensitive data, and limit retention.

**Do not run `SLOWLOG RESET` before preserving evidence**; doing so erases diagnostic data.

## 11. LATENCY LATEST, HISTORY, and DOCTOR

Redis includes a subsystem tracking internal latency events:

```redis
CONFIG GET latency-monitor-threshold
LATENCY LATEST
LATENCY DOCTOR
LATENCY HISTORY command
```

Specifically:

- `latency-monitor-threshold` sets the **millisecond** threshold for the latency-monitoring framework; `0` disables it.
- `LATENCY LATEST` reports recent events and spikes by event type.
- `LATENCY HISTORY <event>` shows the latency history of a recorded **event name**, such as `command` or `fork` when present.
- `LATENCY DOCTOR` summarizes recorded events and provides diagnostic advice.

### 11.1. Distinguishing the Two "Latency" Families in Redis

| Metric Family | Example | Meaning |
| --- | --- | --- |
| `INFO latencystats` | `latency_percentiles_usec_get` | Command execution latency percentiles, in microseconds |
| `LATENCY LATEST` | Events like `fork`, `command`... | Internal event spikes exceeding threshold |
| `SLOWLOG` | `HGETALL` 50 ms entry | Command execution exceeding slowlog threshold |
| Java timers | Redis `GET` call P99 8 ms | End-to-end client call |

A system with `latency-monitor-threshold=0` returns few or no `LATENCY` events even while `INFO latencystats` continues operating if `latency-tracking` is enabled. **Do not confuse the two configs** `latency-tracking` and `latency-monitor-threshold`.

### 11.2. Common Event Spike Causes

- `command`: slow command execution, often large collections or scripts.
- `fork`: time spent forking child processes for RDB/AOF/replication.
- `aof-write`/`aof-fsync`: typically disk-related delays.
- `expire-cycle` or eviction-related work depending on version.

Do not assume every event name exists in every Redis version; inspect active event names directly from `LATENCY LATEST`.

### 11.3. Do Not Lower Thresholds Just to Populate a Chart

Enabling event monitoring at too low a threshold creates extra diagnostic records and overhead. Choose thresholds based on SLAs, version, and resource budgets. During incidents, always record the active threshold, because "zero recorded events" may simply mean the threshold was higher than the spikes.

## 12. redis-cli --latency and --intrinsic-latency

Useful CLI diagnostic modes:

```bash
redis-cli --latency -h redis-primary.internal -p 6379
redis-cli --latency-history -h redis-primary.internal -p 6379
```

These measure request/reply timing as seen by the CLI tool, approximating simple round-trip latency. Supply appropriate auth/TLS and run only within authorized scope.

To evaluate intrinsic scheduling latency from the OS/hypervisor on the **Redis host itself**, Redis provides:

```bash
redis-cli --intrinsic-latency 100
```

`100` in this example is the **test duration in seconds**. It measures scheduling delays on the machine where `redis-cli` runs; it **does not send commands to Redis or measure Redis network RTT**.

### 12.1. Run on the Right Host

- `--latency` run from the application host reflects the app -> Redis path.
- `--intrinsic-latency` must run **on the Redis host** to inspect that host's event scheduling—never run it on a laptop and assume the Redis server shares the same profile.
- Continuous sampling tools consume resources; run only in a controlled manner.
- Containers, hypervisors, CPU throttling, noisy neighbors, and TLS all alter host-to-host results.

### 12.2. Do Not Infer HTTP P99 from redis-cli

Measuring `PING` with a minimal payload does not represent `HGETALL` on a 500,000-field Hash or an API workflow executing multiple commands and JSON parsing. `redis-cli` helps **isolate segments during debugging**, not replace Java application instrumentation.

## 13. Application Latency: Measure at Least Three Intervals

In a Java service, separate:

1. **HTTP request duration:** from framework request receipt to response completion (explicitly defining ingress vs. app boundary).
2. **Redis logical operation duration:** connection acquisition, send, reply wait, and deserialization depending on instrumentation boundaries.
3. **Connection pool acquisition duration:** time spent waiting to obtain a connection before sending the command.

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant J as Java service
    participant P as Jedis pool
    participant R as Redis
    U->>J: GET /profile/42
    J->>P: borrow connection
    Note over J,P: pool wait latency
    P-->>J: connection
    J->>R: HMGET user:42 ...
    Note over J,R: network + queue + command + reply
    R-->>J: fields
    J->>P: return connection
    J-->>U: HTTP response
```

### 13.1. Where to Measure to Avoid Double-Counting

If the `redis_operation_duration` timer starts before `pool.getResource()`, it **already includes pool wait**. When charting a breakdown, never add that total to pool wait a second time.

Two valid approaches:

- **Disjoint:** `pool_wait` and `command_roundtrip` are non-overlapping spans.
- **Nested:** `redis_logical_operation` wraps both; display `pool_wait` as a **subset** of the total rather than adding them together.

Document timer boundaries explicitly, because two services can both export `redis_latency` while one starts before pool borrow and the other starts after.

### 13.2. Timeout Does Not Mean the Command Never Executed

A Redis request can time out after sending `INCR` yet before receiving the reply; the write state is **unknown from the client's perspective**. Metrics should distinguish:

- Redis server-returned command errors.
- Connect/pre-send timeouts.
- Post-send timeouts or connection resets with unknown outcomes.
- Failover/routing errors such as `READONLY`/`MOVED`.

Never automatically retry side-effecting writes infinitely just to keep dashboard error rates down. Use idempotency/request IDs or an authoritative source of truth.

## 14. P50, P95, P99, and Tail Latency

P99 is the latency value below which roughly **99% of sampled requests fall**, per the measurement tool's quantile algorithm. It is neither the "maximum" nor the "absolute slowest request."

Example of 100 requests:

```text
90 requests: 1 ms
 9 requests: 10 ms
 1 request : 800 ms
```

Result:

- Mean \( (90\times1 +9\times10 +1\times800)/100=9.8\ \mathrm{ms}\).
- P50 near 1 ms.
- P95 near 10 ms, depending on quantile interpolation.
- P99 may be near 10 ms or between 10 and 800 ms depending on algorithm; **max = 800 ms**.

Always document percentile/histogram calculation methods and sample counts: with only a few dozen requests, **P99 is extremely noisy**.

### 14.1. Why Averages Are Not Enough

An API with a 3 ms mean can still have a 300 ms tail affecting 1% of users. At scale, 1% of 1 million daily requests means **10,000 slow tail requests**.

### 14.2. Why Not Average P99 Across Multiple Instances?

Two Java pods often handle vastly different request volumes. Pod A's P99 and Pod B's P99 cannot be summed or averaged to get service-wide P99. Use mergeable histogram buckets (e.g., Prometheus histograms) or centralized raw samples where cardinality and security permit.

### 14.3. Aggregating Histograms Properly

With a classic Prometheus histogram `http_request_duration_seconds_bucket`, to compute service-wide P99 across pods:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

This is an **application-instrumented metric example**, not emitted by Redis by default. Prometheus native histograms use different aggregation syntax; match your configured histogram type.

Never aggregate per-pod `quantile="0.99"` summaries with `avg()` and call it service-wide P99.

## 15. Decomposing Latency: Queuing, CPU, RTT, and Decoding

A practical model:

```text
Total Redis operation = pool_wait + client_encode +
  network_send + Redis_queue + Redis_execute +
  network_receive + client_decode
```

| Component | Symptoms | How to Verify |
| --- | --- | --- |
| Pool wait | Pool busy, active=max, wait rising | Pool metrics, threads, leaks / long borrows |
| Client encode/decode | JVM CPU/GC rising, big payloads | Allocations, profiler, response bytes |
| Network RTT | High CLI/client RTT, low Redis execution | RTT from same host/AZ, packet loss, TLS |
| Server queue | P99 rises under load, CPU bottleneck | QPS, Redis event loop, `commandstats` |
| Execution | `SLOWLOG`, `latencystats` rising | Big keys, Lua/Functions, key encodings |
| Background I/O | Spikes aligned with fork/AOF | `INFO persistence`, OS I/O and CPU |

### 15.1. "Empty SLOWLOG While API Is Slow" Is Not a Contradiction

If a `GET` executes in 3 µs inside Redis yet the client waits 20 ms due to TLS/network delays, an empty `SLOWLOG` is completely expected. Similarly, if Java waits 100 ms in a connection pool before sending the command, Redis has no visibility into that wait.

### 15.2. Intra-Region Networks Still Have Jitter

Even inside a single VPC/AZ, networks experience packet retransmissions, sidecar proxies, load balancers, CPU throttling, and TLS handshakes. Never cite an "average 0.5 ms RTT" to promise every Redis request stays under 0.5 ms at P99.

### 15.3. Little's Law for Sanity Checking

In a stable system, Little's Law states:

\[
L = \lambda W
\]

where \(L\) is average concurrent in-flight operations, \(\lambda\) is throughput per second, and \(W\) is average duration per operation.

For example, if an application runs 2,000 Redis operations/s at an average of 5 ms/operation, average *in-flight* operations are roughly:

\[
2000\times0.005 = 10
\]

This is a simple capacity sanity check **when steady-state assumptions hold**, not a rule to size pools at exactly 10. Bursts, P99 tails, blocking calls, and connection ownership often require headroom or dedicated pools.

## 16. When Ops/s Rises Slightly Yet Latency Jumps Much Faster

At light load, increasing QPS barely affects latency. Once Redis CPU, network, output buffers, or connection pools approach saturation, **queuing time** grows rapidly; throughput plateaus while P99 climbs steeply.

```mermaid
flowchart LR
    A["Traffic increases"] --> B["Redis CPU / NIC / pool nears limit"]
    B --> C["Queuing grows"]
    C --> D["P95 / P99 spikes"]
    D --> E["Timeouts + retries"]
    E --> F["Load amplifies"]
    F --> B
```

This is a positive feedback loop to prevent: **unbounded retries** when Redis slows down overload Redis further. Even individually valid retries can collectively overwhelm server capacity.

### 16.1. Distinguishing Throughput from Capacity

- **Achieved throughput:** operations/s successfully completed by Redis/the app in an interval.
- **Offered load:** requests/s clients attempt to send, which can exceed achieved throughput.
- **Capacity:** maximum sustainable load under defined P99, error, and SLO constraints.

If a benchmark hits 120,000 ops/s at P99 = 2 seconds with 10% timeouts, never advertise Redis as having "120,000 ops/s capacity" for an API requiring P99 < 50 ms.

### 16.2. Why Do Percentiles Degrade Before Ops/s Drops?

As load climbs, the server still processes many commands, yet command queuing, I/O, and JVM pools begin stretching the latency tail. Command counters may keep rising while users already perceive slowdowns. Always plot **OPS/s, P99, and error rate on the same timeline**.

### 16.3. Using Little's Law to Spot Pool Saturation

Suppose Java serves 4,000 Redis operations/s and mean operation latency jumps from 2 ms to 40 ms:

```text
Before: L ≈ 4000 × 0.002 = 8 operations in flight
After : L ≈ 4000 × 0.040 = 160 operations in flight
```

If the pool caps at 50 connections and operations hold connections throughout, pool wait and timeouts build up. **Do not immediately raise the pool to 160**; diagnose why operation latency jumped and consider backpressure, request coalescing, batching, and concurrency limits.

## 17. Pipelining and Batching Change the RTT Curve

Consider 100 sequential `GET` calls over a network with ~1 ms RTT:

```text
100 sequential GETs: ~100 RTT waits
Pipelined 100 GETs : significantly reduces round-trip waits
```

Pipelining cuts network round-trips and client protocol overhead, yet Redis still executes **100 commands**; `total_commands_processed` does not become 1 just because a pipeline flushed once.

### 17.1. Why Can OPS/s Rise?

If an application is RTT-bound, pipelining keeps Redis busy executing commands instead of idling between round trips. Throughput can increase, while:

- Redis CPU rises because it performs more work per second.
- Output buffers grow if the client drains slowly.
- The client JVM holds more pending replies.
- Tail latency of large batches can increase.

Measure batch size, payload bytes, completed operations/s, and both per-command and per-batch P99 together. Never tune by raising `pipelineSize` blindly.

### 17.2. Batch Latency Is Not Per-Command Latency

A batch of 100 commands taking 10 ms **does not prove each command took 0.1 ms from the application's view**. Commands queue inside the pipeline, suffer head-of-line blocking, and return together.

When benchmarking:

- Measure from before flush until all replies are read (**batch latency**).
- If per-command end-to-end latency is required, instrument send/receive hooks per the client's contract.
- Never divide `batch_duration / num_commands` and report it as command P99.

### 17.3. Batching Requires a Byte Budget

100 `GET`s of 100 B values differ vastly from 100 `GET`s of 1 MiB values. The second case returns ~100 MiB before protocol overhead. A "100-command" pipeline is not small merely because 100 sounds small.

Enforce **limits on both command count and expected total bytes**, alongside batch timeouts and cancellation.

## 18. Network Latency: RTT, Bandwidth, TLS, and Output Buffers

Redis speaks RESP over the network; total latency outside execution frequently comes from transport and client handling.

### 18.1. RTT Across Sequential Commands

If an API makes 8 sequential Redis calls with a 2 ms RTT each, network waiting alone approaches 16 ms before execution time. Pipelining or batch commands like `HMGET` instead of multiple `HGET`s can cut round trips when semantics and payload budgets allow.

### 18.2. Bandwidth with Large Payloads

An API returning 8 MiB of Redis data over an effective 100 Mbit/s link has an ideal minimum transfer time of roughly:

\[
\frac{8\times 2^{20}\ \mathrm{bytes}\times8\ \mathrm{bits/byte}}
{100\times10^6\ \mathrm{bits/s}}\approx0.67\ \mathrm{s}
\]

This is an **ideal lower bound**, excluding protocol/TLS framing, congestion, retransmissions, processing, and real-world throughput limits. It illustrates why a `GET` with tiny lookup complexity can still take hundreds of milliseconds or more.

### 18.3. TLS Overhead

TLS protects data and credentials in transit, especially across untrusted networks. TLS handshakes are expensive if an application opens **a new connection per API request**, whereas reusing pooled connections amortizes handshake cost.

Never disable TLS solely to reduce latency before measuring:

- Connections created/s.
- Handshake duration and certificate validation time.
- Session reuse / connection keep-alive.
- App and Redis CPU.
- Network packet loss, DNS, and proxies.

### 18.4. Output Buffer Growth

When Redis produces replies faster than a client reads them, output buffers grow and can trigger disconnection under `client-output-buffer-limit`.

Inspect:

```redis
INFO clients
CLIENT LIST
INFO stats
```

Supported Redis versions expose metrics like `client_output_buffer_limit_disconnections` in `INFO stats`. Correlate with `connected_clients`, `mem_clients_normal`, request sizes, and large-reply commands.

**Do not raise buffer limits by default to hide the symptom**; fix large responses or slow consumers. `CLIENT LIST` exposes sensitive addresses/connections—restrict access and handle logs securely.

### 18.5. Constant New Connections

If `total_connections_received` climbs rapidly alongside rising application latency, check whether:

- Java fails to reuse pools/connections.
- A load balancer closes idle connections prematurely.
- TLS/auth handshakes repeat constantly.
- Redis is hitting `maxclients` / `rejected_connections`.

Measure pool utilization, reconnects/s, and handshakes rather than blindly raising `maxclients`, since RAM and file descriptors are finite too.

## 19. Java Jedis: Sampling Two Redis INFO Snapshots and Computing Rates Safely

Java 17 example using a Jedis version supporting `Jedis.info(String section)`. It reads two snapshots ~10 seconds apart from **the same Redis instance** and calculates commands/s and bytes/s with a monotonic clock. This is a learning/diagnostic tool; production should rely on a centralized Redis exporter rather than having hundreds of app pods poll `INFO`.

```java
import java.util.HashMap;
import java.util.Map;
import redis.clients.jedis.Jedis;

public final class RedisRateProbe {

    record Snapshot(
        String runId,
        long atNano,
        long commands,
        long inputBytes,
        long outputBytes,
        long replicationOutputBytes
    ) {}

    static Map<String, String> parseInfo(String info) {
        Map<String, String> values = new HashMap<>();
        for (String line : info.split("\\r?\\n")) {
            if (line.isBlank() || line.startsWith("#")) continue;
            int idx = line.indexOf(':');
            if (idx <= 0) continue;
            values.put(
                line.substring(0, idx),
                line.substring(idx + 1)
            );
        }
        return values;
    }

    static long number(Map<String, String> data, String key) {
        String value = data.get(key);
        if (value == null) {
            throw new IllegalStateException("Missing INFO field: " + key);
        }
        return Long.parseLong(value);
    }

    static Snapshot sample(Jedis jedis) {
        Map<String, String> stats = parseInfo(jedis.info("stats"));
        Map<String, String> server = parseInfo(jedis.info("server"));
        String runId = server.get("run_id");
        if (runId == null) {
            throw new IllegalStateException("Missing Redis run_id");
        }

        return new Snapshot(
            runId,
            System.nanoTime(),
            number(stats, "total_commands_processed"),
            number(stats, "total_net_input_bytes"),
            number(stats, "total_net_output_bytes"),
            number(stats, "total_net_repl_output_bytes")
        );
    }

    static void printRates(Snapshot before, Snapshot after) {
        if (!before.runId().equals(after.runId())) {
            System.out.println("Redis instance restarted or changed; skip");
            return;
        }

        double sec = (after.atNano() - before.atNano()) / 1e9;
        long commands = after.commands() - before.commands();
        long input = after.inputBytes() - before.inputBytes();
        long output = after.outputBytes() - before.outputBytes();
        long repl = after.replicationOutputBytes()
                    - before.replicationOutputBytes();

        // Counter reset/clock anomalies: do not report negative rates.
        if (sec <= 0 || commands < 0 || input < 0 ||
                output < 0 || repl < 0) {
            System.out.println("Unusable sample/counter reset; skip");
            return;
        }

        System.out.printf("commands/s: %.1f%n", commands / sec);
        System.out.printf("input bytes/s: %.1f%n", input / sec);
        System.out.printf("output bytes/s: %.1f%n", output / sec);
        System.out.printf("repl output bytes/s: %.1f%n", repl / sec);
    }

    public static void main(String[] args) throws InterruptedException {
        try (Jedis jedis = new Jedis("localhost", 6379)) {
            Snapshot first = sample(jedis);
            Thread.sleep(10_000L);
            Snapshot second = sample(jedis);
            printRates(first, second);
        }
    }
}
```

### 19.1. Explaining the Design Choices

- `run_id` detects different Redis instances or process restarts; pools/reconnects could switch nodes between samples.
- `System.nanoTime()` measures monotonic **elapsed time**, avoiding wall-clock jumps from NTP adjustments.
- Negative-delta checks prevent negative rates or false spikes after `CONFIG RESETSTAT`.
- Missing fields are not assumed to be `0`. For older Redis releases, tools may need to **omit unsupported metrics** rather than requiring them.
- `INFO stats` and `INFO server` are **two separate commands**, not an atomic snapshot; computed rates are approximate.
- Across Redis/Cluster failovers, target the right node and attach `run_id`, node ID, and role labels.

### 19.2. Observability Tools Add Load Too

`jedis.info("stats")` is itself a Redis command, so probing contributes to `total_commands_processed`. At low frequency, overhead is negligible compared to heavy traffic, though noticeable on idle/test instances.

### 19.3. Demo Code Is Not Production-Complete

The example uses `localhost` without auth/TLS to highlight rate formulas. Production needs:

- Connection pooling, ACLs, TLS, and truststores.
- Explicit timeouts and retry policies.
- Avoiding frequent `INFO` calls from every app pod.
- Catching exceptions when Redis is unreachable and exporting **scrape failures** instead of presenting stale values as fresh.
- Client/exporter versions compatible with the running Redis fields.

## 20. Instrumenting Java Latency with Timers and Metrics

Suppose an app uses a Jedis pool. Basic instrumentation separates **pool wait** from **GET duration after borrowing**:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisLatencyProbe {

    public static void readWithTimings(JedisPool pool, String key) {
        long startBorrow = System.nanoTime();

        try (Jedis jedis = pool.getResource()) {
            long borrowed = System.nanoTime();

            try {
                String value = jedis.get(key);
                long finished = System.nanoTime();

                double poolMs = (borrowed - startBorrow) / 1e6;
                double cmdMs = (finished - borrowed) / 1e6;

                // Demo only: production uses a histogram, not logs for every call.
                System.out.printf(
                    "pool_wait_ms=%.3f redis_call_ms=%.3f present=%b%n",
                    poolMs, cmdMs, value != null);
            } catch (RuntimeException e) {
                // Timers and error labels must also be recorded on failures.
                throw e;
            }
        }
    }
}
```

### 20.1. Measure Failure Paths Too

For readability, the snippet prints timings only on success. **Do not deploy it verbatim as production observability**: production code must use `try/finally` or automatic instrumentation to record durations even when `getResource()` or `get()` throws, tagged with outcome classification.

### 20.2. Micrometer/Prometheus

In Spring Boot, use Micrometer `Timer` or OpenTelemetry instrumentation for Redis and HTTP. Standardize:

- Units (typically **seconds** for Prometheus histograms).
- Low-cardinality tags: `command`, `outcome`, `service`, `redis_node_role`.
- SLO-aligned buckets with resolution around your target P99.
- Separate error and timeout counters.
- Never put key names or user IDs into tags.

Conceptual sketch (pseudocode; requires an active registry):

```java
// Pseudocode:
// Timer.Sample sample = Timer.start(meterRegistry);
// try {
//     redisOperation.run();
//     sample.stop(successTimer);
// } catch (Exception e) {
//     sample.stop(errorTimer);
//     throw e;
// }
```

If metrics only record successful durations, dashboard P99 will look **artificially healthy** during an incident where the slowest requests all time out and get dropped.

### 20.3. Separate HTTP and Redis Timers Semantically

An API call might break down as:

```text
pool_wait_ms            = 5
redis_get_call_ms       = 3
json_parse_ms           = 7
other_service_wait_ms   = 20
http_total_ms           = 38 (illustrative)
```

Never conclude "Redis took 38 ms" when the Redis call itself measured 3 ms. Conversely, if HTTP total is 38 ms and the client Redis call is 25 ms, investigate the Redis path first.

Spans can overlap under async execution; inspect actual trace waterfalls.

## 21. Metrics, Logs, and Traces: Three Complementary Sources of Evidence

No single telemetry signal answers every question:

| Source | Strength | Limitation |
| --- | --- | --- |
| **Metrics** | Trends, rates, P99, alerts, capacity | Minimal per-request context |
| **Logs** | Error details, client timeouts, failovers, exceptions | Hard to aggregate distributions if unstructured |
| **Distributed traces** | Visibility across HTTP -> Java -> Redis and dependencies | Collection overhead and sampling |

Hypothetical **timeline example**:

```text
09:10:01 Redis OPS rises 15k -> 22k/s
09:10:02 HTTP P99 jumps 40 -> 400 ms
09:10:02 Redis server GET P99 remains ~40 us
09:10:02 Jedis pool wait P99 rises 300 ms
09:10:03 Logs: connection pool exhausted
```

Well-supported hypothesis: **Redis command execution is not the main bottleneck**; investigate connection pooling, leaks, or retry storms.

### 21.1. Redis Trace Spans

A span should record command name, service, normalized route, Redis node/shard, outcome, elapsed time, and trace ID. For `MOVED`, `READONLY`, `NOREPLICAS`, and timeouts, distinguish error classes and client retries.

**Never attach raw Redis keys/values, usernames, passwords, or user data** to span attributes or metric labels. Use normalized namespaces and operation names.

### 21.2. Trace Sampling

If you sample only 1% randomly, rare spikes may be missed. Tail-based sampling for slow/failing requests can help if supported, subject to budget, retention, and sensitive-data controls.

Full metric histograms remain the foundation for SLO evaluation; traces explain **why** specific requests were slow.

### 21.3. Logs with Correlation IDs

```text
traceId=abc... route=GET_/profile/{id}
redisCommand=HMGET redisNode=redis-primary-a
outcome=timeout elapsedMs=120 retryCount=1
```

Far more actionable than "Redis failed," while still excluding personal IDs, tokens, raw command arguments, and secrets.

## 22. Minimal Dashboard for Redis + Java Service

An effective dashboard breaks into **five areas**.

### 22.1. Area A — Volume and Command Mix

| Panel | Suggested Metric | Question |
| --- | --- | --- |
| Redis ops/s | `instantaneous_ops_per_sec` or rate of `total_commands_processed` | Is workload growing or dropping? |
| Commands/s by type | Rate of `cmdstat_*.calls` | Which command surged? |
| Server execution time/s | Rate of `cmdstat_*.usec` | Which command consumes the most execution time? |
| HTTP requests/s | Application request counter | Does it correlate with Redis ops? |
| Commands per HTTP request | Both rates scoped to the same service | Is there an N+1 Redis call pattern? |

Never divide `redis_commands / http_requests` on a Redis instance **shared by multiple applications** to conclude Application A issues N commands per request. Workers, health checks, Pub/Sub, and other services also send commands. Per-app attribution requires client instrumentation or dedicated instances.

### 22.2. Area B — Network Traffic

| Panel | Metric | Interpretation |
| --- | --- | --- |
| Input bytes/s | Rate of `total_net_input_bytes` | Ingestion/write/query volume |
| Output bytes/s | Rate of `total_net_output_bytes` | Read payloads and outbound streams |
| Replication in/out bytes/s | Rate of `total_net_repl_*_bytes` | Replica sync/replication traffic |
| Network utilization | OS NIC metrics | Approaching network saturation? |
| Output buffer / disconnections | `INFO clients`, `INFO stats` | Are clients keeping up? |

### 22.3. Area C — Latency

- HTTP P50/P95/P99 by normalized route.
- Redis client operation P50/P95/P99 by command and outcome.
- Pool acquire time P95/P99, active/idle/waiting connections.
- Redis `INFO latencystats` by command.
- `SLOWLOG` spikes and `LATENCY LATEST` events.
- Network RTT, TLS handshakes/reconnects.

Align time series on a shared timeline with deploy/event annotations to see which signal moved first.

### 22.4. Area D — Reliability

- Redis command errors, auth failures, rejected connections.
- Application Redis timeout rate, retry rate, circuit breaker state.
- Replica lag, full/partial resyncs.
- Role changes, failovers, cluster state.
- RDB/AOF status and fork times when persistence is enabled.

### 22.5. Area E — Resources

- Redis CPU per node, disk I/O, memory/RSS, cgroup limits.
- JVM CPU/heap/GC pauses and thread pools.
- Network bandwidth and retransmissions.
- Disk IOPS/latency during AOF/RDB.
- Client count, blocked clients, and output buffers.

**Observe Redis Cluster per primary/shard.** Cluster-wide OPS can look fine while one shard saturates.

## 23. Prometheus Examples: Counters and Histograms

Many teams ship Redis exporter and Micrometer/OpenTelemetry metrics to Prometheus. **Exact metric names depend on exporter, version, and mapping; the queries below illustrate structure**, not guaranteed names in every deployment.

### 23.1. Rate from Counters

If the exporter emits `redis_commands_processed_total`:

```promql
rate(redis_commands_processed_total[5m])
```

If the exporter emits `redis_net_output_bytes_total`:

```promql
rate(redis_net_output_bytes_total[5m])
```

Verify actual metric names at the exporter's `/metrics` endpoint and version docs.

### 23.2. Total by Instance

```promql
sum by (instance) (
  rate(redis_commands_processed_total[5m])
)
```

To sum Redis commands/s across a topology, aggregate across the appropriate nodes/roles. Distinguish **physical commands across nodes** from **unique business operations**.

### 23.3. Do Not Apply rate() to Gauges as Throughput

```promql
# Anti-pattern if trying to measure current memory usage:
rate(redis_memory_used_bytes[5m])
```

`used_memory` is a gauge. Current RAM panels should plot the raw gauge or percentage of limit; to study growth slope, use an appropriate derivative/regression function rather than treating it as ops/s.

### 23.4. HTTP P99 Histogram

If the app emits `http_server_requests_seconds_bucket` with label `uri`:

```promql
histogram_quantile(
  0.99,
  sum by (le, uri) (
    rate(http_server_requests_seconds_bucket[5m])
  )
)
```

This is an **application metric**, not emitted by Redis. Histogram names vary across Micrometer/Spring versions, and native histograms require appropriate aggregation syntax. Never average per-pod client-computed P99s to estimate service P99.

### 23.5. SLO-Aligned Buckets

Suppose an SLO requires 99% of `GET /profile` requests under **100 ms**. Histogram buckets must include boundaries near 0.1 seconds to calculate SLO compliance accurately. If buckets only have 0.01 and 1 second, quantile interpolation near 100 ms becomes inaccurate.

Track error rate, sample counts, and SLO burn rates alongside P99 rather than alerting on P99 alone.

## 24. Designing Actionable Alerts

Instead of alerting solely on "Redis OPS > 20,000," alert on impact and risk:

| Signal | Useful Alert | First Action |
| --- | --- | --- |
| HTTP P99 breaches SLO | Sustained across multiple windows with sufficient samples | Check pool / Redis / network |
| Redis client timeouts spike | Rate exceeds baseline | Separate failover, network, and pool |
| Redis `latencystats` command P99 rises | Specific command and node | Inspect big keys / `SLOWLOG` |
| Output bytes/s spikes | Paired with NIC saturation or buffer growth | Check large replies / replication |
| `rejected_connections` rises | Approaching `maxclients` | Check connection churn / leaks |
| `total_error_replies` rate rises | Grouped by error class and route | Identify `OOM`, `READONLY`, `NOREPLICAS` |
| Throughput drops while offered load rises | Paired with P99 / errors / queuing | Capacity bottleneck, backpressure |
| Scrape failed | Exporter cannot reach Redis | Investigate monitoring gap |

### 24.1. SLO-Based Thresholds

Illustrative **policy example, not Redis defaults**:

```text
Service: profile-api
SLO: 99.9% HTTP requests < 150 ms (organization-defined window)
Warning: P99 > 120 ms for 10 min with sufficient samples
Critical: P99 > 150 ms and error/timeout rate rising
```

Never apply the same threshold to every route: batch imports and checkout endpoints have different latency budgets. Under low request volume, percentiles become unstable, so add a minimum sample gate or error-count alert.

### 24.2. Alert Fatigue and Flapping

A brief OPS/s burst may be a legitimate scheduled job. If SLOs and capacity headroom hold, log the trend rather than paging on-call. Use baselines, sustained duration, hysteresis, combined error/latency signals, and runbooks.

### 24.3. Missing Data Is Not Zero

If the exporter loses connectivity for 10 minutes, displaying "0 ops/s" by replacing missing values with 0 **misleads** operators. Distinguish:

```text
Actual OPS = 0
vs
Unable to scrape metrics from Redis
```

Monitor `up`/scrape status and never mark a service healthy just because error metrics stopped arriving.

## 25. Symptom-Based Diagnostic Runbooks

### Case A — OPS/s Rises, HTTP P99 Rises

**Hypotheses:** Redis CPU saturation, pool queuing, or larger payloads.

1. Compare HTTP offered RPS against Redis ops/s.
2. Check `INFO commandstats`: did `GET`/`SET` or `HGETALL`/`SMEMBERS` increase?
3. Inspect `INFO latencystats` and `SLOWLOG GET 20`.
4. Inspect pool wait, JVM GC, and app Redis timers.
5. Inspect per-node Redis CPU, network in/out, and client buffers.
6. Check for retry storms inflating commands per request.

If pool wait is high while Redis execution is low -> investigate pool/leaks/concurrency. If `HGETALL` execution is high -> trim fetched fields. If output saturates NIC -> shrink replies and check network.

### Case B — OPS/s Drops While HTTP P99 and Timeouts Rise

Possible causes:

- Redis is blocked by a long command or script.
- Network partition or TLS/connection errors.
- Exhausted connection pool.
- Redis failover and client reconnects.
- Upstream cannot deliver requests to Redis.

Inspect trace waterfalls, pool wait, `INFO replication`, Redis roles, Sentinel/Cluster events, `SLOWLOG`, `LATENCY DOCTOR`, and network telemetry.

**Low ops/s does not mean Redis is idle or healthy.**

### Case C — Output Bytes/s Jumps While Input Stays Flat

Possible causes:

- Deploy changed `HGET` to `HGETALL`.
- New API returning entire Sets, Sorted Sets, or Streams.
- Increased Pub/Sub fan-out.
- Replica full sync driving replication output.

Compare command mix, slowlog, response bytes per API, replication counters, replica events, and client output buffers. If caused by a full sync, tuning Java queries will not fix it.

### Case D — Redis Execution P99 Is Low While Java Redis P99 Is High

Check first:

- Connection pool wait.
- RTT / packet loss / proxy / TLS.
- Payload size and Java deserialization.
- JVM CPU / GC pauses.
- Client retry and discovery logic.

Measure Redis command RTT **along the same network path as the application** using valid tools, not just from an engineer's laptop.

### Case E — Both Redis Execution P99 and Java P99 Are High

Possible causes:

- `HGETALL`, `SMEMBERS`, `KEYS` on large datasets.
- Long-running Lua/Function loops.
- `DEL` on keys with many nested elements.
- Event loop CPU saturation.
- Fork, AOF fsync, eviction/expiration, or OS scheduling.

Correlate `SLOWLOG`, `LATENCY` events, persistence, command mix, big keys, and OS stats. Reduce cardinality/response size, choose better commands, or tune background work per SLA **only after gathering evidence**.

### Case F — Mean Throughput Looks Steady Yet Some Requests Take 2 Seconds

This is a *tail-only incident*:

- Use histograms instead of averages.
- Capture traces of slow requests.
- Instrument failed and timed-out requests too.
- Check GC, fork, network, and large replies.

Looking only at average `usec_per_call` easily misses this.

### Case G — Metrics Drop to 0 After Deploy or Failover

Hypotheses:

1. Exporter scrape failed or credentials broke.
2. Redis process restarted and counters reset.
3. Primary <-> replica role flipped or clients routed elsewhere.
4. Traffic genuinely dropped.

Verify exporter health, `run_id`, `uptime_in_seconds`, topology, and application RPS before assuming Redis lost traffic.

## 26. Redis Cluster, Sentinel, and Per-Node Metrics

In Redis Cluster, multiple primaries hold distinct key volumes and traffic shares.

```mermaid
flowchart TD
    C["Java Cluster client"] --> P1["Primary A: 15k ops/s"]
    C --> P2["Primary B: 3k ops/s"]
    C --> P3["Primary C: 2k ops/s"]
    P1 --> R1["Replica A"]
    P2 --> R2["Replica B"]
    P3 --> R3["Replica C"]
```

Total load is ~20,000 ops/s, yet Primary A serves **75%** of all commands. If A saturates, scaling B or C without addressing key distribution/hotspots will not improve P99.

### 26.1. Monitoring Labels

At minimum:

- `environment`, `redis_instance`/node ID.
- `role` (`primary`/`replica`).
- `cluster`, `shard`/slot group if applicable.
- `region`/AZ, and `command` for `commandstats`.

Never put individual Redis key names into Prometheus labels.

### 26.2. Failover Changes Series Continuity

When Sentinel/Cluster promotes a replica:

- The Redis process `run_id` does not necessarily change just because its role changed.
- Clients switch endpoints, shifting per-node traffic.
- Replication input/output directions reverse.
- Counters belong to the **process/node**, not an abstract immutable "logical primary."

Do not splice two nodes' counters into one continuous series just because they sequentially held the primary role. Track role transitions and annotations to keep timelines clear.

### 26.3. Replica Reads and Data Consistency

Applications reading from replicas can experience different P99 than primary reads due to RTT, CPU, replica lag, and routing. Track **staleness** and business semantics alongside latency; never treat shifting reads to replicas as a harmless optimization for quotas or payments.

### 26.4. Sentinel vs. Cluster Discovery

Sentinel-aware clients look up the primary by master group name; Cluster-aware clients route by hash slots. Instrument node IDs, redirects, roles, and retries tailored to your client type rather than conflating topology and key routing.

## 27. Lab: Measuring Load and Latency from Two Perspectives

**Run only in an isolated test Redis.** Never run load benchmarks or inject artificial network latency in production, never disable TLS, and never alter monitoring configs without authorization.

### 27.1. Goal and Hypotheses

Goal: compare three workloads over equal test intervals with varying command counts and value sizes:

1. `GET` on small Strings (100–500 bytes).
2. `GET` on large Strings (several hundred KiB or 1 MiB).
3. `HGETALL` on a many-field Hash, compared with `HMGET` for just a few fields.

Hypotheses:

- Workload 1: high ops/s, low output bytes/operation.
- Workload 2: ops/s may drop or network bytes/s rise due to payload size.
- Workload 3: `HGETALL` increases server execution/response; `HMGET` reduces bytes and work when only a few fields are needed.

**Do not treat these hypotheses as measured benchmark results.** Observe the real measurements and know your Redis build.

### 27.2. Preparing Test Redis

Choose a dataset sized appropriately for RAM and network. Avoid creating giant keys that trigger OOM or affect other processes.

Functional sanity check:

```redis
SET demo:obs:small "hello"
HSET demo:obs:user:1 name "An" city "Hue" status "active"
GET demo:obs:small
HMGET demo:obs:user:1 name status
HGETALL demo:obs:user:1
```

To test large payloads, generate them via an approved load-testing tool within defined limits rather than pasting 1 MiB strings into logs or source code.

### 27.3. Collecting Baseline

```redis
INFO server
INFO stats
INFO commandstats
INFO latencystats
INFO clients
INFO memory
CONFIG GET slowlog-log-slower-than
```

Record:

- Redis version, `run_id`, role, and uptime.
- Ops/s, input/output bytes/s.
- `cmdstat_get.calls`/`usec` and tested commands.
- Server execution P50/P99 via `latencystats`.
- JVM timer P50/P95/P99 and pool wait if running Java.

### 27.4. Load A — Small Strings

Run a concurrency-bounded workload (e.g., 2–10 test clients at a controlled rate). Take a baseline and two `INFO stats` samples 10–30 seconds apart; compute rates via counter deltas.

Observe:

```text
redis_commands/s
redis_output_bytes/s
java_get_p99_ms
redis_get_exec_p99_us
jvm_gc_pause
```

### 27.5. Load B — Large Payloads

Keep the same request pattern while increasing value size. Compare output bytes against network capacity; monitor JVM memory/GC, output buffers, and Redis CPU. If ops/s drops while `INFO latencystats` for `get` barely changes, suspect **network or client transfer limits**.

### 27.6. Load C — HGETALL vs. HMGET

Create a test Hash with many fields. Compare:

```redis
HGETALL demo:obs:user:big
HMGET demo:obs:user:big name status
```

When only two fields are needed, verify `HMGET` satisfies business logic. Measure Redis command P99, Java call duration, and response bytes rather than ops/s alone.

### 27.7. Load D — Pipelining

On similar data, compare:

- 100 sequential `GET`s.
- Pipelined `GET`s with a bounded batch size within reader capacity.

Expect fewer round trips while Redis `total_commands_processed` still counts individual `GET`s. If P99 or output buffers climb with oversized batches, shrink batch size.

### 27.8. Load E — Pool Saturation

In a Java test app, intentionally cap the pool at a small size **under controlled low load** and gradually raise concurrency. Measure pool wait and Redis server command P99.

When Java pool wait spikes while Redis execution percentiles stay low, diagnose **application concurrency and pool configuration** rather than assuming Redis is slow.

### 27.9. Data Collection Sheet

| Metric | A: Small GET | B: Large GET | C: HGETALL | C2: HMGET | D: Pipeline |
| --- | --- | --- | --- | --- | --- |
| Redis commands/s | … | … | … | … | … |
| Output bytes/s | … | … | … | … | … |
| Avg bytes/command (approx) | … | … | … | … | … |
| Redis exec P99 (µs) | … | … | … | … | … |
| Java call P99 (ms) | … | … | … | … | … |
| HTTP P99 (ms) | … | … | … | … | … |
| Pool acquire P99 (ms) | … | … | … | … | … |
| Timeouts/errors | … | … | … | … | … |

Cells marked `…` are **placeholders to fill from experimental measurements**, not pre-measured results.

### 27.10. Lab Completion Criteria

- Document exact input sizes and Redis version.
- Use at least two counter intervals long enough to compute stable rates.
- Separate microseconds from milliseconds accurately.
- Distinguish Redis execution P99 from Java P99.
- Identify sources of divergence (network, payload, pool, server).
- Never extrapolate test Redis results to claim "production supports N ops/s" without testing production-equivalent workloads.

## 28. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| "`total_commands_processed` is OPS/s" | It is a cumulative counter; calculate rate from deltas |
| "`instantaneous_ops_per_sec` is HTTP requests/s" | It measures Redis commands processed per second |
| "Low Redis command count means few users" | One command can serve multiple requests, or timeouts can suppress OPS |
| "High OPS/s means Redis is failing" | Check latency, errors, and resource saturation |
| "Low OPS/s proves Redis is healthy" | Server may be blocked, network down, or clients unable to send |
| "`total_net_output_bytes` is MB/s" | Cumulative byte counter; divide delta by elapsed seconds |
| "KB/s is the same as kilobits/s" | Bytes and bits differ by a factor of 8 |
| "Rising output means the app is reading more" | Could be replication full sync or Pub/Sub fan-out |
| "`usec_per_call` is P99" | It is mean execution time |
| "Redis `latencystats` P99 = Java HTTP P99" | Server execution excludes app, network, and pool overhead |
| "`SLOWLOG` includes reply transfer time" | `SLOWLOG` excludes client I/O communication |
| "Empty `LATENCY LATEST` means zero latency" | The monitoring threshold may be disabled or set too high |
| "Summing P99 across two pods gives service P99" | Requires raw samples or histogram bucket aggregation |
| "P99 equals the slowest request" | P99 is a quantile; max is the highest observed value |
| "Measuring only successful calls gives true latency" | Dropping timeouts/errors makes P99 look falsely healthy |
| "A 100-command pipeline executes as one command" | Redis executes each command; pipelining only saves round trips |
| "Bigger pipelines are always better" | Oversized batches inflate output buffers and client memory |
| "High HTTP P99 means Redis is definitely slow" | Could be pool wait, RTT, JVM GC, or serialization |
| "Negative rate on Redis restart means negative traffic" | Counter resets must be handled explicitly |
| "Missing metrics should be plotted as zero" | Missing data must be flagged as scrape failure |
| "Redis Cluster spreads ops/s evenly across primaries" | Hot shards can concentrate most traffic |
| "Raising `maxclients` always fixes timeouts" | Inspect pools, leaks, file descriptors, and network |
| "More metric labels are always better" | Raw key labels cause cardinality explosion and data leaks |
| "Fast `redis-cli PING` proves every API is fast" | `PING` has tiny payloads and skips big replies and Java parsing |

## 29. Self-Test Exercises

### Exercise 1 — Calculating OPS/s

`total_commands_processed` increases from 2,000,000 to 2,090,000 over 15 seconds. What is the average OPS/s?

**Answer:** `90,000 / 15 = 6,000 commands/s`.

### Exercise 2 — HTTP vs. Redis Operations

An API handles 1,000 HTTP requests/s, each issuing an average of 4 Redis commands. Roughly how many ops/s does this API generate?

**Answer:** `4,000 commands/s` before counting other workload sources.

### Exercise 3 — Counter Reset

`total_net_input_bytes` drops from 10 GB to 100 MB between two samples. Can you use the negative delta to report bandwidth?

**Answer:** No. Check for restart, counter reset, or node switch, and skip or split the window per counter semantics.

### Exercise 4 — Bytes/s

`total_net_output_bytes` increases by 40,000,000 bytes in 10 seconds. What is the average rate?

**Answer:** `4,000,000 bytes/s` ≈ 4 MB/s in SI (≈ 3.81 MiB/s).

### Exercise 5 — Bytes vs. Bits

5 MB/s equals roughly how many Mbit/s in SI?

**Answer:** Approximately **40 Mbit/s**.

### Exercise 6 — instantaneous_ops_per_sec

Does `instantaneous_ops_per_sec=5000` mean 5,000 users per second?

**Answer:** No. It estimates Redis commands processed per second, not users or HTTP requests.

### Exercise 7 — Gauge Classification

Are `connected_clients` and `used_memory` counters or gauges?

**Answer:** Gauges—point-in-time values at the moment sampled.

### Exercise 8 — Server Command Execution

`cmdstat_hgetall.usec=500000` across 100 calls. What is the average time per call?

**Answer:** `5,000 µs = 5 ms`.

### Exercise 9 — Which Command to Investigate?

`GET` has 1,000,000 calls totaling 1 CPU second; `HGETALL` has 100 calls totaling 2 CPU seconds. Which command has the higher relative cost?

**Answer:** `HGETALL`, despite far fewer calls; inspect input size, output size, and P99.

### Exercise 10 — SLOWLOG

`slowlog-log-slower-than 10000` corresponds to how many ms?

**Answer:** **10 ms**.

### Exercise 11 — Slow API with Empty SLOWLOG

Java `GET` takes 100 ms while Redis execution takes 10 µs. Is this a contradiction?

**Answer:** No. Network, pooling, decoding, GC, or reply I/O may account for the bulk of the time.

### Exercise 12 — Reading latencystats

`latency_percentiles_usec_get:p99=1200` means how many ms?

**Answer:** **1.2 ms** command execution P99.

### Exercise 13 — P99 Across Two Pods

Pod A P99=10 ms, Pod B P99=100 ms. Can you compute overall P99 as `(10 + 100) / 2 = 55 ms`?

**Answer:** No. Merge histograms or raw distributions weighted by request count.

### Exercise 14 — Pool Wait

Redis execution P99 is low, yet pool acquire P99 jumps from 1 ms to 200 ms. Where do you investigate first?

**Answer:** Java connection pool, concurrency, long borrows, leaks, retries, and blocking calls.

### Exercise 15 — Network Output

Primary output bytes/s surges 5× while HTTP RPS stays constant. Give one hypothesis unrelated to API payload size.

**Answer:** Full resync / replication output or Pub/Sub fan-out; check replication counters and events.

### Exercise 16 — Pipelining

Does pipelining 100 `GET`s increase `total_commands_processed` by only 1?

**Answer:** No. Redis still executes 100 commands, unless client/test logic behaves differently when sending commands.

### Exercise 17 — Buffers

A client fails to read replies fast enough and Redis output buffers grow. Is raising `client-output-buffer-limit` always sufficient?

**Answer:** No. Address the slow consumer or response sizes and evaluate memory headroom.

### Exercise 18 — Histograms

Why is recording per-pod P99 and taking `avg()` wrong?

**Answer:** Percentiles are non-additive; aggregate histogram buckets or raw samples instead.

### Exercise 19 — Client Timeout

After sending `INCR`, the client times out. Should metrics mark the operation as failed and definitely not incremented?

**Answer:** No. The outcome is unknown; use idempotency and reconciliation.

### Exercise 20 — Missing-Data Alert

The exporter fails to scrape Redis, yet the dashboard displays `OPS=0`. What is the flaw?

**Answer:** Confusing missing data with `0`; monitor scrape health separately.

### Exercise 21 — Cluster

A Cluster has three primaries at 12k, 2k, and 2k OPS/s. Does the 16k total mean the three nodes are balanced?

**Answer:** No. The 12k node handles 75% of traffic and can saturate first.

### Exercise 22 — Little's Law

An application runs 1,000 operations/s averaging 20 ms each. Roughly how many operations are in flight on average?

**Answer:** `1000 × 0.020 = 20`, assuming steady-state conditions hold.

### Exercise 23 — Network Bandwidth

A `GET` returns 10 MiB over an effective 100 Mbit/s link. Can you promise clients will receive it in under 20 ms?

**Answer:** No. Even the ideal transfer time is roughly 0.84 seconds before any other overhead.

### Exercise 24 — Choosing the Next Step

HTTP P99 is high, Redis `SLOWLOG` is empty, pool wait is 180 ms, and Redis ops/s is low. Should you raise Redis `maxmemory` or investigate the pool first?

**Answer:** Investigate the pool, connection lifecycle, and upstream first; there is no evidence Redis lacks memory.

## 30. Operational Checklist

- [ ] Identify Redis node, role, version, topology, and measurement scope.
- [ ] Understand that `instantaneous_ops_per_sec` differs from HTTP requests/s.
- [ ] Track `total_commands_processed` and compute rates over intervals.
- [ ] Detect counter resets on Redis restarts or node changes.
- [ ] Use monotonic clocks or Prometheus counter-aware functions for rates.
- [ ] Track input/output bytes/s in consistent units; never mix KB with kbit.
- [ ] Monitor replication input/output to avoid misreading all traffic as client payloads.
- [ ] Verify counter semantics before adding or subtracting traffic counters.
- [ ] Track `INFO commandstats` calls/s and `usec` deltas per command.
- [ ] Separate average `usec_per_call` from Redis P99.
- [ ] Configure `INFO latencystats` or appropriate server-side latency tracking.
- [ ] Remember `SLOWLOG` does not measure network or client I/O.
- [ ] Track units accurately: microseconds for `SLOWLOG`, milliseconds for latency event monitoring.
- [ ] Never treat an empty `LATENCY LATEST` as proof of zero latency.
- [ ] Collect Java Redis call duration, HTTP latency, and pool acquire time separately.
- [ ] Record successes, timeouts, and failures in latency histograms and error metrics.
- [ ] Align histogram buckets to SLOs; never average pod P99s.
- [ ] Classify Redis errors, unknown transport outcomes, and client retries.
- [ ] Measure connection churn, `maxclients`, output buffers, and TLS/RTT when needed.
- [ ] Bound pipelines by both command count and response bytes.
- [ ] Plot OPS/s + bytes/s + P99 + error rate on a shared dashboard timeline.
- [ ] Monitor Redis CPU/memory/cgroup/I/O alongside JVM GC/CPU.
- [ ] Track each Redis Cluster primary/replica and role changes separately.
- [ ] Alert on scrape failures; never replace missing metrics with `0`.
- [ ] Attach correlation IDs/traces without storing raw keys, values, or passwords.
- [ ] Never attach user IDs or Redis key names as Prometheus labels.
- [ ] Gate SLO/P99 alerts by sample counts alongside error/timeout rates.
- [ ] Maintain runbooks distinguishing server execution, pool wait, RTT, and serialization.
- [ ] Benchmark with production-like payloads, concurrency, and replication.
- [ ] Test failover/reconnect and counter resets in the monitoring pipeline.
- [ ] Maintain rollback and change-review processes for Redis/Java tuning.

**Key Takeaway:** **OPS/s** tells you how many *commands* Redis processes, **bytes/s** tells you how much data crosses the network, and **application P95/P99** tells you how long users wait. All three must be examined **together** alongside command mix, network, connection pools, JVM health, Redis execution latency, and failover events. Use counters with accurate units and time windows; never infer application P99 from `SLOWLOG` or averaged per-node P99s. During incidents, locate the layer introducing latency before changing architectures or adding hardware.

## References

- [Redis — INFO: stats, commandstats, latencystats, and network metrics](https://redis.io/docs/latest/commands/info/)
- [Redis — SLOWLOG: measuring command execution time excluding client I/O](https://redis.io/docs/latest/commands/slowlog/)
- [Redis — SLOWLOG GET: entry content and formatting](https://redis.io/docs/latest/commands/slowlog-get/)
- [Redis — LATENCY DOCTOR: analyzing latency events](https://redis.io/docs/latest/commands/latency-doctor/)
- [Redis — LATENCY LATEST: latest latency events](https://redis.io/docs/latest/commands/latency-latest/)
- [Redis — LATENCY HISTORY: event-specific history](https://redis.io/docs/latest/commands/latency-history/)
- [Redis — Diagnosing latency issues: command, host, network, and measurement](https://redis.io/docs/latest/management/optimization/latency/)
- [Redis — Pipelining: round-trip efficiency and memory bounds](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis — CLIENT LIST: diagnosing buffers and connection states](https://redis.io/docs/latest/commands/client-list/)
- [Redis — CONFIG GET: inspecting SLOWLOG/latency thresholds](https://redis.io/docs/latest/commands/config-get/)
- [Redis — Redis replication: full resync, partial resync, and lag](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Prometheus — Query functions: rate, histogram_quantile](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Histograms and summaries: quantiles, buckets, aggregation](https://prometheus.io/docs/practices/histograms/)
