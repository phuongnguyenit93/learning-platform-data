# Managing CRD Lifecycles and Data Risks When Removing Extensions

Kubernetes enables extending its API using **CustomResourceDefinitions (CRDs)**. A platform team might install a database operator so users can declare objects like `DatabaseCluster`; the operator watches those objects and creates StatefulSets, Services, PVCs, Secrets, or even resources outside Kubernetes. Thus, the **desired state** principle extends from built-in resources to organization-specific resource types.

Yet this convenience carries a major hazard: **removing an extension is not as simple as deleting the Deployment running the operator**. Deleting a CRD also deletes **every custom resource (CR) belonging to that CRD**. Deleting a CR while the controller still runs can cause finalizers or reconciliation logic to wipe physical data, PVCs, databases, or cloud services. Conversely, deleting the controller before handling CRs with finalizers can leave resources stuck `Terminating`, and deleting a conversion webhook too early can prevent the API from reading or converting stored CRs.

This lesson belongs to the **Extending Kubernetes** chapter of module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Its goal is to master the full lifecycle **CRD → CR → controller/operator → workload/data**, the impacts of versioning/RBAC, and safe procedures for installing, upgrading, backing up, removing, and recovering extensions on a cluster.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish CRDs, custom resources, controllers/operators, admission webhooks, and conversion webhooks.
- Explain sources of desired state and where actual data resides when an operator manages workloads.
- Plan the full CRD lifecycle from installation, schema enforcement, version upgrades, and stored-data conversion to removal.
- Analyze the distinct impacts of **removing an operator**, **deleting a CR**, **deleting a CRD**, **deleting a namespace**, and **deleting dependent resources**.
- Identify risks from finalizers, owner references, garbage collection, PVC/PV reclaim policies, cloud resources, and unavailable webhooks.
- Design preflight checks, backups, retention verification, dry-runs, and tested restores prior to destructive operations.
- Diagnose CRDs stuck `Terminating`, unreconciled CRs, conversion failures, and lost custom resources after reinstalling a CRD.

## 2. How Do CRDs Extend the API?

In Kubernetes, a CRD declares a **new API resource type**. For instance, CRD `cacheclusters.platform.example.com` can add resource `CacheCluster` with API version `platform.example.com/v1alpha1`. Once the API Server accepts the CRD, users can create concrete CRs like `CacheCluster/shop-cache`.

Crucially: **CRDs and CRs only provide the API and state storage**—they do not create Pods or drive databases themselves. To realize the intent inside `spec`, a controller/operator or external system must read the CR and perform the work.

```mermaid
flowchart TD
    CRD["CRD: defines API type, schema, versions"] --> API["Kubernetes API Server / etcd"]
    USER["GitOps / kubectl: creates Custom Resource"] --> API
    API --> CR["CR: desired-state spec"]
    CR --> CTRL["Controller / Operator: watch + reconcile"]
    CTRL --> STS["StatefulSet / Deployment / Service"]
    CTRL --> PV["PVC / PV / volumes and data"]
    CTRL --> EXT["Off-cluster APIs: databases, buckets, DNS..."]
    CTRL -. "status, finalizers, Events" .-> CR
    WH["Admission / Conversion webhook"] -. "API validation, conversion" .-> API
```

### 2.1. Distinguishing the Components

| Component | Nature | Remember When Upgrading/Removing |
| --- | --- | --- |
| **CRD** | Cluster-scoped `apiextensions.k8s.io/v1` resource declaring `group`, `names`, `scope`, `versions`, and schema. | Deleting a CRD deletes every CR of that type; affects the entire cluster, including other namespaces. |
| **CR (custom resource)** | Concrete object like `CacheCluster/shop-cache`, with `spec` and often `status`. | Deleting a CR can trigger operator cleanup or garbage collection; data risk depends on controller logic. |
| **Controller/operator** | Program watching CRs, comparing desired vs. actual state, and reconciling. | Removing the controller leaves CRs and child resources behind, while stranding finalizers and healing operations without a handler. |
| **Admission webhook** | Validates, mutates, or rejects API calls when invoked. | Removing the Service/webhook out of order can block create/update/delete calls depending on `failurePolicy` and rules. |
| **Conversion webhook** | Translates objects between API versions of the same CRD. | If the webhook stops while stored data/versions need conversion, `get/list/watch` or update requests can fail. |
| **Finalizer** | Key in `metadata.finalizers` delaying deletion until the controller finishes cleanup. | If the controller is gone, CRs can get stuck deleting; stripping finalizers manually can orphan external resources or bypass data protection. |
| **Owner reference / Garbage collector** | Ownership link between Kubernetes objects to support dependent deletion. | Deleting an owner can delete dependents; evaluate policy and namespace/scope rules. |

### 2.2. Where Does Extension Data Live?

An extension can own several distinct layers of state:

| Data Layer | Example | Does Deleting & Reinstalling the CRD Recover It? |
| --- | --- | --- |
| **CRs stored in etcd** | `DatabaseCluster`, `BackupPolicy`, `spec/status` fields. | **No:** deleting the CRD deletes corresponding CRs; recreating the CRD does not bring them back. |
| **Kubernetes workloads** | Operator-created StatefulSets, Pods, Services, ConfigMaps, Secrets. | No universal guarantee; ownerReferences, finalizers, and operator logic govern impact. |
| **Data volumes** | PVCs/PVs, database files, logs, snapshots. | May be deleted by operator cleanup or reclaim policies; keeping the CRD does not guarantee protecting volume bytes. |
| **Off-Kubernetes resources** | Cloud databases, DNS zones, buckets, load balancers, SaaS accounts. | Not directly controlled by Kubernetes GC; the operator may call delete APIs or leave orphaned resources. |
| **Deployment config** | Helm values, CRD manifests, GitOps revisions, operator images/tags. | Must be preserved via Git/IaC/registries or separate backups. |
| **Recovery points & keys** | DB backups, CSI VolumeSnapshots, KMS keys, certificates. | Require an independent backup/recovery plan matching versions and security rules. |

Hence, "did you back up the CRD?" and "did you back up the database?" are **two separate questions**. Exporting CRD/CR YAML can reconstruct configuration yet holds no application bytes on PVCs or cloud databases. Conversely, a PVC snapshot does not recreate CRs, finalizers, RBAC, Secrets, or controller configuration.

## 3. CRD and CR Example: API Definition Only, No Operator Yet

Suppose we want to offer a `CacheCluster` API to application teams. This is an **educational example**, not a production operator, and should not be applied in production without a controller, data ownership plan, and matching RBAC.

### 3.1. Cluster-Scoped CRD Definition

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: cacheclusters.platform.example.com
spec:
  group: platform.example.com
  scope: Namespaced
  names:
    plural: cacheclusters
    singular: cachecluster
    kind: CacheCluster
    shortNames:
      - cc
  versions:
    - name: v1alpha1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required:
                - replicas
              properties:
                replicas:
                  type: integer
                  minimum: 1
                  maximum: 9
                storageSize:
                  type: string
                  description: "Capacity interpreted by controller, e.g. 10Gi"
            status:
              type: object
              properties:
                readyReplicas:
                  type: integer
                  minimum: 0
      subresources:
        status: {}
```

Key distinctions:

- A CRD's `metadata.name` must follow `<plural>.<group>`; the CRD is **cluster-scoped**, even when `scope: Namespaced` places individual CRs inside namespaces.
- `versions[].served` controls whether the API Server serves requests for that version; `storage` picks the **single target version used for persistence**. Multiple versions can be served, but only one version can be designated storage in the current configuration.
- `openAPIV3Schema` provides validation/defaulting/pruning per Kubernetes semantics. The schema describes data shape and **does not execute domain logic**.
- `subresources.status` lets the controller update `status` independently via the status subresource; permission for users to edit `spec` does not imply permission to alter status.
- `storageSize` in this example is an illustrative string; without a controller, no PVC is created and nothing checks capacity or backups.

### 3.2. Concrete Custom Resource

```yaml
apiVersion: platform.example.com/v1alpha1
kind: CacheCluster
metadata:
  name: shop-cache
  namespace: shop
spec:
  replicas: 3
  storageSize: 10Gi
```

Once the CRD is `Established`, the API Server can store the object above. Yet **without a controller supporting `CacheCluster`**, Kubernetes will not automatically create three Pods, a StatefulSet, or PVCs. `spec.replicas: 3` is simply desired state stored inside the CR.

A real operator might read the CR, create StatefulSets/PVCs, write status, and attach finalizers to clean up cloud resources or create backups. All of those actions depend entirely on the operator program and install policies, not default CRD behavior.

### 3.3. Commands to Read CRD and CR State

```bash
# Assumes resources are already installed in the cluster/lab
kubectl get crd cacheclusters.platform.example.com
kubectl describe crd cacheclusters.platform.example.com
kubectl get crd cacheclusters.platform.example.com -o yaml

# Use the full name to avoid ambiguity with other resources
kubectl get cacheclusters.platform.example.com -A
kubectl get cachecluster shop-cache -n shop -o yaml
kubectl api-resources --api-group=platform.example.com
```

If the CRD does not exist, CR read commands fail because the API Server does not recognize that kind. That does not prove whether a controller did or did not delete data in external storage. If the user lacks RBAC to read CRDs or CRs, commands may return `Forbidden`; distinguish that from `NotFound`.

## 4. Lifecycle of an Extension: Six Phases

A reliable extension requires lifecycle design from **before the first CR is created** until **after full removal**:

```mermaid
flowchart LR
    A["Design API + ownership"] --> B["Install CRD + controller/webhook"]
    B --> C["Create CRs, reconcile workloads"]
    C --> D["Upgrade schema / storage version"]
    D --> E["Back up, hand off ownership, stop writes"]
    E --> F["Remove controller/CR/CRD per retention policy"]
    F --> G["Verify data is retained or cleanly deleted"]
```

### Phase 1: Design Data and Ownership Contracts

Before deploying the CRD, determine:

1. **Scope:** are CRs namespace-scoped or cluster-scoped? Who can create/edit/delete?
2. **API contract:** what goes in `spec`, what does `status` report, how do schema validation and versioning work?
3. **Reconciliation contract:** which resources does the operator create, and which ownerReferences/finalizers does it set?
4. **Data contract:** does data live on PVCs, PVs, object storage, cloud DBs, or off-cluster logs?
5. **Deletion contract:** does deleting a CR keep volumes and backups? Does it delete cloud resources? Are orphan/adopt workflows supported?
6. **Recovery contract:** what must be backed up to recreate CRs and restore service; can users downgrade to an older operator version?

Never throw together a CRD "just to get an API defined" and let cleanup policy depend accidentally on how an operator happens to handle `delete`.

### Phase 2: Install CRD, Controller, and Webhooks by Dependency Order

On initial installation:

- Install/register the CRD and verify `Established` before creating CRs.
- Install the controller/operator, ServiceAccount, RBAC, and dependencies per release docs.
- If using validating/mutating/conversion webhooks, ensure Services, endpoints, TLS certificates/CA bundles, and matching rules are ready before webhooks must handle live traffic.
- Create CRs using a served version and verify reconciliation progresses to the desired real-world state.
- Set up monitoring and backups as soon as production CRs/data exist.

Actual installer/chart ordering can vary: some operators need webhooks running before updating a CRD, while CRDs must precede CRs. **Follow the product's dependency graph and runbook**, rather than forcing every extension into one rigid sequence.

### Phase 3: Operate and Monitor

A good controller continuously compares `spec` with actual state, writing `status.conditions`/`observedGeneration`, Events, and logs. However, not every operator exposes identical fields.

Monitor both sides:

- **Extension control plane:** CRD `Established`, CRs accepted by API, controller/leader healthy, webhooks/APIService working, RBAC permitting reconciliation.
- **Workload data plane:** Pods Ready, Service endpoints active, PVCs Bound/volumes attached, database replication/quorum, cloud resources, business requests, and current backups.

A CR showing `Ready=True` while cloud dependencies are broken still needs live verification. Conversely, temporary controller loss may let existing workloads keep serving while losing automatic drift repair.

### Phase 4: Upgrade CRD/Controller

Upgrades can modify:

- Schemas and validation/defaulting rules.
- CRD `spec.versions[]` (`served` and `storage` versions).
- Conversion strategies (None/Webhook), webhook Services, CAs, and compatibility.
- Stored `spec/status` data, controller semantics, and finalizers.
- Kubernetes version, CRD API, operator image, and Helm/OLM/GitOps dependencies.

Verify compatibility **against existing stored CRs**, not solely newly created CRs. Adding required fields or narrower enums can cause updates to legacy objects to fail; a new controller may interpret `spec` differently and touch live data.

### Phase 5: Prepare to Remove or Replace the Operator

Explicitly answer whether your goal is to:

- **Stop management while keeping CRs/data** to hand off to another operator;
- **Delete custom workloads while retaining data** for later recovery; or
- **Completely remove CRs, child resources, and data**, after retention periods/approvals expire.

These three goals differ in ordering and required permissions. Never treat `helm uninstall` as a universal answer without knowing every resource the chart installed.

### Phase 6: Remove, Verify, and Maintain Backups

Even after the CRD disappears from the API, check for orphaned PVs/PVCs, external databases/buckets, credentials, backups, DNS records, and billable cloud resources. "Nothing left in `kubectl get`" **is not proof that data was safely preserved or cleanly wiped per policy**.

## 5. The Highest-Severity Risk: Deleting a CRD Deletes Custom Resources

Under Kubernetes semantics, deleting a CRD deletes all custom objects of that CRD. Reinstalling the CRD afterward **does not restore the lost objects**. This impact is massive because CRDs are cluster-scoped and can serve CRs across dozens of namespaces.

Suppose `databaseclusters.db.example.com` is used by 20 namespaces. Deleting that CRD puts not just the namespace under maintenance at risk, but **every `DatabaseCluster` across the cluster** at risk of deletion from the Kubernetes API.

```text
Before deleting CRD:
  CRD databaseclusters.db.example.com
    |- team-a / DatabaseCluster orders
    |- team-b / DatabaseCluster billing
    |- team-c / DatabaseCluster reports

Delete CRD:
  API Server cleans up CRs for that CRD cluster-wide
  (actual off-Kubernetes data may be handled separately by controller/GC)

Reinstall CRD with same name:
  API definition returns, but old CRs do not reappear automatically
```

There is no single fixed outcome for PV/cloud data when deleting a CRD. It depends on CR cleanup ordering, finalizers, whether the controller is still running, owner references, and each operator's policy. **That exact uncertainty** is why you must inventory and verify retention before deleting anything.

### 5.1. Differences Among Four Operations

| Operation | CRD Remains? | CRs Remain? | What Can Happen to Workloads/Data? |
| --- | --- | --- | --- |
| Remove controller Deployment without touching CRD | Usually yes. | Usually yes. | Pods/volumes/cloud resources may keep running, yet lack reconciliation and finalizer handlers. |
| Delete a specific CR | Yes. | That CR enters deletion and disappears once cleanup finishes. | Operator may delete workloads, PVCs, backups, or cloud resources depending on policy. |
| Delete the CRD | **Gone.** | **All CRs of that type are deleted.** | Depends on GC/operator/finalizers; risks data loss or orphaned resources. |
| Delete a namespace holding namespaced CRs | Cluster-scoped CRD stays. | CRs in that namespace are cleaned up via namespace deletion. | Finalizers/webhooks/dependents can block deletion; PVCs and Secrets in the namespace are also at risk. |

Some installers/Helm charts leave CRDs behind on uninstall, whereas others manage CRDs like normal templates and delete them. **Never guess from the tool name**: inspect chart manifests, ownership policies, and version-specific uninstall guides.

### 5.2. Helm and GitOps Can Produce Unexpected Behavior

- With **Helm 3**, CRDs in a chart's `crds/` directory are normally installed during `install`, yet **are not automatically upgraded or deleted** like standard resources on upgrade/uninstall. CRDs placed under `templates/` or managed by another chart/app can follow different lifecycles.
- With **GitOps pruning**, removing a manifest from Git can prompt the GitOps controller to delete the managed resource. If that resource is a CRD, the blast radius hits every CR.
- With **OLM (Operator Lifecycle Manager)** or other lifecycle tools, uninstalling a Subscription/CSV/controller does not guarantee CRDs/CRs/data follow the same deletion policy. Consult the installer documentation.

Separate **CRD ownership**, **controller ownership**, and **CR/data ownership**. Permission to update a controller should not implicitly include permission to delete its CRD.

## 6. Finalizers and Garbage Collection: Safe Yet Easy to Wedge

Finalizers typically look like domain-namespaced keys, such as:

```yaml
metadata:
  finalizers:
    - cache.platform.example.com/finalizer
```

When the API Server receives a delete request for a CR carrying a finalizer, it sets `metadata.deletionTimestamp` and keeps the object in deleting state until the **responsible controller** finishes cleanup and removes the key. Cleanup can include halting writes, taking a final backup, closing connections, or deleting/retaining cloud services per policy.

### 6.1. What If You Delete the Controller First?

If the operator is removed while CRs still carry finalizers:

1. A user requests CR deletion.
2. The API Server marks the CR as deleting.
3. No controller remains to process the finalizer.
4. The CR gets stuck in `Terminating`; related namespace/CRD deletions can also stall.

This **does not mean** you should delete the finalizer immediately. The finalizer may be the last safeguard against data loss or cloud resource leaks. Before manually removing it, determine which cleanup steps ran, whether data must be kept, what external resources remain, and what backup/rollback options exist.

### 6.2. Deleting a CR Can Trigger Data Deletion

One database operator may treat deleting `DatabaseCluster` as a command to wipe both StatefulSets and PVCs; another keeps PVCs or takes a snapshot before deleting. For externally managed databases, the operator may invoke APIs to destroy the instance. Kubernetes enforces no universal retention semantics across CRDs.

If the operator creates StatefulSets, also inspect `persistentVolumeClaimRetentionPolicy` (if supported and configured), whether the controller deletes PVCs directly, and `PersistentVolume.spec.persistentVolumeReclaimPolicy` on backing PVs. Under `Delete`, deleting a PVC/PV can trigger backend volume deletion via the provisioner; under `Retain`, PVs/data may survive yet still require manual tracking, reattachment, and protection.

### 6.3. OwnerReferences and Garbage Collection Scope

The Kubernetes garbage collector can delete dependent objects based on `metadata.ownerReferences`. However, ownerReferences have scope rules; you cannot assume a namespaced CR can validly "own" a cluster-scoped resource in every scenario. Moreover, deleting with `Foreground`, `Background`, or `Orphan` propagation behaves differently, and finalizers/controllers still interact with it.

**Important:** `--cascade=orphan` or orphaning an object is not a universal data-protection shield. It may affect only Kubernetes garbage collection while the operator still executes its own cloud-resource cleanup logic. Always verify actual implementation behavior.

### 6.4. Inspecting Finalizers and Owners

```bash
# Adjust kind/name/namespace for your cluster
kubectl get cachecluster shop-cache -n shop -o yaml
kubectl describe cachecluster shop-cache -n shop

# Underlying objects the operator might manage
kubectl get statefulset,deployments,services,pvc -n shop
kubectl get pv
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Read `metadata.finalizers`, `deletionTimestamp`, `ownerReferences`, label selectors, and Events. Follow PVCs to PVs to inspect reclaim policies and StorageClasses; check controller logs to see how far cleanup progressed. Never remove finalizers or delete PVCs in production without evidence.

## 7. Upgrading CRD Versions: Served, Storage, and Stored Data

A CRD can declare multiple API versions, such as `v1alpha1` and `v1beta1`. These are two representations of **the same custom resource type**, not two independent datasets.

### 7.1. `served` vs. `storage`

| Field | Meaning |
| --- | --- |
| `spec.versions[].served: true` | API Server accepts read/write requests at this version. |
| `spec.versions[].storage: true` | Target version the API Server uses to persist new/updated objects; exactly one version must be marked storage in spec. |
| `status.storedVersions[]` | Versions that may still exist in persisted storage data. |
| `spec.conversion.strategy` | How CRs convert across versions; `None` or `Webhook`. |

Example serving two versions, with the newer version selected for storage:

```yaml
spec:
  versions:
    - name: v1alpha1
      served: true
      storage: false
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                replicas:
                  type: integer
    - name: v1beta1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                replicas:
                  type: integer
```

This is an **illustrative snippet**, not a complete CRD for `kubectl apply`. Switching `storage` to the new version **does not immediately rewrite all legacy objects**. Objects may remain stored in the old representation until updated or migrated. Therefore, never look solely at `storage: true` and immediately remove the old version from the CRD.

### 7.2. Conversion Webhooks and the Reverse-Dependency Trap

When the new version's schema differs from the old version, the operator may use a conversion webhook for accurate translation. The API Server may invoke that webhook whenever a client requests a served version differing from how an object is stored.

If you delete the Deployment/Service/Secret backing the webhook **before** migrating objects and updating the CRD, requests needing conversion can fail. This complicates teardown: the operator may simultaneously own the data and serve as the mechanism required to **read legacy data**.

When choosing `conversion.strategy: None`, the API Server does not understand semantic transformations between schemas; never use `None` when field names, structures, or meanings change without a verified migration plan.

### 7.3. Migrating Storage Versions in Order

Conceptual roadmap when upgrading `v1alpha1 → v1beta1`:

1. **Inventory:** confirm the CRD, CR counts across all namespaces, currently served/stored versions, and related data.
2. **Back up:** save CRD/CR manifests, controller config/versions, dependent data, and a tested restore.
3. **Prepare new version:** schemas, conversion webhook, RBAC, controller image, and compatibility with both old and new objects.
4. **Serve concurrently:** during transition, keep the old version served while clients still use it; switch storage only once controllers/webhooks can handle it.
5. **Perform real migration:** use Kubernetes/operator-supported storage migration workflows to **rewrite legacy objects into the new storage version** with verification; never assume `kubectl get -o yaml` migrated anything, as it only displays the API-converted view.
6. **Verify stored versions:** confirm old objects are migrated, clients/webhooks no longer need the old version, and `status.storedVersions` updates through proper workflows.
7. **Sunset old served version:** only after sufficient evidence and upgrading legacy clients; monitor requests, logs, and rollback readiness.

Avoid editing `status.storedVersions` directly just to "tidy up status" before rewriting objects. Dropping an old version from schema/served while unmigrated data remains risks making stored objects unreadable or unconvertible.

### 7.4. Schema Changes That Can Break Compatibility

| Change | Risk | Verification |
| --- | --- | --- |
| Adding a `required` field | Existing objects missing the field fail updates. | Inventory existing CRs, test defaulting/migration, server-side validation. |
| Narrowing value ranges (enum/min/max) | Existing data no longer conforms to new schema. | Dry-run on copies, prepare data transformations. |
| Renaming fields/changing semantics | More than syntax; controller may misinterpret desired state. | Test conversion logic against both old and new objects. |
| Switching `storage` version | Legacy objects may stay persisted in old version. | Migration and `status.storedVersions`. |
| Setting `served: false` on old version | Legacy clients/GitOps/operators calling that version fail. | Audit API usage, upgrade clients first. |
| Deleting webhook/CA/Service too early | Conversion/admission requests fail. | Check health endpoints, certs, logs, dependencies before removal. |
| Changing scope or resource name | Not a safe "rename"; may require major API/data migration. | Design app-level migration, backups, and cutover plan. |

## 8. RBAC and Security When Extending Kubernetes

A CRD is a **cluster-scoped API registration**. Permission to create CRDs carries broad impact. Specific CRs can hold internal endpoints, policies, or sensitive configs in `spec/status`; some operators also manage Secrets, IAM roles, and cloud resources.

Principles:

- Restrict **create/update/delete CRD** rights to minimal admin identities; separate them from app-team CR editing permissions.
- For namespaced CRs, constrain access with Role/RoleBinding whenever possible; for cluster-scoped CRs, use ClusterRoles carefully.
- Grant controllers only the permissions needed to watch CRs and reconcile specific resources, namespaces, Secrets, PVCs, or external APIs.
- Audit CRD/CR deletions and schema updates; record actor, timestamp, revision, and approval/plan.
- Use admission/policy controls to block unapproved production CRD deletions, while ensuring webhooks remain available even as supporting components upgrade.
- Protect CR backups/exports since they may hold system names, tokens/endpoints, or sensitive data; never paste them casually into tickets or public repos.

For example, an account holding `delete customresourcedefinitions` can wipe an API across **every namespace**. Such power should never be handed automatically to an app deployment pipeline that only updates a `CacheCluster` CR.

## 9. Mandatory Preflight Before Removing an Extension

Before any destructive change, inspect in order: **scope → resources → data → dependencies → recoverability**.

### 9.1. Inventory All Active CRDs and CRs

```bash
# Example for platform.example.com API
kubectl get crd cacheclusters.platform.example.com -o yaml
kubectl get cacheclusters.platform.example.com -A -o wide
kubectl api-resources --api-group=platform.example.com

# Inspect resources the operator might have created
kubectl get deployments,statefulsets,daemonsets,services,pvc -A
kubectl get pv

# Inspect related webhooks/API extensions
kubectl get validatingwebhookconfigurations
kubectl get mutatingwebhookconfigurations
kubectl get apiservices
```

Do not rely solely on `kubectl get all`: it **omits** many kinds, notably CRDs/CRs, PVCs, Secrets, RBAC, webhooks, and extensions. If an operator installs multiple CRDs, inventory **every CRD** across every namespace.

When a CRD has `scope: Cluster`, CRs do not live inside namespaces; `-A` adds no extra namespace scoping. Read `spec.scope` to craft accurate commands and backups.

### 9.2. Inspect Metadata and Policies on Live Data

For every CR:

- `metadata.finalizers`, `deletionTimestamp`, and `ownerReferences`;
- `spec` and `status.conditions`, including `observedGeneration` if supported;
- child Deployments/StatefulSets/Services/Secrets/PVCs, labels, and ownerReferences;
- `PersistentVolume.spec.persistentVolumeReclaimPolicy`, StorageClass, snapshots, and backup status;
- operator-managed external resources, along with retain/delete policies and billing;
- sensitive data/credentials needed to restore or adopt into a new controller.

Example:

```bash
kubectl get cachecluster shop-cache -n shop -o yaml
kubectl get statefulset,pvc,services -n shop -o wide
kubectl get pv -o wide
kubectl get volumesnapshot -A
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

`VolumeSnapshot` works only if the cluster has the matching CRDs and CSI snapshot controller installed. If the API lacks that resource, the command errors; inspect the actual backup system rather than assuming no backups exist.

### 9.3. Analyze Removal Dependencies

```mermaid
flowchart TD
    CR["CRs still stored"] --> FIN["Any finalizers?"]
    FIN --> CTRL["Controller must remain able to clean up"]
    CR --> CONV["Need conversion webhook to read/migrate?"]
    CONV --> WH["Webhook + Service + TLS must stay up"]
    CR --> OBJ["Any PVCs/PVs/cloud databases/buckets?"]
    OBJ --> BACK["Backups, retention, restore/adopt plan"]
    BACK --> DEC{"Retain data or delete data?"}
    DEC -->|"Retain"| RET["Orphan/Retain/migrate per runbook"]
    DEC -->|"Approved deletion"| CLEAN["Cleanup + audit + verify"]
```

Ask "can we remove the controller yet?" **after** verifying finalizers, conversion, and retention. Until retention requirements are proven, default to **halting destructive actions**.

## 10. Extension Removal Runbooks for Two Goals

No single `kubectl delete` command is universally safe across all operators. Below is a **decision framework**; exact steps must follow the extension's documentation and organizational policy.

### Path A: Remove Controller While Retaining CRs and Data for Handoff

Goal: replace an old operator with a new version/vendor **without deleting data**.

1. **Freeze changes:** announce maintenance, pause unintended GitOps pruning, halt automation that could delete or recreate CRDs.
2. **Inventory and back up:** save CRD schemas, all CRs, controller config, needed Secrets/PKI; back up PVCs/DBs/external resources using proper tools and test restore.
3. **Clarify ownership model:** can the new operator adopt child resources? Is it compatible with CRD schemas, finalizers, ownerReferences, and API versions?
4. **Resolve version migration:** if the old operator's conversion webhook is needed to read CRs, keep it running until objects are migrated and verified.
5. **Hand over reconciliation cleanly:** never run **two controllers concurrently** managing the same resources without clear leader/ownership controls; avoid them endlessly fighting over edits.
6. **Remove the old controller only after** the new operator or replacement workflow has assumed ownership in a supported manner. Do not delete CRDs/CRs if API state must be kept.
7. **Verify end-to-end:** all CRs remain intact, the new controller converges, Pods/Services/EndpointSlices and data operate cleanly, backups continue, and external resources were not duplicated.

If no vendor-supported handoff exists, plan a dedicated downtime/restore migration; never manually hack ownerReferences/finalizers to "adopt" StatefulSets/PVCs without verifying impact.

### Path B: Complete Removal, Accepting Policy-Approved Data Deletion

Goal: decommission the service, remove CRs/workloads/external resources, and verify data was handled per retention policy.

1. **Approve deletion scope:** namespaces, every CR of the CRD, data owners, and retention/compliance windows. For cluster-scoped CRDs, removal can impact the whole organization.
2. **Take and verify final backups:** PVC snapshots **are insufficient** if transaction-consistent DB backups are needed; secure external backups, metadata, and Secrets/KMS per runbook.
3. **Stop writes/traffic:** drain applications in a controlled manner; avoid CR updates during cleanup.
4. **Keep controller, webhooks, and finalizer handlers running:** monitor logs/health; delete only approved CRs.
5. **Wait for cleanup completion:** confirm CRs disappear, finalizers clear, and StatefulSets/PVCs/PVs/external resources match policy; do not watch only Pod `Terminating`.
6. **Verify no protected CRs remain on the CRD:** only then consider deleting the CRD and controller/webhook components per installer docs.
7. **Post-removal verification:** no reconciles recreating resources, no accidental deletion or unplanned orphaning of backups/cloud assets, and audits/billing reconciled.

Specific operators may specify different removal orders, such as switching retention mode or unbinding before deleting CRs. **Always prioritize the operator's deletion contract**; this framework does not authorize deleting unapproved data.

### 10.1. Why Must You Never Delete the CRD First?

Deleting the CRD before inventory/backup destroys the CR objects needed to:

- Know how many databases/clusters/backups exist.
- Read `spec`, retention policies, and external resource identities.
- Let the operator process finalizers and complete cleanup in an observable order.
- Migrate to a new API version or operator.
- Restore objects from verified backups.

Furthermore, deleting a CRD while a conversion webhook is broken or CRs are terminating creates operational headaches rather than a reliable shortcut.

## 11. Backing Up and Restoring CRDs: What Must Be Saved?

### 11.1. Definitions and Objects Are Only the Beginning

A complete extension backup covers at least:

| Category | Contents | Recovery Purpose |
| --- | --- | --- |
| CRD schema | `group/names/scope/versions/schema/subresources/conversion` and source manifests. | Recreate API with compatible data types. |
| CR objects | Essential `metadata`, `spec`, versioning fields, and data relations; `status` for forensics if needed. | Reconstruct desired state. |
| Operator/controller | Image digest, Helm chart/version/values, config, RBAC, leader election settings. | Reconcile with matching semantics/version. |
| Webhooks + CA/TLS | Service, certs, CA bundle, conversion/admission configs, and endpoints. | Read legacy objects, convert, and validate on restore. |
| Workload/Kubernetes metadata | StatefulSets, PVCs/PVs, Secrets/ConfigMaps, Services, RBAC, NetworkPolicies. | Restore apps and dependency wiring. |
| Application data | Database backups, WAL/PITR, PVC backups/snapshots, object stores, queues. | Recover real data, not just YAML. |
| External resources | Cloud IDs, KMS keys, DNS, IAM, credentials, backup locations. | Restore/adopt off-cluster assets. |
| Runbook/audit | Version compatibility, restore sequence, checksums, and drill results. | Bring service back within RPO/RTO. |

**Never** copy an unverified YAML dump and declare backups done. CR exports via `kubectl get -o yaml` include server-generated metadata such as `resourceVersion`, `uid`, `managedFields`, and `status`; these fields **should not be blindly re-applied** into a new cluster. Use backup/migration tools that understand Kubernetes metadata and protect sensitive data.

### 11.2. Export Commands for Inventory, Not Full Production Backups

```bash
# Example: run in an authorized environment and store output securely
kubectl get crd cacheclusters.platform.example.com -o yaml
kubectl get cacheclusters.platform.example.com -A -o yaml

# Other resource sets requiring separate inventory/backup
kubectl get pv -o yaml
kubectl get statefulsets,pvc -A -o yaml
```

These commands only write to stdout; production backup systems must encrypt outputs, restrict access, enforce retention, and prove restorability. CRDs/CRs can contain sensitive configuration fields, so avoid pasting them into public tickets. Deleting a CRD and re-applying exports also risks losing runtime metadata, CR UIDs/ownerReferences, and off-cluster state alignment.

### 11.3. Can an Etcd Snapshot Save CRDs and CRs?

An etcd snapshot **can** contain CRD and CR API objects persisted in etcd at snapshot time, yet restoring etcd is a major control-plane operation with strict topology, version, quorum, and PKI requirements. It does not restore standard PVC bytes or external cloud resources; never treat etcd restore as a routine rollback for a single deleted CRD.

To recover CRDs/CRs alone, prefer supported application-level backup/restore mechanisms ordered CRD → webhooks/controller → CRs, while verifying external data. Account for the risk of **the operator creating duplicate resources** if CRs are re-applied while old cloud databases still exist.

### 11.4. Test Restore Before Removal

A rehearsal should prove:

1. The test cluster has compatible Kubernetes/CRD/controller versions and working networking/storage.
2. Schemas and required versions are restored prior to CRs.
3. Conversion webhooks and admission do not reject reading/applying legacy objects.
4. The new/matching controller processes CRs without duplicating external resources or wiping live instances.
5. Data volumes/databases restore from consistent backups alongside Secrets/credentials/KMS.
6. Services, EndpointSlices, Ingress/Gateway, and DNS are verified for the test environment—never leaking traffic, emails, or payments to production.
7. Measured recovery time and data loss satisfy RTO/RPO.

## 12. Diagnosing Common Lifecycle Failures

### 12.1. CRD Exists Yet CRs Do Not Reconcile

**Symptom:** `kubectl get crd` shows `Established=True`, CR creation succeeds, yet no StatefulSet/PVC appears.

**Hypotheses:** No controller installed, controller crashing, not watching the CR's namespace/version, RBAC `Forbidden`, broken leader election, schema/fields misunderstood by controller, or external API unreachable.

**Investigation:** Check operator Deployment/Pod logs, ServiceAccount/RBAC, CR conditions/Events, namespace watch flags, and API connectivity. Remember CRDs themselves **do not** reconcile.

### 12.2. CR Stuck `Terminating` After Uninstalling Operator

**Symptom:** CR has `deletionTimestamp` and `finalizers`, while the controller Pod has been removed.

**Hypotheses:** No process left with authority to clear finalizers, broken webhooks, or blocked external cleanup.

**Investigation:** Identify who owns the finalizer, inspect backups, PVCs/PVs, cloud IDs, and cleanup logs prior to uninstall. If possible, restore a compatible operator version to process the finalizer. If manual cleanup is unavoidable, get approval and prove equivalent cleanup/acceptance first. Never strip finalizers blindly.

### 12.3. `get/list` CR Fails with Conversion Webhook Errors

**Symptom:** API Server reports conversion failed or cannot reach webhook; CRD still exists.

**Hypotheses:** Webhook Service/Pod deleted, broken TLS/CA bundle, NetworkPolicy blocking, conversion code rejects old version, or storage still holds legacy-version objects.

**Investigation:** Inspect the CRD's `spec.conversion` and `status.storedVersions`, Service/endpoints/certs/webhook logs, and migration status. Restore a compatible webhook or run formal storage migration before retiring served versions. Never assume flipping `conversion.strategy` to `None` preserves data meaning.

### 12.4. After Reinstalling CRD, All Old CRs Disappeared

**Symptom:** CRD recreated with the same name; `kubectl get <kind> -A` returns empty.

**Cause:** Previous CRD deletion deleted the CRs; reinstalling the definition restores only the API, not instances.

**Resolution:** Pause controllers that might unexpectedly recreate or wipe resources; reconcile CR/metadata backups against remaining cloud/PV data, verify versions/webhooks, and restore via supported adopt/migration procedures. Never mass-create fresh CRs before knowing whether external resources still exist.

### 12.5. PVCs Vanished or PVs Are in `Released` State

**Symptom:** After deleting a CR, StatefulSets/PVCs were cleaned up too; PVs vanished or show `Released`.

**Hypotheses:** Controller cleanup deleted PVCs, owner-reference garbage collection, StatefulSet retentionPolicy, or PV reclaimPolicy triggered backend deletion/retention.

**Investigation:** Inspect Events/ownerReferences, reclaimPolicy, CSI provisioner logs, and snapshot/backup inventory. If reclaimPolicy was `Delete`, backend storage may already be wiped; never create a new PVC with the same name assuming old data remains.

### 12.6. GitOps Recreates CRs or Deletes Resources After Removal

**Symptom:** An operator manually deletes objects, and minutes later CRD/CRs reappear—or a Git edit triggers unexpected CR pruning.

**Hypotheses:** One or more GitOps/Helm/operator controllers still own the resources with sync/reconcile active.

**Investigation:** Identify the source of truth, controller ownership/annotations, prune policies, and sync order. Apply changes in the management source with approved maintenance/retention guards; never run `kubectl delete` alone expecting the cluster to stay changed.

### 12.7. Namespace Stuck `Terminating`

**Symptom:** Namespace deletion stalls, leaving CR finalizers or API discovery failures from broken extensions/webhooks.

**Hypotheses:** Remaining CRs, missing finalizer handler, unhealthy CRD/APIService/conversion webhook, Events, or permission errors.

**Investigation:** Inspect remaining CRs, finalizer owners, CRD/APIService/conversion health, Events, and permissions. Never force-strip namespace finalizers before cataloging every object inside: doing so can orphan resources and lose track of live data.

## 13. Decision Scenarios

### Scenario A: Removing an Operator to Switch Vendors While Keeping PVCs

A `DatabaseCluster` operator manages three StatefulSets and PVCs holding production data. The new chart uses a different CRD model. A team plans to run `helm uninstall old-db-operator` and delete the old CRD "to keep things clean".

**Analysis:** Removing the operator strands finalizers without a handler; deleting the CRD deletes CRs and can trigger/alter cleanup chains. Whether PVCs/PVs survive depends on operator and storage policies. Inventory, consistent DB backups, retention verification, conversion/storage versions, and adoption feasibility are required first.

**Approach:** Follow vendor-supported migration runbooks or restore into a new cluster/instance; decommission the old API only after target data and workloads are verified. Never treat `Retain` at one layer as proof all layers retain data.

### Scenario B: CR Has Finalizer Yet Controller Was Deleted

A `CacheCluster` is stuck `Terminating` due to finalizer `cache.platform.example.com/finalizer`. The team proposes patching out the finalizer directly via the API.

**Analysis:** The finalizer may guard taking a snapshot, deleting a bucket, or releasing IPs/credentials. Stripping the key skips cleanup.

**Approach:** Trace the owning controller, logs, and external resources; verify backups/retention. Redeploy the matching controller version to finish cleanly if possible; resort to manual cleanup only after clarifying and approving data/security impacts.

### Scenario C: Upgrading `v1alpha1 → v1beta1`, Conversion Webhook Goes Down

The upgraded CRD serves `v1beta1`; `status.storedVersions` still contains `v1alpha1`. Operations deleted the previous release's webhook Service, and `kubectl get` calls begin failing.

**Analysis:** Setting `storage=true` does not auto-migrate old objects. As long as conversion from `v1alpha1` is needed, the webhook must remain served until data is migrated and legacy access is retired compatibly.

**Approach:** Restore the conversion path, migrate and verify persisted objects, then update stored versions and retire the old path per instructions. Never edit `status.storedVersions` manually to mask the mismatch.

### Scenario D: CRD Deleted and Reinstalled While Cloud Database Still Exists

The `ManagedDatabase` CRD was deleted; a cloud database remains running and incurring charges. The team restores CRs from backup, yet the new controller tries to provision another database.

**Analysis:** New CR names/UIDs may mismatch the resource identifiers the prior operator tracked. Risks include **duplicate data sources**, DNS/Secret drift, high costs, or writing to the wrong database.

**Approach:** Reconcile external IDs, ownership/credentials, adoption/import workflows, networking, and live data before letting the controller reconcile. Without a supported adopt flow, recover via a dedicated path instead of faking ownerReferences.

### Scenario E: Extension Unused in One Namespace While Shared Across Cluster

One team wants to delete a CRD because their namespace has zero CRs left. Inventory `-A` shows other namespaces still rely on the same resource type.

**Analysis:** CRDs are cluster-scoped APIs; deleting the CRD destroys every CR regardless of namespace. That exceeds one team's data ownership boundary.

**Approach:** Clean up only that namespace's CRs after verifying the deletion contract; keep the CRD for remaining tenants. Cluster-wide CRD changes require cluster-level approval.

## 14. Self-Assessment Exercises

### Exercise A: Predicting Deletion Impact

A cluster has CRD `databaseclusters.db.example.com` and 10 CRs across four namespaces. The operator is running, and each CR spawns a StatefulSet/PVC. Someone wants to delete the CRD to clean up "unused API parts".

**Question:** Which CRs are affected? Is PVC data guaranteed to survive? What must be checked first?

**Model answer:** Every CR of that CRD across the entire cluster is deleted, not only those in the actor's namespace. PVCs/PVs and cloud data have no universal outcome; inspect finalizers/ownerReferences, StatefulSet/PVC retention, PV reclaimPolicy, operator cleanup contracts, and backups. Cluster-level and data-owner approvals are mandatory before deleting.

### Exercise B: Teardown Ordering

A CR has a finalizer, its managing controller was scaled to 0, and the controller's conversion webhook is still referenced by the CRD. An operator plans to delete the webhook Service next, then delete the CRD.

**Question:** What are the two biggest risks? Propose a safer sequence.

**Model answer:** Finalizers cannot complete because the controller is stopped; conversion requests will fail once the webhook vanishes. First verify backups/retention, restore compatible controller/webhook replicas, migrate stored data if needed, delete CRs/process finalizers per deletion contract, and remove the CRD only after all prerequisites are met.

### Exercise C: Has the Storage Version Actually Migrated?

A CRD has `v1alpha1: served=true, storage=false` and `v1beta1: served=true, storage=true`. `status.storedVersions` still lists both. An engineer claims "because `kubectl get -o yaml` displays `apiVersion: .../v1beta1`, we can remove v1alpha1 right now."

**Question/Guidance:** That cannot be inferred from the API response: the API Server can convert legacy stored objects on the fly to present the newly served version. A verified storage version migration and proper `storedVersions` cleanup must precede dropping old version support.

### Exercise D: Designing Retention for an Operator

A custom `AnalyticsCluster` resource manages databases holding 90 days of data; policy requires keeping data for 30 days after operator removal and supporting restoration into another cluster.

**Prompt:** Propose the information and verification checks needed before uninstalling.

**Model answer:** Application-consistent database backups and restore tests; snapshots/backups isolated from the cluster failure domain; inventory of CRDs/CRs and schemas/versions; PVC/PV reclaim policies; off-cluster resources/KMS/Secrets; backup locations and access; controller/finalizer cleanup contracts; documented restore workflow on a new cluster with data verification and RTO/RPO checks. Never rely solely on Helm release history.

### Exercise E: RBAC Permissions

A `payments` team pipeline only needs to update `spec.replicas` on one CR in namespace `payments`, yet holds cluster-wide `delete customresourcedefinitions`.

**Question:** What is the risk and how should permissions be narrowed?

**Model answer:** The pipeline can delete a shared CRD and wipe CRs across many namespaces. Grant a Role/RoleBinding scoped strictly to the needed CR resource and namespace, removing cluster-wide CRD rights; separate approvals and auditing for CRD changes.

## 15. Field Checklist: Is It Safe to "Remove the Extension"?

- [ ] Installer/owner identified: Helm, GitOps, OLM, custom operator, or managed platform.
- [ ] All CRDs and CRs inventoried by namespace/scope, never relying only on `kubectl get all`.
- [ ] Distinguished deleting CR, CRD, controller, webhook, and namespace; blast radius understood.
- [ ] All finalizers, ownerReferences, child workloads, PVCs/PVs, and external resources mapped.
- [ ] Retention/deletion semantics checked for operator, StatefulSet/PVC/PV, and storage backend.
- [ ] Independent backups exist for CRD/CR + controller config/version + Secrets/PKI and **actual data**.
- [ ] Evidence of data and CR restore tested in a compatible environment with required permissions/keys.
- [ ] `spec.versions[].served/storage`, `status.storedVersions`, conversion webhooks, and migration needs checked.
- [ ] Confirmed admission/conversion webhooks remain operational while CRs are still read/deleted.
- [ ] Goal explicitly chosen: data-preserving handoff vs. approved full removal.
- [ ] Ensured GitOps/Helm/operators will not unexpectedly recreate or prune resources.
- [ ] No manual finalizer stripping without verifying cleanup and accepting consequences.
- [ ] Post-change verification of Ready Pods, Services/EndpointSlices, PVCs/PVs, cloud IDs, backups, logs, and billing.
- [ ] Audit trail, versions, backup timestamps, rollback/restore plans, and functional test outcomes recorded.

**Remember:** CRDs define **API types**; CRs hold **desired state**; controllers/operators turn that state into real workloads and data. **Deleting a CRD deletes its CRs**, while deleting CRs/controllers can trigger or wedge cleanup chains touching PVCs, PVs, finalizers, and cloud assets. Always verify *who owns which resources, what data must survive, which versions remain stored, and how recovery works* before removing any Kubernetes extension.
