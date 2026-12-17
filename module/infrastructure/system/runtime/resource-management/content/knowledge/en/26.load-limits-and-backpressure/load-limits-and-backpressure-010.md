# Load shedding by saturation level and work priority

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to troubleshoot bottlenecks or leaks. When incoming work exceeds processing capacity, queues, threads, connections, memory, and downstreams begin to saturate. If the service continues accepting every request, wait times climb, timeouts and retries amplify load, and eventually both critical and best-effort requests fail.

**Load shedding** actively rejects, defers, drops, or degrades a portion of work when capacity is insufficient. A sound policy relies on each resource's saturation level and workload priority, preserving capacity needed for critical requests while keeping hard limits intact so the process does not exhaust resources.

## 1. What is load shedding?

Load shedding is the deliberate reduction of load when the system approaches or exceeds sustainable capacity. Rather than letting all requests queue and time out late, the service chooses which work to accept, reject, or degrade.

Common actions:

- Reject new requests before reading bodies or allocating large resources.
- Drop or coalesce retryable background tasks.
- Disable auxiliary features such as prefetch, recommendations, or enrichment.
- Reduce batch sizes, concurrency, or fan-out branches.
- Pause consumers or lower broker prefetch.
- Cancel tasks whose deadlines have expired or are stale.
- Reserve a portion of capacity for critical workloads.

Load shedding is not a cure-all for every incident. If the root cause is a memory leak, deadlock, FD leak, or misconfiguration, shedding can relieve symptoms, but the root cause still requires investigation.

## 2. Distinguishing saturation, overload, and failure

| State | Meaning | Example |
|---|---|---|
| Healthy | Headroom exists and latency is steady | Low queues, idle pool capacity, no CPU throttling |
| Saturation | A resource nears capacity; latency becomes sensitive to load | Rising connection pool pending count, rising GC pressure |
| Overload | Arrival rate exceeds service rate or hard budgets are exhausted | Full queues, rising rejections, request timeouts |
| Failure | Component cannot serve or loses correctness | OOM, process crash, dependency unavailable |

Saturation typically precedes overload. Load shedding should begin in a predictable region before hard limits are breached. Waiting until OOM or file descriptor exhaustion to shed is too late.

## 3. Saturation is multi-dimensional

Do not rely on a single CPU metric for every decision. A service can show low CPU while its connection pool is full; or high CPU while queues stay low and latency stays steady.

| Resource/signal | Saturation signs | Appropriate shedding action |
|---|---|---|
| CPU/container quota | CPU throttling, runnable queues, and service time rising | Cut CPU-heavy jobs, batches, and fan-out |
| Heap/GC | Low heap headroom, allocation rate/GC pauses rising | Reject large payloads, lower decode concurrency, drop cache warm-up |
| Direct/native memory | Direct buffers/RSS rising, allocation failures | Lower streaming/decode concurrency, cap buffer bytes |
| Threads/executors | Active workers at cap, queue age rising | Reject/defer tasks, pause producers |
| Connection pools | Pending acquires and wait times rising | Lower downstream concurrency, shed pool-dependent requests |
| Sockets/FDs | FDs near limit, connect failures rising | Stop connection creation, cap long-lived sessions |
| Disk/temp files | Low disk/inode headroom | Reject uploads/exports, clean up temp files |
| Downstream | p95/p99, 429/503, error rates rising | Open circuit breakers, cut fan-out/retries |
| Queues/backlogs | Oldest task age and queued bytes rising | Drop stale/best-effort, reject new work |

Choose signals reflecting real bottlenecks. For instance, low CPU utilization does not prove capacity remains if worker threads are waiting on the database or connection pool.

## 4. Hard limits and soft thresholds

Distinguish:

- **Hard limit:** a boundary that must never be crossed, such as max direct bytes, max open files, max connections, or queue capacity.
- **Soft threshold:** a warning/throttling threshold ahead of the hard limit, such as 70% queue utilization or shrinking heap headroom.
- **Recovery threshold:** a level below the soft threshold used to turn off shedding once the system stabilizes.

Soft thresholds create headroom to react. Hard limits must still be checked even if an adaptive controller malfunctions.

Illustrative example, not a universal default:

| Saturation level | Example conditions | Policy |
|---|---|---|
| Normal | Queue below 60%, p99 steady, heap/FD headroom healthy | Admit workloads under standard quotas |
| Elevated | Queue 60–75% or a dependency latency rising | Cut best-effort and prefetch, preserve critical |
| High | Queue above 75%, pool pending rising, clear GC pressure | Reject bulk, cut concurrency and fan-out |
| Critical | Queue nearly full, very low heap/FD headroom, or sustained dependency 503s | Admit critical only if hard capacity remains; fail fast otherwise |
| Recovery | Metrics stay below recovery threshold long enough | Ramp load back up gradually, never all at once |

Do not apply one uniform percentage across every resource. 80% queue utilization may be acceptable for tiny tasks; 80% direct memory of a container limit may require earlier intervention.

## 5. Determining saturation state from multiple signals

A controller can combine signals:

- Queue depth, queued bytes, and oldest task age.
- Arrival rate vs. completion/dequeue rate.
- Active workers, runnable threads, and executor rejections.
- Heap headroom, GC pauses, allocation rates, and RSS.
- Direct/native memory and buffer allocation failures.
- Connection pool active/idle/pending, acquire waits, and timeouts.
- CPU throttling, disk usage, FD counts, and downstream errors.
- End-to-end p95/p99 and deadline exceeded rates.

Never sum metrics of different units directly into an arbitrary score. Normalize each metric against its capacity, set per-resource rules, and take the highest saturation level or use a load-tested weighted policy.

### Prioritize signals near hard failure

Hard capacity indicators—such as full queues, direct allocation failures, near-limit FDs, or exhausted connection pools—must have authority to trigger shedding immediately. Latency and error rates are helpful early signals, though they can be skewed by traffic mix or downstreams.

## 6. Overload levels and tiered actions

A multi-level policy sheds load in controlled order:

1. **Normal:** all workloads admitted within rate/concurrency/byte quotas.
2. **Elevated:** disable prefetch, speculative work, and non-essential cache refreshes; lower background concurrency.
3. **High:** reject bulk jobs, shrink batch sizes/fan-out, cap large request payloads, and lower per-destination concurrency.
4. **Critical:** retain essential workloads only within hard capacity; fail fast on normal/bulk/best-effort, open breakers for failing dependencies.
5. **Recovery:** restore tiers with rate ramp-up, jitter, and metric observation.

Ordering must reflect business semantics. A payment system prioritizes transaction commits over reports; a telemetry system may prioritize fresh data over stale data; a search API can return fewer results or omit enrichment.

## 7. Prioritizing work classes

Define explicit workload classes with owners and SLAs:

| Priority class | Examples | Under overload |
|---|---|---|
| P0 – Critical | Transaction commits, core safety actions, control-plane health | Preserve headroom; reject only when hard limits or deadlines cannot be met |
| P1 – High | Primary APIs with strict SLAs | Maintain priority quotas; lower concurrency if needed |
| P2 – Normal | Standard business requests | Enforce rate/concurrency caps; reject under high saturation |
| P3 – Bulk | Exports, batches, reindexing, large imports | Defer, pause, or reject early |
| P4 – Best effort | Prefetch, cache warming, speculative work | Drop/coalesce first |

Do not classify every important request as P0. If everything is critical, priority loses meaning and the system cannot protect anything.

### Priority never bypasses hard safety limits

Critical workloads get priority within their allocated capacity, yet must never exceed max heap, direct memory, FDs, or downstream connection limits. If critical traffic itself exceeds sustainable capacity, fail fast per contract and trigger incident response; you cannot solve it by ignoring hard limits.

## 8. Reserving headroom for critical workloads

To prevent best-effort work from consuming all capacity, reserve a share of quotas for P0/P1:

- Dedicated worker slots or concurrency permits.
- Dedicated byte budgets for critical payloads.
- Separate connection pools/bulkheads for critical dependencies where cost and isolation justify them.
- Dedicated bounded queue classes.
- Minimum rate quotas reserved for control-plane/health paths.

Headroom must be accounted for inside total capacity. If total worker capacity is 100, you cannot reserve 30 for critical while also letting normal traffic use 100 as if they were independent pools.

Do not create a dedicated pool for every priority if it causes waste and fragmentation. You can combine a shared global hard cap with reserved permits and weighted scheduling.

## 9. Load shedding before accepting requests

The best place to shed is prior to heavy resource consumption:

```text
Ingress / headers
      |
      v
Cheap validation + identity
      |
      v
Read saturation state + priority
      |
      v
Admission decision
      |
      +---- reject / defer / degrade
      |
      v
Reserve bytes / worker / destination
      |
      v
Read body / allocate / execute
      |
      v
Complete and release
```

Do not read the full body, decompress, parse object graphs, or borrow connections first and only then check queue saturation. With streaming bodies, pause upstream reads when byte budgets or worker capacity run out.

Authentication and cheap validation remain necessary to apply tenant/priority policies accurately. A lightweight ingress rate limit can run ahead of authentication to protect auth endpoints.

## 10. Shedding by deadline and backlog age

Expired or stale tasks should not keep consuming workers/connections. As saturation rises:

- Reject new tasks if remaining deadline cannot cover queue wait + minimum useful execution + response reserve.
- Drop tasks past TTL before workers start them.
- Coalesce refreshes for the same key to retain only the newest task.
- Favor tasks with tighter deadlines that still have enough time to finish.
- Never blindly prioritize tasks with tight deadlines that can no longer finish.

Queue age is often more informative than depth alone. A queue of 50 tasks whose oldest age is 20 seconds can be far worse than 500 freshly enqueued tasks on a high-throughput service.

## 11. Drop, reject, defer, and coalesce

| Action | Meaning | When to use | Risks to manage |
|---|---|---|---|
| Reject | Refuse new operation | Sync requests without remaining capacity | Client retry storms without guidance |
| Drop | Discard work deemed non-essential | Best-effort or reconstructible data | Data loss if classification semantics are wrong |
| Defer | Move work to run later | Bulk/background work that can wait | Durable queues/disks can fill |
| Coalesce | Merge equivalent operations | Cache refreshes, latest-state updates | Merge semantics must be well-defined |
| Degrade | Return less complete results | Optional enrichment/extra fields | Reduced response quality |
| Cancel | Stop already-accepted work | Stale tasks or unneeded fan-out | Must clean up only when consumers genuinely stop |

Never drop payments, audits, commands, or critical events without durability/idempotency contracts. Distinguish rejections from drops in metrics.

## 12. Graceful degradation

Graceful degradation cuts request cost while keeping core functionality intact:

- Omit optional recommendations, personalization, or enrichment.
- Reduce record counts, page sizes, or response detail.
- Return cached/stale results if freshness contracts permit.
- Disable image transformations or large previews.
- Reduce fan-out from multiple downstreams down to essential sources.
- Return summaries instead of full details.
- Defer auxiliary audits/reports to quota-bounded durable workflows.

Degradation must be designed upfront: callers need to know which fields may be absent, whether data may be stale, and how partial state is represented. Never silently return responses missing critical data.

### Feature flags for overload

Feature flags can toggle auxiliary features based on saturation level. Avoid having every request query slow remote config; cache policies in-process with safe fallbacks and clear versioning. Flags must never disable validation, authorization, or data invariants.

## 13. Bulkheads by dependency and workload

Bulkheads divide capacity into isolated compartments so a slow dependency cannot exhaust the service's threads/connections:

- Per-destination semaphores/concurrency limits.
- Separate executors for blocking I/O, CPU-heavy work, and background tasks.
- Separate queues or quotas for bulk work.
- Connection pool/client isolation when dependencies have distinct capacities and failure modes.

Bulkheads contain blast radius without increasing total capacity. Total permits, threads, queues, connections, and memory across all bulkheads must still fit inside the service budget.

Never create an isolated executor per tenant or request. Executors/queues are resources themselves and can become a leak/cardinality problem.

## 14. Probabilistic and proportional load shedding

As the system approaches saturation, you can reject a fraction of normal requests rather than waiting for queues to hit hard caps. For instance, ramp up rejection probability with queue utilization or latency:

- Below soft threshold: zero probabilistic shedding.
- Elevated zone: shed a small fraction of P2/P3.
- High zone: raise P2 rejection fraction, halt P3/P4.
- Critical: allow only headroom-reserved workloads within hard capacity.

Probabilistic shedding reduces synchronized rejections across replicas via per-instance randomized decisions, though policies must remain consistent across workloads and tenants. For side-effecting operations, rejection decisions must precede side effects; never drop responses after committing.

Never use random shedding to replace hard caps. When resources are exhausted, reject deterministically.

## 15. Hysteresis to prevent flapping

Toggling shedding on above 80% queue usage and immediately off at 79% causes continuous oscillation. Use dual thresholds:

- Enter high saturation when a metric stays above `T_high` over a long enough window or a hard signal fires.
- Exit high saturation when the metric drops below `T_low` (`T_low < T_high`) and remains stable throughout a recovery window.

Illustrative example: enter high mode when queue utilization exceeds 80% for 10 seconds; exit only after staying below 60% continuously for 30 seconds. Hard limits like full queues or direct allocation failures may trigger immediately. Tune durations and thresholds via load tests.

### Smoothing and cooldown

- Use EWMA or rolling windows to filter noise.
- Enforce minimum cooldowns after state transitions.
- Cap the rate of change of concurrency/acceptance rates.
- Preserve hard caps even when metrics drop out.
- When telemetry is missing, fall back conservatively instead of assuming healthy.

## 16. Saturation state machine

Simple state machine example:

```text
                 +------------------+
                 |      NORMAL      |
                 +------------------+
                    | soft threshold
                    v
                 +------------------+
                 |     ELEVATED     |
                 +------------------+
                    | high threshold
                    v
                 +------------------+
                 |       HIGH       |
                 +------------------+
                    | critical signal
                    v
                 +------------------+
                 |     CRITICAL     |
                 +------------------+

Recovery uses lower thresholds and a stable observation window:
CRITICAL -> HIGH -> ELEVATED -> NORMAL
```

Small services do not need complex state machines. What matters is clear transitions, testable policies, and concrete actions per state.

## 17. Example policy by saturation and priority

```java
enum Saturation { NORMAL, ELEVATED, HIGH, CRITICAL }
enum Priority { P0, P1, P2, P3, P4 }
enum Decision { ACCEPT, DEGRADE, DEFER, REJECT }

Decision decide(Saturation state, Priority priority,
                boolean deadlineUsable, boolean hardCapacityAvailable) {
    if (!deadlineUsable || !hardCapacityAvailable) {
        return Decision.REJECT;
    }

    return switch (state) {
        case NORMAL -> Decision.ACCEPT;
        case ELEVATED -> switch (priority) {
            case P0, P1, P2 -> Decision.ACCEPT;
            case P3 -> Decision.DEFER;
            case P4 -> Decision.REJECT;
        };
        case HIGH -> switch (priority) {
            case P0 -> Decision.ACCEPT;
            case P1 -> Decision.DEGRADE;
            case P2 -> Decision.REJECT;
            case P3 -> Decision.DEFER;
            case P4 -> Decision.REJECT;
        };
        case CRITICAL -> priority == Priority.P0
            ? Decision.ACCEPT : Decision.REJECT;
    };
}
```

This is an illustrative policy, not production-ready configuration. `hardCapacityAvailable` must be verified via atomic reservation; checking a metric and allocating afterward still suffers races. `DEFER` is valid only if a durable queue with proper quotas and deadlines exists; otherwise return reject. On Java versions predating switch expressions, express the logic using equivalent switch statements.

In this example, only P0 has reserved capacity in the `CRITICAL` state; P1 is rejected alongside lower classes. Production policies may let P1 continue if a separate reserve has room, provided that capacity is backed by atomic reservations. Real policies must also factor in tenant quotas, destination breakers, estimated cost, remaining deadline, and side-effect types. P0 is still rejected when hard capacity runs out.

## 18. Preventing starvation of low-priority workloads

Priority queues can starve P3/P4 indefinitely if P0/P1 traffic arrives nonstop. Depending on semantics, apply:

- Weighted fair scheduling giving every class a minimum share.
- Priority aging to boost priority over wait time.
- Reserved quotas for critical work and guaranteed minimum shares for normal work.
- Per-class concurrency and queue caps.
- Deadline-based admission to evict stale work instead of letting it clog queues.

Never let aging promote stale or expired tasks ahead of fresh work. Fairness applies only within allocatable capacity; critical safety traffic takes precedence while still obeying hard limits.

## 19. Tenant-aware load shedding

Global saturation may be caused by a single noisy-neighbor tenant. Before shedding system-wide, identify contributing tenants/workloads:

- Per-tenant request rate and concurrency.
- Per-tenant in-flight bytes and queue age.
- Cost per request and rejection history.
- Tenant share across each destination.

Shed over-quota tenants before reducing capacity for other tenants. However, avoid creating separate queues/limiters keyed by unbounded cardinality; use bounded shared accounting or a quota service. Retain global caps so one tenant cannot bypass hard limits by splitting across identities.

## 20. Retry suppression during overload

Retries can multiply load right when a service is saturated. Load shedding must pair with retry suppression:

- Do not immediately retry local admission rejections.
- Return `Retry-After` only when a reasonable retry window can be estimated.
- Use exponential backoff with jitter.
- Bound retry budgets by operation, tenant, destination, and fleet.
- Respect remaining deadlines and idempotency.
- Open circuit breakers when downstreams fail consistently.

HTTP 429 fits quota/rate limits; 503 fits temporary service capacity shortages. Clients must back off; never allow retry storms to compound queue and connection pressure.

## 21. Message brokers and background consumers

When consumers saturate, reduce prefetch or pause partitions/consumers so the broker holds the backlog. Remember brokers also have limits:

- Max message size, retained bytes, and retention time.
- Disk quotas, replication, and dead-letter queue capacity.
- Consumer prefetch/in-flight counts and bytes.
- Max redelivery/retry counts.
- Poison message handling.

Never ack messages before durable work finishes if contracts require at-least-once processing. Never pause indefinitely if broker retention is limited. Shedding background work shifts load onto the broker, so account for disk and lag budgets.

## 22. Autoscaling does not replace load shedding

Autoscaling adds replicas subject to node capacity and scale-up times. It cannot react quickly enough to multi-second bursts and can overload downstreams:

- New replicas warm up connection pools and caches.
- Aggregate connection counts grow with replica counts.
- All replicas may open load simultaneously on scale-out.
- CPU-based scaling can trigger feedback loops if CPU spikes from TLS/reconnect storms.

Enforce local hard caps and fleet-wide dependency quotas. Use rollout pacing, startup jitter, and bounded warm-up. Load shedding protects the window before autoscalers bring additional capacity online.

## 23. Degrading or shedding by stage

Not every request must be rejected outright. Cost can be trimmed stage by stage:

1. **Ingress:** cap headers/bodies, connections, and request rates.
2. **Parse:** cap expanded bytes, depth, item counts, and decode concurrency.
3. **Queue:** drop stale/best-effort items, reject new tasks.
4. **Execution:** shrink batch sizes, concurrency, and fan-out.
5. **Downstream:** reduce destination concurrency, disable optional calls, or open breakers.
6. **Response:** omit enrichment, return cached/partial results where contracts allow.

Earlier shedding saves more resources. Late degradation remains valuable when most work is done but an optional enrichment call slows down.

## 24. Never shed control-plane and essential cleanup

During overload, reserve minimum capacity for:

- Health/readiness and control-plane endpoints.
- Cancellation, shutdown, and resource cleanup.
- Minimal metrics/logging needed for diagnosis.
- Authentication/authorization required to protect the service.
- Small circuit breaker probes and recovery coordination.

If health endpoints get stuck behind a full worker pool, orchestrators may judge processes unhealthy and trigger cascading restarts. Dedicate small, bounded executor/connection paths for the control plane without letting them exceed hard resource caps.

## 25. Observability for saturation-aware shedding

Monitor saturation states, workload classes, and shedding actions:

| Metric | Meaning |
|---|---|
| Saturation state by resource | Which resource is elevated/high/critical |
| Accepted/rejected by priority | Policy impact per class |
| Shed/degraded/deferred count | Actions executed |
| Queue depth/bytes/oldest age | Backlog and waiting delay |
| Active concurrency by class | Workloads holding workers/connections |
| CPU throttling and runnable queue | Actual CPU pressure |
| Heap headroom/GC/direct memory | Memory pressure |
| Pool pending/acquire wait | Downstream resource pressure |
| FD/disk headroom | OS limits |
| End-to-end p95/p99/deadline failures | Caller-experienced quality |
| Retry attempts and breaker state | Retry amplification and dependency health |
| Recovery time/state transitions | Time to exit overload and oscillation |

Use controlled-cardinality labels like route class, workload class, destination, or tenant tier; avoid raw user IDs, request IDs, or full URLs.

### Recommended alerts

- Prolonged `CRITICAL` saturation state.
- Unusual spikes in P0/P1 rejections.
- P3/P4 not being shed despite `HIGH` queues.
- Queue age rising while dequeue rate falls.
- CPU throttling or GC pressure rising alongside deadline failures.
- Rising pool pending counts alongside rising downstream 429/503s.
- Retry rates climbing after local admission rejections.
- Recovery states flapping due to missing hysteresis.
- Health/control-plane endpoints impacted by data-plane workloads.

## 26. Investigation workflow when load shedding triggers

1. Identify which resource dimension saturated first.
2. Check state transitions, thresholds, and time spent in each state.
3. Compare arrival rate, completion rate, queue age, and service times.
4. Break down rejections/degradations by priority, tenant, and route.
5. Check downstream latency, pool pending counts, breakers, and retry amplification.
6. Check CPU throttling, heap/GC, direct memory, FDs, and disk headroom.
7. Confirm hard limits remain enforced and reservations are released properly.
8. Verify control-plane/cleanup retain dedicated capacity.
9. When easing shedding, open load incrementally and monitor recovery.
10. Post-incident, update cost models, thresholds, priority semantics, and load tests.

Do not look solely at shed request rates. If only P4 is dropped yet P0/P1 still time out on a shared dependency, add destination bulkheads or quotas.

## 27. Testing load shedding

Tests should cover:

1. Normal load, short bursts, and sustained overload.
2. CPU saturation, container throttling, and CPU-heavy workloads.
3. Heap/direct memory pressure and large payloads.
4. Thread/queue saturation and worker slowdowns.
5. Connection pool exhaustion and downstream 429/503s.
6. FD/disk saturation and resource acquisition failures.
7. Priority mix: P0/P1/P2/P3/P4 concurrently.
8. A noisy-neighbor tenant vs. low-volume tenants.
9. Deadlines expiring in queues and cancellation.
10. Retry storms and open/half-open circuit breakers.
11. Adaptive state transitions, hysteresis, and telemetry loss.
12. Autoscaling/rolling deploys and connection warm-up.
13. Control-plane health when data-plane queues are full.
14. Recovery ramp-up after load subsides.

Measure useful throughput, p95/p99, rejections by priority, peak memory/FDs/connections, queue age, downstream health, and recovery time. Verify critical workloads retain headroom and best-effort traffic never breaches hard caps.

## 28. Comprehensive example: reporting API during peak hours

A service provides both transactional APIs and report exports. Report exports are CPU-heavy, read lots of data, and hold large buffers; transactional APIs require low latency. As traffic spikes:

1. Queue age and CPU throttling rise; the controller shifts from `NORMAL` to `ELEVATED`.
2. Prefetch/cache warming shuts off and background report concurrency drops.
3. In `HIGH`, new exports defer to a durable queue with disk/retention quotas.
4. Worker/connection headroom is preserved for transactional APIs.
5. If database connection pool pending climbs, per-destination concurrency drops; reports cannot exhaust the pool.
6. In `CRITICAL`, normal requests that cannot meet deadlines are rejected, admitting critical traffic only within hard capacity.
7. When load drops, wait below the recovery threshold long enough before ramping report concurrency back up in steps.
8. Monitor report backlog/oldest age so stale jobs are not retained indefinitely.

Policies must state whether transactional APIs can serve cached/stale data and how long reports may be deferred. Never hold a database connection lease for a report while the job sits in a durable queue.

## 29. Review checklist

When reviewing load shedding policies, verify:

1. Is saturation evaluated across CPU, heap, direct memory, threads, queues, pools, FDs, disk, and downstreams?
2. Do soft thresholds leave enough headroom ahead of hard limits?
3. Do hard caps remain enforced in every saturation state?
4. Do workload classes have clear owners, semantics, and SLAs?
5. Is capacity reserved for critical/control-plane traffic without exceeding global caps?
6. Are best-effort/bulk workloads shed or deferred before normal/critical?
7. Are deadlines, queue age, and stale tasks evaluated prior to acceptance?
8. Do reject/drop/defer/coalesce/degrade have clear semantics and cleanup?
9. Are hysteresis, smoothing, cooldown, and conservative fallbacks present when metrics drop out?
10. Do post-rejection retries enforce backoff/jitter and retry budgets?
11. Are tenant fairness and noisy neighbors controlled?
12. Do per-destination bulkheads prevent one dependency from bringing down the service?
13. Could autoscaling and warm-up amplify load?
14. Do control-plane, health, cancellation, and cleanup retain capacity?
15. Do metrics track saturation states, accepted/rejected by priority, and recovery times?
16. Do load tests cover critical/best-effort mixes and degraded dependencies?

## 30. Key takeaways

- Load shedding proactively cuts or rejects work when saturated to protect remaining capacity.
- Saturation is multi-dimensional; low CPU does not mean queues, heap, connection pools, FDs, or downstreams are healthy.
- Use soft thresholds to react early and hard limits for absolute safety; never wait for OOM or full queues to shed.
- Classify workloads P0–P4 by semantics/SLA; best-effort and bulk are normally deferred/dropped first.
- Priority never bypasses hard resource caps; critical traffic still requires admission.
- Reserve headroom inside the total budget; never issue overlapping quotas.
- Shedding should precede large buffers, connection leases, and CPU-heavy processing.
- Use deadlines, queue age, and stale-work detection to avoid processing valueless tasks.
- Graceful degradation preserves core functions by dropping enrichment or reducing output under clear contracts.
- Hysteresis, smoothing, and cooldown stop policies from flapping; fall back conservatively when metrics are missing.
- Retry suppression, backoff/jitter, and circuit breakers prevent overload amplification.
- Tenant fairness, bulkheads, and fleet-wide quotas limit blast radius.
- Preserve minimum capacity for health/control-plane, cancellation, and cleanup.
- Track rejections by priority, saturation state, queue age, p95/p99, resource headroom, and recovery time.

Saturation- and priority-aware load shedding lets services protect essential work when capacity is constrained. When saturation is measured across all dimensions, workloads have clear semantics, hard limits hold firm, and recovery is damped with hysteresis, the system can shed non-essential load while preserving availability and safe recovery.
