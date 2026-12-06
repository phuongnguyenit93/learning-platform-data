# Configuring prune and controlling resources removed from the source

## 1. Prune completes the resource lifecycle in GitOps

GitOps does not only create and update resources. When a resource is no longer part of the desired state, a decision must be made whether to delete the running instance or retain it for separate handling. In Argo CD, prune is the mechanism for handling resources managed by an Application that are no longer present in the target manifest set.

For example, an Application deployed two ConfigMaps, `app-settings` and `old-settings`. Later, Git removes `old-settings`. Without prune, the old ConfigMap may remain in the cluster. If automated sync allows prune and other conditions are met, Argo CD can automatically send a delete request for that ConfigMap when reconciling the source change.

Deciding to enable prune is therefore a resource lifecycle decision. You need to know which resources are expected to be deleted, who is using them, what data is attached to them, and which mechanisms protect cases requiring separate review.

After this lesson, you should be able to configure automated prune, explain `allowEmpty`, use per-resource controls, and verify deletion with concrete evidence.

## 2. "Removed from the source" means no longer in the desired output

Argo CD compares live resources against manifests generated from the source configuration. A resource can disappear from the target set without directly deleting a YAML file.

| Source change | Possible impact on target set |
|---|---|
| Deleting a manifest file | Objects in the file are no longer generated |
| Helm values disable a component | Templates no longer render that component's resources |
| Kustomize drops a resource from the list | Resource is no longer in the overlay output |
| Renaming a resource or namespace | Old identity disappears, new identity appears |
| Changing chart version or render parameters | Resource set may change per chart logic |
| Changing path, include/exclude, or source | Selected manifest set may shrink or change |

Therefore, reviewing a Git diff solely by filenames is insufficient. You must compare the rendered manifest sets before and after, at the exact revision and parameters of the Application.

With multi-source Applications, look at the combined target set. Deleting a manifest in one source does not always mean the resource disappears if another source still generates the same identity. Conversely, changing source order or configuration can change the final object the Application uses.

The identity to check includes API group, kind, namespace, and name. A rename that looks like a minor edit in Git can become creating a new resource plus pruning the old resource. Do not assume data or connections using the old resource are migrated automatically.

## 3. Prune scope relies on tracked ownership

Prune is not a command to "delete every object in the namespace not in Git." Argo CD identifies resources belonging to the Application via the configured tracking mechanism. An object created by another tool in the same namespace does not automatically become a prune candidate simply because it lacks a manifest in this Application's repository.

Argo CD supports tracking via annotations, labels, or a combination per configuration. When inspecting a resource about to be deleted, look at the real metadata and the system's tracking method; do not guess from a familiar label alone. See [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Separate two relationships: Argo CD tracking indicates how a resource is associated with an Application; Kubernetes `ownerReferences` indicates owner-dependent relationships for controllers and garbage collection. Both can affect a deletion, but they are not the same mechanism.

Confusing ownership can cause prune scope to differ from intent. When multiple Applications or tools manage the same resources, resolve management boundaries before enabling automated deletion. Do not delete or spoof tracking metadata to hide a conflict without a resource handover plan.

## 4. Explicit automated prune configuration

Example Application configuration snippet per the current schema:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: true
      selfHeal: false
      allowEmpty: false
```

`enabled: true` enables automated sync; `prune: true` allows the automated operation to handle resources requiring prune. `selfHeal` relates to reacting to cluster drift, while `allowEmpty` relates to an empty target set. You do not need to enable self-heal just to delete resources removed from the source in a new revision.

By default, automated sync does not automatically delete resources just because they are no longer in Git; `prune` must be enabled. If `automated.enabled` is `false`, `prune`/`selfHeal`/`allowEmpty` fields do not activate automated sync. See [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

This is a snippet, not a full Application. Preserve existing fields and edit through whatever actually manages the Application. If the Application is generated by an ApplicationSet or managed by a parent Application, update the corresponding template/managing source and confirm the live configuration received the change.

On older system versions, verify the CRD and version-matched documentation before using new fields. Do not assume a field appearing in a declaration file was accepted as intended by the API server and controller.

## 5. CLI and UI are just paths to update the policy

For a directly managed standalone lab Application, the CLI supports configuring like:

```sh
argocd app set prune-lab --argocd-context lab-argocd --sync-policy automated --auto-prune
```

This command can cause changes to be deployed and leftover resources to be deleted once the policy takes effect. Run it only after inspecting the list of resources currently pending prune. Configuration flags are documented in the [`argocd app set` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/).

In the UI, inspect automated sync and prune options in the Application details/settings. Names and positions may vary between versions. After changing, re-read `spec.syncPolicy` of the Application to confirm the actual configuration.

If the Application configuration is managed in Git, prefer updating that source. A change via UI/CLI can be overwritten by an upstream manager. Do not use multiple places simultaneously as policy sources without clarity on which is authoritative.

Also distinguish automated prune from manual sync with prune enabled. Setting `automated.prune: false` only disallows pruning under that automated policy; it is not a ban on all deletion actions or future manual operations.

## 6. `allowEmpty` guards a specific case

When automated prune is enabled, Argo CD by default has a safeguard preventing an empty target output from automatically removing all of an application's resources. `allowEmpty: true` permits the case where the application has a target set of zero under automated sync.

| Target resource count change | With prune enabled and allowEmpty disabled |
|---|---|
| 10 down to 9 | Not an empty target set case |
| 100 down to 1 | Still not an empty target set case |
| 1 down to 0 | Falls under empty safeguard evaluation |
| Render failure | A manifest generation error, not equivalent to valid empty output |

`allowEmpty` does not set a deletion percentage threshold, does not specifically protect PVCs, and does not validate the business meaning of remaining resources. Keeping one ConfigMap while dropping a batch of workloads still produces a non-empty target set.

Enable `allowEmpty` only when an Application having zero resources is an intentional, reviewable state with an accompanying operational procedure. Do not enable it merely to make an error message disappear without understanding why the target set became empty.

If the source is unreachable or the render tool errors, fix that root cause. Do not treat a repository error as a request to delete all workloads. At the same time, tools can return valid empty output unintentionally; therefore, review and output checks remain necessary.

## 7. Retaining resources with `Prune=false`

Some resources must continue existing even when no longer in the target manifest set. A per-resource option can be declared:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-settings
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
data:
  purpose: retained-lab-example
```

You must deploy this annotation while the resource is still in the source and confirm the live object has it before removing the manifest from the target set. Adding the annotation to a file and deleting that file in the same change does not guarantee the live resource ever received the retention policy.

When Argo CD intends to prune but is blocked by this option, the Application may remain `OutOfSync`, with information that prune was skipped. This is a state to understand and manage, not inherently a sync failure. The mechanism is described in [No Prune Resources](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#no-prune-resources).

`Prune=false` is not a backup or global deletion protection mechanism. It does not block users with permission to call Kubernetes delete, does not control every action of other controllers, and does not replace data lifecycle design.

When retaining a resource long-term, document who continues managing it, where its desired state resides, and when it will be re-evaluated. Avoid accumulating objects with no clear declarative source simply because people hesitate to clean up leftover state.

## 8. Requiring confirmation with `Prune=confirm`

Another option is to allow pruning while requiring an appropriate confirmation step before deletion:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm
```

As with retention policies, deploy the annotation and inspect the live resource before removing the manifest from the source. When an operation waits for confirmation, read the resource, namespace, Application, and reason clearly before executing the system's approval step.

Documentation allows confirmation via UI/CLI or the `argocd.argoproj.io/deletion-approved` annotation on the Application with a timestamp in the required format. Because the approval marker resides on the Application, do not assume it is an independent per-object approval mechanism within a multi-resource operation. Review the entire pending set. See [Resource Pruning With Confirmation](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#resource-pruning-with-confirmation).

Do not leave an old approval marker as though it were permanent approval for all future deletions. Follow the confirmation lifecycle and timing requirements of the version in use.

`Prune=confirm` fits high-impact resources that still need to be removed via a process. `Prune=false` fits when the current operation must not prune that resource. Both choices should tie to responsibility and lifecycle, not merely changing status labels.

## 9. Mechanisms that look like deletion protection but serve different purposes

| Configuration | Primary purpose | What not to infer |
|---|---|---|
| `automated.prune: false` | Disallows prune under that automated policy | Does not forbid all manual delete/sync |
| `Prune=false` | Skips prune per apply option | Not a data retention policy across all deletion paths |
| `Prune=confirm` | Waits for prune confirmation | Does not automatically validate business correctness of deletion |
| `Delete=false` | Retains resource in the corresponding Application deletion flow | Does not replace `Prune=false` when resource is removed from source |
| `IgnoreExtraneous` | Excludes extraneous resources from overall sync status evaluation | Does not automatically prevent prune |
| `ignoreDifferences` | Adjusts field comparison | Not a resource retention policy |

`Delete=false` and `Delete=confirm` relate to handling resources when deleting an Application, described separately in [No Resource Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#no-resource-deletion). Do not use the terms "delete" and "prune" interchangeably in policy records.

`IgnoreExtraneous` affects only sync status; health can still be impacted. If you want to retain a resource, appropriate lifecycle mechanisms are needed alongside adjusting observation. See [Compare Options](https://argo-cd.readthedocs.io/en/stable/user-guide/compare-options/).

In particular, do not add ignore rules just to make the screen green and overlook resources without a managing source. A resource still exists and may still serve traffic, hold credentials, or consume resources even if it no longer causes the Application to report drift.

## 10. Distinguishing prune from Application deletion

In this lesson, the Application remains alive and reconciles a new target set. Deleting an Application is a different lifecycle flow. Argo CD supports cascading or non-cascading deletion; Application finalizers can cause resources it manages to be cleaned up by the corresponding mechanism.

Therefore, disabling automated prune does not guarantee resources remain if someone deletes the Application with cascade. Nor should one infer that removing an Application from a parent Application's source is merely deleting a harmless config file. Finalizers and child Application management flows must be checked.

The [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/) documentation describes these options. Do not test deleting Applications, Namespaces, or shared storage resources just to check prune.

When decommissioning a real service, lifecycle decisions should include stopping traffic, backing up/migrating data, handling running jobs, and external resource ownership. A manifest disappearing is one part of the process, not the entire process.

## 11. Coordinating deletion timing and dependent resources

Prune can be requested as a final wave after apply steps and corresponding health conditions using the option:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - PruneLast=true
```

This helps coordinate ordering, but does not by itself prove the old resource has no remaining users or that data has been migrated. Application-specific criteria must be confirmed.

Argo CD also supports `PrunePropagationPolicy` with values such as foreground, background, or orphan. That mechanism controls how Kubernetes handles dependent objects via `ownerReferences`, not how to transfer Argo CD management ownership to another application.

In foreground deletion, the object may remain visible while cleaning up dependent resources. In background deletion, dependent cleanup proceeds asynchronously. Orphan can leave dependent resources behind that require separate management. See [Kubernetes Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

Do not choose orphan hoping deletion is "safer" without understanding what will be left behind. For databases, volumes, or external infrastructure, evaluate both controllers and storage policies, not just a propagation flag.

## 12. Hands-on lab: verifying prune with two ConfigMaps

### Preparation

Use an existing lab Application `prune-lab`, pointing to Git directory `labs/prune`, with destination namespace `prune-lab` already created. The Application does not manage Namespaces, PVCs, CRDs, or shared resources. No other tool continuously creates/deletes ConfigMaps in this exercise.

Argo CD context `lab-argocd` and Kubernetes context `lab-cluster` are illustrative names; replace them with real contexts. The exercise includes a step that automatically deletes a lab ConfigMap when you enable prune and update the source. Perform this only with sample data in the prepared environment.

Every Application policy change must go through whatever manages the Application. If the Application is not managed in Git, you can update via appropriate UI/CLI and re-read the live configuration. Do not use two conflicting policy sources simultaneously.

### Step 1: deploy two resources while prune is disabled

Set the lab Application policy:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: false
      allowEmpty: false
```

Create `keep.yaml` in the source directory:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-demo-keep
data:
  purpose: keep-present-in-target
```

Create `obsolete.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prune-demo-obsolete
data:
  purpose: removal-test-only
```

Commit/push, record revision A, and wait for automated sync. Neither manifest specifies a namespace, so verify the Application places them in the lab destination.

```sh
argocd app get prune-lab --argocd-context lab-argocd --refresh
argocd app get prune-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n prune-lab get configmap prune-demo-keep prune-demo-obsolete -o yaml
```

Proceed only when both live resources exist and the operation/source status matches the baseline step's goal.

### Step 2: remove a resource from Git while prune remains disabled

Delete `obsolete.yaml` from the source directory, keeping `keep.yaml`. Commit/push as revision B. Refresh and inspect the diff:

```sh
argocd app get prune-lab --argocd-context lab-argocd --refresh
argocd app manifests prune-lab --argocd-context lab-argocd
argocd app diff prune-lab --argocd-context lab-argocd
kubectl --context lab-cluster -n prune-lab get configmap prune-demo-keep prune-demo-obsolete
```

Expect the target manifest set to contain only `prune-demo-keep`, while live `prune-demo-obsolete` still exists because automated prune is not yet permitted. The Application may report a resource needing prune or out of sync. Do not click manual Sync with prune in this step, as that would alter the mechanism under observation.

If the old ConfigMap has disappeared, check the operation, live policy, and other actors before concluding. The goal is to explain the result from evidence, not force it to match a sample screenshot.

### Step 3: restore baseline state then enable prune

Restore `obsolete.yaml` with the same name and data, commit/push as revision C. Wait for the Application to return to a two-ConfigMap target set and verify both live objects.

Then update the Application policy to:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: true
      selfHeal: false
      allowEmpty: false
```

Before the policy takes effect, confirm no other resources are waiting to be pruned. After the change, read the Application YAML to confirm the actual configuration:

```sh
argocd app get prune-lab --argocd-context lab-argocd -o yaml
```

Restoring the baseline state before enabling prune isolates two variables: policy change and resource set change. It also avoids misinterpreting an operation processing leftovers from the previous step.

### Step 4: remove the ConfigMap again and observe automated deletion

Delete `obsolete.yaml` again, keeping `keep.yaml`, and commit/push as revision D. Do not run `kubectl delete` and do not issue manual sync in place of automation.

Observe after Argo CD receives the new revision:

```sh
argocd app get prune-lab --argocd-context lab-argocd --refresh
argocd app get prune-lab --argocd-context lab-argocd --show-operation
kubectl --context lab-cluster -n prune-lab get configmap prune-demo-keep
kubectl --context lab-cluster -n prune-lab get configmap prune-demo-obsolete
```

Expect the kept resource to still exist; the obsolete resource is gone after prune completes and the individual get command returns `NotFound`. Read the operation to confirm which resource was pruned and which actual revision was used. A connection error or forbidden error is not proof that the resource disappeared.

The target set still contains `prune-demo-keep`, so this step does not require enabling `allowEmpty`.

### Step 5: record the difference between the two policies

| Point in time | Target set | Automated prune | Expected observation |
|---|---|---|---|
| A | Two ConfigMaps | Disabled | Both live objects deployed |
| B | Keep only | Disabled | Obsolete still exists |
| C and after policy change | Two ConfigMaps | Enabled after baseline matched | Both live objects retained because both are in target |
| D | Keep only | Enabled | Obsolete pruned via automated operation |

Record revisions, timestamps, and live object read outputs. The exercise does not require emptying the target set, deleting the Application, or deleting the namespace.

## 13. Lab extension: intentionally retaining a ConfigMap

If you want to try `Prune=false`, run a separate sequence on the recreatable lab ConfigMap:

1. Return the `prune-demo-obsolete` manifest to Git with the `Prune=false` annotation.
2. Wait for deployment and read the live object to confirm the annotation is in effect.
3. Remove that manifest from the source while keeping the `keep` ConfigMap.
4. Observe the resource still exists and prune info indicates it was skipped.
5. Document that this resource is retained by policy, along with who remains responsible for managing it.

Do not set `IgnoreExtraneous` on the first attempt. Keeping the `OutOfSync` signal helps clearly distinguish the decision to retain a resource from changing how status is displayed.

If you want to test confirmation, run another pass with `Prune=confirm`, deploying the annotation first before removing from the source. Pause at the waiting step to inspect the candidate list. Confirm via the system flow only after identifying the exact lab ConfigMaps and understanding the operation scope.

Do not change the resource retention policy and delete the manifest in the same step before verifying the live object. Once the target lacks the resource, Argo CD no longer has that manifest to apply the new annotation normally.

## 14. When prune does not complete as expected

| Symptom | First check |
|---|---|
| Resource remains with no delete operation | Is automated sync enabled, was the new revision received, is a policy/window blocking? |
| Prune is skipped | Is `Prune=false` annotation/option present or is tracking appropriate? |
| Operation waiting for confirmation | Is `Prune=confirm` present, and was confirmation timely/scoped? |
| Empty target set blocked | Was emptiness intentional or due to bad source/render? |
| Forbidden on deletion | Kubernetes permissions for the destination and resource type |
| Resource has `deletionTimestamp` but remains | Finalizers, `ownerReferences`, and dependent cleanup controllers |
| Resource disappears then reappears | Another controller, another Application, or source still creates it |

Kubernetes can accept a delete request and hold the object in terminating state waiting for finalizers. `deletionTimestamp` is not proof that all cleanup tasks have finished. See [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

Read the object and related controllers before intervening. Removing a finalizer just to unblock an operation can skip resource cleanup or data protection that the finalizer performs.

If an unintended deletion candidate is spotted, restrict subsequent operations per operational procedures and verify the current operation. Disabling policy is not enough to conclude an already-sent delete request will be canceled. If the object has entered deletion, evaluate actual state and a separate recovery plan.

Restoring the manifest can recreate the object later, but does not restore deleted data or reverse external system side effects. For stateful resources, backup/recovery plans must exist independently of reapplying YAML.

## 15. Self-check questions

1. Why is deleting a file in Git insufficient to conclude the resource will be deleted from the cluster?
2. If Helm values cause a Service to vanish from the output, can that Service become a prune candidate?
3. Does `allowEmpty: false` prevent the target set from dropping from 100 resources down to 1?
4. Why must `Prune=false` be deployed onto the live resource before removing the manifest from the source?
5. Which three different problems do `IgnoreExtraneous`, `Delete=false`, and `Prune=false` solve?
6. Does disabling automated prune guarantee resources remain when an Application is deleted with cascade?
7. If an object already has `deletionTimestamp`, why should you not assume disabling the policy canceled the deletion?
8. What evidence shows that a prune operation handled the expected resources and revision?

Good prune configuration goes hand in hand with clear management boundaries, reviewing rendered manifest sets, policies for resources needing retention or confirmation, and live state verification. The goal is for resources to be created, updated, and retired according to explainable intent.
