# Understanding the Reconciliation Loop and OutOfSync Detection Conditions

Argo CD continuously reconciles the desired state of an application against the observed state in Kubernetes. An `OutOfSync` result indicates that a configuration difference exists and needs to be understood and handled according to policy; it does not by itself confirm that the application is broken, nor does it mean Argo CD will immediately modify the cluster.

This lesson belongs to the **Reconciliation and Drift** chapter of the **DEVOPS_ARGO_CD** module, helping you read the reconciliation loop accurately, determine when a difference becomes `OutOfSync`, and distinguish observation from deployment. This forms the foundation for practicing drift detection, self-healing, and GitOps incident handling.

## 1. The Two States Argo CD Reconciles

**Desired state** is the set of manifests generated from the selected Application source: Git revision, chart version, Helm values, Kustomize overlay, and related overrides.

**Live state** is the Kubernetes resources that Argo CD observes and identifies as belonging to the application's scope in the target cluster.

Example desired Deployment:

```yaml
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: api
          image: registry.example.com/team/payments-api:2026.11.0
```

If the live Deployment has `replicas: 5` while this field remains within comparison scope, that is a difference. The difference might occur because an operator scaled it directly, HPA adjusted it, or the desired state was just changed from `5` down to `3`.

Argo CD labels an application state that does not match the target configuration as `OutOfSync`. The status label itself does not explain which side changed or why. [Core Concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

### Git Is the Declarative Source; Rendered Manifests Are the Comparison Target

With Helm and Kustomize, Argo CD does not compare a values file directly against a live Deployment. It renders or builds the configuration into manifests and then reconciles the corresponding resources.

Therefore:

- A commit that only changes comments may not change the manifests.
- A values key not used by the chart may not produce a resource diff.
- Changing the rendering tool or a dependency may change the manifests even if the application files in Git stay the same.
- A template that generates random values may produce a different desired state on each render.

To explain `OutOfSync`, you must inspect the actual desired manifests of the Application.

## 2. Components Involved in the Reconciliation Loop

| Component | Role in the Reconciliation Model |
|---|---|
| Application controller | Coordinates reconciliation, evaluates state, and executes sync according to requests/policies |
| Repo-server | Fetches and processes sources to generate application manifests |
| Kubernetes API and observation cache | Provides live state along with resource updates |
| Argo CD API server | Provides UI/API/CLI for users to observe state and request operations |

The repo-server does not decide on its own that a Deployment must be modified immediately upon rendering manifests. The Application controller combines observed state with the Application configuration to run the control loop. [Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

These components use caches and queues. The model below describes the logical flow; it does not mean every event re-clones the entire repository and calls every API in a simple synchronous chain.

## 3. How Does the Loop Run?

```mermaid
flowchart TD
    A[Event or reconciliation schedule] --> B[Queue Application for processing]
    B --> C[Identify source and revision]
    C --> D[Generate desired manifests]
    B --> E[Read relevant live state]
    D --> F[Match resources and compare]
    E --> F
    F --> G{Sufficient data to conclude?}
    G -->|No| H[Report error or Unknown]
    G -->|Yes| I{Any in-scope difference?}
    I -->|No| J[Synced]
    I -->|Yes| K[OutOfSync]
    K --> L{Appropriate sync request or policy?}
    L -->|Yes| M[Apply changes and continue observing]
    L -->|Not yet| N[Keep status and wait for decision]
    M --> A
```

You can read the loop through six questions:

1. **Which source is being tracked?** Which repository, chart, path, and revision are currently in effect?
2. **What are the desired manifests?** Did rendering succeed and are all sources available?
3. **What are the live resources?** Which cluster, namespace, and resources belong to the application?
4. **Where is the difference?** Changed field, missing resource, or resource to prune?
5. **What is the operational health?** Is the workload Healthy, Progressing, or Degraded?
6. **Is remediation allowed?** What do manual sync, auto-sync, self-heal, prune, and related constraints permit?

The loop continues after sync because Kubernetes and other controllers remain active. `Synced` is an observation result at a point in time given the current inputs and rules, not a guarantee that the cluster will never change again.

## 4. When Is an Application Marked OutOfSync?

In a comparison with sufficient data, the basic cases include:

| Case | Desired | Live | Meaning |
|---|---|---|---|
| Different configuration | Resource exists with value A | Same resource with value B | An in-scope compared field differs |
| Missing resource | Resource exists | No matching resource found | Resource needs to be created or restored |
| Extraneous application resource | Resource no longer in desired | Tracked resource still exists | May need pruning according to policy |

When a resource has a sync-meaningful difference and is not excluded from evaluation by appropriate configuration, the Application status can become `OutOfSync`.

### Field Differences

Example:

```diff
 spec:
-  replicas: 3
+  replicas: 5
```

You must determine the diff direction from the tool being used; a `+` sign alone does not tell you which side is Git and which is live without reading the header. Then identify the field owner and the cause of the change.

### Resource Deleted from the Cluster

If a ConfigMap is still in the desired manifests but was deleted live, that resource is missing relative to the desired state. The fact that the application keeps running temporarily using data already loaded into memory does not make the ConfigMap `Synced` again.

### Resource Removed from Desired State

If a ConfigMap was previously managed by the Application but is no longer present in the rendered manifests, Argo CD may see it as a resource requiring pruning. Disabling prune does not make the difference disappear; it controls the deletion action. A successful sync without prune can still leave the application `OutOfSync`. [Reasons for Differences After Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

## 5. OutOfSync Does Not Mean Someone Misconfigured the Cluster

There are two common directions of change:

### Desired State Changed First

The application team merges a new release. Argo CD renders the new image while the cluster is still running the old image. `OutOfSync` in this case is a normal pending-deployment state.

### Live State Changed First

An operator edits a ConfigMap directly or a controller modifies a field managed by Argo CD. Git remains unchanged while live diverges. This is the type of drift commonly watched in GitOps operations.

In addition, there are rendering output changes or differences caused by API server/controller resource normalization. Therefore, describe it with evidence: "which field differs, what desired is, what live is, when the change appeared." Do not just write "app drifted" and re-sync out of habit.

## 6. Management Scope Determines Which Resources Are Compared

Argo CD needs to identify resources belonging to an Application via the configured resource tracking mechanism, such as annotations or labels. It does not treat every resource in the cluster as a member of every Application. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Distinguish between:

| Live Resource | Does It Automatically Become an Extraneous Resource of the Application? |
|---|---|
| ConfigMap previously managed by the Application, now removed from desired | May belong to the group needing pruning |
| Unrelated ConfigMap created in the same namespace | Not automatically, just from sharing the namespace |
| Pod created by the Deployment controller | Dependent resource; no separate Pod manifest in Git is needed for the Deployment to be Synced |
| Resource whose tracking metadata was modified | Ownership identification must be checked before concluding |

Orphaned resource monitoring helps detect namespaced resources that do not belong to any Application within a monitored project scope. An orphaned warning differs from concluding that an Application's desired manifests differ from live. [Orphaned Resources Monitoring](https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/).

This distinction prevents a common operational mistake: seeing an unfamiliar object in a namespace and assuming a sync with prune will clean up that exact object.

## 7. Comparison Is Not a Byte-for-Byte YAML File Check

Live resources contain data generated or adjusted by Kubernetes: UID, resourceVersion, status, defaulted fields, and management metadata. Argo CD uses a diff engine and normalization/customization rules instead of requiring Git YAML text to match `kubectl get -o yaml` output verbatim.

Sources of differences you need to understand include:

- The API server drops invalid fields or fields outside the stored schema.
- Mutating webhooks add or modify configuration.
- Another controller updates a field it owns.
- Ordering or representation differs after API processing.
- A chart generates new data using random functions on every render.

Some differences can be normalized or configured to be ignored; others still produce a diff that must be handled. Do not assume Argo CD treats every representation difference as equivalent. [Diff Customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/).

### ignoreDifferences Changes Detection Conditions

If a field is excluded from comparison, changes only to that field may not cause the Application to become `OutOfSync`. An intentional example when another controller owns replicas:

```yaml
spec:
  ignoreDifferences:
    - group: apps
      kind: Deployment
      name: payments
      namespace: payments-staging
      jsonPointers:
        - /spec/replicas
```

This is a standalone example and does not apply by default to the lab below. You should have a clear field-ownership reason before adding an exception.

Ignoring a diff also does not determine whether the field gets overwritten during sync; sync behavior must be evaluated separately. A `Synced` screen is only meaningful within the scope of the fields being evaluated.

## 8. Sync Status, Health, and Operation Are Three Different Dimensions

| Field | Question It Answers | Examples |
|---|---|---|
| `status.sync.status` | Do desired and live match under the comparison rules? | `Synced`, `OutOfSync`, `Unknown` |
| `status.health.status` | How are the resources operating according to health checks? | `Healthy`, `Progressing`, `Degraded` |
| `status.operationState.phase` | What was the outcome of the recorded deployment operation? | `Running`, `Succeeded`, `Failed` |

Argo CD health is evaluated per resource type and can be customized. It is not merely another way of writing sync status. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Conceptually valid combinations:

| Sync | Health | Interpretation |
|---|---|---|
| `Synced` | `Healthy` | Configuration matches and resources meet current health criteria |
| `Synced` | `Progressing` | Manifests match, but the workload is converging |
| `Synced` | `Degraded` | Configuration matches Git, yet the workload has an issue |
| `OutOfSync` | `Healthy` | Current workload is healthy but does not match target configuration |
| `OutOfSync` | `Degraded` | Both configuration differs and an operational issue needs analysis |

A `Succeeded` operation also does not guarantee an Application stays `Synced` forever: subsequent live edits, new desired state, or unpruned resources can occur. Read the current status together with its timestamp and revision, not just the result of the previous sync.

## 9. When Comparison Cannot Complete, Do Not Guess OutOfSync

The reconciliation loop needs both desired and live state. Errors such as unable to read repository, Helm render failure, Kustomize build failure, or inability to reach the cluster can leave the comparison status undetermined and produce error conditions.

`Unknown` or a condition like `ComparisonError` must be read according to its specific cause. Do not lump all errors into `OutOfSync`, nor treat the absence of a diff as proof that the cluster matches.

Example:

```text
Failed to fetch values repository
    → unable to build complete desired manifests
    → no basis to conclude all resources match
```

Once the source error is fixed, refresh so Argo CD regenerates the desired state before reading the diff and deciding to sync. If you still see stale results, inspect the reconciliation timestamp and cache state rather than looking only at the cached status label in the UI.

## 10. What Triggers Reconciliation?

Common triggers include:

- Periodic source polling schedule.
- Webhooks notifying of repository changes.
- Changes to the Application or related configuration.
- Kubernetes resource events observed by the controller.
- Refresh requests from the UI, CLI, or API.

Webhooks shorten the wait time to detect source changes; they do not replace the Application's sync policy. [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/).

The stable documentation describes the default polling configuration as `timeout.reconciliation: 120s` plus jitter up to `60s`. Check the running configuration rather than treating the default value as a detection-time SLA; queues, system load, network, cache, and webhooks all affect actual observations. [How often does Argo CD check for changes](https://argo-cd.readthedocs.io/en/stable/faq/#how-often-does-argo-cd-check-for-changes-to-my-git-or-helm-repository).

Not every update to every resource needs to trigger a full reconciliation. Argo CD has optimization mechanisms and can ignore unnecessary updates as configured. Configuring update-event ignoring and configuring diff-difference ignoring serve related but distinct purposes; do not use them interchangeably when diagnosing issues. [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/).

## 11. How Do Refresh, Sync, and Self-Heal Differ?

| Mechanism | Primary Goal | Does It Mean Applying Manifests? |
|---|---|---|
| Refresh | Requests re-evaluating observation and comparison | No |
| Hard refresh | Also refreshes related source/manifest caches for re-comparison | No |
| Manual sync | Requests bringing the cluster to desired state with selected options | Performs deployment operations |
| Auto-sync | Automatically requests sync when policy conditions are met | Yes, when conditions are satisfied |
| Self-heal | Allows auto-sync to remediate live drift under automated policy | Yes, when enabled and conditions are met |
| Prune | Handles deleting managed resources no longer in desired | Deletion impact per configuration |

If auto-sync is enabled, a refresh can detect a difference and cause the controller to decide to sync. That is a consequence of policy, not because refresh itself means deploy.

By default, merely enabling automated sync does not mean every live edit will immediately be reverted. `selfHeal` is a separate option for handling live drift under automated sync; `prune` is a separate option for resources needing deletion. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Example policy for an environment designed to self-converge:

```yaml
spec:
  syncPolicy:
    automated:
      selfHeal: true
      prune: true
```

This is not a setting you must enable for Argo CD to **detect** `OutOfSync`. With manual sync, the Application is still reconciled and displays differences. Beyond policy, auto-sync is also subject to conditions such as application state, operational constraints, and previous attempt outcomes.

With multiple sources, disabling self-heal also does not guarantee a live edit will persist forever: changes in another source can trigger auto-sync of the shared resource set. Evaluate the entire Application policy when investigating why an edit was overwritten.

## 12. Lab: Observing Drift Without Auto-Remediation Enabled

This lab uses a ConfigMap to focus on reconciliation without needing an application image. Run this only on a repository and test namespace you manage.

### Git Source

Place the following manifest in the `labs/reconciliation` directory of the lab repository:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: reconciliation-demo
  namespace: gitops-drift-lab
data:
  message: hello-gitops
```

Example Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: drift-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/reconciliation
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-drift-lab
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Replace the URL with your real repository and ensure appropriate permissions and project settings. This example omits automated sync so learners can observe the state before and after edits.

### Round 1: Establish Baseline State

After creating the Application from the manifest according to the lab workflow:

```bash
argocd app get drift-lab --refresh
argocd app diff drift-lab
argocd app sync drift-lab
argocd app get drift-lab --refresh
```

Once the ConfigMap is applied and there are no other differences, the expected sync status is `Synced`.

### Round 2: Change Live Only

The following commands demonstrate an intentional change in the lab namespace:

```bash
kubectl patch configmap reconciliation-demo -n gitops-drift-lab --type merge -p '{"data":{"message":"changed-in-cluster"}}'
argocd app get drift-lab --refresh
argocd app diff drift-lab
```

Assuming no diff exclusions or other controller modifying the field, desired remains `hello-gitops`, live is `changed-in-cluster`, and the expected status is `OutOfSync`.

Key observation: refresh detected the difference but did not automatically restore the value because automated sync is not enabled in the example.

### Round 3: Remediate via Sync

After reading the diff and confirming you want to restore the Git configuration in the lab:

```bash
argocd app sync drift-lab
argocd app get drift-lab --refresh
kubectl get configmap reconciliation-demo -n gitops-drift-lab -o jsonpath='{.data.message}'
```

The expected value returns to `hello-gitops`. The post-sync observation confirms live matches, rather than relying solely on the sync command having been submitted.

### Round 4: Intentionally Change Desired

Edit `message` in Git to a new value via a lab commit. After Argo CD picks up the new revision, observe `OutOfSync` before manually syncing.

This time the difference originates from the desired state, unlike the round that edited live. Both rounds can display `OutOfSync`, yet their operational explanations differ.

## 13. Status Inspection Commands for Investigation

```bash
argocd app get drift-lab --refresh
argocd app manifests drift-lab
argocd app diff drift-lab
kubectl get application drift-lab -n argocd -o yaml
kubectl get configmap reconciliation-demo -n gitops-drift-lab -o yaml
```

Each command answers a question:

- `app get`: current observed status and source.
- `app manifests`: desired manifests produced from the source.
- `app diff`: resource differences needing review.
- Application YAML: policies, conditions, revision, and recorded operation.
- Resource YAML: live state of the specific object.

`--hard-refresh` is used when you need to refresh related source/manifest caches, not as a way to force the cluster to match Git. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/).

In verification scripts, note that the diff command can return a non-`0` exit code when differences exist. Distinguish a "has diff" result from source-fetch, connection, or manifest-processing errors. [argocd app diff](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_diff/).

If manifests contain Secrets or sensitive data, keep output within authorized bounds. Investigation evidence can describe field paths and differing states without exposing secret contents.

## 14. Common Misconceptions

| Misconception | More Accurate Understanding |
|---|---|
| A new commit must cause OutOfSync | Only meaningful differences in desired manifests create a config mismatch |
| OutOfSync means the application stopped serving | That is sync status; also check health and application behavior |
| Synced means business config is definitely valid | Git can declare a configuration that causes runtime failure |
| Refresh deploys the new version | Refresh updates reconciliation; sync depends on requests and policy |
| Disabling auto-sync disables drift detection | Reconciliation still runs; it just does not auto-deploy under that policy |
| Disabling prune makes extraneous resources count as matching | The difference may still exist; only the delete action is withheld |
| Sync Succeeded means OutOfSync is impossible | Resources needing prune or new differences may still exist |
| Every Pod in the app tree must have its own YAML in Git | Controllers create child resources from higher-level manifests |
| If Git cannot be read, just click sync | Fix the ability to generate desired state first |
| Every diff should be ignored | Identify the cause and field owner before creating an exception |

## 15. Concluding a Reconciliation Check with Evidence

When reporting an `OutOfSync` case, record:

1. Application, cluster, namespace, and observation timestamp.
2. Source revision or set of revisions in use.
3. Differing resource and field, or missing/extraneous resource.
4. Desired value and live value within shareable bounds.
5. Relevant diff, sync, self-heal, and prune policies.
6. Handling decision: update Git, sync to restore, adjust field ownership, or fix source/observation errors.

You have mastered the reconciliation loop when you can explain why a change was detected, why it led to a specific sync status, and why Argo CD took or did not take corrective action. From there, `OutOfSync` becomes verifiable operational information rather than an alert handled simply by re-syncing.