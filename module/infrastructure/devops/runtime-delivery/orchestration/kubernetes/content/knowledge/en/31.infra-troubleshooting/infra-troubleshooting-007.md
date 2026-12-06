# PVC Pending, Volume Fails to Attach, or Volume Fails to Mount

A Pod may fail to start even when its image, command, and application configuration are all valid. Sometimes the cause lies in an unprovisioned **PersistentVolumeClaim (PVC)**, a **bound volume that fails to attach to the Node**, or a **successfully attached volume that kubelet cannot mount into the container**. All three failures can surface as Pod `Pending` or `ContainerCreating`, yet they belong to different stages of the storage path.

This lesson belongs to the **Infrastructure Troubleshooting** chapter in the Kubernetes module. The objective is to inspect desired state and actual state across Pod, PVC, PersistentVolume (PV), StorageClass, Node, and CSI driver; isolate errors across provisioning, binding, scheduling, attach, and mount; distinguish API/controller errors from storage backend or kubelet issues; and choose operational actions that are **safe for data**. In the examples, `app` is a sample namespace, `data-reports-0` is a PVC, `reports-0` is a Pod, and `worker-2` is a Node. Substitute real resources when practicing.

## 1. Mental Model: A Volume Traverses Multiple Layers

For a Pod using persistent storage, the typical journey is:

```mermaid
flowchart LR
    A["Pod references PVC"] --> B["PVC: requests size, access mode, StorageClass"]
    B --> C{"Binding / Provisioning"}
    C -->|Success| D["PV Bound: represents provisioned volume"]
    C -->|Error| E["PVC Pending; check SC, provisioner, topology"]
    D --> F["Scheduler selects eligible Node"]
    F --> G{"Attach if required by driver"}
    G -->|Error| H["FailedAttachVolume; check Node, VolumeAttachment, backend"]
    G -->|Success or attach not needed| I["Kubelet/CSI stage, publish, and mount"]
    I -->|Error| J["FailedMount; check CSI Node, filesystem, permissions, and mount options"]
    I -->|Success| K["Container can start and use volume"]
```

In real deployments, the order of **binding and scheduling depends on `volumeBindingMode`**. With `Immediate`, the system attempts to provision/bind the PVC right away. With `WaitForFirstConsumer`, the system waits for a consuming Pod so the scheduler can factor in topology before selecting or provisioning a volume. Some drivers do not require a *controller attach* step, so no `VolumeAttachment` object is created; do not conclude a volume is broken simply because that object is absent.

### 1.1. Resources and components you must distinguish

| Component | Role | How to Inspect |
| --- | --- | --- |
| **Pod** | Declares required volumes via `spec.volumes[].persistentVolumeClaim.claimName` and mounts them into containers | `kubectl describe pod`, `kubectl get pod -o yaml` |
| **PVC** | Storage request specifying size, access mode, volume mode, and storage class in a **namespace** | `kubectl get/describe pvc -n app` |
| **PV** | Cluster-scoped resource representing a volume; carries `claimRef`, `capacity`, `accessModes`, and optional `nodeAffinity` | `kubectl get/describe pv` |
| **StorageClass (SC)** | Configures the provisioner/CSI driver, backend parameters, reclaim policy, and binding mode | `kubectl get/describe storageclass` |
| **CSI controller / external-provisioner / external-attacher** | Creates volumes and coordinates attach/detach depending on driver | PVC/PV Events, controller logs if authorized |
| **VolumeAttachment** | Tracks PV-to-Node attach requests for CSI drivers requiring attach | `kubectl get/describe volumeattachments` |
| **CSI node plugin / kubelet** | Stages/publishes volumes, mounts them into Pods, and cleans up on termination | Pod Events, kubelet/CSI node logs if authorized |
| **Storage backend** | Underlying volume, storage pool, quotas, IAM/identity permissions, attach API, live health | Storage platform dashboards/metrics/logs |

**A `Bound` PVC only proves the claim is paired with a PV.** It does not guarantee the backend is healthy, the volume is attached to the right Node, the filesystem is readable, or the application has write permission on the mount directory. Similarly, Pod `ContainerCreating` can be blocked on image pull, network sandbox setup, or volume mount; read Events to identify the exact cause.

### 1.2. Distinguish symptoms from the start

| Symptom | Area to Check First | What Cannot Yet Be Concluded |
| --- | --- | --- |
| PVC `Pending`, no PV bound | StorageClass, PVC Events, provisioner, PV matching, binding mode | Cannot conclude a kubelet mount bug |
| PVC `Bound`, Pod `Pending`, `FailedScheduling` | Nodes, topology/zone, PV node affinity, taints, Node resources | Does not prove an attach failure |
| PVC `Bound`, Pod `ContainerCreating`, `FailedAttachVolume` | VolumeAttachment, CSI controller, Node/backend, multi-attach | Does not mean the PVC needs to be recreated |
| PVC `Bound`, Pod `ContainerCreating`, `FailedMount` | CSI node, kubelet, filesystem, mount options, Secrets/permissions | Not automatically a provisioning error |
| Pod running yet app reports `Permission denied` | UID/GID, `fsGroup`, file permissions, SELinux, backend policy | Mount may have already succeeded |
| Old Pod `Terminating`, new Pod hits `Multi-Attach` | Old Node, leases/fencing, attach/detach, StatefulSet/PVC | Force-deleting the old Pod is not necessarily safe |

## 2. Initial Evidence Collection Workflow

Before editing a StorageClass, PV, PVC, or Pod, verify you are in the **right cluster and namespace**. In production environments, record Pod/PVC/PV UIDs and timestamps; errors during a rollout can involve two Pods simultaneously.

```bash
kubectl config current-context
kubectl -n app get pods -o wide
kubectl -n app get pvc -o wide
kubectl get storageclass
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Next, follow the reference chain **Pod → PVC → PV → Node**:

```bash
# Which volume does the Pod use? Where does the container mount it?
kubectl -n app get pod reports-0 -o yaml
kubectl -n app describe pod reports-0

# Has the storage claim been accepted/bound?
kubectl -n app get pvc data-reports-0 -o yaml
kubectl -n app describe pvc data-reports-0

# If PVC is Bound: the PV name is in spec.volumeName.
kubectl -n app get pvc data-reports-0 -o jsonpath='{.spec.volumeName}{"\n"}'

# Once you know the PV name, replace <pv-name> with the actual name.
kubectl describe pv <pv-name>
kubectl get pv <pv-name> -o yaml
```

For a Pod with multiple PVCs, do not infer solely from the first PVC. The following command shows which volumes reference PVCs; other volumes such as ConfigMap, Secret, or `emptyDir` will be blank in the claim column:

```bash
kubectl -n app get pod reports-0 -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.persistentVolumeClaim.claimName}{"\n"}{end}'
```

**Combine Events from both the Pod and the PVC**: provisioning/binding usually appears in PVC Events; scheduling, attach, and mount usually appear in Pod Events. Events are retained for a limited time and repeated events may be aggregated; absence of Events does not prove absence of errors. Read `reason` **alongside the verbatim message**, timestamp, and involved object.

When lacking permission to view cluster-scoped resources such as PV, StorageClass, VolumeAttachment, or Nodes, use `kubectl auth can-i` to document the limitation and escalate to an administrator:

```bash
kubectl auth can-i get pvc -n app
kubectl auth can-i list persistentvolumes
kubectl auth can-i list storageclasses.storage.k8s.io
kubectl auth can-i list volumeattachments.storage.k8s.io
kubectl auth can-i get nodes
```

`auth can-i` checks permissions against the Kubernetes API—it does not verify backend storage or cloud console permissions.

## 3. PVC Pending: Determining Whether Binding Is Waiting or Provisioning Failed

### 3.1. Check the PVC first; do not guess from the Pod

```bash
kubectl -n app get pvc data-reports-0 -o yaml
kubectl -n app describe pvc data-reports-0
kubectl get storageclass -o wide
```

An illustrative PVC:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data-reports-0
  namespace: app
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-block
  resources:
    requests:
      storage: 20Gi
  volumeMode: Filesystem
```

The PVC requests `20Gi` with `ReadWriteOnce` and class `fast-block`. If no matching PV exists or the provisioner has not created a volume yet, the PVC stays `Pending`. Inspect these fields:

- `spec.storageClassName`: requested storage class (or lack of one);
- `spec.resources.requests.storage`: requested capacity;
- `spec.accessModes`: access modes the PV/driver must satisfy;
- `spec.volumeMode`: `Filesystem` or `Block`;
- `spec.selector`, `spec.volumeName`: manual PV binding/targeting constraints, if set;
- `status.phase`, `status.capacity`, `status.accessModes`: binding outcome after controller processing;
- Events such as `Provisioning`, `ProvisioningFailed`, `WaitForFirstConsumer`, `FailedBinding`, or equivalent messages.

Do not edit a PVC directly the moment you see `Pending`: determine whether that state is **waiting by design** or an **actual failure**.

### 3.2. Distinguish `Immediate` and `WaitForFirstConsumer`

```bash
kubectl get storageclass fast-block -o yaml
kubectl -n app describe pvc data-reports-0
kubectl -n app get pods -o wide
```

StorageClasses carry the `volumeBindingMode` attribute:

| Mode | Meaning | Investigative Implication |
| --- | --- | --- |
| `Immediate` | Binding or provisioning is attempted as soon as the PVC is created | Long-running `Pending` typically warrants checking PV matching/provisioner/quotas/backend |
| `WaitForFirstConsumer` | Delays binding/provisioning until a consuming Pod exists so topology can be evaluated | PVC remaining `Pending` when no eligible Pod exists may be **completely normal** |

Example `StorageClass`:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-block
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
allowVolumeExpansion: true
parameters:
  type: ssd
```

`csi.example.com` is only an illustrative CSI driver name and cannot be deployed without a corresponding driver installation.

With `WaitForFirstConsumer`, check whether a **consuming Pod** exists, whether the Pod is stuck in `FailedScheduling` due to resources/taints/node affinity, and whether the driver supports the required topology. When a Pod sets `spec.nodeName` directly, the scheduler can be bypassed and `WaitForFirstConsumer` PVCs may not provision properly; use `nodeSelector` or node affinity rather than forcing `nodeName` in this scenario.

**Correct conclusion:** `PVC Pending` alone is insufficient to diagnose a failure if the class is waiting for its first consumer; you must also check Pod and scheduler state.

### 3.3. StorageClass missing, no default, or misconfigured

Observe:

```bash
kubectl get storageclass
kubectl get storageclass fast-block -o yaml
kubectl -n app describe pvc data-reports-0
```

Common causes:

1. PVC specifies `storageClassName: fast-block`, yet the cluster **has no StorageClass by that name**.
2. StorageClass specifies a `provisioner` that does not match any active driver, or the CSI provisioner is unhealthy.
3. The cluster lacks a **default StorageClass** while the PVC omits a class and no matching static PV exists. Check default-class assignment behavior for your cluster version/configuration.
4. PVC sets `storageClassName: ""`: explicitly requests **no storage class**, which differs from omitting the field. Do not expect dynamic provisioning from a default StorageClass for this PVC.
5. `StorageClass.parameters` or topology are unsupported by the driver; controller reports provisioning errors.

Example Event (illustrative):

```text
Warning  ProvisioningFailed  persistentvolumeclaim/data-reports-0
failed to provision volume with StorageClass "fast-block":
rpc error: code = PermissionDenied desc = create volume denied
```

This is a failure when the CSI controller calls the backend and cannot be resolved by restarting the application inside the Pod. Check the driver, service account/cloud identity permissions, and backend policies through the infrastructure operations team.

**Never treat changing `storageClassName` on a `Bound` PVC as a simple "disk swap".** PVC/PV attributes generally have immutability constraints; design a migration, snapshot/restore, or application-level volume replacement procedure instead.

### 3.4. Static PV incompatible with PVC

If the cluster uses pre-provisioned PVs, a PVC can bind only to a compatible and eligible PV. Inspect:

```bash
kubectl get pv
kubectl get pv <pv-name> -o yaml
kubectl -n app get pvc data-reports-0 -o yaml
```

Key matching factors:

| Factor | PVC | PV | Condition Causing Pending |
| --- | --- | --- | --- |
| StorageClass | `storageClassName` | `storageClassName` | Class mismatch |
| Capacity | `requests.storage` | `capacity.storage` | PV smaller than requested |
| Access mode | `accessModes` | `accessModes` | PV lacks access modes requested by PVC |
| Volume mode | `volumeMode` | `volumeMode` | `Block` and `Filesystem` are incompatible |
| Selector | `selector.matchLabels`/`matchExpressions` | `metadata.labels` | No PV matches selector |
| Claim binding | `volumeName` if set | `claimRef`, `status.phase` | PV already bound/reserved for another claim or in `Released` |
| Topology | Pod + scheduler | `nodeAffinity` | May bind yet have no compatible Node to run the Pod |

A PV in `Released` **does not automatically become `Available` for a new PVC**: existing data and `claimRef` must be handled according to reclaim policies and authorized recovery procedures. Never clear `claimRef` or delete a PV to force binding without assessing the underlying data.

PVCs with `selector` are typically used to bind static PVs; specifying a selector does not guarantee dynamic provisioning will create a volume matching that selector. Check Events/provisioner behavior and redesign binding when necessary.

### 3.5. Quotas, backend capacity, snapshots, and provisioning parameters

Provisioning failures can stem from:

- **Namespace quota:** a `ResourceQuota` limiting total `requests.storage`, PVC count, or a specific storage class.
- **Cloud/backend quota:** volume count, total capacity, IOPS limits, or API rate limits exhausted.
- **Volume placement:** target zone/region lacks capacity or is incompatible with the selected Node.
- **Driver/sidecars:** CSI controller or `external-provisioner` down, credential errors, timeouts, webhooks, or network failures.
- **Data source:** PVC created from a snapshot/clone where the source snapshot is not Ready, missing, uses a different driver, or lacks permissions.

Relevant read-only commands:

```bash
kubectl -n app get resourcequota
kubectl -n app describe resourcequota
kubectl -n app get pvc data-reports-0 -o yaml
kubectl get csidrivers
```

`ResourceQuota` explains only Kubernetes-level quotas; backend storage may enforce separate limits. When lacking permissions or CSI controller logs, provide the `ProvisioningFailed` message, StorageClass, namespace, PVC UID, timestamp, and driver to the infrastructure team for inspection.

## 4. PVC Is Bound, Yet Volume Fails to Attach

After binding, the scheduler must place the Pod onto an eligible Node. For many block-volume CSI drivers, the control plane executes an attach operation (`ControllerPublishVolume`) before the Node mounts the volume. Attach failures typically show up in Pod Events:

```text
Warning  FailedAttachVolume  pod/reports-0
Multi-Attach error for volume "pvc-...":
Volume is already used by pod(s) ...
```

or:

```text
Warning  FailedAttachVolume  pod/reports-0
AttachVolume.Attach failed for volume "pvc-...":
rpc error: code = DeadlineExceeded desc = attach operation timed out
```

### 4.1. Check relationships between PV, Pod, and Node

```bash
kubectl -n app get pod reports-0 -o wide
kubectl -n app describe pod reports-0
kubectl -n app get pvc data-reports-0 -o wide
kubectl -n app get pvc data-reports-0 -o jsonpath='{.spec.volumeName}{"\n"}'
kubectl describe pv <pv-name>
kubectl get nodes -o wide
```

Verify the Pod's `spec.nodeName`, the PV's `nodeAffinity` (if present), the backend's zone/region topology, and whether the Node is Ready. A PV located in zone A generally cannot be attached as a zonal block volume to a Node in zone B. The scheduler normally evaluates PV constraints, though topology issues, manual constraints, or changing infrastructure state can still trigger errors.

### 4.2. Inspect VolumeAttachment when the CSI driver uses attach

```bash
kubectl get volumeattachments.storage.k8s.io
kubectl describe volumeattachment <volumeattachment-name>
kubectl get volumeattachment <volumeattachment-name> -o yaml
kubectl get csidrivers -o yaml
```

For the `VolumeAttachment` linked to the PV in use, check:

- `spec.source.persistentVolumeName`: right PV?
- `spec.nodeName`: attaching to the intended new Node?
- `spec.attacher`: right driver?
- `status.attached`: `true` or `false`?
- `status.attachError.message` / `status.detachError.message`: what error did the controller return?
- `metadata.deletionTimestamp` or finalizers: currently detaching or stuck?

**Not every driver creates VolumeAttachments.** For drivers with `CSIDriver.spec.attachRequired: false` or volume types that skip controller attach, the attach step is bypassed; diagnose using mount Events, CSI node, kubelet, and the backend instead. Absence of a `VolumeAttachment` does not prove a controller is missing.

### 4.3. `Multi-Attach` and tracing the old Pod

`ReadWriteOnce` (RWO) means **read-write access on a single Node** under supported storage conditions—**not a guarantee that only one Pod uses the PVC**. Multiple Pods on the same Node can share an RWO PVC if the driver and application permit; many block-volume backends refuse to attach the same volume to two Nodes simultaneously.

If an old Pod of StatefulSet `reports-0` was deleted from the API while its old Node lost connectivity, the volume may remain attached and the old process may still be running. Force-deleting the old Pod **does not guarantee** the volume is detached or the old writer stopped.

Safe sequence:

1. Identify the PV, backend volume ID, currently attached Node, and target Node for the new Pod.
2. Check whether the old Pod is `Terminating`, the old Node is `NotReady/Unknown`, and the process might still be alive.
3. For databases or stateful workloads, verify fencing, lease/quorum, and old writer status per runbook.
4. Only after safety is confirmed should you consider detaching/recovering via methods supported by the storage provider and infrastructure team.
5. Monitor new Events, `VolumeAttachment`, and the new Pod's state after remediation.

**Never delete a VolumeAttachment or force-detach a volume manually as your first move.** API objects and live storage state can diverge; deleting blindly risks detaching from the wrong Node or creating two concurrent writers on the same data.

### 4.4. Permissions, quotas, and CSI controller

If Events return `Unauthorized`, `PermissionDenied`, `DeadlineExceeded`, or backend API errors:

- Inspect the CSI controller Deployment, `external-attacher`, and their logs if authorized.
- Check cloud identity/IAM, attach permissions, and per-instance/Node volume attachment limits.
- Check backend health, quotas, API throttling, network reachability, and Node attach limits.
- Cross-check the Node ID registered by CSI against the real instance, especially after a Node was replaced or recreated.

`kubectl describe pod` output is usually enough to identify which team to escalate to, though not sufficient by itself to pinpoint cloud API root cause without driver/backend logs.

## 5. Volume Attached Successfully, Yet Mount Fails

Mounting is where kubelet/CSI node prepares the block device or filesystem and exposes the volume at the path used by the container. With CSI, this typically involves `NodeStageVolume` (if supported by the driver) and `NodePublishVolume`, handling staging, mounting, and bind-mounting per driver. Network filesystem drivers may skip attach altogether yet still fail at mount.

Example Events:

```text
Warning  FailedMount  pod/reports-0
MountVolume.SetUp failed for volume "data":
mount failed: exit status 32
```

or:

```text
Warning  FailedMount  pod/reports-0
Unable to attach or mount volumes: unmounted volumes=[data]
```

"Unable to attach or mount" can be a summary message: **always read earlier detailed Events and logs** to see whether the failure is actually attach or mount.

### 5.1. Check kubelet and CSI node

```bash
kubectl -n app describe pod reports-0
kubectl -n app get pod reports-0 -o yaml
kubectl get nodes -o wide
kubectl describe node worker-2
kubectl get csinodes
kubectl get csinode worker-2 -o yaml
```

`CSINode` shows whether a driver is registered on a Node along with topology details, yet presence of the driver in that object **does not prove** the node plugin is healthy or mounts succeed. With infrastructure team access, inspect the CSI node DaemonSet/Pod, driver logs, and kubelet logs on the specific Node matching the error timestamp. Exact mount paths inside kubelet and cleanup behavior depend on the driver and OS; never manually manipulate kubelet directories in production.

Common causes include the plugin not running on the Node, unregistered driver, backend communication errors, missing device path, wrong filesystem type, unsupported mount options, network filesystem DNS/connectivity failures, or missing/expired mount credentials.

### 5.2. Filesystem, `volumeMode`, and `mountOptions`

With `volumeMode: Filesystem`, the container expects a mounted directory. With `volumeMode: Block`, the container must configure `volumeDevices` and a device path; application usage differs completely from a filesystem directory.

Inspect:

```bash
kubectl -n app get pvc data-reports-0 -o yaml
kubectl get pv <pv-name> -o yaml
kubectl get storageclass fast-block -o yaml
kubectl -n app get pod reports-0 -o yaml
```

Verify alignment across:

- PVC/PV `volumeMode` vs. Pod `volumeMounts` or `volumeDevices`.
- Filesystem type supported by driver/Node (e.g., `ext4`, `xfs` where permitted by backend).
- `mountOptions` set on StorageClass/PV—valid syntax and supported by the driver.
- Whether the volume is brand new or holds existing data; automatic formatting can be dangerous if pointing to the wrong volume.

If Events mention `wrong fs type`, `bad superblock`, or filesystem corruption, never run `mkfs`, repair `fsck`, or reformat the device without a verified snapshot/backup, volume ID confirmation, and storage team guidance. Those actions can destroy data, especially if another Node still uses the device.

### 5.3. Access permissions after mount succeeds

A very common situation: the Pod is `Running`, yet the application logs:

```text
open /var/lib/reports/checkpoint: permission denied
```

This may be **the application lacking write permission after mount**, not `FailedMount`. Investigate:

- `securityContext.runAsUser`, `runAsGroup`, `fsGroup`, and driver support policies;
- ownership and permission mode of directories inside the volume;
- actual filesystem/network share behavior, `root_squash`, or ACLs;
- SELinux/AppArmor/Node security policies where relevant;
- `readOnly: true` on `volumeMounts` or `persistentVolumeClaim.readOnly` in the Pod.

`fsGroup` can grant group access on certain filesystems and CSI drivers; exact ownership-modification behavior and support depend on the driver and mount type. Do not assume adding `fsGroup` fixes every permission error. Avoid `chmod 777` or running containers as root as a quick fix in production.

### 5.4. Secrets, credentials, or network volumes

For CSI drivers requiring Secrets for provisioning, controller publish, node stage, or node publish, error messages may indicate a missing Secret, wrong namespace, wrong key, or invalid credentials. Network filesystems (NFS/SMB and similar solutions) can also fail due to DNS, firewalls, export policies, or an unreachable server.

Verify **Secret names and references** in StorageClass, PV/CSI configs, and driver logs if authorized, rather than printing Secret values. When network checks are needed, prefer approved observability tools and test from the Node/CSI node plugin actually reporting the error; an unstarted application Pod cannot necessarily run network checks from inside itself.

## 6. Scheduling and Topology: Storage Can Block Pods Before Attach

A Pod using a Bound PVC can be rejected by the scheduler due to volume topology, or a `WaitForFirstConsumer` PVC can remain Pending indefinitely if no eligible Node exists. Example Event:

```text
Warning  FailedScheduling  pod/reports-0
0/3 nodes are available: 3 node(s) had volume node affinity conflict.
```

or:

```text
Warning  FailedScheduling  pod/reports-0
0/3 nodes are available: 3 Insufficient cpu.
```

The second case **is not evidence of broken storage**: the scheduler could not find a Node with enough CPU; with `WaitForFirstConsumer`, the PVC can stay Pending because no first consumer has been scheduled yet.

### 6.1. Cross-check Node, PV, and Pod

```bash
kubectl -n app describe pod reports-0
kubectl -n app get pod reports-0 -o yaml
kubectl get pv <pv-name> -o yaml
kubectl get nodes --show-labels
kubectl get nodes -o wide
```

Inspect the Pod's `spec.affinity`, `nodeSelector`, `tolerations`, resource requests, and `spec.nodeName`; the PV's `spec.nodeAffinity`; Node topology labels; and StorageClass `allowedTopologies` (if any). For local PVs, `nodeAffinity` usually pins the PV to a specific Node; if that Node is unavailable, the PVC may stay Bound while the Pod cannot schedule onto any other Node.

Assuming `Bound` means you can ignore the scheduler is wrong. Conversely, if the Pod shows `PodScheduled=True` and Events report `FailedMount`, do not go back to tuning the scheduler without cause.

### 6.2. Access modes and actual access behavior

| Access Mode | Key Interpretation |
| --- | --- |
| `ReadWriteOnce` (RWO) | Volume can be mounted read-write by one Node; multiple Pods **on the same Node** may share it in supported setups |
| `ReadOnlyMany` (ROX) | Can be mounted read-only by multiple Nodes if supported by driver/backend |
| `ReadWriteMany` (RWX) | Can be mounted read-write from multiple Nodes if supported by driver/backend |
| `ReadWriteOncePod` (RWOP) | Restricts read-write access to **a single Pod** at a time with compatible CSI and Kubernetes versions/drivers |

Access mode describes **volume usage capability**—it is not encryption, file locking, or fine-grained per-request authorization. RWO does not protect data integrity if two processes write concurrently on the same Node. RWX does not automatically provide application-level consistency or transaction locking.

## 7. State-Based Diagnostic Decision Tree

```mermaid
flowchart TD
    A["Pod fails to start due to suspected storage issue"] --> B["Identify PVC from spec.volumes and Events"]
    B --> C{"Is PVC Bound?"}
    C -->|No, Pending| D{"Is SC WaitForFirstConsumer?"}
    D -->|Yes| E["Check consumer Pod, FailedScheduling, topology"]
    D -->|No| F["Check SC, provisioner, quotas, PV matching, PVC Events"]
    C -->|Yes| G{"Is Pod Scheduled?"}
    G -->|No| H["Check PV nodeAffinity, Node, CPU/taints, topology"]
    G -->|Yes| I{"Which Event stands out?"}
    I -->|FailedAttachVolume| J["Check VolumeAttachment if applicable, old Node, backend, CSI controller"]
    I -->|FailedMount| K["Check kubelet/CSI node, fs, mount options, credentials"]
    I -->|Pod Running, app permission denied| L["Check UID/GID/fsGroup/ACL/readOnly and app permissions"]
    I -->|Unclear| M["Collect more Events/driver logs; do not guess root cause"]
    E --> N["Form hypothesis and verify with the right component"]
    F --> N
    H --> N
    J --> N
    K --> N
    L --> N
    M --> N
```

**Practical rule:** do not conclude a mount error solely from `ContainerCreating`, or an attach error just because the PVC is Bound while the Pod is not Ready. Kubernetes status reflects aggregated conditions; the true cause usually lives in the **message from the specific controller/driver**.

## 8. Six Real-World Scenarios

### Scenario A: PVC Pending while waiting for first consumer

**Symptom:** PVC `Pending`; `kubectl describe pvc` shows a message waiting for first consumer; StorageClass is `WaitForFirstConsumer`; no consuming Pod has been created yet.

**Interpretation:** waiting is by design. Provisioning/binding is deferred until a Pod exists so the scheduler can choose the right topology.

**Action:** verify the workload manifest creates a Pod with the right PVC reference name/namespace; once the Pod appears, watch scheduler and provisioning Events. Never change the StorageClass or manually create a PV just to force the PVC to Bind before a consumer exists.

### Scenario B: Provisioner lacks permission to create volumes

**Symptom:** PVC stays Pending after a consumer Pod exists; `ProvisioningFailed` Event reports `PermissionDenied` from backend; CSI controller is issuing create-volume calls.

**Interpretation:** the PVC request is valid, yet the provisioner/backend rejects the operation. Likely causes include IAM/cloud identity, quotas, or storage policies.

**Action:** escalate PVC UID, StorageClass, driver, Events, and timestamps to the infrastructure team; verify permissions, controller config, and backend logs. Restarting the Pod will not fix provisioner permissions.

### Scenario C: Volume attached to old Node while StatefulSet Pod is recreated

**Symptom:** PVC `Bound`; new Pod scheduled to Node B; `Multi-Attach` Event, VolumeAttachment still tied to Node A; Node A is `Unknown`.

**Interpretation:** the volume may still be attached and the old writer process may still be alive. The Kubernetes API alone cannot confirm Node A is powered off.

**Action:** verify the process and volume on Node A, perform fencing if required per runbook, check leases/quorum/replication, and only then allow storage detach/reattach. Never force-delete the PV/PVC, VolumeAttachment, or force-detach directly before ensuring data safety.

### Scenario D: Volume attached yet mount fails

**Symptom:** PVC Bound, VolumeAttachment shows `attached=true` (if driver requires attach); Pod Event shows `FailedMount` stating the driver does not support `mountOptions` or filesystem type.

**Interpretation:** failure at kubelet/CSI node while publishing the filesystem. This occurs **after attach**.

**Action:** inspect PV/StorageClass mount options, CSI node logs, driver documentation, and actual filesystem. Fix with compatible configuration through your change process; strictly avoid formatting a volume containing data just to test.

### Scenario E: Mount succeeds yet application cannot write

**Symptom:** Pod `Running`, PVC `Bound`, container logs report `Permission denied` at the data path.

**Interpretation:** filesystem permissions or backend access policy error after mount, distinct from `FailedMount` before container start.

**Action:** cross-check `runAsUser`, `fsGroup`, ownership, read-only flags, and CSI driver support; apply the minimal required permission fix, verify with an equivalent workload, and avoid opening permissions across the entire volume arbitrarily.

### Scenario F: Pod Pending due to PV node affinity conflict

**Symptom:** PVC `Bound` to a local PV with `nodeAffinity` pinned to Node A, while Pod `nodeSelector`/affinity pins it to Node B. Scheduler records `volume node affinity conflict`.

**Interpretation:** the scheduler cannot find a Node satisfying both Pod constraints and volume location. There is no attach or mount attempt to debug in CSI logs.

**Action:** re-evaluate placement/affinity and data retention needs, and check whether Node A has capacity to run the Pod. For non-portable local PVs, moving Nodes requires proper data migration rather than deleting the PVC hoping the provisioner recreates the data.

## 9. Safe Remediation and Actions to Avoid

Commands in the collection section are primarily **read-only**. Certain "quick" actions can endanger data or leave orphaned volumes:

| Hasty Action | Risk | Appropriate Approach |
| --- | --- | --- |
| Deleting a Pending PVC without reading Events | Destroys evidence; may abort provisioning or impact workloads | Diagnose binding mode, provisioner, and cause first |
| Deleting a Bound PVC | Depending on `reclaimPolicy`, can trigger deletion of backend volume/data | Verify backups, owner, and retention policy; follow change control |
| Editing `reclaimPolicy` or deleting PV to "rebind" | Can orphan or delete data, breaking `claimRef` and controller state | Build a migration/recovery plan and verify volume ID |
| Manually deleting VolumeAttachment | Controller/backend state may diverge; causes wrong detach or dual-writer corruption | Handle only with storage team after verifying Node and backend |
| Force-deleting old StatefulSet Pod | May spin up new Pod while old process still writes data | Confirm old Node is dead/fenced and no writer remains |
| Assigning RWX instead of RWO to every PVC | Backend may not support it, or app may not handle concurrency | Choose access mode based on driver and data model |
| `chmod 777` or running as root to fix permissions | Overly broad access, masks design flaws, security risks | Fix ownership/ACL/`fsGroup` with verification |
| Formatting/`mkfs`/`fsck` write on block device when mount fails | Can destroy existing data or conflict with another writer | Take snapshot/backup, confirm right volume, run offline per runbook |

When storage configuration must change, distinguish **safely editable resources** from **immutable fields**. Never try to force edits onto immutable PVC/PV or StorageClass fields; build a plan to create a new volume, snapshot/restore, or migrate data depending on the workload and driver.

Never treat `kubectl delete pod` as a universal fix for every error: the controller may recreate the Pod while the PVC/backend stays broken. Also avoid repeatedly deleting Pods before capturing Event logs, as doing so obscures the original root-cause chain.

## 10. Investigation Checklist and Recovery Verification

### 10.1. Compact collection commands

```bash
# 1. Cluster/namespace and general triage.
kubectl config current-context
kubectl -n app get pods,pvc -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp

# 2. Specific objects: which claim does the Pod use; why is PVC Pending/Bound?
kubectl -n app describe pod reports-0
kubectl -n app get pod reports-0 -o yaml
kubectl -n app describe pvc data-reports-0
kubectl -n app get pvc data-reports-0 -o yaml

# 3. Related StorageClass and PV.
kubectl get storageclass
kubectl get storageclass fast-block -o yaml
kubectl -n app get pvc data-reports-0 -o jsonpath='{.spec.volumeName}{"\n"}'
kubectl describe pv <pv-name>

# 4. If Pod is Scheduled yet attach/mount fails.
kubectl get nodes -o wide
kubectl get csidrivers
kubectl get csinodes
kubectl get volumeattachments.storage.k8s.io
```

Replace `<pv-name>` with the actual PV name; `fast-block` and `reports-0` are examples only. Never run commands inspecting PVs/VolumeAttachments before verifying the cluster and your permissions. If a cluster-scoped command is denied by RBAC, record it in the ticket rather than mechanically requesting broad privileges.

### 10.2. Incident record template

```text
Cluster/context:       prod-cluster-a
Namespace:             app
Pod / Pod UID:         reports-0 / <uid>
PVC / PVC UID:         data-reports-0 / <uid>
PVC phase:             Pending or Bound
PV name:               <pv-name> (if Bound)
StorageClass:          fast-block
Binding mode:          Immediate or WaitForFirstConsumer
Node:                  worker-2 (if scheduled)
Last relevant Event:   reason / message / time
CSI provisioner:       <driver>
VolumeAttachment:      attached=true/false/not applicable/unauthorized
Hypothesis:            ...
Missing evidence:      ...
Data impact:           ...
Proposed action:       ...
Recovery criteria:     ...
```

When escalating, the most useful details are usually **UID + StorageClass + PV/volume ID + Node + verbatim Event + timestamp**. Never include credentials, tokens, or Secret contents in reports.

### 10.3. Post-remediation checks

1. **PVC/PV:** PVC transitions to `Bound` (if expected), `spec.volumeName` points to the right PV, capacity and access mode match; no unexpected orphaned PVs created.
2. **Scheduling:** Pod is placed on a valid Node with no `FailedScheduling` from PV node affinity or resources.
3. **Attach:** for drivers requiring attach, the volume is attached to the right Node with no `Multi-Attach`/attach timeouts; backend confirms no conflicting writer remains.
4. **Mount:** Pod clears `FailedMount`, container runs steadily, volume is mounted at the right path, and no error Events come from CSI node/kubelet.
5. **Application:** readiness passes, application reads/writes data under real permissions, data integrity verified; do not stop at `Pod Running`.
6. **Workload/controller:** available replicas, Service/EndpointSlices, and metrics meet targets; no continuous provisioning/attach/mount retries remain.
7. **Audit trail:** record root cause, changes, approvers, and backup/fencing verification whenever data risk was involved.

For volumes holding databases, filesystems, or critical state, a single transition to `Ready=True` does not prove consistency; verify application and data health per the service's runbook.

## 11. Self-Check Exercises

1. A PVC is `Pending` with a `WaitForFirstConsumer` StorageClass and no consuming Pod yet. Why can this be normal behavior?
2. A PVC is `Bound` yet the Pod stays `Pending` with Event `volume node affinity conflict`. Which fields on the Pod, PV, and Node do you inspect?
3. Pod is in `ContainerCreating`, Event reports `Multi-Attach`, and the old Node is `Unknown`. Why must you never force-delete the `VolumeAttachment` before checking the old writer?
4. Why does `ReadWriteOnce` not mean "only one Pod can write data"?
5. You observe `FailedMount` due to `wrong fs type`. What evidence must be gathered before anyone suggests running `mkfs`?
6. Pod is `Running` yet the application logs `Permission denied` writing to the volume directory. How do you distinguish a mount failure from an application permission failure?
7. Why might a valid CSI driver not create any `VolumeAttachment` object?
8. When a `ProvisioningFailed` Event contains `PermissionDenied`, which component is primarily responsible for investigation and what evidence should be escalated?

**Expected outcome:** learners can break down the chain **PVC binding/provisioning → Pod scheduling → attach (if applicable) → kubelet/CSI mount → application storage usage**, read Events and state accurately at each layer, identify StorageClass, topology, access mode, and Node constraints, and make evidence-based remediation decisions. In Kubernetes, desired state on Pod/PVC is a request; actual storage availability also depends on controllers, drivers, Nodes, and backends. Proper recovery must ensure **both workload availability and data safety**.
