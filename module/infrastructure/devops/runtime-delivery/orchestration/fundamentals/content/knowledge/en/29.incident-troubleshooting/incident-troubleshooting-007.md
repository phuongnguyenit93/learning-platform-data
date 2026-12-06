# Unable to Mount Volume Due to Permissions, Data Locality, or Access Limits

## Understanding Volume Errors in Kubernetes

When a Pod fails to start because of a volume, messages typically appear as `FailedMount`, `FailedAttachVolume`, `Multi-Attach error`, `MountVolume.SetUp failed`, `permission denied`, or the Pod remains in `Pending`/`ContainerCreating`. These failures can look similar at the Pod level while originating in completely different layers: the PVC has not bound to a PV, the scheduler cannot find a suitable node, CSI fails to attach the device, the node cannot mount the filesystem, or the container process lacks permission to read/write the mounted path.

A volume works properly only when multiple conditions hold simultaneously:

1. The PVC is bound to a suitable PV, or the provisioner successfully creates a new volume.
2. The scheduler places the Pod on a node compatible with the volume's topology and access policies.
3. The CSI controller and cloud/storage backend authorize and complete the attach operation if the volume type requires attaching.
4. The CSI node plugin or node subsystem mounts the volume onto the node and into the Pod.
5. Filesystem, mount options, ownership, mode, ACLs, and security context allow the container to access it.
6. The application uses the correct mount path and is not misconfigured with `readOnly` or an invalid `subPath`.

Therefore, determine which stage failed before changing permissions, deleting PVCs, or intervening directly in the storage backend. A `permission denied` inside a container is fundamentally different from a `Forbidden` error when CSI calls a cloud API; likewise, a topology mismatch cannot be fixed by opening up filesystem permissions.

## Distinguishing PVC, Schedule, Attach, and Mount Stages

| Stage | Primary components | Common status/errors | Diagnostic questions |
|---|---|---|---|
| Provision/bind | PVC, PV, StorageClass, external provisioner | PVC `Pending`, `ProvisioningFailed`, `FailedBinding` | Does a matching StorageClass exist? Are quotas and the provisioner healthy? |
| Scheduling | `kube-scheduler`, PV node affinity, topology, Pod constraints | Pod `Pending`, `FailedScheduling` | Are nodes available in the matching zone/region? Does the Pod have enough resources and tolerations? |
| Attach/detach | CSI controller, `VolumeAttachment`, cloud API | `FailedAttachVolume`, `Multi-Attach` | Does the driver have attach permissions? Is the volume still attached elsewhere? Are attach limits reached? |
| Stage/publish mount | CSI node plugin, kubelet, kernel, filesystem | `FailedMount`, `MountVolume.SetUp failed` | Are the node plugin, device, filesystem, and mount options valid? |
| Filesystem access | UID/GID, mode, ACL, `fsGroup`, SELinux | Container logs show `permission denied` | Which UID/GID does the process run as? Who owns the directories and files? |
| Application path | Container `mountPath`, `subPath`, `readOnly` | App reports missing files or cannot write | Is the volume mounted at the right path and in the expected mode? |

A `Pending` Pod is not necessarily a storage error; the scheduler may still be searching for a node. `ContainerCreating` alongside `FailedMount` events typically points to the mount stage. A `Running` Pod where the application cannot write usually requires inspecting filesystem permissions or in-container application config.

## Quick Triage Workflow

Start from objects in the Pod's namespace, then follow the chain `PVC → PV → StorageClass → VolumeAttachment → CSI driver/node`. Verify the active namespace and context to avoid inspecting the wrong cluster.

```bash
# Confirm cluster and namespace
kubectl config current-context
kubectl get pod <pod-name> -n <namespace> -o wide

# Inspect status, events, and volumes declared in the Pod
kubectl describe pod <pod-name> -n <namespace>
kubectl get pod <pod-name> -n <namespace> -o yaml

# Check PVC/PV/StorageClass
kubectl get pvc -n <namespace>
kubectl describe pvc <pvc-name> -n <namespace>
kubectl get pv
kubectl get storageclass

# Check latest events
kubectl get events -n <namespace> --sort-by=.metadata.creationTimestamp
```

Record the exact first event, timestamp, selected node, and PVC/PV names. The newest event may merely be a downstream symptom of an earlier failure; read the full event sequence in `describe pod` and `describe pvc` to find the starting point.

### Status-Based Decision Tree

```mermaid
flowchart TD
    A[Pod fails to start or cannot access volume] --> B{PVC Bound?}
    B -->|No| C[Check StorageClass, provisioner, quota, and claim binding]
    B -->|Yes| D{Pod scheduled to a node?}
    D -->|No| E[Check topology, node affinity, taints, resources, and access mode]
    D -->|Yes| F{Attach succeeded?}
    F -->|No| G[Check VolumeAttachment, CSI controller, IAM/KMS, and attach limits]
    F -->|Yes or not required| H{Mount succeeded?}
    H -->|No| I[Check CSI node plugin, filesystem, mount options, and node logs]
    H -->|Yes| J{Container can access?}
    J -->|No| K[Check UID/GID, fsGroup, mode, ACL, SELinux, and readOnly]
    J -->|Yes| L[Check application, mountPath, subPath, and data]
```

## Unbound PVC: Checking Provisioning and Claims

A PVC describes storage demand; a PV represents the provisioned storage resource. With dynamic provisioning, the StorageClass selects the CSI provisioner and volume creation parameters. If the PVC remains `Pending`, do not investigate container write permissions yet because the volume may not exist or be bound.

Check:

- Are the PVC and Pod in the same namespace? PVCs are namespaced, while PVs are cluster-scoped.
- Does `storageClassName` match an existing StorageClass? `storageClassName: ""` disables using the default class.
- Does the StorageClass have an active provisioner and valid parameters?
- Is the requested capacity within backend, quota, or pool limits?
- Are the access mode and volume mode supported by the provisioner?
- Does the PVC have a selector or `volumeName` binding it to an incompatible PV?
- For static provisioning, does the PV have a `claimRef` held by another claim?
- With `WaitForFirstConsumer`, is there an eligible Pod so the scheduler can choose topology before provisioning?

```bash
kubectl describe pvc <pvc-name> -n <namespace>
kubectl get storageclass <class-name> -o yaml
kubectl get pv <pv-name> -o yaml
```

### WaitForFirstConsumer and Topology-Aware Provisioning

A StorageClass with `volumeBindingMode: WaitForFirstConsumer` delays binding/provisioning until a consumer Pod exists. This mechanism helps pick a zone compatible with the Pod's constraints. A PVC can sit in `Pending` while no eligible Pod exists; this is not necessarily an error.

If a Pod's `nodeSelector`, node affinity, or topology spread allows only one zone while the storage backend lacks capacity in that zone, the scheduler/provisioner cannot find a valid combination. Check events on both the Pod and PVC, node labels, topology keys, and topologies allowed by the StorageClass.

Do not swap StorageClasses or delete PVCs just to clear the `Pending` status. First determine whether data has already been provisioned and whether the PVC is an important claim used by a workload.

## Pod Unscheduled Due to Data Locality

Some volume types are tied to a specific zone, node, or device. A PV may carry `nodeAffinity` so the scheduler places Pods only on matching nodes. Local PersistentVolumes are typically bound to a specific node; cloud block volumes are usually restricted to a single zone. When a workload moves to another node, the volume might not be able to follow it.

Check node and PV:

```bash
kubectl get pod <pod-name> -n <namespace> -o wide
kubectl describe pod <pod-name> -n <namespace>
kubectl get pv <pv-name> -o yaml
kubectl get nodes --show-labels
```

Read `spec.nodeAffinity` on the PV and compare it against node labels, commonly `topology.kubernetes.io/zone` or `kubernetes.io/hostname`. Also check:

- Pod `nodeSelector`, `nodeAffinity`, `podAffinity`, and `podAntiAffinity`.
- Node taints and Pod tolerations.
- Resource requests, extended resources, and remaining capacity.
- StorageClass `allowedTopologies`.
- The zone/region where the backend volume actually resides.
- Snapshot/backup topology when restoring a volume.

If the PV is in zone A while the Pod is only permitted to run in zone B, adding replicas or altering UID/GID will not fix it. Adjust placement according to a supported architecture, replicate the data to the target topology, or use storage offering appropriate multi-zone capability.

### Local PersistentVolumes

A Local PV uses a device or directory on a single node. `nodeAffinity` is an essential part of the PV, and data does not automatically move to another node when a Pod is rescheduled. If that node goes down, the Pod cannot run until the node or data is recovered.

For local PVs, inspect the original node, disk health, filesystem mounts, and application backup/replication procedures. Never delete a PV or local directory to force the scheduler onto another node; doing so can destroy the only copy of the data.

## Attach Failures: CSI Controller, Cloud Permissions, and Access Limits

For block storage requiring attachment, the CSI controller calls the cloud or storage array API to attach the volume to a node. Failures at this stage can stem from credentials, IAM policies, KMS keys, quotas, volume state, or per-node device limits.

Inspect `VolumeAttachment` objects:

```bash
kubectl get volumeattachments
kubectl describe volumeattachment <attachment-name>
kubectl get csidrivers
kubectl get csinodes
```

Read `status.attached`, `spec.nodeName`, `spec.source.persistentVolumeName`, and any events/messages. A `VolumeAttachment` links a PV to a node; attach errors should be cross-checked against CSI controller logs and cloud provider events.

### IAM Permissions or Service Identities

The CSI controller and node plugin may use different identities. Depending on the driver, provision/attach/detach operations may need controller permissions, while mount/device discovery require the node plugin and OS permissions. Inspect the exact principal used by the driver—do not assume the application's ServiceAccount is the identity calling storage APIs.

Questions to answer:

- Does the controller use workload identity, an instance role, a managed identity, or dedicated credentials?
- Does that principal have permissions to look up volumes, attach/detach, create snapshots, or access the corresponding storage resources?
- Is the policy scoped by project/account, region, zone, tag, or resource ARN/ID?
- Is the node identity authorized to perform required operations?
- Are credentials expired, using the wrong audience/tenant, or missing from the CSI Pod mount?
- Is network access from the CSI Pod to the API endpoint blocked by a proxy, firewall, or private endpoint?

`AccessDenied`, `Forbidden`, `Unauthorized`, or similar messages in CSI controller logs typically indicate an identity/policy issue. Granting broad administrator permissions as a quick test can hide missing fine-grained policies and create security risks. Grant least-privilege permissions per driver documentation, verify using the actual principal, and record policy changes.

### KMS and Encryption Keys

Encrypted volumes can fail to attach if the principal is not permitted to use the key, the key is disabled, a grant was revoked, or the key lives in another region. Check the key ID, key state, region, key policy, grants, and the identity performing attach/decrypt according to backend guidelines.

Never create an unencrypted replacement volume to bypass KMS errors if data requires encryption. Restore key access permissions or follow supported re-encryption/migration procedures.

### Quotas and Attach Limits

Cloud providers or storage backends may cap attached volumes per node/instance, total volumes per account, IOPS, throughput, or capacity. The scheduler tracks some limits via `CSINode` allocatable counts, yet backend quotas or stale states can still cause attach failures.

Check:

- Number of volumes currently attached to the node and its instance/VM type.
- Attach limits by volume type, instance family, and zone.
- Hanging `VolumeAttachment` objects or old un-detached attachments.
- Account/project quotas and storage pool capacity.
- Whether the CSI node plugin reports accurate allocatable volume counts.
- Whether the node still holds volumes from terminated workloads that the backend has not released.

`Too many volumes attached`, `LimitExceeded`, or `ResourceExhausted` messages must be addressed at the quota/placement layer. You may need to schedule onto another node, raise quotas, or adjust node pools; never manually delete `VolumeAttachment` objects to free slots before verifying backend state.

### Multi-Attach and Access Modes

`Multi-Attach` errors typically occur when a volume supports attachment to only one node at a time, yet is still considered attached to an old node while a new Pod is scheduled onto a different node. Causes include an unreachable old node, slow detachment, an un-terminated old Pod, or an access mode that does not support the desired sharing pattern.

Distinguish the access modes:

| Access mode | Primary meaning | Notes |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume can be mounted read-write by a single node | Does not mean a single Pod; multiple Pods on the same node can share it if the driver and app permit |
| `ReadOnlyMany` (ROX) | Multiple nodes can mount read-only | Backend and CSI driver must support this semantic |
| `ReadWriteMany` (RWX) | Multiple nodes can mount read-write | Requires concurrent filesystem/backend support and application concurrency handling |
| `ReadWriteOncePod` (RWOP) | Only a single Pod cluster-wide can mount read-write | Requires matching CSI support; subject to version and driver constraints |

Access modes are primarily matching/binding criteria and mount semantics declared by Kubernetes/drivers; they do not replace filesystem permissions, ACLs, or data locking. RWO does not guarantee an application cannot have two concurrent writers during every network partition scenario.

If a volume remains attached to an old node, inspect node conditions, the old Pod, `VolumeAttachment`, CSI controller logs, and backend state. Use detach/force-detach only per vendor procedures after confirming the old node/process is no longer writing data and fencing is in place. Force-detaching at the wrong moment can cause corruption or split-brain.

## Mount Failures on the Node: CSI Node Plugin and Filesystem

When attach succeeds yet the Pod still reports `FailedMount`, investigate the selected node and CSI node plugin. Common causes include:

- The CSI node DaemonSet is not running on the node, is crashing, or has not registered the driver with kubelet.
- Invalid CSI socket, node ID, topology, or plugin registration.
- The device has not appeared, the filesystem is unrecognized, or the volume is busy.
- Filesystem type or mount options are unsupported by the kernel/driver.
- The node lacks required packages/helpers or kernel modules.
- Corrupted filesystem, prolonged journal recovery, or unclean previous detach.
- SELinux or node security policies blocking the mount operation.

Check CSI components:

```bash
kubectl get pods -A -o wide | grep -i csi
kubectl get daemonsets -A
kubectl get csidrivers
kubectl get csinodes -o yaml
```

CSI namespaces and labels vary by driver. Use `kubectl describe pod` to locate the CSI node Pod on the target node, then inspect logs of the node plugin and registrar containers. If kubelet or kernel logs are needed, use node administration tools permitted by platform policy.

### Filesystem Types and Mount Options

A PV or StorageClass may specify a filesystem type or mount options. If the node does not support that filesystem or an option is invalid, mounting fails. Verify driver documentation, OS image, and kernel. Never add options like `nobarrier`, `discard`, `noatime`, or others simply because they appeared in an example; they can alter performance or durability guarantees.

For filesystems containing existing data, never reformat the volume to resolve mount failures. Before running filesystem repair, take proper snapshots/backups and follow the storage vendor's runbook, since repair operations can modify data.

## Mount Succeeds, Yet the Container Gets Permission Denied

If the Pod is `Running` yet the application cannot read/write a directory, inspect process UID/GID, file/directory owner and mode, ACLs, `fsGroup`, SELinux labels, and mount config. Do not confuse in-container permissions with cloud storage IAM permissions.

### Checking UID/GID and securityContext

Example Pod running with non-root UID/GID and `fsGroup`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: volume-permission-check
  namespace: staging
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 20001
    fsGroupChangePolicy: OnRootMismatch
  containers:
    - name: app
      image: example.invalid/app:1.0
      command: ["sh", "-c", "id && ls -ldn /data && touch /data/write-check && sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: app-data
```

The image and claim here are placeholders; substitute approved test environment resources. Verify the actual process UID/GID via `id`, and numeric owner/mode via `ls -ln` or `stat`. Do not infer permissions solely from displayed usernames because images may have different user databases.

`fsGroup` can cause a volume to be mounted with matching group ownership or prompt kubelet/CSI to apply permission changes, depending on volume type and driver. Not every filesystem or CSI driver handles this identically. A CSI driver can declare `fsGroupPolicy` and manage mount group handling; for some drivers, recursive ownership changes are managed by either the driver or kubelet.

`fsGroupChangePolicy: OnRootMismatch` reduces the cost of recursive ownership updates when the root directory already has the expected group. It does not automatically fix child files if the root directory already matches while nested files hold different ownership. Verify volume type and CSI driver semantics before relying on it.

### Owner, Mode, and ACLs

Linux enforces access using owner UID, group GID, mode bits, and ACLs. For example, a `0700` directory grants access only to the owner; `0770` grants access to owner and group; a file may deny writes even when its parent directory allows file creation if the application needs to modify an existing file.

Check the path from the mount root down to the target file, because a parent directory lacking execute (`x`) permission blocks traversal even if the target file has permissive mode bits. Use `namei -l` if available, or inspect each path component. For ACLs, use `getfacl` and check masks and effective permissions.

Do not use `chmod -R 777` as a default fix. It grants read/write access to all users and can violate security requirements. Identify the exact UID/GID needed and adjust owner, group, or ACLs following least privilege and the application runbook.

### NFS, root_squash, and Identity Mapping

With NFS, client root may be mapped to an anonymous user via `root_squash`; consequently, even a container process running as root may fail to `chown` or write to the exported directory. Numeric UID/GID between the container and the NFS server must match or be mapped as configured. Check export options, server-side ACLs, NFSv4 idmapping, and root directory permissions.

Do not disable `root_squash` merely so containers can write. Prefer configuring proper ownership/groups on the server, consistent UIDs/GIDs, or workload-scoped ACLs. Export changes must go through storage administration procedures.

### SELinux and Node Security Policies

On nodes with SELinux enabled, mismatched file labels or mount contexts can block container access even when UID/GID and mode bits are valid. Inspect audit logs/AVCs, SELinux types, and how CSI/the runtime labels volumes. Do not disable SELinux node-wide to fix a single Pod; fix policies or labels per your distribution and CSI driver guidelines.

AppArmor/seccomp usually restrict process syscalls rather than filesystem ownership, though policies can block required syscalls or operations. Inspect Pod security profiles, node policies, and logs when errors cannot be explained by mode bits or ACLs.

## Checking mountPath, subPath, and readOnly Configuration

A volume may mount cleanly while the application still sees an empty directory or cannot write because of the Pod spec:

- `mountPath` differs from the path the application actually uses.
- `subPath` points to a non-existent directory/file or wrong contents.
- `readOnly: true` is set in `volumeMounts`, or the backend mounted the volume read-only.
- Another volume mount overlays a directory containing image-bundled data.
- Container uses `readOnlyRootFilesystem: true` and the app tries to write to the root filesystem instead of a volume.
- An init container alters permissions or creates directories inconsistently with the main container.
- The main container runs under a different UID than the one used when preparing the data.

Inspect the Pod spec and live configuration:

```bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
kubectl exec -n <namespace> <pod-name> -- id
kubectl exec -n <namespace> <pod-name> -- sh -c 'mount; ls -ldn /data; touch /data/check'
```

Run `touch` only on test volumes or writable scratch paths; never run it against production data without understanding side effects. For minimal containers without a shell, use an ephemeral debug container per cluster policy or check application logs.

## CSI Drivers, Sidecars, and Node Plugins

CSI typically comprises a controller plugin and a node plugin. The controller handles operations like create/delete volume, attach/detach, and snapshots; the node plugin handles stage/publish mounts on the node. Sidecars such as `external-provisioner`, `external-attacher`, `external-resizer`, and `external-snapshotter` each perform distinct roles.

When volumes malfunction:

- Check whether the controller Deployment/StatefulSet has healthy replicas and clean logs.
- Check whether the node DaemonSet has a Pod running on the workload's node.
- Check whether the CSI driver is registered in `CSIDriver` and `CSINode`.
- Verify driver, sidecar, and Kubernetes versions against the compatibility matrix.
- Check whether Secrets referenced by the CSI driver exist in the right namespace/name and are readable.
- Check service accounts, RBAC, and cloud identities for both controller and node plugins.
- Check backend endpoints, DNS, TLS certificates, and network policies.

Example queries against the driver's actual namespace:

```bash
kubectl get pods -n <csi-namespace> -o wide
kubectl get deployments,daemonsets -n <csi-namespace>
kubectl logs -n <csi-namespace> <controller-pod> -c <controller-container> --since=30m
kubectl logs -n <csi-namespace> <node-pod> -c <node-container> --since=30m
```

Container names and namespaces vary by vendor. Do not directly modify managed-service CSI deployments if unsupported by the provider; gather events/logs and use documented configuration channels.

## Access Mode Limits and Semantics

PVC/PV access modes are not a complete permissions system. They describe how volumes can be mounted across nodes/Pods and binding rules. Actual read/write capability still depends on the filesystem, backend, ACLs, UID/GID, mount options, and application behavior.

Common points of confusion:

- RWO refers to a single node mounting read-write; it does not restrict to a single Pod on that node.
- RWX works only if the backend/driver supports multi-node read-write; applications must still handle concurrent writes and locking.
- ROX requires backend and driver support for multi-node read-only mounts.
- RWOP limits read-write mounting to a single Pod and requires matching CSI support.
- `volumeMode: Block` exposes a raw block device instead of a filesystem; the application/container must know how to consume raw block devices.
- `readOnly: true` on `volumeMount` is a separate restriction layer from the claim's access mode.

Never change RWO to RWX in YAML to work around Multi-Attach if the actual backend only supports single-node attachment. Declaring an access mode does not turn a block volume into a shared filesystem.

## Snapshots, Restores, and Data Locality

A volume restored from a snapshot can be constrained by the source snapshot's region, zone, encryption key, StorageClass, and topology. If the Pod can only run in a different zone, the restored volume may fail to attach or provision there.

Before restoring:

- Verify the snapshot is `ReadyToUse` and belongs to the proper source volume/namespace per management rules.
- Verify the target snapshot class, CSI driver, and StorageClass.
- Verify region/zone, encryption keys, and key access permissions.
- Check capacity and quotas for the new volume.
- Determine whether the restored data is application-consistent or requires quiescing/database checkpointing.
- Keep the original volume intact until the restore is verified and a cutover decision is made.

A storage-layer snapshot succeeding does not always mean a database snapshot is consistent. For databases, use database-aware backup/restore procedures or supported freeze/quiesce mechanisms to guarantee consistency.

## Symptom and Common-Cause Matrix

| Symptom/event | Likely failing layer | First check |
|---|---|---|
| PVC `Pending`, `ProvisioningFailed` | StorageClass/provisioner/quota | `describe pvc`, provisioner logs, backend quota |
| `FailedScheduling`, volume node affinity conflict | Topology/placement | PV `nodeAffinity`, node labels, `allowedTopologies`, and Pod constraints |
| `FailedAttachVolume`, `AccessDenied` | CSI controller/IAM/KMS | `VolumeAttachment`, controller logs, principal, and key policy |
| `Multi-Attach error` | Volume still attached to another node or access mode | `VolumeAttachment`, old node, backend attachment state |
| `Too many volumes attached` | Node/backend attach limit | Volumes/node, `CSINode` allocatable, instance limits |
| `FailedMount`, unsupported filesystem type | CSI node/filesystem/kernel | Node plugin logs, OS/kernel, `fsType`, and mount options |
| Container log `Permission denied` | UID/GID/mode/ACL/SELinux | `id`, `stat`, `getfacl`, `fsGroup`, and audit logs |
| App sees an empty directory | `mountPath`/`subPath`/volume source | Pod `volumeMount`, init containers, and app path |
| Read works, write fails | `readOnly`, backend mode, filesystem permissions | `volumeMount.readOnly`, PV/StorageClass, owner/mode |
| Attach/detach hangs | CSI controller/backend/unreachable node | `VolumeAttachment`, node conditions, controller events |

## Step-by-Step Troubleshooting Workflow

1. **Determine scope:** capture namespace, Pod, PVC, PV, node, and failure start time.
2. **Read events:** distinguish `FailedScheduling`, `FailedAttachVolume`, `FailedMount`, and in-container permission errors.
3. **Check the claim:** verify PVC `Bound`, StorageClass, access mode, `volumeMode`, and capacity.
4. **Check topology:** compare Pod constraints, node labels, PV `nodeAffinity`, and volume zone.
5. **Check attach:** read `VolumeAttachment`, CSI controller logs, IAM/KMS, quotas, and backend volume state.
6. **Check mount:** verify CSI node plugin, driver registration, filesystem, kernel, and mount options.
7. **Check container permissions:** compare process UID/GID with owner/mode/ACLs, `fsGroup`, SELinux, and `readOnly`.
8. **Check the application:** verify `mountPath`, `subPath`, init containers, and actual file paths.
9. **Controlled recovery:** fix the proper layer; avoid deleting claims or force-detaching before verifying data safety.
10. **Verify after fixing:** Pod is Ready, files can be read/written with expected permissions, data is intact, and the workload operates normally.

## Actions to Avoid During Investigation

- Never delete PVCs/PVs to retry without knowing the reclaim policy and whether data must be preserved.
- Never manually delete `VolumeAttachment` objects to clear Multi-Attach if the backend still has the volume attached to the old node.
- Never force-detach a volume while an old process might still be writing data.
- Never format or run filesystem repair without backups/snapshots and an approved procedure.
- Never apply `chmod -R 777` or run all containers as root as a long-term workaround.
- Never grant IAM administrator rights or disable encryption to bypass access denied errors.
- Never change RWO to RWX if the backend does not support shared access.
- Never disable SELinux or node-wide security policies to solve a single volume error.
- Never treat Pod `Running` as proof that data is mounted properly and writable.

## Combined Scenario Examples

A database StatefulSet has a PVC `ledger-data` provisioned via StorageClass `fast-block`. After the Pod moves to another node, it gets stuck in `ContainerCreating` and events report `Multi-Attach error`.

Investigation sequence:

1. `kubectl describe pod` confirms the PVC is referenced and the Pod was scheduled onto the new node.
2. `kubectl describe pvc` shows the claim remains `Bound` to the old PV; no provisioning error exists.
3. `kubectl describe volumeattachment` shows the PV is still attached to the previous node.
4. The old node is `NotReady`, so we cannot yet assume the old process stopped.
5. Inspect backend attachment and verify process/database status per runbook. Do not immediately delete `VolumeAttachment` or force-detach.
6. After confirming the old node is fenced and the backend permits detachment, detach according to storage vendor procedures.
7. The CSI controller attaches the volume to the new node; the CSI node plugin mounts the filesystem.
8. The Pod becomes Ready; verify database recovery, quorum, file/data integrity, and read/write tests.

Another scenario: a Pod is `Running` and volume mounting succeeded, yet the application logs `permission denied`. `kubectl describe pod` shows no `FailedMount`; app logs show the process runs as UID `10001`, while the directory on NFS is owned by UID `0`, GID `0`, mode `0700`. The NFS export enforces `root_squash`. The proper fix is to configure matching UID/GID or ACLs on the NFS server and set `fsGroup`/securityContext as supported by the driver. Running the container as root or disabling `root_squash` is not the default remediation.

## Post-Recovery Verification Checklist

| Check | Completion criteria |
|---|---|
| PVC/PV | Claim is Bound to the right PV, with proper capacity and `volumeMode` |
| Placement | Pod runs on a node matching topology and policies |
| Attach | Backend and `VolumeAttachment` reflect the active node |
| Mount | CSI node plugin mounted the right filesystem/device and path |
| Permissions | UID/GID, mode, ACLs, `fsGroup`, and SELinux allow expected operations |
| Application | Application sees expected data and writes to the intended path |
| Integrity | Checksums, database consistency, or business invariants hold |
| Availability | Pod is Ready, Service endpoints updated, and SLIs returned to baseline |
| Security | No overly broad temporary permissions, disabled policies, or debug credentials remain |
| Evidence | Events, logs, changes, recovery time, and root cause are recorded |

## Self-Check Questions

- Why must we distinguish PVC binding, scheduling, attach, mount, and filesystem permission errors?
- How does `WaitForFirstConsumer` affect provisioning timing and zone selection?
- Which nodes can PV `nodeAffinity` prevent a Pod from running on?
- Which distinct operations do the CSI controller and CSI node plugin handle?
- When can IAM/KMS cause attach errors, and which principal must be inspected?
- Why can `Multi-Attach` occur after a node partition?
- How do RWO, RWX, ROX, and RWOP differ? Why do access modes not replace ACLs?
- What driver/filesystem-dependent limitations apply to `fsGroup` and `fsGroupChangePolicy`?
- Why can NFS `root_squash` prevent even a container running as root from writing?
- How do you distinguish a read-only mount from filesystem permission denied?
- Why should you not delete a `VolumeAttachment` or force-detach before verifying the old node?
- What data checks should be performed after a volume mounts again?

Failures to mount volumes due to permissions, data locality, or access limits must be handled at the exact layer producing the fault. Following the chain of PVC, scheduler, CSI attach, node mount, and filesystem access isolates the cause rapidly without risking data destruction. Verifying topology, identity, quotas, access modes, UID/GID, and backend state before making changes enables teams to recover workloads safely and preserve persistent data integrity.
