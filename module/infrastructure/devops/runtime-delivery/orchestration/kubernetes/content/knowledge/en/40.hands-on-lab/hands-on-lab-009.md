# Generating Load to Verify HPA Behavior Alongside Node Capacity Limits

A HorizontalPodAutoscaler (HPA) may decide to scale replicas from 1 to 8, yet Kubernetes **does not guarantee all 8 Pods will run** if nodes lack room based on `requests`, placement labels, or scheduling constraints. HPA adjusts the workload's **desired replica count**; the Deployment creates Pods to match; the scheduler decides which Pods actually fit onto nodes. In this lab, we observe all three links in the chain rather than declaring autoscaling successful solely from the `REPLICAS` column of `kubectl get hpa`.

This lab belongs to the **Hands-on Lab** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. It connects Pods, Deployments, Services, networking, resource requests/limits, scheduling, RBAC, metrics, and autoscaling with **desired-state** principles. You will deploy a simple HTTP workload, generate bounded load, watch CPU-based HPA scaling, simulate node capacity exhaustion using Pods that reserve `requests.cpu` while consuming virtually no CPU, and capture evidence to diagnose and recover safely.

> **Safety Scope:** Run only on an **isolated lab cluster** or an approved test node pool. This lab modifies node labels, generates HTTP load, and reserves CPU requests that can block other Pods from scheduling. Never run on production nodes or shared clusters without coordination rights. Sample addresses, cluster names, and metrics shown are illustrative, not real measurements.

## 1. Objectives, Architecture, and Pass Criteria

After completing this lab, you should be able to explain:

1. Why HPA calculates from **CPU utilization relative to `requests.cpu`**, rather than directly from idle node CPU.
2. How to read `spec.replicas`, `status.readyReplicas`/`availableReplicas`, HPA conditions, and Pod events instead of just glancing at `kubectl get hpa`.
3. Why aggregate free cluster capacity does not mean a Pod fits a chosen node; the scheduler checks **allocatable, summed requests, and constraints**.
4. How to distinguish a `Pending` Pod due to `Insufficient cpu` from `FailedCreate` due to `ResourceQuota`, missing metrics, or HPA hitting `maxReplicas`.
5. How to restore capacity after removing simulated reservations, stopping load generation, and cleaning up lab resources.

```text
           loadgen (BusyBox, HTTP requests)
                         |
                         v
             Service php-apache:80
                         |
                  Deployment Pod(s)
                         |
                   CPU usage
                         v
           Metrics Server / metrics.k8s.io
                         |
                         v
               HPA autoscaling/v2
                         |
               scale subresource
                         v
          Deployment.spec.replicas increases
                         |
                         v
             Scheduler picks worker
                 /            \
           Enough room        Insufficient CPU requests
             |                     |
       Running/Ready           Pending + Event
             |                 Insufficient cpu
             +----------+----------+
                        |
                  Lab evidence
```

During the capacity-constraint phase, `cpu-reservation` Pods (using the `pause` image) consume **scheduling budget via requests** while using virtually zero actual CPU. This proves the scheduler protects allocation based on requests rather than waiting for real CPU utilization to hit 100%.

### Expected Results Across Three Phases

| Phase | HTTP load | Reserved CPU requests | Expected observation |
| --- | --- | --- | --- |
| A — Normal HPA | Yes | No | CPU target exceeded, HPA raises desired replicas; with sufficient capacity, new Pods become Ready |
| B — HPA under node cap | Yes | Yes, on designated worker | HPA can still request additional replicas, yet some Pods stay `Pending` due to insufficient CPU requests on eligible nodes |
| C — Recovery | Load stopped, reservation Pods removed | No | Previously Pending Pods schedule; HPA gradually scales replicas down per stabilization policy |

Actual replica counts, reaction delays, and `Pending` behavior depend on **worker allocatable capacity, system requests, load rate, and Metrics Server**. Tune reservation Pod counts based on observed cluster data rather than expecting one manifest to produce identical counts everywhere.

## 2. Preflight: Environment and Required Permissions

### 2.1. Minimum Requirements

- A lab Kubernetes cluster with **at least one healthy worker node**, ideally dedicated to test workloads. This can be kind/k3d/minikube or an org-provided test cluster; verify `Ready`, taints, and capacity first.
- `autoscaling/v2` API supported and **Metrics Server / CPU resource metrics** working. `kubectl top` must return real node/Pod metrics once workloads run. On local clusters, Metrics Server may not be installed by default.
- Permissions to create namespaces, Deployments, Services, ResourceQuotas, and HPAs in the lab; read access to Events and metrics; **node labeling** permission reserved for lab cluster admins.
- Workers can pull `registry.k8s.io/hpa-example`, `registry.k8s.io/pause:3.10`, and `busybox:1.36`, or organization-approved mirrors. Verify availability and CPU architecture compatibility of sample images in your environment.
- No default policy blocking internal HTTP traffic from `loadgen` Pods to the Service. If the cluster enforces default-deny NetworkPolicies, obtain a narrow admin-approved test exception rather than disabling cluster-wide policies.

```bash
kubectl config current-context
kubectl version
kubectl get nodes -o wide
kubectl get --raw /apis/autoscaling/v2
kubectl top nodes
kubectl auth can-i create deployments -n default
kubectl auth can-i patch nodes
```

`kubectl auth can-i` only checks permissions in the current context; effective permissions inside `hpa-capacity-lab` must be re-verified after creating the namespace. Errors from `kubectl top nodes` **do not prove** the cluster is out of CPU; Metrics Server or `metrics.k8s.io` permissions may be broken. Never work around this by disabling kubelet TLS verification on a shared cluster. Configure/install Metrics Server per lab documentation and TLS policies before continuing.

### 2.2. Select a Worker as the Scheduling Target

Pick a **dedicated worker node** assigned to your lab. Throughout this guide, replace `<lab-worker>` with the actual worker name; angle brackets denote placeholders, not literal strings to run.

```bash
kubectl get nodes --show-labels
kubectl describe node <lab-worker>
```

Confirm `Ready=True`, `SchedulingDisabled` is unset, no `NoSchedule` taints block untolerated test Pods, and no critical workloads run there. After verifying the target label is absent and you have admin approval:

```bash
kubectl label node <lab-worker> lab.example.com/hpa-target=true
kubectl get nodes -l lab.example.com/hpa-target=true -o wide
```

We will apply `nodeSelector: lab.example.com/hpa-target: "true"` to **both the app and reservation Pods** so the capacity constraint occurs on a single worker. **Ensure only the intended lab node carries this label.** If multiple nodes carry it, the scheduler spreads replicas and may not hit the desired capacity limit.

On managed node pools or multi-team clusters, never add node labels without operations approval. If you lack permission to label nodes, complete Phase A and analyze Phase B on paper rather than flooding nodes with resource-hogging Pods to force errors.

### 2.3. Record `Allocatable` and Existing Requests Before Making Changes

```bash
kubectl get node <lab-worker> \
  -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEMORY:.status.allocatable.memory,PODS:.status.allocatable.pods

kubectl describe node <lab-worker>
kubectl get pods -A --field-selector spec.nodeName=<lab-worker> -o wide
```

In `kubectl describe node`, the **Allocated resources** section lists total Pod requests and limits on that node. The scheduler evaluates requests and constraints—not `kubectl top`—when deciding whether a Pod requesting `200m` CPU fits. `kubectl top` shows point-in-time usage for load monitoring and HPA.

Record in your lab notes: `Allocatable CPU (m)`, total CPU requests of running Pods, remaining requestable memory, remaining allocatable Pod slots, and any taints/labels. Keep headroom for DaemonSets and system components; never push CPU requests to 100% of allocatable on nodes running important workloads.

## 3. Creating the HPA Application: Namespace, Quota, Deployment, Service, and HPA

The manifest below creates all resources in namespace **`hpa-capacity-lab`**. Save the YAML as `hpa-base.yaml` **in your personal lab workspace**, never editing production configs. `registry.k8s.io/hpa-example` is a standard CPU-bound demo image used in HPA walkthroughs; in production, reference vetted digests.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: hpa-capacity-lab
  labels:
    lab.example.com/purpose: hpa-capacity
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: lab-budget
  namespace: hpa-capacity-lab
spec:
  hard:
    pods: "25"
    requests.cpu: "6"
    requests.memory: 4Gi
    limits.cpu: "12"
    limits.memory: 8Gi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: php-apache
  namespace: hpa-capacity-lab
  labels:
    app: php-apache
spec:
  replicas: 1
  selector:
    matchLabels:
      app: php-apache
  template:
    metadata:
      labels:
        app: php-apache
    spec:
      nodeSelector:
        lab.example.com/hpa-target: "true"
      containers:
        - name: php-apache
          image: registry.k8s.io/hpa-example
          ports:
            - containerPort: 80
              name: http
          resources:
            requests:
              cpu: 200m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5
            timeoutSeconds: 2
---
apiVersion: v1
kind: Service
metadata:
  name: php-apache
  namespace: hpa-capacity-lab
spec:
  selector:
    app: php-apache
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: php-apache
  namespace: hpa-capacity-lab
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: php-apache
  minReplicas: 1
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 60
```

**Safety explanation:** `ResourceQuota` caps total **declared** resources inside the namespace; it does not add nodes and is not the primary mechanism intended to trigger `Pending` here. The quota bounds above comfortably accommodate up to 8 app Pods, 1–2 loadgen Pods, and several illustrative reservation Pods; if other workloads exist or reservation counts are raised excessively, quota may reject `CREATE` prior to scheduling. To prove **node capacity limits**, look for `Insufficient cpu` in `FailedScheduling` rather than confusing it with `exceeded quota`.

Apply and verify:

```bash
kubectl apply -f hpa-base.yaml
kubectl -n hpa-capacity-lab get deployment,service,hpa,resourcequota
kubectl -n hpa-capacity-lab rollout status deployment/php-apache --timeout=120s
kubectl -n hpa-capacity-lab get pods -l app=php-apache -o wide
kubectl -n hpa-capacity-lab top pod
kubectl -n hpa-capacity-lab describe hpa php-apache
```

Initial status typically shows `Deployment 1/1 Ready`, Pod running on `<lab-worker>`, and HPA at `minReplicas: 1`. If HPA displays `<unknown>/50%`, inspect the metrics pipeline, wait for metric samples, and run `describe hpa`; **do not start load generation** until workload CPU metrics are available.

### 3.1. How Does HPA Calculate from Requests?

For the sample Pod: `requests.cpu: 200m`; HPA sets target CPU utilization to 50%, targeting an average consumption of **100m CPU per Pod** when all Pods request 200m. If a Pod uses an average of 300m CPU, utilization is `300m/200m = 150%`; the ratio relative to the 50% target is `3`.

Basic calculation model:

\[
N_{\mathrm{desired}} = \left\lceil N_{\mathrm{current}}\,\frac{U_{\mathrm{current}}}{U_{\mathrm{target}}}\right\rceil
\]

For instance, with 2 current replicas, average CPU utilization at 150% of requests, and a 50% target: `ceil(2 × 150/50) = 6` desired replicas, subject to `maxReplicas`, scaling policies, and other factors. In practice, HPA also applies tolerance bands, stabilization windows, scaling rate limits, unready Pod handling, and missing-metric logic, so the replica column **does not necessarily** jump to the exact formula value on a single observation.

**CPU `limits` differ from CPU `requests`:** the 500m limit caps container CPU usage, whereas the 50% CPU utilization target is calculated against **the 200m request**, not the 500m limit. `requests` guide the scheduler, while CPU usage over time relative to requests drives HPA. HPA can raise desired Pods even when the scheduler has no node left to place them.

## 4. Phase A — Generating Bounded Load and Observing HPA with Available Capacity

### 4.1. Deploy the Load Generator

Create `hpa-loadgen.yaml` on your lab machine with a Deployment starting at **0 replicas**. The BusyBox container calls the internal Service over HTTP in a loop; never target external internet domains or production endpoints.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: loadgen
  namespace: hpa-capacity-lab
spec:
  replicas: 0
  selector:
    matchLabels:
      app: loadgen
  template:
    metadata:
      labels:
        app: loadgen
    spec:
      containers:
        - name: loadgen
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              while true; do
                wget -q -O /dev/null http://php-apache.hpa-capacity-lab.svc.cluster.local/ || true
                sleep 0.05
              done
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 64Mi
```

`sleep 0.05` throttles the test rate; actual throughput varies with the BusyBox image, networking, and HTTP server. If the image lacks `wget` or HTTPS/auth is enforced, use an approved compatible load generator. The loadgen CPU limit caps how much CPU the **load generator Pod itself can consume**, without guaranteeing a specific request rate to the app; monitor continuously and halt immediately if unexpected issues arise outside the lab.

```bash
kubectl apply -f hpa-loadgen.yaml
kubectl -n hpa-capacity-lab get deployment loadgen

# Start one load generator; do NOT manually scale php-apache.
kubectl -n hpa-capacity-lab scale deployment/loadgen --replicas=1
kubectl -n hpa-capacity-lab get pods -l app=loadgen -o wide
```

If load is insufficient to cross the HPA threshold, you may scale **loadgen** to 2 replicas in a controlled lab cluster while monitoring CPU/latency to avoid unintended overload. Never scale load Pods unboundedly or set `sleep` to 0 on a shared cluster.

### 4.2. Observe Four Layers Simultaneously

Open separate observation terminals or re-run commands at recorded UTC timestamps:

```bash
# 1. HPA: current/target metric, desired/current replicas, and conditions.
kubectl -n hpa-capacity-lab get hpa php-apache -w
kubectl -n hpa-capacity-lab describe hpa php-apache

# 2. Deployment: desired/updated/ready/available.
kubectl -n hpa-capacity-lab get deployment php-apache
kubectl -n hpa-capacity-lab get replicasets -l app=php-apache

# 3. Pods: actually running Pods and assigned nodes.
kubectl -n hpa-capacity-lab get pods -l app=php-apache -o wide
kubectl -n hpa-capacity-lab top pod

# 4. Node: live usage and allocated requests.
kubectl top node <lab-worker>
kubectl describe node <lab-worker>
```

**Data to record:** UTC timestamps; HPA `currentMetrics`/`desiredReplicas`; Deployment `spec.replicas`/`readyReplicas`/`availableReplicas`; counts of `Running` vs. `Pending` Pods; per-Pod CPU usage; total CPU requests under `Allocated resources` on the node. After several HPA and Metrics Server intervals, desired replicas should rise once CPU utilization exceeds target, and new Pods become Ready **while capacity remains**.

Key check: `kubectl get hpa` displaying 5 replicas **does not mean** 5 `Ready` Pods exist. Inspect the Deployment, Pod conditions, and EndpointSlice:

```bash
kubectl -n hpa-capacity-lab get endpointslice \
  -l kubernetes.io/service-name=php-apache
kubectl -n hpa-capacity-lab describe deployment php-apache
```

### 4.3. Stop Load to Establish a Baseline for Phase B

```bash
kubectl -n hpa-capacity-lab scale deployment/loadgen --replicas=0
kubectl -n hpa-capacity-lab get deployment php-apache
kubectl -n hpa-capacity-lab describe hpa php-apache
```

After stopping load, HPA scales down replicas **according to its scale-down policy and stabilization window**, not back to 1 instantaneously. The lab sets `stabilizationWindowSeconds: 60` to shorten wait time, though timing still depends on metric intervals. Proceed to Phase B only after app Pods settle back to a stable baseline leaving room for reservation Pods to schedule. **Do not force `kubectl scale deployment/php-apache`** back to 1 while HPA manages replicas, as HPA will overwrite it and distort measurements.

## 5. Phase B — Constraining Node Capacity via CPU Requests Without Burning Real CPU

### 5.1. Understand the Math Before Creating Reservation Pods

Suppose the lab worker has `Allocatable CPU = 2000m`. System/DaemonSet Pods and baseline workloads request `200m` total. Each app replica requests `200m`. If we create 4 reservation Pods requesting `250m` each, total reserved requests equal `1000m`:

| Component | CPU requests on worker |
| --- | ---: |
| Allocatable | 2000m |
| System/baseline workloads (assumed) | 200m |
| 4 reservation Pods × 250m | 1000m |
| Remaining CPU request budget for `php-apache` | 800m |
| Max `php-apache` replicas by CPU alone (200m each) | 4 |

If HPA requests 8 replicas, at most **4 replicas fit the CPU budget** in this simplified example; the remaining replicas turn `Pending`, even though reservation Pods consume virtually no real CPU. Exact counts depend on other Pods (including `loadgen` if placed on that node), memory, max Pod limits, taints/affinity, and scheduler ordering. This is a **request-capacity calculation**, not a prediction that HPA will necessarily ask for 8.

For a target worker, CPU-schedulable replicas have an upper bound:

\[
N_{\mathrm{fit,cpu}} \leq \left\lfloor \frac{A_{\mathrm{cpu}} - R_{\mathrm{other}} - R_{\mathrm{reserve}}}{R_{\mathrm{app}}} \right\rfloor
\]

where `A_cpu` is allocatable CPU on the **chosen node**, `R_other` covers all other Pod requests on the node, `R_reserve` is total reservation Pod requests, and `R_app=200m`. Real Pod placement must satisfy **individual node** budgets and other constraints; total CPU alone is insufficient when anti-affinity, topology, or volume constraints apply.

### 5.2. Create Easily Stoppable CPU Reservations

Create `hpa-reservation.yaml` on your lab machine:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cpu-reservation
  namespace: hpa-capacity-lab
spec:
  replicas: 4
  selector:
    matchLabels:
      app: cpu-reservation
  template:
    metadata:
      labels:
        app: cpu-reservation
    spec:
      nodeSelector:
        lab.example.com/hpa-target: "true"
      containers:
        - name: pause
          image: registry.k8s.io/pause:3.10
          resources:
            requests:
              cpu: 250m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 64Mi
```

The `pause` image simply sleeps and generates negligible CPU load; however, each Pod declares `requests.cpu=250m`, so the scheduler deducts **250m CPU from the node's request budget**. Do not confuse `limit.cpu` here with real CPU consumed by the process.

```bash
kubectl apply -f hpa-reservation.yaml
kubectl -n hpa-capacity-lab get deployment cpu-reservation
kubectl -n hpa-capacity-lab get pods -l app=cpu-reservation -o wide
kubectl describe node <lab-worker>
```

**Mandatory checkpoint:** reservation Pods intended for the experiment must be scheduled and `Ready`. If the reservation Pods themselves hit `Pending`, scale down via `kubectl scale deployment/cpu-reservation --replicas=...` rather than pushing the node into exhaustion. If your worker is larger than the example and HPA still has ample headroom, increment reservation replicas **in small steps** while keeping at least one healthy app Pod, staying under quota, and avoiding impact to system Pods. If your worker is smaller, reduce reservation replicas accordingly. Record the final reservation replica count and actual CPU requests on the node.

### 5.3. Re-Enable Load and Observe Node Capacity Exhaustion Symptoms

```bash
kubectl -n hpa-capacity-lab scale deployment/loadgen --replicas=1

kubectl -n hpa-capacity-lab get hpa php-apache -w
kubectl -n hpa-capacity-lab get deployment php-apache
kubectl -n hpa-capacity-lab get pods -l app=php-apache -o wide
kubectl -n hpa-capacity-lab get events --sort-by=.lastTimestamp
```

With valid metrics and sufficient load, HPA raises desired replicas again. Once Pod requests on the worker hit the scheduler ceiling, new app Pods remain in `Pending` with `PodScheduled=False`. Pick a **Pending Pod** and inspect its events:

```bash
kubectl -n hpa-capacity-lab describe pod <pending-php-apache-pod>
kubectl -n hpa-capacity-lab describe deployment php-apache
kubectl -n hpa-capacity-lab describe hpa php-apache
kubectl describe node <lab-worker>
```

Illustrative Pod Event example (this is a **sample string**; real messages vary by scheduler):

```text
Warning  FailedScheduling  ...  0/2 nodes are available:
1 Insufficient cpu, 1 node(s) didn't match Pod's node affinity/selector.
preemption: ... preemption is not helpful for scheduling.
```

`0/2 nodes` assumes a two-node cluster; on single-worker or larger clusters, counts differ. Other nodes lacking the lab label are **ineligible** for `php-apache`, while the labeled lab worker is out of CPU requests. Claim you demonstrated a **node capacity limit** only when you observe and explain `FailedScheduling`/`Insufficient cpu` on the eligible node—not merely because `READY` is below desired.

### 5.4. Distinguish Three Replica Numbers

| Metric | Meaning | Interpretation when node is full |
| --- | --- | --- |
| HPA `status.desiredReplicas` | Target replicas HPA wants based on metrics/policy | Can stay high (e.g., 8) even when nodes cannot fit them |
| Deployment `spec.replicas` | Replicas the Deployment is instructed to maintain | Typically tracks HPA if HPA updates the scale subresource successfully |
| Deployment `status.readyReplicas`/`availableReplicas` | Pods actually ready/available per controller | Can stay lower than desired due to Pending Pods, unreadiness, or image/volume errors |

HPA **does not pick nodes directly**, and when the scheduler runs out of room, HPA does not automatically cap replicas to fit running nodes. It can keep requesting increases based on metrics from eligible Pods up to `maxReplicas`; missing metrics or unready Pods can alter HPA's scaling calculations. Always read `kubectl describe hpa`, Deployment conditions, and events together.

> **Note on Cluster Autoscaler:** in environments with a node autoscaler, `Pending` Pods may trigger node scale-up if the node pool supports it and limits allow. To keep observations clean, this lab uses a `nodeSelector` matching only the labeled lab worker. New nodes without that label will not unblock Pending Pods, though an autoscaled node group template carrying that label could expand. If an autoscaler is active, note its effect and stick to a fixed lab environment—never disable an autoscaler on a shared cluster.

## 6. Phase C — Releasing Requests and Proving Pending Pods Recover

Maintain load briefly under control to observe recovery when capacity frees up; there is no need to drive real node CPU to 100%. Before deleting the namespace, let Pending Pods schedule cleanly:

```bash
# Release simulated CPU requests.
kubectl -n hpa-capacity-lab scale deployment/cpu-reservation --replicas=0

# Watch Pending Pods transition to Scheduled/Running/Ready once capacity returns.
kubectl -n hpa-capacity-lab get pods -l app=php-apache -o wide
kubectl -n hpa-capacity-lab get deployment php-apache
kubectl -n hpa-capacity-lab get events --sort-by=.lastTimestamp
kubectl describe node <lab-worker>

# Stop load source once sufficient evidence is captured.
kubectl -n hpa-capacity-lab scale deployment/loadgen --replicas=0
kubectl -n hpa-capacity-lab describe hpa php-apache
```

Once reservations clear and the scheduler sees headroom, Pending Pods get assigned to the node, pull images, and pass readiness. If any stay Pending, inspect new events and other constraints (taints, memory, Pod density, image pulls). Once `loadgen` returns to 0, HPA eventually scales down subject to **scale-down stabilization** and metric intervals, rather than dropping straight to 1.

**Recovery evidence:** `Pending` count drops, `readyReplicas`/`availableReplicas` converge toward current desired replicas, EndpointSlice regains ready endpoints, CPU utilization falls after load stops, and `FailedScheduling` stops appearing for new Pods. Older Events may stay in history briefly; an empty Event list is not required.

## 7. Common Lab Troubleshooting Matrix

| Symptom | Evidence source | Safe remediation |
| --- | --- | --- |
| HPA shows `<unknown>/50%` | `describe hpa`, `kubectl top pod`, Metrics Server/metrics API | Fix metrics pipeline/permissions, wait for samples; do not blame node CPU starvation |
| HPA does not scale up | CPU utilization still below target, missing metrics, HPA conditions, `maxReplicas` | Check loadgen HTTP/Service, container CPU requests, CPU metrics, and scale behavior |
| `ImagePullBackOff` | Pod events, registry access, image/architecture | Fix mirror/pull permissions; do not confuse image pull errors with CPU exhaustion |
| Pod `Pending` due to `Insufficient cpu` | Pod `FailedScheduling`, node allocated requests | Reduce reservations or add eligible nodes; do not merely raise app CPU limits |
| Pod `Pending` due to selector/taint | Events `didn't match Pod's node affinity/selector`, untolerated taint | Verify test labels, taints, Node Ready; do not strip protections from other nodes |
| ReplicaSet `FailedCreate` due to `exceeded quota` | `describe replicaset`, ResourceQuota usage/hard | Distinguish **admission** from **scheduler**; shrink lab or adjust test quota responsibly |
| HPA hits `maxReplicas=8`, CPU still high | HPA conditions, saturation, and response time | Configuration ceiling reached; check capacity/downstream rather than assuming more replicas always fix it |
| HPA wants many Pods, few Ready | Deployment/Pod events, readiness, CPU/memory/node | Separate Pending from startup/image faults; HPA desired differs from actual availability |
| `loadgen` cannot reach Service | Pod logs, DNS, Service/EndpointSlice, NetworkPolicy | Check DNS namespace, selectors, and policies; never test against production URLs |
| HPA scales down slowly after load stops | HPA behavior, metric windows, stabilization | Wait through full windows; do not manually fight HPA with `kubectl scale` |

### 7.1. Distinguishing `Pending` from Pre-Pod Quota Rejection

When node CPU is exhausted, the API server **has created the Pod**, but the scheduler cannot assign a node; the Pod appears with `status.phase: Pending` and a `FailedScheduling` event. When `ResourceQuota` rejects Pod creation, **no Pod object exists** because the ReplicaSet controller receives `FailedCreate`/`exceeded quota` at admission. Inspect:

```bash
kubectl -n hpa-capacity-lab get resourcequota lab-budget -o yaml
kubectl -n hpa-capacity-lab get replicaset -l app=php-apache
kubectl -n hpa-capacity-lab describe deployment php-apache
kubectl -n hpa-capacity-lab get events --sort-by=.lastTimestamp
```

Raising `ResourceQuota` does not create physical node capacity. Conversely, adding nodes does not raise namespace quotas. For CPU-based HPA, if app Pods omit CPU requests, CPU utilization cannot be computed and HPA will not scale properly; setting only a CPU limit does not substitute for a request.

### 7.2. Distinguishing Node Exhaustion from Container CPU Throttling

When the scheduler reports `Insufficient cpu`, it compares **requests** against allocatable capacity and other Pods' requests. `pause` Pods reserve requests while consuming near-zero CPU, so `kubectl top node` may still show low live CPU usage. By contrast, CPU throttling happens when a **running** container hits its cgroup CPU quota/limit, observed via cgroup/Prometheus metrics rather than `FailedScheduling`.

Both can occur at once yet require different fixes:

- `Insufficient cpu`: add eligible workers, free requests, or review data-backed request profiles.
- CPU throttling: investigate CPU limits, burst behavior, node contention, app performance, and downstream latency; tune limits or scale carefully.

Never slash `requests.cpu` artificially just to slip Pods past the scheduler—doing so corrupts capacity budgets and risks severe contention under real traffic.

## 8. Recording Evidence and Lab Grading

To make the experiment reproducible, do not submit just a screenshot of `kubectl get hpa`. Fill out a results table with **UTC timestamps** and the source of each number, attaching sanitized command outputs as needed. Never paste kubeconfigs, tokens, or sensitive details from `describe node`/events into public documents.

| Evidence field | Phase A | Phase B | Phase C |
| --- | --- | --- | --- |
| Context/namespace, worker name, and CPU allocatable | … | … | … |
| Total allocated CPU requests on worker | … | … | … |
| Ready reservation Pods | 0 | … | 0 |
| Running loadgen Pods | … | … | 0 |
| HPA metric current / target | … | … | … |
| HPA desired replicas | … | … | … |
| Deployment spec / ready / available replicas | … | … | … |
| Pending Pod count and related Event errors | … | … | … |
| Pod placement and EndpointSlice ready | … | … | … |
| Conclusion and remaining gaps | … | … | … |

### Acceptance Milestones

1. **Preflight passed:** cluster is lab-only, target node labeled, CPU metrics working, and quota does not prematurely block Pods.
2. **Phase A passed:** demonstrated HPA adjusting desired replicas from CPU metrics and Deployment/scheduler bringing up Pods; captured `readyReplicas` and endpoints.
3. **Phase B passed:** demonstrated worker allocatable/request constraints preventing at least one app Pod from scheduling, backed by `FailedScheduling` (or documented why the environment could not safely induce it).
4. **Phase C passed:** released reservations, observed scheduling/readiness recover, stopped load, and verified HPA gradually scaling down.
5. **Cleanup passed:** lab namespace deleted, node label restored to pre-lab state, and non-lab workloads untouched.

### Calculation Exercises

**Exercise 1.** A worker has 2500m allocatable CPU. System and loadgen Pods on it request 350m total. There are 5 reservation Pods × 300m, and each app replica requests 200m. By CPU budget alone, how many app replicas can fit at most? If HPA desires 7, will 7 Pods necessarily become Ready?

**Hint:** remaining CPU is `2500 - 350 - 1500 = 650m`, yielding at most `floor(650/200)=3` replicas by CPU. Memory, topology, image readiness, and quotas may constrain it further.

**Exercise 2.** HPA manages 3 Pods with average CPU utilization at 120% of requests, target 60%, and `maxReplicas=8`. Ignoring tolerance/stabilization/missing metrics, what is the basic desired replica calculation? Why might Deployment still show only `readyReplicas=4`?

**Hint:** `ceil(3 × 120/60)=6`; 6 is desired, not guaranteed scheduled or ready.

**Exercise 3.** `kubectl get hpa` shows 8 replicas and zero Pending Pods, yet `Deployment.status.availableReplicas=5`. List causes to inspect **outside** node CPU, such as images, readiness, startup time, volumes, networking, and app failures.

**Exercise 4.** ReplicaSet reports `exceeded quota: requests.cpu`, while `kubectl top nodes` shows plenty of idle CPU. What kind of limit is this, why won't adding nodes fix it, and where do you gather evidence?

**Exercise 5.** Why does a `pause` Pod requesting 250m still constrain the scheduler even when `kubectl top` shows it uses only a few millicores? Contrast CPU `requests`, CPU `limits`, CPU utilization, and HPA CPU target.

## 9. Lab Cleanup and Restoring Cluster State

After recording full evidence, stop loadgen and reservations first, then delete the lab namespace. Double-check the namespace name **is strictly `hpa-capacity-lab`** and contains no other team's resources.

```bash
kubectl -n hpa-capacity-lab scale deployment/loadgen --replicas=0
kubectl -n hpa-capacity-lab scale deployment/cpu-reservation --replicas=0
kubectl -n hpa-capacity-lab get all

# Delete ONLY the dedicated namespace created for this lab.
kubectl delete namespace hpa-capacity-lab
```

Once the namespace is gone and lab Pods are deleted, if **this lab added the node label** and the node did not carry it previously, remove the label:

```bash
kubectl label node <lab-worker> lab.example.com/hpa-target-
kubectl get nodes -l lab.example.com/hpa-target=true
kubectl describe node <lab-worker>
```

Do not remove the label if it existed before the lab or is managed by an infrastructure node pool controller; restore exact preflight state. If the namespace gets stuck in `Terminating`, investigate actual finalizers/resources; never force-remove finalizers or delete unrelated cluster-scoped objects to finish the lab.

## 10. Summary Questions and References

1. Can HPA raise `Deployment.spec.replicas` while Pods remain `Pending`? Explain the respective responsibilities of HPA, the Deployment controller, and the scheduler.
2. When `kubectl describe hpa` shows `AbleToScale=True` yet the Deployment lacks Ready replicas, which components must you inspect and why does HPA not guarantee capacity?
3. What availability risks arise if you lower CPU requests on all Pods merely to avoid `FailedScheduling` when real load spikes?
4. In this experiment, what serves as evidence of a `ResourceQuota` admission failure, a node scheduling failure, and a metrics pipeline failure?
5. If a cluster autoscaler provisions a new node mid-test, how do you interpret the results and adapt the lab environment without endangering a shared cluster?
6. After stopping load, if HPA has not scaled down yet, what metrics and `scaleDown.stabilizationWindowSeconds` factors should you examine before intervening?

### References

- [Kubernetes: Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/) — mechanics, formulas, delays, and HPA policies.
- [Kubernetes: HPA Walkthrough](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/) — `php-apache` and CPU load example.
- [Kubernetes: Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/) — CPU/memory requests/limits and scheduling.
- [Kubernetes: Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/) — namespace admission limits.
- [Kubernetes: Scheduling](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/) — how Pods are placed onto nodes.
- [Kubernetes: Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — node selectors, affinity, and related taints.

**Conclusion:** HPA is a control loop over **desired replica count driven by load signals**, not a creator of CPU or new nodes. Reliable autoscaling requires accurate metrics, realistic requests, sensible quotas, schedulable nodes, trustworthy readiness probes, and end-to-end observability. The lab is complete when you can state **how many Pods HPA requested, how the Deployment created them, how many the scheduler placed and why**, and then cleanly halt load and restore the cluster to its pre-test state.
