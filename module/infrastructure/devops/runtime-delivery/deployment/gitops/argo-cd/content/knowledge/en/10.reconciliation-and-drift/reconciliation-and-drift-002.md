# Distinguishing Refresh and Hard Refresh

Refresh asks Argo CD to reconcile an Application again. Hard refresh adds a request to refresh related caches, especially the manifest cache used to generate desired state. Both operations provide updated comparison data; sync is the operation that applies desired state to the cluster according to deployment policy.

An important operational point: a refresh can detect a new diff. If the Application has auto-sync enabled, the controller may proceed to deploy under that policy. Therefore, understand both the refresh type and the Application's policy before using it for investigation.

This lesson guides you in choosing the right operation, reading post-refresh evidence, and practicing with a ConfigMap in a lab environment.

## 1. Separating Source Data, Desired State, and Live State

A comparison involves three layers:

| Layer | Example | Question to Check |
| --- | --- | --- |
| Declared source | Repository, revision, path, chart, values | What is Argo CD being asked to read? |
| Desired manifests | ConfigMap generated from the source | What is the current desired render output? |
| Live resources | ConfigMap currently in Kubernetes | What configuration is currently in the cluster? |

Argo CD uses caches to reduce the cost of fetching sources, generating manifests, and observing the cluster. Not every open of the Application page re-fetches and re-renders everything from scratch.

You can picture it as:

~~~mermaid
flowchart LR
    A["Source and revision"] --> B["Render or fetch manifests cache"]
    B --> C["Desired manifests"]
    D["Cluster and live observation cache"] --> E["Compare"]
    C --> E
    E --> F["Sync status, health, conditions"]
    F --> G["Sync if requested/permitted by policy"]
~~~

When displayed information looks stale, identify which layer is wrong. Clearing cache does not replace fixing source URLs, revisions, access permissions, or workload errors.

## 2. What Does Normal Refresh Do?

CLI:

~~~powershell
argocd app get orders-dev --refresh
~~~

`--refresh` requests refreshing Application data when retrieving info. The controller runs the associated reconcile/compare process; caches that are still valid may still be reused.

Thus, normal refresh is appropriate when you want Argo CD to re-check source and state without actively asking to discard valid manifest cache from the previous render.

A new commit on a tracked branch typically provides a new revision to generate or select corresponding desired manifests. You do not need to run hard refresh as a mandatory ritual for every commit.

However, refresh does not promise that:

- A pinned revision will automatically switch to the latest branch commit.
- All external dependencies will be re-downloaded the way you expect.
- Auth errors or template errors will be fixed.
- Live resources will be updated immediately.

Official flag semantics are described in [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

## 3. Which Cache Does Hard Refresh Affect?

CLI:

~~~powershell
argocd app get orders-dev --hard-refresh
~~~

The CLI describes hard refresh as refreshing Application data along with the target manifests cache. Current annotation docs state that the `hard` value requests invalidation of the manifest cache and target cluster state cache before refreshing. See [refresh annotation](https://argo-cd.readthedocs.io/en/stable/user-guide/annotations-and-labels/#refresh).

The differences can be read as follows:

| Aspect | Refresh | Hard refresh |
| --- | --- | --- |
| Requests re-reconciling Application | Yes | Yes |
| May reuse still-valid manifests cache | Yes | Requests refreshing related manifests cache |
| Useful when suspecting render/cache output does not reflect current inputs | Initial check step | Intentional diagnostic check |
| Automatically changes targetRevision in spec | No | No |
| Is a manual sync command | No | No |
| May lead to auto-sync under existing policy | Yes | Yes |

Hard refresh is not a command to flush all of Redis, restart repo-server, or re-clone every repository on the system. It sends a request for the selected Application; how underlying data is refreshed is handled by the controller and the deployed version's caching mechanism.

Similarly, do not treat hard refresh as a guarantee that every plugin, credential helper, or external service discards its own cache. If custom tooling is involved, understand its caching behavior as well.

## 4. Why Does a Manifests Cache Exist?

Generating manifests may require cloning Git, downloading charts, reading dependencies, or running Helm, Kustomize, or plugins. If inputs have not changed, reusing results reduces load significantly.

Argo CD assumes manifests generally change with the source and known inputs. Operational documentation notes that a remote Kustomize base or a chart whose contents changed without bumping the version can cause desired content to change while the primary source revision/version stays unchanged. See [High Availability — repo-server](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#argocd-repo-server).

This explains one case for using hard refresh:

~~~text
Primary application revision: unchanged
Remote base referenced by application: changed
Cached render output: may still be the previous version
Hard refresh: requests recalculation via cache-refresh mechanism
~~~

Caches have TTLs and invalidation conditions; the source polling interval does not equal the manifests cache lifetime. Do not infer that the controller can only see a new commit after the entire cache expires.

If you have to hard refresh frequently because dependencies change under the same revision, evaluate the immutability of your inputs. Pinning remote bases, keeping chart versions aligned with content, and managing dependencies make results more reproducible.

## 5. How Does Refresh Differ from Sync?

Suppose Git desires:

~~~yaml
data:
  MESSAGE: from-git-v2
~~~

The live ConfigMap is still:

~~~yaml
data:
  MESSAGE: from-git-v1
~~~

Refresh can update the comparison result to `OutOfSync`. It is not yet a manual sync request to change the live ConfigMap to v2.

The sync command is a separate operation:

~~~powershell
argocd app sync orders-dev
~~~

This command modifies the cluster according to the corresponding scope, options, and policy. Do not run it just to inspect status if your current goal is investigation.

However, when auto-sync is enabled, the workflow can continue:

~~~text
Refresh → detects desired/live difference → controller evaluates auto-sync → sync
~~~

Therefore, the accurate phrasing is that refresh is not a manual apply button, yet there is no guarantee that "refresh can never lead to workload changes." Inspect auto-sync, sync windows, and the actors managing the Application.

Automated policies and self-heal are documented at [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 6. Comparison with Easily Confused Operations

| Operation | Primary Scope |
| --- | --- |
| Reload browser page | Refreshes the UI and browser read requests |
| Application refresh | Requests Argo CD to reconcile the Application again |
| Application hard refresh | Reconciles again while requesting refresh of related caches |
| Application sync | Deploys desired manifests to the cluster |
| Restart Deployment workload | Triggers a workload rollout |
| Restart repo-server/controller | Affects Argo CD service processes |
| Refresh ApplicationSet | Requests the ApplicationSet controller to update Application generation |

Pressing F5 in the browser is not equivalent to the `refresh: hard` annotation on an Application. Conversely, hard refresh does not restart application Pods like a rollout restart.

Refreshing an Application does not make an ApplicationSet change its template or re-select its cluster list. If an Application's source or policy is overwritten by an ApplicationSet, fix it at the source generating the Application.

Do not use restarting Argo CD services as the default next step when a refresh does not give the expected result. Read conditions, revision, and processing errors first to pinpoint the issue.

## 7. Using the CLI in a Short Observation Sequence

Start with current state:

~~~powershell
argocd app get orders-dev
argocd app get orders-dev --show-operation
~~~

If fresh comparison data is needed:

~~~powershell
argocd app get orders-dev --refresh
~~~

Then inspect desired manifests and diff:

~~~powershell
argocd app manifests orders-dev
argocd app diff orders-dev
~~~

If evidence indicates the render cache needs refreshing:

~~~powershell
argocd app get orders-dev --hard-refresh
argocd app manifests orders-dev
argocd app diff orders-dev
~~~

Replace `orders-dev` with the Application under inspection. For Applications outside the control-plane namespace, specify the right namespace using the appropriate CLI flag, for example:

~~~powershell
argocd app get orders-dev --app-namespace team-orders --refresh
~~~

You do not need to pass both `--refresh` and `--hard-refresh` in the same request. Clearly choose the goal of the check and record which refresh type was performed.

The command may wait for processing or time out. A timeout error when retrieving refresh results does not mean a sync operation failed; inspect the controller, conditions, and actual operation state.

## 8. Using Annotations When Operating via the Kubernetes API

Normal refresh:

~~~powershell
kubectl -n argocd annotate application orders-dev argocd.argoproj.io/refresh=normal --overwrite
~~~

Hard refresh:

~~~powershell
kubectl -n argocd annotate application orders-dev argocd.argoproj.io/refresh=hard --overwrite
~~~

These commands modify Application metadata to send a request to the controller; the namespace must be where the Application resides, not necessarily the workload namespace.

The controller removes the annotation after processing according to the refresh mechanism. Documentation also mentions an accompanying timestamp annotation for request identification; you do not need to set an arbitrary timestamp manually to use the two example commands. See [Annotations and Labels](https://argo-cd.readthedocs.io/en/stable/user-guide/annotations-and-labels/).

Do not put the `refresh: hard` annotation into long-lived Git templates as a permanent setting. A management source that continuously re-adds the annotation after the controller removes it can generate many unnecessary requests.

The annotation disappearing does not prove the app is Healthy or that sync succeeded. Check comparison results and conditions. A processed request can still end with a manifest-generation error.

If the Application has reconcile skipping enabled or the controller cannot process its queue, adding the annotation alone does not guarantee the request will complete.

## 9. Using the UI and Understanding Displayed Data

On the Application details screen, the UI typically provides a Refresh action and a Hard Refresh option in the corresponding menu. Placement can vary by version, so verify the exact action name before selecting it.

After requesting:

1. Confirm there is no longer an in-progress request indicator, if shown by the UI.
2. Check the source/revision the Application is observing.
3. Read sync status, health, and conditions.
4. Inspect the diff and manifests of relevant resources.
5. If an operation ran, correlate its timestamp with the refresh.

Do not conclude refresh failed simply because the label still says `OutOfSync`. If desired and live actually differ, keeping that status is the correct result.

Similarly, an Application can remain `Degraded` after a hard refresh because Pods are still failing. Refresh re-evaluates status; it does not fix images, app configuration, or database connectivity.

## 10. Reading Evidence After Refresh

You can inspect a filtered snapshot:

~~~powershell
$appState = kubectl -n argocd get application orders-dev -o json | ConvertFrom-Json

[pscustomobject]@{
  ReconciledAt = $appState.status.reconciledAt
  SyncStatus = $appState.status.sync.status
  Revision = $appState.status.sync.revision
  Health = $appState.status.health.status
  OperationPhase = $appState.status.operationState.phase
  OperationStarted = $appState.status.operationState.startedAt
  OperationFinished = $appState.status.operationState.finishedAt
}

$appState.status.conditions | Select-Object type, message
~~~

For multi-source setups, inspect `status.sync.revisions` along with `status.sync.comparedTo.sources` instead of a single revision. A change in a values Git source or dependency can affect desired state even if the first source did not change.

`operationState` may belong to a previous operation. Do not use an old `Succeeded` phase to prove the current refresh rendered properly or deployed a new revision.

`reconciledAt` is a reference timestamp for the reconciliation process, not an independent checklist for every failure type. Cross-check it with revisions, conditions, and manifest contents. Detailed status update behavior can vary by version and configuration.

When live information looks wrong, inspect the resource directly using the right kube context and namespace. Looking at the wrong cluster or an identically named resource is not fixed by a hard refresh.

## 11. When Should Hard Refresh Be Used?

Several cases have clear justification:

**Suspecting manifests cache reflects earlier inputs.** For example, the main source kept its revision while a mutable dependency changed. Hard refresh helps re-check the rendered output.

**Fixed the root cause of a manifest-generation error and need to verify.** For example, credentials or the render environment were fixed, yet stale errors still appear. Hard refresh can re-trigger manifest generation; it does not replace actually fixing auth or trust.

**Local comparison and Argo CD do not match after confirming identical inputs.** Check revision, path, values, tool versions, and overrides first. If cache is still suspected, hard refresh is an intentional check.

**Suspecting target observation data is stale.** Hard refresh is documented to request refreshing the target cluster state cache. However, if watches, permissions, or cluster networking are broken, fix that root cause instead of refreshing repeatedly.

Do not run hard refresh just because you want the status to turn green. The accurate result may be OutOfSync, Unknown, or an error condition needing investigation.

## 12. Cases That Hard Refresh Does Not Solve

| Case | Why Refresh Is Not Enough |
| --- | --- |
| Application pins commit A, but user wants commit B | Authoritative source revision must be updated |
| Values file is overridden by parameters | Overrides must be fixed or removed in the right place |
| AppProject disallows source/destination | Policy must be updated or an allowed source/destination chosen |
| Git token lacks read access | Correct credentials and scope are required |
| Image does not exist or node lacks pull permission | Image/workload issue must be resolved |
| Live drift is ignored in diff | Refresh still applies existing comparison rules |
| ApplicationSet overwrites with old spec | Authoritative template or generator must be updated |
| Cluster watch or API is unreachable | Connectivity, permissions, and observer cache must be fixed |
| Template generates random data | Stable render inputs are needed |
| Operation fails on apply or hook | Operation error must be read, not just comparison refreshed |

Argo CD supports ignoring certain differences or reducing which updates trigger reconciliation. Hard refresh does not automatically erase those rules. Refer to [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/) and [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/).

A raw object fetched from Kubernetes contains many system statuses and metadata fields. Not every difference relative to a Git file is treated by Argo CD as drift. Read the comparison logic and ignore configuration before concluding the cache is wrong.

## 13. Polling, Webhooks, and Caches Have Distinct Roles

A refresh can stem from multiple triggers: periodic polling, resource events, Application changes, webhooks, or manual requests.

Webhooks notify Argo CD of source events so it processes them sooner rather than waiting for the polling interval. They are not direct sync commands and do not turn every request into a hard refresh by default. Refer to [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/).

If new commits are only picked up after a user clicks refresh, check:

- Whether the Application tracks the right branch and path.
- Whether webhooks reach the right endpoint and match the repository.
- Whether path-filtering settings are skipping the event.
- Whether reconcile intervals and queues are appropriate.
- Whether the controller or repo-server has errors.

Do not schedule hard refreshes across all Applications every few seconds just to mask broken webhooks or mutable dependencies. Regenerating manifests and refreshing cluster observation incur CPU, network, API, and processing-time costs.

In an incident affecting multiple Applications, gather data and scope the impact before triggering a mass hard refresh. A small, fast-building Application does not represent the cost of a large repository or heavy plugin.

## 14. Lab: Refresh Detects Differences Without Syncing

Lab repository:

~~~text
runtime-config/
└── refresh-lab/
    └── configmap.yaml
~~~

Initial `configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: refresh-demo
data:
  MESSAGE: from-git-v1
~~~

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: refresh-lab
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/runtime-config.git
    targetRevision: main
    path: refresh-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: refresh-lab
~~~

Replace the URL, prepare the project, connect the repository, and create the target namespace. The example Application does not have auto-sync enabled.

Steps:

1. Create the Application and inspect the desired ConfigMap v1.
2. Perform the initial sync in the lab environment to establish the live v1 baseline.
3. Change Git to `MESSAGE: from-git-v2`, commit, and push.
4. Run a normal refresh.
5. Inspect desired manifests, diff, and the live ConfigMap.
6. Sync only after observing the difference.

Observation commands:

~~~powershell
argocd app get refresh-lab --refresh
argocd app manifests refresh-lab
argocd app diff refresh-lab
kubectl -n refresh-lab get configmap refresh-demo -o yaml
~~~

Result to explain: desired can be v2 while live remains v1 and the Application is OutOfSync. Running hard refresh afterward can continue yielding the same result because cache was not what kept live at v1.

If an automated mechanism synced it, inspect the Application's actual policy and whatever source manages it. Do not rewrite your observation as "refresh auto-applied" when auto-sync was actually responsible.

## 15. Additional Lab: Drift and Out-of-Revision Inputs

**Test live drift.** Once the baseline is confirmed and auto-sync remains off, edit `data.MESSAGE` of the lab ConfigMap to `live-only` using a Kubernetes management tool, for example:

~~~powershell
kubectl -n refresh-lab edit configmap refresh-demo
~~~

Run refresh and read the diff. Desired must continue coming from Git, while live reflects the direct change. Hard refresh does not turn `live-only` into the new state in Git.

**Test a mutable dependency in a separate lab.** A Kustomization can reference a remote base by branch:

~~~yaml
resources:
  - 'https://git.example.com/labs/shared-base.git//config?ref=lab-moving-base'
~~~

Keep the primary source commit unchanged, modify the base branch contents, and compare normal refresh with hard refresh. Depending on the current cache, normal refresh may already see the new content or still use the previous result; there is no requirement that the two operations must always produce different output.

The goal is to determine whether hard refresh recalculates desired manifests under the conditions being investigated and record which dependency was used. After the test, switch to an immutable ref if reproducibility is needed.

Do not retag charts or modify shared dependencies of real environments just to stage a cache scenario. Experiments must use dedicated lab sources.

## 16. Operational Selection Workflow

You can use this decision flow:

~~~text
Data looks stale?
  → Confirm correct Application, cluster, namespace, and source revision
  → Check automated policy and operations
  → Normal refresh
  → Read conditions, desired manifests, and live state
  → If there is reason to suspect render/target cache: hard refresh
  → Compare before/after evidence
  → Fix source, permissions, or workload according to actual root cause
~~~

Minimum evidence should include:

~~~text
Application and namespace:
Argo CD version:
Requested source/revision:
Resolved revision(s):
Refresh type and time:
Sync policy:
Comparison result:
Conditions:
Desired/live difference:
Operation phase and time:
Reason hard refresh was used:
Observed result:
~~~

This lesson is complete when you can choose the refresh type suited to the hypothesis being tested, distinguish refreshing comparison from deploying, and explain outcomes using revisions, manifests, live state, and Application policy.
