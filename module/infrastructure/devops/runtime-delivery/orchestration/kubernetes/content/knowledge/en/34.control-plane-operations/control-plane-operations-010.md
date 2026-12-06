# Managing Resource Scale, Growth Capacity, and Cluster Service Limits

> **Chapter:** Control plane operations
>
> **Module scope:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` — Master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Practice deploying, updating, monitoring, and troubleshooting cluster workloads under desired-state and safe-operations principles.

## 1. Objectives and context

When a Kubernetes cluster grows from dozens to thousands of Pods, operational planning is no longer just "how much CPU is left?" The cluster must sustain **workload compute resources**, **control plane orchestration throughput**, **object counts and infrastructure service limits**, while keeping headroom for upgrades, failure recovery, and peak traffic.

For example, a team might add worker nodes yet still fail to scale a Deployment because Pod IP addresses are exhausted, the namespace hits `ResourceQuota`, the API server throttles traffic, or the storage backend stops provisioning volumes. Conversely, an application with plenty of CPU can still lose availability when DNS or the network dataplane cannot handle connection scale.

After this lesson, learners will be able to:

1. Distinguish **capacity**, **utilization**, **requests/limits**, **quotas**, and **scalability limits** across nodes, workloads, control plane, and supporting services.
2. Gather baselines from `kubectl`, metrics, and monitoring to plan resource budgets including failover, rollout, and burst headroom.
3. Configure namespace `ResourceQuota` and `LimitRange`; diagnose failures when Deployments/HPA hit limits.
4. Plan growth across CPU, RAM, Pod slots, IPs, storage, API objects, request rates, and orchestration latency.
5. Select the right scaling lever: adding replicas, adding nodes, scaling control plane capacity, or sharding workloads across multiple clusters.
6. Practice testing limits in an isolated namespace without altering cluster system components.

**Operational boundary:** start by observing and modifying a test namespace only. Never assume access to modify `kube-system`, the API server, scheduler, controller-manager, or etcd. In managed Kubernetes, the provider operates much of the control plane; verify limits and upgrade paths against the specific Kubernetes version, CNI, CSI, node types, and provider service quotas.

## 2. Layered cluster capacity model

A cluster has multiple independent "capacities." Successful scaling requires sufficient headroom across every needed layer.

```mermaid
flowchart TD
    U["Demand: user traffic, jobs, tenants"] --> W["Workloads: replicas, CPU/RAM, rollouts"]
    W --> N["Node pools: allocatable, pod slots, disk"]
    W --> C["Control plane: API, scheduler, controllers, etcd"]
    N --> D["Backing services: CNI/IPs, DNS, storage, load balancing"]
    C --> D
    D --> S["Availability and performance seen by clients"]
    Q["Policies: quotas, LimitRange, RBAC, admission"] -.-> W
    Q -.-> C
```

| Layer | Capacity to plan | Symptoms at limit | Metrics/data sources |
|---|---|---|---|
| Workload / namespace | Pod count, CPU/RAM requests, memory limits, PVCs/Services, burst and rollouts | `FailedCreate` on quota, Pods `Pending` or `OOMKilled` | ResourceQuota, LimitRange, Deployment events |
| Worker node | `allocatable` CPU/RAM, Pod slots, disk, specialized devices, topology | `Insufficient cpu/memory`, `Too many pods`, `DiskPressure` | Node status, kubelet, scheduler events |
| Control plane | API throughput/latency, watch/list counts, scheduling rate, controller queues, etcd data | API `429`/`5xx`, rising latency, controllers lagging behind desired state | API server, scheduler, controller-manager, etcd metrics |
| Network / Service | Pod/Service IPs, DNS throughput, bandwidth, conntrack, load balancers, endpoints | Unable to assign Pod IPs, DNS timeouts, connection errors, LB creation fails | CNI, CoreDNS, dataplane, cloud quotas |
| Storage | Capacity, throughput/IOPS, volumes attached per node, provisioning speed | PVCs `Pending`, attach/mount timeouts, high latency | CSI, StorageClass, storage backend |
| Governance / provider | API resource limits, node/cluster limits, cloud quotas, organizational policies | Creation requests rejected, service limits reached | Version docs, quota console, audit/events |

**Distinguishing five commonly confused concepts:**

- **`capacity`** is the nominal hardware/service resource on a machine; **`allocatable`** is the portion Kubernetes allows Pods to consume after system/kubelet reservations.
- **`requests`** guide the scheduler when placing Pods and count toward certain quotas; **`limits`** enforce container execution caps (CPU may be throttled; memory may trigger OOM kills). Low live CPU usage does not prove more Pods can schedule if requests are already saturated.
- **`ResourceQuota`** caps total declared consumption or object counts within a **namespace**; it does not expand node supply.
- **`LimitRange`** sets defaults and min/max bounds per container/Pod/PVC depending on config; it does not replace total ResourceQuota caps.
- **Scalability limits** reflect the load envelope of the whole stack—Kubernetes components, underlying infrastructure, versions, and provider quotas. Avoid quoting a single "maximum Pods/nodes" number for every cluster.

## 3. Reading current capacity and establishing a baseline

### 3.1. Verifying the cluster, nodes, and allocated resources

Before measuring, confirm context:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEMORY:.status.allocatable.memory,PODS:.status.allocatable.pods
```

`kubectl get nodes` shows the capacity kubelet advertises to the scheduler. To spot full nodes or scheduling events:

```bash
NODE="node-name-to-inspect"
kubectl describe node "$NODE"
kubectl get pods -A -o wide
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Replace `NODE` with a real node name. `describe node` includes **Allocated resources**, reflecting total declared requests/limits on that node including system Pods; that is **reserved** capacity, not instantaneous CPU/RAM usage.

If Metrics Server is installed and RBAC permits:

```bash
kubectl top nodes
kubectl top pods -A --containers
```

`kubectl top` shows recent point-in-time usage useful for comparing against requests, though it does not replace time-series monitoring in Prometheus or cloud metrics. If `top` returns `Metrics API not available`, note the missing metric source rather than assuming zero usage.

Check namespace limits and autoscaling objects:

```bash
kubectl get resourcequota,limitrange -A
kubectl get deployments,statefulsets,daemonsets -A
kubectl get hpa,pdb -A
kubectl get storageclasses
```

For a specific namespace:

```bash
NS="namespace-to-inspect"
kubectl -n "$NS" describe resourcequota
kubectl -n "$NS" describe limitrange
kubectl -n "$NS" get deploy,sts,ds,pods,svc,pvc -o wide
```

Read commands can be blocked by RBAC; under least privilege, collect only authorized scopes. Cluster-wide queries can return huge payloads: prefer namespace filters, label selectors, and bounded windows on large clusters.

### 3.2. Calculating a resource budget with headroom

For a resource such as CPU, a first-order calculation is:

```text
schedulable_headroom
  ≈ total_node_allocatable
    − existing_Pod_requests
    − failure_and_growth_reserve
```

Here, `existing_Pod_requests` must **include DaemonSets and system workloads** running on nodes; do not subtract the same system Pods twice. For RAM, plan placement using `memory requests` while also tracking memory working set/limits since memory is far less compressible than CPU. Beyond cluster totals, always inspect **per-node headroom**, zone distribution, `taints`, `affinity`, volume constraints, and extended resources like GPUs.

**Illustrative example (not a universal percentage recommendation):** A cluster has 4 nodes, each with `3.5 vCPU` allocatable (`14 vCPU` total). Application Pods request `9 vCPU`, system Pods request `1 vCPU`. If `2.8 vCPU` is held as reserve (20% of total allocatable), aggregate remaining headroom is:

```text
14 − 9 − 1 − 2.8 = 1.2 vCPU
```

Even **1.2 vCPU** in aggregate does not guarantee the scheduler can place one `1 vCPU` Pod: no single node might have a contiguous 1 vCPU block free, and anti-affinity or topology rules can narrow options further. "Total free cluster resources" and "able to schedule a new replica" are two separate questions.

When budgeting, include:

- HPA burst replicas or concurrent scheduled jobs.
- Extra Pods created during RollingUpdate `maxSurge` and Pods terminating during grace periods.
- Losing a node or entire zone per fault-tolerance targets; never run at 100% utilization if failover is required.
- DaemonSets on new nodes, DNS/observability Pods, image pull space, persistent volumes, and overhead not visible in Pod requests.
- `pod slots` and Pod IP addresses: spare CPU still cannot scale Pods if slots or IPs run out.

### 3.3. Max Pods and service limits are not fixed constants

`.status.allocatable.pods` on each Node reports the maximum Pods that node advertises to the scheduler. It is shaped by kubelet's `maxPods`, CNI, IP availability, and provider configs. Never apply a hardcoded Pod/node ceiling across all clusters; verify on live nodes.

Likewise, `Services` cannot allocate unlimited ClusterIPs, NodePorts, or LoadBalancers. Limits arise from `service-cluster-ip-range`, NodePort ranges, cloud LB quotas, conntrack/connection tables, dataplane memory, bandwidth, and CoreDNS. For Services with huge backend counts, Kubernetes uses `EndpointSlice` to distribute endpoint lists more efficiently than monolithic `Endpoints` objects; still, components consuming endpoint updates face processing limits and latency.

Never state "default limits" as absolutes without checking the target environment's Kubernetes version, kubelet/CNI/CSI setup, and managed cluster config.

## 4. Dedicated capacity planning for the control plane

### 4.1. The control plane must handle both state size and churn rate

The control plane does not serve end-user business HTTP requests directly, yet it governs **creation, updates, scheduling, recovery, and publication** of nearly all cluster state.

| Component | Work generating load | Observable symptoms when overloaded |
|---|---|---|
| `kube-apiserver` | `LIST`/`WATCH`/`GET`/`PATCH`/`CREATE`, authn, authz, admission, serialization | Request latency spikes, `429 Too Many Requests`, timeouts, watcher reconnects |
| `etcd` | Persisting cluster state, object reads/writes, maintaining quorum and member sync | Slow API writes, DB/latency growth, alarms or degraded control capability |
| `kube-scheduler` | Processing Pending Pods, filtering/scoring nodes, binding Pods | Growing scheduling queues, Pods waiting despite apparent cluster capacity |
| `kube-controller-manager` | Reconciling Deployments/ReplicaSets, nodes, endpoints, and other controllers | Desired and actual state diverge persistently, workqueue backlogs |
| Admission webhooks / API extensions | Policy checks, CRD validation/conversion, custom controllers | `CREATE`/`UPDATE` slow or rejected; controllers repeat errors |

Capacity planning must therefore evaluate two axes:

1. **State scale**: counts of Nodes, Pods, Secrets, ConfigMaps, Services, EndpointSlices, custom resources; average object size; and active watcher fanout.
2. **Churn rate**: Pods created/deleted per minute, API requests/sec, mass rollout concurrency, status/event update rates, and active reconciling controllers.

Two clusters with identical Pod counts face vastly different control plane load if one churns thousands of short-lived Jobs and mutates CRDs continuously while the other maintains steady Deployments.

### 4.2. Signals to put on a dashboard

| Signal | Why it matters | How to interpret increases |
|---|---|---|
| API request rate by verb/resource/client | Detects chatty clients, frequent `LIST`s, or tight reconcile loops | Audit recent controller/tool changes before merely adding CPU |
| API latency p50/p95/p99, `429` and `5xx` rates | Tracks control responsiveness and rejections | Separate RBAC, webhook, queue, and storage latency |
| API Priority and Fairness (APF) queue/rejects | Shows queuing or rejections per priority level | Inspect burst sources and supported flow-control config |
| Scheduler pending Pods & scheduling attempt latency | Measures Pod placement speed | Correlate with requests, node labels, taints, affinity, and PVCs |
| Controller workqueue depth, retries, reconcile latency | Catches slow convergence toward desired state | Look for persistent errors, object conflicts, or slow dependencies |
| etcd commit/fsync latency, DB size, leader/quorum health | Evaluates the API's backing store | Check I/O, inter-member networking, object churn, disks, and backups |
| Controller/admission webhook error rate & latency | Spots extensions bottlenecking the API | Check `timeoutSeconds`, failure policies, and webhook availability |
| Time from Pod creation to `Ready` | Workload-linked operational SLI | Break down scheduling, image pull, startup, and readiness times |

In a Prometheus stack, common metric names may include `apiserver_request_total`, `apiserver_request_duration_seconds`, `apiserver_flowcontrol_rejected_requests_total`, `scheduler_pending_pods`, and `workqueue_depth`; exact names/labels/targets depend on versions and deployment setups. Etcd and controller-manager metrics may sit on dedicated endpoints inaccessible in managed clusters.

Read-only API health checks (if non-resource URL access is permitted):

```bash
kubectl get --raw='/readyz?verbose'
kubectl get --raw='/livez?verbose'
```

`readyz` and `livez` report component health at query time; they **do not** replace SLOs for API request latency, rejections, or Pod creation speed. On managed services, some endpoints or control plane internals are restricted; use provider dashboards/metrics instead. Never write tight polling loops against `readyz` or `/metrics`, as observation itself adds load.

### 4.3. Scaling the control plane at the right layer

In self-managed clusters, API server capacity depends on instance count, CPU/RAM, endpoint load balancing, authn/authz, webhooks, and storage speed. For etcd, availability depends on **quorum and stable I/O**, not "more members equals faster": adding members raises consensus overhead. A 3-member topology tolerates 1 loss and 5 members tolerate 2 losses while keeping quorum, yet member count must follow HA design and etcd operational guides.

Adding worker nodes **does not automatically increase** API server, etcd, or admission webhook throughput. Likewise, adding API server replicas will not cure slow etcd writes or noisy controllers. Locate the actual bottleneck and pick the right fix:

- Reduce cluster-wide `LIST` scans and overly frequent status updates; use caches/informers/watches, filtering by namespace/label/`resourceVersion` where appropriate.
- Tune custom controllers, concurrency, rate limiters, and backoff retries; avoid continuous `PATCH` loops on the same object.
- Allocate API priorities cleanly with APF where administrable; avoid raising client QPS across the board since that can amplify congestion.
- Review admission webhook latency and failure policies according to policy criticality; never disable security controls just for throughput.
- For self-managed clusters, evaluate control plane sizing, etcd storage, quorum, and backup/restore before changes.
- For managed clusters, confirm official limits, exposed metrics, and provider scaling/upgrade procedures.

**Design takeaway:** Control plane capacity is judged by **convergence speed and latency** during bursts of object creates/updates/deletes, not just by glancing at CPU charts.

## 5. Resource and service limits: where are controls enforced?

### 5.1. ResourceQuota, LimitRange, and scheduling

`ResourceQuota` and `LimitRange` are both namespace-scoped yet solve different problems:

| Mechanism | Scope | Examples | What it cannot do |
|---|---|---|---|
| `ResourceQuota` | Total budget or object count in one namespace | `pods: 20`, `requests.cpu: 4`, `services: 5` | Provision new nodes or guarantee aggregate cluster quotas fit physical capacity |
| `LimitRange` | Default/min/max bounds per Pod, container, or PVC | Default request `100m`/`64Mi`, block oversized single containers | Cap total replicas across the whole namespace |
| `requests` / `limits` | Per container/Pod config | CPU request `100m`; memory limit `128Mi` | Guarantee latency or prevent overload if external systems fail |
| Scheduler | Places Pods on eligible nodes | Rejects placement when allocatable CPU/RAM, Pod slots, or topology fail | Automatically add nodes without a cluster autoscaler/provisioner |
| HPA | Scales replicas per metrics and policy | Maintains target CPU utilization | Bypass ResourceQuota, fix IP exhaustion, or add nodes if autoscaling is unavailable |
| Node autoscaler/provisioner | Adds/removes nodes based on unschedulable Pods and infra limits | Adds worker nodes for pending capacity | Directly resolve API server overload, namespace quotas, or exhausted cloud quotas |

When `ResourceQuota` caps `requests.cpu`, it enforces **total declared CPU requests counted against quota**, not instantaneous CPU measured by `kubectl top`. When compute quotas are active, Pods usually must declare requests/limits or inherit defaults from a LimitRange to be admitted. Setting artificially tiny requests to "cheat" capacity is dangerous because the scheduler may overpack nodes beyond real load.

For Services, ResourceQuota can cap `services` and variants like `services.loadbalancers` or `services.nodeports`, yet having quota headroom **does not guarantee** the cloud provider has free public IPs, LoadBalancers, or network capacity. Admission caps and infrastructure limits are two separate gates.

### 5.2. Limit checklist before scaling

| Growth need | Pre-check items | Common failure modes |
|---|---|---|
| Scale Deployment to many replicas | Namespace quotas, requests, PDBs, node capacity, HPA max, topology spread, surge | `FailedCreate`, `Pending`, rollout short on Ready Pods |
| Add worker nodes | Cloud node quotas, subnet/IPs, node pool min/max, bootstrap, DaemonSet overhead | New nodes stay NotReady or Pods receive no IPs |
| Launch large batches of Jobs/CronJobs | Pod quotas, API request bursts, controller throughput, TTL/retention | Accumulation of Job/Pod objects, API and scheduler queues |
| Increase Services or exposed endpoints | ClusterIP range, NodePorts, LB quotas, DNS, EndpointSlices, dataplane | LB provisioning failures, DNS/conntrack overload |
| Increase PVCs/volumes | StorageClass, CSI provisioner, capacity, storage quotas, volume attach limits | PVCs `Pending`, `FailedAttachVolume` |
| Add CRDs/custom controllers | Object count/size, watch cardinality, reconciliation, webhook health | API latency, etcd growth, webhook timeouts |
| Onboard more tenants/namespaces | Total granted quotas, policies, RBAC, APF, observability cardinality | "Paper" quotas exceeding real cluster capacity |

Summed namespace quotas can easily **exceed physical cluster capacity**; Kubernetes does not turn every quota into reserved hardware. If teams need capacity guarantees, plan total concurrent requests, intentional overcommit ratios, and priority ordering during contention.

## 6. Lab: hitting a namespace quota and observing controllers

### 6.1. Preparation and measurement goals

This lab creates only **one test namespace**, a `ResourceQuota`, a `LimitRange`, an NGINX Deployment, and a ClusterIP Service. We deliberately scale the Deployment from 3 to 7 Pods while the quota allows at most 6 Pods, observing the difference between:

- **Desired state:** replica count requested by the operator and accepted into the Deployment by the API server.
- **Actual state:** Pod count the controller successfully creates after quota admission checks run.
- **Availability:** Ready replica count and whether clients can continue reaching the Service.

The lab requires permissions to create a namespace; create/read Deployments, Pods, Services, ResourceQuotas, LimitRanges; scale Deployments; and read Events. In environments with only namespace-scoped RBAC, ask an admin for a dedicated namespace and **omit the Namespace resource** from the manifest. Never modify quotas on namespaces running real team workloads.

Verify context again:

```bash
kubectl config current-context
kubectl get nodes
```

Proceed only on an authorized sandbox/staging cluster with capacity for at least **6 small Pods** so you observe the quota blocking the seventh Pod rather than hitting node capacity first, and ensure you can delete the namespace afterward. If the cluster holds only 3–5 Pods, results will reflect node limits instead of quota.

### 6.2. Create sample resources

Save the manifest below as `capacity-lab.yaml` in your working directory:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: cp-capacity-lab
---
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: cp-capacity-lab
spec:
  hard:
    pods: "6"
    services: "2"
    requests.cpu: "800m"
    requests.memory: "768Mi"
    limits.cpu: "2"
    limits.memory: "1Gi"
---
apiVersion: v1
kind: LimitRange
metadata:
  name: container-budget
  namespace: cp-capacity-lab
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "250m"
        memory: "128Mi"
      min:
        cpu: "25m"
        memory: "32Mi"
      max:
        cpu: "500m"
        memory: "256Mi"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: capacity-demo
  namespace: cp-capacity-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: capacity-demo
  template:
    metadata:
      labels:
        app: capacity-demo
    spec:
      containers:
        - name: web
          image: nginx:1.28-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
            limits:
              cpu: "250m"
              memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: capacity-demo
  namespace: cp-capacity-lab
spec:
  selector:
    app: capacity-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

At baseline, 3 Pods sum to 300m CPU and 192Mi RAM requests, and 750m CPU and 384Mi RAM limits—all **below** their quotas. Quota `pods: 6` permits up to six quota-counted Pods in the namespace assuming no other Pods exist there. Per container, `LimitRange` caps CPU at 500m and memory at 256Mi; our template fits cleanly within bounds.

Deploy:

```bash
export NS=cp-capacity-lab
kubectl apply -f capacity-lab.yaml
kubectl -n "$NS" rollout status deployment/capacity-demo --timeout=180s
kubectl -n "$NS" get deployment,replicaset,pods,service -o wide
kubectl -n "$NS" describe resourcequota team-budget
kubectl -n "$NS" describe limitrange container-budget
```

Before triggering the quota error, verify `READY 3/3` and confirm none of the three Pods hit `ImagePullBackOff`, `Pending`, or `CrashLoopBackOff`. If nodes lack resources, fix sandbox capacity or stop the lab—that would be an underlying capacity failure rather than the quota demonstration.

### 6.3. Deliberately request beyond quota

Keep one terminal watching status:

```bash
kubectl -n "$NS" get deployment,replicaset,pods -w
```

In a second terminal, request 7 replicas:

```bash
kubectl -n "$NS" scale deployment/capacity-demo --replicas=7
kubectl -n "$NS" get deployment,replicaset,pods
kubectl -n "$NS" describe resourcequota team-budget
kubectl -n "$NS" get endpointslices -l kubernetes.io/service-name=capacity-demo
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

**Expected behavior:** `scale` succeeds in updating `Deployment.spec.replicas` to 7 because the Deployment object itself does not breach Pod quota at write time. The controller tries to create new Pods; quota allows quota-counted Pods up to 6. Creating the seventh Pod is rejected at admission. The Deployment shows 7 desired while created/Ready replicas cannot exceed 6; Events/`describe replicaset` typically show `FailedCreate` with `exceeded quota: team-budget`.

Inspect the ReplicaSet and Deployment specifically:

```bash
kubectl -n "$NS" get deploy capacity-demo \
  -o jsonpath='{.spec.replicas}{" desired; "}{.status.readyReplicas}{" ready\n"}'
kubectl -n "$NS" describe deployment capacity-demo
kubectl -n "$NS" get rs -l app=capacity-demo
kubectl -n "$NS" describe resourcequota team-budget
```

If you do not see this behavior, check whether other Pods exist in the namespace, quota failed to apply, nodes ran out of capacity before quota, Pods failed readiness, or another admission policy blocked creation. Events can arrive slightly delayed and the reconcile loop retries; **never** conclude the seventh Pod was blocked by quota from a single instantaneous `kubectl get pods` snapshot.

Important note: `kubectl scale` succeeding means the API persisted the Deployment's **desired state**, not that the controller achieved it. Existing Service Ready endpoints remain for already-created Pods; quota rejecting new Pods does not tear down healthy backends. HPA can likewise request more replicas than quota allows; missing Pods then indicate a **policy limit**, not an HPA math bug.

### 6.4. Recover and draw rollout lessons

Scale the Deployment back to 3 replicas:

```bash
kubectl -n "$NS" scale deployment/capacity-demo --replicas=3
kubectl -n "$NS" rollout status deployment/capacity-demo --timeout=180s
kubectl -n "$NS" get deploy,pods,quota -o wide
```

With `maxSurge: 1` and `maxUnavailable: 0`, RollingUpdate needs room for a new Pod before terminating an old one. If quota is completely full at steady-state replica count (e.g., 6/6 Pods already consuming quota), an image update can **stall on surge** even though existing Pods remain Ready. Therefore, both quota budgets and node capacity must include **upgrade/rollout headroom**, not just steady-state replicas. In production, tuning rollout strategies must balance SLOs, PDBs, termination, and startup durations.

When finished, stop the watch terminal with `Ctrl+C`. Delete the lab namespace **only after confirming it holds no one else's resources**:

```bash
kubectl delete namespace cp-capacity-lab
```

Never alter quotas on real namespaces just to "prove" a failure. Record: hard/used quota before scaling, desired replicas, Ready replicas, actual Pod count, ReplicaSet Events, and recovery duration.

### 6.5. Extending the lab with metrics and node autoscaling

If the test cluster has Metrics Server, compare `kubectl top pods` against Pod requests to see that quota counts **declared requests** rather than live CPU usage. If the cluster has a node autoscaler, create a Pod whose requests exceed any single node's capacity (still safely within lab rules) to study `Unschedulable`; keep that as a separate test and **do not** expect a node autoscaler to fix ResourceQuota rejections.

In larger experiments, vary **one variable at a time**: replica count, requests, concurrent Pod count, Services, or API write rate. Never raise everything simultaneously, or you cannot tell whether quota, scheduler, node allocator, API server, or cloud services hit their limit first.

## 7. Forecasting growth and choosing scaling strategies

### 7.1. Translating business demand into infrastructure needs

A capacity planning table can start from current traffic and projected growth. Example:

| Input variable | Illustrative value | How it is used |
|---|---:|---|
| Current peak traffic | 600 req/s | Baseline from load tests or telemetry |
| Peak rate per Pod meeting SLO | 150 req/s | Measured within acceptable latency/errors, not max crash throughput |
| Projected growth factor | 1.5× | Scenario growing from 600 to 900 req/s |
| Pods needed for new load | 6 Pods | `ceil(900 / 150)` |
| Replicas to tolerate losing 1 Pod | 7 Pods | Keeps 6 Pods serving if one fails; re-verify load during failover |
| Requests per Pod | 250m CPU, 256Mi RAM | Required for scheduling; tuned from reliable measurements |
| Request demand for 7 Pods | 1.75 vCPU; 1.75Gi RAM | Before rollout surge, platform overhead, and headroom |

In this example, **7 replicas is an illustrative target**, not a guarantee from Kubernetes. Verify that six surviving replicas truly sustain SLOs when a Pod or node fails, alongside DNS, connection pools, databases, and autoscale speed. If Pods co-locate on one node, losing that node removes more than one replica.

Minimum workload budget formula:

```text
traffic_replicas = ceil(projected_peak_RPS / SLO_compliant_RPS_per_Pod)
running_replicas = traffic_replicas + failure_domain_spare_replicas
pod_slots_needed = running_replicas + rolling_update_surge_pods
```

If the goal is surviving an entire zone outage, `failure_domain_spare_replicas` cannot simply be "+1"; calculate the maximum Pods co-located in one zone, topology spread, and surviving zones' capacity. HPA also incurs metric, decision, and Pod startup delays; spare capacity must absorb load before autoscaling takes effect.

### 7.2. Scale the actual bottleneck

```mermaid
flowchart TD
    A["Workload misses SLO or Pods stop scaling"] --> B{"Pods Pending / FailedCreate?"}
    B -->|Yes| C{"Events report quota?"}
    C -->|Yes| D["Review ResourceQuota, requests, rollout headroom"]
    C -->|No| E{"Scheduler reports insufficient capacity?"}
    E -->|Yes| F["Check node allocatable, pod slots, IPs, volumes; consider node autoscaler"]
    E -->|No| G["Check policies, image pulls, CNI, CSI, webhooks"]
    B -->|No| H{"Pods Ready yet clients error/slow?"}
    H -->|Yes| I["Inspect app, dependencies, DNS, network, storage; check API control plane if rollouts lag"]
    H -->|No| J["Review metrics, HPA targets, load tests, and trends over time"]
```

| Condition | Appropriate change | When ineffective |
|---|---|---|
| Pods CPU-throttled while nodes have headroom | Optimize app, scale replicas via HPA or proactively | Downstream DB/dependency is the real bottleneck |
| Pods Pending for allocatable/pod slots | Tune requests or add nodes/node pools with capacity | Namespace quota blocks creation at admission |
| Exhausted Pod IPs or LB quotas | Expand subnets/IP pools, adjust CNI, or request cloud quota per design | Simply adding node CPU/RAM |
| API server slow during mass Pod creation | Reduce churn, inspect APF/webhooks/etcd, scale control plane per provider | Simply adding worker nodes |
| Too many Jobs/CRDs/Events | Tune concurrency, retention, controllers, and observability scope | Simply scaling frontend replicas |
| Cluster outgrows topology/org limits | Group workloads, split clusters or failure domains deliberately | Scaling one cluster infinitely |

Splitting clusters lowers blast radius and isolates quotas/lifecycles, at the cost of higher operational overhead: multiple control planes, RBAC/policy sync, GitOps, networking, observability, and cross-cluster data. Base that decision on hard limit evidence, risk, and organizational requirements.

### 7.3. Time-series metric collection plan

One `kubectl top` snapshot cannot support forecasting. Retain 7-day, 30-day, and business peak charts covering:

- CPU/RAM **requests**, **limits**, actual usage, and performance by namespace, workload, and node pool.
- Active/ready/pending Pods, scheduling latency, startup times, OOM/eviction counts, and rollout failure rates.
- Ready/allocatable Nodes, free Pod slots, remaining subnet/CNI IPs, and remaining volume attachment slots.
- Object counts by kind and create/update/delete rates, API requests by client and verb, webhook durations, API `429`/`5xx`.
- DNS query latency/errors, network drops, endpoint churn, LB provisioning times, storage throughput/latency.
- Budget projections across growth, peaks, cost, N−1 node/zone reserves, and cloud quota lead times.

**Illustrative** PromQL example, usable only when `kube-state-metrics` emits these exact metrics/labels:

```promql
# Ratio of CPU requests to total node allocatable capacity.
sum(kube_pod_container_resource_requests{resource="cpu",unit="core"})
/
sum(kube_node_status_allocatable{resource="cpu",unit="core"})
```

Metrics and labels vary with `kube-state-metrics` versions and scrape pipelines. This measures requests/allocatable across scraped series—**not** CPU utilization, nor does it guarantee individual nodes hold contiguous blocks for new Pods. Partial scrapes across namespaces/nodes can also skew numerator vs. denominator.

## 8. Diagnosing when a cluster stops scaling

Use signals nearest the failure point. Never start by bumping quotas or node sizes before knowing which component rejected the request.

| Symptom | First check | Possible root cause | Controlled action |
|---|---|---|---|
| Deployment desired 12 yet Ready 8 | `kubectl describe deploy`, `get rs`, Events, quotas | Pod/request quota, unready Pods, blocked rollout | Address the specific limit; avoid force-deleting serving Pods |
| `FailedCreate: exceeded quota` | `describe resourcequota`, compute `hard - used` | Namespace exhausted Pod or resource budget | Prioritize workloads, trim inflated requests, or request quota backed by capacity |
| Pod `Pending: Insufficient cpu/memory` | `describe pod`, `describe node`, requests | Scheduler finds no eligible node | Add capacity, right-size excessive requests from telemetry, review affinity |
| `Too many pods` or Pod IP allocation failure | Node `allocatable.pods`, CNI logs, IP pools | Exceeded Pod slots, subnet/IPs, or ENI/network quotas | Expand node pools/CNI/subnets under change control |
| PVC `Pending` / `FailedAttachVolume` | `describe pvc`, Events, CSI | Missing storage class/capacity, volume attach limit | Add capacity, adjust placement, or request storage quota |
| Service created yet LB `Pending` | `describe service`, cloud controller logs | Exhausted public IPs, LB quota, or bad annotations | Request network quotas, check provider config/annotations |
| DNS lookup timeouts | CoreDNS logs/metrics, replicas, network policies | DNS overload, broken upstream DNS, or policy block | Reduce repetitive lookups, scale/tune DNS, verify network path |
| API `429`, `5xx`, request latency spikes | API metrics, APF queues, webhook/etcd latency | API bursts, queued requests, slow webhooks/etcd | Identify noisy client, reduce churn, fix bottleneck |
| Pods schedule very slowly | Scheduler metrics, `Pending` reasons, Node conditions | Deep queue, heavy scheduling plugins, overly tight constraints | Inspect queues, scheduling policies, node capacity/topology |
| HPA desires higher count yet Pods stay flat | `describe hpa`, Deployment/ReplicaSet Events | Quotas, node capacity, metric errors, `maxReplicas`, or policies | Inspect each layer instead of forcing HPA past bounds |

### 8.1. Short check sequence when a Deployment misses replica count

```bash
NS="namespace-to-inspect"
DEPLOY="deployment-to-inspect"

kubectl -n "$NS" get deployment "$DEPLOY" -o wide
kubectl -n "$NS" describe deployment "$DEPLOY"
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" describe resourcequota
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

If Pods were created yet remain Pending, inspect **one specific Pod** from `get pods`:

```bash
POD="pending-pod-to-inspect"
kubectl -n "$NS" describe pod "$POD"
kubectl get nodes \
  -o custom-columns=NAME:.metadata.name,CPU:.status.allocatable.cpu,MEMORY:.status.allocatable.memory,PODS:.status.allocatable.pods
```

Read Pod `Events` to distinguish insufficient resources, node selectors/taints, PVCs, or admission failures. If the Deployment failed to create new Pods at all, events appear on the **ReplicaSet/Deployment**, not on a Pod that was never created.

### 8.2. Check sequence when API/control plane slows down

1. Identify the **observable impact**: did p95 API requests spike, rollouts lengthen, Pod scheduling slow, or end users see HTTP errors? These symptoms are not synonymous.
2. Check API `429`/`5xx`, request rates by client/verb, APF queues, and timing against controller/workload changes.
3. Correlate admission webhook latency/errors, etcd storage/I/O, scheduler queues, and controller workqueues.
4. Select a reversible mitigation: lower batch concurrency, fix looping controllers, throttle CI/job bursts, or scale via supported mechanisms.
5. Re-measure before/after across equivalent windows and traffic; record changes in latency, errors, convergence time, and backlogs.

On managed control planes, having no access to etcd or `kube-apiserver` Pods is normal. Use provider-supplied metrics and logs, or open a support case with collected timestamps, request IDs, and evidence.

## 9. Safe capacity change workflow

A scaling proposal should move sequentially through:

1. **Define SLOs and failure domains:** e.g., Pod creation time, API p99, error rates, surviving one worker or zone loss.
2. **Lock in baseline:** total allocatable/requests, historical usage, Pod slots, IPs, storage, object counts, control plane metrics, and current quotas.
3. **Forecast demand:** peak traffic, object growth rate, HPA max, rollout surge, N−1 node/zone, and scale-out lead time.
4. **Verify constraints:** RBAC, ResourceQuota, LimitRange, PDBs, affinity, subnets/IPs, cloud quotas, cost, and official version/provider ceilings.
5. **Change in small batches:** start in staging, track manifests in GitOps/IaC if required by org policy, and keep rollback clear.
6. **Watch transitions too:** do not inspect only steady state afterward; track API latency, Pod Ready, request errors, scheduling time, and rollout progress during the change.
7. **Record decisions:** who changed what, why, stop criteria, rollback steps, actual vs. target results, and alert thresholds for the next growth wave.

**Example alert thresholds** to calibrate to cluster SLOs:

| Alert | Operational meaning | Suggested response |
| --- | --- | --- |
| CPU requests / allocatable trending toward committed reserve threshold | Running low on Pod placement/failover headroom | Forecast exhaustion date; add capacity ahead of peak |
| Pods stuck Pending with `Insufficient` reasons | Workloads cannot be placed | Break down by node pool, requests, and autoscaler |
| ResourceQuota `used` approaching `hard` | Object creation will soon be rejected | Validate real demand; raise quota backed by physical capacity |
| API `429`/`5xx` or p99 breaching SLO | Cluster control degrading | Inspect client bursts, APF, webhooks, etcd; run control plane runbook |
| Pod/IP/volume attachment slots nearing exhaustion | CPU remains yet auxiliary limits are nearly spent | Plan subnet/CNI/CSI/instance adjustments rather than adding CPU |

No fixed percentage threshold fits all clusters: clusters with stateful, slow-starting workloads or strict N−1 zone requirements need different reserves than deferrable batch clusters.

### 9.1. Mistakes to avoid

- **Equating requests with usage:** if a Pod uses 50m CPU while requesting 500m, the scheduler still reserves 500m; right-size requests from long-term data and SLOs rather than cutting after one sample.
- **Treating quotas as reserved capacity:** a team holding a 20-CPU quota does not mean the physical cluster has 20 free CPUs; sum of quotas often exceeds physical capacity.
- **Watching only CPU/RAM:** Pod slots, IPs, storage, topology, networking, and API throughput frequently bottleneck first.
- **Assuming HPA solves every overload:** HPA requests replicas; Pod creation still depends on admission, scheduler, node provisioners, and backend scalability.
- **Forgetting rollout surge and PDBs:** fitting steady state without room for RollingUpdate or drains stalls upgrades.
- **Scaling control plane/etcd replicas casually:** mechanics differ across self-managed and managed clusters and can raise quorum cost, latency, or operational risk.
- **Applying a generic "Kubernetes max limit":** supported ceilings depend on version, architecture, provider/CNI/CSI, IP ranges, and environment-specific scale testing.

## 10. Self-check questions

1. A cluster sits at 30% CPU usage yet all new Pods stay Pending with `Insufficient cpu`. Explain using `requests`, `allocatable`, and per-node distribution.
2. Why can the sum of namespace `ResourceQuota.requests.cpu` exceed total node allocatable? What is required to guarantee resources per team?
3. A Deployment has 6 Ready Pods, quota `pods: 6`, and `maxSurge: 1`. What can happen during an image update with `maxUnavailable: 0`?
4. In the lab, why did `kubectl scale --replicas=7` succeed while the seventh Pod was never created? Where are the failure events recorded?
5. When adding nodes still leaves `FailedCreatePodSandBox` IP errors occurring, which layers must you check before adding CPU/RAM?
6. Two clusters have identical Pod counts, yet Cluster A creates/deletes thousands of Jobs per minute while Cluster B is steady. Which imposes heavier API/etcd load, and which metrics should you measure?
7. Why cannot a node autoscaler fix namespace quotas, API server `429`s, or admission webhook timeouts?
8. If required to survive losing an entire zone, why can "traffic replicas + 1" be unsafe?

**Expected outcome:** learners can capture baselines, compute headroom across both requests and failure domains, distinguish policy quotas from physical/control limits, diagnose bottlenecks via events and metrics, practice hitting quotas cleanly, and revert safely. Kubernetes scalability is a coordinated problem across **workloads, scheduler, nodes, control plane, and backing services**, proven through real-environment SLOs and measurements.
