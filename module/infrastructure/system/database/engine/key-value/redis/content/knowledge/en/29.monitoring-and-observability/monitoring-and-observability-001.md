# INFO by Metric Section and the Role of Each Group

## 1. Why Is Redis INFO the Starting Point for Operational Observability?

Java applications use Redis for caching, session management, handling String/Hash/Set/Sorted Set/Streams, or serving as a component in a replication and Redis Cluster setup. When Redis slows down or the application reports timeouts, the question is not just **whether Redis still replies to PING**, but **which layer has the bottleneck**:

- Are dataset size, RSS, or fragmentation increasing?
- Does the client connection pool have too many connections and blocking commands?
- Is Redis waiting on RDB BGSAVE, AOF rewrite, or encountering AOF write errors?
- Are cache misses, key expirations, and evictions rising abnormally?
- Has a replica lost its link or fallen too far behind the primary?
- Is CPU rising due to a command group, error-inducing commands from the application, or background work?
- Are all Cluster hash slots being served properly?

**INFO** is the command that provides a wide range of statistics about a **Redis server instance**, organized into **sections**. Each section answers a distinct set of operational questions. What matters is **reading the right metric, the right node scope, the right unit, and the right time window**, rather than merely capturing a large INFO dump and glancing at a few numbers.

~~~mermaid
flowchart TD
    A["Java application: Redis timeout / cache miss / write error"] --> B["Identify endpoint, Redis version, node/role"]
    B --> C["INFO server + clients"]
    C --> D{"Primary symptom?"}
    D --> E["Memory / keyspace / stats"]
    D --> F["Persistence / replication"]
    D --> G["CPU / commandstats / latencystats"]
    D --> H["Cluster / sentinel / module"]
    E --> I["Correlate metrics over time with OS/Java layers"]
    F --> I
    G --> I
    H --> I
    I --> J["Isolate root cause -> test / remediate safely"]
~~~

For example, a product GET API experiences a p99 latency increase from 8 ms to 150 ms. **INFO stats** may show `keyspace_misses` rising; **INFO memory** may show `used_memory` near `maxmemory`; **INFO stats** also reports `evicted_keys` increasing. These are clues to investigate cache eviction and database fallback, **not yet proof that Redis itself took 150 ms to execute the GET command**. You must correlate Java, database, network, and Redis-side latency data.

### Learning Objectives

After this lesson, you can:

1. Use **INFO**, **INFO section**, **INFO default/all/everything**, and understand how Redis returns data and version-specific differences.
2. Explain the roles of **server, clients, memory, persistence, stats, replication, cpu, commandstats, errorstats, latencystats, cluster, sentinel, keyspace**, and additional sections.
3. Read key metrics accurately and distinguish **gauges, counters, rates, ratios, and per-node data**.
4. Calculate **commands/s**, **network throughput**, **cache lookup hit ratio**, **eviction rate**, and analyze **counter resets**.
5. Avoid confusing **Redis latency** with **Java request latency**, or **INFO cluster** with **CLUSTER INFO**.
6. Collect metrics across standalone, primary/replica, Sentinel, and Redis Cluster in a controlled manner.
7. Build a Java Lettuce snippet to parse and analyze INFO robustly; design dashboards, alerts, and incident investigation runbooks.

## 2. INFO Syntax, Section Selection, and Response Format

### 2.1. Syntax

~~~text
INFO [section [section ...]]
~~~

Query examples:

~~~bash
# Default: only the sections Redis includes in the default group.
redis-cli -p 6379 INFO

# Single section:
redis-cli -p 6379 INFO memory
redis-cli -p 6379 INFO replication
redis-cli -p 6379 INFO commandstats

# Multiple sections in one command (supported by servers that support this syntax):
redis-cli -p 6379 INFO server clients stats

# Scope options:
redis-cli -p 6379 INFO default
redis-cli -p 6379 INFO all
redis-cli -p 6379 INFO everything
~~~

**INFO without arguments** is equivalent to requesting **default**. **INFO all** returns a broader set of standard sections, but **does not automatically include all module-generated INFO data**; **INFO everything** can additionally include information provided by modules.

Do not assume **INFO all** means every metric you have ever seen across all Redis versions: some newer sections/metrics require tracking features to be enabled, and module data is only present when a module exports it.

### 2.2. Text Format and Parsing

INFO returns a structured text response:

~~~text
# Server
redis_version:7.4.0
redis_mode:standalone
uptime_in_seconds:3600

# Clients
connected_clients:21
blocked_clients:2

# Keyspace
db0:keys=12500,expires=11320,avg_ttl=85000
~~~

**This is an illustrative output**, not actual data read from your machine. Redis places section names on lines starting with **#**, followed by **field:value** pairs, typically terminated by CRLF.

Parsing guidelines:

1. Skip empty lines and header lines starting with **#** when extracting metrics.
2. Split each data line at the **first colon**, not on every colon.
3. Preserve the raw string for fields whose values are list-like, such as **db0:keys=...,expires=...,avg_ttl=...** or **cmdstat_get:calls=...,usec=...**.
4. Convert to **long/double** with format/overflow checks; do not use 32-bit `int` for large counters.
5. Do not treat unknown or missing fields as a parse failure.
6. Record **node, role, Redis version, and collection timestamp** alongside the data.

### 2.3. INFO Is a Point-in-Time Snapshot of One Server, Not a System-Wide Transaction Snapshot

A single INFO call reflects the values of the **connected server** at the moment it processes the command; metrics may be updated during operation. It does **not** mean:

- There is an atomic transaction snapshot synchronized across Java, PostgreSQL, and all Redis primaries.
- Samples taken from a primary and a replica a few seconds apart belong to the exact same instant.
- Counters never reset, because the process can restart or be reset via **CONFIG RESETSTAT**.
- Metrics from one Redis node represent the entire Redis Cluster.

When investigating a failover, always record the timestamp, Redis **run_id**, role, and endpoint for each sample. If the node changes or restarts, counter deltas across the boundary cannot be computed as a continuous series.

### 2.4. Security, ACLs, and Managed Redis

According to Redis Open Source documentation, INFO belongs to the **@slow** and **@dangerous** ACL command categories. The category name *dangerous* does not mean INFO itself writes or deletes data; it is a permission classification because the command can expose operational metadata. Managed Redis services may restrict INFO capabilities according to their own policies.

Do not grant full administrative privileges to application accounts just to read INFO. Use a least-privilege **monitoring principal**, enable TLS/ACL where appropriate, and prevent INFO outputs containing hostnames, node addresses, config paths, or internal parameters from leaking into public logs.

If you receive **NOPERM**, distinguish access permissions from Redis errors; check provider policies and metrics channels rather than modifying production ACLs outside normal change procedures.

### 2.5. Choosing Sections Purposefully to Reduce Noise

~~~text
GET timeout               -> clients + stats + commandstats + latencystats
OOM / eviction            -> memory + stats + keyspace
Replica disconnected     -> replication + stats + clients
AOF write error          -> persistence + memory + server
After Redis restart      -> server + persistence + replication + keyspace
Cluster MOVED/CLUSTERDOWN -> cluster + server + replication; add CLUSTER INFO/NODES
~~~

This is an **investigation starting map**, not a guaranteed root cause. For example, p99 can spike due to network issues even when INFO latencystats looks normal; you must cross-check the entire request path.

## 3. Map of INFO Sections and Each Group's Role

| Section | Observation Target | First Question |
| --- | --- | --- |
| **server** | Version, mode, uptime, run_id | Which Redis instance is this, and did it just restart? |
| **clients** | Connections, blocked/tracking/buffers | Is the pool or blocking behavior abnormal? |
| **memory** | Dataset/overhead, RSS, maxmemory, fragmentation | Is the node running out of RAM? |
| **persistence** | RDB/AOF, load/rewrite/fsync, background task results | Is data being persisted according to policy? |
| **stats** | Ops, network, hit/miss, expiry/eviction, full sync | How are load and errors changing? |
| **replication** | Primary/replica role, offsets, link, backlog | Is the replica keeping up? |
| **cpu** | User/system CPU of process/main thread/children | Which component is consuming CPU? |
| **commandstats** | Calls, usec, rejected/failed per command | Which command is driving load or errors? |
| **errorstats** | Error replies grouped by prefix | Are ERR/WRONGTYPE/OOM/READONLY increasing? |
| **latencystats** | Execution time percentiles per command | Which command has high tail latency? |
| **cluster** | cluster_enabled | Is the instance running in Cluster mode? |
| **sentinel** | Sentinel metrics | What is Sentinel monitoring, and is it in TILT mode? |
| **keyspace** | Key count, expires, avg_ttl per database | How are data and TTLs distributed? |
| **modules** | Module stats/sections | What resources are Search/JSON/Vector or other modules using? |

Modern Redis also includes **threads** (Redis 8.0+), **keysizes**, **hotkeys**, **streams**, and other sections depending on version and features. Some fields are absent if the corresponding tracking configuration is not enabled.

### 3.1. Commonly Confused Sections

| What You Want to Know | Check First | Important Distinction |
| --- | --- | --- |
| Is the Cluster ready to serve? | **CLUSTER INFO** | **INFO cluster** mainly returns `cluster_enabled` |
| Is cache hit rate good? | **INFO stats: keyspace_hits/misses** | Does not replace application-level cache hit ratio |
| Is the node near OOM? | **INFO memory** | Does not replace container/OS memory & CoW |
| Is there replica lag? | **INFO replication** on primary and replica | Does not guarantee RPO after failover on its own |
| Is GET slow on the server? | **INFO latencystats** | Not end-to-end Java/HTTP latency |
| Are many clients waiting? | **INFO clients: blocked_clients** | Does not measure Java pool borrow wait time |
| Are commands failing? | **INFO errorstats/commandstats** | Does not replace Java exception context |
| How many keys are in the Cluster? | **INFO keyspace** on each primary | One node does not represent the whole Cluster |

### 3.2. Sampling Intervals Must Be Appropriate

**Server version** rarely changes, whereas **run_id** is critical for detecting restarts. **connected_clients**, **used_memory**, and replica links require periodic observation. Counters such as `total_commands_processed` must be converted to deltas/rates across multiple samples. Calling **INFO everything** every second across thousands of nodes is unnecessary: select the required sections, use a vetted exporter, and increase frequency in a controlled manner during short-term investigations.

## 4. INFO server: Identifying Redis Identity and Lifecycle

~~~bash
redis-cli -p 6379 INFO server
~~~

| Field | Role |
| --- | --- |
| **redis_version** | Identifies the version, features, and expected metric set |
| **redis_mode** | `standalone`, `sentinel`, or `cluster` |
| **run_id** | Unique identity of a single process run |
| **uptime_in_seconds** | Time elapsed since the process started |
| **process_id** | Redis OS PID; does not replace Cluster node ID |
| **tcp_port** | Port the server listens on |
| **os**, **arch_bits** | Platform details that can affect memory/allocator behavior |
| **config_file** | Path to config file when present; does not capture all runtime configs |
| **hz**, **configured_hz** | Frequency of periodic event loop tasks |
| **io_threads_active** | I/O threads status depending on version/config |

### 4.1. Detecting Restarts and Endpoint Changes

Suppose a dashboard shows **total_commands_processed dropping from 8 million to 300**. The process may have restarted, the collector may have switched from primary A to node B, or the collector may be querying the wrong endpoint. Check **run_id**, **uptime**, and **node/role** labels before computing rates. A counter drop due to a reset is **not** negative commands/s.

OS PIDs can be reused in containers, and hostnames can point behind load balancers. Use stable labels (**environment, cluster, node ID/endpoint, role**) together with restart/`run_id` markers to identify which process each sample belongs to. Avoid putting `run_id` into high-cardinality time-series labels unnecessarily.

### 4.2. Explaining Missing Fields After an Upgrade

An exporter written for Redis 6 may not recognize **threads** introduced in Redis 8.0 or new metrics in Redis 8.x. During a rolling upgrade, nodes may temporarily expose different field sets. Parsers should **ignore unknown fields**, tolerate missing fields, and record the version. Never automatically convert absent fields to **0**, as that can mask unsupported features.

## 5. INFO clients: Connections, Blocking, and Buffers

~~~bash
redis-cli -p 6379 INFO clients
~~~

| Field | Type | Interpretation |
| --- | --- | --- |
| **connected_clients** | Gauge | Current client connections, excluding replication links |
| **maxclients** | Config/gauge | Configured connection limit |
| **blocked_clients** | Gauge | Clients waiting on blocking commands |
| **client_recent_max_input_buffer** | Gauge | Largest input buffer observed recently |
| **client_recent_max_output_buffer** | Gauge | Largest output buffer observed recently |
| **tracking_clients** | Gauge | Clients using client-side caching tracking |
| **clients_in_timeout_table** | Gauge | Clients in the timeout table |
| **pubsub_clients** | Gauge | Pub/Sub clients, depending on version |
| **watching_clients** | Gauge | Clients using `WATCH`, depending on version |

### 5.1. Many Connections Do Not Automatically Mean Many Users

**connected_clients** counts Redis connections, not HTTP users. A single JVM with a 50-connection pool can serve thousands of requests; conversely, many pods or a reconnect storm can push Redis near `maxclients` even when traffic is low.

### 5.2. blocked_clients Can Be Expected Behavior

Consumers using **XREADGROUP BLOCK**, **BLPOP**, or other blocking commands can keep `blocked_clients` above 0 even when the system is healthy. Compare it against the **expected worker count** and Java metrics for pool wait, thread counts, and pending requests—do not assume `blocked_clients > 0` is always an error.

### 5.3. When Client Connections Spike Suddenly

1. Cross-check pod/JVM counts and connection pool limits.
2. Check for reconnect loops or creating a new `RedisClient` per request.
3. Check **INFO stats: rejected_connections** and the **maxclients** limit.
4. Inspect output buffers of subscribers or slow consumers using **CLIENT LIST** when permitted.
5. Verify whether blocking or Pub/Sub connection counts match the intended design.

Do not arbitrarily raise `maxclients` without evaluating file descriptors, RAM, and client buffers. Do not run `CLIENT KILL` in production just to make a dashboard look clean.

### 5.4. Redis Does Not Measure Connection Borrow Time in Java

~~~text
HTTP request
  -> waits 200 ms to borrow a connection from the pool
  -> Redis executes GET in 0.1 ms
  -> HTTP latency can exceed 200 ms
~~~

**INFO clients** and **INFO latencystats** may look completely normal while Java **pool wait** is very high. Application-side metrics are essential to capture total request time.

## 6. INFO memory: Dataset, Overhead, RSS, and maxmemory

### 6.1. Fields to Monitor

~~~bash
redis-cli -p 6379 INFO memory
~~~

| Field | Practical Meaning |
| --- | --- |
| **used_memory** | Bytes allocated by Redis via its allocator |
| **used_memory_human** | Human-readable representation; do not use for calculations |
| **used_memory_peak** | Peak memory recorded |
| **used_memory_dataset** | Memory Redis classifies as dataset |
| **used_memory_overhead** | Metadata and other overheads as accounted by Redis |
| **used_memory_rss** | Resident memory as seen by the OS for the process |
| **maxmemory** | Configured memory budget; `0` has a special meaning |
| **maxmemory_policy** | Behavior when the budget is exceeded |
| **mem_fragmentation_ratio** | Ratio reflecting platform and workload-dependent overhead |
| **allocator_frag_bytes** | Indicator of allocator fragmentation |
| **mem_clients_normal** | Memory allocated for normal client buffers |
| **mem_replication_backlog** | Size of the replication backlog |
| **lazyfree_pending_objects** | Objects pending asynchronous background deallocation |

Some fields may be absent or renamed depending on Redis version and allocator. **Do not** treat `used_memory_rss` minus `used_memory` as an exact memory leak measurement.

### 6.2. used_memory, RSS, and Payload Size Differ

~~~text
Application payload:           2.8 GiB
Redis dataset + overhead:      4.0 GiB used_memory (example)
Redis process RSS:             5.5 GiB
Child process / CoW:           varies depending on workload
~~~

**These are illustrative numbers**, not a report from a real instance. Total host/container RAM is also affected by allocator fragmentation, client/replication buffers, fork/copy-on-write during BGSAVE or BGREWRITEAOF, and OS page cache.

**maxmemory is not an absolute cap on total RSS or child processes**. Do not configure a container memory limit tightly equal to `maxmemory` if the workload requires headroom for fork, CoW, or modules.

### 6.3. RAM Utilization Ratios Must Use the Right Denominator

When `maxmemory > 0`:

\[
\text{Redis budget pressure}=\frac{\text{used\_memory}}{\text{maxmemory}}\times100\%.
\]

This ratio is **not** equal to RSS/container limit. Display separately:

- **used_memory/maxmemory**: pressure against the Redis budget.
- **used_memory_rss/container limit**: container-level OOM risk (include related processes if any).
- **allocator_frag_bytes**, **used_memory_peak**: fragmentation, peak usage, and retained memory.
- **evicted_keys rate** and OOM errors: actual consequences of the memory policy.

### 6.4. Complementary Commands

~~~bash
redis-cli -p 6379 MEMORY STATS
redis-cli -p 6379 MEMORY USAGE cache:product:42
redis-cli -p 6379 MEMORY DOCTOR
~~~

**MEMORY USAGE key** estimates the memory of a single key, not the entire node. **MEMORY STATS** provides allocator/overhead details. Avoid overusing **MEMORY USAGE ... SAMPLES 0** on millions of large aggregates, as it can be very CPU-intensive.

### 6.5. RSS Not Dropping Immediately After DEL Can Be Normal

When Redis deletes many keys, `used_memory` drops while RSS may remain high because the allocator can retain pages for reuse. Check peak usage, fragmentation, memory churn, and platform behavior before concluding there is a leak. Do not restart Redis or run `MEMORY PURGE` based solely on a single high-RSS snapshot.

### 6.6. Memory Must Be Linked to CPU, Latency, and Eviction

A Hash encoding change may reduce RAM while increasing CPU, hurting `HGET`/`HSET` p99. A full cache can increase evictions and overload the database. **INFO memory** is the starting point, while diagnosis requires **INFO stats, cpu, commandstats, latencystats**, and Java/database metrics.

## 7. INFO persistence: RDB, AOF, and Recoverability

### 7.1. Role

~~~bash
redis-cli -p 6379 INFO persistence
~~~

**Persistence** answers: Are RDB/AOF configured and actually working? Are snapshots/rewrites/loads failing? Is fork/copy-on-write creating memory pressure?

| Field | Meaning |
| --- | --- |
| **loading** | Whether the dataset is being loaded at startup |
| **rdb_bgsave_in_progress** | Background RDB save is currently running |
| **rdb_last_bgsave_status** | Status of the most recent BGSAVE |
| **rdb_last_save_time** | Epoch timestamp of the most recent successful snapshot |
| **rdb_changes_since_last_save** | Number of changes since the last qualifying snapshot |
| **rdb_last_bgsave_time_sec** | Duration of the most recent BGSAVE |
| **aof_enabled** | Whether AOF is enabled |
| **aof_rewrite_in_progress** | AOF rewrite is currently running |
| **aof_last_bgrewrite_status** | Status of the most recent AOF rewrite |
| **aof_last_write_status** | Status of the most recent AOF write operation |
| **aof_current_size**, **aof_base_size** | Current AOF size and base size, when present |
| **aof_pending_bio_fsync**, **aof_delayed_fsync** | Fsync activity/delays, when present |
| **current_cow_size**, **rdb_last_cow_size** | Copy-on-write pressure during fork and snapshot |

Some fields appear only when AOF is enabled, a background job is running, or the Redis version supports them. Do not treat an absent field as 0 or as a guarantee of healthy operation.

### 7.2. BGSAVE Accepting the Command Does Not Mean the Snapshot Is Complete

~~~text
BGSAVE -> Background saving started
INFO persistence: rdb_bgsave_in_progress:1
...
INFO persistence: rdb_bgsave_in_progress:0
INFO persistence: rdb_last_bgsave_status:ok
~~~

This example only shows an ideal progression. **BGSAVE** starts a background task; you must wait and verify the outcome before stating that the snapshot succeeded. Even if an RDB file exists on disk, it may be **stale** if the latest save failed.

### 7.3. AOF Enabled Does Not Mean Every Write Is Fsynced

AOF offers policies such as **appendfsync always/everysec/no**. **aof_enabled:1** only shows the mechanism is turned on; it does not prove every `SET` that returned `OK` is durably on disk or on a replica. When stronger acknowledgment is required, commands such as **WAIT** (replica replication acknowledgment) and **WAITAOF** (node AOF fsync under supported versions and conditions) have their own specific scopes.

If **aof_last_write_status:err**, do not continue reporting the system as "durable" simply because keys can still be read from RAM. Inspect disk, volume, quota, permissions, Redis logs, write failures, and backups.

### 7.4. Relating to RPO/RTO

- **RPO**: the maximum data loss window acceptable to the business.
- **RTO**: the maximum acceptable service recovery time.
- **INFO persistence** is a status source, not an actual recovery test.

To validate RPO/RTO, perform controlled crash/failover/restore drills and measure both surviving data and end-to-end application recovery time. Do not assume "`everysec` guarantees at most one second of loss under every failure mode."

### 7.5. Context of Fork, CoW, and Latency

BGSAVE/BGREWRITEAOF can spawn background child processes, causing fork latency, copy-on-write memory overhead, and disk I/O. If Java p99 spikes right when persistence runs, correlate **INFO persistence: current_cow_size**, **INFO stats: latest_fork_usec**, **INFO memory: RSS**, OS disk metrics, and command execution times.

Do not disable persistence on a production primary just to test a latency hypothesis. If configuration changes are needed, prepare backups, a runbook, a staging environment, and an assessment of data loss consequences.

### 7.6. When Redis Starts Up but Is Not Ready Yet

During loading, Redis can expose fields such as `loading_loaded_bytes`, `loading_loaded_perc`, and `loading_eta_seconds`. Some request types may be rejected or unavailable while dataset loading is in progress.

Service health is not just a `PING`: readiness also depends on dataset loading, replication state, Cluster slot ownership, Java reachability, and cache warm-up.

## 8. INFO stats: Command Load, Network, Cache Lookups, Expiration, and Eviction

### 8.1. Role of stats

~~~bash
redis-cli -p 6379 INFO stats
~~~

This section is essential for viewing **overall workload** and **events that occurred** since counters were initialized or reset. Distinguish instantaneous rates from cumulative counters.

| Field | Type | How to Read |
| --- | --- | --- |
| **total_commands_processed** | Counter | Total commands processed since last reset |
| **instantaneous_ops_per_sec** | Instantaneous rate estimate | Commands/s over Redis's current sampling window |
| **total_connections_received** | Counter | Total connections accepted |
| **rejected_connections** | Counter | Connections rejected due to `maxclients` |
| **total_net_input_bytes** | Counter | Bytes received over the network |
| **total_net_output_bytes** | Counter | Bytes sent over the network |
| **instantaneous_input_kbps** | Estimated rate | Inbound network throughput |
| **instantaneous_output_kbps** | Estimated rate | Outbound network throughput |
| **keyspace_hits** | Counter | Successful key lookups in the main dictionary |
| **keyspace_misses** | Counter | Failed key lookups in the main dictionary |
| **expired_keys** | Counter | Keys removed due to expiration |
| **evicted_keys** | Counter | Keys evicted due to `maxmemory` |
| **sync_full** | Counter | Full replication resyncs |
| **sync_partial_ok** | Counter | Accepted partial resyncs |
| **sync_partial_err** | Counter | Rejected partial resyncs |
| **latest_fork_usec** | Duration value | Duration of the latest fork, in microseconds |

Depending on version, fields such as **evicted_clients**, **active_defrag_hits**, **total_forks**, and dedicated replication network counters may also appear.

### 8.2. instantaneous_ops_per_sec Is Not API Requests/s

A single HTTP request can issue multiple Redis commands:

~~~text
GET /cart/42
    -> HGETALL cart:42
    -> GET cart:42:version
    -> EXPIRE cart:42 3600
~~~

One HTTP request can generate **3 Redis commands**, excluding exporter/health checks, scripts, or internal communication. Therefore, **instantaneous_ops_per_sec=3000** does not mean the application is receiving 3,000 HTTP requests/s.

To measure application load, compare against **Java HTTP RPS** and instrumentation tracking Redis operations per request.

### 8.3. Cache Hit Ratio from Counters

Commonly used formula for Redis lookups:

\[
\operatorname{hitRatio}=
\frac{\Delta \text{keyspace\_hits}}
{\Delta \text{keyspace\_hits}+\Delta \text{keyspace\_misses}}.
\]

Example with two samples one minute apart:

~~~text
T0: keyspace_hits=100000  keyspace_misses=20000
T1: keyspace_hits=109000  keyspace_misses=21000

Delta hits   = 9000
Delta misses = 1000
Lookup hit ratio in interval = 9000 / 10000 = 90%
~~~

This is the **Redis dictionary lookup ratio**, not proof that 90% of application requests avoided SQL queries. A single request may perform multiple lookups, scripts/commands may touch multiple keys, caching layers may use client-side caching, and an existing key may still hold a business-invalid payload.

If total delta hits + misses equals 0, **do not divide by 0** and do not automatically display 100%.

### 8.4. Expiration Differs from Eviction

**expired_keys** increases when keys reach their TTL and Redis removes them through expiration. **evicted_keys** increases when Redis removes keys due to `maxmemory` pressure and the configured eviction policy.

~~~text
TTL expires -> expired_keys increases, not necessarily due to RAM shortage.
maxmemory pressure -> evicted_keys increases, even if TTL has not expired.
~~~

If cache misses rise, inspect **expired_keys rate**, **evicted_keys rate**, TTL distribution, and traffic patterns. Do not recommend raising `maxmemory` when the main cause is overly short TTLs; likewise, do not increase TTLs when keys are being evicted due to memory pressure.

### 8.5. Network Bytes and Throughput

Take two samples of **total_net_input_bytes** and **total_net_output_bytes** 30 seconds apart:

\[
\operatorname{inBytesPerSecond}=
\frac{\text{inputBytes}(t_1)-\text{inputBytes}(t_0)}
{t_1-t_0}.
\]

Do not mix bytes/s and Redis's `kbps` naming without checking units (KB in some metrics follows Redis-specific conventions). When comparing against network interface metrics, verify whether Redis counters include replication traffic in your version/config or separate it into **total_net_repl_input_bytes/total_net_repl_output_bytes**.

### 8.6. Full Resyncs Are a Resource-Intensive Signal

If **sync_full** increases frequently:

- Replicas may be reconnecting after prolonged network drops.
- The replication backlog may be too small to support partial resyncs.
- Nodes may be restarting or topology may be changing.
- Diskless sync, network throughput, or memory may be under heavy load.

Correlate with **INFO replication**, persistence, logs, and network metrics. Simply increasing the replication backlog is insufficient if replicas keep going down due to config bugs or network issues.

### 8.7. Never Compute Deltas Across a Reset

Cumulative counters can reset to 0 after a restart or **CONFIG RESETSTAT**. If T0=20,000 and T1=200 after `run_id` changes, the raw delta of -19,800 **does not mean negative commands**. Split intervals at resets and mark the rate as missing/unknown rather than emitting negative values or false spikes.

## 9. INFO replication: Primary, Replica, Offsets, and Backlog

### 9.1. Role

~~~bash
redis-cli -p 6379 INFO replication
~~~

Replicas maintain copies and support failover, but replication is usually **asynchronous**. `INFO replication` reports connection/offset/buffer states; it **does not by itself prove that every ACKed write exists on the replica that gets promoted**.

| Field | When Useful |
| --- | --- |
| **role** | Whether the server is `master` (primary) or `slave` (replica, per Redis field naming) |
| **connected_slaves** | Number of replicas currently connected to a primary |
| **master_replid** | Identity of the replication stream generation |
| **master_repl_offset** | Current replication offset of the server |
| **repl_backlog_active**, **repl_backlog_size** | Whether the backlog is active and how large it is |
| **repl_backlog_histlen** | Amount of history currently retained in the backlog |
| **master_link_status** | Whether the replica's link to the primary is `up` or `down` |
| **master_last_io_seconds_ago** | Seconds since the last interaction on the replica |
| **master_sync_in_progress** | Whether the replica is currently undergoing a full sync |
| **slave_repl_offset** | Replication offset on the replica (per Redis field naming) |
| **slaveXXX** | Per-replica line: endpoint, state, offset, and lag |
| **master_failover_state** | Failover state if one is in progress |

### 9.2. Observing Both Primary and Replica

~~~text
Primary A: role=master, master_repl_offset=1000000
Replica B: role=slave, master_link_status=up,
           slave_repl_offset=997000
~~~

If both numbers are captured at roughly the same time, the difference is approximately **3,000 bytes in the replication stream**, **not 3,000 Redis commands or 3,000 missing keys**. Offsets advance by bytes in the replication stream, not by business record count.

Clock skew between nodes, network delay, and fluctuating write rates can make differences hard to interpret. Ensure valid timestamps, roles, node IDs, and topology.

### 9.3. Lag in Seconds and Lag in Bytes Are Not the Same

The **slaveXXX** line on a primary may include a **lag** attribute based on recent observations, while offsets estimate stream distance. A recently reconnected replica may report link up while still running a full synchronization or catching up on offsets. **master_link_status:up does not mean data is fully synchronized**.

Do not convert 3,000 bytes into "at most 3 seconds lost" by guessing a divisor; write throughput fluctuates, and a single large command can span many bytes.

### 9.4. Replication Backlog and Full Sync

The backlog enables a reconnecting replica to perform a **partial resync** when the needed changes are still in the backlog and the replication ID/offset match. Otherwise, a full sync may be required, creating network/disk/RAM pressure. Monitor:

- **INFO replication**: backlog, `connected_slaves`, offset/link state.
- **INFO stats**: `sync_full`, `sync_partial_ok`, `sync_partial_err`.
- **INFO persistence**: loading/snapshot and fork.
- OS network, disk, and Docker/Kubernetes restart events.

### 9.5. In Cluster Mode, INFO replication Only Describes One Shard/Node

~~~text
Primary A (slots 0..5460)   -> Replica A1
Primary B (slots 5461..10922) -> Replica B1
Primary C (slots 10923..16383) -> Replica C1
~~~

`INFO replication` on A does not include full replica status for B or C. To observe the entire Cluster, scrape every primary and replica with accurate labels. During slot resharding or failover, also check **CLUSTER NODES**, **CLUSTER SHARDS**, and **CLUSTER INFO**.

### 9.6. WAIT and WAITAOF Are Not Built-in Metrics in INFO replication

**WAIT** can block for replica acknowledgment up to the replication offset of writes on that connection; **WAITAOF** on supported Redis versions can wait for local/replica AOF fsync. Their outcomes are not equivalent to **master_link_status** or **slaveXXX lag** in INFO.

If business logic requires specific durability confirmations, instrument the **outcomes received by the application** from WAIT/WAITAOF rather than inferring from INFO that those ACKs occurred.

### 9.7. Post-Failover Diagnostics

When a replica is promoted:

1. Identify the new role, `master_replid`/`master_repl_offset`, and `run_id` of each node.
2. Check Cluster/Sentinel state if applicable.
3. Verify critical keys/transactions by request ID instead of concluding data completeness from **connected_slaves** alone.
4. Monitor replication full syncs and memory pressure on the new primary.
5. Review write policies, durability, and backup/DR to assess actual RPO.

## 10. INFO cpu and threads: Distinguishing Main Thread, Background, and I/O CPU

### 10.1. The cpu Section Reports Cumulative Time

~~~bash
redis-cli -p 6379 INFO cpu
~~~

| Field | Interpretation |
| --- | --- |
| **used_cpu_user** | Total user-space CPU time across threads in the Redis process |
| **used_cpu_sys** | Total kernel-space CPU time across threads |
| **used_cpu_user_main_thread** | User CPU time of the main thread |
| **used_cpu_sys_main_thread** | System CPU time of the main thread |
| **used_cpu_user_children** | User CPU time of background child processes |
| **used_cpu_sys_children** | System CPU time of background child processes |

The unit is typically **CPU seconds**, not instantaneous CPU percentage. Thus **used_cpu_user=500** does not mean CPU is currently at 500%. Compute the delta between two samples and divide by elapsed wall-clock time.

### 10.2. CPU Utilization Calculation Example

~~~text
T0: used_cpu_user_main_thread=100.0 s
    used_cpu_sys_main_thread=20.0 s

T1: used_cpu_user_main_thread=106.0 s
    used_cpu_sys_main_thread=22.0 s

Interval: 10 seconds
Delta main-thread CPU: (106-100)+(22-20)=8 CPU seconds
Main-thread utilization on one core: ~8/10=80%
~~~

This represents the percentage of **one CPU core during the interval**, not total CPU usage across a multi-core host. Total process CPU time can exceed elapsed wall-clock time when multiple I/O threads or background threads run in parallel.

### 10.3. Do Not Assume Redis Always Uses Strictly One Thread

Redis has a main event loop that executes many commands, plus I/O tasks, background frees, persistence child processes, and optional I/O threads depending on version and config. **INFO threads** on Redis 8.0+ can report clients/reads/writes per I/O thread.

~~~bash
# Useful only on Redis versions that support this section.
redis-cli -p 6379 INFO threads
~~~

An example field takes the form **io_thread_XXX:clients=...,reads=...,writes=...**. These numbers help analyze I/O workload distribution; they are not complete scheduling documentation or proof that every Redis command executes in parallel across cores.

### 10.4. When CPU Is High but commandstats Shows No Expensive Command

This can happen because CPU is consumed by:

- Snapshots/rewrites, background defragmentation, or object deallocation.
- Replication/network I/O, TLS, and managing many connections.
- Background work from modules/search/indexing.
- Container CPU throttling and host contention.

Combine **INFO cpu**, **INFO persistence**, **INFO stats**, **INFO memory**, **OS metrics (CPU time/throttling)**, and module metrics. Do not blame all CPU increases on GET/HSET simply because they are frequent commands.

### 10.5. Latency and CPU Do Not Always Move Together

A command can look very slow to Java because of **network timeouts or connection pool waits** while consuming very little server CPU. Conversely, a heavy Lua script can keep the event loop busy, delaying many clients at once. Always correlate CPU with client-side and server-side latency rather than relying solely on `used_cpu_user`.

## 11. INFO commandstats and errorstats: Which Commands Execute, Which Fail?

### 11.1. Breakdown by Command Type

~~~bash
redis-cli -p 6379 INFO commandstats
~~~

Illustrative output example:

~~~text
# Commandstats
cmdstat_get:calls=25000,usec=85000,usec_per_call=3.40,rejected_calls=4,failed_calls=2
cmdstat_hgetall:calls=800,usec=192000,usec_per_call=240.00,rejected_calls=0,failed_calls=0
~~~

| Subfield | Meaning |
| --- | --- |
| **calls** | Number of times the command reached execution |
| **usec** | Cumulative CPU time for this command type, in microseconds |
| **usec_per_call** | Average CPU microseconds per execution |
| **rejected_calls** | Commands rejected, possibly prior to execution |
| **failed_calls** | Commands that reached execution and failed |

In newer Redis versions (e.g., Redis 8.8+ per current documentation), fields such as **slowlog_count**, **slowlog_time_ms_sum**, and **slowlog_time_ms_max** may appear. Do not expect these fields on Redis 7.x.

### 11.2. Why usec_per_call Is Not p99

A `GET` command with **usec_per_call=3** can still have a small number of `GET` calls taking tens of milliseconds. Averages hide distribution tails. You need **latencystats** or **LATENCY HISTOGRAM** alongside Java metrics to analyze p95/p99.

Moreover, `commandstats` measures **command execution CPU time**, typically excluding socket wait time, client queues, network RTT, or SQL fallbacks in the application.

### 11.3. Identifying CPU-Heavy Command Groups

Suppose over 60 seconds:

~~~text
GET delta calls=100000, delta usec=300000
HGETALL delta calls=5000, delta usec=1500000
~~~

`GET` uses roughly **3 µs CPU/call** while `HGETALL` uses roughly **300 µs CPU/call**. Even though `HGETALL` is called far less often, its total execution CPU in the interval is higher. Inspect Hash sizes, payloads, network traffic, and how the application fetches data.

These are **illustrative figures**, not a Redis benchmark.

### 11.4. errorstats: Classifying Redis Error Replies

~~~bash
redis-cli -p 6379 INFO errorstats
~~~

Example:

~~~text
# Errorstats
errorstat_ERR:count=20
errorstat_WRONGTYPE:count=8
errorstat_OOM:count=3
~~~

Redis groups errors by **error reply prefix**—the first word after the hyphen in a RESP error. `ERRORSTATS` helps spot trends, but it does not give you the **key, user, exact command, or Java stack trace** that caused the error.

Common error prefixes can relate to:

- **WRONGTYPE**: code accessing a key with the wrong logical type or a schema race.
- **OOM**: `maxmemory` policy blocking memory-allocating writes.
- **READONLY**: application sending writes to a replica.
- **CROSSSLOT**: multi-key command touching multiple hash slots in a Cluster.
- **NOPERM/NOAUTH**: authentication or ACL permission issues.
- **ERR**: generic error with many possible causes.

Do not build a rigid one-to-one mapping from error prefix to root cause; inspect logs and full responses in the application.

### 11.5. rejected_calls and failed_calls Differ

A request can be rejected by Redis due to argument count, permissions, limits, or server state **before command logic executes**; another request enters command execution and fails at runtime. **rejected_calls** and **failed_calls** are two distinct signals.

For detailed analysis, combine `INFO commandstats` and `INFO errorstats` with Java exception metrics. Do not compute **failed_calls/calls** as "the overall request failure rate" if many commands were rejected before entering the `calls` denominator.

### 11.6. ERRORSTATS_DISABLED and Counter Resets

Redis can stop tracking `errorstats` if error cardinality becomes too high; INFO may report **ERRORSTATS_DISABLED** as a protective mechanism. When that happens, do not assume the absence of `errorstat_XXX` means errors have disappeared.

**CONFIG RESETSTAT** resets several statistics, affecting rate calculations. It is a state-modifying command and **must not be run in production just to practice an exercise**. When a reset occurs, mark the interval and restart calculations from the new baseline.

### 11.7. Investigation Priority

If latency is high:

1. Check which command groups have rising **delta usec/calls**.
2. Inspect **latencystats** for tail latency of those command groups.
3. Read **SLOWLOG** if permitted and configured appropriately.
4. Correlate with key sizes, network, Java GC, and the rest of the request path.

If errors are rising: start with **INFO errorstats** to classify, **commandstats** to identify associated commands, then check application traces/logs while protecting sensitive data.

## 12. INFO latencystats: Server-Side Latency Percentiles, Not End-to-End

### 12.1. Querying and Prerequisites

~~~bash
redis-cli -p 6379 INFO latencystats
~~~

Redis provides extended **latency tracking**, enabled by default in many modern Redis versions. Fields in `latencystats` appear only when supported by the server and when the corresponding tracking feature is enabled.

Illustrative example:

~~~text
# Latencystats
latency_percentiles_usec_get:p50=2.000,p99=15.000,p99.9=110.000
latency_percentiles_usec_hgetall:p50=15.000,p99=600.000,p99.9=3800.000
~~~

**Field names use `latency_percentiles_usec_XXX`** and configured percentiles (typically `p50`/`p99`/`p99.9`). All latency numbers in this example are in **microseconds**:

~~~text
p99 GET = 15 usec = 0.015 ms
p99.9 HGETALL = 3800 usec = 3.8 ms
~~~

Do not misread 3,800 microseconds as 3,800 milliseconds.

### 12.2. Do Not Treat latency_percentiles_usec as HTTP Latency

~~~text
HTTP request:        80 ms
Java pool wait:      20 ms
Network request RTT: 10 ms
Redis GET compute:   0.1 ms
SQL fallback/logic:  45 ms
Other overhead:      remainder
~~~

These timings are illustrative only. `INFO latencystats` shows **server-side command execution**, not Java queuing, TLS handshakes, TCP retransmissions, deserialization, external API calls, or response rendering.

**Do not declare Redis is not causing delays solely because server-side p99 is low**: network saturation, output buffers, and client pools can still be bottlenecks between Java and Redis.

### 12.3. Percentiles Cannot Be Added or Subtracted Like Counters

There is no valid formula saying **delta p99 = p99(t1) - p99(t0)** gives the interval's latency. Percentiles are distribution statistics; to get windowed p99, use an appropriate histogram or instrument client-side latency histograms per interval.

Do not take the **average p99** across multiple shards to compute Cluster-wide p99. You must **merge distributions/histograms** using supported weighted methods, or report per-shard p99 alongside end-to-end application p99.

### 12.4. Complementary LATENCY HISTOGRAM and LATENCY LATEST

~~~bash
redis-cli -p 6379 LATENCY HISTOGRAM GET HGETALL
redis-cli -p 6379 LATENCY LATEST
redis-cli -p 6379 SLOWLOG GET 10
~~~

**LATENCY HISTOGRAM** (Redis 7.0+) provides cumulative per-command histograms (when appropriate tracking is enabled) to inspect distribution tails. **LATENCY LATEST** is a threshold-based latency event monitor, distinct from histograms.

**SLOWLOG** records server-side command execution times above a threshold, excluding most network or Java overhead. If `latency-monitor-threshold` is 0 (event monitoring disabled), `LATENCY LATEST` may return no events even while `INFO latencystats` remains active.

### 12.5. Do Not Treat SLOWLOG as a Log of Every Command

SLOWLOG only samples commands slower than the configured threshold and has a bounded buffer; high-volume fast commands can drive high total CPU without producing slowlog entries. Slowlog data can expose arguments/keys, so access permissions and retention must be controlled.

### 12.6. Diagnosing a Command Group When Its p99 Increases

For example, when `HGETALL` p99 rises:

- Check **HLEN, MEMORY USAGE, OBJECT ENCODING** on an authorized sample Hash.
- Identify large payloads making responses expensive over the network and during deserialization.
- Compare **INFO commandstats: `cmdstat_hgetall` `usec_per_call`** and CPU.
- Check BGSAVE/BGREWRITEAOF, eviction, AOF I/O, and background tasks.
- Distinguish a single hot key from many keys sharing the same schema.

Do not immediately raise the Redis timeout from 100 ms to 10 seconds: that can mask latency thresholds and cause requests to pile up in Java.

## 13. INFO cluster, sentinel, and keyspace: Three Distinct Scopes

### 13.1. INFO cluster Only Indicates Cluster Mode

~~~bash
redis-cli -p 7000 INFO cluster
~~~

In Redis Open Source, the **cluster** section primarily contains:

~~~text
# Cluster
cluster_enabled:1
~~~

**cluster_enabled:1** indicates that the instance has Redis Cluster mode enabled—**not** that `cluster_state:ok` or that all 16,384 slots are healthy.

To inspect Cluster health, use dedicated Cluster commands:

~~~bash
redis-cli -p 7000 CLUSTER INFO
redis-cli -p 7000 CLUSTER NODES
redis-cli -p 7000 CLUSTER SHARDS
redis-cli -p 7000 CLUSTER SLOTS
~~~

**CLUSTER INFO** includes fields such as `cluster_state`, `cluster_slots_assigned`, `cluster_slots_ok`, `cluster_slots_pfail`, and `cluster_slots_fail`. Do not mix fields from **CLUSTER INFO** into **INFO cluster** output and build a collector with the wrong schema.

### 13.2. INFO sentinel Only Applies to Sentinel Instances

~~~bash
# Only call on a Sentinel endpoint, such as port 26379 in a lab environment.
redis-cli -p 26379 INFO sentinel
~~~

Key fields:

| Field | Meaning |
| --- | --- |
| **sentinel_masters** | Number of primaries monitored by Sentinel |
| **sentinel_tilt** | Whether Sentinel is in TILT mode |
| **sentinel_tilt_since_seconds** | Time spent in TILT mode, depending on version |
| **sentinel_total_tilt** | Total times TILT mode was entered |
| **sentinel_running_scripts** | Notification scripts currently running |
| **sentinel_scripts_queue_length** | Scripts waiting in queue |

**A Redis Sentinel process** and **a Redis data node** are two different roles. Running `INFO sentinel` on a data node will not produce Sentinel metrics that the node does not have. When monitoring a Sentinel-managed setup, verify:

- Whether Sentinel instances see the primary and replicas.
- Whether the Redis primary/replicas have healthy replication links.
- Whether Java applications discover and route to the new primary during failover.

**sentinel_tilt:1** signals that Sentinel is acting cautiously on decisions due to timing or scheduling issues; investigate event loop scheduling, system clocks, and logs rather than concluding all Redis data nodes are down.

### 13.3. INFO keyspace Shows Key Counts and TTLs per Logical Database

~~~bash
redis-cli -p 6379 INFO keyspace
~~~

Illustrative output:

~~~text
# Keyspace
db0:keys=120000,expires=85000,avg_ttl=3600000
db1:keys=4500,expires=2000,avg_ttl=600000
~~~

| Component | Meaning |
| --- | --- |
| **db0**, **db1** | Observed database index |
| **keys** | Number of keys in the database at sample time |
| **expires** | Number of keys with an expiration |
| **avg_ttl** | Estimated average TTL in **milliseconds** |
| **subexpiry** | Subkey/field-level expiration metric when supported by version |

Redis Cluster only supports **database 0**; do not interpret `db1` on a standalone Redis instance as belonging to another Redis Cluster's `db1`. When a database has no keys, the `dbN` line may be omitted rather than showing **keys=0**.

### 13.4. INFO keyspace Does Not Reveal the Largest Key

**keys=120000** does not mean the node holds 120,000 bytes of data, nor does it identify hot keys. A Redis node can have just a few thousand keys where each key is a massive Stream or Hash.

For deeper analysis:

~~~bash
redis-cli -p 6379 MEMORY USAGE cache:product:42
redis-cli -p 6379 TYPE cache:product:42
redis-cli -p 6379 INFO memory
~~~

With large keyspaces, use safe sampling or an appropriate exporter/statistics tool. **KEYS \*** in production can overload the server by scanning the entire keyspace; prefer bounded, controlled `SCAN`.

### 13.5. Fraction of Keys with TTL Is Not Cache Hit Ratio

Example:

~~~text
db0:keys=100000,expires=80000
=> 80% of current keys have an expiration.
~~~

This is **not** an 80% hit ratio, nor does it mean "80% of keys are about to expire." **avg_ttl** is an estimated TTL statistic, not a full histogram. For sessions or carts with widely varying TTLs, inspect the distribution instead of relying solely on an average.

### 13.6. Cluster Keyspace Aggregation Must Avoid Double-Counting Replicas

A Cluster has three primaries A, B, and C; A's keyspace represents only the dataset in the slots managed by A, and likewise for B and C. If you sum key counts across **both primaries and replicas**, you will double-count the replicated dataset.

To estimate Cluster-wide key count:

1. Identify the primaries owning slots at sample time.
2. Collect **INFO keyspace** from each primary.
3. Aggregate counts with primary/slot-ownership labels.
4. Flag samples taken during resharding or failover, as moving keys can make the summed snapshot slightly inconsistent.

Do not label metrics from a load-balanced seed endpoint as `instance="cluster"` and claim they represent the whole Redis Cluster.

## 14. Additional Sections and Version-Dependent Metrics

### 14.1. INFO modules and Module-Generated Sections

~~~bash
redis-cli -p 6379 INFO modules
redis-cli -p 6379 INFO everything
~~~

Redis modules can expose specialized metrics for Search, JSON, indexes, vector memory, time series, or other workloads. Some module-generated metrics depend on module version, existing data, and node role.

**INFO all** may list loaded modules, but **does not automatically return every module-generated INFO field**. To retrieve module-generated data, use **INFO modules** or **INFO everything** as supported by the server.

Do not treat **search_used_memory_indexes** and `used_memory_dataset` as completely disjoint byte pools to add blindly; understand the memory accounting rules of your module and Redis edition.

### 14.2. INFO threads Starting in Redis 8.0

The **threads** section reports the number of clients, reads, and writes handled per I/O thread. It helps inspect I/O processing distribution in supported versions, but does not replace CPU profiling, socket backpressure metrics, or command latency histograms.

~~~bash
redis-cli -p 6379 INFO threads
~~~

If the Redis version does not support it or no I/O threads are active, missing fields do not indicate a server error.

### 14.3. INFO keysizes: Key Scale Distribution by Data Type

Newer Redis versions support **keysizes** with histograms showing element counts or memory sizes by data type. Some memory-size histograms require **key-memory-histograms** to be enabled at startup (depending on version).

~~~bash
redis-cli -p 6379 INFO keysizes
~~~

This helps detect **dataset skew** or many high-cardinality aggregates without listing every key name. Histogram data is usually grouped into log2 buckets; do not interpret a bucket count as exact sizes of individual keys.

Per Redis 8.12+ documentation, Stream histograms also include entry counts alongside byte sizes when appropriately configured. Do not hardcode them into a Redis 7.4 dashboard and default missing values to 0.

### 14.4. INFO streams Starting in Redis 8.12

According to Redis Open Source 8.12 documentation, the **streams** section summarizes the distribution of consumer groups, pending entries, and consumer counts across Stream keys.

~~~bash
redis-cli -p 6379 INFO streams
~~~

Many histograms in this section require **stream-stats** to be enabled; if enabled mid-run, older Streams or consumer groups not yet touched may not be counted immediately, so metrics can **under-count** until those objects are observed through the relevant code paths.

Therefore, do not treat "no histogram lines" as "the Stream has no pending entries." Use **XINFO GROUPS** and **XPENDING** on the specific Stream when verifying backlog.

### 14.5. INFO hotkeys and Tracking Overhead

Redis versions supporting hotkey tracking can expose **INFO hotkeys**: `tracking_active`, `used_memory`, and `cpu_time` related to tracking.

~~~bash
redis-cli -p 6379 INFO hotkeys
~~~

**INFO hotkeys** reports the status and overhead of the tracking feature, not an exact list of every hot key across all versions. Hotkey collection commands and mechanisms vary by release (Redis 8.6+ introduces newer hotkey tools); confirm version and performance impact before enabling tracking in production.

If key names contain sensitive data, do not expose raw key names in public dashboards or traces.

### 14.6. INFO debug Is Strictly for Controlled Investigation

Some Redis versions provide **INFO DEBUG** with experimental metrics related to the event loop, allocator, or internal operations. This section is **not included in default INFO or INFO all** and may change or disappear without notice.

Do not build long-term SLO policies on unstable debug fields; rely on supported public metrics, application telemetry, and standard upgrade processes.

### 14.7. Version and Feature Milestones Are a Strict Contract

| Capability | Notable Milestone | Implementation Pitfall |
| --- | --- | --- |
| **INFO threads** | Redis 8.0+ | Absent on Redis 7.x |
| **LATENCY HISTOGRAM** | Redis 7.0+ | Requires appropriate latency tracking |
| **INFO latencystats** | Depends on Redis version and latency tracking | Missing fields do not mean p99=0 |
| **INFO hotkeys tracking** | Newer Redis, with changes in 8.6 | Not enabled by default across all editions |
| **INFO streams distribution** | Redis 8.12+ per docs | Requires `stream-stats`; may under-count after enabling |
| **INFO keysizes histograms** | Newer Redis, version-dependent | Some byte histograms require startup config |
| **Module-generated fields** | Depends on module/version/edition | `INFO all` does not automatically include all of them |

Design dashboards and collectors with a **version capability map**, rather than forcing every OSS, managed, or Redis Software deployment to emit the exact same metric list.

## 15. Turning INFO into Time-Series Signals: Counters, Gauges, Rates, and Percentiles

### 15.1. Classify Metrics Before Charting

| Type | Examples | Proper Processing |
| --- | --- | --- |
| **Monotonic counter** | `total_commands_processed`, `evicted_keys`, `keyspace_hits` | Compute delta/rate over an interval and handle resets |
| **Point-in-time gauge** | `connected_clients`, `used_memory`, `blocked_clients` | Plot directly; compare against thresholds and trends |
| **Redis instantaneous rate** | `instantaneous_ops_per_sec` | Read as Redis's estimated rate |
| **Cumulative CPU values** | `used_cpu_user`, `used_cpu_sys` | Take CPU-seconds delta and divide by elapsed wall time |
| **Latency percentiles** | `latency_percentiles_usec_get` | Do not sum or difference like counters |
| **Enum/status** | `role`, `aof_last_write_status`, `cluster_state` | Monitor states and transitions |
| **Identifier** | `redis_version`, `run_id`, `master_replid` | Attach as context and detect restarts |

### 15.2. Rate Formula

For a counter \(C\) increasing over \(\Delta t\) seconds on the **same node/process** with no reset:

\[
\operatorname{rate}(C)=\frac{C(t_1)-C(t_0)}{t_1-t_0}.
\]

Example:

~~~text
T0 = 09:00:00, total_commands_processed=500000
T1 = 09:00:20, total_commands_processed=504800
Delta = 4800
Rate = 4800/20 = 240 commands/s
~~~

The result 240 commands/s applies only to this interval; it does not necessarily equal **instantaneous_ops_per_sec** at T1 because the window and calculation method differ.

### 15.3. When Rates Are Negative or Denominators Are Invalid

If:

- \(C(t_1)<C(t_0)\), the counter may have reset or the target process changed.
- \(t_1=t_0\), there is no valid interval to compute a rate.
- The collector timed out and reused a stale sample.
- The Redis primary changed after failover, so the series no longer belongs to the same node.

Do not display raw negative rates or fake 1,000,000 events/s spikes. Mark the state as **unknown/stale/reset**, start a new interval, and inspect **INFO server**.

### 15.4. Cache Hit Ratio Is More Than Division

Suppose `keyspace_hits` rises by 9,000 and `keyspace_misses` rises by 1,000 in the same window: the lookup hit ratio is 90%. However:

- These metrics measure Redis dictionary lookups, not necessarily HTTP cache hits.
- Client-side caching can bypass Redis commands altogether.
- A single request can perform multiple lookups.
- Finding a key does not guarantee the business payload is valid or fresh.

Add application-side metrics—**cache_hit_business**, **cache_miss_business**, **cache_fallback_db_count**, **cache_stale_read_count**—with verifiable definitions.

### 15.5. Error Rates Should Not Rely Solely on errorstats

**errorstat_ERR count** can aggregate many unrelated generic errors. To measure `GET` error rate, distinguish:

- **cmdstat_get `rejected_calls`/`failed_calls`**.
- `GET` commands sent by the client and errors/timeouts observed in Java.
- Pre-execution server rejections versus socket errors without a RESP error reply.

Avoid using **errorstat_ERR / total_commands_processed** as an "HTTP error rate," since the numerator and denominator follow different definitions.

### 15.6. CPU Counters Can Exceed 100% of One Core

If the whole process uses 15 CPU seconds in 10 wall-clock seconds, that equals **150% of one core**—normal when multiple threads or background processes are active. Values >100% are not an exporter bug.

To compare against a 4-vCPU container, align with the OS/exporter's CPU percentage convention and check CPU quota/throttling limits.

### 15.7. Choosing Labels and Dimensions

Recommended time-series labels:

~~~text
environment = staging | production
service     = catalog-cache | order-service
cluster     = redis-catalog
node        = redis-catalog-0
role        = primary | replica
command     = get | hgetall | set | ...
section     = memory | stats | replication | ...
~~~

Never put **key names**, user IDs, request IDs, session tokens, or payloads into metric labels: this causes **high cardinality** and risks leaking sensitive data. Keep only general key categories/schemas when permitted.

In Redis Cluster, **role can change**, so **node identity** labels must be stable enough to distinguish resets from ownership changes. If an exporter merges multiple nodes into one series, rate/offset charts become meaningless.

### 15.8. Shorter Scrape Intervals Are Not Always Better

A 5-second dashboard may suit a latency-sensitive service, but across a large fleet, scraping `INFO all/everything` on many nodes adds network and CPU overhead. Choose intervals based on SLOs, response size, Redis version, and exporter capacity. You can collect `stats`/`memory`/`replication` more frequently than heavy module/debug sections or ad-hoc diagnostics.

Every alert should include **duration, evaluation window, baseline-aware thresholds**, and never page solely on a single instantaneous spike.

## 16. Java Lettuce: Reading and Parsing INFO Safely

### 16.1. Lettuce INFO API

In Lettuce, `RedisCommands` exposes methods such as **info()** and **info(String section)** returning **String**. Example running against a standalone lab Redis on port **6387**, without writing data:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisInfoReadDemo {
    private RedisInfoReadDemo() {}

    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create("redis://127.0.0.1:6387");
        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {
            RedisCommands<String, String> redis = connection.sync();

            String server = redis.info("server");
            String memory = redis.info("memory");
            String stats = redis.info("stats");

            System.out.println(server);
            System.out.println(memory);
            System.out.println(stats);
        } finally {
            client.shutdown();
        }
    }
}
~~~

In production, **do not print raw INFO into logs on every request**: it can expose sensitive metadata and bloat log volume. Parse only the needed fields, rate-limit collection, and handle connection/ACL/timeout errors.

### 16.2. Minimalist INFO Parser Tolerant of New Fields

Java 17 example parsing section and field structure:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class RedisInfoParser {
    private RedisInfoParser() {}

    public static Map<String, Map<String, String>> parse(String raw) {
        Map<String, Map<String, String>> sections =
                new LinkedHashMap<>();
        String current = "unknown";
        sections.put(current, new LinkedHashMap<>());

        if (raw == null || raw.isEmpty()) {
            return sections;
        }

        for (String line : raw.split("\\R")) {
            String text = line.trim();
            if (text.isEmpty()) {
                continue;
            }
            if (text.startsWith("#")) {
                current = text.substring(1).trim().toLowerCase();
                sections.putIfAbsent(current, new LinkedHashMap<>());
                continue;
            }

            // INFO field:value: split only at the first ':' character.
            int colon = text.indexOf(':');
            if (colon <= 0) {
                continue; // Skip malformed or future format.
            }
            String name = text.substring(0, colon);
            String value = text.substring(colon + 1);
            sections.get(current).put(name, value);
        }
        return sections;
    }

    public static Long parseLongOrNull(String rawValue) {
        if (rawValue == null) {
            return null;
        }
        try {
            return Long.parseLong(rawValue);
        } catch (NumberFormatException invalid) {
            return null; // Unknown/malformed is NOT automatically zero.
        }
    }
}
~~~

**Key idea:** INFO consists of **field:value** lines. For composite fields like **cmdstat_get:calls=...,usec=...** and **db0:keys=...,expires=...**, the base parser keeps the value intact. To emit individual metrics, add a second-level parser for **name=value** pairs that handles missing fields and unknown extensions.

### 16.3. Reading Counters and Computing Rates in Java

~~~java
import java.util.Map;

public final class RedisInfoRates {
    private RedisInfoRates() {}

    public static Double commandsPerSecond(
            String firstInfo,
            String secondInfo,
            long elapsedMillis,
            boolean sameServerRun) {

        if (!sameServerRun || elapsedMillis <= 0) {
            return null;
        }

        Map<String, String> first = RedisInfoParser
                .parse(firstInfo).getOrDefault("stats", Map.of());
        Map<String, String> second = RedisInfoParser
                .parse(secondInfo).getOrDefault("stats", Map.of());

        Long a = RedisInfoParser.parseLongOrNull(
                first.get("total_commands_processed"));
        Long b = RedisInfoParser.parseLongOrNull(
                second.get("total_commands_processed"));

        if (a == null || b == null || b < a) {
            return null; // Counter reset, missing or malformed.
        }
        return (b - a) * 1000.0 / elapsedMillis;
    }
}
~~~

The caller must verify **run_id/uptime and node/role** from `INFO server` and record monotonic sample timestamps. Production monitoring also needs exception handling, timeouts, shutdown hooks, clocks, histograms, and metrics exporters; this example focuses strictly on INFO parsing logic rather than a full monitoring service.

### 16.4. Sampling Must Be Decoupled from the Request Path

Architectural pattern:

~~~mermaid
flowchart LR
    A["Metrics scheduler / exporter"] --> B["Dedicated Redis monitoring connection"]
    B --> C["INFO server, memory, stats, replication"]
    C --> D["Version-aware parser"]
    D --> E["Gauges + counters + error states"]
    E --> F["Prometheus / OpenTelemetry"]
    F --> G["Dashboard + alert rules"]
    H["Java request path"] --> I["GET/HSET/XADD + client latency"]
    I --> F
~~~

**Do not** call `INFO all` on every HTTP request. Collect periodically in a dedicated metrics component, avoiding sharing small connection pools with latency-sensitive requests.

### 16.5. A Cluster-Aware Client Does Not Make INFO Cluster-Wide

`RedisClusterClient` can route commands to nodes, but `INFO` is a **per-server-instance** command without a key to select slots. Calling `INFO` through an arbitrary Cluster connection without specifying a target **reflects only whichever node happened to be queried**.

For an accurate Cluster dashboard, the scraper must:

1. Discover all primaries and replicas from topology.
2. Connect to **each node** using an appropriate endpoint/connection and monitoring permissions.
3. Label samples with node, role, cluster, version, and timestamp.
4. Aggregate according to metric semantics: key counts across primaries only (never add replicas), whereas physical RAM may be summed across all processes depending on the question.
5. Update topology during failovers or resharding to avoid double-counting or losing series when node IDs/roles change.

Never treat an `INFO stats` result from a seed node as the commands/s of the entire Cluster.

### 16.6. Safe Behavior When the Exporter Fails

If Redis is unreachable or returns `NOPERM`:

- Mark scrape failure/stale metrics instead of emitting zeros.
- Log the error class and endpoint (never log secrets or URIs containing passwords).
- Enforce timeouts and bounded backoff.
- Do not cause reconnect storms or require root privileges.
- Do not let monitoring automatically disable eviction, persistence, or ACLs just to turn metrics "green."

## 17. Standalone Redis Lab: Collecting and Interpreting INFO by Section

### 17.1. Lab Safety Rules

This lab uses Redis 7.4 in a dedicated Docker container on host port **6387**. The goal is **observation**, not running heavy workloads, disabling RDB/AOF on systems with real data, or running `FLUSHALL` on production Redis.

Prerequisites: Docker and an approved Redis image, port 6387 and container name **redis-info-lab** unused, a shell supporting the illustrative syntax, and a container holding no business data.

### 17.2. Starting a Non-Persistent Lab Redis

~~~bash
# Create only when certain the container name and port are unused.
docker run -d --name redis-info-lab \
  -p 127.0.0.1:6387:6379 \
  redis:7.4 redis-server \
  --save "" --appendonly no

docker exec redis-info-lab redis-cli PING
docker exec redis-info-lab redis-cli INFO server
~~~

Expected output: `PING` returns **PONG** and `INFO server` shows **redis_mode:standalone** and the corresponding **redis_version**. Because persistence is disabled in the lab, `INFO persistence` will report **aof_enabled:0**; this is intentional lab configuration, not an error.

**Do not copy these persistence-disabling flags into any Redis instance serving business data.**

### 17.3. Collecting Baseline Samples

~~~bash
docker exec redis-info-lab redis-cli INFO server
docker exec redis-info-lab redis-cli INFO clients
docker exec redis-info-lab redis-cli INFO memory
docker exec redis-info-lab redis-cli INFO persistence
docker exec redis-info-lab redis-cli INFO stats
docker exec redis-info-lab redis-cli INFO commandstats
docker exec redis-info-lab redis-cli INFO errorstats
docker exec redis-info-lab redis-cli INFO latencystats
docker exec redis-info-lab redis-cli INFO replication
docker exec redis-info-lab redis-cli INFO keyspace
~~~

Record **T0**, at minimum:

~~~text
server.run_id, uptime_in_seconds, redis_version, redis_mode
clients.connected_clients, blocked_clients
memory.used_memory, used_memory_rss, maxmemory
stats.total_commands_processed
stats.keyspace_hits, keyspace_misses
stats.expired_keys, evicted_keys
replication.role
~~~

Store observed values according to your lab environment policy; do not commit sensitive data to the repository. Each `INFO` call also counts as command traffic, so **total_commands_processed increases due to the lab observations themselves**.

### 17.4. Creating Keys with TTL

~~~bash
docker exec redis-info-lab redis-cli SET lab:info:product:1 book EX 60
docker exec redis-info-lab redis-cli SET lab:info:product:2 pen EX 120
docker exec redis-info-lab redis-cli HSET lab:info:user:42 name An city Hue
docker exec redis-info-lab redis-cli SADD lab:info:tags redis java
docker exec redis-info-lab redis-cli INFO keyspace
~~~

On a clean container, `db0` **expires** will be greater than 0 after `SET EX`. **avg_ttl** depends on measurement timing; do not expect exactly 60,000 or 120,000 ms. If the container holds other keys, the key count will exceed the example.

### 17.5. Observing Cache Hits and Misses

~~~bash
docker exec redis-info-lab redis-cli INFO stats
docker exec redis-info-lab redis-cli GET lab:info:product:1
docker exec redis-info-lab redis-cli GET lab:info:unknown:1
docker exec redis-info-lab redis-cli GET lab:info:product:2
docker exec redis-info-lab redis-cli INFO stats
~~~

`GET` on an existing key increments **keyspace_hits**, while `GET` on a missing key increments **keyspace_misses**. If a TTL expired or another client accessed the instance, deltas may not equal exactly 2 hits and 1 miss. Compute the hit ratio using **delta hits/(delta hits + delta misses)** for the interval, not lifetime totals if you want an interval metric.

### 17.6. Observing commandstats and errorstats

~~~bash
docker exec redis-info-lab redis-cli INFO commandstats
docker exec redis-info-lab redis-cli INFO errorstats

# Intentionally run a wrong logical type ONLY on the lab String key.
docker exec redis-info-lab redis-cli HGET lab:info:product:1 name

docker exec redis-info-lab redis-cli INFO errorstats
docker exec redis-info-lab redis-cli INFO commandstats
~~~

Running `HGET` on a String key returns **WRONGTYPE**. If the key's TTL already expired, the command returns `nil` instead of `WRONGTYPE`; recreate a fresh non-expired key if needed. Never intentionally trigger OOM, disk-full, or replica failures on production Redis just to see metrics on a dashboard.

### 17.7. Observing Memory and Expiration

~~~bash
docker exec redis-info-lab redis-cli MEMORY USAGE lab:info:user:42
docker exec redis-info-lab redis-cli INFO memory
docker exec redis-info-lab redis-cli INFO keyspace
docker exec redis-info-lab redis-cli INFO stats
~~~

Once TTLs expire and Redis actively or lazily removes keys, **expired_keys** increases. Removal timing does not necessarily align with the exact millisecond TTL reaches 0. Because the lab sets no `maxmemory` cap, **do not expect evictions to occur automatically**.

### 17.8. Java and Parsing Against Lab Redis

Run **RedisInfoReadDemo** from section 16 against port 6387 in an authorized Java environment:

- `INFO server` contains `redis_version`/`redis_mode`/`run_id`.
- `INFO stats` contains `total_commands_processed` and hits/misses.
- The parser ignores new fields and does not treat missing fields as zero.
- Do not call `INFO all` on every HTTP request.

In production, collect `INFO` periodically over a dedicated monitoring connection and monitor its cost.

### 17.9. Cleaning Up Only the Lab Container

~~~bash
# ONLY remove the redis-info-lab container owned by this lab.
# Data inside this container's writable layer will be lost.
docker rm -f redis-info-lab
~~~

Do not delete volumes, networks, or other containers without confirming ownership.

### 17.10. Verification Matrix

| Experiment | INFO Section to Check | Correct Conclusion |
| --- | --- | --- |
| `PING`, `INFO server` | `server` | Server/version/uptime |
| Open additional `redis-cli` sessions | `clients` | `connected_clients` reflects connections |
| `SET EX` and `keyspace` | `keyspace` | `db0` contains keys and expirations |
| `GET` hit/miss | `stats` | `keyspace_hits`/`misses` change |
| `HGET` on String key | `errorstats`, `commandstats` | `WRONGTYPE` and failed calls |
| `HSET` a few fields | `memory` | Footprint changes, no fixed byte count |
| Wait for TTL expiry | `stats`, `keyspace` | `expired_keys` increases upon removal |
| AOF disabled | `persistence` | `aof_enabled=0` per lab config |
| `INFO replication` | `replication` | `role=master` on standalone |

**Lab limitations:** a small dataset cannot substitute for load testing, failover drills, persistence restore drills, or observing a real Redis Cluster.

## 18. From Metrics to Dashboards, Alerts, and Runbooks

### 18.1. Dashboards Must Answer Operational Questions

A Redis dashboard can be organized into rows:

~~~text
1. Availability: up, scrape_success, run_id change, role changes
2. Client pressure: connected_clients, blocked_clients, Java pool wait
3. Throughput: commands/s, network input/output bytes/s
4. Cache behavior: hit ratio, misses/s, evictions/s, expirations/s
5. Memory: used_memory/maxmemory, RSS/container limit, fragmentation
6. Persistence: RDB/AOF status, fsync delays, fork/CoW
7. Replication: link, offsets, full resyncs, replica lag
8. Latency: per-command p99, Java p99, slowlog/latency events
9. Cluster: slot coverage, MOVED/ASK, per-shard load
10. Business: DB fallback, queue lag, request failure rate
~~~

**Redis Cluster dashboards must show both aggregated and per-node views**, especially top-N primaries by RAM, CPU, network, latency, and eviction. Cluster-wide averages can hide a hot shard.

### 18.2. Alert on Failure Modes, Not Isolated Metrics

| Scenario | Signal Combination | Priority Action |
| --- | --- | --- |
| Clients cannot connect | `up`, `rejected_connections` rate, `connected_clients`/`maxclients`, Java connect errors | Check pool/reconnect storm/FDs |
| Cache hit drops | Hit ratio, miss rate, `evicted_keys` rate, DB fallback latency | Distinguish TTL, eviction, and workload |
| Node near OOM | `used_memory`/`maxmemory`, RSS/container limit, OOM errors | Find large keys, buffers, fragmentation |
| Persistence fails | `rdb_last_bgsave_status`, `aof_last_write_status`, disk alerts | Fix I/O and protect data |
| Replica falling behind | `master_link_status`, offsets, `sync_full`/`partial_err` | Investigate network/backlog/full sync |
| Tail latency rises | `latencystats` p99, `commandstats` usec, Java p99, CPU/IO | Separate Redis execution from client/network |
| Cluster missing slots | `CLUSTER INFO` slots_ok/fail, node role, health | Follow Cluster/failover runbook |
| Streams consumer backlog | Stream lag, PEL, Java consumer failures | Check consumers, retries, retention |

Alert thresholds must be grounded in **SLOs, environment, baselines, sustained duration, and business impact**. For instance, memory >80% may be an early warning in one system, but it is not a universal rule: a cache using `allkeys-lru` may intentionally operate near `maxmemory` while hit ratio and eviction rates remain healthy.

### 18.3. Runbook A — Java Timeouts Rise While latencystats Stays Low

1. Check **Java Redis command duration, pool borrow wait, and timeouts**.
2. Identify the exact Redis node/connection/slot, not just the seed hostname.
3. Read **INFO clients**: `connected_clients`, `blocked_clients`, output buffers.
4. Read **INFO stats**: throughput, `rejected_connections`, and network.
5. Check network RTT/retransmits, TLS, JVM GC/CPU throttling.
6. Compare **INFO latencystats** to see if commands are genuinely slow inside Redis.
7. If server-side latency is low while pool wait is high, fix pool sizing, backpressure, and request queue length before increasing timeouts.

**Correct classification:** Redis may not be executing `GET` slowly because commands **have not even been sent yet** while Java waits on a connection—not because nothing is wrong.

### 18.4. Runbook B — Redis OOM or Rising Evictions

1. **INFO memory**: `used_memory`, `maxmemory`, `maxmemory_policy`, RSS.
2. **INFO stats**: `evicted_keys` rate, `keyspace_hits`/`misses`, `expired_keys`.
3. **INFO keyspace**: key count and fraction with TTL.
4. Use controlled key-size sampling to locate growing key schemas.
5. Check replication buffers, slow Pub/Sub clients, and fork CoW.
6. If Redis is a cache, tune TTL/eviction/capacity; if Redis holds critical state, do not switch blindly to `allkeys` eviction without a data-preservation plan.
7. Compare Java cache hit ratio, DB fallback, and error rate after remediation.

### 18.5. Runbook C — AOF/BGSAVE Failure

1. Read **INFO persistence**: `aof_last_write_status`, `rdb_last_bgsave_status`, active jobs.
2. Check disk quota, inodes, permissions, volumes, and Redis logs.
3. Compare last successful snapshot, independent backups, and agreed RPO.
4. Check memory/fork/CoW and process/container health.
5. Remediate the root cause and verify persistence succeeds on the server.
6. Run a restore drill in an isolated environment before declaring recoverability restored.

Do not disable **stop-writes-on-bgsave-error** in production just to hide disk errors or keep accepting writes without a data-safety plan.

### 18.6. Runbook D — Replica Lag or Failover

1. Collect **INFO server/replication** on both primary and replica, recording timestamp/role.
2. Check **master_link_status**, offsets, backlog, `sync_full`/`partial_err`.
3. Identify full resyncs, network degradation, disk/CPU bottlenecks, and write rates.
4. Inspect **CLUSTER NODES/SHARDS** or Sentinel when applicable.
5. Reconcile ACKed request IDs against the source of truth and evaluate potential post-failover write loss.
6. Add idempotency, RPO monitoring, and backup/DR improvements where gaps remain.

### 18.7. Runbook E — GET/HGETALL Server p99 Spikes

1. Use **INFO commandstats** to find commands with large CPU deltas.
2. Use **INFO latencystats** and **LATENCY HISTOGRAM** to inspect tails.
3. Check **SLOWLOG GET** for heavy commands when appropriate data is present.
4. Sample **TYPE, OBJECT ENCODING, MEMORY USAGE**, and cardinality by key schema.
5. Check hot keys, Redis Cluster slots, network payload, and response sizes.
6. Correlate with `INFO cpu`, persistence, background fork/CoW, and OS metrics.
7. Benchmark schema/partitioning/pagination/serialization fixes before rollout.

### 18.8. Monitoring Itself Must Be Monitored

If the exporter stops scraping, charts can freeze while Redis is failing. Ensure:

- **scrape_success / up** and last sample timestamp.
- Alerts when metrics are stale/missing for too long.
- Distinction between `NOPERM`, timeouts, version mismatches, and parse errors.
- Never convert missing metrics into `0`.
- Appropriate retention on collectors/Prometheus/OpenTelemetry.

A flat-zero chart is not proof that Redis is trouble-free if the exporter is failing to parse or querying the wrong endpoint.

### 18.9. Handling Sensitive Metrics Safely

INFO can expose configs, paths, IPs/ports, and module details; `CLUSTER NODES`/Sentinel also expose topology. Metrics collection must enforce ACLs, encryption, data access controls, and retention limits. Never put Redis passwords, tokens, PII-bearing keys, or payloads into logs or traces as error examples.

## 19. Checklist, Common Misconceptions, and Exercises

### 19.1. INFO Observability Implementation Checklist

| Question | Required Evidence |
| --- | --- |
| Which Redis instance is this endpoint? | `INFO server` `redis_mode`, `redis_version`, `run_id` |
| Are permissions sufficient for needed sections? | Least-privilege ACL, clear scrape errors |
| Are primary/replica/Sentinel separated? | `INFO replication`, `INFO sentinel`, and discovery |
| If Cluster, is every node scraped? | `CLUSTER SHARDS`/`NODES` + target inventory |
| Does each metric have the right unit? | `usec`, seconds, bytes, milliseconds, rates |
| Are gauges and counters separated? | Conversion and rate rules |
| Are counter resets handled? | `run_id`/uptime/reset detection |
| Are missing metrics handled properly? | Missing/unsupported/stale distinct from `0` |
| Does `INFO all` cover needed module metrics? | `INFO modules`/`everything` where appropriate |
| Do newer Redis versions change fields? | Version capability map, schema-tolerant parser |
| Is the Java client pool observed? | Pool wait, active/idle, timeouts, reconnects |
| Is memory measured at both layers? | Redis `used_memory` and RSS/container limit |
| Are eviction and expiration distinguished? | `INFO stats` `evicted_keys` and `expired_keys` |
| Is persistence tested? | `INFO persistence` and restore drills |
| Are replica lag/failover tracked? | `INFO replication`, topology, offsets |
| Are both command p99 and HTTP p99 tracked? | `INFO latencystats` alongside application latency |
| Are error replies categorized? | `INFO errorstats` + Java exceptions |
| Is full slot coverage checked? | `CLUSTER INFO`, not just `INFO cluster` |
| Are monitoring dropouts detected? | `scrape_success`/`up`/`last_sample_age` |
| Are sensitive data leaks prevented? | ACL/TLS, redaction, label policy |
| Are dashboards both per-node and cluster-wide? | Aggregation rules separating primary/replica |
| Are alerts tied to SLOs? | Window, threshold, duration, and action plan |

### 19.2. Common Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "INFO returns a JSON response." | Traditionally it is text organized by sections and `field:value` pairs. |
| "INFO all includes every module metric." | Module-generated data often requires `INFO modules`/`everything`. |
| "A missing INFO field means value 0." | It may be unsupported, disabled tracking, or a different version/edition. |
| "INFO from a Redis Cluster seed represents the whole Cluster." | INFO applies only to the connected node. |
| "INFO cluster includes `cluster_slots_ok`." | Slot health fields belong to `CLUSTER INFO`. |
| "`connected_clients` is the number of HTTP users." | It is the number of Redis client connections. |
| "`blocked_clients > 0` always means Redis is hung." | It can be an intentionally designed blocking operation. |
| "`used_memory` is total container RAM." | RSS, overhead, and child CoW can all differ. |
| "RSS not dropping after `DEL` is a memory leak." | The allocator may retain pages for reuse. |
| "`aof_enabled:1` means every `SET` is fsynced." | Depends on `appendfsync` and actual write state. |
| "`BGSAVE` returning OK/started means the snapshot is done." | Must check `rdb_bgsave_in_progress` and last status. |
| "`instantaneous_ops_per_sec` is HTTP requests/s." | One HTTP request can issue many Redis commands. |
| "`keyspace_hits/(hits+misses)` is business cache hit ratio." | It measures Redis dictionary lookups under Redis semantics only. |
| "`expired_keys` and `evicted_keys` are the same." | TTL expiration differs from `maxmemory` eviction. |
| "`master_repl_offset` minus `slave_repl_offset` is missing key count." | The difference is in replication stream bytes. |
| "Replica link up means zero write loss on failover." | Replication is usually asynchronous; evaluate RPO/idempotency. |
| "`used_cpu_user=80` means Redis uses 80% CPU." | It is cumulative CPU time; compute delta over wall time. |
| "`cmdstat_get` `usec_per_call` is GET p99." | It is average execution CPU time. |
| "`latency_percentiles_usec` is in milliseconds." | Its unit is **microseconds**. |
| "Low Redis GET p99 means HTTP p99 is also low." | Java pool/network/DB fallback may dominate. |
| "SLOWLOG captures every command." | It only captures commands meeting threshold and retention limits. |
| "No latency events means zero latency." | Latency event monitoring has a threshold and may be disabled. |
| "`DBSIZE` on one Cluster node is total Cluster keys." | Must aggregate across primaries at a consistent point in time. |
| "Compute rate via `t1 - t0` even across restarts." | Counter resets require splitting intervals. |
| "Missing exporter metrics = healthy Redis." | Must alert on monitoring failures and stale data. |
| "`INFO streams` is always available on Redis 7.4." | Newer metrics depend on version/features such as Redis 8.12+. |

### 19.3. Self-Check Questions

1. Why is `PING` returning `PONG` insufficient to prove Redis is serving the application reliably?
2. What option is `INFO` without arguments equivalent to?
3. How do `INFO all` and `INFO everything` differ?
4. Why must an INFO parser split `field:value` on the first colon?
5. Why should you never assume a missing INFO metric equals 0?
6. What issues do `run_id` and `uptime_in_seconds` help detect?
7. How does `connected_clients` differ from HTTP user count?
8. Is an increase in `blocked_clients` always an error?
9. How do `used_memory` and `used_memory_rss` differ?
10. Why can a container hit OOM even before `used_memory` reaches `maxmemory`?
11. Which fields should you check to confirm `BGSAVE` has completed?
12. Why does `aof_enabled:1` not prove a `SET` that just returned `OK` is fsynced?
13. Does `instantaneous_ops_per_sec` equal application requests/s?
14. If hits increase by 800 and misses increase by 200 in an interval, what is the Redis lookup hit ratio?
15. How does `expired_keys` differ from `evicted_keys`?
16. What does a replica with link up but a lower offset than the primary indicate?
17. Can replication lag in bytes be directly converted into missing transaction count?
18. What unit does `used_cpu_user` use? Why should it not be read directly as CPU%?
19. Do `commandstats` `usec_per_call` and `latencystats` p99 mean the same thing?
20. A Redis command p99 of 1,500 microseconds equals how many milliseconds?
21. What is the key difference between `INFO cluster` and `CLUSTER INFO`?
22. Does `INFO keyspace` return per-DB key counts and a full TTL histogram?
23. Why does summing `INFO keyspace` across both primaries and replicas cause double-counting?
24. What risks do new INFO sections in Redis 8.x pose to older exporters?
25. When a Redis exporter stops working, which alert detects it even if the Redis dashboard looks normal?
26. Which metrics should a Java application add to distinguish slow Redis execution from high pool wait?
27. If `errorstats` reports many `WRONGTYPE` errors, which data sources do you inspect next?
28. When `used_memory` drops while RSS stays high, what is the proper investigation step?
29. Why should you not average p99 across multiple primaries as the Cluster-wide p99?
30. Design a 5-row dashboard using minimal INFO sections and state the goal of each row.

### 19.4. Suggested Answers

1. `PING` only shows a single simple command was processed; it reveals nothing about latency, memory, persistence, replication, or client pools.
2. **INFO default**.
3. **everything** can include module-generated INFO sections; **all** does not automatically include them.
4. Because the value may contain colons or `name=value` lists; the entire right-hand side must be preserved.
5. A field may be absent due to version, module, mode, or configuration, rather than representing a measured `0`.
6. Detecting restarts/process changes and identifying counter reset boundaries.
7. One HTTP user does not map 1:1 to one Redis connection.
8. No; `BLPOP`/`XREAD BLOCK` may be waiting intentionally.
9. Redis allocator allocations differ from OS-reported resident memory.
10. RSS, fork/CoW, buffers, allocator fragmentation, and limits outside `maxmemory` all consume memory.
11. **rdb_bgsave_in_progress=0**, **rdb_last_bgsave_status=ok**, and an expected `rdb_last_save_time`.
12. Because fsync depends on `appendfsync`, I/O, and actual execution conditions.
13. No; each application request can issue multiple Redis commands.
14. \(800/(800+200)=80\%\).
15. TTL expiration differs from eviction caused by memory pressure.
16. The replica may not have caught up yet; examine timestamps, link state, and full sync status.
17. No; offsets count replication stream bytes, not transaction counts.
18. Cumulative CPU seconds; divide the delta by elapsed wall time.
19. No; average CPU/call differs from a percentile of the latency distribution.
20. **1.5 ms**.
21. `INFO cluster` mainly reports `cluster_enabled`; `CLUSTER INFO` reports `cluster_state` and slot coverage.
22. `INFO keyspace` reports key count, expires, and `avg_ttl` per DB, not a full TTL histogram.
23. Replicas duplicate the primary's dataset, so adding them counts the same data multiple times.
24. New/missing fields, schema changes, and version/edition differences can break parsers or trigger false alerts.
25. **scrape_success/up/last_sample_age** or stale-metric checks.
26. Connection borrow wait, active/idle pool counts, command RTT, retries, GC, and network metrics.
27. `commandstats`, Java exceptions, key schemas/`TYPE`, and controlled traces/logs.
28. Inspect `allocator_frag_bytes`, `used_memory_peak`, RSS, memory churn, and OS/container metrics.
29. Percentiles cannot be directly added or averaged into a merged distribution percentile.
30. Example: server/availability; clients; memory/stats; persistence/replication; commandstats/latencystats.

### 19.5. Integrated Case Study Exercise

An e-commerce Java platform runs a Redis Cluster with 3 primaries + 3 replicas for product caching, shopping carts, and Streams processing order updates. Over the last 15 minutes:

~~~text
HTTP catalog p99: 25 ms -> 260 ms
Redis node B used_memory/maxmemory: 88% -> 98%
Redis node B evicted_keys: 1000 -> 12000
Redis node B keyspace_misses: rising rapidly
Redis node B HGETALL p99 at server: still < 1 ms
Java catalog DB fallback p99: 180 ms
Replica B1 master_link_status: up, offset lag increasing
A Redis exporter on node C stopped scraping
~~~

These numbers are **exercise data**, not a real observed incident.

Answer the following:

1. Which INFO sections should you collect first on B, B1, and C?
2. What is the likely mechanism increasing HTTP latency even though Redis `HGETALL` remains fast on the server?
3. How do you distinguish eviction due to memory pressure from expiration due to TTL?
4. What additional metrics should be checked on the Java pool and PostgreSQL?
5. What does B1's offset lag tell you, and what does it **not** guarantee about failover?
6. How should you handle exporter C stopping scrapes to avoid concluding node C has 0 requests/s?
7. Propose SLO-based alerts and a rollback/canary runbook for a `maxmemory`/TTL change.
8. To compute total Cluster keys and total Cluster QPS, how should you handle primaries/replicas and sampling timestamps?
9. With a growing Streams backlog, what can newer `INFO streams` add, and why can you not assume Redis 7.4 supports the same metrics as Redis 8.12?
10. Write an incident summary distinguishing **symptoms, measured data, hypotheses, tests, and remediation decisions**.

**Completion criteria:** never treat a single INFO number as a confirmed root cause; always attach the right node, role, version, unit, and time window, and verify using appropriate application/OS metrics.

### 19.6. Official References

Consult the links matching your **deployed Redis version / managed provider**:

- [Redis INFO — sections, metric definitions, and output](https://redis.io/docs/latest/commands/info/)
- [Redis MEMORY STATS — dataset/overhead/allocator breakdown](https://redis.io/docs/latest/commands/memory-stats/)
- [Redis LATENCY HISTOGRAM — cumulative latency distribution](https://redis.io/docs/latest/commands/latency-histogram/)
- [Redis Latency Monitoring — event monitor, thresholds, and LATENCY commands](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency-monitor/)
- [Redis CLI — latency tools and command-line observation](https://redis.io/docs/latest/develop/tools/cli/)
- [Redis CLUSTER INFO — health and hash slots](https://redis.io/docs/latest/commands/cluster-info/)
- [Redis CLUSTER SHARDS — per-shard topology](https://redis.io/docs/latest/commands/cluster-shards/)
- [Redis SLOWLOG GET — commands with high execution time](https://redis.io/docs/latest/commands/slowlog-get/)
- [Redis Lettuce Java client — application development documentation](https://redis.io/docs/latest/develop/clients/lettuce/)

**Conclusion:** **INFO is organized into sections to answer distinct operational questions**: `server` for identity and version; `clients` for connection pressure; `memory` for RAM and fragmentation; `persistence` for RDB/AOF; `stats` for load, cache lookups, expiration, and eviction; `replication` for replica state; `cpu`/`commandstats`/`latencystats`/`errorstats` for execution cost and errors; and `cluster`/`sentinel`/`keyspace`/`modules` plus newer sections for topology, key distribution, and specialized capabilities. In production, always match **node, Redis version, timestamp, metric type, and unit**, compute rates safely across counter resets, distinguish server-side latency from end-to-end Java latency, and investigate using dashboards and runbooks. **INFO guides diagnosis, but does not replace tracing, OS metrics, backup restore drills, or real business-level verification.**
