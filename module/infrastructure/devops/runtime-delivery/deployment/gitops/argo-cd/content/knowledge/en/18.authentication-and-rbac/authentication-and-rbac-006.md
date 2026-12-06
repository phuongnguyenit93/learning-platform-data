# Distinguishing Application View, Sync, Update, and Delete Permissions

## Objectives and Context

In Argo CD, viewing an Application, requesting a sync, modifying an Application's configuration, and deleting an Application are distinct permissions. They do not form a simple privilege ladder such as "being allowed to edit automatically allows syncing." Each action has its own target and impact path.

This lesson belongs to the Authentication and RBAC section of DEVOPS_ARGO_CD. You will design task-based policies, distinguish an Application CR from the resources it manages, and verify them using a lab ConfigMap with four separate identities.

Illustrative scenario:

~~~text
Project: rbac-lab
Application: rbac-demo
Application namespace: argocd
Workload namespace: rbac-permission-lab

Viewer   → read status/configuration
Syncer   → request applying desired state
Editor   → change Application spec
Deleter  → end Application lifecycle
~~~

You need to understand both direct permissions and the effects of automated mechanisms. Sync can prune resources. Update can trigger auto-sync. Thus an action name alone is insufficient to determine the final impact on the cluster.

## 1. Policy Syntax and the Right Target Object

Basic policy:

~~~text
p, <subject>, <resource>, <action>, <object>, <effect>
~~~

Example:

~~~text
p, lab-syncer, applications, sync, rbac-lab/rbac-demo, allow
~~~

| Component | Value | Meaning |
| --- | --- | --- |
| Subject | `lab-syncer` | User/account or policy principal |
| RBAC resource | `applications` | Argo CD API resource group |
| Action | `sync` | Action under evaluation |
| RBAC object | `rbac-lab/rbac-demo` | Project and Application name |
| Effect | `allow` | Permit when policy matches |

`rbac-lab` is the AppProject, not the workload namespace. `rbac-demo` is the Application name, not a Deployment or ConfigMap.

For Applications in namespaces other than the control plane under Applications in any namespace, the RBAC object includes the Application namespace, such as `<project>/<app-namespace>/<app-name>`. Check your instance configuration before applying patterns. [Argo CD Application-specific Policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#application-specific-policy).

### 1.1. Total permissions do not live in a single CSV line

An account can receive permissions from the default role, direct policies, role/group mappings, and relevant project roles. Adding one narrow policy does not narrow broad permissions granted elsewhere.

Before testing, know:

- The actual identity in use.
- `policy.default` and merged policies.
- The Application's project and namespace.
- Version and fine-grained inheritance settings.
- Any override, resource action, logs, or exec permissions.
- The Kubernetes credentials Argo CD uses for execution.

Do not use an admin account to prove regular users are restricted.

## 2. Four Core Permissions Do Not Imply One Another

| Action | Allows at the Application layer | Example operation | Does not automatically imply |
| --- | --- | --- | --- |
| `get` | Read info/status via corresponding API | `argocd app get` | Manual sync, editing spec, or deleting Application |
| `sync` | Request a sync operation | `argocd app sync` | Persistent spec edits or deleting Application CR |
| `update` | Update/patch Application | `argocd app set` | Manual sync as a separate action |
| `delete` | Delete Application | `argocd app delete` | Recreating Applications or arbitrary direct resource operations |

In practice, the CLI/API may also require `get` before performing an action. For example, the referenced Sync API fetches the Application with a `get` check before checking `sync` and other conditions. [Application API code](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go).

Hence a sync role typically includes `get` and `sync`. If you grant only `sync` and the CLI fails to read, inspect the specific action/object rather than adding a wildcard.

### 2.1. Create is a separate dimension

Someone with `update` cannot automatically create new Applications. Someone with `delete` cannot automatically rebuild a deleted CR. Creating Applications via API requires appropriate `create` permissions.

ApplicationSets can create Applications via a controller. Therefore, permissions to edit/create ApplicationSets and generator sources must also be reviewed; merely withholding direct Application `create` does not capture all CR creation paths.

## 3. View Permission: `get`

Example viewing a single Application:

~~~text
p, lab-viewer, applications, get, rbac-lab/rbac-demo, allow
~~~

This permission covers reading spec, sync/health status, operations, and appropriate observation APIs. It is useful for operations support without letting them trigger manual syncs or alter sources/destinations.

### 3.1. Viewing an Application differs from viewing logs or exec

Permission types to distinguish:

~~~text
applications, get
logs, get
exec, create
applications, action/<group>/<kind>/<action-name>
~~~

Application `get` does not by default grant a Pod terminal or restart actions. Starting in Argo CD 3.0, logs RBAC enforcement changed compared to some older versions. [RBAC changes when upgrading to 3.0](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/2.14-3.0/#fine-grained-rbac-for-application-update-and-delete-sub-resources).

Do not grant `exec` just to view status. If logs are needed, grant scoped `logs/get` and test it.

### 3.2. Dry-run sync still follows the sync path

Reading info or viewing diffs differs from `app sync --dry-run`. A dry-run sync still passes through the sync operation's authorization path; the word "dry-run" does not turn the operation into `get`.

Refresh can ask the controller to reconcile again. If auto-sync is configured, the controller may act per automated policy upon observing a new desired state. That is not proof that a user with `get` was granted the manual `sync` action.

## 4. Sync Permission: `sync`

Example:

~~~text
p, lab-syncer, applications, get, rbac-lab/rbac-demo, allow
p, lab-syncer, applications, sync, rbac-lab/rbac-demo, allow
~~~

This user can request synchronization under conditions allowed by the instance/Application. AppProject, sync windows, credentials, and admission still affect the outcome.

### 4.1. Sync can create, modify, and delete resources

An operation can:

- Create missing resources.
- Update existing resources.
- Prune excess resources when selected/allowed.
- Run hooks.
- Recreate resources via Force/Replace where applicable.
- Trigger external effects outside Kubernetes via hooks/controllers.

Therefore:

~~~text
Lacking applications, delete
does not mean every sync operation is unable to delete resources.
~~~

Application `delete` controls the API for deleting the Application. It is not a switch disabling prune, hooks, or recreate in every sync.

If preserving critical data/resources is required, coordinate Git review, resource policies, sync options, Kubernetes permissions, and lifecycle processes. Simply omitting `delete` from a sync role is insufficient.

### 4.2. Allowed sync revisions depend on configuration

Do not assume a sync-only user is always locked to the exact commit in spec.

In supported versions, the following setting requires `override` when syncing a revision different from the Application config:

~~~yaml
data:
  application.sync.requireOverridePrivilegeForRevisionSync: "true"
~~~

This setting lives in `argocd-cm`. When disabled or on versions without this mechanism, revision boundaries may differ. Read the live value and test on the exact release.

The `override` permission also relates to sending local manifests instead of the configured source. Do not grant it as a default part of a release role if the task does not need it. [Argo CD override action](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-override-action).

This is an instance-wide setting; changing it on a shared system requires assessing affected consumers.

### 4.3. Rollback and resource actions require separate evaluation

Dedicated rollback permission may be opt-in depending on version/configuration. When not enabled, rollback may continue using sync checks for compatibility.

Do not conclude that lacking a literal `rollback` action guarantees all rollbacks are blocked. Record the setting and verify in an appropriate lab.

Resource actions such as restarting a Deployment typically use actions shaped `action/<group>/<kind>/<action-name>`. This differs from syncing desired state again.

### 4.4. Deployments can still occur from other actors without `sync`

Controller auto-sync, Git modified by someone else, parent Applications, or other pipelines are separate impact paths.

If workloads update while a user lacks `sync`, inspect the operation initiator, revision, and automation policies before concluding RBAC was bypassed.

## 5. Update Permission: `update`

Example:

~~~text
p, lab-editor, applications, get, rbac-lab/rbac-demo, allow
p, lab-editor, applications, update, rbac-lab/rbac-demo, allow
~~~

This permission allows updating the Application via the corresponding API, such as changing target revision, Helm parameters, or sync policy within remaining validation constraints.

`argocd app set` modifies Application parameters/configuration; it is not merely a workload apply. [argocd app set reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_set/).

### 5.1. Editing spec and sending an operation are two distinct steps

When auto-sync is disabled:

~~~text
Editor changes targetRevision from SHA_A to SHA_B
→ Application spec changes
→ Controller may report OutOfSync
→ Workload does not necessarily change yet
→ Syncer sends operation
→ Resources are applied from SHA_B
~~~

This is the model used in the lab to separate `update` from manual `sync`. It assumes other automated paths are understood and controlled.

### 5.2. Update can lead to indirect deployment

Someone with `update` can modify source-related fields or sync policy within API/project limits. If auto-sync becomes active, a spec change can cause the controller to deploy without that user sending a manual sync.

Hence:

~~~text
Lacking applications, sync
does not prove someone with broad update cannot influence deployments.
~~~

If the requirement is "edit only one parameter, cannot change source or enable auto-sync," the standard `update` action is not a field-level ACL for every JSON pointer. Declarative sources, workflows, or additional controls are needed.

`update/*` in fine-grained resource RBAC also does not mean editing only one field of `Application.spec`. It governs managed resources, covered in section 7.

### 5.3. Update must account for owning source and project

Applications managed by an ApplicationSet or parent app can be overwritten after live edits. Edit templates/manifests in the right source for persistent changes.

Changing AppProject also involves permissions and policies of the target project. `update` is not an automatic right to bypass source/destination checks.

## 6. Delete Permission: `delete`

Example:

~~~text
p, lab-deleter, applications, get, rbac-lab/rbac-demo, allow
p, lab-deleter, applications, delete, rbac-lab/rbac-demo, allow
~~~

This is permission to submit an Application deletion request. The effect on workloads depends on cascade selection and finalizers.

### 6.1. Cascade and non-cascade have different outcomes

~~~powershell
argocd app delete rbac-demo --cascade=true --propagation-policy foreground --argocd-context lab-deleter
~~~

can lead the controller to clean up resources managed by the Application.

~~~powershell
argocd app delete rbac-demo --cascade=false --argocd-context lab-deleter
~~~

expresses intent to delete the Application while keeping resources via the non-cascade mechanism. The Argo CD API handles the corresponding resources finalizer prior to deletion.

These are two alternatives; do not run them back-to-back on the same Application. [Argo CD App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Lacking a separate `update` role does not mean the delete API path cannot adjust internal finalizers required by the deletion mode. Authorization is evaluated by API and controller responsibilities, not a list of Kubernetes verbs the user must hold directly.

### 6.2. Deleting an Application can still trigger workload deletion

When cascading, Application deletion triggers controller cleanup. Do not assume each cleaned-up resource also requires the user to hold direct fine-grained delete policies.

This differs from selecting a single Pod/Deployment in the resource tree and deleting that resource individually. Those two authorization paths must be kept distinct.

### 6.3. Delete does not recreate or recover data

Someone with `delete` does not automatically have `create` to rebuild a deleted CR. Cascaded resources do not reappear by changing roles or closing a dialog.

If Git/generators still declare the Application should exist, another controller may recreate the CR. Decommissioning requires handling the owning source and data, not just granting `delete` and deleting live.

## 7. Application Differs from Application Resources

Suppose `rbac-lab/rbac-demo` manages a Deployment and ConfigMap in namespace `rbac-permission-lab`.

~~~text
Change Application.spec.source.targetRevision
→ update on Application

Patch live Deployment from resource tree
→ update/<group>/<kind>/<namespace>/<name>

Delete single Pod from resource tree
→ delete/<group>/<kind>/<namespace>/<name>
~~~

### 7.1. Fine-grained defaults since v3

Starting in Argo CD 3.0, Application-level `update`/`delete` by default do not automatically grant direct `update`/`delete` on all managed resources.

Detailed action format:

~~~text
<action>/<group>/<kind>/<namespace>/<name>
~~~

Example allowing only Pod deletion in one Application:

~~~text
p, pod-maintainer, applications, get, rbac-lab/rbac-demo, allow
p, pod-maintainer, applications, delete/*/Pod/rbac-permission-lab/*, rbac-lab/rbac-demo, allow
~~~

This permission does not allow deleting the Application. With an empty core API group, specific actions can have two consecutive slashes like `delete//Pod/...`.

Prior to v3 or when restoring legacy inheritance behavior:

~~~yaml
data:
  server.rbac.disableApplicationFineGrainedRBACInheritance: "false"
~~~

Application-level allow `update`/`delete` may apply to sub-resources. In that case, a fine-grained deny might not achieve its goal if an Application-level allow was already accepted.

Inspect the setting in `argocd-cm` and the running release, not just the policy CSV. [Upgrade guide 2.14 → 3.0](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/2.14-3.0/#fine-grained-rbac-for-application-update-and-delete-sub-resources).

### 7.2. RBAC glob does not treat slashes as separators

Overly short patterns can match more positions than expected. Write full group/kind/namespace/name and test out-of-scope values too.

Example:

~~~text
delete/*/Pod/rbac-permission-lab/*
~~~

Do not apply `sourceRepos` pattern rules to assume RBAC glob behaves identically. One positive match does not prove a pattern does not over-match.

### 7.3. Editing live resources does not edit Git

Deleting a Pod does not delete the Deployment or Git manifest; Kubernetes can create a replacement Pod.

Patching a live resource can create drift that self-heal or a subsequent sync overwrites with desired state. Determine whether the operation is for temporary diagnostics, incident mitigation, or a permanent change.

## 8. Designing Four Task-Based Roles

Sample configuration snippet:

~~~yaml
data:
  policy.application-rights-lab.csv: |
    p, lab-viewer, applications, get, rbac-lab/rbac-demo, allow

    p, lab-syncer, applications, get, rbac-lab/rbac-demo, allow
    p, lab-syncer, applications, sync, rbac-lab/rbac-demo, allow

    p, lab-editor, applications, get, rbac-lab/rbac-demo, allow
    p, lab-editor, applications, update, rbac-lab/rbac-demo, allow

    p, lab-deleter, applications, get, rbac-lab/rbac-demo, allow
    p, lab-deleter, applications, delete, rbac-lab/rbac-demo, allow
~~~

Merge into `argocd-rbac-cm`; do not replace the entire ConfigMap. The subjects can be prepared lab local accounts; with SSO, use real identities/mappings.

| Identity | `get` | `sync` | `update` Application | `delete` Application |
| --- | --- | --- | --- | --- |
| `lab-viewer` | Yes | No | No | No |
| `lab-syncer` | Yes | Yes | No | No |
| `lab-editor` | Yes | No | Yes | No |
| `lab-deleter` | Yes | No | No | Yes |

This is a matrix of direct API actions under lab conditions. It does not capture indirect effects such as `update` triggering auto-sync or cascading `delete`.

Permissions for `create`, `logs`, `exec`, resource actions, `override`, `rollback`, managed-resource update/delete, and connection entry administration must be decided separately. Do not add `applications, *` just because a task is poorly defined.

## 9. Practice with Two Revisions

### 9.1. Prerequisites

| Component | Lab value |
| --- | --- |
| Argo CD contexts | `lab-viewer`, `lab-syncer`, `lab-editor`, `lab-deleter` |
| Admin context | `lab-admin` |
| Kubernetes context | `lab-k8s` |
| Project/Application | `rbac-lab/rbac-demo` |
| Workload namespace | `rbac-permission-lab` |

Four contexts use four identities with exact policies. Do not let a token environment variable for one user override another context. Verify identities and default permissions before interpreting results.

The Application is standalone and not overwritten by an AppSet/parent app. Auto-sync is off, with no hooks, Force/Replace, or real data. The project only permits the lab source, lab namespace, and ConfigMaps.

The workload namespace is pre-created by an administrator outside the Application's manifest set.

### 9.2. Prepare two commits

Commit `SHA_A` of path `rbac-demo`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: rbac-marker
  namespace: rbac-permission-lab
data:
  revision: A
~~~

Commit `SHA_B` only changes:

~~~yaml
data:
  revision: B
~~~

Use full SHAs, keep ConfigMap coordinates identical, and do not use a branch that continues changing during testing.

Lab Project:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: rbac-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/lab/argocd-permissions.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: rbac-permission-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
~~~

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: rbac-demo
  namespace: argocd
spec:
  project: rbac-lab
  source:
    repoURL: https://git.example.com/lab/argocd-permissions.git
    targetRevision: REPLACE_WITH_SHA_A
    path: rbac-demo
  destination:
    server: https://kubernetes.default.svc
    namespace: rbac-permission-lab
~~~

Replace with real URL/SHA. No `automated` section. An administrator creates/syncs baseline A and saves the UIDs of the Application and ConfigMap.

### 9.3. Query permissions for each identity

~~~powershell
argocd account can-i get applications rbac-lab/rbac-demo --argocd-context lab-viewer
argocd account can-i sync applications rbac-lab/rbac-demo --argocd-context lab-viewer
argocd account can-i update applications rbac-lab/rbac-demo --argocd-context lab-viewer
argocd account can-i delete applications rbac-lab/rbac-demo --argocd-context lab-viewer
~~~

Repeat for the other three contexts and compare with the matrix in section 8. Record yes/no results along with the identity, not just the final exit code.

`can-i` checks the queried authorization tuple without running full endpoint validation or checking manifests/destinations. With fine-grained inheritance, inspect the actual resource API path when concluding permission to execute an operation.

### 9.4. Viewer can read, but sync is denied

~~~powershell
argocd app get rbac-demo --argocd-context lab-viewer
if ($LASTEXITCODE -ne 0) { throw 'Viewer failed to read Application' }

$viewerSyncOutput = argocd app sync rbac-demo --prune=false --dry-run=false --argocd-context lab-viewer 2>&1
$viewerSyncExit = $LASTEXITCODE
$viewerSyncOutput
if ($viewerSyncExit -eq 0) { throw 'Viewer synced outside design matrix' }
~~~

Read the message to confirm the `sync` action was denied by RBAC. A network/token error does not prove a valid negative test.

### 9.5. Syncer can sync, but cannot change spec

~~~powershell
argocd app sync rbac-demo --prune=false --dry-run=false --argocd-context lab-syncer
if ($LASTEXITCODE -ne 0) { throw 'Syncer failed to execute valid task' }
~~~

Replace the placeholder with actual `SHA_B` before running:

~~~powershell
$syncerSetOutput = argocd app set rbac-demo --revision REPLACE_WITH_SHA_B --argocd-context lab-syncer 2>&1
$syncerSetExit = $LASTEXITCODE
$syncerSetOutput
if ($syncerSetExit -eq 0) { throw 'Syncer edited spec outside design' }
~~~

An administrator reads live `targetRevision` and confirms it remains `SHA_A`. If it unexpectedly succeeds, stop to inspect total effective permissions.

This tests updating spec, which differs from specifying a revision for a single sync. Do not use this result to infer whether the revision override setting is enabled.

### 9.6. Editor changes spec, but workload does not change yet

~~~powershell
argocd app set rbac-demo --revision REPLACE_WITH_SHA_B --argocd-context lab-editor
if ($LASTEXITCODE -ne 0) { throw 'Editor failed to edit lab spec' }

argocd app get rbac-demo --refresh --argocd-context lab-editor
if ($LASTEXITCODE -ne 0) { throw 'Editor failed to read Application after update' }
~~~

An administrator verifies:

- Spec `targetRevision` is `SHA_B`.
- Auto-sync remains off.
- Live ConfigMap still has revision A.
- No automated/external operation just deployed B.

Editor attempting to sync must be denied:

~~~powershell
$editorSyncOutput = argocd app sync rbac-demo --prune=false --dry-run=false --argocd-context lab-editor 2>&1
$editorSyncExit = $LASTEXITCODE
$editorSyncOutput
if ($editorSyncExit -eq 0) { throw 'Editor synced outside design matrix' }
~~~

Do not turn on auto-sync during the test. The goal is separating `update` from manual `sync` under defined conditions.

### 9.7. Syncer applies configured revision B

~~~powershell
argocd app sync rbac-demo --prune=false --dry-run=false --argocd-context lab-syncer
if ($LASTEXITCODE -ne 0) { throw 'Failed to sync revision B' }

$rawMarker = kubectl --context lab-k8s -n rbac-permission-lab get configmap rbac-marker -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read marker' }

$marker = $rawMarker | ConvertFrom-Json
if ($marker.data.revision -ne 'B') { throw 'Marker does not yet reflect revision B' }
$markerUidBeforeDelete = $marker.metadata.uid
~~~

Cross-check the operation revision against `SHA_B`. Same name does not prove the resource wasn't recreated, so keep the UID for the final step.

In a real GitOps environment, durable changes must go into the right declarative source. The lab uses a standalone Application to isolate actions; upon completion, store desired config or clean up within scope.

### 9.8. Deleter deletes CR non-cascading

Run only after the previous tests:

~~~powershell
argocd app delete rbac-demo --cascade=false --argocd-context lab-deleter
if ($LASTEXITCODE -ne 0) { throw 'Lab Application deletion request failed' }
~~~

Administrator reads back:

~~~powershell
$appRemaining = kubectl --context lab-k8s -n argocd get application rbac-demo --ignore-not-found -o name
if ($LASTEXITCODE -ne 0) { throw 'Failed to check Application after deletion' }

$rawKeptMarker = kubectl --context lab-k8s -n rbac-permission-lab get configmap rbac-marker -o json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read preserved resource' }

$keptMarker = $rawKeptMarker | ConvertFrom-Json
if ($appRemaining) { throw 'Application still exists; inspect status and finalizers' }
if ($keptMarker.metadata.uid -ne $markerUidBeforeDelete) { throw 'Marker UID changed unexpectedly' }
if ($keptMarker.data.revision -ne 'B') { throw 'Marker data is incorrect' }
~~~

Expect the Application to be gone once deletion finishes, while the marker retains the same UID and data B. If another finalizer remains, inspect the cause rather than assuming the API completed immediately.

This result proves Application `delete` and non-cascade in the lab. It does not prove the deleter cannot affect workloads when choosing cascade in another scenario.

Do not use cascade on real applications to test a matrix. Only practice on controlled lab resources.

### 9.9. Evidence table

| Evidence | What it proves |
| --- | --- |
| Viewer `get` succeeds, `sync` blocked by RBAC | `get` differs from `sync` |
| Syncer can `sync`, `app set` blocked | `sync` differs from `update` spec |
| Editor changes spec to B, live remains A with auto-sync off | `update` is not manual `sync` |
| Syncer then applies B | Operation follows configured input |
| Deleter deletes CR non-cascading, marker keeps UID | `delete` has resource lifecycle options |
| Settings/default role/release recorded | Conclusion has clear config conditions |

## 10. Other Layers That Change Outcomes

### 10.1. Direct Kubernetes and core mode

Someone with an appropriate kubeconfig can use `kubectl` to edit/delete Application CRs or workloads through a path separate from the Argo CD API.

`argocd --core` uses the direct Kubernetes model. Do not use it in the lab to verify Argo CD API RBAC.

If an operation succeeds outside the matrix, record the exact tool, mode, token/context, and API before concluding the policy failed.

### 10.2. Git and automated controllers

Someone without `sync` can edit Git while the controller auto-syncs per enabled policy. Someone without direct `update` can influence the source generating an Application.

You must document who edits desired state, who picks revisions, who sends operations, and which credentials the controller uses. A single API action does not capture the whole permission model.

### 10.3. Project, sync window, and admission

`can-i sync` returning yes does not guarantee an operation executes. A project can block source/destination/resource; a window blocks timing; Kubernetes RBAC/admission rejects the apply.

Conversely, a failed sync does not prove the `sync` action is missing. Read the error and operation to identify the layer.

## 11. Troubleshooting and Policy Design

| Scenario | How to analyze |
| --- | --- |
| Has `sync` but CLI cannot read app | `get`, `project/namespace/app` object, and identity |
| Can view app but cannot see logs | `logs/get`, default role, and version |
| Has `update` but workload has not changed | Spec, auto-sync, diff, and operation |
| Lacks `sync` yet workload updates | Auto-sync, Git/parent/AppSet, and initiator |
| Lacks `delete` yet resource is deleted | Prune, hooks, recreate, owner/namespace, or another controller |
| Can delete app but cannot delete individual Pod | v3 fine-grained default and resource action |
| Pod deny ineffective when app `delete` exists | Inheritance setting and other broad policies |
| Has `update/*` but cannot edit Application spec | Resource action differs from Application-level `update` |
| `can-i` allows but API rejects | Validation/project/window/backend or tuple does not match endpoint |
| Deleted app reappears | Generating source still declares the CR exists |

A good policy starts from the task:

~~~text
Read the right application
Sync within governed sources/revisions
Edit config per defined workflow
Delete per lifecycle and data decisions
~~~

Only then select actions/objects. Do not use wildcards as a substitute for an unclear task.

## 12. Self-Check and Completion Criteria

**Does having `update` imply `sync`?**

Not automatically at the API action level. However, `update` can lead to deployment via auto-sync or configuration changes, so the workflow must be evaluated.

**Without `delete`, is `sync` guaranteed never to delete resources?**

No. Prune, hooks, or recreate can delete resources during a sync operation.

**Is deleting an Application the same as deleting a Pod in the resource tree?**

No. Those are two different API paths and lifecycles; fine-grained behavior must be evaluated per version and settings.

**Does Application `get` grant `exec`?**

Not by default. Logs, exec, and resource actions have separate permissions.

**Is `sync` locked to `targetRevision` in every version?**

Do not assume so. Check the revision override setting, `override` permission, auto-sync, and version API behavior.

**Does `can-i` returning yes prove the workload will deploy?**

No. That is tuple authorization; project, validation, windows, and backend remain.

You have completed the lesson when you:

- Distinguish `get`/`sync`/`update`/`delete` at the Application level.
- Write RBAC objects with accurate `project/namespace/name`.
- Explain indirect effects of `sync`, `update`, and cascade.
- Separate Application permissions from fine-grained resource permissions.
- Record inheritance/override settings and release version.
- Verify four identities using positive/negative lab tests.
- Read errors by layer instead of opening wildcards to fix them.
- Recognize Kubernetes/Git/controller paths outside the API operation under test.

Application permissions must be designed around real actions and lifecycles. Separating `get`, `sync`, `update`, and `delete` is effective when paired with AppProjects, governed Git sources, and test evidence across the exact identity, version, and automation settings.