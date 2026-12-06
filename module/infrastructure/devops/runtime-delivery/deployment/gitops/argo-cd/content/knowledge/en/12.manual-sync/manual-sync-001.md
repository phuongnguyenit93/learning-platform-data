# Previewing scope and revision before running sync

A manual sync must clearly answer two questions: “Which configuration will Argo CD fetch?” and “Which resources will be affected?”. The Sync button or the `argocd app sync` command is only the starting point of an operation. A deployment decision must be based on the Application, the rendered source, the specific revision, the live state, and the execution options.

In this lesson, you will build a preview workflow for a test Application, from verifying the environment to reading the diff, locking down the revision, and checking sync options. The focus is on making what is about to be executed describable with evidence. Commands that can initiate an operation are separated from read-only steps so practitioners know exactly which stage they are in.

## 1. Understanding the scope of a preview

Before syncing, at least the following information must be determined:

| Information group | Questions to answer |
| --- | --- |
| Identity | Is this the right Argo CD server, Application, and project? |
| Deployment target | Which cluster, which namespace, and are there cluster-scoped resources? |
| Source | Which repository, path, or chart is generating the manifests? |
| Revision | Where is the branch/tag pointing, and which commit or version will be used? |
| Rendered data | Are Helm values, parameter overrides, and Kustomize overlays correct? |
| Resources | Which objects will be created, updated, or potentially pruned? |
| Execution method | Are there hooks, waves, replace, force, or any special options? |

A good preview can be stated concisely: “Sync all of catalog-dev to cluster dev, namespace catalog-dev, from commit X of repository Y; update the Deployment image and one ConfigMap; no prune; includes one PreSync Job checking compatibility”.

A description like “deploy the latest version to dev” lacks the revision, resource scope, and execution behavior. When an incident occurs, it is also hard to determine what point in time “latest” referred to.

## 2. Preparing the practice environment

Use a test Application that has already been created and has appropriate source-read, resource-read, and sync permissions. The examples in this lesson use:

~~~text
Application: catalog-dev
Application namespace: argocd
Workload namespace: catalog-dev
Source: a Git repository containing manifests or overlays
Revision: a full commit that already exists in the repository
~~~

The Application name and namespaces in the example are illustrative values only. Replace them with the real values of your test environment; this lesson does not provide a public repository to run as-is.

For a manual sync practice lab, you should use an Application configured for a manual workflow, with no other operation running. If auto-sync is active, the controller may deploy a new revision while you are inspecting the diff. Record that policy and coordinate your practice approach in an appropriate environment; do not assume that not clicking Sync keeps the entire cluster unchanged.

Check the CLI and server versions, then view the help for the commands you will use:

~~~shell
argocd version
argocd app get --help
argocd app diff --help
argocd app manifests --help
argocd app sync --help
~~~

Flags and display formats can vary by version. In particular, check support for selecting revisions across multiple sources, preview options, and the default values applied by your installation.

## 3. Verifying the right Argo CD instance and the right Application

First, list the configured Argo CD contexts:

~~~shell
argocd context
~~~

An Argo CD context specifies where the CLI sends requests. It is different from `kubectl`'s kube-context. Switching kube-context does not prove that the Argo CD CLI is pointing to the corresponding server. The `argocd context` command supports listing and switching contexts; you can use `--argocd-context` to specify a context for a single command when needed. [argocd context reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_context/)

Read the specific Application:

~~~shell
argocd app get catalog-dev --app-namespace argocd -o yaml
~~~

In the output, check:

- `metadata.name` and `metadata.namespace`: the identity of the Application.
- `spec.project`: the project applying permissions and constraints.
- `spec.destination`: the target cluster and default namespace.
- `spec.source` or `spec.sources`: a single source or multiple sources.
- `spec.syncPolicy`: auto-sync, retry, and sync options.
- `operation` and `status.operationState` if present: whether there is an active request or related operation.

Do not infer the environment from a `-dev` suffix in the name. An Application named dev can still be misconfigured to point to the wrong cluster or use production values.

The namespace containing the Application is also different from the workload namespace. The `--app-namespace argocd` flag identifies the Application object; it does not restrict all deployed resources to the `argocd` namespace.

## 4. Reading revisions in the right context

Multiple revision-related fields can appear simultaneously in an Application. They answer different questions:

| Common location | Meaning to read |
| --- | --- |
| `spec.source.targetRevision` | The revision the Application configuration requests to track |
| `status.sync.revision` | The revision used in the corresponding state comparison |
| `status.sync.comparedTo` | The source/destination configuration tied to the comparison |
| `operation.sync.revision` | The revision of a recorded pending operation request, if any |
| `status.operationState.syncResult.revision` | The revision associated with the operation result being viewed |
| `status.history` | Information about deployments stored in history |

Do not take an old operation's revision and attribute it to a newly edited spec. Nor should you treat `status.sync.revision` as proof that all live resources have successfully deployed that revision. That is comparison metadata; you must also inspect sync status, operation state, and the specific resources.

With multiple sources, the corresponding fields are typically lists of `revisions` and `sources`. Keep the mapping between each revision and the exact source from the same comparison or operation.

For example, `targetRevision: main` indicates the Application tracks the main branch. The comparison state might have resolved main to commit A, while the most recent operation deployed commit B. Both appearing at the same time is explainable; you must determine whether you are looking at current state or history.

## 5. Identifying mutable revisions

A branch is a moving reference. A tag can also be moved if the repository allows it. A chart version is the version name of a chart, not a Git commit of a repository holding values.

Consider this scenario:

~~~text
09:00  You inspect the diff against main -> commit A
09:03  A pull request is merged, main -> commit B
09:05  You run sync against main
~~~

If the operation resolves main to B, the preview at 09:00 no longer accurately describes the manifests that will be used. Having viewed the diff does not lock the branch or prevent others from merging.

When you need to deploy the exact content you previewed, use the same full Git commit across render, diff, dry-run, and sync steps. Git commit pinning fixes the repository content at that commit, though Application parameter overrides can still affect the result. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/)

The `--revision` flag of a single operation is not a permanent way to modify `spec.source.targetRevision`. After the operation, the Application may continue tracking the declared branch. If the goal is to change the desired state source long-term, edit the Application definition at the source that manages it and review the reconciliation policy.

Even a pinned commit does not freeze every dependency: an image tag can change contents, a remote base might be unpinned, a plugin might call an external source, or a chart dependency might not be stably managed. Therefore, inspect the actual rendered manifests and related inputs.

## 6. Locking down the manifest-generation input set

A revision only makes sense together with the source and render parameters. For a Git-based Application, the minimum input set usually consists of:

~~~text
repoURL + revision + path
+ Helm/Kustomize/plugin configuration
+ override values
+ destination and relevant render environment information
~~~

For a chart from a Helm repository, check the chart's `repoURL`, `chart`, and `targetRevision`. For a chart stored in Git, check the repository, commit, and path to the chart. Do not put a chart version where a Git SHA is needed, or use a Git branch as a chart version just because both use `targetRevision`.

Common causes of misleading previews:

| Configuration | Example mismatch |
| --- | --- |
| Path/overlay | Using `overlays/prod` in a dev Application |
| Helm valueFiles | Reading the right chart but selecting a values file for another environment |
| valuesObject/parameters | Overrides on the Application prevent Git values from being the final result |
| Kustomize images/patches | Image or replicas modified at another layer |
| Plugin | Output depends on environment variables or external sources |
| Multiple sources | Chart and values taken from two revisions not from the same change set |

You can use `argocd app get catalog-dev --show-params` to see parameters the CLI supports displaying, but you still need to read the full Application configuration. A parameters view does not replace the complete rendered source. [argocd app get reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

## 7. Refreshing data and inspecting the manifests to be used

Request an Application data refresh before reading the results:

~~~shell
argocd app get catalog-dev --app-namespace argocd --refresh --show-operation
~~~

Refresh updates the evaluation. It does not mean starting a manual sync. In an Application with auto-sync enabled, the controller may still react according to its automated policy after detecting changes; this is why you must know which policy is active.

Choose a real commit from the deployment repository. The following PowerShell examples use variables to keep the same value consistent across steps:

~~~powershell
$application = 'catalog-dev'
$applicationNamespace = 'argocd'
$revision = 'YOUR_FULL_GIT_COMMIT_SHA'

if ($revision -eq 'YOUR_FULL_GIT_COMMIT_SHA') {
    throw 'Please replace revision with a real full commit in the repository'
}

argocd app manifests $application --app-namespace $applicationNamespace --revision $revision
~~~

`argocd app manifests` displays source manifests by default, with a flag to choose the revision; the command also supports selecting the live source or revisions for multiple sources. [argocd app manifests reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/)

Read the rendered manifests to answer:

- Are the resource names, kinds, and namespaces as intended?
- Are the images, replicas, ports, and selectors correct?
- Do ConfigMap/Secret references match existing objects or objects that will be created?
- Are there any Namespaces, CRDs, ClusterRoles, or shared resources?
- Are there hook, wave, or sync-option annotations on individual resources?

If you save manifests as evidence, store them in a location appropriate to their actual sensitivity. Manifests can contain Secrets or sensitive configuration; do not paste raw output into a public note just because the command is read-only.

## 8. Reading the diff by concrete impact

Using the same revision variable:

~~~powershell
argocd app diff $application --app-namespace $applicationNamespace --revision $revision
~~~

Diff compares the desired state at the selected revision against the live state using Argo CD's comparison mechanism. It is not a diff between two Git commits. A change in the diff can come from a new commit, direct drift in the cluster, or a change in render configuration.

Classify each object:

| Difference type | What to verify |
| --- | --- |
| Desired only | Will the resource be created if within the sync scope? |
| Both exist, content differs | Which fields will be updated and what is the runtime impact? |
| Live only, managed by Application | Is it a prune candidate when pruning is enabled? |
| No diff shown | Are the revision, source, and comparison rules correct? |

An image diff from `catalog:1.4` to `catalog:1.5` has a different impact than a diff to a Service selector, ClusterRole permissions, or volume size. Counting changed lines does not describe impact.

The diff command has a distinct exit code for “differences found”; that is not automatically a render or connection error. You can specify a custom code with `--diff-exit-code` so scripts can distinguish outcomes. The CLI reference also notes that Kubernetes Secrets are skipped in this diff output; an empty diff does not prove Secrets have not changed. [argocd app diff reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/)

Do not treat diff output as a complete list of every action that will occur. Hooks, sync policies, and resource re-application still need to be inspected separately.

## 9. Handling diff exit codes in PowerShell

If your workflow uses scripts, do not treat every non-zero exit code as “there must be no differences”. For a deployment, having a diff is usually the expected result.

For example, set the “diff found” exit code to 10, then immediately check the command's exit code:

~~~powershell
argocd app diff $application --app-namespace $applicationNamespace --revision $revision --diff-exit-code 10
$diffExitCode = $LASTEXITCODE

switch ($diffExitCode) {
    0 {
        Write-Output 'No differences found under this comparison'
    }
    10 {
        Write-Output 'Differences found; review and confirm scope'
    }
    default {
        throw "Could not complete diff. Exit code: $diffExitCode"
    }
}
~~~

This snippet only classifies the outcome. It does not automatically validate the content and does not trigger a sync. You still need to read the output along with the recorded inputs.

If the CLI version you are using does not support `--diff-exit-code` as shown, check that version's help and adjust your handling. Do not ignore a generic error code and proceed with deployment assuming “it is probably just a diff”.

## 10. Checking resource scope beyond the default namespace

`spec.destination.namespace` is important metadata, but it is not a guardrail guaranteeing the Application only affects one namespace. Manifests can explicitly specify another namespace; cluster-scoped resources do not belong to any namespace.

List the Application's resources:

~~~shell
argocd app resources catalog-dev --app-namespace argocd
~~~

Cross-check against the target manifests, because the current list may differ from new objects added in the revision about to be deployed. Identify resources by group, kind, namespace, and name; short names alone can collide across namespaces or kinds.

For example:

~~~text
apps / Deployment / catalog-dev / catalog-api
     / Service    / catalog-dev / catalog-api
     / ConfigMap  / catalog-dev / catalog-config
rbac.authorization.k8s.io / ClusterRole / <cluster> / catalog-reader
~~~

Updating a ClusterRole can affect multiple workloads using those permissions. Creating a Namespace or modifying a CRD also has a very different scope than changing an application-specific ConfigMap.

A full-Application sync usually has a broader scope than just the resources showing OutOfSync. You need to check options that apply only differing resources, sync options, and existing hooks. Do not assume “only the Deployment is red” means the operation will only touch the Deployment.

## 11. Reading hooks, waves, and dependencies

Look for the following annotations in the rendered manifests:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/sync-wave: "-1"
~~~

A PreSync Job may run checks or migrations before the main workload. A PostSync Job may run checks after the conditions of earlier phases complete. Therefore, scope must account for the Job's behavior—such as accessing a database or calling another service—not just the Kubernetes resource created.

Hooks and waves determine execution order. PreSync runs before the main sync phase; PostSync waits for prior steps and resources to reach health according to the workflow. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

If a user selects a subset of resources in the dialog or uses `--resource`, that is selective sync. According to the documentation, selective sync does not run hooks and is not recorded as a rollback-eligible sync in history. [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

Example resource-selection syntax, to be used only when that scope has been deliberately decided:

~~~shell
argocd app sync catalog-dev --resource apps:Deployment:catalog-dev/catalog-api
~~~

This command starts a sync, not a preview. It is shown here so you can recognize its scope when reviewing a plan or command proposed by someone else.

Selecting only the Deployment can omit a ConfigMap, Secret, or migration hook required by the release. Narrowing the resource count does not automatically guarantee consistency. Also do not equate manual resource selection with `ApplyOutOfSyncOnly`: check hook and history behavior in the documentation for your exact version rather than inferring from the word “only”.

## 12. Checking options that alter sync behavior

Options can exist at the Application level, in resource annotations, and as command flags. Read all relevant configuration before finalizing the execution plan.

| Option | What to verify before the operation |
| --- | --- |
| Prune | Which live resources are no longer in desired and may be deleted? |
| Replace | Why is create/replace needed instead of the current apply method? |
| Force | Which resources might be deleted and recreated under the corresponding configuration? |
| Server-side apply | Do field ownership and apply behavior change? |
| ApplyOutOfSyncOnly | What is restricted; how do hooks behave in the running version? |
| RespectIgnoreDifferences | Are fields ignored during diff preserved during sync? |
| Retry and refresh on retry | Can the revision or inputs change during retries? |

Do not use force or replace as a default way to “make sure the sync succeeds”. Argo CD documentation notes that replace and force can lead to resource recreation; the exact behavior also depends on the combination of sync options. The same documentation distinguishes `ignoreDifferences` used for comparison from `RespectIgnoreDifferences` used during syncing. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

Default values must be verified against your version and configuration. For example, the current codebase has a `syncPolicy.manualDefaults` mechanism for certain manual sync options; its presence in the development branch does not prove your installed version supports it. Do not infer that “not passing a flag” always means an option is disabled. [Sync request handling in the API server](https://github.com/argoproj/argo-cd/blob/master/server/application/application.go)

In the non-pruning practice example, the lesson explicitly specifies `--prune=false`. That controls the operation's prune option, but it does not eliminate the possibility of resources being recreated due to force/replace, modified by hooks, or acted upon by another controller. You still need to inspect the remaining items.

## 13. Distinguishing diff, dry-run, and preview-changes

These three tools serve different purposes:

| Tool | Helps answer |
| --- | --- |
| `argocd app diff` | Where do desired and live differ under comparison? |
| `argocd app sync --dry-run` | What result does previewing the apply operation produce? |
| `argocd app sync --preview-changes` | Shows the diff first and waits for the user to decide whether to proceed with sync? |

Dry-run is not a successful workload deployment. It does not prove an image can be pulled, readiness passes, migrations succeed, or external services respond. Nor does it lock live state for a subsequent run.

Treat dry-run as a request in Argo CD's sync flow. It can create operation info, require permissions, or be blocked by sync constraints; do not treat it like a command that only prints local files. The flag's apply-preview semantics and preview behavior are described in the [argocd app sync reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

`--preview-changes` is a command that can lead to a real sync once the user continues. It is not an option to run carelessly inside an exploratory read-only script. In some versions, if no diff is found, the preview flow may exit without starting an operation; inspect actual output rather than assuming an operation ran.

Even with a confirmation prompt, preview is not a transaction locking Git, the Application, and the cluster. A pinned revision along with re-checking the spec and scope helps reduce drift; live state can still change during the wait.

## 14. Performing a verifiable preview pass

Reuse the variables from the earlier section. First fetch the latest Application data and keep an internal record of revision, source, destination, and options:

~~~powershell
argocd app get $application --app-namespace $applicationNamespace --refresh --show-operation
argocd app get $application --app-namespace $applicationNamespace -o yaml
argocd app manifests $application --app-namespace $applicationNamespace --revision $revision
argocd app diff $application --app-namespace $applicationNamespace --revision $revision
~~~

Once all outputs have been read and the scope is clear, you can run a dry-run on the test Application with pruning disabled:

~~~powershell
argocd app sync $application --app-namespace $applicationNamespace --revision $revision --dry-run --prune=false
~~~

Inspect every resource, error message, and revision of the dry-run operation. Then inspect the Application again to distinguish the dry-run operation from any previous real sync:

~~~powershell
argocd app get $application --app-namespace $applicationNamespace --show-operation -o yaml
~~~

Do not treat the Succeeded phase of a dry-run as proof that the workload was updated. Check the operation's dry-run attribute and the associated source revision.

Only when the next step is a real deployment in the practice environment, use the following command with the same reviewed revision and options:

~~~powershell
argocd app sync $application --app-namespace $applicationNamespace --revision $revision --prune=false --dry-run=false --preview-changes
~~~

This command can apply changes after the interactive prompt. Re-read what is displayed; if the revision, Application, scope, or options differ from your prepared record, stop the practice flow and review the inputs. Do not add `--assumeYes` when the goal of this step is to review and decide based on the specific content.

If the exercise only requires producing a sync plan, finish after recording the preview results and do not run the real deployment command. The deliverable of a preview step is an evidence-backed plan, not necessarily creating another operation.

## 15. Working with multi-source Applications

A single Git SHA is insufficient to describe an Application that combines a chart with values from another repository. Build a mapping table first:

| Source position | Identity | Revision to record |
| --- | --- | --- |
| 1 | Repository/chart providing resources | Chart version or Git commit matching source type |
| 2 | Values repository using `ref` | Full Git commit |
| 3, if present | Additional manifest source | Specific revision of that source itself |

Positions in the `--source-positions` flag are 1-based. If the order of `spec.sources` changes, you must rebuild the mapping; do not reuse position numbers from an old record.

PowerShell example for previewing two sources after replacing the placeholders with real revisions:

~~~powershell
$chartRevision = 'YOUR_CHART_VERSION'
$valuesRevision = 'YOUR_VALUES_GIT_COMMIT_SHA'

argocd app manifests $application --app-namespace $applicationNamespace --revisions $chartRevision --source-positions 1 --revisions $valuesRevision --source-positions 2

argocd app diff $application --app-namespace $applicationNamespace --revisions $chartRevision --source-positions 1 --revisions $valuesRevision --source-positions 2
~~~

To dry-run the same source set:

~~~powershell
argocd app sync $application --app-namespace $applicationNamespace --revisions $chartRevision --source-positions 1 --revisions $valuesRevision --source-positions 2 --dry-run --prune=false
~~~

If you only pin source 1 and leave source 2 tracking main, values can still change between preview and sync. Record the entire set of relevant revisions; do not rely on a single `revision` field to conclude the whole Application is pinned.

Multi-source selection flags are documented in the [app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/) and [app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/) references. With a different CLI version, verify the syntax before use. If a third source is added, the workflow must track that source too rather than keeping the two-source example unchanged.

## 16. Reading the Sync dialog in the UI

Tab names and layout can vary by version, but the verification sequence remains similar:

1. Open the right Application and read the project, target cluster, namespace, and sources.
2. Refresh data if needed, inspect the diff and manifests for the intended revision.
3. Open the Sync dialog and check the revision for each source.
4. Check whether the entire Application or a subset of resources is selected.
5. Read the state of prune, force, replace, apply, and other displayed options.
6. Cross-check the resources to be created, updated, or deleted against the recorded plan.
7. Start the operation only when all displayed values match the determined scope.

Do not look only at the state of one checkbox. An option may be set at the Application level or on resource annotations without the dialog showing every detail. Therefore, reading manifests and configuration remains necessary.

If you change the revision inside the dialog, the diff you looked at earlier may no longer correspond. Re-inspect the data for the newly selected revision rather than relying on a snapshot of the old diff.

If sync permissions or a sync window block the action, read the message and project policy. Sync windows can affect manual syncs as well; permission to run manually during a window must be configured accordingly. Do not treat UI actions as a way to bypass those constraints. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/)

## 17. Verifying the revision after the operation runs

Previewing defines intent; after syncing, you still need to verify the outcome. Read again:

~~~shell
argocd app get catalog-dev --app-namespace argocd --show-operation -o yaml
~~~

In the resulting operation, check the revision, source, dry-run/prune options, phase, timestamps, and resource messages. For multiple sources, check both the `revisions` and `sources` lists of that same operation.

Do not rely solely on the `Synced` status at the top of the screen as proof that the chosen commit was deployed. If the Application continues tracking a moving branch, a new comparison right after the operation may already point to another revision. Keep operation evidence separate from current comparison state.

You can wait for health using the command supported by your version:

~~~shell
argocd app wait catalog-dev --app-namespace argocd --health --timeout 300
~~~

The wait command waits for health conditions, while operation results and application testing still need to be checked separately. [argocd app wait reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

If the operation succeeded while resources needing pruning remain because you intentionally disabled prune, the Application may remain OutOfSync. That should be explained from the plan rather than turning prune on just to make the status turn green. Review the extra resources, ownership, and the appropriate handling decision.

## 18. Practice exercise and completion criteria

Practice with a small change in your test repository, such as changing an image confirmed to exist and editing a ConfigMap value. Do not add force, replace, or hooks with external side effects to complete the basic exercise.

Perform these steps:

1. Record the Application, Application namespace, project, and destination.
2. Choose a full commit; record the source and overrides affecting rendering.
3. Inspect manifests and diff at that exact commit.
4. List each resource expected to be created, updated, and potentially pruned.
5. Confirm whether there are any hooks, waves, or cluster-scoped resources.
6. Run a dry-run if the practice environment permits, and inspect the exact dry-run operation.
7. If performing a real deployment step, run it with the same recorded revision and options.
8. Cross-check the operation revision, resource statuses, and health afterward.

The exercise is complete when you can hand someone else a short record containing the specific source/revision, affected resources, execution options, and preview evidence. The reader must be able to distinguish the tracked branch, the selected commit, and the actual operation revision.

Self-check questions:

- If main receives a new commit after you view the diff, which commit will the current sync command pick up?
- If only the Deployment is selected, which dependencies or hooks are skipped?
- If the diff does not display Secrets, what other evidence still needs to be read?
- If a dry-run succeeded, what still has to be verified during a real deployment?
- If prune is disabled, why do you still need to inspect force/replace and hook behavior?

When you can answer these using data from the Application you are working on, manual sync becomes a clearly scoped deployment decision that can be verified afterward.
