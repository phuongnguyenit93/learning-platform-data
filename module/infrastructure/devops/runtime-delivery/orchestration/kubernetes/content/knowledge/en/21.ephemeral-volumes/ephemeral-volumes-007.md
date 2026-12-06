# Risks of `hostPath`, Local Data, and Volume Selection Criteria

A Pod may need a directory to extract files, store caches, exchange data between an init container and the main container, write temporary files, or store database state. However, **"mounted into a Pod" does not mean the data shares the same lifecycle, durability, or security boundary**. Data in `emptyDir` typically persists for the lifecycle of **a single Pod on a node**; `hostPath` exposes **an actual path on the host node** to the container; PersistentVolumes and PVCs have yet another model for provisioning, binding, and lifecycle management.

A poor choice can cause two severe categories of incidents:

- **Data loss or state divergence:** the Pod is replaced or scheduled onto another node, the cache/state directory disappears, or the same `hostPath` resolves to **different contents on another node**.
- **Trust boundary bypass:** someone permitted to create a Pod containing `hostPath` can expose node files, sockets, and system data to container processes. Certain paths can grant control over the runtime or node far beyond a single Pod's scope.

This lesson belongs to the **Ephemeral Volumes** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, connecting directly to Pods, Deployments, DaemonSets, StatefulSets, scheduling, RBAC, networking, storage, autoscaling, observability, and troubleshooting Kubernetes workloads under **desired state and safe operations** principles.

**Learning Objectives:**

1. Distinguish `emptyDir`, `emptyDir.medium: Memory`, `hostPath`, `configMap`/`secret`/`projected`, generic ephemeral volumes, CSI ephemeral volumes, and PVC/PV.
2. State the security, integrity, leftover-data, and node-dependency risks of using `hostPath`.
3. Distinguish **local ephemeral storage** from **local PersistentVolumes** and durable node-independent storage.
4. Understand the impact of Pod restarts, Pod replacements, rescheduling, node failures, evictions, and rollouts on each volume type.
5. Select a volume type based on **required data lifetime, access permissions, isolation level, node locality, capacity/performance, and recovery needs**.
6. Practice safely with `emptyDir` to observe file sharing, container restarts, and Pod recreation **without granting `hostPath` permissions**.
7. Interpret `DiskPressure`, `Evicted`, mount errors, filesystem permissions, and `ephemeral-storage` resource signals to diagnose root causes accurately.

## 1. Classifying Volumes by Lifecycle, Location, and Access Boundary

Start by asking **how long the data must survive**, rather than picking a volume type because its name sounds familiar.

| Storage type | Where does data live? | Typical lifecycle | Appropriate use |
| --- | --- | --- | --- |
| Default `emptyDir` | Node local storage managed by kubelet | **Pod lifecycle**; survives container restart, deleted when Pod is removed | Cache, scratch, data exchange between containers in same Pod |
| `emptyDir.medium: Memory` | `tmpfs` backed by memory | **Pod lifecycle**, consumes memory budget | Small temporary files needing fast access without durability needs |
| `hostPath` | **Node filesystem path/socket/device** | Tied to **node/path**, not auto-deleted with Pod lifecycle | Specialized platform tasks that passed security review |
| `configMap`, `secret`, `downwardAPI`, `projected` | Declared data rendered as files by kubelet | Per Pod mount; underlying sources have their own lifecycles | Configuration, credentials, metadata; **not arbitrary writable scratch** |
| Generic ephemeral volume | PVC created per Pod from `volumeClaimTemplate` | PVC/volume lifecycle tied to Pod | Scratch requiring StorageClass/CSI features or dynamic storage traits |
| Inline CSI ephemeral volume | Supported CSI driver renders volume directly to Pod | Per Pod, driver-dependent | Temporary data/volumes managed by a specialized CSI driver |
| PVC to standard PV | Volume provisioned/managed by storage system | **Can outlive Pod**, per PVC/PV/reclaim policy | Application data that must survive Pod replacement |
| `local` PersistentVolume | Disk/directory of **one node**, via PV/PVC | PV/PVC lifecycle; **does not migrate if node fails** | Node-local storage with managed node affinity/scheduling |

**Key takeaway:** "ephemeral" is a **lifecycle** property, while "local" describes **location**. The two terms are not synonymous. A disk-backed `emptyDir` is **both ephemeral and local**; a `local` PV can **survive Pod replacement yet remains bound to a single node**.

### 1.1. The Container Filesystem Also Holds Temporary Data

Even without declaring any volume, a container can write to its **writable filesystem layer** (unless locked by `readOnlyRootFilesystem`), and the kubelet/runtime also writes container logs. This data is normally part of the node's **local ephemeral storage**.

Do not place recoverable business data in a container's writable layer: when the container is recreated, the old writable layer is not durable storage. For apps writing temporary files that must be shared or survive container restarts within the same Pod, `emptyDir` is a clearer choice.

### 1.2. Container Lifecycle and Pod Lifecycle Are Different

```mermaid
flowchart TD
    P["Pod created"] --> E["Kubelet creates Pod emptyDir"]
    E --> I["Init container writes file"]
    I --> A["App container reads/writes file"]
    A --> R{"Container restart?"}
    R -- "Yes, still same Pod" --> A
    R -- "Pod deleted/replaced" --> D["Old Pod's emptyDir cleaned up"]
    D --> N["New Pod: new emptyDir, possibly on another node"]
    H["hostPath: actual path on node"] -. "Not auto-deleted with Pod" .-> D
```

**Container restart does not equal Pod replacement.** A container inside a Pod can restart due to a process crash or liveness probe, yet `emptyDir` stays attached to the same Pod. Conversely, a Deployment normally creates **new Pods** during rollouts, and each new Pod receives a fresh `emptyDir`.

## 2. `emptyDir`: The Default Choice for Scratch Within One Pod

`emptyDir` is a volume prepared by the kubelet when a Pod is assigned to a node; multiple containers in the **same Pod** can mount it at different paths.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: scratch-example
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c", "echo hello > /scratch/message; sleep 3600"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 256Mi
```

This manifest **illustrates structure only**. To run safely, you also need requests/limits, security contexts, Pod Security policies, namespaces, and cluster guardrails.

### 2.1. Which Events Does `emptyDir` Survive?

| Event | `emptyDir` data |
| --- | --- |
| App container crashes and is restarted by kubelet in **same Pod** | **Usually preserved** |
| Init container creates file, app container reads it later in same Pod | **Yes**, if both mount the volume |
| Two containers in same Pod mount the same volume | **Can share files**, subject to permissions and app consistency |
| Deployment replaces Pod during rollout | **Not transferred** to new Pod |
| Pod deleted and recreated with the same name | Old Pod's volume cleaned up; new Pod gets a new `emptyDir` |
| Node dies or Pod must run on another node | No automatic copying of `emptyDir` to the new node |
| Node hits `DiskPressure` and Pod is evicted | Volume lost when Pod is removed from node |
| StatefulSet recreates member with same ordinal | Old Pod's `emptyDir` **does not become persistent data** for the ordinal |

Do not call `emptyDir` "persistent storage" just because files survive a container restart. **Its boundary is the Pod**, not the Deployment name, replica count, or Service.

### 2.2. When to Use It

- Temporary archive extraction/assembly inside a Job.
- Passing artifacts from an init container to an application container.
- Application caches **rebuildable** from another source.
- Temporary files for request or batch processing with no recovery guarantee after Pod loss.
- A writable directory for an app with `readOnlyRootFilesystem: true`, when the volume strictly holds disposable data.

### 2.3. When Not to Use It

- Primary database data requiring recovery after node failure.
- Unacknowledged job queues, if losing files means losing work.
- User uploads not yet synced to object storage/durable PVCs.
- Caches with huge warm-up costs where recovery time is unacceptable.
- Data that must be shared **across multiple Pods**; `emptyDir` only shares within one Pod.

When a workload has multiple replicas, **each replica has an independent `emptyDir`**. Scaling from 2 to 4 Pods does not turn it into a shared filesystem.

## 3. `emptyDir.medium: Memory`: Fast, Yet Consumes RAM Budget

Declaration:

```yaml
volumes:
  - name: fast-scratch
    emptyDir:
      medium: Memory
      sizeLimit: 32Mi
```

Here the kubelet uses **tmpfs** instead of the node's usual disk-based scratch area.

### 3.1. Advantages

- Faster temporary file access for some workloads, avoiding disk I/O.
- Does not use the same local disk ephemeral-storage accounting as disk-backed `emptyDir`.
- Still works for sharing files between init and app containers in the same Pod.

### 3.2. Trade-Offs

- Tmpfs pages **count toward the corresponding memory usage/limit**, so large files can trigger **`OOMKilled`** or memory pressure.
- `sizeLimit` caps volume size, yet **adds no physical RAM** to the Pod.
- Zero durability on Pod deletion or node power loss; tmpfs is even less durable than disk.
- Applications can experience memory contention between heap/runtime, caches, and tmpfs; if a JVM runs near its memory limit, adding tmpfs can cause sudden OOMs.

Example:

```yaml
resources:
  requests:
    memory: 64Mi
  limits:
    memory: 128Mi
volumes:
  - name: fast-scratch
    emptyDir:
      medium: Memory
      sizeLimit: 64Mi
```

These are **two snippets from different spec levels**, not ready-to-apply YAML. A 64Mi volume limit **is not** 64Mi of "extra" RAM: if the process already uses 100Mi, writing more data to tmpfs can breach the container/Pod memory limit depending on how resources are accounted.

### 3.3. Choosing Between Disk-Backed and Memory-Backed

| Requirement | Disk-backed `emptyDir` | `emptyDir.medium: Memory` |
| --- | --- | --- |
| Large temporary files | Usually better if node disk/ephemeral budget suffices | Risks heavy RAM use / OOM |
| Access latency | Depends on node storage | Can be faster for small hot files |
| Resource tracking | Local `ephemeral-storage`/disk usage | Memory usage/pressure |
| Data survives container restart? | Yes, in same Pod | Yes, in same Pod |
| Data survives Pod replacement? | No | No |
| Primary risk | `DiskPressure`, eviction, I/O contention | `MemoryPressure`, OOM, RAM contention |

**Do not optimize solely by the name `Memory`.** Measure peak usage, latency, and SLOs under realistic load before deciding.

## 4. What Is `hostPath` and Why Is It Dangerous?

`hostPath` mounts a **file, directory, socket, or other path from the node's filesystem** into a container.

```yaml
# Risk illustration example; DO NOT apply on a shared cluster.
volumes:
  - name: node-data
    hostPath:
      path: /var/lib/application-cache
      type: DirectoryOrCreate
containers:
  - name: app
    image: busybox:1.36
    volumeMounts:
      - name: node-data
        mountPath: /cache
```

The snippet above is merely a **Pod spec fragment** and should not be turned into a lab. `path` always resolves **on the node where the Pod runs**, not on the laptop running `kubectl` or inside the image's filesystem.

### 4.1. Risk 1 — Exposing Node Data and Privileges

If users are permitted to create Pods with arbitrary `hostPath` volumes, they can give containers access to node paths holding:

- Runtime configs, system data, or node log files.
- Data belonging to other workloads present on the node.
- Container runtime management sockets or privileged local services.
- Sensitive credentials, keys, or metadata held by the node.

**Mounting runtime management sockets is an especially high risk:** permission to talk to a daemon over a Unix socket can allow manipulating the runtime/node with the daemon's privileges. Never view mounting a socket read-only as a sufficient shield: sockets have communication semantics, and once a process connects to the daemon, effective power depends on daemon/API and socket controls.

This is why **permission to create arbitrary Pods with `hostPath` must not be granted to untrusted tenants**. `hostPath` can break the assumption that "a container only sees its own filesystem."

### 4.2. Risk 2 — Modifying Host Files and Affecting Multiple Workloads

A writable `hostPath` mount can let a process:

- Overwrite or delete host data permitted by OS permissions.
- Corrupt configurations, logs, or administrative tools.
- Break other Pods sharing the same file or path.
- Fill up a node partition or cause I/O contention.

`readOnlyRootFilesystem: true` only locks **the container's root filesystem**; it does not make mounted volumes read-only. Likewise, `volumeMounts[].readOnly: true` cuts off writes from the container, yet **does not eliminate the risk of reading sensitive host data** and does not replace proper isolation.

### 4.3. Risk 3 — Implicit Node Affinity and Inconsistent Data

```text
Node A: /var/lib/application-cache = data version A
Node B: /var/lib/application-cache = empty directory or data version B

Pod runs on Node A → sees A
Pod recreated on Node B → sees B, or mount fails
```

The same `hostPath.path` YAML **does not mean identical data on every node**. By default, the scheduler knows nothing about **the contents, required capacity, or availability of a `hostPath` directory** the way it tracks a storage claim with node affinity.

With `type: DirectoryOrCreate`, the kubelet can silently create a missing directory on the new node, causing the application to **start with empty data** instead of failing loudly with "old data not found." This is particularly hazardous if the directory holds a database or unprocessed queue.

### 4.4. Risk 4 — Leftover Data After Pod Deletion

**`hostPath` does not automatically clean up host path contents at the end of the Pod lifecycle.** After Pod A exits, a later Pod B can read the old data if it mounts the same path with compatible filesystem permissions.

Possible consequences include:

- Stale cache corrupting results.
- Temporary files holding sensitive data left unmanaged.
- File owner/group from an older app mismatching the new process.
- Multiple releases sharing a folder and overwriting each other.

**"Data remaining after Pod deletion" does not mean "durable"**: `hostPath` data can still vanish when a node is replaced/reformatted, a disk fails, or node maintenance scripts purge the path.

### 4.5. Risk 5 — Escaping `ephemeral-storage` Accounting

The kubelet has local ephemeral storage measurement mechanisms for container logs, writable layers, and disk-backed `emptyDir`. **Storage usage through `hostPath` is not tracked/counted as Pod ephemeral storage under those same mechanics**, so `ephemeral-storage` requests/limits do not enforce a reliable ceiling on data written to a `hostPath`.

A process writing heavily via `hostPath` can fill a node partition **without being stopped as expected by container `ephemeral-storage` limits**. Host-level filesystem/quota management and node monitoring are required whenever a platform component must use `hostPath`.

## 5. `hostPath.type` Is Not an Authorization Mechanism

Kubernetes provides common `hostPath.type` values:

| `type` | Path check/creation meaning | Risks to note |
| --- | --- | --- |
| Omitted (empty) | Performs no type validation under this field | Creates no security boundary |
| `DirectoryOrCreate` | Creates directory on node if missing | Can silently create an empty directory on another node |
| `Directory` | Requires path to be an existing directory | Can still read/write host contents |
| `FileOrCreate` | Creates file on node if missing | Does not create missing parent directories; file owner/permission risks |
| `File` | Requires file to already exist | Does not verify whether file contents are safe |
| `Socket` | Requires a Unix socket | Privileged sockets are a severe attack surface |
| `CharDevice` | Requires a character device | Sensitive host devices |
| `BlockDevice` | Requires a block device | Can directly affect raw data/devices |

With `DirectoryOrCreate` and `FileOrCreate`, new paths are typically created by the kubelet using the kubelet process's privileges/owner—usually **root** with default modes—so **non-root apps may lack write access**. `FileOrCreate` **does not recursively create missing parent directories**.

**A `type: Directory` check only verifies it is a directory**; it does not check that the directory belongs to the app, holds authorized data, has quotas, or is encrypted. The `type` field does not replace Pod Security, RBAC, or admission.

### 5.1. Why Is `readOnly: true` Still Insufficient?

```yaml
# Illustrative mount snippet only; not a way to freely allow hostPath.
volumeMounts:
  - name: host-logs
    mountPath: /host-logs
    readOnly: true
```

Read-only reduces write capability through that mount, yet:

1. Sensitive files and metadata can still be **read**.
2. It does not prevent anyone permitted to create arbitrary Pods from **submitting another manifest** with broader mounts if admission does not block it.
3. It does not solve data locality, per-node data versions, or node failures.
4. It is no substitute for controls over sockets, special devices, and runtime configs.
5. It does not mitigate vulnerabilities when a Pod is granted `privileged` or unneeded host access.

**Default recommendation:** if your problem is simply scratch, caching, config, or a PVC, **do not use `hostPath`**.

## 6. Pod Security, RBAC, and Admission for `hostPath`

Kubernetes Pod Security Standards categorize sensitive behaviors. Under **Baseline** and **Restricted** policies, **`hostPath` volumes are forbidden**. Thus a namespace enforcing Pod Security Admission at those levels rejects Pods declaring `hostPath` at creation time.

### 6.1. Who Controls What?

| Mechanism | What does it control? | Sufficient alone? |
| --- | --- | --- |
| RBAC `create pods` / editing Deployment Pod templates | Who can create/modify workloads | **Insufficient** if Pod specs freely allow `hostPath` |
| Pod Security Admission Baseline/Restricted | Blocks dangerous Pod attributes, including `hostPath` | Does not replace data/PVC policies, host firewalls, or Secret permissions |
| Validating admission policy/webhook | Restricts volume types, paths, namespaces, images, security contexts per policy | Requires deployment, testing, and exception governance |
| CNI NetworkPolicy | Controls Pod network traffic per implementation | Does not block processes from reading mounted host files |
| `securityContext` non-root/seccomp/capabilities | Reduces runtime privileges | Does not make `hostPath` a reliable data source |
| Storage/PV/PVC RBAC | Who can create/provision storage objects | Does not replace controls on Pod `hostPath` mounts |

**Crucial point:** users permitted to create arbitrary Deployments, Jobs, or DaemonSets can also **create Pods indirectly** with templates using `hostPath` unless admission enforces checks at Pod creation. Do not audit only `create pods` RBAC while ignoring workload controllers.

### 6.2. Example Test Namespace Using Restricted

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ephemeral-volumes-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

This is a **policy illustration manifest**. Never apply it to relabel a namespace holding someone else's workloads. In a fresh lab environment, Restricted blocks many risky settings including `hostPath`; application manifests must satisfy its security context rules.

### 6.3. When the Platform Genuinely Requires `hostPath`

Certain infrastructure components such as log collectors, node agents, network/storage components, or drivers must read specific node data. In those cases:

1. Keep the DaemonSet/Pod owned by the **platform team**, never open to application teams arbitrarily.
2. Mount only the **minimum path** truly required; avoid mounting the entire root filesystem.
3. Use `readOnly` whenever possible, and never mount runtime sockets without an explicit security review.
4. Restrict ServiceAccount/RBAC, Linux capabilities, privilege escalation, host namespaces, and network egress.
5. Manage exceptions via dedicated admission rules/namespaces with reviews, audits, and expiration dates.
6. Monitor node disk usage/permissions and exposure risks to co-located workloads.
7. Test the Pod across **multiple node types/node pools**, since host paths are not always uniform.

Never disable Pod Security Admission cluster-wide just to get one agent running; craft narrow exceptions per platform policy.

## 7. Local Ephemeral Storage and the `ephemeral-storage` Resource

Kubernetes uses `requests.ephemeral-storage` and `limits.ephemeral-storage` to manage **a portion of a Pod/container's local ephemeral storage capacity**.

```yaml
resources:
  requests:
    cpu: 20m
    memory: 32Mi
    ephemeral-storage: 32Mi
  limits:
    cpu: 200m
    memory: 128Mi
    ephemeral-storage: 256Mi
```

This is a **container configuration snippet**, not a full manifest. It helps the scheduler and kubelet evaluate temporary storage usage of containers/Pods where supported.

### 7.1. Which Sources Are Typically Counted?

In standard node/runtime configurations supporting measurement:

- **Container writable layer:** filesystem changes made by the container after startup.
- **Container logs:** logs stored on the node by kubelet/runtime.
- **Disk-backed `emptyDir`:** data inside ephemeral volumes on the node filesystem.

Measurement scope and accuracy depend on **filesystem layout**, kubelet accounting mode, runtime, project quota usage, and cluster version. Never treat a single metric as a guarantee that every byte of every mount is measured.

### 7.2. Difference Between `requests` and `limits`

| Attribute | Primary effect | Not guaranteed |
| --- | --- | --- |
| `requests.ephemeral-storage` | Used by scheduler against advertised node local storage budget | Does not reserve a dedicated physical disk partition for the Pod |
| `limits.ephemeral-storage` | Kubelet can evaluate usage and **evict the Pod** if exceeded under supported conditions | Not a hard quota for all write paths, especially `hostPath` |
| `emptyDir.sizeLimit` | Size cap on the `emptyDir` volume per enforcement mechanics | Does not guarantee durability; does not replace requests/limits |
| Node allocatable ephemeral storage | Advertised scheduler budget | Does not reflect I/O throughput or guarantee `DiskPressure` will never occur |

Local ephemeral storage limits **are not instantaneous hard disk quotas** in every setup; the kubelet may poll periodically and evict only after usage has exceeded the threshold. Verify your infrastructure's enforcement behavior.

### 7.3. `DiskPressure` and Eviction

If a node runs low on space on filesystems monitored by the kubelet, node condition `DiskPressure` can flip to True. The kubelet may reclaim images/containers and evict Pods per rules to protect the node.

Signals:

```bash
kubectl get nodes -o wide
kubectl describe node
kubectl -n ephemeral-volumes-lab get pods -o wide
kubectl -n ephemeral-volumes-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Inspect Events and Pod reason `Evicted` along with local ephemeral-storage messages, rather than looking solely at CPU/memory from `kubectl top`. **`kubectl top pod` is not a complete direct meter for `ephemeral-storage`**.

### 7.4. Capacity Is Not I/O Performance

A Pod requesting 1Gi of ephemeral storage yet scheduled onto a node with low disk IOPS can still stall when writing logs or temp files. If an application needs steady throughput/latency, benchmark IOPS, queue depth, and real read/write workloads; an appropriate StorageClass/CSI volume may be needed instead of merely raising `ephemeral-storage`.

## 8. Local PersistentVolumes: Having a PV While Remaining Node-Bound

When data must survive Pod replacement yet requires using a node's local disk, Kubernetes provides `local` PersistentVolumes. They differ from `hostPath` in that:

- They use **PV/PVC** objects to declare resources and binding.
- They include **`nodeAffinity`** so the scheduler knows which node owns the volume.
- They have StorageClasses, reclaim policies, and clearer PV/PVC lifecycles.
- They pair with `WaitForFirstConsumer` to factor node placement into scheduling.

However, **a `local` PV does not replicate data to other nodes** and does not protect against permanent node loss. Backups/replication are still required at the application or infrastructure layer.

### 8.1. Structural `local` PV Example for Platform Operators

```yaml
# Architectural example; DO NOT apply verbatim.
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: local-manual
provisioner: kubernetes.io/no-provisioner
volumeBindingMode: WaitForFirstConsumer
---
apiVersion: v1
kind: PersistentVolume
metadata:
  name: local-pv-example
spec:
  capacity:
    storage: 20Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: local-manual
  local:
    path: /mnt/disks/example-data
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - node-a
```

In this example:

- `node-a` is a **hypothetical** node name; the `local` PV can attach only on that exact node.
- `/mnt/disks/example-data` must be **prepared by the node administrator**; the PV neither creates it nor replicates data.
- `WaitForFirstConsumer` ensures binding considers Pod requirements when the scheduler evaluates PV/node placement.
- `Retain` keeps data after the claim is deleted and requires administrator reclamation/cleanup; it **does not mean backups exist**.

### 8.2. When Does a `local` PV Make Sense?

- Workloads with application-level replication that tolerate replacing a member when a node fails.
- Local disk performance is critical and the organization actively manages node pools/disks.
- The scheduler must know which node holds the data, unlike arbitrary `hostPath`.

If a database has **only a single copy of data** and cannot tolerate losing a node, using a `local` PV without backups/replication still carries **high data-loss risk**. When availability or cross-node migration is required, you normally need a re-attachable storage volume or object storage/replication.

## 9. Generic Ephemeral Volumes and CSI Ephemeral Volumes

Ephemeral volume types beyond `emptyDir` are helpful when you need **CSI/StorageClass storage characteristics** within a Pod's lifecycle.

### 9.1. Generic Ephemeral Volumes Create a Pod-Bound PVC

```yaml
# Pod.spec fragment only; requires an actual 'fast-scratch' StorageClass to work.
volumes:
  - name: scratch
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes:
            - ReadWriteOnce
          storageClassName: fast-scratch
          resources:
            requests:
              storage: 1Gi
```

Key behavior:

1. Kubernetes creates a PVC for the Pod from `volumeClaimTemplate`, typically named after the **Pod name and volume name**.
2. The PVC has a **Pod-owned lifecycle** used to provision a volume via the StorageClass.
3. Containers mount the volume from that generated PVC.
4. When the Pod is deleted, the Pod-owned PVC is cleaned up by garbage collection; the physical volume is then handled by the **reclaim policy/provisioner**.

**Do not confuse the word PVC with a guarantee that data outlives the Pod.** Here the PVC is created **to serve one Pod** and is normally deleted with the Pod lifecycle, so never rely on it as the sole store for business data needing recovery after Pod loss.

### 9.2. `storage` Requests Differ from `ephemeral-storage` Requests

```text
volumeClaimTemplate.resources.requests.storage: 1Gi
    → requests volume capacity from StorageClass/CSI

container.resources.requests.ephemeral-storage: 64Mi
    → requests local ephemeral storage managed by scheduler/kubelet
```

These two declarations **are not interchangeable**. Requesting 1Gi on a CSI volume does not raise the local ephemeral storage budget for writable layers/logs, and vice versa.

### 9.3. Inline CSI Ephemeral Volumes

Some CSI drivers support declaring **inline CSI volumes** in a Pod:

```yaml
# Structural shape; driver name is illustrative only.
volumes:
  - name: plugin-data
    csi:
      driver: example.csi.driver
      volumeAttributes:
        purpose: scratch
```

Mountability, lifecycle, quotas, encryption, topology, and supported parameters **depend on the specific driver**. Not every CSI driver supports inline ephemeral volumes; **do not apply this snippet** without an actual supporting driver, capability, and approved permissions.

### 9.4. When Should You Use Them?

If `emptyDir` cannot meet backend storage, capacity, QoS, encryption, or topology needs yet data is still needed only for the Pod's lifetime, evaluate generic ephemeral or CSI ephemeral. If data **must survive Pod replacement**, use an **independently managed PVC** and consider StatefulSets/PVC retention, backups, and snapshots per your storage provider.

## 10. ConfigMap, Secret, and Projected Volumes: Not Scratch Space

Some volumes "appear alongside the Pod" yet exist strictly to **present declarative data from the Kubernetes API**, not provide writable disks.

| Volume source | Contents | Proper use |
| --- | --- | --- |
| `configMap` | Non-secret config files | Mounting configuration, feature flags, templates |
| `secret` | Credentials, keys, tokens, TLS material | Mounting with least privilege; avoid logging and unnecessary copies |
| `downwardAPI` | Supported Pod/container info | Reading metadata such as namespace, labels, resource info |
| `projected` | Combines sources such as ConfigMap, Secret, Downward API, ServiceAccount tokens | Presenting config/identity data in a file tree |

Example:

```yaml
volumes:
  - name: config-files
    configMap:
      name: app-settings
  - name: credentials
    secret:
      secretName: app-credentials
```

This is a **Pod spec fragment** requiring `app-settings` and `app-credentials` to exist **in the Pod's namespace** with permitted access per Kubernetes rules. Never create or read real Secrets to practice a volume lesson.

### 10.1. Update Behavior and Constraints

- Volume-mounted ConfigMaps/Secrets can reflect source updates **after a kubelet sync delay**.
- When mounting a key via **`subPath`**, automatic updates to the ConfigMap/Secret source **do not propagate like normal volume mounts**.
- Environment variables sourced from ConfigMaps/Secrets are locked at container start and **do not change inside a running process**.
- Secret volumes are not an appropriate place for apps to write temp files, logs, or caches.
- Blocking direct RBAC `get secrets` **is insufficient** if a principal can create arbitrary Pods referencing Secrets in the same namespace; control Pod specs and ServiceAccounts too.

**Never copy credentials from a Secret into `hostPath` to "keep them across restarts."** That widens secret storage exposure and defeats credential rotation/revocation.

## 11. Volume Selection Decision Matrix

Answer these questions **in order**, rather than picking a solution because its YAML is shorter.

### 11.1. Selection Workflow

```mermaid
flowchart TD
    A["Application needs files/volumes?"] --> B{"Is data config, Secret, or metadata?"}
    B -- "Yes" --> C["ConfigMap / Secret / projected / downwardAPI"]
    B -- "No" --> D{"Can data be lost when Pod is deleted?"}
    D -- "Yes" --> E{"Need specific CSI/StorageClass?"}
    E -- "No" --> F{"Small data, needs tmpfs, and memory budget sufficient?"}
    F -- "Yes" --> G["emptyDir medium: Memory"]
    F -- "No" --> H["Disk emptyDir + ephemeral-storage budgeting"]
    E -- "Yes" --> I["Generic ephemeral PVC / CSI ephemeral"]
    D -- "No" --> J{"Must work across new nodes / failures?"}
    J -- "Yes" --> K["PVC/PV on supported storage, backup/replication"]
    J -- "No, intentional node-local" --> L["local PV/PVC + nodeAffinity + recovery"]
    X["hostPath"] -. "Only reviewed platform exceptions" .-> L
```

### 11.2. Comparison Across Specific Criteria

| Criterion | `emptyDir` | Memory `emptyDir` | `hostPath` | Generic ephemeral PVC | Persistent PVC/PV | Local PV |
| --- | --- | --- | --- | --- | --- | --- |
| Preserves data after container restart **in same Pod** | Yes | Yes | Yes on node | Yes within Pod lifecycle | Yes | Yes |
| Preserves data when Pod is **deleted/replaced** | **No** | **No** | May remain on node, **unreliable** | **Should not expect** | **Potentially**, per PVC/reclaim | Potentially, if node/storage survives |
| Automatically uses data on another node | No | No | No | Depends on CSI/StorageClass, yet PVC is per-Pod | Depends on storage provider/access mode | No |
| Uses RAM instead of node disk | No | **Yes** | Depends on host path | Depends on backend | Depends on backend | Not by default |
| Suitable for primary database data | No | No | **Not recommended** | No if required after Pod loss | **Potentially** with proper backups/HA | Potentially with replication/recovery |
| Host exposure risk | Lower if Pod properly sandboxed | Lower if Pod properly sandboxed | **High** | Depends on CSI/driver/ACL | Depends on driver/ACL | Node-local, yet managed via PV |
| Scheduler aware of location/capacity at resource level | Via local ephemeral requests | Memory requests; no PV | **Unaware of specific hostPath data** | Via PVC/StorageClass/scheduler integration | Via PVC/PV/topology | **Via `nodeAffinity`/PV binding** |
| Cleanup process | Per Pod | Per Pod | **Manual on host** | Pod/PVC/CSI/reclaim | PVC/PV/reclaim policy | PV/PVC and node procedures |

### 11.3. Five Decisive Questions Before Approving a Manifest

1. **Data loss budget:** if the Pod were deleted right now, would losing these files cause business data loss?
2. **Topology:** if the scheduler places a new Pod on another node, must the data follow? What moves it?
3. **Trust boundary:** could someone permitted to create workloads use this volume to read/write another workload's or node's data?
4. **Capacity:** where are capacity and IOPS measured, who sets requests/limits/quotas, and who receives alerts?
5. **Recovery:** if the volume fails or a node disappears, where does the application recover from and how long does it take?

Whenever the answer involves **data that must not be lost**, never choose `hostPath` or `emptyDir` simply because the config is shorter than a PVC.

## 12. Real-World Scenarios and Right Choices

### 12.1. Stateless API Needing to Extract Temporary Files

**Need:** receive file, extract, process, upload output to object storage, then delete intermediate files.

**Choice:** disk-backed `emptyDir` with `sizeLimit`, `ephemeral-storage` requests/limits, app cleanup, and node capacity monitoring. If files are small and hot, memory-backed can be evaluated while accounting for RAM.

**Condition:** source data can be resent/retried; never acknowledge success before results are durably stored in the target system.

### 12.2. Init Container Generating Derived Config for App Container

**Need:** init container assembles non-sensitive files; app container only reads them.

**Choice:** one `emptyDir` mounted writable in init and read-only in app if workflow allows. Data survives app container restarts, and is regenerated when a new Pod appears.

If files contain credentials, avoid spreading sensitive data across multiple mounts; prefer Secret/projected volumes and least privilege.

### 12.3. Single-Replica Database Holding User Data

**Need:** committed transactions must survive Pod rolling updates, rescheduling, or node failure.

**Choice:** PVC/PV matching your storage provider, with database/application backups and a recovery strategy. If picking a `local` PV for latency, **you must have replication/quorum and node replacement procedures**; never use `hostPath` thinking "the file stays on the node."

### 12.4. Node-Wide Log Collector Agent

**Need:** a platform DaemonSet reading host logs or node metadata.

**Choice:** first prefer **less-privileged API/telemetry interfaces** if available. When unavoidable, consider `hostPath` **read-only, minimal path, in a platform namespace and ServiceAccount**, with controlled admission exceptions, auditing, and multi-team review.

**Never** turn a DaemonSet example into justification to grant `hostPath` to all developers.

### 12.5. Build Job Needing Large Workspace and Consistent Speed

**Need:** heavy temporary file usage for a Job that can retry upon failure.

**Choice:** `emptyDir` if node disk suffices and data is recomputable; generic ephemeral PVC/CSI scratch if a specialized StorageClass is needed. Outputs that must be kept must be uploaded to a PVC/object storage before the Job completes.

Never let a `Job` succeed merely because the process exited 0 while the sole artifact still sits inside an `emptyDir` about to be cleaned up.

### 12.6. StatefulSet with Ordinal-Bound Data

**Need:** each replica has its own data directory surviving Pod replacement.

**Choice:** `volumeClaimTemplates` creating per-ordinal PVCs with evaluated retention policies and StorageClass. `emptyDir` in a StatefulSet **is still deleted with the Pod**, despite stable Pod/ordinal names. `hostPath` keyed by Pod name does not survive node replacement.

## 13. Safe Lab: Verifying `emptyDir` Lifecycle Without `hostPath`

The lab creates only a **dedicated namespace and one BusyBox Pod**, mounting no host filesystems. You will observe:

1. Init container writes **Pod UID and creation timestamp** into `emptyDir`.
2. App container reads the files back via the same volume.
3. When **only the app container restarts**, data in `emptyDir` remains.
4. When **the Pod is deleted and recreated**, the Pod gets a new UID and a fresh `emptyDir`.

No Secrets are used, no external Internet traffic is generated beyond image pulls, and no large storage load is created. Never delete someone else's Pods or namespaces.

### 13.1. Prerequisites and Context Confirmation

Requirements:

- Practice cluster and authorized `kubectl`.
- Permission to create namespaces/Pods, read Pods/Events/logs, and optionally `pods/exec`.
- Node able to pull `busybox:1.36`.
- A few tens of MiB of CPU/memory/ephemeral storage available for the lab.

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace ephemeral-volumes-lab

kubectl auth can-i create pods -n ephemeral-volumes-lab
kubectl auth can-i get pods -n ephemeral-volumes-lab
kubectl auth can-i create pods/exec -n ephemeral-volumes-lab
```

If the namespace already exists or belongs to another team, select another authorized namespace and update the name consistently in commands. Never add `cluster-admin` permissions to run the exercise.

### 13.2. Save Manifest `emptydir-lab.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: emptydir-demo
  labels:
    app: ephemeral-volume-lab
spec:
  restartPolicy: Always
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  initContainers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf '%s\n' "$POD_UID" > /scratch/pod-uid
          date -u > /scratch/created-at
          echo "Init container wrote demo data."
      env:
        - name: POD_UID
          valueFrom:
            fieldRef:
              fieldPath: metadata.uid
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 8Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          echo "Read data created by init container:"
          cat /scratch/pod-uid /scratch/created-at
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
          ephemeral-storage: 8Mi
        limits:
          cpu: 100m
          memory: 64Mi
          ephemeral-storage: 96Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: scratch
          mountPath: /scratch
  volumes:
    - name: scratch
      emptyDir:
        sizeLimit: 64Mi
```

**Why is this manifest safer for labs than `hostPath`?**

- `emptyDir` is managed by the kubelet per Pod; **no arbitrary node directories are mounted**.
- No ServiceAccount API token is mounted.
- Non-root containers, `RuntimeDefault` seccomp, `ALL` capabilities dropped, locked root filesystem; aligns with Pod Security Restricted principles where supported.
- `fsGroup` grants non-root containers appropriate write permissions on the volume per filesystem/volume mechanics.
- Every container defines CPU/memory/ephemeral-storage requests/limits and the volume has a small `sizeLimit`.
- The script only writes **non-sensitive Pod UID and timestamp**.

The manifest sets `restartPolicy: Always` so the app container can be restarted within the same Pod. `exec sleep 3600` keeps a simple PID 1 process running for lifecycle observation; after an hour it exits and under `Always` may restart, so clean up the lab when finished.

### 13.3. Dry-Run and Create the Pod

```bash
kubectl -n ephemeral-volumes-lab apply --dry-run=server \
  -f emptydir-lab.yaml

kubectl -n ephemeral-volumes-lab apply -f emptydir-lab.yaml
kubectl -n ephemeral-volumes-lab wait \
  --for=condition=Ready pod/emptydir-demo --timeout=120s

kubectl -n ephemeral-volumes-lab get pod emptydir-demo -o wide
kubectl -n ephemeral-volumes-lab describe pod emptydir-demo
```

If `Forbidden`, `FailedMount`, `CreateContainerConfigError`, or `Pending` occurs, inspect Events and lab policies before editing. Do not relax cluster-wide Pod Security to force the example to run.

### 13.4. Observe Data Written by the Init Container

```bash
kubectl -n ephemeral-volumes-lab logs pod/emptydir-demo -c writer
kubectl -n ephemeral-volumes-lab logs pod/emptydir-demo -c app

kubectl -n ephemeral-volumes-lab exec pod/emptydir-demo -c app -- \
  cat /scratch/pod-uid /scratch/created-at

kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
```

Expected:

```text
<UID-of-newly-created-Pod>
<UTC-timestamp-written-by-init-container>
```

Those two lines are **placeholder output notation**, not data from an already-executed cluster. The UID in the file must match the current Pod's `metadata.uid`. This proves **the init container and app container in the same Pod share `emptyDir`**.

### 13.5. Optional: Restart the **Container**, Keeping the Pod

**Execute only in this lab Pod**, never on real workloads. Inside the BusyBox container, PID 1 is `sleep`; sending TERM terminates the container and the kubelet restarts it per `restartPolicy: Always`:

```bash
# exec may report connection lost because PID 1 just exited.
kubectl -n ephemeral-volumes-lab exec pod/emptydir-demo -c app -- \
  sh -c 'kill -TERM 1'

# Read status/restart count again once the container returns
kubectl -n ephemeral-volumes-lab get pod emptydir-demo -o wide
kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.status.containerStatuses[?(@.name=="app")].restartCount}{"\n"}'

kubectl -n ephemeral-volumes-lab exec pod/emptydir-demo -c app -- \
  cat /scratch/pod-uid /scratch/created-at
```

Expect **the exact same Pod UID** and files retaining their contents; restarting the app container does not erase `emptyDir`. If `exec` errors while the container is restarting, inspect Pod Events and retry once Ready; never use this technique on a Pod serving live traffic.

### 13.6. Replace the Pod to Observe a Fresh Volume

**Only in a lab namespace you manage:**

```bash
kubectl -n ephemeral-volumes-lab delete pod emptydir-demo
kubectl -n ephemeral-volumes-lab apply -f emptydir-lab.yaml
kubectl -n ephemeral-volumes-lab wait \
  --for=condition=Ready pod/emptydir-demo --timeout=120s

kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n ephemeral-volumes-lab exec pod/emptydir-demo -c app -- \
  cat /scratch/pod-uid /scratch/created-at
```

Expect **the UID changed** and the init container wrote fresh files into a new `emptyDir`. This demonstrates **data does not follow a recreated Pod**, even when the new Pod has the same name and may land on the same node.

**Technical note:** Kubernetes cleans up the old Pod's `emptyDir` via Pod/node lifecycle; this test **is not a measurement of physical/cryptographic secure erasure**. Do not use the lab to validate sensitive data-sanitization compliance.

### 13.7. Inspect Ephemeral Storage Resources on Pod and Nodes

```bash
kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.spec.containers[0].resources}{"\n"}'
kubectl -n ephemeral-volumes-lab describe pod emptydir-demo
kubectl -n ephemeral-volumes-lab get events \
  --sort-by=.metadata.creationTimestamp

# If permitted to read nodes:
kubectl get nodes \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.allocatable.ephemeral-storage}{"\n"}{end}'
```

`allocatable.ephemeral-storage` indicates the node's scheduler budget, **not real-time free disk space or I/O throughput**. The lab writes only a few bytes so it never triggers `DiskPressure`; **do not attempt to fill the disk just to prove eviction**.

### 13.8. Cleanup

```bash
kubectl -n ephemeral-volumes-lab delete -f emptydir-lab.yaml
```

Only delete the namespace if **you created it exclusively** and confirmed it holds no other people's resources:

```bash
kubectl delete namespace ephemeral-volumes-lab
```

Do not delete paths on nodes, do not use `hostPath`, and do not modify storage drivers to clean up the lab.

## 14. Common Errors and Diagnostics

| Symptom | Possible cause | Appropriate investigation and action |
| --- | --- | --- |
| Pod rejected with `hostPath` | Pod Security Admission Baseline/Restricted, organizational admission policy | Read API error, switch to an appropriate volume type; do not blindly disable policies |
| Pod using `hostPath` runs on node A, node B shows different data | Node paths differ, `DirectoryOrCreate` creates an empty dir | Check `nodeName`/path ownership; redesign with PV/PVC if durability is needed |
| `Permission denied` writing `hostPath` | `DirectoryOrCreate`/`FileOrCreate` created root-owned, UID/GID mismatch | Never use `privileged` as a default fix; design permissions/volumes properly |
| `FileOrCreate` reports missing parent directory | Creates the file only, not all parent directories | Platform prepares path; avoid `hostPath` for apps |
| `emptyDir` data remains after app crash | Container restarted inside the same Pod | Normal; confirm Pod UID |
| `emptyDir` data lost after rollout | Deployment created a new Pod | Design app to rebuild cache or use a PVC |
| Pod `Evicted` with local ephemeral storage | Kubelet detected limit breach or node `DiskPressure` | Read Pod reason/Events, logs/writable layer/`emptyDir`, node disk |
| `OOMKilled` when using memory `emptyDir` | Tmpfs pages count toward memory, competing with heap/cache | Measure memory peak, shrink tmpfs, adjust memory budget with evidence |
| Generic ephemeral PVC not `Bound` | StorageClass/CSI unavailable, provisioning/topology/quota | Inspect PVC/Events, StorageClass, scheduler; never fall back to `hostPath` |
| `local` PV leaves Pod `Pending` | `nodeAffinity`/PVC binding, node NotReady, insufficient resources | Inspect PV/PVC/node affinity and `FailedScheduling` |
| Pod running yet misses updated ConfigMap data | `subPath` mount or sync delay, app does not reload | Check mount/update strategy and rollout flow |
| `hostPath` fills disk without Pod hitting ephemeral limit | `hostPath` is not accounted like `emptyDir` | Monitor node filesystems, host quotas/policies; use proper storage |
| Pod `Pending` with `Insufficient ephemeral-storage` | Pod requests exceed remaining node allocatable per scheduler | Check requests, node allocatable, and already-allocated requests |
| Files on `emptyDir` unwritable despite non-root Pod | UID/GID, `fsGroup`/permissions, `readOnly` `volumeMount` | Inspect `securityContext`, mount permissions; do not enable `privileged` casually |
| Pod hits Volume Mount error after image change | `mountPath`, permissions, volume name, or app writing to read-only root | Check Events and Pod spec before loosening permissions |
| Node failure makes `local` PV inaccessible | Volume is tied to a physical node and cannot reattach elsewhere | Recover node or restore from backup/replication per runbook |

### 14.1. Layer-by-Layer Diagnosis

**Layer 1 — API/admission:** was the Pod created, or did Pod Security block the volume type?

```bash
kubectl -n ephemeral-volumes-lab get pod emptydir-demo -o yaml
kubectl -n ephemeral-volumes-lab describe pod emptydir-demo
```

**Layer 2 — Scheduling/node:** does the Pod have a `nodeName`, or does the node have `DiskPressure` or insufficient `ephemeral-storage` requests?

```bash
kubectl -n ephemeral-volumes-lab get pod emptydir-demo -o wide
kubectl get nodes -o wide
kubectl describe nodes
```

**Layer 3 — Volume/mount:** do Events report `FailedMount` or permission errors? Are volume type and `mountPath` right?

```bash
kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.spec.volumes}{"\n"}'
kubectl -n ephemeral-volumes-lab get events \
  --sort-by=.metadata.creationTimestamp
```

**Layer 4 — Application and lifecycle:** did the Pod UID change? App container restart count? Did init rewrite data? Did the app write to the writable layer instead of the volume?

```bash
kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n ephemeral-volumes-lab get pod emptydir-demo \
  -o jsonpath='{.status.containerStatuses[?(@.name=="app")].restartCount}{"\n"}'
kubectl -n ephemeral-volumes-lab logs pod/emptydir-demo -c app
```

### 14.2. Common Misconceptions to Avoid

**Misconception A — "Using `hostPath` lets a database keep data across Pod restarts."** Data may remain on that node, yet losing or switching nodes can lose the data. Moreover, `hostPath` poses security risks and lacks proper PV/PVC/scheduling/backup support.

**Misconception B — "`emptyDir.sizeLimit: 1Gi` means the Pod is guaranteed 1Gi of dedicated disk."** `sizeLimit` does not reserve physical disk or IOPS, and the Pod can still suffer `DiskPressure`/eviction.

**Misconception C — "`local` PersistentVolume is like `hostPath` except completely safe."** `local` PVs manage binding/`nodeAffinity` much better, yet still depend on a single node; operators must still manage storage, permissions, and recovery.

**Misconception D — "With `readOnlyRootFilesystem` enabled, a writable `hostPath` mount is safe."** A read-only root filesystem **does not lock writable `volumeMount`s** and does not secure host paths.

**Misconception E — "`emptyDir.medium: Memory` uses no disk, so it has no resource limit."** Tmpfs still uses RAM and can push the container/Pod against its memory limits.

## 15. Pre-Production Volume Review Checklist

1. **Identify data allowed to be lost:** caches/scratch vs. sources of truth, uncommitted transactions, and user uploads.
2. **Document lifecycles:** container restarts, Pod replacements, node maintenance/failures, Deployment rollouts, Job completions, and cleanup.
3. **Separate ephemeral from persistent:** `emptyDir` for scratch; PVC/PV for retained data; never use `hostPath` to dodge StorageClasses.
4. **Check topology:** does the Pod need data across other nodes? How are `local` PVs/`hostPath` constrained?
5. **Restrict `hostPath`:** deny by default for apps/tenants; allow only for reviewed platform components with minimal paths and dedicated namespaces.
6. **Enforce Pod Security Admission:** Baseline/Restricted per workload tier; never open `privileged`/`hostPath` cluster-wide.
7. **Restrict Pod template edits:** RBAC + admission + GitOps reviews for Deployments, Jobs, CronJobs, DaemonSets, and other controllers.
8. **Design proper permissions:** UID/GID, `fsGroup`, read-only mounts, seccomp, capabilities, and `readOnlyRootFilesystem`; never use root as a cure-all.
9. **Declare proper resources:** CPU/memory, `ephemeral-storage` requests/limits, and `emptyDir.sizeLimit` where needed.
10. **Distinguish memory-backed from disk-backed:** measure RSS/working set, tmpfs, `DiskPressure`, I/O throughput, and latency.
11. **Manage node capacity:** allocatable budgets, DaemonSet logs, image GC, storage filesystems, and near-full alerts.
12. **Inspect CSI/StorageClasses:** support matrix, `accessModes`, `volumeBindingMode`, snapshots, reclaim policies, topology, quotas.
13. **Never use ConfigMap/Secret as scratch:** avoid writing app data to config/credential volumes or copying Secrets into `hostPath`.
14. **Run recovery tests:** Pod delete/recreate, node drains in staging, PVC restores, data integrity checks.
15. **Define clear cleanup ownership:** who deletes PVCs/PVs/host data, `Retain`/`Delete` policies, orphan protection, and backups.
16. **Monitor failures at the right layer:** `FailedMount`, `Evicted`, `OOMKilled`, `DiskPressure`, and `Pending` from storage/node affinity.
17. **Account for multi-replica workloads:** `emptyDir` is not shared across Pods; use object storage/RWX/replication for shared data.
18. **Have a node-failure runbook:** `local` PVs, `hostPath`, and `emptyDir` each have limits; never assume data moves automatically.

## 16. Self-Assessment Questions

1. Does `emptyDir` survive container restarts or Pod replacements? Explain via lifecycle.
2. Why is calling `emptyDir` a persistent volume just because files survive a container crash wrong?
3. Which resource budget does `emptyDir.medium: Memory` consume, and what is the risk with large files?
4. Does `hostPath.path` resolve on the machine running `kubectl` or on the node running the Pod?
5. If a `hostPath` Pod moves from node A to node B, is the same path guaranteed to have the same data?
6. How can `type: DirectoryOrCreate` mask topology errors?
7. Does `hostPath` automatically clean up old files when a Pod is deleted? Why is this both a data leakage risk and not durability?
8. Why can mounting a host socket be far more dangerous than mounting a regular cache directory?
9. Does `readOnlyRootFilesystem: true` automatically stop writes to a writable-mounted `hostPath` volume?
10. Do Pod Security Standards Baseline/Restricted allow `hostPath` by default?
11. Why must permissions to create/edit Deployment/DaemonSet Pod templates be controlled, not just `create pods`?
12. Which kinds of local ephemeral storage data does the kubelet typically count toward `ephemeral-storage`?
13. Does `requests.ephemeral-storage` guarantee a Pod receives a dedicated disk partition with fixed IOPS?
14. Is data written through `hostPath` governed by `limits.ephemeral-storage` the same way disk-backed `emptyDir` is?
15. How does a `local` PersistentVolume differ from `hostPath` regarding `nodeAffinity`, PV/PVC, and scheduling?
16. When a `local` PV's node is permanently lost, does Kubernetes automatically sync the data to a new node?
17. Does a generic ephemeral volume create a PVC, and does that PVC outlive the Pod under its default contract?
18. How does `volumeClaimTemplate.resources.requests.storage` differ from `resources.requests.ephemeral-storage`?
19. Should Secret/ConfigMap/projected volumes be used for application cache writes? Why or why not?
20. If a Pod is `OOMKilled` after switching `emptyDir` to memory-backed, what should you inspect?
21. If a Job generates an artifact in `emptyDir` and finishes, what extra step is needed to preserve the artifact?
22. Why does `Ready=True` on a Pod not prove data on a volume has been backed up and is restorable?

**Answer hints:** (1) Survives container restarts in the same Pod, not Pod replacement. (2) Lifecycle is Pod-scoped, not a PVC/PV resource. (3) RAM/memory; risks OOM. (4) On the node running the Pod. (5) No. (6) It can create an empty directory instead of reporting missing data. (7) No; leftover data can be read by another Pod, yet is still lost if the node/disk fails. (8) A socket can grant control over a privileged daemon. (9) No. (10) No, `hostPath` is prohibited. (11) Those controllers also spawn Pods containing volumes. (12) Writable layers, logs, and disk-backed `emptyDir` per accounting mechanics. (13) No, it is only a scheduling budget. (14) No. (15) `local` PVs have binding and `nodeAffinity` telling the scheduler where the volume lives; `hostPath` does not. (16) No. (17) Yes, a PVC tied to the Pod lifecycle. (18) One is PVC/CSI storage capacity; the other is a local ephemeral storage request. (19) No; they are configuration/credential sources. (20) Tmpfs usage, memory limits, heap/native allocations, and OOM reason. (21) Upload/copy to durable storage before the Pod is deleted. (22) Readiness only reflects serving readiness per probes/conditions, not backups.

**Key takeaway:** **Choose a volume by how long data must live, where it resides, who can read/write it, and how it recovers—not by YAML brevity.** For scratch allowed to be lost on Pod deletion, prefer **`emptyDir`** and manage `ephemeral-storage`/memory. For data that must survive, use **PVC/PV and backup/replication strategies**; with **`local` PVs**, accept node coupling. **`hostPath` is not a default application storage choice**: it exposes host filesystems/sockets, can create privilege escalation paths, does not follow the scheduler across nodes, and lacks standard ephemeral capacity accounting. Use it strictly for reviewed platform tasks with least privilege and defense in depth.
