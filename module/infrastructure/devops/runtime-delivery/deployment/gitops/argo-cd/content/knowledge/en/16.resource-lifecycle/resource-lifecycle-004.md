# Identifying Orphaned Resources and Shared Resources

An orphaned resource warning indicates that Argo CD sees a resource outside Application management within the corresponding monitoring scope. It does not prove the resource is useless or safe to delete. That resource may be intentionally maintained by the platform, an operator, or another tool.

Shared resources must also be clearly understood: multiple applications can consume the same capability while only one source manages its configuration; this situation differs from two Applications writing to the same Kubernetes object.

This lesson belongs to the **Resource Lifecycle** chapter of the **DEVOPS_ARGO_CD** module, focusing on detecting, classifying, and verifying ownership before adopting management, ignoring warnings, handing over, or reclaiming resources.

## 1. Separating Concepts Often Lumped Together

| Concept | How to Interpret During Investigation |
|---|---|
| Orphaned per Argo CD | Resource within monitoring scope not recognized as belonging to an appropriate Application |
| Dependent per Kubernetes | Resource in an owner/dependent relationship with another resource |
| Non-GitOps resource | Provisioned by another tool/process |
| Shared resource | Multiple parties consuming the same capability or object |
| Contested resource | Multiple sources attempting to maintain the same object identity |
| Extraneous/obsolete resource | Verified to no longer serve a purpose in its lifecycle |

Do not substitute one concept for another merely because the word "orphan" sounds like nobody is responsible.

For example, a Secret issued by a certificate system for multiple workloads may have no separate manifest in an application repository. Before deciding it is obsolete, find the generating source and all workloads still referencing it.

### Kubernetes ownerReferences Is a Separate Axis

A Pod managed by a ReplicaSet has a different relationship from a top-level ConfigMap outside an Application. Kubernetes uses `ownerReferences` for owner/dependent relationships and their corresponding lifecycles. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

A resource without an `ownerReference` can still be managed by a team or a tool outside Argo CD. Lacking an `ownerReference` is not a certificate to delete.

## 2. Scope of Argo CD Orphan Monitoring

The feature focuses on namespaced top-level resources within monitored target namespaces, not a complete inventory of every cluster or cloud asset.

It is enabled via AppProject. When eligible orphans exist and warnings are enabled, Applications in the project targeting the corresponding namespace may receive warnings. [Orphaned Resources Monitoring](https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/).

Limitations to remember:

- Cluster-scoped resources such as CRDs or ClusterRoles require separate inventorying by scope.
- Child resources in controller relationships should not be analyzed as independent top-level objects.
- Observation permissions, allowed resource types, and exclusion settings affect what is visible.
- One Argo CD instance does not automatically supply full context about other tools or instances.

### A Warning on One App Does Not Prove That App Created the Resource

If multiple Applications target a shared namespace, an unmanaged resource may be visible from those Applications. Pin down the resource identity before summing warning counts so you do not count the same object multiple times.

Minimum identity:

```text
cluster + group + kind + namespace + name
```

Add UID and timestamp when distinguishing deleted/recreated objects.

## 3. Enabling Scoped Observation on AppProject

Relevant snippet example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-catalog
  namespace: argocd
spec:
  orphanedResources:
    warn: true
```

This is only the feature configuration snippet; a real AppProject requires appropriate sources, destinations, and resource policies.

You can start with:

```yaml
spec:
  orphanedResources:
    warn: false
```

`warn: false` disables warnings for the feature, but does not disable viewing the orphaned list. This is useful when classifying the current state before feeding alerts into operational workflows.

Orphan monitoring structure and ignore rules are defined in the AppProject API. [Application API types](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/types.go).

### Do Not Enable Broadly and Treat Every Result as Cleanup Work

A platform namespace with many non-Argo CD resources can cause monitoring to generate significant noise and observation overhead. Choose projects/namespaces with clear enough ownership to investigate results.

When editing an AppProject, edit the source actually managing it. A live edit may be reverted by an upper GitOps layer if the source still differs.

## 4. Viewing the List via UI and CLI

On the Application page, use the UI filter for orphaned resources per your running version. Read names, namespaces, and kinds—not just warning counts.

Current CLI supports:

```bash
argocd app resources catalog-staging --orphaned
argocd app resources catalog-staging --output tree=detailed
```

The `--orphaned` flag requests the orphaned list; tree format helps inspect resource relationships. Verify supported flags on the actual CLI/server version. [argocd app resources](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_resources/).

Inspect Application/project status as well:

```bash
argocd app get catalog-staging --refresh
kubectl get appproject team-catalog -n argocd -o yaml
```

### Cross-Checking Directly Against the API

A targeted read pass:

```bash
kubectl get deployments,services,configmaps,secrets -n catalog-staging
kubectl get configmap unknown-settings -n catalog-staging -o yaml --show-managed-fields
```

The list of types above is illustrative, not exhaustive of every API. Add the actual resource types used by the system; a short inventory command does not prove the entire namespace was reviewed.

For Secrets, prioritize retrieving only metadata needed for investigation rather than dumping full data into records. PowerShell example:

```powershell
$secretState = kubectl get secret shared-tls -n catalog-staging -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Secret under investigation' }
$secretState.metadata |
    Select-Object name, namespace, uid, creationTimestamp, labels, annotations, ownerReferences
```

## 5. Reading Ownership Evidence Across Multiple Layers

A resource should be cross-checked against:

| Evidence | What It Can Support | What It Does Not Prove Alone |
|---|---|---|
| Tracking metadata | Association with an Application per configured mode | Who consumes the resource or who controls every field |
| ownerReferences | Related Kubernetes controller/owner | The organization's entire declaration source |
| managedFields | Workflows that wrote specific fields | Complete operational owner |
| Desired manifest | Which Application declares that identity | Whether the intended effect completed |
| Appropriate logs/events/audit | Observed timing and operations | Business intent of every creation |
| Platform/Git records | Provisioning source, history, and accountability | Whether live content drifted out-of-band |

Argo CD has different tracking modes. Read the instance's key/method/installation before assigning meaning to a label resembling an application name. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

### Do Not Turn Missing Metadata into Missing Users

A ConfigMap created manually months ago may still be used by a CronJob. A Service with no requests at the instant of observation may still serve a scheduled job.

Look for references and usage cadence appropriate to the resource type. A short period with zero traffic is not the sole criterion to conclude demand has ended.

## 6. Shared Resources: Multiple Consumers, One Authoritative Source

A clear model typically looks like:

```mermaid
flowchart LR
    A[Platform management source] --> B[Shared resource]
    B --> C[Consumed by App A]
    B --> D[Consumed by App B]
    B --> E[Consumed by App C]
```

Multiple consumers do not require multiple Applications to apply the same manifest for B.

Examples:

| Resource/Capability | Ownership Model to Describe |
|---|---|
| Shared namespace | Who maintains metadata and who has authority to decommission? |
| Issued Certificate/Secret | Issuing source, rotation lifecycle, and consumers |
| Shared Gateway/controller | Owner of base configuration and application route contract |
| CRD/operator | Cluster-wide API owner and teams creating CRs |
| Off-cluster database | Asset owner, credentials, and usage contract |

Off-cluster assets may require separate records; the Kubernetes orphan list does not replace that inventory.

### Record Consumer Lifecycles Too

A shared management source must know which applications still rely on the resource. When decommissioning application A, do not let A's cleanup disrupt capabilities B and C still require.

If a namespace is shared, deleting the Namespace affects all resources inside it per Kubernetes mechanics. Do not treat it as a convenient shortcut to clear a few objects with unclear ownership.

## 7. Contested Resources Are a Different Problem

A real conflict might look like:

```text
Application A renders Service catalog-staging/shared-api
Application B also renders Service catalog-staging/shared-api
Both sources want different values
```

Symptoms to investigate:

- Tracking metadata changes after different operations.
- Live state repeatedly alternates between two sets of values.
- One app's diff changes after the other app syncs.
- Warnings/resource results indicate the object is associated with another Application.

An appropriate guard can be applied:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

When detecting a resource already applied by another Application, this option fails the sync under that mechanism. It helps catch conflicts, though it does not design the new authoritative source by itself. [FailOnSharedResource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

### Do Not Resolve by Competing Over Labels

Patching tracking from A to B while both sources still declare the object only alters a temporary symptom. Agree on an owner, update sources, and evaluate handover steps that could trigger pruning.

A platform resource used by multiple apps can be completely valid. Two apps competing to maintain an object is a design flaw to fix, not merely a warning to ignore.

## 8. Understanding Exceptions and Why the List May Be Incomplete

Not every object absent from Git is reported identically. Project/permission scopes, system exceptions, tracking, and ignore rules affect the results.

Examples of documented exceptions include system resources such as the `default` ServiceAccount, the `kube-root-ca.crt` ConfigMap, and certain specific objects. Namespaced resources denied by the project also have corresponding exception handling.

The current controller filters by permitted resource scope, exclusions, and relationships with other Applications before building the orphan list/warnings. [Orphan processing in controller](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/appcontroller.go).

### No Warnings Is Not Proof of Cleanliness

Possibilities to check:

```text
Monitor not enabled or warn is false
Resource outside scope/permissions
Resource falls under system exception or ignore rule
Resource recognized as managed by another Application
Information has not been refreshed
```

For CRDs, ClusterRoles, or cloud assets, use an inventory path suited to those types. Do not turn monitoring limits into assertions that they no longer exist.

## 9. Use Ignore Rules Only After Ownership Is Explained

Example of a ConfigMap provisioned by a platform workflow with documented accountability:

```yaml
spec:
  orphanedResources:
    warn: true
    ignore:
      - group: ""
        kind: ConfigMap
        name: platform-provided-settings
```

Names in rules may use globs as supported by the feature. Still, prefer a narrow enough scope so unintended objects are not hidden.

The record accompanying a rule should state:

| Field | Example Required Content |
|---|---|
| Owner | Team/tool provisioning the resource |
| Provisioning source | Corresponding repository or workflow |
| Consumers | Workloads/systems using it |
| Lifecycle | Updates, rotation, revocation, and handover |
| Ignore reason | Intentionally outside this project's GitOps scope |
| Review trigger | Owner change, migration, or end of demand |

Do not add `kind: Secret, name: "*"` just to silence all Secret warnings. If many auto-generated resources exist, design rules around verified characteristics and appropriate project scope.

### Three Different Actions

```text
Ignore in orphan monitor → alters feature's display/warning conditions
Ignore diff              → alters desired/live comparison
Prune/Delete protection  → alters corresponding lifecycle behavior
```

An orphan ignore rule does not adopt object management, does not back up data, and is not a mechanism preventing deletion paths.

## 10. Classifying to Pick the Right Action

| Group After Investigation | Way Forward |
|---|---|
| Managed by another tool, still needed | Record owner/lifecycle; add narrow exception if appropriate |
| Should be in GitOps, not yet declared | Prepare adoption, review diff and management permissions |
| Tracking lost after migration | Investigate source/version and restore association per workflow |
| Validly managed by another Application | Clarify display scope; do not arbitrarily re-adopt |
| Two Applications want the same object | Fix ownership architecture and handover plan |
| Owner/consumer not yet found | Keep under investigation; gather further evidence |
| Verified obsolete | Plan scoped decommissioning and appropriate recovery |

"Owner not yet found" differs from "nobody uses it anymore." Resources holding data or access paths need stronger decommissioning criteria than object age or having "old" in the name.

### Adoption Is More Than Exporting YAML

The new Git source should express the fields the owner wants to manage, without copying live `UID`, `status`, or `managedFields` verbatim. Before syncing, inspect active writers and the impact of declared fields.

When switching management sources, ensure the old source stops pruning or overwriting the object. Adoption must preserve identity/data according to the chosen goal.

## 11. Lab: Seeing Orphans, Confirming a Platform Resource, Then Narrowing Warnings

The lab uses an existing `gitops-orphan-lab` namespace, a new narrow-scoped AppProject, and a dedicated Application. Do not modify a production project for practice.

### 11.1. AppProject with Monitoring Enabled but Without Warnings

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: orphan-review-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: gitops-orphan-lab
  orphanedResources:
    warn: false
```

Replace the repository with the real source and create the project following lab permissions/procedures. Resources in this lesson are namespaced ConfigMaps only; do not grant broad permissions for cluster-scoped resources.

### 11.2. One Resource Declared by the Application

In path `labs/orphan-review`, create:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: gitops-orphan-lab
data:
  origin: gitops-application
```

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orphan-review-lab
  namespace: argocd
spec:
  project: orphan-review-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/orphan-review
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-orphan-lab
```

Commit/push, create the Application, review, and sync per the lab model:

```bash
argocd app diff orphan-review-lab
argocd app sync orphan-review-lab
kubectl get configmap app-settings -n gitops-orphan-lab -o yaml
```

Confirm the resource is deployed and tracking is valid before creating examples outside desired state.

### 11.3. Two Resources Outside the Application Source

Verify the names do not exist yet, then create:

```bash
kubectl create configmap platform-provided-settings -n gitops-orphan-lab --from-literal=origin=platform-lab
kubectl create configmap unclassified-settings -n gitops-orphan-lab --from-literal=origin=investigation-lab
```

Both are created outside the Application in this exercise. Note that the first simulates a platform source with a known owner/lifecycle; the second simulates an object needing further investigation.

Inspect:

```bash
argocd app get orphan-review-lab --refresh
argocd app resources orphan-review-lab --orphaned
kubectl get configmaps -n gitops-orphan-lab
```

If the instance/project has other policies, compare against them before interpreting the list. When monitoring works properly, unmanaged resources within the lab's scope should be visible.

Because `warn` is false, seeing no warning does not contradict the orphan list output. The UI may still display details when the feature is configured this way.

### 11.4. Enable Warnings and Observe the Condition

Update the authoritative AppProject source:

```diff
   orphanedResources:
-    warn: false
+    warn: true
```

Apply via lab procedure, refresh observation, and read:

```bash
argocd app get orphan-review-lab --refresh
argocd app get orphan-review-lab -o yaml
argocd app resources orphan-review-lab --orphaned
```

Record the condition/message separately from sync status. The warning signals objects needing review; it does not mean the `app-settings` manifest itself drifted and is not an automatic resource cleanup operation.

### 11.5. Ignore Only the Resource with a Known Owner

After recording the simulated profile for `platform-provided-settings`, update the project:

```yaml
orphanedResources:
  warn: true
  ignore:
    - group: ""
      kind: ConfigMap
      name: platform-provided-settings
```

Apply/refresh and compare:

- The platform resource still exists in the API.
- It is excluded from orphan classification under the chosen rule.
- The `unclassified` resource still needs investigation.
- `app-settings` remains part of the Application's desired/tracked state.

No resource needs to be deleted to prove the rule works. Verifying live existence separates ignoring from cleanup.

### 11.6. Complete the Classification Record

Fill in the table:

| Resource | Managed by Argo CD? | Operational Owner | Consumer | Decision |
|---|---|---|---|---|
| app-settings | Per verified tracking | Lab app team | Lab app | Keep in GitOps |
| platform-provided-settings | Outside lab Application | Described lab platform | Per lab contract | Ignore with justification |
| unclassified-settings | Outside lab Application | Must be identified in exercise | Needs investigation | Do not yet conclude obsolete |

After practicing, manage/clean up only the lab objects created within the verified scope. Do not use this lesson as a template for bulk-deleting every orphan result.

## 12. Identifying Shared Resources with a Consumer Profile

For a shared Service or Secret, the record must extend beyond a single Application:

```text
Resource identity and UID:
Creating/updating source:
Accountable team:
Consumer Applications/workloads:
Purpose and usage history:
Rotation or replacement mechanism:
Decommissioning conditions:
Recovery plan:
```

When one consumer stops using it, update the record rather than assuming the resource reached end-of-life. If a shared resource is split into per-app resources, track reference migration before removing the shared one.

### Use Evidence Appropriate to the Resource Type

For Services, check selectors/EndpointSlices and relevant call paths. For ConfigMaps/Secrets, check Pod templates, generating controllers, or scheduled jobs. For CRs, inspect the operator and assets it controls.

Do not assume a string search in one repository covers consumers from other repositories, operational scripts, or off-cluster systems.

## 13. Investigating Noisy Warnings and Unclear Ownership

| Observation | What to Check |
|---|---|
| One object reported by multiple apps | Do those apps share the same target namespace? |
| Added ignore, yet still reported | Group/kind/name, glob, live project, and refresh timing |
| Other objects vanished from list after adding rule | Is the rule overly broad? |
| Resource has tracking, yet still hard to classify | Do mode, installation, and annotation identity match? |
| Resource from operator gets reported | Is it top-level, how are ownerReference and generating source set? |
| No orphans reported, yet leftover assets suspected | Is the resource within the monitor's scope/permissions? |
| Shared resource values flip continuously | Are multiple writers/Applications declaring the same desired state? |
| Deleted, then object gets recreated | Which controller/authoritative source is still reconciling? |

Identifying the generating source is usually more valuable than deleting the current instance. If the generating source remains active, deleting may just bring the resource back without fixing its lifecycle.

## 14. Desired Outcomes When Identifying Orphans and Shared Resources

You should be able to distinguish untracked objects from objects no longer needed, identify who manages shared resources, and detect situations where multiple sources contend for one Kubernetes identity.

Monitoring provides a signal to investigate. When that signal is connected to tracking, controller relationships, declaration sources, and consumer profiles, decisions to ignore, adopt, hand over, or reclaim can be reviewed with evidence, keeping resource lifecycles clear in GitOps.
