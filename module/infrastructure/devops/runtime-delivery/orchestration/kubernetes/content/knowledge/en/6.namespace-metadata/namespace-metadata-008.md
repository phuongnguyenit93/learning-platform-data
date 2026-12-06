# Deleting Namespaces and Handling Remaining Resources or Finalizers

## 1. Why Does Deleting a Namespace Not Always Complete Immediately?

`Namespace` is the organizational boundary for **namespaced resources** in Kubernetes, such as Pods, Deployments, Services, ConfigMaps, Secrets, Roles, and PersistentVolumeClaims. A namespace is commonly used to separate workloads across test environments, teams, or applications. When deleting a namespace, operators expect the resources inside it to be cleaned up too. However, running:

```bash
kubectl --context LAB_CONTEXT delete namespace NAMESPACE_NAME
```

may continue waiting, or the namespace may remain visible in `Terminating` status after the delete request is accepted. This **does not necessarily mean the API server missed the command**. Kubernetes must complete several steps: discover every resource type inside, delete them, wait for controllers to clean up dependencies/finalizers, and only then terminate the namespace itself.

This lesson belongs to the **Namespace and Metadata** chapter of the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module, where learners operate Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling according to **desired state** principles. Understanding namespace deletion helps you clean up environments after deployment, resolve stuck workloads, and avoid leaving disks, load balancers, or external data behind outside the cluster.

After this lesson, you should be able to:

1. Explain the namespace deletion flow and the relationship among the namespace controller, garbage collector, finalizers, and resource controllers.
2. Read `metadata.deletionTimestamp`, `spec.finalizers`, and `status.conditions` on a namespace to identify why deletion is waiting.
3. Classify root causes: remaining child resources, child resource finalizers, API discovery errors, admission/webhook/RBAC blocks, or external controllers failing to finish cleanup.
4. Practice creating a test namespace held back by a finalizer, resolve the blocking resource properly, and confirm namespace deletion.
5. Know when **not** to force-delete/finalize a namespace and how to inventory resources outside Kubernetes.

## 2. What Does Kubernetes Actually Do Upon Receiving a Delete Request?

`kubectl delete namespace` sends a request to the Kubernetes API. Normally the sequence proceeds as follows:

1. **Mark for deletion:** the API server sets `metadata.deletionTimestamp` on the namespace; while terminating, **creating new namespaced resources** inside it is blocked by default admission.
2. **Discover resource types:** the namespace controller queries the cluster's active namespaced API resources, including many CustomResourceDefinitions (CRDs).
3. **Clean up contents:** the controller requests deletion of resources in the namespace. Resources with finalizers or unfinished dependencies can remain present.
4. **Wait for completion conditions:** the controller checks whether resources, finalizers, or discovery/deletion errors remain.
5. **Finalize namespace:** once the namespace is fully cleared, the controller removes the system finalizer in `spec.finalizers`; the API server can then delete the namespace record completely.

```mermaid
flowchart TD
    A["kubectl delete namespace"] --> B["API server sets deletionTimestamp"]
    B --> C["Namespace controller discovers namespaced APIs"]
    C --> D{"Discovery succeeded?"}
    D -->|No| E["Namespace waits; investigate APIService/CRD"]
    D -->|Yes| F["Request deletion of inner resources"]
    F --> G{"Resources or finalizers remain?"}
    G -->|Yes| H["Responsible controller cleans dependencies, removes finalizer"]
    H --> G
    G -->|No| I["Namespace controller clears spec.finalizers"]
    I --> J["Namespace disappears from API"]
```

The diagram illustrates a common flow. Behavior also depends on the Kubernetes version, registered APIs, and active controllers. A namespace can simultaneously suffer a discovery failure and have undeleted resources; in that case, resolve **all** blocking causes.

### What Does "Terminating" Mean?

When `kubectl get namespaces` displays a namespace as `Terminating`, a delete request is normally awaiting completion. Inspect real data rather than guessing solely from the `STATUS` column:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get namespace NAMESPACE_NAME -o yaml
kubectl --context LAB_CONTEXT describe namespace NAMESPACE_NAME
```

**`LAB_CONTEXT` and `NAMESPACE_NAME` are placeholder values.** Replace them with verified actual context and namespace names. `get` and `describe` are read-only checks before intervening; never run deletions on a production cluster just to test a guide.

| Data to Inspect | Meaning |
| --- | --- |
| `metadata.deletionTimestamp` | Timestamp when deletion began; you cannot "cancel" deletion by removing this field |
| `status.phase: Terminating` | Reported namespace phase while deletion is in progress |
| `spec.finalizers` | Namespace finalizer, typically containing `kubernetes` for the namespace controller flow |
| `status.conditions` | Hints which discovery, deletion, content, or finalizer checks remain incomplete |
| Objects still inside the namespace | Direct evidence that content cleanup has not finished |

**Key point:** `spec.finalizers` on a **Namespace** is distinct from `metadata.finalizers` on Pods, PVCs, Services, or custom resources inside it. Do not strip `spec.finalizers` just because you see `kubernetes`; this is typically the safeguard ensuring the namespace controller finishes cleaning up contents.

## 3. What Gets Deleted with a Namespace and What May Remain

Namespace deletion targets **namespaced** resources. It does not mean deleting everything logically associated with an application, because many resources are cluster-scoped or exist outside Kubernetes.

| Category | Examples | During Namespace Deletion |
| --- | --- | --- |
| Namespaced resources | Pod, Deployment, ReplicaSet, Service, ConfigMap, Secret, Job, Role, RoleBinding, PVC | Marked for deletion by namespace controller; can be held by finalizers/dependencies |
| Namespaced custom resources | Operator CRs, e.g., `Database` if the CRD sets scope `Namespaced` | Also discovered and deleted; operator finalizers can hold the CR |
| Cluster-scoped resources | Node, PersistentVolume, ClusterRole, ClusterRoleBinding, StorageClass, CRD | **Not automatically deleted** just because a namespace disappears |
| Resources outside Kubernetes API | Cloud disks, load balancers, IP addresses, DNS, external service accounts, backups | Depends on controllers, reclaim policies, and separate cleanup mechanisms; may linger and incur cost |

For example, a PVC is namespaced, whereas a PV is cluster-scoped. When deleting a PVC, the fate of the underlying disk depends on `PersistentVolume.reclaimPolicy` and the provisioner/CSI driver. With `Retain`, the PV/backend data intentionally stays; with `Delete`, the controller/CSI must succeed in cleanup before the disk disappears. Likewise, deleting a `LoadBalancer` Service can require the cloud controller to deprovision external cloud infrastructure.

### Why `kubectl get all` Is Not Enough

```bash
kubectl --context LAB_CONTEXT -n NAMESPACE_NAME get all
```

This command is handy for viewing common workloads, but the alias `all` **does not include every resource type**: Secrets, ConfigMaps, many CRDs, PVCs, and other resources may be omitted from the output. A namespace can look "empty" under `get all` while the namespace controller still finds remaining objects.

To see which namespaced API types the cluster serves:

```bash
kubectl --context LAB_CONTEXT api-resources --namespaced=true --verbs=list -o name
```

Then query the **suspected resources** or inventory via controlled scripting. For instance, reading common resource groups:

```bash
kubectl --context LAB_CONTEXT -n NAMESPACE_NAME get pods,deployments,services,configmaps,secrets,persistentvolumeclaims --ignore-not-found
kubectl --context LAB_CONTEXT -n NAMESPACE_NAME get jobs,cronjobs,roles,rolebindings --ignore-not-found
```

If `api-resources` or `get` fails for an API, that error is **also evidence to investigate**, not something to ignore so you can declare the namespace clean.

## 4. Reading `Namespace.status.conditions` to Narrow Down the Cause

Across many Kubernetes versions, `kubectl describe namespace NAMESPACE_NAME` or `get namespace -o yaml` can show the following conditions. Actual condition names and messages vary by version or cluster state.

| Common Condition | Meaning When Error/Incomplete | What to Check |
| --- | --- | --- |
| `NamespaceDeletionDiscoveryFailure` | Failed to discover one or more API resources | APIService, aggregated API server, discovery endpoint, CRDs |
| `NamespaceDeletionGroupVersionParsingFailure` | Failed to parse returned group/version info | Inconsistent API group/version or discovery |
| `NamespaceDeletionContentFailure` | Namespace controller failed to delete some content | RBAC, admission webhooks, API errors, controller status |
| `NamespaceContentRemaining` | Resources still exist inside the namespace | Enumerate all existing resource types |
| `NamespaceFinalizersRemaining` | Child resources still carry unremoved finalizers | Identify the finalizer key and responsible controller |

**Illustrative** example output, not a fixed state across every cluster:

```yaml
status:
  phase: Terminating
  conditions:
    - type: NamespaceContentRemaining
      status: "True"
      reason: SomeResourcesRemain
      message: "Some resources are remaining: configmaps. has 1 resource instances"
    - type: NamespaceFinalizersRemaining
      status: "True"
      reason: SomeFinalizersRemain
      message: "Some content in the namespace has finalizers remaining"
```

When reading, examine **`type`, `status`, `reason`, `message`, and transition timestamps**. For `Failure` or `Remaining` conditions, `status: "True"` usually signals an ongoing issue; `False` indicates the controller confirmed no error/no remaining content for that condition type. Never rely on a single stale message line; cross-check by listing resources and inspecting controller logs.

## 5. Child Resource Finalizers vs. Namespace Finalizer

### 5.1. Child Resource Finalizers

`metadata.finalizers` is a list of keys requiring cleanup tasks to finish before the resource is removed. The API server keeps the object alive; **the controller owning the key** must perform cleanup and remove its key.

Example lab ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: hold-demo
  namespace: ns-finalizer-lab
  finalizers:
    - training.example.com/hold
data:
  reason: "Illustrate resource awaiting deletion"
```

`training.example.com/hold` is a hypothetical finalizer **with no controller**. When the namespace is deleted, the namespace controller requests deletion of the ConfigMap, yet the ConfigMap keeps `deletionTimestamp` and the key, so it does not disappear. The namespace therefore waits to finish deleting.

Other real-world finalizers:

- `kubernetes.io/pvc-protection`: a PVC still in use by a Pod can wait before being fully deleted.
- `kubernetes.io/pv-protection` and provisioner/CSI finalizers: tied to PV lifecycle, binding state, and storage cleanup.
- `service.kubernetes.io/load-balancer-cleanup`: with supported integrations, prevents leaving orphaned external load balancers.
- Operator-set finalizers, e.g., `operator.example.com/cleanup`: ensure databases, DNS, cloud resources, or accounts are cleaned up before deleting a CR.

In real cases, stripping a key manually before a controller cleans up can leave orphaned resources, data, or ongoing charges. **Never treat finalizers as redundant metadata.**

### 5.2. Namespace Finalizer

A Namespace typically contains:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: ns-finalizer-lab
spec:
  finalizers:
    - kubernetes
```

The finalizer in `spec.finalizers` is part of the namespace deletion workflow; the namespace controller removes it once namespaced resources are cleared and conditions pass. Namespace has a **`/finalize` subresource API** used for special finalization operations.

You cannot use `kubectl patch configmap ... metadata.finalizers` as a substitute for the Namespace `/finalize` mechanism, nor should you edit `spec.finalizers` to skip over stuck child resources.

### 5.3. Distinguishing Garbage Collection from Finalizers

`ownerReferences` and the garbage collector govern how dependent resources are deleted; `propagationPolicy: Foreground` can make an owner wait for dependents to vanish. Finalizers, by contrast, are per-resource guards ensuring cleanup finishes before an object disappears from the API. Both mechanisms can interact: a dependent waiting on a finalizer prolongs deletion of its owner or namespace.

A Pod showing `Terminating` may also just be waiting on its grace period, kubelet, or volume unmounts without having any finalizers. Always check `metadata.finalizers` and Events rather than assuming every waiting deletion needs patching.

## 6. Safe Practice: Intentionally Create a Stuck Namespace and Resolve It

**Goal:** observe a `Terminating` namespace caused by a ConfigMap with a finalizer, remove only the synthetic key after confirming no external resources exist, and let the namespace controller finish automatically.

Run this only on a **test cluster** such as `kind`/`minikube` where you can create/delete namespaces and ConfigMaps. Never use a shared or production namespace. In the commands below, replace `LAB_CONTEXT` with your verified lab context after checking `kubectl config get-contexts`.

### Step 1 — Verify Context and Create a Dedicated Namespace

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT create namespace ns-finalizer-lab
kubectl --context LAB_CONTEXT get namespace ns-finalizer-lab -o yaml
```

Observe `status.phase: Active` and `spec.finalizers` if present in the output. If the namespace already exists, **do not proceed with deleting it** before knowing who owns it; pick a dedicated lab namespace after checking ownership.

### Step 2 — Create a ConfigMap with a Synthetic Finalizer

Save the following as `hold-demo.yaml` on your **practice machine**:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: hold-demo
  namespace: ns-finalizer-lab
  finalizers:
    - training.example.com/hold
data:
  purpose: "namespace finalizer demonstration"
```

Apply and inspect:

```bash
kubectl --context LAB_CONTEXT apply -f hold-demo.yaml
kubectl --context LAB_CONTEXT -n ns-finalizer-lab get configmap hold-demo -o yaml
```

**Expected:** The ConfigMap exists, has `metadata.finalizers: [training.example.com/hold]`, and has no `deletionTimestamp` yet.

### Step 3 — Request Namespace Deletion Without Blocking the Client

```bash
kubectl --context LAB_CONTEXT delete namespace ns-finalizer-lab --wait=false
kubectl --context LAB_CONTEXT get namespace ns-finalizer-lab -o yaml
kubectl --context LAB_CONTEXT describe namespace ns-finalizer-lab
kubectl --context LAB_CONTEXT -n ns-finalizer-lab get configmap hold-demo -o yaml
```

**Expected:** the namespace has `deletionTimestamp` and typically shows `Terminating`. The namespace controller requested ConfigMap deletion, so the ConfigMap may carry `deletionTimestamp` while retaining `training.example.com/hold`; the namespace controller will not strip this unfamiliar key on its own. Depending on timing, `status.conditions` may report `NamespaceContentRemaining` or `NamespaceFinalizersRemaining`.

Because `--wait=false` was passed, the CLI returns immediately after submitting the request; **this flag does not bypass finalizers**. If condition fields have not updated instantly, re-check with `get` or `describe` after controller reconciliation.

### Step 4 — Simulate Cleanup and Remove Only That Finalizer

In this lab, the ConfigMap holds only a `data` string and creates no cloud resources, volumes, or external dependencies. We can act as the controller and remove the key:

```bash
kubectl --context LAB_CONTEXT -n ns-finalizer-lab edit configmap hold-demo
```

In the editor, remove only the `training.example.com/hold` line under `metadata.finalizers` (or remove the `metadata.finalizers` field if that list had only this key), save, and exit. Do **not** edit the Namespace's finalizer.

If using Bash or a shell with Bash-compatible JSON quoting, the equivalent command **for this single lab finalizer case** is:

```bash
kubectl --context LAB_CONTEXT -n ns-finalizer-lab patch configmap hold-demo --type=merge -p '{"metadata":{"finalizers":[]}}'
```

In PowerShell, JSON quoting rules when passing arguments to external programs can vary across versions; use `kubectl edit` to avoid quoting errors. Once the ConfigMap's key is removed, the API server can delete it completely because deletion was already requested. On the next reconcile loop, the namespace controller can finish deleting the namespace.

### Step 5 — Verify the Namespace Has Disappeared

```bash
kubectl --context LAB_CONTEXT wait --for=delete namespace/ns-finalizer-lab --timeout=120s
kubectl --context LAB_CONTEXT get namespace ns-finalizer-lab
```

**Expected:** `kubectl wait` succeeds and `get` returns `NotFound`. `NotFound` at this step signals success: the namespace has been removed from the Kubernetes API.

If `wait` times out, do not force the namespace finalizer. Repeat the observation steps in Section 7 to see if API discovery errors or other resources remain. After the namespace disappears, you may delete the local `hold-demo.yaml` file per lab cleanup, with no further cluster actions needed.

## 7. Runbook for Diagnosing a `Terminating` Namespace

When a real namespace fails to delete, **find the root cause first, act second**. The workflow below uses read-only commands; examples assume `NAMESPACE_NAME` and `LAB_CONTEXT` are verified.

### 7.1. Gather API Details and Conditions

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT get namespace NAMESPACE_NAME -o yaml
kubectl --context LAB_CONTEXT describe namespace NAMESPACE_NAME
kubectl --context LAB_CONTEXT get events -n NAMESPACE_NAME --sort-by=.metadata.creationTimestamp
```

From `metadata` and `status`, record `deletionTimestamp`, `spec.finalizers`, conditions, and messages. If the namespace has no `deletionTimestamp` yet, verify the delete request was sent to the right cluster; do not try to "fix" finalizers.

### 7.2. Check Which Namespaced Resources Remain

```bash
kubectl --context LAB_CONTEXT api-resources --namespaced=true --verbs=list -o name
kubectl --context LAB_CONTEXT -n NAMESPACE_NAME get all
kubectl --context LAB_CONTEXT -n NAMESPACE_NAME get configmaps,secrets,persistentvolumeclaims,roles,rolebindings --ignore-not-found
```

`get all` and grouped resource lists are only a **screening step**, not proof the namespace is empty. On clusters with CRDs, you must also list existing namespaced custom resource types. For example, once `api-resources` shows `widgets.example.com`:

```bash
kubectl --context LAB_CONTEXT -n NAMESPACE_NAME get widgets.example.com
```

`widgets.example.com` is a **placeholder name**; substitute actual resources from discovery. APIs that error when listed must be investigated, because the namespace controller may also fail to discover those resources.

To inspect finalizers on a specific resource:

```bash
kubectl --context LAB_CONTEXT -n NAMESPACE_NAME get pvc PVC_NAME -o yaml
kubectl --context LAB_CONTEXT -n NAMESPACE_NAME describe pvc PVC_NAME
```

If the namespace has no PVCs, substitute whichever resource type actually remains. Check `metadata.finalizers`, `ownerReferences`, Events, and `status` to see which controller is waiting on cleanup.

### 7.3. Check Discovery and Extension API Errors

If `NamespaceDeletionDiscoveryFailure=True` or you encounter errors listing an API resource:

```bash
kubectl --context LAB_CONTEXT get apiservices
kubectl --context LAB_CONTEXT get crds
kubectl --context LAB_CONTEXT api-resources --namespaced=true -o name
```

For any APIService with `Available=False`, run `kubectl describe apiservice APISERVICE_NAME` and inspect the Service, Pods, TLS, networking, or endpoints of the aggregated API server. For CRDs, check API serving health and the associated controller. **Do not blindly delete APIServices/CRDs** just to make a namespace disappear: doing so can disrupt the whole cluster and hide resources needing cleanup.

If an admission webhook blocks deletion, inspect the API server/controller error message and webhook/service status; restore the endpoint or update policy via governance workflows. Disabling webhooks broadly just to delete a namespace can open policy gaps for other workloads.

### 7.4. Check Finalizers, Controllers, and Permissions

| Symptom | Controller/Dependency to Inspect | Priority Action |
| --- | --- | --- |
| Custom resource has an operator finalizer | Operator Deployment/Pod, error logs, external APIs, RBAC | Restore operator or fix cleanup error; remove finalizer only after cleaning dependencies |
| PVC still has `kubernetes.io/pvc-protection` | Pods using PVC, Pod status, VolumeAttachment, PV/CSI | Remove consumers per data-protection plan; wait for controller deletion |
| PV/volume or CSI cleanup fails | StorageClass, reclaim policy, CSI controller, cloud disk | Check backend storage, permissions, topology, and actual deletion result |
| `LoadBalancer` Service waits on finalizer | Cloud controller, external LoadBalancer, IAM/quotas | Restore permissions/connectivity and let controller reclaim infrastructure |
| Workload has `ownerReferences` and foreground deletion | Dependent objects, garbage collector, child finalizers | Resolve stuck dependents first |
| No resources remain, but discovery fails | APIService/CRD/aggregated API | Restore discovery, then let namespace controller reconcile |
| Pod stays `Terminating` without finalizers | Node, kubelet, grace period, volume unmount | Resolve Pod termination; do not patch non-existent finalizers |

Check RBAC for the active identity solely to verify permissions:

```bash
kubectl --context LAB_CONTEXT auth can-i delete pods -n NAMESPACE_NAME
kubectl --context LAB_CONTEXT auth can-i patch configmaps -n NAMESPACE_NAME
kubectl --context LAB_CONTEXT auth can-i get namespaces
```

If controller logs report `Forbidden`, check **the controller's ServiceAccount** permissions rather than assuming from your logged-in user's permissions. Cloud-integrated controllers may also need cloud IAM/API permissions and external network reachability.

## 8. Common Operational Scenarios

### Scenario A — Namespace Deleted, Yet PVCs and Data Remain

Suppose a namespace ran a StatefulSet and PVCs. The namespace controller requests workload/PVC deletion; a PVC is still mounted by a Pod or CSI cleanup on the PV has not finished. If you strip the PVC/PV finalizer immediately, the volume can be orphaned or API state can drift from the real disk.

**Approach:** read `describe pod/pvc/pv`, inspect consumers, workload state, storage controller, `reclaimPolicy`, and backup needs; gracefully stop services/detach volumes; confirm backend state matches whether data should be kept or deleted before proceeding.

### Scenario B — LoadBalancer Still Incurring Charges

A namespace contained a `LoadBalancer` Service marked for deletion. The cloud controller lacked permissions to deprovision the load balancer, so the Service kept its cleanup finalizer.

**Approach:** check actual IPs/LBs in the cloud account, restore IAM/network/controller access so infrastructure deletes cleanly, verify the LB is gone, then wait for the Service and namespace to finish. Stripping the finalizer before cleanup can leave an orphaned LB open to traffic and billing.

### Scenario C — Uninstalling an Operator Too Early

Custom resources still have the operator's finalizer, yet the operator Deployment was deleted during cleanup. No controller remains to clean up external resources.

**Approach:** if feasible, redeploy a compatible version of the operator with required permissions in an active namespace and follow the operator's cleanup guide; resort to manual cleanup only after inventorying all dependencies.

### Scenario D — Namespace Looks Empty, Still `Terminating`

`kubectl get all` returns nothing, yet `status.conditions` shows `NamespaceContentRemaining=True` or `NamespaceDeletionDiscoveryFailure=True`.

**Approach:** check namespaced resource types excluded from `all`, including Secrets, PVCs, RoleBindings, and CRs; inspect failing APIServices/CRDs; read condition messages. Never conclude a namespace is "clean" from `get all` alone.

### Scenario E — Namespace Disappeared, Yet PVs or Cloud Resources Remain

The namespace deleted cleanly, yet `Retain` PVs, disks, DNS records, or external resources were never reclaimed. Namespace deletion is not a lifecycle manager for every resource outside the cluster.

**Approach:** inventory cluster-scoped and cloud resources by labels, tags, IDs, and IaC state; decide whether to retain or delete per data policy; update cleanup logs to prevent surprise costs or accidental data loss.

## 9. Should You Strip Finalizers or Use `/finalize` to Force Completion?

**Usually no.** A finalizer signals that cleanup work has not been confirmed complete. Stripping the key merely tells the API server to stop waiting; it does **not** reclaim disks, IPs, LoadBalancers, databases, external Secrets, or custom resources that the controller was supposed to handle.

Distinguish two cases:

1. **Child resource finalizers (`metadata.finalizers`):** edit on the child resource only after the controller has cleaned dependencies or after a verified manual cleanup procedure. In the ConfigMap lab with no dependencies, removal was used strictly for illustration.
2. **Namespace finalizer (`spec.finalizers`):** the namespace controller normally clears it via the **`/finalize` subresource API**. Emptying `spec.finalizers` via that special API while resources still exist can make the namespace vanish while leaving inner objects orphaned or hard to manage.

Treat `/finalize` intervention strictly as a **last-resort recovery step** only after verifying all of the following:

- Verified context/cluster and namespace name; confirmed permissions and blast radius.
- Enumerated all queryable namespaced resources, investigated and resolved API/discovery failures.
- Verified remaining finalizers and dependencies, cleaned up external infrastructure, and audited PVs/disks/LBs/DNS and data state.
- Taken required backups or evidence, assessed orphan-resource risks, and documented post-action cleanup ownership.
- Obtained approval, audit logging, and sign-off from an authorized owner for the target environment.

For recognizing the API path in advanced operational documentation: `/api/v1/namespaces/<namespace>/finalize` is the special endpoint the namespace controller uses upon completion. **Do not treat this as a default fix command**; learners do not need to call that endpoint in the lab. If ever required during an emergency incident, follow a system-specific runbook, review the Namespace JSON carefully, and reconcile physical resources after the API object disappears.

> `kubectl delete namespace --force --grace-period=0` does not bypass finalizer obligations. `--wait=false` only stops the client from waiting; it does not remove finalizers either. When resources remain or controllers are unhealthy, fix the root cause first.

## 10. Safe Environment Cleanup Following Desired-State Principles

In systems managed by manifests, Helm, GitOps, or IaC, deleting a namespace should be part of an infrastructure decommissioning workflow, not an isolated CLI command.

1. **Identify scope:** which environment and owner does the namespace belong to, and are any services or data still needed? Cross-check objects in GitOps/IaC and kubeconfig details.
2. **Stop resource recreation loops:** update the desired-state source and disable/adjust relevant controllers or jobs cleanly; avoid races between cleanup and automated recreation.
3. **Record dependencies:** audit PVCs/PVs, reclaim policies, databases, backups, LoadBalancers, DNS, IAM roles, and cluster-scoped resources.
4. **Delete in deliberate order if needed:** decommission apps and related resources per runbook; give controllers a chance to process finalizers; avoid tearing down operators/CSI/cloud controllers before cleanup finishes.
5. **Request namespace deletion:** only after confirming intent and authorization.
6. **Observe convergence:** watch `deletionTimestamp`, conditions, remaining resources, and controller logs until the namespace disappears; investigate errors rather than patching blindly.
7. **Reconcile outside the cluster:** confirm cloud resources, volumes, IPs/DNS, and billing match expectations; record completion in governance systems.

This workflow connects directly to Kubernetes' core model: controllers continuously reconcile actual state toward declared state. When decommissioning an environment, align both **desired state in GitOps/IaC** and **actual cluster/infrastructure state**.

## 11. Practice Questions

1. **Why does `kubectl delete namespace` return while the namespace stays `Terminating`?** Because the API server accepted the deletion request; the namespace controller still must discover and delete resources, wait on finalizers, and confirm completion conditions.
2. **`kubectl get all -n X` returns nothing. Is namespace X definitely empty?** No. Many namespaced resources such as Secrets, PVCs, and custom resources are not included in `all`.
3. **A namespace reports `NamespaceDeletionDiscoveryFailure=True`. What is the next step?** Inspect `APIService`, CRDs, API discovery, and aggregated API endpoints; fix the discovery failure before touching finalizers.
4. **A ConfigMap has `metadata.finalizers: [training.example.com/hold]` with no controller. In an isolated lab, what should you do?** Confirm no external dependencies exist, remove that specific key on the ConfigMap, and wait for the namespace controller to finish.
5. **Why shouldn't you delete `spec.finalizers: [kubernetes]` immediately when a namespace takes long to delete?** Because it prevents premature completion before the namespace controller confirms resources are cleared. Bypassing it can create orphaned resources.
6. **Once a namespace disappears, are PVs and cloud disks guaranteed to be deleted too?** No. PVs are cluster-scoped; reclaim policies, CSI/cloud controllers, and external resources must be verified separately.
7. **A controller logs `Forbidden` when removing a CR finalizer. Should you grant `cluster-admin` to your user?** No by default. Identify the exact controller ServiceAccount and missing permission, then grant or fix least-privilege permissions through governance workflows.
8. **When is manual `/finalize` warranted?** Only as a last resort after thorough investigation and cleanup, with proper authorization, inventorying, and approval workflows.

### Key Takeaways

- **`Terminating` is a deletion-in-progress state, not a root-cause diagnosis.** Read `deletionTimestamp`, `spec.finalizers`, and `status.conditions` first.
- **The namespace controller only completes when it can discover and clean contents.** A broken API, remaining CR, or controllerless finalizer can hold the namespace open.
- **Child resources use `metadata.finalizers`; Namespace has its own `spec.finalizers` flow.** Editing the wrong field will not solve the underlying issue.
- **Deleting a namespace does not mean deleting every cluster-scoped or cloud resource.** Always audit PVs, disks, LBs, IPs, DNS, and data retention policies.
- **Prioritize fixing controllers/dependencies and letting the system converge.** Forced finalization is reserved for controlled incident recovery after cleanup obligations have been evaluated.
