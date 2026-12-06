# Impact of Requests, Volumes, and Topology Constraints on Pod Scheduling

## 1. Real-World Problem: Pending Pods Are Not Always Out of CPU

An application is deployed via a Deployment with three replicas. Dashboards show plenty of spare CPU and RAM in the cluster, yet one Pod stays `Pending` with `0/3 nodes are available`. Operations tries adding more nodes, yet the Pod still fails to place. The culprit may be a PVC tied to a specific availability zone while the Pod requires a different zone via `nodeAffinity`; or anti-affinity/topology spread constraints leave zero eligible nodes.

**The Kubernetes scheduler does not merely hunt for a node with "spare resources."** It must find a node satisfying **all mandatory conditions** across resources, node health, taints, labels, volumes, and relative placement against other Pods. Only then does it rank eligible nodes.

This lesson belongs to the **Pod Scheduling** chapter of **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, where learners practice orchestrating Pods, Deployments, Services, networking, storage, RBAC, and autoscaling under desired-state principles while monitoring and troubleshooting workloads safely.

After this lesson, you will be able to:

1. Describe the scheduler's node filtering, scoring, and Pod binding steps.
2. Distinguish `requests` from `limits` and actual runtime usage; read `Node Allocatable` alongside total allocated requests.
3. Explain how PVCs/PVs, StorageClass, CSI topology, `WaitForFirstConsumer`, access modes, and volume attach limits govern where Pods can run.
4. Distinguish `nodeSelector`, node affinity, taints/tolerations, pod affinity/anti-affinity, and `topologySpreadConstraints`.
5. Analyze an unschedulable Pod caused by the **intersection** of multiple constraints rather than debugging each mechanism in isolation.
6. Use `kubectl describe pod`, Node conditions, Events, and PVC status to pinpoint `FailedScheduling` root causes.
7. Practice on a lab cluster with one schedulable Pod, one Pod blocked by a nonexistent label, and a conditional topology spread example.
8. Plan changes to requests, storage, and topology without risking data loss or reducing production availability.

> **Lab Scope:** Never intentionally exhaust node CPU/RAM, never taint/cordon/drain real nodes, and never alter labels on shared nodes. All write actions stay inside a verified lab namespace. PVC examples requiring a real StorageClass are strictly **optional**.

## 2. How Does the Scheduler Pick a Node?

A Pod created with an empty `spec.nodeName` waits for the scheduler unless handled by another mechanism. To bind a Pod to a node, the scheduler evaluates a set of constraints; conceptually:

```mermaid
flowchart TD
    A["New Pod: spec.nodeName is empty"] --> B["Read node, Pod, PV/PVC, and policy snapshot"]
    B --> C{"Filter: does node meet all mandatory constraints?"}
    C -->|No eligible node| D["Pod Pending / PodScheduled=False"]
    D --> E["FailedScheduling Event; wait for changes and retry"]
    E --> B
    C -->|One or more eligible nodes| F["Score: rank eligible nodes"]
    F --> G["Select node and bind"]
    G --> H["Kubelet prepares Pod, volumes, and images"]
    H --> I["Container runs; probes determine Ready"]
```

This is a logical model rather than a single synchronous check. The scheduler runs multiple framework plugins and updates state asynchronously; with PVCs, simulated volume binding/provisioning also involves dedicated reservation and synchronization steps.

### 2.1. Hard Constraints vs. Soft Preferences

| Decision Class | Examples | When Unmet |
| --- | --- | --- |
| **Hard (mandatory)** | Node request headroom, `nodeSelector`, required node affinity, PV node affinity, untolerated `NoSchedule` taint, required pod anti-affinity, topology spread `DoNotSchedule` | Node eliminated during Filter; if none remain, Pod stays `Pending` |
| **Soft (preference)** | Preferred node affinity, preferred pod anti-affinity, topology spread `ScheduleAnyway` | Can still schedule onto a non-optimal node if hard constraints allow |
| **Post-scheduling conditions** | Image pull, actual volume attach/mount, container startup, readiness probes | Pod may already have `spec.nodeName` yet remain non-`Running` or non-`Ready` |

**Never equate `Pending` with a scheduler failure in every case.** A Pod already bound to a node can stay in phase `Pending` while waiting on image pulls, sandbox creation, or volume mounts. Always check `PodScheduled` and `spec.nodeName` first.

### 2.2. How Do Requests, Volumes, and Topology Intersect?

Consider a three-node cluster:

| Node | Zone | Remaining Allocatable CPU by Requests | Usable PVC | Workload Label |
| --- | --- | ---: | --- | --- |
| `worker-a` | `zone-a` | 1.0 CPU | PVC in `zone-a` | `tier=batch` |
| `worker-b` | `zone-b` | 2.0 CPU | PVC in `zone-b` | `tier=web` |
| `worker-c` | `zone-b` | 0.5 CPU | PVC in `zone-b` | `tier=batch` |

A Pod requests **0.8 CPU**, uses a PVC bound in `zone-a`, and specifies `nodeSelector: tier=web`:

- `worker-a` has enough CPU and matches the PVC's zone, **but lacks `tier=web`**.
- `worker-b` has enough CPU and `tier=web`, **but is outside the PVC's zone**.
- `worker-c` lacks CPU and is in the wrong zone.
- Result: **zero eligible nodes**, even though cluster-wide free CPU looks ample.

This is an empty intersection of constraints, not "the scheduler didn't try long enough." Resolving it requires changing **at least one assumption**: provisioning the volume in the right topology, revising labels/affinity per policy, changing storage architecture, or using a pool with both capacity and volume accessibility.

## 3. Requests Govern Resource Eligibility

### 3.1. The Scheduler Uses `requests`, Not Live CPU/RAM Usage

In a Pod template, each container can specify:

```yaml
resources:
  requests:
    cpu: "250m"
    memory: "256Mi"
    ephemeral-storage: "128Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
    ephemeral-storage: "512Mi"
```

- `requests.cpu: 250m` reserves **0.25 CPU** in scheduling math.
- `requests.memory: 256Mi` budgets 256 mebibytes.
- `requests.ephemeral-storage: 128Mi` adds local ephemeral storage budgeting where supported.
- `limits` enforce runtime caps per resource mechanism; they are **not** a drop-in replacement for requests during Filter.

If a 4-vCPU node already hosts Pods totaling `requests.cpu=3.9`, a new Pod requesting `250m` **cannot schedule onto that node**, even if `kubectl top node` reports minimal live CPU usage.

**Do not use `kubectl top` to argue the scheduler is "wrong."** `kubectl top` reflects recent observed usage; the scheduler uses registered request commitments against Node Allocatable per scheduler rules.

### 3.2. Node Capacity Differs From Node Allocatable

Node `status.capacity` is total hardware reported by the node, while `status.allocatable` is what Kubernetes makes available to Pods after system reservations and related thresholds.

```text
Node Capacity
  - kube/system reservations
  - node-configured reservations
  - eviction/allocatable thresholds
≈ Node Allocatable available to Pods
```

Do not assume a rigid subtraction formula across all clusters since configurations vary; read **actual `Node Allocatable`** from the API.

For example, a node has `allocatable.cpu: 3900m`, existing Pod requests total `3700m`, leaving only **200m** available. A Pod requesting 300m fails with `Insufficient cpu` even when dashboards show under 10% live CPU utilization.

### 3.3. Total Requests in Multi-Container Pods

For a Pod with two app containers:

```yaml
containers:
  - name: web
    image: nginx:stable-alpine
    resources:
      requests:
        cpu: "200m"
        memory: "128Mi"
  - name: proxy
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    resources:
      requests:
        cpu: "100m"
        memory: "64Mi"
```

Total app container requests here equal **300m CPU and 192Mi RAM**.

**Init containers make calculation subtler:** regular init containers run sequentially, so the scheduler takes the **peak init phase request** alongside app container totals rather than summing all sequential init containers as if they ran simultaneously. Native sidecars declared in `initContainers` with `restartPolicy: Always` keep running alongside app containers, so their overlap must be summed. Pod overhead or pod-level resource fields may also apply depending on cluster version/configuration.

Therefore, never compute effective Pod requests by blindly summing every `spec.initContainers[]` and `spec.containers[]` entry. Inspect the Pod spec, Node `Allocated resources`, and your cluster version's rules.

### 3.4. Omitting Requests Can Cause Overcommit

Containers omitting CPU/memory requests typically contribute little or zero to scheduler reservations, **unless admission/defaulting injects defaults**.

**Important nuance:** if only `limits.cpu` or `limits.memory` is specified without a matching request and no other default overrides it, Kubernetes may default the request to equal the limit at admission. Never conclude "no `requests` field in my YAML means effective request is 0"; always inspect the **post-admission Pod object**.

Requests set too low pack too many Pods onto a node, risking contention, OOM kills, and evictions. Requests set too high leave Pods `Pending` and waste reserved capacity. Size requests from real load distributions and measurements rather than blindly using peak spikes.

### 3.5. Extended Resources, GPUs, and Other Limits

For GPUs or device-plugin hardware, the scheduler checks **extended resources** like `nvidia.com/gpu` against node availability. A Pod requesting 1 GPU cannot run on CPU-only nodes regardless of spare CPU/RAM.

Beyond CPU, RAM, and ephemeral-storage, other hard limits include:

- Maximum Pod count per node (the `pods` resource in Node status).
- Host ports or related node network restrictions.
- Namespace `ResourceQuota`/`LimitRange`: usually reject at admission **before** the scheduler sees the Pod.
- Integer/device-specific extended resources.
- Specialized workload topology and driver/device requirements.

Never assume every `FailedScheduling` is CPU or memory when the Pod also requests GPUs, host ports, or node-pinned volumes.

## 4. PersistentVolumes and PVCs Can Constrain Pod Placement

A Pod referencing a PVC:

```yaml
spec:
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: orders-data
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
```

This is a Pod spec snippet, not a full manifest. The scheduler does not merely check that the claim name exists; it evaluates binding and volume constraints.

### 4.1. PVC, PV, StorageClass, and CSI

| Component | Scheduling-Related Responsibility |
| --- | --- |
| **PVC** | Requests capacity, access mode, and StorageClass; Pod demands that claim |
| **PV** | Represents the volume with capacity, access mode, topology, and optional `nodeAffinity` |
| **StorageClass** | Defines provisioner, parameters, reclaim policy, and `volumeBindingMode` |
| **CSI driver/provisioner** | Provisions volumes in supported topologies, advertises topology, handles attach/mount |
| **Scheduler** | Validates volume binding/topology compatibility and coordinates scheduling steps |
| **Kubelet/CSI node plugin** | After Pod binding, performs mount/volume setup on the node |

**`PVC.status.phase: Bound` does not prove the Pod can run on any node.** A bound PV may have `nodeAffinity` pinning it to a zone/hostname, or access-mode/attach constraints preventing use on other nodes.

### 4.2. PV Node Affinity and Zones

A PV can declare node affinity (illustrative only, **not a complete PV manifest to apply**):

```yaml
spec:
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
```

Once a Pod's PVC binds to this PV, the Pod should schedule only onto nodes matching the PV's supported topology. If the Pod's own node affinity requires `zone-b`, the scheduler reports `volume node affinity conflict`.

A cloud block volume in one AZ normally cannot attach to a node in another AZ. Editing `nodeSelector` to push a Pod into a new AZ **does not migrate volume data**. You need snapshots, replication, data migration, or proper storage topology per runbook.

### 4.3. `Immediate` vs. `WaitForFirstConsumer`

`StorageClass.volumeBindingMode` governs when a PVC binds or provisions.

| Mode | When Binding/Provisioning Happens | Impact |
| --- | --- | --- |
| `Immediate` | Binding/provisioning begins immediately upon PVC creation, before knowing the consumer Pod's node | Volume may provision in a topology incompatible with the Pod's other constraints |
| `WaitForFirstConsumer` | Waits until a Pod uses the claim and the scheduler evaluates both Pod and storage constraints | Allows selecting an eligible zone/node before provisioning/binding in supported scenarios |

`WaitForFirstConsumer` is especially valuable for topology-bound storage like local PVs or zonal volumes. It **does not guarantee** provisioning will succeed if storage capacity is exhausted, the driver lacks support, or all nodes fail other constraints.

**Two critical caveats:**

1. With a `WaitForFirstConsumer` PVC, staying `Pending` **before a consumer Pod is scheduled** can be completely normal; do not jump to assuming storage is broken.
2. Manually setting `spec.nodeName` on a Pod **bypasses the scheduler**, breaking `WaitForFirstConsumer` coordination and leaving the PVC `Pending`. If you must target a specific node, use `nodeSelector` or node affinity so the scheduler still runs.

```mermaid
flowchart LR
    Pod["Pod with CPU/RAM, affinity, PVC"] --> Sch["Scheduler evaluates node and volume"]
    PVC["Unbound PVC, WFFC StorageClass"] --> Sch
    SC["CSI topology and StorageClass"] --> Sch
    Sch --> Decision{"Eligible node?"}
    Decision -->|No| Pending["Pod Pending, check FailedScheduling"]
    Decision -->|Yes| Bind["Select node / coordinate binding or provisioning"]
    Bind --> Vol["PV/PVC Bound and CSI attach/mount"]
    Vol --> Run["Kubelet starts Pod"]
```

### 4.4. Access Modes and Attach Limits

- `ReadWriteOnce` (**RWO**) generally means the volume can mount read-write on **one node at a time**; it **does not** limit usage to only one Pod on that same node.
- `ReadWriteOncePod` (**RWOP**) enforces access by **a single Pod** where supported by the cluster/CSI driver.
- `ReadWriteMany` (**RWX**) permits read-write mounts across multiple nodes **if the storage backend and driver support it**.
- CSI drivers or cloud providers may cap **max attached volumes per node**. Pods fail to schedule or attach once that limit is reached, even with free CPU/RAM.
- A Pod referencing multiple PVCs pinned to **non-overlapping** zones or nodes has no feasible placement.

For example, Pod A and Pod B sharing an RWO PVC across two different nodes causes multi-attach conflicts. Never fix this by deleting the PVC to "retry" when data matters; review access modes, detach/attach timing, node placement, and proper data-sharing architecture.

### 4.5. Do Not Treat All Volumes Alike

| Volume Type | Typical Scheduling Impact |
| --- | --- |
| Disk-backed `emptyDir` | No separate PV topology, though `requests.ephemeral-storage` and node disk capacity apply |
| `emptyDir.medium: Memory` | Counts against node memory/pressure budgets via tmpfs |
| PVC backed by zonal/local PV | Carries node/zone affinity and attach/bind limits |
| Generic ephemeral volume via PVC | Uses CSI/StorageClass topology and volume binding semantics |
| `hostPath` | Ties Pod to host files on a specific node; carries security/portability risks; avoid for production data unless tightly controlled |
| Projected Secret/ConfigMap | Typically lacks PV zone affinity, yet objects must exist and kubelet must mount them post-scheduling |

Calling a volume "ephemeral" does not mean it imposes zero constraints. Always check volume type, StorageClass, driver, and topology.

## 5. Node Selector and Node Affinity

### 5.1. `nodeSelector`: Simple Label Requirement

```yaml
spec:
  nodeSelector:
    kubernetes.io/os: linux
```

The scheduler considers only nodes carrying `kubernetes.io/os=linux` that also satisfy **all** other rules. Checking only the `STATUS` column in `kubectl get nodes` is insufficient; inspect labels:

```bash
kubectl get nodes --show-labels
kubectl get nodes -L kubernetes.io/os -L topology.kubernetes.io/zone
```

Node labels reflect cluster metadata policy; never apply fake `"gpu"` or `"zone-a"` labels just to trick the scheduler on nodes lacking those capabilities.

### 5.2. Required Node Affinity: Mandatory Condition

```yaml
affinity:
  nodeAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
                - zone-b
```

Meaning: the Pod schedules only onto nodes whose zone label is `zone-a` or `zone-b`; nodes lacking that label fail.

Across `nodeSelectorTerms`, multiple terms are **ORed**, whereas `matchExpressions` inside **one term** are **ANDed**. Meanwhile, both `nodeSelector` (if present) and required node affinity must pass; one does not replace the other.

### 5.3. Preferred Node Affinity: Preference, Not Guarantee

```yaml
affinity:
  nodeAffinity:
    preferredDuringSchedulingIgnoredDuringExecution:
      - weight: 80
        preference:
          matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values: ["zone-a"]
```

The Pod **prefers** `zone-a` nodes during scoring, yet can still land in another zone if hard constraints and total scores dictate. This is not an absolute guarantee of "80% of Pods in `zone-a`."

### 5.4. `IgnoredDuringExecution` Does Not Move Running Pods

For these affinity forms, `IgnoredDuringExecution` indicates that changing node labels after scheduling **does not cause the scheduler to evict/move the Pod** to restore affinity match. Moving Pods to another pool requires planned rollouts, drains, or evictions ensuring storage and networking compatibility.

Never edit node labels and assume running Pods are buggy because they stay put; that is expected behavior.

## 6. Taints and Tolerations Are Another Filtering Dimension

Tainted nodes repel certain Pods:

```bash
kubectl describe node NODE_NAME
```

Inspect the `Taints` section after substituting a real `NODE_NAME`. Common effects:

| Effect | General Meaning |
| --- | --- |
| `NoSchedule` | Pods without a matching toleration are excluded from new scheduling onto the node |
| `PreferNoSchedule` | Scheduler tries to avoid the node, though not strictly mandatory |
| `NoExecute` | Blocks scheduling and can evict running Pods lacking a matching toleration, after `tolerationSeconds` if set |

A Pod can declare:

```yaml
tolerations:
  - key: dedicated
    operator: Equal
    value: batch
    effect: NoSchedule
```

**A toleration is not a node selector.** It merely allows the Pod **not to be rejected for that taint**, without requiring the scheduler to choose that node. Keeping batch workloads on dedicated nodes normally pairs **node taints + Pod tolerations + node affinity/selector** per platform policy.

Never add blanket tolerations for system taints (`node.kubernetes.io/not-ready`, pressure, or control-plane) just to force production workloads onto unhealthy nodes. `NoExecute` also governs eviction timing during node disconnects and needs careful design.

## 7. Pod Affinity and Anti-Affinity Shape Distribution

**Pod affinity** chooses placement relative to **labels on other Pods**. **Pod anti-affinity** avoids co-location with matching Pods within a topology domain.

### 7.1. Required Anti-Affinity by Hostname Example

```yaml
affinity:
  podAntiAffinity:
    requiredDuringSchedulingIgnoredDuringExecution:
      - labelSelector:
          matchLabels:
            app: payment-api
        topologyKey: kubernetes.io/hostname
```

Where `app=payment-api` Pods already run within the effective selector/namespace scope, new Pods cannot enter the **same hostname topology domain**.

If only one eligible node exists for that workload while Deployment requests two replicas, the second replica stays `Pending`. That may be an **intentional trade-off** forbidding co-location rather than a scheduler bug.

For flexibility, use preferred anti-affinity when node shortages should favor keeping replica counts up at the expense of spreading.

### 7.2. When to Use Pod Affinity/Anti-Affinity?

- Keep processing components near a cache/worker on the same node to cut latency (affinity).
- Keep service replicas on separate nodes to limit blast radius from a node outage (anti-affinity).
- Reduce "noisy neighbor" contention based on observable labels.
- Optimize intra-cluster data transfer **only when** measurements prove the benefit.

**Caution:** Affinity does not configure network policies or Service routing. Co-located Pods do not automatically bypass networking or authentication rules.

### 7.3. Label Selectors Must Target the Right Pods

A typo in `app: payment-api` makes anti-affinity ineffective; an overly broad selector blocks unrelated workloads. Inspect labels on the **Pod template**, not merely Deployment metadata labels.

```bash
kubectl -n NAMESPACE get pods --show-labels
kubectl -n NAMESPACE get deployment DEPLOYMENT_NAME -o yaml
```

Replace `NAMESPACE` and `DEPLOYMENT_NAME` before running. Never casually add labels to Pods managed by another controller you don't own.

## 8. Topology Spread: Balancing Pods Across Failure Domains

`topologySpreadConstraints` distributes label-matching Pods across topology domains such as **nodes** or **zones**. Simple configuration:

```yaml
spec:
  topologySpreadConstraints:
    - maxSkew: 1
      topologyKey: kubernetes.io/hostname
      whenUnsatisfiable: DoNotSchedule
      labelSelector:
        matchLabels:
          app: api-demo
```

Overview:

- `topologyKey` defines the distribution domain—here each node hostname.
- `labelSelector` chooses which Pods count.
- `maxSkew` caps allowed imbalance across eligible domains under `DoNotSchedule`.
- `whenUnsatisfiable: DoNotSchedule` makes even distribution a hard constraint.
- `whenUnsatisfiable: ScheduleAnyway` turns it into a scoring preference allowing scheduling even when skew is imperfect.

### 8.1. Topology Domains Require Real Labels

To spread across zones:

```yaml
topologySpreadConstraints:
  - maxSkew: 1
    topologyKey: topology.kubernetes.io/zone
    whenUnsatisfiable: ScheduleAnyway
    labelSelector:
      matchLabels:
        app: api-demo
```

Single-node clusters or nodes missing zone labels **cannot create physical zones** through YAML alone. The scheduler only sees topology exposed by real node labels and policies.

**Important:** `maxSkew: 1` with `DoNotSchedule` **does not automatically force Pods into at least two zones**. If only one eligible domain exists, `minDomains` (supported versions), `nodeAffinityPolicy`, `nodeTaintsPolicy`, and cluster config determine skew math. Check `minDomains` with `DoNotSchedule` against your Kubernetes version and capacity first, as it can leave Pods Pending when domains are short.

### 8.2. Illustrative Skew Calculation

Suppose three eligible nodes `a`, `b`, `c` exist by `topologyKey=kubernetes.io/hostname`, with existing matching Pods:

| Node | Counted Pods |
| --- | ---: |
| `a` | 2 |
| `b` | 1 |
| `c` | 0 |

With `maxSkew=1` and `DoNotSchedule`, placing a new Pod on `a` pushes skew against the minimum (0) to 3, violating the limit. Placing on `c` yields 2-1-1, achieving skew 1. Still, final selection requires **CPU/memory requests, PV topology, taints, and affinity** to pass; if `c` lacks CPU or PVC access, the scheduler cannot pick it merely for balanced spread.

### 8.3. Comparing Anti-Affinity and Topology Spread

| Mechanism | Target Goal | Trade-Off |
| --- | --- | --- |
| Required anti-affinity by hostname | Never co-locate two matching Pods on one node | Can block replicas when nodes are scarce |
| Preferred anti-affinity | Favor separating Pods while allowing co-location | Does not guarantee physical separation |
| Topology spread `DoNotSchedule` | Keep domain Pod counts within `maxSkew` | Can stay Pending if placement exceeds skew |
| Topology spread `ScheduleAnyway` | Favor balance while prioritizing scheduling | Can yield uneven distribution |
| Zone node affinity | Restrict or prefer a set of zones/nodes | Does not spread multiple replicas evenly |

Never stack all hard constraints together unless you have verified enough nodes and volumes exist for **both baseline replicas and rollout/scale-up surge**.

## 9. Combined Effects in Deployments, Autoscaling, and Rolling Updates

### 9.1. Scaling Up Does Not Mean Adding Any Node Fixes Everything

When HPA or an operator raises `spec.replicas`:

1. ReplicaSet creates new Pods.
2. Scheduler checks requests, volume binding, and topology for **each new Pod**.
3. Without an eligible node, Pods stay `Pending`.
4. Cluster/node autoscalers (if installed) consider provisioning nodes **when a configured node group can satisfy** those constraints.
5. If PVCs live in `zone-a` while the scalable node pool provisions only in `zone-b`, or required affinity demands a label no pool provides, adding nodes **will not fix the error**.

HPA scales replicas from metrics; it never provisions PVCs or fixes node labels. Node autoscalers add capacity; they never rewrite invalid `nodeAffinity`.

### 9.2. Rolling Updates and Surge Tighten Constraints

Consider a Deployment with `replicas: 4`, `maxSurge: 1`, `maxUnavailable: 0`. During an image upgrade, the controller spins up a fifth Pod temporarily **before deleting an old one**. If requests nearly fill Node Allocatable or anti-affinity prevents co-location, the rollout stalls.

When new Pods need a PVC attachable only in the old Pod's zone/node, detach/attach timing and access modes also govern handoff. StatefulSets tie Pod ordinals and PVCs even more tightly, yet volume topology still applies.

**Never increase `maxUnavailable` blindly just to "unstick" rollouts without checking capacity and disruption budgets.** Raising `maxUnavailable` reduces serving capacity; align with SLOs and real Pod availability.

### 9.3. PodDisruptionBudget Does Not Control Scheduling

PodDisruptionBudgets govern voluntary disruptions via the Eviction API; they do not help the scheduler find nodes or distribute Pods across zones. True resilience combines:

- Proper readiness and startup probes.
- Topology spread or anti-affinity across failure domains.
- Compatible storage replication and volume topology.
- Spare capacity for failures, rollouts, and scale-ups.
- PDBs and graceful shutdown for supported drains.

### 9.4. Setting `spec.nodeName` Can Defeat Desired Orchestration

`spec.nodeName` pins a Pod to one host, skipping normal scheduler evaluation. That disables placement rules and `WaitForFirstConsumer` volume binding. For normal workloads, **never set `nodeName` to work around Pending errors**; adjust node affinity/selectors, constraints, and capacity in the authoritative source instead.

## 10. Lab A: Comparing a Schedulable Pod vs. a Constraint-Blocked Pod

This lab **never starves node resources**. The first Pod uses minimal requests targeting Linux nodes; the second requests a **deliberately nonexistent** node label so the scheduler explains why it stays Pending. Do not edit or label any nodes.

### 10.1. Prerequisites

- `kubectl` and a test cluster with at least one `Ready` Linux node able to pull `busybox:1.36`.
- Permission to create Namespaces/Pods in the lab environment.
- Examples use context `kind-lab-k8s`; **substitute your real lab cluster context name everywhere** if different.
- Namespace `scheduling-lab` must be dedicated to this lesson; never modify or delete someone else's namespace.
- Never run intentional Pending tests in production.

Read-only checks before writing:

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get nodes -o wide
kubectl --context=kind-lab-k8s get nodes -L kubernetes.io/os
kubectl --context=kind-lab-k8s get nodes -L topology.kubernetes.io/zone
```

If no Linux `Ready` node exists, stick to the analytical sections or adapt the example to your permitted node OS and compatible image. Never relabel a Windows node as Linux.

### 10.2. Create the Lab Namespace

```bash
kubectl --context=kind-lab-k8s create namespace scheduling-lab
kubectl --context=kind-lab-k8s -n scheduling-lab auth can-i create pods
```

If the namespace already exists, verify ownership and contents before reusing it; never treat `AlreadyExists` as permission to overwrite.

### 10.3. Schedulable Pod

Save `scheduler-fit.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: scheduler-fit
  namespace: scheduling-lab
  labels:
    app: scheduling-fit
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo scheduled; sleep 3600"]
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
          ephemeral-storage: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
          ephemeral-storage: "64Mi"
```

Apply once context and namespace are verified:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f scheduler-fit.yaml
kubectl --context=kind-lab-k8s apply -f scheduler-fit.yaml
kubectl --context=kind-lab-k8s -n scheduling-lab \
  wait --for=condition=PodScheduled pod/scheduler-fit --timeout=90s
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pod scheduler-fit -o wide
```

That `wait` verifies only that the **scheduler assigned a node**, not that image pulls or readiness passed. If cluster capacity and registry access work, check readiness next:

```bash
kubectl --context=kind-lab-k8s -n scheduling-lab \
  wait --for=condition=Ready pod/scheduler-fit --timeout=180s
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pod scheduler-fit \
  -o jsonpath='{.spec.nodeName}{"\n"}{.status.phase}{"\n"}'
```

If `spec.nodeName` is populated yet the Pod isn't Ready, run `describe pod` to inspect image/network/mount issues rather than blaming the scheduler.

### 10.4. Pod Intentionally Matching No `nodeSelector`

First confirm no node carries the test label key:

```bash
kubectl --context=kind-lab-k8s \
  get nodes -L lesson.scheduling.example.invalid/placement
```

If any node already carries this key, pick another unused lab key and recheck; the goal is **zero nodes carrying the requested label**.

Save `scheduler-blocked.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: scheduler-blocked
  namespace: scheduling-lab
  labels:
    app: scheduling-blocked
spec:
  restartPolicy: Always
  nodeSelector:
    lesson.scheduling.example.invalid/placement: deliberately-absent-008
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo should-not-be-scheduled; sleep 3600"]
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
          ephemeral-storage: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
          ephemeral-storage: "64Mi"
```

Apply **in the lab only**:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f scheduler-blocked.yaml
kubectl --context=kind-lab-k8s apply -f scheduler-blocked.yaml
kubectl --context=kind-lab-k8s -n scheduling-lab get pods -o wide
kubectl --context=kind-lab-k8s -n scheduling-lab \
  describe pod scheduler-blocked
```

Expect `scheduler-blocked` in `Pending`, no `NODE` assigned, `PodScheduled=False`, and `FailedScheduling` Events stating something similar to "node(s) didn't match Pod's node affinity/selector"; exact wording and counts reflect your cluster.

Read fields directly:

```bash
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pod scheduler-blocked \
  -o jsonpath='{.spec.nodeName}{"\n"}{.status.conditions[?(@.type=="PodScheduled")].status}{"\n"}'
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get events --sort-by=.metadata.creationTimestamp
```

No container runs in this Pod, so `kubectl logs` won't help: inspect `describe` and scheduling events.

### 10.5. Fix via Manifest, Not Node Edits

Do not slap fake labels onto real nodes. For the lab, **delete the blocked Pod** and keep `scheduler-fit` for comparison:

```bash
kubectl --context=kind-lab-k8s -n scheduling-lab \
  delete pod scheduler-blocked
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pod scheduler-fit -o wide
```

To simulate a full fix, update your local `scheduler-blocked.yaml` to `nodeSelector: {kubernetes.io/os: linux}` and recreate the Pod from the reviewed manifest. Many scheduling fields on a Pod **are immutable** after creation, so do not assume `kubectl apply` updates `nodeSelector` on an existing Pending Pod in place.

**Lab A Conclusion:** With identical small requests and image, the Pod with a valid node selector schedules; the Pod whose selector matches zero nodes stays Pending. Adding CPU/RAM or re-running `apply` cannot resolve a label mismatch.

## 11. Lab B: Observing Topology Spread With a Deployment

This exercise creates a two-replica Deployment using **soft hostname spread** so single-node lab clusters still run cleanly without leaving a replica Pending.

### 11.1. Manifest With Soft Spread

Save `spread-demo.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spread-demo
  namespace: scheduling-lab
  labels:
    app: spread-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: spread-demo
  template:
    metadata:
      labels:
        app: spread-demo
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: spread-demo
      containers:
        - name: worker
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args: ["echo spread-demo-started; sleep 3600"]
          resources:
            requests:
              cpu: "25m"
              memory: "32Mi"
            limits:
              cpu: "100m"
              memory: "64Mi"
```

Apply inside the lab namespace:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f spread-demo.yaml
kubectl --context=kind-lab-k8s apply -f spread-demo.yaml
kubectl --context=kind-lab-k8s -n scheduling-lab \
  rollout status deployment/spread-demo --timeout=180s
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pods -l app=spread-demo -o wide
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get deployment spread-demo -o yaml
```

**Topology-dependent expectation:** with multiple eligible Linux nodes, the two Pods tend to land on separate nodes. With only one eligible node, both run on that same node thanks to `ScheduleAnyway`. That is not a scheduler bug: the constraint is a **preference**, not a hard guarantee.

### 11.2. Why Not Use Strict Anti-Affinity as the Default Lab?

On a single-worker cluster, required hostname anti-affinity for two replicas leaves the second replica Pending—valid under strict HA policy, yet disruptive to a basic lab.

If production **strictly requires** replicas across two failure domains, ensure:

1. At least two real domains with eligible nodes and capacity exist.
2. PVCs/CSI can provision volumes in all required domains.
3. Hard constraints or `minDomains` match your cluster version and SLOs.
4. Pending Pods are accepted rather than silently co-locating when fault protection isn't met.
5. Alerts monitor `readyReplicas` and scheduling failures, not just desired counts.

This lab uses `ScheduleAnyway` to avoid a hard dependency on multi-node learner setups.

## 12. Lab C (Optional): Inspecting a PVC With `WaitForFirstConsumer`

**Run only if your lab cluster has an admin-approved StorageClass with `volumeBindingMode: WaitForFirstConsumer` and room for a 1Gi PVC.** PVCs can provision real disks and cloud charges, so never create one without checking policy. Never create a new StorageClass just to run this.

### 12.1. Read-Only StorageClass and Topology Checks First

```bash
kubectl --context=kind-lab-k8s get storageclasses
kubectl --context=kind-lab-k8s get storageclasses -o yaml
kubectl --context=kind-lab-k8s get csidrivers
kubectl --context=kind-lab-k8s get nodes -L topology.kubernetes.io/zone
```

Pick an approved StorageClass with `volumeBindingMode: WaitForFirstConsumer` and note its **exact name**. If none exists, **skip Lab C**; you can still learn WFFC from Section 4 and read-only commands.

### 12.2. Create the PVC Only After Selecting a Valid StorageClass

Save `wffc-lab.yaml`; **replace `REPLACE_WITH_APPROVED_WFFC_CLASS` with a valid StorageClass name before dry-run/apply**:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: scratch-wffc
  namespace: scheduling-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: REPLACE_WITH_APPROVED_WFFC_CLASS
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: volume-consumer
  namespace: scheduling-lab
spec:
  restartPolicy: Always
  nodeSelector:
    kubernetes.io/os: linux
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: scratch-wffc
  containers:
    - name: worker
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo volume-ready; sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
      resources:
        requests:
          cpu: "25m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
```

Do not add `spec.nodeName` to the Pod: WFFC needs the scheduler to participate in node selection.

### 12.3. Observe the PVC and Pod

Once the placeholder is replaced and storage provisioning is approved:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f wffc-lab.yaml
kubectl --context=kind-lab-k8s apply -f wffc-lab.yaml
kubectl --context=kind-lab-k8s -n scheduling-lab get pvc scratch-wffc
kubectl --context=kind-lab-k8s -n scheduling-lab get pod volume-consumer -o wide
kubectl --context=kind-lab-k8s -n scheduling-lab describe pvc scratch-wffc
kubectl --context=kind-lab-k8s -n scheduling-lab describe pod volume-consumer
```

If the provisioner, node topology, and storage capacity align, the PVC transitions to `Bound` after the consumer triggers scheduling and the Pod mounts the volume. Exact timing depends on CSI and cluster behavior.

If the Pod stays `Pending` because the claim fails to provision, read both **PVC Events** and **Pod `FailedScheduling` Events**. Insufficient storage, CSI permissions, unavailable topology, or overly narrow `nodeSelector` rules are never fixed by blindly deleting the PVC.

Lab C demonstrates **volume binding and Pod placement** in that environment; it does not prove backups, replication, or zone failover.

### 12.4. Clean Up the Test Volume If Provisioned

Before deleting the PVC, confirm it is purely disposable test data:

```bash
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pod volume-consumer
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pvc scratch-wffc
```

When ready, delete the **consumer Pod first**, then the claim:

```bash
kubectl --context=kind-lab-k8s -n scheduling-lab delete pod volume-consumer
kubectl --context=kind-lab-k8s -n scheduling-lab delete pvc scratch-wffc
```

Deleting a PVC can delete the underlying backend volume if the PV reclaim policy is `Delete`. **Never run this cleanup on claims holding real data**, and never assume PV/PVC deletion is reversible across storage providers.

## 13. Diagnosing `Pending` Pods From Events and State

### 13.1. Six-Step Runbook

1. **Verify target:** active context, namespace, Pod name/UID, owning controller, and creation time.
2. **Read `PodScheduled` and `nodeName`:** empty `spec.nodeName` and `PodScheduled=False` point to the scheduler; populated `nodeName` points to kubelet, images, or volume attach/mount.
3. **Read `describe pod` and Events:** examine exact `FailedScheduling` text rather than `STATUS` alone.
4. **Inspect all constraints:** CPU/RAM/ephemeral requests, `nodeSelector`/affinity, tolerations, pod affinity/anti-affinity, topology spread, and PVC/volumes.
5. **Cross-check nodes and storage:** Node Allocatable/Allocated resources, labels/taints/conditions, PVC binding/StorageClass mode/PV node affinity, and CSI events.
6. **Fix the source configuration:** update Pod template, PVC, StorageClass, or node pool within your authority, roll out, and confirm Ready/Available Pods.

Sample read-only commands:

```bash
kubectl config current-context
kubectl -n scheduling-lab get pods -o wide
kubectl -n scheduling-lab describe pod scheduler-blocked
kubectl -n scheduling-lab get events --sort-by=.metadata.creationTimestamp
kubectl get nodes -o wide
kubectl get nodes -L kubernetes.io/os -L topology.kubernetes.io/zone
```

If `scheduler-blocked` was deleted in Lab A, `describe` will return `NotFound`; inspect an active Pod or saved observability logs instead. Never recreate deleted Pods in production merely to capture command output.

### 13.2. Common Root-Cause Reference

| Symptom | Where to Find Evidence | Right Remediation |
| --- | --- | --- |
| `Insufficient cpu` or `Insufficient memory` | `describe pod`, Node Allocatable, allocated requests | Rightsize requests, add matching capacity, audit neighboring workloads |
| `Insufficient ephemeral-storage` | `describe node` and ephemeral storage requests | Audit storage requests, local disk capacity, logs/scratch needs |
| Node affinity/selector mismatch | `spec.nodeSelector`, `nodeAffinity`, node labels | Fix placement rules or provision pools with true labels/capabilities |
| Untolerated taint | Node `Taints` and Pod `tolerations` | Assign right node pool, add approved toleration, never skip health taints |
| Unsatisfied Pod anti-affinity | Peer Pod selectors, `topologyKey`, eligible nodes | Add failure domains/nodes or revise hard vs. soft per SLO |
| Topology spread `DoNotSchedule` blocks | Node topology labels, `maxSkew`, selector, `minDomains`, eligibility | Add domains/capacity or adjust policy deliberately |
| `volume node affinity conflict` | PV `nodeAffinity`, Pod node affinity, node zone | Match node/zone or plan volume migration/replication |
| Unbound PVC | PVC Events, StorageClass binding mode, CSI | With WFFC and a consumer, inspect scheduler/topology; if provisioning fails, debug provisioner |
| Attach limit / multi-attach | PVC access mode, CSI Events, `VolumeAttachment` | Review RWO/RWOP/RWX, node placement, and detach/attach timing |
| Pod bound yet stuck in `ContainerCreating` | Kubelet Events, image pull, sandbox, mounts | Do not treat this as a scheduler Filter step |
| `ImagePullBackOff` | Pod Events and registry auth/networking | Fix image/registry; do not blindly edit node affinity |
| `FailedScheduling` after scale-up | HPA/Deployment desired vs. Ready, node pool capacity | Verify pools can provision matching constrained nodes, not just replicas |
| Rollout stalled waiting on new Pod | Deployment strategy, requests/volume/affinity, `maxSurge` | Balance capacity and rollout strategy with SLOs |
| Scheduler cannot preempt | Preemption Events and hard constraints | Preemption cannot move zonal PVs or invent missing node labels |

### 13.3. Inspecting Node Allocated Resources and PV/PVC

Once you identify relevant node names:

```bash
kubectl describe node NODE_NAME
kubectl -n scheduling-lab get pvc
kubectl -n scheduling-lab describe pvc PVC_NAME
kubectl get pv PV_NAME -o yaml
```

Replace `NODE_NAME`, `PVC_NAME`, and `PV_NAME` with **real existing** names. `get pv` queries cluster-scoped objects and may require separate RBAC; if restricted, ask platform engineers for topology details instead of escalating privileges.

Inspect:

- `status.allocatable` and `Allocated resources` on the node.
- `spec.nodeAffinity` on the PV; `spec.storageClassName` and `spec.accessModes` on the PVC.
- `StorageClass.volumeBindingMode` and provisioner when relevant.
- Node `metadata.labels` and taints.
- Pod `spec.affinity`, `spec.topologySpreadConstraints`, and `spec.tolerations`.
- `status.conditions` on Pods/Nodes and timestamped Events.

## 14. Preemption, Cluster Autoscaler, and Rescue Limits

### 14.1. Preemption Helps With Capacity, Not Impossible Hard Constraints

With an appropriate `PriorityClass`, the scheduler can **preempt lower-priority Pods** to free capacity for a higher-priority Pod. However:

- Preemption cannot bypass a mismatched `nodeSelector` or an untolerated taint.
- Preemption cannot move a zonal PV to another zone.
- Preemption does not make the Pod schedule instantaneously: victims must finish terminating, and volumes/constraints must still pass.
- Raising `PriorityClass` wrongly can disrupt other critical workloads.

**Never bump priority arbitrarily** to "push past" other Pods when the true blocker is affinity, topology, or PVCs.

### 14.2. Node Autoscalers Add Capacity Only If Topology Permits

Cluster Autoscaler or equivalent node provisioners can scale node groups/pools for Pending Pods, subject to:

- Pools being able to launch nodes with the required **labels, taints, CPU/GPU architecture, and zone**.
- Cloud quotas, cluster quotas, max node counts, and cost caps.
- Storage/CSI allowing volumes to attach on new nodes.
- Topology spread/affinity becoming satisfiable with the added nodes.

If a workload requires two zones while the scalable pool exists in only one zone—or a PV is pinned to an unhealthy node—adding dozens of nodes will not fix the conflict. Check the **node autoscaler's simulation logs** and real unschedulable reasons.

### 14.3. Stateful Workloads Must Account for Node Handoff Time

Even once the scheduler binds a replacement Pod to a new node, volume detach/attach or data sync takes time. With `ReadWriteOnce`, the volume must detach from the old node first; with local PVs, data does not automatically follow if the node is lost.

**`PodScheduled=True` does not mean the data path is ready.** Monitor `ContainerCreating`, `FailedMount`, CSI events, startup/readiness probes, and application integrity.

## 15. Designing Safe Placement for Production

### 15.1. Start From Business Requirements and Failure Domains

Before writing rules, clarify:

- Must the workload survive a **Pod**, **node**, or **availability zone** failure?
- Is data pinned to a zone/node or replicated synchronously across zones?
- How many **Ready** replicas are required during rollouts or node loss?
- Which node pools have compatible CPU/RAM, GPUs, ephemeral-storage, and valid labels?
- Are there dedicated batch/GPU/system taints or data isolation policies?
- Which topologies, attach limits, and access modes do your StorageClass and CSI driver actually support?

If only one physical node exists, do not add `nodeAffinity`/spread and claim multi-zone HA.

### 15.2. Choose Hard vs. Soft Intentionally

| Requirement | Mechanism Hint | How to Verify |
| --- | --- | --- |
| Linux-only or mandatory hardware device | Required node affinity/selector + resource requests | Node labels/capacity and Events |
| Prefer zone near downstream with fallback | Preferred node affinity | Observe actual node placements |
| Spread replicas when nodes allow | Topology spread `ScheduleAnyway` | Check distribution and Ready status |
| Never co-locate critical replicas | Required anti-affinity or strict topology per policy | Verify failure domains and rollout/surge headroom |
| PVC bound in `zone-a` | PV node affinity + compatible Pod affinity/selector | PV/PVC, CSI Events, and node zones |
| Dedicated node pool | Taint + toleration + node affinity/selector | Verify both permission and steering sides |
| Scale with traffic load | HPA + sufficient capacity/node autoscaler | Desired/Ready, Pending, node autoscaler logs |
| Zero data loss on node failure | Appropriate storage backend/replication | Failover/restore drills, not placement alone |

### 15.3. Size Requests to Real Load and Validate Rollouts

Oversized requests cause Pending Pods; undersized requests cause contention and eviction. Editing requests in a Deployment updates the Pod template and triggers a rolling update. Check:

1. Baseline usage, CPU/RAM distributions under load, scratch disk, and metrics.
2. Node Allocatable/Allocated resources per pool and zone.
3. Temporary surge Pods created during rollouts (`maxSurge`).
4. Anti-affinity/spread and PV topology for the new surge Pods.
5. Image pull speed, volume provisioning, and readiness duration.
6. Rollout status, availability, and user error rates.

Never rely solely on `kubectl apply` succeeding as proof a workload is scheduled and serving cleanly.

### 15.4. Maintain Monitoring and Rollback Strategies

Suggested alerts:

- Pending Pods exceeding thresholds broken down by workload and cause, not just a global Pending sum.
- `FailedScheduling` categorized by `Insufficient cpu/memory`, selector, taint, volume, and topology.
- Deployment `availableReplicas` below target; stalled rollouts.
- Prolonged Pending PVCs; CSI provisioning/attach errors.
- Node `MemoryPressure`/`DiskPressure`, CPU/RAM pressure, Pod density, and volume attach limits.
- Real failure domain counts falling short of HA design.

When a new placement rule blocks scheduling, roll back the **manifest/GitOps source** through controlled channels. Never delete PVCs/PVs or "loosen everything" by stripping security taints/affinity when data or compliance requires them.

## 16. Safe Lab Cleanup

Only after confirming `scheduling-lab` was created **exclusively for this lesson** and contains no other user's data or workloads:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n scheduling-lab \
  get pods,deployments,pvc
kubectl --context=kind-lab-k8s get namespace scheduling-lab
```

If you ran Lab C, verify PV/StorageClass reclaim policy first; deleting a PVC can delete the **backend volume**. Once cleared to remove all lab resources:

```bash
kubectl --context=kind-lab-k8s delete namespace scheduling-lab
```

**Warning:** Deleting a namespace removes **all namespaced resources**, including lab PVCs. On a shared namespace, never delete the namespace; delete only your verified lab Pods/Deployments/PVCs. Never delete cluster-scoped PVs or StorageClasses to finish a lab.

## 17. Exercises and Review Scenarios

### Exercise 1 — Total Requests Differ From Live CPU Usage

A node has 4 allocatable CPUs with 3.7 CPUs already allocated via requests. A new Pod requests 500m CPU, while dashboards show only 15% live CPU utilization. Why can the Pod stay Pending? Does `kubectl top` disprove `Insufficient cpu`?

### Exercise 2 — Intersecting Requests, Volumes, and Topology

Node A in `zone-a` has 1 CPU remaining; Node B in `zone-b` has 2 CPUs remaining. A Pod requests 750m CPU, has a PVC bound to a `zone-a` PV, yet specifies required node affinity for `zone-b`. Which nodes remain eligible, and what are two architectural fixes **that preserve data**?

### Exercise 3 — `Immediate` vs. `WaitForFirstConsumer`

A StorageClass provisions volumes immediately on PVC creation before any Pod's node affinity is evaluated. Why can this place a volume in the wrong zone? With WFFC, what happens if a Pod hardcodes `spec.nodeName`? What is the proper way to pin a single node while keeping the scheduler involved?

### Exercise 4 — Anti-Affinity and Topology Spread

On a single-worker cluster, a two-replica Deployment uses required pod anti-affinity by hostname. What happens to the second replica? If switched to `ScheduleAnyway` spread, how does the expectation change? When must you accept Pending to honor HA requirements?

### Exercise 5 — Explaining Tolerations

A dedicated node carries taint `dedicated=batch:NoSchedule`. A Pod has a matching toleration but no node affinity. Is the Pod guaranteed to land on that dedicated node? How do you both protect the node from unauthorized workloads and steer batch Pods onto it?

### Exercise 6 — Stalled Rolling Update

A 3-replica Deployment uses `maxSurge: 1`, with each replica requesting 2 CPUs. The cluster has room for 6 CPU requests total and uses required anti-affinity for one replica per node. During an image update, the new Pod stays Pending. What should you evaluate before raising `maxUnavailable` or adding nodes?

### Exercise 7 — Reading Events in Practice

A Pod shows `Pending`. Which commands distinguish (a) unscheduled due to selector, (b) bound to a node yet hitting `ImagePullBackOff`, and (c) bound to a node yet failing to mount a PVC? Identify the roles of `spec.nodeName`, `PodScheduled`, Events, and PVC status.

### Exercise 8 — RWO, RWOP, and RWX

Two Pods need write access to the same volume. Compare constraints of `ReadWriteOnce`, `ReadWriteOncePod`, and `ReadWriteMany`. When should you allow shared volume access vs. giving each Pod its own PVC or moving to a data service?

### Exercise 9 — Topology Spread With Unlabeled Domains

Three nodes have enough CPU, yet only two carry `topology.kubernetes.io/zone`. A Deployment configures zone spread with `DoNotSchedule`. Does the unlabeled node count as an eligible zone? What must be verified before claiming AZ fault tolerance?

### Exercise 10 — Node Autoscaling and Volumes

HPA scales up replicas, and Cluster Autoscaler provisions a new node in `zone-b`, while new Pods reference a PVC bound to a `zone-a` PV. Why do Pods remain Pending? List what to inspect across node groups, CSI topology, PV affinity, and volume binding modes before scaling further.

## 18. Key Takeaways

- **The scheduler selects the intersection of mandatory constraints** across requests, node conditions, taints, affinity, topology, and volumes. Sufficient total cluster capacity does not mean **a single node** qualifies.
- **Requests govern scheduling**, whereas limits primarily govern runtime enforcement and admission defaults; live CPU/RAM usage in `kubectl top` never replaces accounted requests vs. Node Allocatable.
- **PVCs/PVs can lock topology** through `nodeAffinity`, access modes, and CSI attach/provisioning limits. `Bound` does not mean every node can use the volume.
- **`WaitForFirstConsumer`** defers volume binding/provisioning until the scheduler sees Pod constraints; avoid setting `spec.nodeName` so you don't bypass that coordination.
- **`nodeSelector`/required affinity** are hard constraints; preferred affinity is soft. Tolerations permit tolerating taints, **not** attracting Pods onto nodes.
- **Pod anti-affinity and topology spread** enhance resilience yet can block scheduling when eligible domains run short. `ScheduleAnyway` does not guarantee HA; `DoNotSchedule` does not create nodes or zones.
- **Diagnose `Pending` Pods by stage:** empty `nodeName`/`PodScheduled=False` points to the scheduler; populated `nodeName` with non-running containers points to kubelet, image pulls, or volume mounts.
- **Scale-ups and rolling updates add pressure** on both capacity and topology. Node autoscalers cannot fix wrong selectors or move zone-locked volumes.
- **Safe operations:** keep lab requests tiny, avoid modifying shared nodes, never exhaust cluster capacity, never delete PVCs without knowing reclaim policies, and always update authoritative manifests.

### References

- [Kubernetes — Kubernetes Scheduler](https://kubernetes.io/docs/concepts/scheduling-eviction/kube-scheduler/)
- [Kubernetes — Scheduling Framework](https://kubernetes.io/docs/concepts/scheduling-eviction/scheduling-framework/)
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/)
- [Kubernetes — Pod Topology Spread Constraints](https://kubernetes.io/docs/concepts/scheduling-eviction/topology-spread-constraints/)
- [Kubernetes — Taints and Tolerations](https://kubernetes.io/docs/concepts/scheduling-eviction/taint-and-toleration/)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Storage Classes and Volume Binding Modes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — CSI Volume Limits](https://kubernetes.io/docs/concepts/storage/storage-limits/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [kubectl describe](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_describe/)
