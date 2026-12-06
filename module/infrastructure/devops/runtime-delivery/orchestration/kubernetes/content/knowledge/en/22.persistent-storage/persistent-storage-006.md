# VolumeBindingMode, Topology, and Waiting for Pod Scheduling

> **Chapter: Persistent Storage.** This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module: understanding Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; practicing workload deployment, updates, monitoring, and troubleshooting under **desired state** and safe operations principles. This topic explains why a PersistentVolumeClaim (PVC) can **normally** remain `Pending`, how `StorageClass.volumeBindingMode` coordinates with **node/volume topology**, and why waiting for **the scheduler to evaluate a Pod** prevents creating volumes in the wrong zone.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of `StorageClass`, `PersistentVolumeClaim` (PVC), `PersistentVolume` (PV), the scheduler, the CSI provisioner, and kubelet in delivering persistent storage to Pods.
2. Compare `volumeBindingMode: Immediate` and `volumeBindingMode: WaitForFirstConsumer` (WFFC) regarding **binding/provisioning timing**, impact on `Pending`, and topology constraints.
3. Describe the relationship among `PV.spec.nodeAffinity`, CSI topology keys, `StorageClass.allowedTopologies`, node labels, and Pod scheduling constraints.
4. Explain the logical order **consumer Pod → select viable node → select/provision PV in same topology → bind claim → attach volume to Pod** for WFFC; avoid confusing "wait for consumer" with "Pod must be Running before PVC is Bound."
5. Recognize the pitfall of `Pod.spec.nodeName` **bypassing the scheduler**, preventing WFFC claims from being processed properly; know how to use `nodeSelector`/node affinity when pinning nodes in labs.
6. Analyze `PVC Pending`, `Pod Pending`, `FailedScheduling`, `volume node affinity conflict`, insufficient capacity, CSI attach/mount errors, and layer-accurate diagnostics.
7. Practice a lab using a **real approved StorageClass**: create a PVC, observe state before a consumer exists, create a Pod, verify PV topology, and clean up safely without deleting critical data.
8. Select appropriate binding modes for zonal block storage, local PVs, multi-zone clusters, and heavily constrained workloads.

## 1. Problem statement: Pod is in zone B while the volume is already in zone A

A Kubernetes cluster spans two availability zones. An application has constraints forcing its Pod into **zone B** due to platform policies or co-located services. However, the PVC caused the CSI provisioner to create a block disk in **zone A** before the scheduler knew where the Pod actually needed to run.

When the Pod is created, the scheduler sees:

- The Pod **only fits zone B** per `nodeSelector`/node affinity;
- The PV **can only attach in zone A** per topology/node affinity;
- No node satisfies **both** constraints.

As a result, the Pod stays `Pending` due to non-overlapping constraints, even though nodes in zone B have spare CPU/RAM and the PVC is already `Bound`.

```mermaid
flowchart TB
    PVC["PVC: needs 10Gi"] --> I["Immediate: PV created early"]
    I --> PVA["PV attachable only in zone A"]
    POD["Pod: nodeSelector zone B"] --> SCH["Scheduler"]
    PVA --> SCH
    SCH --> FAIL["No node satisfies both<br/>Pod constraints + PV topology"]
    PVC --> W["WaitForFirstConsumer: wait for consumer Pod"]
    W --> CHOOSE["Scheduler checks Pod constraints<br/>and picks viable node in zone B"]
    CHOOSE --> PVB["Provision/bind PV matching zone B"]
    PVB --> OK["Pod placed on node<br/>able to use volume"]
```

**Zones A/B in this lesson are examples only.** A different CSI driver may use node pools, racks, hosts, or custom topology keys instead of availability zones. Do not assume every StorageClass provisions disks per availability zone or that all storage types share the same mobility limits.

## 2. Objects coordinating volume provisioning and usage

| Object/Component | Responsibility | Does NOT automatically guarantee |
|---|---|---|
| **StorageClass (SC)** | Describes provisioner, parameters, reclaimPolicy, allowVolumeExpansion, `volumeBindingMode`, and optional `allowedTopologies`. | That the driver is running or every node can attach volumes. |
| **PersistentVolumeClaim (PVC)** | Declares storage needs: capacity, accessModes, volumeMode, StorageClass. | That a Pod exists, data is mounted, or the volume sits in the right zone. |
| **PersistentVolume (PV)** | Represents a specific volume/storage resource; holds capacity, class, CSI/source, claimRef, and optional `nodeAffinity`. | That the app has read/write permissions or the Pod fits current nodes. |
| **Scheduler** | Selects a node able to run the Pod, considering compute constraints and claimed volumes. | That the provisioner/CSI will succeed in creating or attaching/mounting the volume. |
| **PersistentVolume controller/binder** | Links PVs and PVCs when compatible; coordinates binding workflows. | Creating volumes when using static `no-provisioner`. |
| **CSI external-provisioner** | Dynamically creates/deletes backend volumes per StorageClass and supported topology. | That the backend has sufficient quota/capacity or valid credentials. |
| **CSI external-attacher / kubelet / CSI node plugin** | Orchestrates attach (if volume type requires) and mounts into the Pod post-scheduling. | Moving volume data across zones or resolving topology conflicts. |
| **Node labels/topology** | Identifies which zone/rack/node pool or driver topology keys a node belongs to. | That a StorageClass supports every node sharing a zone label. |

### 2.1 Pay attention to field names and constraint ordering

- `StorageClass.volumeBindingMode` decides **when** volumes are bound/provisioned for claims using that class.
- `StorageClass.allowedTopologies` (if set) limits **which topologies dynamic provisioning is allowed to consider**.
- `PV.spec.nodeAffinity` describes **which nodes can access an existing PV**. The scheduler must honor this constraint.
- `Pod.spec.nodeSelector/affinity`, taints/tolerations, resources, and other volumes jointly determine **which nodes are eligible for the Pod**.
- CSI drivers may register **driver-specific topology keys** via node/CSI objects; do not assume `topology.kubernetes.io/zone` applies to every provisioner.
- `Service` and DNS help applications reach one another, **not** decide which zone a volume is created in.

**Core mistake:** treating `PVC Bound` as proof the Pod will reach `Running`. `PVC Bound` only means the claim is paired with a PV; the Pod can still fail scheduling or mounting if topology or attachability is incompatible.

### 2.2 Two PV source patterns

1. **Dynamic provisioning:** a StorageClass points to a CSI provisioner; the driver creates the backing volume and PV to satisfy the claim.
2. **Static provisioning:** an administrator or infrastructure system created the PV beforehand; the PVC selects/binds a matching PV. For local PVs, setups often use `kubernetes.io/no-provisioner` and PV `nodeAffinity`.

WFFC works for both **PVCs awaiting dynamic provisioning** and **PVCs awaiting binding to existing PVs**, though timing and responsibilities differ. Never treat an `ExternalProvisioning` event as proof that a static local PV will be created automatically.

## 3. `volumeBindingMode: Immediate` — bind/provision as soon as the PVC exists

Configuration form:

```yaml
# StorageClass snippet — incomplete to apply directly to a cluster.
volumeBindingMode: Immediate
```

This is the default behavior of `StorageClass.volumeBindingMode` when omitted on Kubernetes versions supporting this field.

### 3.1 Timing

For dynamic provisioning:

1. A user creates a PVC specifying an Immediate StorageClass.
2. The PV controller/external provisioner processes the claim and may create the volume immediately per driver rules.
3. The PVC binds to the PV if provisioning succeeds and attributes match.
4. A consumer Pod can be created **afterward**.
5. The scheduler must pick a node satisfying both the bound PV's topology **and** the Pod's constraints.

For static provisioning, a PVC can bind early to a matching PV before the scheduler evaluates any Pod.

```mermaid
sequenceDiagram
    participant O as Deployer
    participant API as Kubernetes API
    participant PV as PV controller / CSI provisioner
    participant S as Scheduler
    participant K as Kubelet / CSI node
    O->>API: Create PVC using Immediate StorageClass
    API->>PV: Observe new claim
    PV->>PV: Select existing PV or provision volume
    PV->>API: PVC Bound to PV
    O->>API: Create Pod using PVC
    API->>S: Pod needs scheduling
    S->>S: Evaluate PV topology + Pod constraints
    alt Compatible node exists
        S->>API: Bind Pod to node
        API->>K: Node handles attach/mount
    else No topology intersection
        S->>API: FailedScheduling; Pod Pending
    end
```

### 3.2 When can Immediate fit?

- Storage backend **does not depend on node topology**, such as certain network filesystems or CSI setups supporting multi-zone mounting by verified design.
- Workloads **have no placement constraints** and enough nodes match the provisioned PV.
- Systems intentionally pre-provision PVs before consumer Pods appear, accepting topology constraints.
- Single-zone or small clusters with no topology conflicts and no operational need for WFFC.

Immediate is **not inherently wrong**. Problems occur when the backend creates location-bound volumes before the scheduler receives the consumer Pod's placement constraints.

### 3.3 Hard-to-fix case after binding

An Immediate PVC can become `Bound` to a zone A PV while the Pod requires zone B. Moving the Pod to zone A works only if business and node constraints allow it; otherwise you must provision a **new volume in the right zone and migrate/restore data** per storage runbook.

**Never** edit `PV.spec.nodeAffinity` to "force" a zone A physical volume into zone B. Affinity metadata cannot teleport a block device to a place the backend cannot attach.

## 4. `WaitForFirstConsumer` — waiting for the Pod consuming storage

Configuration:

```yaml
volumeBindingMode: WaitForFirstConsumer
```

WFFC delays **binding or dynamic provisioning** until the scheduler evaluates a Pod using the PVC, so Pod placement and PV topology do not contradict each other.

### 4.1 Logical sequence of WFFC

1. **Create a WFFC StorageClass** backed by a supporting provisioner/driver.
2. **Create a PVC** referencing this class. The PVC normally stays **`Pending`** because no consumer has been evaluated by the scheduler yet.
3. **Create a Pod** (or controller creating a Pod) with a volume referencing the PVC.
4. The scheduler finds nodes satisfying **Pod** constraints, including CPU/RAM, selectors, affinity, taints/tolerations, and any other volumes.
5. For **static PVs**, the scheduler considers existing eligible PVs matching node topology. For **dynamic CSI**, the scheduler picks a viable node and provisioning creates the volume in a supported topology.
6. The PVC binds to a matching PV; if dynamic, the volume has been created on the storage backend.
7. Pod scheduling completes, and kubelet/CSI attach/mount the volume and start containers.

**Do not misinterpret:** WFFC does not mean "the Pod must be `Running` before the PVC is `Bound`." PVC and node placement are coordinated **during the scheduling phase**; the Pod obviously cannot start running before its volume is usable. A PVC staying Pending when **no consumer Pod exists** can be completely **by design**.

```mermaid
sequenceDiagram
    participant O as Deployer
    participant API as Kubernetes API
    participant S as Scheduler VolumeBinding
    participant CSI as External provisioner / PV binder
    participant K as Kubelet
    O->>API: Create PVC using WFFC StorageClass
    API-->>O: PVC Pending, waiting for first consumer
    O->>API: Create Pod referencing PVC
    API->>S: Pod needs scheduling
    S->>S: Filter nodes: Pod + topology + storage
    S->>API: Pick candidate node for claim
    Note over S,API: May observe annotation volume.kubernetes.io/selected-node
    API->>CSI: PVC/node selection observed
    CSI->>CSI: Pick existing PV or provision matching topology
    CSI->>API: PVC Bound to compatible PV
    S->>API: Bind Pod to selected node
    API->>K: Attach/mount volume and start Pod
```

Diagram abbreviated. Actual implementations involve retries, caching, scheduler reserve/bind phases, and asynchronous CSI operations; **`volume.kubernetes.io/selected-node` may exist only temporarily** and is not a user-facing field for manually steering the scheduler.

### 4.2 Why does WFFC reduce risk in multi-zone clusters?

Suppose:

| Component | Condition |
|---|---|
| Storage backend | Block volume attaches only within the same zone. |
| StorageClass | `volumeBindingMode: WaitForFirstConsumer`. |
| PVC | `storageClassName: zonal-wffc`, requests 10Gi. |
| Pod | `nodeSelector: topology.kubernetes.io/zone: zone-b`. |
| Viable nodes | One or more Ready nodes in zone B with sufficient resources. |

If the driver supports topology-aware dynamic provisioning, the scheduler can choose a zone B node and provision a zone B-compatible volume. No zone A disk is created blindly before knowing where the Pod belongs.

**Yet WFFC is not magic:** if zone B lacks capacity, the CSI driver does not serve zone B, nodes have untolerated taints, or the Pod uses a second PVC already bound in zone A, scheduling will still fail.

### 4.3 Commonly observed states

| Stage | PVC | Pod | Interpretation |
|---|---|---|---|
| WFFC PVC created, **no Pod yet** | `Pending` | Does not exist | Often completely normal, awaiting consumer. |
| Pod just created | `Pending` or binding | `Pending` | Scheduler/CSI finding node and provisioning/binding. |
| Provision/bind succeeded | `Bound` | `Pending` / `ContainerCreating` | Kubelet still needs to attach/mount or pull image. |
| Volume mounted, app runs | `Bound` | `Running` | Does not guarantee app Ready; startup/readiness remain. |
| No node satisfies both Pod and volume | `Pending` or `Bound` depending on case | `Pending` | Check `FailedScheduling` and constraints. |
| CSI backend error or out of quota | Usually `Pending` waiting for volume | `Pending` | Read PVC events, provisioner logs, and storage backend. |

Do not raise an incident just because a PVC stays `Pending` for a few seconds if it uses WFFC with no consumer Pod yet. Equally, do not dismiss a PVC remaining `Pending` **after a Pod exists with prolonged `FailedScheduling`** as success: inspect events, topology, and capacity.

## 5. Topology: zone, node, rack, and driver-specific keys

### 5.1 Node topology in Kubernetes

Nodes commonly carry labels such as:

- `topology.kubernetes.io/zone`;
- `topology.kubernetes.io/region`;
- `kubernetes.io/hostname`;
- driver/provider-specific topology labels tied to particular storage infrastructure.

**Do not assume every node has a zone label.** Local/on-prem clusters or certain cloud node pools may use different keys. Inspect labels **on actual nodes**.

```bash
kubectl get nodes -o wide
kubectl get nodes \
  -L topology.kubernetes.io/region,topology.kubernetes.io/zone,kubernetes.io/hostname
```

Use these commands read-only; never add or alter labels on production nodes just to "make scheduling pass."

### 5.2 PV nodeAffinity is a real constraint

A PV's `spec.nodeAffinity` can require the volume to be used only by nodes with matching labels. The scheduler honors this constraint when placing a consumer Pod.

Example **local PV for illustration only — do not apply unless the node has a device/path prepared by the storage team**:

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: local-pv-example
spec:
  capacity:
    storage: 5Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: local-wffc-example
  local:
    path: /mnt/local-disk/example
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - REPLACE_WITH_LOCAL_PV_NODE_LABEL
```

Meaning:

- A `local` volume resides on **one specific node** and does not move automatically if the Pod needs to run elsewhere.
- `PV.spec.nodeAffinity` ties volume usability to that node label.
- `persistentVolumeReclaimPolicy: Retain` preserves the resource after PVC deletion per reclaim semantics, **not guaranteeing data moves to another Pod**; reuse requires proper manual storage procedures.
- This PV is valid only when the **local path already exists and is managed** on that node with matching permissions, class, and claim.

Never create a local PV pointing at an arbitrary host directory; real data could be overwritten, mounts could fail, or data could be lost if the node disappears.

### 5.3 StorageClass for local PVs

A typical StorageClass for **static local PVs** looks like:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: local-wffc-example
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Retain
```

**This is a configuration example, not an executable lab step.**

- `kubernetes.io/no-provisioner` means **Kubernetes does not automatically provision local volumes** for this StorageClass.
- WFFC lets the scheduler **select an existing local PV** compatible with the node and Pod rather than binding early to the wrong node.
- If **no matching static PV exists** or the Pod constrains itself to a different node than the PV, the PVC/Pod can stay Pending indefinitely.
- `Retain` requires lifecycle and cleanup management; never delete production PVs/PVCs to "test."
- Local PV setups may use an external local static provisioner to create PV objects; do not confuse it with a dynamic CSI volume provisioner.

### 5.4 CSI topology and `allowedTopologies`

A CSI driver's StorageClass can restrict where volumes are provisioned:

```yaml
# Conceptual snippet only; DO NOT use verbatim as a real StorageClass.
provisioner: REPLACE_WITH_SUPPORTED_CSI_DRIVER_NAME
volumeBindingMode: WaitForFirstConsumer
allowedTopologies:
  - matchLabelExpressions:
      - key: REPLACE_WITH_CSI_TOPOLOGY_KEY
        values:
          - REPLACE_WITH_ALLOWED_TOPOLOGY_VALUE_A
          - REPLACE_WITH_ALLOWED_TOPOLOGY_VALUE_B
```

Here, `allowedTopologies` limits the topologies the provisioner may choose from. However, the **topology key must match the real CSI driver**. Not all CSI drivers use `topology.kubernetes.io/zone`; some use custom keys.

Node eligibility is formed by the **intersection** of:

1. Nodes eligible by Pod selector/affinity, taints/tolerations, CPU/RAM, topology spread, and other volumes;
2. Topologies allowed by the CSI driver and StorageClass;
3. Existing PVs, capacity/quotas, and attachability;
4. Cluster scheduler/admission policies.

An overly narrow `allowedTopologies` can leave zero eligible nodes, even if ample disks/capacity exist in other zones.

### 5.5 Where is CSI topology published?

In CSI-enabled clusters, you may encounter:

- `CSIDriver`: describes driver-level capabilities;
- `CSINode`: per-node driver details, including topology keys advertised by the driver/node;
- `CSIStorageCapacity`: estimated capacity per topology published by certain drivers/deployments to assist the scheduler;
- `PV.spec.csi` and `PV.spec.nodeAffinity`: provisioned volume and its topology constraint.

These objects **are not interchangeable APIs**. `CSIStorageCapacity` is a scheduling hint where supported, not a guarantee that the backend will succeed immediately; capacity can change and provisioning can still fail.

Read-only commands if authorized:

```bash
kubectl get csidrivers
kubectl get csinodes
kubectl get csistoragecapacities -A
kubectl get storageclasses
```

Not every cluster exposes all of these objects, and RBAC may restrict access. If you lack cluster-scoped read permissions, ask the platform team instead of requesting `cluster-admin` for a lab.

## 6. The scheduler picks a node using both storage and compute

When a Pod uses a PVC, the scheduler evaluates more than CPU/RAM. It must also satisfy volume constraints before finalizing placement.

### 6.1 Factors that must align simultaneously

| Constraint | Example | Impact |
|---|---|---|
| Node selector / required affinity | Pod requires zone B. | Eliminates zone A nodes. |
| Taints and tolerations | Storage pool nodes carry a custom taint. | Pods without matching toleration are excluded. |
| CPU/RAM requests | Pod needs 2 CPU / 4Gi. | Nodes lacking allocatable resources are ineligible. |
| Topology spread | `whenUnsatisfiable: DoNotSchedule`. | Can exclude nodes even when storage fits there. |
| PVC/PV affinity | Bound PV allows only zone A. | Eliminates zone B nodes. |
| WFFC dynamic provisioning | CSI provisions only in certain zones. | Requires nodes where provisioning is supported. |
| Multiple PVCs | Two claims bound to PVs in two different zones. | No single node satisfies both unless cross-zone access exists. |
| Pod affinity/anti-affinity | Must co-locate or separate from other workloads. | Can conflict with volume topology. |
| Node readiness/capacity | Node `NotReady` or out of resources. | Cannot schedule/mount safely. |

**Key point:** WFFC **feeds Pod constraints into volume decisions**, but does **not** relax any other scheduling constraints.

### 6.2 Pod with multiple PVCs: needs topology intersection

Suppose a Pod must mount both `data-a` and `logs-b`:

- `data-a` is already Bound to a PV restricted to zone A;
- `logs-b` is already Bound to a PV restricted to zone B;
- neither volume can mount outside its respective zone.

Even with ample compute resources, no node can access both volumes. Switching one new PVC to WFFC will not move the already-Bound `data-a`. You must revise storage architecture, restore/replicate data, or safely adjust placement.

### 6.3 `ReadWriteOnce` does not mean "volume follows the Pod everywhere"

Access mode partially determines how a volume can be mounted:

| Access mode | API-level meaning | Must NOT infer |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume can be mounted read-write by one node at a time, per CSI/driver support. | That the Pod can attach on any node/zone, or only one Pod per node can use it. |
| `ReadWriteMany` (RWX) | Volume can be mounted read-write by multiple nodes if driver/storage supports. | That all drivers support it or concurrent app writes are automatically safe. |
| `ReadOnlyMany` (ROX) | Multiple nodes can mount read-only if supported. | That data can be written or switched to RWX. |
| `ReadWriteOncePod` (RWOP) | On supporting CSI/Kubernetes combinations, limits usage to one Pod per feature semantics. | That it replaces topology/zone limits or eliminates attach delays. |

RWO and RWOP do not move volumes across zones. For stateful workloads, also account for **attach/detach, fencing, and data consistency** when Pods reschedule after node failures.

### 6.4 The `spec.nodeName` trap: bypassing the scheduler

If a Pod uses a PVC from a WFFC StorageClass, **never set `spec.nodeName` to pin the Pod directly to a node** as a placement shortcut:

```yaml
# DO NOT use this example with WaitForFirstConsumer PVCs.
spec:
  nodeName: node-a
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: data-wffc
```

Setting `nodeName` directly causes the Pod to **bypass the standard scheduler**, whereas WFFC depends on the scheduler to pick a node and trigger volume binding/provisioning. The result can be a PVC stuck `Pending` indefinitely even though the Pod has a `nodeName`.

If you must target a specific node in a lab, use **`nodeSelector`** or required node affinity so the scheduler still participates:

```yaml
spec:
  nodeSelector:
    kubernetes.io/hostname: REPLACE_WITH_APPROVED_HOSTNAME_LABEL
```

**Never manually set `nodeName` or the `volume.kubernetes.io/selected-node` annotation** to force provisioning through. The `selected-node` annotation is managed by the scheduler/volume controllers and can be updated or removed on retries.

## 7. Asynchrony and Event messages

### 7.1 Two very different cases of PVC Pending

**Valid case:**

- `StorageClass.volumeBindingMode: WaitForFirstConsumer`;
- PVC newly created, **no Pod referencing it yet**;
- PVC Pending with an event like **waiting for first consumer to be created before binding**.

This is waiting as designed; do not "fix storage" by deleting the claim.

**Case needing investigation:**

- A consumer Pod exists and the scheduler evaluated it;
- Pod/PVC stays Pending for a prolonged period;
- Events report no matching PV, provisioning failures, or no node satisfying topology/capacity.

Inspect **both PVC and Pod events**, not just `kubectl get pvc`.

### 7.2 Common messages and follow-up questions

| Symptom/Reason | Next question to ask |
|---|---|
| `WaitForFirstConsumer` / waiting for first consumer | Does a consumer Pod exist yet? Does it reference the right PVC namespace/name? |
| `ExternalProvisioning` or waiting for a volume to be created | Is the class's CSI external-provisioner running, authorized, and supporting topology? |
| `ProvisioningFailed` | Are there capacity/quota errors, bad topology parameters, backend API/cloud credential failures, or unsupported access modes? |
| `FailedScheduling` / didn't find available persistent volumes to bind | Is there a static PV matching capacity/accessMode/class/nodeAffinity? |
| `volume node affinity conflict` | Which node/zone does the PV allow, and which node/zone does the Pod demand? |
| `node(s) had untolerated taint` | Does the Pod need a matching toleration or a different pool? |
| `Insufficient cpu/memory` | Even if volume fits, do nodes have enough compute allocatable? |
| `FailedAttachVolume` | PV/PVC is Bound, yet controller attach failed or is attached to another node? |
| `FailedMount` | Issue with CSI node plugin, filesystem, permissions, or volume preparation? |
| `Multi-Attach error` | RWO volume still attached to another node; investigate detach/fencing — never force-detach casually. |

Exact Reason/message wording depends on Kubernetes, CSI drivers, and versions. **Never treat a single event as the sole conclusion**: correlate Pod/PVC/PV timelines, nodes, authorized controller logs, and storage backend health.

### 7.3 What does the `selected-node` annotation mean?

In many WFFC dynamic provisioning flows, you may see an annotation on the PVC:

```text
volume.kubernetes.io/selected-node: <node-name>
```

It indicates the node chosen by the scheduler during provisioning; the volume provisioner uses this to create a volume in the matching topology. However:

- It may not appear during certain stages or static binding paths.
- It can change or disappear if the scheduler/provisioner retries.
- It is **not** a configuration field for application owners to set manually to steer nodes.
- It **does not** prove the PV has finished provisioning or the Pod has attached the volume.

Read it as a diagnostic signal alongside PVC events, PV `nodeAffinity`, and Pod scheduling.

## 8. Controlled lab: observing WFFC with a real StorageClass

> **Important prerequisite:** perform this lab only on an authorized cluster with a **real WFFC StorageClass** and a platform-prepared CSI driver or local PV. Never create a StorageClass with a fake CSI driver name, never provision public/production disks, and never delete claims containing real data. Provisioning volumes can incur charges or consume quotas.

### 8.1 Step 1 — Verify the right cluster and StorageClass

Read-only commands:

```bash
kubectl config current-context
kubectl version
kubectl get storageclasses
kubectl get nodes \
  -L topology.kubernetes.io/zone,kubernetes.io/hostname
kubectl get namespace storage-topology-lab
```

Inspect a class **approved by the platform team**:

```bash
# Replace <approved-wffc-storageclass> with a real StorageClass name.
kubectl get storageclass <approved-wffc-storageclass> -o yaml
```

Verify:

- `provisioner` is a real driver or prepared `no-provisioner`;
- `volumeBindingMode: WaitForFirstConsumer`;
- `allowedTopologies`, parameters, and accessModes match available resources;
- `reclaimPolicy` (`Delete` or `Retain`) so cleanup consequences are clear;
- `ResourceQuota`, encryption, minimum volume size, and cost rules;
- if static local PV, **a PV prepared by the platform must already exist** — never expect `no-provisioner` to create new volumes.

If the cluster lacks an eligible WFFC class, stop at the **conceptual analysis**; do not alter a shared StorageClass just to run the lab.

### 8.2 Step 2 — Prepare a dedicated namespace

If the lab namespace does not exist and you are authorized to create it:

```bash
kubectl create namespace storage-topology-lab
```

That is a **write operation**. If the namespace already exists or is shared, obtain owner approval before creating PVCs/Pods inside it. In strict quota environments, inspect quotas/limits first:

```bash
kubectl get resourcequota,limitrange -n storage-topology-lab
```

### 8.3 Step 3 — Create a WFFC PVC without a consumer yet

Save as `wffc-pvc.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: wffc-data
  namespace: storage-topology-lab
  labels:
    app.kubernetes.io/part-of: wffc-lab
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: REPLACE_WITH_APPROVED_WFFC_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
```

You must replace `REPLACE_WITH_APPROVED_WFFC_STORAGECLASS` with a **real, verified StorageClass**. A 1Gi claim works only if the driver/SC permits that size; providers may require larger minimums, quotas, or a different access mode.

Validate and apply if authorized:

```bash
kubectl apply --dry-run=server -f wffc-pvc.yaml
kubectl diff -f wffc-pvc.yaml

# WRITE COMMAND on lab cluster:
kubectl apply -f wffc-pvc.yaml

# Observe the claim BEFORE any consumer Pod exists:
kubectl get pvc wffc-data -n storage-topology-lab
kubectl describe pvc wffc-data -n storage-topology-lab
```

**Typical WFFC expectation:** the PVC is not Bound yet and stays `Pending`, with an event waiting for a consumer. If the claim binds immediately, do not assume WFFC is broken: inspect the actual class, whether a static PV was pre-bound or another consumer existed, and provisioner/controller behavior.

**Note:** server dry-run/`kubectl diff` does not actually provision storage; `kubectl diff` may exit with code 1 when changes are pending.

### 8.4 Step 4 — Create a consumer Pod constrained to a node via the scheduler

To observe topology, pick **a node permitted to run the Pod and mount that class**. Read the `kubernetes.io/hostname` label on the node, then replace the placeholder in the manifest. If you lack driver/zone details, let the scheduler pick an eligible node by **omitting `nodeSelector` completely**, rather than inventing a label.

Save as `wffc-consumer.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: wffc-consumer
  namespace: storage-topology-lab
  labels:
    app: wffc-consumer
spec:
  # Omit nodeSelector if no lab node was confirmed by the platform.
  # NEVER use spec.nodeName with WaitForFirstConsumer PVCs.
  nodeSelector:
    kubernetes.io/hostname: REPLACE_WITH_APPROVED_NODE_HOSTNAME_LABEL
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "WFFC consumer started"
          echo "lab-data" > /data/check.txt
          cat /data/check.txt
          exec sleep 3600
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          memory: 128Mi
      volumeMounts:
        - name: data
          mountPath: /data
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: wffc-data
```

**Important:**

- `nodeSelector` is a **scheduler filter**, not bypassing the scheduler.
- `REPLACE_WITH_APPROVED_NODE_HOSTNAME_LABEL` must be replaced; otherwise the Pod stays `Pending` because no node matches that label.
- The Pod uses PVC `wffc-data` in the **same namespace**. Do not reference a PVC from another namespace in a standard Pod volume.
- Uses minimal image/memory for the lab; some StorageClasses/CSI drivers do not support `fsGroup` or require specific volume permission handling. If `Permission denied` occurs, inspect `CSIDriver`/fsGroup behavior and mount policy — **never make the Pod privileged**.
- `busybox:1.36` is an illustrative image; on restricted clusters, use an approved/digest-pinned image and matching `securityContext`.
- Never add `hostPath` or `hostNetwork` to "work around" storage topology errors.

### 8.5 Step 5 — Server dry-run, apply, and observe binding

```bash
kubectl apply --dry-run=server -f wffc-consumer.yaml
kubectl diff -f wffc-consumer.yaml

# WRITE COMMAND, strictly in the lab namespace:
kubectl apply -f wffc-consumer.yaml

# Observe Pod/PVC states:
kubectl get pod wffc-consumer -n storage-topology-lab -o wide
kubectl get pvc wffc-data -n storage-topology-lab
kubectl describe pod wffc-consumer -n storage-topology-lab
kubectl describe pvc wffc-data -n storage-topology-lab
kubectl get events -n storage-topology-lab \
  --sort-by=.metadata.creationTimestamp
```

**Expected success:**

1. The scheduler finds a suitable node and provisioning/binding processes the claim.
2. The PVC transitions from `Pending` to `Bound` against a PV.
3. The Pod receives `spec.nodeName` from the scheduler and transitions to `Running` once CSI attach/mount succeeds.
4. Container logs record and read `lab-data` at `/data/check.txt`.

**If the Pod stays Pending:** do not immediately switch StorageClasses or delete the PVC. Read events to see whether it hit compute scheduling limits, no matching PV, topology conflicts, insufficient capacity, or provisioner errors.

### 8.6 Step 6 — Compare Pod node against PV topology

Read-only commands:

```bash
# Node chosen by the scheduler for the Pod:
kubectl get pod wffc-consumer -n storage-topology-lab \
  -o jsonpath='{.spec.nodeName}{"\n"}'

# Bound PV:
kubectl get pvc wffc-data -n storage-topology-lab \
  -o jsonpath='{.spec.volumeName}{"\n"}'

# Inspect selected-node annotation if still present:
kubectl get pvc wffc-data -n storage-topology-lab \
  -o jsonpath='{.metadata.annotations.volume\.kubernetes\.io/selected-node}{"\n"}'

# Full PVC YAML:
kubectl get pvc wffc-data -n storage-topology-lab -o yaml
```

After retrieving the actual PV name from `.spec.volumeName`, if authorized to read cluster-scoped PVs:

```bash
# Replace <bound-pv-name> with the value of PVC.spec.volumeName.
kubectl get pv <bound-pv-name> -o yaml
kubectl describe pv <bound-pv-name>
```

Compare:

| Field | Question |
|---|---|
| `Pod.spec.nodeName` | Which node is the Pod running on? |
| `Node.metadata.labels` | Which zone/rack/topology does that node belong to per driver? |
| `PVC.spec.volumeName` | Which PV is the PVC bound to? |
| `PV.spec.nodeAffinity` | Which node labels does the PV require? |
| `StorageClass.allowedTopologies` | Which topologies may the dynamic provisioner choose? |
| `PVC.metadata.annotations["volume.kubernetes.io/selected-node"]` | Is the tentatively selected node visible during provisioning? |
| `PV.spec.csi.driver` | Which driver manages the volume (if CSI PV)? |

**Do not expect every PV to have `nodeAffinity`**: some network storage mounts across multiple zones/nodes without comparable zone restrictions. For local PVs or zonal block disks, affinity/topology is crucial.

### 8.7 Step 7 — Verify the small file and PVC/PV lifecycle

Once the Pod is Running:

```bash
kubectl logs wffc-consumer -n storage-topology-lab -c writer
kubectl exec -n storage-topology-lab wffc-consumer -c writer -- \
  cat /data/check.txt
```

Do not load real data into the lab volume; the file holds only the string `lab-data`. PVCs/PVs are not backups, and reclaim policies do not protect data if cloud/backend deletes the volume per policy.

**Distinguish from `emptyDir`:** data on a PV/PVC can survive **Pod replacement** if the same PVC is validly reused and the storage backend preserves the data. However, if the volume has `reclaimPolicy: Delete` and the PVC is deleted, the backing volume may also be deleted by reclamation.

### 8.8 Step 8 — Controlled cleanup

First, inspect the PV/class reclaim policy:

```bash
kubectl get storageclass <approved-wffc-storageclass> -o yaml
kubectl get pvc wffc-data -n storage-topology-lab -o yaml
```

The first command requires substituting the exact StorageClass used. For a Bound PVC, inspect `PV.spec.persistentVolumeReclaimPolicy` and related finalizers if authorized.

Then, **strictly for lab resources confirmed to hold no data worth keeping**, delete the Pod first:

```bash
# WRITE COMMAND in lab:
kubectl delete pod wffc-consumer -n storage-topology-lab \
  --ignore-not-found
```

**Delete the PVC only after the storage owner confirms the volume/data may be destroyed** and you understand `Delete`/`Retain` consequences:

```bash
# WRITE COMMAND: may delete the backing volume when reclaimPolicy=Delete.
kubectl delete pvc wffc-data -n storage-topology-lab \
  --ignore-not-found
```

Do not delete cluster-scoped PVs, StorageClasses, or environment CRDs/drivers/controllers. With `Retain`, the backing PV/volume may remain and require separate cleanup per runbook to avoid leaked resources and charges.

## 9. Topology failure analysis lab without intentionally provisioning bad volumes

There is no need to create two cross-zone PVCs just to "prove" a conflict in the cloud: doing so provisions real disks incurring cost. Use hypothetical scenarios to analyze instead.

### 9.1 Case A — Immediate creates disk in zone A

| Factor | Value |
|---|---|
| StorageClass | `Immediate`, zonal CSI block. |
| PVC | Created before Pod; PV `Bound` in zone A. |
| Pod | `nodeSelector` restricts to zone B. |
| Result | Pod `Pending` because no node satisfies both PV `nodeAffinity` and Pod selector. |

**Proper resolution:**

- Confirm the volume is truly restricted to zone A via PV/`nodeAffinity`/driver docs.
- If running the Pod in zone A is acceptable, update placement via change review.
- If the Pod must run in zone B, provision storage in the right topology and **safely migrate/restore data**; never edit affinity metadata to fake attachability.
- For **new, empty** claims, select an appropriate WFFC StorageClass from the start.

### 9.2 Case B — WFFC, yet no eligible nodes exist

| Factor | Value |
|---|---|
| StorageClass | WFFC, CSI has capacity only in zone A. |
| Pod | Requires zone B and high CPU. |
| PVC | `Pending` because it cannot provision yet. |
| Result | Pod `Pending`; scheduler finds no compatible node/topology. |

This is **not** simply WFFC "waiting too long." Inspect `allowedTopologies`, PV/driver capacity, and Pod compute constraints. Switching to Immediate might bind the PVC in A **while the Pod still cannot schedule in B**, merely masking the symptom.

### 9.3 Case C — Local PV available on Node A

| Factor | Value |
|---|---|
| StorageClass | `kubernetes.io/no-provisioner`, WFFC. |
| PV | Static local PV with `nodeAffinity` to Node A. |
| Pod | Allowed to run only on Node B. |
| Result | No local PV satisfies Node B; Pod/PVC stay Pending. |

Never delete `nodeAffinity` from a local PV to "reuse the volume on Node B." Create/prepare a real PV on Node B or adjust placement under control.

### 9.4 Case D — Pod specifies `nodeName`

A Pod has `spec.nodeName: node-a` in its manifest and an unbound WFFC PVC. It may skip the scheduler, preventing delayed binding from firing and leaving the PVC waiting indefinitely.

**Fix:** remove `spec.nodeName` from the **Pod template**, switch to `nodeSelector`/affinity, and recreate the Pod per procedure. **Do not** patch `Pod.spec.nodeName` directly on a running Pod; that field and Pod update rules have strict restrictions.

### 9.5 Case E — Claim Bound, Pod hits `FailedAttachVolume`

This normally occurs **after scheduling**:

- A node was selected and the PV/PVC are Bound.
- The CSI attach/detach controller or node plugin fails to complete attachment.
- Causes can include the volume still attached to another node (RWO), cloud quotas, IAM permissions, driver failures, or node/network errors.

WFFC cannot fix all attach failures. Separate **pre-scheduling node topology conflicts** from **post-scheduling attach/mount errors** to troubleshoot the right component.

## 10. Diagnostic runbook for Pending PVC/Pod

### 10.1 First steps: right context and right resources

```bash
kubectl config current-context
kubectl get storageclasses
kubectl get pvc -n storage-topology-lab
kubectl get pods -n storage-topology-lab -o wide
kubectl get events -n storage-topology-lab \
  --sort-by=.metadata.creationTimestamp
```

Next, inspect the exact claim and consumer:

```bash
kubectl describe pvc wffc-data -n storage-topology-lab
kubectl describe pod wffc-consumer -n storage-topology-lab
kubectl get pvc wffc-data -n storage-topology-lab -o yaml
kubectl get pod wffc-consumer -n storage-topology-lab -o yaml
```

**Diagnostic checklist:**

1. Which `storageClassName` does the claim specify? Does that class exist, and what is its `volumeBindingMode`?
2. Does a consumer Pod actually reference that claim in the **same namespace**?
3. Is the Pod managed by the scheduler, or was `spec.nodeName` hardcoded?
4. Do the Pod's `nodeSelector`/affinity/taints/tolerations leave zero eligible nodes?
5. Is the PVC Bound? If Bound, does the PV's `nodeAffinity` conflict with nodes?
6. For dynamic WFFC, does the CSI provisioner support topology/capacity, and is `allowedTopologies` valid?
7. For static local PVs, does a PV exist matching capacity/class/access mode/`nodeAffinity`?
8. If the PV is Bound and Pod scheduled, is the error in **attach/mount/image/permissions**?
9. Do other volumes in the same Pod introduce topology conflicts or Multi-Attach?
10. Do `reclaimPolicy`/costs/data allow replacing the PVC/PV? If not, halt before deleting anything.

### 10.2 Common failure matrix

| Symptom | Hypothesis | Action |
|---|---|---|
| WFFC PVC Pending, no Pod | Normally waiting for first consumer. | Do not delete claim; create Pod as planned. |
| WFFC PVC Pending, Pod Pending with no candidate nodes | Pod selector/taint/resources and topology do not intersect. | Read `FailedScheduling`; inspect node labels/compute/storage. |
| PVC Pending, repeated `ExternalProvisioning` events | Provisioner unable to create volume or waiting on matching request. | CSI controller events/logs per permissions, class, `selected-node`. |
| `ProvisioningFailed` / no capacity | Backend quota/capacity/`allowedTopologies` or invalid parameters. | StorageClass/CSI backend/capacity; do not relax security. |
| PV Bound in zone A, Pod requires B | `volume node affinity conflict`. | Adjust placement or migrate data/volume to the right zone. |
| Local PV has `nodeAffinity`, Pod scheduled elsewhere | Static PV cannot follow to another node. | Consider `nodeSelector` for the PV's node or add another physical PV. |
| Pod has `spec.nodeName`, WFFC PVC Pending | Scheduler bypassed. | Remove `nodeName`; use `nodeSelector`/required affinity via controller. |
| Pod `Pending` even though volume zone fits | Insufficient CPU/RAM, taints/anti-affinity, topology spread. | Read events rather than looking only at PVC. |
| `FailedAttachVolume` after PVC Bound | CSI attach, Multi-Attach, cloud API, quota, or node issue. | Attach/detach status, driver logs, node; never force-detach casually. |
| `FailedMount` after Pod scheduled | CSI node plugin/filesystem/permissions. | Pod events, CSI node health, driver docs. |
| WFFC creates PV in unintended zone | Pod placement/`selected-node`, topology key, or CSI config. | Compare Pod node, PV `nodeAffinity`, StorageClass `allowedTopologies`. |
| New PVC gets unexpected class | Default StorageClass or typo in `storageClassName`. | Inspect `PVC.spec.storageClassName` and default class annotations. |
| PVC deleted and PV disappears immediately | `reclaimPolicy: Delete`. | Check backups/retention; never assume undo exists. |
| PVC Bound yet Pod cannot write | FS ownership, `mountOptions`, `volumeMode`, `readOnly`, or app bug. | Kubelet events, `fsGroup`/permissions, Pod `securityContext`. |

### 10.3 Distinguish StorageClass fields from PVC fields

- `volumeBindingMode` is a **StorageClass** field, never placed in `PVC.spec` or `Pod.spec.volumes[]`.
- `allowedTopologies` is a provisioning property on **StorageClass**; **PV** `nodeAffinity` restricts which nodes can use a specific volume.
- `storageClassName` on a PVC names the requested class; omitting it can receive the **default StorageClass** via admission, **different** from `storageClassName: ""` requesting no class in certain static binding workflows.
- `PVC.spec.volumeName` names a specific PV to bind when pre-binding; if misused, it can bypass optimal topology-aware PV selection. Never use pre-binding to override scheduler constraints.
- Modifying shared StorageClasses/PVCs is not a safe way to fix topology errors; many fields are immutable, and existing volumes **do not change zones automatically** when metadata is edited.

### 10.4 "Scheduler finished deciding" still does not mean the app is serving

After the PVC is Bound and the Pod gets a node:

1. Volume attach must succeed if required by the driver.
2. Kubelet/CSI node plugin must mount the filesystem/volume.
3. Pod `securityContext`/`fsGroup` and mount options must match.
4. Container image must pull and start.
5. App must read/write data and pass readiness.
6. Service/EndpointSlice/networking must route to Ready Pods for clients.

Never declare a production workload healthy based solely on `PVC Bound`. Monitor Pod conditions, events, app logs, and live probes.

## 11. Safe design for Deployments, StatefulSets, and CronJobs

### 11.1 Deployment with one RWO PVC

If a Deployment has multiple replicas sharing **one RWO PVC**, behavior depends on the storage driver and replica placement. RWO usually lets one **node** mount read-write at a time, not necessarily restricting to one Pod on that node.

Pods on **different nodes** can hit Multi-Attach or scheduling conflicts sharing the same PVC. Before scaling:

- Confirm whether the app is safe for multiple processes reading/writing the same filesystem.
- Verify the appropriate accessMode (RWX, or RWOP if single-Pod exclusivity is required and driver-supported).
- For stateful workloads with per-replica state, prefer StatefulSet `volumeClaimTemplates` so each ordinal gets its own PVC.
- Account for concurrency, `PodDisruptionBudget`, node failures, and attach/detach delays during rollouts.

### 11.2 StatefulSet and volumeClaimTemplates

A StatefulSet creates PVCs per template for each Pod, keeping each replica/ordinal's data lifecycle clearer. However:

- Each PVC/PV can become pinned to a specific zone/node after binding.
- When a Pod is replaced, the scheduler must find a node compatible with the **existing PV** — WFFC does not re-provision a different volume just because the StorageClass uses WFFC.
- If a node/zone goes down, the **PVC stays Bound** while the Pod stays Pending.
- WFFC **aligns initial provisioning** with placement; it does not automatically move data after a zone disaster.

For high availability, use cross-zone replication/storage policies, snapshots/backups, and recovery drills; `volumeBindingMode` **does not replace DR**.

### 11.3 Short-lived CronJobs/Jobs

Jobs spawn Pods on a schedule. With a WFFC PVC used solely by a Job:

- The claim may sit Pending between Job runs if no consumer exists.
- When the Job Pod is created, the scheduler triggers topology-aware binding/provisioning.
- Once the Job finishes, if the PVC/PV keeps data, retention and reclaim must be managed.
- If multiple concurrent Jobs share one RWO PVC, evaluate access modes, node scheduling, and consistency — never assume parallel mounts will work cleanly.

### 11.4 Autoscaling and topology

HPA adding replicas does not automatically expand volumes or turn PVs multi-zone. Cluster Autoscaler adding nodes also cannot convert a PV bound in zone A into a zone B volume.

If the scheduler finds no node for a WFFC volume, Cluster Autoscaler may or may not resolve it depending on node group templates, CSI capacity/topology, and integration. Never promise "adding nodes guarantees PVCs will bind."

## 12. Operating StorageClasses and data lifecycles

### 12.1 What do StorageClass options affect?

| Field | Meaning | Warning |
|---|---|---|
| `provisioner` | Driver/backend creating dynamic PVs or `no-provisioner`. | Never use dummy names; not every driver supports topology. |
| `volumeBindingMode` | `Immediate` or `WaitForFirstConsumer`. | Choose at class design time; do not expect editing old classes to move bound PVs. |
| `allowedTopologies` | Restricts where provisioning may occur. | Keys and values must match real CSI topology; never guess zones. |
| `parameters` | Driver-specific volume config (type, filesystem, encryption...). | Implementation-specific; may encode zone, performance, or cost limits. |
| `reclaimPolicy` | `Delete` or `Retain` for dynamic PVs from the class. | Can delete backing volumes/data when PVCs are deleted. |
| `allowVolumeExpansion` | Permits PVC expansion requests if driver supports. | Does not auto-resize volumes when Pods fill up; does not change zones. |
| `mountOptions` | Mount options for volumes. | Invalid options cause mount failures. |
| Default StorageClass annotation | Class assigned when PVCs omit class per admission. | Multiple defaults or changing defaults require consistent governance. |

**Never edit a shared production StorageClass directly** to experiment with WFFC. StorageClass fields have immutability constraints; even when creating a new class, existing Bound PVCs/PVCs do not switch class/mode/topology automatically. Standard practice:

1. Create a **new version-controlled StorageClass**.
2. Point **new** workloads/claims to the new class.
3. For existing data, plan snapshots/backups/restores, replication, or driver-supported migration.
4. Soak test before broad rollout, with a rollback plan to prevent data loss.

### 12.2 WFFC and data protection are different problems

WFFC protects **initial placement/provisioning decisions** against topology conflicts; it **does not** replace:

- Backups, snapshots, and restores/PITR.
- Multi-zone replication or distributed storage.
- Encryption-at-rest/in-transit provided by the driver/backend.
- Safe fencing/attach procedures when nodes die.
- Controls around PVC/PV deletion, `reclaimPolicy`, and finalizers.
- Application self-healing, readiness, and data consistency.

A WFFC zonal disk provisioned cleanly in zone B can still become unavailable if **all of zone B goes down**. Having a multi-zone cluster does not automatically mean multi-zone storage.

### 12.3 Safe change and testing workflow

Before changing StorageClasses or scheduling constraints:

1. Identify all PVCs/PVs/Pods/StatefulSets using the current StorageClass.
2. Inventory actual **physical data locations and topology**, capacity/quotas, `accessModes`, and `reclaimPolicy`.
3. Analyze node pools, zones, Pod affinity/taints, and co-mounted volumes.
4. Evaluate falling back to original nodes/zones or restoring into another region.
5. Test with dummy data and new claims in a lab namespace; never delete production volumes.
6. Measure PVC Pending → Bound, Pod Pending → Running, attach/mount, and readiness times.
7. Inspect scheduler/CSI events and rare errors like provision retries or insufficient capacity.
8. Sync changes in Helm/GitOps sources of truth to prevent manual patch drift.
9. Prepare data-level rollback/DR, not just manifest rollback.
10. Track storage capacity/cost and orphaned resources after cleanup.

## 13. Scenario exercises

### Scenario A — WFFC PVC Pending before creating a Pod

You create claim `report-data` using a WFFC StorageClass. After a few minutes, `kubectl get pvc` still shows Pending and an event says waiting for first consumer.

**Question:** Should you delete the PVC or switch to Immediate?

**Hint:** Not yet. That may be the intended WFFC semantics. Verify the actual class and wait for a valid consumer Pod to be evaluated by the scheduler; reassess status after creating the Pod.

### Scenario B — Immediate PV in zone A and Pod requiring zone B

A PVC bound to a PV with `nodeAffinity` zone A. The Pod requires `nodeSelector` zone B and stays Pending.

**Question:** Can you edit `PV.spec.nodeAffinity` to zone B so it runs?

**Hint:** No. Metadata cannot move a physical disk; either update Pod placement if valid, or provision a new volume in the right zone and migrate/restore data.

### Scenario C — WFFC with a Pod specifying `spec.nodeName`

A WFFC claim waits indefinitely while the Pod YAML sets `nodeName: worker-3`.

**Question:** Why does pinning the node prevent binding from progressing?

**Hint:** The Pod bypasses the scheduler, which WFFC relies on for node selection and provisioning. Remove `nodeName`, use `nodeSelector`/required affinity in the template, and recreate the Pod properly.

### Scenario D — Local PV with nodeAffinity to a failed node

A StatefulSet Pod needs a PVC Bound to a local PV on Node X. Node X dies while other nodes have spare CPU/RAM.

**Question:** Will WFFC automatically move the volume to Node Y?

**Hint:** No. The PV is already Bound and local data resides solely on Node X. You need DR/replication/restores or replacement storage; never delete the old PV blindly.

### Scenario E — Pod needs two PVCs in two zones

PVC A only attaches in zone 1, PVC B only attaches in zone 2. The Pod must mount both.

**Question:** Why won't adding nodes in zone 1 solve this?

**Hint:** No single node satisfies the **topology intersection** of both PVs if each attaches strictly to its own zone. A different storage/placement architecture is needed.

### Scenario F — CSIStorageCapacity shows free space, yet ProvisioningFailed occurs

The scheduler selects a viable node and `selected-node` is populated, yet the CSI backend reports quota exceeded.

**Question:** Is capacity signaling a guarantee that provisioning will succeed?

**Hint:** No. It is an asynchronous estimate depending on the driver. Check backend quotas, driver events, and real capacity with proper retries; never edit PV `nodeAffinity`.

### Scenario G — New WFFC StorageClass exists, yet old StatefulSet remains Pending

The platform team creates a new WFFC StorageClass. An older StatefulSet has a PVC Bound to a zone A PV, and its Pod is now required in zone B.

**Question:** Why doesn't changing the class name in the template move old data?

**Hint:** Old PV/PVCs are already bound and are not re-provisioned merely because a new class exists. Plan data migration/restore and claim lifecycle updates.

### Scenario H — `FailedAttachVolume` after PVC Bound

The Pod has a scheduler-assigned `nodeName` and the PVC is Bound, yet the Pod fails to start with `Multi-Attach error`.

**Question:** Is this "waiting for first consumer"?

**Hint:** No. The volume is already bound; the failure is in attach/detach or storage access. Check RWO, the old node, CSI controller, fencing, and detach timing.

### Scenario I — Confusing `storageClassName: ""` with omitting the field

A claim intended to bind a static PV has its `storageClassName` line removed from YAML in a cluster with a default StorageClass.

**Question:** What can happen?

**Hint:** Admission may assign the default class, triggering dynamic provisioning unexpectedly. To opt out of classes in static scenarios, understand `storageClassName: ""` semantics rather than treating empty string and omitted as equivalent.

### Scenario J — Deleting lab PVC causes real disk to vanish

A StorageClass uses `reclaimPolicy: Delete`, and an operator deletes a PVC thinking it only removes a Kubernetes metadata object.

**Question:** What checks are required before cleanup?

**Hint:** PV reclaim policy, backing volume ownership, finalizers, retained/backed-up data, CSI deletion behavior, cloud cost, and owner approval.

## 14. Self-check questions

1. Which values can `StorageClass.volumeBindingMode` take?
2. Is `volumeBindingMode` declared on StorageClass, PVC, or Pod?
3. When does `Immediate` normally bind/provision?
4. What phase does WFFC typically keep a PVC in when no consumer Pod exists yet?
5. Does WFFC require the Pod to be `Running` before the PVC becomes `Bound`?
6. Which constraints must the scheduler evaluate when a Pod uses a PVC?
7. Why can `Immediate` create a volume in the wrong zone for a Pod?
8. How does WFFC reduce topology conflicts in dynamic CSI provisioning?
9. How does `PV.spec.nodeAffinity` differ from `StorageClass.allowedTopologies`?
10. Why shouldn't `allowedTopologies` use guessed zone keys?
11. Can WFFC be used with static local PVs? Who creates the PV?
12. Does `kubernetes.io/no-provisioner` automatically create a volume when a Pod appears?
13. Why is `spec.nodeName` dangerous with WFFC PVCs?
14. What is the difference between `nodeName` and `nodeSelector` in the WFFC example?
15. What does the `volume.kubernetes.io/selected-node` annotation reflect?
16. If a PVC is already Bound yet the Pod isn't Running, which steps remain incomplete?
17. Does a PVC Bound to a zone-A-only PV move zones automatically when the Pod requests zone B?
18. When a Pod uses multiple PVCs, how must the scheduler handle them?
19. Does `CSIStorageCapacity` guarantee a volume can be created?
20. Does `ReadWriteOnce` mean every PVC allows only one Pod?
21. When is `ReadWriteOncePod` used, and what support must be checked?
22. Why doesn't WFFC replace snapshots, backups, or DR?
23. What consequence does `reclaimPolicy: Delete` have when deleting a PVC?
24. If a new StorageClass uses WFFC, do old Bound PVCs automatically switch PVs?
25. Which conditions keep a Pod Pending even when PV topology matches?
26. Why might you keep `Immediate` instead of applying WFFC to every StorageClass?
27. How does a Pod having `nodeName` populated by the scheduler differ from declaring `nodeName` pre-scheduling?
28. In a StatefulSet, which claim creations does WFFC primarily influence?
29. When is `FailedAttachVolume` not a binding mode error?
30. In the lab, which commands reveal the Pod's node, the PVC's PV name, and PV `nodeAffinity`?

**Short answers:** (1) `Immediate`, `WaitForFirstConsumer`. (2) StorageClass. (3) When the PVC is created/observed, before knowing the Pod. (4) Pending, which can be normal. (5) No, the scheduler coordinates binding before the Pod actually runs. (6) CPU/RAM, affinity/taints, topology, PV/PVC, other volumes. (7) Provisions before Pod constraints are known. (8) Picks a compatible node first, then provisions/binds in that topology. (9) PV restricts usage of a specific volume; class restricts provisioning regions. (10) CSI drivers can use custom topology keys. (11) Yes; PVs are typically pre-created statically. (12) No. (13) Bypasses the scheduler. (14) `nodeSelector` still goes through the scheduler. (15) Tentatively selected node for provisioning, not proof of volume mount. (16) Attach/mount, image pull, app startup, readiness. (17) No. (18) Intersection of all volumes' constraints. (19) No, it may be stale or hit quotas. (20) No; RWO semantics are node-scoped. (21) When restricting to one Pod with CSI/cluster support. (22) Does not copy or replicate volumes. (23) May delete backing storage. (24) No. (25) Taints/resources/affinity/CSI attach/app issues. (26) Network storage independent of placement or needing pre-provisioning. (27) Post-scheduler `nodeName` is scheduler output; pre-scheduler bypasses scheduling. (28) When new unbound PVCs are created for ordinals. (29) When the claim is already Bound and attachment fails. (30) `kubectl get pod -o wide`, `get pvc -o jsonpath`, `get pv -o yaml`.

## Official Documentation References

- [Kubernetes: Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/) — `volumeBindingMode`, `allowedTopologies`, provisioner, reclaim policy, and mode selection.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PV/PVC, binding, access modes, `nodeAffinity`, and reclaim.
- [Kubernetes: Local Persistent Volume](https://kubernetes.io/docs/concepts/storage/volumes/#local) — `local` volumes, `nodeAffinity`, and WFFC StorageClasses.
- [Kubernetes: CSI Volume Drivers](https://kubernetes.io/docs/concepts/storage/volumes/#csi) — CSI drivers, attach/mount, and lifecycle.
- [Kubernetes: CSIStorageCapacity](https://kubernetes.io/docs/concepts/storage/storage-capacity/) — capacity data assisting scheduling where implemented by drivers.
- [Kubernetes: Assign Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/) — `nodeSelector`, affinity, and placement constraints.
- [Kubernetes: Pod Scheduling Readiness](https://kubernetes.io/docs/concepts/scheduling-eviction/pod-scheduling-readiness/) — Pod-level scheduling readiness gates, **distinct** from WFFC storage.
- [Kubernetes: Debugging Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-pods/) — analyzing Pending Pods, events, and schedule/attach/mount errors.
- [Kubernetes: StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/) — per-replica PVCs and stateful data.
- [Kubernetes: Dynamic Volume Provisioning](https://kubernetes.io/docs/concepts/storage/dynamic-provisioning/) — dynamic PV creation and StorageClasses.

## Conclusion

**`volumeBindingMode` determines when volumes are bound/provisioned, whereas topology determines where the real volume can be used.** With `Immediate`, claims can bind before any Pod exists, risking zonal disks being created in a zone incompatible with the subsequent Pod. With **`WaitForFirstConsumer`**, PVCs can stay **`Pending` normally** until the scheduler evaluates a consuming Pod, combining Pod/node/storage constraints to select a PV or provision a matching volume. That **does not** mean the Pod must be Running before the PVC is Bound, nor does it guarantee the driver has spare capacity. PV `nodeAffinity`, CSI topology, `StorageClass.allowedTopologies`, and scheduler constraints must all be evaluated together; specifically **avoid `spec.nodeName`** because it bypasses the scheduler WFFC depends on. When troubleshooting, inspect **StorageClass → PVC events → Pod FailedScheduling → PV nodeAffinity/CSI topology → attach/mount → application**, never deleting PVCs/PVs or faking node labels without understanding the data and reclaim policy. This foundation enables operating stateful workloads safely across multiple nodes and zones.
