# Performing Manual Sync and Monitoring Results

Manual sync means asking Argo CD to bring an Application's resources to the target state after an operator has reviewed the changes. A sync must be tied to the **right Application, revision, cluster, namespace, and resource scope**, and then monitored to an evidence-backed outcome.

In the **First Application** chapter of the `DEVOPS_ARGO_CD` module, this lesson focuses on executing sync via CLI/UI and reading progress. The goal is to know what has been deployed, what is still waiting, and when to investigate rather than continuing to click Sync.

## 1. Refresh, Diff, and Sync Serve Three Distinct Tasks

| Task | Question | Does It Request Changing the Workload? |
|---|---|---|
| Refresh | What are the latest observed data and comparison result? | Not a command requesting sync |
| Diff | Which resources/fields differ between target and live? | Not a deployment |
| Sync | Execute the operation to bring resources to the selected target | Yes |

In an auto-sync environment, new data after a refresh may trigger action according to policy. This lab uses **Manual** to cleanly separate the observation step from the deployment step.

Workflow:

```text
Choose target -> read desired manifests -> inspect diff -> request sync
                                                              |
                                                              v
                 check service <- check resources <- monitor operation
```

A "request accepted" message or a CLI command exiting without error at submission time is not enough to conclude the service is running at the desired version.

## 2. Prerequisites and Lab Application

Use a single-source Application named `first-web`, with the configuration:

| Attribute | Lab Value |
|---|---|
| Application namespace | `argocd` |
| Source | Lab repo under your control |
| Tracked revision | `main` |
| Path | `apps/first-web` |
| Target cluster | Lab cluster, e.g., `https://kubernetes.default.svc` |
| Workload namespace | `gitops-demo` |
| Resources | Deployment and Service `first-web` |
| Baseline | One ready Nginx replica, Service selecting label `app: first-web` |
| Policy | Manual, no HPA, hooks, or special sync options yet |

The application has been created and the baseline is working. If this is the initial deployment, the process is similar, though the initial diff will mainly consist of resources that do not exist yet.

The account needs sync permission in Argo CD; the AppProject must allow the source/destination/resources; the Argo CD identity at the target cluster needs appropriate permissions. Being able to view the UI does not by itself prove deployment permission.

Sync windows can affect both manual and automated syncs, with allow/override mechanisms depending on configuration. If an operation is blocked by a window, read the active policy rather than trying to bypass it from the CLI. [Argo CD Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/)

## 3. Make a Small Change in Git

In `apps/first-web/deployment.yaml`, change only the replica count from `1` to `2`:

```yaml
spec:
  replicas: 2
```

Keep the image, selector, Pod template, and Service unchanged. This is a Deployment scale change, not an image change or a new Pod template.

From the lab repo, inspect the diff and then commit/push to the right branch:

```bash
git branch --show-current
git diff -- apps/first-web/deployment.yaml
git add apps/first-web/deployment.yaml
git commit -m "Scale first web lab to two replicas"
git push origin main
git rev-parse HEAD
```

Record the SHA of the pushed commit. In the remaining commands, **`COMMIT_SHA` is a placeholder that must be replaced with the full SHA of this commit**.

Avoid concurrent changes in the lab. If another team keeps pushing to `main`, distinguish the new branch head from the commit reviewed for your deployment.

## 4. Verify the Right Application and Revision Before Syncing

### 4.1. Confirm Both Contexts

```bash
argocd context
kubectl config current-context
argocd app get first-web --app-namespace argocd --refresh --show-operation
```

The Argo CD CLI context selects the management server; the kubeconfig context selects the cluster for your kubectl commands. They are not a single shared context list.

Re-read source, destination, policy, conditions, and any current operation. If an operation is already running, identify what it is before sending a new request.

`app get` supports refreshing, showing operations, and resource presentation formats. Use it to retrieve fresh information scoped to the right Application. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

### 4.2. Inspect Manifests and Diff for the Selected Commit

```bash
argocd app manifests first-web --app-namespace argocd --revision COMMIT_SHA
argocd app diff first-web --app-namespace argocd --revision COMMIT_SHA
```

Expect the Deployment to have `replicas: 2` while live has `1`, and the Service to have no unintended changes. If you see different images, permissions, namespaces, or deletions, explain them before deploying.

`app diff --revision` compares live against the specified revision. Having a diff normally makes the CLI return a non-zero exit code; distinguish "differences found" from an error failing to compute the diff. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/)

A small pre-sync decision checklist:

| Item | Value to Confirm |
|---|---|
| Application | `argocd/first-web` |
| Destination | Right cluster and `gitops-demo` |
| Deployed revision | Reviewed `COMMIT_SHA` |
| Expected change | Deployment replicas `1 → 2` |
| Resource deletions | None in this lesson |
| Scope | Entire lab Application, no multi-app selector |
| Special options | Do not add force/replace/prune for this change |

## 5. Manual Sync via CLI

### 5.1. Submit a Request for One Application and One Revision

```bash
argocd app sync first-web --app-namespace argocd --revision COMMIT_SHA
```

`--revision` selects the revision for the sync operation. Options like `--async`, `--dry-run`, `--prune`, and `--resource` serve different purposes; do not stack them just because a sync does not finish as quickly as hoped. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/)

For an Application tracking `main`, picking a revision for one operation does not permanently pin the tracking configuration to that SHA. After the operation, still verify `spec.source.targetRevision` and the revision the application is comparing against.

### 5.2. Understand Wait and Asynchronous Modes

A standard sync command follows progress. When you want to submit the request and monitor separately, you can use:

```bash
argocd app sync first-web --app-namespace argocd --revision COMMIT_SHA --async
```

Choose only one of the two approaches for the same execution. With `--async`, the CLI returns control before the sync completes; a subsequent monitoring step is mandatory to know the result.

If your terminal loses connection or you interrupt the CLI process, do not assume the server-side operation was canceled. Reopen a session and read the Application status before deciding what to do next.

### 5.3. Dry-Run Is a Check with Limits

The CLI offers `--dry-run` to preview the apply operation without modifying the cluster per that mode's semantics. A preview result does not prove Pods will schedule, pull images, or pass readiness; those must be observed after an actual deployment.

For a lab changing only replicas, reviewing desired manifests/diff and checking scope provides the primary decision evidence. There is no need to try every advanced option during a first sync.

## 6. Manual Sync via UI

If using the UI, enforce the same decisions on Application/revision/scope:

1. Open the right Application `first-web` in the `argocd` management namespace.
2. Click Refresh if needed, and review source/destination and Diff.
3. Click **Sync** to open the operation configuration panel.
4. Check the revision; for this lesson, use the reviewed SHA if the UI lets you specify a revision for the sync run.
5. Keep the resource scope to the lab Application, confirming Deployment/Service point to the right destination.
6. Leave prune/force/replace unchecked for this replica-scaling change.
7. Click **Synchronize**, and monitor the operation and per-resource messages.

If the UI selects the branch head instead of a SHA, re-read the resolved revision right before executing. Do not use a diff from an older commit to approve an operation targeting a newer commit.

Button names/layouts may change across versions. What must remain consistent are the same five facts: Application, revision, destination, resource scope, and sync options.

## 7. Monitor the Operation, Not Just the Application Card Color

### 7.1. Three Signals to Read Independently

| Signal | What Is Being Described |
|---|---|
| Operation phase/message | Progress and result of the specific execution run |
| Sync status | Does live configuration match the target being compared? |
| Health | Do resources meet the evaluated health conditions? |

An operation may be `Running` while resources already match configuration but have not yet reached health. Likewise, an old `Succeeded` operation does not guarantee live still matches if Git or the cluster changed afterward.

Health depends on resource kind and health checks. For a Deployment, rollout/generation/replica states are used for evaluation; it does not replace business testing of the application. [Argo CD Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/)

### 7.2. Common Operation Phases

| Operation Observation | How to Respond |
|---|---|
| Running / waiting on resources | Read the message and the state of the objects being waited on |
| Succeeded | Cross-check revision, sync/health, and service test |
| Failed / error | Read each resource's result, preserve evidence before retrying |
| Terminating | Monitor to final state, identify which parts were applied |

A sync is not an atomic transaction spanning all Kubernetes resources. If a ConfigMap updated while a Deployment was rejected, the cluster may be in a partially modified state. Concluding "it failed so nothing changed" leads to wrong decisions.

### 7.3. Recognize Hooks and Sync Order If Used

An application may have PreSync/Sync/PostSync hooks and waves. A failed hook or an unhealthy resource can prevent an operation from completing. For Job hooks, the work runs inside a Job; inspect the corresponding Job/Pod to see why it is waiting. [Argo CD Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

The current lab has no hooks in order to focus on basic operations. When moving to real applications, read active hooks/sync options before assuming sync only updates the first two manifests you see.

## 8. Monitor via CLI and Kubernetes

### 8.1. Retrieve Status and Wait with a Bounded Timeout

```bash
argocd app get first-web --app-namespace argocd --refresh --show-operation
argocd app get first-web --app-namespace argocd --output tree=detailed
argocd app wait first-web --app-namespace argocd --operation --sync --health --timeout 180
```

`--operation`, `--sync`, and `--health` select the corresponding wait conditions. On timeout or error, read phase/message to determine the reason; do not equate "client wait timed out" with "all resources were rolled back." [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

### 8.2. Inspect the Live Deployment

```bash
kubectl -n gitops-demo get deployment first-web -o yaml
kubectl -n gitops-demo get pods -l app=first-web
kubectl -n gitops-demo describe deployment first-web
kubectl -n gitops-demo get events --sort-by=.metadata.creationTimestamp
```

For the `1 → 2` change, confirm:

- Live `spec.replicas` is `2`.
- Available replicas reach the target once the system stabilizes.
- Relevant Pods are Ready and show no new unexplained errors.
- Image and Pod template still match the reviewed configuration.

Changing only the replica count does not require creating a new Pod template. In the lab, adding a Pod to reach the new scale does not mean you deployed a different image.

### 8.3. Verify the Service Still Serves Traffic

```bash
kubectl -n gitops-demo get endpointslices -l kubernetes.io/service-name=first-web
kubectl -n gitops-demo port-forward service/first-web 8081:80
```

In another terminal, open `http://localhost:8081/` or use an HTTP client to confirm the lab application responds. Stop the port-forward when finished. This tests the path through the Service; it does not verify public Ingress/DNS or production load.

## 9. Determine the Exact Revision Deployed

Read history and detailed status:

```bash
argocd app history first-web --app-namespace argocd
argocd app get first-web --app-namespace argocd -o yaml
```

`app history` displays the Application's deployment history. Combine history with the current operation to link revisions to execution timestamps. [argocd app history](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_history/)

For a single-source Application, these fields answer different questions:

| Field | Use It to Understand |
|---|---|
| `spec.source.targetRevision` | Which branch/tag/SHA is the configuration tracking? |
| `status.sync.revision` | Revision tied to the current target/live comparison result |
| `status.operationState.syncResult.revision` | Revision of the recorded sync operation result |
| Operation time/message | Which run took place and why it finished or is waiting? |

For example: you sync approved commit A, and then `main` moves to B. The operation for A may succeed, yet the application becomes `OutOfSync` when comparing against B. This does not prove deploying A failed; it shows the tracked target has continued moving.

In a lab with no concurrent changes, expect the operation revision to match `COMMIT_SHA` with no unintended diff remaining. If you want to lock the target long-term, that is a separate source/Application configuration change, not merely selecting a revision for one sync run.

## 10. When Sync Does Not Succeed: Investigate Before Retrying

| Symptom | Evidence to Inspect | Action |
|---|---|---|
| Cannot render manifests | Conditions and repo-server message | Fix source, revision, path, values/templates, or connectivity |
| Blocked before execution | Argo CD RBAC, AppProject, sync window | Verify exact permissions and policy |
| Kubernetes rejects resource | Resource result, API error, events | Fix schema, permissions, admission/quota accordingly |
| Live has new replica but not Ready | Pod conditions/events/logs | Investigate scheduling, image, probes, or dependencies |
| CLI disconnected/timed out | Server-side operation and live resources | Restore visibility before sending a new sync |
| Operation succeeded yet still OutOfSync | Current revision, diff, and items needing prune | Identify new target or remaining differences |
| Partial changes applied | Per-resource result and live state | Plan remediation/rollback based on actual state |

After fixing the root cause, recompute the diff for the exact revision and decide on a retry within the needed scope. Do not use force/replace or grant broad permissions just to make an error disappear without understanding the consequences.

### Terminating an Operation Is Not Rolling Back

Argo CD provides `argocd app terminate-op` to request stopping a running operation. It is not a command that automatically reverts already-modified resources to their previous state. [argocd app terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/)

Use it only after confirming an operation needs to be stopped and having proper permissions, then inspect the final state and individual resources. A normal lab run does not need to terminate an operation.

## 11. Understand the Limits of Advanced Options

### Prune

Prune allows deleting managed resources that are no longer in the target. If a resource needs pruning but is retained by policy/options, the Application may remain `OutOfSync`. Do not enable prune just to "turn green" without reviewing the deletion list and related data. [Argo CD Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

### Selective Sync

Selecting specific resources instead of the whole Application can be useful in particular situations, but it changes how results are interpreted. Selective sync documentation notes that hooks do not run and a selective sync is not recorded in deployment history under that mechanism. Do not treat it as equivalent to a verified full sync. [Argo CD Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/)

### Force, Replace, Local, and Retry

These are options with specific purposes. Force/replace can alter how resources are updated; local uses machine-local inputs instead of the normal Git source flow; retry requires clear budgets and causes. Before using them, read the version-matched help/documentation and evaluate affected resources.

For the replica-scaling lesson, a normal sync to the reviewed commit is sufficient to practice the workflow. Success must be proven by observed outcomes, not by how many flags are added to the command.

## 12. Record and Self-Check

Complete the record:

| Fact | Observed Value |
|---|---|
| Requester/timestamp | Fill in for this run |
| Application and destination | `argocd/first-web`, lab cluster, `gitops-demo` |
| Reviewed revision | SHA of the replica-change commit |
| Scope/options | Full lab Application, no prune/force/replace |
| Operation | Phase, message, and result revision |
| Sync/health | Status after fresh reconciliation |
| Deployment | Live spec and available replicas |
| Service | HTTP result and test limitations |
| Remaining issues | Errors/differences to address if any |

If you need to return replicas to `1`, edit via Git and repeat the same review–sync–observe cycle. Do not just scale directly and assume the desired-state source changed.

You should be able to explain: why manual sync still needs refresh, why picking a SHA for one operation does not pin the tracked branch, why `Synced` can appear alongside `Progressing`, and why a client timeout does not tell the full cluster-side story. These distinctions turn a manual sync into a verifiable, traceable change.
