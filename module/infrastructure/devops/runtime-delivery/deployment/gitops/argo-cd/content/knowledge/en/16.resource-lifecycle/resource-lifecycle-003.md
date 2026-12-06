# Separating installationID When Multiple Argo CD Instances Manage a Cluster

A Kubernetes cluster can receive applications from multiple Argo CD instances: a platform instance, a product team's instance, or a new instance being prepared for migration. These systems may use identical Application names. Seeing only the name `catalog`, an operator cannot immediately tell which side owns that Application.

`installationID` adds the Argo CD installation's identity into annotation-based resource tracking. This configuration helps distinguish management relationships when multiple instances look at the same cluster. It must accompany clear resource boundaries and a handover plan whenever ownership changes.

This lesson belongs to the **Resource Lifecycle** chapter of the **DEVOPS_ARGO_CD** module. The goal is to establish a stable identity per instance, read evidence on resources, and handle changes while keeping Git as the source of desired state.

## 1. Two Types of Name Collisions to Distinguish

Suppose there are two independent instances:

| Component | Platform Instance | Product Instance |
|---|---|---|
| Control plane namespace | argocd-platform | argocd-product |
| Planned installationID | platform-main | product-main |
| Application name | catalog | catalog |
| Target namespace | platform-catalog | product-catalog |
| Application ConfigMap | app-settings | app-settings |

The two ConfigMaps have the same name but reside in different namespaces. They are two separate objects; each instance can manage its own object.

Another scenario:

```text
Platform instance → Service / catalog-prod / api
Product instance  → Service / catalog-prod / api
```

If both sources declare the same Service in the same cluster and namespace, they target the same object. Setting two different installationIDs does not create two independent Services.

Kubernetes identifies an object by resource type, namespace when namespaced, and name; UID distinguishes lifetimes of the object. Installation ID does not participate in that API identity. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

### First Question When Designing

Write down the resource identity each source intends to manage:

```text
cluster + API group + kind + namespace + name
```

For cluster-scoped resources, do not use namespaces to create a false sense of separation. Two declarations of the same CRD still collide in identity even if the Applications reside in two different control plane namespaces.

## 2. Where Does installationID Live in Resource Tracking?

With annotation-based tracking, an object applied by Argo CD may carry metadata like this:

```yaml
metadata:
  name: app-settings
  namespace: product-catalog
  annotations:
    argocd.argoproj.io/installation-id: product-main
    argocd.argoproj.io/tracking-id: catalog:/ConfigMap:product-catalog/app-settings
```

Read the two annotations against two questions:

| Metadata | Question Supported |
|---|---|
| installation-id | Which Argo CD installation does this tracking relationship belong to? |
| tracking-id | What are the linked Application and resource identity? |

`installationID` is configured in the Argo CD ConfigMap; the annotation on the resource is the output of tracking. Documentation describes this approach so multiple instances can use identical Application names. [Resource Tracking — Installation ID](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/#installation-id).

Do not manually prepend the installationID to the `tracking-id` string. Also do not add `spec.installationID` to individual Applications: that is not the configuration location used in this lesson.

### Metadata Aids Identification, Not the Entire Ownership Record

An existing annotation must be cross-checked against instance configuration, Application, desired manifest, and other writers. If someone recently patched metadata or restored an old object, the annotation does not narrate that history on its own.

When investigating a resource, record both the observation timestamp and UID. If an object was deleted and recreated with the same name, a metadata snapshot from yesterday may refer to a different object.

## 3. Choosing a Tracking Method Compatible with the Goal

The configuration must be read together:

```yaml
data:
  application.resourceTrackingMethod: annotation
  installationID: product-main
```

Options:

| Tracking Method | How It Applies in This Design |
|---|---|
| annotation | Uses annotation as the tracking basis; straightforward choice for the lab |
| annotation+label | Still tracks via annotation; supplemental label serves other tools |
| label | Do not assume adding installationID creates the same separation as the two modes above |

Current source code reads `installation-id` in the annotation tracking branch. The `label` branch reads the application name from a label; that branch's write path also does not pass through the annotation `installation-id` attachment logic. That is why checking the actual mode is necessary rather than just looking for an `installationID` line in the ConfigMap. [Resource tracking implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/util/argo/resource_tracking.go).

Read the documentation/source matching the installed version when making changes. Do not assume a new version's default is the configuration of an environment upgraded across multiple releases.

### If Tools Still Use app.kubernetes.io/instance

Before switching modes, find dashboards, policies, scripts, or selectors reading that label. With `annotation+label`, the label retains a compatibility role, while the annotation is the tracking basis.

Distinguish an inventory filtering convention from an active operational selector. Changing a label value that a Service or controller depends on can affect application behavior; the tracking plan must account for those consumers.

## 4. Naming IDs for a Logical Installation

Treat the ID as a durable identifier for an Argo CD installation with clear operational responsibility.

Example internal registry:

| installationID | Control Plane | Primary Scope | Operational Owner |
|---|---|---|---|
| platform-main | argocd-platform | Shared infrastructure | Platform |
| product-main | argocd-product | Product namespaces | Product team |
| delivery-lab-a | argocd-lab-a | Lab exercise A | Training |
| delivery-lab-b | argocd-lab-b | Lab exercise B | Training |

Pick readable, stable strings that do not collide across instances with overlapping cluster scopes. A single convention across the fleet is usually easier to inventory than many local conventions.

Do not use values that change per deployment such as Pod UID, ReplicaSet name, build number, or startup timestamp. Those cause tracking relationships to change even when management responsibility has not.

### One Instance Managing Multiple Clusters

The ID belongs to the Argo CD installation. You do not need a new ID for every Application or every cluster managed by that installation. Resource records must still note the cluster to distinguish same-named resources in two places.

### HA Replicas Are Not Independent Instances

Multiple replicas or shards in an HA setup serving the same logical installation should not be given per-Pod installationIDs. They must share the same understanding of that installation's identity.

HA design has its own controller, distribution, and component structure; do not use IDs to replace HA mechanisms. [Argo CD High Availability](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/).

## 5. Configuring at the Exact Source Owning argocd-cm

Example configuration snippet for the platform instance:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd-platform
  labels:
    app.kubernetes.io/part-of: argocd
data:
  application.resourceTrackingMethod: annotation
  installationID: platform-main
```

The product instance has a corresponding configuration:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd-product
  labels:
    app.kubernetes.io/part-of: argocd
data:
  application.resourceTrackingMethod: annotation
  installationID: product-main
```

These examples show the relevant fields. Do not replace an existing ConfigMap with this abbreviated snippet. Add or edit the two keys in the source managing configuration and keep other required settings. Key locations are described in [argocd-cm.yaml example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/).

### When Argo CD Is Installed via Helm, Kustomize, or an Operator

Identify which layer creates the actual ConfigMap. With Helm, use the schema/values for the exact chart version and inspect rendered manifests to confirm the two keys land in the ConfigMap's `data` in the right namespace. With Kustomize, inspect the build output of the actual overlay. With an operator, use the configuration mechanism the operator supports.

A live patch not persisted in source may be lost when a parent controller reconciles. Operators then think the ID is stable, only for the next upgrade to restore the old ID or clear it.

You do not need to modify application Helm/Kustomize sources just to repeat `installationID` in every template. Responsibility for attaching tracking belongs to the Argo CD installation executing the operation.

### Targeted Live Configuration Read

PowerShell example for a known control plane:

```powershell
$cdConfig = kubectl --context management-prod get configmap argocd-cm `
    -n argocd-product -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read product instance configuration' }
[PSCustomObject]@{
    Namespace = $cdConfig.metadata.namespace
    TrackingMethod = $cdConfig.data.'application.resourceTrackingMethod'
    InstallationID = $cdConfig.data.installationID
}
```

If the context name differs, substitute the verified context. When Argo CD runs in a separate management cluster, this command targets the control plane cluster, whereas commands checking application resources must target the destination cluster.

## 6. Separating Recognition and Operational Permissions

A multi-instance design should describe each layer:

| Layer | Decision Required |
|---|---|
| Installation identity | What ID does each logical installation have? |
| Application discovery | Which controller is allowed to read/process which Applications? |
| Project policy | Which sources, destinations, and resource types are permitted? |
| Kubernetes authorization | Which API operations are the instance's credentials allowed to perform? |
| Resource ownership | Which source is authoritative for each object's configuration? |
| Change coordination | Who ensures two writers are not active during a handover? |

AppProject provides source/destination/resource policies at the Argo CD layer. It must be configured on each instance according to its scope. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Kubernetes permissions are evaluated using identities and rights granted via an authorization mechanism, such as RBAC. An `installation-id` annotation does not revoke patch/delete permissions of existing credentials. [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### Do Not Use One Layer to Mask a Gap in Another

If instances A and B both have broad permissions and both render `catalog-prod/api`, having different IDs does not make that design safe. Pick one source to manage the Service and have the other consume it via a clear contract.

Similarly, an ID does not partition Applications if two controllers are configured to watch and process the same set of Application CRs. Clarify discovery scope and independent installation boundaries first.

## 7. Shared Resources Still Need a Single Authoritative Source

A cluster may share CRDs, an ingress controller, policies, or platform namespaces. Multiple applications consuming these components does not mean each instance should apply the same manifest again.

```mermaid
flowchart LR
    P[Platform Argo CD<br/>platform-main] --> S[Shared CRDs and operator]
    A[Product A Argo CD<br/>product-a] --> RA[Custom resource A]
    B[Product B Argo CD<br/>product-b] --> RB[Custom resource B]
    S --> RA
    S --> RB
```

In the illustrated design, platform owns the shared API/controller; product instances own CRs with distinct identities. Agree on API provisioning order, permissions, and compatibility requirements before deploying CRs.

### FailOnSharedResource Is a Scoped Check

Argo CD has an option to fail a sync when detecting a resource already applied by another Application:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Read the official behavior at [Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

Do not extrapolate this option into a distributed lock across all instances. When tracking is separated by ID, an instance might not recognize a resource carrying a different ID as managed by one of its own Applications. Therefore, test recognition scope on the actual version; do not rely solely on this option to allow two instances to declare the same object. This is a design implication derived from separating tracking, not a guarantee covering every conflict detection path.

## 8. Inventory Before Adding an ID to a Running System

Setting this up from the start is usually clearer than changing an installation already managing thousands of resources. Before changing anything, build a minimal record:

```text
Argo CD control plane and endpoint:
Server/controller version:
Source managing argocd-cm:
Current tracking method:
Current installation ID, including empty:
List of clusters/namespaces in scope:
Applications and desired sources:
Other writers or instances with overlapping access:
Resources holding data and recovery mechanisms:
```

Cross-check configuration against actual annotations on a sample of resources across multiple Applications. Do not use a single test ConfigMap as representative of every resource type or every cluster.

### Reading Metadata of a Specific Object

```powershell
$liveObject = kubectl --context workload-prod get deployment catalog-api `
    -n catalog-prod -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read workload for inventory' }
[PSCustomObject]@{
    Namespace = $liveObject.metadata.namespace
    Name = $liveObject.metadata.name
    UID = $liveObject.metadata.uid
    InstallationID = $liveObject.metadata.annotations.'argocd.argoproj.io/installation-id'
    TrackingID = $liveObject.metadata.annotations.'argocd.argoproj.io/tracking-id'
}
```

This record supports comparison; it is not sufficient to conclude permission to adopt management. To switch sources, inspect desired manifests, consumers, and active operations as well.

### Points Requiring Clarification in the Plan

- Some apps use a historical mode or metadata different from expectations.
- Another installation has colliding app names and overlapping scope.
- An AppProject or automation allows deploying outside agreed boundaries.
- An ApplicationSet or parent source can recreate an Application that was just edited.
- An operator or operational workflow still maintains the object slated for handover.

Resolve these points before running bulk operations to update metadata.

## 9. Changing the ID Changes How Recognition Works

If the instance previously had no ID, old resources may lack `installation-id`. When configuring a new ID, do not assume all old resources are immediately re-tagged simply because the ConfigMap changed.

Likewise, do not assume reverting the ConfigMap to its previous value reverses all metadata written by intermediate operations. Controller configuration and resource state are two parts that must be verified separately.

### A Reviewable Rollout Sequence

1. Finalize the list of Applications, clusters, and resources in the change wave.
2. Check sources generating operations; stop competing operations within that scope.
3. Record pre-change configuration/metadata and recovery plans by resource type.
4. Update the proper instance configuration source; confirm the live setup received the right ID/method.
5. Pick a small Application; inspect desired state, diff, and observed state after refresh.
6. Execute a reviewed operation for the pilot group without using prune as an ownership test.
7. Re-read metadata, UID, preserved data, and operation results on each resource.
8. Expand in waves once pilot results match set criteria.

This sequence is a planning framework; exact technical steps depend on version, apply method, and current system state.

### Disabling Automated Sync Does Not Mean Every Writer Stopped

Users can still trigger manual syncs, pipelines can still call APIs, and an already-started operation may still be running. An ApplicationSet source can also restore an Application's policy.

Before switching management relationships, verify actual operation status across involved parties. Do not treat a newly edited policy field as proof the cluster is idle.

### Why Not Enable Prune for a Quick Check?

A list of resources no longer recognized as before may reflect a tracking change, not proof that they are no longer needed. Verification should prioritize reading status and performing a reviewed, scoped operation.

Data resources, namespaces, and cluster-scoped resources need dedicated recovery criteria. Do not use delete/recreate as a default way to make annotations look clean.

## 10. Lab: Two Identically Named Applications in Two Independent Instances

The lab demonstrates a non-contending model. Prepare in advance:

- Two dedicated lab Argo CD instances, installed and not processing the same set of Application CRs.
- Two control plane namespaces: `argocd-lab-a`, `argocd-lab-b`.
- Two logged-in Argo CD CLI contexts: `delivery-lab-a`, `delivery-lab-b`.
- One lab cluster with kube-context `workload-lab`; two target namespaces pre-provisioned: `install-id-lab-a`, `install-id-lab-b`.
- Appropriate read/configuration permissions; the lab repository accessible by both instances.

In the example, the control planes also reside in the lab cluster, so destinations use the in-cluster URL. If the control planes live elsewhere, replace `server` with the target cluster registered on each instance. Do not change `server` by guessing.

### 10.1. Configure Identity for Both Installations

In A's source managing `argocd-cm`:

```yaml
data:
  application.resourceTrackingMethod: annotation
  installationID: delivery-lab-a
```

In B's source:

```yaml
data:
  application.resourceTrackingMethod: annotation
  installationID: delivery-lab-b
```

Apply via the lab configuration workflow, read back both ConfigMaps, and confirm distinct IDs before creating workloads. These are new instances in the exercise, not a bulk migration of a running system.

### 10.2. Create AppProjects Restricting Target Namespaces

Project for A:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: installation-id-lab
  namespace: argocd-lab-a
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: install-id-lab-a
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Project for B:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: installation-id-lab
  namespace: argocd-lab-b
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: install-id-lab-b
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Replace the repository consistently with the actual address throughout all examples. Target namespaces are pre-created so Applications do not need cluster-level permission to create Namespaces.

### 10.3. Prepare Two Sources with the Same Resource Name

In path `labs/installation-id/a`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: identity-demo
  namespace: install-id-lab-a
data:
  source: lab-a
```

In path `labs/installation-id/b`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: identity-demo
  namespace: install-id-lab-b
data:
  source: lab-b
```

Do not manually copy tracking annotations into either file. Commit/push the sources and verify these names are not already used by another tool in the lab namespaces.

### 10.4. Declare Two Identically Named Applications

Application for A:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: identity-demo
  namespace: argocd-lab-a
spec:
  project: installation-id-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/installation-id/a
  destination:
    server: https://kubernetes.default.svc
    namespace: install-id-lab-a
```

Application for B:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: identity-demo
  namespace: argocd-lab-b
spec:
  project: installation-id-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/installation-id/b
  destination:
    server: https://kubernetes.default.svc
    namespace: install-id-lab-b
```

Create the projects/Applications following authorized lab procedures. Both manifests keep automated sync off so learners can read each operation.

### 10.5. Review and Sync Each Side with Explicit Context

```bash
argocd --argocd-context delivery-lab-a app diff identity-demo
argocd --argocd-context delivery-lab-a app sync identity-demo
argocd --argocd-context delivery-lab-a app get identity-demo --refresh

argocd --argocd-context delivery-lab-b app diff identity-demo
argocd --argocd-context delivery-lab-b app sync identity-demo
argocd --argocd-context delivery-lab-b app get identity-demo --refresh
```

`--argocd-context` selects the Argo CD server context. It differs from kube-context used to read clusters via `kubectl`. Listing and selecting contexts is described at [argocd context](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_context/).

If the CLI/server or installation setup requires the Application namespace when querying, pass the corresponding flag for the running version. Do not assume that because the apps share a name, the CLI points to the intended side.

### 10.6. Verify Actual Metadata

```powershell
foreach ($targetNamespace in @('install-id-lab-a', 'install-id-lab-b')) {
    $item = kubectl --context workload-lab get configmap identity-demo `
        -n $targetNamespace -o json | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0) { throw "Failed to read ConfigMap in $targetNamespace" }
    [PSCustomObject]@{
        Namespace = $item.metadata.namespace
        Name = $item.metadata.name
        UID = $item.metadata.uid
        Source = $item.data.source
        InstallationID = $item.metadata.annotations.'argocd.argoproj.io/installation-id'
        TrackingID = $item.metadata.annotations.'argocd.argoproj.io/tracking-id'
    }
}
```

Expectations in the lab model:

| Namespace | Source | Installation ID |
|---|---|---|
| install-id-lab-a | lab-a | delivery-lab-a |
| install-id-lab-b | lab-b | delivery-lab-b |

Read `tracking-id` as well to confirm it references the right ConfigMap in the corresponding namespace. Record the distinct UIDs of both objects.

Refresh updates Application data; it is not an adoption command or something that rewrites annotations on all resources. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

### 10.7. Verify Independent Changes

Change `data.source` in source A to `lab-a-v2`, commit/push, review the diff, and sync only A. Then read both ConfigMaps and both Applications:

- A reflects the new revision and data.
- B still retains data from source B.
- Each ConfigMap's UID is reconciled against the performed operations.
- Installation IDs remain unchanged because the logical installations did not change.

This verifies two independent objects. It does not prove two instances can safely write to the same object.

At the end of the lab, revoke only the lab resources according to the recorded log. Do not delete control plane namespaces or shared instances just to clean up an exercise ConfigMap.

## 11. Migrating an Application from Instance A to Instance B

A migration may preserve the live object while changing the accountable source. This requires a handover plan rather than just patching `installation-id` with `kubectl`.

Example plan table:

| Milestone | Instance A | Instance B | Evidence to Keep |
|---|---|---|---|
| Pre-migration | Source currently accountable | Prepared, no operations yet | Desired, live, UID, and data |
| Stop old writer | No competing operations left | Not yet adopting | Policies, automation, and actual operations |
| Scoped adoption | Does not write or prune handed-over object | Executes reviewed step | Diff, result, and post-operation metadata |
| Post-migration | Does not recreate old source | New accountable source | Tracking relationship and operational readiness |

Do not cascade-delete the old Application before evaluating underlying resources. Also do not remove manifests from the old source while automated prune can still run without an appropriate retention mechanism for the handed-over resources.

Test the retention/adoption workflow on an equivalent environment running the actual version. No single annotation edit guarantees transferring every resource type, ownerReference, data item, and apply behavior.

### When Stopping Mid-Way

If only partially migrated, list resources already carrying the new ID, resources still carrying the old ID, and incomplete operations. Explicitly pick which side continues managing each group.

Do not turn both A and B back on simultaneously hoping reconciliation stabilizes on its own. Two sources may continue toggling metadata or configuration if they still target the same object.

## 12. Restore, Clone, and Configuration Rollback

Suppose a backup contains `installationID: product-main`.

| Recovery Goal | How to Decide Identity |
|---|---|
| Restore old logical installation after incident | Evaluate keeping old ID and ensure old instance is no longer actively competing |
| Create an independent instance for testing | Choose a separate ID and separate scope before allowing operations |
| Migrate to a replacement instance | Determine whether this is continuation or handover, then test the corresponding workflow |

Argo CD provides export/import instructions for disaster recovery. Specific backup plans must align with the version and actual data being restored. [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/).

### Cloning Configuration Does Not Decide Ownership

A clone may carry the original's credentials, Applications, projects, and ID. Before connecting to a running cluster, verify which parts will actually activate and write to the API.

When rolling back an ID change, re-read both the configuration and metadata on touched resources. Restoring a config file does not undo the history of operations. Success criteria should state the final managing side and workload/data health, not just the value of one key.

## 13. Investigating When Two Instances Still Interfere

| Symptom | Targeted Investigation Path |
|---|---|
| Two instances show the same resource as belonging to same-named apps | Is ID empty/duplicated, what is the actual tracking mode, do scopes overlap? |
| ConfigMap has new ID, but resource lacks it | Has the config reached the right instance, has the resource undergone a proper operation? |
| Annotation flips between A and B continuously | Do two sources share desired identity, or is another writer attaching metadata? |
| After ID change, resource tree shifts unexpectedly | Compare old/new metadata, method, cache, and observation scope before acting |
| After upgrade, ID reverted to old value | Does the source managing `argocd-cm` preserve the chosen value? |
| Cannot read the other side's resource | Check permissions and scope; do not conclude the resource was deleted |
| Different IDs, yet spec/data values still flip back and forth | Check sources declaring the same object and actual write permissions |
| CRD contested despite apps in different namespaces | Check cluster-scoped resource identity; do not infer from Application namespace |

Collect controller logs/results and metadata with matching timestamps. Manager names in `managedFields` can look identical across installations; the manager string alone does not prove which instance issued the command. When tracing writers, cross-check operations, API/audit identities, and relevant declaration sources.

Do not patch the entire cluster to add an ID simply because you find a group of resources lacking annotations. That group might include operator-generated resources, shared resources, or objects outside that instance's management scope.

## 14. Desired Outcomes

A complete design should answer three questions: which Argo CD installation is accountable, which Application declares the resource, and which Kubernetes identity is permitted to make changes.

A stable installation ID combined with annotation tracking distinguishes installations. Source scope, permissions, and handover procedures keep resource lifecycles clear when those installations work against the same cluster. When changing IDs or switching instances, use before/after evidence on real resources to verify results rather than looking solely at control plane configuration.
