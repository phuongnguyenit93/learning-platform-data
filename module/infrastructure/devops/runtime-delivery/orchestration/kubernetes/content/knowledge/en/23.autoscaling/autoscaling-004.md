# CPU or Memory Targets and Their Relationship to Requests

## 1. Why is an HPA target of 60% not 60% of node CPU?

Suppose a Deployment `checkout-api` has three Pods, and each Pod declares:

```yaml
resources:
  requests:
    cpu: 100m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 512Mi
```

An operator creates a HorizontalPodAutoscaler (HPA) with a CPU target of `averageUtilization: 60`. Many people mistakenly think HPA creates new Pods when node CPU reaches 60%, or when a container uses 60% of its `500m` limit. **Both are wrong for `Resource/Utilization` metrics.**

For **HPA CPU utilization**, the denominator is the **CPU request of the relevant containers/Pods**, not node CPU capacity and not the CPU limit. A Pod using 90 millicores with a 100-millicore request has **90% utilization relative to its request**; an HPA targeting 60% evaluates that value as high.

Similarly, a 70% memory target is typically **memory usage reported by the metrics API relative to the memory request**, not a percentage of the memory limit or node RAM.

This topic belongs to the **Autoscaling** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. It connects Pod, Deployment, Service, metrics, requests/limits, scheduling, and autoscaling management to **desired-state** principles and safe Kubernetes operations.

### After this lesson, you will be able to

1. Distinguish `requests`, `limits`, CPU/memory usage, and HPA `Utilization` or `AverageValue` targets.
2. Calculate sample desired replica counts from current usage and targets, while understanding rounding, tolerances, and practical limits.
3. Write an `autoscaling/v2` HPA using CPU or memory for a Deployment, knowing the Metrics Server prerequisites.
4. Explain why missing requests can prevent HPA from calculating utilization, and why limits are not the denominator.
5. Contrast CPU—which tends to drop easily after scaling—with memory involving caches, heaps, working sets, and allocations that resist shrinking.
6. Read `kubectl describe hpa`, `kubectl top`, Pod resources, and Events to diagnose `<unknown>`, `FailedGetResourceMetric`, Pending Pods, or oscillating scale.
7. Practice CPU HPA in a lab namespace with small, bounded load, observe scale-out/scale-down, and clean up resources properly.

## 2. Requests, limits, and usage are three distinct concepts

Kubernetes uses `resources.requests` and `resources.limits` to schedule and enforce resource constraints. HPA is a controller that adjusts a workload's **replica count** when metrics change. Keep the boundaries clear:

| Attribute | Role for scheduler/runtime | Relationship to HPA Resource Utilization |
| --- | --- | --- |
| `requests.cpu` | CPU requested for the scheduler to determine node placement; also affects CPU share during contention | **Denominator** for CPU utilization |
| `limits.cpu` | CPU cap enforced via runtime cgroup throttling | **Not the denominator** for CPU utilization |
| `requests.memory` | Memory requested for the scheduler to compute Pod capacity | **Denominator** for memory utilization |
| `limits.memory` | Memory cap; exceeding it can cause container `OOMKilled` | **Not the denominator** for memory utilization |
| Observed CPU usage | CPU consumed during the metric window | **Numerator** for CPU utilization |
| Observed memory usage | Memory value exposed by the Metrics API, typically working set | **Numerator** for memory utilization |

### 2.1. A CPU request is not a "CPU ceiling"

`requests.cpu: 100m` means 0.1 CPU core is **requested** for scheduling and resource sharing. A container can consume **more than 100m** when node capacity exists and no lower limit restricts it. For example, `requests.cpu: 100m` and `limits.cpu: 500m` allow usage up toward 500m depending on CPU quota/throttling.

If usage is 250m, CPU utilization relative to request is:

\[
\frac{250m}{100m}\times100\%=250\%.
\]

**HPA utilization above 100% is mathematically normal**, not proof of a metrics error. It shows the container is using more CPU than its request.

### 2.2. A memory request is not exclusively dedicated RAM

`requests.memory: 256Mi` does not carve out an untouchable 256Mi block exclusively for the app. The scheduler uses requests to track total requested capacity per node; runtime/cgroups and memory policies govern execution. A container may use more than its request up to its limit under certain conditions.

If the memory metric reports 192Mi:

\[
\frac{192Mi}{256Mi}\times100\%=75\%.
\]

An HPA with a 70% memory target will see this Pod as above target, though whether replicas increase immediately depends on **tolerance, valid Pod count, metrics availability, and the controller algorithm**.

### 2.3. When requests equal limits

If a Pod declares `requests.cpu: 500m` and `limits.cpu: 500m`, CPU utilization approaches 100% when hitting the limit. However, the numbers coinciding **does not mean HPA measures against the limit**; request and limit simply happen to share the same value.

If an app maintains 90m usage and you raise the CPU request from 100m to 300m, utilization drops from **90% to 30% without usage changing at all**. Adjusting requests alters both scheduling and autoscaling behavior, not just metadata.

### 2.4. CPU and memory units

`1000m CPU = 1 CPU`, `250m = 0.25 CPU`. Metrics Server reports CPU as average cores/millicores consumed over the measurement window—not "a process using 250% of a node" in HPA terms.

Memory `Mi` is mebibytes (2²⁰ bytes), `Gi` is gibibytes (2³⁰ bytes). Do not confuse `250Mi` with `250m`: the former is memory size, whereas the latter for CPU is thousandths of a core.

## 3. Where does HPA read metrics and what does it adjust?

An `autoscaling/v2` HPA watches a workload with a **Scale subresource** such as a Deployment and updates desired replicas from metrics. For standard CPU/memory resource metrics, the flow looks like:

```mermaid
flowchart LR
    A["Kubelet / container runtime"] --> B["Metrics Server"]
    B -->|"metrics.k8s.io API"| C["HPA controller"]
    R["Deployment Pod template: requests"] --> C
    T["HPA target: CPU/memory"] --> C
    C -->|"Update Scale subresource"| D["Deployment spec.replicas"]
    D --> E["ReplicaSet creates/deletes Pods"]
    E --> F["Scheduler places Pods on nodes"]
    F --> A
```

These steps are **asynchronous**: metrics are sampled periodically; the HPA controller computes on a sync interval; Deployment/ReplicaSet create Pods; the scheduler needs capacity; new Pods must start and become Ready. HPA **does not create nodes** or conjure Metrics Server if the cluster lacks it.

### 3.1. Metrics Server is a common prerequisite

CPU/memory HPA Resource metrics require the Metrics API, commonly served by **Metrics Server** at `metrics.k8s.io`. Running:

```bash
kubectl --context LAB_CONTEXT top pods -n LAB_NAMESPACE
```

helps verify usage visibility, though **it does not guarantee HPA will work flawlessly**. For instance, Metrics Server may have metrics for other Pods while a newly created workload's Pods lack samples yet, or HPA may fail to compute utilization due to missing requests.

Read-only API checks when permitted:

```bash
kubectl --context LAB_CONTEXT get apiservice v1beta1.metrics.k8s.io
kubectl --context LAB_CONTEXT top nodes
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE top pods
```

The APIService name `v1beta1.metrics.k8s.io` is common across clusters; some distributions manage metrics differently. If you see `Forbidden`, request minimal read access or ask the platform team—**never grant `cluster-admin`** just to learn HPA. If the Metrics API is not working, the HPA lab will have no CPU/memory metrics to react to.

### 3.2. HPA adjusts replicas, not requests/limits

HPA does not raise `requests.cpu` from 100m to 200m or alter `limits.memory`. HPA increases or decreases the **Pod replica count** via the Scale subresource.

Example:

```text
Deployment:
  current replicas = 2
  each Pod cpu request = 100m
  HPA CPU target = 60%

When HPA recommends 4 replicas:
  Deployment.spec.replicas is updated to 4
  ReplicaSet creates additional Pods
  Scheduler tries to place Pods onto nodes
```

If nodes lack room, new Pods may stay **Pending**. HPA succeeded in scaling at the API level, yet the app gained no extra serving capacity. That is why you must inspect the scheduler, ResourceQuotas, Cluster Autoscaler/Node autoscaling (if present), readiness, and Service endpoints.

### 3.3. Do not attach two independent HPAs to the same Deployment

Two HPAs pointing at one Deployment can fight over updating `spec.replicas`, producing unpredictable results. If you want to scale on **both CPU and memory**, configure **two resource metrics inside a single HPA** so the controller evaluates them together.

With GitOps/Helm, prevent another controller from continually forcing `Deployment.spec.replicas` back to a static value while HPA updates it. Define clearly which component owns the `replicas` field in your deployment workflow.

## 4. CPU `averageUtilization`: requests as the denominator

A CPU HPA uses a `Resource` metric with target type `Utilization`:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-cpu
  namespace: storefront
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
```

**Meaning:** HPA tries to adjust Pod count so average CPU usage stays around **60% of the measured workload's CPU requests**. This is an approximate control target, **not a guarantee every Pod always sits at 60%**.

### 4.1. Basic formula

Under simple conditions—when Pods share the same CPU request, metrics are valid, and ignoring special adjustment rules:

\[
\text{desiredReplicas}=
\left\lceil
\text{currentReplicas}\times
\frac{\text{currentMetricValue}}{\text{desiredMetricValue}}
\right\rceil.
\]

For resource utilization, `currentMetricValue` is current utilization and `desiredMetricValue` is target utilization.

For example, three Pods each requesting 100m and each using roughly 90m CPU:

\[
\text{CPU utilization}=\frac{90m}{100m}\times100\%=90\%.
\]

\[
\text{desiredReplicas}=
\left\lceil 3\times\frac{90}{60}\right\rceil
=\left\lceil4.5\right\rceil=5.
\]

HPA may recommend 5 replicas, **unless constrained by `minReplicas`, `maxReplicas`, tolerance, scale policies, or other conditions**. In the example HPA with `maxReplicas: 8`, 5 is within bounds.

### 4.2. Example needing no scaling

Two Pods with 100m requests, each using 60m:

\[
\text{currentUtilization}=60\%, \quad
\text{desiredReplicas}=\lceil2\times60/60\rceil=2.
\]

If CPU increases very slightly, say from 60% to 63%, HPA may hold steady due to **tolerance** and stabilization policies. Do not assume a 1% difference causes immediate scale-out.

### 4.3. What if requests differ across Pods?

During a rollout, old and new Pod revisions may declare different requests. Calculating utilization across mixed samples, missing metrics, and readiness states is more complex than the uniform case; **do not extrapolate exact Deployment HPA decisions from one Pod's average CPU**. Inspect HPA status, per-revision Pod requests, actual metrics, and Events to diagnose.

**Best practice:** keep CPU requests consistent across replicas within a revision and tune requests via profiling/resource planning rather than altering requests arbitrarily to nudge HPA up or down.

## 5. Memory `averageUtilization`: requests remain the denominator, but the signal is harder to interpret

A memory `Utilization` HPA also uses **memory request** as the denominator:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-memory
  namespace: storefront
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 70
```

**This example HPA is for learning syntax—do not apply it alongside the section 4 CPU HPA on the same Deployment.** To use both metrics, combine them in **a single HPA** as shown in section 7.

### 5.1. Memory utilization calculation example

With `requests.memory: 256Mi` and current memory metric around `224Mi`:

\[
\text{memory utilization}=
\frac{224Mi}{256Mi}\times100\%
=87.5\%.
\]

With 3 replicas and a 70% target:

\[
\text{desiredReplicas}=
\left\lceil3\times\frac{87.5}{70}\right\rceil
=\left\lceil3.75\right\rceil=4.
\]

That is a **basic estimate** under valid data conditions. With varying requests per Pod, missing metrics, or active stabilization windows, actual results may differ.

### 5.2. Why does memory not reflect load like CPU?

Request-processing CPU usage usually rises and falls with work volume. Memory is trickier:

- **Caches:** apps keep cached data even after traffic drops, so memory usage does not fall proportionally.
- **Heaps/JVM:** runtimes may retain allocated heap so working set memory stays high after GC.
- **Leaks:** memory climbs steadily due to bugs; adding replicas does not cure a leak and can cause more Pods to consume memory.
- **Warm-up:** new Pods load models, caches, and connections; memory spikes even before serving traffic.
- **OOM:** too-low memory limits cause `OOMKilled`; HPA does not replace safe limits and profiling.

For example, each Pod holds a mostly fixed 220Mi cache. HPA adds Pods, and each new Pod also holds a 220Mi cache. Memory utilization **does not drop**, so the controller can keep scaling up to `maxReplicas`, **increasing total cluster memory usage** without relieving per-Pod pressure.

### 5.3. When is memory HPA appropriate?

Memory utilization can work when memory usage **genuinely scales proportionally with divisible work** and drops when replicas are added. For JVMs, large-cache systems, or stateful workloads, consider tracking request rate, queue length, in-flight requests, latency, or custom/external metrics matched to the architecture. Non-resource metrics are a broader topic requiring dedicated metrics adapters.

**Do not choose a 70% memory target thinking it guarantees 30% headroom below the memory limit.** 70% is calculated **against request**, not limit. If `request=256Mi` and `limit=1Gi`, a 70% target is roughly 179Mi usage in simple math—very different from 70% of 1Gi.

## 6. `Utilization` and `AverageValue`: two ways to set targets

In `autoscaling/v2`, a `Resource` CPU/memory metric can specify its target as a **percentage of requests** or as an **absolute average usage per Pod**.

| Target type | Config field | Denominator/unit | Effect of changing requests |
| --- | --- | --- | --- |
| `Utilization` | `averageUtilization: 60` | CPU/memory usage **relative to requests**, in % | Changing requests changes %, even if usage is unchanged |
| `AverageValue` | `averageValue: 80m` (CPU) | **Absolute average CPU usage per Pod**, millicores | Does not use requests as the target denominator |
| `AverageValue` | `averageValue: 256Mi` (memory) | **Absolute average memory usage per Pod** | Does not use requests as the target denominator |

### 6.1. CPU AverageValue example

```yaml
metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: AverageValue
        averageValue: 80m
```

HPA tries to keep average CPU usage near **80m CPU per Pod**, mathematically independent of whether the request is 100m or 200m. **Requests remain crucial** for scheduling, CPU shares, and cluster capacity accounting.

### 6.2. Memory AverageValue example

```yaml
metrics:
  - type: Resource
    resource:
      name: memory
      target:
        type: AverageValue
        averageValue: 256Mi
```

Here the target is an average absolute memory usage of ~256Mi/Pod. It **is not a 256Mi memory limit** and does not mean HPA guarantees every Pod stays below 256Mi.

### 6.3. What happens if requests are missing?

With `Utilization`, HPA requires **requests for the measured resource** on containers in the target Pods to calculate percentages. If a container omits a CPU request while HPA tracks Pod CPU utilization, the controller may fail to compute utilization and report an error (e.g., `FailedGetResourceMetric` or a missing-request message).

With `AverageValue`, HPA measures absolute values and **does not need requests as a denominator** for that metric. However:

- the metrics API still must supply valid usage;
- the scheduler still needs sensible requests for placement;
- `LimitRange`/admission may inject default requests;
- if another `Utilization` metric exists in the same HPA, it still requires requests;
- missing requests lead to unpredictable scheduling and capacity behavior.

**Do not use `AverageValue` as a shortcut to skip resource planning.** It only changes target definition, not CPU/memory capacity limits.

## 7. Multi-metric HPAs, replica bounds, and stabilization behavior

### 7.1. CPU and memory in the same HPA

If an application genuinely needs scaling on both CPU and memory, declare **both resource metrics in one HPA**:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-autoscale
  namespace: storefront
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
    - type: Resource
      resource:
        name: memory
        target:
          type: Utilization
          averageUtilization: 75
```

Typically, the controller computes a **replica recommendation per metric**, then selects the **largest recommendation** among valid metrics. For example, CPU recommends 4 and memory recommends 6; the controller picks 6, then applies min/max, stabilization, and scaling policies.

**Watch out for failing metrics:** if one metric cannot be fetched and remaining valid metrics only suggest scaling down, HPA may **skip scaling down** to avoid cutting capacity on incomplete data. In some cases where valid metrics suggest scaling up, it may still scale up. Always read actual Events/conditions rather than relying on a single `currentMetrics` line.

### 7.2. `minReplicas` and `maxReplicas` are bounds, not real capacity

`minReplicas: 2` maintains at least 2 replicas via HPA when the scale target behaves normally. `maxReplicas: 10` stops HPA from requesting more than 10. Neither guarantees the scheduler has nodes for Pods, images pull cleanly, Pods become Ready, or Service endpoints serve traffic.

At 200% CPU utilization relative to requests, HPA may want to scale dramatically; with `maxReplicas=4`, it stops at 4 even while CPU stays high. Distinguish **HPA being capped** from **HPA not working**.

### 7.3. Tolerance and stabilization intervals

HPA does not necessarily react to every tiny fluctuation:

- **Tolerance** ignores small ratio deviations around the target; many controllers default to around 10%, though this depends on cluster/version configuration.
- **Metrics sampling** and controller sync intervals introduce lag, especially for newly created Pods.
- **CPU initialization/readiness windows** make the algorithm treat CPU samples from new/unready Pods conservatively.
- **Missing metrics** cause conservative re-estimation to avoid erroneous scaling.
- **Scale-down stabilization** retains higher recommendations over a window to curb rapid up/down flapping. Five minutes is a common default, not a universal guarantee across all clusters.

Therefore, there is normally a lag between load starting and Pods increasing; after load stops, Pods may **not drop immediately**. Do not treat that as an error if status/Events show the controller is stabilizing or waiting for metrics.

### 7.4. `behavior` in HPA v2

You can customize scale-up/scale-down rate limits:

```yaml
behavior:
  scaleUp:
    stabilizationWindowSeconds: 0
    selectPolicy: Min
    policies:
      - type: Pods
        value: 2
        periodSeconds: 60
      - type: Percent
        value: 100
        periodSeconds: 60
  scaleDown:
    stabilizationWindowSeconds: 300
    policies:
      - type: Pods
        value: 1
        periodSeconds: 60
```

This is an **illustrative `HPA.spec` snippet**, not a complete HPA. `selectPolicy: Min` on `scaleUp` chooses the **less aggressive** policy among those declared; do not use it without checking spike-recovery needs. `scaleDown.stabilizationWindowSeconds: 300` configures a 5-minute stabilization window, reducing flapping risk at the cost of keeping extra Pods longer.

Do not design `behavior` from one short test. Factor in traffic patterns, startup times, Service readiness, latency SLOs, resources/quotas, and cost risk.

## 8. How wrong or missing requests make HPA behave unexpectedly

### 8.1. Requests set too low

Suppose a service normally uses 150m CPU per Pod, yet requests only 25m:

\[
\text{utilization}=\frac{150m}{25m}\times100\%=600\%.
\]

A 60% CPU HPA may recommend massive scaling. Yet after scaling, each Pod might still consume 150m due to non-splittable work, startup overhead, or fixed background CPU. The result is **more Pods and higher cluster CPU** without necessarily reducing latency.

A 25m request also tells the scheduler each Pod needs very little capacity, risking overpacking a node and causing CPU contention. **Never artificially lower requests to "make HPA scale earlier"** instead of measuring and analyzing the workload.

### 8.2. Requests set too high

An app uses 150m CPU while requesting 1000m:

\[
\text{utilization}=\frac{150m}{1000m}\times100\%=15\%.
\]

A 60% CPU HPA has no reason to scale out on that CPU metric, even if users see high latency from downstream dependencies, queue backlogs, or throttling elsewhere. Overly high requests can also leave Pods **Pending because the scheduler lacks allocatable CPU**, wasting capacity.

### 8.3. CPU limit lower than demand

With a 100m request and 100m CPU limit, a workload wanting 300m gets cgroup-throttled. Observed CPU usage hovers near 100m (~100% utilization) even though actual demand is higher. HPA can add replicas if traffic distributes; however, **individual Pods remain throttled** and per-request latency rises.

Track runtime/monitoring CPU throttling and latency metrics. HPA does not replace right-sized CPU limits and cannot fix a single-threaded critical section that cannot be parallelized.

### 8.4. Mismatched memory requests and limits

If the request is 64Mi while the process needs 300Mi and the limit is 512Mi, memory utilization can exceed 400%. A 70% memory HPA may scale to max even when memory demand is fixed per process. If the limit is only 128Mi, Pods may get `OOMKilled` before HPA reacts.

Never rely on HPA as your sole OOM protection. Use memory profiling, heap sizing, proper limits, graceful handling, and independent alerts.

### 8.5. Sidecars and multi-container Pods

A `type: Resource` metric typically measures **aggregate Pod usage** of the target resource against requests across the Pod's containers. If a sidecar consumes 80m CPU while the app container uses 20m, Pod-level CPU HPA can be dominated by the sidecar.

On clusters/API controllers supporting it, `type: ContainerResource` measures a **named container**:

```yaml
metrics:
  - type: ContainerResource
    containerResource:
      name: cpu
      container: app
      target:
        type: Utilization
        averageUtilization: 60
```

This `HPA.spec` snippet is for explanation, not direct application. Container `app` must exist consistently across measured Pods with valid requests. Renaming the container between rollouts can break metric lookup. **Do not assume every cluster/version supports `ContainerResource` identically**; check the API and metrics setup.

### 8.6. LimitRange can inject default requests

A Pod template omitting `requests.cpu` in a namespace with a `LimitRange` can be assigned default requests by admission. HPA then calculates utilization from the **actual admitted Pod spec**, not what the operator remembers writing.

Conversely, if only a limit is declared without a separate default request, Kubernetes defaulting may set request equal to limit, making requests higher than expected. When investigating, check:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get limitranges
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pod LAB_POD -o yaml
```

**The source of truth when HPA computes** is the running/admitted Pod's resources plus observed metrics, not the pre-admission Deployment file.

## 9. Lab: observing 60% CPU HPA against a 50m CPU request

### 9.1. Prerequisites and safety scope

The lab creates a BusyBox Deployment in an isolated namespace, with each Pod requesting **50m CPU** and limited to **100m CPU**. HPA targets **60% of CPU request** with `minReplicas=1` and `maxReplicas=4`. Initially Pods sleep; enabling a small CPU loop causes HPA to scale up replicas. Turning off the loop via environment variable lets you observe scale-down and clean up the namespace.

**Mandatory conditions:**

- Run only on an **authorized kind/minikube/test cluster**, never in production.
- Metrics Server/`metrics.k8s.io` must be working, along with normal CNI/scheduler.
- Cluster must have total CPU/memory capacity and quota for up to 4 Pods; 4 Pods capped at 100m each means **nominal maximum CPU quota of ~400m** for demo containers.
- No other HPA managing the same Deployment; no GitOps controller forcing lab `replicas`.
- Commands must only touch the `hpa-resource-lab` namespace you create—do not modify `kube-controller-manager`, Metrics Server, or node settings.

**Pedagogical note:** the CPU loop in this lab is artificial work **that does not split across traffic**. When HPA adds Pods, **each new Pod also runs its own loop**, so total CPU rises and HPA will likely hit `maxReplicas`. This is **intentional to observe the mechanism**, not an efficient scaling pattern for real applications.

### 9.2. Verify context and Metrics API

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get nodes -o wide
kubectl --context LAB_CONTEXT top nodes
kubectl --context LAB_CONTEXT get namespace hpa-resource-lab
```

`LAB_CONTEXT` is a placeholder you must replace with your actual verified context. If `top nodes` reports Metrics API unavailable or `Forbidden`, resolve metrics access/config before doing the lab; never install Metrics Server on a shared cluster just to run an HPA exercise.

If namespace `hpa-resource-lab` already contains someone else's resources, **do not overwrite or delete it**; pick another name and update every manifest/command consistently.

### 9.3. Full manifest: Namespace, Deployment, and HPA

Save as `hpa-resource-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: hpa-resource-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hpa-cpu-demo
  namespace: hpa-resource-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: hpa-cpu-demo
  template:
    metadata:
      labels:
        app: hpa-cpu-demo
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 65534
        runAsGroup: 65534
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: cpu-demo
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              if [ "$LOAD_CPU" = "on" ]; then
                while :; do :; done
              else
                while :; do sleep 30; done
              fi
          env:
            - name: LOAD_CPU
              value: "off"
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 100m
              memory: 64Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: hpa-cpu-demo
  namespace: hpa-resource-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: hpa-cpu-demo
  minReplicas: 1
  maxReplicas: 4
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
```

**Explanation:**

- `replicas: 1` is the initial state; once HPA is active, **HPA controls the replica count**.
- The `while :; do :; done` loop burns CPU for the test; `limits.cpu: 100m` caps container CPU at runtime; `requests.cpu: 50m` is the HPA denominator.
- With usage near 100m due to CPU throttling, utilization can reach roughly **200% of request**, well above the 60% target.
- Memory request/limit are configured properly for scheduling and safety bounds, though **this lab HPA uses CPU only**.
- Pod Security `restricted`, non-root, seccomp `RuntimeDefault`, automount token disabled, no privileged/`hostNetwork`/`hostPath`/Service/Secret.
- At baseline `LOAD_CPU=off`, the process sleeps; turning load on triggers a rollout creating **new Pods running the CPU loop**.

Because BusyBox applets vary by build, the lab only uses shell built-in `:` and `sleep`, standard in `busybox:1.36`. It avoids unavailable `stress` binaries and avoids exposing public network services.

### 9.4. Apply and check initial metrics

```bash
kubectl --context LAB_CONTEXT apply -f hpa-resource-demo.yaml
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  rollout status deployment/hpa-cpu-demo --timeout=180s
kubectl --context LAB_CONTEXT -n hpa-resource-lab get deployments,pods,hpa -o wide
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  top pods -l app=hpa-cpu-demo
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  describe hpa hpa-cpu-demo
```

Initially HPA may display `cpu: <unknown>/60%` or lack metrics for the newly created Pod; **wait a few metric cycles** and read Events/conditions instead of immediately changing requests/limits. Once metrics stabilize, sleeping Pod CPU usage is tiny and HPA holds `minReplicas: 1`.

If `top pods` cannot retrieve metrics, do not proceed assuming HPA will react; resolve Metrics Server first or stop at the YAML reading exercises.

### 9.5. Enable light CPU load to trigger HPA scale-out

Only inside the lab namespace:

```bash
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  set env deployment/hpa-cpu-demo LOAD_CPU=on
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  rollout status deployment/hpa-cpu-demo --timeout=180s
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get hpa hpa-cpu-demo -w
```

After observing, press `Ctrl+C` to exit `watch`. In another terminal (or after stopping `watch`):

```bash
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  top pods -l app=hpa-cpu-demo
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get deployment hpa-cpu-demo -o wide
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get pods -l app=hpa-cpu-demo -o wide
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  describe hpa hpa-cpu-demo
```

Expected when metrics and scheduler are healthy: CPU usage exceeds ~30m/Pod (since 60% of 50m is **30m**) and HPA scales replicas from 1 up to 2–4. **There is no guarantee replicas jump immediately or at an exact interval** due to CPU sampling, readiness/initialization, tolerance, stabilization, and scheduling.

**Important:** with the lab's CPU loop, load grows with each new Pod. Even after scaling from 1 to 4 Pods, each Pod's CPU utilization stays high, so hitting `maxReplicas: 4` is expected rather than a sign of an HPA bug.

### 9.6. Compare requests with HPA measurements

Inspect actual requests on one Pod (replace `LAB_POD` with a name from `get pods`):

```bash
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get pod LAB_POD -o jsonpath='{.spec.containers[0].resources}{"\n"}'
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  top pod LAB_POD
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get hpa hpa-cpu-demo -o yaml
```

Example reading:

```text
Pod request cpu: 50m
Observed cpu usage: 90m
CPU utilization = 90 / 50 * 100% = 180%
Target CPU utilization: 60%
```

90m is illustrative; actual values depend on node, runtime quota, and timing. When multiple Pods show different usage, HPA uses the metric collection and controller logic rather than a single `top pod` line.

If current CPU utilization is around 180%, the basic formula with 2 Pods gives `ceil(2 * 180/60) = 6`, which HPA **caps at max 4**. In practice, rate policies, missing metrics, and timing can produce intermediate steps.

### 9.7. Disable load and observe scale-down

```bash
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  set env deployment/hpa-cpu-demo LOAD_CPU=off
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  rollout status deployment/hpa-cpu-demo --timeout=180s
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get hpa hpa-cpu-demo -w
```

Press `Ctrl+C` after observing. Due to the **scale-down stabilization window** and metric lag, HPA may keep 2–4 replicas for several minutes before dropping back to 1; that is normal behavior. Do not lower `maxReplicas` or delete Pods to force immediate downscaling.

When turning load off, the Deployment rollout replaces Pods, creating a brief window with incomplete metrics. Monitor:

```bash
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get deployments,pods,hpa
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  describe hpa hpa-cpu-demo
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  top pods -l app=hpa-cpu-demo
```

If Pods go Pending due to insufficient CPU, do not increase `maxReplicas` as a fix; inspect scheduling, quotas, and cluster capacity.

### 9.8. Cleanup

Delete the `hpa-resource-lab` namespace only if **you created it and it holds no one else's resources**:

```bash
kubectl --context LAB_CONTEXT get namespace hpa-resource-lab
kubectl --context LAB_CONTEXT -n hpa-resource-lab \
  get deployments,pods,hpa
kubectl --context LAB_CONTEXT delete namespace hpa-resource-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/hpa-resource-lab --timeout=180s
```

In a shared namespace, **do not delete the namespace**; delete only the `hpa-cpu-demo` HPA and `hpa-cpu-demo` Deployment you created after verifying ownership. Never touch Metrics Server, Nodes, controller-manager, other HPAs, or organizational ResourceQuotas.

## 10. Runbook: when CPU/memory HPA does not scale as expected

### 10.1. Low-risk inspection order

1. **Verify target:** Is HPA in the right namespace? Does `scaleTargetRef` point to the right Deployment? What are `minReplicas`/`maxReplicas`?
2. **Check Metrics API:** Does `kubectl top` show fresh usage? Is `metrics.k8s.io` healthy?
3. **Check Pod resources:** Is any container missing `requests.cpu`/`requests.memory`? Does a `LimitRange` add defaults? Do sidecars have requests?
4. **Read HPA status/Events:** `currentMetrics`, `desiredReplicas`, `ScalingActive`, `AbleToScale`, `ScalingLimited`, and error messages.
5. **Check algorithm:** Is target `Utilization` or `AverageValue`? Does the current ratio exceed tolerance? Do new/missing Pod metrics affect it?
6. **Check Scale subresource:** Is HPA updating Deployment `replicas`? Is GitOps/Helm/another operator overwriting it?
7. **Check scheduler and availability:** Are new Pods Pending due to requests/quotas, image pull, probes, node capacity, or PVs? Does the Service have Ready EndpointSlices?
8. **Evaluate real outcome:** Did traffic/error rate/latency improve? Are CPU throttling, OOMs, memory caches, or dependency bottlenecks making scaling futile?

### 10.2. Evidence-gathering commands

Replace placeholders before running on an authorized cluster:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get hpa -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe hpa LAB_HPA
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get hpa LAB_HPA -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get deployment LAB_DEPLOYMENT -o yaml
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get pods -l app=LAB_APP -o wide
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE top pods
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

For a specific identified Pod:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE \
  get pod LAB_POD -o jsonpath='{.spec.containers[*].resources}{"\n"}'
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
```

Never grant `cluster-admin` to read metrics or debug HPA. An account only needs appropriate RBAC for the resource/namespace and read access to the Metrics API; request least-privilege access from an admin when needed.

### 10.3. Symptom and hypothesis table

| Symptom | Possible cause | Evidence to inspect |
| --- | --- | --- |
| `TARGETS <unknown>/60%` | Metrics Server lacks data yet, API permissions, or metric fetch failure | `kubectl top`, HPA Events/conditions |
| `FailedGetResourceMetric` | Missing metric or relevant container request not declared | HPA message, actual Pod resources |
| HPA CPU stays low despite slow app | CPU request too high or bottleneck is not CPU | `top`/request ratio, latency, queues, DB |
| CPU utilization exceeds 100% | CPU usage exceeds request; not necessarily an error | `requests.cpu`, `top`, HPA status |
| HPA scales out yet new Pods sit Pending | Insufficient node allocatable/quotas/taints/PVs | `describe pod`, scheduler Events, quotas |
| HPA hits `maxReplicas` | Load stays high while HPA is capped by configuration | HPA `ScalingLimited`, max, per-Pod usage |
| HPA fails to scale down after load drops | Stabilization window, metric lag, or sticky memory metrics | HPA behavior, Events, individual metrics |
| New Pods `OOMKilled` despite memory HPA | Memory limit too low, spikes/leaks, or HPA too slow | Container `lastState`, OOM, memory metrics |
| Scale-out raises cluster CPU without helping latency | Fixed per-replica work, sidecar/background load, dependency bottleneck | Per-container usage, traffic/RPS/queues |
| CPU metric reflects sidecar instead of app | Pod-level HPA Resource metric sums container usage | Per-container Pod usage, `ContainerResource` if supported |
| CPU metric works while memory metric errors | Missing memory requests/metrics; one failing metric affects scale decisions | `currentMetrics`, Conditions, Events |
| Replicas bounce between values | Two HPAs or GitOps/operator conflict, poorly tuned tolerance/behavior | HPA targets, Deployment managed fields, rollout timeline |
| `kubectl top` returns no data after creating Pods | Metric samples unavailable yet or Metrics API failure | Wait for sampling, inspect metrics-server/controllers |
| HPA raises replicas yet Service gains no endpoints | Unready Pods, wrong selector, or slow startup | Deployment/Pod/EndpointSlice/readiness |

### 10.4. "Quick fixes" to avoid

- Do not delete and reinstall Metrics Server cluster-wide without evidence.
- Do not drop `requests.cpu` to `1m` to inflate utilization and call that proper autoscaling.
- Do not raise `limits.memory` infinitely or remove memory limits to hide OOMs without understanding the workload.
- Do not create a second independent HPA to scale memory on a Deployment already managed by a CPU HPA.
- Do not manually edit `replicas` repeatedly while HPA owns the Scale subresource.
- Do not raise `maxReplicas` excessively beyond budget, resource quotas, or backend capacity.
- Do not disable readiness/health probes just to mark Pods Ready and make metrics look green.
- Do not treat an average CPU graph as proof SLOs are met; verify request latency, error rates, throughput, and capacity.

## 11. Designing reliable autoscaling in operations

### 11.1. Base requests on measurement

A sound workflow:

1. Measure Pod CPU/memory across idle, normal traffic, peak, startup, and batch phases.
2. Separate request-processing CPU from sidecar, logging, metrics, and GC CPU.
3. Choose requests that allow safe scheduling without packing too many competing Pods onto one node.
4. Set limits per platform policy and the app's throttling/OOM profile.
5. Choose the HPA target from the **relationship between usage and serving capacity**, not just a familiar percentage.
6. Load test in staging with equivalent Metrics Server, CNI, and node capacity.
7. Monitor actual replicas, Pending/Ready counts, error rates/latency, and budget before production rollout.

### 11.2. Cluster-level capacity math

Suppose a Deployment has `requests.cpu: 200m` and `maxReplicas: 20`. At 20 replicas, the scheduler accounts for **4 CPU cores requested** just for those app containers, excluding sidecars and other workloads:

\[
20 \times 200m = 4000m = 4\ \text{CPU}.
\]

If each Pod requests `512Mi` memory, total memory requested for 20 Pods is:

\[
20\times512Mi = 10240Mi = 10Gi.
\]

This is total **resource requests**, not actual usage, and excludes daemon overhead and node reserves. If the cluster only has room for 10 Pods, HPA can set desired replicas = 20 while 10 Pods stay Pending. That requires capacity planning or proper node autoscaling—not just tuning HPA targets.

### 11.3. Combine HPA and VPA intentionally

Vertical Pod Autoscaler (VPA) can recommend or modify requests. When HPA uses `Resource/Utilization`, changing requests alters the **denominator**, causing the two controllers to interact if both optimize CPU/memory.

Never enable VPA auto-updating CPU/memory requests alongside a Utilization HPA on the same workload without checking platform policies, versions, and guidance. Some architectures pair custom/external-metric HPAs with VPA managing requests. If using VPA solely for `requests` recommendations, review changes before rolling them out.

### 11.4. How HPA differs from Cluster Autoscaler and KEDA

| Component | What does it decide? | Typical metric/condition |
| --- | --- | --- |
| **HPA** | Increases/decreases **Pod replica count** of a workload | CPU/memory, custom/external metrics via adapters |
| **VPA** | Recommends or adjusts **requests/limits** per config | Historical/estimated container demand |
| **Cluster Autoscaler / node autoscaler** | Increases/decreases **node capacity** per scheduling/deployment state | Pending Pods, node groups, capacity/policies |
| **KEDA** | Event-driven workload scaling from event sources, often coordinating with HPA | Queue depth, message lag, event sources |

A properly configured CPU HPA can still be blocked by missing nodes, quotas, startup time, or database dependencies. HPA is **one control layer**, not a substitute for capacity planning and load testing.

### 11.5. CPU vs. memory: pick metrics based on real characteristics

| Workload | CPU utilization | Memory utilization | Additional notes |
| --- | --- | --- | --- |
| Stateless CPU-bound HTTP | Usually a useful signal if traffic distributes evenly | Can be used as a secondary check | Watch latency, connection pools, CPU throttling |
| Java service with large heap/cache | Useful if CPU tracks load | Often slow to drop after traffic falls | JVM heap, GC, working set, OOM, warm-up |
| Queue consumer | CPU may reflect work, though not always | Rarely the primary metric | Queue lag/depth, processing rate, concurrency |
| Image/video batch | CPU can be high per independent Pod | Depends on per-job memory | Job concurrency, quotas, node resources |
| Memory leak | CPU does not reflect leaks | Scaling may mask temporarily, never fixes leak | Fix the leak and keep OOM/alerts |
| GPU inference | CPU may stay low while GPU is busy | Memory is not representative enough | GPU/device metrics and request rate |

In all cases, only scale when **adding replicas actually increases throughput or lowers latency**. A service serialized on a single database lock will not necessarily improve with more Pods.

## 12. Self-check questions

1. **Does HPA CPU `averageUtilization: 60` mean node CPU is 60%?** No. It is CPU usage relative to the measured workload's **CPU requests**.
2. **CPU request 100m, usage 90m: what is HPA CPU utilization?** 90%.
3. **CPU request 100m, limit 500m, usage 250m: what is utilization?** 250%, not 50%.
4. **Memory request 256Mi, usage 192Mi: what is utilization?** 75%.
5. **Target CPU 60%, 3 replicas, current utilization 90%: how many replicas does the simple formula suggest?** `ceil(3*90/60)=5`, before min/max/behavior.
6. **Change CPU request 100m → 200m while keeping usage 100m: how does utilization change?** From 100% down to 50%.
7. **Can CPU utilization exceed 100%?** Yes, when usage exceeds requests.
8. **Does `AverageValue: 80m` use requests as the denominator?** No; this target measures average absolute CPU usage per Pod.
9. **Can a missing CPU request break HPA CPU `Utilization`?** Yes; the controller may be unable to compute the ratio.
10. **Is `limits.cpu` used as the CPU utilization denominator?** No; limits constrain runtime via throttling.
11. **Why might a memory HPA fail to scale down even after traffic drops?** Heap/cache/working set memory may stay high, alongside stabilization windows.
12. **Does a memory HPA fix a memory leak?** No; adding replicas can increase total usage.
13. **Is running two separate CPU and memory HPAs on one Deployment safe?** Not recommended; combine metrics in **a single HPA**.
14. **Two metrics in one HPA recommend 3 and 5 replicas: which is normally chosen?** The larger recommendation, 5, before bounds/policies.
15. **Does HPA `maxReplicas: 4` guarantee four Ready Pods when needed?** No; scheduler, quotas, images, readiness, and node capacity can block them.
16. **Does `kubectl top` lacking metrics for a brand-new Pod always mean Metrics Server is broken?** No; it may need a scrape cycle or the Pod may not be Ready yet.
17. **CPU usage just dropped, yet HPA has not scaled down right away: what to check?** Stabilization window, tolerance, missing metrics, conditions, and `behavior`.
18. **Can changing `requests.memory` alter memory utilization even if usage stays the same?** Yes.
19. **Can a CPU-heavy sidecar skew a `Resource` HPA?** Yes, because Pod-level metrics sum usage across relevant containers.
20. **How does `ContainerResource` differ from `Resource`?** It targets a named container instead of Pod-level totals; requires API/controller support.
21. **When HPA scales yet Pods sit Pending, should you just raise `maxReplicas`?** No. Check scheduler, quotas, node capacity, and node-level autoscalers if present.
22. **What measures HPA effectiveness better than replica count?** Tracking throughput, latency, error rates, readiness, usage, Pending counts, and budgets.
23. **Why can the CPU-bound loop in the lab push HPA to `maxReplicas`?** Each new Pod generates fixed background CPU; scaling does not reduce per-Pod usage.
24. **Should you lower requests to 1m just to "trigger HPA"?** No; it distorts signals and breaks scheduling/capacity accounting.

## 13. Operations checklist and summary

### 13.1. Pre-deployment checklist for Resource HPA

| Question | PASS criteria |
| --- | --- |
| Is the scale target right? | `scaleTargetRef` points to the right Deployment/Scale subresource in the right namespace |
| Are metrics available? | Metrics API healthy; `kubectl top` shows valid usage |
| Are requests declared? | All relevant containers have CPU/memory requests for Utilization metrics |
| Is the target type right? | Clear understanding of `Utilization` vs request and `AverageValue` as absolute usage |
| Are limits reasonable? | CPU throttling and memory OOMs evaluated separately |
| Are multiple metrics combined? | Inside **one HPA**, accounting for max recommendation and missing-metric rules |
| Are replica bounds safe? | `minReplicas`/`maxReplicas` match availability, quotas, and budgets |
| Is node capacity sufficient? | Scheduler can place max replicas or node autoscaler has matching policies |
| Are readiness/startup tuned? | New Pods become Ready promptly, avoiding traffic to unready Pods |
| Are there field conflicts? | No competing HPA, GitOps forcing replicas, or unplanned VPA request changes |
| Tested on real workload shape? | Load tests confirm adding replicas genuinely increases serving capacity |
| Rollback and observability ready? | Tracking HPA Events, metrics, latency, error rates, cost, and source-of-truth |

### 13.2. Checklist when HPA misses targets

| Symptom | First check |
| --- | --- |
| `<unknown>` metric | Metrics API, requests, Events/conditions, and Pod readiness |
| HPA fails to scale out | Ratio vs target, tolerance, min/max, and missing metrics |
| HPA fails to scale down | Stabilization, memory caches/heaps, missing metrics, multi-metric |
| Scaling too aggressively | Requests too low, background Pod CPU, target/behavior/`maxReplicas` |
| New Pods Pending | `ResourceQuota`, scheduler, node autoscaler/taints/requests |
| `OOMKilled` with HPA enabled | Memory limit, workload spikes, heap/leaks, scale speed |
| Service capacity not rising | Pod Ready, Service selector, EndpointSlice, startup latency |
| Cost rises without SLO improvement | Dependency bottlenecks, queues, per-Pod fixed cost, load test |

### Key Takeaways

- **CPU/memory HPA `Utilization` always relates to `requests`**, not `limits` or node resource percentages.
- **`averageUtilization` is a percentage**, whereas **`AverageValue` is absolute average usage** per Pod.
- **Without proper requests, Utilization HPA may fail to compute metrics**; always inspect actual post-admission Pod resources.
- **CPU usually tracks traffic better than memory**, while caches/heaps/leaks can make memory HPA scale ineffectively.
- **HPA adjusts replicas, not CPU/memory requests/limits**, and cannot add nodes to rescue Pending Pods.
- **Proportional replica math is a baseline model**; real outcomes depend on tolerance, Pod readiness, missing metrics, multiple metrics, stabilization, policies, and min/max.
- **Measure success by SLOs and serving capacity**, not just Running Pod counts.
- **Labs use isolated namespaces, existing Metrics Server, and small CPU caps**; never modify cluster-wide controller/metrics stacks just to run an exercise.

When configuring autoscaling in Kubernetes, start with **accurately measured requests**, then choose a **metric reflecting serving capacity** and an appropriate target. Only by understanding the interplay between **usage, requests, runtime limits, replica counts, and node capacity** can you explain why HPA scales up, scales down, or holds steady—and whether that decision actually keeps the application stable.
