# GitOps, Desired State, and Reconciling Out-of-Band Changes

> **Chapter:** Manifest Management
>
> **Context:** Kubernetes maintains workload desired state through the API server and controllers. GitOps adds a control loop at the deployment-configuration level: an approved configuration revision in Git serves as the reference compared against live cluster state to detect and handle changes made outside standard workflows.

## 1. The Problem: Manifests in Git and the Cluster No Longer Match

Suppose a team manages the `checkout-api` application via Git:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: app
          image: registry.example.invalid/checkout-api:1.8.3
          ports:
            - containerPort: 8080
~~~

During an incident response, an operator runs:

~~~bash
kubectl -n orders scale deployment checkout-api --replicas=6
~~~

The cluster now runs 6 replicas, yet Git still declares 3. That is an **out-of-band change** if the team agreed Git owns the `spec.replicas` field.

Key questions:

1. Will the GitOps loop detect this difference?
2. Will the system automatically reset replicas to 3, only alert, or wait for approval?
3. If HPA also controls replicas, which one represents the true desired state?
4. Can an operator preserve an emergency change without GitOps overwriting it?
5. How do you confirm state has converged and the application remains healthy?

Answers depend on **GitOps tool configuration, field ownership scope, active controllers managing the resource, and change procedures**. GitOps is not a switch that blindly forces every field in YAML back at all times.

### Learning Objectives

After this lesson, you will be able to:

- Explain GitOps, source of truth, desired state, and reconciliation loops.
- Distinguish Kubernetes controllers reconciling Pods/Deployments from GitOps controllers reconciling manifests.
- Recognize drift caused by `kubectl edit`, `patch`, `scale`, Helm, operators, HPA, or webhooks.
- Distinguish **diff, sync, self-heal, prune, suspend**, and rollback.
- Understand server-side apply, `managedFields`, and field ownership when multiple controllers touch a resource.
- Use read-only commands and safe labs to detect and resolve out-of-band changes.
- Design emergency change procedures, auditing, RBAC separation, and data protection.

## 2. What GitOps Is and Is Not

**GitOps** is an operational practice where desired system state is described declaratively, versioned, reviewed, and validated; an automated agent continuously compares the declarative source against the target system and reconciles the system toward the accepted state.

With Kubernetes, the declarative source is usually a Git repository containing YAML manifests, Kustomize overlays, Helm charts/values, or version-locked artifact references.

A common workflow:

~~~mermaid
flowchart LR
    DEV["Developer / Platform team"] --> PR["Pull request<br/>review + CI checks"]
    PR --> G["Git repository<br/>desired manifests"]
    G --> R["GitOps controller<br/>fetch + render + diff"]
    R --> A["Kubernetes API"]
    A --> K["Controllers / scheduler / kubelet"]
    K --> W["Pods, Services,<br/>traffic, storage"]
    A --> O["Observed cluster state"]
    O --> R
    R --> S["Sync / health / drift status"]
    S --> DEV
~~~

Difference from one-shot deployment scripts:

| Deployment Method | Source of Changes | Continuous Reconciliation? | When Someone Edits Out-of-Band |
|---|---|---|---|
| Manual `kubectl apply` | Manifests supplied per run | Not automatic for single-run commands | Manual edit persists until the next apply |
| Push-based CI/CD pipeline | CI actively calls API/Helm against cluster | Workflow-dependent, not continuous by default | May go undetected until the next deploy |
| GitOps controller | Versioned declarative source watched by controller | Yes, by schedule/events and configuration | Detects drift; self-heals or alerts per mode |
| Built-in HPA/Deployment controllers | API resources and corresponding controllers | Yes, at the specific workload layer | Controller governs the fields and state it owns |

**GitOps is not a backup of application data.** Git stores PVC definitions, not bytes inside volumes. Nor does it replace RBAC, security policies, readiness checks, database backups, or disaster recovery plans.

### 2.1. Source of Truth and Desired State

- **Desired state:** configuration an authoritative source expects the system to have, such as image digests, resource limits, replicas, or NetworkPolicy rules.
- **Live state / observed state:** actual resource state in the API server and running runtime conditions.
- **Source of truth:** the agreed authority deciding managed values. In GitOps, typically a commit/branch/tag or artifact referenced by Git.
- **Reconciliation:** reading desired and live state, computing differences, and applying changes if policy permits.
- **Drift:** meaningful divergence within a controller's managed scope—not merely any two YAML texts with formatting differences.

Kubernetes has layered desired states. The Deployment controller wants Pod count to match `Deployment.spec.replicas`; the GitOps controller may want `Deployment.spec.replicas` to match Git. If HPA also manages `replicas`, field ownership must be explicitly defined to prevent tug-of-war.

### 2.2. A Git Commit Does Not Automatically Mean Deployment Finished

A commit traverses multiple stages:

~~~text
Commit merged
    → Source artifact fetched
    → Manifests rendered
    → Diff and policies checked
    → Applied/synced via Kubernetes API
    → Built-in controllers execute rollout
    → Pods Ready / Endpoints serving
    → Application SLIs stay within thresholds
~~~

Each step can fail independently. Separate:

1. **Source synced:** whether the controller read the target revision.
2. **Manifest applied:** whether the Kubernetes API accepted desired objects.
3. **Workload healthy:** whether controllers, Pods, storage, and networking actually serve traffic.
4. **Business successful:** whether real user requests and transactions succeed.

A tool reporting "Synced" is never complete proof that users are unaffected.

## 3. GitOps Reconcile Loop vs. Kubernetes Reconcile Loop

Two nested control loops:

~~~mermaid
flowchart TD
    G["Approved Git revision"] --> R["GitOps reconcile"]
    R --> O{"Does live manifest match<br/>within managed scope?"}
    O -- "Differs and auto-fix allowed" --> A["Apply/Patch Kubernetes objects"]
    O -- "Matches" --> H["Report Synced / monitor health"]
    O -- "Differs, policy prohibits auto-fix" --> N["Report Drift / OutOfSync<br/>await intervention"]
    A --> D["Deployment/StatefulSet/etc.<br/>built-in reconcile"]
    D --> P["Pods, endpoints, volumes<br/>created and serving"]
    P --> R
    H --> R
~~~

Example:

- Git specifies `replicas: 3`.
- GitOps controller applies the Deployment.
- Deployment controller creates a ReplicaSet and Pods.
- Scheduler picks nodes; kubelet runs containers.
- If Pods are not Ready because a Secret is missing, **manifests may be Synced**, yet the application is unhealthy.

GitOps typically does not spawn containers directly; it creates/updates Kubernetes resources for appropriate controllers to realize.

### 3.1. Reconciliation Is Not a One-Time Action

A GitOps controller may reconcile when:

- A new commit/revision arrives.
- A periodic sync interval elapses.
- Live cluster state changes are detected.
- An operator triggers sync/reconcile via supported workflows.
- A managed resource is deleted or modified out-of-band.

Triggers and self-healing behavior depend on the tool, version, and policies. Do not assume that installing Argo CD or Flux means every manual edit is immediately reverted.

### 3.2. Convergence Timing Depends on Multiple Layers

Suppose a GitOps controller polls every 5 minutes. An out-of-band edit may persist until the controller observes it, or be caught sooner via watches/events. After apply, the Deployment still needs time for rollout, image pulls, startup/readiness probes, and EndpointSlice updates.

**Eventual consistency** means effects may not appear instantaneously, yet must reach a verifiable convergence point. Avoid writing tests expecting all Pods Ready the millisecond GitOps reports apply succeeded.

## 4. Which Drift Needs Fixing and Which Drift Is Normal?

### 4.1. Never Compare Two YAMLs Verbatim

Live resources contain fields populated by the API server or controllers:

~~~yaml
metadata:
  uid: 12345678-1234-1234-1234-123456789abc
  resourceVersion: "48152"
  generation: 7
  creationTimestamp: "2026-11-29T00:00:00Z"
status:
  readyReplicas: 3
~~~

Fields such as `uid`, `resourceVersion`, `managedFields`, `status`, and server defaults are absent from Git manifests. That **does not** mean drift requiring repair.

GitOps must compare semantically across meaningful managed fields while respecting mutations owned by authorized controllers.

### 4.2. Classifying Sources of Divergence

| Source of Change | Example | Should It Be Forced Back to Git? |
|---|---|---|
| Out-of-band manual edit | `kubectl edit deployment` changes image | Usually yes, after evaluating emergency fixes |
| System controller | Deployment updates `status.availableReplicas` | No; that is observed status |
| API server defaulting | Adds default fields to object | Usually not treated as actionable drift |
| Mutating admission webhook | Injects sidecar, annotations, or defaults | Depends on ownership and normalization rules |
| HPA | Updates workload `scale.spec.replicas` | Assign field ownership; do not force fixed replicas if HPA is primary |
| Operator | Reconciles child resources from a custom resource | Never let GitOps and an Operator manage conflicting fields |
| External controller | Updates annotations, finalizers, endpoints | Verify contract; many fields are dynamic and valid |
| Changing Kustomize/Helm renders | Unpinned templates/values or unstable ordering | Ensure deterministic rendering and semantic diffing |
| Out-of-band deletion | User deletes a Git-managed ConfigMap | Usually restore unless intentionally retired |
| Extra leftover resource | Service removed from Git still exists in cluster | Check prune policy, ownership, and data loss risk |

### 4.3. Example: HPA and Replicas

A Deployment autoscaled by HPA:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: checkout-api
  namespace: orders
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: checkout-api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
~~~

If Git also hardcodes `Deployment.spec.replicas: 3` and the GitOps controller continuously forces 3, HPA may repeatedly scale back up to 6 under load. Two controllers fighting over `replicas` cause churn, excessive API writes, and unstable scaling.

The standard design is **not forcing `replicas` via GitOps while HPA owns scaling**—for instance, omitting `spec.replicas` from managed manifests when appropriate or configuring tool-specific diff-ignore/field-ownership rules. However, inspect apply behavior, server defaulting, and initial creation carefully: test thoroughly in non-production before changing how replicas are managed.

The goal is not "ignore all differences," but **assigning the right source of truth to each field**.

## 5. Drift Handling Modes: Detect, Sync, Self-Heal, Prune

A GitOps system can operate in several modes:

| Concept | Meaning | Risks to Weigh |
|---|---|---|
| **Detect/diff** | Compares desired and live state; reports differences | If alert-only, drift persists until resolved |
| **Manual sync** | Authorized person approves applying desired state | Lengthens drift window but increases human control |
| **Auto sync** | Automatically syncs on revision or policy triggers | Can deploy bad configs quickly if Git review is weak |
| **Self-heal** | Automatically reverts live state diverging from desired state | Can overwrite emergency hotfixes or fields owned by other controllers |
| **Prune** | Deletes managed objects absent from desired resources | Can destroy critical resources or trigger data loss |
| **Suspend/disable reconciliation** | Temporarily pauses reconciliation for a scope | Drift can accumulate; requires expiry, justification, and safe resume |
| **Rollback/revert** | Restores prior desired-state revision in authoritative source | Does not automatically roll back app data or DB schemas |

These terms are general concepts. **Exact configuration, defaults, and behavior differ between Argo CD, Flux, and other tools.** For example, auto-syncing on new commits does not automatically mean self-healing live drift when no commit occurred.

### 5.1. Prune Has Real Consequences

Suppose the Git manifest for Service `checkout-api` is deleted from the watched folder. If pruning is enabled, reconciliation can delete the live Service from the cluster. If a PVC, Namespace, CRD, or Custom Resource is pruned, the blast radius is much larger.

Before enabling prune:

1. Know exactly which resources the controller owns.
2. Understand PV/PVC lifecycles, application data, and storage reclaim policies.
3. Separate resources safe for automatic deletion from those requiring explicit approval.
4. Maintain backups/restore procedures against accidental deletion.
5. Account for finalizers, admission webhooks, and dependency order.

**Disabling prune does not make deleted manifests clean up themselves.** When a resource leaves Git yet remains live, it may be intentionally retained per policy or become an orphaned resource requiring separate governance.

### 5.2. Self-Heal and Emergency Changes

Suppose an engineer patches an image directly in the cluster during an outage:

~~~bash
kubectl -n orders set image deployment/checkout-api \
  app=registry.example.invalid/checkout-api:1.8.4
~~~

If Git still pins `1.8.3` and self-heal is active on that field, the controller may revert the image back to `1.8.3`. This overwrite loop worsens the incident.

The right procedure is **recording the emergency fix into an approved desired state**, or temporarily suspending reconciliation using the tool's safe mechanism with a deadline, narrow scope, and restore checklist. Never disable GitOps across the entire cluster just to patch one Deployment when narrower controls exist.

## 6. Illustration with Argo CD

**Argo CD** is a widely used GitOps tool. It defines the `Application` custom resource to specify manifest sources, deployment destinations, and sync policies. Details below assume Argo CD, its management namespace, and compatible API versions are already installed; do not apply this manifest to clusters lacking Argo CD CRDs.

Simple Application example:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: checkout-api
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.org/platform/k8s-config.git
    targetRevision: main
    path: apps/checkout/overlays/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: orders
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
~~~

Meaning:

- `repoURL` and `path` point to desired manifests. The address above is an **example**, not a real repository.
- `targetRevision: main` tracks a branch; environments requiring strict reproducibility should govern commits/release tags, PRs, and pinned chart/image sources.
- `destination` targets the cluster and namespace.
- `automated.selfHeal: true` enables automatic re-sync when live resources diverge from desired state per Argo CD settings.
- `automated.prune: false` prevents automated pruning in this example, though **it does not block** deletion through other operational paths.

Never treat `project: default` as a production security template. Argo CD `AppProject`s should restrict source repositories, destinations, allowed resource kinds, and user roles under least privilege.

### 6.1. Argo CD Sync Status and Health Status

Argo CD displays statuses such as:

- **Synced / OutOfSync:** difference between rendered desired manifests and live resources per diff rules.
- **Healthy / Progressing / Degraded / Missing...:** resource health assessment.
- **Sync operation status:** whether a sync is running, succeeded, or failed.

An Application can be **Synced yet Degraded**: manifests applied cleanly, while Pods are in `CrashLoopBackOff` or failing readiness. Conversely, an Application may be OutOfSync due to a minor live change while workloads serve requests normally.

Inspect Applications if the cluster runs Argo CD:

~~~bash
kubectl -n argocd get applications.argoproj.io
kubectl -n argocd get application checkout-api -o yaml
kubectl -n orders get deployments,pods,services
~~~

Your account needs read permissions for the corresponding resources. Having an `Application` CR does not prove the Argo CD controller is healthy; check reconciliation and application status directly.

### 6.2. Ignore Differences: A Tool, Not a Way to Hide Bugs

Argo CD supports ignoring differences by field, JSON pointer, JQ, or field manager depending on version. This is useful for dynamic fields owned by HPA, mutating webhooks, or external controllers.

However:

- Ignoring all of `spec` or `metadata.annotations` can mask real bugs or security drift.
- Distinguish diff customization from how sync actually applies ignored fields; depending on tool/options, hiding diff alone does not always stop sync from overwriting fields.
- Document who owns each ignored field and retest when upgrading controllers.
- When investigating suspected drift, inspect source, live objects, and ignore rules together.

## 7. Illustration with Flux

**Flux** typically tracks Git sources via `GitRepository` and applies manifests via `Kustomization`. Both belong to Flux API groups; the example below is **illustrative only** and requires compatible Flux CRDs/controllers.

~~~yaml
apiVersion: source.toolkit.fluxcd.io/v1
kind: GitRepository
metadata:
  name: platform-config
  namespace: flux-system
spec:
  interval: 1m
  url: https://git.example.org/platform/k8s-config.git
  ref:
    branch: main
---
apiVersion: kustomize.toolkit.fluxcd.io/v1
kind: Kustomization
metadata:
  name: checkout-staging
  namespace: flux-system
spec:
  interval: 5m
  path: ./apps/checkout/overlays/staging
  prune: false
  sourceRef:
    kind: GitRepository
    name: platform-config
  targetNamespace: orders
~~~

Notable points:

- The source controller fetches artifacts from `GitRepository` and tracks revisions.
- The kustomize controller builds and applies resources toward desired state using appropriate field management.
- `spec.interval` sets the baseline reconciliation loop; manual triggers or webhook events may also apply.
- `prune: false` prevents the Kustomization from deleting resources absent from the desired set.
- Kustomizations can also be suspended per approved workflow during maintenance or incidents.

A Flux Kustomization detects and repairs drift on live resources within fields Flux owns, yet **exact outcomes depend on server-side apply ownership, policy variants, and other controllers**—do not assume Flux blindly forces every field in all scenarios.

Read-only inspection if Flux is installed:

~~~bash
kubectl -n flux-system get gitrepositories.source.toolkit.fluxcd.io
kubectl -n flux-system get kustomizations.kustomize.toolkit.fluxcd.io
kubectl -n flux-system describe kustomization checkout-staging
~~~

Namespace names, API versions, and resources may vary by installation. Do not modify organizational resources when simply learning how to observe them.

### 7.1. Argo CD and Flux Are Not Identical

| Comparison Point | Argo CD | Flux |
|---|---|---|
| Management API | `Application` and related CRs | `GitRepository`, `Kustomization`, `HelmRelease`, and source CRs |
| Reconciliation | Controller compares source/render/live; sync has explicit policies | Source/kustomize/helm controllers reconcile per artifacts, intervals, and policies |
| Drift repair | Controlled by sync/self-heal settings and ignoreDifferences | Driven by reconciliation intervals and server-side apply ownership |
| Removing omitted resources | Prune per sync policy and resource annotations | Prune per Kustomization/Helm lifecycle and policy |
| Observability | Sync status, health, operation events | Ready conditions, revisions, reconciliation status, and Events |
| Pausing | Via Argo CD mechanisms and governance policy | Via `suspend` on supported reconciler objects |

Never see a similarly named flag in both tools and assume identical semantics. Understand the **actual reconciliation path and installed version** of your controller.

## 8. Reading Field Ownership with Server-Side Apply

Kubernetes lets multiple clients/controllers manage fields on the same object. **Server-Side Apply (SSA)** uses `managedFields` to record each field manager and the specific fields it owns under apply semantics.

Example:

- GitOps manager applies `spec.template.spec.containers[].image`.
- HPA updates `spec.replicas` via the scale subresource.
- Deployment controller updates `status`.
- An admission webhook adds fields when the request is accepted.

When two managers conflict over the same field, an SSA request can return `409 Conflict` unless the caller resolves it per apply rules, such as agreeing on ownership or controlled force-conflicts.

### 8.1. Inspecting `managedFields`

~~~bash
kubectl -n orders get deployment checkout-api \
  -o yaml --show-managed-fields
~~~

Reading `metadata.managedFields[]`:

- `manager` identifies the declared client/manager name.
- `operation` is typically `Apply` or `Update`.
- `apiVersion`, `fieldsType`, and `fieldsV1` specify the subset of fields owned.
- `subresource` indicates operations targeting subresources such as `status` or `scale`.

**`managedFields` is not a complete audit log.** It does not record full change history, business rationale, or approvers; `Update` calls can also overwrite ownership per API rules. To identify who performed an out-of-band change, inspect API audit logs, Git history, and tool logs where available.

### 8.2. Field Managers and Forcing Ownership

Illustrative SSA command syntax:

~~~bash
kubectl apply --server-side \
  --field-manager=platform-gitops \
  -f desired-deployment.yaml
~~~

`--field-manager` names the manager for that `kubectl` invocation; **it does not turn `kubectl` into a live GitOps controller**. If another manager owns a conflicting field, apply can report a conflict.

Never use `--force-conflicts` mechanically to evict HPA, an operator, or another team from field ownership. Clarify who legitimately owns the field, update manifests/policies, and coordinate changes through approved sources.

### 8.3. Client-Side Apply and the `last-applied` Annotation

Traditional client-side `kubectl apply` relies on the `kubectl.kubernetes.io/last-applied-configuration` annotation to compute a three-way merge. SSA uses server-side `managedFields`.

Mixing both modes when multiple tools manage a resource causes issues:

- Client-side apply relies on an outdated `last-applied` annotation from an earlier manager.
- SSA raises conflicts exposing unclear ownership.
- Helm, GitOps, and operators use differing update mechanisms—not all use SSA.
- Migrating a resource between tools may require an **adoption/migration** plan to avoid silently dropping fields or fighting over ownership.

Always inspect live objects, annotations, `managedFields`, and the apply mode of **the actual tool in use**, not just source YAML files.

## 9. CLI Workflow for Detecting Drift

You do not need a running GitOps controller to practice checking differences between source manifests and live objects. In real GitOps, however, the controller also renders Helm/Kustomize and applies custom ignore/ownership rules.

### 9.1. Defining Scope

Suppose Git manages ConfigMap `app-settings` in namespace `lab-gitops`. Desired config:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: lab-gitops
data:
  APP_MODE: stable
  LOG_LEVEL: info
~~~

Inspect the live object:

~~~bash
kubectl -n lab-gitops get configmap app-settings -o yaml
~~~

If live `APP_MODE: debug` differs from Git's `APP_MODE: stable`, that is meaningful drift **provided** Git owns that key.

### 9.2. `kubectl diff`

When you have an authorized manifest matching the cluster:

~~~bash
kubectl diff -f app-settings.yaml
~~~

`kubectl diff` previews changes between the manifest applied under client/server semantics and live state. Typical `kubectl diff` exit codes:

- `0`: no differences.
- `1`: differences detected.
- `>1`: error (RBAC, schema, or unreachable API).

**Exit code 1 can be the expected outcome of a drift check, not a system failure.** In pipelines, handle diff exit codes separately from errors so real problems are not masked.

Points to check when reading a diff:

- Do resource and namespace match the manifest?
- Is the diff in `spec`/`data` values or merely runtime/default fields?
- Does an admission webhook or external controller own the differing field?
- Are you diffing raw manifests, Kustomize output, or Helm renders?
- Does the file contain Secrets? Never print sensitive diffs to CI logs.

### 9.3. Read-Only Verification Before Fixing

~~~bash
kubectl -n lab-gitops get configmap app-settings \
  -o jsonpath='{.data.APP_MODE}{"\n"}'
kubectl -n lab-gitops get configmap app-settings \
  -o yaml --show-managed-fields
kubectl -n lab-gitops describe configmap app-settings
~~~

`kubectl describe` rarely reveals who modified a value. To identify the actor, consult API server audit logs or controller/GitOps logs where available.

## 10. Runbook When Out-of-Band Changes Are Detected in Production

Suppose GitOps flags Deployment `payment-api` as OutOfSync right after an incident. Do not hit Sync or run `kubectl apply` immediately; first determine what changed and whether anything currently relies on it.

### Step 1 — Identify Desired Revision and Live Object

Collect:

- Source repository, path, target revision/commit, and when the controller last fetched the artifact.
- Rendered manifests from Helm/Kustomize, not just raw templates.
- Live object, namespace, `resourceVersion`, `generation`, labels, and `managedFields`.
- GitOps sync/health status and recent reconciliation events.
- PR/release history, emergency interventions, and other controllers capable of writing fields.

Read-only app inspection commands:

~~~bash
kubectl -n orders get deployment payment-api -o yaml
kubectl -n orders describe deployment payment-api
kubectl -n orders get pods -l app=payment-api -o wide
kubectl -n orders get events --sort-by=.lastTimestamp
~~~

Inspecting live YAML alone without the corresponding rendered desired revision cannot tell you what is actually drifting under policy.

### Step 2 — Classify the Drift

Ask:

1. Did critical fields change, such as `spec.image`, `env`, `resources`, selectors, or permissions?
2. Is it `status`, a defaulted field, a hook, or an annotation updated by a legitimate controller?
3. Do HPA, VPA, an operator, or a sidecar injector own that field?
4. Did the live edit come from an intentional emergency hotfix not yet in Git, or an unauthorized change?
5. Does the resource involve PVCs, PVs, Namespaces, CRDs, or stateful data at risk from pruning?
6. Is GitOps currently self-healing or waiting for manual sync? Will syncing overwrite an active hotfix?

A harmless annotation added by a system controller must never be treated the same as an unauthorized production image edit.

### Step 3 — Assess Impact and Choose Remediation

| Scenario | Remediation |
|---|---|
| Unauthorized live change; Git is correct desired state | Approve sync/reconcile back to Git; verify rollout and SLIs |
| Valid hotfix not yet recorded in Git | Submit hotfix via approved PR/commit/revision; verify controller picks up new revision |
| Another controller owns the field | Align ownership/ignore rules and manifests; never force-claim the field |
| Git desired state itself has a bug | Fix/revert Git source before resuming reconciliation; avoid self-healing into a broken config |
| Resource deleted out-of-band | Evaluate restoring from Git and dependencies (Secrets/PVCs/CRDs) |
| Extra resource slated for prune | Check ownership, data retention, backups, and blast radius before pruning |
| Root cause unclear | Pause risky automated mutations at the narrowest allowed scope and gather evidence |

### Step 4 — Restore Source of Truth

For a hotfix that should be kept:

~~~text
Investigate and confirm hotfix
    → Record patch in manifest/values/overlay
    → PR + review + validation
    → Merge into branch/revision watched by controller
    → Controller fetches and reconciles
    → Compare live vs desired
    → Confirm rollout, health, and SLIs
~~~

If GitOps repeatedly overwrites a hotfix before the PR merges, temporarily disable self-heal or suspend reconciliation **only on that specific Application/Kustomization** per runbook and authorization. Log start time, approver, and resume conditions so you do not forget to re-enable it and leave permanent drift.

### Step 5 — Confirm Harmful Drift Is Resolved

After reconciliation:

- Observed revision matches desired revision.
- Diffs on GitOps-owned fields are gone or explicitly explained.
- Deployments/StatefulSets are Available/Ready; Pods are not in `CrashLoopBackOff`/`ImagePullBackOff`.
- Services/EndpointSlices, DNS, storage, NetworkPolicies, and admission behave normally.
- Application error rates and latency remain within SLO; critical transactions succeed.
- No controllers are fighting over the same field in an endless reconcile loop.
- Audit/incident records capture root cause, impact, and follow-up actions to prevent recurrence.

Never use "OutOfSync → Synced" as the sole criterion for closing an incident.

## 11. GitOps Across Layered Environments: Base, Overlays, and Promotion

A repository can be organized like this:

~~~text
k8s-config/
  apps/
    checkout/
      base/
        deployment.yaml
        service.yaml
        kustomization.yaml
      overlays/
        dev/
          kustomization.yaml
          replicas-patch.yaml
        staging/
          kustomization.yaml
          image-patch.yaml
        prod/
          kustomization.yaml
          resource-patch.yaml
  clusters/
    dev/
      apps.yaml
    prod/
      apps.yaml
~~~

Purpose:

- **Base** defines shared workload configuration.
- **Overlays** specify environment variations such as image digests, replicas, resource limits, or hostnames.
- **Cluster entrypoints** declare which artifacts/environments are reconciled onto each cluster.

This is an illustrative layout; Kustomize supports many layouts. Not every cluster must live in a single repository or branch.

### 11.1. Renders Must Be Reproducible

The same commit and build context must emit stable output. If templates read current timestamps, generate random strings, leave chart versions unpinned, or reference mutable tags like `latest`, each render cycle can produce phantom diffs without any PR.

Helpful practices:

- Pin images by digest or strictly controlled immutable versions.
- Pin Helm chart versions and manage environment values explicitly.
- Do not template Secrets with random data on every sync loop without a proper lifecycle design.
- Run CI validation for rendering, schemas, and policies prior to merge.
- Archive build outputs and release revisions for auditing and rollbacks.

### 11.2. Promotion: From Staging to Production

A safe promotion flow:

1. Build and test the image in CI.
2. Freeze the version/image digest.
3. Merge desired manifests for dev/staging via PR.
4. Observe rollout, health, and SLIs.
5. Open a promotion PR updating the version reference in prod.
6. Reviewers inspect diffs and prune/CRD/schema risks.
7. Merge prod within policy/change windows and let the controller reconcile.
8. Verify production independently of the "Synced" status.

GitOps governs **how changes are applied**, not whether the new application code is bug-free. Rollout strategies, readiness, graceful shutdown, and data rollback readiness remain essential.

## 12. Secrets, Access Control, and Supply-Chain Safety

### 12.1. Never Commit Plaintext Secrets

YAML `Secret` files store `data` in base64; base64 is not encryption. Committing real Secrets to Git exposes them to anyone with repository or commit-history access.

Common approaches:

- External Secrets Operator syncing Secrets from a secret manager.
- SOPS or Git-encrypted secrets with controlled key management and decryption permissions.
- Cloud secret managers/KMS paired with workload identity.
- Sealed Secrets or equivalent mechanisms with key backup and rotation plans.

Choose based on threat model and operations. **Never assume a GitOps controller needs read access to plaintext Secrets across every namespace**, and keep Secret contents out of diffs, logs, and PR previews.

### 12.2. Separating Commit Permissions from Apply Permissions

Roles typically differ:

| Role | Typical Permissions | Risk if Overly Broad |
|---|---|---|
| Developer | Opens PRs updating service config | Can alter policies or request elevated Pod privileges if unreviewed |
| Reviewer / approver | Approves merges into deployment branches | Review mistakes impact production |
| CI | Builds/tests/renders/scans artifacts | Compromised CI credentials can tamper with sources |
| GitOps controller | Reads desired source and applies scoped resources | Compromised token/controller can alter many workloads |
| Cluster admin | Manages CRDs, RBAC, control plane, emergency ops | Huge blast radius |
| Incident responder | Audited break-glass actions | Unrecorded hotfixes get overwritten or forgotten |

Combine branch protection, signed commits/artifacts where appropriate, policy-as-code, RBAC, network policies, and admission controls. Git reviews add strong governance, yet **do not replace Kubernetes RBAC**.

### 12.3. Auditing Out-of-Band Changes

Evidence sources to inspect:

- Git commit, PR, and review history.
- GitOps events, sync history, and controller logs.
- Kubernetes API audit logs identifying user/service account, verb, resource, and timestamp.
- `managedFields` to see current field managers, without treating it as full history.
- Cloud provider audit logs when out-of-cluster infrastructure changes.

If API auditing was not enabled beforehand, you may lack sufficient data to identify who made a change. Never guess an actor based solely on `manager: kubectl`.

## 13. Resource Types Requiring Extra Care on Prune/Rollback

| Resource | What to Check Before Deleting / Rolling Back |
|---|---|
| Namespace | Deleting a Namespace cascade-deletes all namespaced resources inside it |
| CRD | Deleting a CRD deletes every custom resource of that kind across the cluster |
| Operator Custom Resource | Finalizers, external resources, and live data managed by the Operator |
| PVC / PV | Reclaim policy, snapshots/backups, dynamic provisioning, DB data |
| StatefulSet | Pod identities, ordered rollouts, volumes, readiness, replication/quorum |
| Secret | Whether keys/credentials live outside Git, rotation, and decryptability |
| RBAC | Could removing a Role lock out controllers or responders? |
| NetworkPolicy | Could changes block DNS, API access, storage, or ingress? |
| Ingress / Gateway | Could edits drop public routes or TLS? |
| LoadBalancer Service | Could deletion release external IPs, DNS mappings, or cloud LBs? |
| Jobs and hooks | Do they cause non-idempotent business side effects or data writes? |

**Manifest rollback does not roll back database schemas or data.** If app v2 migrated tables to schema v2, reverting the image to v1 can break v1 compatibility. Use backward-compatible migrations and dedicated data recovery plans.

## 14. Practice Lab: Simulating GitOps and Out-of-Band Changes

**Goal:** observe desired state, manual edits, diffs, and re-application on a harmless resource. This lab uses a `ConfigMap` in a dedicated namespace, does not require running Argo CD/Flux, and never touches production Pods or Secrets.

**Limitation:** this is a **manual reconciliation simulation** using `kubectl apply`, not proof of how a specific GitOps controller self-heals.

### 14.1. Prepare the Manifest in a Practice Directory

Create `lab-gitops.yaml`:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: lab-gitops
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: lab-gitops
data:
  APP_MODE: stable
  LOG_LEVEL: info
~~~

Never put real Secrets into the lab. If namespace `lab-gitops` already exists and holds resources owned by another team, **do not use it**; pick a dedicated lab namespace you are authorized to create.

### 14.2. Apply Desired State Initially

~~~bash
kubectl apply -f lab-gitops.yaml
kubectl -n lab-gitops get configmap app-settings -o yaml
kubectl -n lab-gitops get configmap app-settings \
  -o jsonpath='{.data.APP_MODE}{"\n"}'
~~~

Expected: `APP_MODE=stable`. In a real GitOps setup, an equivalent manifest lives in a managed Git commit applied by a controller.

### 14.3. Introduce an Out-of-Band Change in the Lab Only

~~~bash
kubectl -n lab-gitops patch configmap app-settings \
  --type=merge \
  -p '{"data":{"APP_MODE":"debug"}}'
kubectl -n lab-gitops get configmap app-settings \
  -o jsonpath='{.data.APP_MODE}{"\n"}'
~~~

Expected: live state becomes `debug` while `lab-gitops.yaml` still declares `stable`.

**Shell note:** quoting `-p '{"data":{"APP_MODE":"debug"}}'` follows common Unix shell rules; in PowerShell/Windows, escape JSON per shell rules or pass a patch file via `--patch-file` on compatible `kubectl` versions. The goal is changing the ConfigMap value, not testing cross-shell quoting syntax.

### 14.4. Observe the Drift

~~~bash
kubectl diff -f lab-gitops.yaml
kubectl -n lab-gitops get configmap app-settings -o yaml
~~~

Inspect the diff on `APP_MODE` and ignore default metadata differences outside desired state. With `kubectl diff`, exit code `1` indicates differences exist and is expected here.

Distinguish API/RBAC/render errors from real drift. Never apply an unverified manifest into a cluster containing identically named resources outside the lab.

### 14.5. Simulate Reconciling Back to Desired State

~~~bash
kubectl apply -f lab-gitops.yaml
kubectl -n lab-gitops get configmap app-settings \
  -o jsonpath='{.data.APP_MODE}{"\n"}'
kubectl diff -f lab-gitops.yaml
~~~

Expected: after apply, the value returns to `stable`; diff shows no meaningful remaining changes within declared scope.

This illustrates the core GitOps reconcile cycle: desired source stayed unchanged, live state drifted out-of-band, and the controller (simulated here by running `kubectl apply`) restored desired configuration.

**Limitation to remember:** on complex resources, an out-of-band edit can involve different field owners, admission webhooks, or apply conflicts; re-applying will not blindly overwrite every field. Inspect live state and specific apply messages.

### 14.6. Simulate an Intentional Change via the Source Manifest

Now edit **`lab-gitops.yaml`** (equivalent to opening and merging a PR):

~~~yaml
data:
  APP_MODE: stable
  LOG_LEVEL: debug
~~~

Re-apply:

~~~bash
kubectl apply -f lab-gitops.yaml
kubectl -n lab-gitops get configmap app-settings -o yaml
kubectl diff -f lab-gitops.yaml
~~~

This time live state changes **according to the desired source**, not drift. Compare with Step 14.3: both actions mutated the ConfigMap, yet only one updated the versioned, reviewed desired state.

In this simple lab, the local file is not committed to Git. To practice full GitOps, commit to a test repository watched by an authorized Argo CD/Flux sandbox; never test against production deployment repos.

### 14.7. Cleanup

Once confirmed the namespace was created strictly for the lab and holds no other resources:

~~~bash
kubectl delete namespace lab-gitops
~~~

Never delete namespaces holding real apps or managed by another GitOps controller. If an active GitOps controller manages the lab namespace, it may recreate deleted objects; remove or suspend the desired source per your sandbox workflow first.

### 14.8. Completion Criteria

- Explain the difference between editing a live object and editing a desired manifest.
- Observe `kubectl diff` detecting `APP_MODE` divergence when manifest and live state differ.
- Understand why re-applying the manifest restores `stable`.
- Distinguish a real continuous reconciler from manual simulation.
- Know why field ownership must be checked before self-healing or using `--force-conflicts`.
- Outline the workflow for turning a valid emergency hotfix into a PR/commit and verifying rollout.

## 15. Incident Example: A Valid Hotfix Reverted by the Controller

### 15.1. Hypothetical Timeline

~~~text
14:00  Production Git declares checkout-api image v1.8.3, replicas=3.
14:03  On-call patches live image directly to v1.8.4 to mitigate a critical bug.
14:04  New Pods run v1.8.4; error rate drops.
14:05  GitOps self-heal detects live image differs from Git and reverts to v1.8.3.
14:07  Errors spike again; on-call patches v1.8.4 a second time.
14:08  GitOps re-applies v1.8.3: creating an oscillating rollout loop.
~~~

The root incident is not necessarily a broken GitOps tool. The controller enforced its configured policy: converging live state to Git. The gap was **an uncoordinated hotfix bypassing the source of truth**.

### 15.2. Proper Resolution

1. Stop back-and-forth manual patching once sync mechanics are suspected; inspect Application/Kustomization and ownership policy.
2. If the hotfix must be preserved immediately, suspend self-heal/reconcile narrowly per approved runbook.
3. Open a PR updating the image to `v1.8.4` (or fixing source config) per incident decision.
4. Review, merge, and confirm the controller fetches the new desired revision.
5. Re-enable reconciliation if suspended.
6. Monitor Deployment rollout, Ready Pods, and SLIs to verify oscillation has stopped.
7. Update break-glass procedures: who has permission to intervene, how hotfixes return to Git, and how controller overwrites are surfaced.

Conversely, if Git was right and live was altered without authorization, re-apply Git and audit. Base decisions on root-cause facts rather than blindly prioritizing Git or live state.

## 16. Common GitOps Errors and Diagnostics

| Symptom | Possible Cause | Troubleshooting |
|---|---|---|
| Git merged yet cluster unchanged | Controller watching wrong branch/path, fetch error, suspended, or manual sync required | Check revision, source conditions, controller logs, sync policy |
| Live edit reverted after `kubectl edit` | Self-heal/reconciliation enforces Git-owned field | Commit change to source or suspend safely |
| Application Synced yet Pods not Ready | Image pull, Secret, scheduling, config, or probe failure | Inspect child resources, readiness, Events, and SLIs |
| Perpetual OutOfSync with no meaningful diff | Defaulting, mutating webhook, dynamic fields, non-deterministic render | Analyze diff and ownership; scope narrow ignore rules |
| Flux/Argo sync reports API conflict | SSA ownership conflict, immutable field, admission, or webhook | Read message; fix contract or plan migration—never force blindly |
| HPA and GitOps both edit replicas | Two desired-state authorities on one field | Assign single owner; update manifest/ignore policy |
| Resource removed from Git still exists in cluster | Prune disabled, different owner, or sync pending | Verify deletion policy and data risks |
| Resource deleted unexpectedly after sync | Prune triggered by desired-set shift, wrong path/selector | Halt further syncs, restore per runbook, audit ownership |
| Multiple controllers edit the same annotation | Unclear field ownership | Define field owner, inspect `managedFields` and audit logs |
| Diff exposes Secret contents | Pipeline/logging leaks sensitive payloads | Mask/encrypt data, restrict permissions and workflows |
| Controller cannot read Git | Credentials, network, repo permissions, or TLS | Check source status and access controls |
| Controller fails to apply resource | Kubernetes RBAC, missing CRD, quota, policy, webhook | Check Events, audit logs, controller logs, API responses |
| Git rolled back yet DB still on new version | Schema/data do not roll back automatically | Use backward-compatible migrations and data backups |
| Hotfix merged yet GitOps keeps old image | Wrong revision/path, cache, pinned artifact, different Helm values | Inspect actual rendered manifests and deployed revision |

## 17. Change Control and Emergency Procedures

### 17.1. Standard Change Path

~~~mermaid
flowchart LR
    F["Change request"] --> P["Pull request"]
    P --> V["Validate schema,<br/>policy, render, tests"]
    V --> A["Approval / merge"]
    A --> G["Git revision"]
    G --> R["GitOps sync / reconcile"]
    R --> H["Health, SLIs, audit"]
~~~

Recommended guardrails:

1. Mandatory reviews for production; disallow direct merges without checks into deployment branches.
2. CI validates schemas, policies, rendered manifests, and version compatibility.
3. Pin image digests and chart versions so artifacts are reproducible.
4. Separate environment accounts and limit deployment permissions.
5. Limit blast radius by splitting Applications/Kustomizations across namespaces or clusters.
6. Configure sensible prune policies, sync waves/order, and health checks.
7. Alert on controller errors, reconcile lag, drift, sync frequency, and rollbacks.
8. Maintain RPO/RTO targets with independent backups for PVCs, databases, and secret keys.

### 17.2. Break-Glass Does Not Mean Abandoning GitOps Permanently

During severe outages, authorized responders may intervene directly to restore service. Follow a clear discipline:

- Record reason, actor, timestamp, scope, and outcome.
- Know which controller might revert the manual change.
- If suspending reconciliation, set an expiration time and an owner responsible for re-enabling it.
- Translate the emergency fix into a reviewed PR/commit as soon as safe.
- Reconcile Git against live state and resume normal loops.
- Review SLIs, audit trails, permissions, and any lingering differences post-incident.

This preserves operational agility during emergencies without sacrificing long-term auditability and desired-state integrity.

## 18. Working with Multi-Controller Resources

### 18.1. GitOps and HPA

Ideally, Git manages HPA policies such as `minReplicas`, `maxReplicas`, and metric targets while HPA drives live replica counts. When deciding field ownership, test Deployment rollouts, `kubectl apply`, and initial resource creation together.

Do not assume a narrow `ignoreDifferences` rule handles every replica update across both diffing and applying. Test:

- Initial apply when the Deployment does not yet exist.
- HPA scaling replicas up and down.
- Updating the container image without modifying autoscaling policy.
- Rolling back an image or modifying HPA specifications.
- Controller restarts and resource adoption.

### 18.2. GitOps and Operators

An Operator can consume a CR managed by GitOps:

~~~yaml
apiVersion: database.example.org/v1alpha1
kind: DatabaseCluster
metadata:
  name: orders-db
  namespace: orders
spec:
  instances: 3
  storageSize: 100Gi
~~~

GitOps should manage the **authoritative custom resource**; the Operator manages child StatefulSets, Services, Secrets, or PVCs per its contract. If GitOps manually declares those child resources too, both controllers will collide.

Also check the Operator's deletion behavior: pruning a CR can trigger finalizer cleanup or destroy external cloud resources/data. **Never assume every Operator CR is safe for auto-pruning.**

### 18.3. GitOps and Webhooks

Mutating webhooks can inject sidecars, set `securityContext`, modify annotations, or insert defaults. If GitOps diffing flags those as drift, the Application can appear perpetually OutOfSync.

Do not solve this by ignoring all of `spec.template`. Pinpoint the exact webhook-managed fields, defaulting behavior, and how GitOps/controllers handle those fields on subsequent syncs.

## 19. Scenario-Based Self-Check

**Scenario A — OutOfSync Yet App Is Healthy:** Deployment has `status.availableReplicas=3`, while Git omits `status`. A naive tool shows YAML differences.

**Analysis:** never treat `status` as drift needing repair simply because text differs. Use semantic diffing that ignores controller-managed observed status.

**Scenario B — Replicas Oscillating 3 ↔ 6:** Git sets `replicas: 3`, HPA wants 6, and GitOps periodically resets to 3.

**Analysis:** conflicting ownership of `spec.replicas`. Pick the authoritative owner and update manifests/policies to match autoscaling design.

**Scenario C — Prune Enabled and PVC Vanishes:** Someone deletes a file from Git to "clean up manifests."

**Analysis:** pruning deletes real objects, endangering storage/data. Require inventory, protection policies, backups, and explicit approvals before enabling prune.

**Scenario D — Git Merged Yet Cluster Keeps Old Image:** The Application watches branch `release` while the PR merged into `main`.

**Analysis:** the source of truth watched by the controller did not change. Check target revision, path, render, and sync status.

**Scenario E — Hotfix Automatically Reverted:** Engineer patches a live image, Argo CD has `selfHeal`, and Git still holds the old image.

**Analysis:** update source of truth and coordinate with `selfHeal`; never patch repeatedly in a loop.

**Scenario F — Argo CD Synced Yet Pods Stay Pending:** All manifests applied cleanly, yet the scheduler reports insufficient CPU.

**Analysis:** GitOps sync and runtime health are separate layers. Investigate scheduling/capacity/PDBs instead of looking only at Application status.

**Scenario G — Flux SSA Reports Conflict:** Another manager owns a field the Kustomization tries to apply.

**Analysis:** inspect `managedFields` and ownership contracts; never pass `--force-conflicts` without evaluating impact.

**Scenario H — Git Rolled Back Yet Database Fails:** App v2 ran a schema migration incompatible with v1; image reverted to v1.

**Analysis:** Git rollback does not roll back data or schemas. Maintain backward-compatible migrations, backups/PITR, and tested restores.

**Scenario I — Resource Exists Outside Git:** An Operator creates a Service required by a CR in Git; the Service is absent from Git.

**Analysis:** the Service is a valid Operator-owned child resource—do not blindly commit it to Git and steal ownership.

**Scenario J — Sync Suspended During Incident:** On-call paused reconciliation and forgot to re-enable it afterward.

**Analysis:** drift can linger indefinitely. Runbooks must enforce expiration times, owners, and reconciliation-resume checks.

## 20. Pre-Flight Checklist Before Deploying GitOps or Enabling Self-Heal

### A. Desired State

- [ ] Correct repository, revision, path, and rendering tool verified.
- [ ] Manifests are reproducible; image and chart versions are controlled.
- [ ] PR reviews, CI validation, and approvers are enforced.
- [ ] Secrets are protected; zero plaintext secrets exist in unencrypted Git.
- [ ] Multi-environment/cluster layout and promotion flows defined.

### B. Ownership and Reconciliation

- [ ] Fields owned by GitOps, HPA, Operators, webhooks, and built-in controllers classified.
- [ ] No competing controllers fight over critical fields.
- [ ] Detect-only, manual sync, auto sync, and self-heal modes chosen deliberately.
- [ ] Prune policies protect Namespaces, PVCs, CRDs, CRs, and critical data.
- [ ] Adoption/migration plan exists when transitioning from Helm/kubectl to GitOps.
- [ ] Retry/backoff behavior and Kubernetes API load limits understood.
- [ ] Initial apply, drift, controller restart, and deletion scenarios tested.

### C. Operations

- [ ] Dashboards track source revisions, reconcile errors, sync/health, and drift.
- [ ] API audit logs or out-of-band change tracking enabled appropriately.
- [ ] Runbooks cover hotfixes, suspend/resume, and rollbacks.
- [ ] Health checks/readiness paired with application SLIs define success.
- [ ] Independent backups/restores exist for databases, PVs, Secrets, and external systems.
- [ ] GitOps controller RBAC and branch/repo protections are locked down.
- [ ] Alerts fire if an Application/Kustomization stays suspended too long.

## 21. Principles to Remember

1. **GitOps manages configuration deployment lifecycles via continuous reconciliation.** It layers above Kubernetes controllers rather than replacing them.
2. **Desired state and live state are distinct.** Git is authoritative within agreed boundaries; clusters also maintain dynamic spec and status fields.
3. **Drift must be interpreted through ownership.** Status, defaulting, HPA, Operators, and webhooks produce valid differences.
4. **Detect, sync, self-heal, and prune are independent choices.** Using GitOps does not mean all drift must auto-revert or all unreferenced objects must auto-delete.
5. **Server-Side Apply and `managedFields` expose field contention**, yet never replace Git audits, RBAC, and cross-controller contracts.
6. **Out-of-band hotfixes must return to the source of truth.** Any reconciliation suspension needs a strict expiry and safe resume plan.
7. **Manifest rollback does not restore application data.** Exercise extreme caution with PVCs, CRDs, operators, and database migrations.
8. **Success requires both sync status and service health.** Matching Git means little if Pods, storage, networking, or business logic fail.
9. **Safe operations require verification and blast-radius limits.** Enforce permissions, PR reviews, scoped reconcilers, SLO monitoring, and tested rollbacks/restores.

Final mental model: **Git holds approved desired state → GitOps controller reads, compares, and reconciles → Kubernetes controllers realize workloads → observability confirms live state and user experience**. When out-of-band changes appear, verify ownership and intent before acting, then restore a single clear, consistent, auditable source of truth.
