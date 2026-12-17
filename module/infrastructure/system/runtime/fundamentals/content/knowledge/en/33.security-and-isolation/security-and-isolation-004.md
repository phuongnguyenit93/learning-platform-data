# Resource Limits as a Control Layer for Code Impact

Program code can consume CPU, memory, processes, threads, file descriptors, storage space, I/O, and network connections. A bug or an abnormal input can cause consumption to spike rapidly. Without limits, a single request can hold a worker too long, a single tenant can exhaust a connection pool, or a buggy process can exhaust the resources of an entire server.

**Resource limits** are a control layer that bounds the impact an operation, process, tenant, or workload can create. They reduce the risk of intentional or accidental resource exhaustion, narrow the scope of incidents, and help the system preserve the rest of its services. Limits do not replace authentication, authorization, or sandboxing; they add another barrier to protect availability and reduce blast radius.

This lesson belongs to the **Security and Isolation** chapter of **RUNTIME_FUNDAMENTALS**. Here, runtime refers to the runtime of programs and software in general, not tied to any single programming language. The principles apply to servers, workers, plugins, background jobs, processes, containers, VMs, and multi-tenant services; specific enforcement mechanisms depend on the operating system and deployment platform.

## 1. Why Are Resource Limits a Security Control?

A program can only continue serving requests when sufficient resources remain to process work. If an actor can make the system exhaust CPU, RAM, file descriptors, or connections, other users can also lose access to the service.

Common scenarios:

- A request contains large data causing the parser to hold excessive memory.
- A high-complexity algorithm is triggered by deliberately chosen input.
- A client opens many connections while sending data very slowly.
- A job spawns too many processes or threads.
- A task generates unbounded temporary files or logs.
- A tenant sends a burst of requests exhausting shared workers and pools.
- An untrusted plugin or code snippet enters an infinite loop.
- A slow dependency causes queues and connections to be held for too long.

These situations may stem from operational mistakes, bugs, or attacks. In all three cases, resource limits let the system bound consumption rather than allowing one workload to affect the rest unboundedly.

### 1.1. Availability Is Part of Security

Access control protects confidentiality and integrity by deciding who can read or modify data. Resource limits support availability by bounding how much resource a workload can hold or consume.

For example, an authenticated user can still send thousands of syntactically valid requests. Authentication answers "who is calling"; quotas and rate limits help answer "how many resources is that caller allowed to consume."

### 1.2. Limits Reduce Blast Radius

If a stuck worker is only permitted a fixed share of CPU, memory, and connections, that worker's failure is less likely to exhaust all resources of the service. A container with a memory limit can be terminated without necessarily costing the host all its RAM.

The goal is to bound the scope of impact, not to prove that failures cannot occur.

## 2. Threat Model: Who or What Can Over-Consume?

Before setting limits, identify which resources need protection and which workloads may create pressure.

Sources of over-consumption can include:

- External users sending abnormal requests or payloads.
- Legitimate tenants experiencing large traffic bursts.
- Faulty clients retrying continuously or failing to close connections.
- Third-party plugins, extensions, or scripts.
- Internal jobs with bugs, infinite loops, or memory leaks.
- Slow dependencies causing queues and connections to be held too long.
- A misconfigured component.
- Multiple legitimate workloads hitting peak load simultaneously.

### 2.1. Untrusted Input

Untrusted input is not only malicious content. Size, structure, and element count can also drive up cost:

- Files with a very large number of entries.
- Compressed data that expands far beyond its transmitted size.
- Deeply nested structures.
- A request asking to process too many records.
- An expression or query whose cost grows rapidly with input size.
- An endless or very slow data stream.

Format validation alone is not enough. The system must bound size, depth, element counts, processing time, and output volume.

### 2.2. Internal Workloads Must Also Be Limited

Do not apply quotas only to external users. A buggy internal job can cause similar consequences. Workers, cron jobs, plugins, migrations, and background tasks also need budgets and timeouts.

## 3. Resource Limits Do Not Replace Authorization and Sandboxing

Controls answer different questions:

| Control | Primary question | Example |
| --- | --- | --- |
| Authentication | Who is performing the operation? | Verify user or service identity |
| Authorization | What is that identity permitted to do? | Allowed only to read one directory |
| Isolation | Which areas is the workload prevented from accessing? | Process/container address space and filesystem boundaries |
| Resource limit | What is the maximum the workload may consume? | CPU quota, memory limit, connection cap |
| Rate limit | What request creation rate is permitted? | 100 requests per minute |
| Concurrency limit | How many operations may run simultaneously? | At most 20 in-flight requests |

A sandbox can prevent code from reading files outside granted areas, yet not prevent it from consuming all CPU inside the sandbox. A CPU quota can limit CPU usage, yet not prevent code from reading data its identity is permitted to read.

Secure designs typically combine controls according to the threat model.

## 4. Limits Across Multiple Scopes

Resource limits can be applied at multiple layers. Each layer protects a different scope:

| Scope | Target | Example controls |
| --- | --- | --- |
| Operation/request | A single execution | Deadline, payload size, maximum result |
| User/tenant | An identity or customer | Request quota, storage quota, concurrent jobs |
| Worker/pool | Work group | Worker count, queue capacity, connection pool |
| Process | A single process | CPU/memory limit, file descriptors, process count |
| Container/job | A grouped workload | CPU, RAM, PID, and I/O quotas |
| VM | A virtual machine environment | vCPU, RAM, disk, and network policies |
| Host | Entire machine | Capacity reserve, kernel limits, and admission policies |
| Cluster | Multiple hosts | Tenant quotas and capacity pools |

Low-level limits protect the platform; application-level limits reject work early with clear messages. Do not rely on a single layer alone.

### 4.1. Effective Limits Are Composite

A request may be simultaneously subject to:

- API payload limit.
- Tenant request quota.
- Service concurrency limit.
- Worker pool capacity.
- Process memory limit.
- Container CPU quota.
- Host capacity.

If a parent layer is out of quota, a child layer cannot increase actual usage merely by raising a local limit.

## 5. Designing a Budget for an Operation

Each operation should have an explicit budget for critical resources:

- Execution time.
- CPU or maximum work units.
- Temporary memory and output size.
- Number of elements or processing steps.
- Number of held connections or handles.
- Volume of data read/written.
- Number of retries.

Budgets should be determined from product goals, valid workloads, and system capacity. A value too low can reject legitimate users; a value too high may offer no protection.

### 5.1. Multi-Dimensional Limits

Limiting time alone is not enough. One request can allocate huge amounts of RAM in a short time; another request can use little RAM while holding a connection for hours.

Similarly, limiting only concurrent request count does not guarantee each request has the same cost.

Combine appropriate dimensions:

| Dimension | Example |
| --- | --- |
| Rate | Requests per second/minute |
| Concurrency | Simultaneously running requests |
| Duration | Deadline or execution timeout |
| Size | Payload, file, message, or response bytes |
| Work | Record count, iterations, query cost, or depth |
| Memory | Buffers, heap, or working set |
| Handles | Sockets, file descriptors, or processes |
| Storage | Capacity and file count |

## 6. CPU Limits and Controlling Computational Cost

CPU is easily over-consumed by non-terminating loops, high-cost algorithms, or excessive worker counts.

Measures:

- CPU quotas or throttling at container/VM/process level per platform.
- Execution time limits for operations.
- Step, record, or processing-depth limits.
- Concurrency and worker-count limits.
- Cooperative cancellation for long-running work.
- Admission control before accepting additional jobs.
- Isolating untrusted workloads into separate processes/containers.

### 6.1. Timeout Is Not a CPU Budget

A timeout limits the wall-clock observation window of an operation. However, one operation may wait on I/O most of the time and use very little CPU; another operation may peg a core continuously.

CPU quotas bound allocated CPU per policy. Execution deadlines bound when an operation must finish. The two mechanisms complement each other.

### 6.2. Bounding Complexity

For operations whose cost depends on input size, set limits on:

- Maximum item count.
- Maximum nesting depth.
- Maximum query complexity or page count.
- Maximum decompressed size.
- Maximum regex/input processing length.
- Maximum iterations or recursion depth.

These limits prevent small inputs from generating excessive work or output.

## 7. Memory Limits and Allocation Control

Memory exhaustion can cause a process to crash, get OOM-killed, or put pressure on the entire host.

Measures:

- Limit request body and file sizes.
- Limit parsed object, record, and element counts.
- Limit buffers, caches, and queues.
- Set memory limits on processes/containers/VMs.
- Use streaming instead of loading entire payloads into RAM where appropriate.
- Limit decompressed size and expansion ratio.
- Release buffers and resources after an operation ends.
- Reserve headroom for runtime, kernel, and recovery.

### 7.1. OS Memory Limits Are the Last Line of Defense

If an application only waits for container OOM-kill, the process can lose all in-flight requests. Application-level budgets help detect and reject payloads before memory pressure spreads.

### 7.2. Bounding Caches and Queues

Caches and queues typically retain data longer than a single operation. Without capacity bounds or eviction policies, they can grow continuously even if each individual request is small.

Queues should bound both item count and total bytes when item sizes vary significantly. Caches should bound size and retention duration according to goals.

## 8. Processes, Threads, PIDs, and File Descriptors

Spawning too many processes or threads consumes kernel metadata, stacks, scheduler capacity, and memory. Opening too many files/sockets can leave a process unable to accept connections or write logs.

Controls may include:

- PID/task limits at the container or user level.
- Thread pools with a maximum size.
- Child process limits per job.
- File descriptor limits.
- Connection pool caps.
- Socket and session limits per tenant.
- Tracking and closing handles when operations complete.

### 8.1. Do Not Spawn a Thread for Every Request

If every request spawns a new thread, a burst can exhaust stack memory and kernel task limits. Bounded worker pools keep thread counts within planned capacity.

### 8.2. File Descriptor Leaks Are Also an Availability Issue

A process can become unable to open new sockets if descriptors remain open after requests finish. Cleanup is needed along every path, including timeouts, exceptions, cancellations, and parse errors.

## 9. Storage, Temporary Files, and Output Limits

An operation can consume storage by creating files, writing logs, exporting reports, or storing temporary data.

Controls:

- Maximum upload size.
- Per-user/tenant storage quotas.
- File count and inode limits.
- Output size limits.
- Temporary file space limits.
- Log rotation and retention.
- Lifecycle-based temporary file cleanup.
- Total archive size limit after extraction.

### 9.1. Output Limits Are as Important as Input Limits

Small inputs can produce large outputs. For example, a query can return too many records, an archive can decompress into large volumes of data, or a report can generate a file exceeding capacity.

Control output size, record count, and generation time. If a limit is exceeded, stop in a cleanable way and report clearly.

### 9.2. Do Not Rely on Periodic Cleanup as the Sole Control

Periodic temporary-file cleanup jobs can be delayed or fail. Quotas must prevent unbounded resource growth before cleanup runs; cleanup is only an additional layer.

## 10. Network, Connections, and Request Rates

Network resources can be exhausted by high connection counts, high request rates, or clients holding sockets without making progress.

Measures:

- Rate limits by identity, tenant, IP, or route.
- Concurrent connection limits.
- Request concurrency limits.
- Read/write timeouts and idle timeouts.
- Maximum header/body sizes.
- Stream or multiplexed-request limits.
- Egress bandwidth or destination policies.
- Retry and downstream fan-out limits.

### 10.1. Rate Limits and Concurrency Limits

A rate limit bounds how many requests start over a time window. A concurrency limit bounds how many requests are processed simultaneously.

For example, an API may allow 60 requests per second while processing at most 20 requests concurrently. When operations slow down, concurrency limits prevent requests holding workers and memory from growing unboundedly.

### 10.2. Slow Clients

A client can open a connection and transmit headers/body very slowly. If the server holds connections, buffers, and workers indefinitely, a small number of clients can occupy substantial resources.

Read deadlines, idle timeouts, header/body size limits, and connection caps help control this scenario.

### 10.3. Limiting Outbound Traffic

An untrusted workload may attempt to open many outbound connections or transmit large amounts of data. Egress policies, destination allowlists, connection caps, and bandwidth quotas can limit its ability to impact internal networks or external services.

## 11. Admission Control and Backpressure

**Admission control** decides whether to accept additional work based on current capacity and policy. **Backpressure** slows down or rejects producers when consumers cannot keep up.

If a system always accepts every request before figuring out how to process it, queues can grow unboundedly and retain excessive memory.

A workflow:

1. Identify caller identity and quota.
2. Check payload/work budget.
3. Check remaining concurrency and capacity.
4. Accept work only if capacity or an appropriate deadline exists.
5. If not accepted, return a retryable error or ask to back off.
6. Do not allocate large resources before admission is granted.

### 11.1. Queues Must Be Bounded

Queues need limits on:

- Item count.
- Total bytes.
- Maximum wait time.
- Items per tenant.
- Priority levels and eviction policy, if applicable.

A queue bounding only item count can still occupy excessive RAM if a single item is very large.

### 11.2. Rejecting Early Can Be Safer Than Waiting Indefinitely

When capacity is exhausted, returning errors such as 429, 503, RESOURCE_EXHAUSTED, or protocol equivalents tells callers to reduce load or retry later. Do not accept requests and hold them in unbounded queues.

Specific error codes depend on the protocol and API semantics.

## 12. Per-User and Per-Tenant Quotas

In multi-tenant systems, a single tenant can consume a disproportionate share of shared resources. Quotas help protect fairness and reduce the noisy-neighbor effect.

Quotas can apply to:

- Request rates.
- Concurrent requests/jobs.
- Storage bytes and object counts.
- API calls or compute units.
- Connections and subscriptions.
- Queue bytes and pending jobs.
- Total CPU time or processing time per period.

### 12.1. Individual Quotas vs. Aggregate Quotas

If each tenant has an individual quota of 100 workers while the service has only 500 workers, 10 tenants reaching quota simultaneously will demand 1,000 workers. Therefore, both are needed:

- Per-tenant quotas.
- Global service capacity.
- Admission control when aggregate capacity is insufficient.

Individual quotas do not create extra physical resources.

### 12.2. Hierarchical Quotas

Quotas can be hierarchical: organization -> project -> tenant -> user -> operation. Child-layer limits cannot exceed the parent quota. When computing capacity, account for usage across siblings under the same parent.

### 12.3. Fairness Is Not Just Equal Division

Tenants may receive different weights or quotas based on plan tier, priority, or contract. What matters is having a transparent policy, an aggregate cap, and preventing any tenant from exceeding its granted consumption rights.

## 13. Atomic Accounting and Avoiding Quota Overruns from Races

If multiple threads check a quota and then allocate concurrently, a seemingly tight limit can be exceeded:

~~~
if used_bytes + requested_bytes <= quota:
    allocate(requested_bytes)
    used_bytes += requested_bytes
~~~

Two threads can simultaneously read the old `used_bytes`, both see room available, and both allocate. Actual total consumption exceeds the quota.

### 13.1. Reserve First, Commit Later

One design pattern is to reserve budget atomically before execution:

~~~
reservation = try_reserve(tenant, requested_bytes)
if reservation failed:
    reject_request()

try:
    result = perform_work()
    commit_or_adjust(reservation, actual_bytes)
finally:
    release_unused_reservation(reservation)
~~~

This is conceptual pseudocode. Actual implementations can use atomic counters, locks, database transactions, or a quota service. Ensure reservations are released exactly once across success, failure, timeout, and cancellation.

### 13.2. Distributed Quotas

If multiple instances serve a single tenant, separate local counters on each instance can cause total usage to exceed the system-wide quota. A coordination mechanism is needed:

- A central quota service.
- Atomic counters or transactions in shared storage.
- Per-instance leases/reservations with bounded aggregate reservations.
- Controlled quota partitioning and reconciliation.

Choose the implementation according to accuracy, availability, and latency requirements. Local quota caches must have explicit bounds and expiration.

### 13.3. Check and Use Must Bind to the Same Resource

Do not check quota on one object and then allocate against another object after state changes. That is a form of time-of-check/time-of-use (TOCTOU). Reservations or locks must span the boundary from check to grant of use.

## 14. Enforcement: What Happens When a Limit Is Hit?

The system needs deterministic behavior when a limit is reached:

| Behavior | When appropriate | Example |
| --- | --- | --- |
| Reject | Cannot accept additional work | Reject request exceeding quota |
| Throttle | Can continue at a lower rate | Reduce CPU or network rate |
| Bounded queue | Capacity expected shortly | Wait for an idle worker |
| Cancel | Operation exceeded budget | Cancel job past deadline |
| Reclaim/evict | Reclaimable resources exist | Evict cache entries |
| Degrade | Secondary features can be dropped | Disable previews or analytics |
| Terminate | Workload exceeded safe limits or hung | Stop isolated process/job |
| Alert/escalate | Operator attention needed | Warn on near-exhausted quota |

Not every resource supports the same enforcement mode. CPU can be throttled; memory may hit allocation failures or OOM; FD limits cause opens to fail; queues may reject.

### 14.1. Do Not Let Enforcement Trigger Cascading Failures

If all workers are terminated simultaneously upon hitting a limit, the service can lose capacity completely. If every request retries immediately after RESOURCE_EXHAUSTED, load can increase further.

Error responses should include retry guidance or Retry-After where appropriate. Retries must use backoff, jitter, and deadlines.

## 15. Fail-Safe Behavior and Cleanup

When an operation is rejected or canceled due to a resource limit, the system must maintain consistent state:

- Do not leak reservations or quota counters.
- Close files/sockets and release buffers according to lifecycle.
- Clean up temporary files or mark cleanup pending.
- Do not commit partial data.
- Handle transactions or compensation per contract.
- Do not blindly retry side effects.
- Record the termination reason and the resource limit hit.

### 15.1. Timeout Does Not Prove an Operation Has Stopped

A caller may receive a timeout while a worker or native operation is still running. If quota is released immediately when the caller times out while the operation still consumes resources, the system will undercount actual usage and admit extra work.

Quotas should be held until the operation reaches a terminal state or the platform confirms resources have been reclaimed.

### 15.2. Bounding Cleanup

Cleanup itself can consume CPU, I/O, and time. Avoid triggering heavy simultaneous cleanup across thousands of operations after an incident. Batch work, use dedicated workers, and reserve budget for recovery.

## 16. Workload Isolation and Resource Limits

Resource limits are more effective when workloads have clear resource boundaries:

- Separate processes for plugins or untrusted jobs.
- Containers with CPU, memory, PID, and I/O limits.
- Dedicated VMs when stronger system-level isolation is needed.
- Dedicated worker pools for CPU-heavy or blocking tasks.
- Filesystem quotas and isolated temporary directories.
- Network namespaces or egress policies.

### 16.1. Process Boundary

A process has its own address space and can have process-level limits applied. However, processes still share the kernel, host CPU, RAM, and many system resources with other processes.

### 16.2. Container Boundary

Containers typically use kernel mechanisms to isolate and limit process groups. They aid per-workload accounting and enforcement, though containers do not necessarily have separate kernels. Permission configs, namespaces, cgroups, and host settings still determine actual protection.

### 16.3. VM Boundary

VMs can create stronger boundaries at the guest OS and virtual device level, yet still share physical hardware and the hypervisor. CPU/RAM quotas, device policies, and hypervisor security remain important.

### 16.4. Resource Limits Are Not the Sole Security Boundary

A CPU quota or memory limit only bounds consumption measured under policy. They do not by themselves prevent unauthorized access, kernel/hypervisor exploitation, or data leaks through other channels.

## 17. Limits for Untrusted Code/Plugins

If a system runs plugins, scripts, or user-supplied jobs, combine:

- Dedicated identity and least privilege.
- Process/container/VM isolation fitting the threat model.
- CPU, memory, PID, FD, and storage limits.
- Network egress policy.
- Deadlines and cancellation.
- Input, output, recursion, and step limits.
- No unnecessary sharing of secrets or host paths.
- Usage monitoring and termination upon policy violation.

Do not run untrusted code in the same process as sensitive components relying solely on a timeout or an in-application quota variable. Code running in the same address space can access more state than intended without a real sandbox.

### 17.1. Output Limits and Exfiltration Paths

A plugin can generate oversized output or send data externally. Output size limits protect memory/storage; egress policies and authorization protect data transmission paths. Both controls must work together.

## 18. Fairness and Noisy-Neighbor Control

In a multi-tenant system, a tenant may stay below absolute quotas while still causing impact by holding connections or workers longer than other tenants.

Measures:

- Per-tenant concurrency limits.
- Separate queues or per-tenant partitions.
- Weighted fair scheduling.
- Connection and pending-job caps.
- Total queued-byte limits.
- Rate limits and burst budgets.
- Priority for control plane and health/recovery tasks.

### 18.1. Cost-Based Fairness

Request counts may not reflect cost. One request looking up a single record and another scanning millions of records both count as one request while consuming vastly different resources.

Quotas can be accounted by bytes, records, compute units, CPU time, or a cost estimate suited to the workload.

### 18.2. Reserving Capacity for Administrative Operations

If workloads occupy all workers, the system may have no workers left to handle health checks, shutdown, cleanup, or recovery. Reserve capacity or dedicated executors for control-plane and essential tasks.

## 19. Example: Processing User-Uploaded Archives

A service receives archives, inspects contents, and extracts them into isolated storage. Archives may be large, contain many entries, or expand into huge volumes of data.

Recommended controls:

1. Limit upload size.
2. Limit entry count and path depth.
3. Limit total expanded size.
4. Limit number of created files.
5. Limit CPU time and deadline.
6. Limit memory/buffers.
7. Apply per-tenant storage quotas.
8. Run workers in separate processes/containers.
9. Write only inside the granted target directory.
10. Clean up temporary files on error or limit violation.

Processing flow:

```mermaid
flowchart TD
    A["Receive archive"] --> B["Check identity and tenant quota"]
    B --> C["Validate upload size and format"]
    C --> D["Admission control / reserve budget"]
    D --> E["Isolated worker with CPU, RAM, PID, and storage limits"]
    E --> F["Extract with entry, depth, and expanded byte limits"]
    F --> G{"Within budget?"}
    G -->|Yes| H["Validate contents and publish results"]
    G -->|No| I["Cancel/terminate operation"]
    I --> J["Cleanup and release reservation"]
    H --> K["Commit usage and return result"]
    J --> L["Record limit event"]
    K --> M["Complete"]
    L --> M
```

If a worker exceeds its memory limit, the system may terminate the process/container. The parent service must detect the failure, clean up temporary state, and avoid infinitely auto-retrying the same archive.

## 20. Measurement and Diagnostics

Resource limits are only useful when usage, thresholds, and enforcement events are observable.

| Category | Metrics to monitor |
| --- | --- |
| CPU | CPU time, throttled time, operation duration, compute budget exhausted |
| Memory | Heap/RSS/container charge, peak bytes, allocation failures, OOM events |
| Process/task | Process/thread count, PID usage, task creation failures |
| Handles | Open FD/handle count, connection count, limit errors |
| Storage | Bytes, inodes, temp files, output bytes, I/O latency |
| Network | Request rate, active connections, bytes in/out, egress denials |
| Application | Queue depth/bytes, concurrency, rejected requests, per-tenant usage |
| Enforcement | Reject, throttle, cancel, evict, terminate, and retry counts |
| Recovery | Cleanup duration, leaked reservations, worker restarts, backlog |

### 20.1. Symptoms and Possible Causes

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Service slows during traffic burst | Unbounded queue/concurrency or CPU quota hit | Queue bytes, active work, and throttled time |
| Process gets OOM-killed | Large input/output, unbounded cache, or missing memory budget | Peak memory per request and container events |
| Cannot spawn new workers | PID/task limit or thread stack pressure | Task count and process/container limits |
| Cannot accept connections | FD limit or connection quota | FD usage by process/user/container |
| One tenant slows down others | Shared pool lacks per-tenant quota/fairness | Usage, queues, and concurrency by tenant |
| Timeout yet CPU stays high | Operation did not stop after timeout | Cancellation propagation and active task count |
| Quota exceeded under concurrent requests | Non-atomic accounting/check-and-increment | Reservation races and distributed counters |
| Retries worsen incident | Missing backoff/jitter or retry budget | Retry rate, downstream load, and deadlines |
| Disk full after errors | Temporary files/output not cleaned up | Temp usage, cleanup failures, and retention |
| Host slows even though container has remaining quota | Host contention or ancestor limit | Host capacity and parent cgroup/VM policies |

### 20.2. Investigation Procedure

1. Identify which resource is exhausted or throttled.
2. Identify the workload/identity generating usage and the applied limit scopes.
3. Compare actual usage against limits at process, tenant, container, and host levels.
4. Inspect input sizes, work counts, queues, and resource hold durations.
5. Verify whether accounting and reservations are atomic and consistent.
6. Check enforcement actions and error codes returned to callers.
7. Verify whether operations actually stop after timeout/cancellation.
8. Check cleanup, quota release, and retry behavior.
9. Test valid and boundary loads in a controlled environment.
10. Tune limits based on capacity, fairness, and availability goals.

## 21. Testing Resource Limits

Do not test only the normal path. Verify the system behaves properly when each limit type is hit.

Test cases:

- Requests right at the limit and one unit over the limit.
- Many concurrent requests reserving quota simultaneously.
- Traffic bursts and slow-sending clients.
- Queues full by item count and by total bytes.
- Hung workers or workers unresponsive to cancellation.
- Allocation failures or containers hitting memory limits.
- Processes hitting PID/FD limits.
- Disk running out of bytes or inodes.
- Output exceeding maximum size.
- One tenant hitting quota while other tenants still need service.
- Restart/cleanup after an operation is terminated.

### 21.1. Boundary and Atomicity Checks

For a quota Q:

- Usage Q-1, request 1 unit.
- Usage Q, request 1 unit.
- Usage Q+1 due to stale state or import.
- Two concurrent requests both asking for the remaining capacity.

The system must produce deterministic outcomes, never overrun the quota due to races, and never retain leaked reservations after errors.

### 21.2. Recovery Checks

After exceeding a limit, verify:

- Resources are released.
- Workers/pools can still accept new work.
- Quota counters return to accurate values.
- Temporary files and handles are cleaned up.
- Callers receive appropriate errors.
- One tenant does not block other tenants longer than necessary.

## 22. Secure Design Principles

- **Set limits per threat model:** identify who can generate load and which resources need protection.
- **Use multi-dimensional budgets:** rate, concurrency, duration, size, work, memory, and handles.
- **Limit early:** validate payloads and admission before large allocations or holding workers.
- **Place limits at multiple layers:** request, tenant, pool, process, container, and host.
- **Use atomic accounting:** reserve before use and release exactly once.
- **Keep queues bounded:** limit item count, total bytes, and wait time.
- **Combine with isolation:** use appropriate processes/containers/VMs for untrusted workloads.
- **Choose explicit enforcement:** reject, throttle, cancel, degrade, or terminate per policy.
- **Clean up on all error paths:** timeouts, cancellations, crashes, and limit-exceeded events.
- **Do not retry indefinitely:** use deadlines, retry budgets, backoff, and jitter.
- **Reserve capacity for recovery:** keep resources for health checks, cleanup, and control plane.
- **Monitor by tenant/workload:** detect noisy neighbors and anomalies.
- **Test at thresholds:** verify both enforcement and recovery capability.

## 23. Common Misconceptions

**"Resource limits are enough to sandbox untrusted code."** False. Limits only bound consumption; isolation and authorization are needed to control access.

**"A CPU timeout alone is enough."** Insufficient. A workload can exhaust memory, FDs, PIDs, storage, network, or hold connections too long.

**"Rate limits and concurrency limits are the same."** False. Rate bounds initiation speed; concurrency bounds simultaneously running operations.

**"Container limits alone are enough."** Not quite. The application still needs payload, queue, tenant, and operation budgets to reject early.

**"Larger queues absorb bursts better."** False. Unbounded queues turn bursts into memory exhaustion and prolonged latency.

**"Checking quota and then incrementing a counter is enough."** Not if non-atomic; multiple concurrent requests can all exceed the quota together.

**"On caller timeout, quota can be released immediately."** Not if background workers or operations are still consuming resources.

**"Every tenant has its own quota, so the total system is always safe."** No. The sum of tenant quotas can exceed overall service capacity.

**"Hitting a limit should always terminate."** No. Rejecting, throttling, queueing, or degrading can be less disruptive in many cases.

**"Low average usage means no limits are needed."** False. Bursts, abnormal inputs, and concurrent workloads can create huge peaks.

## 24. Self-Check

**Question 1.** Why are resource limits a security control layer?

**Answer:** They limit the CPU, memory, I/O, or handles a workload can consume, reducing resource exhaustion risk and protecting availability for other workloads.

**Question 2.** How do resource limits differ from authorization?

**Answer:** Authorization decides what a caller is allowed to access/perform; resource limits decide how much resource the caller may consume.

**Question 3.** Why are both rate limits and concurrency limits needed?

**Answer:** Rate limits control the pace of new requests; concurrency limits control how many operations hold workers, connections, and memory simultaneously.

**Question 4.** Why can limiting a queue by item count alone be insufficient?

**Answer:** Item sizes can vary enormously. Total bytes and maximum wait time also need bounds.

**Question 5.** Why do quota checks require atomic reservation?

**Answer:** Multiple requests can read stale usage simultaneously and each think capacity remains. Atomic reservations prevent total allocations from exceeding quota due to races.

**Question 6.** Why does a timeout not allow immediate resource release?

**Answer:** The operation may keep running after the caller times out. Release only once the operation stops or the platform confirms resources are no longer in use.

**Question 7.** Why must per-tenant quotas be paired with global quotas?

**Answer:** The sum of individual quotas across all tenants can exceed service capacity. Global admission control is still needed to protect aggregate resources.

**Question 8.** Do resource limits replace process/container isolation?

**Answer:** No. Limits control consumption volume; isolation controls access boundaries and scope of impact.

**Question 9.** When an operation exceeds a limit, what should be checked after returning an error?

**Answer:** Verify the operation has stopped, reservations are released, buffers/handles/temporary files are cleaned up, and retries do not cause duplicate side effects.

**Key takeaway:** Resource limits are a control layer for code impact: they bound the CPU, memory, processes, handles, storage, network, and work an operation or workload can consume. Combine request, tenant, process, container, and host limits with admission control, bounded queues, backpressure, and proper isolation. Accounting must remain consistent when concurrent requests contend for quota; a timeout does not mean an operation has stopped, so resources should only be released after terminal state. Choose clear enforcement behaviors, reserve capacity for recovery, and test at threshold boundaries. These principles apply to the runtime of programs and software in general, independently of programming languages.
