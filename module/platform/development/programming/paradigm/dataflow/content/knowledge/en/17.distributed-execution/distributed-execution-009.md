# Limiting In-Flight Work Across Processes

In **dataflow programming**, a unit of work can flow through many operators, queues, workers, and services running across separate processes or machines. When a system adds processes to scale parallel execution, each process usually enforces its own concurrency limit. Yet summing those local limits can yield total active work exceeding what a shared database, API, or resource can handle.

For instance, each process permits up to 50 concurrent requests. Deploying 10 processes lets the system issue up to 500 concurrent requests. If the database can only sustain 120 active transactions, every process obeying its local limit can still overload the database.

**Limiting in-flight work** controls how many units of work have been accepted yet have not reached a contracted terminal state. In distributed environments, this limit must be coordinated across processes or budgeted so the system-wide total never exceeds target capacity.

This lesson distinguishes active running work from unfinished outstanding work, explains local vs. global limits, quotas, permits, leases, broker prefetching, acknowledgements, backpressure, retries, and recovery after process crashes. The Java example illustrates a shared permit issuer; in real deployments, it must be replaced by an atomic cluster-wide primitive.

## 1. What Is In-Flight Work?

A unit of work is considered **in-flight** once the system has accepted responsibility for processing it and before it has confirmed completion or reached a defined terminal state.

```mermaid
stateDiagram-v2
    [*] --> Offered
    Offered --> Admitted: reserve capacity
    Offered --> Rejected: no capacity
    Admitted --> Queued
    Queued --> Running
    Running --> AwaitingCommit
    AwaitingCommit --> Completed: commit and acknowledge
    Running --> RetryPending: retryable failure
    RetryPending --> Queued
    Running --> Failed: terminal failure
    Queued --> Cancelled
    Completed --> [*]
    Rejected --> [*]
    Failed --> [*]
    Cancelled --> [*]
```

In many systems, work still counts as in-flight while:

- Accepted and sitting in a queue.
- Running on a worker.
- Waiting on a response from an API or database.
- Processed yet not output-committed or message-ACKed.
- Waiting for retry under policies where the system retains responsibility.

The exact boundary depends on the limit's goal. To protect CPU, counting CPU-executing tasks may suffice. To protect a database, count requests holding connections or waiting on database responses. To cap total accepted backlog, include both queued and retry-pending work.

### 1.1. Two Commonly Confused Limits

| Limit | What It Counts | Goal |
| --- | --- | --- |
| Active concurrency | Tasks currently executing or holding a specific resource | Protect CPU, connection pools, APIs |
| Outstanding/in-flight budget | All accepted yet unfinished work, including queued items if in scope | Cap total backlog and processing responsibility |

For example, a process with 8 workers and a 100-item queue:

- Maximum active concurrency may be 8.
- Maximum outstanding work may be 108 if both queue and workers hold accepted work.

Counting only the 8 workers lets queues grow unexpectedly. Counting only 108 outstanding items still allows 8 concurrent dependency calls per process, overloading shared dependencies across many processes. Many systems need both limits.

## 2. Why Are Local Limits Not Enough?

Suppose each process has a local semaphore capping tasks at 40. Running 6 processes:

\[
L_{\text{cluster}} \leq 6 \times 40 = 240
\]

If an autoscaler scales to 12 processes, the cluster limit rises to 480 without touching configuration inside any individual process.

| Process Count | Local Limit/Process | Max Cluster In-Flight |
| ---: | ---: | ---: |
| 1 | 40 | 40 |
| 3 | 40 | 120 |
| 6 | 40 | 240 |
| 12 | 40 | 480 |

Local semaphores remain helpful to stop a single process from spawning too many threads or requests. However, they only enforce bounds within that process. Protecting a shared resource requires summing load across all processes, including across machines or deployment zones.

### 2.1. Which Resources Need Global Limits?

- Concurrent transactions against a database.
- In-flight or pending calls to a quota-limited API.
- GPU tasks sharing an accelerator pool.
- Active jobs on a shared cluster worker pool.
- Open files or tasks holding a constrained resource type.
- Workflows consuming capacity of a downstream business service.

Not all stages share a single limit. A pipeline may need separate quotas for its database, enrichment API, and GPU inference because each dependency has distinct capacity.

## 3. Defining Budget Scope and Units

Before implementing, answer:

1. Whole cluster or single service?
2. Specific dependency or entire pipeline?
3. Single tenant, single customer, or all tenants?
4. Single task type or all task types?
5. Currently executing tasks or also queued/retry-pending work?
6. One attempt or one logical job across all retries?

### 3.1. Counting Requests vs. Counting Cost

Counting requests is simple, yet requests can carry vastly different costs. A cache read takes 2 ms; generating a large report might hold a database connection for 10 seconds.

**Weighted permits** can be used:

\[
\text{budget consumed}=\sum_{i=1}^{n}w_i
\]

Where \(w_i\) is the estimated resource weight of task i.

Example:

| Task Type | Permit Weight |
| --- | ---: |
| Small metadata read | 1 |
| Medium aggregation query | 3 |
| Large report export | 8 |

With a budget of 100 units, the system admits more small tasks or fewer heavy tasks. Weights must be calibrated empirically; inaccurate estimates make weighted limits drift from real resource consumption.

### 3.2. Multi-Dimensional Limits

A single process can simultaneously obey:

- A global in-flight budget for the entire service.
- Per-dependency concurrency for databases/APIs.
- Per-tenant quotas for fairness.
- Local worker limits controlling threads and memory.
- Rate limits controlling calls per unit time.

These limits complement one another. Rate limits govern velocity over time; concurrency limits govern simultaneous in-flight items. A system can have low concurrency yet high throughput when tasks are short, or high concurrency yet low throughput when tasks block for long periods.

## 4. Coordinating Limits Across Processes

| Approach | Mechanism | Characteristics |
| --- | --- | --- |
| Static quota | Pre-divide budget across processes/partitions | Simple, avoids per-call coordinator round trips |
| Central admission | A shared service or storage issues permits | Total budget is centrally controlled |
| Lease-based permits | Issue time-bounded permits to owners | Reclaimable after a process dies |
| Broker credits/prefetch | Broker delivers only a capped number of unacked messages | Natural for message-driven pipelines |

No single mechanism fits every architecture. Static quotas cut coordinator dependencies yet struggle to utilize idle capacity; central admission is flexible yet adds a dependency; leases aid recovery yet require fencing stale workers; broker prefetch only caps unacked messages within broker/consumer group configuration.

## 5. Static Quotas: Pre-Dividing the Budget

Suppose a global budget is 120 across 4 processes. Each process can receive 30 permits:

\[
Q_1+Q_2+Q_3+Q_4=120
\]

Advantages:

- No coordinator calls per task.
- Fast local admission in each process.
- Total quota stays within the global budget unless misallocated or self-inflated.
- Useful when worker/partition counts are stable.

Trade-offs:

- Idle processes hold unused quota while busy processes exhaust theirs.
- Scaling out requires redistributing quotas.
- Process restarts must restore or safely reissue quotas.
- Dead workers whose quotas are not reclaimed waste capacity.

### Uneven Quota Example

If 3 processes have differing capacities, quotas can be split 60, 40, and 20—still totaling 120. Quotas should reflect real capacity and fairness rather than dividing blindly by process count.

Static quotas fit when an explicit hard upper bound is desired and occasional underutilization is acceptable. When load shifts continuously, leases or central admission utilize budgets more dynamically.

## 6. Central Admission: Issuing Permits from a Shared Source

Under central admission, each process requests a permit from a shared coordinator or storage before admitting/starting work.

```mermaid
flowchart TD
    P1["Process A"] --> C["Global admission coordinator"]
    P2["Process B"] --> C
    P3["Process C"] --> C
    C --> B["Shared budget"]
    C -->|"grant"| P1
    C -->|"grant"| P2
    C -->|"reject / wait"| P3
```

The coordinator executes atomic operations:

```text
tryAcquire(resource, owner):
    atomically:
        if activePermits(resource) >= globalLimit(resource):
            return DENIED
        create permit with unique id
        return GRANTED(permitId)
```

When work finishes:

```text
release(resource, permitId):
    atomically:
        remove permit if it is still active
```

Atomicity is essential. If two processes both read `active count = 99` against a limit of 100 and both increment to 100, the total becomes 101. Checking and updating must execute as one atomic operation in the shared coordinator.

### 6.1. The Coordinator Can Become a Bottleneck

If every event calls the coordinator, the admission service can bottleneck. Ways to reduce load:

- Issue permits to processes in batches.
- Use time-bounded leases so processes reuse permits locally.
- Cache local quotas while keeping total issued budgets within the global limit.
- Partition budgets by dependency or tenant.
- Leverage built-in atomic primitives in databases/caches/brokers where appropriate.

Batch allocation cuts call frequency at the cost of slower instant quota redistribution. Design around admission latency, global-bound precision, and fault tolerance.

## 7. Lease-Based Permits and Fencing Tokens

An unbounded permit can leak forever if its holding process dies before releasing. Leases solve this by attaching an expiration timestamp:

```text
Permit:
  id: permit-81
  owner: worker-3
  expiresAt: 10:05:30
  fencingToken: 918
```

Workers must renew leases before expiration. If a worker crashes or loses connectivity, the coordinator reclaims the permit after expiry and grants it to another process.

### 7.1. Leases Do Not Automatically Stop Old Workers

A worker may suffer a long pause (GC pause, network partition, host stall) and resume execution after its lease expired and a new worker took the permit. Both old and new workers would then run concurrently.

A **fencing token** is a monotonically increasing generation number issued on every grant. The target resource accepts operations only carrying the latest token:

```text
Worker A receives token 918
Lease expires
Worker B receives token 919

Sink accepts token 919
Sink rejects later writes carrying token 918
```

Fencing only works if the protected sink or resource actually validates the token. If downstream ignores tokens, an old worker can still commit side effects.

### 7.2. Leases and Idempotency Solve Different Problems

- Leases reclaim capacity held by unresponsive processes.
- Fencing prevents stale owners from writing after authority has moved.
- Idempotency prevents a single logical operation from duplicating side effects across retries/replays.

Distributed systems often need all three depending on business guarantees.

## 8. Broker Prefetch and Acknowledgements

In message-driven pipelines, brokers can cap how many messages are delivered to a consumer without an ACK. This acts as a broker-layer in-flight limit.

```text
Consumer A: prefetch = 20
  delivered but unacked <= 20

Consumer B: prefetch = 20
  delivered but unacked <= 20
```

With 5 consumers, total unacked messages can reach 100 under this setting. This is a per-consumer cap, not necessarily a cluster-wide global cap.

### 8.1. When to ACK?

ACKing too early:

- Broker considers the message complete.
- A crash after ACK and before committing results can lose work.

ACKing too late:

- Messages keep occupying prefetch slots.
- Consumers receive no new messages even after finishing most processing.
- Consumer crashes can trigger message redelivery.

Usually, ACK should happen once results are durably committed or reach a defined terminal state. When outputs and ACKs cannot share a single transaction, idempotent sinks, transactional integration, or deduplication are required.

### 8.2. Kafka Fetch Limits Do Not Equal Total In-Flight Limits

Settings like max records per poll or fetch size bound how much data is pulled per batch. They do not automatically limit how many async tasks run after records are polled.

If a consumer polls 500 records and submits each to an executor with an unbounded queue, in-flight work grows past expectations. Combine:

- Bounding unfinished polled records.
- Pausing/resuming partitions when thresholds hit.
- Committing offsets only after corresponding records finish per semantics.
- Managing commit ordering under parallel execution.

## 9. Backpressure Across Processes

Backpressure signals slow consumption upstream to curb further work submissions. Across processes, signals include:

- Brokers halting message delivery when consumers reach prefetch limits.
- Processes withholding further credit requests from upstream.
- Admission coordinators rejecting or asking callers to wait.
- Worker pools reporting busy status so gateways throttle traffic.
- Producers pausing partitions or shrinking batch sizes.

```mermaid
flowchart LR
    S["Producer"] --> P["Process A"]
    P --> Q["Bounded in-flight budget"]
    Q --> C["Process B / consumer"]
    C -. "capacity / credits" .-> Q
    Q -. "pause / backpressure" .-> S
```

Backpressure works end-to-end only if boundaries propagate signals or enforce equivalent caps. If one process accepts data into an unbounded queue, pressure accumulates there and never reaches the source.

### 9.1. Credit-Based Flow Control

One implementation issues credits upstream:

1. Consumer has capacity 20.
2. Consumer grants 20 credits to producer.
3. Each sent message consumes one credit.
4. Upon finishing processing and committing, the consumer returns credits.
5. Producer sends only while credits remain.

Credits cap unfinished messages. If credits are batched across multiple producers, total issued credits must stay within the global budget so limits are never breached.

### 9.2. Network-Layer vs. Application-Layer Flow Control

TCP flow control protects connection receive buffers; it does not know whether a message committed to a database or a workflow finished. Application-level flow control must tie into business states like admission, completion, ACKs, and retries.

Do not treat the TCP window as a substitute for pipeline in-flight limits. A socket can buffer incoming bytes rapidly while the application behind it lacks processing capacity.

## 10. Retries and When to Release Permits

When a task hits a transient failure, decide whether a permit represents:

- A specific **attempt**.
- A **logical job** across all retries.
- A slot actively using a specific dependency.

These semantics dictate different release points:

| Model | On Transient Failure | When Permit Releases |
| --- | --- | --- |
| Permit per active attempt | End attempt, enqueue retry into a bounded queue | When the attempt releases the resource |
| Permit per logical in-flight job | Hold slot while job awaits retry | On job success or terminal failure |
| Permit per dependency call | Release slot once dependency request ends | After each dependency call |

Releasing a global outstanding permit immediately on failure and pushing retries to an unbounded queue lets unfinished work exceed the budget. Holding permits across long backoff intervals keeps retry-pending work within the budget while throttling new job intake.

A clean design often separates two budgets:

- Outstanding budget: bounds accepted logical jobs, including retry-pending ones.
- Active attempt budget: bounds concurrent executions or active dependency calls.

Retries need exponential backoff, jitter, retry budgets, and idempotency keys. When a dependency overloads, circuit breakers prevent pointless retry storms.

## 11. Process Crashes, Permit Leaks, and Recovery

If a process dies while holding permits, the coordinator must determine whether those permits remain valid.

### Without Leases

Permits can leak permanently without reliable cleanup. Heartbeats help detect dead processes, though network partitions and false positives must be handled.

### With Leases

Permits expire after a duration if owners fail to renew. The coordinator reclaims capacity. However, fencing is required so stale workers cannot write after losing authority.

### Message Recovery

If a message goes unacked, brokers can redeliver after a consumer crash. The new consumer must:

- Check idempotency keys or versions.
- Restore checkpoints/state accurately.
- ACK only after outputs commit.
- Never assume a message is delivered only once.

### Idempotent Releases

Releasing the same permit multiple times must be safe. The coordinator must verify permit ID and owner/token rather than blindly decrementing an active counter on every release call. Otherwise, duplicate releases inflate available permits and breach global limits.

## 12. Fairness and Per-Tenant Quotas

A shared global queue or permit pool can be monopolized by one tenant, starving other tenants despite their SLAs.

| Mechanism | Purpose |
| --- | --- |
| Per-tenant quota | Cap permits per tenant |
| Reserved capacity | Guarantee a portion of budget for critical traffic |
| Weighted fair scheduling | Allocate capacity by weights |
| Priority queues | Prioritize critical tasks |
| Aging | Boost priority of long-waiting tasks to avoid starvation |
| Per-dependency budget | Stop one task class from exhausting a dependency |

Example global budget of 100:

```text
Tenant A: max 50
Tenant B: max 30
Tenant C: max 20
Global:   max 100
```

If Tenant A uses only 10 permits, can other tenants borrow the remaining 40? Choose between:

- **Hard quota:** quotas are strict ceilings; unused capacity can sit idle.
- **Soft quota:** tenants can borrow spare capacity, yielding when another tenant claims its guaranteed share.

Soft quotas improve utilization yet demand preemption or explicit admission policies.

## 13. Autoscaling and Global Limits

Autoscaling adds processes when queues or latency climb. If each process enforces a fixed local limit, total concurrency scales with process count and can overwhelm downstream dependencies.

```text
4 processes x 25 local permits = 100
8 processes x 25 local permits = 200
16 processes x 25 local permits = 400
```

If a database sustains only 120 concurrent operations, scaling out must not push the global database budget to 400.

Design strategies:

- Fix the global dependency budget to downstream capacity.
- Allocate quotas or leases across active processes.
- On scale-out, draw from remaining budget or redistribute quotas.
- On scale-in, reclaim quotas from terminating processes during graceful shutdown.
- Raise the global budget only with evidence that dependency capacity increased accordingly.

Autoscaling workers and scaling dependency capacity are separate concerns.

## 14. Java Example: Shared Permit Issuer Across Multiple Processes

The Java 17 example below simulates three processes sharing one coordinator. The coordinator enforces a global limit and issues permits atomically. Processes admit work only upon receiving a permit; upon completion, permits are released.

In the example, processes are objects inside one JVM so it runs standalone without external services. **This is a semantic illustration, not a real distributed coordinator.** In multi-machine deployments, `GlobalPermitCoordinator` must be replaced with shared storage/services offering atomic operations and fault recovery.

```java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;

public class GlobalInFlightLimitDemo {
    record Permit(long id, String owner) {}

    static final class GlobalPermitCoordinator {
        private final int limit;
        private final AtomicLong nextId = new AtomicLong(1);
        private final Map<Long, Permit> active = new LinkedHashMap<>();

        GlobalPermitCoordinator(int limit) {
            if (limit <= 0) {
                throw new IllegalArgumentException(
                        "limit must be positive");
            }
            this.limit = limit;
        }

        synchronized Permit tryAcquire(String owner) {
            if (active.size() >= limit) {
                return null;
            }
            Permit permit = new Permit(nextId.getAndIncrement(), owner);
            active.put(permit.id(), permit);
            return permit;
        }

        synchronized boolean release(Permit permit) {
            Permit current = active.get(permit.id());
            if (current == null || !current.equals(permit)) {
                return false; // Unknown or already released.
            }
            active.remove(permit.id());
            return true;
        }

        synchronized int inFlight() {
            return active.size();
        }

        int limit() {
            return limit;
        }
    }

    static final class ProcessWorker {
        private final String processId;
        private final GlobalPermitCoordinator coordinator;

        ProcessWorker(
                String processId,
                GlobalPermitCoordinator coordinator) {
            this.processId = processId;
            this.coordinator = coordinator;
        }

        Permit admit(String taskId) {
            Permit permit = coordinator.tryAcquire(processId);
            if (permit == null) {
                System.out.println(processId + " rejected " + taskId
                        + " (global limit reached)");
                return null;
            }
            System.out.println(processId + " admitted " + taskId
                    + " permit=" + permit.id()
                    + " inFlight=" + coordinator.inFlight());
            return permit;
        }

        void complete(String taskId, Permit permit) {
            boolean released = coordinator.release(permit);
            System.out.println(processId + " completed " + taskId
                    + " released=" + released
                    + " inFlight=" + coordinator.inFlight());
        }
    }

    public static void main(String[] args) {
        GlobalPermitCoordinator coordinator =
                new GlobalPermitCoordinator(3);

        ProcessWorker processA =
                new ProcessWorker("process-A", coordinator);
        ProcessWorker processB =
                new ProcessWorker("process-B", coordinator);
        ProcessWorker processC =
                new ProcessWorker("process-C", coordinator);

        Permit a1 = processA.admit("task-1");
        Permit b1 = processB.admit("task-2");
        Permit c1 = processC.admit("task-3");

        processA.admit("task-4"); // Rejected: global budget is full.

        processB.complete("task-2", b1);
        Permit a2 = processA.admit("task-4"); // Capacity is available.

        processA.complete("task-1", a1);
        processC.complete("task-3", c1);
        processA.complete("task-4", a2);

        System.out.println("finalInFlight=" + coordinator.inFlight()
                + "/" + coordinator.limit());
    }
}
```

Save as `GlobalInFlightLimitDemo.java`, compile, and run on JDK 17+:

```text
javac GlobalInFlightLimitDemo.java
java GlobalInFlightLimitDemo
```

Output:

```text
process-A admitted task-1 permit=1 inFlight=1
process-B admitted task-2 permit=2 inFlight=2
process-C admitted task-3 permit=3 inFlight=3
process-A rejected task-4 (global limit reached)
process-B completed task-2 released=true inFlight=2
process-A admitted task-4 permit=4 inFlight=3
process-A completed task-1 released=true inFlight=2
process-C completed task-3 released=true inFlight=1
process-A completed task-4 released=true inFlight=0
finalInFlight=0/3
```

### Example Analysis

- All three `ProcessWorker` instances share one coordinator, capping total permits centrally.
- `tryAcquire` checks capacity and records the permit within one `synchronized` operation.
- Processes cannot admit `task-4` while three permits are active.
- Once `task-2` finishes and releases, another process can admit new work.
- `release` validates permit ID and owner record; duplicate releases do not decrement the count a second time.

In real distributed deployments, `synchronized` only synchronizes threads inside one JVM. Replace it with an atomic operation in a Redis Lua script, database transaction/conditional update, dedicated coordinator, or equivalent primitive. Add leases/expiry, fencing tokens, owner authentication, durability, and network timeout handling.

## 15. Protocol Pattern for a Distributed Coordinator

A coordinator API might expose:

```text
Acquire(resource, owner, weight, leaseDuration)
  -> GRANTED(permitId, fencingToken, expiresAt)
  -> DENIED(retryAfter)

Renew(permitId, owner, fencingToken, leaseDuration)
  -> RENEWED(newExpiresAt)
  -> LOST

Release(permitId, owner, fencingToken)
  -> RELEASED
  -> ALREADY_RELEASED
  -> NOT_OWNER
```

Required rules:

1. Capacity checks and permit issuance must be atomic.
2. Permit IDs are unique and bound to resource/owner.
3. Releases are idempotent.
4. Lease expiry relies on the authoritative coordinator or storage clock, avoiding dependence on individual worker clocks.
5. Renew succeeds only if the permit still belongs to the owner and the fencing token remains valid.
6. Workers must not initiate side effects before acquisition is confirmed.
7. When a timeout leaves acquire status unknown, workers should query using a request ID/idempotency key rather than unconditionally creating a new reservation.

### Timeouts During Acquire

An acquire request can time out because the response was lost even though the coordinator granted the permit. Retrying acquire as a fresh request can reserve two slots for one logical task. Use a stable acquisition request ID so the coordinator returns the original result on retry, or allow querying permits by owner/request ID.

### Coordinator Unavailable

When the coordinator is unreachable, the system must choose fail-open or fail-closed:

- **Fail-closed:** refuse new work unless capacity is proven available. Protects downstream better at the expense of availability.
- **Fail-open:** continue admitting under local quotas. Preserves availability while relaxing the global limit.

For sensitive dependencies like connection-capped databases, fail-closed is usually safer. For work deferrable in durable queues, items can sit in bounded storage awaiting a permit before execution.

## 16. Graceful Shutdown and Permit Handoff

When a process prepares to stop:

1. Stop accepting new work.
2. Stop requesting new permits or return unused quotas.
3. Let running work complete within a grace period.
4. Commit outputs and ACK messages if completed.
5. Release used permits.
6. After the grace period expires, cancel per policy and let leases/recovery handle unfinished work.

Never release permits for still-executing tasks merely because shutdown started; doing so lets other processes admit extra work while old tasks still consume downstream resources. On forced termination, lease expiry and fencing must prevent stale workers from committing after permits are reassigned.

## 17. Observing In-Flight Limits

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `global_in_flight` | Total permits currently held |
| `global_limit` | Global budget |
| `permits_available` | Remaining grantable capacity |
| `admission_granted_total` | Permit grant count |
| `admission_denied_total` | Permit denial count |
| `permit_hold_duration` | How long permits are held |
| `lease_expired_total` | Expired permit count |
| `lease_renew_failed_total` | Failed renewal count |
| `duplicate_release_total` | Duplicate/invalid release count |
| `in_flight_by_process` | Permit distribution across processes |
| `in_flight_by_tenant` | Permit distribution across tenants |
| `queue_wait_time` | Wait time before obtaining a permit |
| `retry_pending` | Logical jobs awaiting retry |
| `downstream_active_requests` | Actual requests hitting the dependency |

Do not look solely at global counts. Compare them against actual downstream active requests, permit hold duration, and expired leases. If global count is low while the database still overloads, some call paths may be bypassing the admission coordinator.

### Alerts to Configure

- Permit utilization near 100% for prolonged periods.
- Sudden spikes in admission denials.
- Abnormally long permit hold times.
- Rising lease expirations or failed renewals.
- One process/tenant monopolizing most of the budget.
- Global in-flight far lower than downstream active requests.
- Rising retry-pending counts while active throughput drops.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Relying solely on local semaphores | Cluster total scales with process count | Shared budget or sum-controlled static quotas |
| Confusing poll batch size with in-flight limit | Async tasks keep piling up post-poll | Track outstanding tasks until commit/ACK |
| Releasing permits immediately on enqueue | Queues remain uncapped by permits | Hold outstanding permits until terminal states |
| Failing to release on errors | Permit leaks gradually drain capacity | `finally`, idempotent releases, and lease expiry |
| Double releases decrementing counters | Inflated capacity breaches global limits | Atomic per-permit-ID/owner release |
| Old worker writing after lease expiry | Two workers cause duplicate side effects | Fencing tokens and idempotency |
| Unbounded retry queues | Logical backlog blows past budgets | Count retry-pending work or bound retry queues separately |
| ACKing before committing | Crashes can lose work | ACK after durable commits or use appropriate transactions |
| Autoscaling multiplying local quotas | Downstream overloads on scale-out | Independent global dependency budgets decoupled from process count |
| Blindly re-acquiring after coordinator timeout | One task holds multiple permits | Idempotent acquire request IDs |
| Lacking fairness | One tenant consumes all permits | Per-tenant quotas and weighted scheduling |
| Treating TCP flow control as sufficient | Application backlogs still swell | Application-level credits/admission |

## 19. Practice Exercises

### Exercise 1 — Calculating Cluster Limits

A service runs 8 processes, each with a local semaphore of 25 permits. What is the maximum cluster in-flight count under that configuration?

**Hint:** \(8\times25=200\). If downstream only sustains 100, reduce quotas or adopt a global budget of 100.

### Exercise 2 — Choosing Budget Scope

A task sits in a retry queue for 30 seconds before rerunning. If the goal is capping total accepted logical jobs, should the task still occupy a permit?

**Hint:** Yes, if permits represent outstanding logical jobs. If permits only protect active attempts, add a separate outstanding budget so retry queues cannot grow unbounded.

### Exercise 3 — Expired Leases

Worker A holds a lease yet pauses. The lease expires and Worker B acquires a new permit. Worker A wakes up and resumes writing to the database. What mechanism is needed?

**Hint:** Fencing tokens validated by the database/sink, paired with idempotency for side effects. Leases alone do not halt stale workers.

### Exercise 4 — Broker Prefetch

There are 10 consumers, each prefetching 20 messages. Roughly what is the maximum unacked count under this setup?

**Hint:** \(10\times20=200\), assuming each consumer holds its own quota as modeled. This does not automatically cap async tasks spawned outside message delivery.

### Exercise 5 — Coordinator Unavailable

The permit issuer becomes unreachable, yet processes keep admitting tasks under local quotas. Can the global limit still be guaranteed?

**Hint:** No, unless local quotas were pre-allocated and the sum of active quotas is guaranteed not to exceed the global budget. Otherwise, fail-open forfeits the global bound.

### Exercise 6 — ACKs and Commits

A consumer ACKs a message before writing results to the database. What happens if the process crashes between the two steps?

**Hint:** The broker may not redeliver because the message was ACKed, while results remain uncommitted; work can be lost. Commit before ACKing or use transactional/idempotent protocols.

## 20. Global In-Flight Limit Design Checklist

Before deploying, determine:

1. Does in-flight start at admission, enqueue, or execution start?
2. Does it end at success, durable commit, ACK, or terminal failure?
3. Does the budget count logical jobs, attempts, or weighted resource units?
4. Are separate limits needed for outstanding work and active concurrency?
5. Is the scope cluster-wide, per-dependency, per-tenant, or per-partition?
6. Will you use static quotas, a central coordinator, leases, or broker credits?
7. Are acquire and release atomic and idempotent?
8. How are acquire timeouts resolved via request IDs?
9. How are lease expiry, fencing, and stale workers handled?
10. Do retry-pending tasks consume budget?
11. Do ACKs happen strictly after durable commits?
12. Does autoscaling push total quotas past downstream capacity?
13. Does coordinator unavailability fail open or fail closed?
14. Which metrics catch permit leaks, unfairness, and downstream mismatches?

## 21. Summary

**Limiting in-flight work across processes** caps how much accepted work has not yet reached completion. Local semaphores only bound one process; protecting shared resources requires global budgets, sum-controlled static quotas, central admission, leases, or broker credits.

Distinguish outstanding work from active concurrency, define explicit acquire/release boundaries, and coordinate permits with queues, retries, commits, and ACKs. In distributed systems, atomic reservations, idempotent releases, lease expiry, fencing tokens, and idempotency enable safe recovery across crashes and network disruptions.

An effective in-flight limit keeps total load within target capacity, communicates overload clearly, distributes capacity fairly, and prevents retries, autoscaling, or process failures from accidentally breaching system-wide budgets.
