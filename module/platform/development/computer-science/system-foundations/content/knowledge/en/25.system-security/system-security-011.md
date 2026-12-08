# Resource Limits, Denial-of-Service Attacks, and Blast Radius Isolation

A service can handle thousands of requests per second under normal load yet still stop serving simply because one critical resource runs out. A small number of CPU-heavy requests, an unbounded queue, too many idle connections, or a process creating too many files can all degrade a service. Attackers can exploit these weaknesses to prevent legitimate users from reaching the system. This class of problems is commonly known as a *Denial of Service (DoS)* attack.

This lesson belongs to the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, where learners connect operating system, networking, process, memory, and distributed-system mechanisms to explain performance, synchronization, and reliability. We will examine which resources need protection, how to set limits and control load, and isolation techniques so a failing component does not bring down the entire system.

After this lesson, learners will be able to:

- Identify exhaustible resources and explain how exhaustion degrades availability.
- Distinguish DoS, DDoS, overload from legitimate demand, and cascading failures across services.
- Choose appropriate limits for request rate, concurrency, queues, processing time, and data size.
- Explain the roles of quotas, rate limiting, backpressure, load shedding, and circuit breakers.
- Describe how processes, containers, cgroups, worker pools, and bulkheads limit blast radius.
- Build workflows to observe, test, and tune limits against real workloads.

## 1. Resources Are Finite

Every program runs in an environment with finite resources. No matter how much CPU, RAM, and bandwidth a server has, each resource still has physical limits, configured limits, or limits imposed by the OS and platform.

Resources that commonly need control include:

| Resource | How It Can Be Over-Consumed | Common Consequences |
|---|---|---|
| CPU | Expensive computation requests, loops, large data processing, or excessive concurrent tasks. | Latency spikes, long CPU runqueues, starvation of other processes. |
| Memory | Large requests, retained objects, unbounded buffers, or memory leaks. | Memory pressure, paging, OOM killer, or process termination. |
| Connections and sockets | Opening too many connections, holding idle connections, or failing to close resources promptly. | Exhausted file descriptors, state tables, or connection pools. |
| Processes and threads | Spawning too many processes/threads or tasks. | Stack memory overhead, scheduler overload, hitting PID/task limits. |
| Disk and I/O | Excessive logging, large file creation, random reads/writes, or growing I/O queues. | Out of disk space, higher latency, other services unable to write data. |
| Bandwidth and packet processing | High ingress traffic volume or high rates of small packets. | Link congestion, high network-stack overhead, packet drops. |
| Queues and buffers | Accepting work faster than processing capacity over sustained periods. | Growing memory usage, long wait times, and cascading timeouts. |
| Downstream dependencies | Exhausted DB connections, external service workers, API quotas, or distributed locks. | One slow dependency can pin resources across multiple upstream tiers. |

A single request does not necessarily consume resources in just one place. It can hold a socket, occupy a worker, wait on a database, retain memory for intermediate results, and emit extra logs. Examine the full request path rather than measuring CPU or RAM on a single process alone.

### Utilization, Capacity, and Saturation

**Utilization** measures how much capacity is currently used. **Capacity** is the amount of work a system can process per unit time at an acceptable quality level. **Saturation** occurs when demand approaches or exceeds capacity over a period, forcing work to queue, fail, or time out.

For example, one worker processes an average of 20 requests per second. With 10 workers, theoretical capacity is roughly 200 requests per second, though real capacity also depends on I/O wait, request-size distribution, lock contention, and overhead. When arrival rate exceeds service rate, queues grow. If a queue is unbounded, memory grows until the process or host becomes unstable.

A well-designed system bounds both intake rate and queued work waiting to be processed.

## 2. Denial-of-Service Attacks (DoS and DDoS)

**DoS** is an act that degrades or blocks legitimate users from accessing a service by exhausting resources, exploiting protocol weaknesses, or forcing the system to perform abnormal work. A DoS can originate from one or a few sources.

**DDoS** (*Distributed Denial of Service*) is a DoS launched from many distributed devices or sources. Traffic can arrive from many addresses and regions, making blocking a single IP address ineffective. Traffic sources may also be spoofed in certain network attacks.

Not every overload incident is an attack. A user surge, a marketing campaign, a buggy client retry loop, or an abnormal internal job can create similar symptoms. Defenses should rely on limits and resilience, using observability signals to distinguish legitimate demand from suspicious behavior.

### Common DoS Categories

| Category | Pressured Resource or Mechanism | Typical Defense Direction |
|---|---|---|
| Volumetric | Bandwidth and packet-processing capacity at the edge. | Filter and absorb traffic at the ISP, CDN, or DDoS mitigation service; network-layer limits. |
| Protocol/state exhaustion | Connection state tables, backlogs, sockets, or protocol state. | Tune backlog sizes, timeouts, connection caps, TCP protections, and edge filtering. |
| Application-layer exhaustion | CPU, memory, workers, or dependencies via expensive app requests. | Early auth, size limits, quotas, rate limits, concurrency caps, and timeouts. |
| Slow request / slow client | Workers, sockets, and buffers held open by slow exchanges. | Read/write timeouts, total request duration limits, header/body and connection caps. |
| Algorithmic complexity | CPU or memory spikes on adversarially structured input. | Control complexity, cap size/depth, use algorithms with tight bounds, and test edge inputs. |
| Retry amplification | Load surges when many clients or services retry simultaneously. | Deadlines, backoff, jitter, retry budgets, and circuit breakers. |

An application-layer example is a report-generation endpoint. A valid request might query multiple tables, sort large datasets, and write temporary files. Without caps on query time ranges, output sizes, and concurrent jobs, a few requests can exhaust workers and I/O. Resource limits must therefore match the actual cost of each operation type.

### From Local Overload to Cascading Failure

A service usually depends on multiple components. If a database slows down, API workers hold connections and memory longer. Request queues grow, clients time out and retry. Retry traffic loads the database further, lengthening wait times and affecting other services too.

```text
Database slows down
     |
     v
API holds workers and connections longer
     |
     v
Request queue grows / timeouts
     |
     v
Clients and services retry in unison
     |
     v
Database load increases further
     |
     +--------> Outage cascades across multiple services
```

This is a *cascading failure*. Resource limits and blast-radius isolation prevent a localized issue from turning into a system-wide outage.

## 3. Resource Limits Across Multiple Layers

No single set of limits fits every situation. Systems generally need layered controls from the network through the application and operating system.

### Input Limits

Enforcing limits right at the intake boundary drops unprocessable work before it consumes significant resources:

- Cap request, header, body, upload file sizes, and list item counts.
- Cap JSON/XML nesting depth, decompressed size, query page counts, or date ranges.
- Authenticate and check authorization before expensive operations.
- Reject unsupported content types, formats, or parameters.
- Cap requests per connection and client read durations.

Limits must be checked before allocating large memory blocks or running expensive queries. For instance, checking file size after reading the entire file into RAM is too late.

### Rate Limits, Quotas, and Concurrency Limits

These three mechanisms address different dimensions:

| Mechanism | What It Controls | Example |
|---|---|---|
| Rate limit | Request rate over a time window. | At most 60 API calls per minute per API key. |
| Quota | Total resource consumption allowed in a period. | One tenant may process up to 10,000 jobs or 50 GB per day. |
| Concurrency limit | Number of active tasks running simultaneously. | Each tenant may have at most 5 active report-generation jobs. |

A client can stay below a rate limit while still holding many long-running requests open at once. Conversely, a concurrency limit can keep active tasks low while still letting a client fire too many short requests sequentially. Systems therefore often combine all three.

### Token Bucket

Token bucket is a common rate-limiting algorithm. A bucket has maximum capacity `B` tokens and refills at rate `r` tokens per second. Each request consumes tokens proportional to its cost. If the bucket lacks sufficient tokens, the request is delayed or rejected per policy.

The token count at a new timestamp is roughly calculated as:

\[
tokens_{new} = \min(B,\ tokens_{old} + r \times \Delta t)
\]

where `Δt` is elapsed time since the last update. If `tokens_new` covers the request cost, tokens are deducted and the request proceeds. Otherwise, the system returns a rate-limit response, often with a suggested wait time if the protocol supports it.

For example, a bucket with capacity 20 tokens refilling at 2 tokens per second allows a short burst of up to 20 requests when full, then sustains an average of around 2 requests per second. Burst allowance absorbs brief spikes without permitting sustained high load.

Token buckets can be scoped at multiple levels:

- Per IP address or CIDR range at the edge.
- Per account, API key, or tenant at the application layer.
- Per endpoint or operation group with differing costs.
- System-wide to protect a shared dependency.

IP-based limiting can affect legitimate users sharing NAT or proxies. Account-based limiting is more accurate, though authentication itself consumes resources. Real systems often combine multiple limit keys and apply dedicated protections to unauthenticated traffic.

### Fixed Windows and Sliding Windows

A simple approach counts requests per fixed time window, such as 100 requests per minute. While easy to implement, it can permit bursts across window boundaries: a client sends nearly its full quota at the end of a minute and immediately sends another full quota as the next minute begins.

Sliding windows count requests over the most recent rolling interval, smoothing enforcement at the cost of storing or aggregating extra state. Token buckets control average rate and burst size via two explicit parameters. Choice depends on fairness needs, accuracy, state storage cost, and coordination across multiple instances.

## 4. Limiting Time, Concurrency, and Queues

Capping requests per second is not enough to protect a service with slow operations. A single request can pin a worker and connection for minutes, exhausting resources even at low arrival rates.

### Timeouts and Deadlines

A **timeout** caps how long a single operation may wait, such as reading from a socket or waiting on a database query. A **deadline** specifies the latest time by which the entire request still has value. Deadlines should propagate down dependency tiers so downstream layers do not keep working after the client has already timed out.

For example, an API with a 2-second deadline may allocate up to 300 ms for authentication, 1 second for database queries, and the remainder for processing/packaging the response. Specific budgets should be measured; never let each downstream dependency configure a timeout longer than the parent request's deadline.

Timeouts that are too long hold resources idle while waiting. Timeouts that are too short drop legitimate work during minor network or dependency jitter. Use latency distributions, tail percentiles, and recovery times to choose values.

### Concurrency Limits

Semaphores or concurrency counters cap active tasks. Once at capacity, the system can reject new requests, wait briefly, or place them into a bounded queue.

For instance, a report service allows at most 8 concurrent tasks. This prevents multiple large reports from exhausting CPU, RAM, and DB connections together. A separate per-tenant limit also prevents one customer from occupying all 8 system slots.

### Queues Must Be Bounded

Unbounded queues only delay when overload appears. If arrival rate `λ` exceeds processing rate `μ` over an interval, queued items grow. When each queued item retains an average of `s` bytes of state, a queue of depth `Q` consumes roughly `Q × s` bytes, excluding auxiliary resources.

A bounded queue enables backpressure:

```text
Client
  |
  v
Quota / rate limit check
  |
  v
Admission control
  |
  +---- Capacity available ----> Bounded queue ----> Worker pool
  |
  +---- Full ------------------> Reject / return retry-later
```

**Backpressure** signals that a downstream component cannot accept more work at the current rate. That signal can prompt upstream components to slow down, pause reading, reduce in-flight requests, or return retryable errors.

When a queue is full, define an explicit policy: fail fast, shed low-priority work, or wait briefly within bounds. Never buffer overflow into another unbounded queue, as that only moves resource exhaustion elsewhere.

### Load Shedding and Prioritization

**Load shedding** intentionally rejects or drops lower-value work under overload to preserve critical work. For example, a service may drop large report exports or analytics queries while continuing to serve logins and core transactions.

Priority policies must avoid permanently starving low-priority tasks. Reserve a portion of capacity for background work, assign separate per-class limits, or use controlled priority queues.

## 5. Isolating Impact with Bulkheads

A **bulkhead** partitions a system into relatively independent resource pools so failure or overload in one region does not spread to others. The name comes from ship compartments: one flooded compartment need not sink the entire ship.

In software, bulkheads can separate:

- Worker pools for workloads with differing characteristics.
- Dedicated connection pools per dependency or tenant group.
- Separate queues for interactive versus background jobs.
- CPU, RAM, process, and file-descriptor limits per process or container.
- Dedicated resources for critical tenants or high-priority workloads.

For instance, a service handles two workloads: fast record lookups and slow report exports. If both share one worker pool, heavy report jobs can occupy all workers and stall lookups. Splitting into two pools with separate concurrency caps contains the report workload's impact.

```text
                    API Gateway
                         |
                 Admission control
                   /          \
                  /            \
       Interactive queue     Report queue
                 |                  |
          Worker pool A       Worker pool B
                 |                  |
          Small DB pool       Capped DB pool
                 |                  |
         Records service     Report service
```

Bulkheads carry a tradeoff: one pool can sit idle while another is full. Balance isolation against shared utilization. Dedicate baseline capacity per group while optionally keeping a bounded shared pool to absorb bursts.

### Circuit Breakers

A **circuit breaker** protects a service from repeatedly calling a failing or overly slow dependency. It typically has three states:

- **Closed:** allows calls through and tracks errors/timeouts.
- **Open:** temporarily short-circuits calls to the dependency once error thresholds are crossed, failing fast or serving fallbacks.
- **Half-open:** after a cooldown, lets a few probe calls through to check whether the dependency has recovered.

Circuit breakers prevent pinning workers and connections on calls doomed to fail. They do not directly cap every resource and do not replace timeouts; they are one piece of cascading-failure defense.

## 6. Limits at the Operating System and Container Levels

Operating systems provide mechanisms to cap resources a process or process group can use. These caps protect hosts when an application consumes too much.

### Per-Process Limits

On Unix-like systems, `setrlimit` and shell limits such as `ulimit` control process resources. Common limits include:

| Limit | Purpose |
|---|---|
| `RLIMIT_NOFILE` | Maximum number of file descriptors a process can open. |
| `RLIMIT_NPROC` | Maximum number of processes or tasks per OS implementation and user scope. |
| `RLIMIT_CPU` | Maximum CPU time consumed by a process. |
| `RLIMIT_FSIZE` | Maximum file size a process can create or extend. |
| `RLIMIT_AS` | Maximum virtual address space of a process on supporting platforms. |

For example, `ulimit -n` displays or sets file-descriptor limits in a shell using that shell's syntax. Process limits can be inherited by child processes. Exact settings must be verified on the deployment OS.

### Cgroups and Containers

On Linux, cgroups group processes and enforce or track resource limits. In cgroup v2, common controllers include:

- `cpu.max` to cap CPU quota per period.
- `memory.max` to cap memory usage for the cgroup.
- `pids.max` to cap task count in the group.
- `io.max` to cap certain I/O operations per device.

Container runtimes typically pair cgroups with namespaces and other kernel features to create bounded execution environments. For example, a container can cap CPU and RAM so one service cannot starve the host.

Illustrative systemd configuration:

```ini
[Service]
CPUQuota=200%
MemoryMax=1G
TasksMax=256
LimitNOFILE=4096
```

These are illustrative values, not universal recommendations. `CPUQuota=200%` corresponds to roughly two logical CPUs as calculated by systemd; `MemoryMax` sets the memory cap for the service cgroup; `TasksMax` caps tasks; `LimitNOFILE` sets the process file-descriptor limit under resource-limit mechanisms. Hitting `MemoryMax` can trigger cgroup OOM handling and kill processes. Applications therefore need headroom, monitoring, and recovery rather than relying on hard caps as the sole throttling mechanism.

Containers bound and package resources, yet do not automatically form a complete security boundary. Containers on the same host share a kernel; configure permissions, capabilities, namespaces, seccomp, filesystems, and networking properly. Virtual machines typically offer stronger kernel separation, yet still require resource limits at the hypervisor and orchestration layers.

## 7. Fairness Across Users and Tenants

In *multi-tenant* services, global limits protect servers yet do not guarantee fair resource allocation. One heavy tenant can consume the shared budget before other tenants are served.

Common allocation controls:

- **Per-user/per-key limit:** cap per account or API key so one identity cannot monopolize capacity.
- **Per-tenant quota:** reserve separate resource budgets per customer or organization.
- **Global limit:** cap overall consumption to protect shared services and dependencies.
- **Priority classes:** distinguish critical, interactive, background, and deferrable work.
- **Reserved capacity:** hold capacity aside for essential operations or recovery tasks.

For example, a system with a global cap of 500 concurrent jobs may cap each tenant at 50 jobs while keeping a slice of slots reserved for operational tasks. Numbers should reflect tenant counts, load distributions, and service objectives.

IP-based limits can unfairly impact users behind shared NAT, corporate networks, or proxies. Account-based limits are more precise, yet authentication has cost; login endpoints need dedicated protection against unauthenticated floods. Distributed quota counters must account for consistency, propagation delay, and fallback behavior when state stores fail.

## 8. Observing and Detecting Resource Exhaustion

To tune limits properly, observe both utilization and saturation signals. Watching average CPU alone can miss a full worker pool or a slow dependency.

Useful indicators include:

| Metric | What to Look For |
|---|---|
| CPU usage and CPU throttling | Are processes hitting quotas or facing CPU contention? |
| Memory usage, RSS, and OOM events | Is memory growing from load, caches, leaks, or hitting cgroup caps? |
| File descriptor and socket counts | Are counts approaching `RLIMIT_NOFILE` or holding stale connections? |
| Queue depth and queue wait time | Is pending work growing steadily or breaching deadlines? |
| Active workers and pool saturation | Are worker or connection pools fully occupied? |
| Request rate and rejection rate | How are ingress rate, drop rate, and per-tenant distribution shifting? |
| Latency percentiles | Are P95/P99 rising even when average latency looks steady? |
| Retry rate and circuit breaker state | Is the system amplifying failures through retries? |
| Disk usage and I/O latency | Are logs, temp files, or writes exhausting space or I/O? |

Track metrics by service, endpoint, and tenant at appropriate granularity. Avoid labeling metrics with unbounded cardinality values such as request IDs or arbitrary client strings; doing so can exhaust memory inside the monitoring system itself.

Logs also need size and write-rate limits. Under attack, logging a full record for every rejected request can create a new disk or CPU exhaustion vector. Use sampling, aggregated counters, and representative event retention.

## 9. Design and Incident Response Workflow

When designing a new endpoint or service, follow this sequence:

1. **Inventory resources on the request path.** Include sockets, workers, memory, queues, databases, disk, and downstream dependencies.
2. **Estimate cost per request type.** Measure CPU, RAM, processing time, query counts, and data volume under normal and peak load.
3. **Set input limits.** Cap size, depth, item count, read duration, and query cost.
4. **Set rate and volume limits.** Apply rate limits, quotas, and concurrency caps per user, tenant, and globally.
5. **Bound waiting.** Configure deadlines, bounded queues, timeouts, and backpressure policies.
6. **Isolate workload groups.** Separate pools, queues, processes, or containers as needed to bound blast radius.
7. **Design graceful degradation.** Decide which tasks can be rejected, deferred, or served via fallbacks under overload.
8. **Observe and test.** Measure latency, rejection rates, utilization, errors, and recovery when a dependency slows or a resource hits thresholds.

During an active DoS or severe overload incident:

- Protect the control plane and operator access so teams can still observe, configure, and recover services.
- Apply filtering, rate limiting, or traffic absorption at the appropriate layer; volumetric floods usually require network provider or DDoS-mitigation support.
- Shed or reject non-essential work, tighten concurrency caps, and halt uncontrolled retries.
- Isolate offending tenants, endpoints, or failing dependencies where possible.
- Preserve aggregated metrics and logs sufficient for analysis without adding heavy logging load.
- Once stable, identify the first resource that saturated and tune limits, capacity, or architecture based on evidence.

Never reflexively raise every limit when requests start getting rejected. Raising a cap can push the bottleneck from one pool into RAM, the database, or another dependency. Before raising limits, verify which resources have headroom and whether downstream systems have sufficient capacity.

## 10. Comprehensive Example: Protecting a Report-Generation Service

An API lets users request reports generated from transaction data. One request may read many records, spend CPU aggregating, and produce an output file. Without controls, a single tenant could submit many huge requests and exhaust workers and database connections.

A layered defensive design can include:

| Layer | Controls |
|---|---|
| Gateway | Authentication, request body cap, and per-API-key rate limit. |
| Admission control | Per-tenant and global caps on concurrent active reports. |
| Queue | Bounded queue with explicit deadlines and priorities. |
| Worker pool | Dedicated report worker pool with capped CPU/RAM and worker count. |
| Database | Dedicated bounded connection pool, query timeouts, and data-range limits. |
| Storage | File size limits, retention limits, and concurrent write caps. |
| Observability | Monitor queue depth, queue wait, P95/P99, active reports per tenant, and dependency errors. |

When the queue is full, the API can return a response indicating the service is temporarily unable to accept more tasks, with a retry-after estimate if calculable. Clients should apply backoff and jitter. Core transaction endpoints using separate pools and budgets can keep operating even while report generation is overloaded.

The key point is aligning limits with actual resource costs and boundaries. Limiting only API call counts may fail when a single call can generate either a tiny or massive report; also limit data range, processing duration, concurrency, and output size.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Just adding more CPU or RAM solves DoS." | Higher capacity only delays overload; input limits, filtering, and load control remain necessary. |
| "Rate limits equal resource limits." | Rate limits control frequency; one request can still consume huge CPU, RAM, or time. |
| "Longer queues are better so users aren't rejected." | Long queues grow memory and wait time; tasks may miss deadlines before ever running. |
| "Containers automatically block all cross-app impact." | Set cgroup limits and security config properly; containers still share the host kernel and some resources. |
| "Circuit breakers replace timeouts." | Timeouts bound individual operation waits; circuit breakers stop repeatedly calling a failing dependency. |
| "Blocking one IP stops DDoS." | DDoS uses distributed sources; layered controls and network-level mitigation may be needed. |
| "Passing a heartbeat or health check means the service can handle load." | A component may be alive yet saturated or unable to accept new requests. |
| "Rejecting requests is always a system failure." | Controlled rejection protects the service and keeps capacity available for critical work. |

## 12. Self-Check

**Question 1.** Why can an unbounded queue bring down a service even while workers are still processing requests?

**Hint:** If arrival rate exceeds service rate, queued items grow. Each queued item holds memory and state, exhausting memory and pushing wait times past deadlines.

**Question 2.** How do rate limits, quotas, and concurrency limits differ?

**Hint:** Rate limits bound request speed over time; quotas bound total usage over a period; concurrency limits bound simultaneous active tasks.

**Question 3.** Why does a token bucket allow short bursts while capping average rate?

**Hint:** The bucket accumulates tokens up to capacity `B` during quiet periods. A burst spends accumulated tokens, yet tokens refill only at rate `r`.

**Question 4.** A reporting service shares a worker pool with a transaction API. What can happen when many large reports arrive?

**Hint:** Reports can occupy all workers and connections, stalling transaction API calls. Separating pools and capping resources creates a bulkhead to isolate impact.

**Question 5.** Why isn't raising `MemoryMax` or a container's RAM limit always the right fix?

**Hint:** Raising limits can let the app keep consuming host or downstream resources. Find root causes, bound inputs, and ensure headroom at other tiers.

**Question 6.** When a database slows down, why can retries without backoff worsen the outage?

**Hint:** Many clients keep resending simultaneously, adding DB load and holding more upstream workers/connections. Backoff, jitter, and circuit breakers curb amplification.

## Conclusion

DoS exploits the finite resources and service capacity of a system. Rate limits, quotas, concurrency caps, timeouts, and bounded queues control how much work enters and how long resources are held. Backpressure and load shedding let systems shed excess load intentionally; bulkheads, circuit breakers, and OS-level limits contain failures. Protecting availability requires combining these control layers with continuous observability, cross-tenant fairness, and testing under abnormal load.
