# Integrating Argo Rollouts for Canary or Blue-Green When Required

Argo CD brings Git-approved configurations to Kubernetes. When you need to control how a new version receives traffic, pause for observation, or automatically evaluate before continuing, you can pair it with Argo Rollouts. The two tools handle two distinct reconciliation loops: Argo CD manages desired manifests, while Rollouts executes the workload's release strategy.

Not every service needs an extra controller and progressive delivery strategy. This lesson helps you decide when it is worth using, practice a gated canary through Argo CD, and compare it with blue-green alongside real-world traffic and analysis requirements.

## 1. Choose a strategy from concrete requirements

| Need | Potentially Suitable Approach | Conditions to Evaluate |
|---|---|---|
| Gradually replace Pods without special gates/traffic shaping | Deployment RollingUpdate | Readiness, capacity, and basic rollout criteria |
| Expose new version to a portion of traffic and ramp up | Rollouts canary | Per-version telemetry, pause/abort capability, router if exact traffic splits are needed |
| Prepare new stack via preview route then switch active Service | Rollouts blue-green | Concurrent capacity, preview checks, route-switching behavior, compatible data |
| Simply promote an artifact from staging to production | PR/GitOps promotion | Does not inherently require canary or blue-green |

Add Rollouts when you have verifiable criteria: who decides to proceed, which metrics to observe, how long suffices for samples, and what to do when signals fail. A chain of pauses without decision criteria merely prolongs deployments without adding evidence.

Canary and blue-green also do not automatically solve incompatible data migrations, message consumer side effects, or multi-service dependencies. You must design forward/backward compatibility and recovery mechanisms separately.

## 2. Divide responsibilities across Argo CD, Rollouts, and traffic infrastructure

| Component | Primary Responsibility | Does Not Replace |
|---|---|---|
| Git/PR | Source of manifests, image/strategy selection, approval history | Runtime results |
| Argo CD | Render and sync manifests like Rollout, Service, AnalysisTemplate when authorized | Canary/blue-green algorithms |
| Rollouts controller | Watch Rollout, manage ReplicaSets/Pods, release steps, related Services/routers | Reviewing/committing Git changes |
| Traffic provider | Enforce routes/weights per integration | Application version quality |
| Metric provider/analysis | Supply and evaluate configured signals | Sound policy if queries/thresholds are wrong |
| Operators/automation | Decide promote/abort per permissions and workflow | Durable desired state in Git |

Rollouts is an independent controller; it works alongside Argo CD but is not installed automatically just because Argo CD is present. Every cluster running Rollout workloads needs compatible CRDs and controller in that cluster. See [Argo Rollouts FAQ](https://argo-rollouts.readthedocs.io/en/stable/FAQ/).

```mermaid
flowchart LR
    G[Git: image and strategy] --> A[Argo CD]
    A --> R[Rollout resource]
    R --> C[Rollouts controller]
    C --> S[Stable and canary or preview ReplicaSets]
    C --> T[Service or traffic router]
    M[Metric provider] --> N[AnalysisRun]
    N --> C
    O[Authorized promote or abort] --> C
```

Running `argocd app sync` applies the Rollout configuration. It does not mean the canary steps finished, nor does it substitute for a promote command at a Rollouts pause point.

## 3. How do canary and blue-green differ?

### 3.1. Canary

Canary introduces the new version in steps. One design might be 25%, pause to observe, 50%, pause to observe, then complete. `pause: {}` waits for manual continuation; a pause with a duration waits the configured interval and continues if other conditions allow.

Without a traffic router, Rollouts uses stable/canary replica counts to approximate weights. With few replicas, percentages get rounded; Pod ratios also do not guarantee measured request ratios. Long-lived connections, session affinity, and traffic distribution can skew results. See [Canary](https://argo-rollouts.readthedocs.io/en/stable/features/canary/).

If you require "1% of requests to the new version," select and test a supported traffic routing integration instead of setting `setWeight: 1` with four Pods. Replica capacity and traffic weights must be designed together.

### 3.2. Blue-green

Blue-green keeps the serving version behind an active Service and exposes the new version through a preview Service. When promoted, the controller switches the active Service to the new version. The old ReplicaSet can be kept for a period before scaling down.

Preview lets you test before switching active, though it does not fully simulate production traffic. Switching selectors/routes takes propagation time, and specific ingress/load balancer behaviors must be verified. See [BlueGreen](https://argo-rollouts.readthedocs.io/en/stable/features/bluegreen/).

The names blue and green are not two GitOps environments like staging and production. They represent two versions within a release strategy inside a single target environment.

## 4. Read status in both tools

| Example Status | Meaning to Understand |
|---|---|
| Argo CD OutOfSync | Live manifest does not match compared desired state |
| Argo CD Synced, Rollout Paused | Spec was applied, rollout intentionally waiting at a gate |
| Rollout Progressing | Controller is still making changes or waiting on resources/conditions |
| Rollout Healthy | Rollout met health criteria evaluated by controller/health check |
| Rollout Degraded after abort | Desired version was not accepted, even though stable may still serve fine |

Argo CD includes health customizations for Rollout and may show paused status as `Suspended`. Verify the behavior of your installed version/configuration; never modify the health check to always return Healthy just so a pipeline passes pauses. See [Rollout health check in Argo CD](https://github.com/argoproj/argo-cd/blob/master/resource_customizations/argoproj.io/Rollout/health.lua).

A wait command with `--health` can wait indefinitely or time out while a rollout is intentionally paused. At a gate, inspect pause reasons, revisions, and observed signals; wait for full health only after promoting.

## 5. Basic canary lab via Git and Argo CD

### 5.1. Prerequisites

The lab uses no ingress or service mesh and does not prove exact request ratios. It observes Rollout steps via replicas, pauses, and promote/abort in a test namespace.

Preparation needed:

- Working Argo CD able to read the config repository.
- Argo Rollouts CRDs and controller installed on the lab cluster by the platform team at a compatible version.
- Compatible `argo rollouts` kubectl plugin installed on the operator's machine.
- Cluster can pull demo images and has capacity for four replicas plus update surge.
- Permissions to view, promote, and abort Rollouts in the lab namespace.

If Rollouts is not installed yet, prepare it per [Installation](https://argo-rollouts.readthedocs.io/en/stable/installation/) using a selected/pinned release and platform workflow. Do not place cluster-wide CRDs/controller manifests into a workload Application just to grant the lab permissions.

Illustrative values:

| Component | Value |
|---|---|
| Config repository | `https://git.example.com/platform/rollout-gitops-demo.git` |
| Kubernetes context | `gitops-lab` |
| Argo CD namespace | `argocd` |
| Argo CD CLI context | `lab-control` |
| Workload namespace | `rollout-gitops-lab` |
| Application/project | `rollout-gitops-lab` |
| Rollout/Service | `canary-demo` |

Replace URLs/contexts with real values and use a dedicated namespace not belonging to another application. `https://kubernetes.default.svc` in the Application selects the cluster hosting the lab Argo CD.

Verify installed components:

```powershell
kubectl --context gitops-lab get crd rollouts.argoproj.io
kubectl --context gitops-lab -n argo-rollouts get deployment argo-rollouts
kubectl argo rollouts version --context gitops-lab
```

Controller namespace/deployment names may differ if customized by the platform; use the actual names provided. Having only the CRD without a running controller lets Rollout objects exist without making release progress.

### 5.2. Lab source structure

```text
rollout-gitops-demo/
├── apps/canary-demo/
│   ├── rollout.yaml
│   └── service.yaml
└── control/
    ├── project.yaml
    └── application.yaml
```

The Application reads only `apps/canary-demo`, not `control/` or controller install resources. This lesson creates a new Rollout rather than converting a live Deployment with the same selector into a Rollout in place.

The colored images `argoproj/rollouts-demo:blue`, `:yellow`, `:red` are demo images used in official docs for visualization. For real releases, select verified artifacts and pin digests per policy; do not treat demo tags as immutability or production quality guarantees.

### 5.3. Rollout with two manual pause points

`apps/canary-demo/rollout.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: canary-demo
  labels:
    learning.example.com/lab: rollout-gitops
spec:
  replicas: 4
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: canary-demo
  template:
    metadata:
      labels:
        app: canary-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: demo
          image: argoproj/rollouts-demo:blue
          imagePullPolicy: Always
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 250m
              memory: 128Mi
  strategy:
    canary:
      maxSurge: 1
      maxUnavailable: 0
      steps:
        - setWeight: 25
        - pause: {}
        - setWeight: 50
        - pause: {}
        - setWeight: 100
```

`apps/canary-demo/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: canary-demo
spec:
  selector:
    app: canary-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

The Service selects ready Pods matching the selector for both stable and canary. There is no `trafficRouting`, `stableService`, or separate `canaryService` in this basic canary lab. Steps control replica replacement; there is no router enforcing an exact 25% HTTP request split.

Canary steps run on updates; initial creation of the Rollout establishes the initial version as stable without stepping through canary like an upgrade over an existing stable. Refer to [Rollout Spec](https://argo-rollouts.readthedocs.io/en/stable/features/specification/).

### 5.4. Workload Project/Application

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: rollout-gitops-lab
  namespace: argocd
spec:
  description: Lab phoi hop Argo CD va Argo Rollouts
  sourceRepos:
    - https://git.example.com/platform/rollout-gitops-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: rollout-gitops-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: argoproj.io
      kind: Rollout
    - group: ""
      kind: Service
```

`control/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: rollout-gitops-lab
  namespace: argocd
spec:
  project: rollout-gitops-lab
  source:
    repoURL: https://git.example.com/platform/rollout-gitops-demo.git
    targetRevision: main
    path: apps/canary-demo
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: rollout-gitops-lab
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Substitute the real repository URL. The Application omits automated sync so you can clearly observe Git changes, Argo CD syncs, and Rollouts advancing through gates. The Project allows only the lab's Rollout and Service manifests; the Rollouts controller's permissions to create ReplicaSets and Pods are a separate Kubernetes RBAC layer granted by the platform.

Do not add controller-generated ReplicaSets or Pods into Git for competing management. Never let a Deployment and a Rollout have overlapping selectors in the same namespace.

## 6. Establish blue as stable

Review, commit, and push all sources, then verify context and names before creating the namespace:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace rollout-gitops-lab
```

If the namespace already exists, verify ownership and contents before reusing it rather than deleting it to rerun the sample. For a standalone seeded lab:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get rollout-gitops-lab --refresh --argocd-context lab-control
argocd app manifests rollout-gitops-lab --argocd-context lab-control
argocd app diff rollout-gitops-lab --argocd-context lab-control
```

If the Application is owned by App of Apps or ApplicationSet, route changes through that source instead of manual applies. Desired manifests must show only the lab Rollout and Service with matching names and destination namespace. Stop if the diff reveals unrelated resources or ownership conflicts.

Retrieve the reviewed and pushed config commit, keep the source steady during observation:

```powershell
git fetch origin
$blueConfigCommit = git rev-parse origin/main
argocd app sync rollout-gitops-lab --revision $blueConfigCommit --async --argocd-context lab-control
```

`--async` only submits the operation; verify results separately:

```powershell
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts status canary-demo --context gitops-lab -n rollout-gitops-lab --timeout 180s
argocd app get rollout-gitops-lab --refresh --argocd-context lab-control
```

Once the baseline is ready, the Rollout should have stable blue, ready replicas, and the app synced to the right config. If image pull, readiness, or scheduling errors occur, resolve them before trying an update. Never begin a canary without a working stable baseline.

## 7. Update to yellow via Git and observe the pause

### 7.1. Update only the Pod template

Create a config branch/PR modifying only container `demo`'s image in `apps/canary-demo/rollout.yaml`:

```yaml
image: argoproj/rollouts-demo:yellow
```

Review the diff, merge, and push per repository workflow. Do not use `kubectl argo rollouts set image` for persistent changes in this GitOps lab; the desired image must be reflected in the source managed by Argo CD.

After merging, retrieve the exact config commit containing yellow and check App, revision, and path:

```powershell
git fetch origin
$yellowConfigCommit = git rev-parse origin/main
argocd app get rollout-gitops-lab --refresh --argocd-context lab-control
argocd app diff rollout-gitops-lab --argocd-context lab-control
```

If the branch has concurrent changes, identify the authorized deployment snapshot instead of assuming current branch head is the PR you just reviewed. The lab diff must change only the image—not selectors, Service, destination, or strategy unexpectedly.

Sync the new configuration:

```powershell
argocd app sync rollout-gitops-lab --revision $yellowConfigCommit --async --argocd-context lab-control
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
```

### 7.2. The 25% pause point

Wait for the Rollout to reach the first pause, then inspect:

```powershell
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
kubectl --context gitops-lab -n rollout-gitops-lab get replicasets -l app=canary-demo
kubectl --context gitops-lab -n rollout-gitops-lab get pods -l app=canary-demo
argocd app get rollout-gitops-lab --refresh --argocd-context lab-control
```

You should see stable blue and canary yellow, with the current step paused after 25%. Actual replicas may pass through surge/scale/readiness states before stabilizing; rely on controller output rather than inferring from total Pod counts at an arbitrary instant.

Argo CD may show Synced while health displays Suspended due to the intentional gate. This is not a prompt to repeatedly re-sync or edit Git to remove pauses. Inspect the current step, stable/current hashes, and Rollout conditions to confirm the exact revision under evaluation.

You can inspect selected status fields without dumping the entire resource:

```powershell
$rollout = kubectl --context gitops-lab -n rollout-gitops-lab get rollout canary-demo -o json | ConvertFrom-Json
[pscustomobject]@{
  DesiredImage = $rollout.spec.template.spec.containers[0].image
  StableHash = $rollout.status.stableRS
  CurrentHash = $rollout.status.currentPodHash
  Step = $rollout.status.currentStepIndex
  Phase = $rollout.status.phase
}
$rollout.status.pauseConditions
```

`currentStepIndex` must be cross-checked against the steps array of the actual revision rather than guessing traffic ratios from the index number alone.

### 7.3. Observe the app in the lab

Open port-forward in a separate terminal:

```powershell
kubectl --context gitops-lab -n rollout-gitops-lab port-forward service/canary-demo 18080:80
```

In another terminal:

```powershell
Invoke-WebRequest -Uri 'http://127.0.0.1:18080/'
```

This is a basic HTTP connectivity check. Port-forwarding to a Service picks a path to one Pod; do not use it to measure request distribution between stable and canary. The lab also lacks a traffic router, so `setWeight: 25` alone does not prove "exactly 25% of requests."

In real systems, gates require measurable criteria: minimum sample counts, per-version error/latency, observation windows, alerts, and decision-makers. Compare the exact canary revision against stable; avoid aggregating both groups into one metric that hides canary errors.

## 8. Promote through each gate and confirm the new stable

Once checks pass the 25% gate criteria, an authorized operator advances:

```powershell
kubectl argo rollouts promote canary-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
```

The controller advances to 50% and the second pause. Wait for replica/readiness conditions to stabilize, confirm stable/canary, and re-evaluate before promoting again:

```powershell
kubectl argo rollouts promote canary-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts status canary-demo --context gitops-lab -n rollout-gitops-lab --timeout 180s
```

Upon completion, yellow must become the new stable. Inspect the Rollout and app:

```powershell
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
argocd app get rollout-gitops-lab --refresh --argocd-context lab-control
argocd app wait rollout-gitops-lab --sync --health --timeout 180 --argocd-context lab-control
```

Never use `promote --full` in normal gated workflows: that option can skip remaining steps and analyses. Treat it as an out-of-process bypass reserved only for justified situations with appropriate authorization. Promote/abort commands are documented in [Basic Usage](https://argo-rollouts.readthedocs.io/en/stable/getting-started/).

Promoting here is a runtime decision for the current Rollout revision. It does not promote the artifact to another production namespace or open an environment promotion PR. These two transitions must be tracked separately.

## 9. Practice abort and understand its relationship with Git

### 9.1. Create a red update to practice the operation

Once yellow is stable, open a new PR changing the image to:

```yaml
image: argoproj/rollouts-demo:red
```

The red image in this lesson is simply a demo version for practicing aborts, not inherently broken. After review and merge, identify the config commit, inspect the diff, and sync the app just as with yellow.

Wait for the red canary to reach the first pause, then execute a simulated abort decision:

```powershell
kubectl argo rollouts abort canary-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts get rollout canary-demo --context gitops-lab -n rollout-gitops-lab
```

The controller restores serving with stable yellow per strategy/capacity, while red is not promoted. Observe replicas and readiness until settled; do not assume command return means traffic restored instantaneously across every infrastructure layer.

### 9.2. Why can Synced and Degraded appear simultaneously?

After abort, typical state:

| Layer | Value |
|---|---|
| Image in Git | Red |
| Live `Rollout.spec.template` | Red |
| Currently serving stable | Yellow |
| Argo CD sync | May remain Synced since desired/live specs match |
| Rollout health | Degraded because desired version did not complete |

Rollouts does not rewrite Git on abort/rollback. It manages runtime and status, not desired images in your repository. Nor does Argo CD necessarily loop applying red forever just because stable serves yellow: the live spec still shows red matching Git, while the abort status belongs to Rollouts. See [Rollbacks FAQ](https://argo-rollouts.readthedocs.io/en/stable/FAQ/#rollbacks).

Do not manually edit ReplicaSets or force a Healthy status to erase evidence of a failed release. Retain evidence of which revision was aborted and why.

### 9.3. Choose how to proceed after an abort

Three paths require a clear decision:

- Hold the aborted state during investigation, with stable serving and appropriate alerts.
- Fix the root cause and ship a new revision through Git.
- Open a PR restoring the desired image to known-good stable yellow, review, and sync to realign configuration intent.

In the lab, use the third path to conclude: revert the image to yellow in Git, merge, check diff, and sync that commit. Rollouts can recognize returning to stable and settle quickly per current state/history; still verify actual outcomes.

Retrying an aborted rollout is a separate decision requiring confirmation that the root cause was addressed. Never configure pipelines to auto-retry indefinitely or use full promote to mask a failed analysis. Reverting the image also does not undo data changes or side effects already produced.

## 10. Standalone blue-green example

This section illustrates another strategy and is not meant to be added onto the running canary app. To practice it, use a separate path/Application and prepared capacity; keep distinct resource names and selectors so the two strategies never manage the same workload.

Reference source tree:

```text
apps/bluegreen-demo/
├── rollout.yaml
├── active-service.yaml
└── preview-service.yaml
```

### 10.1. Rollout and two Services

`rollout.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: bluegreen-demo
spec:
  replicas: 3
  revisionHistoryLimit: 3
  selector:
    matchLabels:
      app: bluegreen-demo
  template:
    metadata:
      labels:
        app: bluegreen-demo
    spec:
      automountServiceAccountToken: false
      containers:
        - name: demo
          image: argoproj/rollouts-demo:blue
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
  strategy:
    blueGreen:
      activeService: bluegreen-demo-active
      previewService: bluegreen-demo-preview
      autoPromotionEnabled: false
      scaleDownDelaySeconds: 30
```

`active-service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: bluegreen-demo-active
spec:
  selector:
    app: bluegreen-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

`preview-service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: bluegreen-demo-preview
spec:
  selector:
    app: bluegreen-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

`activeService` is the primary serving route, while `previewService` supports validating the new stack before promotion. Rollouts injects/switches selector hashes to target the corresponding ReplicaSets. Do not hardcode an old ReplicaSet hash into Git manifests.

`autoPromotionEnabled: false` creates a gate before switching active during updates. Retaining the old stack gives Service/route changes time to propagate; it is not a zero-disruption guarantee for every load balancer or long-lived connection. On specific infrastructure, verify traffic paths and scale-down behavior.

### 10.2. Service field ownership

Git owns the foundational application selector `app: bluegreen-demo`; the controller manages the revision-specific hash key. When Argo CD comparison causes diffs or overwrites fields managed by Rollouts, scope ignores strictly to those fields instead of ignoring the entire Service.

Example standalone blue-green Application using the same prepared lab namespace/project:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: bluegreen-gitops-lab
  namespace: argocd
spec:
  project: rollout-gitops-lab
  source:
    repoURL: https://git.example.com/platform/rollout-gitops-demo.git
    targetRevision: main
    path: apps/bluegreen-demo
    directory:
      recurse: false
  destination:
    server: https://kubernetes.default.svc
    namespace: rollout-gitops-lab
  ignoreDifferences:
    - group: ""
      kind: Service
      name: bluegreen-demo-active
      namespace: rollout-gitops-lab
      jsonPointers:
        - /spec/selector/rollouts-pod-template-hash
    - group: ""
      kind: Service
      name: bluegreen-demo-preview
      namespace: rollout-gitops-lab
      jsonPointers:
        - /spec/selector/rollouts-pod-template-hash
  syncPolicy:
    syncOptions:
      - RespectIgnoreDifferences=true
      - FailOnSharedResource=true
```

Replace the Git URL before use. Verify against your actual version, controller, and metadata; ignore only controller-owned fields. Keep `app` labels, ports, resource identity, and other fields under review and diff visibility.

`ignoreDifferences` affects comparison, while `RespectIgnoreDifferences=true` respects ignored fields when syncing existing resources. Do not write a rule ignoring the entire `spec.selector` or entire routing configuration just to keep the app Synced.

### 10.3. Blue-green verification sequence

Establish blue as stable and confirm the active Service serves properly before updating. Then change the image to yellow via Git, review/sync the blue-green Application, and:

1. Confirm the preview Service points to the ready yellow ReplicaSet.
2. Confirm the active Service still points to stable blue prior to the gate.
3. Validate preview through authorized paths and defined criteria.
4. Promote `bluegreen-demo` using the plugin with exact context and namespace.
5. Verify the active Service switches to yellow and actual endpoints/traffic are correct.
6. Observe the old stack being retained and scaled down per configuration and controller conditions.

Operational commands once the gate is confirmed:

```powershell
kubectl argo rollouts get rollout bluegreen-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts promote bluegreen-demo --context gitops-lab -n rollout-gitops-lab
kubectl argo rollouts status bluegreen-demo --context gitops-lab -n rollout-gitops-lab --timeout 180s
```

Do not manually edit DNS or Service selectors to mimic promotion alongside the controller. Previews may require separate access controls; avoid inadvertently exposing an unapproved public route via preview creation.

## 11. When exact traffic percentages are required

Rollouts provides traffic management integrations for supported ingresses, service meshes, and providers. Choose an integration based on actual infrastructure, versions, permissions, and traffic types; do not just add a provider name to a Rollout and expect the cluster to magically gain a router.

Canaries with traffic routing typically involve a stable Service, canary Service, and corresponding route/weight configs. The controller adjusts selectors and specific router fields. Clearly delineate which structural parts Git owns versus which weight fields Rollouts owns. See [Traffic Management](https://argo-rollouts.readthedocs.io/en/stable/features/traffic-management/).

For example with Istio, Rollouts can update route weights; if GitOps reapplies static weights mid-rollout, traffic may briefly shift until the controller corrects it. Integration docs specify `ignoreDifferences` alongside appropriate sync options; see [Integrating with GitOps](https://argo-rollouts.readthedocs.io/en/stable/features/traffic-management/istio/#integrating-with-gitops).

Restrict rules strictly to controller-owned resources, routes, and fields. Never ignore an entire VirtualService, as doing so can mask bad destinations, hosts, or routing policies. `ApplyOutOfSyncOnly` can reduce redundant applies for unchanged resources, but does not substitute for assigning field ownership.

Even with router weights, verification criteria include actual traffic, readiness, and session/connection behavior. Never equate configured weights with proof that users received exact ratios over a short sample window.

## 12. Add AnalysisTemplate once reliable signals exist

Rollouts can instantiate an AnalysisRun from an AnalysisTemplate to evaluate metrics, HTTP/Jobs, or other providers. Analyses can run per step, in the background, or before/after blue-green promotion as configured. See [Analysis Overview](https://argo-rollouts.readthedocs.io/en/stable/features/analysis/).

An analysis plan should answer:

| Element | Design Question |
|---|---|
| Measurement target | Does it isolate canary vs. stable and the current revision accurately? |
| Data volume | Are there enough requests/samples to draw conclusions? |
| Observation window | Is it long enough to catch the issues of interest? |
| Thresholds | How are success, failure, and inconclusive defined? |
| Provider failures | How are query timeouts, auth errors, empty data, or NaNs handled? |
| Decision | When to pause, abort, or require human intervention? |
| Permissions | Who can edit queries/templates and who can override gates? |

Do not copy a Prometheus query and threshold from an example and treat it as a standard for every service. Queries with mismatched labels, insufficient samples, or empty results treated as success create false safety.

Git stores AnalysisTemplates and permitted parameters; Rollouts creates runtime AnalysisRuns. Grant only necessary additional kinds/credentials within scope rather than opening an AppProject to all resources because a metric provider needs access. Provider query credentials must follow platform secrets practices.

When an AnalysisRun fails, inspect individual metrics and measurement states before retrying. An inconclusive gate is not a passing gate. If policy permits manual intervention, record the rationale and exact revision.

## 13. Planning for real environments

Before replacing a live Deployment with a Rollout, inventory selectors, Services, HPAs, PodDisruptionBudgets, current owners/controllers, and traffic paths. Never simply change `kind: Deployment` to `kind: Rollout` and leave both managing replicas with overlapping selectors.

A minimum plan requires:

- Compatible controller/CRD/plugin versions, upgrade owner, and cluster permissions.
- Git source selecting images/strategies, PR process, and authorized promote/abort/retry operators.
- Capacity for stable/canary or active/preview, including surge and abort scenarios.
- Traffic mechanisms matched to request types, connections, and distribution needs.
- Meaningful health/readiness/analysis for the service, plus rollout completion evidence.
- Data compatibility and recovery methods if the new version causes side effects.
- Handling a new version arriving while an old version is paused or under analysis.
- Clear ownership of Service/router fields between Git and the controller.

A Rollout manages the lifecycle of a single workload; it does not orchestrate dependency-aware rollbacks across a multi-service product. Compatibility design and higher-level release coordination are required if needed.

## 14. Layered troubleshooting

| Symptom | Checks | Diagnosis / Resolution |
|---|---|---|
| Kind Rollout unrecognized | CRDs in target cluster and manifest version | Provision CRDs via platform workflow before workloads |
| Rollout exists with no progress | Controller running, watch scope, RBAC, conditions | Argo CD applying the CR does not prove the controller is reconciling it |
| Argo CD Synced but app Suspended | PauseConditions, current step/revision | Likely at an intentional gate; verify criteria then promote if permitted |
| Health wait times out at pause | Intentional gate or unmet condition | Do not remove pauses just to make `wait` succeed |
| Set 1% yet many requests hit canary | Router presence, replica rounding, connections/sessions | Distinguish basic replica canary from traffic weighting |
| Promoted but new stable not seen | Readiness, replicas/analysis/routes pending | Inspect Rollout tree/status and actual conditions |
| Still Degraded after abort | Desired revision differs from serving stable | May be expected state; choose next step via Git/workflow |
| Service/router flaps back and forth | Git sync and Rollouts both managing dynamic fields | Narrow ownership/ignore rules and check sync options |
| Blue-green preview works, active fails | Different routes/ingress/credentials/domains or sessions | Check actual active path and switch conditions |
| Analysis fails or inconclusive | Query, revision labels, sample size, provider errors | Investigate metrics and policy; do not full-promote by default |
| Rollout stuck on capacity | Quotas, scheduling, surge, stable+canary/preview counts | Add/adjust capacity per plan; do not confuse with image errors |

## 15. Lab completion and cleanup

The canary exercise succeeds when you demonstrate blue initially stable, yellow advancing through both gates via Git changes and deliberate promotes to become stable. The abort exercise must show red in the desired spec while yellow remains stable after abort, and explain why sync and health statuses differ.

For blue-green, distinguish active/preview, inspect selectors/runtime before and after promotion, and avoid Git overwriting controller-owned dynamic fields. For both strategies, document the limits of lab verification and missing traffic/analysis requirements before real deployment.

When cleaning up, stop port-forwarding, check the Application ownership source, and prevent recreation loops through that source. Explicitly choose whether to keep or delete workloads, check finalizers and actual resource inventory, then clean up only the lab Application/Rollout/Services per cascade policy. Confirm related ReplicaSets, Pods, and routing resources are handled. Never delete CRDs, the Rollouts controller, or shared credentials just to clean up a lab.