# Setting Sync Options at the Application Level or Per Resource

A sync option can alter how Argo CD applies, validates, creates namespaces, or handles resource deletion. Where you place the option determines its blast radius: a setting on the Application can become shared behavior for many resources, whereas an annotation on a resource only applies when the corresponding mechanism reads it for that object.

Choosing the right location makes intent easy to inspect and avoids turning a small exception into a change for the entire Application. This lesson covers both configuration forms, how to determine effective options, and a lab proving scope using ConfigMaps.

## 1. Start from the Requirement Instead of the Option Name

Before editing YAML, state clearly which behavior needs to change:

| Requirement | Expected Scope |
| --- | --- |
| Create destination namespace on deploy | Application and its destination |
| Keep one ConfigMap when removed from source | Specific resource |
| Use server-side apply for most resources | Application, with exceptions if supported |
| Bypass schema check for one verified CR | Specific resource |
| Recreate a test Job | That Job, with separate lifecycle evaluation |
| Skip applying resources with no diff | How the operation is planned |
| Defer pruning to a later stage | Sync ordering policy |

Do not set a broad option simply because an error appeared while syncing an Application. An aggregated message can originate from a single resource.

For example, one custom resource needing `Validate=false` is no reason to disable validation for all accompanying Deployments and Services. One Job needing a re-run is no reason to force all resources in the Application.

Conversely, an Application-level requirement like creating the destination namespace must be placed where the Application is controlled; adding a string to a Pod annotation does not expand the option's scope.

## 2. Two Primary Configuration Locations

Application-level uses a list of strings:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - "CreateNamespace=true"
      - "PruneLast=true"
~~~

Resource-level uses an annotation containing an option string:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
~~~

If a resource has multiple options, use a single key with comma-separated entries:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=false,PruneLast=true
~~~

These are two distinct data structures:

| Location | Value Type |
| --- | --- |
| `Application.spec.syncPolicy.syncOptions` | List of strings |
| `metadata.annotations["argocd.argoproj.io/sync-options"]` | Single string |

Argo CD documentation describes both locations and how multiple options are combined in an annotation. Not every option supports both locations. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

Preserve exact spelling and casing, such as `ServerSideApply=true`. Do not turn it into `serverSideApply: true` inside `syncOptions` and expect the controller to interpret the same configuration.

## 3. Application Level Is Shared Scope, Not Arbitrary Cluster Behavior

Complete illustrative example:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: scope-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/argocd-labs.git
    targetRevision: lab-scope
    path: apps/scope-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: scope-lab
  syncPolicy:
    syncOptions:
      - "CreateNamespace=true"
~~~

The repository above is a sample address and must be replaced with a real source. `CreateNamespace=true` targets the namespace in `spec.destination.namespace` when creation is needed; it does not arbitrarily create every namespace appearing in manifests.

An option on an Application does not grant extra permissions to the controller. Project rules, cluster permissions, and admission still constrain actions.

Application scope is also not strictly bounded to a single namespace. An Application can manage cluster-scoped resources or manifests specifying other namespaces, depending on definitions and constraints. Thus, when enabling a broad apply method, read the entire resource list rather than just the destination namespace name.

Do not assume every resource in namespace `scope-lab` is governed by this Application's options. The Application's management relationship and sync plan define the scope to verify.

## 4. Annotations Must Be Placed on the Right Object

Suppose you want to protect a ConfigMap from pruning:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-settings
  namespace: scope-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
data:
  mode: lab
~~~

The annotation sits on the ConfigMap. Putting it in a Deployment's Pod template will not protect the ConfigMap.

Another mistake is putting the annotation in the `Application`'s `metadata` and expecting it to propagate down to workloads:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: scope-lab
  namespace: argocd
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
spec:
  # Application configuration...
~~~

The snippet above is not equivalent to `spec.syncPolicy.syncOptions` for the workloads managed by `scope-lab`. If that Application itself is a resource managed by a parent Application, the annotation may take effect when the parent handles pruning that child `Application` resource. That is a different relationship.

Read the object according to its two roles:

| `Application` Object | Related Mechanism |
| --- | --- |
| As controller input managing workloads | Policy inside its own `spec` |
| As a resource deployed by a parent Application | Annotations the parent reads on the `Application` resource |

There is no default mechanism automatically copying every annotation from an Application down to its Deployments, Services, or ConfigMaps.

## 5. Where Common Options Are Typically Placed

The table below is a guide for reading common cases, not a substitute for your running version's reference:

| Option | Location to Consider | Reason for Scope Choice |
| --- | --- | --- |
| `CreateNamespace=true` | Application `syncOptions` | Tied to destination namespace |
| `RespectIgnoreDifferences=true` | Application `syncOptions` | Related to ignore rules and sync step |
| `FailOnSharedResource=true` | Application `syncOptions` | Controls operation when shared resources are hit |
| `Validate=false` | Annotation on resource with exception | Limits scope of validation bypass |
| `SkipDryRunOnMissingResource=true` | Annotation or Application level per docs | Depends on resource type missing from discovery |
| `Prune=false` | Resource to keep; Application default in supported versions | Expresses deletion exception |
| `ServerSideApply=true` | Application level or supported individual resources | Chooses apply method |
| `Replace=true` | Typically narrowed to evaluated resource | Affects update/lifecycle behavior |

One option being supported at the resource level by documentation does not mean every other option works by placing it into the same string.

For instance, placing `CreateNamespace=true` on a ConfigMap is not a way to tell Argo CD to create a namespace for it. If a namespace needs creating, configure the Application accordingly or manage the `Namespace` via an appropriate manifest per design.

When a version does not support a newer broad configuration form, do not treat the API persisting the string as proof the controller executes it.

## 6. There Is No Universal Precedence Rule for All Options

The statement "resource annotations always win over Application configuration" is overly broad. Each option has its own combination logic.

Cases worth distinguishing:

| Case | How to Read |
| --- | --- |
| `ServerSideApply=true` at Application level and `ServerSideApply=false` on resource | Docs support disabling SSA as an exception for that resource |
| `Prune` default at Application level and `Prune` on resource | Versions supporting defaults have rules where specific resource overrides default |
| `Validate=false` at Application level and `Validate=true` on resource | Do not assume resource restores validation disabled globally |
| `Replace`/`Force` in multiple places | Depends on method, option combination, version, and potentially live annotations |
| `Replace=true` alongside `ServerSideApply=true` | `Replace` takes precedence per documented mechanism |

For SSA, the current handling branch checks for a disable annotation on the target before evaluating the shared enable or local enable value. [How server-side apply is selected](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

For validation, the controller passes the shared option into the sync context, after which a disable annotation on a resource can reduce checking further. A `Validate=true` string does not automatically reverse that logic. [Sync context configuration](https://github.com/argoproj/argo-cd/blob/master/controller/sync.go)

The clearest approach is avoiding unnecessary conflicting declarations. If only one resource needs an exception, remove the broad option and declare the exception in the right place.

## 7. Example: SSA Default with a Local Exception

Application:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - "ServerSideApply=true"
~~~

A ConfigMap that must retain a different method per verified design:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: legacy-settings
  namespace: scope-lab
  annotations:
    argocd.argoproj.io/sync-options: ServerSideApply=false
data:
  mode: legacy
~~~

In supported configurations, this resource receives the `SSA=false` exception while other resources follow the shared selection when processed.

This is a scope illustration, not a recommendation to disable SSA for every ConfigMap. Method selection must rely on ownership, migration, and environment API characteristics.

Also check `Replace`: if the same object has `Replace=true` effective, discussing SSA true/false is insufficient to describe the apply branch. Nor should you treat a particular manager existing in `managedFields` as sole proof of the last operation run; state may carry history from earlier runs.

Evidence should include source policy, rendered manifests, operation options, and execution-path messages/logs when needed.

## 8. Distinguishing Sync Options from Automated Policy

These two sections of configuration differ:

~~~yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
    syncOptions:
      - "CreateNamespace=true"
~~~

`automated` controls auto-sync triggering policy and related behaviors. `syncOptions` tunes aspects of processing.

Items that are not sync options in the same list:

| Configuration | Role |
| --- | --- |
| `automated.enabled` | Enables/disables automatic sync policy |
| `automated.selfHeal` | Auto-remediates drift per self-heal mechanism |
| `automated.prune` | Pruning during automated sync |
| `retry` | Retry limits and backoff |
| `managedNamespaceMetadata` | Namespace metadata per corresponding mechanism |
| `sync-wave` annotation | Resource wave ordering |
| `hook` annotation | Hook phase/lifecycle |

Do not add `SelfHeal=true` to the `sync-options` string as a replacement for `selfHeal` under `automated` policy.

Similarly, `Prune=false` on a resource and an operation not having prune enabled are two separate conditions. A resource cannot be pruned simply because an annotation permits it if the operation does not perform pruning; a protected resource can still be kept even when the operation has prune enabled.

## 9. Distinguishing Persistent Configuration from Operation Flags

Three groups must be read when evaluating behavior:

~~~text
Current Application spec
          +
Resource annotations in corresponding manifest/live object
          +
Operation-level choices
          |
          v
Effective behavior for the processed resource
~~~

A CLI flag may affect only the outgoing sync run. An `app set` command modifies the Application spec. Both types of commands must be documented differently in plans.

Example modifying spec via CLI:

~~~shell
argocd app set scope-lab --app-namespace argocd --sync-option CreateNamespace=true
~~~

Removing a specific entry:

~~~shell
argocd app set scope-lab --app-namespace argocd --sync-option '!CreateNamespace=true'
~~~

The `!` here is option-removal syntax in the `app set` command, not a value to put into YAML `syncOptions`. Quote the string in shells to preserve characters literally. [`app set` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/)

Read help output for your exact command and version. Do not assume a flag available on `app set` shares the same meaning on `app sync`.

When reproducible configuration is required, place changes in the source managing the Application. If the Application is managed by an `ApplicationSet` or parent, direct CLI edits may be overwritten.

## 10. Keeping Syntax Conflict-Free

Clear configuration:

~~~yaml
syncOptions:
  - "CreateNamespace=true"
  - "ServerSideApply=true"
~~~

Configuration needing cleanup:

~~~yaml
syncOptions:
  - "ServerSideApply=true"
  - "ServerSideApply=false"
~~~

Do not treat the first/last position of conflicting strings as an implicit precedence rule. Option lookup code may not treat them as a unique-key map.

With annotations, do not repeat YAML keys:

~~~yaml
# Do not write two keys with the same name to hold two options
annotations:
  argocd.argoproj.io/sync-options: Prune=false
  argocd.argoproj.io/sync-options: PruneLast=true
~~~

Use a single combined string:

~~~yaml
annotations:
  argocd.argoproj.io/sync-options: Prune=false,PruneLast=true
~~~

Also do not use a YAML list as the annotation value. Kubernetes annotations are string key/value pairs; Argo CD parses the string contents per its option syntax.

Maintain consistent representation so diffs stay readable. When revoking, remove only the no-longer-needed item and keep other intentional items.

## 11. Placing Options at the Right Rendering Source

Manifests received by Argo CD can be generated across multiple layers:

| Source | Where Edits May Be Needed |
| --- | --- |
| Plain YAML | Resource `metadata.annotations` |
| Helm chart | Templates or values used by the chart to emit annotations |
| Kustomize | Patch targeting exact group/kind/name/namespace or matching source config |
| Multiple sources | Final object after merging sources |
| `ApplicationSet` | Template/inputs generating the Application spec |
| App-of-apps | Manifests or values of the parent generating child Applications |

Do not assume a values key named `annotations` is automatically propagated by every chart onto the intended resource. Read the template or rendered output.

With Kustomize, use a targeted patch if only one resource needs the option. Setting common annotations across an entire overlay can broaden an exception to many unassessed objects.

For example, the desired post-render intent is:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-settings
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
~~~

How that snippet is generated depends on the tooling; final verification remains the Application's target manifests at the right revision.

## 12. Reading Effective State Before Sync

Common inspection commands:

~~~shell
argocd app get scope-lab --app-namespace argocd -o yaml
argocd app manifests scope-lab --app-namespace argocd
argocd app diff scope-lab --app-namespace argocd
argocd app resources scope-lab --app-namespace argocd
~~~

If investigating a specific operation:

~~~shell
argocd app get scope-lab --app-namespace argocd --show-operation -o yaml
~~~

Distinguish the current spec from the snapshot/options of the operation under inspection. Editing policy after an operation has begun does not prove that operation switches all options to the new spec.

Resources removed from desired state leave only the live object for reading certain prune-related annotations. This is why protective annotations must be synced down before removing the manifest from source.

With `Replace`/`Force`, code in some versions also inspects live annotations. Removing from target is not enough to predict the next run if the option remains where the code reads it. Cross-check version behavior when revoking potentially recreating methods.

Permission note: reading or modifying Applications via the Argo CD API and reading/modifying workloads via `kubectl` use different permission paths and contexts.

## 13. Designing a Two-Scope Lab

The lab uses a dedicated Application and three ConfigMaps:

~~~text
Application: scope-lab
Namespace containing Application: argocd
Workload namespace: scope-lab

anchor: always remains in source
retained-settings: has Prune=false
temporary-settings: has no prune exception
~~~

The Application uses `CreateNamespace=true` in `syncOptions` to illustrate Application-level config. Only `retained-settings` carries an annotation to illustrate resource scope.

Conditions:

- Dedicated test repository and branch.
- Manual sync, no auto-sync or other CI acting concurrently.
- Project permits creating the namespace and ConfigMaps within scope.
- No unintended broad `Prune=false` or `Prune=confirm`.
- No `Force`/`Replace`, hooks, or data resources.
- The Application definition file sits outside the path it renders.

Do not use `Namespace`, `PVC`, `CRD`, or business `Secret` resources to test prune. This lesson deletes only a lab ConfigMap unused by any application.

Keep `anchor` in desired state so this scope exercise does not turn into an empty-application/`allowEmpty` exercise.

## 14. Lab Baseline Source

Source ConfigMap file:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: anchor
  namespace: scope-lab
data:
  purpose: sync-option-scope
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: retained-settings
  namespace: scope-lab
  annotations:
    argocd.argoproj.io/sync-options: Prune=false
data:
  lifecycle: retained-in-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: temporary-settings
  namespace: scope-lab
data:
  lifecycle: disposable-in-lab
~~~

Application configuration:

~~~yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: scope-lab
  syncPolicy:
    syncOptions:
      - "CreateNamespace=true"
~~~

This adds onto a complete Application already pointing to the right source. Do not omit existing `project`/`source` fields when updating.

Commit/push baseline, record revision, then inspect manifests and sync in the lab:

~~~shell
argocd app manifests scope-lab --app-namespace argocd
argocd app sync scope-lab --app-namespace argocd --prune=false --dry-run=false
kubectl -n scope-lab get configmaps
~~~

The sync command initiates a real operation. Check exit codes and operation results before treating the baseline as complete.

## 15. Verify the Annotation Is Present on Live

Before trying to remove resources from Git, inspect:

~~~shell
kubectl -n scope-lab get configmap retained-settings -o yaml
kubectl -n scope-lab get configmap temporary-settings -o yaml
argocd app get scope-lab --app-namespace argocd --show-operation -o yaml
~~~

Baseline should verify:

| Object | Result to Check |
| --- | --- |
| Application | `CreateNamespace=true` in `spec.syncPolicy.syncOptions` |
| Namespace | Exists via the lab's permitted creation method |
| `anchor` | Created and will remain in desired |
| `retained-settings` | Live annotation `Prune=false` is present |
| `temporary-settings` | No unintended protective exception |
| Operation | Right baseline revision, not dry-run |

You can record UIDs of both ConfigMaps to distinguish a retained resource from a newly recreated resource with the same name later.

Do not merely check the Git manifest and delete the file immediately. If the annotation has not been synced down to live, when the resource disappears from desired state the prune mechanism will not see the live annotation you expected.

The lesson must prove the pipeline source → rendered manifest → live annotation completed before testing deletion behavior.

## 16. Remove Two Resources from Desired and Preview

Edit the source to contain only `anchor`. Remove the manifests for `retained-settings` and `temporary-settings` from the path rendered by the Application; do not delete the namespace or the `Application` object.

Commit/push the new revision and read:

~~~shell
argocd app get scope-lab --app-namespace argocd --refresh
argocd app manifests scope-lab --app-namespace argocd
argocd app diff scope-lab --app-namespace argocd
~~~

Confirm target manifests contain only `anchor`. If either ConfigMap still appears, check charts, `kustomization`, directory recursion, or secondary sources.

Desired no longer has the two objects, while live still has them. An operation without prune will not delete anything. Do not conclude `Prune=false` is working just because you removed files in Git without running a pruning operation.

Before execution, record the identities of both prune candidates. Confirm they are the exact lab resources, have no consumers outside this lesson, and share no confusing names in other namespaces/clusters.

## 17. Prune Intentionally and Compare Outcomes

In the scoped lab Application, run:

~~~shell
argocd app sync scope-lab --app-namespace argocd --prune --dry-run=false
~~~

Read per-resource results and exit code. The CLI may report not yet `Synced` or still needing prune due to the intentionally retained resource; do not enable `Force` to silence that status.

Inspect:

~~~shell
kubectl -n scope-lab get configmap anchor -o yaml
kubectl -n scope-lab get configmap retained-settings -o yaml
kubectl -n scope-lab get configmap temporary-settings -o yaml
argocd app get scope-lab --app-namespace argocd --show-operation -o yaml
~~~

Expected results:

| Object | Expectation |
| --- | --- |
| `anchor` | Remains managed and present |
| `retained-settings` | Kept because annotation `Prune=false` is effective |
| `temporary-settings` | Pruned when deletion succeeds |
| Application | May remain `OutOfSync` due to resource still needing prune under comparison |
| Operation/resource message | Indicates which item was kept and why |

A `NotFound` message for `temporary-settings` is expected proof after a successful prune. If an object with the same name still exists, compare UID/timestamp to see if another component recreated it.

Documentation explains that keeping an object from pruning can leave the Application `OutOfSync`. Do not ignore all differences just to turn the lesson green; first explain the lifecycle your policy is requesting.

## 18. Why the Test Case Proves Scope Correctly

Both ConfigMaps belong to the same Application, same namespace, and were removed from desired together. The intentional difference is `retained-settings` carried the `Prune=false` annotation applied earlier.

If only `retained-settings` is kept, that is consistent evidence the resource exception acted narrowly in the test case. `CreateNamespace` on the Application served a different role: creating the destination namespace so resources have a place to exist.

If both are kept, hypotheses to check include:

- The operation did not enable prune or did not execute.
- The Application has a default `Prune=false`.
- `Prune=confirm` is awaiting confirmation.
- Deletion permissions or API failed.
- Both actually still exist in target.
- You are reading the wrong cluster or namespace.

If both were deleted, check whether the annotation on `retained-settings` was genuinely on live before deleting from source, had the exact key/value, and whether the resource was deleted by this operation or another actor.

Do not use a final observation alone to skip the prerequisite checks listed earlier.

## 19. Returning the Lab to a Consistent State

You can restore `retained-settings` back into desired state with its intentional annotation. After sync, it is no longer an excess resource just because it was previously retained.

If the goal is to revoke the exception and delete the lab ConfigMap, follow two explicit stages:

1. Return `retained-settings` to source, remove `Prune=false`, and sync while the resource is still in desired state.
2. Read live to confirm the protective option has been revoked.
3. Remove the resource from source again.
4. Inspect the candidate list and perform prune in the lab.
5. Verify the object is absent.

If the annotation key holds other options, remove only `Prune=false`. In this lesson the key held only one item, so the absence of the key is easy to observe.

Do not delete the whole namespace as a substitute for proving scope. That deletes many objects via namespace lifecycle and does not test per-resource prune behavior.

The final source should reflect the lab state you intend to keep; do not leave live patches or undocumented exceptions that could confuse later practitioners.

## 20. When Setting a `Prune` Default on the Application

In supported versions, a default can be set:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - "Prune=false"
~~~

This has a different scope from an annotation on `retained-settings`. Resources without an override are evaluated under the corresponding default.

Another supported exception can require confirmation:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: Prune=confirm
~~~

Do not treat this example as requiring another deletion exercise. It illustrates reading each value's meaning and how overrides are designed. Whether an operation has prune enabled, keep/confirm policies, and resource outcomes remain distinct parts.

Application-level `Prune` defaults and precedence can differ across Argo CD generations. If your running version does not support it, stick to verified resource annotations; do not add an unexecuted string and treat it as a protective layer.

Current code checks the resource option first before falling back to the default if no local value is present. [Handling `Prune` defaults and annotations](https://github.com/argoproj/argo-cd/blob/master/gitops-engine/pkg/sync/sync_context.go)

## 21. Revoking a Broad Option Requires Assessing New Resources

An Application-level option may have existed before the team added a new resource type. Over time, actual scope can become broader than when the configuration was first written.

When reviewing, ask:

| Question | Impact |
| --- | --- |
| Which new resources were added? | Are they receiving an unevaluated option? |
| Is the exception still needed? | Can it be narrowed or revoked? |
| Have tools/APIs been upgraded? | Semantics and compatibility may have changed |
| Are there conflicting options? | Plans become hard to predict |
| Do old live annotations remain? | Some behaviors may still be active |
| Where does the `ApplicationSet`/parent manage config? | Fix the authoritative source so it is not reverted |
| What is an in-flight operation using? | Do not confuse current spec with already-sent choices |

When moving from Application level down to resources, list the objects that genuinely need the option, re-render, and test remaining objects under normal methods.

When moving from resource up to Application level, treat it as expanding scope. Evaluate the full set of resources rather than copying a string from one object where it worked.

## 22. Diagnosing by Configuration Location

| Symptom | What to Check |
| --- | --- |
| Option has no effect | Are key, value, location, and supporting version right? |
| Only one resource needed it yet many were affected | Application-level option or broad operation flag |
| Application annotation did not change workloads | Are you confusing Application `metadata` with `spec.syncPolicy`? |
| Exception got overwritten | Helm/Kustomize source, `ApplicationSet`, or parent |
| Resource `false` did not override default `true` | Rule of that specific option, not a generic precedence |
| Removed from source yet object remains | Prune option, operation, permissions, and live annotations |
| Removed option yet old behavior persists | Operation options, live annotations, or another source |
| App remains `OutOfSync` after sync | Intentionally retained resource, drift, or remaining error |
| Wrong resources received annotation | Overly broad patch target or shared annotation template |
| Config saved by API yet ignored by controller | Invalid string or feature unsupported by version |

Start by reading the Application and rendered manifests at the exact revision. Then read the live resource and corresponding operation. Keeping those four sources of evidence in the same context prevents many wrong conclusions.

The lesson is complete when you can explain where an option lives, which actor manages it, which resources are affected, and how to verify after sync. Choosing clear scopes along with per-option rules keeps configuration maintainable as Applications and environments continue evolving.
