# Coordinating Autoscaling with Traffic Ramp Steps

When deploying via Canary or Blue-Green, release teams typically increase the traffic ratio sent to the new version gradually. If traffic grows faster than the machine pool or function can scale out, the new version can become overloaded even when the code has no bugs. Conversely, if the autoscaler reacts only after load increases, metric collection delays, Pod/VM creation, image pulls, and warm-up can cause the system to breach SLOs before new capacity is ready.

This lesson belongs to the **Capacity and Cost** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, the module comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. Learners will coordinate autoscaling with traffic ramp steps, estimate capacity from load and SLOs, calculate scale-out latency, pre-scale the candidate pool, set gates between traffic steps, and control scale-down and costs on Kubernetes or cloud platforms.

## 1. Why Must Autoscaling Be Coordinated with Traffic Ramps?

A traffic ramp is the process of gradually increasing the share of traffic routed to a new version. Autoscaling is the process of adding or removing instances/replicas/concurrency based on load or scheduled forecasts. The two mechanisms have different goals yet directly affect one another:

- The traffic ramp determines how much load is shifted to the candidate and when.
- The autoscaler determines how much capacity is needed to process that load.
- Health gates confirm the candidate has enough Ready instances functioning properly.
- The load balancer/gateway determines which backends actually receive traffic.
- Cluster/VM provisioning supplies the underlying infrastructure to run new capacity.

If traffic increases before the candidate finishes scaling out and warming up, latency and error rates can spike suddenly. If scale-out happens too early or over-provisions, costs rise and resources sit idle. The objective is to have **capacity ready before or alongside each traffic step**, with adequate headroom and the ability to halt ramp-up if signals fail.

### Two Control Loops That Must Coordinate

~~~text
             Release controller
                    |
             Traffic ramp step
                    |
                    v
             Traffic router
                    |
                    v
             Candidate workload
                    |
          +---------+----------+
          |                    |
          v                    v
      Load metrics         Health / SLO
          |                    |
          v                    v
       Autoscaler         Promotion gate
          |                    |
          v                    |
    Add/remove capacity        |
          |                    |
          +------ Ready -------+
                    |
                    v
             Next traffic step
~~~

The autoscaler may increase replica counts, yet the release controller still decides whether to open more traffic. Conversely, the release controller must not raise traffic simply because desired replicas increased; it must wait until instances are actually Ready, warmed, and have enough capacity.

## 2. Distinguishing Types of Autoscaling

Autoscaling can occur across multiple layers. Increasing Pod count does not mean the cluster has available nodes; adding VMs does not mean the load balancer has added them to the backend pool.

| Layer | Scaled Object | Common Mechanism | Latency to Account For |
| --- | --- | --- | --- |
| Application/workload | Pods, containers, or worker replicas | Kubernetes HPA, KEDA, custom controller | Metrics, scheduling, startup, readiness |
| Node/compute | Nodes, VMs, or instance groups | Cluster Autoscaler, cloud Auto Scaling Group | VM provisioning, boot, cluster join, image/cache |
| Serverless concurrency | Concurrent invocations | Platform-managed concurrency, provisioned concurrency | Concurrency allocation, cold start, event polling |
| Database/cache | Connections, read replicas, shards, or capacity tiers | Provider autoscaling or planned adjustments | Replication, warm-up, rebalancing |
| Traffic routing | Backend weights, target pools, or regions | Gateway, load balancer, service mesh | Control-plane propagation, connection draining |

A rollout can be bottlenecked at any layer. For example, HPA scales from 4 to 10 Pods, but the cluster has no free nodes; new Pods stay `Pending` until Cluster Autoscaler provisions nodes. If nodes take several minutes to boot, raising traffic immediately will starve the candidate during that gap.

### Horizontal vs. Vertical Scaling

- **Horizontal scaling:** adding/removing Pods, VMs, or workers. This is the primary way to absorb traffic ramps.
- **Vertical scaling:** increasing CPU/memory for existing instances. This may require restarts or node/VM replacement and is not always fast.
- **Predictive/scheduled scaling:** preparing capacity ahead of expected load or scheduled releases.

Do not treat vertical scaling as a direct substitute for horizontal scaling. A larger instance still has throughput, connection, and failure-domain limits.

## 3. Capacity Modeling by Traffic Share

To coordinate a traffic ramp, estimate the load the candidate will receive at each step. Denote:

- \(\lambda\): total request rate to the service, in requests/second.
- \(p\): traffic share routed to the candidate, from 0 to 1.
- \(\lambda_c\): expected candidate load.
- \(q_{SLO}\): sustainable throughput of one instance while meeting SLOs.
- \(m\): headroom reserve fraction.

Candidate load:

\[
\lambda_c = \lambda \times p
\]

Baseline instances:

\[
N_{base} = \left\lceil \frac{\lambda_c}{q_{SLO}} \right\rceil
\]

Target instances with headroom:

\[
N_{target} = \left\lceil N_{base} \times (1+m) \right\rceil
\]

In this formula, \(q_{SLO}\) must be measured via load testing or production baselines at target latency/error thresholds. Do not treat maximum throughput from a brief benchmark as safe capacity. Headroom can cover bursts, request mix variance, retries, and forecast error; do not double-count if \(q_{SLO}\) already includes headroom.

### Simple Example

Suppose a service receives 10,000 requests/second. One candidate instance sustainably handles 400 requests/second within SLO. The team adds 25% headroom.

| Candidate Traffic | Candidate Load | Baseline Instances | Target Instances with Headroom |
| ---: | ---: | ---: | ---: |
| 5% | 500 req/s | 2 | 3 |
| 20% | 2,000 req/s | 5 | 7 |
| 50% | 5,000 req/s | 13 | 17 |
| 100% | 10,000 req/s | 25 | 32 |

Values are rounded up. This is an estimation model for planning, not final production sizing. In practice, consider request mix, concurrency, cache hit ratios, dependency latency, geography, and per-instance limits.

### Capacity Does Not Split Perfectly Evenly

A 20% traffic weight does not guarantee the candidate always gets exactly 20% of requests or 20% of processing cost. Skew can come from:

- Sticky sessions or consistent hashing.
- Requests with varying execution times and payload sizes.
- Specific tenants generating heavier load than others.
- Long-lived connections, WebSockets, or gRPC streams.
- Retries concentrating on the candidate.
- Uneven traffic across regions/zones.

Therefore, measure actual traffic and saturation per release/target group. Do not infer load solely from configured weights.

## 4. Capacity by Concurrency and Processing Time

For APIs, workers, and serverless functions, concurrent requests can matter more than raw RPS. By Little's Law:

\[
L = \lambda \times W
\]

Where:

- \(L\): average number of requests in the system (in-flight concurrency).
- \(\lambda\): incoming request rate.
- \(W\): average processing time, in seconds.

For example, if the candidate receives 2,000 req/s with an average processing time of 0.15 seconds:

\[
L = 2{,}000 \times 0.15 = 300
\]

The candidate needs capacity for roughly 300 concurrent requests on average. Load peaks, tail latency, and dependency wait times can drive actual concurrency higher.

For serverless functions, required concurrency is typically estimated as invocation rate multiplied by average duration. For queue workers, consider batch size, processing time per message, worker count, and message arrival rate.

Do not size purely on CPU. A low-CPU function can still hit limits on connection pools, memory, file descriptors, rate limits, or concurrency quotas.

## 5. Scale-Out Latency and Why Pre-Scaling Is Needed

An autoscaler does not create capacity instantaneously. The time from when metrics detect load until a new instance serves traffic involves several steps:

1. Scrape metrics and wait for the evaluation window.
2. Controller computes desired capacity.
3. Scheduler searches for a node or cloud control plane requests a VM.
4. Node/VM boots, configures networking, and joins the cluster.
5. Pod/container is scheduled.
6. Image is pulled and the process starts.
7. Application loads configs/secrets, connects to dependencies, and warms up.
8. Readiness/health checks pass and the router adds the instance to backends.

Total latency:

\[
T_{ready} =
T_{metric} + T_{decision} + T_{provision} +
T_{startup} + T_{warmup} + T_{routing}
\]

Components may overlap partially, but summing them gives a conservative budget. Measure p50 and p95 scale-out times in a real environment; do not rely solely on ideal boot times.

### Pre-Scaling Principle

If the next traffic step requires 12 instances while only 7 instances are currently Ready, trigger scale-out before raising the traffic weight. Wait until enough instances are Ready, warm-up completes, and metrics stabilize before opening the next step.

Pre-scaling is especially valuable when:

- Cluster Autoscaler must provision new nodes.
- VMs pull large images or run slow initialization.
- Functions have high cold-start latency.
- Candidate must warm caches or open connection pools.
- Traffic ramps follow a known schedule.
- Rollback requires keeping the stable pool adequately sized.

Do not use `desiredReplicas` as proof of available capacity. Check actual Ready/Available instances and backend health.

## 6. Separating Autoscaling for Stable and Candidate

In Canary or Blue-Green, you should be able to observe and adjust capacity for each pool independently. If stable and candidate share one autoscaling target or aggregated metric, the autoscaler may fail to detect that the candidate is running out of capacity.

Example:

| Pool | Role | Primary Scaling Signals | Separate Signals to Watch |
| --- | --- | --- | --- |
| Stable | Serve current traffic and rollback | RPS/Pod, CPU, concurrency, latency | Headroom to take back traffic |
| Candidate | Receive traffic ramp | RPS/instance, in-flight, CPU, queue lag | Desired/Ready count, errors, and saturation |
| Shared dependency | Serve both pools | Connections, query latency, queue depth | Combined load from stable + candidate |

If the candidate receives only 5% of traffic, service-wide average CPU can look low even when candidate instances are saturated. Tag metrics with release, pool, region, and route labels so they are observed accurately.

### Do Not Use Aggregated Metrics to Decide Promotion

Suppose stable handles 95% of traffic smoothly while candidate handles 5% with a 20% error rate. Service-wide error rate can remain small and mask the regression. Gates must analyze the candidate separately while also watching the impact on shared dependencies.

## 7. Coordinating HPA with Traffic Ramps on Kubernetes

`HorizontalPodAutoscaler` (HPA) adjusts workload replicas based on resource metrics or custom/external metrics. HPA can help the candidate scale on CPU, memory, or metrics such as request rate and queue depth if the metrics pipeline exposes them.

### Example Dedicated HPA for Candidate

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-canary
  namespace: checkout
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-canary
  minReplicas: 3
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 4
          periodSeconds: 60
        - type: Percent
          value: 100
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

This example sets `minReplicas: 3` so the candidate has warm capacity before receiving traffic, scales up aggressively, and scales down conservatively. Actual values must be grounded in load tests, resource requests, cluster quotas, and dependency capacity.

### CPU Utilization Depends on Requests

HPA target CPU utilization is calculated relative to the container's CPU requests. If requests are set too high, utilization appears low and HPA scales slowly; if requests are set too low, HPA can scale constantly even when absolute CPU is modest. Set requests close to actual demand and check per-Pod metrics.

CPU is not the only signal. For I/O-bound APIs, requests per second per Pod, in-flight requests, or queue depth can reflect load better. Use custom/external metrics once a reliable metrics pipeline is in place.

### HPA and RollingUpdate

HPA scales the Deployment while the Deployment controller replaces ReplicaSets. Desired replicas can change simultaneously with `maxSurge`. Consequently, actual total Pods during a rollout can exceed the replica count requested by HPA. Size capacity for current desired replicas plus surge and terminating Pods still holding resources.

### HPA and Dedicated Canary

If stable and canary are separate Deployments, create a separate HPA for each Deployment. This lets the candidate scale on its own load while stable preserves its own headroom. Do not allow the candidate's HPA to alter stable replicas or unintentionally share a target.

## 8. Coordinating KEDA and Queue-Based Autoscaling

For queue/event workers, CPU may not reflect backlog quickly enough. KEDA can scale workloads from external event sources such as queue length, lag, or relevant metrics.

Key signals:

- Queue depth.
- Oldest message age.
- Consumer lag or stream offset lag.
- Arrival rate and completion rate.
- Average processing time per message.
- Retry rate and DLQ.
- Concurrency and downstream limits.

### Do Not Scale Workers on Queue Depth Alone

High queue depth can result from a scheduled batch; scaling up workers abruptly can overload the database. Combine queue depth with oldest message age, completion rate, and dependency headroom.

While transitioning worker versions:

- Keep message schemas compatible between old and new workers.
- Separate consumer groups/targets if candidate observation is needed.
- Control concurrency to prevent duplicate processing or exceeding quotas.
- Use idempotency for retried messages.
- Do not scale down workers while in-flight messages have not finished safely.

Scale-to-zero saves cost when queues are empty, yet introduces cold-start delays. For traffic ramps with tight latency targets, set an appropriate `minReplicaCount` or warm pool.

## 9. Autoscaling for VMs and Cloud Auto Scaling Groups

For VMs/servers, autoscaling typically adjusts instances inside an Auto Scaling Group (ASG), Managed Instance Group, or scale set.

Common policy types:

- **Target tracking:** keep a metric near a target, such as CPU or requests per instance.
- **Step scaling:** add/remove instances according to metric thresholds.
- **Scheduled scaling:** increase capacity ahead of planned releases or known traffic peaks.
- **Predictive scaling:** forecast load patterns and prepare capacity in advance.

### Binding Autoscaling to Each Backend Pool

In Blue-Green, Blue and Green should have separate capacity policies or compute groups. Before Green takes traffic, set min capacity sufficient for smoke tests and warm-up. Before cutover, scale Green to handle target traffic. After cutover, keep Blue on standby sufficient to meet the committed rollback RTO.

In Canary, the candidate ASG should scale on candidate-specific metrics. If both pools live in a single ASG without release isolation, scaling can add machines to the wrong pool or prevent independent measurement.

### Instance Warm-Up and Cooldown

Cloud autoscaling may support warm-up/cooldown periods to avoid treating new instances as immediately serving at full capacity. Configure them to match boot time, application initialization, and health checks.

Do not set cooldown so long that it blocks scale-out during rapid load increases. Do not set it so short that the controller constantly adds/removes instances on noisy metrics.

### Scaling Nodes and Scaling Applications Are Different

If an ASG adds VMs that have not installed the app, joined the cluster, or passed health checks, serving capacity has not increased yet. If Pods scale up without nodes, Pods remain `Pending`. Dashboards must show all of:

- Desired/Ready application replicas.
- Pending Pods and scheduling failures.
- Desired/InService/Healthy VMs.
- Node allocatable capacity.
- Backend target health.

## 10. Serverless Concurrency During Traffic Ramps

Serverless functions scale concurrency automatically, yet speed and limits depend on the provider, triggers, and configuration. During a traffic ramp:

- Check account/function concurrency quotas.
- Set reserved concurrency to limit blast radius or protect dependencies.
- Use provisioned concurrency/warm instances if cold starts must be minimized.
- For queue triggers, tune batch size, maximum concurrency, and polling/scaling behavior.
- Check function timeout, memory, duration, and downstream connection limits.
- Monitor throttles, concurrent executions, iterator/queue age, and retries.

If the candidate uses a weighted alias, traffic weight does not guarantee linear concurrency growth. Invocation duration of v2 may be longer than v1, causing concurrency to climb faster than expected.

### Estimating Concurrency

With candidate receiving \(\lambda_c\) invocations/second and average duration \(d\) seconds:

\[
C_{avg} \approx \lambda_c \times d
\]

For example, candidate receives 300 invocations/second with 0.4 seconds average duration:

\[
C_{avg} \approx 300 \times 0.4 = 120
\]

This is estimated average concurrency. For sizing, factor in p95 duration, bursts, retries, and concurrency quotas. If v2 doubles duration, required concurrency can nearly double even at the same invocation rate.

## 11. Designing Traffic Ramp Steps

Levels like 1%, 5%, 10%, 25%, 50%, and 100% are common examples, not mandatory schedules. Choose each step based on traffic volume, risk level, candidate capacity, and time needed for sufficient samples.

A workflow:

1. Establish baselines and SLOs.
2. Estimate capacity for each traffic step.
3. Pre-scale candidate to the next step's target capacity.
4. Wait for instances to be Ready, health checks to pass, and warm-up to finish.
5. Shift traffic to the planned percentage.
6. Wait through the soak window and collect enough requests/jobs to evaluate.
7. Check candidate metrics and shared dependencies.
8. Promote to the next step, hold, pause, or roll back.

### Illustrative Ramp Table

| Step | Candidate Traffic | Capacity Gate Before Shifting | Gate After Shifting |
| --- | ---: | --- | --- |
| 0 | 0% | Candidate provisioned, smoke-tested, and warmed up | Not receiving production traffic |
| 1 | 1–5% | Enough Ready instances for expected load and small bursts | Errors/latency, saturation, and business journeys pass |
| 2 | 10–20% | Autoscaler stable, backends healthy, dependency headroom intact | Sufficient samples, queues/connections not climbing abnormally |
| 3 | 25–50% | Capacity pre-scaled for next step | SLOs and data correctness pass across soak window |
| 4 | 75–100% | Candidate sized for full load | Post-promotion observation and retain rollback capacity |

Do not raise weights simply because a fixed timer expired. If traffic is too low for enough samples, continue observing or run appropriate synthetic tests; do not treat "no errors seen" as proof the candidate is safe.

## 12. Placing Gates Between Capacity and Traffic

Before each traffic increase, check two groups of conditions:

### Pre-Traffic-Increase Gate

- Candidate desired capacity covers the next step.
- Actual Ready/healthy capacity meets requirements.
- New Pods/VMs are warmed and recognized by the router.
- Autoscaler is not blocked by quotas, `maxReplicas`, or node shortages.
- Shared dependencies still have headroom.
- Stable pool retains capacity to serve the unshifted traffic share.
- Rollback pool retains enough capacity to meet RTO.

### Post-Traffic-Increase Gate

- Candidate error rate/timeouts are within thresholds.
- p95/p99 latency meets SLO.
- CPU, memory, throttling, and connection pools are stable.
- Queue age/lag is not growing continuously.
- Business success rates and data invariants pass.
- Autoscaler is not oscillating or pinned at max.
- Cost/instance count stays within the release budget.

If a gate fails, pause the traffic ramp. You can hold the current weight while investigating, scale up further if capacity alone is short, or roll back if failures stem from regressions/behavior.

### Distinguishing Capacity Shortage from Code Defects

| Signal | Possibly Capacity Shortage | Possibly Regression |
| --- | --- | --- |
| CPU/concurrency | High, rising with traffic | May appear normal |
| Queue age | Rises because consumers cannot keep up | May rise due to handler errors |
| Latency | Rises at high saturation | Rises even with resource headroom left |
| Errors | Timeouts/throttling/resource exhaustion | Business errors, validation failures, or new exceptions |
| Scale-out | Adding capacity clearly helps | Adding capacity does not fix errors |
| v1/v2 comparison | Both may degrade together if dependencies saturate | Only v2 degrades under identical conditions |

Do not automatically scale up capacity when the candidate has a logic bug. Scaling out can amplify bad side effects and drive up costs.

## 13. Increasing Traffic by Processing Capacity, Not Percentage Alone

Stepping from 5% to 10% is not always a small step. If total traffic climbs toward peak hours at the same time, candidate load can more than double. Calculate absolute load:

\[
\lambda_{candidate,next} =
\lambda_{total,forecast} \times p_{next}
\]

For example, total traffic is forecast to rise from 10,000 to 16,000 req/s. Increasing candidate from 10% to 20% raises candidate load from 1,000 to 3,200 req/s—a 3.2× jump, not 2×.

Traffic ramps must account for forecasts and bursts. During peak hours or campaigns, even a small percentage increase can generate a huge absolute load jump.

### Capping Step Increases

You can enforce:

- Max absolute RPS increment per step.
- Max concurrency increment.
- Max queue arrival rate.
- Max CPU/utilization target.
- Max percentage weight increment.
- Max duration allowed in an under-capacitated state.

The release controller should reject the next traffic step if the candidate has not reached required capacity or shared dependencies are near their limits.

## 14. Scale-Down and Avoiding Autoscaling Flapping

When traffic drops or the candidate rolls back, the autoscaler may scale down. If it scales down too aggressively, reserve capacity can vanish before the rollback window closes.

Mitigations:

- Use a scale-down stabilization window.
- Rate-limit replica reduction per interval.
- Keep `minReplicas` high enough for health checks and RTO.
- Do not scale down Blue immediately after cutover if fast rollback is required.
- Wait for queues to drain and in-flight requests to finish before removing workers.
- Separate scale-down policies for stable and candidate.
- Avoid changing traffic weights and autoscaling targets simultaneously and repeatedly.

### Hysteresis

Hysteresis creates a buffer between scale-up and scale-down conditions to avoid oscillation. For example, scale up when utilization exceeds 70% long enough, but scale down only when utilization stays below 40% for a longer window. Illustrative thresholds must be tuned per workload.

### Cooldown Is Not Soak Time

Cooldown/stabilization is an autoscaler mechanism to stop capacity from changing too frequently. Soak time is the release observation period used to decide promotion/rollback. The two serve different purposes; never treat cooldown completion as proof of a healthy release.

## 15. Capacity and Cost Across Deployment Strategies

Each strategy has a distinct capacity profile:

| Strategy | Capacity During Deploy | Notable Cost | Key Control Points |
| --- | --- | --- | --- |
| Recreate | May stop old pool before starting new pool; may use external standby | Low compute overlap, yet potential revenue loss from downtime | Pre-provision if startup is slow; avoid post-restart capacity gaps |
| Rolling Update | Old and new overlap per `maxSurge`; terminating Pods may still use resources | Temporary surge cost | Calculate peak Pods/nodes/connections and HPA interaction |
| Blue-Green | Maintains roughly two independent capacity pools | Can nearly double compute through rollback window | Scale Green before cutover; retain Blue per RTO |
| Canary | Candidate adds partial capacity alongside stable | Grows with candidate pool and soak duration | Separate candidate autoscaling and capacity by traffic share |

### Cost Is Not Just Compute

Include:

- VM/Pod/node compute and licenses.
- Disks, snapshots, image storage, and network egress.
- Load balancers, gateways, NAT, and connections.
- Database connections, read replicas, and query load.
- Cache warm-up, broker throughput, and queue storage.
- Increased logging, metrics, traces, and retention during rollout.
- Retry, DLQ, replay, and incident response costs.
- Downtime or conversion loss from insufficient capacity.

### Overlap Cost Formula

If an extra pool has \(N\) instances at unit rate \(c\) per hour retained for \(t\) hours:

\[
Cost_{extra} = N \times c \times t
\]

This estimates direct compute only. Add ancillary costs and apply actual cloud/provider rates.

Hypothetical example: candidate needs 7 VMs, each priced at 0.10 currency units/hour, held for 30 minutes:

\[
7 \times 0.10 \times 0.5 = 0.35
\]

Additional compute cost is 0.35 currency units for half an hour. These are purely illustrative numbers to show the calculation, not real cloud prices.

### Optimizing Cost While Preserving Rollback

- Scale the candidate per traffic step rather than provisioning full size too early if startup is fast and planned.
- Pre-scale adequately ahead of each traffic step, without wildly over-provisioning beyond forecasts without reason.
- Keep Blue at a smaller standby only when accepting higher RTO and after testing scale-up.
- Scale down the candidate after rollback once evidence is preserved and in-flight work finishes.
- Use scheduled/predictive scaling for scheduled releases.
- Track cost per successful request rather than total compute alone.

Do not reduce rollback capacity to zero if objectives require failing back within minutes while actual machine provisioning takes longer than that commitment.

## 16. Sizing Shared Dependencies

The candidate does not run in isolation. Stable and candidate may share databases, caches, brokers, or downstream APIs. Candidate autoscaling can overload shared dependencies even when every application instance still has spare CPU.

### Database Connection Example

Estimated total connections:

\[
C_{db,total} =
N_s \times P_s + N_c \times P_c + C_{other}
\]

Where:

- \(N_s\): stable instance count.
- \(P_s\): max pool size per stable instance.
- \(N_c\): candidate instance count.
- \(P_c\): max pool size per candidate instance.
- \(C_{other}\): connections from workers, admins, migrations, and other services.

If stable has 20 instances × 10 connections, candidate has 8 instances × 10 connections, and other workloads use 50 connections, potential total is 330 connections. If the database cap is 300, the rollout must shrink pools, cap candidate concurrency, or raise database capacity beforehand.

### Dependencies Requiring Budgets

- Database: connections, query rate, locks, write IOPS, and replication.
- Cache: connections, memory, hit ratio, evictions, and warm-up.
- Queue/broker: publish/consume rates, partitions, and consumer groups.
- External APIs: quotas, rate limits, concurrency, and cost per call.
- Storage: IOPS, throughput, object request rates, and egress.

Never let an autoscaler look solely at function CPU while a dependency is already saturated. Adding instances then only worsens failures.

## 17. Capacity Gates per Deployment Strategy

### Recreate

- If stopping all old Pods/VMs, confirm recreation time and ready capacity.
- If using a standby or failover pool, verify it can carry the load and routing works.
- Pre-scale nodes/VMs before the maintenance window if boot times are long.
- Do not send traffic before readiness and dependencies are ready.

### Rolling Update

- Calculate desired replicas plus `maxSurge` and terminating Pods.
- Check whether HPA alters replicas during the rollout.
- Ensure node capacity and dependency connections cover overlap.
- Wait for new Pods to become Available before scaling down old Pods per policy.

### Blue-Green

- Scale Green to full target capacity before cutover.
- Retain Blue with enough capacity to take back traffic throughout the rollback window.
- Rate-limit Green warm-up to avoid overloading shared dependencies.
- After cutover, scale Blue down according to the RTO plan and state compatibility.

### Canary

- Size candidate capacity from the absolute load of each traffic step.
- Maintain `minReplicas`/warm concurrency to avoid cold starts.
- Autoscale the candidate separately on candidate metrics.
- Do not raise traffic if Ready capacity or shared dependencies are insufficient.
- After promotion, continue observing and scaling candidate to full capacity.

## 18. Observability for Autoscaling and Traffic Ramps

Dashboards should answer three questions:

1. What share of traffic is going to stable vs. candidate?
2. What are desired capacity, Ready capacity, and actual capacity?
3. As traffic increases, do SLOs and dependencies still hold?

### Suggested Metrics

| Metric | Grouping | Purpose |
| --- | --- | --- |
| Request rate/traffic weight | release, pool, region, route | Actual load per version |
| Ready replicas/healthy instances | pool, cluster, region | Capacity ready to serve |
| Desired replicas/instances | pool | Autoscaler target |
| Pending/unschedulable pods | cluster, workload | Detect node/quota shortages |
| CPU/memory/throttling | pool, instance | Compute saturation |
| Requests per Pod/instance | pool | Measure load distribution |
| In-flight/concurrency | function, pool | Concurrent processing demand |
| Queue depth/oldest age/lag | consumer, version | Backlog and catch-up capability |
| Scale events/duration | autoscaler, pool | Measure reaction latency |
| Error/latency percentiles | release, route, region | Candidate quality gates |
| Dependency connections/latency | database/cache/API | Shared dependency impact |
| Cost/instance hours | release, pool | Rollout cost |

### Distinguishing Desired, Scheduled, and Ready

- Desired: how many instances the autoscaler wants.
- Scheduled/Provisioning: instances created or Pods bound to nodes.
- Ready/Healthy: instances able to receive traffic.
- Serving: instances the router actually sends requests to.

Do not use Desired count to measure serving capacity. Only Ready/Healthy and Serving reflect real capacity.

### Actionable Alerts

- Traffic weight increases while Ready capacity is below threshold.
- Candidate CPU/concurrency stays high or hits `maxReplicas`.
- Pending Pod/VM provisioning exceeds expected duration.
- Queue oldest age rises after a traffic increase.
- Candidate p95/p99 or error rate breaches gates.
- Shared dependency connections/latency approach limits.
- Scale-down occurs during the rollback window.
- Autoscaler continuously scales up and down (flapping).
- Cost/instance-hours exceed the release budget.

Annotate each traffic step and autoscaler event on graphs to support timeline investigation.

## 19. Runbook for Coordinating Autoscaling with Traffic Ramps

### Before Release

1. Gather baseline traffic by hour/region/route.
2. Load test to determine throughput/instance at SLO.
3. Calculate candidate capacity for each traffic step.
4. Determine p50/p95 scale-out lead times.
5. Configure min/max replicas, quotas, and node capacity.
6. Verify autoscaling metrics and dashboards.
7. Check shared dependency budgets.
8. Define rollback capacity and RTO.

### At Each Traffic Ramp Step

1. Calculate expected absolute load for the next step.
2. Trigger candidate pre-scale to target capacity.
3. Wait for Ready/Healthy status and warm-up.
4. Confirm shared dependencies retain headroom.
5. Increase traffic weight.
6. Watch errors, latency, saturation, queues, and business SLIs during the soak window.
7. Promote only when samples are sufficient and all gates pass.
8. If gates fail, pause, add capacity if purely capacity-bound, or roll back on regressions.

### After Promotion or Rollback

1. Confirm actual traffic distribution.
2. Retain the rollback pool per committed RTO.
3. Drain in-flight requests/jobs before scaling down.
4. Scale down using a stabilization window.
5. Reconcile data, queues, and side effects.
6. Record costs, scale events, convergence times, and gate results.

## 20. Common Failure Scenarios

| Scenario | Cause | Action |
| --- | --- | --- |
| Candidate overloads even at 5% | Skewed traffic distribution or sizing based on averages | Lower weight, measure actual RPS/concurrency, and pre-scale |
| HPA raises replicas but Pods stay Pending | Insufficient nodes, quotas, or overly high resource requests | Check scheduler/Cluster Autoscaler and capacity |
| Desired capacity met yet latency stays high | Pods not warmed or dependency saturated | Check Ready/Serving and shared dependencies |
| Scale-out reacts too slowly | Long metric window/provisioning/startup | Pre-scale, scheduled scaling, or warm pools |
| Candidate HPA does not scale | Aggregated metrics masked by stable or broken metric adapter | Split metrics by pool and check pipeline |
| Queue backlog grows despite low CPU | Workers are I/O-bound or concurrency is low | Scale on queue age/lag and inspect downstreams |
| Autoscaler flapping | Sensitive thresholds, missing hysteresis | Use stabilization/cooldown and scaling policies |
| Rollback lacks capacity | Stable scaled down too low | Keep min capacity per RTO or pre-scale before routing |
| Database overloads during Green warm-up | Both pools open connections simultaneously | Rate-limit warm-up and budget total connections |
| Cost exceeds forecast | Two pools retained too long or `maxReplicas` too high | Set budgets, rollback windows, and cleanup gates |
| Promoted without enough candidate samples | Fixed soak time expired under low traffic | Enforce minimum samples and keep observing |
| Scale-out worsens a regression | Code bug or bad side effects amplified | Pause/roll back; stop blindly adding capacity |

## 21. Lab Exercise: Canary Checkout API with Autoscaling

**Context:** Checkout API stable v4 receives an average of 10,000 req/s and runs 25 instances. Candidate v5 is deployed separately. Load testing shows one candidate instance sustainably handles 400 req/s within SLO. The team wants to ramp traffic through 5%, 20%, 50%, and 100%. Every step requires capacity, health, and soak gates.

### Part A — Build the Capacity Plan

1. Calculate absolute candidate load at each traffic level.
2. Use measured throughput/instance to calculate baseline instances.
3. Add headroom per release policy.
4. Calculate total database connections from stable and candidate.
5. Determine scale-out lead time and min/max replicas.

### Part B — Prepare Autoscaling

1. Create a dedicated HPA for the candidate Deployment.
2. Set `minReplicas` high enough for smoke tests and the first traffic step.
3. Configure CPU/custom metrics and scale-up policies.
4. Configure scale-down stabilization so capacity is not lost prematurely.
5. Confirm Cluster Autoscaler or node pools have enough headroom.
6. Tag metrics with release/pool/region labels.

### Part C — Execute the Traffic Ramp

1. Pre-scale candidate for 5%, wait for Ready and warm-up.
2. Shift 5% traffic; monitor errors, p95/p99, CPU, DB connections, and business success.
3. Recalculate capacity against the traffic forecast before moving to 20%.
4. Pre-scale to target, wait for convergence, then raise weight.
5. Repeat for 50% and 100% once samples are sufficient and all gates pass.
6. Pause if candidate hits max capacity, queue/latency rises, or dependencies approach limits.

### Part D — Test Rollback and Cost

1. Simulate a candidate regression in the lab environment.
2. Pause the ramp and shift traffic back to stable per the runbook.
3. Confirm stable has enough capacity to absorb the load.
4. Observe candidate scale-down and retain stable through the rollback window.
5. Calculate incremental instance-hours per phase.
6. Record scale-out duration, traffic convergence, and cost per successful request.

### Result Log Sheet

| Item | Evidence to Retain |
| --- | --- |
| Baseline | Total RPS, route mix, SLOs, and stable capacity |
| Per-instance capacity | Throughput at SLO, duration, and concurrency |
| Traffic steps | Weights, absolute load, and timestamps of each step |
| Autoscaling | Desired/Ready replicas, min/max, scale events, and lead times |
| Infrastructure | Pending Pods, node capacity, VM provisioning, and quotas |
| Dependency | DB connections, query latency, cache, and downstream headroom |
| Gates | Errors, p95/p99, saturation, queues, and business SLIs |
| Rollback | Stable capacity, route switches, drains, and RTO |
| Cost | Candidate/stable instance-hours, shared resources, and cost per success |
| Closure | Soak results, cleanup time, owner, and release record |

## 22. Lab Completion Criteria

Learners complete the lesson when they can:

1. Explain the relationship between traffic ramps and autoscaling.
2. Distinguish autoscaling across workloads, nodes, VMs, serverless, and dependencies.
3. Estimate capacity from RPS, throughput/instance, concurrency, and queue lag.
4. Calculate scale-out lead time and determine when pre-scaling is required.
5. Separate autoscaling and metrics for stable and candidate.
6. Configure HPA/KEDA or cloud Auto Scaling using appropriate signals.
7. Coordinate `maxSurge`, node capacity, warm-up, and traffic weights.
8. Place gates before and after each traffic ramp step.
9. Control scale-down, hysteresis, and rollback headroom.
10. Calculate overlap costs for RollingUpdate, Blue-Green, and Canary.
11. Detect retries, queue backlogs, and shared dependency saturation.
12. Write runbooks for traffic ramps, pausing, rollback, and cleanup.

Autoscaling cannot replace sizing capacity ahead of each traffic ramp step. A safe process forecasts absolute load, prepares sufficient instances and dependency capacity, waits until the candidate is Ready before raising traffic, and observes SLOs and costs before promoting. When stable and candidate have dedicated metrics and well-aligned autoscaling policies, teams can ramp traffic incrementally while preserving headroom for bursts, regressions, and rollbacks.
