# Preventing Continuous Up-and-Down Oscillation From Fluctuating Metrics

Horizontal Pod Autoscaler (HPA) adjusts replica counts based on workload metrics. When load rises, HPA can add replicas to distribute traffic; when load drops, HPA can remove replicas to save resources. However, real-world metrics are always noisy: CPU spikes briefly, queues fluctuate, metrics arrive late, or new Pods have not stabilized yet. Reacting too quickly to every fluctuation can make replica counts climb and fall continuously, wasting resources, launching unnecessary Pods, and destabilizing the service.

To prevent this, view HPA as a control loop with latency, and combine suitable metrics, tolerance thresholds, stabilization windows, scaling rate limits, and minimum replica baselines. HPA decides the desired replica count; the scheduler and cluster autoscaler decide whether Pods have somewhere to run.

## 1. Why Can Autoscaling Oscillate?

HPA continuously compares the current metric against a target. If the metric exceeds the target, HPA proposes adding replicas; if it falls below the target, HPA may propose removing replicas. When a metric hovers around the threshold, scale-up and scale-down decisions can alternate.

For example, an API with a 60% CPU target:

| Time | Average CPU utilization | Reaction without smoothing |
| --- | ---: | --- |
| 10:00 | 58% | Hold steady |
| 10:01 | 72% | Scale up replicas |
| 10:02 | 54% | May scale down replicas |
| 10:03 | 68% | Scale up replicas again |
| 10:04 | 49% | Propose scaling down replicas again |

These swings can stem from short request bursts, batch jobs, cache misses, CPU throttling, uneven metric scraping, or a new replica not yet receiving full traffic. If HPA reacts immediately to every sample, the system may create Pods after load has already dropped or delete Pods right after they start.

### Common Causes

- **Noisy metrics:** CPU, request rate, or queue depth change rapidly in bursts.
- **Delayed metrics:** scraping, aggregation, and API sync latency cause HPA to react to stale data.
- **Target too close to normal load:** the workload routinely fluctuates around the scale threshold.
- **Slow replica startup:** new Pods need to warm caches, load models, or connect to dependencies before serving.
- **Flapping readiness:** Pods drop out of Service endpoints and rejoin, shifting load onto remaining replicas.
- **Overly aggressive scale-down:** Pods are terminated before the next wave of traffic arrives or before metrics stabilize.
- **Misconfigured requests:** CPU utilization is computed against CPU requests; requests set too low or too high distort utilization percentages.
- **Multiple controllers adjusting concurrently:** HPA, VPA, KEDA, or custom controllers acting on the same workload without coordination.

## 2. HPA Operates as a Control Loop

HPA is a controller running in the control plane. On each sync period, it reads metrics, calculates proposed replicas, and updates the scale subresource of the target workload.

```mermaid
flowchart TD
    A[Workload and Pod metrics] --> B[Metrics API]
    B --> C[HPA controller]
    C --> D[Compare metric against target]
    D --> E[Compute desired replicas]
    E --> F[Apply stabilization and scaling policies]
    F --> G[Update scale subresource]
    G --> H[Deployment / StatefulSet controller]
    H --> I[Create or delete Pods]
    I --> J[Scheduler and kubelet]
    J --> K[Pod Ready and serving traffic]
    K --> A
```

This loop involves multiple delays: metrics must be collected, HPA must compute, the workload controller creates Pods, the scheduler selects nodes, images pull, and the app starts up. Consequently, HPA is not a per-request instant controller.

### General Formula

Given a metric's current value and target value, HPA estimates the new replica count proportionally:

\[
\text{desiredReplicas} = \left\lceil \text{currentReplicas} \times \frac{\text{currentMetric}}{\text{targetMetric}} \right\rceil
\]

For example, with 4 replicas and current metric at 90% of target:

\[
\left\lceil 4 \times 0.9 \right\rceil = 4
\]

HPA also applies tolerance, handles missing metrics or unready Pods, enforces `minReplicas`/`maxReplicas`, and evaluates stabilization and scaling policies. This formula only illustrates the proportional direction; do not rely on it to predict exact controller decisions when metrics fail or data is incomplete.

### Tolerance: Ignoring Minor Fluctuations Around the Target

HPA uses a tolerance band to avoid scaling when the ratio between current metric and target diverges only slightly. A common default is 10%, though exact behavior depends on Kubernetes version and controller configuration. If the metric stays within the tolerance band around the target, HPA holds the current replica count.

Tolerance filters out small measurement noise. It does not smooth out sustained spikes and does not replace a stabilization window. Per-HPA configurable tolerance depends on Kubernetes version and enabled feature gates/APIs; inspect your cluster schema before using newer configuration fields.

## 3. Selecting Metrics That Reflect True Load Pressure

HPA supports multiple metric types. Choosing the wrong metric often makes HPA react poorly even when the controller works as designed.

| Metric type | Source and usage | Suitable examples |
| --- | --- | --- |
| Resource | Pod CPU or memory via the resource metrics API | APIs constrained by CPU or memory |
| ContainerResource | CPU/memory of a specific container in a Pod | Pods with sidecars consuming very different resources |
| Pods | Custom metric measured per Pod | Request rate or active tasks per Pod |
| Object | Metric attached to a Kubernetes object | Request count or metric of an Ingress/Service |
| External | Metric outside Kubernetes | Queue depth, pending messages, or external system metrics |

### CPU Utilization and Requests

In HPA, CPU utilization is typically the ratio of CPU usage to container CPU requests. If CPU requests are omitted on relevant containers, HPA cannot reliably compute utilization percentages for that metric.

For example, a container requests 500m CPU and uses an average of 300m:

\[
\text{CPU utilization} = \frac{300m}{500m} \times 100\% = 60\%
\]

If requests are set too low, utilization frequently exceeds the target and triggers continuous scale-up. If requests are set too high, utilization looks low even when the workload suffers high latency. Size requests from real resource demand and monitor them alongside latency, throughput, throttling, and error rates.

### Choosing Metrics Around the Bottleneck

- CPU fits when request handling is primarily compute-bound.
- Memory is rarely a good scale-down signal because allocated memory may not shrink with load; adding replicas does not fix leaks either.
- Queue depth fits queue workers, but account for arrival rates, processing rates, and target wait times.
- Request rate should be normalized per replica or per-Pod capacity rather than looking only at total traffic.
- Latency and error rates are key SLO signals, but require careful metric and policy design since they can reflect downstream overload or slow dependencies.

When HPA uses multiple metrics, the controller computes a proposal per metric and generally selects the largest count. This lets a single high-load signal trigger scale-up. If one metric errors while another proposes scale-down, HPA generally skips scale-down to avoid cutting capacity without complete data.

## 4. Stabilization Window: Keeping Decisions Steady Over Time

`behavior.scaleDown.stabilizationWindowSeconds` smooths scale-down decisions. Within this window, HPA inspects recent scaling recommendations and picks the highest replica count—meaning the smallest reduction observed. As a result, a brief metric dip does not immediately delete Pods.

`behavior.scaleUp.stabilizationWindowSeconds` can similarly smooth scale-up. When configured, HPA picks the lowest recommendation in the window to avoid overreacting to short spikes. Common defaults are 0 seconds for scale-up and 300 seconds for scale-down.

Example:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders
  minReplicas: 3
  maxReplicas: 20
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
    scaleDown:
      stabilizationWindowSeconds: 300
```

With this configuration, HPA can scale up when metrics exceed the target according to scale-up rules, but when metrics fall, it holds the highest replica recommendation from the past 300 seconds before reducing. That provides an observation buffer to confirm load has genuinely subsided.

### Choosing Windows by Workload Profile

| Workload profile | Configuration direction |
| --- | --- |
| API with brief spikes and fast Pod startup | Fast scale-up; longer scale-down stabilization window |
| Workers with long warm-up times | Keep replicas higher longer after queues drain; avoid scaling down unstabilized workers |
| Batch workloads running in waves | Match the window to batch intervals; avoid scaling down between waves |
| Services sensitive to cold starts | Set `minReplicas` high enough and scale down conservatively |
| High-resource-cost workloads | Balance cost against SLOs; use smoothed metrics and cap scale-down rate |

Too short a window allows oscillation. Too long a window keeps surplus Pods and slows resource reclamation. Measure load cycles, startup duration, and request durations before choosing a value.

## 5. Scaling Policies: Bounding Scale-Up and Scale-Down Speed

The stabilization window governs which recommendation is kept over time. Scaling policies cap how many replicas can change within a given interval.

A policy contains:

- `type: Pods`: caps change by an absolute number of Pods.
- `type: Percent`: caps change by a percentage of current replicas.
- `value`: maximum Pods or percentage allowed to change per period.
- `periodSeconds`: time window over which the change limit is enforced.

`selectPolicy` controls how multiple policies interact:

- `Max`: allows the largest change among the policies—useful for fast response within bounds.
- `Min`: chooses the smallest change—useful for gradual scaling.
- `Disabled`: turns off scaling in that direction.

### Example Bounding Up and Down Rates

```yaml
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
      - type: Pods
        value: 2
        periodSeconds: 60
```

On scale-up, `Max` picks the policy permitting the larger increase among declared bounds. On scale-down, `Min` picks the smaller reduction, scaling replicas down gradually. Combining a 300-second window with a tight reduction policy prevents dropping many Pods right after a brief dip.

Policies are speed limits, not target replica counts. HPA still calculates desired replicas from metrics, then applies stabilization and policies to determine the allowed change for the current cycle.

### When to Use `Max` vs. `Min`?

| Goal | Usually suitable choice | Trade-off |
| --- | --- | --- |
| Scale up fast under overload | `Max` with generous step policy | May launch many Pods at once; requires node capacity and fast image pulls |
| Scale up gradually to avoid bursts | `Min` | May react slowly to real spikes |
| Scale down conservatively | `Min` with small reduction cap | Holds spare resources longer |
| Temporarily disable scale-down | `Disabled` on `scaleDown` | Replicas never shrink automatically; requires a plan to re-enable |

Do not choose policies solely for cost savings. Scaling up too slowly risks violating latency SLOs; scaling down too quickly risks losing capacity before the next load wave arrives.

## 6. Maintaining a Baseline With `minReplicas` and `maxReplicas`

`minReplicas` sets a Pod count floor below which HPA will not scale. For services with cold starts, baseline traffic, or availability needs, a baseline ensures ready instances remain available.

`maxReplicas` caps maximum scale to protect the cluster and dependencies. Do not set max too high if databases, connection pools, IPs, or quotas cannot sustain that many Pods.

Example:

```yaml
spec:
  minReplicas: 3
  maxReplicas: 20
```

If metrics consistently ask for 30 replicas while `maxReplicas` is 20, HPA scales only to 20 and `ScalingLimited` condition can indicate the cap was reached. This is not necessarily an HPA error; it may be an intentional guardrail. Evaluate capacity, metrics, and dependencies before raising the ceiling.

For critical services, base `minReplicas` on baseline load plus redundancy needed during maintenance or node/zone loss. Do not use a PDB to replace baseline replicas; PDBs govern voluntary disruptions, while HPA controls workload scale.

## 7. Readiness and Missing Metrics During Scaling

New Pods do not immediately add serving capacity. They must be scheduled, pull images, start, initialize, and pass readiness probes. If HPA looks solely at CPU while Pods are starting up, metrics can drive unstable scaling decisions.

HPA handles unready Pods and missing metrics conservatively. In certain CPU calculations, initializing or unready Pods may be excluded from samples; when metrics are missing, the controller assumes conservative defaults to avoid overscaling on scale-up or shrinking too aggressively with incomplete data. Exact behavior depends on metric type and Pod state.

Key configuration points:

- Readiness probes must reflect when a Pod can actually serve traffic.
- Startup probes should grant slow-starting apps enough warm-up time.
- CPU requests must be declared so HPA can compute utilization.
- Avoid readiness flapping, which alters the set of Pods included in metric averages.
- Measure elapsed time from HPA requesting scale to new Pods reaching Ready; that is the true latency of new capacity.

If new Pods repeatedly fail to become Ready, adding replicas creates zero additional serving capacity. Inspect image pulls, scheduling, resource requests, probes, and dependencies before raising `maxReplicas`.

## 8. Complete HPA Example for an API

The following example retains at least three replicas, caps at twenty, targets 65% CPU, scales up faster, and scales down slower:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders
  namespace: commerce
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders
  minReplicas: 3
  maxReplicas: 20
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
        - type: Pods
          value: 2
          periodSeconds: 60
```

To allow HPA to calculate CPU utilization, the Deployment must declare CPU requests on the application container:

```yaml
resources:
  requests:
    cpu: 300m
    memory: 256Mi
  limits:
    cpu: "1"
    memory: 512Mi
```

These numbers are starting points for testing, not universal production settings. Measure actual load, CPU throttling, latency, cold starts, and cluster capacity before production rollout.

## 9. Combining HPA With Rollouts and Cluster Autoscaler

HPA updates desired replicas on a Deployment or any workload supporting the scale subresource. The Deployment controller creates or deletes Pods to match. During rollouts, `maxSurge` and `maxUnavailable` govern temporary extra or unavailable Pods; they do not replace HPA stabilization or scaling policies.

Cluster Autoscaler solves a separate layer: when Pods cannot schedule due to resource shortages, it can expand an eligible node group if configuration and infrastructure permit. Coordination flow:

1. HPA detects high metrics and raises desired replicas.
2. Deployment creates more Pods.
3. Scheduler looks for suitable nodes; if none exist, Pods stay Pending with scheduling failures.
4. Cluster Autoscaler can expand a node group to provide placement space.
5. New nodes boot, register with the cluster, and Pods get scheduled.
6. Pods pull images, start, and become Ready.

This takes time. If HPA scales up too rapidly while nodes provision slowly, many Pods accumulate in Pending. If HPA scales down too fast, it may remove replicas before new nodes finish joining or before load stabilizes.

Coordinate across design parameters:

- HPA min/max and scaling policies.
- Node group min/max, quotas, IP capacity, and cloud provider limits.
- Pod resource requests, affinity, taints/tolerations, and topology spread.
- Deployment rollout strategy and readiness.
- PDBs and minimum replicas required during maintenance.
- Capacity of databases, queues, caches, and other dependencies.

## 10. Avoiding Conflicts With Other Autoscaling Mechanisms

Only one authoritative source should manage the replica count of a workload. If a CI/CD pipeline or GitOps tool continuously applies `spec.replicas` while HPA updates the scale subresource, the two can overwrite each other.

When using HPA, let HPA manage replicas and configure GitOps/Helm not to repeatedly reset replica counts. Verify how your deployment tooling handles `spec.replicas` and the case where HPA is created after the Deployment.

### HPA and VPA

VPA adjusts CPU/memory requests or limits; HPA may use request-based CPU utilization as its scaling metric. If VPA changes requests, utilization shifts even if absolute CPU usage stays identical. Both controllers can interact unexpectedly if optimizing resources without coordination.

Ways to coordinate:

- Drive HPA with custom/external metrics instead of CPU utilization when VPA needs to adjust CPU requests.
- Use VPA in recommendation-only mode to gather suitable requests before fixing HPA settings.
- Avoid letting HPA and VPA control conflicting resource dimensions.
- Test request changes in staging and observe `desiredReplicas`.

KEDA can supply event-driven metrics and create an HPA for a workload. When using KEDA, know which controller owns the HPA and do not create a second standalone HPA targeting the same scale target.

## 11. Choosing Strategies by Load Pattern

| Load pattern | Suitable metrics | Ways to curb oscillation |
| --- | --- | --- |
| API with brief request spikes | CPU or per-Pod request rate | Fast scale-up, longer scale-down stabilization window |
| Queue workers | Queue depth, message age, or backlog per worker | Use smoothed metrics, keep workers until queue drops steadily |
| Scheduled batch jobs | Pending job counts or schedule metrics | Combine scheduled baseline scaling with HPA; avoid scaling down between batches |
| Apps with long cold starts | CPU/request rate plus readiness | Higher `minReplicas`, earlier scale-up, slow scale-down |
| Memory-bound workloads | Memory or business metrics | Check for leaks; do not assume adding Pods solves per-process memory |
| Services tied to connection-limited DBs | Request rate or queue metrics with connection caps | Cap `maxReplicas` from DB capacity, pools, and quotas |

For queue workers, using raw total queue depth can trigger steep replica spikes even when each worker drains items rapidly. Metrics like waiting messages per worker or message age often capture the target better. Base metric targets on per-worker throughput and target wait times.

## 12. Tuning Workflow to Prevent Overscaling

A practical workflow starts from observed telemetry:

1. Measure baseline load, spikes, load cycles, and application startup times.
2. Pick metrics clearly correlated with saturation or SLOs.
3. Set accurate resource requests, especially when using CPU utilization.
4. Choose `minReplicas` for baseline resilience and `maxReplicas` from dependency/cluster capacity.
5. Set scale-up fast enough to protect SLOs, while bounding bursts if node provisioning is slow.
6. Set a scale-down stabilization window to filter out short load dips.
7. Set gradual scale-down policies to avoid terminating many Pods simultaneously.
8. Test spikes, metric delays, slow Pod startups, dependency outages, and node losses.
9. Monitor `currentReplicas`, `desiredReplicas`, `currentMetrics`, HPA conditions, and events.
10. Tune one parameter at a time and compare before/after behavior.

Do not tune purely to make replica graphs look flat. The goal is holding SLOs with sensible resource usage; replicas are supposed to change with load, provided changes stay controlled and nondisruptive.

## 13. Diagnosing Continuous Up-and-Down Scaling

When replicas oscillate, identify which metric is triggering decisions, whether the metric is noisy, and how HPA evaluates stabilization and policies.

| Symptom | Possible causes | How to inspect |
| --- | --- | --- |
| Replicas jump then drop minutes later | Metric fluctuates around target or scale-down window too short | Inspect HPA `currentMetrics`, behavior, and metric history |
| High CPU utilization despite low CPU usage | CPU request too low or container requests misconfigured | Verify resource requests and utilization metric |
| HPA does not scale despite high CPU | Metrics API error, wrong target, `maxReplicas` reached, or insufficient data | `kubectl describe hpa`; check conditions and metrics-server |
| HPA scales up, Pods stay Pending | Cluster out of capacity, affinity/topology, or quota blocks scheduling | `kubectl describe pod`; inspect node allocatable and autoscaler events |
| HPA scales down too fast | Short stabilization window, aggressive reduction policy, or sudden metric drop | Inspect `behavior.scaleDown` and recommendation history |
| HPA does not scale down despite low metrics | Stabilization window, unrelated PDB check, `minReplicas`, or another metric still high | Inspect all metrics, `minReplicas`, and behavior |
| Replicas oscillate when VPA changes requests | CPU utilization shifts as the request denominator changes | Inspect VPA recommendations/updates and HPA metric type |
| HPA reports `ScalingLimited` | Hit min/max bounds or policy rate limit | Inspect HPA conditions, min/max, and scaling policies |
| HPA reports metric `unknown` | Metrics server/custom adapter failure or API permission error | Inspect APIServices, adapters, and controller events |

Useful commands:

```bash
# View current replicas, desired replicas, and metrics
kubectl get hpa -n commerce
kubectl get hpa orders -n commerce -o yaml
kubectl describe hpa orders -n commerce

# Watch replica and Pod changes
kubectl get hpa,pods -n commerce -w

# Check CPU/memory metrics
kubectl top pods -n commerce
kubectl top nodes

# Check Deployment and Pending Pods
kubectl get deployment orders -n commerce
kubectl describe deployment orders -n commerce
kubectl describe pod <pod-name> -n commerce

# Check events
kubectl get events -n commerce --sort-by=.metadata.creationTimestamp
```

Inspect HPA conditions such as `AbleToScale`, `ScalingActive`, and `ScalingLimited`, alongside `currentReplicas`, `desiredReplicas`, and `currentMetrics`. When metrics are custom or external, check the adapter/APIService and metric source; `kubectl top` only displays resource metrics and does not replace querying custom metrics.

## 14. Common Misconceptions

- **HPA reacts instantaneously to every spike:** false. HPA runs periodically, depends on the metrics pipeline, and applies tolerance/stabilization/policies.
- **Stabilization windows and scaling policies are the same thing:** false. Stabilization selects from historical recommendations; policies limit the rate of replica change.
- **Raising `maxReplicas` always makes the system healthier:** false. Databases, queues, IPs, quotas, or node capacity may not support more Pods.
- **CPU utilization does not depend on CPU requests:** false. Utilization is calculated against requests; inaccurate requests yield inaccurate HPA decisions.
- **Fast scale-down always saves money:** false. It can cause cold starts, higher latency, and trigger immediate scale-up again.
- **HPA provisions new nodes:** false. HPA adjusts replica counts; Cluster Autoscaler or node infrastructure handles node capacity shortages.
- **PDBs limit every HPA scale-down:** false. PDBs primarily protect voluntary evictions; HPA scales targets based on metrics and behavior.
- **Multiple HPAs can safely manage one Deployment:** inadvisable. Controllers can compete and overwrite the scale subresource.
- **CPU-based HPA always fits queue workers:** false. Queue depth or message age often reflects backlogs much better.
- **Unready Pods already provide serving capacity:** false. Pods must pass readiness and may take significant time before receiving traffic.

## Self-Check

**Scenario 1:** An API's CPU hovers around the 60% target, causing HPA to continuously scale replicas up and down. Explain how tolerance and the scale-down stabilization window reduce oscillation.

**Scenario 2:** A worker sees queue depth jump abruptly for 20 seconds and then drop immediately. Why might HPA create unnecessary Pods? Suggest suitable metrics or windows.

**Scenario 3:** HPA proposes 30 replicas, but `maxReplicas` is 20 and condition `ScalingLimited` appears. What does this mean and what should you verify before raising the cap?

**Scenario 4:** HPA scales up rapidly, yet many Pods remain Pending. Why has adding replicas not increased serving capacity? Which components should be inspected?

**Scenario 5:** VPA raises CPU requests from 250m to 500m while actual CPU consumption remains unchanged. How does HPA's observed CPU utilization change, and how can that affect its decisions?

**Scenario 6:** A service has a 90-second cold start and experiences brief lulls between traffic waves. Choose baseline, stabilization window, and scale-down policy principles to avoid deleting Pods too early.

Suggested answers:

1. Tolerance ignores minor deviations around the target; scale-down stabilization retains the highest replica recommendation over a recent window so a brief dip does not delete Pods right away.
2. Short queue spikes can trigger HPA scale-up even though the backlog clears before new Pods become Ready. Consider message age or backlog per worker, metric smoothing, and scale-up policies matched to startup time.
3. HPA hit its configured cap or a policy limit. Check cluster capacity, node groups, quotas, IPs, database/queue connections, and SLOs before raising `maxReplicas`.
4. New Pods must be scheduled, pull images, start up, and pass readiness. Inspect scheduler events, node allocatable resources, Cluster Autoscaler, quotas, topology, image pulls, and readiness.
5. Utilization halves because the CPU request denominator doubled. HPA may propose fewer replicas despite identical absolute CPU usage; coordinate HPA/VPA or use a more stable metric.
6. Set `minReplicas` high enough for baseline capacity, use a scale-down stabilization window longer than typical traffic lulls, and cap how many Pods can be removed per period. Exact numbers must come from measured load, cold starts, and SLOs.

Prevent autoscaling oscillation by choosing metrics tied to the real bottleneck, filtering minor noise via tolerance and stabilization, capping change rates with scaling policies, and maintaining a baseline aligned with startup times and availability needs. Monitor desired replicas alongside Ready Pods and node capacity to verify that scaling decisions actually deliver serving capacity.
