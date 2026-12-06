# Evaluating Progressive Syncs and Version-Specific Enablement Conditions

Progressive Syncs allows an ApplicationSet to orchestrate the synchronization of multiple Applications in groups. A change can pass through `dev`, pause at `qa` for verification, and then roll out across portions of `prod`. The value of this mechanism lies in limiting the simultaneous blast radius of a change and using the preceding group's health as a gate for the next group.

Within the **DEVOPS_ARGO_CD** module, this is an operational option for GitOps Kubernetes application delivery: Git stores desired configuration; ApplicationSet generates Applications; Argo CD reconciles and executes syncs; Kubernetes deploys workloads. To evaluate Progressive Syncs accurately, you must inspect version, controller settings, health check quality, and sync paths that might bypass the intended sequence.

This lesson builds a repeatable test using Helm, a manual QA gate, and an intentionally broken deployment. Repo URLs, commits, and environment names in the examples are illustrative data; replace them with real lab resources before running.

## 1. At Which Level Does Progressive Syncs Coordinate?

A single Application typically contains multiple resources such as a Deployment, Service, ConfigMap, or custom resource. An ApplicationSet manages a collection of multiple Applications. Progressive Syncs operates at that collection level: selecting Applications by label, grouping them, and deciding which Application starts syncing next.

```mermaid
flowchart TD
    G[Git: ApplicationSet and workload configs] --> S[ApplicationSet controller]
    S --> D[Dev group]
    D --> H1{Healthy enough?}
    H1 -->|Yes| Q[QA group: manual sync]
    Q --> H2{QA synced and healthy?}
    H2 -->|Yes| P[Prod group: concurrent Application limit]
    H1 -->|Not yet| W1[Diagnose dev]
    H2 -->|Not yet| W2[Await verification or troubleshoot QA]
```

Do not infer from the word "progressive" that every deployment layer is controlled identically:

| Requirement | Mechanism to Consider |
|---|---|
| Namespace, migration Job, then Deployment within one Application | Sync phases, hooks, and sync waves |
| Multiple Applications progressing through dev, QA, and prod groups | ApplicationSet RollingSync |
| Splitting traffic 5%, 20%, 100% within one service | Rollout controller and corresponding traffic management mechanism |
| Evaluating latency and error rates before increasing traffic | Metric analysis system or rollout controller with integrated analysis |
| Arbitrary dependencies across multiple ApplicationSets | Requires separate orchestration design; do not infer from a single `steps` list |

Sync waves order resources within a single sync of one Application. Putting wave annotations on Applications across different managers does not automatically create a system-wide RollingSync. Both levels can be combined: RollingSync picks the next Application; inside that Application, sync waves order resources. See [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/release-3.3/user-guide/sync-waves/).

Progressive Syncs relies on Application health, not direct traffic analysis or business metrics. If a service reports Healthy while returning business errors, progression can still continue. That is why health checks must be evaluated before evaluating rollout speed.

## 2. Determine the Version Before Choosing Configuration

Progressive Syncs debuted in Argo CD 2.6.0 as Alpha. The 2.14 and 3.2 documentation branches still mark it Alpha; starting with 3.3.0, the documentation marks it Beta. Beta still requires explicitly enabling the feature. Do not use the `v1alpha1` API version of the ApplicationSet CRD to infer the maturity of Progressive Syncs itself.

| Version Milestone | What Can Be Concluded | Action Required |
|---|---|---|
| Before 2.6 | Feature does not exist per official introduction milestone | Choose another mechanism or plan an upgrade |
| 2.6 to before 3.3 | In Alpha stage | Read exact minor/patch docs, test failure scenarios before adoption |
| 3.3 and later | Announced Beta from this milestone | Still verify feature flag, CRDs, patch-level behavior, and release notes |
| Vendor-packaged distributions | May carry custom configs or patches | Check vendor distribution docs and actual running image |

These milestones can be verified in [release-2.14 docs](https://argo-cd.readthedocs.io/en/release-2.14/operator-manual/applicationset/Progressive-Syncs/), [release-3.2](https://argo-cd.readthedocs.io/en/release-3.2/operator-manual/applicationset/Progressive-Syncs/), and [release-3.3](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/applicationset/Progressive-Syncs/). When working on a cluster, prefer documentation URLs tied to your installed minor version instead of defaulting to `stable`.

One detail highlighting version differences is timeouts: 2.14/3.2 documentation describes a 300-second default progression timeout tied to internal state transitions to Healthy. That description no longer appears on the 3.3 page. Do not treat that number as a guarantee that every version opens gates after five minutes, nor as a maximum workload deployment duration. Read docs, flags, and source code for your exact tag if your system depends on that behavior.

The lab below takes **3.3-line behavior verified in the learner's own environment** as its baseline. It does not require downgrading a newer cluster to 3.3 and does not treat 3.3 as the latest release.

## 3. Verify All Four Support Layers

An API server accepting a YAML manifest does not prove the feature is active. Evidence is required across four layers:

1. **Controller:** the ApplicationSet controller image supports the desired strategy.
2. **CRD:** the ApplicationSet schema is upgraded appropriately and does not strip required fields.
3. **Startup configuration:** Progressive Syncs is actually enabled in the running Pod.
4. **Behavior:** a test demonstrates that a later group waits on an earlier group, even when the earlier group fails.

The commands below are read-only; the assumed Deployment name is `argocd-applicationset-controller` in namespace `argocd`:

```bash
argocd version
kubectl -n argocd get deployment argocd-applicationset-controller \
  -o jsonpath='{.spec.template.spec.containers[*].image}'
kubectl -n argocd get deployment argocd-applicationset-controller -o yaml
kubectl explain applicationset.spec.strategy --api-version=argoproj.io/v1alpha1
kubectl get crd applicationsets.argoproj.io -o yaml
kubectl -n argocd get configmap argocd-cmd-params-cm -o yaml
```

`argocd version` records client/server versions, but also inspect the ApplicationSet controller's own image. An incomplete upgrade can leave components on mismatched versions. With Helm, record both chart version and rendered image tag/digest; chart version does not equal Argo CD version.

In the CRD schema, look for `spec.strategy`, `type`, `rollingSync.steps`, and `maxUpdate`. If `kubectl explain` lacks enough detail, inspect the CRD schema directly rather than assuming fields exist. You can run server-side dry-run on the lab manifest after replacing illustrative data:

```bash
kubectl apply --dry-run=server --validate=strict -f applicationset.yaml
```

Dry-run validates manifest acceptance, not sync ordering. After applying for real in the lab, read back the ApplicationSet to verify all fields stayed intact.

When upgrading from 3.2 to 3.3, the upgrade guide includes specific notes on ApplicationSet CRD size and how to apply it. Never try to fix a CRD error by flipping more feature flags. Follow your installation method's instructions in [v3.2 to 3.3](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/upgrading/3.2-3.3/).

## 4. Enable the Feature Using One Clear Configuration Source

Documentation lists three ways to enable Progressive Syncs on the ApplicationSet controller:

| Method | Value |
|---|---|
| Command-line flag | `--enable-progressive-syncs` |
| Environment variable | `ARGOCD_APPLICATIONSET_CONTROLLER_ENABLE_PROGRESSIVE_SYNCS=true` |
| `argocd-cmd-params-cm` | `applicationsetcontroller.enable.progressive.syncs: "true"` |

Pick the method suited to the installer managing Argo CD. Do not configure all three and let them carry conflicting values. The example below is only a **fragment to merge** into an existing ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cmd-params-cm
  namespace: argocd
data:
  applicationsetcontroller.enable.progressive.syncs: "true"
```

ConfigMap `data` expects strings, so quote `"true"`. Do not overwrite a real ConfigMap with a fragment containing only one key; that can wipe out other parameters. If Argo CD is managed from Git, update the manifest source or values generating that ConfigMap.

After changing configuration, ensure controller Pods are recreated according to your deployment mechanism. If the Deployment consumes ConfigMap keys as environment variables, editing the ConfigMap does not update env vars inside running containers. Restart only via operational procedures after verifying the right Deployment; then check rollout status and startup logs.

```bash
kubectl -n argocd rollout status deployment/argocd-applicationset-controller
kubectl -n argocd logs deployment/argocd-applicationset-controller \
  --all-containers=true --since=10m
```

Final proof still lies in an ordering test, not a `true` value appearing in Git. Refer to [release-3.3 parameter configuration](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/argocd-cmd-params-cm-yaml/).

## 5. Understanding RollingSync, Selectors, and maxUpdate

`AllAtOnce` is the default strategy. `RollingSync` divides the Application set into steps based on labels on **generated Applications**. Labels on Pods or on the parent ApplicationSet do not become step selection labels.

```yaml
spec:
  strategy:
    type: RollingSync
    rollingSync:
      steps:
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [dev]
          maxUpdate: 1
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [qa]
          maxUpdate: 0
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [prod]
          maxUpdate: 1
```

In this design, `dev` runs one Application at a time; `qa` waits for an operator to sync manually; `prod` is capped at one progressing Application at a time. When multiple expressions exist in a step, all must match. To keep checks straightforward, the lab uses a single-valued `stage` label producing three disjoint groups.

`maxUpdate` accepts an integer or percentage string. Omitting it defaults to 100% of the group. Percentages round down, except positive percentages have a floor of one Application; `0` blocks automatic sync initiation for that group.

| Group of 7 Applications | Declared Limit | Interpretation |
|---|---|---|
| 7 | `1` | At most one Application allowed by RollingSync to progress concurrently |
| 7 | `"30%"` | Two Applications |
| 7 | `"10%"` | One Application due to the floor for positive percentages |
| 7 | `"100%"` or omitted | All seven can start together in the group |
| 7 | `0` | Manual sync path required for waiting Applications |

This limit counts Applications, not Pods, nodes, or traffic percentages. Two Applications can differ dramatically in size. If one Application holds 500 Deployments, `maxUpdate: 1` can still affect a large number of workloads.

Applications matching no step will not be auto-synced by RollingSync; operators must sync them separately. Therefore, verify label coverage before rollout and after every generator change. Avoid overlapping selectors or relying on labels the template does not emit. Details are documented under [RollingSync](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/applicationset/Progressive-Syncs/#rollingsync).

## 6. Health Gates Do Not Replace Authorization Gates

RollingSync disables auto-sync on Applications it generates, then proactively triggers sync operations for selected Applications. Therefore, do not add `automated` to the template expecting an independent auto-sync layer. Other sync settings, such as `retry`, still need configuring as required.

`maxUpdate: 0` creates an operational pause point, not an authorization boundary defining who may approve. Anyone—or any token—holding direct sync permission on `prod` Applications can still trigger operations out of sequence. For QA to be a meaningful approval gate, restrict sync rights, control CI tokens, and audit approver actions.

RollingSync also respects sync windows. A `Pending` Application may simply be waiting for an allowed window rather than indicating a hung controller. Inspect window configs and manual sync rights instead of changing selectors to "unstick" it.

In the 3.3 line, ApplicationSet per-Application status can expose phases like `Waiting`, `Pending`, `Progressing`, and `Healthy`. These are orchestration states and must be read alongside the Application's `status.sync`, `status.health`, and `status.operationState`. For example, `Progressing` at the orchestration layer does not tell you whether a Pod is pulling images, failing readiness, or suffering a failed operation.

Source code at [ApplicationSet controller tag v3.3.0](https://github.com/argoproj/argo-cd/blob/v3.3.0/applicationset/controllers/applicationset_controller.go) inspects both sync and health status when transitioning progression to `Healthy`. Never rely solely on an old `Healthy` line to claim a new revision has finished deploying.

## 7. Design Health Checks Strong Enough to Gate Steps

Your evaluation should answer: when a workload breaks, does the Application surface it clearly enough to halt later groups? Deploying only a ConfigMap lets Applications turn `Healthy` almost instantly; that test cannot prove the gate waits for workload readiness.

Signals to verify include:

- Does the readiness probe verify actual serving capability rather than just process liveness?
- Does the Deployment reflect accurate updated and available replica counts?
- Do custom resources have health assessments aligned with their specific controller's status?
- Is any resource excluded from overall health masking a failure that should block rollout?
- Do smoke tests actually run for the new revision, and do test failures fail the operation?

When post-deployment verification is needed, design a PostSync hook and retain test logs/results. Hooks belong to the Application sync lifecycle; test both full syncs and special operational paths. Selective sync skips hooks, so never treat a selective sync result as proof that tests ran. See [Resource hooks](https://argo-cd.readthedocs.io/en/release-3.3/user-guide/resource_hooks/).

Aggregate health does not automatically infer all descendant relationships of a custom resource. When applications depend on operators, inspect how those resources surface readiness to the Application in [Resource Health](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/health/). Avoid custom health scripts that unconditionally return `Healthy` just to keep rollouts moving; doing so strips away the stop condition.

## 8. Preparing an Observable Lab

The lab creates four Applications in management namespace `argocd` and four distinct Deployments in workload namespace `progressive-lab`. Names `dev`, `qa`, and `prod` represent progression stages within a single test cluster; they are not real production environments.

| Application | Stage Label | How Sync Starts |
|---|---|---|
| `progressive-dev` | `dev` | RollingSync |
| `progressive-qa` | `qa` | Manual, after verifying `dev` |
| `progressive-prod-a` | `prod` | RollingSync, max one `prod` at a time |
| `progressive-prod-b` | `prod` | RollingSync, max one `prod` at a time |

Prerequisites: a test cluster, working Argo CD with the feature enabled and verified, Git repo readable by Argo CD, and permissions to create AppProjects/ApplicationSets in the management namespace. Pre-create the workload namespace so namespace provisioning does not confound the test.

```bash
kubectl config current-context
kubectl create namespace progressive-lab
```

If the namespace already exists, confirm it belongs to this lab and skip creation. Create a chart in a dedicated repo with this layout:

```text
progressive-sync-lab/
├── chart/
│   ├── Chart.yaml
│   ├── values.yaml
│   └── templates/
│       └── deployment.yaml
└── applicationset.yaml
```

`chart/Chart.yaml`:

```yaml
apiVersion: v2
name: progressive-probe
version: 0.1.0
type: application
```

`chart/values.yaml`:

```yaml
image: busybox:1.37.0
releaseMarker: v1
readinessPath: /
```

`chart/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
  labels:
    app: {{ .Release.Name }}
spec:
  replicas: 1
  progressDeadlineSeconds: 120
  selector:
    matchLabels:
      app: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app: {{ .Release.Name }}
    spec:
      containers:
        - name: web
          image: {{ .Values.image | quote }}
          command: ["/bin/sh", "-ec"]
          args:
            - |
              mkdir -p /www
              printf '%s\n' "$RELEASE_MARKER" > /www/index.html
              exec httpd -f -p 8080 -h /www
          env:
            - name: RELEASE_MARKER
              value: {{ .Values.releaseMarker | quote }}
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: {{ .Values.readinessPath | quote }}
              port: http
            initialDelaySeconds: 10
            periodSeconds: 3
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
```

This is a minimal probe workload. If your cluster enforces security contexts, image mirrors, or other policies, adjust the chart so the baseline runs first. In real environments, pin images by verified digests. The lab omits a Service because the readiness probe hits the Pod directly; do not make Ingress reachability an extra variable.

Commit the chart, grab an actual commit SHA, and substitute `<CHART_COMMIT_SHA>` in the manifest below. Also replace `https://git.example.com/platform/progressive-sync-lab.git` in both the AppProject and ApplicationSet. Pinning the chart at a fixed SHA keeps rendered chart templates constant across runs while Helm parameters update the marker to produce observable changes.

## 9. Declaring AppProject and ApplicationSet

Create an AppProject scoped to the lab repo and namespace. The fragment below is a complete resource once you replace the repo URL:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: progressive-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/progressive-sync-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: progressive-lab
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
```

This AppProject does not grant users sync rights; those belong in separate RBAC configuration. The destination must match a cluster managed by Argo CD. If Argo CD runs outside the target cluster, replace `server` with the registered target cluster address in both the project and template.

Contents of `applicationset.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: progressive-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - app: progressive-dev
            stage: dev
            marker: v1
            readyPath: /
          - app: progressive-qa
            stage: qa
            marker: v1
            readyPath: /
          - app: progressive-prod-a
            stage: prod
            marker: v1
            readyPath: /
          - app: progressive-prod-b
            stage: prod
            marker: v1
            readyPath: /
  strategy:
    type: RollingSync
    rollingSync:
      steps:
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [dev]
          maxUpdate: 1
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [qa]
          maxUpdate: 0
        - matchExpressions:
            - key: delivery-stage
              operator: In
              values: [prod]
          maxUpdate: 1
  template:
    metadata:
      name: '{{.app}}'
      labels:
        progressive-lab: enabled
        delivery-stage: '{{.stage}}'
    spec:
      project: progressive-lab
      source:
        repoURL: https://git.example.com/platform/progressive-sync-lab.git
        targetRevision: '<CHART_COMMIT_SHA>'
        path: chart
        helm:
          parameters:
            - name: releaseMarker
              value: '{{.marker}}'
            - name: readinessPath
              value: '{{.readyPath}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: progressive-lab
      syncPolicy:
        retry:
          limit: 2
          backoff:
            duration: 5s
            factor: 2
            maxDuration: 30s
```

Helm release names default to the Application name, giving four distinct Deployments. Never use a fixed resource name for all four Applications in the same namespace, as that creates resource ownership contention.

The template omits `automated`. QA waits for manual sync because `maxUpdate: 0`, not because QA was set manual while dev/prod use auto-sync. The lab omits `applicationsSync` to avoid mixing Application-edit policies into the test; ensure effective controller policy permits creating and updating these Applications.

Apply the AppProject and then the ApplicationSet from your verified source. If a parent management Application deploys both resources, verify the resources actually apply to the cluster; a committed file not yet synced has not changed the system.

## 10. Run the Baseline and Release v2

After creating the ApplicationSet, open two watch sessions: one watching Applications and one watching Deployments. Read commands can run from terminals using the appropriate context:

```bash
kubectl -n argocd get applications -l progressive-lab=enabled \
  -L delivery-stage -w
kubectl -n progressive-lab get deployments -w
```

For clearer sync/health columns in a point-in-time snapshot:

```bash
kubectl -n argocd get applications -l progressive-lab=enabled \
  -o custom-columns='NAME:.metadata.name,STAGE:.metadata.labels.delivery-stage,SYNC:.status.sync.status,HEALTH:.status.health.status,PHASE:.status.operationState.phase'
kubectl -n argocd get applicationset progressive-lab -o yaml
```

Expected baseline: `dev` syncs, then `qa` waits for manual action. Wait for `dev` to become `Synced`/`Healthy` and inspect the `dev` Deployment. Once baseline is confirmed, sync `qa` using authorized permissions:

```bash
argocd app get progressive-dev
argocd app wait progressive-dev --sync --health --timeout 180
argocd app diff progressive-qa
argocd app sync progressive-qa
argocd app wait progressive-qa --sync --health --timeout 180
```

After QA, `prod` proceeds capped at one Application at a time. Do not rely on `prod-a`'s name to claim it always runs before `prod-b`: both belong to the same step, and the manifest defines no ordering between them. Wait for all four to be `Synced`/`Healthy` before testing `v2`.

To release `v2`, change `marker: v1` to `marker: v2` for all four elements in the ApplicationSet source, commit, and deploy that change via your lab management process. Keep the chart SHA and stages unchanged. The new marker sits in the Pod template, triggering a new Deployment rollout.

This time, once `dev` reaches `v2`, QA and prod should still serve `v1`. Inspect the actual Deployments for the marker rather than just reading Helm parameters in the Application:

```bash
kubectl -n progressive-lab get deployments \
  -o custom-columns='NAME:.metadata.name,MARKER:.spec.template.spec.containers[0].env[0].value,READY:.status.readyReplicas,UPDATED:.status.updatedReplicas'
argocd app diff progressive-qa
```

An Application CR change and a workload change are two distinct pieces of evidence. Seeing a new `targetRevision` or parameter in an Application is insufficient to conclude the workload applied it.

Once `dev` `v2` is confirmed healthy, manually sync QA as in the baseline. Record when QA completes and when each `prod` operation begins. During the wait, `prod` may show `Healthy` on `v1`; `Healthy` on an old revision does not replace proof of being `Synced` to the new desired state.

## 11. Inject a Failure to Verify the Gate Holds

Starting with all four healthy on `v2`, introduce a `v3` change: set `marker: v3` on all four, and change `readyPath` on `progressive-dev` alone to `/missing-page`. The lab server only creates `index.html`, so probing a nonexistent path will fail.

Before releasing the failure test, record baseline markers, revisions, and latest operation timestamps for QA and both `prod` apps. Do not manually sync downstream Applications during this test.

```bash
kubectl -n progressive-lab describe deployment progressive-dev
kubectl -n progressive-lab get pods -l app=progressive-dev
kubectl -n argocd get application progressive-dev -o yaml
kubectl -n argocd get applicationset progressive-lab -o yaml
kubectl -n argocd logs deployment/argocd-applicationset-controller \
  --all-containers=true --since=10m
```

Signals to distinguish:

| Observation | Meaning to Check |
|---|---|
| `dev` Deployment has `v3` marker yet Pod is not Ready | Manifest applied, rollout hasn't satisfied readiness |
| Application is `Synced` yet health is not `Healthy` | Desired/live match, but workload isn't healthy |
| Deployment reports progress deadline exceeded | Deployment failure needing remediation; not a success signal |
| QA/prod stay at `v2` marker with no new operations | Evidence downstream groups did not roll out during the test |
| QA/prod advance to `v3` without action | Inspect version, feature flag, labels, health, and other sync actors |

Do not expect all statuses to update instantaneously in a single read: Kubernetes, `application-controller`, and the ApplicationSet controller reconcile asynchronously. Observe across multiple points and read messages. `argocd app wait --timeout` only bounds CLI wait duration; it does not configure a RollingSync timeout.

Recover by editing the ApplicationSet source to restore `dev` back to `readyPath: /`, keeping `marker: v3`, and deploying the fix. Verify `dev` turns healthy; QA still requires manual sync for `v3`; `prod` proceeds after QA. The test succeeds when downstream groups pause while `dev` fails and advance only after recovery plus the QA gate.

## 12. Troubleshooting When Rollouts Deviate from Expectations

Start with ApplicationSet conditions, the generated Application list, live labels, and latest operations. Only then drill down to Pods or `repo-server` depending on errors; never raise `maxUpdate` just because things look slow.

| Symptom | Priority Check | Root-Cause Action |
|---|---|---|
| All Applications run simultaneously | Effective feature flag, live strategy, who triggered operations | Fix config source or sync path bypassing sequence |
| No Applications sync at all | Feature flag, step selectors, sync windows, Application update policy | Distinguish unconfigured feature from a legitimate blocking gate |
| Only some Applications are skipped | Application labels vs. every step | Fix template/generator and re-check coverage |
| QA waits forever | `maxUpdate: 0`, users with sync rights, diff errors, or windows | Execute proper verification and QA sync |
| Operation succeeds yet next group stalls | Resource health and new target state | Fix readiness/custom health instead of looking only at operation phase |
| Application `Healthy` yet lacks new workload | Sync status, revision, actual manifests | Compare desired/live and last sync timestamp |
| Pod fails to create or is rejected | Admission policy, quota, cluster permissions, events | Fix workload conditions in the lab |
| Helm render or repo read error | Source SHA/path, parameters, credentials, `repo-server` | Fix Git source or repo access before retrying |
| Multiple concurrent operations in `prod` | Manual operations, CI, group counts, installation behavior | Identify the actor; `maxUpdate` cannot lock every API path |
| Changes vanish after live edits | Git source / parent Application / ApplicationSet overwriting | Edit the declarative source rather than treating child Apps as permanent config |

When escalating operationally, collect the ApplicationSet name and UID, controller version, live strategy, stage labels, operation timestamps and revisions, and workload failure events. Do not send just a screenshot of a colored UI column, as it lacks the evidence chain between desired state and workload.

If multiple ApplicationSets manage different groups, one set can complete while another waits. RollingSync in one ApplicationSet creates no cluster-wide concurrency lock. Account for total concurrent workload changes across all managing sets.

## 13. Rollback, Upgrades, and Deletion Lifecycle

RollingSync does not create a cross-Application transaction and never automatically rolls back succeeded groups if a later group fails. Release design must tolerate periods where different groups run different versions.

A recovery plan may include: halting further promotion in the release source; identifying exactly which groups changed; choosing a verified revision/chart/image; updating desired state in Git; and monitoring sync, health, and business data. If QA remains a `maxUpdate: 0` step, rolling back through QA requires clearing that gate too.

When an ApplicationSet manages Applications, rolling back by editing live child Applications can be overwritten by the parent source. Know who owns `targetRevision`, Helm values, or Kustomize images. `argocd app rollback` also does not update Git and does not revert database schemas or migrated data. Prefer forward/backward-compatible designs for stateful changes.

Do not disable the feature flag or switch `type: AllAtOnce` as a default "pause" action. That changes the orchestration engine; waiting groups may lose their ordered protection. Before altering strategies, inventory desired state, active operations, template auto-sync, and actors/tokens with direct sync access.

When upgrading Argo CD, repeat baseline, QA, readiness-failure, and recovery tests on the target version. Record both patch version and effective configuration for comparison. Identical API names do not guarantee identical orchestration state machines or status reporting.

The 3.3 docs also cover `strategy.deletionOrder`, with `AllAtOnce` and `Reverse`; `Reverse` pairs with RollingSync and the `steps` list to invert deletion order. Do not assume every version that ever had Progressive Syncs supports this field. Verify schema/version independently and evaluate finalizers, cascade deletion, and Application/workload retention policies before using it. This lab does not enable deletion ordering and does not use deleting the ApplicationSet as a rollback test. See [Deletion Strategies](https://argo-cd.readthedocs.io/en/release-3.3/operator-manual/applicationset/Progressive-Syncs/#deletion-strategies).

## 14. Concluding Evaluation with Operational Evidence

Adoption decisions should rest on results from a specific release in a representative environment rather than Beta status or a valid-looking manifest alone.

| Criterion | Required Evidence | Sign It Needs Work First |
|---|---|---|
| Version support | Matching image, CRD, and branch docs | Knowing only chart version or client version |
| Feature enablement | Config source, restarted Pod, and ordering test | Looking only at a ConfigMap in Git |
| Stage coverage | Every Application falls into its intended group | Missing labels, unexpectedly empty groups, orphaned apps |
| Concurrency limits | Operation and workload timelines in `prod` | Calculating Application percentages only on paper |
| Failure gating | `dev` fails readiness while QA/prod hold prior release | Broken workload still reports `Healthy` |
| QA gate | Diff, sync actor, timestamp, outcome | CI token can sync `prod` directly without controls |
| Recovery | Desired state corrected in owning source | Patching live hoping it won't be overwritten |
| Upgrades | Identical tests repeated on target version | Retaining old timeout assumptions from earlier versions |

A small set of Applications with sharp health checks and controlled sync paths can adopt RollingSync early in a narrow scope. If you require complex approvals, automated metric analysis, intricate dependencies, or data transactions, design matching mechanisms alongside it and verify how they interact.

Lab results should preserve four milestones: `dev` moves to the new revision, QA waits, QA completes after manual sync, and `prod` reaches desired state and health sequentially. Add one `dev` failure-and-recovery pass to prove step gating works. Once that evidence repeats reliably on your installed version, Progressive Syncs becomes an operable and explainable delivery choice.
