# Soft Limits, Hard Limits, and Scope of Application

A program may run steadily with only a few requests, yet begin slowing down, rejecting work, or being terminated by the operating system as load increases. The cause may be memory, CPU, thread count, file descriptors, connections, storage capacity, or a service quota hitting its limit. To control consumption, systems commonly define **soft limits** and **hard limits**. However, the exact meaning of these two terms depends on the mechanism in use; furthermore, a limit is meaningful only when you know whether it applies to a process, user, container, host, service, or entire tenant.

This lesson belongs to the **Resources and Limits** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Languages** module. Within this module, runtime means the runtime of programs and software in general, not belonging to a single programming language. This lesson explains the different uses of soft/hard limits, how limits are enforced, the differences between limits, quotas, rate limits, and budgets, as well as how to determine scope and effective limits when multiple policy layers interact.

After this lesson, you can:

- Distinguish soft limits, hard limits, and warning thresholds.
- Identify differences between general terminology and specific semantics such as POSIX resource limits.
- Distinguish limits, quotas, rate limits, concurrency limits, and budgets.
- Identify scopes of application: operation, thread, process, user, container, host, service, tenant, or cluster.
- Understand per-instance limits versus shared quotas.
- Analyze how systems react when hitting limits: reject, block, throttle, reclaim, degrade, or terminate.
- Read CPU, memory, file descriptor, process/thread, storage, and network limits.
- Design alerts, burst allowances, fairness, and recovery policies.
- Verify effective limits in real deployment environments.

## 1. Resources and Limits in a Runtime

A program uses resources to perform work. Resources can be allocated, held for a period, shared with other processes, or consumed from external services.

Common categories:

- **CPU:** processing time, core count, or percentage of CPU permitted.
- **Memory:** RAM, virtual memory, heap, page cache, or memory allocated to a container.
- **Processes and threads:** number of concurrent active processes, threads, or tasks.
- **File descriptors/handles:** open files, sockets, pipes, and OS objects.
- **Storage:** capacity, file count, inodes, or temporary space.
- **Network:** bandwidth, connection counts, requests, or packet rates.
- **Queues:** waiting work items and buffer capacity.
- **External service quotas:** allowed requests, transactions, objects, or billable units.

Limits exist to protect stability, control costs, share fairly, and prevent one component from exhausting another's resources.

### 1.1. Limits Can Exist at Multiple Layers

An application can be simultaneously constrained by:

- Internal limits set by the application itself.
- Limits of the runtime or managing libraries.
- Process/user limits applied by the operating system.
- Container or resource-group limits.
- Host limits.
- Quotas applied by external services or providers.

An internal limit larger than the container limit does not give the container more resources. Conversely, a lower internal limit can proactively protect the application from hitting system ceilings.

## 2. Soft Limits and Hard Limits: General Meaning

In general resource management usage:

- **Soft limit:** the normal operating threshold or attention threshold. When approaching or exceeding it, the system may alert, throttle, request load reduction, or apply transitional policies.
- **Hard limit:** the maximum permitted ceiling. When reaching the ceiling, the system refuses to grant more resources, blocks operations, forces reduced consumption, or terminates the workload depending on the enforcement mechanism.

~~~mermaid
flowchart TD
    A["Resource usage increases"] --> B{"Soft threshold reached?"}
    B -- "No" --> C["Operate within normal range"]
    B -- "Yes" --> D["Alert / throttle / reclaim / shed load"]
    D --> E{"Hard limit reached?"}
    E -- "No" --> F["Continue under limiting policy"]
    E -- "Yes" --> G["Reject / block / hard throttle / terminate"]
~~~

This diagram illustrates a common policy model. Not all platforms use soft and hard with this exact warning-and-absolute-ceiling meaning.

### 2.1. A Soft Limit Is Not Always Just a Warning

The term **soft limit** has multiple semantics:

- In operations documentation, a soft limit is often an alert threshold or usage target.
- In some resource controllers, a soft limit is a threshold that can be exceeded temporarily or throttled when pressure rises.
- In POSIX resource limits (`getrlimit`/`setrlimit`), the soft limit is the current limit enforced by the kernel; the hard limit is the ceiling that an unprivileged process cannot raise past. Here, the soft limit is not merely a warning.
- In some products, soft/hard may carry product-specific meanings defined in their API or configuration.

Therefore, when reading a configuration or document, identify **which mechanism defines soft/hard**, rather than inferring from the name alone.

## 3. POSIX Resource Limits: Specific Semantics

On Unix/POSIX systems with resource limits, each resource type can have a pair of values:

- **Soft limit (`rlim_cur`):** the current limit constraining the process.
- **Hard limit (`rlim_max`):** the maximum level to which the soft limit can be raised; a process without appropriate privileges cannot raise the hard limit past the allowed ceiling.

A process can lower its soft limit; within permitted privileges, it can raise its soft limit up to the hard limit. Raising the hard limit usually requires appropriate privileges. What happens upon hitting the soft limit depends on the resource type.

Examples of common resource limits on Unix-like systems:

- Number of open file descriptors.
- Maximum file size.
- Process CPU time.
- Stack size or address space per platform.
- Number of processes belonging to a user.
- Core dump size.

### 3.1. Behavior Depends on Resource Type

There is no single uniform reaction for every POSIX resource limit. Examples:

- When hitting the file descriptor limit, opening additional files/sockets can fail.
- For CPU time limits, the system may send a signal upon hitting the soft limit and take stronger action when exceeding the hard limit per platform semantics.
- For file size limits, writes exceeding the limit may raise a signal or return a write error.

Details must be checked in the documentation for the specific OS and resource. Do not interpret every POSIX soft limit as a warning or every hard limit as immediate process termination.

### 3.2. Process Limits Differ from Container Quotas

POSIX resource limits are typically configured per process and can be inherited across fork/exec according to OS rules. Container resource controls or cgroups can aggregate usage across multiple processes in a group. Both mechanisms can coexist and constrain the same workload.

## 4. Warning-Style Soft Limits and Buffers

In monitoring or quota management systems, a soft threshold is commonly used to signal that a resource is approaching its maximum.

Examples:

- Alert when volume usage reaches 80%.
- Alert when a connection pool uses 75% of its connections.
- Alert when queue depth exceeds normal levels.
- Alert when a tenant consumes nearly all of its monthly quota.

### 4.1. Why Are Soft Thresholds Needed?

A soft threshold provides reaction time before the hard limit is hit. Operations teams can:

- Increase capacity or adjust quotas.
- Reduce concurrency or admission rates.
- Delete regenerable temporary/cache data.
- Shift workloads to other nodes.
- Investigate leaks or abnormal load.
- Notify tenants or service owners.

### 4.2. A Buffer Does Not Guarantee Avoiding the Hard Limit

If load spikes suddenly, a system can go from below the soft threshold to the hard limit very quickly. Thresholds must be chosen based on consumption growth rate and required reaction time.

For example, if a volume has 20 GB left when alerted but the workload writes 10 GB per minute, an 80% alert leaves only about two minutes before running out of space. A percentage alone is not enough; examine consumption rate and absolute headroom.

## 5. Hard Limits and Behavior at the Ceiling

A hard limit establishes a maximum boundary under a specific policy. Upon hitting the limit, the system may:

- **Reject:** refuse new requests.
- **Fail allocation:** grant no additional memory, handles, or objects.
- **Block/backpressure:** force producers to wait until consumers free capacity.
- **Throttle:** slow down processing rate or CPU time.
- **Reclaim/evict:** free caches or drop workloads per policy.
- **Degrade:** disable secondary features or return simpler results.
- **Terminate/kill:** end the process/container when the managing mechanism chooses this action.

### 5.1. A Hard Limit Does Not Always Kill the Process

Examples:

- A full queue may cause producers to receive errors or block.
- An API quota may return a rejection response.
- A container CPU quota may cause threads to be throttled.
- A memory limit in some environments may lead to an OOM kill when allocations cannot be satisfied.
- A file descriptor limit may cause open operations to fail while the process keeps handling other work.

Behavior must be determined by resource type and enforcement mechanism.

### 5.2. Hard Caps Need Error Semantics

An application needs to distinguish:

- Temporary quota exhaustion.
- Periodic quota exhaustion.
- Resource allocation failure.
- Throttled yet still able to complete.
- Rejected due to policy.
- Terminated by the system.

If every case is turned into an "internal error," recovery and investigation become much harder.

## 6. Limit, Quota, Rate Limit, Concurrency Limit, and Budget

These terms are related yet measure different aspects.

| Concept | Measures or Limits | Example |
|---|---|---|
| **Resource limit** | Concurrent or maximum usage of a resource | Max memory, file descriptor count |
| **Quota** | Amount of resource allocated within a scope or period | 10,000 API calls per day |
| **Rate limit** | Request rate within a time window | 100 requests/second |
| **Concurrency limit** | Number of simultaneously active operations | Max 50 in-flight requests |
| **Budget** | Resource or cost allowance permitted for consumption | 500 USD/month or 2 CPU hours |
| **Capacity** | Overall serving capability of the system | 8 CPU cores, 32 GB RAM |

### 6.1. Rate Limits Differ from Concurrency Limits

A rate limit controls the rate at which operations start. A concurrency limit controls the number of operations running at a given instant.

A service might receive 100 requests/second while each request takes 10 seconds. The number of concurrent requests can then become very large. Rate limits and concurrency limits often need to work together.

### 6.2. Quotas Differ from Hard Resource Caps

Quotas may be tracked daily/monthly or per tenant. A process may be using little memory yet have exhausted its monthly API quota. Conversely, ample API quota may remain while the container has hit its memory cap.

### 6.3. Budgets May Be Targets Rather Than Immediate Enforcement

A cost budget may trigger alerts when reaching a threshold and block spending when exceeded, yet many systems only report or require approval. Check whether a budget is enforced automatically or used strictly for governance.

## 7. Scope of Application: Whose Limit Is It?

A limit must specify the entity or group of entities whose usage is counted.

Common scopes:

1. An operation or request.
2. A thread/task.
3. A process.
4. An OS user/account.
5. A container or cgroup.
6. A host/physical or virtual machine.
7. A service or deployment.
8. A tenant/customer.
9. A namespace/project.
10. A cluster or entire organization.

~~~mermaid
flowchart TD
    A["Organization / cluster quota"] --> B["Tenant / project"]
    B --> C["Service / deployment"]
    C --> D["Host / node"]
    D --> E["Container / cgroup"]
    E --> F["Process"]
    F --> G["Thread / task / operation"]
~~~

This is an example of scope layers. Actual ordering and structure depend on the platform; a tenant can span multiple clusters, and a host can run multiple tenants.

### 7.1. Scope Determines How Usage Is Calculated

A 1 GB limit can mean:

- Each process may use up to 1 GB.
- The entire container may use up to 1 GB.
- All processes of one user combined may use up to 1 GB.
- Each tenant may use 1 GB across the entire cluster.

These cases behave very differently despite having the same number.

### 7.2. Scope Also Determines Who Has Authority to Change It

A process typically cannot raise a host limit or tenant quota on its own. A service may be configured by a deployment controller; tenant quotas may be adjusted by a control plane or administrator.

## 8. Per-Instance Limits and Shared Limits

A limit can be applied independently per instance or shared across multiple instances.

### 8.1. Per-Instance Limit

Each instance has its own quota. For example, each worker is allowed to open up to 100 connections.

With 10 workers, total connections can reach 1,000, as long as each worker does not exceed its own limit.

### 8.2. Shared/Global Quota

Multiple instances consume from one shared quota. For example, an entire service may send only 10,000 requests to a partner per day.

If each instance independently sets a local counter of 10,000 without coordination, 10 instances could together send 100,000 requests and exceed the global quota.

### 8.3. Combining Local Limits and Global Limits

A common design:

- Local limits to protect each instance's resources.
- Global quotas to protect dependencies or vendor contracts.
- Admission control to distribute quota across instances.

### 8.4. Race Conditions in Shared Quotas

If multiple workers read remaining quota concurrently and decide to use it, all may see available capacity and exceed the ceiling when executing simultaneously. Shared quotas need atomic reservations, transactions, centralized token buckets, or bounded sub-quota allocations.

## 9. Hierarchical Limits and Effective Limits

A workload can sit under multiple limits simultaneously. The effective limit does not necessarily equal the largest or smallest value seen in a single configuration file; you must evaluate the proper scope and calculation mechanism.

Example:

- Process has a 2 GB memory limit.
- Container has a 1.5 GB memory limit.
- Node has 1 GB available capacity remaining.
- Container group has a total quota of 4 GB.

The process may be constrained by the container before reaching 2 GB. However, node pressure or group quotas can also impact other workloads.

### 9.1. Use the Min Rule Only When Appropriate

If multiple limits are independent hard caps applying directly to the same object, in the same units, and measured the same way, the smallest cap is usually the effective ceiling. Yet in hierarchical systems:

- A parent can bound the sum of multiple children.
- Quotas can be allocated dynamically.
- CPU can be shared by weight rather than a fixed ceiling.
- A soft threshold can trigger reclaim before a hard cap.
- A time-based limit cannot be compared directly with a capacity-based limit.

Therefore, model scope relationships and usage arithmetic rather than simply taking the minimum number.

### 9.2. Parent Quotas and Child Quotas

If a tenant has a total quota of 100 GB and each service has a quota of 60 GB, two services cannot simultaneously use 60 GB if the tenant total must stay within 100 GB. The parent cap bounds the aggregate usage of its children.

If service A uses only 20 GB, service B can use more than 60 GB only if the policy allows dynamic quotas or reallocation; you cannot assume child quotas grow automatically.

## 10. Scope Examples in Containers and Orchestrators

Containers typically undergo resource control at the process-group level. Orchestrators can define requests, limits, or quotas per container, pod, namespace, or node.

### 10.1. CPU and Memory Do Not Necessarily Share the Same Semantics

In some orchestration environments:

- A CPU request expresses the CPU amount used for relative scheduling/allocation.
- A CPU limit may be enforced via time-quota throttling.
- A memory request influences placement/scheduling decisions.
- A memory limit may cause the container to be OOM-killed when exceeded and allocations cannot be satisfied.

Do not treat CPU requests as soft limits or memory requests as warning thresholds in a generic sense. These are configuration fields with orchestrator-specific semantics.

### 10.2. Cgroups and Group Limits

On Linux, cgroups can track and limit resources for a group of processes:

- CPU bandwidth or weight.
- Memory usage and pressure.
- Number of processes/tasks.
- Certain types of I/O or device access.

File names, behavior, and capabilities depend on cgroup version, kernel, and configuration. Group limits can affect multiple processes inside a container.

### 10.3. Do Not Infer from Configuration While Ignoring Actual State

A pod may declare limits yet the runtime/container might not be running with the expected configuration due to admission policies, overrides, node capacity, or API versions. Inspect effective values in the running environment.

## 11. Scope by Resource Type

Not every resource is counted the same way.

| Resource | Common Units/Metrics | Applicable Scopes |
|---|---|---|
| Memory | Bytes, working set, resident usage, limit | Process, container, host, tenant |
| CPU | CPU time, core quota, utilization, weight | Process, cgroup, container, host |
| File descriptor | Open handle count | Process, user, host |
| Process/thread | Process or task count | User, cgroup, container, host |
| Storage | Bytes, inodes, file count, IOPS | Volume, filesystem, user, tenant |
| Network | Bytes/s, packets/s, connection count | Interface, process, container, service |
| Queue | Item count, bytes, age | Queue, worker pool, tenant |
| API quota | Requests, tokens, operation units | API key, user, tenant, organization |

### 11.1. Define Metrics Clearly

"Memory usage" could mean RSS, virtual size, working set, committed memory, or total memory accounted by cgroups. These metrics are not interchangeable.

"CPU usage" could mean percentage of a core, CPU time, or quota period consumption. Know how it is measured before setting thresholds.

### 11.2. Capacity Is Not Usage

A node with 16 GB RAM does not mean a container can use all 16 GB. A portion is used by the OS, kernel, daemons, and other workloads. Available capacity also depends on reservations, overcommit, and policy.

### 11.3. Resources Can Be Quantities or Rates

Open connection count is a concurrent quantity; requests per second is a rate; CPU seconds is accumulated time; bandwidth is a rate. Do not apply the same calculation window or alerting method to every type.

## 12. Bursts, Grace Periods, and Time Windows

A system may permit usage above normal levels briefly, as long as total consumption or the average stays within policy.

### 12.1. Burst Allowance

Burst allowance permits higher usage than the target rate for a short duration. For example, a tenant normally sends 100 requests/second but can burst to 300 requests/second for a few seconds.

### 12.2. Grace Periods

A grace period is the duration allowed above a threshold before stricter enforcement kicks in. It can help with short-term usage fluctuations, but requires specifying:

- When the timer starts.
- How much overage is permitted.
- How it resets or renews.
- What happens when the grace period expires.
- Whether there is a cap on total overage duration.

### 12.3. Rolling Windows and Fixed Windows

Rate limits/quotas may use:

- Fixed window: counting over fixed intervals.
- Sliding/rolling window: evaluating a sliding time interval.
- Token bucket: accumulating tokens at a steady rate and allowing bursts up to bucket capacity.
- Leaky bucket: smoothing outbound processing rate.

These algorithms determine how bursts are accounted and when quota recovers. The names "soft/hard" are not enough to infer the algorithm.

## 13. Enforcement and Backpressure

Limits can be enforced at allocation time, request arrival, task enqueueing, or while resources are actively in use.

### 13.1. Admission Control

Admission control decides whether to accept additional work. When active operations reach the concurrency limit, the system can reject requests, place them in a bounded queue, or return a retry-later signal.

### 13.2. Backpressure

Backpressure signals upstream to producers that consumers cannot take more data at the current rate. Producers can slow down, wait, or pause sending.

### 13.3. Throttling

Throttling restricts the rate or duration of resource usage. For example, a CPU quota may allow threads to run only part of each period; an API gateway may delay or reject requests exceeding the rate.

### 13.4. Reclaim and Eviction

The system may free caches, buffers, or regenerable data before refusing allocations. Reclaim keeps things running but can raise latency or cause re-read load.

### 13.5. Termination

Some hard limits are enforced by terminating the process or container. Applications must be designed to recover after restarts, persist durable state, and never assume cleanup always has time to finish.

## 14. Alerts and Operational Thresholds

Soft thresholds are most useful when alerts lead to concrete actions.

### 14.1. Choose Thresholds Based on Headroom and Growth Rate

Suppose a volume has 100 GB left and grows by an average of 5 GB per hour. If expanding the volume takes 4 hours, an alert must fire before headroom drops below 20 GB, plus a safety margin for variance.

Time to hard limit can be estimated as:

\[
\text{Time to exhaustion} \approx \frac{\text{Headroom}}{\text{Consumption rate}}
\]

This is an estimate when consumption rate is relatively steady. For bursty or cyclical workloads, use distributions and load scenarios rather than averages alone.

### 14.2. Alert Thresholds Are Not Enforcement Thresholds

An alert threshold only notifies humans or monitoring systems. An enforcement threshold changes allocation/operation behavior. You may set an alert at 70%, a soft operational threshold at 80%, and a hard cap at 100%, but only if those mechanisms are actually implemented and documented.

### 14.3. Hysteresis Prevents Flapping Alerts

If an alert triggers at 80% and clears immediately when usage drops to 79.9%, the system may flap repeatedly. Hysteresis uses separate turn-on and turn-off thresholds—for example, triggering at 80% and clearing only below 70%.

### 14.4. Alerts Need Owners and Runbooks

A useful alert needs:

- Specific resource and scope.
- Current usage, limit, and headroom.
- Growth rate or projected time to exhaustion.
- Responsible service/tenant/owner.
- Remediation action and urgency level.

## 15. Fairness and Noisy Neighbors

In shared systems, one workload can consume excessive resources and impact other workloads. This is the **noisy neighbor** problem.

### 15.1. Limits Protect Shared Capacity

Per-tenant quotas, per-container memory caps, or per-client rate limits prevent a single component from consuming all capacity.

### 15.2. Hard Caps Do Not Automatically Guarantee Fairness

If every tenant receives the same hard limit despite differing needs, some tenants may starve while others sit idle. Fairness may require:

- Weights or priorities.
- Quotas tailored to demand and contracts.
- Reservations.
- Scheduling policies.
- Bounded capacity borrowing.
- Per-tenant queues and admission control.

### 15.3. Total Quotas Must Align with Capacity

If total granted quotas exceed physical capacity, the system relies on overcommit or assumes not all tenants peak simultaneously. Understand concurrency probabilities, peak policies, and failure behavior when assumptions no longer hold.

## 16. Adjusting Limits and Runtime Changes

Limits can be set at process startup or changed during operation.

### 16.1. Static Limits

Static limits are read at startup and remain fixed for the process lifetime. This is simple but requires a restart/redeploy to apply changes.

### 16.2. Dynamic Limits

Dynamic limits can be updated from a control plane or runtime configuration. You must define:

- Do changes apply immediately?
- Do in-flight operations use the old or new limit?
- How is lowering a limit below current usage handled?
- Are updates atomic?
- If the control plane disconnects, is the last value kept or does it fall back to a default?
- Who is authorized to change them and is there an audit trail?

### 16.3. Lowering a Limit While Already Exceeding It

If current memory usage is 8 GB and an operator lowers the hard limit to 6 GB, the system may reclaim memory, reject new allocations, or terminate the workload depending on the mechanism. Do not assume usage drops instantaneously to the new level.

### 16.4. Changing a Limit Does Not Change Physical Capacity

Raising a limit only relaxes a policy. It does not create more RAM, CPU, disk, or connections at a dependency. If total demand exceeds real capacity, raising limits can make an incident worse.

## 17. Designing Limit-Aware Applications

Applications should recognize that limits can be reached and respond gracefully.

### 17.1. Set Internal Limits Below Hard Caps When Needed

For example, if a process has a maximum of 1,000 file descriptors, the application can reserve a portion for logs, admin sockets, and background tasks, then cap the connection pool lower. This preserves headroom for needs outside the pool.

### 17.2. Bound Queues and Buffers

Unbounded queues can turn an overload spike into memory exhaustion. Queues with explicit capacity provide backpressure or early rejection.

### 17.3. Use Overall Deadlines

Each dependency call may have its own timeout, yet requests should have an overall deadline. When the deadline is nearly exhausted, do not keep retrying or starting work that cannot finish in time.

### 17.4. Distinguish Overload from Business Errors

When rejecting requests due to concurrency/rate/resource limits, return an appropriate status and retry information when possible. Do not record it as a user logic error if the cause is capacity.

### 17.5. Reserve Resources for Recovery

A process may need memory, threads, or file descriptors to write logs, flush state, and close connections while overloaded. If the primary workload consumes every resource, recovery mechanisms may fail to run as well.

## 18. Verifying Effective Limits

Do not read a config file alone and conclude the workload operates under that limit. Determine the actual effective value after all policy layers and overrides apply.

### 18.1. What to Verify

- Exact resource type and metric.
- Units and time windows.
- Soft/hard values and the semantics of each.
- Scope of entities whose usage is counted.
- Parent/child quotas and shared pools.
- Enforcement mechanism.
- Authority to modify limits.
- Effective values in the running process/container/service.
- Behavior when limits are exceeded.

### 18.2. Observe Usage and Limits Together

Dashboards should display:

- Current usage.
- Soft threshold or target.
- Hard cap.
- Remaining headroom.
- Growth rate.
- Number of throttle/reject/evict events.
- Scope and owner.

A standalone usage number does not tell you how dangerous it is without its corresponding limit and scope.

### 18.3. Safe Enforcement Testing

In test environments, ramp load gradually to confirm:

- Alerts fire at the right thresholds.
- Soft behavior matches documented semantics.
- Hard limits are enforced as expected.
- Error codes and telemetry contain sufficient information.
- Backpressure/retries do not cause retry storms.
- Processes recover or shut down cleanly.

Do not test exceeding hard limits in production if it risks service disruption or data loss.

## 19. Comprehensive Example: Limits of a Multi-Instance Service

A service runs 4 containers. Each container has a 2 GB memory cap and a concurrency limit of 100 requests. The whole tenant has a quota of 20,000 requests per hour to a partner API.

### 19.1. Classifying Limits

| Limit | Value | Scope | Meaning |
|---|---:|---|---|
| Memory hard cap | 2 GB | Per container | Process group in the container is bounded |
| Concurrency limit | 100 | Per instance | Each instance processes at most 100 concurrent requests |
| Tenant API quota | 20,000/hour | Shared across whole tenant | All instances consume together |
| Alert threshold | 16,000/hour | Tenant | Alert when 80% of quota is consumed |

### 19.2. Summing and Avoiding Scope Confusion

Maximum concurrency under local limits can reach 4 × 100 = 400 concurrent requests if all four instances are active and no higher-level limit exists.

Tenant quota remains 20,000 requests/hour across all four instances—not 20,000 requests/hour per container.

### 19.3. Behavior as Quota Nears Exhaustion

When the tenant reaches 16,000 requests:

1. An alert fires so owners can inspect consumption rate.
2. The admission controller can throttle the rate of partner API calls.
3. Non-urgent operations can be queued if queue capacity remains.
4. When the hard quota is exhausted, new requests may be rejected or wait until the next quota window per contract.
5. Requests already sent that timed out must follow idempotency semantics; do not resend automatically if there is a risk of duplicate side effects.

### 19.4. What Happens If Instance Count Increases?

Scaling from 4 to 8 containers increases total maximum local concurrency to 800 if there is no service-wide cap. Yet the tenant API quota stays 20,000/hour. If each instance assumes its own quota independently, the system can exceed the partner's quota.

This example shows that increasing compute capacity does not automatically increase external dependency quotas.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "A soft limit is always just an alert." | In POSIX RLIMIT, the soft limit is the current enforced limit; meaning depends on mechanism. |
| "A hard limit always kills the process." | It may reject, block, throttle, fail allocation, reclaim, or terminate. |
| "A 1 GB limit means each process gets 1 GB." | Identify the scope: process, user, container, host, or tenant. |
| "If each instance has its own quota, total service usage is bounded too." | Total can equal instance count times local quota if no global cap exists. |
| "API quotas and memory limits are the same kind." | One may be periodic request volume, the other concurrent capacity. |
| "Rate limits and concurrency limits are identical." | One limits start rate, the other limits currently running operations. |
| "Raising limits increases capacity." | Raising limits only relaxes policy; it creates no physical resources or dependency quota. |
| "The smallest limit is always the effective limit." | True only in some cases with matching resource, scope, and semantics; parent quotas can cap aggregate children. |
| "An alert at 80% guarantees reaction time." | Must evaluate headroom, consumption rate, and reaction time. |
| "CPU and memory requests have identical semantics." | Scheduler and enforcement mechanisms can differ by resource type. |
| "Increasing replicas increases partner quota." | Tenant/global quotas can stay fixed as replica count increases. |
| "You can lower a hard limit below current usage without impact." | The system may reclaim, reject allocations, or terminate the workload. |
| "A local quota counter is enough for a global quota." | Multiple instances need atomic reservations or coordination to avoid exceeding quota. |

## 21. Takeaways and Application

When configuring or investigating a resource limit, ask:

1. **Which resource type is being limited?** Memory, CPU, handles, storage, queues, connections, requests, or cost?
2. **How are soft/hard defined by the mechanism?** Warning, reclaim threshold, current enforceable limit, or maximum ceiling?
3. **Which scope is counted?** Operation, process, user, container, host, service, tenant, or cluster?
4. **How is usage calculated?** Are metrics, units, time windows, and aggregation clear?
5. **Is the limit local or shared?** Do multiple instances consume from one quota?
6. **Are there parent/child caps?** How do aggregate quotas interact with individual component quotas?
7. **How does the system react when exceeded?** Reject, block, throttle, reclaim, degrade, or terminate?
8. **Are headroom and reaction time adequate?** Do alert thresholds trigger early enough relative to consumption rate?
9. **Have effective limits been verified?** Does declared configuration match running state?
10. **How does the application recover?** Are backpressure, deadlines, retry budgets, and cleanup reserves in place?

**Soft limits** often help govern the operating zone and alert early, though in some OS APIs they are the actively enforced limit. **Hard limits** define policy ceilings and can lead to various enforcement actions. **Scope of application** tells you whose usage is counted and which limits govern the workload. To understand a number properly, you must know the resource, semantics, scope, units, and behavior at the limit.

In **RUNTIME_FUNDAMENTALS**, resource management is coordination across the program, runtime, operating system, deployment environment, and external services. Distinguishing soft/hard limits properly and identifying exact scopes helps prevent overload, share resources fairly, alert early enough, and recover cleanly — independent of programming language.
