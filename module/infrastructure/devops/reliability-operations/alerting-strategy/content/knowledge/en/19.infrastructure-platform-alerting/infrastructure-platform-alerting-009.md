# Handling Ephemeral Resources and Automated Replica Scaling

In `DEVOPS_ALERTING_STRATEGY`, platforms must absorb short-term load spikes, manage short-lived workloads, and automatically adjust replica counts when current capacity no longer fits demand. Autoscaling allocates resources dynamically, yet changing replica counts does not automatically make a service healthier. Scaling out when a database, broker, or external quota is already saturated can amplify load and worsen an incident. Scaling in too early can strip away redundancy right before the next wave of traffic.

This lesson explains how to identify short-term resource pressure, select signals for automatic scale-out or scale-in, bound autoscaler behavior, and build alerts that help on-call engineers understand platform decisions. The objective is to handle load while protecting SLOs, downstream dependencies, and costs.

## 1. Understanding Ephemeral Resources and Short-Term Load

Short-term load is a finite-duration demand surge or drop: notification campaigns, morning login waves, scheduled batch runs, consumer backlog catch-ups, or sudden traffic spikes. Short-lived workloads can also generate ephemeral resources, such as Jobs, batch Pods, files in temporary storage, connections, or queues created for a processing run.

Before choosing a response, classify signals by resource type:

| Resource Group | Common Signals | What to Verify |
|---|---|---|
| CPU | High usage, throttling, longer processing times | Can load spread across replicas or is it bottlenecked by a single thread, lock, or shard? |
| Memory | Rising working set, OOM kills, node memory pressure | Is this legitimate load, cache growth, a memory leak, or too-low container limits? |
| Ephemeral storage | Growing ephemeral storage, `emptyDir`, logs, or temp files | Which component writes the data, can it be cleaned safely, and where are size limits set? |
| Network and I/O | Bandwidth, packets, disk latency, or throughput hitting limits | Is the bottleneck at the node, volume, network, or a dependent service? |
| Connections and concurrency | Growing connection pools, thread pools, active requests, or consumer counts | Will adding replicas overload the database and downstreams? |
| Queues | Queue depth, message age, backlog, or wait time rising | Do consumers lack capacity or are they blocked by a dependency? |
| Platform capacity | Pending Pods, nodes low on CPU/memory, exhausted quotas or IPs | Can workload autoscalers create Pods, and can the cluster provision matching nodes? |

Distinguish three frequently confused situations:

- **Legitimate burst:** traffic surges briefly, the app handles work properly, and dependencies retain capacity. Scaling out or using spare headroom may be appropriate.
- **Fault or resource waste:** memory leaks, retry storms, inefficient queries, error loops, or runaway logging. Adding replicas multiplies the problem.
- **Insufficient platform capacity:** the autoscaler requested more Pods, but the scheduler cannot place them on nodes. Check node capacity, quotas, affinity, topology, and cluster limits.

Never infer a need to scale from a single CPU spike or isolated alert. Cross-check incoming traffic, throughput, latency, error rate, backlog, and dependency health to confirm demand is real and scalable.

## 2. Building Autoscaling Signals from Service Health

Autoscaling should track signals closely tied to processing demand. CPU or memory helps detect saturation, yet does not always reflect user experience. An API can stall waiting on a database at low CPU; a worker can use little CPU while backlog grows due to capped concurrency.

Observe these metric groups together:

| Metric Group | Examples | Role |
|---|---|---|
| SLI/SLO | Request success ratio, p95/p99 latency, availability, error-budget burn | Establishes real impact and priority. |
| Demand | Requests/second, messages/second, queue depth, message age, pending tasks | Shows how much work requires processing. |
| Replica capacity | CPU, memory, throttling, concurrency, per-replica throughput | Shows remaining headroom per replica. |
| Scaling state | Desired/current/ready replicas, scale count, Pod Pending duration, startup time | Shows whether the autoscaler can act on decisions. |
| Dependencies | Database connections, query latency, broker throughput, cache hit ratio, API quotas | Bounds safe load expansion. |
| Ephemeral resources | Ephemeral storage, log size, temp files, uncleaned completed Jobs/Pods | Catches unintended accumulation. |

For every signal, define units, labels, measurement windows, data sources, collection lag, and missing-metric behavior. Avoid high-cardinality labels like user IDs, request IDs, or free-form strings unless truly necessary; such labels can overload monitoring right during an incident.

### 2.1. Choosing the Right Metric and Target

- For stateless APIs, CPU utilization can be effective if CPU is the bottleneck and `resources.requests.cpu` accurately reflects demand. Pair with request rate, latency, and error rate.
- For workers, queue depth or message age reflects demand better than CPU. Use pending messages per consumer or estimated queue drain time.
- For batch workloads, pending task counts and completion deadlines fit better than average CPU.
- For memory, understand working set and growth patterns. Process memory may stay elevated after load drops due to caches or allocators; scaling in on memory can cause replica flapping.
- For ephemeral resources, alerts on rapid growth or near-limit usage must trace back to the writers of temp files, logs, and scratch data. Adding replicas will not fix replicas writing unbounded data to a shared volume or node.

When using CPU utilization in a HorizontalPodAutoscaler (HPA), target percentages are calculated relative to the container's CPU request. Too-low requests make utilization look permanently high; too-high requests make autoscalers sluggish. Ground requests in benchmarks and testing rather than arbitrarily tweaking them to force HPA scaling.

### 2.2. Distinguishing Brief Spikes from Sustained Trends

A brief spike can be absorbed by existing headroom, queueing, or rate limiting. A sustained upward trend may require additional replicas. Determine:

1. When did load start climbing and how fast is it rising?
2. How long does the spike last compared to new replica startup and warm-up time?
3. Do SLOs and backlog keep degrading after the spike passes?
4. Can load be buffered via queues, caches, concurrency caps, or spare capacity?
5. Do dependencies keep enough headroom throughout the scale-out?

Use evaluation windows and delays tailored to the traffic pattern. Too-short windows make autoscalers chase noise; too-long windows deliver capacity late. For periodic traffic, history and forecasts help prepare ahead, though decisions still require hard bounds and live verification.

## 3. Autoscaling Layers in the Platform

Each autoscaler addresses one layer. Know which component controls replicas, container resources, or node counts so multiple controllers do not fight each other.

| Mechanism | Adjusts | When Appropriate | Limits to Remember |
|---|---|---|---|
| HPA | Kubernetes workload replica counts | Application load varies and CPU, memory, or custom metrics exist | Does not add nodes on its own; requires working metrics API and cluster capacity. |
| KEDA | Replicas driven by events or external metrics, often queues or streams | Asynchronous workloads needing backlog-driven scaling or scale-to-zero where supported | Scalers, metric source credentials, and source-failure behavior must be tested. |
| VPA | Recommends or adjusts container CPU/memory requests and limits | Sizing individual Pod resources based on observed usage | May recreate Pods; never let VPA and HPA fight over the exact same metric. |
| Cluster Autoscaler or platform node autoscaler | Node counts in node pools | Pods are `Pending` due to schedulable resource shortages | Adding nodes incurs latency and quota limits; cannot fix every scheduling constraint. |

A scaling flow typically has two stages: HPA or KEDA increases Pod counts; if existing nodes lack space, the node autoscaler adds nodes. Real response latency therefore equals metric detection + scaling decision + node provisioning (if needed) + Pod scheduling + image pull + app startup + warm-up + readiness. Base alert thresholds on this entire chain.

Never let HPA and VPA modify CPU requests in a way that causes HPA to continuously recalculate utilization over a shifting denominator. A common pattern runs VPA in recommendation mode to update requests via controlled changes while HPA scales on custom metrics or separately evaluated metrics. Always verify behavior on your exact Kubernetes version and platform.

## 4. Designing Replica Scaling Policies

A safe autoscaling policy specifies minimums, maximums, target metrics, scale-up/scale-down speeds, stabilization windows, and stopping conditions. Ground values in load tests, historical traffic, SLOs, dependency capacity, and platform quotas.

### 4.1. Defining `minReplicas` and `maxReplicas`

- **Min replicas** must preserve baseline availability, survive losing an instance or zone per architecture, and avoid excessive cold starts. Real-time services rarely suit `minReplicas: 0`.
- **Max replicas** must stay within tested capacity ceilings—factoring in CPU, memory, IPs, nodes, database connections, broker partitions, API quotas, and cost.
- **Headroom** must account for losing a node or zone, not just ideal full capacity.
- **Replica distribution** must consider topology spread, zones, and anti-affinity so replicas do not pile into one failure domain.
- **Scale-up limits** must keep pace with traffic climbs without overwhelming downstreams in a single jump.

An initial estimate can divide projected load by safe per-replica throughput:

\[
N_{\text{needed}}=\left\lceil\frac{L_{\text{forecast}}}{C_{\text{safe per replica}}}\right\rceil
\]

Where \(L_{\text{forecast}}\) is projected load over the serving window and \(C_{\text{safe per replica}}\) is measured throughput per replica while still meeting SLOs. This is only a planning baseline; add headroom, fault tolerance, warm-up margins, and dependency limits, then validate with load tests.

### 4.2. Example Bounded HPA Configuration

The example below illustrates a stateless API where CPU is a valid load proxy. Targets and bounds are samples; replace them with tested service values.

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-api
  namespace: production
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 3
  maxReplicas: 18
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
          value: 50
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Max
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
~~~

In this example, HPA keeps at least 3 replicas, caps at 18, permits bounded fast scale-up, and requires sustained load reduction before scaling down. `scaleUp` remains capped by Pod count or percentage per period; `scaleDown` uses a stabilization window to avoid shrinking right after a spike. Verify exact behavior on your Kubernetes version and against node pool limits.

When multiple metrics are configured, HPA evaluates each metric independently and picks the highest recommended replica count. That means one noisy or faulty secondary metric can trigger aggressive scaling; protect metric sources, cap `maxReplicas`, and monitor every input metric.

### 4.3. Choosing Scale-Up and Scale-Down Strategies

- Scaling up faster than scaling down suits bursty services, yet step sizes must remain within downstream capacity.
- Use a scale-down stabilization window to prevent dropping replicas during brief lulls.
- Match cooldowns and wait times to startup duration, warm-up time, and traffic oscillation intervals.
- Avoid configuring conflicting autoscalers with clashing intervals or metrics on the same workload.
- Never scale down replicas during node drains, rollouts, or incident recovery if doing so removes needed capacity.
- When queues grow fast, scale workers on backlog while capping concurrency and consumers to partition counts, connection pools, and dependency limits.

## 5. Handling Ephemeral Storage and Short-Lived Workloads

Ephemeral resources are easily overlooked because of their short lifetimes. When Jobs, Pods, temp files, or logs multiply rapidly, they can exhaust cluster capacity even though each individual job exits cleanly.

### 5.1. Jobs and CronJobs

- Set appropriate `resources.requests` and `resources.limits` on Jobs so the scheduler accounts for capacity accurately and caps usage.
- Set `activeDeadlineSeconds` for jobs with strict runtimes; configure retries and `backoffLimit` so failures do not loop forever.
- Use `ttlSecondsAfterFinished` on completed Jobs when retention rules permit cleaning up Kubernetes objects. Ship audit-required logs and outputs to durable storage before objects are deleted.
- For CronJobs, pick the right `concurrencyPolicy` (`Forbid`, `Replace`, or `Allow`) to prevent unintended overlapping runs.
- Monitor running Jobs, failed Jobs, completion durations, and uncleaned Pods.

Example:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: compact-events
  namespace: batch
spec:
  backoffLimit: 2
  activeDeadlineSeconds: 1800
  ttlSecondsAfterFinished: 3600
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: compactor
          image: example.invalid/compactor:1.0
          resources:
            requests:
              cpu: "500m"
              memory: "512Mi"
              ephemeral-storage: "1Gi"
            limits:
              cpu: "2"
              memory: "1Gi"
              ephemeral-storage: "2Gi"
~~~

The image name in the example is a placeholder. Replace it with a vetted image managed in your organization's registry. TTL cleans up completed Job objects and their Pods in Kubernetes; never rely on it to clean up data inside external volumes or systems outside the cluster.

### 5.2. Ephemeral Storage, Logs, and Temp Files

- Declare `ephemeral-storage` requests and limits whenever workloads write temporary files, disk caches, or local logs.
- Set `emptyDir.sizeLimit` when using `emptyDir` and understand the eviction behavior when hit.
- Monitor node disk space, inodes, container logs, and temp file growth rates. A node can enter `DiskPressure` even while CPU and memory stay normal.
- Clean up temp files by age, completion status, and clear ownership. Never delete files open by active processes or unpersisted data.
- Ship investigation logs to centralized logging with defined retention; never rely on ephemeral Pods as the sole copy of evidence.
- Distinguish node ephemeral storage from PersistentVolumes. Never run temporary-file cleanup routines against PVCs or durable volumes.

When ephemeral storage grows, scaling out replicas can multiply total temp file usage across nodes. Fix the writer, size limits, retention, and cleanup before considering scaling.

### 5.3. Connections and Queues

New replicas open new connections to databases, caches, or brokers. Calculate total connections at `maxReplicas`, plus background tasks, admin sessions, and sibling services. Cap per-replica connection pools so aggregate connections never exceed dependency ceilings.

For queues, cap per-worker concurrency and consumption rates. When downstreams slow down, apply backpressure and jittered retries to avoid secondary load waves. Never let an autoscaler spin up unbounded consumers when message age rises because a downstream dependency is failing.

## 6. Alerting on Autoscaling State

Alerts should notify on-call engineers when an autoscaler cannot meet demand, hits limits, or is flapping. Never page on routine replica changes; log scaling events to dashboards or event logs and alert only on sustained anomalies or user impact.

| Situation | Signals to Watch | Initial Investigation |
|---|---|---|
| HPA maxed out | Desired replicas equal max replicas while backlog, latency, or saturation remain high | Verify load legitimacy, dependencies, approved max, and node capacity |
| HPA cannot read metrics | Condition shows unavailable metrics or adapter failure | Check `metrics-server`, custom metrics adapter, permissions, and metric source |
| New Pods `Pending` | Desired rises while current/ready stalls; scheduler reports insufficient resources | Check node pools, quotas, affinity, topology spread, taints, and resource requests |
| Scaling oscillation | Replicas flip up and down rapidly, frequent scale events | Review noisy metrics, evaluation windows, stabilization, and cooldowns |
| Scale-down degrades SLOs | Replicas drop alongside rising latency, errors, or queue age | Check `minReplicas`, scale-down window, and target metrics |
| Ephemeral resources piling up | Ephemeral storage, uncleaned finished Jobs, or logs climbing continuously | Identify writer, cleanup policies, and retention |
| Downstream overloaded | Connections, query latency, brokers, or quotas worsen as replicas grow | Halt scaling, cap concurrency, and protect dependencies |

In Kubernetes with `kube-state-metrics`, start with state metrics such as `kube_horizontalpodautoscaler_status_current_replicas`, `kube_horizontalpodautoscaler_status_desired_replicas`, `kube_horizontalpodautoscaler_spec_max_replicas`, and the `ScalingLimited` condition. Exact metric names, labels, and availability vary by `kube-state-metrics` version; verify against live endpoints before adding production rules.

Conceptual alert expression when HPA sits at max capacity:

~~~promql
kube_horizontalpodautoscaler_status_desired_replicas
  >= on (namespace, horizontalpodautoscaler)
kube_horizontalpodautoscaler_spec_max_replicas
~~~

This expression only identifies that desired replicas reached max; alone it does not prove an incident. Production rules should add a sustained duration, current/ready status, workload backlog or SLO checks, exclude workloads intentionally pinned at max, and link a runbook. Join on stable identifying labels; verify exact label names in your deployed exporter.

Conceptual condition in pseudocode:

~~~text
ALERT AutoscalerAtCapacity
WHEN desired_replicas >= max_replicas
  AND (queue_age_seconds > queue_age_target
       OR service_error_budget_burn > burn_threshold)
FOR sustained_window
LABELS severity="warning"
ANNOTATIONS runbook="link-to-autoscaling-runbook"
~~~

This is pseudocode illustrating intent, not valid Prometheus syntax. When implementing, replace placeholders with verified service metrics, thresholds, labels, and windows.

### 6.1. Grouping, Inhibition, and Routing

- Group related alerts by cluster, namespace, workload, and cause so on-call sees a scaling event alongside its symptoms.
- If an exhausted node pool causes multiple Pods to stay `Pending`, prioritize the cluster/node-pool root-cause alert; secondary `Pending` alerts in the same scope can be inhibited once explained.
- Never inhibit SLO or service-outage alerts merely because HPA is scaling. An active autoscaler does not mean user impact has ended.
- Route alerts to platform or service owners appropriately. Metric adapters, schedulers, and node pools typically belong to platform teams; SLOs and app logic require service owners.
- Attach dashboards, scaling events, autoscaler config, and runbooks to alerts so responders can quickly choose the next action.

## 7. Runbook When Load Rises or Replicas Do Not Scale as Expected

Follow this order to distinguish app faults, metric errors, autoscaler caps, and missing platform capacity.

1. **Confirm impact.** Check SLOs, latency, error rate, request rate, backlog, and user scope. Decide whether the issue needs a page or monitoring.
2. **Inspect autoscaler state.** Compare desired/current/ready replicas, min/max, current metric value, target metric, conditions, events, and last transition time.
3. **Verify metric source.** Confirm the metrics API, `metrics-server`, or custom metrics adapter serves fresh data; verify units, labels, and workload scope.
4. **Inspect Pods and scheduler.** If Pods are `Pending`, check scheduling failure reasons, resource requests, node allocatable space, taints/tolerations, affinity, topology spread, and quotas.
5. **Inspect node autoscaler.** Confirm node pools can expand, quotas remain, new nodes can provision, and configs or availability zones are not blocking growth.
6. **Check dependencies.** Inspect DB connections, query latency, brokers, caches, API quotas, and concurrency. If downstreams near limits, halt further scaling and apply backpressure per runbook.
7. **Apply controlled changes.** Modify min/max, targets, or scaling policies only with authorization, clear ownership, and evidence. Record old values, rationale, expiration, and rollback steps.
8. **Verify outcome.** Watch Ready Pods, load distribution, SLOs, backlog, and dependencies over a confirmation window. Resolve alerts only once recovery criteria pass.

When HPA manages a Deployment, manually running `kubectl scale` only applies temporarily until HPA's next reconciliation loop overrides it. For emergency intervention, use approved procedures to adjust metric sources, min/max bounds, or autoscaler behavior, document the override, and revert post-incident. Never change multiple parameters simultaneously, or you will not know which change worked.

If metrics disappear, never assume the autoscaler will choose a safe replica count. Verify actual HPA/KEDA behavior on your deployed version; fire metric pipeline alerts, preserve defined minimum capacity, and escalate whenever state cannot be verified.

## 8. Decision Flow When Load Changes

~~~mermaid
flowchart TD
    A[Load or resources change] --> B[Check SLOs, demand, and saturation]
    B --> C{Legitimate and scalable load?}
    C -- No --> D[Investigate leaks, retries, errors, or dependencies]
    C -- Yes --> E{Dependencies have headroom?}
    E -- No --> F[Apply backpressure, rate limit, or fix downstream]
    E -- Yes --> G{Replicas reached target?}
    G -- No --> H[Inspect metrics, HPA/KEDA, and scheduler]
    H --> I{Missing nodes or quota?}
    I -- Yes --> J[Check node autoscaler and platform limits]
    I -- No --> K[Adjust policy per runbook]
    G -- Yes --> L[Monitor SLOs, backlog, and resources]
    J --> L
    K --> L
    F --> L
    D --> L
    L --> M{Stable over confirmation window?}
    M -- No --> B
    M -- Yes --> N[Document and close handling]
~~~

Never let a scaling loop continue without proof that new capacity improves outcomes. If replicas climb while latency, error rates, or queue age fail to drop, re-examine bottlenecks and dependencies before allowing further scale-out.

## 9. Testing Policies Before Production Use

Autoscaling must be tested as operational behavior, not merely validated as syntactically valid YAML. Use controlled environments and representative load to measure the delay from metric change to live serving readiness.

| Scenario | What to Verify |
|---|---|
| Sudden brief load spike | System absorbs burst, stays within max replicas, and avoids overloading downstreams |
| Gradual sustained load climb | Replicas scale at the right pace; SLOs and backlog return to target |
| Rapid load drop post-burst | Scale-down stabilizes cleanly, preserves `minReplicas`, and avoids flapping |
| Growing queue at low CPU | Event/queue metrics trigger properly; consumers scale within partition and dependency bounds |
| Metrics API or adapter data loss | Alerts fire, fallback behavior is understood, and on-call has a runbook |
| Node pool hits quota or Pods stay `Pending` | Alerts report capacity shortage accurately instead of falsely claiming scale-out succeeded |
| Database or broker bottlenecked | Autoscaler does not amplify load; backpressure or concurrency caps engage |
| Bulk Job completions | TTLs, log retention, and cleanup preserve required outputs while freeing ephemeral resources |
| Slow Pod startup or image pull failures | Warm-up and readiness time accounted for; no futile scale loops |
| Loss of a node or zone | Surviving replicas and topology uphold designed redundancy |

Measure at minimum detection latency, decision time, node provisioning time, Pod Ready time, backlog recovery time, and peak resource consumption. Feed measurements back to tune min/max, targets, stabilization, cooldowns, and alerts.

## 10. Example: Backlog Surge During a Short Processing Burst

A worker consumes messages from a broker. During peak hours, incoming message rate triples over ten minutes; queue age climbs and message-processing SLOs begin degrading. Average worker CPU stays moderate because consumers spend most of their time waiting on the database. CPU-based HPA misses the demand surge.

Checking traces, operations confirms the database retains headroom, the broker has unconsumed partitions, and the connection pool has clear limits. They configure queue age or pending messages per consumer as the scaling signal, cap `maxReplicas` by partition count and total connection budget, and bound per-worker concurrency. Scale-up proceeds in controlled steps while on-call monitors queue age, processing rate, DB connections, and errors.

As the surge subsides, queue age drops. A stabilization window holds replicas briefly to avoid premature scale-in after short dips; afterward, scale-down tapers gradually while retaining `minReplicas` for baseline availability. Supporting Jobs use TTLs and ship logs centrally so completed Pods clean up without losing evidence.

If the database had started saturating in that scenario, the team would halt worker scale-out, reduce concurrency, or apply backpressure. Adding consumers while a database is already overloaded only converts a backlog into a flood of concurrent queries.

## 11. Operational Checklist

- [ ] Determined whether rising load is legitimate demand, a brief burst, an app bug, or platform capacity shortage.
- [ ] Autoscaling metrics reflect real bottlenecks with clear units, windows, and data sources.
- [ ] Correlated SLOs, backlog, throughput, latency, and dependency health.
- [ ] `minReplicas` meets availability needs; `maxReplicas` fits tested limits and quotas.
- [ ] Scale-up/down rates, stabilization windows, and cooldowns match startup durations.
- [ ] HPA/KEDA, VPA, and node autoscalers have clear roles without fighting over one metric.
- [ ] Connection pools, concurrency, partitions, and downstreams tolerate `maxReplicas`.
- [ ] Jobs, Pods, temp files, and logs have suitable requests/limits, deadlines, retention, and cleanup.
- [ ] Alerts exist for HPA maxed out, broken metrics, Pending Pods, flapping, and dependency saturation.
- [ ] Runbooks document verification steps, owners, stop conditions, rollback steps, and dashboards.
- [ ] Tested bursts, sustained loads, scale-downs, broken metrics, node shortages, and downstream overload.

Consider autoscaling healthy only when new capacity actually becomes ready, load clears within SLOs, dependencies stay safe, and resources return to baseline once demand falls. A higher replica number is just a control state; what matters is service quality and operational stability.
