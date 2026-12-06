# Recognizing Hook Limitations in Selective Sync and Cross-Application Dependencies

Hooks help organize steps before, during, and after a sync, yet not every way of syncing runs hooks. Selective sync targets only a subset of resources and carries distinct limitations around hooks and history. Waves also do not establish a global ordering across independent Applications.

Understanding these two limits prevents a dangerous conclusion: "The Deployment synced, so all mandatory preparation steps must have run." You must know the operation type, resource scope, hook evidence for the specific run, and which mechanism actually coordinates dependencies across Applications.

## 1. Three Scopes Easily Confused

| Scope | What is being controlled |
| --- | --- |
| Full Application sync | The set of resources/hooks of that Application's operation |
| Selective sync | A chosen subset of resources |
| Multiple Applications | Multiple independent diff and operation loops |

For example, Application `database-dev` has a migration PreSync Job; Application `api-dev` has a Deployment using that database. Syncing just the Deployment inside `api-dev` does not trigger a request to run the migration inside `database-dev`.

Even within one Application, selecting a Deployment via a resource filter is not equivalent to syncing everything while just "optimizing a few steps." Hooks can be skipped under selective sync semantics.

Before evaluating outcomes, record which operation type you ran, on which Application, and what you need to prove.

## 2. Selective Sync Targets a Subset of Resources

The CLI can select a resource:

~~~shell
argocd app sync catalog-dev --resource apps:Deployment:catalog-dev/catalog-api
~~~

Or select multiple resources:

~~~shell
argocd app sync catalog-dev --resource apps:Deployment:catalog-dev/catalog-api --resource :ConfigMap:catalog-dev/catalog-settings
~~~

The syntax specifies group, kind, and name; namespace can be included to disambiguate resources with identical names. In the UI, selecting a subset of resources to sync must also be understood under the corresponding scope.

Do not guess the selected list from the Application name. Inspect the filter, matched objects, and the operation's resource results.

These commands can apply real changes. Use them only after checking revision, destination, and scope. [app sync reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/)

A filter with the wrong namespace or name can match the wrong object or miss the needed one. Always cross-check identities from rendered manifests and the resource list.

## 3. Hooks Do Not Run During Selective Sync

Argo CD documentation explicitly states that selective sync does not run hooks. A PreSync Job that is mandatory in a full sync does not become an automatic barrier for operations selecting individual resources.

At the same time, selective sync is not recorded as a full deployment entry in history for rolling back via that history entry. That does not mean all operation traces or audit trails disappear; it refers to deployment history used for rollback capabilities. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

Consequences:

- PreSync migrations may not run.
- PostSync smoke tests may not execute.
- SyncFail hooks should not be expected as a compensation step for a full flow.
- A successful resource-filtered operation does not prove the full release workflow succeeded.
- Do not rely on revision history as a complete snapshot of a partial deployment.

Do not use selective sync to test a change and then conclude hooks still worked because a Job with the same name exists in the cluster. That object may belong to an old operation.

## 4. Including a Job in the Filter Does Not Restore Hook Lifecycle

A common assumption is adding the hook Job to `--resource` to bring back PreSync/PostSync. Do not treat that as turning selective sync into a full operation with the original phases.

Hooks are classified and processed through the engine's hook flow. When the flow is configured to skip hooks, a resource filter is not a contract to re-run all phases, waves, health gates, and cleanup for the entire Application.

Current controller code passes the skip-hooks option when the operation has a resource selection; that explains the behavior rather than being a bug you can work around by renaming the Job. [Operation setup in controller](https://github.com/argoproj/argo-cd/blob/master/controller/sync.go)

If a task must run standalone, design a resource/workflow with a clear operational interface. Do not invoke a migration Job directly via another mechanism and assume it behaves like an Argo CD-managed PreSync.

The goal is knowing what the actual action does, not making a resource list look like the old workflow.

## 5. Do Not Conflate with ApplyOutOfSyncOnly

Two mechanisms with easily confused names:

| Mechanism | How selection works |
| --- | --- |
| Selective sync | Caller selects a specific subset of resources |
| ApplyOutOfSyncOnly | Option optimizing resource applies based on OutOfSync diff status |

Current documentation describes `ApplyOutOfSyncOnly` as still running Sync Hooks and recording history, unlike selective sync. Because hook-related behavior and wording can vary across versions, verify against the running version and test rather than inferring solely from the word "only." [Apply Resources OutOfSync Only](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#apply-resources-outofsync-only)

Example configuration:

~~~yaml
spec:
  syncPolicy:
    syncOptions:
      - "ApplyOutOfSyncOnly=true"
~~~

Do not use this option as a way to declare "only deploy the API Deployment and ignore all other resources." It remains an Application sync plan optimization, not a manual subset list.

If a release decision depends on a specific hook type, run a test case for that exact hook phase on the version in use before adopting the optimization in your workflow.

## 6. When Deliberate Selective Sync Makes Sense

Selective sync is useful when scope is well understood, such as updating a lab resource or performing an operational step whose dependencies have already been evaluated.

Before using it, answer:

| Question | Reason |
|---|---|
| Does the chosen resource depend on other changes? | Avoid consuming stale ConfigMaps/Secrets/schemas |
| Are any hooks skipped? | Identify checks or migrations that will not run |
| Is the resource's impact truly narrow? | ClusterRoles or shared configs have broad blast radius |
| Which revision is used? | Avoid pulling an incompatible fragment from a newer source |
| What evidence tracks the outcome? | History does not fully represent this sync |
| How will the Application return to a consistent state? | Avoid leaving resources mixed across revisions for too long |

Updating just one Deployment can still impact many users. Fewer objects do not automatically mean lower risk.

If a hook is a mandatory release gate, standard workflows should run and verify that condition. Do not call a hook an unbypassable constraint if authorized actors still have unguarded operation paths.

## 7. Hooks Do Not Replace Application Invariants

Suppose API version B only runs against database schema 12. If only a PreSync Job inside one Application enforces this, an operation skipping hooks can deploy B onto schema 11.

A more resilient design uses multiple layers matched to the system:

- The application detects and clearly reports incompatible schemas.
- Migrations store versions and support safe re-execution.
- The release workflow orchestrates proper ordering.
- Permissions and operational flows are scoped to actual intent.
- Verification evidence is tied to the deployment run.
- Critical tasks expose observable status rather than relying on a stale marker.

Do not invent an undesigned cluster policy inside the lab. The takeaway is the boundary: a hook is a step inside an Argo CD workflow, not a business rule enforced across every path that mutates Kubernetes.

## 8. Preparing the Lab Proving Hooks Are Skipped

Use a dedicated Application:

~~~text
Application: hook-limit-lab
Namespace holding Application: argocd
Workload namespace: hook-limit-lab
Source: a lab Git repository/path
Sync: manual
~~~

Create the namespace first per environment procedure. Keep auto-sync, custom retries, `ApplyOutOfSyncOnly`, Force, and Replace disabled in the baseline case. No other pipeline should send concurrent syncs.

The exercise uses a ConfigMap as a marker and a PreSync Job that only logs. There is no business data, database, or external action.

Baseline source:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: release-marker
  namespace: hook-limit-lab
data:
  release: A
---
apiVersion: batch/v1
kind: Job
metadata:
  name: validation-gate
  namespace: hook-limit-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 120
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: check
          image: busybox:1.36.1
          command:
            - sh
            - -c
            - echo baseline-gate-passed
~~~

The image is a shell example; confirm it pulls and meets cluster policy. Commit/push baseline A and record the full SHA.

## 9. Syncing the Full Baseline

Inspect manifests and diff, then run:

~~~shell
argocd app manifests hook-limit-lab --app-namespace argocd
argocd app sync hook-limit-lab --app-namespace argocd --prune=false --dry-run=false
argocd app get hook-limit-lab --app-namespace argocd --show-operation -o yaml
kubectl -n hook-limit-lab get configmap release-marker -o yaml
kubectl -n hook-limit-lab logs job/validation-gate
~~~

Baseline requirements:

- Full operation succeeded at revision A.
- Job `validation-gate` ran and logged the success marker.
- Live ConfigMap has `release: A`.
- No operation is still running.

Record the Job UID and timestamp so you know which object belongs to the baseline. With `BeforeHookCreation`, a subsequent operation can replace the Job of the same name; reading logs later is not automatically A's history.

If the baseline fails, resolve source/permission/image errors before creating the hook-skipping case.

## 10. Create Revision B with a Failing Gate

In Git, change the ConfigMap:

~~~yaml
data:
  release: B
~~~

Change the hook command:

~~~yaml
command:
  - sh
  - -c
  - echo expected-gate-failure; exit 1
~~~

Commit/push as B and record the full SHA. Keep inputs unchanged across the next two comparison runs.

PowerShell variable setup:

~~~powershell
$revisionB = 'YOUR_FULL_COMMIT_B'

if ($revisionB -eq 'YOUR_FULL_COMMIT_B') {
    throw 'Please replace with the full commit B SHA of the lab repository'
}
~~~

Do not push another commit between the full sync and selective sync runs and compare results as if they shared the same input. For multi-source Applications, pin the whole revision set; the basic exercise uses one Git source for clarity.

## 11. Full Sync of B Is Blocked by PreSync

Run the full operation:

~~~powershell
argocd app sync hook-limit-lab --app-namespace argocd --revision $revisionB --prune=false --dry-run=false
$fullSyncExitCode = $LASTEXITCODE
Write-Output "Full sync exit code: $fullSyncExitCode"
~~~

Inspect results:

~~~shell
argocd app get hook-limit-lab --app-namespace argocd --show-operation -o yaml
kubectl -n hook-limit-lab logs job/validation-gate
kubectl -n hook-limit-lab get configmap release-marker -o yaml
~~~

Expect hook B to fail and the ConfigMap to remain A because that operation's Sync stage never passed the gate.

Save the failed hook UID:

~~~powershell
$blockedHookUid = kubectl -n hook-limit-lab get job validation-gate -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to read hook from the failed full sync run'
}
~~~

Confirm the target operation finished before sending the next run. Do not merely close the terminal or hit a CLI timeout and assume the operation ended.

If the ConfigMap already became B, check whether another sync/auto-sync, live edit, or earlier deployment of B occurred. The exercise requires a clean baseline and timeline.

## 12. Selective Sync of Only the ConfigMap at the Same Revision B

In the defined lab namespace, run:

~~~powershell
argocd app sync hook-limit-lab --app-namespace argocd --revision $revisionB --resource :ConfigMap:hook-limit-lab/release-marker --prune=false --dry-run=false
$partialSyncExitCode = $LASTEXITCODE
Write-Output "Selective sync exit code: $partialSyncExitCode"
~~~

This is an intentional action to prove the limitation, not a way to fix a failing gate for a real release.

Read:

~~~shell
kubectl -n hook-limit-lab get configmap release-marker -o yaml
kubectl -n hook-limit-lab get job validation-gate -o yaml
argocd app get hook-limit-lab --app-namespace argocd --show-operation -o yaml
~~~

Compare UIDs:

~~~powershell
$hookUidAfterPartial = kubectl -n hook-limit-lab get job validation-gate -o jsonpath='{.metadata.uid}'
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to read hook after selective sync'
}

Write-Output "Full-sync hook UID:     $blockedHookUid"
Write-Output "After-selective UID:    $hookUidAfterPartial"
~~~

Expect the ConfigMap to advance to B while the failed hook remains the exact old object, with no new PreSync run from the resource-filtered operation.

An unchanged UID is part of the evidence here, to be cross-checked with resource results, timestamps, and logs. If another system cleaned up/recreated the Job concurrently, UID alone cannot prove the entire sequence.

## 13. Interpreting Results and History

Expected lab results table:

| Operation | Revision | PreSync hook | ConfigMap |
| --- | --- | --- | --- |
| Full baseline | A | Succeeded | A |
| Full sync | B | Failed | Still A |
| Selective ConfigMap | B | No new hook run | B |

The takeaway is that selecting resources can push part of desired state into the cluster without executing the full flow's gates.

Do not conclude the Application completed the B release process merely because the ConfigMap shows B or sync status appears to match regular resources. The earlier failed hook remains an event to explain, and check criteria were not satisfied.

You can inspect history to see the difference:

~~~shell
argocd app history hook-limit-lab --app-namespace argocd
~~~

Do not expect selective sync to appear as a full deployment revision eligible for rollback. Keep separate records of the resource, revision, and timestamp of partial operations.

If you need to restore A, inspect live state and pick the desired state at source. Another rollback action does not automatically undo external jobs already run, and history does not form an atomic snapshot of every object.

## 14. Returning the Lab to the Full Workflow

Fix the hook in source back to a succeeding command in a deliberate new revision. Decide whether the ConfigMap should stay at B or return to A, then inspect manifests/diff.

Sync the full Application, inspect the operation along with the new hook and live state. Do not repeat selective sync to claim the gate was fixed if it still has not run.

Before cleaning up the Job, preserve logs of the failed run if needed for study reports. A named hook with `BeforeHookCreation` can delete it when a new operation creates the next hook run.

Lab deliverables include the results table, hook UIDs, revisions, and scopes of both B operations. These facts demonstrate the limitation without needing a real migration to prove it.

## 15. Waves Have No Global Ordering Axis Across Applications

Suppose:

~~~text
database-dev:
  migration Job, Sync wave -10

api-dev:
  Deployment, Sync wave 10
~~~

Both Applications have separate operations. Wave -10 in `database-dev` does not automatically make `api-dev` wait. If `api-dev` is synced first or auto-sync sees new source earlier, the Deployment can be applied without waiting for the migration.

Phase names do not create cross-app relationships either:

~~~text
PreSync of api-dev
~~~

does not mean "run before every Sync in `database-dev`." It has meaning only inside the corresponding operation of `api-dev`.

Distinguish ordering within each plan from orchestration between plans. Kubernetes and Argo CD do not infer business relationships from two Application names or a shared `release` label.

## 16. Mini Experiment with Two Independent Applications

You can extend this with two independent lab Applications, with no parent and no Progressive Syncs:

| Application | Contents | Illustrative wave |
| --- | --- | --- |
| `provider-lab` | PreSync Job intentionally doing `exit 1`; one regular ConfigMap | ConfigMap wave -10 |
| `consumer-lab` | One independent marker ConfigMap | ConfigMap wave 100 |

Each Application uses its own lab path and namespace. You can reuse the failing Job template from earlier, updating name/namespace in source. `consumer-lab` only needs a ConfigMap:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: independent-marker
  namespace: consumer-lab
  annotations:
    argocd.argoproj.io/sync-wave: "100"
data:
  result: applied-independently
~~~

Create namespaces beforehand and configure both Applications for manual sync. Sync `provider-lab`, confirm PreSync fails, and wait for the operation to finish. Then run a full sync of `consumer-lab`:

~~~shell
argocd app sync consumer-lab --app-namespace argocd --prune=false --dry-run=false
kubectl -n consumer-lab get configmap independent-marker -o yaml
~~~

Expect `consumer-lab` to apply its marker even though `provider-lab` has not succeeded. Wave 100 does not wait on wave -10 of another app.

This case only proves operations have no default global constraint. The consumer ConfigMap does not actually consume a provider service, so the outcome does not prove a dependent app would work when its provider fails.

## 17. App-of-Apps Adds Another Management Layer

In app-of-apps, a parent manages child Application objects:

~~~text
Parent Application
  |
  +-- Application database-dev
  |       |
  |       +-- database and migration resources
  |
  +-- Application api-dev
          |
          +-- API resources
~~~

Waves placed on child Applications in the parent's source order the tasks of the parent's operation. Once the parent applies an Application object, another controller loop reconciles the child's workloads.

Therefore, you must know what the parent is waiting on:

- Child Application object created/updated?
- Child's health status reflected and assessed?
- Child already Synced to the target revision, or still Healthy on the previous version?
- Child operation completed successfully?
- Business readiness of the dependency confirmed?

Creating an Application object does not by itself prove child resources finished. A child Application may still be failing rendering or waiting on an operator.

Do not merely add waves to child Application YAML and treat the entire tree as one transaction.

## 18. Child Application Health Must Be Designed

Argo CD documentation notes that built-in default health assessment for `argoproj.io/Application` resources was removed in an earlier release and provides guidance for restoring it when using app-of-apps to coordinate via waves.

If a parent needs to wait for children, verify whether an Application resource health check exists in your installation and which fields it interprets. [Resource Health: Argo CD App](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#argocd-app)

A script reflecting only the child's `status.health` has limits: `Healthy` health does not by itself prove the child synced to the revision the parent just requested. During the window before status refreshes, the child may still report `Healthy` for the old config.

Wait plans need freshness, sync status, operation, or revision checks suited to the actual workflow. Do not mark missing status as `Healthy` just to let the parent advance waves.

Nor does health evaluation recursively walk every Pod in the tree. Child controllers and health assessments must publish and interpret the right evidence to wait on.

## 19. Child Auto-Sync Is a Separate Loop

Even when a parent uses waves and health checks, an existing child Application with auto-sync enabled can keep watching its own source.

Example:

~~~text
Parent has not reached the wave to update api-dev yet
Yet api-dev tracks main with auto-sync enabled
main receives a new commit
api-dev can start its own operation under its own policy
~~~

Parent waves do not lock child branches and do not automatically disable child auto-sync.

To coordinate a release, keep revision sets and policy sources consistent. To pause rollouts, edit the ApplicationSet/template/parent owning that policy rather than toggling a setting in one UI screen only for the controller to overwrite it.

Changes in the parent app, generators, and workload repos must be treated as separate inputs. A prior `Healthy` status does not guarantee the dependency will not change right after the next step starts.

## 20. Choosing How to Express Dependencies

Design approaches:

| Relationship characteristic | Approach to consider |
| --- | --- |
| Resources sharing a release lifecycle and fitting scope | Same Application with clear phases/waves and health |
| Operator-managed dependency | Status/conditions plus health assessment on the controlling resource |
| Multiple Applications needing release order | Orchestrator checking revisions and per-app results |
| Group of ApplicationSet apps updating in cohorts | Progressive Syncs if version and configuration fit |
| Dependency is an external service | Explicit readiness/task contract checks, not mere object presence |
| Multiple versions serving concurrently | Compatibility design and rollouts reducing timing coupling |

Do not cram unrelated systems into a single Application just to use waves. Permission scopes, ownership, operations teams, and rates of change must also fit.

Conversely, if you split a migration out from an application without connecting their states, acknowledge that the dependency sits outside the current deployment flow.

Define conditions using observable outcomes, such as "schema version 12 committed and API B passed compatibility check," rather than "wait for the database app to turn green once."

## 21. External Orchestration with Sync and Wait Must Verify Revision

A stepped workflow can look like:

~~~text
Select release revision set
        |
        v
Sync dependency Application
        |
        v
Verify operation phase, revision, and dependency conditions
        |
        v
Sync consumer Application
        |
        v
Verify phase, revision, health, and smoke test
~~~

When using the CLI, check the exit code immediately after every command. Stop the chain if the dependency fails; do not let a subsequent read command overwrite the non-zero exit code.

`argocd app wait --health` only waits for health under the selected flags. It does not mean "wait for the commit CI just pushed." If the app is already `Healthy` at an old revision, a poorly timed wait can return without verifying the new release.

Also cross-check `operationState`, `syncResult` revision/revisions, dry-run, and timestamps of the matching operation. When multiple pipelines touch one Application, coordinate concurrency; a sequential command list in one job does not lock other actors.

This workflow still does not create an atomic transaction across apps. If the consumer fails after the dependency changed data, use fix-forward or recovery paths under compatibility contracts instead of assuming blanket rollback.

## 22. Progressive Syncs Is a Dedicated Mechanism, Not Global Waves

ApplicationSet provides Progressive Syncs/RollingSync in supported versions and configurations. It groups Applications by label, controlling update concurrency and group-transition conditions.

This is a dedicated orchestration feature that must be enabled, configured, and tested; it does not appear merely because child resources carry `sync-wave` annotations. Documentation also describes how RollingSync interacts with auto-sync on generated Applications, so read full semantics before adopting it. [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/)

When evaluating, ask:

- Which Applications are selected into each step?
- How are Applications not matching any selector handled?
- Are `Healthy` conditions sufficient for the dependency contract?
- Which revisions and policies are being orchestrated?
- What can a manual sync or out-of-band actor do?
- When pausing mid-rollout, how is partial state recorded?

Do not treat a cohort-update strategy as a solver for all business dependencies. It only helps when signals and management scope align with release requirements.

## 23. Design Pitfalls to Recognize

| Assumption | Problem |
| --- | --- |
| PreSync is an unbypassable check | Selective sync and other action paths have different semantics |
| Selecting fewer resources is always safer | Can skip required inputs or mandatory checks |
| A Job of the same name exists, so the hook just ran | May be the object from a previous operation |
| Two apps have wave -1 and 1, so they are ordered | Waves belong to independent operations |
| Parent Synced means child finished releasing | Parent may only have applied the Application spec |
| Child Healthy means the new revision is active | Health may not yet reflect the target revision |
| Disabling parent auto-sync stops child deployments | Child policy and source can still trigger |
| `ApplyOutOfSyncOnly` always behaves like selective sync | Must distinguish per documentation/version |
| Dependency synced, so rolling back consumer undoes all | Data changes and other resources have separate lifecycles |
| Adding very negative waves fixes external dependencies | Does not create missing wait mechanics or signals |

A solid dependency diagram records resources, controllers, and transition conditions. If an arrow merely means "hope the earlier step finished," the workflow lacks sufficient evidence.

## 24. Completion Criteria

After this lesson, you should have:

- A comparison table of full sync, selective sync, and `ApplyOutOfSyncOnly`.
- Lab results on the same revision B: full sync blocked by PreSync, selective ConfigMap behaving differently.
- Hook evidence for the exact operation via UID, timestamp, and resource result.
- A description of history/rollback limits for selective sync.
- A dependency diagram with at least two Applications and the party truly orchestrating them.
- Readiness/freshness conditions chosen for the dependency.
- A plan to return the lab source to a consistent state after experiments.

Self-check: "If an operator syncs only the Deployment, which migrations are proven to have run?", "Which operation does this wave belong to?", and "Which revision is `Healthy` talking about?".

When those answers have clear scope and evidence, you can use hooks in their proper roles, apply partial syncs deliberately, and design cross-Application dependencies using mechanisms that genuinely orchestrate them.
