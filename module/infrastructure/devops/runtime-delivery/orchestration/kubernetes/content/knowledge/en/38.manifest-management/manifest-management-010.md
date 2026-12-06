# Pruning Undeclared Resources with a Verified Scope

## 1. The Problem: Deleting Only What Is No Longer Managed

In Kubernetes, manifests declare the **desired state** of one or more resources. When updating Deployments, Services, ConfigMaps, RBAC, or custom resources, operations teams edit manifests and re-apply them. However, **removing an object from a YAML file does not mean Kubernetes automatically deletes the live object**. For example, removing `old-settings` from a manifest directory leaves that ConfigMap running in the cluster after a standard `kubectl apply -f`.

Cleaning up resources that have disappeared from the declarative set is commonly called **pruning**. Done properly, it prevents orphaned clutter, stale services serving traffic, lingering RBAC permissions, or wasted capacity. Done carelessly, it can wipe out persistent data, delete resources owned by another system, or cause production outages.

This lesson belongs to the `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` module. The module covers orchestrating Pods, Deployments, Services, networking, storage, scheduling, RBAC, and autoscaling, practicing safe deployment, updates, monitoring, and troubleshooting under **desired-state and safe-operations principles**. Within the **Manifest Management** chapter, this lesson focuses on verifying **ownership scope** before deleting objects absent from desired state.

After this lesson, you will be able to:

- Distinguish **no longer declared**, **not under your management**, **created indirectly**, and **intentionally retained**.
- Narrow a prune scope by **cluster/context, namespace, resource kind, identity, and owner**, avoiding overly broad selectors.
- Compute the difference between rendered manifests and live cluster objects to build a reviewable deletion plan.
- Analyze impacts of `ownerReferences`, finalizers, cascading deletion, PVCs/PVs, CRDs, and shared resources.
- Choose safe workflows across `kubectl`, Kustomize, Helm, Argo CD, and Flux without multiple systems fighting over deletion rights.
- Execute a controlled dry-run cleanup, verify post-deletion state, and maintain recovery options.

## 2. Understanding "No Longer Declared" Properly

Suppose an application deploys from Git. Previously, manifests declared three ConfigMaps and one Deployment; now only two ConfigMaps and the Deployment remain. Kubernetes cannot automatically know the omitted ConfigMap is "garbage" without an **inventory** or explicit rule defining which resources belong to that exact manifest set.

Categories to distinguish:

| Concept | Meaning | Appropriate Action |
| --- | --- | --- |
| **Desired set** | Objects emitted by rendering the target Git/chart/kustomization revision | Treat as objects that must exist |
| **Managed set / inventory** | Objects this specific tool/application is responsible for managing | Defines the eligibility boundary for pruning |
| **Live set** | Objects currently existing in the cluster within the queried scope | Compare against desired set and owner |
| **Stale candidate** | Objects in the managed set that are absent from the desired set | Investigate and include in cleanup plan |
| **Unmanaged object** | Objects outside this deployment's inventory/ownership | Never delete simply because they are missing from Git |
| **Protected / retained object** | Objects kept intentionally for data, policy, or ownership transfer | Do not prune until retention conditions are resolved |

Conceptually, candidates can be expressed as:

\[
\text{Candidates} = (\text{Live} \cap \text{Managed}) \setminus \text{Desired}
\]

Yet **Candidates are not a list approved for immediate deletion**. After set subtraction, verify dependencies, retention policies, environment boundaries, ownership handovers, backups, and approvals.

### Exact Identity of a Resource

Never match by name alone. Minimum identity includes:

- **Cluster / context:** the same name `frontend` can exist in both staging and production.
- **API group, kind / resource:** `Deployment/frontend` differs from `Service/frontend`.
- **Namespace** for namespaced resources.
- **Object name** `metadata.name`.
- **Owner / management source:** Helm release, GitOps application, apply inventory, or designed labels/annotations.

In practice, normalize identity as:

`(cluster, group, kind, namespace, name)`

When checking whether an object was deleted and recreated with the same name, `metadata.uid` reveals **whether the object instance identity changed**. Never use stale snapshot data to delete a newly recreated object without verifying UID, owner, and `resourceVersion` right before acting.

## 3. Why Must Prune Scope Be Verified?

An overly broad selector can treat every object absent from the current manifest as garbage to delete. Kubernetes does not automatically know "this belongs to another team's data" if the pruning mechanism holds permissions and selects it.

Define scope explicitly across **five dimensions**:

| Dimension | Pre-Cleanup Question | Scope Boundary Example |
| --- | --- | --- |
| **Cluster and environment** | Which cluster is `kubectl` targeting? Do production namespaces share this context? | `context=staging-west` |
| **Namespace** | Single namespace or multiple? Are any resources cluster-scoped? | `namespace=prune-lab` |
| **GVK / resource type** | Will this prune Services/ConfigMaps/RBAC/PVCs, or only stateless configs? | `core/v1/ConfigMap` only |
| **Ownership / inventory source** | Which release/app/kustomization/owner owns these objects? | Manifest set sharing one inventory |
| **Desired revision** | Rendered from which exact Git commit, values, overlay, and CRD version? | Pinned Git commit, staging overlay |

A condition like `-l app=web` alone is **insufficient**: labels may be shared across multiple apps or tools, modified manually, or omitted on newer resources. Combine **tool inventory** with namespace, GVK, explicit ownership labels, Git/Helm source metadata, and live inspection.

### Decision Flow

~~~mermaid
flowchart TD
    A["Object exists live yet absent from current manifest"] --> B{"Matches cluster, namespace, GVK?"}
    B -->|No| X["Exclude from scope"]
    B -->|Yes| C{"Evidence of same owner/inventory?"}
    C -->|No or unclear| Y["Investigate / transfer ownership"]
    C -->|Yes| D{"Referenced, protected, or retained?"}
    D -->|Yes| Z["Stop and resolve dependencies/policies"]
    D -->|No| E{"Preview, approval, and recovery ready?"}
    E -->|No| P["Complete cleanup plan"]
    E -->|Yes| F["Delete within narrow scope"]
    F --> G["Verify app health, Events, and drift"]
~~~

Remember: "absent from manifest" triggers **investigation**, never immediate proof of ownership or safe deletion.

## 4. Comparing Manifest Management Mechanisms

No single prune command fits every environment. Your management tool and inventory tracking dictate behavior.

| Mechanism | When an Object Leaves Declarative Source | Safety Principle |
| --- | --- | --- |
| Plain `kubectl apply -f/-k` | Creates/updates declared objects; **does not delete** omitted objects by default | Run a separate, explicit cleanup step when needed |
| `kubectl apply --prune` | Can delete objects matching prune filters that are absent from inputs, per CLI version/inventory | Narrow selector, namespace, and GVK; verify exact client–server flags |
| `kubectl` Inventory / ApplySet | Tracks applied object sets to prune per set | Verify availability, feature maturity, and format in your `kubectl` version |
| **Kustomize** | Renders manifests only; does not manage lifecycle of omitted objects | Depends on how apply or GitOps invokes Kustomize and handles pruning |
| **Helm** | Tracks objects per release via install/upgrade/uninstall and release metadata | Modify charts/releases via Helm lifecycle; avoid uncoordinated external pruning |
| **Argo CD / Flux** | Compares Git desired state with live state and prunes per controller config | Audit prune settings, resource exclusions, ownership, policies, and approvals |

Distinguish two statements:

- **"The object is absent from rendered output":** an observation from Git, chart, Kustomize, or generators.
- **"The object should be deleted":** a lifecycle decision belonging to the system responsible for that object.

Never run `kubectl delete` or `kubectl apply --prune` to "help" an active Helm release or GitOps application manage its objects without an explicit ownership handover plan. Two managers fighting over the same objects create loops: one deletes while the other reconciles and recreates.

### Differences Between Labels and Inventory

- **Labels** are convenient query markers for narrowing scope. However, labels do not prove original source ownership; anyone permitted to edit metadata can change them.
- **Inventory** (release metadata, GitOps resource tracking lists, or ApplySets) binds objects to a management unit. Inventory can still become stale across app renames, cluster switches, restores, or tool migrations.
- **OwnerReference** is Kubernetes' parent–child link for garbage collection; it is not equivalent to "managed by GitOps app X." A chart-managed Service typically has no `ownerReference` pointing to a Helm release object for Kubernetes GC.

Corroborate across multiple signals rather than treating one label or filename as absolute truth.

## 5. Inventorying and Building a Cleanup Plan Before Acting

First lock **the target cluster and namespace** and inventory live resources. Examples below use practice namespace `prune-lab`; resource names and labels are hypothetical.

~~~bash
# Read-only inspection; verify context before any change.
kubectl config current-context
kubectl cluster-info
kubectl get namespaces
kubectl -n prune-lab get deployments,services,configmaps -o wide

# Inspect labels matching the practice scope.
kubectl -n prune-lab get configmaps \
  -l 'app.kubernetes.io/part-of=sample-api,training.example.com/owner=manifest' \
  -o wide

# Inspect metadata, ownerReference, finalizers, and UID of candidate.
kubectl -n prune-lab get configmap app-settings-v0 -o yaml

# Verify whether a resource kind is namespaced or cluster-scoped.
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
~~~

If the sample namespace or ConfigMap does not exist, those practice fixtures simply have not been created yet; **never create or delete production resources just to make examples run**. When exporting YAML/JSON, keep Secrets, sensitive configs, and tokens out of public tickets.

### Rendering the Desired Set Accurately

Git sources may involve Kustomize overlays, Helm templates, plugins, and parameterization. Identical code with different environments or values yields different resources. Kustomize example:

~~~bash
# Run in repository containing a valid overlay:
kubectl kustomize ./overlays/prune-lab

# Preview creates/updates compared to current state.
kubectl -n prune-lab diff -k ./overlays/prune-lab
~~~

`kubectl diff` typically returns exit code **1 when differences exist**, 0 when identical, and >1 on failures; pipelines must distinguish these. **An apply diff alone is not a complete deletion plan for omitted objects**, because pruning depends on inventory, scope, and tooling. Generate a **separate explicit `DELETE` candidate list**.

With Helm, render manifests from the deployed or target chart version and values, then check release ownership/upgrade plans. With GitOps, inspect the desired set and live inventory reported by the GitOps controller itself rather than substituting an unverified local YAML folder.

### Candidate Table Template for Review

| Identity | Desired Status | Ownership Source | Dependencies | Risk | Decision |
| --- | --- | --- | --- | --- | --- |
| `prune-lab/ConfigMap/app-settings-v0` | Undeclared | Manifest inventory `sample-api` | Check mount/env references | Low if zero Pods reference it | Pending verification |
| `prune-lab/Service/old-web` | Undeclared | GitOps Application A | External traffic / DNS | Potential outage | Pending service owner confirmation |
| `prune-lab/PVC/orders-data` | Undeclared | Unclear | Persistent data | Very high | **Do not auto-prune** |
| `cluster/CRD/widgets.example.com` | Absent from overlay | Cluster-wide platform install | Multiple custom resources | Very high | **Out of scope** |

This table is trustworthy only when paired with the commit hash, inventory timestamp, context, and live evidence. A name like `old-web` or suffix `-v0` **never proves an object is unused**.

## 6. Dependencies to Check Before Deleting

Impacts often cannot be seen from the candidate object's own YAML.

### Services and Networking

Deleting a Service removes a stable endpoint, impacting DNS, Ingress/Gateway, related NetworkPolicies, and external clients. A Service unreferenced in other manifests may still be called by DNS name from another application. Check observability telemetry, service owners, and traffic cutover plans.

### ConfigMaps and Secrets

An older ConfigMap/Secret may still be referenced via `envFrom`, `valueFrom`, projected volumes, or controllers/operators. Check Deployments, StatefulSets, DaemonSets, CronJobs, running Pods, and scheduled jobs. With env vars, already-running containers may keep cached values temporarily, yet new Pods will fail to start once the referenced object disappears.

### PVCs, PVs, and Storage Backends

Deleting a PVC can trigger deletion of its underlying PV and cloud/storage volume depending on `persistentVolumeReclaimPolicy` and the storage controller. Never assume `Retain` or backups exist without checking; deleting in-use PVCs is also governed by storage protection finalizers. Persistent data requires backup policies, verified restores, and explicit data-owner approval.

### CRDs, Namespaces, and Cluster-Scoped Resources

Deleting a **CRD** cascade-deletes every custom resource of that kind; deleting a **Namespace** deletes all namespaced resources inside it. Neither belongs in routine application-level pruning. ClusterRoles, ClusterRoleBindings, webhooks, APIServices, StorageClasses, and CRDs often serve multiple teams simultaneously.

### OwnerReferences, Finalizers, and Garbage Collection

Kubernetes garbage collection deletes dependent objects when an owner is removed based on propagation policy (`foreground`/`background`/`orphan`) and `ownerReferences`. **Finalizers** hold deleted objects in `Terminating` while controllers clean up external state. Never strip finalizers merely to "force deletion through," as doing so skips cleanup and leaks cloud resources or corrupts state.

### Stateful Workloads, PDBs, and Autoscaling

Pruning a Deployment or StatefulSet missing from Git wipes out live workloads. PDBs protect voluntary Pod disruptions through the Eviction API; **they do not stop direct deletion of controllers, Pods, or other resources**. Check HPA, Service selectors, rollouts, and replicas before cleaning up.

## 7. Safe Lab Walkthrough with Two ConfigMaps

Suppose namespace `prune-lab` contains two ConfigMaps previously managed by the same manifest set:

- `app-settings-current` remains in the new desired set.
- `app-settings-v0` is a candidate absent from the desired set.

Both carry `app.kubernetes.io/part-of=sample-api` and `training.example.com/owner=manifest`, yet only `app-settings-v0` is verified to have zero referencing Pods, controllers, or jobs. **This is a simulated lab scenario**, not advice to delete resources merely because they end in `v0`.

### 7.1. Current Desired Manifest

Create `overlays/prune-lab` as a Kustomize structure with `kustomization.yaml` and the ConfigMap manifest:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings-current
  namespace: prune-lab
  labels:
    app.kubernetes.io/part-of: sample-api
    training.example.com/owner: manifest
data:
  LOG_LEVEL: "info"
  FEATURE_ENABLED: "true"
~~~

Reference `kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - app-settings-current.yaml
~~~

When rendered, the expected set within this exercise's ConfigMap scope contains only:

~~~text
(prune-lab, core/v1, ConfigMap, app-settings-current)
~~~

Assume the live managed set holds:

~~~text
(prune-lab, core/v1, ConfigMap, app-settings-current)
(prune-lab, core/v1, ConfigMap, app-settings-v0)
~~~

The candidate is `app-settings-v0`, yet operators must still verify Section 6 checks before approving deletion.

### 7.2. Verify Actual State

~~~bash
kubectl config current-context

kubectl -n prune-lab get cm \
  -l 'app.kubernetes.io/part-of=sample-api,training.example.com/owner=manifest' \
  -o name

kubectl -n prune-lab get configmap app-settings-v0 -o yaml

# Inventory workloads that might reference the ConfigMap.
kubectl -n prune-lab get deployments,statefulsets,daemonsets,cronjobs -o yaml
kubectl -n prune-lab get pods -o yaml
~~~

Inspect `volumes[].configMap`, `envFrom[].configMapRef`, `env[].valueFrom.configMapKeyRef`, and controller/operator-driven references. Use structured queries or tooling for precision; never rely solely on `grep` over names, as external APIs or dynamic configs may still depend on the object.

Record the UID and timestamp of `app-settings-v0` in your plan. Confirm with the application owner that the older ConfigMap is not needed for rollbacks, cronjobs, or maintenance scripts.

### 7.3. Preview the Exact Deletion Action

With confirmed ownership, identity, and zero dependencies, run a dry-run on the **specific** action:

~~~bash
kubectl -n prune-lab delete configmap app-settings-v0 \
  --dry-run=server -o name
~~~

`--dry-run=server` asks the API server to process the request in dry-run mode where supported without persisting the deletion. Dry-run **does not prove** business dependencies are safe, does not lock the resource, and does not prevent races between preview and actual deletion. If dry-run is rejected by RBAC or an admission webhook, investigate why—never bypass controls to attempt a live delete.

For thorough safety, re-verify UID, labels, owner, and application health right before executing. Specialized tools can enforce UID/`resourceVersion` preconditions so a newly recreated same-named object is never deleted accidentally.

### 7.4. Execute After Review and Verify

Only inside the **lab namespace** and once the deletion list is approved:

~~~bash
kubectl -n prune-lab delete configmap app-settings-v0
kubectl -n prune-lab get configmap app-settings-current
kubectl -n prune-lab get configmap app-settings-v0
kubectl -n prune-lab get pods
kubectl -n prune-lab get events --sort-by=.lastTimestamp
~~~

Expected: the old ConfigMap returns `NotFound`, the current ConfigMap stays intact, workloads show zero new Pods failing due to missing ConfigMaps, and application health does not degrade. In real systems, continue checking smoke tests, metrics, and logs over an observation window.

**Abort deletion immediately** if inventory records conflict, the application owner has not confirmed, or candidates involve Secrets, PVCs, CRDs, Namespaces, or shared cross-team resources.

## 8. Automatic Pruning with `kubectl`: Understand Parameters Before Enabling

`kubectl apply --prune` cleans up objects deemed absent from apply inputs using selected filters supported by your `kubectl` version. Behavior, flags, and inventory/ApplySet support vary by version. Because this flag **can delete many objects in a single command**, read help/docs for your exact client–server pair and test in staging first.

Illustrative command structure showing selector and GVK allowlist (use only when supported by your CLI version):

~~~bash
kubectl apply --help

# Illustrative ONLY in a lab environment after locking the DELETE list.
kubectl -n prune-lab apply -k ./overlays/prune-lab \
  --prune \
  -l 'app.kubernetes.io/part-of=sample-api,training.example.com/owner=manifest' \
  --prune-allowlist=core/v1/ConfigMap
~~~

Components to verify beforehand:

1. `-n prune-lab` scopes namespaced actions to one namespace in this example; cluster-scoped resources require separate governance.
2. `-l ...` selects candidate resources matching the label selector. Inspect live matched objects and never use labels shared with other apps.
3. `--prune-allowlist=core/v1/ConfigMap` restricts which resource kinds this CLI considers for pruning. Flag names and behavior change across versions; **never copy flags blindly without checking your version**.
4. `-k ./overlays/prune-lab` supplies the rendered desired set. An empty overlay due to a path typo, build bug, or misconfiguration can cause catastrophic pruning.
5. Resources must hold **accurate identity and ownership**; selectors and allowlists cannot save you if inventory boundaries are wrong.

If your environment uses **ApplySet-based pruning**, learn how ApplySets are declared, where inventory objects live, and how to migrate away from label-selector pruning safely. Never enable two pruning mechanisms over the same object set without verifying interactions. In particular, **never assume `kubectl diff` or `kubectl apply --dry-run=server` always lists every object that will be pruned**: maintain a dedicated deletion-plan review step from your inventory/prune controller.

### The "Empty Input" Hazard

A CI/CD job can accidentally render **zero resources** due to a template bug, wrong working directory, missing values, or lost repo read access. If pruning runs immediately against the previous inventory, it may treat the entire application as obsolete. Enforce guardrails:

- Abort the job if rendering fails, returns zero resources, or drops abnormally without an approved deletion PR.
- Compare resource counts and critical kinds between prior and current commits.
- Require explicit human approval whenever a plan contains bulk `DELETE`s, Services, critical RBAC, cluster-scoped objects, or stateful storage.
- Block pipeline pruning whenever cluster/context, owner, inventory ID, or environment cannot be verified.

## 9. Pruning in GitOps: Argo CD, Flux, and Ownership

In GitOps, controllers watch declarative sources continuously. When pruning is enabled, resources disappearing from Git/inventory are deleted automatically on sync. Consequently, **removing a file from Git becomes a live cluster deletion** when policy enables pruning.

### Argo CD

Argo CD supports manual or automated syncing; auto-pruning depends on `syncPolicy` and guardrails. Illustrative snippet of `spec.syncPolicy`:

~~~yaml
syncPolicy:
  automated:
    prune: true
    selfHeal: true
    allowEmpty: false
~~~

This is an illustrative snippet, **not a complete Application**. Operational meaning:

- `prune: true` lets Argo CD automatically delete managed resources omitted from desired manifests per Argo CD rules.
- `allowEmpty: false` guards against some cases of syncing to an empty set; **it does not replace resource-count and ownership checks** when a generator emits bad partial output.
- Resource-level options like `Prune=false` or `Prune=confirm` and prune ordering must be checked against your organization's Argo CD version and configuration.

Before enabling auto-prune: inspect the sync/diff preview of **the exact Application**, tracked resource list, tracking method, cross-app shared objects, Project/destination restrictions, protection labels/annotations, Application finalizers, and rollback plan. An object owned by another Application indicates an ownership issue to resolve, not something to force-delete.

### Flux

Flux `Kustomization` uses `spec.prune` to garbage-collect resources no longer in that Kustomization's inventory. Partial spec example:

~~~yaml
spec:
  interval: 10m
  path: ./clusters/staging/sample-api
  prune: true
  sourceRef:
    kind: GitRepository
    name: platform-config
~~~

This is a partial `Kustomization` spec omitting `apiVersion`/`kind`/`metadata`. When changing paths, Kustomization names, source layouts, or splitting modules, plan an **ownership handover** so an old Kustomization does not prune resources still needed by the new one. Follow Flux version docs to control pruning temporarily, split inventories, and verify reconciliation before re-enabling.

Both Argo CD and Flux offer resource retention/protection annotations and policies; consult docs for your exact installed version instead of assuming uniform behavior.

### Helm

Helm manages resources inside a **release**. Never gather chart labels to manually prune Helm-managed objects. When removing a resource from a chart, deletion or retention depends on upgrade lifecycle, resource semantics, and annotations such as `helm.sh/resource-policy: keep`. Removing CRDs, hook Jobs, or extracted resources requires dedicated procedures per Helm documentation.

Before modifying charts, inspect `helm get manifest`/release metadata, chart version, values, and resources shared with other releases. Apply changes through Helm's release workflow and inspect impacts; never run `kubectl delete` to "match Git" in a way that desynchronizes Helm release metadata.

## 10. Transferring Ownership When Changing Tools or Git Layouts

A frequent cause of accidental pruning is **moving resources across declarative sets**:

- Moving a ConfigMap from Argo CD Application A to Application B.
- Splitting a large Flux Kustomization into smaller Kustomizations.
- Migrating from manual `kubectl apply` to Helm.
- Renaming a namespace, release name, or inventory label.
- Moving manifests to another folder while the old pipeline still auto-prunes.

You cannot simply copy the file to the new location and delete it from the old one. If controller A still has delete rights and sees the object absent from A's desired set, it may delete the resource even while controller B depends on it.

### Recommended Handover Procedure

1. **Document current owner and target owner**, listing exact identities of every resource being transferred.
2. **Verify how the destination tool adopts ownership:** tracking labels/annotations, release metadata, adoption/import semantics, shared-resource policies, and reconcile order.
3. **Guard against pruning by the old owner** during handover using tool-supported mechanisms; never assume "deleting the app" protects inventory safely.
4. **Migrate in small batches**, confirming the new owner reconciles cleanly without recreating stateful resources or disrupting traffic.
5. **Confirm the old owner stopped tracking or lost delete rights** on transferred objects before re-enabling pruning for remaining resources.
6. **Test drift, rollouts, and recovery** to verify each object has exactly one primary manager.

Exact steps depend on Helm/Argo/Flux, resource types, and cluster policies. For PVCs or irreplaceable data, establish data protection plans and test beforehand.

## 11. Permissions, Approvals, and Cleanup Audit Trails

RBAC `delete` is a destructive mutation permission; never grant `cluster-admin` to a pipeline merely to enable pruning. Safe cleanup requires scoped permissions matching exact namespaces, resources, and API groups. `list/watch` may be needed to construct inventory, while `get` and `delete` operate within the approved scope. In GitOps, separate permissions across Git authors, PR approvers, and the in-cluster controller ServiceAccount.

Record cleanup plans inside pull requests or change tickets with:

| Field | What Reviewers Must Check |
| --- | --- |
| Declarative source | Repo, commit hash, overlay/chart/release/values, generator versions |
| Scope | Context/cluster, namespace, GVK/allowlist, selectors, inventory owner |
| Deletion plan | **Per-object** list with namespace, kind, name, and UID/owner as needed |
| Proof of absence | Rendered output and diff against prior revision |
| Dependencies | Ingress/DNS, Pod refs, `ownerReferences`, finalizers, PVCs/backups, consumers |
| Permissions & approvers | ServiceAccount/controller, `delete` rights, business owner |
| Data / recovery | Backups, retention, recreate/restore plan, data-loss bounds |
| Execution & monitoring | Maintenance window, canary/batching, smoke tests, metrics, alerts |
| Outcome | Timestamp, actor, deleted objects, post-delete state, evidence links |

**Approval rule:** changes that delete resources must be reviewed against **the explicit `DELETE` plan**, not merely a source YAML diff. A PR deleting just a few lines of YAML can carry a massive blast radius.

### Verifying State After Pruning

Once the management tool finishes syncing/applying/deleting:

~~~bash
# Example in staging/lab namespace.
kubectl -n prune-lab get deployments,services,configmaps
kubectl -n prune-lab get pods -o wide
kubectl -n prune-lab get events --sort-by=.lastTimestamp

# Re-check remaining managed resources.
kubectl -n prune-lab get configmaps \
  -l 'app.kubernetes.io/part-of=sample-api,training.example.com/owner=manifest'
~~~

Only approved objects should be gone; everything remaining in desired state must stay intact and healthy. Beyond `kubectl get`, check application endpoints, DNS, 5xx rates, scheduled jobs, controller error rates, and retained data. Verify GitOps sync health to catch **delete-then-recreate** loops.

If unexpected impact occurs, halt subsequent batches, preserve logs/audits, trigger recovery plans, and identify why the scope misfired. **Restoring YAML files is not always enough:** Secrets, PVCs/PVs, data volumes, resource IDs, external IPs, and cloud resources may require separate restoration steps.

## 12. Scenarios That Commonly Cause Accidental Deletion

| Scenario | Why Dangerous | Mitigation |
| --- | --- | --- |
| Switched `kubectl context` without checking | Same selector runs against the wrong cluster | Verify cluster/context and permissions before every cleanup |
| Selector is just `app=web` | Matches resources from other teams sharing that label | Narrow via inventory, namespace, GVK, and owner |
| Template bug renders empty output | Pruning treats entire app as stale | Block empty/anomalous renders; halt sync and review |
| Management label dropped in new manifest | Resource escapes selector or confuses inventory | Verify identities, labels, owners; plan handovers |
| Scanning all namespaces or cluster scope | Touches shared RBAC, CRDs, Namespaces, Services | Restrict strictly to approved scope and tight allowlists |
| Deleting PVC because YAML was removed | Destroys volumes and backend data | Check retention, backups, data owners, and restores |
| Removing a CRD manifest | Cascade-deletes every CR of that CRD | Separate CRD lifecycles with explicit approvals |
| Deleting a parent controller | Garbage collection wipes dependent objects | Check `ownerReferences`, propagation, and finalizers |
| Two GitOps apps manage the same object | One prunes while the other recreates immediately | Unify single owner and execute controlled handover |
| Relying on `kubectl diff` as deletion plan | May omit objects scheduled for pruning | Export live-vs-desired inventory and explicit `DELETE` list |
| Deleting old Service mid-cutover | Clients/DNS/Ingress still hitting old name fail | Verify consumers, traffic drains, and deprecation windows |
| Bulk deletion without recovery plan | Cannot restore resources or data cleanly | Back up, review, batch, and test restores beforehand |

## 13. Lab Exercise: Building a Cleanup Plan Before Enabling Prune

Use practice namespace `prune-lab` or a dedicated staging environment; **never run illustrative delete commands in production**. You can complete this exercise analytically without turning on automated pruning.

### Scenario Prompt

Desired state in the new commit includes:

- `ConfigMap/app-settings-current`.
- `Deployment/sample-api`.
- `Service/sample-api`.

Live in the cluster right now are also:

- `ConfigMap/app-settings-v0`, still carrying labels from the same manifest set.
- `Service/shared-metrics` created by the observability team, sharing one common label `app=sample-api`.
- `PVC/sample-api-data`, with an unverified owner.

### Steps

1. Record context, namespace, UTC timestamp, Git commit, overlay/values, management tool, and owner.
2. Render the desired set; list the exact identity of every declared object.
3. Query the live set within **a fixed scope**; record inventory owners and UIDs, then derive the candidate set.
4. Cross-check candidates against labels, GitOps/Helm ownership, `ownerReferences`, and live consumers.
5. Mark `app-settings-v0` as **pending verification**; exclude `shared-metrics` due to distinct owner; mark `sample-api-data` as **blocked from pruning** because it is a stateful PVC with an unverified owner.
6. Check whether any Pod, Deployment, or CronJob references `app-settings-v0`; obtain application owner confirmation.
7. Draft the exact dry-run command for the verified target and record expected output; peer-review the `DELETE` list.
8. Once evidence is complete, delete the old ConfigMap in the lab; monitor new Pods, application logs, and remaining objects.
9. Propose CI/pipeline guardrails before enabling automated pruning: selector/inventory scoping, allowlists, empty-render blocking, approvals for risky `DELETE`s, and alerts.
10. Submit a brief report listing "deleted," "retained," and "prohibited from deletion" with rationale and evidence.

### Evaluation Criteria

| Criterion | Requirement |
| --- | --- |
| Verified scope | Context, namespace, GVK, owner, and desired revision explicitly defined |
| `DELETE` list | Contains only objects backed by evidence and dependency checks |
| Stayed in scope | Did not delete `shared-metrics` or the unverified PVC |
| Preview | Explicit object dry-run command used, not `kubectl diff` alone |
| Post-delete check | Desired resources intact, app healthy, no re-creation of old object |
| Recovery | Knows how to recreate the ConfigMap and recovery limits for stateful kinds |
| Audit | Documented record and approval for every destructive action |

## 14. Self-Assessment Questions

1. Why can removing a `ConfigMap` from a manifest file and running ordinary `kubectl apply` leave that ConfigMap running in the cluster?
2. What is the difference between **live set**, **desired set**, **managed inventory**, and **stale candidate**?
3. Why is a label selector alone insufficient to prove an object belongs to the current pipeline?
4. Which scope dimensions must be verified before pruning? Why are object names alone insufficient for matching?
5. What happens if Kustomize or Helm renders an empty set due to a misconfiguration while GitOps auto-prune is enabled?
6. Why is deleting a PVC riskier than deleting an unused ConfigMap? How do reclaim policies and backups relate?
7. A resource managed by Argo CD Application A needs to move to B. Why shouldn't you immediately delete the manifest from A?
8. Does `kubectl diff` always serve as a complete deletion plan of objects to be pruned? What extra evidence is required?
9. When controllers use finalizers or `ownerReferences`, which objects can a deletion affect?
10. If GitOps recreates a resource right after you pruned it, how do you investigate ownership and desired state?

## 15. References and Operational Principles

- [Kubernetes: Declarative Management of Kubernetes Objects Using Configuration Files](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/) — declarative apply and pruning notes.
- [Kubernetes: kubectl apply](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_apply/) — version-specific flags, apply mechanics, and prune options.
- [Kubernetes: Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/) — rendering and applying manifests from overlays.
- [Kubernetes: Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/) — `ownerReferences` and garbage collection.
- [Kubernetes: Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/) — PVC/PV lifecycles and reclaim policies.
- [Argo CD: Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/) — auto sync, pruning, and limitations.
- [Flux: Kustomization](https://fluxcd.io/flux/components/kustomize/kustomizations/) — inventory tracking and garbage collection.
- [Helm: Chart Tips and Tricks](https://helm.sh/docs/howto/charts_tips_and_tricks/) — resource rules, lifecycles, and retention policies.

Exact behavior of `kubectl --prune`, ApplySet, Argo CD, Flux, and Helm varies across versions. When building real pipelines, verify documentation for **your exact deployed client and controller versions**, confirm RBAC scopes, and test in staging.

**Key takeaway:** A resource should be pruned only after proving **it belongs to the exact management unit, is absent from rendered desired state, is not needed for data or dependencies, and appears on a reviewed `DELETE` list**. Safe pruning is an inventory- and evidence-driven lifecycle decision—never bulk deletion of everything "missing from YAML."
