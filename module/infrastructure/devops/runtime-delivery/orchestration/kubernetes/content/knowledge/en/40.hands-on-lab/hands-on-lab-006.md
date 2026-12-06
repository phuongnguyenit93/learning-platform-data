# Deploying a Workload with a PVC and Verifying Data Across Pod Replacement

## 1. Objective and Required Proof

In Kubernetes, **Pods have finite lifecycles**: controllers create new Pods when old ones are deleted, fail, or undergo configuration updates. Data written to a container's writable filesystem layer (*container writable layer*) generally does not survive container recreation. Therefore, workloads requiring durable storage must write to a storage source with a suitable lifecycle, such as a **PersistentVolume (PV) consumed through a PersistentVolumeClaim (PVC)**.

This lab belongs to the **Hands-on Lab** chapter of the Kubernetes module, connecting Pods, StatefulSets, scheduling, storage, security, monitoring, and desired state. We deploy a **single-replica StatefulSet**, request a PVC, write a test data file, delete **only the Pod**, and verify that the controller creates a replacement Pod that reuses the same PVC and reads the original data.

What must be proven is not merely `Pod Running` or `PVC Bound`, but three distinct facts:

1. **The Pod was replaced:** the Pod name may remain identical, yet `metadata.uid` changes.
2. **The PVC was not replaced:** the PVC name, PVC UID, and bound PV remain unchanged.
3. **Data remained intact:** file contents and checksum read from the new Pod match the values recorded before deleting the old Pod.

### After This Lab, You Will Be Able To

- Distinguish the Pod/container lifecycle from the PVC/PV lifecycle and underlying storage layer.
- Create a StatefulSet with `volumeClaimTemplates` and predict the PVC name for ordinal 0.
- Inspect StorageClass, AccessMode, `volumeBindingMode`, `Bound` status, Pod Events, and CSI attach/mount behavior.
- Write dummy data to a volume, capture checksum evidence, replace a Pod safely, and verify data integrity.
- Explain the distinction between `ReadWriteOnce` and single-replica operational boundaries.
- Diagnose PVC `Pending`, `FailedMount`, `Multi-Attach`, file permission errors, and missing data caused by writing to the wrong path.
- Clean up the lab environment without accidentally deleting volumes or needed data.

> **Scope:** This is an experiment in **persistence across Pod replacement**, not a test of backup/restore, total node loss, PV corruption, storage backend failures, or database transactional consistency.

## 2. Lab Architecture Map

```mermaid
flowchart TB
  USER["Learner: kubectl<br/>verified lab context"] --> API["Kubernetes API Server"]
  API --> STS["StatefulSet pvc-probe<br/>replicas=1"]
  STS --> POD1["Pod pvc-probe-0<br/>UID=A"]
  STS --> CLAIM["PVC data-pvc-probe-0"]
  CLAIM --> PV["PersistentVolume<br/>provisioner / CSI backend"]
  POD1 -->|"mount /data"| CLAIM
  POD1 -->|"write proof.txt"| PV
  DELETE["Delete only old Pod"] -.-> POD1
  DELETE --> STS
  STS --> POD2["Pod pvc-probe-0<br/>UID=B, differs from A"]
  POD2 -->|"remount same PVC"| CLAIM
  POD2 -->|"read proof.txt<br/>and compare checksum"| PV
```

A StatefulSet is a controller maintaining desired replica counts and stable identities for each replica. With name `pvc-probe` and ordinal `0`, the expected Pod name is `pvc-probe-0`. When `volumeClaimTemplates.metadata.name` is `data`, the corresponding PVC is normally named:

```text
<volume-claim-template-name>-<statefulset-name>-<ordinal>
data-pvc-probe-0
```

Crucially: **the new Pod and old Pod share the same name but not the same UID**; the PVC is managed as an independent object and is normally retained across Pod replacements. Never assume an unchanged Pod name means the same underlying process or container instance.

### 2.1. Why Use a StatefulSet Instead of a Bare Pod?

| Option | Controller replaces Pod? | Storage identity stability | Suitable for this lesson? |
| --- | --- | --- | --- |
| Bare Pod (no controller) | Not recreated after `kubectl delete pod` | Must manually reference PVC on recreation | Not convenient for demonstrating desired state |
| Deployment + pre-existing PVC | Yes | PVC stays intact if referenced properly | Works if avoiding incompatible concurrent replicas |
| **StatefulSet + volumeClaimTemplates** | **Yes** | **Stable ordinal Pod name and PVC** | **Chosen as the main lab** |
| Deployment + `emptyDir` | Yes | Data tied to Pod; lost on Pod replacement | Useful as a control example, not the main lab |

The lab workload runs a single replica to avoid contention when using `ReadWriteOnce`. In production, a single-replica StatefulSet **does not provide HA**: replacing the Pod introduces downtime. This lab tests **data durability**, not zero-downtime availability.

## 3. Prerequisites and Safety Rules

### 3.1. Preparation

- A **lab/staging cluster** where you are allowed to create namespaces, Services, StatefulSets, PVCs, and delete test Pods. Never use a production cluster.
- Valid `kubectl` and kubeconfig; know the exact lab context.
- At least one `Ready` Node with working container runtime and CNI.
- A StorageClass supporting dynamic PV provisioning, typically via a CSI driver. Examples assume a **default StorageClass**; if none is set, specify a valid storage class explicitly.
- Appropriate RBAC permissions. Behavior may be constrained by ResourceQuota, LimitRange, Pod Security Admission, or cluster policies.
- Ability to pull `busybox:1.36.1` or an equivalent image available in the lab registry.
- At least 1 GiB of test storage available per policy; actual provisioned capacity and cost depend on the backend.

### 3.2. Set Context Before Any State-Changing Operations

Examples use **Bash/POSIX shell**. Replace `YOUR_LAB_CONTEXT` with your approved lab context; **never use a production context**.

```bash
# Read-only: list contexts.
kubectl config get-contexts

# Replace with your lab cluster context.
KUBE_CONTEXT="YOUR_LAB_CONTEXT"

# Read-only: verify exact endpoint and cluster identity.
kubectl --context "$KUBE_CONTEXT" cluster-info
kubectl --context "$KUBE_CONTEXT" get nodes -o wide
kubectl --context "$KUBE_CONTEXT" get storageclass
kubectl --context "$KUBE_CONTEXT" get namespace pvc-lab-006
```

The final `get namespace` command returns `NotFound` when the namespace does not exist yet; that is expected for a fresh lab. If the namespace **already exists**, verify ownership and existing data before proceeding; ideally pick a distinct lab namespace name and update all commands/manifests consistently **without overwriting others' resources**.

### 3.3. Data Rules

1. Write only dummy text markers—never passwords, tokens, customer records, or production data.
2. Never delete PVCs/PVs before deciding on data retention and checking the **reclaim policy**.
3. Do not SSH into nodes or launch privileged debug containers; prefer `kubectl` and API metadata.
4. Do not simulate failures by shutting down nodes or deleting volumes from a cloud console.
5. Do not substitute `hostPath` for a PVC when aiming to prove backend persistence across Pod replacements.
6. Record Pod UID, PVC UID, PV name, checksums, and UTC timestamps to distinguish lab runs.

## 4. Inspecting StorageClasses and Storage Options

Before creating a PVC, inspect StorageClasses:

```bash
kubectl --context "$KUBE_CONTEXT" get storageclasses -o wide
kubectl --context "$KUBE_CONTEXT" describe storageclass <storage-class-name>
```

Here `<storage-class-name>` is an actual name from the preceding output, not a literal string to copy.

### 4.1. Properties to Understand

| Property | Significance for the lab |
| --- | --- |
| `provisioner` | Driver/mechanism creating volumes for the StorageClass, e.g., a CSI provisioner |
| `volumeBindingMode: Immediate` | PVC can be provisioned/bound immediately before the scheduler places a Pod |
| `volumeBindingMode: WaitForFirstConsumer` | Provisioning/binding waits for the first consuming Pod to honor topology and scheduling constraints |
| `reclaimPolicy: Delete` | Deleting the PVC can delete the PV and backend data per policy/provisioner |
| `reclaimPolicy: Retain` | PV is kept after claim release; requires manual reclamation/cleanup workflow |
| `allowVolumeExpansion` | Whether PVC resizing is allowed; not needed in this lab |
| `parameters` | Driver/provider-specific settings such as tier or zone |

**Do not rush to treat a `Pending` PVC as an error** if the StorageClass uses `WaitForFirstConsumer` while no Pod references the claim or the Pod has not been scheduled yet. Cross-check Pod Events, StorageClass, node topology, and provisioner health.

### 4.2. Access Modes: What `ReadWriteOnce` Does and Does Not Guarantee

- **`ReadWriteOnce` (RWO):** the volume can be mounted read-write by **one node at a time** per storage semantics; it is not a promise that "only one Pod cluster-wide can write." Multiple Pods on the same node may still access the volume.
- **`ReadWriteMany` (RWX):** multiple nodes can mount read-write if the backend supports it; does not automatically guarantee application-level transactional consistency.
- **`ReadOnlyMany` (ROX):** multiple nodes can mount read-only.
- **`ReadWriteOncePod` (RWOP):** restricts read-write mounts to **a single Pod** on the volume when supported by CSI and Kubernetes versions.

The lab uses **RWO + a single-replica StatefulSet** for simplicity. Do not treat RWO as a distributed lock or protection against concurrent file overwrites; real data-intensive apps need their own concurrency control.

## 5. Creating a Dedicated Lab Namespace

**Cluster-mutating step:** run only after confirming `$KUBE_CONTEXT` is a lab cluster and the namespace name does not belong to someone else.

```bash
kubectl --context "$KUBE_CONTEXT" create namespace pvc-lab-006

kubectl --context "$KUBE_CONTEXT" get namespace pvc-lab-006
```

If the namespace enforces Pod Security Admission or a ResourceQuota, check policies with your lab admin and adapt the **demo workload** accordingly; do not relax RBAC or disable cluster security policies just to force it to run.

## 6. Complete Manifest: Headless Service and StatefulSet with PVC

Save the content below to **`pvc-lab.yaml` on your workstation**. It contains a Service and a StatefulSet deployed **exclusively to namespace `pvc-lab-006`**.

```yaml
apiVersion: v1
kind: Service
metadata:
  name: pvc-probe-headless
  namespace: pvc-lab-006
  labels:
    app: pvc-probe
spec:
  clusterIP: None
  selector:
    app: pvc-probe
  ports:
    - name: placeholder
      port: 8080
      targetPort: 8080
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: pvc-probe
  namespace: pvc-lab-006
  labels:
    app: pvc-probe
spec:
  serviceName: pvc-probe-headless
  replicas: 1
  selector:
    matchLabels:
      app: pvc-probe
  template:
    metadata:
      labels:
        app: pvc-probe
    spec:
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: writer
          image: busybox:1.36.1
          imagePullPolicy: IfNotPresent
          command: ["/bin/sh", "-c"]
          args: ["sleep 3600000"]
          resources:
            requests:
              cpu: 20m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: 1Gi
```

### 6.1. Why Is This Manifest Designed This Way?

| Field | Role |
| --- | --- |
| `Service.clusterIP: None` | Creates a headless Service providing network identity for the StatefulSet |
| `serviceName` | Links the StatefulSet to the Service managing network identity |
| `replicas: 1` | Single writer Pod; avoids multi-writer concurrency issues |
| `selector.matchLabels` | Matches template labels so the StatefulSet owns its Pods |
| `volumeClaimTemplates[].metadata.name: data` | Gives each ordinal a dedicated PVC, e.g., `data-pvc-probe-0` |
| `requests.storage: 1Gi` | Requests 1 GiB from the StorageClass/provisioner as supported by the backend |
| `accessModes: [ReadWriteOnce]` | Requests RWO volume semantics |
| `volumeMounts.mountPath: /data` | Process writes to the volume rather than the container writable layer |
| `runAsUser`/`fsGroup` | Runs non-root and requests filesystem group 10001 ownership where supported |
| `readOnlyRootFilesystem: true` | Prevents writes outside mounted volumes |
| `args: ["sleep 3600000"]` | Keeps the test container alive for `kubectl exec` commands |

**The headless Service in this example does not serve HTTP.** Port 8080 is just a placeholder to declare the Service; the BusyBox container opens no HTTP listener. This lab **does not** verify Service traffic or application readiness. Real apps need proper endpoints, Service ports, and functional readiness probes.

**Image and compatibility:** `busybox:1.36.1` is a public demo image; in clusters blocking external registries, substitute an approved internal image providing `sh`, `sleep`, `cat`, and `sha256sum`. In production, pin image digests per supply-chain policy. Some storage backends do not handle `fsGroup` ownership changes as expected; if the Pod hits permission errors, consult the troubleshooting section rather than switching to root or `chmod 777`.

### 6.2. If There Is No Default StorageClass

The manifest above **omits `storageClassName`**, relying on a cluster default StorageClass. If no default exists, pick an existing RWO-capable StorageClass and add the field inside **`volumeClaimTemplates[].spec`**:

```yaml
# Insert inside volumeClaimTemplates[].spec, not at top level:
storageClassName: "<ACTUAL_STORAGECLASS_NAME>"
```

Replace the placeholder with a real StorageClass name. Do not create new StorageClasses or edit cluster-scoped resources for a lab without infrastructure admin approval. If a default StorageClass was recently configured after PVC creation, behavior for unassigned PVCs varies by cluster; inspect the actual PVC object rather than guessing.

## 7. Validating and Deploying the StatefulSet

### 7.1. Validate Manifest Before Writing

```bash
# Read target cluster info:
kubectl --context "$KUBE_CONTEXT" get --raw='/version'

# Validate manifest against API Server without persisting objects.
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  apply --dry-run=server --validate=strict -f pvc-lab.yaml
```

Server-side dry-run confirms the manifest passes API/admission validation on the lab cluster at check time; it **does not** provision a real PVC or verify the container runs. If the namespace has not been created yet, namespaced objects may be rejected—which is why Step 5 created the namespace first.

### 7.2. Apply the Manifest in the Lab

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 apply -f pvc-lab.yaml

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get statefulset,service,pod,pvc -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  rollout status statefulset/pvc-probe --timeout=300s
```

Wait for the StatefulSet to become ready; provisioning duration depends on StorageClass, zone, and CSI driver. If it times out, **do not repeatedly re-apply to fix it**. Collect evidence per Section 13.

### 7.3. Expected Outcome

```text
statefulset.apps/pvc-probe     1/1   (Ready)
pod/pvc-probe-0               1/1   Running
persistentvolumeclaim/data-pvc-probe-0  Bound
service/pvc-probe-headless    ClusterIP None
```

This is an illustrative summary, not verbatim output fixed to a specific `kubectl` version. A `Running/Ready` Pod in this lab only confirms `sleep` is running; **it does not prove data can be written** until `/data` is tested.

## 8. Recording Pre-Replacement Evidence

### 8.1. Inspect Pod, PVC, and PV

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pvc data-pvc-probe-0 -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pvc data-pvc-probe-0

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pod pvc-probe-0
```

From `describe pvc`, verify `Bound` status, `StorageClass`, `Access Modes`, `Volume`, reported capacity, and Events. Record the **PV** name from `spec.volumeName` of the PVC; PVs are typically cluster-scoped resources, whereas PVCs are namespaced.

### 8.2. Record the Old Pod UID and PVC UID

```bash
# First Pod UID:
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 \
  -o jsonpath='{.metadata.uid}{"\n"}'

# PVC UID and bound PV name:
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pvc data-pvc-probe-0 \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.volumeName}{"\n"}'

# Node running the Pod; the replacement Pod may land on the same or a different node:
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 \
  -o jsonpath='{.spec.nodeName}{"\n"}'
```

**Record these three values in your log** before deleting the Pod. If you record only the name `pvc-probe-0`, the name remains identical after replacement, making it harder to prove the controller actually created a new Pod object.

### 8.3. Distinguishing "Bound" from "Mounted"

- **PVC `Bound`:** the claim has been linked to a PV by the binder/provisioner.
- **Pod `Running`:** the container runtime has started the container.
- **Actual volume mount:** kubelet/CSI mounted the volume at `/data` inside the container.
- **App read/write works:** must be verified with real data operations.

Never use one of these four signals as a substitute for the other three. A `Bound` PVC can still hit `FailedMount`; a `Running` Pod might accidentally write to `/tmp` instead of the PVC; and a mounted volume can still lack write permissions.

## 9. Writing Dummy Data and Capturing the Checksum

Here we create a verification file **on the `/data` mount path**. Write only into the lab's directory.

### 9.1. Verify Process Identity and Filesystem

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- id

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- df -h /data

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- ls -ld /data
```

`df` and `ls` check the mount and metadata, yet still do not prove a write succeeds. If the image lacks `df` or `sha256sum`, use an appropriate lab image or approved debug tool; do not alter production images just to add utilities.

### 9.2. Write Marker, Flush, and Capture Checksum

```bash
# Affects only the /data test volume of the lab Pod.
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- sh -c \
  'set -eu; umask 077; printf "pvc-lab-006:sample-001\n" > /data/proof.txt; sync; cat /data/proof.txt; sha256sum /data/proof.txt'
```

Expected output content:

```text
pvc-lab-006:sample-001
<64_HEX_CHAR_SHA256>  /data/proof.txt
```

`sync` attempts to flush pending writes to the filesystem; **it does not prove the storage backend can never lose data** under hardware failures. For this lab, the goal is ensuring the file is flushed before Pod deletion.

Record the full checksum in your verification log alongside Pod UID, PVC UID, PV name, and timestamp. There is no need to store the checksum in a ConfigMap/Secret since the data is purely dummy and non-sensitive; its sole purpose is comparison.

### 9.3. Re-Verify Before Replacing the Pod

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- \
  sha256sum /data/proof.txt

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- \
  cat /data/proof.txt
```

If the file is missing or cannot be written, **stop before deleting the Pod** and investigate mount/permissions/storage. You cannot claim data survived if it was never successfully written to the PVC in the first place.

## 10. Replacing Exactly One Pod to Observe Desired State

This is a **cluster-mutating step** that stops the Pod. Execute only in an isolated lab—never on a production database or StatefulSet without a recovery plan.

### 10.1. Delete the Current Pod Without Deleting the PVC or StatefulSet

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  delete pod pvc-probe-0 --wait=true
```

**Delete only the Pod**; do not run `kubectl delete statefulset`, `kubectl delete pvc`, or delete the namespace here. The StatefulSet still specifies `spec.replicas: 1`, so the controller recreates ordinal Pod 0 to converge back to desired state.

### 10.2. Monitor the New Pod and Volume Status

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod,pvc -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  rollout status statefulset/pvc-probe --timeout=300s

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 -o wide
```

If `get pod pvc-probe-0` returns `NotFound` right after deletion, the controller may not have finished creating the new Pod yet. Re-check once the StatefulSet creates it; never manually create a Pod with the same name to "fix" it. If rollout fails to finish, inspect Events and PVC/CSI status.

### 10.3. Why Might It Take a Moment?

The replacement Pod may need to:

1. Be scheduled to a suitable Node per resource requests, node affinity, and volume topology.
2. Wait for CSI detach/attach if the volume moves between Nodes.
3. Mount the PV via the PVC and apply filesystem ownership if supported by driver/kubelet.
4. Pull the image if absent on the Node, start the container, and reach Ready.

Wait time depends on StorageClass, provider, and Node placement. With `ReadWriteOnce`, `Multi-Attach` can appear if the old Pod/Node has not finished releasing the volume; **do not force-detach on the backend** without following storage admin runbooks.

## 11. Verifying the Pod Changed While PVC and Data Survived

### 11.1. Compare Pod UID and PVC UID

```bash
# NEW Pod UID (must differ from the UID recorded in Step 8).
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 \
  -o jsonpath='{.metadata.uid}{"\n"}'

# PVC UID / PV name (must match values before Pod replacement).
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pvc data-pvc-probe-0 \
  -o jsonpath='{.metadata.uid}{"\t"}{.spec.volumeName}{"\n"}'
```

Compare:

| Metric | Before Pod delete | After Pod replacement | Expected conclusion |
| --- | --- | --- | --- |
| Pod name | `pvc-probe-0` | `pvc-probe-0` | **Same**: StatefulSet ordinal identity |
| Pod UID | `<old-uid>` | `<new-uid>` | **Different**: Pod is a new object |
| PVC name | `data-pvc-probe-0` | `data-pvc-probe-0` | **Same** |
| PVC UID | `<pvc-uid>` | `<pvc-uid>` | **Same**: no new PVC created |
| PV name | `<pv-name>` | `<pv-name>` | **Same** in this lab |
| StorageClass | `<storageclass>` | `<storageclass>` | **Same** |

A Pod with the same name can be recreated many times; its UID and creation timestamp prove distinct Pod generations. Never substitute container restart count for Pod UID comparison.

### 11.2. Re-Read Data and Checksum from the New Pod

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- \
  cat /data/proof.txt

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- \
  sha256sum /data/proof.txt
```

**Lab PASS condition:** Content remains `pvc-lab-006:sample-001` and the SHA-256 checksum **matches identically** with the pre-deletion output. If the Pod is Ready yet the file is missing or the checksum differs, the test **FAILS** until the root cause is identified.

### 11.3. Inspect PV Status and Events After Replacement

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pvc data-pvc-probe-0

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get events --sort-by=.metadata.creationTimestamp

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pod pvc-probe-0
```

Events show scheduling, image pulls, mounts, container starts, or warnings. Events have a retention TTL and may be aggregated; not seeing an old Event does not prove it never happened.

## 12. Interpreting Results Accurately and Verification Limits

### 12.1. What Have We Proven?

When all three checks in Section 11 pass:

- The StatefulSet **successfully reconciled** the desired Pod after the old Pod was deleted.
- The new Pod reused the **same previously provisioned PVC**.
- The small test file written to the PVC's filesystem was **read back intact** after Pod replacement.

This is valid evidence of **persistence across a Pod lifecycle** under the tested configuration and timing.

### 12.2. What Have We Not Proven?

- **Does not prove Node failure survival:** the new Pod may have been scheduled onto the same Node as the old one.
- **Does not prove AZ/region survival:** the storage backend may reside in a single failure domain.
- **Does not prove backup/restore:** if the PVC/PV/backend is deleted or corrupted, data can be lost.
- **Does not prove concurrent write safety:** RWO and one replica do not replace transactional locking/consistency.
- **Does not prove throughput/latency:** one tiny file and SHA-256 do not measure real IOPS, p95, or fsync latency.
- **Does not prove Java/DB apps work:** the BusyBox container only runs `sleep`, with no business service.
- **Does not prove zero-downtime automatic failover:** a single replica experiences downtime during Pod replacement in a real app.

**Key point:** making accurate claims from test results prevents the misconception that "PVC Bound + reading one file" is enough to protect production data.

## 13. Troubleshooting: Pod `Pending` or PVC Not `Bound`

Gather evidence before altering configurations:

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pods,pvc -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pod pvc-probe-0

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  describe pvc data-pvc-probe-0

kubectl --context "$KUBE_CONTEXT" get storageclasses -o wide
kubectl --context "$KUBE_CONTEXT" get nodes -o wide
```

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| PVC `Pending`, no default StorageClass | No provisioner/class selected | `get storageclasses`, PVC spec, and Events |
| PVC `Pending` with `WaitForFirstConsumer` | Waiting for Pod scheduling to determine topology | Pod Events, Node labels, `volumeBindingMode` |
| Event `ProvisioningFailed` | CSI provisioner, quota, backend, or zone error | PVC Events, authorized CSI controller logs/metrics |
| `FailedScheduling: Insufficient cpu/memory` | Pod requests exceed remaining allocatable | `describe pod/node` and Allocated resources |
| `FailedScheduling` due to taint/affinity | Nodes fail placement constraints | Pod spec, tolerations, node labels/taints |
| `ImagePullBackOff` | Image or registry credentials/network | Pod Events, image name/registry access |
| `CreateContainerConfigError` | Missing Config/Secret or invalid container spec | Pod Events and references |
| `FailedMount` | Volume attach/mount incomplete or backend error | Pod Events, CSI daemon/controller, PVC/PV |
| `Multi-Attach` | RWO volume still attached elsewhere or contended | Pod placement, VolumeAttachment/CSI logs if authorized |
| Pod `Running` yet `/data` write gives `Permission denied` | UID/GID/ACL/`fsGroup` or read-only mount | `id`, `stat`, `securityContext`, volume mode |
| `No space left on device` | PVC full, inodes exhausted, or backend quota | `df -h`, `df -i`, exact metrics/quotas |

### 13.1. The `WaitForFirstConsumer` Case

If the StorageClass delays binding until a Pod is scheduled, seeing PVC `Pending` **right after apply** can be normal. Check whether the scheduler can place the Pod on a valid Node. Never manually create a PV or force-bind a PVC without evidence.

### 13.2. `FailedMount` or `Multi-Attach`

Record timestamps when the old Pod terminated, the new Pod scheduled, and volume mount occurred. On backends with noticeable detach/attach latency, repeatedly running `delete pod` can complicate state. Never use `kubectl delete pvc`, delete `VolumeAttachment`, shut down nodes, or force-detach from a cloud console as default remediation; follow CSI/provider runbooks when genuinely stuck.

### 13.3. Permission Errors

The lab runs as UID/GID 10001 with `fsGroup: 10001`. Some drivers support changing ownership/group on mount; other backends like NFS with `root_squash` or specific ACL policies may behave differently.

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- id

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- ls -ld /data

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  exec pvc-probe-0 -c writer -- df -h /data
```

Compare directory permissions, mount options, UID/GID, and CSI driver behavior, adjusting only via supported provisioning/permission mechanisms. **Never run `chmod -R 777` or `chown -R` on volumes holding real data** to bypass a lab error.

## 14. If the File Disappears After Replacement, How Do You Investigate?

Suppose the new Pod is `Ready`, the PVC is `Bound`, yet `cat /data/proof.txt` reports `No such file or directory`. Do not jump to blaming Kubernetes for losing data.

### Evidence-Based Investigation Steps

1. Confirm the prior write returned exit code 0, the file was readable **before** Pod deletion, and the checksum was recorded.
2. Confirm the app wrote to **`/data/proof.txt`** rather than `/tmp/proof.txt` or `/home/...` in the container writable layer.
3. Compare Pod UIDs before/after: was the Pod truly replaced, or did only the container restart?
4. Compare PVC UID and PV name before/after: was the claim accidentally deleted/recreated, renamed, or template modified?
5. Inspect `volumeMounts` in the new Pod and claims in `volumes`/`volumeClaimTemplates`: is the mount path still correct?
6. Check whether an init container, startup hook, or script overwrites the file with default content on every Pod start.
7. Inspect filesystem/backend, CSI Events, and data consistency; check for read-only remounts, I/O errors, or quotas.
8. If a backend fault exists or real important data is involved, halt testing and follow backup/recovery investigation procedures; do not keep recreating Pods until the cause is understood.

**A common design bug:** a startup script unconditionally runs `echo "default" > /data/proof.txt`. After Pod replacement the file exists, yet its checksum changed because **the application overwrote it**, not because the PVC failed to persist data.

### 14.1. Container Restart vs. Pod Replacement

| Event | Pod UID | PVC | Data on writable layer | Data on PVC |
| --- | --- | --- | --- | --- |
| Container restarts in same Pod | Unchanged | Normally unchanged | Do not rely on durability | Per volume and app semantics |
| Pod recreated by controller | **Changes** | Unchanged if refs/claim intact | Usually lost with old container/Pod | Readable if backend retains data |
| PVC deleted and new PV provisioned | Any | **UID changes** | Unrelated | Not guaranteed; may be empty |
| PV/backend lost | Any | May still show `Bound` or error | Unrelated | Risk of data loss; needs backup/DR |

This table describes typical behavior. Exact durability depends on volume type, storage provider, and write mechanisms and must be verified.

## 15. Extending the Mental Model: Deployment with PVC vs. StatefulSet

Sometimes a workload needs only **one pre-created PVC** without requiring stable network identities. A Deployment can also mount a PVC:

```yaml
# Excerpt of Deployment Pod template, not a complete manifest.
spec:
  template:
    spec:
      containers:
        - name: app
          image: registry.example.test/app:verified-tag
          volumeMounts:
            - name: durable-data
              mountPath: /data
      volumes:
        - name: durable-data
          persistentVolumeClaim:
            claimName: existing-claim
```

A Deployment **does not automatically provision per-replica PVCs** via `volumeClaimTemplates` like a StatefulSet. With a shared `ReadWriteOnce` PVC, a Deployment's rolling update can run old and new Pods concurrently; if placed on different Nodes, CSI may raise attach/multi-attach errors. If only one Pod may use an RWO volume at a time, `strategy.type: Recreate` may be needed, though it incurs downtime and still requires verifying attach/detach lifecycles.

With StatefulSet in this lab, claim `data-pvc-probe-0` is tied to ordinal 0, making storage identity verification clear. For real Java applications, choose controllers and deployment strategies based on data needs, concurrency, backups, and fault tolerance—**do not blindly pick StatefulSet in every case just because a PVC is involved**.

## 16. Persistent Data Does Not Replace Backups or Consistency Checks

PVCs decouple data lifecycles from individual Pods, but **are not backups**:

- Deleting a PVC can trigger `reclaimPolicy: Delete` and erase the backend volume.
- Accidental deletion inside the app still mutates the PVC and remains visible after Pod restarts.
- Backends can fail, suffer zone/region outages, run out of space, break permissions, or suffer slow I/O.
- Filesystem snapshots taken while a database writes are not automatically application-consistent.
- A volume may appear `Bound` yet fail reads if CSI or the backend is unhealthy.

For real workloads like PostgreSQL, Kafka, persistent Redis, or a Java service writing business files, you also need:

1. Backup/snapshot policies verified through **restore drills**.
2. Transaction controls, fsync/checkpointing, write concurrency control, and proper startup ordering.
3. Monitoring of capacity/inodes, read/write latency, error rates, and attach/mount Events.
4. RPO/RTO targets and node/volume/region loss drills as required.
5. Post-rollout, post-drain, and post-CSI/StorageClass/cluster-upgrade data verification.

**Scope summary:** This lab can PASS even with zero backups. That is valid for proving Pod replacement persistence, yet wholly insufficient for certifying production data protection.

## 17. Observing and Recording the Pod Replacement Timeline

A solid operations log includes UTC timestamps, Nodes, Pod UIDs, and data proof:

| Milestone | What to record |
| --- | --- |
| T0 — before write | Cluster/context, namespace, StorageClass, PVC/PV identifiers |
| T1 — write data | Pod UID A, `proof.txt` content, SHA-256 |
| T2 — before delete | PVC UID, PV name, Pod Ready, no mount warnings |
| T3 — delete Pod | Command and timestamp, targeting only `pvc-probe-0` |
| T4 — new Pod appears | Pod UID B, old/new Node, mount/attach Events |
| T5 — after read | Content and SHA-256 match T1; PVC UID/PV name unchanged |

Observation commands (read-only):

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pod pvc-probe-0 -o yaml

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pvc data-pvc-probe-0 -o yaml

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get events --sort-by=.metadata.creationTimestamp
```

For extended exercises, send logs/Events/metrics to centralized storage because Events expire and old Pods are garbage-collected. Do not expect `kubectl logs --previous` on the new Pod to show logs from the old Pod UID: depending on runtime and Pod lifecycle, prior container logs may no longer exist.

## 18. Controlled Extension Exercises

Extension exercises are **strictly for lab clusters and dedicated resources** and are optional for achieving the main outcome.

### Exercise A — Prove Writing to `emptyDir` Loses Data

Create a **separate test workload** using `emptyDir` to write a marker to a distinct path. After deleting the **Pod** and letting the controller create a new Pod, check if the marker persists. With `emptyDir`, data is tied to Pod lifecycle; deleting the Pod loses previous data for the new Pod.

Contrast with `/data` on the PVC in the main lab. Do not alter the volume on a StatefulSet holding test data for comparison; use a separate lab workload or namespace.

### Exercise B — Observe `WaitForFirstConsumer`

If your cluster offers a StorageClass using this mode, create an independent test with a new PVC/Pod and watch Events transition from `Pending` to `Bound` alongside scheduling decisions. Distinguish **valid topology wait** from **provisioner errors**. Never edit the default StorageClass of a shared cluster.

### Exercise C — Observe Node Migration

Only if you have **at least two lab Nodes**, a CSI driver supporting detach/attach, and maintenance permissions, try moving the Pod to another Node using an approved scheduling/cordon procedure per runbook. Ensure capacity, check taints, topology, PDBs, and attach time.

Never shut down Nodes, force-detach volumes, or delete `VolumeAttachment` objects to induce failures. If the replacement Pod lands on the same Node, record **persistence across Pod replacement** only—do not claim PASS for "cross-Node migration."

### Exercise D — Multiple Test Files and Checksums

Write multiple numbered test files and compute checksums on each; after Pod replacement verify file counts and checksums. For a sandbox database, use transactional markers and verification queries via database-consistent mechanisms. Never evaluate transactional durability of a large database using only `sha256sum`.

## 19. Cleaning Up the Lab and Protecting Data

**Critical warning:** deleting a namespace deletes PVCs inside it; when the StorageClass/PV uses `reclaimPolicy: Delete`, that can destroy backend data. Do not run cleanup if you need to keep data for investigation, comparison, or later labs.

### 19.1. Check Before Deleting

```bash
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get statefulset,service,pod,pvc -o wide

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  get pvc data-pvc-probe-0 \
  -o jsonpath='{.spec.volumeName}{"\n"}'

# Inspect the PV bound to the claim; replace with actual PV name:
kubectl --context "$KUBE_CONTEXT" get pv <pv-name> \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
```

If data must be preserved, **stop at read-only inspection**. Keep the namespace/PVC, or take a verified backup/snapshot using a supported mechanism before cleaning up. Do not assume StatefulSet/PVC retention policies are identical across all clusters.

### 19.2. Delete Only When Ready to Discard All Dummy Data

For an isolated lab where dummy data is no longer needed, an illustrative cleanup flow:

```bash
# Cluster-mutating operations: verify targeting only the lab.
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  delete statefulset pvc-probe

kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  delete service pvc-probe-headless

# ONLY after deciding to delete the test volume/data:
kubectl --context "$KUBE_CONTEXT" -n pvc-lab-006 \
  delete pvc data-pvc-probe-0
```

**Do not use `kubectl delete namespace pvc-lab-006` as a blind default cleanup before evaluating PV/PVC retention**, since it also deletes all remaining namespaced resources. With StatefulSet, if `persistentVolumeClaimRetentionPolicy` is set differently from default, scaling or deleting the controller can affect PVC deletion; always inspect the actual spec before deleting the controller. Running `delete pvc` may delete the PV and backend data or transition the PV to `Released` depending on reclaim policy and driver.

After confirming namespaced and storage resources are cleanly handled, consider deleting the lab namespace per environment procedures. Never run cleanup commands on production to test that "it only deletes the Pod."

## 20. Sample Verification Report

```text
LAB_ID: K8S-PVC-POD-REPLACE-006
Owner: <operator>
Cluster context: <verified-lab-context>
Namespace: pvc-lab-006
Controller: StatefulSet pvc-probe, replicas=1
Pod name: pvc-probe-0
StorageClass: <class-name>
AccessMode: ReadWriteOnce
PVC name: data-pvc-probe-0
PVC UID before/after: <uid> / <uid>
PV name before/after: <pv> / <pv>
Pod UID before: <uid-A>
Pod UID after:  <uid-B>
Pod node before/after: <node> / <node>
Data path: /data/proof.txt
Marker: pvc-lab-006:sample-001
SHA-256 before: <hash-A>
SHA-256 after:  <hash-B>
File readable before/after: YES / YES
Observed warning events: <none-or-details>
Start/end UTC: <timestamps>

ACCEPTANCE:
  Pod UID A != Pod UID B: PASS | FAIL
  PVC UID unchanged:     PASS | FAIL
  PV name unchanged:     PASS | FAIL
  Marker unchanged:      PASS | FAIL
  SHA-256 A == B:        PASS | FAIL
  Pod after replacement Ready: PASS | FAIL

RESULT: PASS | FAIL | BLOCKED
LIMITATIONS: <storage-class-specific-or-test-gaps>
NEXT_ACTION: <cleanup-or-further-investigation>
```

**Note:** The report does not need credentials or secret paths. Include image digests and CSI/cluster versions if the exercise requires stricter traceability.

## 21. Self-Assessment Checklist

| Question | PASS evidence |
| --- | --- |
| On the right lab cluster? | `KUBE_CONTEXT` and endpoint verified |
| Namespace strictly for this lab? | `pvc-lab-006` holds no one else's workloads |
| StorageClass/provisioner suitable? | Default or specified class supports RWO |
| Pod and PVC created? | StatefulSet `1/1`, Pod running, PVC `Bound` |
| `/data` genuinely mounts the PVC? | `volumeMounts`, `df`, and PVC/PV references |
| File written before Pod deletion succeeded? | `cat` and `sha256sum` prior to delete |
| Deleted only the Pod, not the claim? | Delete command targeted `pod/pvc-probe-0` |
| Replacement Pod actually created? | New Pod UID differs from old UID |
| Same PVC reused? | PVC UID and PV name match before/after |
| Content and checksum intact? | `proof.txt` and SHA-256 match |
| Checked warnings/Events? | `describe pod/pvc` and Events |
| Understand results do not prove DR/backup? | Lab limitations noted in report |
| Cleanup evaluated reclaim policy? | Avoided accidental PVC/PV/namespace deletion |

## 22. Summary

In Kubernetes, controllers maintain **workload desired state**, whereas PVC/PV provides a storage lifecycle **that can exist independently of the Pod lifecycle**. With a single-replica StatefulSet, deleting `pvc-probe-0` prompts the controller to recreate the Pod with a **new UID** while still binding to `data-pvc-probe-0`. The lab passes only when **PVC/PV identities remain unchanged and both the content and checksum on `/data` remain readable**.

These results demonstrate how to deploy and troubleshoot stateful workloads on a cluster: verifying StorageClass, CSI, permissions, scheduling, Events, and persistence across Pod replacement. In real environments, add appropriate replicas/availability, storage monitoring, and backup/restore strategies, because **PVC persistence does not protect against volume loss or data corruption**.
