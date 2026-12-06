# Finalizers and Why Resources Can Wait to Delete

## 1. The Problem: Delete Was Called, Why Does the Object Still Exist?

In Kubernetes, a command to delete an object is a **request to start the deletion process**, not always an immediate removal. A resource may still be returned by the API server after running `kubectl delete`, because work needs to finish before removing its record: reclaiming network infrastructure, releasing disks, clearing references, deleting dependent resources, or completing a custom controller workflow.

Examples:

- Deleting a `LoadBalancer`-type `Service` may require a controller to deprovision the load balancer at the cloud provider.
- Deleting a `PersistentVolumeClaim` (PVC) currently used by a Pod may have to wait to prevent data loss or corruption.
- Deleting a custom resource (CR) managed by an operator may require deleting a database, DNS record, or external cluster resource first.
- Deleting a `Namespace` may wait for inner resources to be cleaned up and APIs to remain discoverable.

A **Finalizer** is the API mechanism that retains an object while cleanup work is underway. This lesson belongs to the **API and Objects** chapter: learn how to read `metadata.finalizers` and `metadata.deletionTimestamp`, distinguish them from garbage collection and Pod termination grace periods, identify why a resource is waiting for deletion, and handle it safely on the cluster.

After this lesson, you will be able to:

1. Explain the deletion lifecycle of an object with finalizers and the role of controllers.
2. Observe a ConfigMap intentionally retained after a delete command.
3. Diagnose `Terminating` cases caused by finalizers, dependent resources, RBAC, controllers, or integration errors.
4. Know when manually removing a finalizer is permissible and understand the consequences of skipping cleanup steps.

## 2. How Finalizers Work

A Kubernetes object can contain a list of finalizer strings in `metadata.finalizers`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cleanup-example
  namespace: default
  finalizers:
    - training.example.com/cleanup
data:
  purpose: demonstrate-finalizer
```

In this example, `training.example.com/cleanup` is just a **key name**. The API server does not run cleanup code automatically just because that key appears. A responsible controller watches the object, performs the corresponding cleanup, and then **removes the finalizer key it owns** from the list.

Typical cycle:

1. **Normal existence:** `metadata.deletionTimestamp` is absent; a controller may add a finalizer key when it starts managing the resource.
2. **Deletion requested:** the API server records the deletion timestamp in `metadata.deletionTimestamp` if the object still has finalizers; the object is not removed from the API yet.
3. **Waiting for cleanup:** the controller sees the object is being deleted, handles dependencies, and reclaims related resources.
4. **Completion:** the controller removes its finalizer. Once no finalizers remain and other deletion conditions are met, the API server can delete the object.
5. **Stuck:** if the controller is not running, lacks permissions, cannot reach external infrastructure, or never removes its key, the object can wait for deletion indefinitely.

```mermaid
flowchart TD
    A["Object exists"] --> B["DELETE request"]
    B --> C{"Any finalizers?"}
    C -->|No| D["Delete per applicable conditions and grace period"]
    C -->|Yes| E["Set deletionTimestamp; object remains in API"]
    E --> F["Controller observes and cleans up resources"]
    F --> G{"Cleanup succeeded?"}
    G -->|Not yet| H["Object continues waiting for deletion"]
    H --> F
    G -->|Yes| I["Controller removes its finalizer"]
    I --> J{"Other finalizers remain?"}
    J -->|Yes| E
    J -->|No| D
```

> Once `deletionTimestamp` is set, the deletion request cannot be "undone" by clearing this field. Kubernetes also disallows adding new finalizers to an object already undergoing deletion; only remaining keys may be removed as part of completing cleanup.

### Reading Important Fields

| Field/Concept | Role | What to Remember |
| --- | --- | --- |
| `metadata.finalizers` | List of keys preventing permanent deletion of the object | Each key is typically tied to a controller responsible for cleanup |
| `metadata.deletionTimestamp` | Timestamp when the API server recorded the deletion request | Presence means deletion has started; does not mean the resource is gone |
| `metadata.deletionGracePeriodSeconds` | Grace period applicable to supported resource types | Especially relevant to Pod termination; distinct from work protected by finalizers |
| `metadata.ownerReferences` | Describes owner–dependent relationships | The garbage collector relies on this field to handle dependent objects |
| `status.conditions` / `Events` | Progress or error details, depending on resource type/controller | Helps identify which step is unfinished; not every object has conditions |

The finalizer list **does not imply execution order**. If multiple keys exist, the corresponding controllers can process independently; only when all keys are removed does the finalizer barrier lift.

### Does "Terminating" Always Mean a Finalizer?

No. `Terminating` is commonly how tools display an object undergoing deletion, not a universal `status.phase` across all resources. A Pod may show `Terminating` due to its grace period, kubelet or container processes not exiting yet, or an unresponsive node; a Namespace may stall due to API discovery issues or child resources. Always **inspect actual fields and events** before concluding the cause is a finalizer.

## 3. Distinguishing Finalizers, Garbage Collection, and Pod Termination

These three mechanisms often appear together yet answer three different questions:

| Mechanism | Question Answered | Example |
| --- | --- | --- |
| **Finalizer** | "What work must finish before permanently deleting this object?" | Controller deprovisioning an external load balancer or disk |
| **Garbage collection** | "Which dependent objects also need deletion when the owner is deleted?" | Deployment owns ReplicaSet, ReplicaSet owns Pods |
| **Graceful termination** | "How much time are containers/Pods given to stop?" | Kubelet sends stop signal and waits for the grace period |

When deleting an object with `ownerReferences`, the propagation mode can affect dependent cleanup order:

- **Background:** the owner may disappear first; the garbage collector continues cleaning up dependents.
- **Foreground:** the owner is retained while deleting relevant dependents; Kubernetes can use the `foregroundDeletion` finalizer for this. Dependents with `blockOwnerDeletion: true` visible to the garbage collector can block deleting the owner.
- **Orphan:** retains dependents and removes owner references instead of deleting them alongside the owner.

Illustrative command on a **lab cluster** (assuming a Deployment already exists):

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab delete deployment web --cascade=foreground
```

This command is not meant to be run in the ConfigMap lab in Section 5 unless a `web` Deployment was created. It illustrates garbage collection selection, not syntax for arbitrarily adding/removing finalizers.

**Note on Pods:** `preStop`, `terminationGracePeriodSeconds`, and `kubectl delete pod --grace-period=...` affect Pod termination; they do not automatically resolve a finalizer waiting on a controller. Force-deleting a Pod from the API also does not guarantee the process on the node actually stopped.

## 4. Common Finalizers in Kubernetes Operations

| Resource | Finalizer/Mechanism You May Encounter | Why Waiting Is Needed? |
| --- | --- | --- |
| `PersistentVolumeClaim` | `kubernetes.io/pvc-protection` | Protects a PVC in use by a Pod from being deleted while dependencies remain |
| `PersistentVolume` | `kubernetes.io/pv-protection` and possibly provisioner/CSI finalizers | Prevents deleting bound storage resources; with matching reclaim policies, backend volume deletion may need to finish |
| `LoadBalancer` `Service` | e.g., `service.kubernetes.io/load-balancer-cleanup` when supported by integration | Waits for cloud controller to clean up load balancer to avoid orphaned infrastructure |
| Operator custom resources | Operator-defined keys, e.g., `example.com/cleanup` | Deletes external Kubernetes-adjacent resources, network links, or accounts created by the operator |
| Owner deleted with foreground | `foregroundDeletion` | Waits for garbage collector to handle relevant dependent objects |
| `Namespace` | Specifically has `spec.finalizers`, often containing `kubernetes` | Namespace controller needs to clean up contents and verify finalization |

Not every cluster has the same finalizers for every resource: this depends on Kubernetes version, controllers, infrastructure providers, and resource types. When troubleshooting, **read the key on the actual object** instead of guessing from the resource name.

In particular, Namespace has its own finalization flow via `spec.finalizers` and the `/finalize` subresource. Do not mechanically apply ConfigMap `metadata.finalizers` edits to a stuck Namespace.

## 5. Hands-On Lab: Observing a Resource Waiting to Delete

This lab uses a standalone ConfigMap with no real cloud resources or disks. We intentionally add a finalizer **with no controller handling it** to clearly see the mechanism. During cleanup, manually removing the key in this lab is safe because the ConfigMap has no external resources to reclaim.

### Step 1 — Verify the Cluster and Create a Separate Namespace

Prepare a **kind or minikube lab cluster** with `kubectl` connectivity. In all examples below, **replace `LAB_CONTEXT` with the exact context name after checking**, and never run placeholder names against a live operational cluster:

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT create namespace finalizer-lab
```

Do not share a namespace with other workloads when testing deletion.

### Step 2 — Declare a ConfigMap with a Finalizer

Save the exact content below to a file `finalizer-demo.yaml` on your lab machine:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: blocked-demo
  namespace: finalizer-lab
  finalizers:
    - training.example.com/hold-delete
data:
  reason: "Demonstrate deletion blocked by a finalizer"
```

Create and inspect:

```bash
kubectl --context LAB_CONTEXT apply -f finalizer-demo.yaml
kubectl --context LAB_CONTEXT -n finalizer-lab get configmap blocked-demo -o yaml
```

Expected: `metadata.finalizers` contains one entry `training.example.com/hold-delete`, and `metadata.deletionTimestamp` is not yet present.

### Step 3 — Send a Delete Request Without Waiting

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab delete configmap blocked-demo --wait=false
kubectl --context LAB_CONTEXT -n finalizer-lab get configmap blocked-demo -o yaml
```

Depending on version and timing, the delete command reports the request was accepted. Because there is a finalizer nobody removes, `get` still returns the ConfigMap and `metadata.deletionTimestamp` is populated. Abbreviated sample observation:

```yaml
metadata:
  name: blocked-demo
  namespace: finalizer-lab
  deletionTimestamp: "2026-01-01T12:00:00Z"
  finalizers:
    - training.example.com/hold-delete
```

The timestamp above is **illustrative only**, not the exact value you will receive. Running `kubectl delete` without `--wait=false` causes the client to wait for the resource to disappear and appear to "hang," even though the API server already received the delete request.

### Step 4 — Simulate the Controller Completing Cleanup

In this lab we **intentionally play the role of the controller**: confirm the ConfigMap has no external resources attached, then remove the finalizer. A cross-shell compatible approach is:

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab edit configmap blocked-demo
```

In the editor, delete only the `training.example.com/hold-delete` entry from `metadata.finalizers` (or remove the entire `finalizers` field if that was the only key), save, and exit. The object will be permanently deleted.

If using Bash or a shell supporting Bash quoting syntax, you can run the non-interactive equivalent:

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab patch configmap blocked-demo --type=merge -p '{"metadata":{"finalizers":[]}}'
```

In Windows PowerShell, JSON string escaping for `-p` can differ; `kubectl edit` above avoids shell syntax dependencies. Verify the object is gone:

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab get configmap blocked-demo
```

Expected result: `NotFound`. That is a **successful** completion of deletion, not an error to fix.

### Step 5 — Clean Up the Lab Namespace

```bash
kubectl --context LAB_CONTEXT delete namespace finalizer-lab --wait=false
kubectl --context LAB_CONTEXT wait --for=delete namespace/finalizer-lab --timeout=90s
```

If the namespace does not disappear, do not force-delete it; follow the diagnostic workflow in Section 7. Do not add this hypothetical finalizer to real workloads because no controller will reclaim it.

## 6. How a Controller Properly Handles Finalizers

Operators/controllers typically use a reconcile loop: create/update resources to achieve desired state while the object is alive; when `deletionTimestamp` is detected, switch to the cleanup branch. The pseudocode below explains the **logic**, not a directly runnable program:

```text
reconcile(resource):
    key = "operator.example.com/external-cleanup"

    if resource.deletionTimestamp is absent:
        if key not in resource.metadata.finalizers:
            add key, update resource, then reconcile again
        ensure external resources match desired state
        return

    if key in resource.metadata.finalizers:
        delete or release external resources
        if cleanup failed:
            record error and retry later; keep key
            return

        remove only key from resource.metadata.finalizers
        update resource (retry safely on version conflict)

    return
```

To keep this flow safe:

- **Add the finalizer before provisioning external dependencies**, otherwise the object could be deleted before the controller attaches the key and cleans up resources.
- Cleanup must be **idempotent**: running repeatedly must not corrupt data or cause new errors once the resource has already been deleted.
- On transient errors (cloud API timeout, missing permission, network loss), the controller should record useful events/logs/conditions and retry; do not remove the finalizer while mandatory cleanup remains incomplete.
- A controller must remove **only its own key**, avoiding tampering with other controllers' finalizer lists. Updating the object must handle `resourceVersion` conflicts.
- The controller's RBAC permissions must allow required actions, e.g., `get`, `update`/`patch` on the target resource and permissions for dependent objects. Kubernetes authorization does not automatically grant cloud API access.
- Ensure the controller remains running while uninstalling an operator/CRD. Deleting the controller too early can leave many custom resources with unhandled finalizers.

A similar workflow applies when updating, monitoring, and troubleshooting workloads involving Pods, Deployments, Services, storage, and networking; however, **lifecycle cleanup** does not replace the desired-state mechanism on the normal runtime path.

## 7. Diagnostic Workflow for Stuck Resources

Before modifying an object, answer in order: **which object is being deleted, who holds the finalizer, what work is unfinished, and which controller is responsible?**

### 7.1. Verify the Right Context, Resource, and Namespace

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n finalizer-lab get configmap blocked-demo -o yaml
kubectl --context LAB_CONTEXT -n finalizer-lab describe configmap blocked-demo
```

For real objects, replace `configmap blocked-demo` and the namespace with the values under inspection. From the YAML, examine `deletionTimestamp`, `finalizers`, `ownerReferences`, and `status.conditions` (if any); inspect `Events` with `describe` or `get events` in the relevant namespace:

```bash
kubectl --context LAB_CONTEXT -n finalizer-lab get events --sort-by=.metadata.creationTimestamp
```

If `deletionTimestamp` is absent, the object is not in a deleting state in the API or you are looking at the wrong object/context. If the timestamp is present **and** finalizers are non-empty, identify the controller owning each key. If finalizers are empty, look for other causes such as grace period, garbage collection, kubelet/node, or API issues.

### 7.2. Locate the Controller and Dependencies

Inspection directions by object type:

| Symptom | Appropriate Check | Interpretation |
| --- | --- | --- |
| Finalizer belongs to a custom operator | Operator Deployment/Pods, logs, `status.conditions`, RBAC permissions | Is the controller running and seeing the delete event? It may lack cleanup permissions |
| Load balancer finalizer | `LoadBalancer` Service, Events, cloud controller logs, cloud permissions/quotas | Is the external load balancer being deprovisioned? |
| PVC/PV protection or CSI finalizer | Pods using the PVC, `kubectl describe pvc/pv`, StorageClass, CSI controller | There may still be a consumer or a backend volume deletion failure |
| `foregroundDeletion` | `ownerReferences` and dependent objects | Do dependents still exist or have their own finalizers? |
| Namespace waiting to delete | `kubectl describe namespace NAMESPACE_NAME`, namespace conditions, `kubectl get apiservices` | Is there a discovery error, remaining resources, or unresolved child finalizer? |
| Pod appears `Terminating` without finalizers | `kubectl describe pod`, node, kubelet, and grace period | Likely Pod shutdown process rather than a finalizer |

Example **read-only** commands, run against a verified context:

```bash
kubectl --context LAB_CONTEXT get namespace NAMESPACE_NAME -o yaml
kubectl --context LAB_CONTEXT describe namespace NAMESPACE_NAME
kubectl --context LAB_CONTEXT get apiservices
kubectl --context LAB_CONTEXT get pvc,pv -A
kubectl --context LAB_CONTEXT get nodes
```

Note: `kubectl get pvc,pv -A` lists resources with different scopes; if a client version does not handle that combination as expected, split into `kubectl get pvc -A` and `kubectl get pv`. To inspect a specific controller, read controller Pod/Deployment logs **after verifying the exact name and namespace**.

### 7.3. Check Permissions and External Integrations

When logs report `Forbidden` or dependencies cannot be deleted, check Kubernetes permissions:

```bash
kubectl --context LAB_CONTEXT auth can-i patch configmaps -n finalizer-lab
kubectl --context LAB_CONTEXT auth can-i update configmaps -n finalizer-lab
```

For real controllers, verify the **controller's ServiceAccount** has permissions, not just your logged-in user. Beyond RBAC, consider cloud API IAM/identities, outbound network, webhook/controller configs, and quotas. A finalizer may be holding the object **as intended** to signal that external Kubernetes resources could not yet be reclaimed.

## 8. Typical Scenarios and How to Handle Them

### Case A — PVC Still Used by a Pod

A PVC has `deletionTimestamp` and `kubernetes.io/pvc-protection`. Instead of patching out the key immediately, check which Pod still mounts the PVC, workload shutdown progress, the corresponding `PersistentVolume`, and the reclaim policy. **Delete or migrate the workload according to a data protection plan**, wait until the PVC is no longer in use, and watch the controller complete. When operating a StatefulSet, deletion can impact data and application availability.

### Case B — LoadBalancer Service Waiting to Delete

A Service previously provisioned an external load balancer and carries a cleanup key. Inspect Events and the cloud controller, verify API permissions, network/subnets, and actual load balancer state. Removing the key before the LB is deleted can leave the cloud resource **orphaned**, incurring ongoing costs or exposing unintended access endpoints.

### Case C — CR Stuck After Uninstalling an Operator

A custom resource retains `operator.example.com/cleanup`, but the operator was already removed from the cluster. Restore the controller or run the operator's cleanup procedure if available so it reclaims created resources. Consider manual key removal only after inventorying/classifying dependencies, handling external resources, and documenting confirmation.

### Case D — `Terminating` Namespace

`kubectl describe namespace` may reveal conditions related to API discovery, content deletion, or remaining finalizers. If an APIService/CRD fails discovery, the Namespace controller may not complete listing/deleting resources. Restore the broken API or handle child resources first. **Do not jump straight to editing `spec.finalizers` or calling `/finalize`**: it can leave orphaned resources behind after the Namespace is no longer accessible normally.

### Case E — `Terminating` Pod

Inspect `kubectl describe pod`, node health, and grace period. If no finalizer is present, investigate kubelet/CRI, application processes, volume unmounting, or node connectivity. There is no basis to "fix" it by deleting finalizers that do not exist.

## 9. When Is Manual Finalizer Removal Acceptable?

**Principle:** a finalizer indicates a cleanup obligation. Manual removal should only be an intentional recovery step after fulfilling that obligation or knowingly accepting the remaining consequences.

Decision workflow for real environments:

1. Confirm cluster, namespace, resource name/UID, and which controller owns the finalizer key; inspect actual dependency status.
2. Find and fix why the controller did not finish: missing permissions, misconfiguration, Pod `CrashLoopBackOff`, unavailable external API, or resource still in use.
3. If the controller cannot be restored, perform equivalent cleanup through approved operational procedures, inventory cloud/disk/network resources, and save evidence.
4. Only then remove **solely the stuck finalizer key**; do not clear the entire array when other controllers still hold obligations.
5. Verify the object disappeared, dependents/volumes/LBs were genuinely handled, and no external cluster resources remain orphaned.

Do not use the actions below as generic "quick fixes":

- Blindly patching `metadata.finalizers: []` on important PVs/PVCs, Services, or CRs.
- Deleting a namespace via `/finalize` solely to clear the `Terminating` label without identifying remaining contents.
- Using `--force --grace-period=0` on Pods without understanding node/process and volume state; force-deleting API objects can cause system view to diverge from actual processes.
- Deleting controllers/operators/CRDs before cleaning up the resources they manage.

A JSON Patch removing **one** element can be more precise than clearing the whole list, provided the array index is verified beforehand. In production, prefer the owning controller, existing operational tooling, and auditable actions.

## 10. Self-Check Questions

1. **Does the API server automatically run cleanup code when it sees a finalizer?** No. The API server retains the object; the controller is responsible for processing cleanup and removing the key.
2. **An object has `deletionTimestamp` and two finalizers. Controller A removed its key; does the object disappear immediately?** Not yet. The remaining finalizer still blocks permanent deletion.
3. **Can `kubectl delete --wait=false` bypass a finalizer?** No. That flag only makes the client stop waiting for the object to disappear.
4. **Is a `Terminating` Pod definitely stuck on a finalizer?** No. Check finalizers, grace period, node/kubelet, and Events.
5. **What can happen if you remove a LoadBalancer Service's finalizer while the cloud controller is failing?** The API object may disappear while the external load balancer remains, causing billing or access risks.
6. **When deleting a waiting Namespace, what should you do before touching `/finalize`?** Read namespace conditions, check API discovery, child resources, and their finalizers.

### Summary

Finalizers express a straightforward Kubernetes rule: **"deletion requested" does not always mean "cleanup finished"**. `deletionTimestamp` indicates deletion has begun; `finalizers` indicate remaining cleanup steps; controllers perform that work and remove the key when safe. When debugging, always inspect desired and actual state, identify controllers/dependencies, check permissions and integration errors, and only then consider manual intervention. This forms the foundation for safely operating API resources across networking, storage, workloads, and operators in Kubernetes.
