# Autoscaling on Saturation Signals and Downstream Limits

## Objectives

Autoscaling adjusts replica counts to match load demand. For JVM applications, scaling on CPU alone is often insufficient: a service can saturate on executor queues, connection pools, heap, request concurrency, or wait time while CPU stays low because threads are blocked. Conversely, high CPU can stem from a slow dependency or a retry storm, where adding replicas sends even more requests into an already overloaded dependency.

A safe strategy must observe both sides:

- **Service saturation:** does the service still have capacity to accept work, or is it running short on workers, queues, connections, CPU, or memory?
- **Downstream headroom:** do databases, HTTP dependencies, brokers, or external quotas still have room to absorb extra load?

Autoscaling should increase replicas only when added capacity can process more work without breaching resource limits and quotas at downstream layers.

After this lesson, learners can:

- Distinguish utilization, saturation, throughput, and latency.
- Select autoscaling metrics matching actual bottlenecks.
- Understand the HPA control loop, metric types, and desired replica calculations.
- Scale on queue depth, queue age, concurrency, and request rate.
- Combine CPU/memory metrics with custom or external metrics.
- Calculate total downstream concurrency and connection budgets across replicas.
- Recognize when scaling out amplifies overload.
- Design scale-up/scale-down policies with stabilization.
- Handle JVM startup, JIT warm-up, cache warm-up, and readiness.
- Coordinate HPA with admission control, bulkheads, circuit breakers, and retry budgets.
- Test autoscaling under rising load, falling load, and dependency degradation.

Examples use Kubernetes HPA v2 and hypothetical metrics. Exact metric names, adapters, and behaviors depend on cluster, monitoring stack, JDK, and workload; verify on the actual environment.

## 1. What Problem Does Autoscaling Solve?

A service needs enough replicas to handle current load plus headroom for bursts. Too few replicas drive up latency and queues; too many replicas inflate costs, connections, memory, and downstream load.

Autoscaling attempts to keep an operational signal near a target by changing replica counts:

~~~text
Incoming load
     |
     v
Service replicas
     |
     +----> Observe saturation metrics
     |
     +----> Observe downstream headroom
                    |
                    v
             Scaling controller
                    |
                    v
          Desired replica count
                    |
                    v
          Scheduler / new Pods
                    |
                    v
             Added capacity
~~~

Autoscaling is a control loop with lag. Metrics must be scraped, aggregated, and evaluated; Pods must be scheduled, images started, and applications warmed to readiness. Scale-out cannot act as an instant reaction to individual requests.

## 2. Utilization, Saturation, Throughput, and Latency

These signals describe distinct aspects:

| Concept | Question | Example |
| --- | --- | --- |
| Utilization | How much of a resource is currently used? | CPU 70%, heap 65% |
| Saturation | How much work cannot be served immediately? | Queue depth 200, pending connections 30 |
| Throughput | How much work is the service completing? | 800 requests/second |
| Latency | How long does one unit of work take? | p99 900 ms |
| Errors/rejections | How much work is failing or rejected? | 429, 503, timeouts |

Low CPU utilization does not prove a service has spare capacity. Workers may be waiting on connections, locks, or downstream calls. High CPU also does not prove more replicas are needed if CPU rose due to retries or an already overloaded dependency.

Saturation is often an effective early signal: rising queue wait, pending acquisitions, in-flight counts near caps, or growing rejection counts.

## 3. Choosing Metrics That Reflect Real Bottlenecks

Pick metrics according to workload class:

| Bottleneck | Suggested metrics |
| --- | --- |
| CPU-bound requests | CPU usage, CPU throttling, runnable threads |
| Blocking executors | Active workers, queue depth, queue wait |
| Async dependency calls | In-flight calls, remaining semaphore permits |
| Database | Pending connections, active connections, acquisition wait |
| Message consumers | Queue lag, oldest message age, processing concurrency |
| Memory/GC | Post-GC heap occupancy, allocation rate, GC pauses |
| Downstream quotas | Rate quota usage, 429/503, dependency latency |
| Ingress | Accepted request rate, concurrency, and latency |

Do not pick a metric merely because it already exists on a dashboard. The metric must correlate with capacity to serve additional work and carry stable semantics.

## 4. CPU Autoscaling Has Limits

HPA typically computes CPU utilization relative to a Pod's CPU request. For example, a 70% target means HPA compares average CPU usage against declared requests, not against CPU limits.

CPU targets work well when:

- CPU is the primary bottleneck.
- CPU requests reasonably reflect demand.
- Workload exhibits a stable relationship between CPU and throughput.
- Nodes have capacity to schedule new Pods.

CPU targets can mislead when:

- CPU requests are too low or too high.
- Workloads are predominantly blocking I/O.
- Low CPU limits cause throttling.
- Retry storms spike CPU while downstream services are already saturated.
- JVM startup/JIT warm-up creates brief CPU spikes.

Combine CPU with queueing, latency, and downstream signals to decide scaling actions.

## 5. HPA Control Loop

The Horizontal Pod Autoscaler periodically reads metrics, calculates desired replicas, and updates the workload's scale subresource. The controller does not create Pods directly; Deployments/ReplicaSets and the scheduler execute subsequent steps.

~~~text
Metrics API / Custom Metrics / External Metrics
                    |
                    v
             HPA controller
                    |
                    v
        Calculate desired replicas
                    |
                    v
          Update scale subresource
                    |
                    v
          Deployment / ReplicaSet
                    |
                    v
              New Pods
                    |
                    v
       Scheduler and kubelet startup
                    |
                    v
          Readiness / serving traffic
~~~

HPA is a feedback controller, not a predictive scheduler. It reacts to observed metrics; scrape intervals, metrics adapters, reconciliation, scheduling, and startup all contribute to response time.

## 6. Desired Replicas Formula

For average value or utilization metrics, the basic formula is:

\[
N_{\text{desired}} =
\left\lceil
N_{\text{current}} \times
\frac{M_{\text{current}}}{M_{\text{target}}}
\right\rceil
\]

Where:

- `N_current`: current replica count.
- `M_current`: current metric value per HPA semantics.
- `M_target`: target metric value.

For example, with 4 current Pods, average CPU utilization 90%, and target 60%:

\[
N_{\text{desired}} =
\left\lceil 4 \times \frac{90}{60} \right\rceil
= 6
\]

HPA applies tolerance, stabilization, scaling policies, min/max replicas, and missing-metric handling rules. The formula is a baseline model for direction of adjustment, not a substitute for the exact controller behavior of your Kubernetes version.

## 7. Resource, Pods, Object, and External Metrics

HPA v2 supports multiple metric types:

| Metric type | When to use | Examples |
| --- | --- | --- |
| Resource | Standard Pod resource metrics | CPU, memory |
| ContainerResource | Resources of a specific container in a Pod | App container CPU, excluding sidecars |
| Pods | Custom metrics reported per Pod | In-flight requests per Pod |
| Object | Metrics describing a Kubernetes object | Requests on an Ingress or Service |
| External | Metrics outside specific objects/Pods | Queue lag, broker backlog, global quota usage |

Resource metrics are typically served via Metrics Server. Custom and external metrics require API adapters or compatible integrations, such as Prometheus Adapter or metric systems supporting HPA.

Do not assume declaring a metric in HPA automatically makes it appear. Verify API discovery, adapter availability, and query semantics before deploying.

## 8. Example HPA Using CPU and Queue Metrics

HPA can evaluate multiple metrics; desired replicas are calculated independently per metric, and the controller selects the largest valid result.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: runtime-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: runtime-api
  minReplicas: 3
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
    - type: Pods
      pods:
        metric:
          name: http_in_flight_requests
        target:
          type: AverageValue
          averageValue: "40"
~~~

This example assumes `http_in_flight_requests` is exposed per Pod. If the metric adapter lacks matching labels/series or reports no data for Pods, HPA may fail to compute replicas as intended.

## 9. HPA on Queue Depth

Queue depth is useful when services process asynchronous messages or jobs. However, total queue depth must be interpreted alongside consumer count and throughput.

Example:

- 1,000 pending messages.
- 10 consumer replicas.
- Each replica processes 20 messages concurrently.

A queue depth of 1,000 may represent substantial backlog, yet scaling decisions must check arrival rate, processing rate, message age, and downstream capacity.

If queue depth spikes during a short burst and quickly subsides, scaling may arrive too late. If message age climbs steadily, the service is falling behind the arrival rate.

For queues, oldest message age or estimated time to drain often reflects urgency better than a single depth snapshot.

## 10. Queue Age and Estimated Drain Time

Queue age reveals how long the oldest work item has waited. Estimated drain time can be approximated as:

\[
T_{\text{drain}} =
\frac{Q_{\text{backlog}}}
{\mu_{\text{total}} - \lambda_{\text{arrival}}}
\]

Where:

- `Q_backlog`: number of queued work items.
- `mu_total`: total service rate across consumers.
- `lambda_arrival`: arrival rate.

This formula is meaningful only when `mu_total` exceeds `lambda_arrival` and rates are relatively steady. If arrival rate matches or exceeds service rate, the queue will not drain on its own.

Scaling consumers helps when downstream has headroom and service rate scales with replicas. If consumers are bottlenecked by a database with a fixed connection quota, adding consumers may only pile up pending connections.

## 11. Scaling on In-Flight Concurrency

For request services, in-flight count reflects active work holding resources. You can target an average per Pod:

~~~text
desired replicas =
ceil(total in-flight requests / target in-flight per Pod)
~~~

For example, 600 active requests with a target of 40 requests/Pod:

\[
N_{\text{desired}} = \lceil 600 / 40 \rceil = 15
\]

The metric must be defined consistently: does it count admitted requests, executing requests, or queued requests too? Do not mix distinct states.

If requests hold resources longer because downstream is slow, rising in-flight counts can signal dependency saturation. Do not scale blindly on in-flight counts without checking downstream services.

## 12. Scaling on Latency and SLOs

p95/p99 latency stays close to user experience, yet is often noisy and sensitive to downstream delays. HPA needs metrics that aggregate stably, whereas percentiles can fluctuate sharply with sample size.

You can use:

- Queue wait duration.
- Request concurrency.
- SLO burn rate or smoothed latency thresholds.
- Accepted throughput vs. capacity.
- Rejection rates.

Latency serves well as a guardrail or supplementary signal. Avoid scaling directly off a short-window percentile when sample counts are small or traffic fluctuates widely.

## 13. Saturation Must Be Read Alongside Throughput

A service with high queue depth whose throughput is also climbing rapidly may be absorbing a burst cleanly. A service with climbing queue depth and flat throughput indicates capacity cannot keep up.

Track simultaneously:

- Arrival rate.
- Accepted rate.
- Completed rate.
- Queue depth and queue age.
- In-flight operations.
- Rejection/timeout rates.
- Service time.

If arrival rate stays above completed rate over extended periods, backlogs grow. Scale-out helps only if adding replicas raises completed rate without pushing downstream services past capacity.

## 14. Downstream Headroom Is a Prerequisite for Scale-Out

A service itself may have room while its dependency is already saturated. Examples:

- Database connection pool is full.
- Database CPU or I/O latency spikes.
- HTTP provider returns 429.
- Search service shows high queue wait.
- Message broker throttles producers.

Adding replicas in this scenario can raise aggregate request pressure on the dependency and worsen the outage.

~~~text
                  Service saturation?
                         |
                 +-------+-------+
                 |               |
                No              Yes
                 |               |
          Do not scale       Check downstream
                                 |
                         +-------+-------+
                         |               |
                      Headroom         Saturated
                         |               |
                     Scale out      Shed / limit /
                                    circuit break
~~~

Downstream headroom must be evaluated against quotas and total callers, not solely from a single replica.

## 15. Calculating Total Downstream Concurrency

If each replica can issue up to `C` concurrent operations to a dependency and `N` replicas exist:

\[
C_{\text{downstream total}} =
N \times C_{\text{per replica}}
\]

If one request fans out `F` concurrent operations, per-request limits can produce:

\[
C_{\text{downstream total}} \leq
N \times C_{\text{request}} \times F
\]

Example:

- 12 replicas.
- 20 concurrent requests per replica.
- Each request spawns up to 3 parallel downstream operations.

Total potential concurrency reaches:

\[
12 \times 20 \times 3 = 720
\]

If the dependency supports only 200 concurrent operations, scaling out to 12 replicas without adjusting bulkheads breaches capacity.

## 16. Connection Pool Budgets as Replicas Grow

Each replica can create its own connection pool. Total maximum connections:

\[
K_{\text{total}} =
N_{\text{replicas max}} \times
K_{\text{pool per replica}}
\]

Account for:

- Deployment rollout surge.
- Workers or migration jobs sharing the database.
- Other services sharing the same database.
- Separate read/write pools.
- Admin/monitoring connections.

For example, 20 replicas with a max pool of 30 can open up to 600 connections. If the database reserves only 250 connections for the service, this configuration is unsafe even if each individual Pod looks reasonable.

## 17. Downstream Signals to Monitor

| Downstream | Headroom signals |
| --- | --- |
| Database | Active/pending connections, query latency, CPU, lock wait, pool timeouts |
| HTTP API | In-flight calls, 429/503, latency, remaining quota |
| Search | Queue wait, concurrent searches, CPU/memory, rejections |
| Message broker | Consumer lag, broker throttling, partition throughput |
| Object storage | Request rate, in-flight transfers, 429/5xx, bandwidth |

Do not rely on error rates alone. Dependencies may show steep latency and queueing increases before returning errors.

## 18. What to Do Under Downstream Saturation?

When a dependency hits quotas or latency breaches thresholds:

- Hold or reduce concurrency calling that dependency.
- Enforce bulkheads and bounded queues.
- Reject early or shed low-priority work.
- Open circuit breakers when failure/slow-call policies trigger.
- Cache or return degraded responses where semantics allow.
- Cut retries and enforce retry budgets.
- Propagate end-to-end deadlines.
- Scale workers only if dependencies have spare capacity.

An autoscaler might scale a service on queue backlog while another controller caps downstream concurrency. Both controllers must be designed together so they do not form opposing feedback loops.

## 19. Per-Replica Bulkheads and Global Quotas

A semaphore inside each JVM bounds only that replica. If each Pod holds 20 permits and Pod count grows from 5 to 20, total permits grow from 100 to 400.

Ways to enforce global bounds:

- Static quota partitioning across max replicas.
- Distributed limiters or coordinators.
- Gateways enforcing shared quotas.
- Leasing/issuing tokens per replica.
- Using a downstream pool/quota that acts as the true shared bottleneck.

Static quotas are simple yet can sit underutilized when replicas are lightly loaded. Distributed quotas are flexible yet add latency and failure modes. Whichever option is chosen, the scaling controller must respect the global downstream budget.

## 20. HPA and CPU Requests

HPA's CPU utilization target is based on CPU request. If requests are too low, usage/request reads artificially high and HPA scales aggressively even while containers have limit headroom. If requests are too high, utilization reads low and HPA fails to scale despite substantial absolute CPU usage.

Example:

| CPU usage | CPU request | Utilization |
| ---: | ---: | ---: |
| 500m | 500m | 100% |
| 500m | 1000m | 50% |
| 500m | 250m | 200% |

Requests must reflect sensible CPU baselines so both the scheduler and HPA receive stable signals. Do not distort requests merely to manipulate HPA targets.

## 21. CPU Throttling and HPA

CPU throttling can pin CPU usage close to quota without fully revealing wait severity. HPA CPU utilization and cgroup throttling counters answer different questions.

If CPU limits are low:

- CPU utilization may read near 100% or high depending on requests.
- Cgroup throttling rises.
- Latency and queue wait rise.
- HPA may scale out as CPU metrics rise.

Scaling out can help when each Pod has adequate quota and nodes have capacity. If every Pod still has an overly tight limit or nodes are out of CPU, scale-out does not fix the bottleneck.

Consider using custom metrics such as throttled-period ratio or throttled time as warning or controlled scaling signals, yet never in isolation. Throttled-period ratio is not the percentage of CPU capacity lost.

## 22. Memory Autoscaling Requires Caution

Memory usage does not drop immediately when scaling out because:

- Every JVM requires its own heap and metaspace.
- Caches duplicate across replicas.
- Direct buffers and thread stacks grow with process count.
- Class metadata and JIT code cache exist in every JVM.
- Every Pod has idle baseline memory.

Scaling on memory can make total cluster memory grow nearly linearly with replicas. If high memory comes from leaks or unbounded caches, scaling out merely replicates the problem.

Use memory metrics to protect Pods and investigate; scale on memory only when workload memory tracks assigned request volume closely and the cluster has headroom.

## 23. JVM Startup and Warm-Up

A brand-new JVM Pod rarely delivers the same throughput as a long-running Pod:

- Class loading and verification.
- JIT compilation and profile collection.
- Cache warm-up.
- Connection pool initialization.
- TLS/session establishment.
- Framework initialization.
- Metadata or query plan loading.

If HPA spawns many new Pods, flooding cold Pods with traffic spikes latency and adds load. Warm-up must be measured, and readiness should activate only when the Pod can serve its contract.

Do not let startup/readiness probes check only whether the process is alive. Check essential dependencies and initialization status, while avoiding readiness dependencies on every optional downstream service that could pull all Pods out of rotation simultaneously.

## 24. Readiness, Startup, and Scale-Out Delay

Time until new capacity is genuinely ready comprises:

\[
T_{\text{capacity}} =
T_{\text{metrics}} +
T_{\text{HPA}} +
T_{\text{schedule}} +
T_{\text{startup}} +
T_{\text{warmup}} +
T_{\text{ready}}
\]

Components can overlap partially, yet the equation underscores that scale-out carries noticeable latency.

To reduce it:

- Maintain sufficient `minReplicas` for baseline load.
- Use lean images and fast startup paths.
- Bound initial connection creation.
- Perform controlled warm-up.
- Time readiness accurately.
- Configure scaling policies for bursts.

Do not mark `Ready` before handlers can safely accept requests. Nor wait for every cache to fill completely if caches can warm progressively while serving.

## 25. Scale-Up Behavior and Stabilization

HPA v2 allows configuring `behavior`:

- Scale-up policies cap replica growth rate.
- Scale-down policies cap replica reduction rate.
- Stabilization windows prevent oscillation from short-lived metric noise.

Example:

~~~yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    policies:
      - type: Percent
        value: 100
        periodSeconds: 60
      - type: Pods
        value: 4
        periodSeconds: 60
    selectPolicy: Max
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
      - type: Percent
        value: 25
        periodSeconds: 60
    selectPolicy: Max
~~~

This example permits scaling up at the larger of the specified policies and scaling down more slowly. Check Kubernetes version semantics and tune for startup time, workload bursts, and downstream budgets.

## 26. Scale-Down and Graceful Draining

When removing replicas, Pods selected for termination may still be processing requests or messages.

The shutdown sequence should:

1. Mark the Pod ineligible for new traffic.
2. Wait for endpoints/routing to update.
3. Drain in-flight requests within the grace period.
4. Stop consumers from fetching new messages.
5. Complete or negatively acknowledge messages per semantics.
6. Close executors, clients, and connection pools.
7. Exit the process before the termination deadline.

Graceful shutdown must align with `terminationGracePeriodSeconds`, `preStop` hooks, and framework lifecycles. Scaling down too abruptly causes reset requests and redelivered messages.

## 27. Scale-to-Zero and Background Workloads

For queue workers, scale-to-zero can save resources when backlogs are empty. However, watch for:

- Cold start latency.
- Having zero consumers to emit per-Pod metrics.
- Queue metrics needing collection from brokers/external systems.
- Polling or event sources needing to keep controllers active.
- Large bursts arriving before new Pods become ready.

KEDA or event-driven scalers can scale on queue metrics if installed and configured. Distinguish scaler responsibilities from HPA and verify adapters/control loops inside the cluster.

Do not scale-to-zero for low-latency request paths if cold start breaches SLOs.

## 28. Cluster Capacity and Pending Pods

HPA can raise desired replicas while the scheduler fails to find nodes with sufficient resources. Pending Pods add zero serving capacity.

Check:

- Node allocatable CPU/memory.
- Pod requests and summed requested resources.
- Pod topology/affinity/anti-affinity.
- Taints/tolerations.
- Zone capacity.
- Cluster Autoscaler or node provisioning delays.
- Namespace quotas and Pod count limits.

Application autoscaling and cluster autoscaling are two separate control loops. Ensure the cluster can provision node capacity within the timeframe the workload tolerates.

## 29. Scale-Out Can Worsen Downstream Overload

Suppose each Pod makes up to 50 concurrent database calls. Scaling from 4 to 12 Pods raises potential concurrency from 200 to 600 calls.

If the database handles only 250 concurrent calls, scaling out breaches the limit.

When the database is saturated:

- Do not raise per-Pod connection caps.
- Maintain global database concurrency budgets.
- Shrink queues or reject heavy requests.
- Cache reads where appropriate.
- Optimize queries and transaction durations.
- Scale the service only when it lowers per-request CPU or distributes bottlenecks without pushing DB load past its cap.

Scale-out rarely lowers load per dependency. It usually increases the number of callers capable of generating downstream operations.

## 30. End-to-End Capacity Model

A simple model:

\[
N_{\text{service}} \leq
\min(
N_{\text{CPU}},
N_{\text{memory}},
N_{\text{database}},
N_{\text{HTTP}},
N_{\text{queue}}
)
\]

Each `N` is the maximum replica count supported by its respective constraint.

Example:

| Constraint | Max replicas per budget |
| --- | ---: |
| CPU/node capacity | 20 |
| Memory/cluster capacity | 16 |
| Database global concurrency | 10 |
| HTTP provider quota | 14 |
| Queue partition parallelism | 12 |

Safe replica cap must not exceed 10 if all numbers share the same workload assumptions. This is a simplified model; also include other callers, surge, and headroom.

## 31. Max Replicas and Rollout Surge

HPA `maxReplicas` is not always the absolute peak Pod count at every instant. Deployment rolling updates can add surge Pods per `maxSurge` while old Pods are still terminating.

Calculate downstream budgets across:

- HPA `maxReplicas`.
- Deployment `maxSurge`.
- Pod termination/draining overlap.
- Jobs, `CronJob`s, and migrations.
- Other services sharing the dependency.

If `maxReplicas` is 20 and `maxSurge` permits an extra 25%, additional Pods can exist during rollouts. Local connection pools or bulkheads must be sized against maximum concurrent Pods, not merely desired replicas.

## 32. Autoscaling and Tenant Fairness

Scaling on aggregate traffic may serve large tenants well yet expose small tenants to degradation if one tenant generates a massive backlog.

Combine:

- Per-tenant rate/concurrency limits.
- Weighted fair queues.
- Reserved capacity for critical workloads.
- Queue partitioning by tenant class.
- Autoscaling on aggregate saturation while maintaining global tenant quotas.

Avoid creating a separate Deployment per tenant unless strict isolation requires it; that inflates cluster object counts and baseline resource footprints.

## 33. Which Signal Should Drive Scaling When Multiple Metrics Exist?

You can combine:

- CPU utilization.
- Queue depth/age.
- In-flight requests.
- Request rate.
- Worker utilization.
- Downstream saturation guardrails.

With multi-metric HPA, the controller typically computes desired replicas per metric and chooses the maximum. That means one climbing metric can trigger scale-out even while a dependency is saturated.

Therefore, downstream saturation is usually best applied as an admission/concurrency guardrail or separate controller logic, rather than merely a second scale-up metric. You can build an external metric expressing usable capacity, yet you must clearly define its semantics and effect on desired replicas.

## 34. Guardrails When Downstream Thresholds Are Hit

A practical strategy:

1. HPA scales replicas on service saturation while downstream has headroom.
2. Bulkheads hold total concurrent dependency calls within budget.
3. Rate limiters protect per-second quotas.
4. Circuit breakers stop calling dependencies when failure/slow-call thresholds trip.
5. Admission control rejects or sheds low-priority work.
6. Retry budgets prevent generating extra load.

Enforce guardrails close to where resources are consumed. Do not rely on a single HPA metric to regulate every type of resource.

## 35. Hysteresis and Preventing Flapping

If targets are overly sensitive, HPA can oscillate up and down continuously:

- Scaling up drains queues.
- Metrics drop immediately.
- Scaling down happens too soon.
- Queues spike back up.

Countermeasures:

- Scale-down stabilization windows.
- Scale-up/down rate policies.
- Suitable metric aggregation windows.
- `minReplicas` covering baseline.
- Queue age or smoothed latency as stabler signals.
- Workload-appropriate cooldown/warm-up periods.

Do not over-smooth metrics to the point where scaling reacts too late. Pick windows based on burst duration, startup time, and SLOs.

## 36. Missing Metrics and Metric Pipeline Failures

When custom metrics lack data:

- HPA may be unable to calculate desired replicas.
- A failing metric can alter controller scaling behavior unexpectedly.
- Metric adapters may be unavailable or return stale values.
- Newly started Pods may lack series before receiving traffic.

Design fallbacks:

- Maintain a safe `minReplicas`.
- Alert when metrics APIs/adapters fail.
- Never interpret missing metrics as zero load.
- Verify label matching and series lifecycles.
- Keep CPU/resource fallback metrics where appropriate.

The metrics pipeline is itself a dependency of autoscaling. Monitor it directly.

## 37. Metric Cardinality and Aggregation

Do not emit autoscaling metrics keyed by raw user ID, tenant ID, or request ID. High cardinality exhausts monitoring memory and slows queries.

Aggregate by:

- Service.
- Route template.
- Workload class.
- Dependency name.
- Tenant tier.
- Queue or partition group.

If per-tenant fairness is needed, keep per-tenant state inside limiters in the appropriate tier; autoscalers should generally use aggregate metrics to size total capacity.

## 38. JVM Warm-Up and the Autoscaling Loop

A fresh JVM may need time to:

- Load classes and initialize frameworks.
- JIT-compile hot methods.
- Warm caches and connection pools.
- Build profiles and optimize code.
- Complete initial GC cycles.

During warm-up, CPU usage can jump before throughput catches up. If HPA watches CPU alone, it may spawn even more Pods, putting multiple JVMs into warm-up together and worsening CPU bursts.

Mitigations:

- Configure appropriate startup/readiness probes.
- Measure warm-up duration.
- Use `minReplicas` for baseline load.
- Use separate startup CPU metrics if warm-up needs isolation.
- Do not send full traffic before Pods turn `Ready`.

Do not discard CPU metrics entirely just because of warm-up; combine stabilization and readiness to prevent overreaction.

## 39. Connection Pool Warm-Up and Thundering Herds

When many new Pods start simultaneously, they may all at once:

- Open database connections.
- Handshake TLS sessions.
- Load caches.
- Call config/identity services.
- Run health checks.

This is a startup thundering herd. It can overload dependencies right when the autoscaler is trying to recover.

Mitigations:

- Limit initial connection creation.
- Use controlled lazy initialization.
- Warm up in batches or with jitter.
- Enforce global connection budgets.
- Cache shared data at appropriate layers.
- Use readiness so traffic arrives only when ready.

## 40. Scale-Out and Scale-Down by Workload Type

Interactive APIs:

- Scale on concurrency, queue wait, and latency.
- Maintain `minReplicas` to cover cold-start constraints.
- Scale down slowly to avoid churn.

Queue workers:

- Scale on queue age, lag, and drain rate.
- Bound consumer concurrency to downstream limits.
- Can scale-to-zero if cold starts are acceptable.

Batch:

- Scale on job counts and storage/database capacity.
- Bound parallelism and tenant fairness.
- Avoid adding replicas if jobs contend on a single lock or hot table.

## 41. Adaptive Concurrency and Autoscaling

Autoscaling adjusts process counts; adaptive concurrency adjusts concurrent operations per process or across the service.

Both mechanisms can cooperate:

- HPA adjusts replicas based on saturation.
- Adaptive concurrency lowers in-flight limits when downstream latency climbs.
- Global quotas protect dependencies.
- As headroom returns, concurrency ramps up gradually.

Do not let HPA add replicas while each replica simultaneously raises its own concurrency without a global cap. Total potential load would grow by the product of both controllers.

## 42. Circuit Breakers Are Not Autoscalers

A circuit breaker pauses calls to a dependency when failures/slow calls exceed a threshold. It adds no capacity and does not replace HPA.

When a breaker opens:

- Queue-driven HPA may try to spawn more consumers.
- Yet new consumers will hit the exact same open breaker.
- If queues hold retryable background jobs, buffering backlog may make sense.
- For interactive requests, returning degraded responses or failing fast may be preferable to queueing.

Explicitly define queue retention, retry schedules, and admission while breakers are open.

## 43. Capacity Signals and SLOs

Autoscaling should target SLOs without treating a single latency threshold as absolute truth.

For example:

- p99 latency exceeds SLO for 5 minutes.
- Queue age exceeds 2 minutes.
- Worker utilization exceeds 85%.
- Downstream latency remains below threshold.
- Node capacity suffices to schedule Pods.

When conditions hold, scale up per policy. If downstream latency exceeds thresholds or quotas near exhaustion, hold global caps and shed load.

Burn rates can flag rapid SLO consumption, yet scaling actions still require root-cause classification.

## 44. Example HPA Configuration with Stabilization

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: runtime-worker
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: runtime-worker
  minReplicas: 2
  maxReplicas: 20
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 30
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 5
          periodSeconds: 60
      selectPolicy: Max
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
        - type: Percent
          value: 20
          periodSeconds: 60
      selectPolicy: Max
~~~

This is an illustrative configuration. Choose min/max and policies based on cluster capacity, downstream quotas, startup time, and workload profiles. HPA has no native awareness of database or provider limits; place caps and guardrails at their respective layers.

## 45. Runbook When HPA Scales Yet Latency Does Not Drop

1. Check desired replicas vs. actual ready replicas.
2. Check for Pending Pods and node capacity.
3. Check startup/warm-up duration.
4. Inspect CPU, throttling, queues, and in-flight counts per Pod.
5. Inspect downstream latency, quotas, connection pools, and rejections.
6. Calculate total downstream concurrency across actual replicas and surge.
7. Verify HPA metrics are not stale/missing or misaggregated.
8. Check for retry amplification and duplicate work.
9. Hold bulkheads/global caps and shed low-priority load if dependencies are saturated.
10. Increase `maxReplicas` or concurrency only after end-to-end capacity is confirmed.

If actual ready replicas lag behind desired, raising `maxReplicas` will not fix scheduling/startup bottlenecks.

## 46. Runbook When Autoscaling Oscillates

1. Inspect metric windows and scrape intervals.
2. Review scale-up/down events on a timeline.
3. Check stabilization windows and scaling policies.
4. Check warm-up, readiness, and Pod termination durations.
5. Verify whether queue depth reflects genuine backlog or brief bursts.
6. Check for missing HPA metrics or adapter lag.
7. Tune smoothing/stabilization incrementally.
8. Load test with repeated ramp-ups and ramp-downs.

Do not set excessively long stabilization windows to mask broken metrics. Fix metric semantics and pipelines first.

## 47. Runbook When Downstream Saturates During Scale-Out

1. Identify which dependency hit its quota.
2. Check latency, errors, 429/503, in-flight counts, and connection waits.
3. Compute total potential calls from actual replicas and fan-out.
4. Hold or lower global downstream concurrency.
5. Reduce per-replica permits if global quotas multiplied with replicas.
6. Halt unnecessary retries and check circuit breakers.
7. Tighten admission or shed best-effort workloads.
8. Scale the service only when work can proceed without exceeding dependency budgets.
9. Confirm dependency recovery before gradually reopening quotas.

## 48. End-to-End Autoscaling Testing

Tests should cover:

- Ramp-up from low load to peak.
- Short bursts above baseline.
- Extended ramp-down.
- CPU-bound workloads with throttling.
- Blocking I/O workloads with low CPU.
- Queue backlogs and oldest message age.
- Database connection caps being reached.
- HTTP downstreams returning 429/503 or spiking latency.
- HPA scale-out during slow Pod startup.
- Rolling update surge coinciding with HPA scale-up.
- Nodes short on capacity causing Pending Pods.
- Metric adapters unavailable or returning missing series.
- Scale-down while requests/messages are in flight.
- JVM warm-up and cache initialization.
- Retry storms and open circuit breakers.

Measure accepted/completed throughput, p95/p99 latency, ready replica counts, queue age, downstream saturation, connection counts, CPU throttling, GC pauses, and rejections. Run long enough to observe both warm-up and scale-down.

## 49. Checklist for Autoscaling on Saturation and Downstream Limits

- [ ] Metrics reflect true bottlenecks rather than average CPU alone.
- [ ] Utilization, saturation, throughput, and latency are distinguished.
- [ ] HPA metric types and adapters are verified on the cluster.
- [ ] CPU utilization targets are understood relative to CPU requests.
- [ ] Queue metrics have clear semantics: depth, age, or drain time.
- [ ] In-flight metrics distinguish queued vs. executing work.
- [ ] Downstream headroom is measured before adding capacity.
- [ ] Total downstream concurrency accounts for replicas, fan-out, and surge.
- [ ] Connection pool budgets stay within database/provider capacity.
- [ ] Global quotas do not scale upward with Pod count.
- [ ] Bulkheads, rate limiters, circuit breakers, and retry budgets work together.
- [ ] Min/max replicas reflect baselines and end-to-end capacity.
- [ ] Scaling policies and stabilization prevent flapping.
- [ ] Startup/readiness probes reflect real JVM warm-up.
- [ ] Connection/cache warm-up avoids thundering herds.
- [ ] The cluster has node capacity to schedule new Pods.
- [ ] Scale-down drains requests/messages and closes resources per lifecycle.
- [ ] Missing metrics and adapter failures have alerts/fallbacks.
- [ ] Metric cardinality is bounded.
- [ ] Runbooks exist for scaling without latency relief and downstream saturation.
- [ ] Load tests include surge, warm-up, throttling, and dependency degradation.

Saturation-driven autoscaling requires knowing both where the service lacks capacity and whether downstream services can absorb additional load. HPA can consume CPU, custom, or external metrics, yet queue age, in-flight counts, pending acquisitions, and rejections typically capture saturation clearer than CPU alone. Before scaling out, compute total downstream concurrency, connection pools, and fan-out across max replicas plus rollout surge. When a dependency saturates, enforce global quotas, apply bulkheads/circuit breakers, curb retries, and shed load instead of adding callers. New JVMs need startup and warm-up; scale-down must drain work. A sound autoscaling policy combines well-defined metric semantics, stabilization, cluster capacity, downstream headroom, and end-to-end load testing.
