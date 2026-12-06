# Grouping RollingSync by Labels and Bounding Concurrency with maxUpdate

RollingSync lets an ApplicationSet coordinate syncs across groups of Applications. You can deploy the `dev` group first, advance through `qa` once health checks pass, and then open `prod` with a bounded number of Applications updating concurrently.

This design requires two explicit decisions: which step each Application belongs to, and how many Applications within a step may update simultaneously. Labels paired with `matchExpressions` handle grouping; `maxUpdate` handles per-group concurrency bounds. Neither directly caps Pod counts or evaluates business metrics.

This lesson uses a six-Application lab spanning `dev`, `qa`, and `prod` groups, with Deployment workloads configured with enough readiness delay to observe progression. `prod` starts with `maxUpdate=0` and is opened through a reviewed configuration change.

## 1. RollingSync Coordinates Between Applications

```mermaid
flowchart LR
    Desired[Desired state change] --> Dev[dev group]
    Dev -->|Application Healthy| QA[qa group with maxUpdate 1]
    QA -->|Whole group Healthy| Prod[prod group with separate budget]
```

The ApplicationSet controller decides which Application receives a sync instruction under the strategy. The Application controller still renders, applies resources, and assesses Application status. Pod rollouts inside a Deployment are executed by the corresponding Kubernetes controller.

Three control layers frequently confused:

| Layer | Example | Unit Coordinated |
| --- | --- | --- |
| ApplicationSet RollingSync | `dev` → `qa` → `prod` | Application |
| Sync waves/hooks inside one Application | migration Job before Deployment | Resources within an Application sync |
| Deployment rolling update | `maxSurge`, `maxUnavailable` | Pods/ReplicaSets of a Deployment |

`maxUpdate=1` on a group does not mean only one Pod changes across the cluster. One Application can contain multiple Deployments, each with many replicas or surge Pods.

RollingSync relies on Application health to advance steps; it does not steer traffic splits or run canary metric analysis. If you need smoke tests or business checks, design appropriate hooks/health gates and operational ownership. [Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/).

## 2. Verify the Feature Is Enabled

The `stable` docs mark Progressive Syncs as Beta starting in Argo CD 3.3. The feature still requires explicit enablement. One option is adding this key through your Argo CD installation's managed source:

```yaml
data:
  applicationsetcontroller.enable.progressive.syncs: "true"
```

This is a `data` snippet for `argocd-cmd-params-cm`, not a full manifest meant to overwrite an existing ConfigMap. Alternatives are the `--enable-progressive-syncs` flag or corresponding environment variable on the ApplicationSet controller. [Enabling Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/#enabling-progressive-syncs).

Administrators update via Helm/Kustomize or whatever manages the installation, roll out the controller through that workflow, and verify effective config. Seeing a key in a local file does not prove the controller Pod is using it.

In the lab, you need a controller/CRD supporting the `RollingSync` strategy, a server-compatible CLI, and the feature enabled. If a shared installation disallows it, set up a suitable lab environment rather than altering production-wide controller settings to test one set.

## 3. Grouping via Labels on Generated Applications

Template example:

```yaml
template:
  metadata:
    labels:
      delivery.example.com/environment: '{{ .environment }}'
      delivery.example.com/cohort: '{{ .cohort }}'
```

Labels must live on the generated Application—that is, `template.metadata.labels`. Labels placed on the ApplicationSet's own `metadata` do not automatically copy onto child Applications. Labels on Deployments or Pods also do not substitute for Application labels in RollingSync grouping.

A step:

```yaml
- matchExpressions:
    - key: delivery.example.com/environment
      operator: In
      values: [qa]
  maxUpdate: 1
```

This selects Applications with `environment=qa`. Multiple expressions in a single step must all match. Adding `cohort In [standard]`, for instance, narrows selection to `qa` Applications in the `standard` cohort.

Group design should satisfy:

- Every Application expected to participate matches exactly one step.
- Label keys and values follow stable conventions independent of commits or transient state.
- Groups do not overlap, with pre-rollout counts inventoried.
- Applications matching no step are explicitly detected with a separate operational decision.

Applications belonging to no step are not auto-synced by RollingSync across those steps. Never use a missing label as an implicit approval gate; explicitly document excluded apps and who handles them.

Do not assume every operator or behavior from generator post-selectors applies identically to RollingSync steps. RollingSync documentation specifies `In`/`NotIn` and its own combination rules; this lab uses `In` with disjoint environment values for clear verification. [RollingSync strategy](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/#rollingsync).

## 4. Calculating maxUpdate by Group Size

`maxUpdate` can be an integer or a percentage string. When omitted, it defaults to 100% of the group. It bounds how many Applications may update concurrently within the active step, not the total Applications across the entire set.

For positive percentages, results round down with a minimum floor of one Application. [ApplicationSet strategy specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/applicationset-specification/).

| Applications in Group | `maxUpdate` | Calculated Concurrency Limit |
| --- | --- | --- |
| 3 | `1` | 1 Application |
| 3 | `"10%"` | 1 Application |
| 7 | `"30%"` | 2 Applications |
| 10 | `"20%"` | 2 Applications |
| 2 | `"100%"` | 2 Applications |
| 2 | `0` | Controller does not start syncing Applications in group |

Quote percentage strings explicitly to clarify their type. For small groups, `10%` can still roll out a sizable slice; in a group of three, one Application is already a third. When predictable absolute budgets are needed, use integers.

`maxUpdate` is not a shared cap across multiple groups, multiple sets, or manual syncs outside the controller. Several ApplicationSets rolling out together can create heavy aggregate load even if each uses a small limit. Account for controller, cluster, and workload limits too.

Ordering of Applications within the same group should not be treated as a business contract. If A strictly must precede B, split them into meaningful steps/groups instead of relying on names or List generator order.

## 5. maxUpdate=0 Is an Orchestration Gate, Not Access Control

Setting zero stops the controller from auto-syncing that group. It does not create an approval check on your Git host, revoke sync permissions, or block authorized users from running manual syncs via CLI/UI.

A workflow opening the gate can take one of two paths:

1. After reviewing evidence from the prior group, change `maxUpdate` from `0` to a positive budget in the Git source managing the set.
2. Keep `0` and manually sync each Application per an approved runbook.

Both paths require clear permissions, evidence, and accountability. The lab follows the first path to continue observing controller-driven coordination on `prod`.

RollingSync forces generated Applications' auto-sync to disabled and creates sync operations through orchestration. Hence do not declare `automated` in the template expecting a separate auto-sync loop to run alongside. Likewise, lacking `automated` on an Application does not keep RollingSync idle; the strategy itself can issue syncs.

Sync windows and user permissions still apply. If an eligible group does not sync, inspect windows, active operations, and conditions before bumping `maxUpdate`.

## 6. Six-Application Lab Across Three Groups

### 6.1. Outcomes to Observe

| Group | Applications | Initial `maxUpdate` | Purpose |
| --- | --- | --- | --- |
| `dev` | `rs-dev` | `"100%"` | Verify a single target first |
| `qa` | `rs-qa-a`, `rs-qa-b`, `rs-qa-c` | `1` | Observe each Application reach Healthy one by one |
| `prod` | `rs-prod-a`, `rs-prod-b` | `0` | Hold gate until opened |

The `prod` names simulate a stage inside the lab cluster, not real production. Each Application gets its own namespace so identically named workloads never collide.

You need Git, `kubectl`, `jq`, and a server-compatible `argocd` CLI. Shell commands use Bash; PowerShell requires adapting variable syntax, quoting, and line continuation. These are practice instructions, not commands already run on your cluster.

```bash
export KUBE_CONTEXT='training-lab'
export ARGO_CONTEXT='training-lab'
set -o pipefail
kubectl config get-contexts
argocd context
argocd version --argocd-context "$ARGO_CONTEXT"
```

Verify the right management cluster and installation, with Progressive Syncs enabled. The internal destination `https://kubernetes.default.svc` refers to that installation's cluster.

Verify the six namespaces and Application names are unused, then pre-create the namespaces:

```bash
for ns in rs-dev rs-qa-a rs-qa-b rs-qa-c rs-prod-a rs-prod-b; do
  kubectl --context "$KUBE_CONTEXT" create namespace "$ns" || exit 1
done
```

If a namespace already exists, inspect it individually and consider using a separate lab pass; never ignore errors in bulk and proceed over real workloads.

### 6.2. Workload with Observable Progressing State

Lab repository layout:

```text
bootstrap/
  rolling-project.yaml
  rolling-appset.yaml
workloads/
  rolling-lab/
    deployment.yaml
```

File `workloads/rolling-lab/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rolling-demo
  labels:
    training.example.com/lab: rolling-sync
spec:
  replicas: 1
  minReadySeconds: 30
  progressDeadlineSeconds: 180
  selector:
    matchLabels:
      app: rolling-demo
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: rolling-demo
        training.example.com/lab: rolling-sync
      annotations:
        training.example.com/release: v1
    spec:
      nodeSelector:
        kubernetes.io/os: linux
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: pause
          image: registry.k8s.io/pause:3.10
          resources:
            requests:
              cpu: 5m
              memory: 8Mi
            limits:
              memory: 32Mi
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: [ALL]
```

This is a Linux Deployment solely for observing controller behavior, with no Service, traffic, or business logic. The `pause` image provides a minimal container; if your environment requires an approved private registry, swap the image before committing. Image history is published in the [Kubernetes pause changelog](https://github.com/kubernetes/kubernetes/blob/master/build/pause/CHANGELOG.md).

`minReadySeconds` requires the Deployment's Pod to stay ready for 30 seconds before counting as available. That creates an observable `Progressing` window; it is not a business check. Changing the Pod template annotation from `v1` to `v2` triggers a Deployment rollout even with the image unchanged. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Commit, review, and push the workload to `main` in your lab repository before creating the set. Replace `git.example.com` below with your real repository, configuring Git credentials through a separate management mechanism.

### 6.3. Project Restricting Namespaces and Kinds

File `bootstrap/rolling-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: rolling-lab
  namespace: argocd
spec:
  description: RollingSync lab over six reviewed namespaces
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: rs-dev
    - server: https://kubernetes.default.svc
      namespace: rs-qa-a
    - server: https://kubernetes.default.svc
      namespace: rs-qa-b
    - server: https://kubernetes.default.svc
      namespace: rs-qa-c
    - server: https://kubernetes.default.svc
      namespace: rs-prod-a
    - server: https://kubernetes.default.svc
      namespace: rs-prod-b
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
```

ReplicaSets and Pods are dependents managed by the Deployment controller, not direct Application manifests in this lab. The project does not grant Namespace creation; namespaces were bootstrapped separately.

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/rolling-project.yaml
```

### 6.4. ApplicationSet with Explicit Labels and maxUpdate

File `bootstrap/rolling-appset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: rolling-lab
  namespace: argocd
  labels:
    training.example.com/lab: rolling-sync
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - instance: dev
            environment: dev
          - instance: qa-a
            environment: qa
          - instance: qa-b
            environment: qa
          - instance: qa-c
            environment: qa
          - instance: prod-a
            environment: prod
          - instance: prod-b
            environment: prod
  strategy:
    type: RollingSync
    rollingSync:
      steps:
        - matchExpressions:
            - key: delivery.example.com/environment
              operator: In
              values: [dev]
          maxUpdate: "100%"
        - matchExpressions:
            - key: delivery.example.com/environment
              operator: In
              values: [qa]
          maxUpdate: 1
        - matchExpressions:
            - key: delivery.example.com/environment
              operator: In
              values: [prod]
          maxUpdate: 0
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'rs-{{ .instance }}'
      labels:
        delivery.example.com/environment: '{{ .environment }}'
        governance.example.com/set-key: rolling-lab
        training.example.com/lab: rolling-sync
    spec:
      project: rolling-lab
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: workloads/rolling-lab
        directory:
          recurse: false
      destination:
        server: https://kubernetes.default.svc
        namespace: 'rs-{{ .instance }}'
      syncPolicy: {}
```

`preserveResourcesOnDeletion` only governs workload retention when removing Applications; it does not coordinate syncs or replace `maxUpdate`. Do not add `Reverse` deletionOrder in this lab: deletion ordering is a separate lifecycle configuration, not inferred from rollout ordering.

### 6.5. Preview Count, Labels, and Group Scope

```bash
argocd appset generate bootstrap/rolling-appset.yaml -o yaml \
  --argocd-context "$ARGO_CONTEXT"
```

Output must show exactly the six names `rs-dev`, `rs-qa-a`, `rs-qa-b`, `rs-qa-c`, `rs-prod-a`, and `rs-prod-b`. Check that each Application carries the right `delivery.example.com/environment` label, project `rolling-lab`, destination matching its Application name, and prepared workload source.

Expected group split is 1/3/2, with no object missing labels or matching multiple steps. Previewing generated Applications validates data and templates; it does not prove the controller has Progressive Syncs enabled or that Deployments will become Healthy.

You can validate the name list with current dry-run support:

```bash
if ! argocd appset create bootstrap/rolling-appset.yaml --dry-run -o json \
  --argocd-context "$ARGO_CONTEXT" > rolling-preview.json; then
  printf '%s\n' 'STOP: preview failed'
  exit 1
fi

if ! jq -e '
  (.status.resources | type == "array") and
  (([.status.resources[].name] | sort) ==
   (["rs-dev", "rs-qa-a", "rs-qa-b", "rs-qa-c",
     "rs-prod-a", "rs-prod-b"] | sort))
' rolling-preview.json; then
  printf '%s\n' 'STOP: unexpected generated Application set'
  exit 1
fi
```

If your version outputs a different schema, check the schema and command reference before adjusting the check. Do not treat an errored output as an empty array and continue. Never apply previewed Applications manually alongside the ApplicationSet. [appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/), [appset create](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_create/).

### 6.6. Create the Set and Let RollingSync Orchestrate

After review, apply the manifest via your lab's management workflow:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/rolling-appset.yaml
```

Do not manually sync all six Applications to "kick things off." RollingSync can issue syncs even when the template omits `automated`. Bulk manual syncing destroys the ordering observation.

Inspect set status:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applicationset rolling-lab -o json \
  | jq '{strategy: .spec.strategy,
         conditions: .status.conditions,
         applications: .status.applicationStatus}'
```

Inspect labels and Application statuses:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=rolling-lab \
  -L delivery.example.com/environment \
  -o custom-columns='NAME:.metadata.name,ENV:.metadata.labels.delivery\.example\.com/environment,SYNC:.status.sync.status,HEALTH:.status.health.status,OP:.status.operationState.phase'
```

You can use `--watch` alongside the Argo CD UI to record state transitions. To verify a specific rollout, log timestamps, revisions, and operation results; a final snapshot alone does not prove the progression order occurred.

Expected outcomes:

1. `dev` syncs and its Deployment progresses to `Healthy`.
2. `qa` starts after the `dev` step condition clears; within `qa`, RollingSync does not exceed one concurrently updating Application.
3. Once `qa` finishes, `prod` has not yet been synced by the controller because `maxUpdate=0`.

The `prod` Applications already exist as Kubernetes CRs; what you are proving is that `prod` workloads were not deployed by RollingSync before opening the gate. Do not mistake the existence of the Application object for a gate failure.

Inspect the `dev` Deployment and one `qa` namespace:

```bash
kubectl --context "$KUBE_CONTEXT" -n rs-dev get deployment rolling-demo -o yaml
kubectl --context "$KUBE_CONTEXT" -n rs-qa-a get deployment rolling-demo -o yaml
```

`minReadySeconds` creates an observation window; real timing also depends on image pulls, controller scheduling, cluster capacity, and health checks. Do not expect a mandatory order among `qa-a`/`qa-b`/`qa-c` without separate steps enforcing it.

## 7. Verify dev/qa Before Opening prod

Use `wait` to gather evidence without issuing extra sync operations:

```bash
argocd app wait rs-dev --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait rs-qa-a --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait rs-qa-b --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait rs-qa-c --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
```

If `wait` times out, inspect actual state instead of treating a timeout as permission to advance. Verify synced revisions and succeeded operations, not just a `Healthy` status that might belong to an older version.

```bash
argocd app get rs-qa-a -o json --argocd-context "$ARGO_CONTEXT" \
  | jq '{name: .metadata.name,
         desired: .spec.source.targetRevision,
         comparedRevision: .status.sync.revision,
         sync: .status.sync.status,
         health: .status.health.status,
         operationPhase: .status.operationState.phase,
         syncedRevision: .status.operationState.syncResult.revision}'
```

Because the lab tracks `main`, cross-check the synced commit against the approved workload commit. Keep `main` quiet during the observation pass rather than merging multiple changes back-to-back and assuming every Application ran the exact same revision.

For strict promotion pipelines, pin approved commits or artifacts and update revisions explicitly. Sharing a branch name across six Applications does not create an atomic snapshot across the fleet.

Pre-gate evidence should include:

```text
ApplicationSet and governance manifest revision: ...
Verified dev/qa groups: ...
Synced workload revision: ...
Succeeded operations and current health: ...
Smoke test or business check results, if any: ...
Prod group confirmed not yet synced by RollingSync: ...
Approver opening gate and new maxUpdate: ...
```

In this lab, the `pause` Deployment provides no business smoke test; conclusions stay limited to orchestration and Kubernetes/Argo CD resource health.

## 8. Open prod from Zero to a Percentage

Make a config change updating only the `prod` step:

```yaml
- matchExpressions:
    - key: delivery.example.com/environment
      operator: In
      values: [prod]
  maxUpdate: "50%"
```

With two Applications in the group, the calculated budget is one. Preview again to ensure labels, names, and destinations remain unchanged; review and update via the set's authoritative source:

```bash
kubectl --context "$KUBE_CONTEXT" apply -f bootstrap/rolling-appset.yaml
```

If a management Application deploys the ApplicationSet, apply and sync through that Application; never introduce an out-of-band direct apply bypassing your environment's workflow.

Watch RollingSync issue syncs for `prod` within budget, waiting for each Application to turn Healthy and the whole group to complete:

```bash
argocd app wait rs-prod-a --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
argocd app wait rs-prod-b --sync --health --timeout 180 \
  --argocd-context "$ARGO_CONTEXT"
```

Do not call `argocd app sync rs-prod-a rs-prod-b` here. `wait` commands do not alter desired state; they simply wait for requested conditions.

Verify all six Applications at the end of the pass:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=rolling-lab -o json \
  | jq '[.items[] | {name: .metadata.name,
       environment: .metadata.labels["delivery.example.com/environment"],
       sync: .status.sync.status, health: .status.health.status,
       revision: .status.sync.revision,
       operation: .status.operationState.phase}]'
```

Every Application should be `Synced`/`Healthy` at the target revision with an appropriate operation phase; inspect each Deployment to confirm Pod template annotation `release=v1`. The `prod` group opened via a reviewed policy change, not automatic approval merely because the previous group turned Healthy.

## 9. Second Release Pass (v2) to Re-Observe Bounds

Once all six Applications finish `v1`, return `prod`'s `maxUpdate` to `0` via a reviewed change. Wait for live configuration to update and confirm no `prod` operation is running before starting the next pass.

Change the workload's Pod template annotation from `v1` to `v2`:

```yaml
template:
  metadata:
    annotations:
      training.example.com/release: v2
```

Commit, review, and merge the workload change. RollingSync can react to source changes outside the ApplicationSet manifest because it monitors each Application's `OutOfSync` state. Wait for refresh/reconcile per your environment and watch set/Application statuses.

`dev` rolls out `v2`, followed by `qa` at `maxUpdate=1`; `prod` holds at the gate. Inspecting `prod` Deployments must show Pod templates still carrying `release=v1` until you permit `v2` syncing. Once `dev`/`qa` and revisions are verified, open `prod` to `50%` as in the first pass.

Differences to record:

| Layer | What Changes in the `v2` Pass |
| --- | --- |
| Workload Git | Pod template annotation `v1` → `v2` |
| Application Identity | Unchanged |
| Compared desired revision | Advances to new workload commit |
| Controller issuing sync | Follows RollingSync steps and budgets |
| Deployment/ReplicaSet | Kubernetes performs Pod rollout |

`maxUpdate=1` bounds concurrent orchestrated Applications. Inside a rolling-out Application, the lab Deployment has `maxSurge=1`, so old and new Pods can coexist temporarily. Total Pod count is not a direct measure of `maxUpdate`.

## 10. Designing Labels to Prevent Misgrouping or Overlap

Environment labels should come from reviewed generator data piped into `template.metadata.labels`. If labels come from cluster objects or SCM metadata, know who can edit those upstream sources.

Changing a label from `qa` to `prod` mid-rollout shifts an Application's place in the plan. Never treat relabeling as a harmless display change. Review it alongside inventory, budgets, and currently deployed revisions.

Misconfigurations to catch before applying:

| Defect | Potential Consequence |
| --- | --- |
| Template omits the `environment` label | Application matches no step |
| Label placed on ApplicationSet instead of Application | Actual grouping differs from intent |
| Value `prod` written as `production` | Vocabulary mismatch; excluded from `prod` step |
| First step `In [dev,qa]`, second step `In [qa]` | `qa` overlaps across steps; ambiguous plan |
| Extra `matchExpressions` added without matching labels | Group shrinks or selects zero apps |
| Generator adds many apps to `prod` | Percentage scales with group size, shifting absolute budget |

Instead of relying on how one version resolves overlaps, design disjoint groups and verify every Application matches exactly one step. If using complex `In`/`NotIn` logic, build a decision matrix covering values and missing labels against your exact version's RollingSync docs; never copy post-selector filters while skipping preview.

In CI/reviews, capture names and labels per group, flagging unexpectedly empty groups and ungrouped Applications. Check destinations too: a `prod` label pointing at a `dev` cluster is still a misconfiguration even when selectors match.

## 11. Health Gates Must Reflect What You Actually Want to Wait For

`Healthy` is a signal aggregated by Argo CD from applicable health checks. An available Deployment may still fall short of functional tests, data readiness, or organizational SLOs.

RollingSync only sees signals the Application exposes. If you need to wait on migrations, smoke tests, or dependency checks, design suitable resource hooks or health assessments and test failure paths too. Never force `Healthy` in custom health scripts just to keep downstream groups moving.

Likewise, `Synced` and `Healthy` are distinct. An Application can be `Synced` while its Deployment is `Progressing`/`Degraded`; or an old workload stays `Healthy` while the Application is `OutOfSync` with a new revision. Promotion evidence requires current revision, sync operation, and current health together.

When workloads lack health checks reflecting rollout progress, steps can breeze past prematurely or stall due to mismatched states. The lab uses a Deployment with `minReadySeconds` rather than a lone ConfigMap to generate an observable signal. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

Do not treat `maxUpdate` as an auto-rollback mechanism. If `qa` fails, diagnose the fault and decide whether to fix forward or revert desired state per your workflow. Account for data and version compatibility; later groups not having deployed yet does not undo changes already applied to earlier groups.

## 12. Diagnosing Stalled Groups or Unexpected Updates

| Symptom | What to Check First |
| --- | --- |
| No progressive status / no ordering seen | Effective feature flag, controller/CRD version, live strategy |
| `prod` group does not sync | `maxUpdate` is `0`; prior group not ready; sync window; operation error |
| `qa` runs multiple apps concurrently | Live `maxUpdate`, group membership, manual syncs or external automation |
| Application never selected | Labels on Application vs. each step's expressions |
| App `Synced` yet step won't advance | Health, operation state, revision, and set rollout status |
| Template has `automated` yet live stays off | RollingSync forces generated Applications' auto-sync off |
| Gate is zero yet app still synced | User/tool triggered manual sync or operation started before closing gate |
| Limits match yet cluster overloads | Multiple sets, resource/replica count per app, and surge Pods |

Command to inspect an Application's metadata and operations:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd get application rs-qa-a -o json \
  | jq '{labels: .metadata.labels,
         syncPolicy: .spec.syncPolicy,
         requestedOperation: .operation,
         health: .status.health,
         sync: .status.sync,
         operationState: .status.operationState}'
```

`requestedOperation` shows pending requests on the Application, while `operationState` shows execution status. Combine these with set status, events, and controller logs per runbook; never judge group progress from a single `Healthy` field.

Resetting `maxUpdate` to `0` only stops the controller from starting subsequent strategy-driven syncs for that group. It does not cancel an already-issued operation, revoke sync rights, or undo applied resources. If an active operation needs intervention, follow your version's incident procedure and verify actual state afterward.

Never switch `RollingSync` to `AllAtOnce` as a harmless "refresh": you are swapping out the orchestration strategy. Similarly, bumping `maxUpdate` from `1` to `100%` during an incident widens the blast radius and requires explicit authorization and evidence.

## 13. Cleaning Up the Lab Without Relying on maxUpdate

`maxUpdate` and step order do not define the entire deletion policy. Before cleanup, confirm no unplanned operations are running, inventory all six Applications and workloads, and remove the set from its management source so it won't recreate.

The lab does not configure `Reverse` deletion. To handle each Application explicitly, delete the set with orphan propagation:

```bash
kubectl --context "$KUBE_CONTEXT" -n argocd \
  delete applicationset rolling-lab --cascade=orphan

kubectl --context "$KUBE_CONTEXT" -n argocd get applications \
  -l governance.example.com/set-key=rolling-lab -o yaml
```

Wait for orphan completion and verify `ownerReferences` and finalizers. Once confirming the exact six lab Applications, explicitly clean up workloads by cascade-deleting each by name:

```bash
for app in rs-dev rs-qa-a rs-qa-b rs-qa-c rs-prod-a rs-prod-b; do
  argocd app delete "$app" --cascade=true --argocd-context "$ARGO_CONTEXT" || exit 1
done
```

CLI cascade can attach the deletion finalizer even if the original set enabled `preserveResourcesOnDeletion`. This is an explicit request to clean up the lab Deployments; do not use this option when you intend to retain workloads. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

Verify `rolling-demo` Deployments, ReplicaSets, and Pods are gone from every used namespace. Remove namespaces and the project only after confirming no other dependencies remain. Do not flip the installation-wide feature flag when tearing down a single set if other teams still use Progressive Syncs.

## 14. Check Your Understanding

**1. Which object's labels does RollingSync inspect to group steps?**

Generated Applications. Labels on the ApplicationSet or on Pods do not substitute for Application metadata.

**2. Does a group of three Applications with `maxUpdate="10%"` stall by rounding to zero?**

No. Positive percentages have a minimum floor of one Application.

**3. Does `maxUpdate=0` stop an authorized user from clicking Sync?**

No. It is an orchestration gate, not RBAC or an approval system.

**4. Does omitting `automated` in the template mean RollingSync won't sync workloads?**

No. RollingSync issues operations itself per strategy while forcing Application auto-sync disabled.

**5. Does `maxUpdate=1` mean only one new Pod is created cluster-wide?**

No. The bounded unit is an Application; each Application can hold multiple workloads, each with its own rolling update settings.

**6. Is `Healthy` from an old version enough to promote a new version?**

No. Verify desired/synced revision, operation status, and current health together.

**7. Does setting `maxUpdate` to zero cancel an already running rollout?**

No. Inspect issued operations and handle per runbook if intervention is needed; zero is not a rollback.

RollingSync is straightforward to control when labels follow clear conventions, groups are non-overlapping, `maxUpdate` is calculated against real inventory, and every gate opening carries revision/health evidence. Bounding concurrent Applications narrows simultaneous blast radius, while overall rollout safety still depends on health checks, sync permissions, and workload design.
