# Requests, Limits, ResourceQuota, and LimitRange

A Pod can run smoothly on a developer workstation yet starve a node of CPU, exhaust memory, or fill temporary storage when deployed to a shared cluster. Kubernetes provides **resource requests**, **resource limits**, **ResourceQuota**, and **LimitRange** to plan capacity, protect stability, and partition resources across namespaces. This is also part of container security: workloads require appropriate bounds to reduce blast radius from application bugs, runaway resource loops, noisy neighbors, and resource-level denial-of-service conditions.

Within module **DEVSECOPS_CONTAINER_SECURITY**, learners secure workloads from images and dependencies through runtime, identity, networking, secrets, data, and incident response. This lesson in the **Pod Protection** chapter focuses on declaring and verifying Pod/container resource budgets, as well as how platform teams enforce namespace quotas and guardrails.

**Three questions to answer at deployment time:**

1. How many resources does the Pod require as a minimum so the scheduler can place it on a node? → **Requests**.
2. What is the maximum resource ceiling a container may consume at runtime? → **Limits**.
3. How much total capacity or object count may a namespace/team request, cap, or create? → **ResourceQuota** and **LimitRange**.

These mechanisms complement rather than replace one another. Requests/limits are not an API authorization mechanism; quotas do not cap network bandwidth; LimitRange does not replace sizing or monitoring.

## Learning Objectives

After this lesson, you can:

1. Distinguish requests and limits for CPU, memory, and ephemeral storage; explain impacts on scheduling, cgroups, throttling, OOM kills, and eviction.
2. Interpret CPU, byte, and Mi/Gi units and estimate resource needs under load.
3. Explain QoS classes **Guaranteed**, **Burstable**, and **BestEffort** and how they relate to node resource pressure.
4. Author container/Pod resource requests/limits, accounting for init containers and Pod overhead.
5. Design ResourceQuotas capping total requests/limits, storage, and object counts per namespace.
6. Use LimitRange to set min/max, default requests/limits, and maxLimitRequestRatio; understand admission-time defaulting.
7. Separate YAML checks, admission validation, quota accounting, and runtime state; run positive/negative labs in a dedicated namespace.
8. Monitor, diagnose, and tune resource budgets without causing outages or touching other teams' workloads.

## 1. Requests and Limits: Two Distinct Purposes

### 1.1 Resource Request — Capacity Declared for Scheduling

Requests declare the resources a container **asks to reserve when scheduled**. The scheduler compares the Pod's effective total request against each candidate node's allocatable CPU, memory, and related resources.

- CPU request **500m** equals 0.5 CPU core.
- Memory request **256Mi** is 256 mebibytes, equal to 268,435,456 bytes.
- A Pod whose request exceeds remaining allocatable capacity on eligible nodes stays **Pending** with reasons like **Insufficient cpu** or **Insufficient memory**.
- Requests drive scheduling and certain management/eviction decisions; they are **not** hard runtime usage caps across all resource types.

For example, a container requests 100m CPU. The scheduler reserves this when placing the Pod. Without a CPU limit, the container can burst above 100m whenever idle node capacity and runtime rules permit.

### 1.2 Resource Limit — Runtime Ceiling

Limits cap maximum runtime resource consumption per container:

- **CPU limit:** a cgroup/quota ceiling on CPU time. When a process demands more CPU than allowed in a period, it suffers **throttling** (restricted CPU time slices). Exceeding a CPU limit does not normally trigger an OOM kill.
- **Memory limit:** a cgroup memory cap. When memory demand crosses the ceiling, the kernel/runtime can trigger an **OOM kill** inside the container/cgroup; the process terminates and the container may restart per restart policy/controller.
- **Ephemeral storage limit:** caps temporary node-local storage consumed by the container/Pod (e.g., writable layer, local logs, disk-backed emptyDir). Exceeding it upon kubelet detection can trigger Pod eviction. Exact measurement accuracy depends on filesystem layout and node config.

Limits do not replace requests. Setting only a limit without a request causes Kubernetes to default the request equal to that limit (absent a LimitRange `defaultRequest`). That can unexpectedly reserve more node capacity during scheduling than intended.

### 1.3 Quick Comparison Table

| Property | Requests | Limits |
| --- | --- | --- |
| Primary goal | Scheduling and capacity reservation | Runtime usage cap |
| CPU | Deducted from node allocatable capacity | Throttling when ceiling reached |
| Memory | Used for scheduling and pressure/eviction scoring | Crossing threshold risks OOM kill |
| Ephemeral storage | Declares local ephemeral storage need | Caps consumption; exceeding risks eviction |
| Namespace quota | `requests.cpu`, `requests.memory`, ... | `limits.cpu`, `limits.memory`, ... |
| Enforces hard runtime cap? | No | Yes, per resource/runtime behavior |

**Example:** CPU request 250m with CPU limit 1 tells the scheduler to reserve 0.25 CPU while letting the container burst up to 1 CPU if node capacity and quotas permit. This is a common pattern for bursty workloads.

## 2. Resource Units and Reading Values

### 2.1 CPU

Kubernetes measures CPU in cores:

| Configuration | Value |
| --- | --- |
| 1 | 1 CPU core |
| 500m | 0.5 CPU |
| 250m | 0.25 CPU |
| 100m | 0.1 CPU |
| 10m | 0.01 CPU |

**m** denotes millicore (`1000m = 1`). Kubernetes does not support CPU precision finer than 1m in standard quantities. Overly low CPU limits induce throttling, inflating tail latency even when average CPU utilization looks low.

### 2.2 Memory and Storage

Memory and storage are byte counts expressed in decimal or binary suffixes:

| Unit | Interpretation |
| --- | --- |
| 1K, 1M, 1G | Decimal: 1,000; 1,000,000; 1,000,000,000 bytes |
| 1Ki, 1Mi, 1Gi | Binary: 1,024; 1,048,576; 1,073,741,824 bytes |
| 512Mi | 512 × 1,048,576 bytes |
| 2Gi | 2 × 1,073,741,824 bytes |

Never confuse `Mi` with `M`, or `Gi` with `G`: for example, `400M` is smaller than `400Mi`. Setting memory limits too low causes OOM kills; setting memory requests too high reduces scheduling density. Measure actual working sets, heap/native memory, caches, sidecars, and startup/traffic peaks.

### 2.3 Ephemeral Storage

Ephemeral storage covers temporary node-local storage, not PersistentVolumes:

- container writable layers;
- node-local container logs;
- node-filesystem-backed `emptyDir` volumes;
- other temporary files tracked by kubelet.

Set ephemeral storage requests/limits if the workload writes temp files or large logs. An `emptyDir` with `medium: Memory` uses tmpfs and consumes **memory**, rather than counting as ordinary disk-backed ephemeral storage.

### 2.4 Example Pod with Requests/Limits

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-budget-example
spec:
  containers:
    - name: api
      image: registry.example.com/team/api@sha256:<approved-digest>
      resources:
        requests:
          cpu: "250m"
          memory: "256Mi"
          ephemeral-storage: "256Mi"
        limits:
          cpu: "1"
          memory: "512Mi"
          ephemeral-storage: "1Gi"
```

This configuration is illustrative. Replace `<approved-digest>` with a real digest verified by your release pipeline—never copy the placeholder verbatim to deploy.

## 3. How the Scheduler and Runtime Use Requests and Limits

### 3.1 The Scheduler Uses Requests, Not Instantaneous CPU Usage

When placing Pods, the scheduler compares effective Pod requests against node allocatable capacity. It does not glance at `top` or current CPU utilization and drop Pods onto an apparently idle node.

For instance, a node has `allocatable.cpu=4`, and running Pods total 3.5 CPU in requests. A new Pod requesting 1 CPU cannot schedule onto that node even if live CPU usage sits at 10%, because the scheduler honors committed capacity via requests.

This prevents uncontrolled scheduling overcommitment. Conversely, declaring requests far below actual consumption lets nodes become over-subscribed at runtime.

### 3.2 Effective Pod Requests

For typical Pods, CPU/memory requests are computed across containers:

- Sum requests of concurrently running application containers.
- Compare against the highest request among sequential regular init containers.
- Add Pod overhead if defined by RuntimeClass/cluster config.

The scheduler computes effective requests per the running Kubernetes version's rules. Restartable init containers/sidecars follow distinct summing rules; when sizing workloads with large sidecars or init containers, consult version-specific docs and `kubectl describe pod`.

Simply put, two app containers requesting 100m and 200m CPU sum to 300m for the app phase. An init container requesting 500m running sequentially causes effective Pod CPU request to be governed by the 500m init peak. Never sum blindly when Pods include restartable init sidecars.

### 3.3 CPU Limits: Throttling and Latency

CPU is a time-shared compressible resource. When a container hits its CPU limit, the runtime/cgroup caps how much CPU time it gets per quota period. Typical symptoms:

- Rising latency during peak traffic;
- Flat throughput despite increasing incoming requests;
- Spiking CPU throttling even while average CPU usage appears below the limit;
- Health-check failures or timeouts as the app stalls.

Overly tight CPU limits create a "self-DoS" on the application. Do not blindly delete all limits; balance load profiles, latency SLOs, throttling metrics, and node capacity to pick sensible requests/limits.

### 3.4 Memory Limits: OOM Kills and Restarts

Memory is incompressible, unlike CPU. When a cgroup crosses its memory limit, the kernel picks a process to OOM-kill. Consequences include:

- Container terminated with `OOMKilled`;
- Pod restarts per restart policy/controller;
- In-flight requests dropped or retried;
- Crash loops at boot if limits sit below startup memory peaks;
- Co-located containers in the Pod disrupted if memory budgets are poorly balanced.

Memory requests govern scheduling and node-pressure scoring; memory limits set the runtime ceiling. Setting request equal to limit achieves Guaranteed QoS (when all conditions are met), yet never prevents OOM if usage exceeds the limit.

### 3.5 Ephemeral Storage and Eviction

Kubelet monitors node ephemeral storage capacity and Pod/container consumption. Exceeding limits or triggering node disk/inode pressure can evict Pods. Unbounded logs, uncleaned temp files, build caches, or large `emptyDir` volumes are frequent culprits.

Distinguish:

- **PVC/PV:** durable storage with its own lifecycle.
- **Ephemeral storage:** temporary storage bound to node/container/Pod.
- **Memory-backed emptyDir:** consumes RAM rather than disk budget.

Configure `emptyDir.sizeLimit` and appropriate resource requests/limits, paired with log rotation, storage quotas, and node disk/inode alerts.

## 4. QoS Classes: Guaranteed, Burstable, and BestEffort

Kubernetes assigns each Pod a Quality of Service (QoS) class based on CPU and memory requests/limits. QoS influences Pod prioritization during node resource pressure, yet **is neither a security boundary nor an absolute availability guarantee**.

| QoS Class | General Condition | Characteristics |
| --- | --- | --- |
| Guaranteed | Every container in the Pod sets CPU and memory requests and limits, with request = limit for each | Explicit reserved capacity; generally evicted last under node pressure |
| Burstable | At least one CPU or memory request/limit set without meeting Guaranteed criteria | Baseline capacity declared; can burst up to limits |
| BestEffort | No container declares any CPU or memory request/limit | Zero reserved CPU/memory; first in line for eviction under node pressure |

Guaranteed requires **all containers** in the Pod, including init containers, to meet the equality rule. One sidecar missing a request or limit drops the Pod out of Guaranteed.

QoS is determined solely from **CPU and memory** requests/limits; adding `ephemeral-storage` alone does not promote a BestEffort Pod to Burstable or Guaranteed.

Guaranteed example:

```yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

Burstable example:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
```

BestEffort omits CPU and memory requests/limits entirely. Never intentionally leave critical workloads as BestEffort just to save quota; under node pressure, they face heightened eviction risk.

**Do not confuse:** QoS class has nothing to do with RBAC, network permissions, ServiceAccounts, or Pod Security. A Guaranteed Pod can still run privileged or hold an overly broad ServiceAccount if admission/RBAC allows it.

## 5. ResourceQuota: Namespace-Wide Total Budget

ResourceQuota caps aggregate resource consumption or object counts inside a namespace. It stops one team from spawning runaway workloads, claiming excessive CPU/memory, provisioning too many PVCs, or exhausting API objects on a shared cluster.

### 5.1 ResourceQuota Is Not a CPU Limiter

ResourceQuota **never throttles a container's CPU**. It checks cumulative namespace usage against hard caps when objects are created or modified across tracked resources.

Examples:

- `requests.cpu: "4"`: total namespace CPU requests cannot exceed 4 CPUs.
- `limits.memory: "8Gi"`: total namespace memory limits cannot exceed 8 GiB.
- `pods: "30"`: caps Pod count at 30.
- `requests.storage: "100Gi"`: total requested PVC storage.
- `persistentvolumeclaims: "20"`: caps PVC count.

Once a namespace exhausts its quota, new Pod/PVC creations fail at admission. Running Pods are never throttled simply because a quota was later lowered; quotas gate API admissions.

### 5.2 Example ResourceQuota for an Application Namespace

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-budget
  namespace: payments
spec:
  hard:
    requests.cpu: "4"
    requests.memory: "8Gi"
    limits.cpu: "8"
    limits.memory: "16Gi"
    requests.ephemeral-storage: "10Gi"
    limits.ephemeral-storage: "20Gi"
    requests.storage: "100Gi"
    persistentvolumeclaims: "20"
    pods: "40"
```

Tune these numbers to cluster capacity, team needs, node allocatable headroom, and storage policies. Never compute namespace quotas by summing total cluster node CPU/memory and handing 100% out across namespaces; reserve capacity for system workloads, DaemonSets, overhead, and burst headroom.

### 5.3 Common Quota Keys

| Category | Example ResourceQuota Key | Effect |
| --- | --- | --- |
| CPU requests | `requests.cpu` | Total CPU requests |
| CPU limits | `limits.cpu` | Total CPU limits |
| Memory requests | `requests.memory` | Total memory requests |
| Memory limits | `limits.memory` | Total memory limits |
| Ephemeral storage | `requests.ephemeral-storage`, `limits.ephemeral-storage` | Aggregate local ephemeral storage demand/caps |
| Persistent storage | `requests.storage` | Total requested PVC storage |
| PVC count | `persistentvolumeclaims` | Number of PVCs |
| Pod count | `pods` or `count/pods` | Number of Pods |
| Object counts | `count/secrets`, `count/configmaps`, `count/services`, ... | API object count caps per resource type |

Tracking CPU, memory, or ephemeral-storage requests/limits requires Pods to specify those values. If a Pod omits them without an appropriate LimitRange default, admission rejects the Pod because quota accounting cannot compute its contribution.

### 5.4 Quota Scope

ResourceQuota is **namespace-scoped**. One namespace cannot directly enforce a shared cap across multiple namespaces. To govern multi-team budgets, platform teams must:

- Provision separate quotas per namespace;
- Automate namespace onboarding to attach default ResourceQuotas and LimitRanges;
- Track aggregate cluster quotas against total node allocatable capacity;
- Enforce organizational governance or policy controllers for consistency.

ResourceQuota also supports `scopes`/`scopeSelector` to filter Pods by criteria like `BestEffort`, `NotBestEffort`, `Terminating`, `NotTerminating`, or `PriorityClass`. Verify exact scope names and availability per Kubernetes version.

### 5.5 Checking Quota Status

```bash
kubectl describe resourcequota team-budget -n payments
kubectl get resourcequota team-budget -n payments -o yaml
```

`status.hard` shows enforced caps; `status.used` shows accounted usage. Never inspect only the YAML manifest to assume remaining quota—cross-check live quota status, active workloads, and pending/rejected requests.

Lowering a quota below current usage does not automatically delete running Pods; subsequent creations/updates fail admission until usage drops below the new cap or the quota increases.

## 6. LimitRange: Defaults and Bounds per Container/Pod

LimitRange operates within a namespace to enforce min/max bounds, default requests/limits, and limit-to-request ratios. It prevents Pods from omitting resources or declaring absurdly small/large values.

### 6.1 Key Fields

| Field | Meaning |
| --- | --- |
| `min` | Minimum allowed value |
| `max` | Maximum allowed value |
| `default` | Default limit injected if container omits that limit |
| `defaultRequest` | Default request injected if container omits that request |
| `maxLimitRequestRatio` | Maximum permitted limit/request ratio per resource |
| `type: Container` | Applies individually to each container in a Pod |
| `type: Pod` | Applies to aggregate Pod resources where supported |
| `type: PersistentVolumeClaim` | Enforces min/max storage requests on PVCs |

### 6.2 Example LimitRange for Containers

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-budget
  namespace: payments
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "2"
        memory: "2Gi"
      defaultRequest:
        cpu: "100m"
        memory: "128Mi"
      default:
        cpu: "500m"
        memory: "512Mi"
      maxLimitRequestRatio:
        cpu: "5"
        memory: "4"
```

In this example:

- Containers omitting CPU request receive default request 100m.
- Containers omitting CPU limit receive default limit 500m.
- CPU requests under 50m or CPU limits above 2 are rejected.
- CPU limit/request cannot exceed ratio 5.
- Memory rules enforce identically.

### 6.3 Defaulting Can Silently Alter Workloads

When Pods omit resources, LimitRange injects defaults at admission time. Therefore:

- Inspect the persisted Pod on the API server or run server-side dry-run to see post-defaulting values.
- Do not review Deployment YAML alone, because defaulting triggers upon Pod creation.
- Configuring `default` without `defaultRequest` can cause requests to match limits when omitted; verify version docs and observed dry-run output.
- If injected default requests exceed remaining namespace quota, a Pod can be rejected even with zero resources declared in YAML.

LimitRange **never retroactively modifies running Pods** when rules change. Standardizing existing workloads requires controlled rollouts/recreation mindful of disruption.

### 6.4 Pod and PVC Constraints

LimitRange can define `type: Pod` for total Pod min/max bounds across supported resources, or `type: PersistentVolumeClaim` to bound PVC storage requests. Avoid confusing overlaps between `Container` and `Pod` rules; test admission with positive and negative examples pre-rollout.

Example bounding PVC storage:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: pvc-size-range
  namespace: analytics
spec:
  limits:
    - type: PersistentVolumeClaim
      min:
        storage: "1Gi"
      max:
        storage: "200Gi"
```

This LimitRange bounds PVC storage requests inside the namespace. It does not govern StorageClass, encryption, reclaim policy, snapshot retention, or data read permissions.

## 7. Interaction Between ResourceQuota and LimitRange

Both mechanisms commonly pair together:

- **LimitRange** defaults and validates individual containers/Pods/PVCs.
- **ResourceQuota** enforces aggregate namespace usage.

```mermaid
flowchart TD
    A["Pod CREATE request"] --> B["Admission / defaulting"]
    B --> C["LimitRange: default, min, max, ratio"]
    C --> D["ResourceQuota: aggregate namespace usage"]
    D --> E{"Other policies and admission pass?"}
    E -- "Yes" --> F["API persists Pod"]
    E -- "No" --> G["Request rejected"]
    F --> H["Scheduler uses requests"]
    H --> I["Runtime enforces limits"]
    I --> J["Metrics, OOM, throttling, eviction"]
```

This diagram illustrates conceptual relationships. Actual admission ordering varies by API server plugins and webhooks; never use it to assume webhooks always run after quota. Verify actual outcomes via real requests or server-side dry-run.

### Common Rejection Scenarios

| Pod Manifest | LimitRange | ResourceQuota | Likely Outcome |
| --- | --- | --- | --- |
| Omits resources | Has `defaultRequest`/`default` | Tracks CPU/memory | Defaults injected; quota validates post-defaulting values |
| Omits resources | No defaults | Quota requires `requests.cpu` | Admission rejects for missing request |
| Request below `min` | Has `min` | Quota available | LimitRange rejects |
| Limit above `max` | Has `max` | Quota available | LimitRange rejects |
| Limit/request exceeds ratio | Has `maxLimitRequestRatio` | Quota available | LimitRange rejects |
| Valid per-Pod values | Within min/max | Namespace quota exhausted | ResourceQuota rejects |
| PVC storage exceeds `max` | LimitRange PVC `max` | Quota available | LimitRange rejects |
| Valid PVC storage | LimitRange permits | `requests.storage` quota exhausted | ResourceQuota rejects |

**Handling principle:** identify the exact admission reason before editing YAML. Never inflate quotas or relax LimitRange just to squeeze a misconfigured Pod through.

## 8. Designing Application Resource Budgets

### 8.1 Measure First, Declare Second

Never pick requests/limits by guesswork. Gather:

- CPU usage and throttling over time, including startup and peak load;
- Memory working set, RSS, heap/native usage, and startup peaks;
- Ephemeral storage across writable layers, logs, caches, temp, and `emptyDir`;
- Replica counts, autoscaling min/max, init containers, and sidecars;
- Node allocatable capacity after subtracting system/kubelet reservations;
- Latency/throughput SLOs and app resilience to OOM/restarts.

Too-low requests overpack nodes; too-high requests hurt bin-packing and leave Pods Pending. Too-low CPU limits throttle apps; too-low memory limits OOM-kill them; missing limits let a runaway workload monopolize node capacity unless other boundaries stop it.

### 8.2 Distinguishing Requests, Limits, and Autoscaling

- CPU-based HPA normally computes utilization percentage against **CPU request**. Missing proper CPU requests breaks utilization scaling.
- VPA can recommend or adjust requests and limits depending on mode; evaluate eviction/restart impacts and controller privileges.
- Cluster Autoscaler watches Pending Pods and node capacity/requests; it cannot fix CPU throttling or memory leaks on its own.
- ResourceQuota can block HPA from adding replicas once aggregate requests hit the cap; leave headroom.

### 8.3 Balancing Quotas with Autoscaling

Suppose a Deployment requests 250m CPU per Pod with HPA max 10 replicas. Maximum main-container demand is ~2.5 CPUs before counting sidecars/init overhead or sibling workloads. If namespace quota has only 2 CPUs left, HPA fails to scale right during peak load.

Size quotas accounting for:

1. Baseline replicas;
2. Peak HPA replicas;
3. Sidecars and init containers;
4. System workloads inside the namespace;
5. Rollout surge and operational headroom;
6. Underlying node capacity and cloud limits.

### 8.4 Sample Deployment with Resource Budget

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: payments
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/payments/api@sha256:<approved-digest>
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: "250m"
              memory: "256Mi"
              ephemeral-storage: "128Mi"
            limits:
              cpu: "1"
              memory: "512Mi"
              ephemeral-storage: "512Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

This is a composite example, not universal sizing for every API. `readOnlyRootFilesystem` often requires adding `emptyDir` for `/tmp` or caches; when adding volumes, budget their capacity under ephemeral storage or memory accordingly.

## 9. Security and Stability: Common Misconfigurations

| Error | Consequence | Detection / Fix |
| --- | --- | --- |
| Missing requests | Blind scheduling; quota rejections; node overcommitment | LimitRange defaults + explicit sizing |
| Limit only, no request | Request defaults to limit, skewing scheduling | Declare both requests and limits explicitly |
| Memory limit too low | `OOMKilled`, crash loops, dropped requests | Measure startup/peak, adjust limits/requests, profile memory |
| CPU limit too low | Throttling, latency spikes, timeouts | Check throttling metrics and SLOs, tune CPU budget |
| CPU request too high | Pods Pending despite low node CPU utilization | Compare requests with allocatable capacity and quotas |
| Missing ephemeral limit | Logs/caches/temp fill node disk | Cap usage, rotate logs, set `emptyDir.sizeLimit`, alert on disk |
| Unsuitable LimitRange defaults | Pods unexpectedly assigned oversized/undersized defaults | Dry-run and inspect persisted Pods |
| Quota too tight | HPA/rollouts fail to add replicas | Account for peak/surge/headroom and monitor `status.used` |
| Quota too broad | One namespace starves the cluster | Allocate per team, alert on usage, review periodically |
| Quota lowered below usage | New workload creation fails | Check `status.used`, prune/adjust deliberately |
| Limiting only CPU/memory | Storage/PVC requests or API object counts grow unchecked | Add storage/PVC/Pod quotas and lifecycle rules |
| Treating QoS Guaranteed as OOM-proof | Limits can still be breached; nodes can still fail | Monitor OOM/evictions and size capacity accurately |

### QoS Impact Under Node Pressure

When a node runs low on memory or ephemeral storage, kubelet evicts Pods weighing factors like Priority, whether containers exceed requests, and usage relative to requests. QoS class helps classify/rank candidates during pressure, **not as a rigid absolute eviction order in all cases**.

Even Guaranteed Pods can suffer if nodes/system daemons exhaust resources or hardware fails; Burstable Pods face eviction based on usage/priority; BestEffort Pods face highest eviction risk under pressure. Always inspect eviction events and node conditions instead of guessing from QoS labels.

## 10. Lab — Requests, Limits, LimitRange, and ResourceQuota in a Dedicated Namespace

This lab uses namespace **`resource-budget-lab`**, image **`busybox:1.36.1`**, short-lived sleeping Pods, and zero real data. Objectives:

1. Observe LimitRange injecting default requests/limits when a Pod omits them.
2. Create a valid Pod within quota.
3. Submit a Pod exceeding aggregate requests to prove ResourceQuota rejects it.
4. Submit a Pod exceeding the CPU limit/request ratio to prove LimitRange rejects it.

**Prerequisites:** test cluster, `kubectl`, permission to create/delete your own namespace, active LimitRange/ResourceQuota admission, and permission to pull the image from an approved registry. Never run in a production namespace. If the namespace already exists, verify ownership and stop if it belongs to someone else.

### 10.1 Create Namespace

```bash
set -euo pipefail

if kubectl get namespace resource-budget-lab >/dev/null 2>&1; then
  printf '%s\n' 'STOP: namespace resource-budget-lab already exists; verify ownership and choose another lab name' >&2
  exit 1
fi

kubectl create namespace resource-budget-lab
kubectl label namespace resource-budget-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted

NS=resource-budget-lab
```

If the namespace already exists, do not overwrite labels or delete resources. Pick another organization-approved lab namespace name.

### 10.2 Create LimitRange

Save locally as **`limitrange.yaml`** in your lab directory:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: container-budget
spec:
  limits:
    - type: Container
      min:
        cpu: "50m"
        memory: "32Mi"
      max:
        cpu: "500m"
        memory: "256Mi"
      defaultRequest:
        cpu: "100m"
        memory: "64Mi"
      default:
        cpu: "200m"
        memory: "128Mi"
      maxLimitRequestRatio:
        cpu: "4"
        memory: "2"
```

Apply and inspect:

```bash
kubectl apply -n "$NS" -f limitrange.yaml
kubectl describe limitrange container-budget -n "$NS"
```

### 10.3 Create ResourceQuota

Save **`resourcequota.yaml`**:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: workload-budget
spec:
  hard:
    requests.cpu: "500m"
    limits.cpu: "1"
    requests.memory: "256Mi"
    limits.memory: "512Mi"
    pods: "4"
```

```bash
kubectl apply -n "$NS" -f resourcequota.yaml
kubectl describe resourcequota workload-budget -n "$NS"
```

The lab namespace caps aggregate CPU requests at 500m, memory requests at 256Mi, CPU limits at 1, memory limits at 512Mi, and max 4 Pods. These are toy examples, not production recommendations.

### 10.4 Verify LimitRange Defaulting via Server-Side Dry-Run

Save **`pod-defaults.yaml`**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: defaults-preview
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Run:

```bash
kubectl create --dry-run=server -n "$NS" \
  -f pod-defaults.yaml -o yaml
```

**Expected:** output shows admission defaulting injected `resources.requests.cpu=100m`, `requests.memory=64Mi`, `limits.cpu=200m`, `limits.memory=128Mi` on the container. Because this is server-side dry-run, no Pod is persisted or launched. If values are missing, inspect namespace, LimitRange, and admission—never assume defaulting works just because exit code is 0.

### 10.5 Create a Valid Pod Within Quota

Save **`pod-allowed.yaml`**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: budget-ok
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "200m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Create the Pod and inspect quota:

```bash
kubectl create -n "$NS" -f pod-allowed.yaml
kubectl get pod budget-ok -n "$NS" -o wide
kubectl describe resourcequota workload-budget -n "$NS"
```

**Expected:** Pod admitted by API and requests accounted in quota. The Pod might stay Pending if the cluster lacks eligible nodes or image pull fails; that does not mean quota rejected it. This lab tests admission/quota, not app serving.

### 10.6 Wait for Quota Controller to Update Usage

`ResourceQuota` status updates asynchronously via controller. Before negative testing, verify quota recorded the Pod's CPU request:

```bash
USED_CPU=""
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  USED_CPU="$(kubectl get resourcequota workload-budget -n "$NS" \
    -o jsonpath='{.status.used.requests\.cpu}')"
  if [ "$USED_CPU" = "100m" ]; then
    break
  fi
  sleep 2
done

if [ "$USED_CPU" != "100m" ]; then
  printf '%s\n' 'INCONCLUSIVE: quota usage did not reach expected value' >&2
  kubectl describe resourcequota workload-budget -n "$NS" >&2
  exit 1
fi
printf 'PASS: quota controller accounts requests.cpu=%s\n' "$USED_CPU"
```

If another admission controller interfered or the namespace wasn't clean, usage may differ. Inspect full `status.used`, `hard`, Pod, and ResourceQuota; **do not proceed to negative tests on assumptions**.

### 10.7 Negative Test — Exceeding Aggregate Namespace Requests

Save **`pod-overquota.yaml`**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: budget-overquota
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 600"]
      resources:
        requests:
          cpu: "450m"
          memory: "200Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

The first Pod already reserved 100m CPU and 64Mi memory requests. This second Pod pushes totals to 550m CPU and 264Mi memory, breaching hard quotas even though its standalone values pass LimitRange min/max and ratios.

```bash
if kubectl create -n "$NS" -f pod-overquota.yaml > quota-denial.txt 2>&1; then
  printf '%s\n' 'FAIL: over-quota Pod was admitted' >&2
  kubectl delete pod budget-overquota -n "$NS" --ignore-not-found
  exit 1
elif grep -q 'exceeded quota' quota-denial.txt; then
  printf '%s\n' 'PASS: ResourceQuota rejected the aggregate request'
else
  printf '%s\n' 'INCONCLUSIVE: failure was not attributed to ResourceQuota' >&2
  cat quota-denial.txt >&2
  exit 1
fi
```

**Expected:** API rejects citing `exceeded quota`. Failures caused by PSA, image policy, YAML syntax, RBAC, or API server connectivity are not ResourceQuota PASSes. If the second Pod somehow persisted, delete only that lab Pod and inspect usage/quota/controller—never raise quota to make a negative test pass.

### 10.8 Negative Test — Exceeding LimitRange `maxLimitRequestRatio`

Save **`pod-ratio-denied.yaml`**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: ratio-denied
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 30"]
      resources:
        requests:
          cpu: "100m"
          memory: "64Mi"
        limits:
          cpu: "500m"
          memory: "128Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

CPU limit/request ratio is `500m / 100m = 5`, breaching the LimitRange max CPU ratio of `4`. Aggregate usage would still fit within hard quota, isolating LimitRange as the expected rejector:

```bash
if kubectl create -n "$NS" -f pod-ratio-denied.yaml > ratio-denial.txt 2>&1; then
  printf '%s\n' 'FAIL: ratio-violating Pod was admitted' >&2
  kubectl delete pod ratio-denied -n "$NS" --ignore-not-found
  exit 1
elif grep -Eiq 'maximum.*cpu|cpu.*maximum|limit.*request.*ratio' ratio-denial.txt; then
  printf '%s\n' 'PASS: LimitRange rejected the CPU limit/request ratio'
else
  printf '%s\n' 'INCONCLUSIVE: failure was not attributed to LimitRange' >&2
  cat ratio-denial.txt >&2
  exit 1
fi
```

Exact error phrasing varies by Kubernetes version. If another policy rejected it, read the literal reason and record `INCONCLUSIVE`—never credit LimitRange solely from a non-zero exit code.

### 10.9 Clean Up Only the Lab Namespace

```bash
kubectl delete pod budget-ok budget-overquota ratio-denied \
  -n "$NS" --ignore-not-found
kubectl delete namespace resource-budget-lab
```

Run the final delete only if you created the namespace and confirmed it holds no other teams' resources. Substitute your actual lab namespace name if changed. Never run `kubectl delete pods -A`, `kubectl delete pvc -A`, or delete shared namespaces during lab cleanup.

### 10.10 Results Table to Record

| Test Case | Expected | Evidence |
| --- | --- | --- |
| Pod omitting resources, server-side dry-run | Default request/limit injected | Post-admission YAML output |
| Pod `budget-ok` | ALLOW | API create succeeded; quota `status.used` incremented |
| Pod `budget-overquota` | DENY | Error cites `exceeded quota`; pre-test usage verified |
| Pod `ratio-denied` | DENY | Error explicitly cites CPU max/limit-request ratio |
| Cleanup | Lab namespace removed | `kubectl get namespace` returns `NotFound` post-cleanup |

This lab does not test CPU throttling, OOM kills, node eviction, or application performance; those require approved load-test environments and runtime telemetry.

## 11. Operational Observability and Diagnostics

### 11.1 Quick Inspection Commands

```bash
kubectl get pods -n payments
kubectl describe pod <pod-name> -n payments
kubectl top pod -n payments
kubectl top node
kubectl describe resourcequota -n payments
kubectl describe limitrange -n payments
```

`kubectl top` relies on Metrics Server or a compatible metrics pipeline and shows near-current usage; it does not replace profiling, historical trend monitoring, or cgroup telemetry. To diagnose Pending/OOM/Eviction, inspect Pod conditions, container statuses, events, node conditions, and logs.

### 11.2 Signals to Monitor

| Signal | May Indicate | Action |
| --- | --- | --- |
| `Pending` + `Insufficient cpu` | Requests exceed capacity on eligible nodes | Check requests, affinity, taints, node allocatable, and quotas |
| `Pending` + `Insufficient memory` | Memory requests cannot be satisfied | Check sizing, node pool capacity, autoscaler, and quotas |
| `OOMKilled` | Container breached memory cgroup limit or node/kernel OOM | Inspect memory peaks, limits, heap/native memory, restart patterns |
| Rising CPU throttling | Tight CPU limit or traffic bursts | Correlate with latency/throughput; tune limits/requests |
| `Evicted` / `DiskPressure` | Node low on ephemeral storage or disk/inodes | Check logs, writable layers, `emptyDir`, node disk, cleanup |
| ResourceQuota admission error | Aggregate namespace usage breached hard quota | Inspect `status.used`, `hard`, new Pods/PVCs, and HPA/rollouts |
| LimitRange validation error | Container/Pod/PVC failed min/max/ratio | Check LimitRange, post-defaulted Pod, and resource quantities |
| HPA stalls scaling replicas | Blocked by quota, metrics, or scheduling | Check HPA conditions, events, quotas, and node capacity |

### 11.3 Distinguishing Error Layers

| Error Message | First Place to Investigate |
| --- | --- |
| `exceeded quota` | ResourceQuota and `status.used`/`status.hard` |
| `must be less than or equal to` or min/max errors | LimitRange / admission policy |
| `Insufficient cpu/memory` | Scheduler, node allocatable, Pod requests |
| `OOMKilled` | Runtime/cgroup, memory limit, memory profile |
| `Evicted` citing `ephemeral-storage` | Kubelet, disk usage, logs, `emptyDir` |
| Pod created yet not running | Image pull, scheduling, volumes, runtime, and events |

Never blindly raise limits just because a Pod restarts; OOM can stem from a memory leak or traffic spike. Never blindly raise quotas just because HPA lacks replicas; requests may be over-provisioned, node pools undersized, or metrics pipelines broken.

## 12. Process for Designing and Updating Resource Budgets

1. **Measure baseline:** normal load, peaks, startup, sidecars/init containers, and ephemeral storage.
2. **Define SLOs:** latency, throughput, availability, and restart recovery time.
3. **Pick requests:** based on usage profile and scheduler packing, leaving sensible headroom.
4. **Pick limits:** CPU per tolerable burst/throttling latency; memory per peak/working set; ephemeral per logs/caches/temp.
5. **Check QoS:** confirm whether the workload needs Guaranteed or Burstable—never assign QoS arbitrarily.
6. **Configure LimitRange:** workload-appropriate defaults and min/max/ratios avoiding false rejections.
7. **Configure ResourceQuota:** account for replicas, HPA max, rollout surge, sidecars, PVCs, and system overhead.
8. **Test admission:** positive and negative tests in staging/lab namespaces.
9. **Roll out gradually:** monitor Pending, OOM, throttling, evictions, quota usage, and SLOs.
10. **Review periodically:** revisit as traffic, runtime versions, node types, autoscaling, and architecture evolve.

### Exceptions and Emergency Changes

When a workload must exceed quota or LimitRange:

- Require an owner, business justification, expiration date, and capacity analysis;
- Assess impact on other teams, node/system reserves, and autoscaling;
- Apply quota/LimitRange updates via GitOps/change management;
- Record before/after state and run regression tests;
- Set expiration/revocation criteria for temporary exceptions.

Never grant application teams broad edit rights on ResourceQuota/LimitRange so they can raise their own budgets without capacity oversight.

## 13. Pre-Release Pod Checklist

- [ ] Every container specifies CPU/memory requests backed by measurements or realistic benchmarks.
- [ ] CPU/memory limits align with app behavior and SLOs; throttling and OOM tradeoffs understood.
- [ ] Ephemeral storage requests/limits match logs, caches, temp files, and disk-backed `emptyDir`.
- [ ] Sidecars and init containers factored into effective Pod requests and quotas.
- [ ] QoS class verified; Guaranteed never mistaken for absolute immunity to OOM/eviction.
- [ ] LimitRange `default`/`defaultRequest` do not inject unexpected resource values.
- [ ] Min/max/`maxLimitRequestRatio` tested with both valid and invalid examples.
- [ ] ResourceQuota covers CPU/memory requests/limits, ephemeral storage, PVC/storage, and object counts.
- [ ] Quota retains headroom for HPA max replicas, rollout surges, and system workloads.
- [ ] HPA/VPA/autoscalers do not conflict with quotas or resource policies.
- [ ] Rejected Pods record clear root causes (quota, LimitRange, PSA, webhook, RBAC, or schema).
- [ ] Alerts active for `OOMKilled`, CPU throttling, Pending, evictions, `DiskPressure`, and quota saturation.
- [ ] Exceptions carry owner, expiration, justification, and return-to-baseline plan.
- [ ] Labs/tests ran strictly in authorized namespaces and cleaned up without touching other workloads.

## 14. Common Misconceptions

| Claim | Accurate Understanding |
| --- | --- |
| "Request is the maximum CPU/memory allowed." | Request drives scheduling; limit sets the runtime ceiling. |
| "Exceeding CPU request kills the container." | CPU can burst above request unless capped by limits/other rules; hitting CPU limit causes throttling. |
| "Memory limit behaves like CPU limit." | Exceeding memory limits triggers OOM kill, not throttling. |
| "ResourceQuota throttles CPU across the namespace." | Quota caps aggregate admissions/usage; it is not a runtime CPU limiter. |
| "LimitRange automatically updates existing Pods." | LimitRange defaulting/validation runs at admission; running Pods stay unchanged. |
| "If quota tracks `requests.cpu`, Pods omitting requests default to 0." | Without a suitable LimitRange default, admission may reject Pods for missing requests. |
| "Guaranteed QoS means OOM is impossible." | Limits can still be hit, and nodes/systems can still face failure/pressure. |
| "Ephemeral storage is a PVC." | It is node-local temporary storage; PVCs/PVs have separate lifecycles. |
| "`kubectl top` shows peak historical metrics." | Metrics Server typically reports near-current snapshots; use historical monitoring/profiling. |
| "Plenty of quota means Pods will definitely schedule." | Node selectors, taints, topology, allocatable space, and capacity can still leave Pods Pending. |

## 15. Self-Check Questions

1. How do requests and limits differ between scheduling and runtime?
2. Why can a container without a CPU limit consume more than its CPU request?
3. How do CPU throttling and `OOMKilled` differ?
4. How many cores is `100m` CPU? How does `1Gi` differ from `1G`?
5. With two app containers and one regular init container, how is the Pod's effective request calculated?
6. What are the requirements for `Guaranteed` QoS? Does a sidecar missing a limit affect it?
7. What does ResourceQuota `requests.cpu` govern? Does it directly throttle runtime CPU?
8. Once a namespace hits its quota, what happens to running Pods versus new Pod creation requests?
9. How do `defaultRequest` and `default` differ in LimitRange?
10. Which misconfiguration does `maxLimitRequestRatio` prevent?
11. Why should ResourceQuota and LimitRange be paired together?
12. Why might HPA fail to scale out replicas even when the app needs capacity?
13. How does a Pod `Pending` for `Insufficient cpu` differ from a Pod rejected for `exceeded quota`?
14. If a Pod gets `OOMKilled` while namespace quota has plenty of headroom, which layers need investigation?
15. Why must negative tests in the lab verify the exact ResourceQuota/LimitRange error message rather than relying on any non-zero exit code?

## References

- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, CPU, memory, ephemeral storage, and Pod resource accounting.
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/): namespace quotas, quota scopes, and usage tracking.
- [Kubernetes — Limit Ranges](https://kubernetes.io/docs/concepts/policy/limit-range/): min/max, defaults, and limit/request ratios.
- [Kubernetes — Pod Quality of Service Classes](https://kubernetes.io/docs/concepts/workloads/pods/pod-qos/): Guaranteed, Burstable, and BestEffort.
- [Kubernetes — Assign Memory Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/): memory request/limit examples and OOM behavior.
- [Kubernetes — Assign CPU Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-cpu-resource/): CPU request/limit examples and throttling.
- [Kubernetes — Configure a Pod to Use a PersistentVolume for Storage](https://kubernetes.io/docs/tasks/configure-pod-container/configure-persistent-volume-storage/): distinguishing persistent storage from Pod ephemeral resources.

**Key Takeaway:** Requests inform scheduler placement; limits enforce runtime ceilings; ResourceQuota protects aggregate namespace budgets; LimitRange enforces per-object defaults and bounds. All four must be configured intentionally, verified at admission and runtime with real telemetry, and sized with headroom for autoscaling and system overhead. A configuration is sound only when workloads receive enough capacity to meet SLOs without being able to exhaust shared cluster resources.
