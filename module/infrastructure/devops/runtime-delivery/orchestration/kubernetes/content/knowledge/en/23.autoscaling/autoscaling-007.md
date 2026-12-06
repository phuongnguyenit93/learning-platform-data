# Stabilization Windows and Scale-Up/Scale-Down Policies

Kubernetes can automatically adjust the Pod count of a Deployment, StatefulSet, or other workload supporting the `scale` subresource using **HorizontalPodAutoscaler (HPA)**. However, adding Pods the instant CPU nudges above a threshold and removing them the instant it dips causes **replica flapping/thrashing**: new Pods continually boot, warm caches, accept traffic, and get terminated before stabilizing. That increases cost, breaks active connections, and makes latency unpredictable.

To shape scaling cadence intentionally, the `autoscaling/v2` HPA API provides `spec.behavior` with two main sections: **`scaleUp`** and **`scaleDown`**. Each can define a **stabilization window** to evaluate recent replica recommendations, plus **scaling policies** to cap replica change rates. These are **distinct yet complementary mechanisms**: one smooths decisions over recommendation history, while the other caps how many Pods can be added or removed within a time period.

Within the **Autoscaling** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, this lesson connects HPA with Pods, Deployments, Services, scheduling, metrics, RBAC, node autoscaling, workload updates, and troubleshooting. The overarching goal is operating Kubernetes via **desired state**, empirical metrics, and avoiding unintended side effects.

**After this lesson, you will be able to:**

- Explain how HPA computes **`desiredReplicas`** from CPU, memory, custom, or external metrics.
- Distinguish **scaling eligibility conditions**, the **stabilization window**, and **scale rate limits**.
- Configure `behavior.scaleUp` and `behavior.scaleDown` with `stabilizationWindowSeconds`, `policies`, and `selectPolicy`.
- Correctly interpret `Pods`, `Percent`, `periodSeconds`, and `Max`, `Min`, `Disabled`.
- Work through scale-up/scale-down examples accounting for history, targets, `minReplicas`/`maxReplicas`, and rate limits.
- Choose configurations suited to stateless APIs, expensive-startup workloads, and bursty traffic.
- Practice with an `autoscaling/v2` Deployment/HPA, generate **time-bounded** load in an isolated namespace, read HPA events/conditions, and observe gradual scale-down after load stops.
- Distinguish metric errors, Pending Pods, readiness issues, missing CPU requests, node capacity limits, and GitOps/VPA conflicts.

## 1. Where does HPA fit in orchestration?

HPA is a controller that watches metrics and **recommends replica counts** for workloads supporting the `scale` subresource. It does not directly run containers, pick nodes, or provision servers.

```mermaid
flowchart LR
    MET["Metrics API / custom metrics / external metrics"] --> HPA["HPA controller"]
    HPA --> SCALE["scale subresource: desired replicas"]
    SCALE --> DEP["Deployment / StatefulSet controller"]
    DEP --> PODS["Creates or deletes Pods"]
    PODS --> SCHED["Scheduler assigns node"]
    SCHED --> KUBELET["Kubelet runs Pod and readiness"]
    PODS --> SERVICE["Service + EndpointSlice receive Ready Pods"]
    CAP["Node autoscaler (if present)"] -. "Adds nodes when Pods cannot schedule, per solution" .-> SCHED
```

### 1.1. HPA adjusts replicas, not Pod CPU resources

If a Deployment has 3 Pods requesting 100m CPU each, HPA may ask for 5 Pods when metrics exceed the target. That **does not raise a single Pod's CPU request from 100m to 200m**. Vertical adjustment of resource requests/limits belongs to a different mechanism, such as VerticalPodAutoscaler (VPA) when installed on the platform.

Related components to distinguish:

| Component | Primary decision | What it does not guarantee by itself |
| --- | --- | --- |
| **HPA** | How many replicas are desired from metrics | Enough node capacity, Ready Pods, or even request distribution |
| **Deployment/StatefulSet** | Creates/deletes Pods to match desired replicas | The metrics driving scaling |
| **Scheduler** | Which node runs each Pod | Adding more nodes |
| **Node autoscaler** | Adds/removes nodes per demand and infrastructure policies | App meeting SLOs or Pods becoming Ready instantaneously |
| **VPA** | Recommends/adjusts container resources per configuration | Adding replicas for traffic bursts |
| **Service/EndpointSlice** | Selects active serving endpoints | Pod startup complete or immediate scaling |

**HPA increasing replicas ≠ immediate serving capacity.** New Pods still need scheduling, image pulls, app startup, passing readiness probes, and endpoint propagation. Fast `scaleUp` settings must therefore be paired with **capacity planning and startup/readiness design**.

### 1.2. Why do scale-up and scale-down need different rules?

Adding Pods too slowly causes backlogs and latency; adding them too fast can trigger thundering herds or exhaust node capacity. Removing Pods too quickly can:

- Drop active connections or in-flight requests without graceful termination.
- Flush warm caches and connection pools right before the next traffic wave arrives.
- Create a loop of "scale down → remaining Pods overload → scale back up."
- Cause heavy churn or rebalancing overhead in databases, queues, or workers.

Consequently, systems typically prefer **relatively fast scale-up** and **cautious scale-down**, though exact speeds must come from SLOs and workload traits rather than one fixed template for every app.

## 2. From metrics to recommended replicas

Before discussing stabilization, recall how HPA forms its **initial replica recommendation** from metrics.

### 2.1. Basic formula

For a metric with a clear target, the general formula is:

```text
desiredReplicas = ceil(currentReplicas × currentMetricValue / desiredMetricValue)
```

Example:

- Deployment currently has **4 replicas**.
- HPA CPU target is **60%** utilization relative to CPU request.
- Current average CPU utilization is around **120%**.

```text
desiredReplicas = ceil(4 × 120% / 60%)
                = ceil(8)
                = 8
```

This means the CPU metric **recommends 8 Pods**, not that HPA will jump straight from 4 to 8 on the very next reconcile. The recommendation is still subject to **tolerance, metric availability, min/max bounds, stabilization windows, and scaling policies**.

### 2.2. Why is CPU utilization a percentage of `requests.cpu`?

For a resource metric with `averageUtilization: 60`, the target is average CPU usage near **60% of the CPU request**, not 60% of total node CPU or 60% of the CPU limit.

For example, each Pod declares:

```yaml
resources:
  requests:
    cpu: 100m
  limits:
    cpu: 500m
```

A `60%` target corresponds to roughly **60m average CPU per Pod** in the simple case. Pods can consume more than their 100m CPU request if node/cgroup limits allow; hence utilization **can exceed 100%**. HPA does not treat `120%` as a syntax error.

If a relevant container **lacks a valid CPU request**, HPA may be unable to compute utilization and will report an inability to compute desired replicas. Setting a CPU limit without a CPU request **does not fix this**.

### 2.3. Tolerance prevents reacting to minor noise

Small metric wobbles around the target should not continuously change replicas. HPA uses **tolerance**: if the current/desired ratio is close enough to 1, the controller keeps the current replica count.

For instance, with a 60% target, measured values of 62% or 58% may stay within the cluster's tolerance band and trigger no scaling.

**Never hardcode "exceeding 60% always scales immediately."** Tolerance, reconcile interval, and controller flags vary by version and cluster setup. Read live HPA status and metrics rather than guessing from a single `kubectl top` snapshot.

### 2.4. Multiple metrics: picking the largest recommendation

When an HPA tracks CPU **and** a queue-depth metric:

```text
CPU recommendation:         5 replicas
Queue metric recommendation: 9 replicas
                     HPA considers 9 replicas
```

HPA computes desired replicas per usable metric and typically picks the **largest value**, allowing it to scale up for one pressured bottleneck even when another metric is low.

If one metric fails while remaining metrics **recommend scaling down**, HPA may **skip downscaling** to avoid reducing replicas with incomplete data. If a valid metric recommends scaling up, HPA can still scale up. Always check **HPA conditions/Events** rather than looking only at a low metric.

### 2.5. Unready Pods and missing metrics

HPA treats **unready**, starting, terminating, or metric-missing Pods conservatively depending on metric type. For CPU, the controller applies configurable initialization/readiness periods so startup CPU spikes are not mistaken for steady serving demand.

Consequences:

- Brand-new Pods may lack metrics initially, so scaling **does not match textbook division instantaneously**.
- Missing metrics are handled conservatively to reduce over-scaling risk.
- A point-in-time `kubectl top pods` snapshot **may not match the exact data or Pod set HPA evaluated** during its reconcile.

The stabilization window **does not replace** missing-metric and unready-Pod handling.

## 3. Declaring `behavior` in `autoscaling/v2`

An `autoscaling/v2` HPA looks like:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: example-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: example-api
  minReplicas: 2
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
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
      selectPolicy: Min
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
        - type: Percent
          value: 25
          periodSeconds: 60
```

This is an **illustrative template**; it only works when Deployment `example-api`, valid CPU requests, a Metrics API, and HPA permissions exist. `minReplicas=2` and `maxReplicas=12` define the Pod count bounds HPA is allowed to request.

### 3.1. Each field has a distinct responsibility

| Field | Meaning | Do not confuse with |
| --- | --- | --- |
| `behavior.scaleUp` | Smoothing and rate caps for adding replicas | The metric condition triggering scale-up |
| `behavior.scaleDown` | Smoothing and rate caps for removing replicas | Selecting which exact Pod is deleted |
| `stabilizationWindowSeconds` | Historical recommendation window evaluated to dampen oscillation | Minimum Pod lifetime or a fixed cooldown timer |
| `policies[].type: Pods` | Cap by absolute replica delta per period | Final total workload replica count |
| `policies[].type: Percent` | Cap by percentage of current replicas per period | CPU target percentage |
| `policies[].value` | Maximum allowed change for that policy rule | Current metric value |
| `policies[].periodSeconds` | Lookback period over which replica change is capped | Metric scrape interval or fixed sleep delay |
| `selectPolicy: Max` | Picks the policy permitting the **largest change** in the group | Picking the max recommendation across metrics |
| `selectPolicy: Min` | Picks the policy permitting the **smallest change** in the group | Guaranteeing replicas never drop below `minReplicas` |
| `selectPolicy: Disabled` | Disables scaling in the configured direction | Stopping the entire HPA or stopping metric collection |

**`scaleUp` and `scaleDown` are configured independently.** You can scale up rapidly and scale down slowly; symmetry is not required.

### 3.2. When `behavior` is omitted

Kubernetes applies controller defaults for HPA scaling behavior. Commonly:

- **Scale-up** defaults to a **0-second** stabilization window.
- **Scale-down** commonly defaults to **300 seconds (5 minutes)**, per HPA controller settings.
- Default rate policies typically permit scaling up by **4 Pods or 100%** every **15 seconds** (whichever is greater), while scale-down defaults allow larger steps gated by the downscale stabilization window.

Always check defaults against your cluster's **actual Kubernetes version and controller-manager configuration**. **Do not copy out the entire `behavior` block just to repeat defaults** unless required; declare it explicitly when you need an auditable operational contract.

## 4. How does the stabilization window work?

**The stabilization window evaluates the history of HPA's computed replica recommendations** instead of acting blindly on a single latest sample.

### 4.1. Scale down: takes the highest recommendation in the window

When considering a scale-down, HPA inspects recent recommendations within `scaleDown.stabilizationWindowSeconds` and picks the **highest value** in that window to avoid shrinking prematurely right after a burst.

Suppose HPA is at **8 replicas** with a **300-second** scale-down window and observes these recommendations:

| Illustrative time | Metric-recommended replicas | Note |
| --- | ---: | --- |
| 10:00 | 8 | Burst just ended |
| 10:01 | 7 | CPU begins dropping |
| 10:02 | 4 | CPU clearly low |
| 10:03 | 3 | Load remains low |

At 10:03, because **8** is still inside the 300-second history window, stabilization outputs **8** instead of dropping straight to **3**.

```text
Recommendations in window: [8, 7, 4, 3]
scaleDown stabilization → max = 8
                        → no reduction from 8 yet
```

Once the **8** recommendation ages out of the window, the controller evaluates newer recommendations and steps down according to rate policies if load stays low. That is why scale-down appears as an **intentional delay** after a spike.

**Do not interpret `300` as "wait exactly 300 seconds after I kill my load Pod, then drop all at once."** HPA records recommendations across reconcile loops; timestamps of recommendations, metric latency, metric errors, and rate limits govern the real timeline.

### 4.2. Scale up: a 0 window does not hold back increases via history

With `scaleUp.stabilizationWindowSeconds: 0`, HPA does not use lower past recommendations to hold back a higher current scale-up recommendation. This suits latency-sensitive APIs needing fast reaction.

If you configure a **positive scale-up stabilization window**, smoothing picks the **lowest recommendation** in the recent history window to ignore brief upward spikes.

Theoretical example:

```text
Scale-up recommendations in window: [5, 8, 12]
scaleUp stabilization → min = 5
```

This only illustrates how history selection works. The final result still depends on `currentReplicas`, min/max bounds, and rate policies; **never claim HPA will always jump to exactly 5** regardless of current state. A long scale-up stabilization window delays response to high load; never enable it merely for "symmetry" with scale-down.

### 4.3. A window is not a simple cooldown timer

| Stabilization window | Typical fixed cooldown timer |
| --- | --- |
| Evaluates a **set of replica recommendations** over a lookback interval | Waits a fixed duration after an event |
| Scale-down retains the **highest** recent recommendation | May block any subsequent scaling until the timer expires |
| Scale-up (when > 0) retains the **lowest** recent recommendation | Does not necessarily track metric trajectory |
| Outcome shifts as recommendation history rolls forward | Outcome is tied to an event timestamp |

HPA also enforces separate **rate policies** on change speed. Saying "I waited past the window and only one Pod scaled down" is usually not a bug: **rate policies or current metric demand** may permit only a small step.

### 4.4. Impact on workloads with caches or connection pools

A longer scale-down stabilization window helps when:

- Traffic arrives in brief spikes every few minutes.
- Pods need expensive cache warm-up or connection pool initialization.
- Frequently removing Pods causes request retries or session churn.
- New traffic bursts regularly follow closely behind previous ones.

The trade-off is keeping idle Pods running longer, increasing CPU/memory cost. Weigh **the cost of holding replicas** against **re-scaling latency and instability**, rather than defaulting to huge windows everywhere.

## 5. Scaling policies: `Pods`, `Percent`, and `periodSeconds`

Stabilization smooths recommendations; **scaling policies** cap **how many replicas can change within a time period**.

### 5.1. `Pods` policy

```yaml
policies:
  - type: Pods
    value: 2
    periodSeconds: 60
```

Meaning: allow changing at most **2 replicas under this rule** within any **60-second** lookback window tracked by the HPA controller's scale-event history.

Simple example with no recent scale events:

```text
Current: 4 replicas
Metric recommends: 10 replicas
Scale-up Pods policy: +2 in 60s
→ At evaluation time, rate policy caps increase from 4 to 6
```

**Do not mistake `periodSeconds: 60` for a cron timer forcing a 60-second sleep between every scale.** The controller keeps reconciling on its sync period and checks cumulative replica changes over the policy window.

### 5.2. `Percent` policy

```yaml
policies:
  - type: Percent
    value: 50
    periodSeconds: 60
```

This policy caps changes by a **percentage of current replicas** within the period. At 4 replicas, 50% allows ~**2 replicas**. At 12 replicas, 50% allows ~**6 replicas**, before `maxReplicas` and other constraints.

Fractional Pods are rounded per controller algorithm; never infer partial Pods. In operations, verify **actual integer limits** via HPA status and Events.

### 5.3. Why combine both `Pods` and `Percent`?

An **absolute Pod cap** controls small changes. A **Percent** cap scales proportionally with workload size.

Example:

```yaml
scaleUp:
  selectPolicy: Max
  policies:
    - type: Pods
      value: 2
      periodSeconds: 60
    - type: Percent
      value: 50
      periodSeconds: 60
```

If `current=4` and metrics recommend 10:

```text
Pods policy:    +2 in 60 seconds
Percent policy: +50% × 4 = +2 in 60 seconds
Max            = allowed increase +2
                → up to 6 replicas in this simple case
```

If `current=12` and target recommends 22, before `maxReplicas`:

```text
Pods policy:    +2
Percent policy: +50% × 12 = +6
Max            = allowed increase +6
                → up to ~18 replicas
```

These examples assume **no prior scale events remain inside the respective periods**. If 2 Pods were already added seconds earlier, remaining headroom is smaller. `minReplicas`/`maxReplicas` and stabilization still apply.

### 5.4. Scale-down with policies different from scale-up

Example:

```yaml
scaleDown:
  stabilizationWindowSeconds: 300
  selectPolicy: Min
  policies:
    - type: Pods
      value: 1
      periodSeconds: 60
    - type: Percent
      value: 25
      periodSeconds: 60
```

At **8 replicas**, with metrics steadily recommending **3**, the stabilization window no longer retaining higher values, and no recent scale events:

```text
Pods policy:         remove at most 1 Pod
Percent policy:      25% × 8 = 2 Pods
selectPolicy: Min → slower reduction, at most 1 Pod
                    → from 8 down to ~7 replicas in that step
```

`selectPolicy: Min` minimizes the **allowed magnitude of change** across policies—it does **not** mean "pick `minReplicas`" or pick the smallest metric target.

### 5.5. Policies never create scaling demand by themselves

If metrics recommend **keeping 6 replicas**, a policy permitting a 50% increase **does not make HPA scale to 9**. Policies are **speed limits**, not targets.

Likewise, if metrics recommend 4 yet `minReplicas=5`, HPA cannot drop to 4 just because `scaleDown` allows removing 2 Pods. Min/max bounds always apply.

## 6. `selectPolicy`: `Max`, `Min`, and `Disabled`

### 6.1. `Max` — choose the largest allowed change

```yaml
scaleUp:
  selectPolicy: Max
  policies:
    - type: Pods
      value: 4
      periodSeconds: 60
    - type: Percent
      value: 100
      periodSeconds: 60
```

On `scaleUp`, `Max` selects whichever policy allows adding more Pods after accounting for recent event history. At 3 replicas, `Pods +4` exceeds `Percent +100% = +3`. At 10 replicas, `Percent +100% = +10` exceeds `Pods +4`.

**Use `Max` when workloads need fast response to load increases and infrastructure has headroom or capable node autoscaling.** For heavy-startup Pods, `Max` can trigger hard-to-control startup bursts.

### 6.2. `Min` — choose the smallest allowed change

```yaml
scaleDown:
  selectPolicy: Min
  policies:
    - type: Pods
      value: 1
      periodSeconds: 60
    - type: Percent
      value: 20
      periodSeconds: 60
```

`Min` is commonly used to **step down gradually**, avoiding terminating many replicas simultaneously. On `scaleUp`, `Min` is also valid if an app cannot tolerate startup bursts, though it risks capacity shortfalls during traffic spikes.

### 6.3. `Disabled` — lock one scaling direction

```yaml
# Partial behavior snippet, not a standalone manifest
behavior:
  scaleDown:
    selectPolicy: Disabled
```

For example, used to **temporarily disable replica reductions** while investigating an incident or during a migration requiring preserved capacity. HPA can still scale up if `scaleUp` permits it.

Conversely:

```yaml
behavior:
  scaleUp:
    selectPolicy: Disabled
```

disables scaling up, **which is very risky if load can exceed current capacity**. `Disabled` does not stop the controller or freeze replicas if other controllers/operators edit the target.

**Treat a disabled scale direction as an owned, time-bounded change**, never left indefinitely after an incident. Alert whenever `scaleUp` or `scaleDown` is disabled compared to the approved baseline.

### 6.4. Directional meaning table

| Direction | `selectPolicy: Max` | `selectPolicy: Min` | `selectPolicy: Disabled` |
| --- | --- | --- | --- |
| `scaleUp` | Scales up **faster** among policies | Scales up **slower** | Does not scale up via HPA behavior |
| `scaleDown` | Scales down **faster** among policies | Scales down **slower** | Does not scale down via HPA behavior |

**Common pitfall:** **`Max` does not mean "increase" in both directions**; it means **pick the larger change** permitted by the policies. For `scaleDown`, a larger change means **removing more Pods**.

## 7. Relationship between recommendations, stabilization, and rate limits

A helpful mental pipeline:

```text
Metrics API
     ↓
Raw desired replicas from each metric
     ↓
Combine metrics + tolerance + missing/NotReady adjustments
     ↓
Apply minReplicas / maxReplicas bounds
     ↓
Stabilize against recommendation history (scaleUp/scaleDown)
     ↓
Apply rate policies against replica-change event history
     ↓
HPA sends scale subresource update
     ↓
Workload controller creates/deletes Pods; Scheduler/Kubelet act
```

This diagram is **conceptual** for learning; exact normalization order in the HPA controller can differ across versions. Do not treat this diagram as line-by-line pseudocode of Kubernetes source branches.

### 7.1. Scale-up example: rate limit caps a large metric jump

Suppose:

- `currentReplicas=4`, `minReplicas=2`, `maxReplicas=12`.
- CPU target `60%`, average CPU `120%` → formula recommends **8**.
- `scaleUp.stabilizationWindowSeconds=0`.
- Policies `Pods +2/60s` and `Percent +50%/60s`, `selectPolicy: Max`.
- No scale events in the past 60 seconds.

```text
Metric recommendation:    8
min/max bounds:           2..12 → remains 8
Scale-up stabilization:   0s → no older lower values retained
Scale-up rate limit:      +2 → capped at 6 from baseline 4
Next step outcome:        can scale from 4 to 6
```

HPA **does not guarantee** 6 Ready Pods instantly; new Pods may wait Pending or unready. The controller then keeps polling metrics and event history for subsequent steps.

### 7.2. Scale-down example: window blocks first, policy paces afterward

Suppose:

- `currentReplicas=8`; current metrics recommend **3**.
- `scaleDown.stabilizationWindowSeconds=300`.
- A recommendation of **8** still sits within the past 300 seconds.
- Downscale policies `Pods 1/60s`, `Percent 25%/60s`, `selectPolicy: Min`.

```text
Current metric recommendation: 3
History still holds 8:         stabilization retains 8
Rate policy:                   no reduction requested yet
Replicas likely remain at:     8
```

Once the high recommendation ages out and stabilization yields **3**:

```text
Metric/stabilization:       wants 8 → 3
Pods reduction cap:         at most -1
Percent reduction cap:      at most -2
selectPolicy Min:           -1
First downscale step:       roughly 7
```

Subsequent reductions depend on periods, scale events, and fresh metrics. **A 300-second window does not mean waiting another 300 seconds before each single-Pod removal**; recommendation history and scale-event rate history operate independently.

### 7.3. Why paper CPU calculations can diverge from cluster experiments

In a real cluster, there are also:

- Scrape/collection delays from Metrics Server or adapters.
- HPA reconciliation period.
- CPU missing-metric and unready-Pod adjustments.
- Skewed clocks/metric windows and tolerance.
- Multiple metrics evaluated together.
- `min`/`max` replicas, quotas, rollouts, Pending Pods, and `scale.status` replica counts.
- Prior scale events still inside `periodSeconds`.

Therefore, capture **metrics, HPA spec/status, conditions, and Events** in runbooks rather than asserting "CPU = 120%, so there must be 8 Pods."

## 8. Choosing stabilization based on service goals

No single set of HPA `behavior` values fits every workload.

### 8.1. Latency-sensitive stateless API

Characteristics:

- Traffic can jump suddenly.
- Pods boot fast with reliable readiness.
- Scaling down too fast risks immediate bounce-back spikes.

Candidate configuration to test:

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
      - type: Pods
        value: 1
        periodSeconds: 60
      - type: Percent
        value: 25
        periodSeconds: 60
```

This is a **candidate configuration**, not a universal production default. Without spare node capacity, scaling up aggressively can leave Pods Pending and strain image registries or CNI.

### 8.2. Workers/batch processors with expensive startup

For example, a worker loading a large model or warming caches for several minutes. Adding Pods too rapidly can saturate storage and networking simultaneously.

```yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 30
    selectPolicy: Min
    policies:
      - type: Pods
        value: 1
        periodSeconds: 60
      - type: Percent
        value: 25
        periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 600
    selectPolicy: Min
    policies:
      - type: Pods
        value: 1
        periodSeconds: 120
```

This candidate curbs startup storms, yet **a 30-second scale-up stabilization window can let backlogs grow before new Pods start**. Use it only when queue SLOs/deadlines permit and observability is solid.

For **Jobs/CronJobs**, HPA on a Deployment pretending to be a worker is not always ideal. Event/queue-driven scaling solutions may fit better, subject to platform support and idempotent processing.

### 8.3. High-cost apps with relatively steady load

If each replica uses heavy RAM yet starts quickly:

- Set `minReplicas` high enough to protect availability.
- Use a shorter downscale window after verifying **it does not trigger churn**.
- Allow faster reductions with `selectPolicy: Max`, while avoiding terminating too many active request-handling backends at once.
- Validate SLOs, graceful shutdown, PDBs, and connection draining time.

**Cost reduction alone is not enough reason to set `scaleDown.stabilizationWindowSeconds: 0`** directly in production. Run traffic replay/load tests and compare 5xx rates, latency, and Pod creation/deletion counts.

### 8.4. Quantitative criteria to gather

To select practical settings, measure:

| Signal | What it helps decide |
| --- | --- |
| Peak requests/s and ramp steepness | How aggressively `scaleUp` needs to react |
| Steady-state CPU/memory per Pod | Metric targets, requests, and safe headroom |
| Pod creation-to-Ready time | Whether replica scale-up adds capacity in time |
| Cache/model warm-up duration | Whether `scaleDown` stabilization should be longer |
| Request duration and connection draining | Whether removing replicas drops active requests |
| HPA scale events per hour | Whether policies are flapping or overly sensitive |
| Queue depth and processing deadlines | Whether CPU properly represents business load |
| Node provisioning latency and quotas | Whether HPA scale-ups will stall in the scheduler |
| Pod-minute cost vs. error budget | Balance between holding headroom and trimming cost |

## 9. Prerequisites before tuning `behavior`

### 9.1. Metrics API and CPU requests

For CPU resource HPA, the cluster must expose a working metrics API (typically via **Metrics Server**) and Pods need **CPU requests**. Verify:

```bash
kubectl get apiservices | grep metrics.k8s.io
kubectl top nodes
kubectl top pods -A
```

These are diagnostic commands; namespace-scoped accounts may lack cluster-wide permissions. In PowerShell, replace `grep` with `Select-String`.

If `kubectl top` fails with metrics API unavailable, **do not start by tweaking stabilization windows**. HPA needs metrics to calculate recommendations first. Tune behavior only once the metrics pipeline is healthy.

### 9.2. Readiness and startup behavior

A new Pod passes through:

```text
Pod created
  → Scheduled
  → ImagePull
  → ContainersStarted
  → Startup/readiness probes
  → Pod Ready
  → EndpointSlice adds Pod to usable backends
```

If a readiness probe reports Ready too early, the Service sends requests to an un-warmed app. If probes are too strict or time out, HPA adds Pods that never serve traffic. Fast `scaleUp` **cannot cure** Pods that fail to become Ready.

In particular, for CPU autoscaling, startup CPU spikes can distort traffic measurements. Depending on the workload, use startup probes, accurate readiness, right-sized CPU requests, and understand the HPA controller's initialization flags.

### 9.3. Quotas and node capacity limits

`maxReplicas: 20` only says HPA may **request up to 20 replicas**, not that the cluster has room for 20 Pods. Before raising bounds:

- Check namespace `ResourceQuota` and `LimitRange`.
- Verify CPU/memory requests, PVC topology, and remaining Pod IP slots.
- Check node allocatable capacity, taints/tolerations, affinity, and topology spread.
- Confirm whether a node autoscaler is active with matching pools and quotas.
- Test slow node provisioning and registry rate limits.

HPA can report `desiredReplicas=12` while the Deployment shows only **6 Ready** because 6 Pods are Pending. That is a capacity/scheduling problem, not something raising `Pods.value` can fix.

### 9.4. HPA vs. GitOps and manual replica edits

When HPA owns a Deployment's replica count, a GitOps pipeline continually applying `Deployment.spec.replicas: 2` creates an **ownership tug-of-war over replicas**.

Where HPA is active, clarify who owns `replicas`:

- Omit `spec.replicas` from the Deployment manifest managed by GitOps after initial bootstrap, if supported by your GitOps workflow.
- Or configure GitOps to ignore differences on `spec.replicas` as appropriate for your tool.
- Never use `kubectl scale deployment ...` as a lasting replica override while HPA reconciles.
- Inspect managed fields, HPA events, and GitOps sync history when replicas unexpectedly "snap back."

**Do not delete a production HPA to force a one-off manual scale** without an incident runbook and accountable owner.

### 9.5. HPA and VPA

`averageUtilization` HPA computes CPU percentage relative to **requests**. If VPA automatically changes CPU requests on the same workload, the denominator shifts and can trigger unpredictable interactions with CPU-based HPA.

HPA and VPA can coexist when metrics and strategies are deliberately separated (for instance, HPA on a metric independent of CPU requests), but never enable both independently on the same resource expecting stability out of the box.

## 10. Bounded lab: observing scale-up and scale-down

This lab creates an **isolated namespace**, an HTTP Deployment with **simulated CPU work**, a ClusterIP Service, and an `autoscaling/v2` HPA. One client Pod sends requests for **180 seconds**, then exits. The goal is to gather evidence that HPA **adds replicas when CPU exceeds target** and **avoids dropping immediately when load stops** due to stabilization and rate policies.

**Safety and bounds:** run only in a sandbox with Metrics Server/CPU metrics and adequate node capacity. The HPA sets `maxReplicas: 8`, containers have CPU/memory limits, the client stops after a finite duration, and no public LoadBalancer/Ingress is created. Even bounded Pods/CPU load consume sandbox resources/cost; never run this in production namespaces or unauthorized shared clusters.

### 10.1. Lab prerequisites

You need:

1. `kubectl` pointed to an authorized **sandbox context**.
2. Permissions to create namespaces/Deployments/Services/HPAs/Pods and read Events/metrics.
3. Metrics Server or compatible resource metrics provider supplying CPU usage to HPA.
4. Nodes able to pull `python:3.12-alpine` and `busybox:1.36` (or approved equivalents).
5. Capacity/quota for up to 8 small server Pods; otherwise scale down the cap or study the manifests offline.

Verify:

```bash
kubectl config current-context
kubectl cluster-info
kubectl top nodes
kubectl get apiservices | grep metrics.k8s.io
```

If you lack node-read access but have your own namespace, verify the Metrics API against Pods you create later. If the cluster lacks a Metrics API, **do not install Metrics Server with `cluster-admin` just for this exercise**.

### 10.2. Create the namespace and verify permissions

```bash
kubectl create namespace hpa-behavior-lab

kubectl auth can-i create deployments.apps -n hpa-behavior-lab
kubectl auth can-i create services -n hpa-behavior-lab
kubectl auth can-i create horizontalpodautoscalers.autoscaling -n hpa-behavior-lab
kubectl auth can-i create pods -n hpa-behavior-lab
kubectl auth can-i get pods -n hpa-behavior-lab
```

If the namespace already exists or belongs to someone else, pick another approved name and update every command consistently. Never use `kube-system`, another project's namespace, or workloads handling live traffic.

### 10.3. Save manifest `01-hpa-workload.yaml`

The workload exposes two paths:

- `GET /health` returns a lightweight response for readiness.
- `GET /work` executes bounded simulated CPU computation per request.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: autoscale-web
  labels:
    app: autoscale-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: autoscale-web
  template:
    metadata:
      labels:
        app: autoscale-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: server
          image: python:3.12-alpine
          imagePullPolicy: IfNotPresent
          command: ["python", "-B", "-u", "-c"]
          args:
            - |
              import hashlib
              from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

              class Handler(BaseHTTPRequestHandler):
                  def do_GET(self):
                      if self.path == "/health":
                          payload = b"ready\n"
                      elif self.path == "/work":
                          hashlib.pbkdf2_hmac(
                              "sha256", b"kubernetes-lab", b"fixed-demo-salt", 180000
                          )
                          payload = b"work-done\n"
                      else:
                          self.send_response(404)
                          self.end_headers()
                          return
                      self.send_response(200)
                      self.send_header("Content-Type", "text/plain")
                      self.send_header("Content-Length", str(len(payload)))
                      self.end_headers()
                      self.wfile.write(payload)

                  def log_message(self, format, *args):
                      return

              ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 192Mi
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /health
              port: http
            initialDelaySeconds: 5
            periodSeconds: 20
            timeoutSeconds: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: v1
kind: Service
metadata:
  name: autoscale-web
spec:
  type: ClusterIP
  selector:
    app: autoscale-web
  ports:
    - name: http
      port: 8080
      targetPort: http
      protocol: TCP
```

**Note:** the Python code in `args` uses only the Python standard library and requires no pip or Internet access at runtime. It computes `pbkdf2_hmac` to burn CPU per request. No endpoint accepts sensitive data or writes to a PVC; this is **not a production application**. Actual load depends on CPU throttling, requests, nodes, and requests/s.

The **100m** CPU request serves as HPA's denominator for `averageUtilization`; the **500m** CPU limit only caps container CPU usage and is not the HPA target.

### 10.4. Save manifest `02-hpa-policy.yaml`

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: autoscale-web
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: autoscale-web
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Pods
          value: 2
          periodSeconds: 60
        - type: Percent
          value: 50
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Pods
          value: 1
          periodSeconds: 60
        - type: Percent
          value: 25
          periodSeconds: 60
```

Explanation:

- `minReplicas: 2`: maintains at least two Pods on the scale target.
- `maxReplicas: 8`: prevents requesting more than eight server Pods even if CPU climbs high.
- `averageUtilization: 60`: targets ~60m CPU per Pod given the 100m request under simple conditions.
- `scaleUp`: no stabilization delay, rate-capped at **+2 Pods or +50%/60s**, choosing the larger increase.
- `scaleDown`: evaluates recent recommendations over **300 seconds**, then reduces by at most **-1 Pod or -25%/60s**, choosing the smaller reduction.

These values are chosen for observability and low cluster risk, **not as universal production defaults for all APIs**.

### 10.5. Dry-run, apply, and inspect initial state

```bash
kubectl -n hpa-behavior-lab apply --dry-run=server \
  -f 01-hpa-workload.yaml
kubectl -n hpa-behavior-lab apply --dry-run=server \
  -f 02-hpa-policy.yaml

kubectl -n hpa-behavior-lab apply -f 01-hpa-workload.yaml
kubectl -n hpa-behavior-lab rollout status \
  deployment/autoscale-web --timeout=180s
kubectl -n hpa-behavior-lab apply -f 02-hpa-policy.yaml

kubectl -n hpa-behavior-lab get deployments,pods,services,hpa -o wide
kubectl -n hpa-behavior-lab describe hpa autoscale-web
kubectl -n hpa-behavior-lab top pods
```

Wait a few metric cycles before concluding HPA is idle or broken. `TARGETS: <unknown>/60%` may appear briefly before the Metrics API reports samples for new Pods; if it persists, inspect Events/conditions.

### 10.6. Save load-generator Pod `03-limited-load.yaml`

One BusyBox Pod runs two HTTP request loops for **at most 180 seconds**, then exits. Requests go to the **internal ClusterIP Service**, never public URLs.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: limited-load
  labels:
    app: hpa-lab-load
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          end=$(( $(date +%s) + 180 ))
          run_load() {
            while [ "$(date +%s)" -lt "$end" ]; do
              wget -q -T 4 -O /dev/null \
                http://autoscale-web:8080/work || true
            done
          }
          run_load &
          run_load &
          wait
          echo "bounded load finished"
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 250m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Prerequisite:** on clusters enforcing default-deny NetworkPolicies, the client needs DNS egress and TCP/8080 access to the backend, and the backend must allow that ingress. Never create an allow-all NetworkPolicy just to make a lab run; use an appropriately configured test namespace or skip write steps if safe traffic cannot be permitted.

### 10.7. Run bounded load and observe HPA

```bash
kubectl -n hpa-behavior-lab apply --dry-run=server \
  -f 03-limited-load.yaml
kubectl -n hpa-behavior-lab apply -f 03-limited-load.yaml

# Watch replica count and CPU; repeat commands during the lab.
kubectl -n hpa-behavior-lab get hpa autoscale-web
kubectl -n hpa-behavior-lab get deployment autoscale-web
kubectl -n hpa-behavior-lab top pods -l app=autoscale-web
kubectl -n hpa-behavior-lab describe hpa autoscale-web
```

To stream updates live:

```bash
kubectl -n hpa-behavior-lab get hpa autoscale-web --watch
```

Press **Ctrl+C** to exit `--watch`; it does not alter resources. When metrics flow normally, you may see CPU utilization exceed target and HPA step up from 2 to 3, 4, or higher per policy history.

**No specific replica sequence is guaranteed**: total requests/s, CPU limits/throttling, Pod creation speed, readiness, Metrics Server, HPA sync, and node capacity all vary. If CPU does not exceed target, do not immediately tweak HPA policies; inspect the load Pod and actual CPU first.

### 10.8. Observe gradual scale-down after load stops

The client exits after ~180 seconds. Inspect:

```bash
kubectl -n hpa-behavior-lab get pod limited-load
kubectl -n hpa-behavior-lab logs pod/limited-load
kubectl -n hpa-behavior-lab get hpa autoscale-web
kubectl -n hpa-behavior-lab describe hpa autoscale-web
kubectl -n hpa-behavior-lab get deployment autoscale-web
```

Expected if scale-up occurred earlier:

1. Once load stops, CPU drops back to baseline.
2. Metrics begin recommending fewer replicas.
3. **The 300-second scale-down stabilization window** holds replicas up for a while.
4. Once high recommendations age out of history, **rate policy `Min`** paces scale-down in steps.
5. HPA never reduces below `minReplicas: 2`.

One check right after the client exits is **not enough** to conclude the window did not work. Record timestamps, HPA conditions/Events, and CPU readings over several intervals.

### 10.9. Behavior reading exercise without stressing the cluster

Using the **lab** `02-hpa-policy.yaml`, compare these two options on paper:

**Option A — cautious scale-down:**

```yaml
scaleDown:
  stabilizationWindowSeconds: 300
  selectPolicy: Min
  policies:
    - type: Pods
      value: 1
      periodSeconds: 60
    - type: Percent
      value: 25
      periodSeconds: 60
```

**Option B — faster scale-down, higher oscillation risk:**

```yaml
scaleDown:
  stabilizationWindowSeconds: 0
  selectPolicy: Max
  policies:
    - type: Pods
      value: 4
      periodSeconds: 60
    - type: Percent
      value: 50
      periodSeconds: 60
```

Discuss: if traffic alternates 1 minute high and 1 minute low, which configuration is far more likely to induce **scale-up ↔ scale-down** flapping? If Pods take 90 seconds to become Ready, what is the impact?

**Do not feel compelled to apply Option B**: theory and observation data suffice for this exercise. If you do test it, run strictly in a sandbox with small replica caps, zero real users, and Option A saved for rollback.

### 10.10. Scoped lab cleanup

```bash
kubectl -n hpa-behavior-lab delete -f 03-limited-load.yaml \
  --ignore-not-found
kubectl -n hpa-behavior-lab delete -f 02-hpa-policy.yaml \
  --ignore-not-found
kubectl -n hpa-behavior-lab delete -f 01-hpa-workload.yaml \
  --ignore-not-found
```

Delete the namespace only if **you created it exclusively** and verified no one else's resources live inside it:

```bash
kubectl delete namespace hpa-behavior-lab
```

Never delete Metrics Server, alter controller-manager flags, or scale non-lab workloads during cleanup.

## 11. Reading HPA status, conditions, and Events

An HPA is much more than its `REPLICAS` column. Useful inspection commands:

```bash
kubectl -n hpa-behavior-lab get hpa autoscale-web -o yaml
kubectl -n hpa-behavior-lab describe hpa autoscale-web
kubectl -n hpa-behavior-lab get events \
  --sort-by=.metadata.creationTimestamp
```

### 11.1. Key fields to compare

| Field | How to read it |
| --- | --- |
| `spec.minReplicas` / `spec.maxReplicas` | Replica bounds HPA can request |
| `spec.metrics` | Which metrics drive scaling and their targets |
| `spec.behavior` | Stabilization and rate policies in both directions |
| `status.currentReplicas` | Current replicas observed by HPA |
| `status.desiredReplicas` | Replicas desired by controller |
| `status.currentMetrics` | Metrics reported by HPA after querying sources |
| `status.conditions` | Why the controller can or cannot scale |
| `metadata.generation` | Latest spec generation |
| `status.observedGeneration` (if present) | Generation already processed by the controller |

**`status.desiredReplicas` is not equal to Ready Pods**. Compare it against Deployment `spec.replicas`, `status.replicas`, `status.readyReplicas`, Pending Pod counts, and Ready EndpointSlices.

### 11.2. Three common conditions

- **`AbleToScale`:** whether the controller can access the scale subresource and execute scaling.
- **`ScalingActive`:** whether the controller can compute/operate from current metrics.
- **`ScalingLimited`:** whether the recommendation is capped by min/max bounds or normalization/rate behavior, depending on case and reason.

Exact `reason` strings in Events/conditions (e.g., metric unavailable or scaling limited) **can differ across controller versions**. Read `type`, `status`, `reason`, and `message` together; never deduce the whole cause from one table row.

### 11.3. When to capture evidence

| Phase | What to save |
| --- | --- |
| Before load | HPA YAML, CPU requests, Ready Pods, baseline metrics |
| As load rises | CPU/`currentMetrics`, `desiredReplicas`, scale events |
| As new replicas appear | Pending/Ready Pods, scheduling Events, rollout |
| When load stops | End timestamp, CPU drop, desired/current replicas |
| During downscale window | Low metrics while replicas stay elevated |
| After downscaling | Replica history, scale event count, request latency/errors |

Never log tokens or user data. This lab uses dummy payloads and aggregate metrics only.

## 12. Issues commonly mistaken for stabilization bugs

### 12.1. Missing metrics or misconfigured targets

If HPA displays `<unknown>` and `FailedGetResourceMetric`, look at Metrics Server, API permissions, resource requests, or Pod metric freshness.

**The stabilization window cannot fabricate metrics for a missing adapter.** Fix the metrics pipeline and requests first before tuning rate policies.

### 12.2. Low CPU yet replicas do not decrease

It is not always the 300-second window:

- `scaleDown.stabilizationWindowSeconds` still retains higher past recommendations.
- `scaleDown.selectPolicy: Disabled`.
- A slow rate policy such as `Pods 1/120s` paces scale-down gradually.
- Another metric, like queue depth, still recommends keeping replicas up.
- Another metric is failing, causing HPA to skip unsafe scale-down.
- Replicas are already at `minReplicas`.
- One Pod shows low CPU while the Deployment average evaluated by HPA differs.
- The controller has not finished reconciling after a recent change.

### 12.3. High CPU yet replicas do not increase

Possible causes:

- `scaleUp.selectPolicy: Disabled`.
- `maxReplicas` reached or the rate policy exhausted its quota for the period.
- Metrics API is returning no usable data.
- Missing CPU request or misconfigured target metric.
- Wrong `scaleTargetRef` or missing scale permissions.
- Deployment rolling out / unready Pods causing conservative handling.
- Insufficient node capacity: HPA **already raised desired**, while Pods sit Pending.

**Distinguish "HPA did not request an increase" from "HPA requested an increase, yet Pods cannot run."** Those belong to two different controllers.

### 12.4. Repeated scale-up/scale-down loops

Potential causes:

- Target sits too close to normal load, amplified by tolerance and noisy metrics.
- CPU-based scaling fails to reflect queues or in-flight work.
- Downscale window too short or downscale rate too steep.
- Pod warm-up causes CPU fluctuations.
- HPA and GitOps/manual `replicas` edits fighting over control.
- Stateful workloads lacking graceful draining or misconfigured sticky connections.

Do not immediately slap on a 3600-second stabilization window to mask everything. That keeps **excess capacity idling for an hour** while the underlying metric/request mismatch remains.

## 13. Troubleshooting table: symptom → verification → action

| Symptom | Possible cause | Evidence and remediation |
| --- | --- | --- |
| HPA `TARGETS: <unknown>` | Metrics Server/adapter, new Pod lacks metrics, metric read RBAC | `kubectl top`, `describe hpa`, Events, requests |
| `FailedGetResourceMetric` | Missing CPU request or unavailable metric | Inspect Deployment resources and Metrics API |
| `FailedComputeMetricsReplicas` | One or more metrics cannot be computed | Check `status.conditions`/Events, metric source |
| CPU above target yet HPA stays at 2 Pods | Tolerance, `maxReplicas`, disabled scale-up, rate history, missing metrics | Check HPA conditions and `spec.behavior` |
| HPA desired rises yet Ready replicas stay flat | Pending Pods, image pull, quotas, node lacking CPU/RAM, readiness | `get pods`, `describe pod`, `get events` |
| Rapid scale-up overloads nodes | Aggressive `Max`/Percent cap, requests too low, slow node provisioning | Check scale events, QoS/requests, SLOs, node autoscaler |
| CPU dropped yet replicas stay high | Downscale stabilization, another metric, downscale rate, `minReplicas` | Wait past history window, read Events |
| HPA refuses to shrink even after window | Failing metric, `Disabled`, `minReplicas`, rate events, controller sync | Inspect all metrics and conditions |
| Pods shrink very slowly | `Min` with `Pods 1/60s` or long period | Compute policy change limit and inspect history |
| Pods shrink too fast then jump back up | Too-short window, `Max` downscale, spiky traffic, cache warm-up | Replay traffic, raise stabilization on evidence |
| `selectPolicy: Max` yet small increase | `Max` selects the **policy cap**, still bound by metric target, min/max, recent events | Compare desired recommendation vs. policy limit |
| HPA changes replicas, GitOps resets to 2 | Both HPA and GitOps manage `spec.replicas` | Clarify source of truth; configure GitOps ignore |
| Pods OOM after HPA scales | Low memory limit, high per-Pod load, or CPU metric blind to RAM | Check `OOMKilled`, memory requests/limits |
| Pods become Ready late so HPA "feels slow" | Startup/readiness probes, image pulls, taints/affinity | Measure time-to-ready, rollout, scheduler |
| Long queue yet low CPU | CPU does not reflect queue backlog | Pick an appropriate custom/external metric |
| HPA targets StatefulSet yet replicas stay flat | `targetRef`/scale subresource, storage/scheduling blocking Pods | Read conditions, PVC binding, Pod Events |
| Metrics swing rapidly yet replicas hold steady | Tolerance, missing/unready metrics, stabilization | Distinguish raw metrics from controller math |
| No scaling when `minReplicas=maxReplicas` | Lower and upper bounds are equal | This fixes the replica count |
| HPA `scaleUp` left `Disabled` after incident | Temporary emergency edit never reverted | Review baseline and GitOps audit |
| Replicas increased yet traffic still errors | Service/EndpointSlice, readiness, NetworkPolicy, external LB, or app state | Trace request path end-to-end |

### 13.1. Quick sequential runbook

**Step 1 — Right context, HPA, and target**

```bash
kubectl config current-context
kubectl -n hpa-behavior-lab get hpa autoscale-web -o yaml
kubectl -n hpa-behavior-lab get deployment autoscale-web -o yaml
```

**Step 2 — Are metrics usable?**

```bash
kubectl -n hpa-behavior-lab top pods -l app=autoscale-web
kubectl -n hpa-behavior-lab describe hpa autoscale-web
```

**Step 3 — Is there a gap between Desired and Ready?**

```bash
kubectl -n hpa-behavior-lab get deployment autoscale-web
kubectl -n hpa-behavior-lab get pods -l app=autoscale-web -o wide
kubectl -n hpa-behavior-lab get events \
  --sort-by=.metadata.creationTimestamp
```

**Step 4 — Recompute bounds:**

1. Does current/target metric recommend scaling up or down?
2. Does another metric recommend a higher replica count?
3. Are `minReplicas`/`maxReplicas` clipping the target?
4. Do older recommendations still sit inside `stabilizationWindowSeconds`?
5. Do recent scale events still sit inside `periodSeconds`?
6. Is `selectPolicy` picking the larger or smaller cap, or is it `Disabled`?

**Step 5 — Once HPA requests the right replicas:** investigate the Deployment controller, scheduler, kubelet, CNI, readiness, Node autoscaler, and endpoint serving.

## 14. Observability, SLOs, and guardrail design

### 14.1. Metrics to plot alongside replica count

Never plot only a "Replicas" graph and declare HPA healthy. Combine:

- HPA current/desired replicas, scale events, and conditions.
- CPU utilization vs. requests/targets; custom/external metric sources if present.
- Ready/Unavailable Pods, Pending count, restarts/OOMs, time-to-ready.
- Requests/s, p95/p99 latency, 5xx errors, queue depth or work-in-progress.
- Node capacity, scheduling latency, and autoscaler provisioning duration.
- Pod-minute / CPU-memory cost and time spent holding excess capacity.

An HPA with smooth replica graphs yet **high p99 latency** likely tracks the wrong metric or suffers from slow startup.

### 14.2. KPIs to measure flapping

Useful indicators:

```text
Scale events per hour
Up↔down direction reversals per 30 minutes
Idle replica-minutes after traffic drops
Time from load rise → Pod Ready
Request error rate during rollouts/scale-down
Queue wait time during scale-up
Pods terminated shortly after becoming Ready
```

**Minimizing flapping does not mean forbidding scaling.** Balance responsiveness against stability; if tail latency spikes during peaks, do not lengthen scale-up stabilization just to boast fewer scale events.

### 14.3. Useful alerts

- HPA `ScalingActive=False` persistently or metric target `<unknown>`.
- HPA `ScalingLimited=True` while latency/queues breach thresholds.
- `desiredReplicas` consistently above `readyReplicas`.
- Pods Pending due to missing resources/taints/PVCs with no new nodes arriving.
- App 5xx errors rising during scale-down windows.
- `scaleUp.selectPolicy: Disabled` active outside a maintenance window.
- GitOps sync repeatedly overwriting `spec.replicas` against HPA.

Never apply a single generic threshold across every app. Align alerts to SLOs and error budgets to avoid noisy pages when HPA is merely following policy.

### 14.4. Production change workflow

1. Capture baseline HPA YAML, metrics, SLOs, Pod startup time, and scale events.
2. Clarify the objective: faster scale-up, smoother scale-down, or lower cost?
3. Propose **one or a few reasoned behavior edits**, e.g., lowering `scaleDown` from 600s to 300s.
4. Test in staging with **bounded** traffic replay, measuring both SLOs and cost.
5. Canary in a small workload/namespace if policy allows.
6. Monitor target metrics and Ready Pods; avoid changing HPA and requests/limits simultaneously without a measurement plan.
7. Maintain YAML `behavior` rollback in GitOps instead of editing `replicas` directly and leaving drift.
8. Record quantitative results and update runbooks.

## 15. Interactions with rollouts, scale-to-zero, and other mechanisms

### 15.1. Deployment rollout concurrent with scaling

During a Deployment rollout:

- Old and new Pod revisions coexist temporarily.
- `maxSurge`/`maxUnavailable` and HPA desired replicas both affect total Pod count.
- New Pods may exhibit different startup CPU profiles than old Pods.
- Scheduler/quotas may need temporary headroom for the rolling update.

Never assume `replicas=6` in HPA means **strictly 6 Pod objects exist** at every instant of a rollout; the Deployment strategy can add temporary surge Pods.

### 15.2. Can HPA scale to zero?

Standard CPU/resource HPAs with positive `minReplicas` **are not an arbitrary scale-to-zero solution**. Some modes/versions support scale-to-zero with specific feature gates and object/external metrics, or external event-driven systems provide it. Do not put `minReplicas: 0` into a CPU-only manifest assuming every cluster accepts it.

If business needs require scale-to-zero, verify **official platform support**, zero-to-one wake-up signals, cold-start latency, and how requests are held/handled when zero Pods exist.

### 15.3. Queue autoscaling differs from CPU autoscaling

A worker waiting on messages can show **low CPU despite a huge backlog**; many I/O-bound connections make CPU a poor proxy for load. In such cases, use custom/external metrics (such as queue length per replica) or an approved event-driven scaler. `behavior` still paces HPA once policies apply, yet **it cannot turn CPU into a suitable business metric**.

### 15.4. StatefulSets, PDBs, and graceful termination

Scaling down a StatefulSet deletes Pods according to controller ordering/policies, impacting data, PVCs, and cluster membership. For stateful systems, **scale-down safety** depends on application protocols and quorum—not just HPA stabilization.

PDBs regulate **voluntary disruptions** within their scope, but **cannot be relied upon to block every HPA or Deployment replica reduction**. Inspect controller/application semantics, `preStop`/`terminationGracePeriodSeconds`, and draining rather than configuring aggressive `scaleDown` assuming a PDB will catch everything.

## 16. Stabilization and scaling policy configuration checklist

1. **Pick a metric reflecting real demand:** CPU/memory or business-aligned custom/external metrics.
2. **Set accurate CPU requests:** `averageUtilization` divides by requests, not CPU limits or node capacity.
3. **Verify healthy Metrics API/adapters:** do not tune `behavior` while `TARGETS` shows `unknown`.
4. **Understand `minReplicas`/`maxReplicas`:** they bound HPA decisions, without auto-provisioning nodes.
5. **Tune scale-up to SLOs:** a `0` window allows fast response, subject to startup time and node capacity.
6. **Tune scale-down to cost and stability:** retain higher recommendations in the window for spiky workloads.
7. **Do not confuse stabilization with cooldowns:** the window looks at recommendation history, not a fixed timer after each scale.
8. **Compute `Pods`/`Percent` accurately:** watch scale events within `periodSeconds` and treat policies as caps, not targets.
9. **Interpret `Max`/`Min` per direction:** `Max` allows larger changes, `Min` allows smaller changes.
10. **Audit `Disabled`:** require a purpose, owner, expiry, and alerts if left disabled.
11. **Inspect all HPA metrics:** one failing metric can block downscaling even when CPU is low.
12. **Read conditions and Events:** `AbleToScale`, `ScalingActive`, `ScalingLimited`, and `reason`/`message`.
13. **Separate desired from Ready:** Pods can sit Pending on CPU/quotas/PVCs/taints before serving.
14. **Measure time-to-ready:** optimize images/caches, `startupProbe`, and `readinessProbe`.
15. **Avoid GitOps/HPA conflicts:** ensure a single owner controls `Deployment.spec.replicas` by design.
16. **Review HPA/VPA coordination:** changing CPU requests alters the utilization denominator.
17. **Measure flapping and SLOs:** scale events, p99 latency, 5xx rates, queue wait, Pod-minute costs.
18. **Test both scale-up and scale-down:** bounded load, stop load, observe full windows and rate periods.
19. **Avoid disruptive experiments:** isolated lab namespace, bounded CPU/replicas/duration, never touch production.
20. **Maintain rollbacks and runbooks:** keep baseline behavior YAML, CI reviews, GitOps audits, and SRE contacts.

## 17. Self-check questions

1. What does HPA modify directly, and why does it not replace the scheduler or node autoscaler?
2. Write the basic `desiredReplicas` formula from current/target metrics; with 4 Pods, current CPU utilization 120%, and target 60%, what is recommended?
3. Is `averageUtilization: 60` evaluated against CPU request, CPU limit, or total node CPU?
4. Why can omitting proper CPU requests on Pods break CPU HPA calculations?
5. Must `behavior.scaleUp` and `behavior.scaleDown` use the same stabilization window?
6. Does the scale-down stabilization window normally pick the **min or max** recommendation in history? Why?
7. Does a positive scale-up stabilization window normally pick the **min or max** recommendation in history?
8. Why does `stabilizationWindowSeconds: 300` not mean "after 300 seconds delete exactly one Pod"?
9. What does `type: Pods, value: 2, periodSeconds: 60` mean?
10. How does `type: Percent, value: 50` compare to `Pods: 2` when current replicas grow from 4 to 12?
11. Does `selectPolicy: Max` inside `scaleDown` scale down faster or slower than `Min`?
12. With 8 replicas, scale-down policies `Pods 1/60s` and `Percent 25/60s`, and `selectPolicy: Min`, how many Pods can be removed at most in a simple step?
13. If metrics recommend 8 Pods yet `maxReplicas: 6`, can HPA request 8?
14. If `scaleUp.selectPolicy: Disabled` while traffic doubles, what risk arises?
15. If an HPA has multiple metrics and one errors while CPU recommends scaling down, how might HPA react?
16. Why might `kubectl top` CPU at one instant differ from the metric HPA evaluated?
17. HPA `desiredReplicas=10`, yet the Deployment has only 6 Ready Pods: which layers need checking?
18. Why do liveness/readiness/startup probes matter to autoscaling even though they are not inside the HPA manifest?
19. What happens if GitOps repeatedly applies `Deployment.spec.replicas: 2` while HPA requests 6?
20. Why can VPA automatically tuning CPU requests affect an `averageUtilization` HPA?
21. After stopping load, CPU drops yet replicas do not shrink immediately: list at least four valid reasons.
22. Can a default-deny NetworkPolicy break a load-generator lab even when HPA and metrics work fine?
23. Can you set `scaleDown.stabilizationWindowSeconds: 0` solely to save cost without measuring SLOs? Why or why not?
24. Which metrics verify that a behavior change both reduced flapping and preserved user experience?

**Answer hints:** (1) HPA updates replica counts on the scale subresource; scheduler picks nodes; node autoscaler manages nodes. (2) `ceil(4×120/60)=8`. (3) CPU request. (4) Cannot calculate CPU percentage relative to request. (5) No; both directions configure independently. (6) Max, to avoid dropping right after a spike. (7) Min, to avoid reacting to brief upward spikes. (8) Window scans recommendation history; scaling also depends on metrics, rate events, and min/max. (9) Caps change to 2 Pods over a 60-second policy lookback. (10) Percent scales with replica count; Pods stays fixed. (11) Scales down faster. (12) At most about one Pod, assuming no recent scale events and stabilization allows downscaling. (13) No, capped at `maxReplicas`. (14) Capacity shortfall, latency, and backlogs since HPA cannot scale up. (15) May block downscaling due to missing metric data. (16) Different metric windows, Pod sets, reconcile timing, and missing-metric logic. (17) Pending Pods, quotas, nodes, scheduler, images, readiness, and rollouts. (18) They govern when Pods serve traffic and how HPA treats new Pods. (19) Replica drift/oscillation between two controllers. (20) Request is the denominator of CPU utilization. (21) Stabilization window, rate limits, `minReplicas`, another metric, missing metrics, `Disabled`, reconcile lag. (22) Yes, if DNS/TCP is blocked by policy. (23) No; risks flapping and dropped requests. (24) Scale events, Ready Pods, p95/p99 latency, 5xx rates, queue depth, and cost.

**Key takeaway:** **HPA stabilization windows and scaling policies solve two separate problems.** `stabilizationWindowSeconds` evaluates **replica recommendation history** to filter transient swings: scale-down typically picks the **highest** recent recommendation, while a positive scale-up window picks the **lowest**. `policies` with `periodSeconds` cap **scale-up/scale-down speed**, where `selectPolicy: Max` allows larger changes, `Min` allows smaller changes, and `Disabled` locks a direction. Actual outcomes also depend on **metrics, CPU requests, min/max bounds, Pod readiness, node capacity, and controller sync**. Validate with **bounded load, HPA conditions/Events, Ready Pod counts, SLOs, and cost**, and apply changes through a rollback-ready workflow.
