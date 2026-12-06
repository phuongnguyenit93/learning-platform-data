# Controlling Application Creation, Update, and Deletion with applicationsSync

The ApplicationSet controller computes the desired set of Applications from generators and templates, then reconciles them against the Applications it manages. Not every environment wants the controller performing creation, updates, and deletion immediately whenever a source changes.

`applicationsSync` lets you choose which group of operations may be performed on **Application CRs**. It controls the relationship between the generator and generated Applications; it must be distinguished from automated sync, workload pruning, and deletion paths through ownership relationships.

This lesson belongs to the **ApplicationSet Operations** chapter of the **DEVOPS_ARGO_CD** module. It guides you on selecting modes, determining the effective policy, observing withheld changes, and practicing all four modes in a narrow lab scope.

## 1. Which Layer Does applicationsSync Affect?

There are two main management loops:

```mermaid
flowchart LR
    G[Generator and template] --> S[ApplicationSet controller]
    S -->|Create, update, delete Application per policy| A[Application CR]
    A --> C[Application controller]
    C -->|Reconcile and sync workload| W[Deployment, Service, ConfigMap...]
```

`applicationsSync` governs the ApplicationSet → Application path. The Application's sync policy and cluster permissions govern the corresponding workload deployment loop.

### Two Fields Named syncPolicy with Different Roles

```yaml
spec:
  syncPolicy:
    applicationsSync: create-update
  template:
    spec:
      syncPolicy:
        automated:
          enabled: false
```

In the snippet above:

| Field | Controlled Object |
|---|---|
| `spec.syncPolicy.applicationsSync` | Applications managed by the ApplicationSet controller |
| `spec.template.spec.syncPolicy.automated` | Sync policy generated into the Application, governing the workload |

Placing `applicationsSync` inside `template.spec.syncPolicy` is not how ApplicationSet policy is configured.

### Do Not Use the Word "sync" to Assume the Whole System Is Synchronized

An `applicationsSync` value of `sync` means the controller is allowed to create, update, and delete Applications to match the desired set. It does not enable automated workload sync and does not prove every Application is Healthy.

Conversely, an Application with auto-sync enabled can continue deploying its tracked source even when the ApplicationSet is not updating that Application's spec.

## 2. The Four Modes and Operation Matrix

During normal ApplicationSet reconciliation:

| `applicationsSync` | Create New Applications | Update Managed Applications | Delete Applications Leaving Desired Set |
|---|---|---|---|
| `sync` | Yes | Yes | Yes |
| `create-only` | Yes | No | No |
| `create-update` | Yes | Yes | No |
| `create-delete` | Yes | No | Yes |

Every mode in the table allows creating new apps when prerequisites are met. There is no "no-create, no-update, no-delete" mode among these four options.

The options and their meanings are described in [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

### Prerequisites Still Apply

"Yes" in the table does not bypass generator errors, duplicate names, missing projects, Kubernetes permissions, or other validations. If an app does not appear, you must identify which layer is blocking it.

"No" describes controller operations restricted in this loop, not a Kubernetes API-wide deny for all identities.

### Not a Content Approval Mechanism

`create-update` can guard against deletions caused by a shrinking generated set, but it does not require a second reviewer to approve every update. `sync` can permit full operations within a controlled Git workflow.

Review/merge permissions, ApplicationSet edit permissions, and API access must be designed separately for your organization.

## 3. create-only: Creates New Apps, Preserves Existing Specs

This mode suits cases where you want the generator to create initial Applications without modifying or deleting existing managed Applications.

Example:

```yaml
spec:
  syncPolicy:
    applicationsSync: create-only
```

### Changes That Are Withheld

If app A already exists and the template changes `targetRevision`, `destination`, or annotations, this policy prevents the normal push of those updates into A.

If a new app C with a fresh identity is added to the generator, C can still be created using the configuration rendered at creation time. C and A may therefore run different generations of the template.

### create-only Does Not Freeze Workloads

Suppose A still tracks `targetRevision: main` with auto-sync enabled. Workload changes on `main` can still be reconciled by the Application controller without the ApplicationSet editing A's spec.

Even when auto-sync is off, anyone with sync permissions can trigger a sync operation on A. Stopping deployments requires controls at the appropriate layer, not just switching `applicationsSync`.

### Not a Mechanism to Disable Name-Based Recreation

If an Application is deleted by another path while the generator still desires that name, a policy with create permission can recreate the app. The new object receives a new UID even though its name remains the same.

Do not treat `create-only` as a guarantee that an app's identity will never change. Keep the desired source and other operational paths under control.

## 4. create-update: Allows Configuration Changes, Keeps Apps Leaving the Generated Set

Example:

```yaml
spec:
  syncPolicy:
    applicationsSync: create-update
```

The controller may create/update Applications, but does not proactively delete an app just because it no longer appears in the desired generator set during normal reconciliation.

### Behavior When Files, PRs, or Selectors Disappear

A removed registration file, a PR no longer matching a filter, or a cluster leaving a selector can stop an app from being generated. With `create-update` in effect, the existing app is retained rather than deleted over that discrepancy.

This provides a control window for the owner to evaluate retirement, not a complete handoff plan.

### Retained Apps Can Continue Operating

App B, though no longer in the generated set, retains its current spec, source, and sync policy. It can continue reconciling its own workload under its existing settings.

Do not equate "retained" with "stopped," "ownerless," or "unrelated to the ApplicationSet." Inspect `ownerReferences` and the live inventory.

### Track Apps Retained Outside the Desired Set

Reports should distinguish the set currently generated by generators from the set of Applications still owned by the ApplicationSet. Looking only at a single app count in the UI may hide apps that left the inputs yet are still running.

Owners must decide whether to resume management, hand off, or clean up via a separate workflow. Do not let `create-update` become an accumulation bin for apps no one remembers why they exist.

## 5. create-delete and sync

### create-delete Keeps Existing App Configs While Allowing Member Removal

```yaml
spec:
  syncPolicy:
    applicationsSync: create-delete
```

If the template changes an annotation on A while A remains in the desired set, that update is not applied through the normal path. If B leaves the desired set, the controller is allowed to delete B.

This mode fits membership management scenarios where existing app configs should intentionally stay intact. It can still lead to workload deletion when an app is deleted and the corresponding lifecycle permits it.

Do not pick `create-delete` just because it sounds like a low-change mode; it carries delete authority that `create-update` lacks.

### sync Allows Full Operations Matching the Desired Set

```yaml
spec:
  syncPolicy:
    applicationsSync: sync
```

The controller can create new apps, update existing app configurations, and delete apps that have left the generated set. This is the full generator → Application behavior when the effective policy allows it.

It still requires reviewed sources, accurate generator scopes, and a lifecycle plan. An empty pattern or bad filter can alter the desired set across many apps.

### Changing App Names Requires Special Attention

If a naming formula changes from `A` to `A-v2`, the controller may see a new app and an old app leaving the set, rather than an in-place rename.

| Policy | Observable Outcome on Name Change |
|---|---|
| `create-only` | Creates new name, keeps old name |
| `create-update` | Creates new name, keeps old name |
| `create-delete` | Creates new name, has authority to delete old name |
| `sync` | Creates new name, has authority to delete old name |

Check underlying resource identity: two differently named Applications can still render the exact same Deployment/ConfigMap.

## 6. Effective Policy: Controller and ApplicationSet

The ApplicationSet controller has a process-level policy; each ApplicationSet can also set `spec.syncPolicy.applicationsSync`. Whether the per-ApplicationSet field takes effect depends on whether controller overrides are allowed.

A clear policy resolution model:

```text
If ApplicationSet specifies its own policy AND override is allowed:
    use that ApplicationSet's policy
Else:
    use the resolved controller policy
```

Current policy selection code expresses this relationship in [Policy selection implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/utils/policy.go).

### Example Table with Defined Process Settings

| Controller Policy | Effective Override | Per-Set Policy | Selected Result |
|---|---|---|---|
| `sync` | `false` | `create-only` | `sync` |
| `sync` | `true` | `create-only` | `create-only` |
| `create-update` | `false` | `sync` | `create-update` |
| `create-update` | `true` | `sync` | `sync` |
| `create-only` | `true` | unset | `create-only` |

Override does not mean "restrict-only delegation." When enabled and a per-set policy is chosen, it can open up operations that the controller policy forbade in other cases.

### Do Not Assume One Override Default Across All Versions

Some guides describe override as disabled by default when a controller policy is set. Current startup code also distinguishes an empty controller policy from an explicitly set one: an empty value may default to allowing per-ApplicationSet policies; explicit env vars/args and version affect the outcome.

Inspect [Controller startup policy flags](https://raw.githubusercontent.com/argoproj/argo-cd/stable/cmd/argocd-applicationset-controller/commands/applicationset_controller.go), then check your actual installation. Never read an empty ConfigMap alone and assume the final policy.

### Declare Explicitly in the Lab to Avoid Ambiguity

For a dedicated lab instance, administrators can explicitly configure:

```yaml
data:
  applicationsetcontroller.policy: "sync"
  applicationsetcontroller.enable.policy.override: "true"
```

This is a key fragment inside a managed `argocd-cmd-params-cm` source, not a full ConfigMap meant to overwrite all other settings. Mapping/reloading depends on your actual Helm/operator/manifests setup. [argocd-cmd-params-cm example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cmd-params-cm-yaml/).

Do not enable overrides across an entire shared instance just so one team can pick its own policy without first reviewing who has permission to edit other ApplicationSets.

## 7. Distinguishing from Dry-Run, Ignore Differences, and Auto-Sync

| Mechanism | Question It Solves |
|---|---|
| `applicationsSync` | Which group of create/update/delete Application actions may the controller perform? |
| Controller dry-run | Are controller changes actually written in that mode? |
| `ignoreApplicationDifferences` | Which fields are ignored during Application comparison/update per config? |
| Application automated sync | Should the workload sync automatically from the Application's source? |
| Workload prune | How are live resources no longer in the desired workload handled during sync? |
| `preserveResourcesOnDeletion` | Policy governing workload retention when an Application is deleted |

### create-only Is Not Dry-Run

`create-only` still creates new Applications. If a new Application includes auto-sync in its template, that creation can trigger workload deployment.

To inspect output safely, use an appropriate preview or validation instance. Do not switch policy to `create-only` and call it "no-mutation."

### create-only Is Not Ignoring a Single Field

If you only want to temporarily allow intentional drift on a specific field, `ignoreApplicationDifferences` may fit better than blocking all Application updates. However, that mechanism has its own patch/list rules and ownership semantics to understand.

This lesson uses a small annotation to observe operation groups rather than ignoring whole source/destination blocks to bypass reconciliation.

### Disabling Auto-Sync in the Template May Not Reach the App

If `applicationsSync` currently blocks updates, changing `template.spec.syncPolicy.automated` may not update running Applications. Read live fields and the actual management path before concluding auto-sync has stopped.

Argo CD documents automated sync at the Application layer separately. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 8. Generator-Based Deletion vs. Deleting the Parent ApplicationSet

Multiple deletion paths must be distinguished:

```text
1. App leaves desired set → ApplicationSet controller considers deleting it
2. User/automation deletes the Application directly
3. Parent ApplicationSet is deleted → ownership / garbage collection relationship
4. Workload is deleted via sync prune, Kubernetes API, or other cascade
```

`applicationsSync` controls the normal ApplicationSet reconciliation path, not all of the paths listed above.

### OwnerReferences and Finalizers Must Be Read Together

Applications generated by an ApplicationSet typically carry `ownerReferences` pointing to the parent. Applications may also carry finalizers to clean up resources upon deletion. Kubernetes garbage collection and Argo CD cleanup are related mechanisms, not a single step. [Kubernetes Garbage Collection](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

A policy preventing controller deletion due to generator drift does not guarantee Application retention across all propagation policies if the parent is deleted.

### Protecting Children on Parent Deletion Requires a Dedicated Plan

The documentation provides separate instructions for keeping apps when deleting an ApplicationSet, including suitable finalizers/cascade paths and deletion-method caveats. Read the exact version docs and test in a lab before using on real resources.

Do not attempt deleting a parent in a lab serving real data just to prove `create-update` is "safe." The lab exercises below test generator drift while keeping the parent ApplicationSet alive.

### preserveResourcesOnDeletion Does Not Mean Keeping the Application

A policy that retains workloads when an Application is deleted differs from retaining the Application CR itself. When changing preservation settings, inspect live metadata/finalizers and the authoritative source managing them; do not assume toggling a boolean instantly completes every transition on existing objects.

These relationships are described in [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

## 9. Preview and Inventory Before Changing Policy

Before moving from a restrictive mode to a more permissive one, classify the backlog:

```text
New apps that will be created:
Existing apps whose template/spec has diverged:
Apps that left the desired set but are still retained:
New/old names that might target the same workload:
Currently running operations and auto-sync settings:
Resources/data that must be retained if apps are deleted:
```

### Switching to sync Can Execute Accumulated Drift

If `create-update` kept B outside the generated set for several days and you then switch to `sync`, B becomes eligible for deletion. If `create-only` held A on an old spec, switching to an update-permitting mode can apply many accumulated changes at once.

A new policy does not affect only the next commit. It can immediately act on pre-existing discrepancies between desired sources and live Applications.

### Preview Describes Desired Output, Not Guaranteed Writes

Version-appropriate command:

```bash
argocd appset generate policy-lab.yaml -o yaml
```

The output shows how the template wants to generate Applications. Policies can still block pushing the new spec to existing objects, so you must compare against live objects and effective controller configuration. [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Do not treat a rendered preview showing marker `v3` as proof that existing Applications received `v3`.

### Do Not Rely Solely on a Green Condition

Conditions report processing results as evaluated by the controller. When a policy withholds changes, inspect the actual live spec/metadata and identity set to know what was actually written.

The goal is executing the chosen operation set accurately, not forcing every app to match the template at all costs.

## 10. Lab: Preparing Two Applications Without Syncing Workloads

Use a dedicated practice instance. The lab administrator has verified that per-ApplicationSet overrides are effective, the controller is not in dry-run mode, and no special strategy alters the test.

Prepare namespace `applications-sync-lab`, a dedicated repository, and a project allowing only ConfigMaps in that namespace. Do not use live production apps or data.

Project:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: applications-sync-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/applications-sync-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: applications-sync-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

The repository has three paths—`workloads/a`, `workloads/b`, and `workloads/c`—each containing a distinct ConfigMap such as `a-settings`, `b-settings`, and `c-settings`. They do not share management of the same resource identity.

Example workload A:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: a-settings
  namespace: applications-sync-lab
data:
  release: v1
```

Commit and push the source before creating the ApplicationSet. Do not sync B or C during Application deletion checks so the exercise focuses on CRs without cleaning up deployed workloads.

### Initial ApplicationSet

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: applications-sync-policy-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  syncPolicy:
    applicationsSync: create-update
  generators:
    - list:
        elements:
          - appId: a
            marker: v1
          - appId: b
            marker: v1
  template:
    metadata:
      name: 'policy-{{.appId}}'
      labels:
        lesson: applications-sync-policy
      annotations:
        example.com/template-marker: '{{.marker}}'
    spec:
      project: applications-sync-lab
      source:
        repoURL: https://git.example.com/training/applications-sync-labs.git
        targetRevision: main
        path: 'workloads/{{.appId}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: applications-sync-lab
```

Replace placeholder URLs consistently. Automated sync is absent from the template. The marker is an annotation on the Application used to measure update operations independently of the workload.

Submit the manifest through the lab management source, then inspect:

```bash
kubectl get applicationset applications-sync-policy-lab -n argocd -o yaml
kubectl get application policy-a -n argocd -o yaml
kubectl get application policy-b -n argocd -o yaml
```

Record UIDs, `ownerReferences`, finalizers, markers, and sync policies for both apps. The baseline should have A and B at marker `v1`.

## 11. Lab: Verifying create-update and create-only

All changes below are edited in the ApplicationSet source, previewed, and applied properly to the lab. Do not patch child Applications manually to simulate results.

### 11.1. Updates Are Allowed Under create-update

Keep both elements and change A's marker to `v2`. After reconciliation, `policy-a` should receive marker `v2` with its UID preserved; B remains at `v1`.

If A does not change, check generation/reconcile, effective policy, dry-run, and ignored-field configs before concluding `create-update` isn't working.

### 11.2. Remove B from the Generator While Keeping B Live

Still on `create-update`, remove element B so the desired set contains only A. Expect B to remain alive in the cluster after a successful reconcile cycle.

Record clearly: "B is no longer generated yet remains live"; do not describe it as stopped or having handed off ownership. Keep the parent ApplicationSet alive during this test.

### 11.3. create-only Blocks Updates Yet Still Creates C

Change `applicationsSync` to `create-only`. The desired source now contains:

```yaml
elements:
  - appId: a
    marker: v3
  - appId: c
    marker: v3
```

Expected state after reconciliation:

| Application | Expected Live State |
|---|---|
| `policy-a` | Retains marker `v2`, does not receive `v3` update |
| `policy-b` | Still exists, even though outside desired set |
| `policy-c` | Newly created with marker `v3` |

This is an essential check: a mode with "only" in its name still performs create mutations. Read live objects to distinguish them from preview outputs showing `v3` everywhere.

### 11.4. Do Not Assume Other Spec Fields Were Updated

If you also changed auto-sync or `targetRevision` in the template at the same time, `create-only` can preserve old configs on existing apps too. This lesson changes only the marker to isolate variables while learning policy behavior.

Do not use marker state as evidence that the workload synced; they belong to two different layers.

## 12. Lab: Verifying create-delete and sync

### 12.1. create-delete Allows Deleting B Without Updating A/C

Keep the A/C desired set, change the source marker to `v4`, and set policy to `create-delete`. B remains outside the desired set and has no synced workload in the lab.

Expected outcomes:

| Application | Result |
|---|---|
| `policy-a` | Retains marker `v2` |
| `policy-b` | Controller is allowed to delete; verify completion |
| `policy-c` | Retains marker `v3` |

If B gets a `deletionTimestamp` without disappearing, read finalizers, conditions, and cleanup permissions; permitted deletion does not guarantee instant completion.

If B was accidentally synced outside the lab plan earlier, stop the deletion test to assess associated workloads per lab admin rules. Do not dismiss a CR as "just config" and ignore underlying resources.

### 12.2. sync Updates Existing Apps

Switch policy to `sync` with desired A/C marker `v5`. Expect A and C to receive `v5`, keeping their respective UIDs unless another delete/create path intervenes.

Updates withheld at `v3`/`v4` are not replayed step-by-step; the controller reconciles directly toward the current desired state. Review the final state being applied.

### 12.3. sync Allows Removing C from the Set

After confirming C has no deployed workload, remove C from the generator while keeping A. Observe C being deleted due to set drift while A remains with its desired configuration.

Record results by name, UID, and timestamp rather than counting total Applications in a namespace that might contain other lab exercises.

### 12.4. Summary Table of the Test Sequence

| Step | Policy | Desired | Primary Expected Live State |
|---|---|---|---|
| Baseline | `create-update` | A `v1`, B `v1` | Creates A/B |
| Update A | `create-update` | A `v2`, B `v1` | A receives `v2` |
| Drop B | `create-update` | A `v2` | B retained |
| Add C, update A | `create-only` | A `v3`, C `v3` | A keeps `v2`, B remains, C created `v3` |
| Update marker | `create-delete` | A `v4`, C `v4` | B deleted, A/C not updated |
| Enable updates | `sync` | A `v5`, C `v5` | A/C receive `v5` |
| Drop C | `sync` | A `v5` | C deleted |

This table assumes the controller received valid configs, the per-set policy is effective, and no other errors or automation interfere. If you observe otherwise, find the cause before proceeding.

## 13. Proving Policy Limits at the Workload Layer

After testing Application CRs, you can keep A in the lab and execute an intentional workload cycle using an authorized identity.

Inspect source/diff and then sync A:

```bash
argocd app get policy-a --refresh
argocd app sync policy-a
argocd app wait policy-a --sync --health --timeout 180
kubectl get configmap a-settings -n applications-sync-lab -o yaml
```

Next, set `applicationsSync` to `create-only` in the source while keeping the ApplicationSet alive. If the workload on `main` changes `data.release` to `v2`, Application A still points to `main` as before.

### Manual Sync Remains a Deployment Path

Because the lab does not use auto-sync, an authorized user can inspect the new diff and sync A to receive workload `v2`. The ApplicationSet does not need to modify A's source spec for the Application to read new commits on its tracked branch.

If another environment has auto-sync enabled, the effect can happen automatically under the existing sync policy. That is why `create-only` does not replace operational permissions or release policies.

### Revisit Intent When Using Policy as a Temporary Safeguard

If the goal is to block a broken template from updating many apps, `create-only` can be an appropriate control at that layer. If the goal is to halt all deployments, you must audit auto-sync, running operations, CI pipelines, and sync permissions.

Do not claim you have "frozen an environment" solely based on an `applicationsSync` field.

## 14. Operating Policies When Drift Accumulates

Inventory apps retained outside the desired set and apps whose spec differs from rendered output. Each case needs an owner, a retention reason, and an exit criterion.

### Before Opening Update/Delete Authority

Review diffs for source, destination, and sync policy, as well as which apps will be deleted. For stateful apps, check live resources, consumers, backups/retention, and an appropriate recovery plan.

Switching to `sync` "to let the system realign" can update many apps simultaneously and purge retained members. Split into small batches when impact verification is needed.

### Permission to Change Policy Lies Within the Governance Boundary

If `enable.policy.override` lets individual ApplicationSets choose `sync`, anyone who can edit an ApplicationSet source can enable generator-driven deletion. This must be reviewed alongside relevant Git, Kubernetes, and API permissions.

Do not treat the controller policy as an immutable ceiling once overrides are enabled. Determine the effective policy using the resolution logic in Section 6.

### Recovery Must Address Both Source and Live State

Reverting a policy does not restore deleted data. Reverting a template does not recreate old UIDs or undo workload side effects.

When tearing down the lab, document remaining A/ConfigMap/sources and choose a cleanup path matching the understood lifecycle. Do not delete the parent ApplicationSet as a substitute for membership tests unless app/resource retention intent has been finalized.

## 15. Troubleshooting and Expected Outcomes

| Observation | What to Check |
|---|---|
| `applicationsSync` says `create-only` yet app updates | Controller policy, actual override, right controller/instance, and other writers |
| `create-update` keeps app, owner thinks it stopped | App still live, existing source/sync policy, and operations |
| New app still created under `create-only` | This operation is permitted by the policy |
| App not created despite mode allowing it | Generator, duplicate names, project, permissions, and dry-run |
| Template disables auto-sync yet app stays enabled | Are updates blocked or the field ignored? |
| App allowed to delete yet stuck Terminating | Finalizers, cleanup, cluster permissions, and actual errors |
| Deleting parent causes unexpected impact | `ownerReferences`, propagation/finalizers, and separate parent deletion plan |
| Switching to `sync` alters many apps | Accumulated desired/live drift |
| Two apps manage same resource after rename | Naming formula, retained app, and resource identity |
| Condition succeeds yet spec differs from preview | Policy blocks updates or difference falls within allowed scope |

When debugging, trace process config → per-set policy → selected effective policy → desired set → live Application → workload. Read the right object and authoritative source before making fixes.

You have mastered this topic when you can explain the four-mode matrix, prove which policy is in effect, and predict the impact of adding, modifying, or removing a member. You should also recognize the limits of `applicationsSync` regarding workloads, parent deletion, and alternative operational paths so you use it for its intended purpose in GitOps.
