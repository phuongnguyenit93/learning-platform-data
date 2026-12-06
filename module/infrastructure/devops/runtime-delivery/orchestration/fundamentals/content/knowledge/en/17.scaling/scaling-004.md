# Setting Minimum, Maximum, and Rate-of-Change Limits

Autoscaling helps workloads adapt to changing load, but scaling replicas up or down too quickly can cause problems. If the minimum limit is too low, a service may lack capacity during traffic surges. If the maximum limit is too high, the application may open too many database connections or exceed cluster quotas. If scale-up is too slow, queues and latency grow before new Pods become ready; if scale-down is too fast, the system may terminate replicas that just started or are still processing requests.

Kubernetes Horizontal Pod Autoscaler (HPA) lets you configure minimum replicas, maximum replicas, and policies controlling scaling speed. HPA reads metrics, calculates the desired replica count, and updates the workload's scale subresource. Parameters under `behavior` help control the rate of change over time and prevent oscillating between scale-up and scale-down.

In the **DevOps Orchestration Fundamentals** module, learners explore workload orchestration, self-healing, and cluster autoscaling. This lesson focuses on configuring minimum, maximum, and rate-of-change limits while evaluating the impact of metrics, Pod startup times, node capacity, and dependency limits.

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain the roles of `minReplicas` and `maxReplicas` in HPA.
- Estimate replica counts based on metrics and load targets.
- Configure `scaleUp` and `scaleDown` using stabilization windows and scaling policies.
- Distinguish Pod-count policies from percentage-based policies.
- Choose scale-up/scale-down rates suited to startup times and dependency capabilities.
- Inspect HPA status, metrics, Pending Pods, and capacity when autoscaling fails to meet its target.

## 1. How Does HPA Adjust Replica Counts?

HPA is a controller in the Kubernetes control plane. It periodically reads workload metrics, compares current values against targets, and computes the desired replica count. If current replicas differ from desired replicas, HPA updates the scale subresource of a Deployment, StatefulSet, or any object supporting the scale mechanism.

A general control loop:

1. HPA reads metrics from the Metrics API or custom/external metrics APIs.
2. HPA compares current metrics with declared targets.
3. HPA computes the desired replica count.
4. Min/max limits and scaling behavior constrain the permitted change.
5. HPA updates the workload's replica count.
6. The workload controller creates or deletes Pods; the scheduler and nodes handle the rest.
7. On the next cycle, HPA reads new metrics and continues adjusting.

~~~mermaid
flowchart TD
    A[Current metric] --> B[HPA compares against target]
    B --> C[Compute desired replicas]
    C --> D[Apply minReplicas and maxReplicas]
    D --> E[Apply stabilization and scaling policies]
    E --> F[Update scale subresource]
    F --> G[Deployment/StatefulSet creates or deletes Pods]
    G --> H[Scheduler and nodes run Pods]
    H --> I[Metric changes]
    I --> A
~~~

HPA does not create nodes directly and does not guarantee new Pods serve traffic immediately. It only adjusts replica counts. The workload controller, scheduler, kubelet, image registry, network, and storage must complete the remaining steps.

## 2. Setting the Minimum Limit: `minReplicas`

`minReplicas` is the lowest replica count HPA is allowed to maintain. This value establishes a baseline capacity floor even when metrics are low.

For example, an API may need at least three replicas to:

- Spread across multiple nodes or zones.
- Maintain availability if one Pod restarts.
- Keep enough workers for background load and periodic tasks.
- Avoid cold-starting up from a single replica when traffic spikes abruptly.

Setting `minReplicas` to 1 lets the workload shrink to a single Pod during low metrics. That saves resources, but lowers resilience to Pod or node failures and can lengthen recovery time when load climbs.

Do not choose `minReplicas` based solely on average load. Account for baseline traffic, startup time, availability requirements, topology distribution, and the minimum replicas needed to survive a single failure.

### Scale to Zero

Do not default to setting `minReplicas` to 0 for every HPA. Scale-to-zero support depends on the Kubernetes version, feature gates, and metric types; in common Kubernetes setups, HPA scale-to-zero requires appropriate support and `Object` or `External` metrics. With CPU/Memory resource metrics, do not assume a workload can automatically wake up from zero using standard HPA.

If a workload needs scale-to-zero, verify cluster capabilities and ensure a metric source works when zero Pods exist, such as a queue or external event. Account for Pod creation, image pulls, and warm-up before the service can handle requests.

## 3. Setting the Maximum Limit: `maxReplicas`

`maxReplicas` is the highest replica count HPA is permitted to request. It acts as a guardrail protecting both the workload and downstream dependencies from uncontrolled expansion.

In HPA, `maxReplicas` is required and must be greater than or equal to `minReplicas`. If these bounds are configured invalidly, the API server rejects the manifest.

The maximum value should account for multiple factors:

- **Cluster capacity:** CPU, memory, ephemeral storage, Pod slots, IPs, and node quotas.
- **Dependency capacity:** database connection limits, broker throughput, external API quotas, and cache capacity.
- **Cost:** additional nodes that may be provisioned, compute, and storage costs.
- **Application limits:** worker counts, connection pools, licensing, or concurrency limits.
- **Topology:** eligible zones/nodes and replica placement constraints.
- **Service targets:** peak load requirements and availability goals.

If `maxReplicas` is too low, HPA cannot add enough replicas to handle load. If it is too high, HPA may request more Pods than the cluster can run. In that situation, Pods sit in Pending and serving capacity does not grow even though HPA reached its desired count.

HPA may report condition `ScalingLimited=True` when desired replicas are constrained by min/max bounds or scaling policies. Check conditions and reasons rather than looking only at the current replica count.

### Example: Determining `maxReplicas` From Dependency Capacity

Suppose each Pod opens at most 20 database connections, the database budgets 400 connections for this service, and we want a 20% reserve margin. The estimated maximum Pods under the connection limit is:

\[
N_{\text{max}} =
\left\lfloor
\frac{400 \times (1-0.20)}{20}
\right\rfloor = 16
\]

Under these assumptions, `maxReplicas` should not exceed 16 if each Pod can actually consume all 20 connections. The final figure must also be checked against connection pooling, actual connection usage, other consumers, and traffic spikes.

## 4. How HPA Computes Desired Replicas From Metrics

For a metric with a target, the standard estimation formula is:

\[
\text{desiredReplicas} =
\left\lceil
\text{currentReplicas}
\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil
\]

For example, there are currently four Pods, average CPU utilization is 90%, and the target is 60%:

\[
\left\lceil 4 \times \frac{90}{60} \right\rceil = 6
\]

HPA can recommend six replicas before applying limits and behavior rules. This is an explanatory model; HPA also factors in tolerance, missing metrics, unready Pods, and edge-case rules to avoid reacting too aggressively.

### CPU Utilization Requires Requests

For Utilization-type CPU metrics, usage percentage is calculated relative to CPU requests. If a container omits a CPU request, HPA cannot compute utilization accurately for that metric. Requests set too high make utilization artificially low relative to the target; requests set too low cause HPA to scale aggressively.

Therefore, sizing requests is part of autoscaling design. Use observed production load data, testing, and CPU throttling metrics to set reasonable requests.

### Resource Metrics, Custom Metrics, and External Metrics

- **Resource metrics:** Pod/container CPU or memory, usually supplied via Metrics Server.
- **Custom metrics:** metrics tied to Kubernetes objects or Pods, such as active requests per Pod.
- **External metrics:** metrics from systems outside the cluster, such as messages in a queue or requests waiting at an external gateway.

With multiple metrics, HPA computes a recommendation from each metric and generally picks the highest replica count to satisfy the most demanding metric. If one metric is unavailable, HPA may still scale up based on another valid metric, but usually avoids scaling down when insufficient data prevents a safe decision.

CPU utilization works well for CPU-bound workloads; queue length or request concurrency can be a better fit for workers or asynchronous services. Metrics must reflect the real bottleneck, not just what is easy to fetch.

## 5. Controlling Scaling Speed With `behavior`

HPA `autoscaling/v2` allows declaring `behavior` with two sections:

- `scaleUp`: limits and smooths the rate of replica increases.
- `scaleDown`: limits and smooths the rate of replica decreases.

Each direction can configure:

- `stabilizationWindowSeconds`: time window of recent recommendations used to avoid reacting to brief spikes or dips.
- `policies`: caps on how many replicas can change within a given period.
- `selectPolicy`: rule for choosing among multiple applicable policies.

These parameters govern the rate of Pod count changes. They do not replace min/max bounds or capacity planning.

## 6. Stabilization Window: Preventing Oscillation

Metrics can rise and fall continuously. If HPA reacts immediately to every fluctuation, replica counts can oscillate: scaling up during a brief spike, scaling down as soon as load dips, then scaling up again.

`stabilizationWindowSeconds` lets HPA evaluate recommendations over a time window:

- During **scale-down**, HPA uses the highest recommendation in the window to avoid removing replicas too early after a high-load period.
- During **scale-up**, if a window greater than zero is configured, HPA uses the lowest recommendation in the window to avoid scaling up too fast on a short metric spike.

Common defaults are 300 seconds for the `scaleDown` stabilization window and 0 seconds for `scaleUp`. Adjust these based on load patterns and application startup time.

For example, if load dips for 30 seconds and then returns, a 300-second `scaleDown` window holds replicas at the highest recommendation within the window instead of shrinking immediately. If load surges abruptly, a `scaleUp` window of 0 lets HPA act on the new recommendation without waiting for a stabilization window.

An overly long stabilization window keeps idle Pods around and raises costs. One that is too short lets workloads expand and contract repeatedly. Choose based on load cycles, warm-up times, and metric latency.

## 7. Scaling Policies: Limiting by Pod Count or Percentage

A policy has three main fields:

- `type`: `Pods` or `Percent`.
- `value`: maximum number of Pods or maximum percentage allowed to change.
- `periodSeconds`: time window over which the rate limit is evaluated.

### Pod-Based Policy

A `Pods` policy sets an absolute cap. For example, `value: 4` with `periodSeconds: 60` permits changing at most four replicas within 60 seconds in the specified scaling direction.

This type is useful when you want a fixed absolute cap on rate of change regardless of current workload size.

### Percentage-Based Policy

A `Percent` policy limits change as a proportion of the current replica count over the evaluation period. For example, `value: 50` allows changing up to 50% of replicas within 60 seconds.

This adapts better across different workload scales: four Pods can add only a few Pods, whereas 40 Pods can scale by proportionally more.

### Choosing Between Multiple Policies

`selectPolicy` determines how multiple policies are combined:

- `Max`: selects the policy permitting the largest replica change—the more responsive option.
- `Min`: selects the policy permitting the smallest replica change—the more conservative option.
- `Disabled`: turns off scaling in that direction.

If omitted, `Max` is typically the default. You can use `Max` for `scaleUp` to respond quickly and `Min` for `scaleDown` to reduce replicas gradually.

`periodSeconds` is the time window over which the rate limit is measured, not HPA's polling interval. HPA has its own reconciliation loop; a 60-second policy does not mean HPA checks metrics only once every 60 seconds.

HPA applies default behavior when operators leave it unspecified. Common defaults allow `scaleUp` by 100% or four Pods within 15 seconds (picking the larger change), and `scaleDown` up to 100% within 15 seconds guarded by a default 300-second stabilization window. When defining custom `behavior`, treat it as replacing those corresponding defaults and test its effect under realistic load.

## 8. HPA Example With Limits and Rate Controls

The following manifest maintains at least three replicas, at most 30 replicas, targeting 65% average CPU utilization. On scale-up, HPA can grow up to the larger allowance between 50% or four Pods per 60 seconds. On scale-down, the more conservative policy caps reduction at the smaller of two Pods or 25% per 60 seconds.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog
  namespace: shop
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog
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
        - type: Percent
          value: 50
          periodSeconds: 60
        - type: Pods
          value: 4
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
        - type: Pods
          value: 2
          periodSeconds: 60
~~~

The scaled Deployment must declare container CPU requests so HPA can compute CPU utilization. Example resource block in the Pod template:

~~~yaml
resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: "1"
    memory: 512Mi
~~~

With this configuration:

- HPA never scales the workload below three replicas.
- HPA never requests more than 30 replicas.
- Scale-up picks the larger increase allowed by the two policies, still bounded by `maxReplicas`.
- Scale-down picks the smaller reduction allowed by the two policies and uses a 300-second stabilization window.
- If metrics keep rising rapidly, HPA scales in steps; new Pods still require time to schedule and start up.

## 9. Choosing Limits and Rates by Workload Characteristics

No single min/max/behavior configuration fits every application. Consider these factors:

| Workload characteristic | Min/max and behavior considerations |
|---|---|
| Stateless API, fast startup | Min sufficient for baseline replicas; `scaleUp` can be fast; `scaleDown` uses stabilization to prevent oscillation |
| API with long cache warm-up | Higher min to keep warm instances; `scaleUp` must allow for warm-up time; cautious `scaleDown` |
| Queue worker | Use queue depth or pending messages; max based on broker throughput and dependencies; `scaleDown` avoids cutting active workers |
| Partitioned consumer | Max should consider useful partition count; more consumers than partitions may not increase throughput |
| Database or stateful workload | Do not apply HPA arbitrarily; requires dedicated database scaling and replication mechanisms |
| Batch tasks | Min can be low; max based on quotas and downstream capacity; control retries and side effects |

### Calculating `minReplicas` From Baseline Load

Suppose each Pod reliably handles 100 requests/second and steady baseline load is 180 requests/second. To keep utilization no higher than 70%, estimated baseline Pods:

\[
N_{\min} =
\left\lceil
\frac{180}{100 \times 0.70}
\right\rceil = 3
\]

Three replicas provide nominal capacity of 300 requests/second; a load of 180 requests/second represents 60% capacity under these assumptions. Verify with load tests and add headroom for a Pod or node failure.

### Calculating `maxReplicas` From Peak Load and Dependencies

If projected peak load is 1,800 requests/second under the same assumption of 100 requests/second per Pod at acceptable load, roughly 18 Pods are needed. However, if the database can only support 12 concurrent Pods due to connection or IOPS limits, `maxReplicas` must be capped by the dependency or the database must be scaled first before adding more Pods.

The maximum limit should satisfy both application demand and backend capacity. Do not set max high just because the cluster has spare CPU.

## 10. Interaction With Cluster Autoscaler and Node Capacity

HPA and Cluster Autoscaler operate at two distinct layers:

- HPA adjusts the number of Pods for a workload.
- Cluster Autoscaler or a node autoscaling mechanism adjusts the number of nodes when Pods cannot be scheduled due to resource shortages or other constraints.

If HPA scales replicas from 10 to 20 when a node pool has no space left, some Pods stay Pending. Cluster Autoscaler can add nodes if installed, the node group can expand, and cloud quotas suffice. Machine provisioning, node bootstrapping, image pulls, and volume mounts delay when Pods become ready.

When setting `maxReplicas`, account for:

- Total CPU/memory requests at `maxReplicas`.
- DaemonSets and system-reserved resources on nodes.
- Pod slots, IPs, volume attachment limits, and topology constraints.
- Node pool min/max and cloud provider quotas.
- Node scaling time and application warm-up time.
- Remaining capacity after losing a node or zone.

To handle sudden bursts immediately, keep node headroom or set `minReplicas` high enough. Relying solely on node autoscaling may miss load spikes during the first several seconds or minutes.

## 11. Interactions to Verify

### HPA and VPA

Vertical Pod Autoscaler (VPA) adjusts Pod CPU/memory requests or limits by policy. If HPA scales on CPU utilization relative to requests, VPA modifying requests changes the utilization denominator and can alter scaling decisions.

Do not let HPA and VPA simultaneously control CPU without deliberate design. You can pair VPA with an HPA using custom metrics or assign distinct resource dimensions to each mechanism, but test the interaction and configure an appropriate VPA update mode.

### HPA and PodDisruptionBudget

A PDB protects against certain voluntary disruptions via the Eviction API, such as node drains. A PDB does not replace `minReplicas`, `maxReplicas`, or HPA behavior. Do not treat a PDB as a floor for HPA `scaleDown`; configure replica bounds and scale rates in HPA, while reserving PDBs for maintenance protection.

### HPA and Rollouts

Rolling updates can temporarily add Pods via `maxSurge`. When HPA scales concurrently, total Pod counts and resource consumption can exceed normal replica counts. Include headroom for both `maxReplicas` and surge, and verify `maxUnavailable`, readiness, and capacity.

### HPA and the Metrics Pipeline

If Metrics Server or a custom metrics adapter fails, HPA cannot compute accurate recommendations. Monitor metric freshness, API availability, and HPA conditions. Stale or missing metrics must not be misinterpreted as low load.

## 12. Observing and Diagnosing Autoscaling

Basic commands:

~~~bash
kubectl get hpa -n shop
kubectl describe hpa catalog -n shop
kubectl get hpa catalog -n shop -o yaml
kubectl get deployment catalog -n shop
kubectl get pods -n shop -l app=catalog -o wide
kubectl top pods -n shop
kubectl top nodes
kubectl get events -n shop --sort-by=.lastTimestamp
~~~

When HPA does not scale as expected, check:

- Do `currentMetrics` have values and are they updating?
- Is `desiredReplicas` changing with load?
- Is `currentReplicas` converging toward `desiredReplicas`?
- Do `AbleToScale`, `ScalingActive`, or `ScalingLimited` show unusual conditions or reasons?
- Are CPU requests declared completely?
- Are new Pods Pending due to Insufficient CPU/Memory, quotas, affinity, taints, or volumes?
- Can Cluster Autoscaler expand the node group and are quotas sufficient?
- Have dependencies hit a limit where adding Pods no longer improves throughput?

| Symptom | Possible cause | Where to check |
|---|---|---|
| HPA has no metrics | Metrics Server/adapter failure or missing requests | HPA conditions, metrics API, Pod resources |
| Replicas stay flat despite high CPU | `maxReplicas` reached, wrong metric target, or HPA unable to compute | `describe hpa`, `ScalingLimited`, current/target metrics |
| Desired increases but Pods are Pending | Cluster lacks capacity or placement constraints fail | Pod Events, node Allocatable, quotas, topology |
| Scale-up too slow | Restrictive policies, stabilization, or delayed metrics | HPA behavior, sync period, metrics pipeline |
| Continuous up/down oscillation | Target too close, noisy metrics, or short stabilization window | Stabilization windows, thresholds, metric smoothing |
| Scale-down causes request errors | Reducing replicas too fast or app needs longer drain time | ScaleDown policy, readiness, graceful shutdown |
| More Pods but flat throughput | Dependency bottleneck or non-parallelizable workload | Databases, brokers, locks, connection pools, traces |

## 13. Testing Limits and Rates of Change

Before rolling out to production, test these scenarios:

1. **Sustained low load:** Does HPA scale down to `minReplicas` and remain stable?
2. **Sudden load spike:** Do replicas increase according to policy and fast enough to meet demand?
3. **Fluctuating load:** Does the stabilization window prevent continuous up/down cycling?
4. **Hitting `maxReplicas`:** Does HPA report `ScalingLimited` and does the service stay within limits?
5. **Insufficient node capacity:** Are Pending Pods detected and can the node autoscaler scale out?
6. **Dependency hitting its limit:** Does adding Pods overload the database or broker?
7. **Load drop after burst:** Does `scaleDown` retain enough Pods during warm-up or backlog draining?
8. **Losing a node:** Are remaining replicas and headroom enough to hold the SLO?

Record the time from when metrics cross the target until new Pods become Ready and serve requests. That measurement is essential for choosing `minReplicas` and `scaleUp` policies. Likewise, measure request draining and backlog processing times to set the `scaleDown` window.

Do not test by injecting synthetic load directly in production without guardrails and a safety plan. Use staging or controlled load-testing environments to establish thresholds first.

## 14. Common Configuration Mistakes

**`minReplicas` too low.** The service may lack spare replicas or fail to scale fast enough during a rapid spike. Account for baseline load, startup time, and availability requirements.

**`maxReplicas` sized only by node CPU.** Databases, brokers, IPs, quotas, or volume attachments often become bottlenecks before CPU. Size max across all dependencies.

**`scaleUp` policy too slow.** HPA calculates a large recommendation, but policies allow only a few Pods per minute. Measure response times and tune rates if SLOs require faster expansion.

**`scaleDown` without stabilization.** Replicas drop immediately on a temporary metric dip, leading to oscillation or capacity shortages when load returns. Use appropriate stabilization and policies.

**Using `Percent` at small scale without checking Pod counts.** A small percentage can round to very few replicas at low counts; consider combining `Pods` and `Percent`.

**Omitting CPU requests.** HPA cannot properly compute CPU utilization for containers lacking requests.

**Assuming HPA provisions nodes.** HPA only scales Pods; a node autoscaler is a separate mechanism and may be blocked by quotas or node pool limits.

**Ignoring `maxSurge` during rollouts.** Rollouts and HPA can simultaneously raise Pod counts temporarily, exhausting headroom.

## 15. Operational Principles

- **Set `minReplicas` from baseline load and availability:** keep enough capacity for normal load and single failures.
- **Set `maxReplicas` from real limits:** include CPU, memory, quotas, node capacity, and dependencies.
- **Scale up fast enough:** pick policies and metrics to meet service reaction-time requirements.
- **Scale down conservatively:** use stabilization windows and reduction caps to avoid oscillation, dropped requests, or killing busy workers.
- **Understand `Pods` vs. `Percent`:** use absolute counts for strict bounds and percentages to scale proportionally with workload size.
- **Measure end-to-end time:** from metric change to Ready Pods handling requests, not merely when replica counts update.
- **Monitor conditions and the metrics pipeline:** distinguish HPA lacking recommendations from Pods unable to schedule.
- **Coordinate HPA with node autoscaling, rollouts, and dependencies:** ensure underlying layers can support the replicas HPA requests.
- **Test across load scenarios:** verify min, max, ramp-up speed, ramp-down speed, and node loss.

Setting `minReplicas`, `maxReplicas`, and rate-of-change limits defines the operating envelope of autoscaling. Minimums preserve baseline capacity, maximums shield clusters and dependencies from over-expansion, and stabilization windows plus scaling policies determine how fast workloads adapt. When bounds are grounded in real load, startup times, capacity, and SLOs, HPA can scale safely and reclaim resources while preserving service availability.
