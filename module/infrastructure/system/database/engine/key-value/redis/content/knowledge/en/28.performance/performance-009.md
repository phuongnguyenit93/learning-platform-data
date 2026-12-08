# Impact of CPU, Network, Swap, and OS Settings on Redis Performance

## 1. Context: Redis Is Fast, Yet Still Bound by System Limits

Redis serves String, Hash, Set, Sorted Set, Streams, and other structures primarily in RAM, yet actual request latency is not decided by Redis command execution time alone. A `GET` request can be tiny in CPU terms yet still run slowly because the Java client waits for a connection, network RTT is high, the host suffers CPU throttling, pages swapped out to disk, or the OS is running background tasks.

For example, an online learning platform uses Redis for:

| Workload | Command or mechanism | Characteristics |
|---|---|---|
| Lesson detail cache | `GET`/`SET EX` | Many small, latency-sensitive requests |
| Views and scores | `INCR`/`ZINCRBY` | Frequent updates, hot keys present |
| Student lists | `SADD`/`SMEMBERS` | Easily returns huge payloads when reading all |
| Course state | `HGETALL`/`HSET` | Hash size and serialization matter |
| Event streams | `XADD`/`XREADGROUP` | Appends, blocking reads, retention, and client throughput |
| Sharded caching | Redis Cluster | Routing, redirects, and multi-node connections |

A `PING` taking 0.2 ms from the Redis host itself does not mean a Java API in another network zone gets replies in 0.2 ms. Nor should every high `p99` be blamed on "slow" Redis commands: most of the delay may happen before the command ever reaches Redis.

This lesson belongs to the **Performance** chapter of `DATABASE_ENGINE_KEY_VALUE_REDIS`, integrating CPU, network, swap, and OS settings analysis with Java clients, key design, caching, replication, persistence, and Redis Cluster.

### Learning Objectives

After studying this lesson, you can:

1. Decompose latency into client/pool, network, Redis queueing/execution, and serialization.
2. Understand that traditional Redis command execution largely runs through a **main event loop**, while recognizing I/O threads and background jobs.
3. Distinguish CPU saturation, CPU throttling, noisy neighbors, swap/page faults, and disk I/O.
4. Measure RTT, bandwidth, packet loss, connection counts, and pipelining impact.
5. Explain why Redis `used_memory`, RSS, and container memory limits differ.
6. Evaluate the benefits/risks of Linux `vm.overcommit_memory`, Transparent Huge Pages, `somaxconn`, and file-descriptor limits.
7. Assess the impact of `BGSAVE`, `BGREWRITEAOF`, copy-on-write, and AOF fsync.
8. Use `INFO`, `SLOWLOG`, `LATENCY`, `redis-cli --latency`, and OS metrics to diagnose bottlenecks.
9. Design benchmarks isolating CPU, network, and swap effects; interpret p50/p95/p99 in context.
10. Build runbooks and Java clients with proper connection management, timeouts, backpressure, and retries.

## 2. Decompose End-to-End Latency Before Optimizing

### 2.1. Model of a Single Redis Command

~~~mermaid
flowchart LR
    A["Java request"] --> B["Wait for connection / encode"]
    B --> C["Network request"]
    C --> D["Redis socket/input queue"]
    D --> E["Command execution"]
    E --> F["Reply serialization / output buffer"]
    F --> G["Network response"]
    G --> H["Java decode / thread scheduling"]
~~~

An estimation model:

\[
T_{\mathrm{end2end}}\approx
T_{\mathrm{pool}}+
T_{\mathrm{encode}}+
T_{\mathrm{request\ network}}+
T_{\mathrm{queue}}+
T_{\mathrm{command}}+
T_{\mathrm{reply\ network}}+
T_{\mathrm{decode}}.
\]

This is a **reasoning model**, not components that can always be measured individually from Redis. Interaction between stages also creates queueing: as CPU or network nears saturation, even tiny commands wait longer.

### 2.2. Distinguishing p50, p95, and p99

Suppose a cache-reading API measures:

| Metric | Illustrative value |
|---|---:|
| p50 | 1.2 ms |
| p95 | 5 ms |
| p99 | 45 ms |
| Maximum | 280 ms |

p99 = 45 ms means roughly 99% of requests had latency **at or below** that level in the sample set per the percentile method—not that strictly 1% took 45 ms.

When p50 is healthy while p99 is terrible, inspect time-correlated events: garbage collection, CPU throttling, background forks, network jitter, slow-client output buffers, long Redis commands, or connection starvation.

### 2.3. Throughput Capacity and Latency Are Not Equivalent

A system pushing 100,000 ops/s can still suffer terrible tail latency if some requests wait in queues. Aggregate operations reveal nothing about concurrency, payload size, connection count, batch size, client placement, or error percentages.

Queueing intuition shows that as request rate `λ` approaches processing capacity `μ`, queueing delay climbs rapidly. CPU does not have to hit strictly 100% before p99 spikes when bursts and event-loop-blocking commands occur.

### 2.4. One Benchmark Does Not Represent Every Application

`PING` is not `SMEMBERS` returning one million elements. A 16-byte `SET` is not a 2 MiB `SET`. One synchronous connection is not 100 pipelined connections. Any benchmark must hold explicit **command mix, key cardinality, payload distribution, and concurrency**.

## 3. CPU and Redis Processing Architecture

### 3.1. Main Event Loop and the Impact of One Long Command

Redis uses an event-driven architecture; in mainstream Redis releases, **most command execution over the keyspace is serialized on the main thread** for simple semantics and high speed. Redis also uses background tasks, I/O threads, or multi-threaded features depending on version/edition, so saying "Redis only ever uses one thread" is inaccurate.

When one command holds the main event loop too long, other connections wait even for tiny `GET`s.

~~~text
Timeline of a Redis main event loop (illustrative)

0 ms       GET A:       0.05 ms
0.05 ms    SMEMBERS B:  75.00 ms
75.05 ms   INCR C:      0.02 ms
75.07 ms   GET D:       0.04 ms

GET D is tiny yet waited behind SMEMBERS.
~~~

### 3.2. Commands to Watch Out For

| Command / pattern | Risk | Alternative direction |
|---|---|---|
| `KEYS *` on huge keyspace | Full keyspace scan blocks event loop | Incremental `SCAN` with budget |
| `SMEMBERS` on huge Set | Giant response and heavy CPU/network | `SSCAN` or paginated design |
| `HGETALL` on huge Hash | Heavy serialization & payload | `HSCAN`, or `HMGET` needed fields |
| `LRANGE 0 -1` on huge List | Returns many elements, grows output buffer | Read small bounded ranges |
| Heavy-loop Lua script | Blocks command processing while running | Simplify/bound logic and data |
| `SORT` on huge sets | High CPU/RAM, stalls other clients | Precompute/index/Sorted Set |
| `DEL` on giant key | Synchronous memory freeing stall | Evaluate `UNLINK` per semantics |
| `ZRANGE` returning full leaderboard | Giant response, serialization CPU | Bounded top-N/ranges |
| Sequential unbatched `GET`s | Many network RTTs | Bounded pipelining/batching |

These examples do not mean those commands are always slow: cost depends on data size, encoding, Redis version, access pattern, and network.

### 3.3. Big-O Algorithms Alone Cannot Predict Latency

An O(1) operation can stall on CPU scheduler/RTT, while a small O(N) operation can finish fast. Combine:

- Command complexity for actual N.
- Input and output payload sizes.
- Commands/sec and burstiness.
- Serialization, TLS, and memory allocation.
- Background events and host contention.

For example, `GET` on a 5 MiB String takes few key-lookup steps yet **transfers 5 MiB over the network**. Thus `SLOWLOG` will not capture the full latency experienced by users.

### 3.4. I/O Threads Do Not Parallelize Every Command

Some Redis releases support configuring I/O threads to assist socket reads/writes. However, **never assume all commands execute in parallel across CPU cores**; exact behavior depends on Redis release, config, and architecture.

Sensible optimization order:

1. Measure main-thread CPU and network before tuning.
2. If bottlenecked on command execution, fix command mix/algorithms/data model first.
3. If bottlenecked on socket I/O/network parsing, evaluate I/O thread features supported by **your current version**.
4. Test in a lab with matching CPU/NUMA topology; I/O threads add synchronization overhead.
5. Never blindly set threads equal to vCPUs without workload evidence.

### 3.5. Inspecting CPU by Process and Node

On Linux, inspect with **read-only** commands:

~~~bash
top -H -p <redis-pid>
pidstat -u -p <redis-pid> 1
mpstat -P ALL 1
uptime
~~~

Substitute the real PID. `pidstat`/`mpstat` belong to the `sysstat` package and may not be preinstalled on all distros.

Distinguish:

- One core near 100% while 7 cores sit idle: likely main-thread command processing saturation.
- All cores overloaded: could be co-located apps, TLS, kernel/network, persistence, or host load.
- Low average CPU while latency climbs: could be throttling, scheduler delays, or swap—never take low CPU as proof Redis is idle.
- VM CPU steal time: the hypervisor may withhold CPU cycles even though the guest thinks it owns vCPUs.

## 4. How Does the OS Schedule CPU?

### 4.1. vCPUs and Cgroup Throttling

Redis in Docker/Kubernetes is often constrained by container CPU quotas/limits. Once a container exhausts its CPU quota within a period, Linux CFS can **throttle** tasks until the next period.

This causes p99 to spike sharply even while Redis commands stay short.

~~~text
1 vCPU quota (conceptual)

Period start: Redis bursts rapidly
Quota hit:    container throttled for remainder of period
New requests: wait to regain CPU time
Period end:   tail latency spikes despite O(1) commands
~~~

Do not check only per-minute average CPU usage; track cgroup/container CPU throttled periods/time. Cgroup v1/v2 files and exporters differ—verify against your environment.

### 4.2. CPU Requests/Limits in Kubernetes

- **CPU request** guides scheduler placement and relative guarantees in Kubernetes.
- **CPU limit** caps usage and causes throttling when workloads burst.
- Lacking a CPU limit still leaves nodes vulnerable to saturation from noisy neighbors.
- Latency-critical Redis primaries benefit from stable CPU via sensible reservations/placement; setting or removing limits requires cluster policy and SRE sign-off.

Never copy lab CPU configurations blindly to all production workloads.

### 4.3. Scheduler, Noisy Neighbors, and Context Switches

A JVM, compression/backup job, or sibling Redis replica on the same host can contend for CPU, memory bandwidth, disk, and network. When `context switches` or scheduler run queues climb, Redis latency rises without any slow Redis commands.

Helpful signals:

~~~bash
vmstat 1
pidstat -w -p <redis-pid> 1
mpstat -P ALL 1
~~~

Watch run queues, context switches, and CPU steal/iowait, without jumping to conclusions from a single snapshot.

### 4.4. NUMA and Memory Locality

On multi-NUMA systems, CPUs accessing remote memory nodes see different latency/bandwidth than local memory. Redis can suffer when threads, memory, and co-located processes are poorly placed.

Never run `numactl --membind` or CPU pinning in production simply because a host has multiple sockets. Bad pinning causes local memory pressure and hurts Redis. If suspecting a NUMA bottleneck:

1. Check CPU affinity and NUMA memory allocation per system tools.
2. Compare latency under identical workloads.
3. Inspect host topology, container/cgroup cpusets, and memory allocation behavior.
4. Test controlled changes in a lab, measuring p99 and RSS.

### 4.5. CPU Frequency and Host Power Management

CPU frequency scaling, power-saving states, and hypervisor scheduling affect short-term latency. However, changing the CPU governor is a **host-level change** affecting the entire node and power draw; require SRE/platform validation rather than treating it as a first-line Redis fix.

## 5. CPU Bottlenecks and Separating Them from Other Bottlenecks

### 5.1. CPU-Related Indicators

A Redis CPU bottleneck hypothesis gains support when:

- One Redis thread/core saturates consistently at peak.
- `INFO commandstats` shows rising command mix cost and CPU per command.
- SLOWLOG captures long commands aligned with p99 spikes.
- Throughput plateaus despite increasing client concurrency.
- Trimming heavy commands or payloads restores throughput/latency.
- Network throughput and swap remain unsaturated.

However, if Redis waits on disk fsync or cgroup throttling, observed CPU usage can look low while p99 stays high.

### 5.2. Does Adding CPU Always Help Redis?

No. If main-thread execution saturates, adding vCPUs won't spread a single serialized command loop across cores. You may need to:

- Lower command complexity and payload sizes.
- Restrict blocking scripts and million-element scans.
- Split workloads or shard across Redis Cluster by key/slot.
- Reduce call counts via batching/pipelining to cut protocol overhead.
- Use version-appropriate Redis I/O/performance features.
- Add CPU **only** when the actual limit is CPU quota/bandwidth or fitting background tasks.

If the issue is swap/page faults, adding CPU will not fix the root cause.

### 5.3. Three-Dimensional Diagnostic Matrix

| Symptom | CPU | Network | Memory/swap | Priority hypothesis |
|---|---|---|---|---|
| Redis core 100%, high SLOWLOG | High | Normal | Normal | Command/CPU bottleneck |
| Low Redis CPU, high ping RTT | Low | High RTT/loss | Normal | Network path |
| p99 spikes, major page faults and swap I/O | Variable | Normal | High | Swapping |
| Clients waiting on pool connections | Redis may look normal | Normal | Normal | Java pool/concurrency |
| Container throttled, low apparent CPU | Quota-capped | Normal | Normal | Cgroup CPU limit |
| P99 spikes during BGSAVE fork/COW | Variable | Normal | RSS/COW rising | Persistence/memory pressure |

This table is a starting point for **hypotheses**, never a replacement for simultaneous metric collection.

## 6. Network: RTT, Bandwidth, Packet Loss, and Payload

### 6.1. RTT Can Dwarf Redis Execution Time

If Redis runs `GET` in 0.05 ms while the client sits across a 3 ms RTT link, a sync call is network-dominated:

~~~text
Redis command execution:      0.05 ms
Network round-trip:           3.00 ms
Encode, decode, pool, queue:  0.20 ms
Estimated end-to-end:         3.25 ms
~~~

Hypothetical illustration, not measured data. A faster Redis CPU cannot erase physical network propagation delay.

### 6.2. Sequential Commands Amplify RTT

Suppose 50 keys are fetched via 50 sequential sync calls with 2 ms RTT. Ignoring execution/encoding:

\[
T_{\mathrm{sequential,min}}\approx50\times2\,\text{ms}=100\,\text{ms}.
\]

With pipelining, the client sends multiple commands without waiting for each reply, cutting RTT wait time. Still, all 50 commands must execute and all reply bytes must transfer; **pipelining does not automatically make 50 commands an atomic transaction**.

### 6.3. Bandwidth and Large Responses

If effective link throughput is 100 MiB/s, transferring 10 MiB ideally takes at least:

\[
T_{\mathrm{transfer,ideal}}\approx\frac{10\ \mathrm{MiB}}{100\ \mathrm{MiB/s}}=0.1\ \mathrm{s}.
\]

Real transfers also incur protocol overhead, socket buffers, TCP congestion, TLS, and shared link contention. `SMEMBERS` returning a huge Set or `HGETALL` on a large Hash spikes tail latency from **copy/serialize/network**, despite fast lookups.

Ways to trim load:

- Fetch needed fields only via `HGET`/`HMGET`.
- Use `SSCAN`/`HSCAN` for incremental scans, remembering SCAN is not an atomic snapshot on mutating keyspaces.
- Enforce top-N/range limits on `ZRANGE` and API responses.
- Never return multi-MiB JSON/strings when only a few attributes are needed.
- Consider payload compression only after verifying CPU tradeoffs and correctness.

### 6.4. Packet Loss and Retransmissions Cause Tail Spikes

Minor packet loss, retransmissions, or network queueing raise p99 long before average latency moves visibly.

**Read-only** Linux diagnostic commands (when present in the image):

~~~bash
ss -tin
ss -s
ip -s link
sar -n DEV 1
~~~

Look for rising RTT, retransmits, dropped packets, queue depth, and interface saturation. `sar` belongs to `sysstat` and isn't installed in every Linux image. Never conclude packet loss solely from a slow `redis-cli PING`, since the server might be blocked too.

### 6.5. Redis PING and ICMP Ping Are Two Different Probes

~~~bash
redis-cli -h 10.0.0.10 -p 6379 PING
ping 10.0.0.10
~~~

The first traverses Redis protocol/TCP/Redis event loop (plus TLS/auth if enabled); the second uses OS-layer ICMP and may be blocked by firewalls. Correlating both narrows the layer, whereas neither alone proves root cause.

### 6.6. Application Placement Can Matter More Than Sysctl

If a Java API sits tens of milliseconds away from Redis, raising `somaxconn` or adding vCPUs will not remove propagation delay. Prioritize:

- Placing Redis and apps in network zones matching SLO/HA needs.
- Cutting round trips via pipelining, batching, and data modeling.
- Auditing client → proxy/sidecar → Redis hops for extra latency.
- For replica reads, balancing RTT/availability gains against replication lag and freshness.
- Measuring latency from **the actual client pod/host**, not just the Redis host.

### 6.7. Redis Cluster and Sentinel Networking

Cluster clients must reach all primaries/replicas and endpoints returned in `MOVED`/`ASK`. Reaching a seed node does not guarantee target nodes are reachable. Sentinel requires Sentinel-to-Sentinel and Sentinel-to-Redis connectivity. NAT, hostname, TLS, and port-announcement bugs spike p99 or retries after failovers even when Redis CPU is low.

## 7. Java Connection Pools, Pipelining, and Backpressure

### 7.1. Never Open a TCP Connection Per Cache Request

Opening a connection requires TCP handshakes plus possible TLS handshakes and auth, inflating CPU, RTT, and sockets. Pools reuse connections, yet an undersized pool forces Java threads to wait **borrowing connections**—wait time that **never appears in Redis SLOWLOG**.

A classic `Jedis` instance is not thread-safe across concurrent threads. Use pools/clients with matching thread-safety guarantees. Lettuce connection semantics vary by API/version; read version-specific docs.

### 7.2. Estimating In-Flight Operations with Little's Law

Given average throughput `λ` ops/s and average duration `W` seconds:

\[
L\approx\lambda W.
\]

Example: 5,000 calls/s averaging 5 ms:

\[
L\approx5000\times0.005=25
\]

concurrent in-flight operations under steady-state assumptions. **25 is not automatically the right pool size** due to pipelining, blocking calls, threading, bursts, and backpressure. Use this calculation as a baseline to measure, not a rigid constant.

### 7.3. Oversized Pools Also Hurt

| Design | Risk |
|---|---|
| Pool smaller than needed concurrency | Borrow timeouts, high p99 |
| Huge pool with many idle connections | Excess memory buffers, file descriptors |
| Forgetting to return resources to pool | Pool leak, eventual exhaustion |
| Blocking Streams inside cache pool | `XREADGROUP BLOCK` ties up connections |
| Pub/Sub sharing request pool | Subscribers hold connections long-term |
| Many pods reconnecting together | Connection storm on failover/restart |

Isolate general Redis command pools, blocking stream readers, and Pub/Sub subscribers. Cap connections/pod and use backoff/jitter during recovery.

### 7.4. Pipelining Cuts Waits Without Adding Atomicity

~~~text
Sequential:
 SET a → wait reply → SET b → wait reply → SET c

Pipelined:
 SET a
 SET b
 SET c
 wait/read replies in order
~~~

Pipelining still sends individual commands with individual outcomes. On a mid-batch timeout, the client may **not know which commands ran**. Never blindly retry batches containing `INCR`, `LPUSH`, or `XADD` without idempotency.

Redis Cluster needs topology-aware clients routing pipelines per node/slot; a standalone Jedis pipeline cannot span shards automatically.

### 7.5. Bounded Pipelining and Client Output Buffers

If a client pushes hundreds of thousands of requests without draining replies, Redis output buffers grow, driving memory pressure and forced disconnects per config. The client also holds massive futures/results in RAM.

Bound batch sizes, track reply counts and bytes, apply backpressure, and respect Redis capacity. Optimal batch sizes vary with payloads, RTT, command mix, and server CPU.

### 7.6. Non-Idempotent Retries and Timeouts

~~~text
Java calls INCR views; Redis increments counter.
Reply is lost on the network; Java times out.
Java retries INCR → counter can increment twice.
~~~

A `MOVED`/`ASK` reply has different semantics than a network timeout **with no reply**. When commit status is unknown, rely on event/request IDs and reconciliation with an authoritative source rather than assuming connection errors mean "never ran".

### 7.7. Isolate Connections by Purpose

~~~mermaid
flowchart TD
    A["Java service"] --> B["Redis pool: GET/SET/INCR"]
    A --> C["Dedicated blocking XREADGROUP reader"]
    A --> D["Dedicated Pub/Sub subscriber"]
    B --> E[("Redis")]
    C --> E
    D --> E
~~~

Never let long-blocking reads starve the latency-sensitive API pool. Even a properly sized pool still needs timeouts and graceful shutdown.

## 8. TLS, Socket Buffers, and Networking Under High Load

### 8.1. TLS Has Real Overhead, Yet Must Keep Security Contracts

Encryption/decryption, handshakes, and certificate validation consume CPU and time. Under high QPS and small payloads, TLS crypto can bottleneck or degrade tail latency if connections churn frequently.

Never disable TLS just for prettier benchmarks when production requires encryption. Instead:

- Reuse TLS connections via pooling.
- Choose ciphers aligned with security policy and client/server support.
- Monitor CPU breakdown and connection churn.
- Verify cert expiry, DNS/hostnames, and certificates.
- Benchmark with production-equivalent TLS.

### 8.2. Slow Clients and Redis Output Buffers

Clients reading slowly or sluggish Pub/Sub subscribers force Redis to buffer bytes in client output buffers. Huge command replies spike buffers quickly.

Read-only inspection:

~~~redis
INFO clients
CLIENT LIST
INFO memory
~~~

`CLIENT LIST` can contain sensitive endpoints/metadata; enforce ACLs/redaction. Buffer fields and limits vary by Redis version. Never raise output buffers endlessly to "cure" clients unable to keep up.

### 8.3. TCP_NODELAY, Nagle, Keepalive, and Socket Options

TCP involves Nagle/delayed ACK, congestion control, retransmissions, TCP keepalive, and socket buffers. Kernel or client socket tweaks are only justified when **backed by matching measurements**.

Check first:

1. Are there real network RTT/loss/retransmits?
2. Is the connection pool opening new connections too often?
3. Are there too many sequential sync requests?
4. Are payloads and response sizes oversized?
5. Which socket options does your Redis client actually support?
6. Do lab and production network paths differ?

TCP keepalive helps detect dead idle connections appropriately; **it never lowers propagation RTT on a normal GET**.

### 8.4. Factor In Internal Replication Bandwidth

Primaries stream updates to replicas, Cluster resharding migrates keys, and AOF/RDB syncs transfer large datasets. When replication shares a NIC with app traffic, link saturation hurts both user latency and replica lag. Measure throughput and retransmits on **relevant hosts/nodes**, not just aggregate service metrics.

## 9. Swap, Page Faults, and Memory Limits

### 9.1. Redis Needs Continuous Memory Page Access

Redis works mostly on in-memory data. If the OS swaps Redis pages out to disk, a `GET` touching that page triggers a **major page fault** and blocks on page-in I/O.

~~~text
Redis reads a key
  → memory address resides on a swapped-out page
  → kernel fault handler loads page from swap device
  → Redis thread waits for I/O
  → that key's latency spikes; other requests wait behind it
~~~

Because Redis is tail-latency sensitive, **any swap activity on the Redis process** merits investigation. Never assume SSD/NVMe is "fast enough for swap to act like RAM".

### 9.2. Major Faults Are Not Always Swap

A major page fault means the kernel performed I/O to satisfy a page, which can come from **file-backed memory** or swap. Do not assume every `majflt` increase means the Redis keyspace swapped out.

Correlate:

- `vmstat` swap-in/swap-out counters.
- Redis process `VmSwap` where exposed by the kernel.
- Cgroup/container swap usage.
- Page fault rate and disk read latency.
- RSS, `used_memory`, and host memory pressure.
- Timestamps of Redis p95/p99 spikes.

### 9.3. Tools to Inspect Swap Status

On an authorized Linux host:

~~~bash
free -h
vmstat 1
cat /proc/<redis-pid>/status
cat /proc/vmstat
~~~

Replace `<redis-pid>` with the real PID. In `vmstat`, `si`/`so` columns indicate swap-in/swap-out. `VmSwap` in `/proc/PID/status` shows swapped anonymous pages for the process, with granularity depending on kernel.

On cgroup v2, systems may expose `memory.swap.current` and `memory.events` under the cgroup path; paths vary across container runtimes. Never read a missing file and conclude "host swap = 0".

### 9.4. Redis OOM Reply vs. Linux OOMKilled

| Scenario | Mechanism | Consequence |
|---|---|---|
| Redis returns `OOM command not allowed...` | `maxmemory` + eviction policy cannot free enough RAM | Certain writes fail; process stays alive |
| Linux/container OOMKilled | OS/cgroup exhausted memory limit | Redis killed, connections drop, possible failover |
| Latency rises due to swap | Pages paged back from storage | p99 spikes even before process crashes |
| Allocation/fragmentation | High RSS despite smaller dataset | Host pressure / OOM risk |

`maxmemory` **is not a hard RSS cap**. Client buffers, allocator fragmentation, replication/AOF buffers, and fork copy-on-write can push RSS much higher.

### 9.5. Do Not Equate vm.swappiness=0 with "Never Swaps"

`vm.swappiness` is a kernel tuning hint balancing anonymous vs. file-backed page reclaim, not a magic switch guaranteeing zero swap on every kernel/environment. When RAM runs low or cgroups face pressure, OOM and latency risks remain.

On dedicated latency-sensitive Redis hosts, the goal is **zero swap I/O on Redis**, achieved via host/container design and SRE policies:

- Provision sufficient RAM and headroom.
- Avoid co-locating uncontrolled memory-hungry workloads.
- Monitor `si`/`so`, memory pressure, and RSS.
- Set host/cgroup swap policies within proper administrative scope.
- Never run `swapoff -a` on shared production hosts, as it can trigger OOM pressure.
- Do not enable `mlockall` by default: memory locking requires privileges, has caveats, and can worsen pressure elsewhere on the host.

### 9.6. Memory Fragmentation and Defragmentation

Redis's allocator may hold freed pages instead of immediately returning them to the OS after deletes/evictions. Thus `used_memory` drops while `used_memory_rss` stays high.

Active defragmentation (on supporting Redis versions) can reduce fragmentation yet consumes CPU. Never enable/tune it directly in production solely from one `mem_fragmentation_ratio` number; evaluate dataset size, overhead, RSS history, and p99.

## 10. BGSAVE, AOF Rewrite, and Copy-on-Write

### 10.1. Fork and COW Add RAM Pressure

Many Redis deployments perform RDB background saves or AOF rewrites using forked processes and copy-on-write (*COW*).

~~~text
Parent Redis serves requests
  |
  +-- fork --> Child reads snapshot to write RDB/AOF
  |
  +-- Parent keeps updating pages
      --> COW copies, physical RAM grows
~~~

Initially parent and child share pages. As the parent writes to pages, the OS allocates copies; RAM growth depends on write frequency, mutated data, workload, and child duration.

### 10.2. "Background" BGSAVE Still Has Costs

- Forking pauses the main thread briefly depending on page table size, kernel, and environment.
- COW page faults and memory allocations climb during write churn.
- Child snapshot writes generate disk I/O competing with other tasks.
- Slow storage prolongs child runtime, widening the COW window.
- Tight RAM headroom risks memory pressure or container OOMKilled.

This explains why Redis p99 spikes during persistence even when the app's command mix never changed.

### 10.3. Metrics to Cross-Check

~~~redis
INFO persistence
INFO stats
INFO memory
LATENCY LATEST
~~~

Depending on Redis version, check `rdb_bgsave_in_progress`, `rdb_last_bgsave_status`, `rdb_last_cow_size`, `aof_rewrite_in_progress`, `aof_last_cow_size`, and `latest_fork_usec`.

Never assume "bgsave ok" means fork caused zero latency, or low COW size means zero fragmentation.

### 10.4. AOF Fsync: Performance vs. Durability Tradeoff

| `appendfsync` policy | Common behavior | Tradeoff |
|---|---|---|
| `always` | Frequent durable sync per AOF mechanism | Higher I/O overhead, impacts write latency |
| `everysec` | Fsync roughly every second per version mechanism | Balances latency and RPO, still has loss window |
| `no` | Lets OS decide flush timing | Lower overhead, harder to bound RPO |

Exact background fsync mechanics, durability confirmation commands, and restart behavior depend on Redis build/config. **Never switch from `always` to `no` in production just to boost benchmarks**, because that weakens data guarantees.

### 10.5. Disk Contention Differs from Swap Yet Compounds

If Redis shares one disk for AOF, RDB, and swap, an AOF rewrite plus swap-in creates severe storage contention. Adding CPU cannot help when the true limit is I/O queues and memory pressure.

Measure per-device/volume disk latency and bandwidth with OS/cloud tools, aligning timestamps with Redis fork/rewrite and p99. Never treat high `iowait` alone as absolute proof of a storage bottleneck.

### 10.6. Cluster and Replicas Have Distinct Persistence Costs

Every primary and replica can incur fork/COW, buffers, and disk I/O. During failovers/resharding, replication/copying raises network and CPU and may overlap with background saves. Monitor **every node** rather than cluster-wide averages.

## 11. Linux vm.overcommit_memory: Fork and Allocation Policy

### 11.1. Why Does Redis Mention Overcommit So Often?

On Linux, Redis's fork for RDB/AOF rewrite may require the kernel to approve virtual memory commitments for parent and child. Under strict overcommit policies, `fork()` can fail even though COW will actually share most pages.

Redis operations guides on many Linux setups recommend checking `vm.overcommit_memory` and using `1` per Redis build requirements, especially when seeing memory-related background save/fork warnings.

### 11.2. Inspect Before Adjusting

~~~bash
sysctl vm.overcommit_memory
cat /proc/sys/vm/overcommit_memory
free -h
~~~

Traditional Linux values:

| Value | High-level Linux meaning |
|---:|---|
| 0 | Kernel heuristic overcommit |
| 1 | Allows wider virtual memory overcommit |
| 2 | Strict overcommit bounded by commit limit |

Setting `vm.overcommit_memory=1` helps prevent fork commit-check failures, **yet creates zero physical RAM**. An under-provisioned system can still trigger the OOM killer or swap pressure.

### 11.3. Adjusting in a Test Environment

Linux admin syntax **strictly to understand how it works**, requiring root privileges and a rollback plan:

~~~bash
sudo sysctl -w vm.overcommit_memory=1
~~~

Persistence across reboots varies by distro and config management. **Never run this blindly in production, shared hosts, or Kubernetes nodes** without assessing impact across all co-located workloads.

### 11.4. Overcommit and noeviction Are Independent Layers

`vm.overcommit_memory` is a **kernel allocation/commit policy**, while `maxmemory-policy noeviction` is a **Redis key eviction strategy**. Changing one does not fix the other:

- Changing overcommit does not make `noeviction` evict keys.
- Changing `maxmemory-policy` does not prevent kernel fork commit rejections.
- Neither replaces provisioning RAM, COW headroom, and restore testing.

### 11.5. When Fork Fails, Inspect Logs and Real RAM

Other causes besides overcommit include cgroup memory limits, process limits, kernel pressure, OS faults, or runtime constraints. Inspect exact error logs, Redis `INFO persistence`, OS metrics, and RPO backups before tuning.

## 12. Transparent Huge Pages (THP) and Redis Latency

### 12.1. What Does THP Do?

Transparent Huge Pages let Linux manage larger memory pages to cut page-table/TLB overhead in suitable workloads. For Redis, however, THP has been documented to cause **latency spikes and COW overhead** in some Linux/Redis setups, especially during forks and writes.

Never assume THP is universally bad across all apps, kernels, and versions. Rely on your Redis build's documentation and benchmark evidence.

### 12.2. Inspecting THP Status

Linux typically exposes paths like:

~~~bash
cat /sys/kernel/mm/transparent_hugepage/enabled
cat /sys/kernel/mm/transparent_hugepage/defrag
~~~

Paths or modes can vary by kernel/distro. Output shows the active mode in square brackets. Reading status is only step one; check whether the process actually uses huge pages and test real latency.

### 12.3. Example Lab THP Change

Traditional Redis operations guides often advise disabling THP for latency-sensitive Redis. Linux syntax **for lab reference only**:

~~~bash
echo never | sudo tee /sys/kernel/mm/transparent_hugepage/enabled
~~~

This is a host-level change affecting other applications and usually does not persist across reboots. Never apply directly to production or all Kubernetes nodes; verify kernel version, platform policies, rollback, and p99 benchmarks.

### 12.4. Why Does THP Relate to Fork/COW?

When a persistence child exists, kernel management of huge pages and splitting pages upon writes can add overhead in some setups, varying by kernel and workload. Track concurrently:

- `latest_fork_usec` and persistence child duration if exposed.
- `rdb_last_cow_size`/`aof_last_cow_size` where exposed.
- Memory RSS, page faults, and THP usage in OS metrics.
- End-to-end Redis p99 during write-heavy windows.

If p99 does not improve after testing THP in the lab, do not keep the change out of habit from old guides.

## 13. Linux TCP Backlog, File Descriptors, and Connection Limits

### 13.1. What Is the Accept Backlog?

Redis accepts TCP connections via a listening socket. When thousands of clients connect at once (restart storms, autoscaling, failovers), connections queue waiting for accept.

Two layers are commonly involved:

- Redis config `tcp-backlog`: requested listening socket backlog.
- Linux `net.core.somaxconn`: kernel cap on `listen()` backlog.

If Redis sets a higher backlog than the kernel allows, **the kernel silently caps the effective backlog**. Still, raising `somaxconn` does not speed up `GET` traffic on already-open connections.

### 13.2. Reading Related Settings

With proper permissions:

~~~redis
CONFIG GET tcp-backlog
CONFIG GET maxclients
CONFIG GET tcp-keepalive
INFO clients
~~~

On Linux:

~~~bash
sysctl net.core.somaxconn
ss -ltn
ulimit -n
~~~

`ss -ltn` displays listening TCP sockets and system backlog fields; never assume from one snapshot that all connection bursts succeeded. `ulimit -n` in your current shell is not necessarily the limit of **the Redis service process** under systemd or containers.

### 13.3. Example Lab Sysctl Adjustment

~~~bash
sudo sysctl -w net.core.somaxconn=1024
~~~

This illustrates **host-change syntax**, not a recommendation to set 1024 everywhere. The right value depends on kernel, Redis `tcp-backlog`, connection bursts, networking, and host load. Require authorization, rollback, config persistence checks, and SRE policy outside labs.

### 13.4. File Descriptors and maxclients

Every Redis TCP client connection consumes resources such as a file descriptor and buffers. Redis also needs FDs for files/internal sockets. Limits come from:

- Redis `maxclients`.
- Per-process open files limit (`RLIMIT_NOFILE`), usually set by systemd/container runtime.
- Host-wide file descriptor capacity.
- Memory for client buffers and connection tracking.

Raising `maxclients` without raising the process FD limit prevents Redis from serving the full client count. Conversely, raising OS limits will not fix a **pool leak** or an app opening too many connections.

On Linux, check process limits:

~~~bash
cat /proc/<redis-pid>/limits
cat /proc/sys/fs/file-max
ss -s
~~~

Do not set `LimitNOFILE`/`ulimit -n` to infinity blindly. Account for memory/CPU, connections per pod, traffic bursts, and platform limits.

### 13.5. TIME_WAIT and Ephemeral Port Exhaustion

A Java client opening and closing a connection per API call leaves many TCP sockets in `TIME_WAIT`, burning network resources and local ephemeral ports—especially behind NAT/sidecars.

Never fix this by disabling TCP safety mechanisms or copying outdated `tcp_tw_*` sysctls incompatible with modern kernels. Proper fixes include:

- Connection pooling/reuse.
- Throttling reconnect loops.
- Proper lifecycle timeouts and shutdown.
- Checking `ss -s`, socket states, and connection creation rates.
- Checking NAT/conntrack capacity if traversing gateways.

### 13.6. Distinguishing Connection Issues from CPU Bottlenecks

| Symptom | Data to inspect | Hypothesis direction |
|---|---|---|
| Connect timeouts as many pods boot | Listen backlog, SYN retransmits, connect rate | Backlog or network pressure |
| Connection refused even when host reachable | Redis not listening, bind/port/firewall | Server state/config |
| Existing GET connections slow | RTT, CPU, pool wait, swap | Usually **not** accept backlog |
| maxclients errors | `INFO clients`, FDs, configs | Server connection capacity |
| Java pool borrow timeouts | Pool utilization, leaks, blocking calls | Client-side capacity |
| Many TIME_WAIT sockets | Connections created/s, close rates | Lack of reuse/pooling |
| Rising TCP retransmits | Network interface, drops, RTT | Packet loss/congestion |

## 14. Storage, Virtualization, Cgroups, and Additional Host Settings

### 14.1. In-Memory Data Does Not Make Disk Performance Irrelevant

Disk I/O still occurs from:

- RDB saves and AOF append/fsync/rewrites.
- Swap/page-ins or OS memory reclaim.
- Storage-level snapshots/backups.
- Logs and co-located workloads sharing the same volume.
- Container overlay filesystems or network-attached storage.

A normal `GET` does not perform an on-disk database read, yet OS I/O pressure or swapped Redis pages still degrade command latency.

### 14.2. Storage Observation Commands

~~~bash
iostat -xz 1
vmstat 1
df -h
df -i
~~~

`iostat` comes from `sysstat`; field formats vary by version. Check device utilization, latency, queued I/O, disk throughput, and `await` as supported. Never judge solely by `%util` because NVMe/multi-queue devices behave differently from single spinning disks.

`df` verifies capacity/inodes; it is not a latency tool. A full disk breaks BGSAVE/AOF and can halt writes per Redis config even while cache reads stay fast.

### 14.3. Cgroup Memory Limits and the OOM Killer

In Kubernetes, a Redis pod with a memory limit can be killed when total memory exceeds the cap, even if Redis `used_memory` stays under `maxmemory`.

Components to sum:

~~~text
Redis dataset / memory allocator
+ Client input/output buffers
+ Replication & AOF buffers
+ Fragmentation / allocator overhead
+ Persistence fork/COW
+ Process & kernel accounting
--------------------------------
RSS / container memory used (never equal to a single metric)
~~~

Align **cgroup/container OOM events** with Redis `INFO memory` timelines. Never raise `maxmemory` merely because `used_memory` sits below the container RAM limit.

### 14.4. CPU Steal, Hypervisors, and Noisy Neighbors

On VMs, CPU steal time means Redis waits for the hypervisor to schedule vCPUs, raising tail latency without any increase in command complexity. Shared hosts also contend for CPU/memory bandwidth/network.

When p99 degrades while Redis SLOWLOG stays empty:

1. Inspect CPU throttling and steal.
2. Inspect Redis main-thread runnable/scheduler wait via OS metrics.
3. Check network RTT/retransmits.
4. Check swap/page faults.
5. Check Java pool wait and GC.
6. Align timestamps with BGSAVE/rewrites.

### 14.5. Linux Readahead and Disk Tuning Are Not First-Line GET Optimizations

When Redis data lives in RAM, tweaking `vm.dirty_*`, block readahead, I/O schedulers, or mount options will not accelerate a `GET` bottlenecked on CPU or network RTT.

Storage settings affect AOF/RDB and recovery, yet require workload-specific benchmarking and durability checks. Never copy random "Redis tuning" sysctl lists off the Internet onto every node.

### 14.6. Linux, Docker, WSL2, and Managed Services

Linux commands here apply to real environments with matching permissions. In Docker/Kubernetes, many `sysctl`s are **host-level** or restricted node-wide; some are namespaced, others are not.

When running Redis on Docker Desktop/WSL2 or Windows dev hosts, measure kernel settings and host/container stats inside **the actual Linux environment running Redis**—never treat a Windows shell's `ulimit` as Redis's process limit.

Managed Redis may restrict THP, overcommit, or kernel sysctls; rely on provider-supported settings, instance sizing/topology, and provider dashboards.

## 15. Redis Diagnostic Tools and Accurate Interpretation

### 15.1. INFO: Starting from the Server Perspective

On an authorized Redis instance:

~~~redis
INFO server
INFO stats
INFO memory
INFO clients
INFO cpu
INFO commandstats
INFO persistence
INFO replication
~~~

Key metric groups:

| INFO section | Indicators | Cannot conclude alone |
|---|---|---|
| `cpu` | `used_cpu_sys`, `used_cpu_user`, or version variants | Whether one core saturated without computing rate |
| `stats` | `instantaneous_ops_per_sec`, input/output kbps, `total_net_*_bytes` | Per-API latency |
| `memory` | `used_memory`, `used_memory_rss`, fragmentation, buffers | That all pages stayed in RAM |
| `clients` | `connected_clients`, blocked clients, buffers | Java-side pool wait |
| `commandstats` | Per-command calls/time/errors/rejections per version | Network RTT or Java serialization |
| `persistence` | RDB/AOF status, fork/COW metrics | Complete durability of every write |
| `replication` | Role, replica status, lag/offset | That a write is durable on all replicas |

Compute **windowed deltas** on Redis counters. Fields may vary or be absent depending on version/mode; collectors must handle missing fields gracefully.

### 15.2. What Does SLOWLOG Measure?

~~~redis
SLOWLOG LEN
SLOWLOG GET 10
CONFIG GET slowlog-log-slower-than
CONFIG GET slowlog-max-len
~~~

SLOWLOG logs commands whose **Redis server execution time exceeded threshold**, excluding full client/network round-trip or pool wait time. Units match the Redis version (commonly microseconds).

If the client sees p99 = 200 ms while Redis SLOWLOG is empty, valid hypotheses still include:

- High RTT or packet retransmissions.
- Java connection pool wait/GC.
- Redis event-loop scheduler delays/CPU throttling.
- Slow client reads and output buffer pressure.
- Background fork/COW or storage/host stalls.

**An empty SLOWLOG does not prove Redis end-to-end is fast.**

### 15.3. LATENCY Subsystem

Redis provides commands for inspecting configured latency events:

~~~redis
LATENCY LATEST
LATENCY DOCTOR
CONFIG GET latency-monitor-threshold
~~~

If the latency monitor is disabled (unconfigured threshold), seeing zero events **does not prove** zero latency spikes. Command and event names vary by version; view alongside OS and client dashboards.

Lab-only example changing threshold, minding monitoring policy and overhead:

~~~redis
CONFIG SET latency-monitor-threshold 100
~~~

This example value is in milliseconds on versions supporting this config; never apply to production just for nicer logs, as runtime changes carry operational scope.

### 15.4. redis-cli --latency and --latency-history

Run from the client location:

~~~bash
redis-cli -h 10.0.0.10 -p 6379 --latency
redis-cli -h 10.0.0.10 -p 6379 --latency-history
~~~

This performs repeated request-response probes per `redis-cli` capability, reporting min/avg/max or trends over time. Results reflect **latency from the probe's vantage point**, mixing network and event loop rather than isolating server command time.

Keep tests brief and monitor overhead. CLI probes do not capture application SLOs involving TLS, pools, serialization, and batching.

### 15.5. redis-cli --intrinsic-latency

On Linux/supported hosts:

~~~bash
redis-cli --intrinsic-latency 10
~~~

Measures **intrinsic scheduling latency** on the host running the tool over the specified seconds, without querying a Redis endpoint. Useful for detecting host scheduling jitter/noisy neighbors.

Run on the **matching host** where Redis runs (when authorized), never from a laptop expecting it to match the server's OS. It generates CPU work, so assess overhead on stressed hosts.

### 15.6. Never Use MONITOR as Always-On Tracing in Production

~~~redis
MONITOR
~~~

`MONITOR` streams executed commands to clients, creating heavy CPU/network overhead and exposing sensitive metadata/payloads. Never enable it on high-QPS production just to hunt slow commands.

Prefer `INFO commandstats`, SLOWLOG, and redacted/sampled application tracing. If used in a lab, cap duration/traffic and protect data.

### 15.7. Align OS Tools by Timestamp

~~~bash
top -H -p <redis-pid>
pidstat -u -p <redis-pid> 1
vmstat 1
iostat -xz 1
ss -tin
~~~

Every tool has blind spots; never diagnose an entire incident from one command run. Align **timestamps** across app metrics, Redis logs, and OS metrics. On managed services, use provider observability telemetry.

## 16. Java/Jedis: Separating Pool Wait from Redis Round-Trip

### 16.1. A Time-Breakdown Example

Measuring inside the Java app is vital because Redis never sees Java threads waiting on pools or decoding JSON.

This snippet uses the standard JedisPool API against a **lab** Redis at `127.0.0.1:6379`, running only read-only GETs:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisTimingProbe {
    public static void main(String[] args) {
        JedisPool pool = new JedisPool("127.0.0.1", 6379);

        try {
            for (int i = 0; i < 20; i++) {
                long beforeBorrow = System.nanoTime();

                try (Jedis jedis = pool.getResource()) {
                    long afterBorrow = System.nanoTime();

                    String value = jedis.get("lab:perf:lesson:101");

                    long afterGet = System.nanoTime();
                    double borrowMs =
                        (afterBorrow - beforeBorrow) / 1_000_000.0;
                    double redisCallMs =
                        (afterGet - afterBorrow) / 1_000_000.0;

                    // Never log raw payloads or sensitive info.
                    System.out.printf(
                        "borrow=%.3fms get=%.3fms hit=%b%n",
                        borrowMs, redisCallMs, value != null);
                }
            }
        } finally {
            pool.close();
        }
    }
}
~~~

Explanation:

- `borrowMs` captures pool wait, lazy connection/resource creation if needed, and library overhead.
- `redisCallMs` includes request serialization, network round-trip, Redis processing, and Java reply receive/decode; **not Redis CPU alone**.
- It does not measure `JSON parse` or the full HTTP request; add timestamps around those phases to split further.
- 20 samples is **code illustration**, not a statistically reliable benchmark.

Jedis versions and TLS/ACL/pool setups vary. In production, use your app's standard client/pool and telemetry framework rather than printing to stdout per request.

### 16.2. Avoid Misusing System.nanoTime

`System.nanoTime()` measures **elapsed duration** within one process, not synchronized wall-clock timestamps for comparing against Redis logs. For incident correlation, use clock-synced timestamps and distributed tracing contexts.

Common mistakes:

- Using `System.currentTimeMillis()` for microsecond calls assuming it has enough resolution.
- Synchronous stdout logging on the hot path, distorting latency via log I/O.
- Averaging 20 requests and declaring production p99.
- Skipping JVM/JIT warm-up and initial connection handshakes.
- Measuring read timeouts while omitting failed requests.
- Adding retries without accounting for total elapsed time and idempotency.

### 16.3. Metrics to Export from Java

~~~text
redis_pool_borrow_seconds{client="cache"}
redis_command_duration_seconds{command="GET",node="..."}
redis_command_errors_total{kind="timeout"}
redis_command_errors_total{kind="oom"}
redis_reconnect_total
redis_pool_active_connections
redis_pool_idle_connections
redis_pool_pending_borrows
redis_cache_hit_total{domain="lesson"}
redis_cache_miss_total{domain="lesson"}
api_request_duration_seconds{route="/lessons/{id}"}
~~~

These metric names are **suggestions**, not built-in Jedis/Redis fields. Normalize node/route labels to prevent unbounded cardinality; never put userId or raw keys in labels.

### 16.4. Client and Topology Selection

- Standalone Redis: pool targeting the server.
- Sentinel: master-discovery-aware client/pool handling failover reconnects.
- Redis Cluster: `JedisCluster`/Lettuce Cluster-aware client routing by slot and handling `MOVED`/`ASK`.
- Pub/Sub: dedicated subscriber connection, short callbacks.
- Redis Streams blocking reads: dedicated connection/workers.
- TLS: configured across **all** target nodes/connections, not just seed nodes.

Topology-aware drivers prevent routing bugs, yet cannot eliminate network RTT, swap, or CPU pressure. Never cure timeouts by raising redirect/retry budgets infinitely.

### 16.5. Connection Pools Need Backpressure

If Redis is overloaded while Java keeps pushing more work, queueing degrades both Redis and the JVM. Enforce:

- Bounded pools and explicit max waits.
- Timeouts aligned with total request budgets.
- Dependency rate limits / circuit breakers.
- No retry storms after failovers or disk stalls.
- Shedding optional cache traffic or reducing backend calls first.
- Transparent failures and recovery/idempotency contracts for critical writes.

## 17. Controlled Performance Benchmarking

### 17.1. Reproduce Conditions Instead of Guessing

A valid benchmark records:

| Variable | Hold constant or measure |
|---|---|
| Redis build/version | Standalone, Cluster, or managed service |
| Dataset | Key count, String/Hash/Set/Streams types, TTL, hot keys |
| Payload | Request/response size distribution |
| Command mix | Ratios of GET/SET/INCR/HGETALL/EVAL/... |
| Client | Jedis/Lettuce version, pool size, pipeline depth |
| Network | RTT, bandwidth, TLS, cross-zone, packet loss |
| CPU | vCPU, quotas, throttling, NUMA/host usage |
| Memory | maxmemory, RSS, swap policy, cgroup limit |
| Persistence | RDB/AOF, appendfsync, background rewrites |
| Concurrency | In-flight requests, connections, arrival rate |
| Measurement | Duration, warm-up, errors, p50/p95/p99 |

When comparing Redis `maxmemory-policy` (e.g., LRU vs. LFU), never simultaneously change host CPU, network path, or persistence—you will lose causal attribution.

### 17.2. redis-benchmark Is a Baseline, Not a Complete SLA

On an **isolated Redis lab**:

~~~bash
redis-benchmark -h 127.0.0.1 -p 6379 -n 100000 -c 50 -q -t get,set
~~~

This generates real load and writes test keys; **never run on production**. Flags for batching/pipelining, payload size, and TLS vary by build; check `--help` on your installed tool first.

Tool throughput does not automatically match your real app because:

- Key distributions differ;
- Payloads are typically tiny/uniform;
- The client may share the Redis host;
- It excludes JVM GC/serialization/HTTP;
- It misses Redis Streams, Cluster redirects, or production transactions;
- It can mislead if peak throughput is reported without p99.

### 17.3. Three Tests to Isolate CPU, Network, and Swap

**Test A — CPU/command mix:**

- Place client and Redis in a low-RTT lab with ample RAM and zero swap.
- Use small payloads at high QPS.
- Step up concurrency and command complexity systematically.
- Monitor main-thread CPU, throughput, commandstats, SLOWLOG, and p99.

**Test B — Network RTT/pipelining:**

- Keep the exact same Redis dataset and command mix.
- Compare sequential sync vs. bounded pipelining.
- Test across network paths or authorized RTT emulation, holding CPU/TTL constant.
- Measure p95/p99, bytes/s, and Redis CPU. Never run network shaping on production paths.

**Test C — Memory pressure:**

- Run an isolated Redis/container lab with a planned memory budget.
- Grow dataset toward budget while tracking RSS, page faults, and memory events.
- Never intentionally trigger swap storms/OOM on shared hosts.
- Where lab policy permits, observe correlation between swap I/O and p99; stop at safety thresholds.

### 17.4. Include Warm-Up and Steady State

Test startup includes DNS/TLS handshakes, connection creation, JVM JIT/GC warm-up, and cold caches. Separate:

1. Startup/warm-up.
2. Steady state under main traffic.
3. Bursts/peaks or workload shifts.
4. Active background persistence/rewrites.
5. Recovery after failover, reconnect, or scaling.

One single p99 figure never tells which phase was measured.

### 17.5. Beware Coordinated Omission

If a tool issues the next request only after the previous finishes, a server stall causes the tool to **send fewer requests**, omitting latency samples that should have queued under the target schedule.

For rigorous performance engineering, prefer **open-loop/constant arrival rate** runs tracking queueing/dropped requests alongside actual load sustainability. Never rely on a blocked closed-loop client to claim production p99 is safe.

### 17.6. Illustrative Comparison Table

| Hypothetical change | Throughput | p99 | Redis CPU | Notes |
|---|---:|---:|---:|---|
| Sync GET, 3 ms RTT | 10k ops/s | 18 ms | 25% | Time dominated by network |
| Bounded pipeline | 35k ops/s | 12 ms | 70% | Fewer round trips; CPU becomes new limit |
| Same pipeline + low CPU quota | 26k ops/s | 80 ms | Throttling | Cgroup CPU limit |
| Same pipeline + swap pressure | 12k ops/s | 200 ms | Moderate CPU | Major faults / page-ins |

**All numbers are hypothetical**; not measured in this session. The table illustrates how bottlenecks **shift** when a single condition changes.

## 18. Symptom-Driven Diagnostic and Optimization Runbook

### 18.1. Where to Start?

A solid runbook starts by:

1. Recording timestamps and **end-to-end p50/p95/p99** from the application.
2. Identifying the Redis instance/shard, role, Redis version, and deployment.
3. Capturing `INFO stats`, `INFO cpu`, `INFO memory`, and `INFO persistence` across the window.
4. Reading SLOWLOG/LATENCY where authorized and configured.
5. Checking OS CPU throttling, steal, RSS/swap, disk I/O, and network retransmissions.
6. Measuring Java pool wait, connection churn, retries, and GC.
7. Formulating hypotheses before altering OS/kernel/Redis settings.
8. Running lab/canary tests with rollback ready and comparing before/after metrics.

### 18.2. Quick Diagnosis Table

| Symptom | Possible cause | Verify | Priority direction |
|---|---|---|---|
| One Redis core pinned high | Command complexity, Lua blocking | Per-thread CPU, SLOWLOG | Shrink heavy commands, data model, sharding |
| High host CPU, normal Redis CPU | Noisy neighbor, TLS, other backups | mpstat, top, CPU profiles | Isolate workloads / capacity |
| p99 spikes when pod hits CPU quota | Cgroup throttling | Throttled time/periods | Review CPU resources |
| Low Redis CPU, high RTT | Network path/loss | ss RTT/retransmits, app trace | Placement/reuse/pipeline |
| High Java pool wait | Undersized pool / leak / blocking calls | Pool metrics | Fix pool/lifecycle |
| Swap-in, page faults, and p99 spikes | Swapped pages | vmstat, VmSwap, disk reads | Add RAM, review swap policy |
| RSS exceeds container limit | COW, buffers, fragmentation | INFO memory, OOM events | Headroom / capacity |
| Spikes during BGSAVE | Fork/COW/disk contention | INFO persistence, latest_fork | Tune backups, RAM/disk |
| Spikes during AOF fsync | Durability I/O overhead | Disk latency, AOF metrics | Storage/capacity, never sacrifice RPO casually |
| Connect refused spikes at startup | Backlog/maxclients | ss, INFO clients, logs | Connection rate, somaxconn/backlog |
| High TLS CPU | Crypto/handshake churn | CPU profile, TLS connects/s | Reuse connections, lawful tuning |
| Frequent Cluster MOVED/ASK | Resharding/failover/stale topology | CLUSTER INFO/NODES, client redirects | Topology refresh, right endpoints |
| Large GET slow, quiet SLOWLOG | Response serialization/network | Payload sizes, output bytes | Trim responses / paginate |
| Redis INFO healthy yet API slow | JVM GC, serialization, thread waits | Java tracing/GC/pools | Fix client/API |

### 18.3. OS Changes Require Specific Hypotheses

| Setting / parameter group | Worth checking when | Does not fix |
|---|---|---|
| `vm.overcommit_memory` | Fork failures / matching Redis warning | Physical RAM shortage, network RTT |
| THP | p99 spikes/fork/COW on matching builds/kernels | Pool leaks, wrong Redis commands |
| `net.core.somaxconn` | Listen backlog saturation on connect bursts | Existing GET network latency |
| Process `nofile` / `maxclients` | FD / client connection limits | Slow Lua, giant replies |
| CPU quota/cpuset | Throttling and scheduler pressure | Swap, replication lag logic |
| Swap policy/capacity | Swap I/O in Redis process | App retry semantics |
| AOF fsync/storage | Disk write/fsync pressure | TCP RTT; carries durability risk |
| Network placement/RTT | Cross-region client/server, many round trips | Redis main-thread saturation |

### 18.4. Actions Never to Apply Blindly

- Never run `swapoff -a` on production hosts lacking RAM headroom.
- Never disable THP or tweak sysctls on shared Kubernetes nodes without an approved change.
- Never set `maxmemory` equal to the container memory limit.
- Never switch AOF fsync to a weaker durability mode just to shave latency.
- Never run `MONITOR` long-term or `KEYS *` on large keyspaces.
- Never enable lots of I/O threads without testing version and CPU gains.
- Never raise `maxclients` infinitely to mask a connection leak.
- Never blindly retry `INCR`/`XADD` on unknown-outcome timeouts.
- Never treat one `redis-benchmark` run as an application p99 guarantee.

### 18.5. Close Incidents with Post-Change Verification

After intervening, verify:

- API p95/p99 and error rates genuinely improved under equal load.
- Redis command mix and CPU bottleneck shifted as hypothesized.
- Connection pools and network RTT are stable.
- Zero swap/page faults or OOM events occur.
- Persistence and replication still meet RPO/RTO.
- No critical keys/sessions/events were lost from eviction changes.
- Per-node Cluster metrics hide no remaining hotspot.
- Rollback path exists, and evidence-backed conclusions are documented.

## 19. Practice Exercises by Bottleneck Layer

**Safety scope:** generate load or alter configs strictly on isolated Redis labs/staging. Never intentionally fill RAM, force swap, drop connections, or run `redis-benchmark` on production Redis. Linux commands below are read-only where authorized; host-level edits require SRE approval and rollback.

### Exercise 1 — Decompose Java API Latency

A request has hypothetical timings:

~~~text
Pool borrow:         3.0 ms
Encode request:      0.1 ms
Network + Redis:     4.0 ms
Decode response:     1.0 ms
HTTP/application:    2.0 ms
~~~

**Task:** calculate total duration, explain why Redis SLOWLOG misses Java pool wait time, and propose spans/metrics to verify each phase.

### Exercise 2 — RTT and 50 GET Commands

Suppose client–Redis RTT = 2 ms and each `GET` runs quickly. Compare 50 sequential sync calls against a 50-command pipeline.

**Task:** estimate sequential RTT (~100 ms before overhead), and describe why pipelining reduces waits without shrinking total reply bytes or turning the batch into a transaction.

### Exercise 3 — Measure redis-cli Latency from Two Locations

~~~bash
redis-cli -h 127.0.0.1 -p 6379 --latency
redis-cli -h 127.0.0.1 -p 6379 --latency-history
~~~

**Task:** run briefly in a lab and compare against another client host. Distinguish network+Redis latency from pure command execution time.

### Exercise 4 — Large Commands and Event-Loop Blocking

In a Redis lab with a moderate test Set, compare full-Set `SMEMBERS` against batched `SSCAN` while measuring small `GET`s concurrently.

**Task:** observe CPU, SLOWLOG, response bytes, and p99; explain payload/serialization impact and why not to benchmark on production keyspaces.

### Exercise 5 — Container CPU Throttling

On a Redis lab container, compare throughput/p99 under sufficient CPU quota vs. a tighter quota with identical workload.

**Task:** observe throttled time/periods and apparent CPU; explain why average CPU usage may stay below 100% even as p99 surges.

### Exercise 6 — Swap and Major Faults

Collect authorized metrics **without intentionally creating a swap storm**:

~~~bash
free -h
vmstat 1
cat /proc/<redis-pid>/status
~~~

**Task:** distinguish `si`/`so`, `VmSwap`, major page faults, and disk I/O; explain why a major fault is not always a swap-in.

### Exercise 7 — Fork, THP, and Copy-on-Write

Observe a `BGSAVE` in a Redis lab with valid persistence configured, aligning `INFO persistence`, `INFO memory`, and p99.

**Task:** explain fork/COW, RAM headroom, and why background saves still affect latency; propose testing THP only after gathering metrics.

### Exercise 8 — Overcommit and Kernel Limits

~~~bash
sysctl vm.overcommit_memory
cat /sys/kernel/mm/transparent_hugepage/enabled
sysctl net.core.somaxconn
~~~

**Task:** identify which problem each setting affects; explain why `overcommit=1` grants zero physical RAM and why `somaxconn` does not cut RTT.

### Exercise 9 — Backlog and File Descriptors

~~~redis
CONFIG GET tcp-backlog
CONFIG GET maxclients
INFO clients
~~~

Cross-check with `ss -ltn` and process limits in the lab.

**Task:** separate connection accept backlog, Redis `maxclients`, and process `nofile`; explain why raising all three will not fix a Java pool leak.

### Exercise 10 — Java Pool Exhaustion

Test an undersized pool in a test app with 20 threads running continuous GETs against a Redis lab.

**Task:** measure pool borrow p99, active/idle/pending connections, timeout counts, and Redis SLOWLOG. Explain why Java p99 rises even though Redis command execution stays fast.

### Exercise 11 — TLS and Connection Churn

In a lab with valid certs, compare connection reuse against continuously opening/closing connections, holding command mix and payload constant.

**Task:** measure handshake rate, CPU, and p99; never recommend disabling TLS in production when policy mandates encryption.

### Exercise 12 — Pipelining and Non-Idempotent Retries

A write pipeline containing `SET`, `INCR`, and `XADD` hits a network timeout after sending.

**Task:** explain why retrying the entire batch without checkpoints/idempotency is unsafe; design request IDs and reconciliation.

### Exercise 13 — Benchmarking with Simulated Network Delay

On an **isolated test network**, run `redis-benchmark` with a small workload, then emulate higher RTT with lab tooling.

**Task:** separate throughput from p99, pipelining impact, fixed concurrency, and synthetic benchmark limits relative to production Java APIs.

### Exercise 14 — Redis Cluster Hot Shard

A three-primary Cluster shows CPU of A/B/C at 95%/30%/35%, with A owning a hot hash tag.

**Task:** explain why adding vCPUs to B cannot raise A's throughput. Explain how to measure key/slot distribution and choose sharding/load-balancing strategies preserving multi-key atomicity.

### Exercise 15 — Coordinated Omission

Compare a closed-loop generator (sends next only after reply) against an open-loop fixed-arrival generator during a brief pause in a lab.

**Task:** analyze why closed-loop under-records latency for requests that should have arrived during the stall; track dropped/timeout requests and avoid overloading test environments.

### Exercise 16 — Runbook When CPU and Swap Rise Together

Hypothetical scenario:

~~~text
Redis main-thread CPU: high
vmstat swap-in: rising
RSS: near container memory limit
AOF rewrite: running
Java p99: surging
~~~

**Task:** outline diagnostic order; prioritize protecting RAM headroom and data without recklessly changing `appendfsync` or running `swapoff -a`; include stop criteria and rollback.

### Exercise 17 — Empty SLOWLOG, Slow API

An API shows p99=120 ms, Redis SLOWLOG is empty, CPU is low, and Java pool borrow p99=85 ms.

**Task:** state the main hypothesis, add confirming measurements, and explain why enabling I/O threads or toggling THP is not the right first step.

### Exercise 18 — Designing an End-to-End Dashboard

Design a dashboard including:

~~~text
API p50/p95/p99 + errors
Java pool wait + connection churn
Redis commandstats + SLOWLOG + LATENCY
OS CPU throttling, steal, swap-in/out, RSS, disk I/O
Network RTT, retransmits, bytes/s
Persistence fork/COW, replication lag, Cluster per-node load
~~~

**Task:** define a verifiable cause-based alert rather than a generic "Redis slow" alert; illustrate timestamp correlation.

## 20. Self-Check and Operational Checklist

### 20.1. Self-Check Questions

1. Which components make up Java–Redis end-to-end latency?
2. Why can an API have high p99 even when Redis executes commands fast?
3. How do p50 and p99 differ during system bursts?
4. Why can an O(1) command still be slow?
5. How do large-payload commands impact the Redis main event loop?
6. Why is it inaccurate to claim Redis strictly runs on only one thread?
7. Do I/O threads automatically run all commands in parallel?
8. Can cgroup CPU throttling degrade p99 even when apparent CPU looks low?
9. Does adding vCPUs fix a main-thread CPU bottleneck?
10. How does NUMA locality affect Redis memory access?
11. How does network RTT impact 50 sequential commands vs. a pipeline?
12. Does pipelining automatically create an atomic transaction?
13. How do Redis PING and ICMP ping differ?
14. What CPU/network issues can `SMEMBERS` on a huge Set create?
15. Why does pool borrow wait never appear in Redis SLOWLOG?
16. How can an oversized pool inflate Redis memory and FD usage?
17. How do slow clients affect Redis output buffers?
18. Does TLS impact CPU/latency? Should TLS be disabled in production?
19. Do swap-in and major page faults always mean the same thing?
20. How does Redis returning OOM differ from a container being OOMKilled?
21. Is `maxmemory` a hard cap on RSS?
22. Why must `vm.swappiness=0` not be treated as a guarantee of zero swap?
23. How do `BGSAVE` and AOF rewrite generate copy-on-write overhead?
24. Which condition does `vm.overcommit_memory=1` help, and what does it fail to solve?
25. In what scenarios can THP impact fork/COW and p99?
26. How do Redis `tcp-backlog` and Linux `net.core.somaxconn` interact?
27. Why does raising backlog not reduce RTT for existing GET connections?
28. Is `ulimit -n` in your shell guaranteed to be the Redis service's FD limit?
29. Does SLOWLOG measure server execution time or full network+client time?
30. On which host should `redis-cli --intrinsic-latency` run, and what does it measure?
31. Does Redis `INFO commandstats` measure Java serialization?
32. How do AOF `appendfsync always` and `no` trade off performance vs. durability?
33. Why can a hot Redis Cluster shard not borrow CPU from idle shards?
34. Why do benchmarks need warm-up, payload distributions, and accurate command mixes?
35. How does coordinated omission make p99 results overly optimistic?
36. Why can a network timeout after `INCR` cause a double increment?
37. When should you investigate THP/overcommit rather than optimizing client code?
38. Why does a high-throughput benchmark not prove production SLOs are met?
39. Which metrics separate CPU, network, swap, and pool bottlenecks?
40. Before and after an OS/kernel change, which criteria must be verified?

### 20.2. Final Decision Matrix

| Indicator | Check first | Do not optimize the wrong layer |
|---|---|---|
| High p99, empty SLOWLOG | Pool, RTT, throttling, swap, fork | Never claim Redis is completely healthy |
| One Redis core saturated | Command mix, Lua, payloads | Never add vCPUs blindly |
| High RTT or retransmits | Network path and connection reuse | Don't just raise `somaxconn` |
| High pool borrow wait | Pool limits/leaks, blocking calls | Don't jump to changing Redis policies |
| Swap-in and major faults rise together | Memory pressure, VmSwap, disk | Don't rush to add CPU |
| RSS exceeds container limit | COW, buffers, fragmentation | Never set `maxmemory` equal to RSS limit |
| Spikes aligned with BGSAVE | Fork, THP, COW, disk | Never assume background means zero impact |
| Connection bursts fail | Backlog, FDs, maxclients, reconnects | Don't just raise GET timeouts |
| Slow AOF fsync | Storage/RPO, write volume | Never trade away durability casually |
| Cluster p99 rises post-failover | Topology, routing, network, clients | Never assume all writes survived |

### 20.3. Pre-Production Optimization Checklist

- [ ] Have baseline Java app p50/p95/p99 and error rates.
- [ ] Measured command mix, payload sizes, hot keys, and in-flight counts.
- [ ] Checked per-thread/core Redis CPU, throttling, and CPU steal.
- [ ] Checked client pool wait, connection reuse, and retry rates.
- [ ] Measured RTT, packet retransmissions, throughput, and network placement.
- [ ] Compared `used_memory`, RSS, fragmentation, and swap activity.
- [ ] Aligned fork/COW, persistence, and disk latency with p99 spike timestamps.
- [ ] Verified Redis build/version, Linux kernel, cgroup, and admin permissions.
- [ ] Considered overcommit, THP, backlog, and nofile only with matching evidence.
- [ ] Avoided `MONITOR` and heavy load benchmarks on production Redis.
- [ ] Validated changes in lab/canary with defined SLOs and stop thresholds.
- [ ] Evaluated impacts on replication, AOF/RDB, RPO/RTO, and data integrity.
- [ ] Prepared rollback, owner, and before/after comparison evidence.
- [ ] Analyzed per Redis node/shard and app placement, not just cluster averages.

**Key takeaway:** Redis runs primarily in RAM, yet end-to-end performance still hinges on **the CPU event loop, cgroup scheduler, network/RTT, Java pools, swap/page faults, persistence fork/COW, and Linux settings**. `SLOWLOG` cannot replace client-side latency measurement; `maxmemory` is not an RSS cap; `vm.overcommit_memory`, THP, `somaxconn`, and `nofile` are not "turbo buttons" to flip blindly. The reliable workflow is **multi-layer measurement → hypothesize the true bottleneck → controlled testing → verify p95/p99, data durability, and rollback readiness**.
