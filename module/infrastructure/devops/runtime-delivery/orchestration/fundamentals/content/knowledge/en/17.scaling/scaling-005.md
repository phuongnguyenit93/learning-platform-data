# Handling Startup Latency and Scaling Loop Stabilization Time

Autoscaling does not increase Pod counts the instant load starts rising. Kubernetes must collect metrics, calculate desired replicas, update the workload, wait for the scheduler to find nodes, pull images, start the application, and wait for Pods to reach readiness. After load drops, the system should not shrink immediately either, because metrics can fluctuate over short intervals.

The delay from when load changes until new capacity actually serves traffic is called scaling latency. Looking only at the moment HPA increases `spec.replicas` underestimates true scaling time. You need to inspect the entire chain from the metrics pipeline to Pod Ready, while configuring stabilization to avoid continuous up-and-down cycling.

## 1. How Does the Autoscaling Loop Work?

HorizontalPodAutoscaler (HPA) is a controller that periodically reads metrics, computes the required replica count, and updates the scale subresource of a workload such as a Deployment or StatefulSet. The controller does not create Pods directly; the ReplicaSet or StatefulSet controller adjusts Pods to match the desired replica count.

For a utilization-based metric, the basic calculation can be expressed as:

\[
desiredReplicas = \left\lceil currentReplicas \times \frac{currentMetric}{targetMetric} \right\rceil
\]

For example, a workload currently has 4 Pods, average CPU utilization is 90%, and the target is 60%:

\[
desiredReplicas = \left\lceil 4 \times \frac{90}{60} \right\rceil = 6
\]

HPA can propose scaling from 4 to 6 Pods. This is the baseline calculation; tolerance, missing metrics, unready Pods, min/max replica limits, and scaling behavior can alter the actual result.

Overall flow:

```mermaid
flowchart TD
    A[Workload receives higher load] --> B[Metrics collected]
    B --> C[HPA reads metrics periodically]
    C --> D[Compute desired replicas]
    D --> E[Apply min/max and scaling behavior]
    E --> F[Update scale subresource]
    F --> G[Workload controller creates Pods]
    G --> H[Scheduler picks nodes]
    H --> I[Pull images, mount volumes, run init containers]
    I --> J[Application starts and warms up]
    J --> K[Readiness succeeds]
    K --> L[Endpoints receive traffic]
```

HPA only controls the replica count. How long new Pods take to serve also depends on the scheduler, node capacity, image registry, storage, startup time, and readiness.

## 2. Components Contributing to Scaling Latency

Scaling latency is typically the sum of multiple sequential or overlapping intervals:

| Stage | What happens? | Common causes of delay |
| --- | --- | --- |
| Metrics collection | Metrics are scraped, stored, and exposed via the Metrics API | Scrape intervals, slow metrics-server/adapter, stale or missing data |
| HPA reconcile | Controller reads metrics, computes replicas, and updates scale | Sync period, high API server load, tolerance, or stabilization |
| Pod creation | ReplicaSet/StatefulSet creates new Pods | Admission webhooks, quotas, API server or controller backlog |
| Scheduling | Scheduler finds nodes matching requests and constraints | Insufficient CPU/memory, taints, affinity, topology spread, quotas, or PVC topology |
| Node preparation | Cluster Autoscaler requests new nodes if needed | Cloud provisioning, node boot, CNI, kubelet registration, and autoscaler scan interval |
| Container preparation | Runtime pulls images, mounts volumes, and runs init containers | Large images, slow registry, volume attach, long init jobs |
| Startup and warm-up | App reads config, opens connection pools, loads caches/models | Cold starts, slow dependencies, cache misses, or heavy warm-up |
| Readiness | Pod is verified able to receive traffic | Unready dependencies or high probe timeouts/thresholds |

If existing nodes have capacity, Pods can be scheduled immediately. If no suitable node exists, HPA can still raise desired replicas, but Pods sit in `Pending` until Cluster Autoscaler provisions nodes or resources are freed.

### 2.1. Measuring Time Until Capacity Is Truly Ready

Measure at least these milestones:

- `t0`: load or queue depth starts exceeding the threshold.
- `t1`: metrics reflect the new load level.
- `t2`: HPA updates desired replicas.
- `t3`: new Pods are created.
- `t4`: Pods are assigned to nodes.
- `t5`: containers begin running.
- `t6`: Pods reach Ready and appear in serving endpoints.

Total scaling latency to serving capacity is `t6 - t0`. Intervals `t1 - t0`, `t2 - t1`, `t4 - t3`, and `t6 - t4` pinpoint whether bottlenecks sit in metrics, controller, scheduling, or startup.

Do not treat the moment `HPA desiredReplicas` increases as proof that capacity is ready. Cross-check Pod Ready status, EndpointSlices, request latency, and queue backlogs.

## 3. Metrics Pipeline and HPA Reconciliation Cycle

### 3.1. HPA Needs Fresh, Accurate Metrics

HPA can consume:

- Resource metrics such as CPU and memory, typically provided by Metrics Server.
- Custom metrics for Kubernetes objects or Pods, such as request rate, active requests, or queue depth exposed via an adapter.
- External metrics from systems outside the cluster, such as pending messages or jobs to process.

Metrics Server is not a long-term metrics store. It serves current resource metrics to components like HPA and `kubectl top`. Custom/external metrics require an appropriate adapter configured with the correct APIs.

If metrics are delayed, HPA reacts late. If metrics are missing or unrepresentative of real load, HPA may miscalculate replicas or fail to adjust as intended.

### 3.2. Reconciliation Cycle

The HPA controller runs on a sync period configured in the controller manager. A common default is 15 seconds, though it can vary by version and cluster configuration. A shorter period does not automatically make the system scale faster if metrics still update slowly or Pods need several minutes to start.

When measuring latency, separate:

- Data source metrics scrape interval.
- Latency from source to Metrics API/Custom Metrics API.
- HPA reconcile period.
- Controller Pod creation and scheduler processing time.

Reducing the HPA sync period excessively can increase load on the control plane while yielding minimal gains if the bottleneck lies in Pod startup or node provisioning.

### 3.3. Choosing Metrics Matching the Load Type

CPU utilization works well when processing load increases Pod CPU proportionally. However, CPU is not a good signal for every system:

- Asynchronous workers may need to scale on queue depth or unprocessed message counts.
- APIs may need to scale on request rate, concurrency, or waiting requests.
- Workloads limited by database connections or external APIs may not improve when Pods are added.
- Memory usage can stay high due to caching even after request rate drops; scaling on memory can make scale-down difficult.

With multiple metrics, HPA computes a proposal for each metric and picks the largest replica count to meet the highest-demand metric. If one metric fails to fetch, HPA behaves conservatively and logs events/conditions; inspect the metrics API rather than assuming the controller is broken.

## 4. CPU Requests, Readiness, and the Startup Phase

### 4.1. CPU Utilization Is Computed From Requests

When HPA uses CPU utilization, the utilization percentage is computed relative to container CPU requests. If a container declares no CPU request, Pod utilization for that metric cannot be computed and HPA lacks an adequate basis for decisions.

Example:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "512Mi"
  limits:
    cpu: "1"
    memory: "1Gi"
```

If a container uses an average of 300m CPU with a 500m request, utilization is 60%. If the request is changed to 1 CPU while usage stays at 300m, utilization drops to 30% even though actual CPU consumption is unchanged. Thus, changing CPU requests alters how HPA scales.

Base requests on real load observations and application characteristics. Requests that are too low keep utilization high and can make HPA overscale; requests that are too high make utilization low and can delay scale-out. Requests also govern scheduling, so balance autoscaling behavior with node placement feasibility.

### 4.2. New Pods Can Create CPU Spikes at Startup

A new Pod often consumes high CPU while loading libraries, JIT compiling, restoring caches, or opening connections. If HPA includes startup CPU samples as normal serving load, the controller may overreact and create extra Pods while existing new Pods are still warming up.

Kubernetes HPA provides mechanisms for handling CPU initialization:

- `--horizontal-pod-autoscaler-cpu-initialization-period` defines the initial window during which a Pod's CPU samples may be ignored in calculations if considered pre-readiness. A common default is 5 minutes.
- `--horizontal-pod-autoscaler-initial-readiness-delay` defines the initial window after a Pod starts during which readiness transitions are handled under initialization rules. A common default is 30 seconds.

These are flags on the HPA controller manager, not fields placed directly inside individual HPA resources. Actual values depend on control plane configuration and Kubernetes version.

### 4.3. Readiness Probes Must Reflect Serving Capability

Readiness that triggers too early can add a Pod to endpoints before the app finishes loading configuration, caches, or essential connection pools. Readiness that triggers too late leaves capable Pods idle without traffic, extending scaling latency and concentrating load on older replicas.

Design readiness around actual ability to serve:

- Verify listeners and internal components have initialized.
- Verify strictly required dependencies for primary requests.
- Do not wait for every non-essential cache or external service to be perfect.
- Use reasonable timeouts/thresholds and avoid heavy health checks.
- When warm-up can happen concurrently, avoid forcing every Pod to load huge datasets before serving any request.

`startupProbe` gives slow-starting applications time without `livenessProbe` prematurely declaring failure. Startup probes do not mark a Pod Ready by themselves; readiness remains the signal controlling traffic eligibility.

## 5. Stabilization Windows Prevent Scaling Oscillation

Metrics can rise and fall rapidly during bursts, batch jobs, or short fluctuations. If HPA scales up immediately when a metric rises and scales down as soon as it dips, replica counts oscillate continuously, causing cold starts, cache churn, and control plane load.

`behavior` in HPA v2 allows independent control of scale-up and scale-down. The `stabilizationWindowSeconds` field retains recent replica recommendations over a time window and chooses the conservative value:

- For scale-down, the controller picks the highest recommendation in the window to avoid shrinking too early after a short metric dip.
- For scale-up, the controller picks the lowest recommendation in the window if stabilization is configured, avoiding jumping too fast on a brief spike.

Common defaults are a 0-second scale-up window and a 300-second scale-down window. These can be customized within HPA `behavior`.

Example HPA with a CPU target and scale-down stabilization window:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-api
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
```

This example allows scaling up by the larger of the two policies: up to 100% of replicas or 4 Pods within 60 seconds. Scale-down uses a 300-second stabilization window and caps reduction at 25% per 60 seconds. Values should be tuned to startup speeds, load profiles, and system capacity.

### 5.1. Stabilization Window vs. Scaling Rate Policy

These two configuration groups solve different problems:

| Configuration | Effect | Question to answer |
| --- | --- | --- |
| `stabilizationWindowSeconds` | Smooths decisions by evaluating recommendations over a time window | Should we react immediately to short-term metric changes? |
| `policies` | Caps how many Pods or what percentage of replicas can change per period | How fast can we scale up or down? |
| `selectPolicy` | Picks which policy applies when multiple policies exist | Use the fastest rate, slowest rate, or disable scaling in that direction? |

`selectPolicy: Max` selects the largest change among active policies; `Min` picks the smallest; `Disabled` turns off scaling in that direction. Check cluster-version defaults and behavior if left unspecified.

PodDisruptionBudgets do not restrict HPA scale-down. PDBs are checked when an operation uses the Eviction API; when HPA lowers `replicas`, the workload controller scales down directly to the desired count and does not use PDBs as a blocker. Therefore, configure appropriate scale-down stabilization and policies while ensuring the application handles replica reductions gracefully.

### 5.2. Choosing Stabilization Windows by Load Profile

- API services with brief load bursts and fast Pod startup: keep scale-down long enough to avoid shrinking right after a spike.
- Queue workers: consider queue depth and backlog duration; scale down when the queue stays low consistently and workers finish held messages.
- Applications with long cache warm-up: scaling down too early deletes freshly warmed Pods, forcing new Pods to be created again when load returns.
- High-node-cost workloads: scale-down must balance cost savings against reserve margin for the next burst.

Do not set overly long windows just to prevent oscillation. That retains idle replicas and raises costs. Base choices on load duration distributions, startup times, and SLOs.

## 6. Scaling Up Fast Without Exceeding Serving Capacity

Scale-up policies can limit how quickly replicas increase. If limits are too tight, HPA falls behind load; if too loose, many Pods starting simultaneously can overwhelm image registries, databases, DNS, caches, or the control plane.

When choosing scale-up speed, consider:

- Time required for one Pod to reach Ready.
- Current load level and load growth rate.
- Remaining free node capacity.
- Connection pool ramp speed and database connection limits.
- Warm-up load placed on caches or external services.
- Request retry rates and idempotency.

If a Pod takes 90 seconds to start while traffic doubles in 20 seconds, HPA reacting after metric collection cannot supply capacity immediately. Keep `minReplicas` high enough, use predictive scaling, or scale on earlier leading signals if supported.

### 6.1. Preserving Baseline With `minReplicas`

`minReplicas` maintains a minimum floor of capacity. For services with availability targets or slow startups, do not set min too low just to save cost. The baseline handles routine load and brief bursts while autoscaling brings up additional Pods.

`maxReplicas` must also be chosen deliberately. Setting it too high can overload databases or dependencies while node quotas or cloud quotas may be insufficient to provision matching capacity.

### 6.2. Using Appropriate Leading Metrics

CPU often reacts only after requests have already generated load. For workers, queue depth or pending messages can signal work ahead of time. For APIs, request rate, concurrency, or latency may reflect pressure earlier than CPU, though you must avoid scaling solely because latency rises from a slow external dependency.

When using queue depth, select metrics based on messages per worker or total backlog paired with processing-time targets. For example, if one worker averages 10 messages/second, a backlog of 6,000 messages represents roughly 600 worker-seconds. To drain it in 120 seconds takes roughly 5 workers assuming linear throughput; in practice, check concurrency, downstream limits, and startup times.

## 7. Cluster Autoscaler and Node Provisioning Latency

HPA raising replicas does not mean the cluster has nodes to run those Pods. When new Pods fail to schedule due to insufficient resources or node constraints, Cluster Autoscaler (CA) can detect unschedulable Pods and request node group expansion if properly configured.

The expansion sequence typically includes:

1. HPA increases desired replicas.
2. ReplicaSet creates new Pods.
3. Scheduler tries to place Pods but finds no eligible node.
4. Pods become `Pending` with `FailedScheduling` events.
5. CA evaluates node groups that can satisfy the Pods' requests and constraints.
6. The cloud provider provisions VMs, nodes boot, and nodes register with the cluster.
7. Scheduler binds Pending Pods onto the new nodes.
8. Runtime pulls images, mounts volumes, and starts containers.
9. Pods become Ready and start serving traffic.

CA does not scale nodes simply because cluster CPU is high; it primarily reacts to unschedulable Pods and expandable node groups. If Pods are Pending due to misconfigured affinity, PVC topology, quotas, untolerated taints, or requests exceeding node group specs, CA cannot resolve the issue.

### 7.1. Distinguishing HPA and Cluster Autoscaler

| Component | Target adjusted | Primary signal | Limits |
| --- | --- | --- | --- |
| HPA | Workload Pod count | Resource/custom/external metrics | Does not provision nodes and does not guarantee scheduling |
| Cluster Autoscaler | Node count in a node group | Unschedulable Pods and node group expandability | Does not decide how many application Pods are needed |
| VPA | CPU/memory requests and optionally limits per config | Resource usage and recommendations | May cause Pod restarts/recreation on update; requires designed HPA coordination |

### 7.2. Node Scale-Down Has Its Own Latency

When HPA reduces replicas, nodes may still host other Pods and cannot shrink immediately. CA must verify that nodes can drain safely, Pods can reschedule elsewhere, PDBs permit eviction, and local storage or affinity rules do not block removal.

CA typically enforces a cooldown delay before deleting nodes to avoid scaling down right after a brief lull. This delay is configured separately and varies by version and deployment. Therefore, infrastructure scale-down latency can be longer than HPA's stabilization window.

## 8. Interactions Between HPA, VPA, and Requests

HPA relies on CPU utilization relative to CPU requests. VPA can adjust requests based on usage. If both automatically alter CPU requests while HPA uses CPU utilization, the metric denominator shifts under VPA and can cause HPA to react differently even with constant CPU usage.

Ways to coordinate:

- Run VPA in recommendation-only mode to observe suitable requests while HPA manages replicas.
- Drive HPA with custom/external metrics when VPA must automatically adjust CPU requests.
- If combining both, clearly assign which component manages which resource and test interactions prior to rollout.

Do not let multiple controllers overwrite the same resource fields or scale subresource without explicit conventions.

## 9. Stateful Workloads and Controlled Scaling

HPA can change the replica count of a StatefulSet, but adding or removing Pods does not automatically ensure a stateful application joins or leaves a cluster safely. Databases may require bootstrapping, replication catch-up, quorum, leader election, or shard rebalancing.

Before autoscaling a StatefulSet, verify:

- Does the application support dynamic membership changes automatically?
- Can new Pods join the cluster without disrupting the leader or quorum?
- Do scaled-down Pods have procedures to drain shards/partitions and leave cleanly?
- Are PVCs retained, reused, or deleted under the proper policy?
- Does readiness reflect replication catch-up and actual role?

If a database or operator has its own scaling mechanism, use the operator-supported workflow instead of simply raising `replicas` on CPU. For some stateful workloads, scaling by job count or shards may fit better than pure CPU HPA.

## 10. Diagnosing Slow Scaling or Oscillation

### 10.1. HPA Does Not Increase Replicas Despite High Load

```bash
kubectl get hpa -n <namespace>
kubectl describe hpa <hpa-name> -n <namespace>
kubectl top pods -n <namespace>
kubectl get --raw /apis/metrics.k8s.io/v1beta1/namespaces/<namespace>/pods
```

Check:

- Can HPA read metrics?
- Are CPU requests declared for all relevant containers?
- Does the current metric exceed the target enough to clear tolerance?
- Has HPA hit `maxReplicas`?
- Is the metrics adapter throwing errors or returning stale data?
- Do HPA events/conditions report missing metrics or inability to update scale?

### 10.2. HPA Increases Replicas, But Pods Stay Pending

```bash
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pending-pod> -n <namespace>
kubectl get nodes
kubectl describe nodes
```

Look for `FailedScheduling` events, `Insufficient cpu`, `Insufficient memory`, taints, affinity, topology spread, PVC binding, and quotas. If CA is expected to act, check CA logs/metrics, node group min/max, cloud quotas, and whether instance types satisfy Pod requests.

### 10.3. Pods Run, But Take Long to Reach Ready

```bash
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> -c <container-name>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Check image pulls, init containers, volume mounts, startup probes, readiness probes, cache warm-up, DNS, and dependency connections. Measure time from container start to Ready rather than arbitrarily raising probe timeouts.

### 10.4. Replicas Oscillate Up and Down

```bash
kubectl describe hpa <hpa-name> -n <namespace>
kubectl get hpa <hpa-name> -n <namespace> -o yaml
kubectl get events -n <namespace> --sort-by=.lastTimestamp
```

Check fluctuating metrics, tolerance, `stabilizationWindowSeconds`, scale policies, requests/limits, VPA, and burst load. Also inspect queue depth, latency, and error rates to make sure scaling is not amplifying dependency failures.

### 10.5. Node Scale-Down Is Too Slow

Check remaining Pods on nodes, PDBs, local storage, node affinity, topology spread, and CA scale-down delay thresholds. A node may stay alive despite low CPU if unmovable Pods remain or draining would breach a disruption budget.

## 11. Example: Measuring and Handling a Load Surge

Suppose an API starts with three Pods, each with a 500m CPU request. Load rises and pushes average CPU utilization to 90% against an HPA target of 60%. HPA calculates a proposal of roughly five Pods (rounding up from 4.5), though scale policies and replica limits can change the actual target.

An illustrative timeline:

| Time | Event | Meaning |
| --- | --- | --- |
| 00:00 | Request rate doubles | Actual load begins rising |
| 00:10 | Metrics reflect high CPU | Scrape/ingest delay |
| 00:15 | HPA reconciles and raises desired replicas | Scaling decision recorded |
| 00:20 | New Pods created, but Pending | Existing nodes lack sufficient CPU |
| 01:10 | New node registers in cluster | CA and cloud provisioning finish |
| 01:25 | Pod scheduled and image pulled | Container starts running |
| 01:55 | Startup finishes, readiness passes | New capacity starts receiving traffic |

These timestamps only illustrate how to analyze the timeline, not default durations. If SLOs cannot tolerate nearly two minutes of wait time, increase baseline replicas, keep node headroom, reduce image/startup time, or use earlier leading signals.

When load drops, HPA retains replicas through the stabilization window and scales down gradually per policy. CA deletes nodes only after safely moving Pods and satisfying its cooldown period.

## 12. Workflow for Designing Scaling Behavior

1. **Measure baseline:** collect request rate, concurrency, CPU, memory, queue depth, startup time, and time-to-Ready.
2. **Define SLOs:** set latency/error objectives and maximum tolerable wait time for new capacity.
3. **Choose metrics:** use CPU when CPU tracks load; use custom/external metrics when queues or concurrency fit better.
4. **Set requests:** declare complete, realistic CPU requests so HPA computes utilization and the scheduler places Pods properly.
5. **Set baseline:** pick `minReplicas` and node headroom adequate for daily load and short bursts.
6. **Design startup/readiness:** prevent traffic before readiness, without holding Pods NotReady longer than necessary.
7. **Configure behavior:** set stabilization windows and scale policies for both scale-up and scale-down.
8. **Verify node autoscaling:** ensure node groups have suitable machine types, quotas, and reserve capacity.
9. **Protect dependencies:** bound database connections, queue consumers, and downstream rates so scaling does not overload dependencies.
10. **Run load drills:** generate controlled bursts, time each stage of scaling latency, and tune from measurements.

## 13. Common Configuration Mistakes

- **Missing CPU requests:** HPA cannot properly compute CPU utilization for Pods.
- **CPU requests too low:** utilization remains high, leading to excessive scaling.
- **CPU requests too high:** utilization appears artificially low, delaying scale-out.
- **Readiness too early:** Pods take traffic before warm-up or required dependency connections complete.
- **Readiness too late:** new capacity sits unused while load piles onto older Pods.
- **Liveness checking external dependencies:** a dependency blip triggers mass Pod restarts.
- **Scale-up policy too slow:** HPA fails to add Pods in time during bursts.
- **Scale-up policy too fast:** startup storms, image pull storms, or database connection storms.
- **Scale-down stabilization too short:** replicas oscillate and cache warm-up repeats.
- **Scale-down stabilization too long:** idle capacity lingers and inflates cost.
- **HPA `maxReplicas` too high:** workload overloads databases or downstream services.
- **Looking only at desired replicas:** ignoring Pending Pods, startup, and when endpoints actually serve traffic.
- **Expecting CA to provision nodes instantly:** cloud provisioning and node bootstrapping carry their own delays.
- **Uncoordinated HPA and VPA changing CPU requests:** utilization targets shift unexpectedly.
- **Autoscaling StatefulSets like stateless workloads:** risks quorum loss or unsafe cluster departures.

## 14. Practice Exercises

### Exercise 1: Measuring the HPA Control Loop

Deploy a lab Deployment with CPU requests and an HPA targeting 60%. Generate gradually increasing load and record timestamps for when metrics change, HPA updates desired replicas, Pods are created, Pods are scheduled, and Pods become Ready.

Answer: Which stage accounts for most of the scaling latency? Does HPA add replicas the instant request rate rises?

### Exercise 2: Observing Startup CPU and Readiness

Build a lab app with high startup CPU spikes and prolonged warm-up. Compare HPA behavior when readiness accurately reflects serving readiness versus when readiness succeeds prematurely.

Answer: Which decisions do startup probes and readiness probes influence? Why is CPU initialization handling needed?

### Exercise 3: Comparing Stabilization Windows

Generate a short traffic burst followed by a drop. Compare an HPA with `scaleDown.stabilizationWindowSeconds` set to 0 against 300 seconds. Observe replica counts, cache warm-up, and Pod costs.

Answer: Which configuration prevents immediate scale-down after a spike? What is the impact on cost and readiness for the next burst?

### Exercise 4: HPA and Cluster Autoscaler

Scale replicas past existing node capacity in a lab cluster. Observe Pending Pods, `FailedScheduling` events, CA behavior, new nodes, and when Pods become Ready.

Answer: Which resource does HPA adjust? Which resource does CA adjust? Why does serving capacity lag behind an increase in desired replicas?

### Exercise 5: Choosing Worker Metrics

Deploy a test queue-processing worker. Compare CPU-based HPA against queue-depth/custom-metric HPA. Measure backlog drain times and load placed on databases/downstream systems.

Answer: Which metric signals demand earlier? Under what conditions does scaling workers fail to improve throughput?

## 15. Autoscaling Operations Checklist

- [ ] Measured time from load rise to Pod Ready, not merely when desired replicas changed?
- [ ] Metrics API/adapter providing fresh, stable data?
- [ ] CPU requests fully declared if using CPU utilization?
- [ ] Request values accurately reflect workload demand and scheduling capacity?
- [ ] Startup probes and readiness probes reflect true warm-up and serving readiness?
- [ ] HPA behavior includes appropriate stabilization windows for scale-up/down?
- [ ] Scale policies cap rates of change sensibly?
- [ ] `minReplicas` enough to carry load while waiting for new Pods?
- [ ] `maxReplicas` stays within dependency capabilities and quotas?
- [ ] Cluster Autoscaler has suitable node groups, quotas, and expansion headroom?
- [ ] Monitoring Pending Pods, image pulls, volume attachments, and startup duration?
- [ ] HPA, VPA, and requests coordinated to avoid unexpected metric target shifts?
- [ ] Stateful workloads have safe join/leave, quorum, and volume procedures when scaling?
- [ ] Queue backlogs, latency, error rates, and business throughput checked after scaling?
- [ ] Practiced burst scaling, scale-down, and node provisioning in a lab environment?

Learners master this topic when they can break down scaling latency by stage, configure suitable startup/readiness probes, choose accurate metrics and requests, tune stabilization windows and scaling policies, and explain how HPA interacts with Cluster Autoscaler. The goal is adding capacity early enough to protect SLOs while avoiding replica oscillation, startup storms, and scaling beyond dependency limits.
