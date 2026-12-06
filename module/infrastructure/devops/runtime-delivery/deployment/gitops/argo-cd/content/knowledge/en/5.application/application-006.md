# Configuring syncPolicy and Sync Options

`syncPolicy` determines how an Application executes reconciliation: whether sync starts automatically, whether drift is self-healed, whether resources removed from the source are pruned, and how failures are retried. `syncOptions` adjusts details such as how resources are applied, namespace creation, or how ignored diff fields are handled.

Select settings based on the desired behavior of the application. A long list of options does not automatically make deployments more reliable; each option must address a specific requirement and have a way to be verified.

This lesson belongs to the **Application** chapter. After this lesson, you will be able to:

- Distinguish automated policy from options for a single sync operation.
- Declare manual/auto-sync, prune, self-heal, and allowEmpty.
- Configure bounded retries.
- Choose `syncOptions` appropriate for the source, resources, and ownership.
- Identify combinations that can delete or recreate resources.
- Update policies through the right authoritative source and verify the outcome.

## 1. Divide Decisions into Three Groups

| Decision group | Examples | Question |
|---|---|---|
| When to execute automatically? | `automated.enabled` | Does a person or external system need to issue the command? |
| Which discrepancies to handle automatically? | `prune`, `selfHeal`, `allowEmpty` | Automatically delete resources, remediate live drift, or accept an empty desired set? |
| How to execute? | `retry`, `syncOptions` | How to wait/retry, and how to apply, delete, or create namespaces? |

These settings do not replace Git permissions, Argo CD RBAC, AppProject, Kubernetes RBAC, or admission controls.

For example, enabling `CreateNamespace` does not grant permission to create a Namespace. Enabling auto-sync does not mean an invalid manifest will be accepted by Kubernetes.

### Placement in an Application

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
      allowEmpty: false
    retry:
      limit: 3
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 1m
    syncOptions:
      - CreateNamespace=true
~~~

This is an illustrative excerpt, not a mandatory default configuration. Verify that your CRD and Argo CD version support the selected fields and options.

## 2. Manual Sync Still Observes State

An Application without automated sync enabled can still have Argo CD fetch the source, render manifests, compare states, and report `OutOfSync`. The difference is that applying changes requires an explicit sync request.

Example:

~~~yaml
spec:
  syncPolicy: {}
~~~

Or you can keep options needed when performing manual operations:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
~~~

Having `syncOptions` does not automatically enable auto-sync.

### When Manual Sync Is Useful

- First creation of an Application where you want to inspect the diff first.
- An environment with an approval workflow prior to applying changes.
- A team currently transferring resource ownership.
- A hands-on lab needing to observe drift without automatic reconciliation.

Manual sync is not by itself a content review mechanism. The caller must still know which revision will be used, which resources could be deleted, and how sync executes.

## 3. Enabling and Disabling Auto-Sync

Declare explicitly:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
~~~

When conditions are met, Argo CD can initiate sync based on comparison results without CI calling the deployment API.

Another representation seen in configurations is:

~~~yaml
spec:
  syncPolicy:
    automated: {}
~~~

In versions supporting the `enabled` field, leaving `enabled` null/unset under `automated` carries the semantics described in the current API; it should not be interpreted as "definitely disabled." To express disabled explicitly on supporting versions:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: false
      prune: true
      selfHeal: true
~~~

Even though `prune` and `selfHeal` remain stored, auto-sync is disabled when `enabled` is `false`. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

### Disabling Auto-Sync Does Not Cancel In-Flight Work

Check running operations separately. Changing policy for automated decisions should not be assumed to halt every operation that has already started.

Users with manual sync permissions can still trigger operations within policy and permission boundaries. If you need to freeze changes for a period, design appropriate permissions and operational controls.

### Auto-Sync Does Not Mean One Rollout per Commit

The controller converges toward the current tracked state. Multiple rapid commits may be observed after the branch has already moved to a newer revision, and a commit that does not alter manifests may not trigger a rollout.

Workflows requiring every intermediate version to be verified must use dedicated release orchestration.

## 4. `prune`: Handling Resources No Longer in the Source

`prune` applies to managed resources that no longer appear in the desired output.

Example enabling auto-prune:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: true
~~~

If a Service is removed from the source, sync can delete the Service in accordance with policy and related constraints.

### When `prune` Is Off

The Application can continue reporting a discrepancy because the old resource still exists. This is not automatically an apply error; the system is retaining what it is not yet permitted to auto-delete.

`automated.prune: false` governs automated pruning. A manual operation can still opt in to pruning if permissions and resource policies allow.

### Before Enabling Prune

Know:

- Which resources are actually managed by the Application.
- Whether there are shared namespaces or shared resources.
- Whether renaming creates a new object while leaving the old one behind.
- Whether persistent data has separate retention policies.
- Who approves resource removal.
- Whether retention annotations or deletion confirmation are required.

Do not enable `prune` just to make an `OutOfSync` badge turn green before understanding which resources are pending deletion.

## 5. `selfHeal`: Remediating Live State Drift

Example:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      selfHeal: true
~~~

If Git declares one replica while the live Deployment is scaled to two, self-heal can return the managed field to the desired state.

### What Must Align

- Is that field ignored during diffing?
- Is an HPA or operator another legitimate owner?
- Do on-call engineers have an emergency intervention procedure?
- Does the long-term configuration source already capture decisions that should persist?

Self-heal enforces the selected configuration; it does not judge whether a manual edit makes better business sense.

### Disabling Self-Heal Does Not Guarantee Manual Edits Stay

A manual sync or a sync triggered by source changes can still reapply that field. With multiple sources, a change in another source can also trigger a new auto-sync.

Therefore, for lasting changes, edit the authoritative configuration source or redesign field ownership rather than relying on drift remaining unreverted.

## 6. `allowEmpty`: Intent to Accept an Empty Resource Set

When auto-prune is active, Argo CD has safeguards around an empty desired output. `allowEmpty` adjusts the case where you want to permit an Application to converge to zero desired resources:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: true
      allowEmpty: true
~~~

Use this only when "no resources left" is a valid designed state, such as the lifecycle of an ephemeral environment.

### Empty Protection Does Not Guard Against All Deletions

It does not replace:

- Reviewing each removed resource.
- Protecting namespaces or data.
- Checking the right `path`/`revision`.
- Retention policies for critical resources.

A misconfigured source that still renders a few resources is not the same case as an entirely empty output set.

### Three Independent Decisions

| Setting | Meaning |
|---|---|
| Auto-sync | Whether to start execution automatically when conditions are met |
| Prune | Whether to automatically delete resources removed from the source |
| AllowEmpty | Whether to accept an empty output in the corresponding flow |

Do not use one flag to infer the full behavior of the other two flags.

## 7. `retry`: Bounded Retries on Failure

Example:

~~~yaml
spec:
  syncPolicy:
    retry:
      limit: 3
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 1m
~~~

The intent is to cap retry attempts and increase wait intervals via backoff, with a ceiling between attempts. `maxDuration` must not be misunderstood as an overall timeout for the entire rollout.

Sync retry differs from:

- Kubernetes container restart policy.
- The Deployment controller continuing to create Pods.
- Repository polling schedule.
- Self-heal for drift.
- A new sync request from a user.

### Retry Does Not Fix Invalid Inputs

A nonexistent image, a modified immutable field, or persistent missing permissions generally require fixing the root cause. Unbounded looping can obscure errors and generate load with no chance of success.

Conversely, a temporarily unavailable dependency may suit a bounded retry.

### Refreshing Source During Retry

If an environment needs to pick up a newly arrived revision during retry, there is a corresponding option:

~~~yaml
spec:
  syncPolicy:
    retry:
      refresh: true
~~~

Evaluate this against your release process: a retrying operation may switch to newly discovered inputs instead of continuing strictly with the original revision.

Retry, limit, and backoff structures are described in the Application reference. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/)

### Do Not Confuse Retry with Re-Triggering Auto-Sync

Argo CD applies rules by revision and parameters for auto-sync. One failed operation does not mean the reconciliation loop will endlessly spawn new operations for the exact same inputs. Read the operation state and active retry policy.

## 8. Where Are `syncOptions` Declared?

At the Application level:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
      - FailOnSharedResource=true
~~~

At the individual resource level, for supported options:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
~~~

Multiple options in an annotation use a comma-separated string:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,Delete=false
~~~

Not every option shares the same scope or combination rules. Check the documentation for your exact version for each option.

### Start from the Need

Example:

| Need | Option to check |
|---|---|
| Create destination namespace if missing | `CreateNamespace=true` |
| Prevent management conflicts across Applications | `FailOnSharedResource=true` |
| Respect certain ignored fields during sync | `RespectIgnoreDifferences=true` |
| Use Server-Side Apply | `ServerSideApply=true` |
| Wait for apply/health before pruning | `PruneLast=true` |
| Reduce unnecessary apply calls | `ApplyOutOfSyncOnly=true` |
| Protect a resource from pruning | `Prune=false` |
| Retain on Application deletion via corresponding mechanism | `Delete=false` |

This table is a reading guide, not a checklist to turn on all at once.

## 9. Namespace Creation and Ownership Protection

### CreateNamespace

~~~yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
~~~

This option targets the namespace in `destination`, not the namespace storing the Application object, and does not create arbitrary namespaces appearing in manifests.

Check:

- Does the application or the platform own the namespace?
- Does the controller have sufficient permissions?
- Is namespace metadata managed by another mechanism?
- Is resource output consistent about its namespaces?

If the platform already pre-provisions namespaces, the Application does not necessarily need the creation option.

### FailOnSharedResource

This option helps halt sync when it detects a resource already managed by another Application under the corresponding tracking mechanism.

It does not replace an ownership transfer plan and does not certify that resources in the cluster are untouched by other automation.

If a resource is intentionally shared, establish a single clear managing owner instead of letting two Applications repeatedly write the same object.

## 10. Apply, Server-Side Apply, Replace, and Force

### Standard Apply

Argo CD uses its default apply mechanism according to system configuration and version. It does not mean every resource is deleted and recreated.

### ServerSideApply

Can be enabled with:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
~~~

Evaluate field ownership, apply history, and existing field managers when switching methods. Resources with large CRDs or field-level ownership requirements may benefit from this model.

Kubernetes Server-Side Apply tracks managers and field conflicts; transferring field ownership must be understood alongside how Argo CD uses it. [Kubernetes Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/)

### Replace

`Replace=true` switches execution to replace/create where applicable. It can recreate resources or cause disruption.

Do not add `Replace` across an entire Application just because one resource hits an immutable field error. First determine what changed, why it is immutable, and the proper transition path.

### Force

A resource-level combination can be:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Force=true,Replace=true
~~~

This combination means deleting/recreating in supported cases. Whether it is appropriate depends on the resource lifecycle; do not use it as a "stronger sync" flag for every error.

Options interact and have precedence rules—for example, `Replace` may take precedence over `ServerSideApply`. Read the exact guide rather than enabling options simultaneously and guessing the outcome. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

### Criteria Before Switching Apply Methods

- Does the resource hold data or endpoints that must be preserved?
- Is another field manager legitimately managing part of it?
- Does replacement change the UID or cause state loss?
- Is a small diff hiding a large delete/recreate action?
- Can it be tested in a representative environment first?

## 11. Diffing and Syncing Must Agree on Ignored Fields

For example, HPA manages replicas while GitOps manages the Pod template. Ignore configuration can be scoped:

~~~yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: orders
      namespace: orders-dev
      jsonPointers:
        - /spec/replicas
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
~~~

`ignoreDifferences` adjusts comparison. `RespectIgnoreDifferences=true` governs respecting that configuration during sync for existing resources; initial creation with no live state yet still needs valid creation inputs.

Ignoring a field must be grounded in a legitimate owner. Do not ignore an entire Deployment just to clear `OutOfSync`.

Diff documentation explains scoping differences by resource, JSON pointer, and other mechanisms. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/)

Test initial creation, image updates, and HPA replica changes to verify the boundary behaves as expected.

## 12. Prune, Deletion Order, and Application Deletion

These are distinct scenarios:

| Scenario | Configuration to evaluate |
|---|---|
| Resource removed from desired manifests | `prune` and exclusions |
| Wait for other parts to meet conditions before pruning | `PruneLast` |
| How dependent resources are handled on deletion | `PrunePropagationPolicy` |
| Deleting the Application itself and handling child resources | Finalizers, `Delete`, and related policies |
| Data stored in volumes or external systems | Separate data plan |

### PruneLast

`PruneLast=true` shifts pruning to a final wave subject to sync mechanism conditions. It does not replace all business dependencies and will not delete anything if pruning itself is not permitted.

### PrunePropagationPolicy

Values such as `foreground`, `background`, or `orphan` govern how Kubernetes handles dependents during deletion. Choose based on lifecycle design; orphaning dependent resources does not mean ownership was safely transferred.

Kubernetes describes ownership relationships and garbage collection for these cases. [Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/)

### Retaining or Confirming Per Resource

A resource can be configured to be skipped during prune, kept when the Application is deleted, or require confirmation in supported scenarios.

`Prune=false` and `Delete=false` address two different situations. Do not assume one flag protects against every deletion path, controller, or external data loss.

## 13. Optimizing Apply Scope and Handling Validation

### ApplyOutOfSyncOnly

`ApplyOutOfSyncOnly=true` scopes apply operations to `OutOfSync` resources rather than always applying every object in the Application. This can help with large resource sets.

It should not be equated with a user manually picking a few resources for selective sync. Selective sync documentation notes its own caveats regarding hooks and operation history. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

When an application uses hooks or dependency checks, verify behavior on your exact version before optimizing.

### Validate=false

Use only when a resource type or workflow genuinely requires altering the corresponding validation step. It does not fix malformed YAML or bypass Kubernetes admission policies.

### SkipDryRunOnMissingResource

This option relates to dry-run when a custom resource type does not yet exist in the cluster. It does not install the CRD for you and does not guarantee subsequent apply will succeed.

Know which component registers the schema, when, and in what order. When CRDs live in the same source or are generated by an operator, design ordering appropriately.

Do not add both options to mask a broken path, API version, or invalid manifest.

## 14. Example of an Intentional Dev Policy

A dev Application might use:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/platform/orders-runtime.git
    targetRevision: main
    path: apps/orders/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
      allowEmpty: false
    retry:
      limit: 3
      backoff:
        duration: 5s
        factor: 2
        maxDuration: 1m
    syncOptions:
      - CreateNamespace=true
~~~

Addresses are illustrative. The example assumes source, project, and permissions satisfy deployment and namespace creation if needed.

Intent:

- Automatically update when approved source changes arrive.
- Automatically reconcile drift within the managed scope.
- Keep automatic resource deletion as a separate decision.
- Disallow empty desired sets under the corresponding safeguard.
- Provide bounded retries for potentially transient errors.
- Support destination namespace provisioning per the chosen model.

This is one option for discussion, not a universal production config. Another environment might use manual sync, or auto-prune once deletion workflows are established.

## 15. Updating Policy Through the Authoritative Source

Before editing, identify who manages the Application:

| Source | Where to apply lasting updates |
|---|---|
| Standalone Application administered directly | Agreed Application management process |
| Application stored and reconciled from Git | Manifest in the managing source |
| Application generated by ApplicationSet | Template/data and appropriate change controls |
| Managed by a parent Application | Inputs of that parent layer |

Editing policy directly on a child object may be reverted by an upstream source. ApplicationSet has its own modification controls and exceptions; temporary overrides must be designed for the model in use. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)

### Other Layers That Affect Execution

Auto-sync being enabled yet not running can relate to sync windows, source errors, permissions, active operations, or other conditions. Project sync windows govern scheduled allow/deny behavior and configuration choices. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/)

Do not add extra retries or `Force` before reading the actual reason.

### Restoring Policies and Rollback

Returning to a previously approved source configuration usually requires an explicit Git change. History rollback mechanisms have specific constraints when auto-sync is enabled; rollback should not be assumed as automatic default behavior when a workload becomes `Degraded`.

Recovery plans must account for data and compatibility, not just container images or sync status.

## 16. Verifying Policy Through Behavior

Observe configuration and status:

~~~powershell
argocd app get orders-dev --show-operation
argocd app get orders-dev -o json
argocd app diff orders-dev
~~~

In a dedicated dev namespace, prepare a test matrix:

| Practice change | What to observe |
|---|---|
| Commit a harmless ConfigMap edit | Whether manual waits or auto-sync applies as designed |
| Edit replicas directly when no HPA exists | Whether self-heal triggers and whether the field is managed |
| Remove a test ConfigMap from source | Whether prune follows the chosen decision |
| Temporarily break source in a test environment | Whether retry and backoff are bounded appropriately |
| Resource owned by another Application | Check detection/blocking if that mechanism was selected |
| Nonexistent namespace in a sandbox | Whether namespace preparation matches the model |

You do not need to simulate deleting an entire real workload to test `allowEmpty`. Use a temporary Application containing only stateless resources and a clear cleanup plan.

After each step, cross-check desired, live, operation, and service behavior. Clean up test changes and temporary policies afterward.

## 17. Decision Record for `syncPolicy`

~~~text
Application and environment:
Application management source:
Owner:

Auto-sync:
Rationale:
Prune:
Deletion approval process:
Self-heal:
Emergency intervention procedure:
AllowEmpty:
Valid case if enabled:

Retry limit and backoff:
Expected retryable failures:
SyncOptions:
Rationale for each option:
Resource-level exceptions:

Related sync windows/permissions:
Checks performed:
Recovery conditions:
~~~

The record is complete when every setting has a rationale and concrete test results. An operable policy helps the team predict what will happen automatically, what requires an explicit decision, and how to inspect when outcomes diverge from expectations.
