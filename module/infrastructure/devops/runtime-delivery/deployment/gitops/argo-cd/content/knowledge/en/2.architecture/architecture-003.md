# The Role of the Application Controller in Reconciliation and Synchronization

`argocd-application-controller` is the component that keeps Argo CD operating as a continuous control loop. It watches `Application`s, retrieves target and cluster states, determines differences, updates status results, and executes sync when requested or permitted by policy.

This lesson belongs to the **Architecture** chapter of the `DEVOPS_ARGO_CD` module. The goal is to understand where the controller sits in the GitOps flow, which components it collaborates with, and what to check when an application is not reconciled or synchronized as expected.

## 1. What Is the Controller Responsible For?

The Argo CD architecture documentation describes the application controller as a Kubernetes controller that continuously compares live state against target state, detects `OutOfSync`, and can take corrective action. It also coordinates hooks during the sync lifecycle. [Argo CD Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

Its responsibilities can be divided into four groups:

| Responsibility Group | Expected Outcome |
|---|---|
| Observation | Know the current state of the `Application` configuration and related resources |
| Reconciliation | Know which resources are missing, extra, misconfigured, or unevaluated |
| Operation Control | Execute sync according to configured scope, policies, and ordering |
| Reporting | Update status, notifications, and operation results so operators can read them |

Imagine an `Application` `payments-dev` tracking the `environments/dev/payments` directory in Git. When Git moves from image A to image B, the controller must recognize B as the new target, compare it against the `Deployment` running A, and determine whether to sync or only report differences. After applying B, it continues observing the rollout rather than treating the API submission as the entire job.

## 2. Distinguishing the Controller from Surrounding Components

```mermaid
flowchart TD
    U[Web UI / CLI] --> API[Argo CD API server]
    API --> APP[Application and operation requests]
    AS[ApplicationSet controller] --> APP
    APP --> C[Application controller]
    C --> R[Repo-server]
    R --> G[Git / Helm / config sources]
    R -->|Desired manifests| C
    K[Target cluster Kubernetes API] -->|Live resources / watch| C
    C -->|Sync via API| K
    C --> ST[Application status and results]
    ST --> API
    K --> KC[Kubernetes workload controllers]
    KC --> W[Pods and runtime resources]
```

The diagram depicts responsibility relationships and does not describe every service, cache, or internal call.

| Component | Role to Distinguish |
|---|---|
| API server | UI/CLI gateway, authentication, action permissions, and request management |
| Repo-server | Source access and generating desired manifests from revision/path/config inputs |
| Application controller | Reconciling applications and executing the sync process |
| ApplicationSet controller | Generating/managing `Application`s from generators and templates |
| Deployment/ReplicaSet controller | Controlling workloads according to declared Kubernetes resources |

The ApplicationSet controller creates `Application`s for the application controller to deploy; it does not replace the component that synchronizes workload resources. Therefore, an `Application` created successfully does not prove the `Deployment` has been applied or is healthy. [ApplicationSet and Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/)

Two examples to avoid mixing up responsibilities:

- Broken Helm template: the controller may report a comparison error, but you must investigate manifest generation inputs and `repo-server`, not just restart the controller.
- A `Pod` belonging to a `Deployment` is deleted and recreated: this may be the `ReplicaSet` controller acting even though Argo CD performed no sync.

## 3. Inputs to a Reconciliation Pass

### 3.1. Application Describes Target and Policy

The controller needs to know which project the `Application` belongs to, which source it uses, which revision/path it selects, and where to deploy. These facts define the scope of work, not just a display name in the UI.

An illustrative configuration snippet:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-dev
  namespace: argocd
spec:
  project: team-payments
  source:
    repoURL: https://git.example.invalid/platform/gitops.git
    targetRevision: main
    path: environments/dev/payments
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-dev
```

This is a structural example; the repo URL is a placeholder, and the project and namespace must be prepared in a real environment. There is no `syncPolicy.automated` in the example, so do not assume creating this `Application` requests auto-syncing every change.

### 3.2. Desired State Is the Post-Render Manifests

The controller works with `repo-server` to obtain desired manifests. For Helm/Kustomize, that is the output rendered from charts, values, bases/overlays, and inputs selected by the `Application`. When comparing the wrong revision or wrong path, a healthy control loop can still maintain a target different from what the team intended.

In the `payments-dev` scenario, first verify:

```text
right repo?
  -> revision resolved to right commit?
    -> right environment path?
      -> right values/overlay/parameters?
        -> right desired manifests?
```

### 3.3. Live State Is Observed via the Kubernetes API

The controller uses the Kubernetes watch API to maintain a cluster state cache, avoiding re-querying all resources on every reconciliation pass. Operational docs also distinguish the application reconciliation queue from the sync execution queue. [Argo CD High Availability: Application Controller](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#argocd-application-controller)

This has two practical consequences:

1. "Continuously watching" does not mean every value in the UI updates instantaneously after an action.
2. Increasing concurrent sync operations will not fix slow manifest rendering or an unupdated cluster cache.

## 4. How Does the Controller Know Which Resources Belong to an Application?

A namespace may contain multiple `Application`s as well as resources created by operators or human operators. The controller needs to recognize resource-to-`Application` relationships rather than treating every object in the namespace as belonging to the same application.

Argo CD provides resource tracking methods using annotations, labels, or a combination. With annotation tracking, `argocd.argoproj.io/tracking-id` carries information linking a resource to an `Application`; the active configuration must be verified per environment and version. [Argo CD Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/)

An illustrative tracking value:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/tracking-id: payments-dev:apps/Deployment:payments-dev/api
```

Do not manually copy this annotation onto another resource to "bring the resource into Argo CD." Tracking relates to identity, comparison, display, and pruning; arbitrary edits can cause ownership understanding to diverge from reality.

When two `Application`s both declare the same resource, ownership conflicts do not disappear simply because both use Git. You can use `FailOnSharedResource=true` to make sync fail when a resource is found to be already applied by another `Application`, but clear management boundaries still need to be designed. [Argo CD Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found)

## 5. From Inputs to Reconciliation Results

Conceptually, a processing pass can be read as:

```text
Read Application and related config
    -> fetch desired manifests
    -> fetch related live resources
    -> prepare comparison data per active strategy
    -> compute diff and evaluate health
    -> update results/conditions
    -> evaluate sync request or policy
```

This is a learning model, not a guarantee that every internal branch always executes in a strictly linear sequence. Input errors, running operations, and cached data can route execution down different branches.

### 5.1. Reconciliation Is Not Literal File Comparison

Live resources have UIDs, creation timestamps, defaulted fields, `status`, and fields managed by other controllers. The controller must compute meaningful differences according to Argo CD rules rather than simply diffing Git YAML line-by-line against `kubectl get -o yaml`.

An example diff analysis:

| Observation | Question the Controller/Operator Must Resolve |
|---|---|
| `Deployment` does not exist yet | Not yet synced, deleted, or creation failed? |
| Live image differs from desired | Pending new change or out-of-band edit outside Git? |
| Resource removed from desired still exists live | Managed by the app and permitted to be pruned? |
| Webhook mutates a field | Fix source, clarify ownership, or configure an exception? |
| Cannot generate manifests | Cannot determine target to reliably assess sync |

### 5.2. Sync Status and Health Are Two Distinct Evaluations

Diff answers whether configuration matches. Health answers whether resources meet their checked operational criteria. The controller can report `Synced` while a `Deployment` remains `Progressing` or `Degraded` because the configuration matches Git while the rollout encountered errors.

Operators should read at least `status.sync`, `status.health`, `status.conditions`, and `status.operationState` when present. In particular, a historical successful operation does not prove the current state still matches after a new commit.

## 6. Why Does Detecting OutOfSync Not Always Trigger a Sync?

The controller separates two types of decisions:

- **Observation decision:** Does the application differ from the target, where does it differ, and are there errors?
- **Action decision:** Is there a request or policy permitting pushing the target to the cluster?

Auto-sync, self-heal, and prune control different behaviors. Self-heal allows correcting live drift back to configuration; prune allows deleting managed resources no longer present in desired manifests. Auto-sync also has rules regarding application state, revision/parameters, and prior attempts; retries must be understood according to the corresponding configuration. [Argo CD Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Illustrative configuration example:

```yaml
spec:
  syncPolicy:
    automated:
      selfHeal: true
      prune: false
      allowEmpty: false
```

With this snippet, under normal conditions, the controller can automatically revert a drifted live field back to desired state, while removing a resource from Git will not automatically prune it. Do not treat a single "automated" flag as implying every type of change is automatically executed.

Beyond sync policy, requests must also satisfy related constraints. `AppProject` can restrict source repositories, target clusters/namespaces, and deployable resource types. User permissions in Argo CD and the identity permissions Argo CD uses against Kubernetes are also separate layers. [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

If a user is permitted to click Sync, but the cluster-side identity is not allowed to create `Deployment`s, the request can still fail. If the project disallows the destination cluster, increasing Kubernetes permissions will not fix that error layer.

## 7. How Does the Controller Execute a Sync?

Consider a valid sync request for `payments-dev`:

```mermaid
sequenceDiagram
    participant U as Operator
    participant A as Argo CD API
    participant C as Application controller
    participant R as Repo-server
    participant K as Kubernetes API
    U->>A: Request Application sync
    A-->>C: Record operation request
    C->>R: Fetch desired manifests for inputs
    R-->>C: Rendered manifests or error
    C->>K: Execute resource actions per sync plan
    K-->>C: API results and observed state
    C->>K: Watch resources and wait conditions
    C-->>A: Update operation, sync status, health
    A-->>U: Display progress/result
```

The illustrative flow omits caching and optimization branches. An automated request may trigger from policy instead of user action; execution still belongs to the controller's control loop.

### 7.1. Applying Resources and Coordinating Hooks

The controller does not merely run one command applying all YAML and exit. A sync can include validation, applying, waiting for resources, running hooks, and pruning per configuration.

Hooks such as `PreSync`, `Sync`, and `PostSync` define when hook resources participate. Sync waves add ordering across resources. A failing hook can fail the operation; an unhealthy resource in an earlier wave can prevent progress from advancing. [Argo CD Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/)

For example, when a migration is defined as a `Job` hook, the controller creates and watches the `Job`; migration code runs inside the `Job`'s workload rather than becoming business logic inside the application controller process.

### 7.2. Sync Is Not an Atomic Transaction Across the Entire Application

Suppose a `ConfigMap` updates successfully, but the `Deployment` is rejected by an admission policy. You must not infer that the cluster remains intact as it was before the sync. Read per-resource and operation results to see what was applied.

Similarly, rolling back manifests does not automatically reverse migrations or restore data. During an incident, determine the current state, effective Git target, and data dependencies before deciding whether to roll forward or revert.

### 7.3. Kubernetes Continues Controlling the Workload

After the `Deployment` updates, the Kubernetes `Deployment`/`ReplicaSet` controllers manage creating and replacing `Pod`s. The application controller watches resource-level outcomes to continue evaluating health and operation status. It does not replace the scheduler, `kubelet`, container runtime, or network plugin.

If a `Pod` cannot pull an image, check the registry, image reference, credentials, and node networking. Restarting the application controller will not produce a missing image.

## 8. What Triggers a New Processing Pass?

Common triggers include changes to the `Application` or related config, changes to live resources, refresh/sync requests, and scheduled source checks. Webhooks shorten detection latency for source changes; webhooks enter the API server to trigger appropriate processing rather than directly carrying permissions to apply manifests to the cluster. [Argo CD Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/)

Do not assume every update to every field always triggers a full reconciliation. Argo CD can ignore configured resource field updates when health is unchanged to reduce unnecessary work. Rules for ignoring resource updates must be distinguished in purpose from rules for ignoring configuration diffs. [Argo CD Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/)

For example, an operator updates a timestamp in `status` frequently. If every timestamp change causes many `Application`s to re-render, load can spike despite no deployment change. Identify the field or resource causing events and evaluate its meaning instead of blindly lowering system-wide observation frequency.

## 9. Queues, Caches, and Scalability

The application controller handles many applications and many events, so concurrency limits are needed. Parameters such as `--status-processors` and `--operation-processors` serve two distinct processing groups; multi-replica deployments also require appropriate distribution/sharding mechanisms. [Argo CD High Availability](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/)

A latency chain to examine by cause:

```text
Event arrives
  -> wait to be processed
    -> fetch/generate manifests
      -> reconcile against live
        -> wait for/execute sync
          -> wait for resources to meet conditions
```

Illustrative distinctions:

- Queue has many `Application`s and controller saturates CPU: inspect processing load and event sources.
- Controller mostly waits on `repo-server` rendering slow charts: increasing operation processors may add more pressure to `repo-server`.
- Cluster API is rate-limited or has high latency: increasing concurrent requests may worsen errors.
- Operation waits on a migration `Job`: inspect `Job` progress rather than concluding the controller queue is stuck.

Do not copy tuning values from a large production system into a lab. First measure workload, event types, render time, API latency, and process resources; then adjust one factor at a time with a clear hypothesis.

## 10. Observing the Controller via Status, Logs, and Metrics

### 10.1. Start from the Affected Application

```bash
argocd app get payments-dev --refresh --show-operation
argocd app get payments-dev -o yaml
argocd app diff payments-dev
```

`--refresh` requests refreshing observed data; `--hard-refresh` also refreshes the target manifests cache. These are read-data choices, not a stronger sync mode. [argocd app get Command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

Record revision, cluster/namespace, conditions, messages, and operation phase. In an auto-sync environment, refresh may trigger policy-driven actions upon detecting diffs; it is not a mechanism to pause deployments.

### 10.2. Check Controller Pods and Scoped Logs

If the installation namespace is `argocd` and standard labels are used:

```bash
kubectl -n argocd get pods -l app.kubernetes.io/name=argocd-application-controller
kubectl -n argocd logs -l app.kubernetes.io/name=argocd-application-controller --all-containers=true --prefix --tail=100
```

Names and labels may vary by installation. In multi-replica systems, locate the replica responsible for the cluster and filter logs by `Application`, cluster, timestamp, and operation/revision. Reading the last 100 lines once is not enough to prove the controller has no errors.

Information groups to distinguish in logs:

| Error/Symptom Group | Investigation Direction |
|---|---|
| Manifest fetch/render failed | Source, credentials/CA, revision, path, values, and `repo-server` |
| Cluster connect/list/watch error | API endpoint, network, identity, permissions, and cache |
| Resource rejected on apply | Kubernetes RBAC, admission, schema, quota |
| Operation waiting on resource/hook | Conditions, events, and corresponding workload logs |
| Excessive reconciles | Live events, continuously changing fields, and appropriate ignore scope |

Do not include tokens or `Secret` contents in reports. What should be shared are error codes, resource names, timestamps, and relationship to operations.

### 10.3. Metrics Help Identify Broad Patterns

Official metrics you can start with:

| Metric | Guiding Question |
|---|---|
| `argocd_app_reconcile` | Is reconciliation duration increasing? |
| `argocd_app_sync_total` | Are sync frequency or results abnormal? |
| `argocd_cluster_connection_status` | Is the cluster reported as connected cleanly? |
| `argocd_cluster_api_resource_objects` | Has the cached object scale changed significantly? |

Metric names, labels, and enablement flags should be verified against the version in use. Reconcile metrics do not by themselves measure application business success. [Argo CD Metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/)

## 11. Practice Scenario: Tracing a Change Through the Controller

Use a stable lab `Application` configured with manual sync and no concurrent changes. This exercise observes architecture and does not require stopping the controller or disrupting Argo CD.

1. Record source/revision, sync status, health, and the most recent operation.
2. In Git, make a small, easily recognizable change, such as a value in a `ConfigMap` that the lab workload permits changing.
3. Commit and push to the tracked source and request a refresh if needed.
4. Confirm desired manifests contain the new value and the `Application` shows a diff while live remains unchanged.
5. Request a sync, watch the operation, and inspect the live resource.
6. Read controller logs around that timestamp, linking events to the `Application` and resource outcomes.
7. Revert the lab change via Git if needed and return the application to a stable state.

Recording table:

| Milestone | Source Evidence | Controller Evidence | Cluster Evidence |
|---|---|---|---|
| Initial | Commit A | Observed sync/health | Old value |
| Git changed | Commit B and new desired manifests | Diff/conditions after refresh | Value still old before sync |
| Sync | Requested revision | Operation and resource result | New value |
| Post-sync | Active target | Sync status, health | Workload operating with config |

If expected behavior does not occur, pinpoint the break in the table: source not observed yet, diff not computed, missing sync permission, API rejection, or workload failing conditions. Do not lump everything together as "the controller isn't running."

## 12. When the Controller Stops Running, What Is Impacted?

Already deployed applications can keep running because workloads are managed by Kubernetes. However, new reconciliations, drift detection, sync execution, and Argo CD status updates that depend on the controller will be impacted or delayed.

A screen still showing `Healthy` may reflect a previous observation. To know whether data is fresh, check timestamps, controller activity, and direct resource state when needed. Do not use stale status as proof that a recent Git change was already processed.

When the process returns, monitor connectivity, recovery of observed state, and backlog processing. Do not assume a restart immediately fixes every application or retries all failed operations infinitely.

## 13. Self-Check for Understanding

You should be able to explain these scenarios:

- ApplicationSet generated an `Application`, but the `Deployment` has not appeared: which component and status should you check next?
- Git is right, but `repo-server` fails to render: why can the controller not conclude a normal sync status?
- The controller reports `OutOfSync` but does not alter the cluster: which policies or permissions could explain this?
- The `Deployment` was applied, and the `Pod` cannot pull the image: which work did Argo CD already complete, and what must be investigated in Kubernetes?
- A continuously changing timestamp triggers many reconcile passes: what evidence should you collect before tuning?
- The controller is paused, yet `Pod`s keep serving: why does this not contradict the controller's role?

The application controller connects target state to the cluster via observation, reconciliation, and conditional execution. Clearly understanding its handoffs with `repo-server`, the API server, ApplicationSet, and Kubernetes helps you pinpoint root causes when GitOps has not converged.
