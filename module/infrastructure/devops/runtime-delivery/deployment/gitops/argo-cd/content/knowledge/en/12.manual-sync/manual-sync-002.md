# Using the UI or `argocd app sync` to synchronize

## 1. The goal of a manual sync

A change merged into Git does not automatically mean that change is running on Kubernetes. For an Application using a manual sync policy, Argo CD still observes the source, renders the desired manifests, and compares them against the cluster. The operator decides when to start a sync operation.

For example, Git has changed a ConfigMap from `message: release-a` to `message: release-b`, while the cluster still holds `release-a`. The Application may show `OutOfSync`. The operator verifies the right commit, the right environment, and the differences, then syncs via the UI or CLI. Both methods ask Argo CD to execute the operation; there is no need to run both for the same change.

After this lesson, you should be able to:

- Identify the right Argo CD server, Application, source, and destination before syncing.
- Run a sync using the UI or `argocd app sync`.
- Read the operation outcome, individual resource results, and Application status afterward.
- Recognize when you must fix the source, permissions, or environment before retrying.

The focus is on an existing Application. Installing Argo CD, connecting repositories, creating Applications, and designing approval workflows are separate prerequisites.

## 2. Distinguishing sync from observation operations

| Action | Purpose | Does it request deploying changes to target resources? |
|---|---|---|
| Refresh | Update comparison data and Application status | Not a sync request |
| Hard refresh | Also refresh target manifest cache | Not a sync request |
| Diff | View differences between desired state and running state | No |
| Sync | Initiate an operation to apply the selected state | Yes |
| Wait | Wait for specified status conditions | Does not initiate a sync |
| Rollback | Redeploy a previous deployment state via the rollback mechanism | Separate operation; requires reviewing source state |

Refresh can make you see new changes in Git. Clicking Refresh repeatedly does not substitute for Sync. Conversely, if the Application has automated sync enabled, a reconciliation may trigger an automatic sync according to that policy. When practicing manual sync, verify the actual policy before observing behavior. Refer to the refresh flags in the [`argocd app get` command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

A sync also does not modify commits in the repository. If you deploy a revision different from the one the Application is tracking, subsequent comparisons still rely on the Application's current source configuration.

## 3. Confirming identity and scope before acting

The name `payment` can appear in both staging and production environments. Checking only the application name is not enough. Before syncing, record:

1. The Argo CD server address and logged-in account.
2. The Application name, Application namespace, and its AppProject.
3. The repository, path or chart, and revision of each source.
4. The destination cluster and destination namespace.
5. The sync policy, sync options, and annotations affecting operations.

The namespace containing the Application object belongs to Argo CD management. The destination namespace holds the deployed workloads. These two namespaces can differ. The `--app-namespace` flag selects the Application's namespace when the system supports Applications in multiple namespaces; it does not change the workload deployment destination.

In normal CLI mode connecting to the Argo CD API server, the Argo CD context and Kubernetes context are two separate configurations. The following command lists configured Argo CD contexts:

```sh
argocd context
```

The examples below specify `--argocd-context lab-argocd` to make the server being used explicit. Replace `lab-argocd` with a real logged-in context. Do not assume that switching `kubectl` context automatically changes the Application's destination. That destination lives in `spec.destination` and is used by Argo CD during sync. Listing/selecting contexts is described in the [`argocd context` documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_context/).

## 4. Reading source, manifests, and diff

Assume the lab Application is named `manual-sync-lab`. First refresh data and inspect its details:

```sh
argocd app get manual-sync-lab --argocd-context lab-argocd --refresh
argocd app get manual-sync-lab --argocd-context lab-argocd -o yaml
argocd app manifests manual-sync-lab --argocd-context lab-argocd
argocd app diff manual-sync-lab --argocd-context lab-argocd
```

Application details confirm the source and destination. Manifests show the actual output after Helm, Kustomize, or the corresponding tool renders them. Diff helps identify which fields will change compared to live resources. Do not just read source YAML files while ignoring parameter overrides or the rendering process.

When reading the diff, answer three questions: which resources will be created, which resources will be updated, and which resources exist only in the cluster and are no longer in the target set? Pay special attention to changes in namespace, selectors, resource names, and storage specifications. A rename can turn into creating a new resource and leaving an old resource behind that needs separate handling.

The diff command can return a non-zero exit code when differences are detected. In scripts, distinguish between differences found and errors fetching data or rendering; current documentation specifies exit code `1` for differences and `2` for general errors. Additionally, `argocd app diff` omits Kubernetes Secrets, so do not use the absence of a Secret in the diff to conclude Secret data has not changed. See the [`argocd app diff` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

Do not include sensitive data from manifests or diagnostic output in widely shared reports. For this lab, only use a ConfigMap containing an illustrative string.

## 5. Syncing via the web UI

The basic UI flow is to open the Application, select **Sync**, review the options panel, and select **Synchronize**. Button names and layout positions may vary between versions. This flow is introduced in [Argo CD Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/).

Follow this sequence:

1. Open the right Argo CD address, find and open `manual-sync-lab`.
2. Confirm the project, repository, path/chart, and destination directly in the Application details.
3. Refresh data if needed, inspect the diff, and note the revision being displayed.
4. Click **Sync** to open the operation configuration panel.
5. Check the revision and the selected resource set. For the lab, sync the entire Application.
6. Check options such as prune, force, replace, and dry run. Only enable options with a clear purpose.
7. Click **Synchronize** once, then monitor the operation that was created.

If the panel displays multiple revisions because the Application has multiple sources, read each corresponding source carefully. Do not treat a Git commit of a values repository as if it were a Helm chart version.

After confirming, open the operation details and related resources. Look for success/failure status, error messages, applied resources, and unprocessed resources. Looking only at the summary color in the Applications list easily misses a waiting hook or a rejected resource.

Do not assume every confirmation screen selects all resources. If you previously selected some resources in the tree, check the scope included in the Sync panel. Partial selection means something different from syncing the entire Application.

## 6. Syncing via the CLI

After checking the source, destination, and diff, the minimal command for an Application is:

```sh
argocd app sync manual-sync-lab --argocd-context lab-argocd
```

This command asks Argo CD to start a sync. It does not invoke `kubectl apply` from your machine to deploy directly to the destination cluster. Argo CD executes the operation using the mechanism and cluster access permissions configured for the system.

The example intentionally selects a single Application by name. The CLI also supports multiple names, selectors, or projects. When starting out operationally, avoid copying a bulk-selection command just to save keystrokes: how many Applications are in scope is part of the deployment decision.

By default, do not add `--async` in this learning flow. With `--async`, the CLI sends the request and proceeds without waiting for the sync to finish; observing and waiting for the result still must happen afterward. A server accepting a request does not prove the workload is running. Command forms and options are described in the [`argocd app sync` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Do not assume the CLI always prompts interactively for confirmation. Complete your checks before running state-changing commands. If your version supports `--preview-changes`, you can use it to view the diff and confirm in the same CLI flow; you still need to understand the revision, scope, and sync options.

## 7. Selecting the right revision for the operation

When `targetRevision` points to a branch like `main`, the branch can advance by new commits between inspecting the diff and sending the sync request. The operator needs to know whether the approved deployment is the tip of the branch at execution time or a specific commit.

For a single-source Git Application, you can request a sync at a chosen revision:

```sh
argocd app sync manual-sync-lab --argocd-context lab-argocd --revision APPROVED_COMMIT
```

`APPROVED_COMMIT` is a placeholder and must be replaced with the real verified revision. Use the full commit SHA when the workflow requires exact commit identification. Inspect manifests and diff at that exact revision using the revision options supported by your CLI version. Do not use the diff of commit A to approve an operation deploying commit B.

The `--revision` flag selects the revision for that sync and preserves parameter overrides. It does not automatically switch `spec.source.targetRevision` to that commit and does not create a new commit in Git. If the Application continues tracking `main`, a subsequent comparison may show `OutOfSync` against the newer branch tip. To change the desired target long-term, update the source configuration through where the Application is managed.

With multiple sources, map each revision to its corresponding source. The CLI supports `--revisions` combined with `--source-positions` or `--source-names`; source positions start at 1. Use only syntax compatible with your CLI/server version and verify all relevant sources. See the multi-source examples in the [sync command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

A pinned Git commit still does not guarantee immutable image tags, remote dependencies, or external charts. Deployment records should identify the actual inputs that matter to the application.

## 8. Understanding options before enabling them

| Option or mechanism | Consideration to review |
|---|---|
| Prune | Allows deleting resources managed by the Application that are no longer in the target manifest set, per active policy |
| Dry run | Previews the apply, helping catch some issues before writing to the cluster |
| Force / Replace | Changes how resources are processed; can lead to replacement or recreation and cause disruption |
| Application/resource sync options | Can still take effect even if the command line you typed is very short |
| Resource selection | Restricts the operation to the selected set of resources |

In the lab updating a ConfigMap that keeps the same name, enabling prune is unnecessary. In real applications, not pruning after deleting manifests from Git can leave old resources behind. Choosing prune is a resource lifecycle decision, not a way to make every `OutOfSync` status disappear.

Do not add force or replace just because a sync reports an error. Immutable field errors must be evaluated against workload and data lifecycles; permission errors require fixing the appropriate permissions; render errors require fixing inputs. Changing how resources are applied does not solve every class of error.

Dry run is useful for probing, but its result does not guarantee rollout, health checks, service connectivity, and business logic will succeed during a real deployment. Admission, cluster state, and controllers can change between the two points in time.

Before the operation, check both `spec.syncPolicy.syncOptions` and the `argocd.argoproj.io/sync-options` annotation on resources. Options for apply, prune, validation, or namespace handling must be understood from the documentation for the running version. See [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

## 9. Monitoring the operation and post-sync status

After sending the request, use observation commands:

```sh
argocd app get manual-sync-lab --argocd-context lab-argocd --show-operation
argocd app wait manual-sync-lab --argocd-context lab-argocd --sync --health --timeout 60
argocd app get manual-sync-lab --argocd-context lab-argocd --refresh
```

Here `app wait` waits simultaneously for sync and health conditions for up to 60 seconds based on the passed flags. It does not issue a new sync. If it times out, inspect the status and messages again; a failed wait is not proof that all changes were rolled back. Details of wait conditions are in the [`argocd app wait` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/).

Read results in three layers:

- **Operation:** Is the submitted request running, succeeded, or failed? Which revision was used?
- **Resources:** Which resources were created/updated, which failed, and what is the exact message?
- **Application:** What are the current comparison status, workload health, and actual functional checks?

`Synced` refers to manifest comparison under Argo CD's rules. `Healthy` is a health evaluation based on resource types and configured customizations. Neither status replaces checking user paths, database access, or data correctness.

An operation can succeed, and then Git changes again and the Application becomes `OutOfSync`. Therefore, when recording results, always include the revision and timestamp. Do not compare current status against an old operation while ignoring subsequent source changes.

## 10. Do not treat sync as an atomic transaction

An Application can contain many resources. Resource A may apply successfully while resource B is rejected by an admission webhook. A failed sync does not automatically revert the entire cluster to its pre-operation state. The operator must inspect what has changed.

Applications can also use hooks, phases, and waves to coordinate ordering and wait for conditions. When an operation takes longer than expected, identify which resource or hook it is waiting on rather than immediately re-sending the command. See [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Losing the CLI connection, closing a terminal window, or hitting a client-side timeout is not enough to conclude the controller stopped the operation. Reconnect, inspect the running operation, and decide the next step from actual state.

When you need to stop a running operation, Argo CD has a dedicated command:

```sh
argocd app terminate-op manual-sync-lab --argocd-context lab-argocd
```

Use it only after confirming the right operation and the impact of stopping it. Terminate is a request to end the operation, not a rollback of changes already applied. Kubernetes controllers may continue processing resources already created. See the [`argocd app terminate-op` reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/).

If recovery is required, evaluate the current state and then choose updating Git, redeploying an appropriate revision, or following a designed rollback procedure. Do not assume redeploying old manifests reverses data migrations or side effects outside the cluster.

## 11. Selective sync is a distinct decision

The UI and CLI allow selecting a subset of resources to sync. That can be necessary in a well-assessed situation, but it easily creates a mixed state: a new Deployment using an old ConfigMap, or an updated workload while its Service has not updated.

According to the selective sync documentation, selective operations are not recorded in deployment history as a full sync, so there is no entry to roll back to; hooks also do not run. Therefore, do not use selective sync as an arbitrary shortcut past a workflow that uses hooks for pre/post checks. See [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

The lab below uses an Application with only a ConfigMap and syncs the entire Application. Configuring Argo CD to apply only `OutOfSync` resources must also be distinguished from an operator manually selecting a resource list; read the exact mechanism instead of inferring from UI labels.

## 12. Practice lab: delivering a ConfigMap from Git to the cluster

### Prerequisites

Use a dedicated lab repository and namespace. The Application `manual-sync-lab` already exists, points to the `labs/manual-sync` directory, has destination namespace `manual-sync-lab`, and uses manual sync. The destination namespace has been created according to your lab administration process. Your account has permission to view and sync the Application; Argo CD has permission to manage ConfigMaps at the destination.

This lab writes to the cluster when you actually run Sync. Only substitute names/contexts with a confirmed lab environment. The commands here do not create the repository, namespace, or Application.

### Step 1: prepare state A in Git

In the source directory `labs/manual-sync`, create `configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: manual-sync-demo
data:
  message: release-a
```

The manifest omits a namespace so the Application places the resource into the destination namespace. Commit and push the file to the revision the Application tracks. Record commit A. In the UI or CLI, refresh the Application and inspect the rendered manifests, destination, and diff.

If this is the first deployment, the ConfigMap will not yet exist in the cluster. The initial status may show the resource missing and the Application out of sync. Confirm that the target set contains the single lab ConfigMap.

### Step 2: sync state A

Choose one of the two paths:

- **UI:** open the right Application, select Sync, verify the revision and resource list, keep options appropriate for the lab, and click Synchronize.
- **CLI:** run the following command after checking the diff.

```sh
argocd app sync manual-sync-lab --argocd-context lab-argocd
argocd app get manual-sync-lab --argocd-context lab-argocd --show-operation
```

Confirm the operation succeeded. Use the Kubernetes context for the destination cluster to inspect the ConfigMap:

```sh
kubectl --context lab-cluster -n manual-sync-lab get configmap manual-sync-demo -o yaml
```

`lab-cluster` is an illustrative context name and must be replaced with your real context. The output should contain `data.message: release-a`. This `kubectl get` command only checks the live resource; it does not substitute for Argo CD's sync step.

### Step 3: switch to state B in Git

Edit only the data field in the source file:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: manual-sync-demo
data:
  message: release-b
```

Commit and push the change, and record commit B. Refresh the Application, check the diff, and read the ConfigMap in the cluster again. With a manual policy and no other actor deploying changes, target is `release-b` while live remains `release-a`.

This waiting interval is the core point of the lesson: Argo CD already sees the new desired state, but the operator has not yet started the operation to push it to the cluster. If live has already become `release-b`, check for automated sync, other automation, or actions by another user before interpreting the result.

### Step 4: sync state B and verify

Using the UI or CLI, verify commit B again and sync the entire Application. Then observe:

```sh
argocd app get manual-sync-lab --argocd-context lab-argocd --show-operation
argocd app wait manual-sync-lab --argocd-context lab-argocd --sync --health --timeout 60
kubectl --context lab-cluster -n manual-sync-lab get configmap manual-sync-demo -o yaml
```

The results should confirm that the operation applied the expected revision, the ConfigMap has `release-b`, and the corresponding difference disappeared once comparison data updated. Since the Application contains only a ConfigMap, do not interpret health as proof that a business service is running: this lab creates no such service.

Do not delete the namespace to finish the exercise. If cleanup is needed, handle it through your chosen Application/resource management workflow while understanding deletion policies, prune, and ownership. Deleting the file from Git alone will not delete the live ConfigMap until an operation allowing prune runs.

## 13. Troubleshooting common errors

| Symptom | First place to check |
|---|---|
| UI lacks Sync permission or CLI reports permission denied | Logged-in identity, Argo CD RBAC, project, and Application in scope |
| Server accepts request but ConfigMap is forbidden | Kubernetes permissions of the destination cluster connection, namespace, and resource kind |
| Cannot fetch repository or render error | Repository access, revision/path/chart, render parameters, and conditions messages |
| Reports another operation is running | Inspect current operation; avoid sending another request before knowing what it is doing |
| Sync blocked by time window | AppProject sync windows and policy allowing manual sync |
| Apply succeeded but health not reached | Controller status, events, hooks, and readiness of related resources |
| Still OutOfSync after sync | Newer revision, unpruned resources, selective sync, field modified by another controller, or diff rules |
| CLI disconnected | Reconnect, then inspect the operation and live state before re-running |

Argo CD sync permission and Kubernetes write permission are two distinct layers. Having permission to submit an operation does not guarantee Kubernetes will accept every resource.

Manual sync is also subject to sync windows per project configuration. Some windows allow manual operations, while others do not. Do not treat clicking the button or switching to the CLI as a way around a blocked window. See [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

Every retry should correspond to an understood root cause and a concrete fix. Repeating the same command, adding force, or enabling prune without reading the error can widen the blast radius without fixing the cause.

## 14. Recording a traceable deployment

A brief record should include server/context name, Application/project/destination, source revisions, resource scope, significant options, start/finish timestamps, operation outcome, and post-deployment verification evidence. For the lab, the two commits A/B and the ConfigMap values before/after are enough to explain the flow.

Distinguish three items in the record: the revision the Application is configured to track, the revision the operation actually used, and the live state checked after the operation. They may not match when the branch keeps changing or the operation deployed a specific revision.

Keep per-resource results when partial errors occur. A note saying “sync failed” lacks the information needed for the next person to know the ConfigMap changed while the Deployment did not. For systems with hooks or data, record both the steps that ran and any effects requiring inspection outside Kubernetes.

## 15. Self-check questions

1. Does Refresh push a new ConfigMap to the cluster in an Application using manual sync?
2. Which connections do `--argocd-context` and `kubectl --context` affect?
3. Why must you check the revision in the Sync panel after already inspecting the diff?
4. Does a `wait` timing out after 60 seconds automatically cancel a running operation?
5. When one resource applies successfully and another fails, can you assume the cluster automatically reverted entirely to its previous state?
6. Why can selective sync break the assumptions of a hook-based workflow?
7. Are a successful sync and `Healthy` enough to conclude business functionality is correct?

Core answers: refresh only updates observation data; the Argo CD context selects the management server while the Kubernetes context selects the cluster for the corresponding Kubernetes command; revisions can move with branches; timing out does not prove the operation stopped; sync is not an all-or-nothing self-reverting transaction; selective sync skips hooks under the mechanism described; and Argo CD statuses must be complemented by appropriate functional checks.