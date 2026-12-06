# Scaling Up, Scaling Down, and Policy-Driven PVC Lifecycle Management

## Learning Objectives

In module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, learners explore Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling; while practicing deploying, updating, monitoring, and troubleshooting workloads based on **desired state** and **safe operations** principles.

Within the **StatefulSet** chapter, this lesson focuses on a scenario highly prone to data loss: **increasing or decreasing the replica count of a StatefulSet with per-Pod volumes**. After this lesson, you will be able to:

1. Explain why StatefulSet preserves Pod names, ordinals, and stable network identities when scaling.
2. Predict Pod creation/deletion order under `OrderedReady` and the effect of `Parallel`.
3. Distinguish the lifecycles of **Pods**, **PersistentVolumeClaims (PVCs)**, **PersistentVolumes (PVs)**, and data on the storage backend.
4. Configure `persistentVolumeClaimRetentionPolicy` using `whenScaled` and `whenDeleted`, understanding the `Retain` default and consequences of selecting `Delete`.
5. Practice scaling up/down, retaining and reusing PVCs, and diagnosing `Pending`, unbound PVC, or unready Pod errors.
6. Build a checklist protecting data, backups, quorum, and permissions before scaling down a stateful workload.

> **Important warning:** Scaling down can terminate processes owning data; a `Delete` policy can delete PVCs and—depending on PV/CSI `reclaimPolicy`—destroy real data. Only run commands capable of deleting storage in a **lab cluster with disposable data**. `StatefulSet` does not automatically manage database replication, leader election, backups, or consistency.

## 1. Why Does StatefulSet Differ from Deployment When Scaling?

`Deployment` manages largely interchangeable Pods via ReplicaSets. `StatefulSet` directly manages a set of Pods with **stable identity**: each Pod has an **ordinal** (index), a fixed name, and—when `volumeClaimTemplates` is configured—its own PVC.

Suppose a StatefulSet named `web` in namespace `stateful-lab` has 3 replicas with ordinals starting from 0:

| Ordinal | Pod Name | PVC Name from `data` Template | Typical DNS Identity |
| --- | --- | --- | --- |
| 0 | `web-0` | `data-web-0` | `web-0.web-headless.stateful-lab.svc.cluster.local` |
| 1 | `web-1` | `data-web-1` | `web-1.web-headless.stateful-lab.svc.cluster.local` |
| 2 | `web-2` | `data-web-2` | `web-2.web-headless.stateful-lab.svc.cluster.local` |

This example assumes a headless Service named `web-headless`, default cluster domain `cluster.local`, and unmodified `spec.ordinals.start`. Kubernetes supports configuring a non-zero starting ordinal on versions offering that feature; in such cases, calculate the actual ordinal range rather than always assuming it begins at 0.

**Stable identity does not mean a process or IP address never changes.** Pod `web-1` may be recreated on another node and receive a new Pod IP, yet retain the name `web-1` and reattach the same PVC `data-web-1` if storage infrastructure allows.

```mermaid
flowchart TB
    S["StatefulSet web: replicas=3"]
    H["Headless Service web-headless"]
    S --> P0["Pod web-0"]
    S --> P1["Pod web-1"]
    S --> P2["Pod web-2"]
    P0 --> C0["PVC data-web-0"]
    P1 --> C1["PVC data-web-1"]
    P2 --> C2["PVC data-web-2"]
    C0 --> V0["PV / backend volume 0"]
    C1 --> V1["PV / backend volume 1"]
    C2 --> V2["PV / backend volume 2"]
    H -.-> P0
    H -.-> P1
    H -.-> P2
```

The StatefulSet controller creates and maintains Pods by ordinal **without creating ReplicaSets** to track history as Deployment does. When replacing Pods for a new template, StatefulSet uses its own `updateStrategy`; our focus here is scaling and storage, though rollouts still affect Pods and availability.

## 2. Three Lifecycle Layers: Pod, PVC, and PV

Before setting deletion policies, distinguish which object is being managed:

- **Pod** runs the application and can be replaced during scaling, rescheduling, rollouts, or failures. When a Pod is deleted, its processes and ephemeral filesystem disappear.
- **PVC** is a namespaced request for storage. StatefulSet can generate PVCs from `volumeClaimTemplates` with ordinal-based names, such as `data-web-2`.
- **PV** is a cluster-scoped resource representing provisioned or managed storage. A PVC typically binds to a PV; behavior on the real volume also depends on `StorageClass`, the CSI driver, and `persistentVolumeReclaimPolicy`.

| Action | Pod | PVC from `volumeClaimTemplates` (default) | PV and real data |
| --- | --- | --- | --- |
| Delete one Pod and controller recreates it | New Pod keeps same name/ordinal | Usually **retained and reused** | Retained per existing PVC/PV |
| Scale from 3 down to 1 | `web-2` then `web-1` terminated per Pod management policy | **Retain** by default | Not automatically deleted just because Pods decreased |
| Scale from 1 back to 3 | `web-1`, `web-2` recreated | Old PVCs can be reattached | Old data may reappear |
| Delete StatefulSet object | Pods handled per propagation policy | **Retain** by default | Not automatically lost just because StatefulSet disappeared |
| Delete **PVC** | Pods using the volume may be impacted | Claim deleted per API/GC workflow | PV `Retain` or `Delete` and CSI determine next steps |

**Core takeaway:** "The Pod is gone" is completely different from "the PVC was deleted," and "the PVC was deleted" is also different from "data on the backend was physically wiped."

### 2.1. How Does `volumeClaimTemplates` Work?

Inside `StatefulSet.spec.volumeClaimTemplates`, each entry defines a PVC template. The controller creates one PVC for **each ordinal** per template. PVC names follow:

```text
<volumeClaimTemplate.metadata.name>-<statefulSet.metadata.name>-<ordinal>

data-web-0
data-web-1
data-web-2
```

Unlike `spec.volumes[].persistentVolumeClaim.claimName` pointing to a single pre-existing PVC by name, `volumeClaimTemplates` creates separate claims per ordinal. If an application requires independent storage per replica, this is the standard mechanism.

Config snippet example:

```yaml
spec:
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

If `storageClassName` is omitted, the PVC generally uses the cluster's **default StorageClass** when applicable. A lab cluster must have an appropriate provisioner/StorageClass; otherwise, claims remain `Pending`. `ReadWriteOnce` permits mounting a volume read-write by one node at a time under access mode semantics, **which does not mean only a single Pod can access the volume in all circumstances**. When single-Pod exclusivity is required and CSI supports it, evaluate `ReadWriteOncePod` and compatibility requirements.

### 2.2. Headless Service and Network Addresses

StatefulSet uses `spec.serviceName` to associate with a Service usually declared **headless**:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-headless
spec:
  clusterIP: None
  selector:
    app: web-stateful
  ports:
    - name: http
      port: 80
      targetPort: 80
```

A headless Service provides DNS for Pods with stable names, yet does not turn containers into a consistent database cluster. Under default settings, DNS endpoints are affected by readiness state; when applications require peer discovery **before Ready**, review `publishNotReadyAddresses` and the risks of publishing unready endpoints. The `cluster.local` domain may vary in custom clusters.

## 3. Scale-Up: Ordinals, Ordering, and Readiness

Suppose `web` has 1 replica (`web-0`) and scales to 3:

```bash
kubectl scale statefulset/web -n stateful-lab --replicas=3
```

With `podManagementPolicy: OrderedReady` (default), StatefulSet typically:

1. Ensures `web-0` exists and satisfies controller conditions.
2. Creates `web-1`, waiting for it to become `Running` and `Ready` per Pod management semantics.
3. Then creates `web-2` and waits similarly.

```text
Time  ──────────────────────────────────────────────────────>

web-0  [Running + Ready]─────────────────────────────────────>
web-1                  [Create → Starting → Ready]────────────>
web-2                                             [Create → Ready]──>
```

With this ordering, if `web-1` gets stuck because its PVC is not Bound, its image fails, or its readiness probe fails, `web-2` **will not be created yet**. That is an expected consequence of `OrderedReady`, not the scheduler skipping a Pod.

### 3.1. What Does `podManagementPolicy: Parallel` Mean?

When configured:

```yaml
spec:
  podManagementPolicy: Parallel
```

The controller may create/delete multiple Pods when scaling **without waiting** for each preceding Pod to become Running/Ready. This can shorten scaling time for applications whose replicas have no sequential startup dependency.

However:

- `Parallel` does not guarantee all Pods become ready simultaneously, nor does it bypass volume attach or storage topology constraints.
- It alters **Pod management ordering during scaling**, not a promise that all rolling update behaviors become parallel in the same way.
- Never choose `Parallel` just to "work around" readiness failures. If replicas have sequential or leader/follower dependencies, switching to `Parallel` can complicate failures.
- `podManagementPolicy` is a StatefulSet creation-time design choice; do not assume you can modify it freely on a running object.

## 4. Scale-Down: Which Pod Disappears and Where Is the Data?

Suppose StatefulSet `web` has 3 replicas across ordinals `0, 1, 2`; the command:

```bash
kubectl scale statefulset/web -n stateful-lab --replicas=1
```

under `OrderedReady` causes the controller to remove from highest ordinal to lowest: **`web-2`, then `web-1`**. `web-0` remains as the retained replica. Before each Pod disappears, containers get an opportunity for controlled termination honoring `terminationGracePeriodSeconds` and relevant hooks/signals.

**Do not assume this is automatically data-safe.** A database instance on `web-2` may be the current leader or hold partitions/chunks not yet fully replicated. Kubernetes does not automatically move shards, flush transactions, rebalance replicas, or preserve quorum.

### 4.1. Under the Default `Retain` Policy

When scaling from 3 down to 1, PVCs `data-web-1` and `data-web-2` normally **still exist**:

```bash
kubectl get pods -n stateful-lab -l app=web-stateful
kubectl get pvc -n stateful-lab
```

At this point a claim may stay `Bound` even with no Pod using it. If scaled back up to 3, the controller **reuses the same-named PVCs** if still valid, rather than treating those ordinals as brand-new data stores.

**Benefit:** lowers the risk of data loss from simple replica adjustments. **Trade-off:** storage can continue accruing costs after scale-down, and old data may be incompatible with newer application versions or changed data topology.

### 4.2. Do Not Confuse Scaling with Deleting PVCs

`kubectl scale` modifies `.spec.replicas`. It is **not** `kubectl delete pvc`. Whether claims are deleted or kept depends on StatefulSet's retention policy, owner references, the controller, and garbage collection; whether underlying volumes are deleted or kept also depends on PV/CSI settings.

Therefore, before scaling down, treat **Pod count**, **which PVCs must stay**, **scale-up rollback feasibility**, **backups**, and **storage cost** as distinct decisions.

## 5. PVC Lifecycle Policy: `whenScaled` and `whenDeleted`

Kubernetes supports the field:

```yaml
spec:
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
```

This policy applies to **PVCs generated from StatefulSet's `volumeClaimTemplates`**. On Kubernetes versions supporting this feature (stable since Kubernetes v1.32), both fields accept **`Retain`** or **`Delete`**. If omitted, the default behavior is **`Retain`**.

### 5.1. Meaning of Each Field

- **`whenScaled`:** policy for PVCs of ordinals removed from the replica range when the StatefulSet **scales down**.
  - `Retain`: keeps those PVCs for future scale-up or recovery.
  - `Delete`: Kubernetes sets appropriate owner reference/garbage collection relationships so PVCs of downscaled Pods are deleted **after the corresponding Pod terminates** cleanly.
- **`whenDeleted`:** policy when the **StatefulSet object is deleted**.
  - `Retain`: keeps PVCs from `volumeClaimTemplates` for recovery or continued manual management.
  - `Delete`: allows Kubernetes to delete StatefulSet-created PVCs when the StatefulSet is deleted via owner references/garbage collection.

| `whenScaled` | `whenDeleted` | Scale 3 → 1 | Delete StatefulSet |
| --- | --- | --- | --- |
| `Retain` | `Retain` | Keeps PVCs of `web-1`/`web-2` | Keeps existing PVCs |
| `Delete` | `Retain` | Deletes PVCs of removed ordinals per workflow | Keeps remaining PVCs on StatefulSet deletion |
| `Retain` | `Delete` | Keeps PVCs of removed ordinals | Deletes covered PVCs on StatefulSet deletion |
| `Delete` | `Delete` | Deletes PVCs of removed ordinals | Deletes remaining PVCs on StatefulSet deletion |

**This is a PVC-resource policy**, not a direct guarantee that data is wiped from physical hardware or recoverable. Manually created PVCs and PVCs outside `volumeClaimTemplates` are not automatically governed by this policy.

### 5.2. Controller and `ownerReferences`

The StatefulSet controller uses `metadata.ownerReferences` on PVCs to express lifecycle per policy. For example, with `whenScaled: Delete`, the controller adjusts ownership of the PVC matching an ordinal about to be removed before the Pod terminates; the garbage collector can then delete the PVC once the corresponding owner object is gone.

Operational implications:

1. **Deletion is asynchronous.** Do not assume PVCs/PVs disappear the instant `kubectl scale` returns.
2. **Never force-delete Pods using volumes** merely to speed up scaling; that risks data integrity, attach/detach states, or ownership handling.
3. If the controller, garbage collector, or a node is unhealthy, actual sequence timing may lag or need operator investigation.
4. Before switching a policy from `Retain` to `Delete` on a live system with PVCs, read the version-specific docs and inspect owner references; changing the policy can bring eligible PVCs under deletion management.

Inspect policy and owner references:

```bash
kubectl get statefulset web -n stateful-lab \
  -o jsonpath='{.spec.persistentVolumeClaimRetentionPolicy}{"\n"}'

kubectl get pvc data-web-1 -n stateful-lab -o yaml
kubectl describe statefulset web -n stateful-lab
```

### 5.3. `whenDeleted: Delete` Differs from Namespace Deletion

When deleting the **StatefulSet object**, `whenDeleted` controls retention of template-generated PVCs. However, if you **delete the entire namespace**, Kubernetes deletes all namespaced PVCs inside it, **even if the StatefulSet had `Retain` configured**. Therefore:

- `kubectl delete statefulset web -n stateful-lab` and
- `kubectl delete namespace stateful-lab`

are not equivalent for data protection. **Do not treat `whenDeleted: Retain` as a guardrail against namespace deletion.**

## 6. PV `reclaimPolicy`: The Second Layer Deciding Backend Data

PVs have `spec.persistentVolumeReclaimPolicy`, commonly:

| PV `reclaimPolicy` | When the PVC is deleted, what typically happens | Remaining responsibility |
| --- | --- | --- |
| `Delete` | Kubernetes and the provisioner/CSI typically request deletion of the PV and backend volume per driver capabilities | Verify driver behavior, snapshots/backups, and actual deletion timing |
| `Retain` | The PV and underlying volume remain for manual administration/reclamation | Handle `Released` PV, old `claimRef`, residual data, and safe reuse |

Two independent yet connected policies:

```text
StatefulSet whenScaled/whenDeleted
           |
           v
      Keep or delete PVC
           |
           v
  PV reclaimPolicy: Retain / Delete
           |
           v
   Volume and data on storage backend
```

For instance, `whenScaled: Delete` combined with PV `reclaimPolicy: Delete` can **delete the real volume** on scale-down. Conversely, `whenScaled: Retain` preserves the PVC so `reclaimPolicy` is not triggered simply by reducing replicas.

Inspect policies with read-only commands:

```bash
kubectl get storageclass
kubectl get pvc -n stateful-lab -o wide
kubectl get pv
kubectl describe pvc data-web-0 -n stateful-lab
```

Do not guess a PVC's PV merely by similar naming: check `spec.volumeName` on the PVC, `claimRef` on the PV, and `storageClassName`. For external CSI/backends, inspect provisioner logs and the storage system to confirm whether a real volume still exists or was deleted.

**Backup and snapshots are separate concerns:** keeping a PVC does not replace backups; PV snapshots do not automatically guarantee database consistency while an app is writing. Critical data requires application-consistent backups, restore drills, encryption, and defined RPO/RTO targets.

## 7. Hands-On Lab: Scaling StatefulSet While Retaining Data

This lab demonstrates **`Retain`** first; the `Delete` experiment is separated as an **optional test with a data-loss warning**. Never run on production StatefulSets. Requirements:

- A lab cluster with `Ready` nodes, functioning DNS/CNI, and permission to create namespaces.
- A **default StorageClass supporting dynamic provisioning**, or you explicitly add a valid `storageClassName` into the PVC template.
- Sufficient capacity and `get/list/watch/create/update/delete` permissions for lab resources.
- Images `nginx:1.27-alpine` and `busybox:1.36` accessible from nodes; versions here are lab examples.

### 7.1. Prepare Namespace and Inspect Storage

```bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclass
kubectl create namespace stateful-lab
```

**If the namespace already exists with someone else's data, choose another lab name and update it consistently across all examples.** If no suitable StorageClass exists, do not apply the manifest and randomly delete PVCs to "fix" Pending errors; configure proper storage infrastructure first.

### 7.2. Create the Headless Service and StatefulSet

Save as `stateful-scale-demo.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web-headless
  namespace: stateful-lab
spec:
  clusterIP: None
  selector:
    app: web-stateful
  ports:
    - name: http
      port: 80
      targetPort: 80
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web
  namespace: stateful-lab
spec:
  serviceName: web-headless
  replicas: 2
  podManagementPolicy: OrderedReady
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
  selector:
    matchLabels:
      app: web-stateful
  template:
    metadata:
      labels:
        app: web-stateful
    spec:
      terminationGracePeriodSeconds: 30
      initContainers:
        - name: seed-content
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              if [ ! -f /data/index.html ]; then
                printf 'created-by=%s\n' "$HOSTNAME" > /data/index.html
              fi
          volumeMounts:
            - name: data
              mountPath: /data
      containers:
        - name: nginx
          image: nginx:1.27-alpine
          ports:
            - name: http
              containerPort: 80
          volumeMounts:
            - name: data
              mountPath: /usr/share/nginx/html
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              cpu: "200m"
              memory: "128Mi"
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

**Design explanation:**

- The headless Service and `serviceName` give `web-0` and `web-1` stable network identity.
- The init container writes `index.html` **only when absent**, so recreating a Pod does not overwrite data retained on the PVC.
- `volumeClaimTemplates` creates `data-web-0` and `data-web-1`, each requesting `1Gi`. Provisioning and physical limits belong to StorageClass/CSI.
- `whenDeleted: Retain` and `whenScaled: Retain` explicitly declare PVC retention for observation in this lesson.
- NGINX serves HTTP from the volume; this is strictly a **file-persistence test pattern**, not a production data storage configuration.

### 7.3. Initialize and Observe

```bash
kubectl apply -f stateful-scale-demo.yaml

kubectl rollout status statefulset/web \
  -n stateful-lab --timeout=180s
kubectl get statefulset,pods -n stateful-lab -o wide
kubectl get pvc -n stateful-lab
kubectl get pv
```

With proper infrastructure, expect two Ready Pods `web-0`/`web-1` and two Bound PVCs `data-web-0`/`data-web-1`. If PVCs remain `Pending`, inspect StorageClass, volume binding mode, provisioner, and node topology before proceeding.

Check file contents:

```bash
kubectl exec -n stateful-lab web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html

kubectl exec -n stateful-lab web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Expect `created-by=web-0` and `created-by=web-1` respectively. This proves the two ordinals use distinct datasets; it does not prove performance or durability of the storage backend.

### 7.4. Scale from 2 Up to 3

Open a watch terminal if desired:

```bash
kubectl get pods -n stateful-lab -l app=web-stateful -w
```

In another terminal:

```bash
kubectl scale statefulset/web -n stateful-lab --replicas=3
kubectl rollout status statefulset/web \
  -n stateful-lab --timeout=180s
kubectl get pods -n stateful-lab -l app=web-stateful -o wide
kubectl get pvc -n stateful-lab
```

With `OrderedReady`, `web-2` is created once preceding ordinals meet conditions. A new PVC **`data-web-2`** is created and bound if the provisioner works. Stop the watch with **Ctrl+C** after observing.

### 7.5. Scale Down to 1 with `Retain`

```bash
kubectl scale statefulset/web -n stateful-lab --replicas=1
kubectl get pods -n stateful-lab -l app=web-stateful -w
```

Watch `web-2` and `web-1` enter `Terminating` and disappear; cancel watch once settled. Inspect:

```bash
kubectl get statefulset web -n stateful-lab
kubectl get pods -n stateful-lab -l app=web-stateful
kubectl get pvc -n stateful-lab -o wide
```

Expect only Pod `web-0` to remain, yet **all three PVCs** `data-web-0`, `data-web-1`, `data-web-2` still exist under the `Retain` policy. If a Pod stays `Terminating`, wait for normal termination; do not force-delete to rush the lab.

### 7.6. Scale Back to 3 and Verify Data Reuse

```bash
kubectl scale statefulset/web -n stateful-lab --replicas=3
kubectl rollout status statefulset/web \
  -n stateful-lab --timeout=180s

kubectl exec -n stateful-lab web-1 -c nginx -- \
  cat /usr/share/nginx/html/index.html
kubectl exec -n stateful-lab web-2 -c nginx -- \
  cat /usr/share/nginx/html/index.html
kubectl get pvc -n stateful-lab -o wide
```

With the existing PVCs still Bound, new Pods at those ordinals reuse their corresponding claims. The file written once by the init container remains because the init script **does not overwrite** existing files. Note: keeping PVCs does not replace backups, and file content in this demo does not simulate full database consistency.

### 7.7. Verify When a Single Pod Is Recreated

You can test on the **lab cluster**, while `whenScaled/whenDeleted` remain `Retain`:

```bash
kubectl delete pod web-0 -n stateful-lab --wait=true
kubectl wait --for=create pod/web-0 -n stateful-lab --timeout=120s
kubectl wait --for=condition=Ready pod/web-0 \
  -n stateful-lab --timeout=180s

kubectl exec -n stateful-lab web-0 -c nginx -- \
  cat /usr/share/nginx/html/index.html
```

Expected output still belongs to `web-0`. If the Pod stalls because the volume has not detached from the old node, troubleshoot CSI/`VolumeAttachment` rather than deleting the PVC. When Pods have stable identities and PVCs remain, the controller can recreate Pods without initializing fresh data stores.

## 8. Testing `whenScaled: Delete` — Only When Data Loss Is Acceptable

**This section is optional and can delete volumes.** Run only after observing `Retain`, and strictly with lab `data-web-*` PVCs you are ready to destroy permanently. If unsure of the PV/StorageClass `reclaimPolicy` or whether any data must be kept, **skip this section**.

In the lab, patch the policy specifically for scale-down:

```bash
kubectl patch statefulset web -n stateful-lab \
  --type=merge \
  -p '{"spec":{"persistentVolumeClaimRetentionPolicy":{"whenDeleted":"Retain","whenScaled":"Delete"}}}'

kubectl get statefulset web -n stateful-lab \
  -o jsonpath='{.spec.persistentVolumeClaimRetentionPolicy}{"\n"}'
```

Once you confirm the cluster supports the feature and all lab PVCs are truly disposable:

```bash
# WARNING: this command triggers deletion of scaled-down ordinal PVCs per policy
kubectl scale statefulset/web -n stateful-lab --replicas=1

kubectl get pods -n stateful-lab -l app=web-stateful -w
```

Once `web-2` and `web-1` terminate, stop watch and check:

```bash
kubectl get pvc -n stateful-lab
kubectl get pv
kubectl describe statefulset web -n stateful-lab
```

Expect PVCs for removed ordinals to be cleaned up **asynchronously**; when PVs/backends disappear depends on garbage collection and CSI/reclaim policy. If `reclaimPolicy: Delete`, volume data may be wiped; if `Retain`, PVs and backends may remain needing administrative cleanup.

**Do not flip `whenScaled` back to `Retain` thinking deleted data is restored.** Once a claim/volume is lost, creating a new PVC with the same name does not bring back the old bytes. Restoring data requires valid backups/snapshots and a proper restore workflow.

## 9. When Deleting the StatefulSet: `whenDeleted` Policy and Cleanup

With the initial manifest, `whenDeleted: Retain`: deleting just the StatefulSet does not make PVCs vanish automatically. Example cleanup commands once the lab is completely finished:

```bash
kubectl delete statefulset web -n stateful-lab
kubectl delete service web-headless -n stateful-lab
kubectl get pvc -n stateful-lab
```

**Do not automatically delete the namespace at this step** if the goal is retaining PVCs for inspection or recovery. Deleting namespace `stateful-lab` deletes **all namespaced PVCs inside it**, regardless of `whenDeleted: Retain` previously configured on the StatefulSet.

If your goal is **completely wiping lab data**, make an explicit decision only after:

1. Confirming no backups or data need to be kept.
2. Confirming which exact PVCs are authorized for deletion and are no longer in use by Pods.
3. Checking PV `reclaimPolicy` and backend impact.
4. Deleting individual lab PVCs or the lab namespace **only after verification** per organizational policy.
5. Verifying PVs/CSI do not leave billable volumes or sensitive residual data behind unexpectedly.

Never run `kubectl delete pvc --all` in a shared namespace or use force deletion for "fast cleanup." If `whenDeleted: Delete` was set on the StatefulSet, deleting the StatefulSet can initiate PVC deletion per policy; that is a destructive operation requiring prior review.

## 10. Common Operational Risks When Scaling StatefulSets

### 10.1. Stateful Apps Need Data-Topology Awareness

StatefulSet only stabilizes identity and storage; it **does not know** which node is primary, which shard holds replicas, or which transactions are committed. Before scaling down a database, message broker, or distributed system, verify:

- **Quorum:** will shrinking break the majority needed for consensus?
- **Replication:** has the replica being removed synced all data elsewhere?
- **Leader/partitions:** have leadership transfer and data rebalancing completed before terminating the Pod?
- **Graceful shutdown:** does the app handle `SIGTERM`, `preStop`, and `terminationGracePeriodSeconds` properly?
- **Rollback:** will retained PVCs contain compatible data if replicas scale back up?

Changing `replicas: 3` to `replicas: 1` may be valid in the Kubernetes API while being **catastrophically wrong at the business/data layer**.

### 10.2. `OrderedReady` Blocked by an Unready Pod

With `podManagementPolicy: OrderedReady`, if `web-1` is not Ready, creation of `web-2` is deferred. Run:

```bash
kubectl get pods -n stateful-lab -o wide
kubectl describe pod web-1 -n stateful-lab
kubectl get pvc -n stateful-lab
kubectl get events -n stateful-lab \
  --sort-by=.metadata.creationTimestamp
```

Check in order: is the PVC Bound, did the scheduler place the Pod on a node, did CSI attach/mount fail, did the image pull, and is readiness valid. Switching to `Parallel` does not fix PVC/CSI errors and can put multiple Pods into the same broken state.

### 10.3. Storage Topology and Pod Mobility

A PVC backed by a volume in one zone/node may **fail to attach** if a Pod is placed in an incompatible region. `StorageClass.volumeBindingMode: WaitForFirstConsumer` helps coordinate initial provisioning with scheduling decisions, yet does not guarantee volumes can move freely later.

PV `nodeAffinity` constraints, CSI attach/detach limits, access modes, topology, taints/tolerations, and quotas can leave Pods `Pending` even when the cluster has abundant CPU/RAM. Never delete PVCs to force the system to create fresh volumes without backups.

### 10.4. Resizing PVCs Is Not Simply Editing `volumeClaimTemplates`

In many Kubernetes versions, most `StatefulSet.spec` fields—including `volumeClaimTemplates`—**cannot be modified directly** after creation like Deployment's flexible fields. To expand storage:

1. Verify the StorageClass has `allowVolumeExpansion: true` and CSI/PV support expansion.
2. Plan resizing **existing PVCs** via supported procedures.
3. Determine whether filesystem resizing, Pod restarts, or app steps are needed.
4. Reconcile the size mismatch between existing PVCs and the template for future ordinals per cluster/app guidance.

Never blindly delete and recreate a StatefulSet/PVC just to change `storageClassName` or capacity. Only do so under a tested migration/backup plan.

### 10.5. HPA and Node Autoscaling Do Not Understand App Data

HPA can adjust StatefulSet `replicas` via the scale subresource when configured, yet CPU metrics do not indicate whether adding or removing a database replica is safe. Node autoscalers likewise manage machine capacity by their own model without performing application rebalancing or backups.

For StatefulSets, enable autoscaling only when the stateful software or operator explicitly defines safe member join/leave, data distribution, quorum checks, and PVC handling. Otherwise, use human-reviewed scaling procedures.

## 11. Troubleshooting Table

| Symptom | Possible cause | Investigation / resolution |
| --- | --- | --- |
| PVC `Pending` after creating StatefulSet | Missing StorageClass/provisioner, insufficient capacity, binding mode, or topology | `kubectl describe pvc`, `kubectl get storageclass`, Events, and CSI logs |
| Pod `Pending` even though PVC is Bound | PV node affinity, attach limits, taints, resources, or topology | `kubectl describe pod`, PV node affinity, scheduler events |
| Only `web-0` exists, no `web-1` | `OrderedReady` waiting on previous ordinal Ready | Inspect lower Pod, readiness, PVC, and Events |
| Scaled down yet PVCs remain | `whenScaled: Retain` or pending cleanup | Check policy, owner references, and Pod state |
| PVCs vanished after scale-down | `whenScaled: Delete` enabled, GC cleaned claims | Check owner refs, PV reclaim, and backups; do not scale up expecting "data recovery" |
| StatefulSet deleted yet PVCs remain | `whenDeleted: Retain` | May be expected behavior; decide retention manually |
| Deleting namespace deleted PVCs | Namespace deletion garbage-collects namespaced resources | Use backup/restore if needed; never rely on `whenDeleted: Retain` |
| PV shows `Released` after PVC deletion | `persistentVolumeReclaimPolicy: Retain` | Controlled administrative PV/backend reclamation workflow |
| New Pod cannot mount old volume | CSI attach/detach, `accessMode`, node/zone, `claimRef` | Events, PVC/PV, `VolumeAttachment`, and CSI logs |
| Scale-down caused data cluster quorum loss | Distributed app lacks sufficient voting members | Restore topology per app runbook, not merely adjusting `replicas` |
| PVC size increased yet capacity unchanged | Driver/StorageClass unsupported, filesystem resize incomplete | PVC conditions/Events, CSI, volume expansion docs |
| StatefulSet refuses `volumeClaimTemplates` edit | Field does not support direct updates | Plan separate PVC resize/migration; avoid deleting data |

Read-only diagnostic commands:

```bash
kubectl get statefulset web -n stateful-lab -o yaml
kubectl describe statefulset web -n stateful-lab
kubectl get pods,pvc -n stateful-lab -o wide
kubectl describe pvc data-web-0 -n stateful-lab
kubectl get pv -o wide
kubectl get events -n stateful-lab \
  --sort-by=.metadata.creationTimestamp
```

If nodes or CSI have issues, combine kubelet/provisioner/attacher logs and control-plane events within your authorized access scope. Never manually edit PV `claimRef`, strip finalizers, or force-delete `VolumeAttachment` objects without understanding attach status and active writes.

## 12. Checklist Before Scaling Replicas or Changing Retention Policies

- [ ] Confirmed correct kubeconfig context, namespace, StatefulSet, and GitOps/Helm/operator source.
- [ ] Identified actual ordinals, `spec.replicas`, `podManagementPolicy`, update strategy, and readiness state.
- [ ] Documented which Pods/PVCs will be impacted by scaling, especially removed higher ordinals.
- [ ] Checked replication, leader, quorum, partitioning, and data synchronization **at the application layer**.
- [ ] Verified `persistentVolumeClaimRetentionPolicy.whenScaled` and `whenDeleted` without guessing from StatefulSet names.
- [ ] Checked StorageClass, CSI, PV `reclaimPolicy`, and backup/restore capability; confirmed backend volume deletion impact.
- [ ] Before enabling `Delete`, proved data is disposable or backups have been **restore-tested**.
- [ ] Checked node capacity, quotas, PVC binding mode, storage topology, access modes, and attach/detach limits.
- [ ] Budgeted time for scaling/termination; avoid force-deleting Pods or PVCs while writes occur.
- [ ] Monitored Pod/PVC conditions, Events, and app health, not just replica counts in `kubectl get statefulset`.
- [ ] On scale-back-up, verified old data remains compatible, app boots safely, and endpoints/replication work.
- [ ] Synced changes back to the source of truth so another controller does not overwrite `replicas` or retention policies.

## 13. Self-Check Questions

1. For StatefulSet `web` with 3 replicas starting at ordinal 0, scaling down to 1 typically terminates which Pods?
2. With `whenScaled` left at default, is PVC `data-web-2` deleted merely because `web-2` was scaled down?
3. When scaling from 1 back to 3, what enables `web-2` to reuse its old data?
4. Does `podManagementPolicy: Parallel` ensure a database distributes data and preserves quorum?
5. Why does `whenScaled: Delete` combined with PV `reclaimPolicy: Delete` carry high data-loss risk?
6. Does `whenDeleted: Retain` keep PVCs when you delete **the entire namespace**?
7. Does StatefulSet manage ReplicaSets like Deployment?
8. Why can a Pod with a stable name/DNS still get a new IP address after recreation?
9. When a PVC is `Pending`, why is changing replica count or arbitrarily deleting the claim not the first step?
10. Why can HPA scaling a StatefulSet on CPU be unsafe for distributed databases?
11. Does retaining PVCs count as a reliable backup if a volume is corrupted or ransomware modifies data?
12. Why shouldn't you delete and recreate a StatefulSet/PVC just to change storage size or StorageClass?

**Hints:** (1) `web-2` and `web-1`; (2) no, default is `Retain`; (3) the ordinal-named PVC still exists and can reattach; (4) no; (5) GC-deleted claims can trigger physical volume deletion; (6) no, namespace deletion removes namespaced resources; (7) no, StatefulSet manages Pods directly; (8) a new Pod gets a new IP while name/ordinal stay stable; (9) must check StorageClass/provisioner/topology and Events; (10) Kubernetes does not know data topology; (11) no; (12) risk of data loss or unintended volume replacement.

## Summary

StatefulSet maintains **ordinal-based Pod identity** and can provision a **stable PVC per replica** via `volumeClaimTemplates`. When scaling up, `OrderedReady` typically creates Pods in ascending order waiting for Ready; when scaling down, the controller processes higher ordinals first. Pod ordering addresses only part of orchestration and **does not replace application-level data consistency, replication, or quorum**.

Storage lifecycles must be read across two layers: **`persistentVolumeClaimRetentionPolicy.whenScaled/whenDeleted` decides whether StatefulSet-created PVCs are kept or deleted**, while **PV and CSI `persistentVolumeReclaimPolicy`** determines the downstream fate of the backend volume. The `Retain` default lowers the risk of accidental deletion during scaling, yet is neither a backup nor protection against namespace deletion. Every scale-down or switch to `Delete` must be paired with checks on ordinals, backups, data topology, StorageClass/CSI, recovery readiness, and post-change observation.
