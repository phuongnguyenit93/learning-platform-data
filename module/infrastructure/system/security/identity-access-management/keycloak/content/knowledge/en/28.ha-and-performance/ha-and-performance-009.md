# Load-Based Thread, Connection, and Memory Limits

## Objectives and Scope

When latency rises, the instinctive fix is often to raise thread counts, database pool sizes, and memory. If the bottleneck sits in CPU, a slow database, or a slow IdP, those changes may only allow more requests to wait together and worsen the outage.

This lesson is part of the **HA and Performance** chapter, helping you:

- Describe load by operation type, arrival rate, concurrency, and latency.
- Balance HTTP workers, queues, and connection pools.
- Budget connections cluster-wide, including autoscaling and rolling updates.
- Choose memory limits from measured data and burst/failover headroom.
- Distinguish increasing capacity from overload protection.
- Verify changes through throughput, latency, errors, and recovery.

The content treats Keycloak as a centralized identity platform for portals, APIs, and machine tasks. Keycloak parameters and general resource models are presented independently of language/framework; the lesson does not cover language-specific runtime tuning. Every illustrative figure must be re-measured on your actual release, topology, and load.

## 1. Load Must Be Described Across Multiple Dimensions

### 1.1. Do Not Size From Account Count Alone

One million mostly idle accounts generate a very different load from one thousand clients continuously refreshing. Categorize:

| Operation Type | Notable Resource Factors |
|---|---|
| Password login | Credential verification, CPU, and session data |
| SSO via existing session | State reads and flow-specific response generation |
| Refresh token | High frequency, session data, database, and token updates |
| Client credentials | Client authentication cost, tokens, and connections |
| LDAP/IdP login | Pools and external dependency latency |
| Administration/sync | Queries, writes, object counts, and transactions |
| Cold start/cold cache | Data source load, new connections, and initialization |
| Email/auxiliary actions | External service dependencies and timeouts |

Do not take client credentials results to extrapolate password login capacity. Do not disable or weaken credential protection policies to get prettier benchmarks while still calling it a production configuration.

### 1.2. Input Metrics

Record at least:

```text
Arrival rate per operation type
Mix ratio and payload/data size
Concurrently active clients/realms/users
Bursts and sustained durations
p95/p99 and error rate targets
Database/LDAP/IdP latency
Node/zone loss or cold-start scenarios
```

Separate submitted request rate from actually successful throughput. A load tool receiving many timeouts does not prove the system successfully served each of those requests.

### 1.3. Concurrency Grows as Processing Time Grows

In a simple steady state, use the conceptual relationship:

```text
Average concurrent requests ≈ arrival rate × average residence time
```

For example, 100 requests/second with 0.1 seconds residence time corresponds to roughly 10 concurrent requests. If a slow dependency pushes time to 0.5 seconds, that figure climbs to roughly 50 even with unchanged arrival rate.

This is a model for understanding, not a precise thread-count formula. Not every request holds the same resource types for its entire lifetime.

## 2. Limits Must Be Viewed Together

```mermaid
flowchart LR
    C[Client] --> L[Load balancer / admission]
    L --> Q[Bounded queue]
    Q --> W[HTTP workers]
    W --> P[Database pool]
    P --> D[Database]
    W --> H[Outbound HTTP pool]
    H --> I[IdP / external services]
```

Memory, CPU, sockets, and OS limits surround the entire diagram.

| Limit | What It Controls | What It Does Not Automatically Control |
|---|---|---|
| HTTP worker max | Permitted processing worker concurrency per server mechanism | CPU/DB capacity or per-tenant fair quotas |
| Queue max | Requests allowed to wait at that layer | Password retry attempts per account |
| DB pool max | Database connections for that source/pool | Cluster-wide total across all nodes or DB clients |
| HTTP outbound pool | Connections to external services | True processing capacity of IdP/LDAP/SMTP |
| Memory limit | Workload resource cap per platform | Automatic optimal cache, queue, and concurrency tuning |
| CPU allocation/limit | Processing budget and platform constraints | Eliminating network wait times or database locks |

A change at one layer often shifts load to another. Measure the chain rather than tuning one number in isolation.

## 3. HTTP Workers: Limiting Concurrency

### 3.1. Use Keycloak Options

Keycloak provides `http-pool-max-threads` to limit the corresponding HTTP processing pool. Defaults and CPU-based sizing must be checked against the release/environment. See [Concepts for configuring thread pools](https://www.keycloak.org/high-availability/multi-cluster/concepts-threads) and [All configuration](https://www.keycloak.org/server/all-config).

Do not treat thread count equal to CPU count as a mandatory rule, nor assume raising it to thousands maximizes CPU utilization. Request mixes combine CPU work and I/O waits in varying proportions.

### 3.2. When Might Increasing Help?

Increasing workers may be worth testing if spare CPU and dependency capacity exist and workers are visibly capping throughput under representative load. Verify after increasing:

- Did successful throughput increase?
- Did p95/p99 and timeouts worsen?
- Did requests waiting on DB/outbound pools increase?
- Are CPU throttling, memory, and connection counts approaching limits?

If throughput does not rise while latency and in-flight requests grow, you may merely have moved where requests wait.

### 3.3. When Might Decreasing Be Better?

If the database is at its limit, many workers competing for pools can increase memory usage and contention. Reducing concurrency can keep the system stable, reject/queue at a controlled point, and speed up recovery.

Do not reduce threads merely because the number looks large. Determine whether they are doing useful work, waiting on resources, or stalled on slow dependencies. Thread count alone does not describe efficiency.

## 4. Queues: Prefer Bounded Waiting Over Unbounded Delay

### 4.1. Set Explicit Bounds

`http-max-queued-requests` limits how many requests may wait at Keycloak; exceeding the threshold can return 503 early via load shedding. The thread pool guide describes the goal of avoiding resource exhaustion and late timeouts; see [Keycloak thread pool concepts](https://www.keycloak.org/high-availability/multi-cluster/concepts-threads).

Environment variable example:

```ini
# Test value only, not a universal recommendation.
KC_HTTP_MAX_QUEUED_REQUESTS=64
```

This is not a requests-per-second rate limit and does not allocate quotas per IP/account. Rate limiting and brute-force protection are separate layers.

### 4.2. Queues Only Absorb Finite Bursts

Hypothetical example:

```text
Arrival rate:    300 operations/second
Processing rate: 240 operations/second
Surplus:         60 operations/second
```

If this lasts 10 seconds with no blocking elsewhere, backlog can grow by nearly 600 operations under a simple model. A queue of 64 can absorb barely over one second of surplus starting from empty, and cannot solve sustained under-capacity.

Conversely, a queue too small can reject a brief burst that the system could easily drain moments later. Choose based on latency targets, burst shape, and measured data.

### 4.3. Early Rejection Must Pair with Cooperative Clients

When receiving 503 or 429 from limiting layers, clients need backoff/jitter and finite retry caps. Do not assume every response includes `Retry-After`.

If every client retries immediately, load shedding turns into a traffic loop. Do not infinitely retry credential errors, `invalid_grant`, or operations with indeterminate outcomes as if they were guaranteed unprocessed.

## 5. Database Pools: Cluster-Wide Budgeting

### 5.1. Options to Control

Commonly used options include `db-pool-initial-size`, `db-pool-min-size`, `db-pool-max-size`, and connection lifecycle settings per release. See [Concepts for database connection pools](https://www.keycloak.org/high-availability/multi-cluster/concepts-database-connections).

Fixed-size pools can make resources predictable and avoid some connection creation/teardown overhead under load, when aligned with guidance and environment. It does not mean every system should use the same connection count.

Do not enlarge the pool merely because waiters appear. Waiters can be a symptom of slow DB, locks, cache misses, or too many workers, not just a small pool.

### 5.2. Budget Formula

```text
Connection budget
>= sum of pool max across nodes that can coexist simultaneously
 + jobs/tools/other connections
 + admin and recovery reserve
```

Example:

- Maximum 6 Keycloak nodes.
- Rolling update may add 1 surge node temporarily.
- Pool max 25 per node.
- Other tools/tasks need 20.

```text
(6 + 1) × 25 + 20 = 195 connections
```

If the database can allocate only 160 connections for this entire scope, the plan does not fit even if the initial 3-node config runs fine.

The figure above is a planning upper bound, not an assertion that every pool stays at max. Also account for synchronized reconnects and managed/proxy service limits if applicable.

### 5.3. Threads and Pool Size Need Not Be Equal

An HTTP request may hold a DB connection for only part of its duration, or use the DB differently from another request. Thus there is no universal 1:1 ratio.

However, if many workers routinely wait on a small pool, you have a queuing point to examine. Tune the pair of limits so throughput, latency, and DB load hit targets under realistic mixes.

### 5.4. Metrics and How to Read Them

Database pool metrics documented by Keycloak include:

| Metric | Observation Hint |
|---|---|
| `agroal_active_count` | Connections currently in use inside transactions |
| `agroal_available_count` | Idle connections |
| `agroal_awaiting_count` | Threads waiting to acquire a connection |

See [Database Metrics](https://www.keycloak.org/observability/metrics-for-troubleshooting-database). Metrics must be enabled/collected according to the actual release and tooling.

Read waiters alongside transaction latency, DB CPU/IOPS/locks, and cache hit ratios. Increase pool size only when evidence shows the database has spare capacity and raising it actually improves targets.

## 6. Outbound Pools and Slow Dependencies

### 6.1. Database Connections Are Not the Only Connections

Keycloak may call IdPs, fetch metadata/JWKS, send backchannel requests, and access other services. Outbound HTTP has an overall pool, per-route/host limits, and separate timeouts. The guide [Configuring outgoing HTTP requests](https://www.keycloak.org/server/outgoinghttp) describes options such as `connection-pool-size`, `max-pooled-per-route`, and connection acquisition timeouts.

LDAP, SMTP, or other providers have separate mechanisms; do not assume changing the HTTP pool alters all outbound connections.

### 6.2. Per-Target Limits Protect Both Sides

If an IdP slows down, requests waiting on it grow. A very large total pool can let that dependency consume disproportionate sockets and resources. Per-route limits help contain one source, yet still require testing to see if queues shift elsewhere.

The goal is not opening the most connections. The goal is enough concurrency for valid throughput without exceeding the target service's capacity or dragging down everything else.

### 6.3. Timeouts and Connection Lifecycle

Distinguish:

- Time waiting to acquire a connection from the pool.
- DNS/TCP/TLS/connection establishment time.
- Time waiting for data or protocol operations.
- Idle lifetime and maximum lifetime of pooled connections.
- Total request and retry budget.

A short proxy timeout does not automatically halt work already started on the server. An unsuitable connection lifecycle can trigger TLS/reconnect spikes or keep stale sockets after failover.

Do not disable TLS verification to save connection cost. If handshakes are significant, evaluate connection reuse and client behavior while preserving security requirements.

## 7. Memory: Account for State, Requests, and Headroom

### 7.1. Items to Include in the Checklist

```text
Baseline overhead of process and libraries
User/realm/session caches per mode
In-flight authentication flow and action state
In-flight and queued requests
Connections/sockets/buffers/TLS
Threads and background tasks
Spikes during startup, rebalance, import, or failover
Reserve margin for fluctuations
```

These are inventory categories, not strictly independent metrics you can always sum directly. Tools measure RSS, working set, caches, and container memory differently; avoid double-counting overlapping numbers.

Do not inspect only one memory region while ignoring true total workload usage. Memory limits must cover everything inside the constrained scope, including platform overhead.

### 7.2. Large Caches Are a Trade-Off

Enlarging caches can cut database hits when data is reused heavily. Yet it consumes memory and still requires reloading after restarts. If data has low reuse or the wrong cache type is tuned, enlarging brings little benefit.

Measure:

- Per-entry size and entry counts by data type.
- Hit ratio, evictions, and DB impact.
- Peak memory across varied active clients/users.
- Startup/cold cache behavior and warm-up time.

The guide [Concepts for sizing CPU and memory resources](https://www.keycloak.org/high-availability/single-cluster/concepts-memory-and-cpu-sizing) offers a starting point with specific test assumptions. Use it to form hypotheses, then run your system's actual load.

### 7.3. Queues and Input Payloads Also Consume Memory

Equal request counts can consume different memory when payloads, attribute counts, or token sizes differ. Bound payloads and profile data to actual needs; avoid stuffing large objects into user attributes out of convenience.

Bounded queues cap one source of memory growth, yet do not bound every active cache or flow. Conversely, a tight memory limit can get the process terminated before queue caps can provide protection.

### 7.4. Platform Requests and Limits

In Kubernetes, resource requests guide scheduling/allocation, whereas limits enforce separate CPU and memory constraints. CPU can be throttled; exceeding memory can trigger out-of-memory handling/workload termination. See [Kubernetes: Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

Do not set low requests just to pack more pods onto nodes and assume pods will always get enough CPU under system-wide peak load. Nor set memory limits tightly against idle usage.

On VMs or bare-metal servers, verify actual resources, service/cgroup limits if present, and contention from co-located processes.

## 8. CPU, OS, and Real Connection Limits

### 8.1. CPU Is Part of Serving Capacity

Password logins, TLS handshakes, token signing, and protocol handling have different costs. Size CPU from measured mixes rather than applying one requests/CPU ratio to all traffic.

Moderate average CPU does not rule out brief throttling, single bottlenecks, or dependency waits. Read latency, throughput, load distribution, and wait states together.

### 8.2. Sockets and File Descriptors

Actual total connections go beyond the DB pool. There are inbound keep-alive, outbound HTTP, LDAP, SMTP, cluster, metrics, and admin tools.

Verify file descriptor/socket limits, connection/NAT tables, and ephemeral port ranges suited to the OS/infrastructure. A socket exhaustion error can look like a service timeout even when the DB pool is not full.

Do not crank every OS limit up blindly while ignoring resource protection goals. Keep adequate headroom, observability, and sensible application caps.

### 8.3. Scale-Out Is Not Free

Adding nodes raises aggregate memory/CPU and can raise database connections, cache traffic, and warm-up cost. If the DB is the bottleneck, scaling out Keycloak can make matters worse.

Autoscaling needs caps tied to dependency budgets. New nodes must boot, fetch secrets/config, and warm up before contributing full capacity. Do not use autoscaling as a substitute for headroom when failover needs an instant response.

## 9. A Balanced Experimental Configuration Set

Example configuration snippet to start a controlled experiment:

```ini
# Illustrative data; must be measured before production use.
KC_HTTP_POOL_MAX_THREADS=32
KC_HTTP_MAX_QUEUED_REQUESTS=64

KC_DB_POOL_INITIAL_SIZE=16
KC_DB_POOL_MIN_SIZE=16
KC_DB_POOL_MAX_SIZE=16
```

These numbers do not claim 32 threads are optimal or a pool of 16 suffices for all loads. They illustrate locking limits together so budgets can be calculated.

Memory/CPU are allocated at the platform layer based on release/topology and measurements. Record artifact, effective config sources, and replica count; an old CLI flag can override the environment settings under review.

When testing raising workers from 32 to 48, hold other factors steady enough to isolate the effect. If DB waiters rise and throughput stays flat, do not keep raising it merely because higher numbers are configurable.

## 10. Hypothesis-Driven Tuning Process

### Step 1: Lock Targets and Baseline

Set successful throughput, p95/p99 latency, error rate, and recovery time. Record version, topology, credential policies, dataset, warm/cold state, and resources.

### Step 2: Collect Signals Simultaneously

| Group | Signals to Inspect |
|---|---|
| HTTP | Throughput, latency, 503/429/timeouts, active/queued requests per metric support |
| CPU | Utilization and platform throttling/pressure |
| Memory | Total usage, peaks, OOM/restarts, and trends over time |
| Database | Active/available/waiters, transaction/commit latency, locks, CPU/IOPS |
| Outbound | Active/waiting connections, timeouts per target, and dependency latency |
| Cache/state | Hits/evictions, entry counts, and cold-start load |
| Platform | Sockets/file descriptors, network, restart history, and load distribution |

Monitor individual nodes as well as cluster totals. One node receiving skewed load can overload even when the cluster average looks low.

### Step 3: Identify the Bottleneck

Example hypotheses:

- CPU-bound and password logins dominate load: try allocating appropriate compute while keeping authentication policy intact.
- DB waiters high and DB itself saturated: inspect SQL/cache/concurrency rather than blindly enlarging the pool.
- Workers capped while dependencies have spare capacity: test controlled worker increase.
- Memory climbs with queues during slow IdP: bound queues/concurrency/timeouts and address the dependency.
- Cold starts spike DB: inspect headroom, rollout pacing, and caching, not just steady state.

### Step 4: Change One Reasoned Group

Change only parameters serving the hypothesis, recording revision and rollback criteria. Some settings must move together to preserve budgets, but document that relationship explicitly.

### Step 5: Test Load Phases

Include ramp, steady state, burst, soak long enough for risks, cold cache, and designed single-node loss. Open-arrival load reveals queuing when arrival rates do not slow with responses; closed-loop load must be interpreted carefully so falling throughput is not mistaken for healthy stability.

Do not let the load generator, network, or test data become an invisible bottleneck. Record planned, sent, succeeded, and rejected requests.

### Step 6: Compare and Decide

A change is accepted when it improves targets within defined scope rather than moving just one metric. Higher throughput with degraded p99, post-burst OOM, or failed node loss tolerance may fail acceptance.

Keep reproducible evidence and a re-evaluation schedule whenever releases, credential policies, client counts, or topologies change.

## 11. HA Headroom and Recoverability

### 11.1. Size for Surviving Nodes

Three nodes serving cleanly in normal state do not prove two nodes handle the same load after one fails. Check CPU, memory, DB budgets, and queues under surviving capacity.

Also include rolling updates, surge nodes, rebalancing, and cold caches. Transitional states can consume more connections than steady state even without added serving capacity.

### 11.2. Do Not Let Health Checks Trigger Cascades

Some readiness checks can be affected by a busy database or resource pressure. If multiple nodes flip unready when a shared dependency slows down, remaining traffic piles onto even fewer nodes.

Design probes, thresholds, and load shedding per architecture. Do not restart all nodes simultaneously just because a shared datastore is slow; isolate the fault at the right layer and keep recovery controlled.

### 11.3. Test Post-Burst Recovery

Measure how long queues take to drain, connections to stabilize, and latency to return to target after load subsides. A system might survive a brief spike yet take minutes to recover due to retries or lingering work.

Good resource limits ensure overloads stay bounded and have a path back to health, rather than merely delaying failure.

## 12. Scenario Exercise

A cluster has 3 nodes, each with a max DB pool of 50. The database allocates 220 connections for this scope. HPA can scale up to 5 nodes, and a rolling update adds 1 extra node. To fix latency, the team raises HTTP workers very high and sets the queue to thousands of requests.

After the change:

- DB active connections sit near max and waiters climb.
- DB CPU saturates while CPU on some Keycloak nodes stays low.
- Memory climbs sharply during slow LDAP periods.
- 503s drop, yet client timeouts rise.

**Task:** explain the symptoms and propose a remediation plan.

**Analysis approach:**

1. Worst-case DB budget is `6 × 50 = 300` before tools/reserve, exceeding 220. Adjust max nodes/pool limits or the DB budget based on measured needs.
2. Adding workers piles more tasks onto DB waits without adding DB processing capacity. Inspect concurrency, queries/caching, and datastore latency.
3. Slow LDAP holds requests and resources long; huge queues inflate memory. Bound pools/timeouts/concurrency for that exact dependency.
4. Fewer 503s alongside rising timeouts indicate early failures converted into late failures, not better service.
5. Restore a clearly budgeted limit set, re-test one hypothesis at a time, and measure bursts/recovery/failover.
6. Preserve TLS, MFA, and credential policies; never use weakened security as a tuning technique.

Capacity record template:

```text
Release, topology, and artifact:
Load mix, bursts, and SLO targets:
Per-node CPU/memory and platform limits:
HTTP worker max and queue max:
DB pool and cluster-wide/max-replicas/surge budget:
Outbound pools/timeouts per dependency:
Cache/state and cold-start peaks:
OS/sockets/file descriptors:
Steady/burst/soak/failover/recovery results:
Identified bottlenecks and accepted changes:
Owner, rollback, and re-evaluation triggers:
```

Proper limits are not the highest numbers configurable. They are a coordinated budget enabling Keycloak to serve valid load within targets, reject overload at controlled boundaries, and recover while keeping all security checks intact.