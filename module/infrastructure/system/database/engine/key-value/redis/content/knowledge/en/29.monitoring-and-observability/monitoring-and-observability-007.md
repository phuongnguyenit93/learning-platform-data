# Exporting Metrics and Building Redis Monitoring Dashboards

Redis can still reply to `PING` while Java APIs time out, cache misses surge and overload the database, or replicas silently fall out of sync. A dashboard showing only "Redis up" and RAM usage misses critical failures. Evidence-based Redis operations require collecting **metrics from the right sources, in the right units, per instance, at the right cadence**, then visualizing, alerting, and correlating them with application experience.

This lesson belongs to the **Monitoring and Observability** chapter in the Redis module covering String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, Redis Cluster, Java clients, and performance diagnostics. The focus here is **metric export and dashboard construction**: extracting `INFO` and key Redis signals, exposing structured metrics via an exporter, storing time series in Prometheus, building Grafana dashboards, and crafting actionable alerts.

Examples use Redis Open Source and a Prometheus Redis exporter, though the principles apply equally to OpenTelemetry Collector, VictoriaMetrics, or other observability stacks. **Never treat example Prometheus metric names as fixed Redis APIs**: exact names and labels depend on exporter, version, flags, and deployment setup.

> **Practice boundaries:** Docker and Redis commands in this lesson are strictly for isolated labs. Never modify production Redis ACLs, network ports, persistence settings, `maxmemory`, or alert rules without authorization and change control. Never expose `/metrics` publicly to the internet or put secrets or PII-bearing key names into labels.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish metrics, logs, and traces, and understand which layer each illuminates in Redis.
2. Differentiate **counter, gauge, histogram, and percentile** metrics and apply `rate`/`increase` properly.
3. Collect `INFO server`, `clients`, `memory`, `stats`, `commandstats`, `latencystats`, `cpu`, `persistence`, `replication`, and `keyspace`.
4. Trace the pipeline Redis -> Redis exporter -> Prometheus -> Grafana -> alerts -> runbooks.
5. Configure a sample Redis exporter scrape target and verify the exporter can actually query Redis.
6. Design Redis dashboards covering health, throughput, memory, cache efficiency, latency, networking, persistence, and replication.
7. Explain why `up=1` alone does not prove target Redis health, and why a missing target does not mean zero load.
8. Compute commands/s, cache hit ratio, eviction rate, and memory utilization with accurate formulas.
9. Avoid broken dashboards after restarts, failovers, Redis Cluster resharding, or role swaps.
10. Monitor Java end-to-end p95/p99 alongside server-side Redis command execution times.
11. Design low-cardinality labels without per-key, per-user, or per-request dimensions.
12. Build alerts with severity, `for` duration, corroborating signals, and runbooks.
13. Run a Redis + exporter lab, inspect `/metrics`, execute test commands, and watch metrics change.
14. Combine exporter data with Redis Sentinel, Cluster, `SLOWLOG`, `LATENCY`, and host telemetry during incidents.

## 2. How Monitoring and Observability Differ

**Monitoring** asks known questions: Is Redis reachable? Is memory past threshold? Are timeouts rising?

**Observability** helps investigate unforeseen questions: Why did HTTP p99 spike while Redis command p99 stayed flat? Why is only one shard hot? Why did Java fail writes even after Redis failover completed?

Three complementary signals:

| Signal | Examples | Best Used For | What It Cannot Answer Alone |
| --- | --- | --- | --- |
| **Metrics** | `used_memory`, requests/s, retry rate | Trends, thresholds, alerting | Which specific request failed and why |
| **Logs** | Redis restarts, Sentinel `+switch-master`, `SLOWLOG` | Event context | True error rate across millions of requests |
| **Traces** | HTTP -> Java -> Redis -> database | End-to-end request path | Whether the whole fleet is nearing RAM limits |

Effective observability integrates at least **Redis server**, **Java/client**, **host/network**, and **topology** signals. Never treat a green Grafana board as proof against consistency bugs or stale reads.

## 3. Metric Collection Architecture

```mermaid
flowchart LR
    P["Redis primary"] -->|"INFO / commands"| EP["Exporter primary"]
    R["Redis replica"] -->|"INFO / commands"| ER["Exporter replica"]
    EP -->|"/metrics HTTP"| TS["Prometheus / TSDB"]
    ER -->|"/metrics HTTP"| TS
    J["Java app metrics"] --> TS
    H["Host/container metrics"] --> TS
    TS --> G["Grafana dashboard"]
    TS --> A["Alert rules"]
    A --> O["On-call / runbook"]
    P --> L["Redis logs / SLOWLOG"]
    J --> T["Traces / logs"]
```

### 3.1. Redis Is Not a Built-In HTTP Prometheus Exporter

Redis speaks its command protocol (`INFO`, `PING`, `ROLE`). A **Redis exporter** is a separate process that connects to Redis, runs permitted read queries, translates stats into Prometheus exposition format, and serves HTTP `/metrics`.

Prometheus scrapes endpoints periodically and stores time-series samples; Grafana queries Prometheus for visualization. Alerts run via Prometheus rules and Alertmanager (or equivalent alerting engines).

### 3.2. Observability Systems Can Fail Too

Consider three distinct states:

```text
Prometheus -> Exporter: OK, Exporter -> Redis: OK
  up = 1, redis_up = 1

Prometheus -> Exporter: OK, Exporter -> Redis: ERROR
  up = 1, redis_up = 0

Prometheus -> Exporter: ERROR
  up = 0, redis_up may have no new samples
```

`redis_up` is a naming convention used by certain exporters, not a native Redis `INFO` field. If a Redis node **drops out of service discovery**, even `up=0` may disappear—so always reconcile targets against your **expected node inventory**.

## 4. Define SLIs and SLOs Before Building Dashboards

An SLI measures service quality; an SLO sets the target for that SLI.

Illustrative example for a shopping-cart service backed by Redis:

- 99.9% of critical Redis client operations complete within 20 ms as measured **in Java**.
- Redis command error/timeout rates stay within agreed bounds over the evaluation window.
- Primary and enough replicas exist to support failover per desired topology.
- Cache hit ratio aligns with workload expectations, keeping database fallback within capacity.

No universal SLO fits every Redis deployment. A loopback String cache has very different expectations from a multi-zone Redis Cluster or a Streams queue with blocking consumers.

### 4.1. "Healthy" Spans Multiple Layers

| Layer | Question | Metric / Source |
| --- | --- | --- |
| User/API | Are HTTP p95/p99 or errors rising? | Java / API gateway |
| Redis client | Command RTT, timeouts, retries? | Lettuce / Micrometer / OTel |
| Redis server | Command duration, memory, clients? | `INFO` / `LATENCY` / `SLOWLOG` |
| Redis topology | Are primary/replica/slots intact? | `INFO replication` / Cluster / Sentinel |
| Host | CPU throttling, disk I/O, OOM kills? | Node / container exporter |
| Observability | Are collectors/exporters dropping data? | `up`, scrape errors, TSDB |

If API p99 breaches SLO while Redis `PING` stays green, operators must have enough layered telemetry to pinpoint the culprit.

## 5. INFO: The Raw Server Data Source

On an authorized Redis instance:

```bash
redis-cli INFO server
redis-cli INFO clients
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO latencystats
redis-cli INFO cpu
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO keyspace
```

Available sections and fields vary by version and features. `INFO latencystats` requires compatible Redis versions and enabled latency tracking; never assume Redis 5.x/6.x exposes identical metrics.

### 5.1. Key Metric Mapping Table

| INFO section | Example Redis fields | Purpose |
| --- | --- | --- |
| `server` | `redis_version`, `uptime_in_seconds` | Version tracking, restarts |
| `clients` | `connected_clients`, `blocked_clients` | Connection pressure, blocking |
| `memory` | `used_memory`, `used_memory_rss`, `maxmemory`, `lazyfree_pending_objects` | Memory and capacity |
| `stats` | `total_commands_processed`, `evicted_keys`, `expired_keys` | Workload and cache lifecycle |
| `stats` | `keyspace_hits`, `keyspace_misses` | Cache lookups |
| `stats` | `total_net_input_bytes`, `total_net_output_bytes` | Network traffic |
| `commandstats` | `cmdstat_get`: `calls`/`usec`/`usec_per_call` | Per-command cost |
| `latencystats` | Per-command percentiles | Server command latency |
| `persistence` | `rdb_bgsave_in_progress`, AOF status | Durability and I/O |
| `replication` | `role`, `master_repl_offset`, `master_link_status` | Replication and HA |
| `cpu` | `used_cpu_user`, `used_cpu_sys` | Cumulative CPU time |
| `keyspace` | `db0:keys=...,expires=...,avg_ttl=...` | Key and TTL distribution per DB |

### 5.2. INFO Is a Snapshot, Not History

`INFO` returns instantaneous state at query time. Observing trends over 24 hours requires **continuous scraping** into a time-series database. Running `redis-cli INFO` only after an incident starts misses pre-incident context.

Store timestamp, instance ID, role, Redis version, and deployment metadata alongside samples.

### 5.3. One Node's INFO Never Represents the Whole Cluster

Redis Cluster shards keys across **16,384 slots**. `INFO memory` on primary A does not sum memory on B and C; `DBSIZE` on A omits keys on other shards. Scrape every primary and replica with accurate instance labels.

## 6. Counters, Gauges, and Histograms

| Type | Examples | Proper Usage |
| --- | --- | --- |
| **Counter** | Total commands, keyspace hits, evicted keys | `rate` or `increase` |
| **Gauge** | Used memory, connected clients, blocked clients | Current value, max/avg over time |
| **Histogram** | Command/client latency distributions | Buckets or native histograms |
| **State/enum** | Role, link up/down, persistence status | `0`/`1` or stable state labels |

### 6.1. Counters Reset

`total_commands_processed` climbs over a process lifetime and resets on restart or stats reset. Example:

```text
t0: total_commands_processed = 10,000,000
t1: total_commands_processed = 10,015,000
delta over 15 seconds = 15,000
throughput ~1,000 commands/s
```

If Redis restarts between `t0` and `t1`, raw subtraction goes negative. Prometheus `rate`/`increase` handles counter resets automatically, though **missed scrapes and label churn** still affect accuracy.

### 6.2. Never Treat a Gauge as a Counter

`used_memory` is RAM allocated at sample time. `rate(used_memory)` yields byte-growth rate per second—**not percentage of RAM used**.

### 6.3. Percentiles Require Proper Aggregation

Averaging Redis `GET` p99 across three nodes **does not produce Cluster-wide p99**. Use mergeable histograms or measure from the application/gateway with complete data and labels.

`SLOWLOG` duration, `LATENCY` monitor events, and Java RTT measure **distinct layers**; never substitute one for another directly.

## 7. Inventory and Labels: Knowing What You Monitor

Before deploying exporters, document:

```text
environment
service
redis_cluster / sentinel_master_name
node_id / stable instance identity
host / port / advertised address
Redis version
current role
shard/slot ownership
failure domain / availability zone
persistence mode
maxmemory & maxmemory-policy
primary-replica relationships
```

### 7.1. Good Labels vs. Harmful Labels

Bounded, appropriate labels:

```text
environment="prod"
service="checkout"
redis_cluster="checkout-redis"
redis_node="redis-a"
command="GET"
db="db0"
```

Dangerous per-request labels:

```text
user_id="..."
session_id="..."
request_id="..."
redis_key="user:123456789:cart"
email="..."
full_url_with_token="..."
```

Every unique metric name + label combination creates a separate time series. Labeling by user or key creates millions of series, exhausting Prometheus RAM/CPU/disk and leaking metadata.

### 7.2. Role Must Be Dynamic

After Sentinel or Cluster failover, primary A becomes a replica and replica B becomes primary. Hardcoding static `role="primary"` on A in Prometheus scrape configs corrupts dashboards after failover.

Keep `redis_node`/`instance` stable, derive `role` dynamically from `INFO replication` or discovery, and annotate role transitions.

## 8. Redis Exporter Deployment Models

A widely used community exporter is `oliver006/redis_exporter`. Exporters maintain their own versions and metric schemas separate from Redis itself.

Deployment options:

- **One exporter per Redis instance:** isolates faults and simplifies instance labeling.
- **Multi-target exporter:** a single exporter scrapes multiple Redis targets via parameters/relabeling, saving processes while requiring careful discovery and permissions.
- **Centralized collector:** integrates Redis metrics into your existing observability platform.

### 8.1. Least-Privilege Exporter Permissions

Exporters typically call `INFO`, and may call `PING`, `CLIENT LIST`, `SLOWLOG LEN`, or `CONFIG GET` depending on version and enabled flags. No universal ACL fits every exporter.

- Verify the exact commands your exporter version invokes.
- Issue dedicated credentials with restricted ACLs and private network access.
- Never grant key deletion, failover, or config-write rights just for metrics.
- Restrict access to `/metrics`: node names, DB sizes, and metadata can be sensitive.
- Before enabling module or key-level collectors, benchmark overhead and check cardinality.

### 8.2. One Exporter Does Not Automatically Discover the Whole Topology

Pointing an exporter at a Redis Cluster seed node does not guarantee every primary and replica is scraped. Cluster-wide dashboards need a **target inventory** and per-node scraping or topology-aware discovery.

## 9. Docker Lab: Single Redis and Exporter

This minimal lab uses no passwords or persistence. The Docker network isolates lab containers. Redis `7.4` is a pinned example tag; `latest` on the exporter is convenient only for quick lab testing—**production must pin vetted image versions/digests**.

### Step 1. Create Network and Redis

```bash
docker network create redis-observe-lab

docker run -d --name redis-observe-node \
  --network redis-observe-lab \
  redis:7.4 redis-server --save "" --appendonly no
```

### Step 2. Start Exporter

```bash
docker run -d --name redis-observe-exporter \
  --network redis-observe-lab \
  -p 127.0.0.1:9121:9121 \
  -e REDIS_ADDR=redis://redis-observe-node:6379 \
  oliver006/redis_exporter:latest
```

- `REDIS_ADDR` specifies the Redis target across common versions of this exporter; verify against your chosen tag.
- `-p 127.0.0.1:9121:9121` binds the exporter port solely on loopback.
- Never expose Redis client ports directly to the public internet.
- Managed/production Redis requires TLS, ACLs, credentials, and matching exporter config.

### Step 3. Read Metrics

```bash
curl -fsS http://127.0.0.1:9121/metrics
```

Commonly seen names (illustrative; verify actual output):

```text
redis_up 1
redis_connected_clients 1
redis_memory_used_bytes ...
redis_commands_processed_total ...
redis_keyspace_hits_total ...
redis_keyspace_misses_total ...
```

### Step 4. Cross-Check Raw INFO

```bash
docker exec redis-observe-node redis-cli INFO clients
docker exec redis-observe-node redis-cli INFO memory
docker exec redis-observe-node redis-cli INFO stats
docker logs --tail 50 redis-observe-exporter
```

If the exporter serves HTTP 200 yet `redis_up` is `0`, inspect Docker networking, target address, ACLs, Redis logs, and exporter settings.

### Step 5. Clean Up Lab

```bash
docker rm -f redis-observe-exporter redis-observe-node
docker network rm redis-observe-lab
```

Remove only containers and networks **created for this lab**. Never run `FLUSHALL` on shared environments.

## 10. Prometheus: Scraping and Separating Two Layers of Availability

Example `prometheus.yml` when Prometheus runs **on the lab host** and the exporter binds loopback port 9121:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: redis-exporter
    scrape_interval: 15s
    static_configs:
      - targets:
          - "127.0.0.1:9121"
        labels:
          environment: lab
          service: redis-learning
          redis_node: redis-observe-node
```

If Prometheus runs inside **another container**, `127.0.0.1` refers to Prometheus's own container. Point to a reachable address such as `redis-observe-exporter:9121` on the shared Docker network.

### 10.1. `up` Differs from `redis_up`

- `up{job="redis-exporter"}`: Did Prometheus's HTTP scrape of the exporter succeed?
- `redis_up`: Did the exporter connect to and query the target Redis?
- Exporter-specific metrics (if present) track last scrape error and scrape duration.

You can have `up=1` while `redis_up=0`. Dashboards checking only `up` falsely report Redis as healthy.

### 10.2. Missing Targets Differ from Down Targets

If a Redis node drops out of Prometheus service discovery, both `up` and `redis_up` for that node may have **no series at all**. Reconcile discovered targets against desired-state inventory; never assume "absent metric" means `0` or "no errors."

### 10.3. Scrape Intervals Have Costs

15 seconds is just an example. Overly frequent scraping adds exporter, Redis, and TSDB overhead; overly sparse scraping hides short bursts and smooths rate curves. Capture millisecond spikes via histograms, latency event monitors, and client telemetry rather than expecting 15-second `INFO` gauges to catch them.

## 11. PromQL: Health and Throughput

The metric names below follow common Redis exporter conventions. **Never copy them directly into production without verifying `/metrics` and labels.**

### 11.1. Is Prometheus Scraping the Exporter Successfully?

```promql
up{job="redis-exporter"}
```

### 11.2. Can the Exporter Query Redis?

```promql
redis_up{job="redis-exporter"}
```

Display per `redis_node` or `instance`. One dead node in a Cluster must never be hidden behind two live nodes in an averaged gauge.

### 11.3. Commands/s per Node

If the exporter emits `redis_commands_processed_total`:

```promql
rate(redis_commands_processed_total{job="redis-exporter"}[5m])
```

This measures Redis commands/s, **not HTTP requests/s**. One Java request can issue several Redis commands, and exporters themselves issue commands during scrapes.

### 11.4. Total by Service

```promql
sum by (service) (
  rate(redis_commands_processed_total{job="redis-exporter"}[5m])
)
```

Aggregate only appropriate nodes/services. Summing commands/s across primaries and replicas combines different activity types and does not equal business writes/s.

## 12. PromQL: Cache Hit Ratio and Eviction

### 12.1. Windowed Cache Hit Ratio

When an exporter emits `redis_keyspace_hits_total` and `redis_keyspace_misses_total`:

```promql
increase(redis_keyspace_hits_total[5m])
/
clamp_min(
  increase(redis_keyspace_hits_total[5m])
  + increase(redis_keyspace_misses_total[5m]),
  1
)
```

Results fall in `[0, 1]`; dashboards can multiply by 100 for percentages. Under very low lookup traffic, ratios fluctuate wildly—plot total lookups/s alongside hit ratio.

Redis keyspace hits/misses do not equal Java L1 cache hits/misses or HTTP CDN cache hits/misses.

### 12.2. Evicted Keys/s

```promql
rate(redis_evicted_keys_total[5m])
```

Eviction can be completely normal when Redis runs `allkeys-lru` as a cache. Do not fire critical alerts just because one key was evicted; evaluate memory pressure, hit ratio, backend load, and SLOs.

### 12.3. Expired vs. Evicted

- **Expired:** key reached TTL—normal data lifecycle.
- **Evicted:** key removed under `maxmemory` policy.
- **Deleted:** application ran `DEL`/`UNLINK` or similar removals.

Never add all three together and label them "memory errors." Synchronized TTL expirations can cause a cache stampede even when evictions equal zero.

## 13. PromQL: Memory and maxmemory

Common exporter metric names:

```promql
redis_memory_used_bytes
redis_memory_max_bytes
redis_memory_used_rss_bytes
```

### 13.1. Percentage of Redis Limit

```promql
redis_memory_used_bytes
/
clamp_min(redis_memory_max_bytes, 1)
```

**Always filter out `maxmemory=0`:** `maxmemory 0` in Redis means no logical cap is configured. Clamping the denominator to `1` avoids division-by-zero errors, **not valid utilization percentages**.

Example filtering for positive `maxmemory`:

```promql
(
  redis_memory_used_bytes
  / clamp_min(redis_memory_max_bytes, 1)
)
and on(instance)
(redis_memory_max_bytes > 0)
```

Vector matching assumes consistent `instance` labels across series; verify label sets in your deployment.

### 13.2. Redis Memory Differs from Host RSS

- `used_memory`: Redis allocator accounting.
- `used_memory_rss`: OS resident memory of the process.
- `maxmemory`: logical Redis threshold for eviction/rejection.
- Host/container RAM limit: OS or cgroup ceiling.

Redis needs headroom for replica buffers, AOF/RDB fork/CoW, allocator fragmentation, and lazy freeing. Never set `maxmemory` equal to 100% of container RAM just because a chart looks empty.

### 13.3. Minimal Memory Dashboard

Plot side by side:

- `used_memory` and `maxmemory`.
- `used_memory_rss` and host/container memory limit.
- Eviction rate and expiration rate.
- Keyspace hits and misses.
- `lazyfree_pending_objects`.
- CPU, memory fragmentation, and persistence activity.

Viewing these together separates an oversized cache working set from high RSS caused by allocator fragmentation or pending background frees.

## 14. Designing Dashboards Around Investigation Flow

A structured dashboard can follow these rows:

```text
Redis / Overview
  1. Availability & node inventory
  2. Application latency / errors
  3. Throughput / command mix
  4. Cache efficiency / eviction
  5. Memory & host headroom
  6. Clients & network
  7. Persistence & replication
  8. Redis Cluster / Sentinel
  9. Events, logs, links and runbooks
```

| Group | Key Panels | Question |
| --- | --- | --- |
| Health | Exporter up, Redis up, uptime/restarts | Which node is unavailable? |
| Application | Java Redis p95/p99, HTTP errors | What is the user impact? |
| Load | Commands/s, bytes/s, command mix | How is workload shifting? |
| Cache | Hit ratio, miss/s, evictions/s | Is caching effective? |
| Memory | Used/max/RSS/fragmentation/lazyfree | Is there OOM or eviction risk? |
| CPU | Redis CPU, host throttling | Is CPU saturated? |
| Network | In/out, retransmits, client buffers | Is data transfer bottlenecked? |
| Persistence | RDB/AOF status, fork/CoW | Are background tasks adding load? |
| Replication | Role, link, offsets, full syncs | Are replicas healthy? |
| Cluster | Slots, owners, per-shard load | Are there hot shards or failovers? |

**Never default dashboards to "All environments"** mixing dev and production Redis. Provide filters for environment, service, logical cluster, node, time range, and command where appropriate.

## 15. Latency: Redis Server vs. Java Client

A Java API sees total latency roughly equal to:

\[
T_{\mathrm{client}}
\approx
T_{\mathrm{queue}}
+T_{\mathrm{request\ network}}
+T_{\mathrm{server\ wait}}
+T_{\mathrm{server\ execute}}
+T_{\mathrm{response\ network}}
+T_{\mathrm{decode}}
\]

Redis `SLOWLOG` captures server-side command execution with a **microsecond** threshold. The `LATENCY` event monitor uses a **millisecond** threshold; `LATENCY HISTOGRAM` and `INFO latencystats` show server-side command distributions on supported versions.

Java client RTT adds everything outside Redis command execution: networking, queuing, GC, and response decoding.

### 15.1. Essential Latency Panels

- HTTP/API endpoint p95/p99.
- Java-observed Redis command p95/p99.
- Server-side command histograms / `latencystats` when available.
- `SLOWLOG` entries and `LATENCY` events with timestamps.
- Redis CPU, network RTT, Java GC / event-loop lag.
- Retries and timeouts by operation and node.

### 15.2. Example Latency Divergence

```text
Redis GET server p99: 0.15 ms
Java Redis GET p99: 80 ms
HTTP p99: 120 ms
```

Inspect queues/pipelines, networking, payload sizes, Java event loops/GC, or topology redirects; never jump straight to "Redis GET is slow."

### 15.3. Empty SLOWLOG Does Not Prove Absence of Issues

```bash
redis-cli CONFIG GET slowlog-log-slower-than
redis-cli SLOWLOG GET 10
redis-cli LATENCY LATEST
redis-cli LATENCY DOCTOR
redis-cli INFO latencystats
```

`SLOWLOG` has a threshold and bounded buffer and excludes client RTT. Never leave `MONITOR` or `slowlog-log-slower-than 0` enabled continuously on busy production Redis without evaluating overhead and security.

## 16. Clients, Output Buffers, and Networking

```bash
redis-cli INFO clients
redis-cli CLIENT LIST
redis-cli INFO stats
```

Monitor:

- `connected_clients` vs. connection limits.
- `blocked_clients` aligned with expected workloads.
- Rejected connections and command errors.
- Input/output buffers and slow consumers.
- Network input/output bytes/s.
- Java connection acquire wait, pending commands, retries, and timeouts.
- TLS/network RTT and host packet retransmissions.

**`blocked_clients > 0` is not always an error**: `BLPOP` and `XREAD BLOCK` block intentionally waiting for data. Know your consumer workloads before alerting.

A million open sockets will not speed up throughput; opening a new client/connection per HTTP request spikes churn and latency. With Lettuce, manage connection reuse carefully and never block event-loop threads inside callbacks.

## 17. Persistence: RDB, AOF, and Forking

```bash
redis-cli INFO persistence
redis-cli INFO memory
redis-cli LATENCY LATEST
```

A persistence dashboard should track:

- Active RDB background saves and status of the most recent save.
- Whether AOF is enabled, and whether rewrites/fsyncs are delayed or failing.
- Fork latency, copy-on-write (CoW) memory, and disk I/O.
- `used_memory`/RSS alongside application p99 over the same window.
- Backup and restore status matching service RPO/RTO requirements.

Do not enable an `AOF disabled` alert across **every** Redis instance: disposable caches may disable persistence intentionally. Conversely, RDB/AOF failures on critical state stores are serious even while `PING` keeps answering.

Fork/CoW or slow disk fsync can trigger latency spikes without showing a single slow command in `SLOWLOG`. Correlate `INFO persistence`, `LATENCY` events, host CPU/disk, RSS, and Java p99 together.

**Never disable production persistence solely to improve p99** without evaluating data-loss exposure.

## 18. Replication: Tracking Links, Lag, and Backlog

Redis replication is asynchronous by default. `master_link_status:up` does not prove replicas have received and applied all recent writes.

### 18.1. On the Primary

```bash
redis-cli INFO replication
```

Typical fields:

```text
role:master
connected_slaves:2
master_replid:...
master_repl_offset:...
repl_backlog_active:1
repl_backlog_size:...
repl_backlog_histlen:...
slave0:ip=...,port=...,state=online,offset=...,lag=...
```

This sample illustrates field names only, not measured live output.

### 18.2. On the Replica

```bash
redis-cli INFO replication
```

Track:

- `master_link_status` (`up`/`down`).
- `master_sync_in_progress`.
- `master_last_io_seconds_ago`.
- Read/applied replication offsets per Redis version.
- Replication ID/history to compare offsets validly.
- Full syncs vs. partial resyncs during reconnects.

### 18.3. Byte Lag Is Not Time Lag

When primary and replica share the same replication history, offset difference measures **replication stream bytes to catch up**—not keys, transactions, or seconds. Samples taken at different instants fluctuate, and failovers change replication IDs.

Backlog window estimate:

\[
\mathrm{backlog\_window\_seconds}
\approx
\frac{\mathrm{backlog\_histlen\ bytes}}
{\mathrm{replication\_stream\ bytes/s}}
\]

This depends on ongoing write rate and retained backlog, estimating partial-sync resilience after an outage—**not a recovery guarantee or staleness SLA**.

Dashboards should combine link state, replication offsets, backlog, sync status, and application-level data version metrics if available.

## 19. Redis Cluster: Monitoring Each Primary and Slot

Redis Cluster distributes the keyspace across **16,384 hash slots**. Each primary owns a subset of slots; one seed node does not reflect Cluster-wide memory or QPS.

```bash
redis-cli CLUSTER INFO
redis-cli CLUSTER NODES
redis-cli CLUSTER SLOTS
redis-cli CLUSTER SHARDS
```

`CLUSTER SHARDS` is available in Redis 7.0+.

| Panel | Goal |
| --- | --- |
| Cluster state / slot coverage | Verify all slots are served |
| `cluster_slots_assigned/ok/pfail/fail` | Detect unhealthy slots |
| Node IDs, roles, owners/slot ranges | Spot failovers or resharding |
| Per-primary memory and CPU | Find hot shards |
| Per-primary commands/s and p99 | Detect load skew |
| Per-shard replica links/offsets | Evaluate HA and lag |
| Java `MOVED`/`ASK`/`TRYAGAIN` | Observe topology transitions |
| Inter-node network traffic | Detect reshard or full-sync pressure |

### 19.1. An Observation Blind-Spot Example

```text
Primary A: used_memory 26 GiB, 80000 ops/s, near limit
Primary B: used_memory  6 GiB,  5000 ops/s, healthy
Primary C: used_memory 10 GiB, 12000 ops/s, healthy
```

Scraping only B shows "Redis healthy" while A nears OOM. These values are illustrative; always monitor **every primary, replica, and topology change**.

### 19.2. Equal Slot Counts Do Not Guarantee Equal Load

Four primaries each holding 4,096 slots can still experience wildly uneven RAM and QPS due to big keys, hot keys, or hash tags. Resharding moves a hot slot to another node, yet cannot split a single hot key across nodes.

Keep node identities stable while tracking roles and slot ownership **dynamically**. Never hardcode static slot ranges on dashboards after resharding.

## 20. Redis Sentinel: Monitoring Failover Readiness

Sentinel manages HA for non-sharded primary–replica Redis. A primary can stay healthy while Sentinels lose quorum/majority to trigger automatic failover.

```bash
redis-cli -h sentinel-host -p 26379 SENTINEL master mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL replicas mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL sentinels mymaster
redis-cli -h sentinel-host -p 26379 SENTINEL CKQUORUM mymaster
redis-cli -h sentinel-host -p 26379 \
  SENTINEL get-master-addr-by-name mymaster
```

Essential panels:

- Online Sentinel processes and discovered peers.
- Whether quorum/majority suffices for failover.
- `+sdown`, `+odown`, leader election, and `+switch-master` events.
- Current primary address advertised by Sentinel.
- Replica priority/links/offsets and promotion eligibility.
- Time until Java clients reconnect and error rates return to baseline.

**Sentinel quorum is not the count of replicas that ACKed each write.** Those are independent layers.

### 20.1. Annotate Role-Transition Timestamps

```text
T0      Primary A stops responding
T0+...  Sentinel SDOWN / ODOWN
T0+...  B promoted to new primary
T0+...  Java discovers endpoint B
T0+...  HTTP p99/errors return to baseline
```

Never close an incident just because `+switch-master` appeared in logs. Redis-side recovery often finishes earlier than application-side recovery.

## 21. Java Lettuce and Micrometer: Measuring Client RTT

Redis exporters cannot see how long Java waited in queues, retried, deserialized, or fell back to the DB. Java needs end-to-end Redis operation metrics with bounded labels.

Java 17 example (requires Lettuce and Micrometer dependencies):

```java
import io.lettuce.core.api.sync.RedisCommands;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class ObservedProfileRepository {
    private final RedisCommands<String, String> redis;
    private final Timer getTimer;

    public ObservedProfileRepository(
            RedisCommands<String, String> redis,
            MeterRegistry registry
    ) {
        this.redis = redis;
        this.getTimer = Timer.builder("app.redis.command.duration")
                .description("Client-observed Redis GET duration")
                .tag("command", "GET")
                .tag("component", "profile-cache")
                .publishPercentileHistogram()
                .register(registry);
    }

    public String getProfile(String userId) {
        String key = "cache:profile:" + userId;
        // Never add labels containing userId or full Redis keys.
        return getTimer.record(() -> redis.get(key));
    }
}
```

This timer measures synchronous Redis calls **from Java's perspective**, not server-side execution time alone. Never invoke blocking sync APIs on reactive event-loop threads.

### 21.1. PromQL on Application Histograms

If Micrometer's Prometheus registry exports `app_redis_command_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.99,
  sum by (le, component) (
    rate(app_redis_command_duration_seconds_bucket[5m])
  )
)
```

Results are in **seconds**; dashboards can scale to ms for display. Exact metric names and buckets depend on registry, histogram configuration, and versions—check your app's actual `/metrics` output rather than assuming defaults.

### 21.2. Separate Cache Hits, Misses, and Errors

- **Hit:** Redis `GET` returns a value.
- **Miss:** Redis `GET` returns `null`; technically a successful Redis call.
- **Timeout:** command fails to respond within budget.
- **Connection error:** unable to connect to Redis.
- **Deserialize error:** value/schema cannot be decoded.
- **Fallback error:** backing DB/API unavailable.

Never count valid cache misses as Redis errors. Correlate lookup misses with DB query latency to explain API p99.

Use low-cardinality labels like `command`, `component`, and `outcome`; never attach `user_id`, `request_id`, `session_id`, key names, or exception text.

## 22. SLOWLOG, LATENCY, and Logs Complementing Metrics

```bash
redis-cli SLOWLOG GET 10
redis-cli SLOWLOG LEN
redis-cli LATENCY LATEST
redis-cli LATENCY HISTORY command
redis-cli LATENCY DOCTOR
redis-cli LATENCY HISTOGRAM
redis-cli INFO latencystats
```

- `SLOWLOG` records slow commands using a **microsecond** threshold.
- `LATENCY` event monitor records spikes using a **millisecond** threshold.
- `LATENCY HISTOGRAM` and `INFO latencystats` expose per-command stats when supported and enabled.
- Redis logs capture restarts, persistence, replication, and failover events.
- Java traces reveal HTTP -> Redis -> DB flows and post-miss bottlenecks.

### 22.1. Empty SLOWLOG Does Not Mean Fast Requests

`SLOWLOG` ignores network and client queue delays and uses a threshold and bounded buffer. Java `GET` taking 100 ms while Redis server `GET` p99 is 0.1 ms points to network, pool, GC, event-loop, or TLS overhead.

Never leave `MONITOR` or `SLOWLOG 0` running continuously on busy production Redis without evaluating overhead, permissions, and data-leak risks.

## 23. Alert Rules: Turning Metrics into Action

Every effective alert specifies condition, severity, impact, duration, dashboard link, and runbook.

The Prometheus YAML rules below are **illustrative only**; verify exact metric names and labels against your live exporter `/metrics` endpoint:

```yaml
groups:
  - name: redis-observability
    rules:
      - alert: RedisExporterDown
        expr: up{job="redis-exporter"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Cannot scrape Redis exporter"
          description: "Check exporter, network, and Prometheus."

      - alert: RedisTargetUnavailable
        expr: redis_up{job="redis-exporter"} == 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Exporter cannot connect to Redis"
          description: "Check Redis, ACL, and endpoint."

      - alert: RedisHighMemory
        expr: |
          (
            redis_memory_used_bytes
            / clamp_min(redis_memory_max_bytes, 1)
          > 0.85)
          and on(instance)
          (redis_memory_max_bytes > 0)
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Redis using over 85% of maxmemory"
          description: "Check RSS, evictions, and headroom."

      - alert: RedisUnexpectedEvictions
        expr: rate(redis_evicted_keys_total[5m]) > 5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Redis evictions rising continuously"
          description: "Compare policy, hit ratio, and app SLO."
```

Thresholds **85%** and **5 evictions/s** are examples, not universal rules. For an LRU cache, evictions may be normal; for critical Redis state, rules must be stricter.

### 23.1. `for` Hold Durations

- Critical availability failures need short detection windows aligned with RTO.
- Memory or brief eviction spikes often need longer windows to reduce noise.
- Missing exporter scrapes represent observability loss and need separate alerts from Redis errors.
- Nodes missing from discovery must be caught against expected target counts rather than turning silently into `redis_up=0`.

### 23.2. Preventing Alert Storms

A regional outage can cause dozens of exporters and Redis nodes to fire simultaneously. Use `service`/`cluster`/`zone` labels and sensible grouping/inhibition without silencing a genuine lone primary failure.

## 24. Building Grafana Dashboards Layer by Layer

General workflow:

1. Add the Prometheus data source with proper access controls.
2. Create dashboards scoped by environment and service.
3. Add template variables for Redis node, cluster, and time range.
4. Add Health panels from `up` and `redis_up`.
5. Add Throughput panels from `rate(redis_commands_processed_total[5m])`.
6. Add Memory panels for `redis_memory_used_bytes` and `redis_memory_max_bytes`, handling `maxmemory=0`.
7. Add Cache hit ratio, misses/s, evictions/s, and DB fallback panels.
8. Add Java RTT p95/p99 and server command latency panels where available.
9. Add Persistence, Replication, and Cluster/Sentinel panels matching your topology.
10. Add deploy/failover/reshard annotations alongside links to logs, traces, and runbooks.
11. Configure units and clear legends; test against target up, target down, and missing target scenarios.

### 24.1. Panel Definition Example

| Property | Recommendation |
| --- | --- |
| Title | Redis memory used / maxmemory |
| Data source | Prometheus |
| Query | `redis_memory_used_bytes`, `redis_memory_max_bytes` |
| Unit | Bytes (GiB where appropriate) |
| Series | Split by instance / Redis node |
| Warning | Based on real headroom, not a blanket 85% across every service |
| Context | `maxmemory-policy`, role, environment |
| Link | Redis memory incident runbook |

Never sum memory across multiple primaries and compare against a **single** primary's `maxmemory`. Aggregate capacity must compare against summed limits while keeping per-node views so hot shards stay visible.

## 25. Securing Exporters and Limiting Sensitive Data

Metrics are not always harmless numbers: service names, internal node addresses, request volumes, key namespaces, and user metadata can leak operational intelligence.

Design safeguards:

1. Never expose HTTP `/metrics` to the public internet; restrict access to Prometheus/collectors.
2. Assign a dedicated Redis ACL user with **least-privilege** read commands required by your exporter.
3. Enforce TLS where topology demands and never pass secrets in URLs, labels, or logs.
4. Store Redis and exporter credentials in a secret manager.
5. Never export key names, user IDs, emails, session IDs, or request IDs into labels.
6. Audit exporter, Prometheus, and Grafana logs to ensure no passwords or secret-bearing URIs appear.
7. Restrict edit/view access to dashboards, alert rules, and data sources.
8. Protect `SLOWLOG GET` and `CLIENT LIST` access, as they can expose sensitive metadata.
9. Evaluate metadata exposure from optional per-module or per-tenant collectors.
10. Track Redis exporter versions and security patches like any other production component.

### 25.1. Exporters Should Not Scan the Entire Keyspace by Default

Per-key metric collectors or custom scan scripts can:

- Spike Redis CPU via `SCAN` and value reads.
- Generate millions of high-cardinality time series.
- Leak key and tenant names.
- Slow down exporter scrapes, delaying every dashboard panel.

Prefer metrics at **instance, command, database, and shard** levels. If key-prefix metrics are truly needed, restrict them to a **few approved namespaces** and benchmark the overhead.

## 26. Scrape Interval, Retention, and Pipeline Cost

Three critical cost drivers:

- **Scrape interval:** time between consecutive samples.
- **Retention:** how long time series are stored.
- **Cardinality:** unique metric name + label combinations.

A Redis exporter looks lightweight on 1 node yet becomes expensive across hundreds of nodes with many histogram buckets, module metrics, and dynamic labels.

### 26.1. No Single Interval Fits Every Metric

- Health/availability: fast enough to meet RTO detection targets.
- Memory/clients: 10–30 seconds suffices for most workloads.
- Configuration/version: rarely changes; frequent polling is unnecessary.
- Millisecond latency spikes: infrequent `INFO` gauges miss them; use histograms, event monitors, and client telemetry.
- Auditing/failovers: require timestamped logs or event streams, not periodic sampling alone.

These intervals are illustrative starting points. Size intervals using actual scrape durations and TSDB capacity.

### 26.2. Scraping Impacts Redis

Exporters send commands, parse replies, and serve HTTP text; overhead is non-zero. Monitor:

- Scrape duration and HTTP/exporter errors.
- Redis commands/s generated by exporters.
- Exporter CPU and RAM.
- Prometheus TSDB ingestion rate and storage.
- Series/label counts and high-cardinality growth.
- Network bytes and scrape timeouts.

Never drop intervals to 1 second fleet-wide just to make charts look "smoother."

### 26.3. Time Synchronization and Missing Data

Keep clocks synchronized across Java hosts, Redis hosts, exporters, Prometheus, logs, and traces. Multi-minute clock skew scrambles failover and p99 timelines.

Never backfill missing series with `0`. **No sample** differs from **a gauge reading 0**, **target down**, and **a metric unsupported on the current Redis version**.

## 27. Case Study: Cache Evictions Driving Up HTTP p99

Suppose a shopping-cart service shows these illustrative metrics:

```text
redis_up:                 1
used_memory/maxmemory:   94%
evictions/s:             from 2 to 170
Redis GET server p99:    0.2 ms
Java Redis GET p99:      3 ms
Cache hit ratio:         from 0.97 down to 0.76
HTTP /cart p99:         from 70 ms up to 650 ms
Database pool:          near limit
```

### 27.1. Evidence Analysis

Redis still serves `GET` fast and the exporter reports healthy. However, Redis lacks RAM for the working set and evicts keys heavily; the application misses cache frequently and falls back to the database.

Causal chain:

```text
memory pressure
  -> evictions rise
  -> keyspace misses rise
  -> database fallback rises
  -> HTTP p99 spikes
```

Tuning `GET` or adding Redis CPU will not fix HTTP p99 here.

### 27.2. Controlled Remediation

- Inspect `maxmemory`, eviction policy, and host headroom.
- Identify big/hot keys, TTLs, and truly active working-set size.
- Shrink cache payload sizes, tune TTLs, and bound key cardinality.
- Add TTL jitter or single-flight to prevent stampedes on rebuild.
- Scale RAM or reshard where workload benefits, preserving replica and persistence headroom.
- Re-measure hit ratio, evictions, DB load, and Java/HTTP p99.

**Never** set `maxmemory` to 100% of host RAM and assume full capacity, because replication buffers, allocators, and CoW all need memory.

## 28. Case Study: Redis Failover Finished, Yet Java Still Times Out

A Redis Cluster promoted a replica and dashboards show `cluster_state:ok`, yet Java APIs keep throwing connection errors or continuous `MOVED` redirects.

### 28.1. Sources to Inspect

- Redis Cluster logs and failover timestamps.
- `CLUSTER NODES`/`CLUSTER SHARDS`, new primary, and slot owners.
- `redis_up` and role of the newly promoted node.
- Java client topology refreshes, reconnects, `MOVED`/`ASK` counts, and timeouts.
- Whether Redis's announced addresses are reachable from the Java network.
- DNS, TLS, ACLs, and container network policies.
- Replica resyncs and resource headroom post-promotion.
- API requests/s, p95/p99, and error rates.

### 28.2. Separating Two RTOs

**Redis-side RTO** is when the topology has a newly promoted primary ready. **Application-side RTO** is when Java clients connect cleanly, real requests succeed, and errors/latency return to baseline.

Dashboards showing only `cluster_state:ok` miss user recovery. Annotate both milestones and verify data consistency.

## 29. Runbook: Investigating Reports of Slow Redis from the API

```mermaid
flowchart TD
    Start["API p99 or timeouts rise"] --> Impact["Check Java/HTTP impact and start time"]
    Impact --> Health{"Exporter up and Redis up?"}
    Health -->|"No"| Conn["Check process, ACL, DNS, network, role"]
    Health -->|"Yes"| Server["Check INFO memory/clients, commands, latency"]
    Server --> Cause{"Big key, eviction, hot shard?"}
    Cause -->|"Yes"| Data["Inspect key size, TTL, cache policy, query"]
    Cause -->|"No"| Infra["Check Java GC/queues, network, RDB/AOF, replication"]
    Conn --> Evidence["Correlate logs, traces, and metrics"]
    Data --> Evidence
    Infra --> Evidence
    Evidence --> Change["Change one factor with stop criteria"]
    Change --> Verify["Re-verify p99, errors, CPU, memory, correctness"]
```

### 29.1. Practical Procedure

1. Identify affected service/API, environment, nodes, and time range.
2. Check for missing metrics, separating exporter downtime from Redis downtime.
3. Check Redis roles, Cluster/Sentinel state, and recent topology changes.
4. Compare server latency against Java RTT for matching commands and timestamps.
5. Inspect throughput, keyspace misses/evictions, memory, and CPU/host throttling.
6. Check RDB/AOF/forks, replica full syncs, and networking during spikes.
7. Use `SLOWLOG`/`LATENCY` or traces within authorized access and load limits.
8. Form a falsifiable hypothesis and test one change in staging or under a change plan.
9. Re-measure p99, throughput, errors, RSS/eviction, and data correctness.
10. Document timeline, root cause, rollback plan, and preventive actions.

Never declare root cause simply because two charts rose at the same time; test alternative explanations with evidence.

## 30. Common Dashboard Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only exporter `up` | Hides Redis downtime | Add `redis_up` and app metrics |
| Scraping only a Cluster seed node | Misses hot shards | Scrape every primary and replica |
| Static role labels | Wrong after failover | Dynamic roles and annotations |
| Computing memory % when `maxmemory=0` | Meaningless percentages | Use valid limits |
| `rate` on memory gauge for RAM usage | Wrong units | Plot gauge directly |
| Averaging per-node p99s | Wrong aggregate percentile | Use mergeable histograms |
| Ignoring counter resets | Negative rates / phantom spikes | Use `rate`, `increase` |
| Labeling per key or user | Cardinality explosion and leaks | Bounded labels only |
| No Java metrics | Misses end-to-end impact | Add client timers/tracing |
| Empty `SLOWLOG` means healthy Redis | Misses queuing and network delays | Check `LATENCY`, `INFO`, and client metrics |
| Alerting on every eviction | Noise on LRU caches | Pair with baseline and DB fallback |
| Alerting on `AOF disabled` everywhere | False positives on caches | Scope to service durability policy |
| Ignoring missing targets | Silent blind spots | Check against desired-state inventory |
| Omitting units | Confuses µs, ms, seconds, bytes | Label dashboard units explicitly |
| Missing runbooks | Slow on-call response | Link runbooks to alerts/dashboards |
| Running `MONITOR` continuously | Heavy overhead and data leaks | Use controlled tools instead |

## 31. Self-Check Questions with Answers

**Q1.** What does `up=1` yet `redis_up=0` mean?

**Answer:** Prometheus scraped the exporter over HTTP, yet the exporter could not query the target Redis; check ACLs, networking, endpoints, or the Redis process.

**Q2.** A Cluster expects six nodes, yet only five series show `redis_up=1`. Can you declare 100% healthy?

**Answer:** No. The sixth node may have vanished from discovery. Reconcile targets against inventory.

**Q3.** Is `total_commands_processed` a counter or a gauge?

**Answer:** Counter; use `rate`/`increase` and handle resets.

**Q4.** `used_memory` is a gauge. Is `rate(used_memory)` the percentage of RAM used?

**Answer:** No. `rate` measures byte growth per second, not utilization percentage.

**Q5.** When `maxmemory=0`, should you compute `used/max` as a percentage?

**Answer:** No. There is no finite `maxmemory`; measure against host/container limits or other targets.

**Q6.** Why should you not average p99 across three primaries?

**Answer:** Percentiles are non-additive and cannot be averaged arithmetically; use histograms or centralized measurements.

**Q7.** Redis `GET` server p99 is low while HTTP p99 is high. What are potential causes?

**Answer:** Networking, Java GC/queues, client reconnects, cache misses driving DB fallback, or downstream service bottlenecks.

**Q8.** Are rising evictions always an incident?

**Answer:** No. LRU caches evict by design; evaluate hit ratio, DB load, and app SLOs.

**Q9.** Can a static `primary` exporter label become wrong after failover?

**Answer:** Yes. Redis roles change dynamically and should never be hardcoded.

**Q10.** Should key names or user IDs be Prometheus labels for every `GET`?

**Answer:** No. Cardinality explodes and sensitive data leaks.

**Q11.** If Redis `SLOWLOG` is empty, does that prove clients are not experiencing slowness?

**Answer:** No. `SLOWLOG` tracks only server-side execution above threshold and misses network/client paths.

**Q12.** Does `master_link_status:up` guarantee a replica holds every write?

**Answer:** No. Replication is asynchronous; inspect lag and consistency requirements.

**Q13.** Is `AOF disabled` always a bug?

**Answer:** No. Caches without persistence may disable AOF intentionally; stateful critical stores have stricter needs.

**Q14.** Does `for: 10m` fire immediately during a 1-minute error blip?

**Answer:** No. The condition must hold continuously across evaluations for 10 minutes before firing.

**Q15.** Is one healthy seed node enough to monitor a Redis Cluster?

**Answer:** No. Monitor every node/shard and slot coverage.

**Q16.** Redis failover succeeded, yet Java APIs still fail. What should you inspect?

**Answer:** Client topology refresh/reconnects, announced addresses, DNS/TLS/ACLs, latency, and API error rates.

## 32. Production Dashboard Acceptance Checklist

1. Target inventory / expected node counts documented by service, environment, and cluster.
2. All required primaries, replicas, and Sentinel/Cluster components scraped.
3. `up`, `redis_up`, and missing targets distinguished cleanly.
4. Metric names and labels verified against the active exporter/version.
5. Least-privilege exporter ACLs, private `/metrics` endpoint, secured secrets.
6. Zero keys, user IDs, tokens, sessions, or request IDs in metric labels.
7. Counters, gauges, and histograms processed with appropriate operators.
8. Counter resets and missing samples handled properly.
9. `maxmemory=0` excluded from percentage ratios.
10. Units (bytes, ops/s, seconds, ms/µs, %) explicitly displayed.
11. Per-node health, role, uptime, and restarts visible.
12. Memory, RSS, evictions, TTL/expirations, and `lazyfree` tracked.
13. Throughput, command mix, and network traffic covered.
14. Java RTT/HTTP SLOs, errors, retries, and DB fallback tracked.
15. Server latency metrics/`SLOWLOG`/`LATENCY` integrated appropriately.
16. Client connections, blocked clients, and output buffers monitored.
17. RDB/AOF/fork/CoW tracked per service durability policy.
18. Replication links, offsets, sync states, and backlogs visible.
19. Cluster slot coverage and per-shard memory/QPS displayed.
20. Sentinel quorum/elections/`+switch-master` tracked when using Sentinel.
21. Alerts include severity, `for`, owner, runbook, and dashboard links.
22. Tested against exporter down, Redis down, missing target, and restart scenarios.
23. Deploy, failover, reshard, and config-change annotations enabled.
24. Scrape overhead, cardinality, and TSDB retention measured.
25. Post-incident or post-tuning checks verify p99, errors, and correctness.
26. Dashboard permissions enforced and ownership assigned.

## 33. Key Takeaways

- **`INFO` provides raw point-in-time stats, not history.** You need exporters/collectors and a time-series database.
- **`up` differs from `redis_up`**; scraping the exporter does not prove target Redis health.
- **Missing targets differ from zero values**; always verify against expected inventory.
- **Counters use `rate`/`increase`; gauges plot current values.**
- **`maxmemory=0` cannot produce valid used/maxmemory percentages.**
- **Never average per-node p99s** to estimate Cluster-wide p99.
- **Roles, slot owners, and topology change after failovers/reshards.** Track metrics per node/primary/replica.
- **Evictions and misses increase DB fallback and HTTP p99 even when Redis `GET` stays fast.**
- **`SLOWLOG`/`LATENCY` do not replace Java telemetry**: client RTT includes queues, networking, GC, and decoding.
- **Never attach keys, users, or request IDs to metric labels** to avoid cardinality explosion and leaks.
- **Alerts require actionable guidance and runbooks**, not bare threshold triggers.
- **Monitoring itself can break**; monitor scrapes and target coverage.
- **The ultimate goal is application SLOs**, not turning every Grafana panel green.

Exporting metrics and building strong Redis dashboards means assembling an end-to-end evidence chain from **Redis nodes, command performance, memory, replication, and topology** up to **Java clients, APIs, and user experience**—enabling early detection, accurate root-cause isolation, controlled mitigation, and verified recovery.

### References

- [Redis INFO](https://redis.io/docs/latest/commands/info/)
- [Redis latency diagnosis](https://redis.io/docs/latest/operate/oss_and_stack/management/optimization/latency/)
- [Redis SLOWLOG](https://redis.io/docs/latest/commands/slowlog/)
- [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/)
- [Redis exporter, community project](https://github.com/oliver006/redis_exporter)
- [Prometheus configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana dashboards](https://grafana.com/docs/grafana/latest/dashboards/)
