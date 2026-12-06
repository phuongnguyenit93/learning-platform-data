# Handling StatefulSet Pods Stuck During Updates or Node Failures

## Learning Objectives

StatefulSet manages Pods with **stable identity and ordered lifecycles**. This is valuable for databases, message brokers, and systems requiring volumes bound to individual members, yet it also makes troubleshooting markedly different from Deployment. One unready Pod can block updates to all other Pods; an unreachable node can leave a Pod neither confirmed stopped nor able to safely move its volume to a new node.

This lesson belongs to the **StatefulSet** chapter of the Kubernetes operations path: from Pods, Services, networking, storage, scheduling, and RBAC to monitoring, updates, autoscaling, and desired-state troubleshooting. After studying this lesson, you will be able to:

1. Explain why ordinals, Pod identity, and per-Pod PVCs make StatefulSet handle rollouts and node failures differently from Deployment.
2. Read `spec.updateStrategy`, `spec.podManagementPolicy`, `status.currentRevision`, `updateRevision`, and Pod state to distinguish a slow rollout from a genuinely stuck rollout.
3. Diagnose `Pending`, `NotReady`, `CrashLoopBackOff`, `Terminating`, and `Unknown` Pods as well as volume attach/mount errors.
4. Recover from a broken Pod template update by reverting configuration and handling the unready Pod in the proper order, **without deleting data**.
5. Establish a procedure for handling `NotReady`/unreachable nodes, confirming the old node has stopped (**fencing**) before taking forced actions that risk split-brain writers.
6. Practice safely on a lab cluster with StorageClass/PVCs and understand the limits of a drill compared to production data recovery.

## 1. What Makes StatefulSet Different from Deployment?

StatefulSet preserves stable identity for each member via **ordinals**, typically named `web-0`, `web-1`, `web-2`. When a Pod is recreated, its expected name/ordinal is retained, whereas **UID, node, and IP can change**. When `volumeClaimTemplates` is used, each ordinal typically has its own PVC, such as `data-web-0`, `data-web-1`.

~~~mermaid
flowchart TD
    S["StatefulSet web<br/>replicas: 3"]
    H["Headless Service web-hl<br/>stabilizes per-Pod DNS names"]
    P0["Pod web-0<br/>ordinal 0"]
    P1["Pod web-1<br/>ordinal 1"]
    P2["Pod web-2<br/>ordinal 2"]
    V0[("PVC data-web-0")]
    V1[("PVC data-web-1")]
    V2[("PVC data-web-2")]
    S --> P0
    S --> P1
    S --> P2
    H -.-> P0
    H -.-> P1
    H -.-> P2
    P0 --- V0
    P1 --- V1
    P2 --- V2
~~~

Key troubleshooting facts:

- **Identity does not change just because a Pod is replaced:** a new `web-1` can reattach `data-web-1`, though successful attachment depends on volume type and old-node state.
- **Data is not automatically replicated across ordinals:** `web-0`'s PVC differs from `web-1`'s PVC. StatefulSet does not implement database replication or leader election.
- **Default ordering can block progress:** if `web-2` is updating and fails to become Ready, the controller will not update `web-1`.
- **Simply deleting a Pod does not solve every issue:** the controller may recreate the Pod with the same error; force-deleting during a node partition can leave two processes believing they are member `web-1`.

### Network Identity and Data

With headless Service `web-hl` in namespace `stateful-lab`, individual Pods can be addressed by names such as:

~~~text
web-0.web-hl.stateful-lab.svc.cluster.local
web-1.web-hl.stateful-lab.svc.cluster.local
~~~

DNS may depend on Ready state and address publication policy; a stable name **does not guarantee the Pod is always reachable**. Pod IPs can change upon recreation. Data consistency, fencing, and application failover remain responsibilities of the stateful software and operations team.

## 2. Why Do Pods Get Stuck When Updating a StatefulSet?

### 2.1. Default `RollingUpdate` Proceeds in Reverse Ordinal Order

StatefulSet normally uses `updateStrategy.type: RollingUpdate`. Under default **OrderedReady** update behavior, the controller starts by replacing the highest-ordinal Pod and waits for the new Pod to be **Running and Ready** (and past `minReadySeconds` if set) before moving to lower ordinals.

Example StatefulSet with three Pods updating from v1 to v2:

~~~mermaid
flowchart TD
    A["web-0, web-1, web-2<br/>v1 Ready"]
    B["Change Pod template to v2"]
    C["Replace web-2 -> v2<br/>wait for Ready"]
    D{"web-2 Ready?"}
    E["Replace web-1 -> v2"]
    F["Replace web-0 -> v2"]
    G["Rollout complete"]
    X["Rollout blocked<br/>web-1 and web-0 stay on v1"]
    A --> B --> C --> D
    D -->|"No"| X
    D -->|"Yes"| E --> F --> G
~~~

**The order illustrated above may vary when special strategies are configured or versions support additional features; check actual configuration and state.** In standard mode, one failing Pod is enough to keep all lower ordinals from updating.

### 2.2. `podManagementPolicy` Is Not a Rollout Fix Button

Two common policies:

| Field | Meaning | Warning |
|---|---|---|
| `podManagementPolicy: OrderedReady` (default) | Creates/scales in ordinal order waiting on corresponding conditions | A lower-ordinal Pod not Ready can block scale-up. |
| `podManagementPolicy: Parallel` | Allows creating or deleting Pods concurrently during **scaling** | **Does not turn default rolling updates into parallel updates**; changing policy will not fix a broken new Pod. |

This matters during incidents: if a StatefulSet is blocked at `web-2` during a rollout, setting `podManagementPolicy: Parallel` is not a reliable way to "bypass" the broken Pod.

### 2.3. `partition` Can Make "Not Updating" Intentional by Design

Another configuration:

~~~yaml
updateStrategy:
  type: RollingUpdate
  rollingUpdate:
    partition: 2
~~~

With 0-based ordinals and `replicas: 3`, Pods at ordinal **2 or above** are eligible for updates. `web-0` and `web-1` retain the old Pod template. If `partition` exceeds the replica count, no Pods update because none meet the ordinal threshold.

This may be an **intentional canary/staged rollout**, not a hung controller. Check `partition` and release plans before diagnosing a fault.

### 2.4. `OnDelete` Requires Deliberate Pod Deletion

~~~yaml
updateStrategy:
  type: OnDelete
~~~

With `OnDelete`, updating the Pod template **does not automatically** replace existing Pods. A Pod is recreated from the new template only when the old Pod is deleted or removed. Forgetting this strategy can trick operators into thinking a rollout is stuck when StatefulSet is behaving exactly as configured.

Do not mass-delete stateful Pods to force updates: account for replication, quorum, and application data preservation plans.

## 3. States to Read Before Acting

Before making changes, confirm context, namespace, and StatefulSet name. With example `web` in `stateful-lab`:

~~~bash
kubectl config current-context
kubectl -n stateful-lab get statefulset web -o wide
kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab get pods -l app=web -o wide
kubectl -n stateful-lab get pvc
~~~

Key fields:

| Field | Interpretation |
|---|---|
| `spec.replicas` | Desired number of StatefulSet members. |
| `spec.template` | Pod template toward which the controller reconciles per current strategy. |
| `spec.updateStrategy` | `RollingUpdate`/`OnDelete`, `partition`, and supported options. |
| `spec.podManagementPolicy` | Scaling ordering mode; do not confuse with update strategy. |
| `status.replicas` | Number of replicas observed by the controller. |
| `status.readyReplicas` | Number of Pods reported Ready. |
| `status.availableReplicas` | Number of Available Pods (when reported by the API version). |
| `status.currentRevision` | Revision the controller treats as current/previous during orchestration. |
| `status.updateRevision` | Revision of the Pod template the controller aims to deploy. |
| `status.currentReplicas`, `updatedReplicas` | Pod counts matching each revision, when reported. |
| `metadata.generation` and `status.observedGeneration` | Declared generation vs. generation observed by controller; spots whether the controller has not caught up yet. |

If `currentRevision` differs from `updateRevision` and a new Pod is not Ready, a rollout may be mid-transition. Still, **matching revisions do not prove the application is healthy**; verify Ready/Available Pod counts and application checks.

StatefulSet manages **ControllerRevisions** to store Pod template history. You can run:

~~~bash
kubectl -n stateful-lab rollout history statefulset/web
kubectl -n stateful-lab get controllerrevisions
kubectl -n stateful-lab get pods -l app=web --show-labels
kubectl -n stateful-lab rollout status statefulset/web --timeout=120s
~~~

The `controller-revision-hash` label on Pods and associated ControllerRevisions identify which template each Pod carries. Never manually edit labels or delete ControllerRevisions to "reset" history.

### Distinguish `kubectl` Timeouts from Pod Failures

`kubectl rollout status ... --timeout=120s` can exit simply because **the client waited up to its timeout**, which does not automatically prove the StatefulSet is broken or the Pod cannot recover. Do not assume StatefulSet shares Deployment's `progressDeadlineSeconds`: that field does not apply to StatefulSet in the same way.

To determine root cause, inspect Pods, Events, PVCs, and nodes rather than relying solely on "timed out waiting for the condition."

## 4. Common Incident Identification Table

| Symptom | Possible causes | Evidence to collect |
|---|---|---|
| New Pod `Running` yet `Ready=False` | Failing readiness probe, slow app warm-up, bad config, readiness gate | `describe pod`, app logs, Events, probe path/port, Service state. |
| `ImagePullBackOff` / `ErrImagePull` | Wrong tag, registry/TLS/DNS issue, broken `imagePullSecrets` | Container waiting reason and Pod Events. |
| `CrashLoopBackOff` | Process exiting, missing config/secret, dependency error, or OOM | `logs --previous`, `lastState`, exit code, memory limits. |
| Pod `Pending` + `FailedScheduling` | Insufficient resources, taints, affinity, unbound PVC, or volume topology | Pod Events, PVC, node allocatable, StorageClass. |
| Pod prolonged `ContainerCreating` | Volume mount/attach, CNI, image pull, kubelet/runtime | `describe pod`, `describe pvc`, node Events, CSI controller. |
| `Multi-Attach error` | Volume not detached from old node, topology/access mode forbids new mount | Pod/PVC/PV/`VolumeAttachment`, and old node status. |
| Pod `Terminating` for very long | Node unreachable, kubelet cannot confirm stop, grace period/finalizers, volume cleanup | Node conditions, Pod `deletionTimestamp`/finalizers, kubelet/CSI events. |
| Pod `Unknown` or on `NotReady` node | Control plane lost heartbeat from kubelet, node powered off, or network partition | `get nodes`, `describe node`, infra verification of power and network. |
| StatefulSet not updating lower ordinals | Higher-ordinal Pod not Ready or blocked by `partition` | `spec.updateStrategy`, ControllerRevisions, higher-ordinal Pods. |
| Reverted template yet broken Pod stays on old/broken revision | Known `OrderedReady` failure mode when a new Pod never reaches Ready | Compare `updateRevision`/`currentRevision`, Pod hash, Events; consider deleting **broken Pod** after revert. |
| PVC remains after Pod deletion | Normally PVCs are retained to protect data | `get pvc`, retention policy, and reclaim policy. |

If a Pod is `Pending` due to **no eligible node**, editing its readiness probe has no effect because the container has not started. If a Pod is `NotReady` due to an application bug, deleting its PVC will not fix code/config and can cause data loss.

## 5. Diagnosing Along the Dependency Chain

### 5.1. Start with the StatefulSet

~~~bash
kubectl -n stateful-lab describe statefulset web
kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab rollout history statefulset/web
kubectl -n stateful-lab get pods -l app=web -o wide
~~~

Identify **which ordinal Pod first failed to meet expectations**. Under default `RollingUpdate`, inspect the highest ordinal currently updating first, rather than starting by deleting lower-ordinal Pods.

### 5.2. Drill into the Failing Pod

~~~bash
kubectl -n stateful-lab describe pod web-1
kubectl -n stateful-lab get pod web-1 -o yaml
kubectl -n stateful-lab get events --sort-by=.lastTimestamp
~~~

Check `status.conditions`, `containerStatuses`, `initContainerStatuses`, `restartCount`, `lastState.terminated.reason`, and `spec.nodeName`.

If the container has started previously:

~~~bash
kubectl -n stateful-lab logs web-1 -c nginx --tail=100
kubectl -n stateful-lab logs web-1 -c nginx --previous --tail=100
~~~

`--previous` works only if logs from the prior container run remain accessible. For image pull or volume attach failures before container startup, application logs may not exist; Events and container waiting status come first.

### 5.3. Inspect PVC and Node

~~~bash
kubectl -n stateful-lab get pvc
kubectl -n stateful-lab describe pvc data-web-1
kubectl get nodes -o wide
kubectl describe node NODE_NAME
~~~

Replace `NODE_NAME` with the node name from `kubectl get pod -o wide`. These require appropriate RBAC permissions. Inspect node/CSI resources only within authorized scope; never grant `cluster-admin` just to troubleshoot a single Pod.

For StorageClass/CSI, verify whether the PVC is `Bound`, which access mode the PV uses, any topology constraints, and any attach/mount failure messages.

## 6. Rollout Stuck Because New Pod Template Is Broken: How to Recover

### 6.1. Common Scenario

StatefulSet `web` has two Ready replicas on v1. You update the Pod template to v2 with a broken readiness probe. The controller replaces `web-1` first; `web-1` v2 runs yet stays NotReady. Because updates are ordered, `web-0` stays on v1. The rollout is blocked waiting on `web-1`.

An intuitive reaction is **reverting the template from v2 back to v1 and waiting**. However, with StatefulSet `OrderedReady`, a special situation occurs: after reverting the template, the controller may **still wait for the broken Pod on the bad revision to become Ready**, so the rollout does not automatically unstick itself.

### 6.2. Controlled Recovery Workflow

1. **Identify the managing actor**: GitOps manifest, Helm, operator, or manual command; avoid reverting in the API only to have GitOps reapply the broken template.
2. **Capture current state**: StatefulSet spec/status, revisions, Pod ordinals, Events, and PVCs. For replicated services, verify leader/quorum and write status.
3. **Fix the root cause in desired state**: revert the broken Pod template field to a known-good config or run `kubectl rollout undo statefulset/web` to an appropriate revision after inspecting the target.
4. **Check whether the broken Pod still remains**: if the controller continues waiting on an unready Pod at the broken revision, handle that specific Pod.
5. **If the node is healthy, perform a normal graceful delete of only the broken Pod** after confirming no quorum loss occurs, allowing the StatefulSet controller to recreate that ordinal from the corrected desired state.
6. **Re-verify** ControllerRevision, Pod readiness, PVC mount, rollout status, and application health. Only proceed to other ordinals once evidence confirms stability.

Example in the lab namespace, **after reverting the spec and verifying the node is still healthy**:

~~~bash
kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab get pod web-1 -o wide

# Lab only: normal delete with graceful termination
kubectl -n stateful-lab delete pod web-1 --wait=true

kubectl -n stateful-lab get pods -l app=web -o wide
kubectl -n stateful-lab rollout status statefulset/web --timeout=180s
~~~

A normal delete is **completely different from** force delete: Kubernetes gets a chance to terminate the Pod via kubelet and unmount cleanly. If the node is unreachable and you cannot verify the old Pod stopped, **do not follow this deletion workflow as if it were merely a broken rollout on a healthy node**; see section 7.

### 6.3. Why Can Deleting the Pod Before Reverting Repeat the Failure?

If `spec.template` still has a wrong readiness path or missing image, the controller recreates `web-1` from the **still-broken desired state**. The new Pod again stays NotReady and the rollout remains stuck. Fix the config source first before considering replacing the blocked Pod.

### 6.4. Why Not Delete the StatefulSet/PVC to "Reset"?

Deleting the StatefulSet does not fix an image, readiness probe, data issue, or topology constraint; it also disrupts ownership and Pod/PVC lifecycles. Deleting a PVC can **destroy access or real data** depending on StorageClass, CSI, and reclaim policy. For databases, spinning up a blank Pod with the same identity yet different data can be more dangerous than a failed rollout.

## 7. Node `NotReady` or Unreachable: Prioritize Data Safety

When a node loses network connectivity, the control plane **cannot confirm** whether processes on that node have stopped. The node might genuinely be powered off, or it might still be running the app and writing to storage while disconnected from the API server. This is the core distinction between a **node failure** and a **normal Pod error**.

~~~mermaid
flowchart TD
    A["Stateful Pod unavailable<br/>Node NotReady / Unreachable"]
    B{"Can the old node still<br/>run workloads / write data?"}
    C["Unknown or still running"]
    D["Confirmed safely stopped / fenced"]
    E["Do not force-delete<br/>do not force-attach volume<br/>investigate network/kubelet/app"]
    F["Check PVC/PV/CSI, topology,<br/>quorum, and failover plan"]
    G["Execute recovery procedure<br/>per runbook/storage admin"]
    H["Monitor replacement Pod,<br/>Ready state, and data consistency"]
    A --> B
    B -->|"Uncertain"| C --> E
    B -->|"Confirmed"| D --> F --> G --> H
~~~

### 7.1. Gather Evidence First

~~~bash
kubectl get nodes -o wide
kubectl describe node NODE_NAME
kubectl -n stateful-lab get pod web-1 -o wide
kubectl -n stateful-lab describe pod web-1
kubectl -n stateful-lab get pvc
kubectl -n stateful-lab get events --sort-by=.lastTimestamp
~~~

Distinguish:

- **`NodeNotReady` or `Unknown`:** node/kubelet status is unreliable. Do not assume the machine is powered off.
- **Pod `Terminating` on an unreachable node:** deletion was recorded in the API, yet kubelet has not confirmed process termination.
- **Confirmed graceful node shutdown:** kubelet and infrastructure recorded shutdown procedures, making Pod replacement safer.
- **Non-graceful power loss:** requires verification outside the control plane or independent fencing, followed by an admin-approved procedure.

Kubernetes applies `node.kubernetes.io/not-ready` and `node.kubernetes.io/unreachable` taints along with toleration/eviction mechanisms. Standard Pods get default tolerations of roughly **300 seconds** for these conditions, though values can be overridden and vary by policy/cluster version. Never treat 300 seconds as a guarantee that a Pod or volume will automatically move cleanly at second 300.

### 7.2. What Is Fencing?

**Fencing** is an action or proof ensuring an old node or instance **can no longer write** to data being recovered elsewhere. Depending on infrastructure, this can be confirming power-off via a hypervisor/VM manager, revoking storage access, STONITH hardware, or application-level locking/leader fencing.

For stateful workloads, the safe sequence is:

1. Identify the Pod/ordinal, volume, and old node.
2. Verify old-node availability via signals **outside the Kubernetes API** if needed: console/hypervisor/BMC/storage.
3. Confirm the old node/process has stopped or been fenced to avoid split-brain writers.
4. Check replication/quorum and data state per the application runbook.
5. Coordinate with cluster/storage administrators for required recovery, then verify the PVC attaches/mounts on an eligible node.
6. Declare recovery complete only once the new Pod is Ready **and** the application has verified data consistency.

**Never run `kubectl delete pod --force --grace-period=0` before confirming the old node has stopped.** Force delete removes the Pod object from the Kubernetes API before the process on the old node actually ends. If StatefulSet recreates the same ordinal on another node, two processes can share one identity or fight over the same data.

### 7.3. Non-Graceful Node Shutdown and `out-of-service` Taint

Kubernetes offers a mechanism for non-graceful node shutdowns (in supported versions) using the `node.kubernetes.io/out-of-service` taint. When prerequisites and admin workflows are satisfied, this taint helps clean up non-running Pods and release volumes for recovery.

This is a **cluster-level action affecting many Pods/volumes**, not a shortcut for every `NotReady` node. Only authorized administrators should apply it per runbook **after confirming the node is shut down or fenced**; misusing it while the node is still alive increases split-brain and data-loss risks. This lab does not apply `out-of-service` taints or shut down nodes.

## 8. PVCs, CSI, and Multi-Attach: Inspect Carefully Before Replacing Volumes

### 8.1. Per-Ordinal PVC Relationship

A StatefulSet with `volumeClaimTemplates`:

~~~yaml
volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes: ["ReadWriteOnce"]
      resources:
        requests:
          storage: 1Gi
~~~

typically creates PVCs `data-web-0` and `data-web-1` for a StatefulSet named `web`. When `web-1` is replaced, the controller reuses `data-web-1` rather than creating a randomly named PVC.

This does not automatically guarantee data safety in every failure. Attach/mount success depends on the PV, CSI driver, access mode, topology, and old-node state.

### 8.2. `ReadWriteOnce` Does Not Mean "Only One Pod Cluster-Wide"

| Access mode | Operational meaning |
|---|---|
| `ReadWriteOnce` (RWO) | Volume can be mounted read-write by **one node** at a time per storage semantics; multiple Pods on the same node may still share it if the driver permits. |
| `ReadWriteOncePod` (RWOP) | Restricts read-write volume use to **one Pod cluster-wide** when fully supported by CSI/cluster. |
| `ReadOnlyMany` / `ReadWriteMany` | Multi-node access modes per storage capabilities; do not automatically provide transactions, locking, or application replication. |

Even with RWO/RWOP, do not treat access modes as proof that the process on an old node stopped during a partition. Storage fencing and application safeguards must still be verified.

### 8.3. Diagnosing Attach/Mount Errors

~~~bash
kubectl -n stateful-lab get pvc
kubectl -n stateful-lab describe pvc data-web-1
kubectl -n stateful-lab describe pod web-1
kubectl get storageclass
~~~

With proper admin privileges, inspect PVs, `VolumeAttachment` objects, and CSI controller/node plugin logs. Those objects may contain sensitive infrastructure details and are not always readable by namespace-scoped operators.

Common causes:

- PVC `Pending` due to missing StorageClass/provisioner or incompatible topology binding.
- PVC `Bound` yet Pod hits `FailedMount` due to node/plugin or filesystem issues.
- `Multi-Attach` because the volume remains attached to the old node while the new node cannot attach concurrently.
- Mount succeeds yet data requires database-level recovery before serving again.

Never delete `VolumeAttachment` objects, finalizers, PVs, or PVCs just to clear error messages without a CSI/storage provider runbook. Forcing detachment can cut off active I/O from a running process and corrupt filesystems or data.

### 8.4. Deleting a Pod Does Not Default to Deleting Its PVC, Yet Always Check Retention

By default, PVCs created by `volumeClaimTemplates` are **retained** when Pods or StatefulSets are deleted to protect data. Some clusters/versions support `spec.persistentVolumeClaimRetentionPolicy` with options such as `Retain`/`Delete` for scaling or StatefulSet deletion events. This policy is distinct from PV/StorageClass `persistentVolumeReclaimPolicy`, which affects underlying storage after a PVC is deleted.

Before any scale-down, StatefulSet deletion, or PVC cleanup, check both policy layers and backups; **never assume recreating a Pod recreates lost data**.

## 9. Scenario Decision Runbooks

### Scenario A — Rollout Stuck, Node and PVC Healthy

1. Inspect `RollingUpdate`/`OnDelete` strategy, `partition`, and which ordinal is updating.
2. Check Pod status, readiness, image pull, logs, and Events.
3. Fix the broken manifest/config source and confirm desired Pod template changed.
4. If `OrderedReady` still waits on the broken-revision Pod, perform a **graceful delete of only that Pod** after checking quorum impact and confirming the node is healthy.
5. Verify the recreated Pod attaches the right PVC, reaches Ready, and the controller advances to the next ordinal.

### Scenario B — Pod Stuck Due to Scheduling or Volumes

1. Confirm whether PVC is `Pending` or `Bound` and whether the Pod is waiting on scheduling or mounting.
2. Read Events, StorageClass, access mode, topology, and node capacity/taints.
3. Fix the infrastructure cause: provisioner, storage permissions, quotas, eligible nodes, or CSI; do not tweak app probes when the container hasn't started.
4. Never delete a PVC to "retry," especially with production data.

### Scenario C — Node `NotReady` / Unreachable

1. Freeze forced-delete/forced-detach actions; gather Pod, node, PV, and infrastructure evidence.
2. Verify the old node has stopped executing or been fenced **via a reliable mechanism**.
3. Check quorum, leadership, data state, and safe mount conditions per app/CSI runbooks.
4. Once fenced, coordinate recovery with cluster/storage admins.
5. Monitor the new Pod and run planned application read/write checks rather than relying solely on `Running`.

| Do immediately | Avoid without evidence |
|---|---|
| `get`, `describe`, Events/logs/metrics, inspect revisions and PVCs | Randomly deleting lower-ordinal Pods |
| Verify context, RBAC, storage, and owners | `delete pvc` or `delete pv` to "reset" |
| Revert broken config in the authoritative source | Repeated live patches while GitOps overwrites them |
| Check node via console/hypervisor when API is uncertain | Force-deleting Pods on a partitioned node |
| Coordinate SRE/DBA/storage on quorum and fencing | Stripping finalizers or force-detaching volumes while old node may still write |

## 10. Safe Practice: Simulating a Stuck StatefulSet Rollout

**Prerequisites:** lab cluster (kind, minikube, or provisioned cluster), right kubeconfig, a default StorageClass/provisioner **supporting PVC provisioning**, and permissions to create namespaces, StatefulSets, Services, and PVCs. This lab does not intentionally disconnect nodes or disrupt CSI. If the cluster lacks compatible dynamic provisioning, stop before creating the StatefulSet and ask an admin to prepare the environment; never alter production StorageClasses.

### Step 1 — Verify Environment and Create Dedicated Namespace

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get storageclass
kubectl auth can-i create namespaces
kubectl create namespace stateful-lab
kubectl auth can-i create statefulsets.apps -n stateful-lab
kubectl auth can-i create persistentvolumeclaims -n stateful-lab
~~~

Proceed only if context targets your lab cluster and permissions/storage are ready. If you lack permission to create namespaces, use an admin-assigned lab namespace and update all `namespace` fields and commands; never use a namespace holding someone else's workloads.

### Step 2 — Write Headless Service and StatefulSet Manifest

Save to `web.yaml` on your lab workstation:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-hl
  namespace: stateful-lab
spec:
  clusterIP: None
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web
  namespace: stateful-lab
spec:
  serviceName: web-hl
  replicas: 2
  podManagementPolicy: OrderedReady
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 0
  minReadySeconds: 5
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 1Gi
~~~

**Explanation:** the headless Service provides network identity per ordinal; Pods `web-0` and `web-1` use PVCs `data-web-0` and `data-web-1`. Mounting at `/data` **does not mask Nginx's default site** at `/usr/share/nginx/html`. HTTP readiness `/` is for this lab; real stateful apps need health endpoints reflecting leader/follower roles, data sync, and serving readiness.

The image tag here is illustrative; production should pin controlled digests/versions. PVCs use the default StorageClass if provided by the cluster; do not assume every cluster has a provisioner.

### Step 3 — Apply and Observe Baseline State

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
kubectl apply -f web.yaml
kubectl -n stateful-lab get statefulset web -o wide
kubectl -n stateful-lab get pods -l app=web -o wide
kubectl -n stateful-lab get pvc
kubectl -n stateful-lab rollout status statefulset/web --timeout=180s
~~~

`kubectl diff` exiting with code 1 when differences exist is normal. If Pods fail to become Ready, inspect Events/PVCs before simulating the error next. If the StorageClass cannot provision volumes, PVCs will stay Pending or Pods will wait for volumes; do not blame Nginx.

### Step 4 — Record Identities and Revisions

~~~bash
kubectl -n stateful-lab get pods -l app=web --show-labels
kubectl -n stateful-lab get pod web-0 -o wide
kubectl -n stateful-lab get pod web-1 -o wide
kubectl -n stateful-lab get pvc
kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab rollout history statefulset/web
~~~

Note `currentRevision`, `updateRevision`, each Pod's node name, and PVC status. In a fresh lab cluster with the initial template, both revisions usually match once Pods settle. Revision names are controller-managed hashes/strings; do not guess their exact values.

### Step 5 — Intentionally Inject a Readiness Error in the New Pod Template

**Lab only**: change the readiness path to a URL that does not exist in default Nginx:

~~~bash
kubectl -n stateful-lab patch statefulset web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/not-found-for-lab"}]'

kubectl -n stateful-lab get pods -l app=web -o wide
kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab rollout status statefulset/web --timeout=40s
~~~

Because StatefulSet uses `RollingUpdate` with `partition: 0` and default ordering, `web-1` is replaced first. The new Pod becomes `Running` yet `Ready=False` due to HTTP 404; `web-0` remains on the old template. The 40-second CLI wait is just a **client timeout**; do not assume the controller will auto-rollback.

Inspect:

~~~bash
kubectl -n stateful-lab describe pod web-1
kubectl -n stateful-lab get pod web-1 --show-labels
kubectl -n stateful-lab get pod web-0 --show-labels
kubectl -n stateful-lab get events --sort-by=.lastTimestamp
kubectl -n stateful-lab get pvc
~~~

Verify PVCs remain Bound and no node failure occurred before remediating.

### Step 6 — Fix Desired State Then Unblock the Stuck Pod

Restore the Pod template's readiness path:

~~~bash
kubectl -n stateful-lab patch statefulset web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/"}]'

kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab get pod web-1 -o wide
~~~

**Check:** if `web-1` still carries the broken template and remains NotReady, the controller may not replace it automatically because it is waiting for Ready before progressing. In this lab cluster, when **the Pod's node is healthy, no real data workload exists, and the configuration is already fixed**, you can delete the broken Pod normally:

~~~bash
kubectl -n stateful-lab delete pod web-1 --wait=true
kubectl -n stateful-lab get pods -l app=web -o wide
kubectl -n stateful-lab rollout status statefulset/web --timeout=180s
kubectl -n stateful-lab get pvc
~~~

Kubelet gracefully terminates the container; the controller recreates ordinal `web-1` from the corrected desired template. PVC `data-web-1` **normally remains intact**. If the new Pod still fails readiness, read Events/logs instead of repeatedly deleting.

**Never perform this Pod deletion if `web-1` is on an unreachable or unfenced node**; this lab only drills a readiness failure on a healthy node.

### Step 7 — Clean Up Carefully Regarding PVCs

Stop any `--watch` commands. Inspect the namespace/objects before cleaning up:

~~~bash
kubectl config current-context
kubectl -n stateful-lab get statefulsets,pods,services,pvc
~~~

Only if `stateful-lab` was created by you strictly for this lab and **contains no data or workloads to preserve**:

~~~bash
kubectl delete namespace stateful-lab
~~~

Deleting the namespace deletes PVCs inside it and subjects PVs/data to reclaim policy handling. **Never run on production or any namespace holding real data.** If you want to keep lab volumes for restore practice, retain the PVCs/namespace instead of deleting them.

## 11. Operational Safety for Real Multi-Node Databases and Clusters

When managing real StatefulSets, also account for:

### 11.1. Quorum and Failover Ordering

A distributed system often needs a majority of members to agree before accepting writes. Deleting the leader Pod or restarting multiple ordinals simultaneously can break quorum. **StatefulSet does not understand application consensus logic**; it only manages lifecycle by template and ordinal.

- Read the database/operator documentation before replacing Pods.
- Check leader identity, replica lag, replication health, and quorum.
- Replace **one member at a time** when required by the runbook.
- Never allow two members to serve under one identity before confirming the old node stopped.

### 11.2. PDBs and Node Maintenance

PodDisruptionBudgets constrain certain **voluntary evictions** via the Eviction API, such as during `kubectl drain`. PDBs **do not guarantee StatefulSet rollouts are always safe**, nor do they replace application quorum checks. Before draining a node hosting databases, check replication, PDBs, PVC topology, healthy member counts, and rescheduling feasibility.

### 11.3. Choosing Update Timing and Authoritative Source

If GitOps/Helm/an operator manages the StatefulSet, edit the **authoritative configuration source** and let the system sync. Direct live patches can be reverted or trigger revision loops. Avoid scaling, changing partitions, altering `updateStrategy`, or editing Pod templates during an incident without confirming which controller owns those fields.

### 11.4. Backups and Data Recovery

`rollout undo` or editing a Pod template only changes **code and Pod configuration**, not database contents. Storage snapshots also do not guarantee application consistency without appropriate quiesce/flush steps. For critical systems, maintain restore-tested backups and data-analysis procedures prior to replacing nodes or volumes.

### 11.5. Post-Ready Verification

After recovery, verify across multiple layers:

| Layer | Signals to verify |
|---|---|
| Kubernetes API | StatefulSet desired/ready/updated replicas, revisions, Pod conditions, and Events. |
| Scheduling/node | Pod on an eligible node, kubelet Ready, no lingering node/volume errors. |
| Storage | PVC Bound, stable mount, no CSI errors, data matches the ordinal. |
| Application | Process healthy, leader/quorum intact, replication caught up, data consistent. |
| Networking/Service | Headless DNS/EndpointSlices accurate, clients connect via real traffic paths. |
| Operations | Error rates, latency, backup/restore posture, alerts, and post-incident logs stable. |

A Pod showing `Running` and `Ready=True` is only a **necessary condition**, never sufficient alone to declare a database fully recovered.

## 12. Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| "StatefulSet is like Deployment; any Pod can be deleted freely." | Ordinals and PVCs bind identity; account for ordering, quorum, and node status. |
| "A replacement `web-1` Pod keeps the same IP/UID as the old Pod." | Name/ordinal stay stable; IP and UID can change. |
| "`podManagementPolicy: Parallel` makes `RollingUpdate` parallel." | This policy mainly governs scaling order, not rolling update rules. |
| "`partition > 0` means the controller is broken when lower Pods don't update." | That is often intentional canary/staged rollout behavior. |
| "Reverting the template automatically fixes an unready Pod." | Under `OrderedReady`, you may need to delete the broken Pod after reverting desired state. |
| "Deleting a PVC safely unsticks a Pending Pod." | Can destroy data; diagnose storage errors and retention policies first. |
| "Node `NotReady` means the process is definitely dead." | The node may still be running and writing data while partitioned. |
| "Force-deleting a Pod is just a faster delete." | Force delete does not confirm process termination; risks split-brain. |
| "RWO guarantees a single application writer." | RWO restricts mounts per node; it is not an application consensus/fencing mechanism. |
| "StatefulSet automatically syncs data across PVCs." | Data/replication belong to the application and storage, not StatefulSet. |
| "PVCs disappear every time a Pod is deleted." | PVCs are normally retained across Pod recreation; verify retention policies. |
| "Pod Ready means the database is safe." | Verify data consistency, leader/quorum, replication, and client operations. |

## 13. Self-Check Questions

1. A StatefulSet has `web-0`, `web-1`, `web-2` and default `RollingUpdate`. Which Pod typically updates first, and why can `web-2` being NotReady block the other two Pods?
2. When `spec.updateStrategy.rollingUpdate.partition: 2` and `replicas` is 3, which ordinals are in update scope?
3. What is the difference between `podManagementPolicy: Parallel` and `updateStrategy: OnDelete`?
4. Why can `currentRevision` and `updateRevision` differ during a rollout? When they match, is that enough to prove the app is healthy?
5. A newly updated Pod is NotReady; you revert the Pod template to a healthy version, yet the Pod is still not replaced. Why can this happen, and what step is appropriate **if the node is healthy**?
6. Why can the graceful Pod deletion workflow after rollback on a healthy node **not** be copied directly for a Pod on an unreachable node?
7. During a `NotReady` node incident, what evidence verifies the old node has stopped or been fenced prior to failover?
8. How do `ReadWriteOnce` and `ReadWriteOncePod` differ? Why can't you rely solely on access modes to prevent split-brain?
9. If PVC `data-web-1` is Bound yet the new Pod reports `Multi-Attach`, which objects and components should you inspect before acting?
10. Why can deleting a lab namespace with PVCs impact data, even when deleting individual Pods earlier did not delete PVCs?
11. If `kubectl rollout status --timeout=40s` fails, does StatefulSet automatically roll back after 40 seconds?
12. For a three-node database requiring a quorum of two, what risks arise if you restart or force-delete two Pods at the same time?

**Takeaway:** A StatefulSet Pod can get stuck due to **Pod template, rollout ordering, scheduling, storage, or unverifiable node state**. For broken updates on healthy nodes, fix desired state first and then replace only the blocked Pod. When a node is unreachable, **data safety and fencing must precede force deletion or attaching the volume elsewhere**. Conclude recovery only when Kubernetes, storage, and the application all return to a consistent, observable state.
