# Distinguishing Orchestration Pipelines from Desired-State Reconciliation Controllers

> **Chapter:** CI/CD and GitOps  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility assurance, and rollback on Kubernetes or the cloud.

In a modern release workflow, a CI/CD pipeline and a GitOps controller may both participate in deploying an application, yet they perform two different types of work. A pipeline orchestrates a sequence of steps with a start and an end: build, test, scan, sign artifacts, request approval, update configuration, or invoke another system. A GitOps controller runs continuously: it reads desired state from a declarative source, observes actual state in the cluster, compares both sides, and applies changes to converge the system toward the desired state.

The core difference lies in their operating mechanisms. A pipeline typically executes a workflow triggered by events or schedules. A controller maintains a reconciliation loop throughout the workload lifecycle. A pipeline can create a new revision in Git; a GitOps controller detects that revision and syncs it to the cluster. Kubernetes controllers continue managing runtime objects such as Deployments, ReplicaSets, and Pods. Other specialized controllers can manage Canary, Blue-Green, or autoscaling.

Not every organization needs to split these two systems. A pipeline can deploy directly using Helm or `kubectl`; a GitOps platform can automate promotions. What matters is clearly defining who owns desired state, who is permitted to modify live state, where retry/rollback mechanisms live, and how to prevent two controllers from overwriting each other.

After this lesson, learners will be able to:

- Distinguish CI, CD pipelines, GitOps controllers, and Kubernetes workload controllers.
- Explain desired state, live state, and the reconciliation loop.
- Differentiate push-based deployment from pull-based GitOps.
- Design a source of truth and field/resource ownership to avoid controller conflicts.
- Combine artifact-building pipelines with environment-based GitOps promotions.
- Manage drift, sync failures, retries, health checks, and progressive delivery.
- Roll back by modifying desired state in a controlled manner and understand the limits of Git revert.
- Protect Git repositories, cluster credentials, secrets, and audit trails.
- Rehearse CI/CD + GitOps on Kubernetes or the cloud.

## 1. How Do Orchestration Pipelines and State-Maintaining Controllers Differ?

### 1.1. A CI/CD Pipeline Is a Sequential Workflow

A pipeline is typically triggered by a commit, pull request, tag, schedule, or approved action. It executes a predefined sequence of steps, for example:

1. Check out source code.
2. Build binary/container image.
3. Run unit, integration, and contract tests.
4. Scan dependencies, images, and policies.
5. Sign artifacts and generate provenance.
6. Publish artifacts to a registry.
7. Open a pull request updating the image digest in the environment repository.
8. Wait for review/approval.
9. Send notifications or invoke post-deploy verification steps.

A pipeline can maintain workflow state: which step succeeded, which failed, which approval is pending, and which retries ran. When the workflow finishes, the pipeline usually stops. If someone edits a Deployment directly afterward, the pipeline does not necessarily detect or revert it unless another workflow runs.

### 1.2. A Controller Maintains Desired State via a Reconciliation Loop

A controller continuously observes one or more sources of state. For a GitOps controller, the desired-state source is usually a Git repository, Helm chart, or other declarative artifact. The controller compares the desired content with cluster objects and then applies changes.

Conceptual loop:

1. Read the desired revision from the source of truth.
2. Render manifests/charts/Kustomize overlays.
3. Read live state from the Kubernetes API.
4. Compute the diff between desired state and live state according to ownership policy.
5. Apply permitted changes.
6. Monitor health/sync status and wait for child controllers to converge.
7. Repeat upon new commits, live drift, or retry events.

If someone modifies replicas directly via `kubectl scale` while Git still declares the old replica count, the GitOps controller can return replicas to the value in Git. This is drift self-healing behavior, not a pipeline re-running.

### 1.3. Kubernetes Also Has Its Own Controllers

A GitOps controller does not manually create every Pod directly. It typically applies a desired object such as a Deployment. The Deployment controller watches Deployments and ReplicaSets; the ReplicaSet controller maintains the Pod count; the scheduler picks nodes; kubelet runs containers and health probes.

Other controllers may manage HPAs, Ingresses, Certificates, Rollouts, or custom resources. Therefore, a cluster has multiple nested reconciliation loops. It is necessary to understand which object is owned by which controller.

### 1.4. Comparison Table

| Criterion | CI/CD Pipeline | GitOps Controller | Kubernetes Workload Controller |
|---|---|---|---|
| Execution style | Event/schedule/action-driven workflow | Continuous or periodic/event reconciliation | Continuous based on API objects |
| Goal | Complete a build/test/approval/deploy sequence | Keep live state converged with desired state in source | Maintain workload state such as replicas, Pods, and rollouts |
| Input sources | Source, pipeline config, artifacts, approvals | Git/charts/manifests and live cluster | Kubernetes API objects and cluster state |
| Typical actions | Build, test, scan, sign, publish, open PR, call API | Render, diff, apply, detect drift, retry sync | Create ReplicaSets/Pods, replace Pods, maintain replicas |
| When workflow finishes | Usually terminates and stores results | Continues watching desired/live state | Continues running while controller is active |
| Out-of-pipeline drift | Not automatically detected without a separate step | Can detect and reconcile | Reconciles per the spec of the object it manages |
| Access permissions | Runners usually need build/publish rights and possibly deploy rights | Controller needs source read access and cluster apply rights | Controller uses granted Kubernetes API permissions |
| Examples | GitHub Actions, GitLab CI, Jenkins, Azure Pipelines | Argo CD, Flux | Deployment controller, ReplicaSet controller, HPA controller |

Tool names are examples only. A single product may provide both pipelines and controllers, yet their logical roles still need to be distinguished.

## 2. Desired State, Live State, and Source of Truth

### 2.1. Desired State

Desired state describes the state the system should reach. In Kubernetes, it can include:

- How many replicas a Deployment should have.
- Which container image digest is run.
- Which ConfigMap/Secret references are mounted.
- Which workload a Service/Ingress routes to.
- Resource requests/limits and probes.
- HPAs, NetworkPolicies, ServiceAccounts, and related policies.

In GitOps, desired state is typically stored as declarative manifests, Helm values, or Kustomize overlays in Git. A commit/revision identifies the reviewed declarative version.

### 2.2. Live State

Live state is the state currently existing in the cluster or cloud:

- Which spec a Deployment currently has.
- Which image ReplicaSets/Pods are actually running.
- Which Pods are Ready, Pending, CrashLoop, or Terminating.
- Which endpoints Ingress/LB currently route to.
- Current config/secret references.
- Actual replica count, resource events, and conditions.

Live state can differ from desired state because a rollout has not finished, a controller is retrying, an operator edited resources manually, an autoscaler changed replicas, or an admission webhook mutated an object.

### 2.3. Source of Truth

The source of truth is the place recognized by the organization to define desired state. In GitOps, this is usually a protected repository branch/tag or an immutable declarative release artifact.

Two sources should not both claim authority over the same field. For example:

- Git declares `replicas: 4`.
- A pipeline script runs `kubectl scale --replicas=6`.
- The GitOps controller sets it back to 4.
- HPA also adjusts replicas based on CPU.

This is an ownership conflict if not clearly designed. You can let HPA own `spec.replicas` at runtime while Git declares min/max and target utilization. Configure diff/ignore/field ownership rules appropriate to the controller in use.

### 2.4. Desired State Is Not a Snapshot of Every Runtime Value

Some runtime values are auto-generated: Pod IPs, status, resourceVersion, timestamps, node assignments, or replicas controlled by HPA. Do not put these values into Git as desired state if they are managed by cluster controllers.

Git should store meaningful and stable declarative configuration. Controllers observe status/observed state to evaluate convergence.

## 3. The Reconciliation Loop

### 3.1. Overview Diagram

```mermaid
flowchart TD
    A[Git commit / desired revision] --> B[GitOps controller fetch source]
    B --> C[Render manifests]
    C --> D[Read live state from cluster]
    D --> E[Compute diff and ownership]
    E --> F{Drift or new revision?}
    F -->|Yes| G[Apply permitted changes]
    F -->|No| H[Report in sync]
    G --> I[Kubernetes controllers reconcile]
    I --> J[Observe health and status]
    J --> K{Converged and healthy?}
    K -->|Yes| H
    K -->|No| L[Report degraded / retry / alert]
    L --> D
    H --> D
```

The diagram depicts a simplified loop. In practice, controllers may use event queues, watch APIs, polling, retry backoff, and caches. Reconciliation is typically eventual consistency: desired state does not necessarily appear instantaneously in live state.

### 3.2. Idempotency

A reconcile operation should be idempotent: running it multiple times with the same desired state does not produce unintended additional side effects. Applying the same Deployment spec repeatedly should not create additional Deployments or repeat data migrations.

Do not place a destructive task like `DROP TABLE` inside a hook invoked on every reconciliation without a one-shot/idempotency mechanism. A controller may retry after a timeout even if the previous operation partially succeeded.

### 3.3. Retries and Eventual Convergence

If the cluster API is temporarily unavailable, the controller can retry. If the registry or Git is unreachable, the controller can preserve current live state and report a source error. If a manifest fails schema validation, reconciliation may fail repeatedly until the commit is fixed.

Retrying does not mean every error resolves on its own. Classify errors:

- Transient: network timeouts, API throttling, temporary registry unavailability.
- Configuration errors: invalid YAML/schema, nonexistent resource references.
- Authorization errors: controller lacks permission to apply resources.
- Health failures: resource applied, but workload is not Ready.
- Conflicts: field managed by multiple controllers or actors simultaneously.

Each category needs appropriate messages, alerts, and runbooks.

### 3.4. Reconcile Status Differs from Application Health

`Synced` may only mean that the live spec matches the desired spec; it does not automatically prove user requests succeed. A Deployment can be applied successfully while Pods CrashLoop. Conversely, a service may be serving traffic while the controller temporarily loses Git connectivity.

Monitor separately:

- Source fetch/render status.
- Sync/reconcile status.
- Kubernetes resource health.
- Application SLI/SLO and business outcomes.
- Release promotion status.

Do not use a single `Healthy` or `Synced` badge as a substitute for all verification layers.

## 4. Push-Based Pipelines vs. Pull-Based GitOps

### 4.1. Push-Based Deployment

In the push model, a pipeline runner has access to the cluster or cloud API and directly applies the release:

```mermaid
flowchart LR
    A[Source commit] --> B[CI build/test/scan]
    B --> C[Publish artifact]
    C --> D[CD runner]
    D --> E[Cluster API]
    E --> F[Workload controllers]
```

Advantages:

- Build and deploy flows reside in one easy-to-follow workflow.
- Can be simple to set up for small environments.
- The pipeline can pass test/approval results directly into the deploy step.

Points to manage:

- The runner requires credentials with cluster write permissions.
- Production credentials exist inside the CI execution context.
- Runner networking must reach the control plane.
- Once the pipeline finishes, it does not continuously correct drift unless another workflow runs.
- If multiple pipelines deploy the same resource concurrently, races or overwrites easily occur.

### 4.2. Pull-Based GitOps

In the pull model, a controller runs near the cluster, actively pulls desired state from a repository/registry, and applies it to the cluster:

```mermaid
flowchart LR
    A[Source commit] --> B[CI build/test/scan]
    B --> C[Publish immutable artifact]
    C --> D[Update environment Git repository]
    D --> E[GitOps controller pulls revision]
    E --> F[Cluster API]
    F --> G[Kubernetes controllers]
```

Advantages:

- CI runners do not necessarily need direct write access to production clusters.
- The controller can run inside internal networks and only needs Git read access plus cluster apply permissions.
- Desired state has a review/diff history in Git.
- Drift can be detected and corrected continuously.
- Multiple clusters can be managed using a controlled repository/target structure.

Points to manage:

- Requires operating the controller, source connectivity, and Git access permissions.
- Changes may converge with latency due to polling/events/retries.
- A bad commit can be continuously applied by the controller until desired state is fixed.
- Requires designing bootstrap, repository layout, promotion, and rollback.
- A controller with cluster permissions remains a high-privilege component and requires hardening.

### 4.3. Pull Does Not Mean the Controller Chooses Releases on Its Own

A GitOps controller typically applies the revision declared in source. CI or release automation can still decide which artifact digest is promoted, open PRs, and wait for approvals. The controller does not replace responsibility for testing, artifact signing, or confirming release suitability.

### 4.4. Hybrid Model

A common pattern is:

- CI builds/tests/scans/signs and publishes the image.
- The release pipeline updates the image digest in the environment repository via a PR.
- Reviewers or policy gates approve the PR.
- The GitOps controller reads the merged commit and syncs it to the cluster.
- Kubernetes controllers deploy the workload.
- Monitoring/quality gates evaluate results and can trigger a rollback PR.

The pipeline orchestrates desired-state changes; the GitOps controller maintains desired state in the cluster. Each component has its own responsibilities and permissions.

## 5. Responsibility Boundaries Between Controllers

### 5.1. GitOps Controller Manages Declarative Resources

A GitOps controller can manage Deployments, Services, ConfigMaps, Ingresses, HPAs, and custom resources per source. It applies the desired spec and monitors sync/health.

### 5.2. Deployment Controller Manages Basic Rollouts

When a Deployment spec changes its image or Pod template, the Deployment controller creates a new ReplicaSet and adjusts replicas per strategy. The ReplicaSet controller maintains the desired number of Pods. Kubelet and the runtime execute containers.

### 5.3. Progressive Delivery Controller Manages Advanced Traffic/Rollouts

Basic Rolling Updates are supported by Kubernetes Deployments. Canary/Blue-Green may require additional controllers or platform support to orchestrate traffic, analysis, and promotion—such as Argo Rollouts or Flagger paired with an appropriate ingress/service mesh.

A GitOps controller can apply a `Rollout` or `Canary` custom resource; the specialized controller actually executes the progressive delivery steps. Do not assume syncing a manifest means traffic has already shifted.

### 5.4. HPA and Autoscaling Controllers

HPA adjusts replicas based on metrics. If GitOps continuously overwrites `spec.replicas` while HPA owns that field, the two controllers can cause oscillation. Configure ownership/ignore-differences properly for the tooling used and declare min/max in HPA.

### 5.5. Ownership Table

| Resource/Field | Typical Owner | Role of GitOps |
|---|---|---|
| Deployment Pod template/image | GitOps desired state | Apply reviewed revision |
| Deployment rollout status | Deployment controller | Observe status, do not write status directly |
| ReplicaSet/Pod lifecycle | Kubernetes controllers | Usually do not declare individual Pods directly |
| `spec.replicas` when HPA is present | HPA/runtime scaling policy | Do not contend for field write access if HPA manages it |
| Ingress/Service desired routing | GitOps or traffic controller depending on design | Manage policies or base resources |
| Canary weight/analysis steps | Progressive delivery controller | Apply Rollout/Canary spec and monitor |
| Secret values | Secret manager/external secret controller | Manage references/policies, do not commit values |
| ConfigMap revision | GitOps/config source | Apply pinned immutable revision |
| Live status/conditions | Respective controller | Read/observe |

Ownership must be documented clearly in architecture/runbooks. A field should have only one authoritative management source at a time.

## 6. Designing Git Repositories for GitOps

### 6.1. Repository Structure by Application and Environment

A common organization:

```text
platform-config/
  apps/
    checkout-api/
      base/
        deployment.yaml
        service.yaml
        hpa.yaml
      overlays/
        dev/
          kustomization.yaml
        staging/
          kustomization.yaml
        production/
          kustomization.yaml
  clusters/
    dev-cluster/
      apps.yaml
    staging-cluster/
      apps.yaml
    production-cluster/
      apps.yaml
```

You can use a single repository for platform and application configs or split repos by trust boundary, team, and access permissions. There is no single layout that fits every organization.

### 6.2. Base and Overlays

Base contains shared configuration. Overlays contain intentional per-environment/cluster differences such as replicas, resource limits, domains, policies, and secret references. Avoid copying entire manifests across environments because that easily introduces drift.

### 6.3. Pin Artifacts by Digest

In desired state, prefer image digests:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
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
        - name: api
          image: registry.example.test/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
```

The digest placeholder must be replaced with the actual digest from the registry. Mutable tags can point to a different image after a commit; the controller might see no spec change even though the artifact content changed. Pinning digests makes releases reproducible.

### 6.4. Promotion Across Environments

A controlled promotion flow:

1. CI builds the artifact once and publishes the digest.
2. Dev environment repository updates the digest.
3. Tests and health gates run on dev.
4. The pipeline opens a PR promoting the same digest to staging.
5. After staging validation/approval, open a PR to production.
6. The GitOps controller syncs the production commit.
7. Observe the rollout and business SLIs.

Do not rebuild different artifacts for each environment without a controlled reason. Environment-specific configs may differ but must be versioned and reviewed.

### 6.5. Branch Promotion vs. Commit Promotion

You can use separate branches per environment or one main branch with overlay folders. Choose a model so that:

- There are clear diffs between environments.
- The wrong digest or config cannot be accidentally promoted.
- Approvals and protection rules bind to the right environment.
- Commit history exists for rollbacks.
- The controller watches the right branch/path/revision.

Do not force-push or rewrite deployed history when auditability and reproducibility are needed. Prefer revert commits or new fix commits.

## 7. GitOps Sync, Drift Detection, and Self-Heal

### 7.1. What Is Drift?

Drift occurs when live state differs from desired state. For example:

- An operator edits replicas or images directly in the cluster.
- Another pipeline applies a different manifest.
- An admission webhook mutates a field.
- HPA changes the replica count.
- An operator updates status or a field it owns.
- A secret/config controller updates a resource from an external provider.

Not every diff is an error. Unintended drift must be distinguished from runtime fields managed by other controllers.

### 7.2. Self-Heal

If policy enables self-heal, the GitOps controller can automatically apply desired state upon detecting drift. This restores standard configuration, but can overwrite emergency actions or changes made by other controllers if ownership is unclear.

Before enabling self-heal in production:

- Identify fields/resources owned by GitOps.
- Declare ignore/diff rules for fields managed by other controllers.
- Have a break-glass process and record emergency changes in Git.
- Test behavior when admission webhooks/HPA/operators mutate objects.
- Monitor audit logs and sync events.

### 7.3. Auto-Sync

Auto-sync lets the controller automatically apply a new revision after source changes. Auto-sync does not mean automatic promotion across all environments. Which commits get merged into the branch/path watched by the controller is still governed by governance/pipelines.

Auto-sync can be enabled in dev/staging while requiring approval or sync windows in production. Specific configuration depends on the GitOps product.

### 7.4. Prune and Deletion

If prune is enabled, resources no longer in the desired source can be deleted by the controller. This is a powerful behavior and requires clear policies:

- Separate resources with independent lifecycles or stateful data.
- Use appropriate retention/finalizers/protections.
- Review diffs involving resource deletion before syncing production.
- Prevent a path/overlay mistake from causing mass resource disappearance.
- For PVCs/databases, do not assume deleting manifests is always safe.

### 7.5. Controlled Ignore-Differences

Some fields can legitimately change due to other controllers. Ignore-diff should apply only to the exact fields and resources; overly broad ignores hide real drift. Document the field owner and ignore rationale in the repository/runbook.

## 8. Integrating CI/CD Pipelines with GitOps

### 8.1. Pipeline Build and Publish

CI should:

- Build from a deterministic commit.
- Run tests and scans.
- Produce an immutable image.
- Sign artifacts/provenance if required by workflow.
- Publish to a registry.
- Output the digest and build metadata.

The pipeline should not push a mutable tag to production without identifying the actual artifact.

### 8.2. Pipeline Updates Desired State

After the artifact passes gates, automation can:

- Create a commit/PR updating the digest in the environment repository.
- Update chart version or values.
- Add release metadata/change ID.
- Run config/schema validation.
- Attach test/scan evidence to the PR.
- Wait for approval per environment policy.

The pipeline only needs write permissions to repository branches/PRs per policy; it does not necessarily need cluster-admin rights.

### 8.3. GitOps Controller Sync

After the commit is merged, the controller:

- Fetches the configured revision.
- Renders manifests/charts.
- Checks diffs and policies.
- Applies permitted resources.
- Monitors sync/health and retries.
- Reports status to dashboards/notifications.

### 8.4. Post-Deploy Verification

The pipeline or release orchestrator can wait for controller sync and rollout health, then run smoke tests, synthetic transactions, and business metric gates. If gates fail, automation creates a revert PR or invokes an approved rollback procedure.

Do not let the pipeline and GitOps controller modify the same resource simultaneously during a rollout. The pipeline can wait/evaluate, while Git should remain the source of desired state if the cluster follows GitOps.

### 8.5. Conceptual Pipeline Example

```yaml
stages:
  - build
  - test
  - scan
  - publish
  - update-desired-state
  - verify

publish:
  script:
    - build-container
    - push-image
    - resolve-image-digest

update-desired-state:
  script:
    - validate-environment-config
    - open-pull-request-with-image-digest
  rules:
    - if: release_checks_passed

verify:
  script:
    - wait-for-gitops-sync
    - wait-for-workload-health
    - run-smoke-and-business-checks
```

This is pseudoconfiguration to illustrate responsibilities, not CI syntax for a specific vendor. Placeholder commands must be replaced with verified actions/scripts.

## 9. GitOps and Deployment Strategies

GitOps manages desired state; the rollout strategy determines how workloads/traffic transition from the old version to the new one. The two concepts are related but not synonymous.

### 9.1. Recreate

The GitOps controller updates the Deployment strategy or applies the new resource with Recreate configuration. The Deployment controller stops old Pods and then creates new Pods per strategy semantics. GitOps watches the spec and health but does not eliminate downtime on its own.

Pre-sync gates must verify maintenance windows, capacity, migration compatibility, and readiness. If the rollout fails, reverting the desired image/config revision is safe only when the old binary is compatible with the current schema/data.

### 9.2. Rolling Update

GitOps applies the new Pod template. The Deployment controller executes the Rolling Update based on `maxSurge`, `maxUnavailable`, readiness, and progress deadline.

The GitOps controller does not replace the Deployment controller's functionality. It can report health/degraded when a rollout fails to converge, but rollback decisions require clear policies. Monitor old/new Pod cohorts, version labels, and SLOs during the rollout.

### 9.3. Blue-Green

The Git repository can declare two Deployments/Services (blue/green) and a route resource. A controller or pipeline can update the route after green passes health gates. When using a progressive delivery controller, GitOps manages the custom resource while the rollout controller orchestrates traffic.

Do not simply change the route manifest and consider cutover complete. Verify endpoints, active connections, session draining, database compatibility, and the rollback window.

### 9.4. Canary

GitOps applies a Rollout/Canary resource or service routing policy. A specialized controller splits traffic in steps, runs analysis, and pauses/promotes per policy. CI/CD can create release revisions, while the analysis controller evaluates metrics.

Some platforms use weighted routing via service mesh/Ingress; others use replica-based approximation. Pod ratio does not necessarily equal request ratio, especially with HTTP/2 and long-lived connections.

### 9.5. Division of Responsibilities Table

| Strategy | GitOps Controller | Workload/Traffic Controller | Pipeline/Release Gate |
|---|---|---|---|
| Recreate | Apply desired Deployment | Stop/create Pods per strategy | Preflight, approval, post-deploy verify |
| Rolling Update | Apply new Pod template | Deployment/ReplicaSet controller replaces Pods | Evaluate SLO/cohort, pause or revert desired state |
| Blue-Green | Apply both colors and route policy | Rollout/Ingress/mesh controller shifts traffic | Health gate, cutover approval, rollback decision |
| Canary | Apply Rollout/Canary and analysis config | Progressive delivery controller splits traffic | Create revision, verify evidence, approve or automate per policy |

## 10. Rollback in GitOps

### 10.1. Rollback by Modifying Desired State

If a new release was declared by a commit updating the image digest/config revision, rollback typically means creating a new commit that restores desired state to a known-good revision. The GitOps controller reads the new commit and reconciles the cluster to that state.

Do not simply run `kubectl set image` to roll back while Git still declares the new image. The controller may detect drift and bring the new image back. If break-glass is needed, record the change and immediately update the source of truth or suspend reconciliation per the runbook.

### 10.2. Git Revert Does Not Automatically Solve Every Rollback

Reverting a commit only changes the desired manifest. It does not automatically:

- Undo database migrations.
- Delete published messages.
- Revoke leaked credentials.
- Reverse committed side effects.
- Restore deleted data.
- Guarantee the old version is compatible with the new schema.
- Shift traffic/sessions if routing resources belong to another system.

Rollback requires evaluating binaries, configs, secrets, schemas, data, messages, and routing separately.

### 10.3. Roll-Forward

If the old version is incompatible with the new schema or data, create a desired-state commit for the next fix release. The pipeline validates/tests/approves; the GitOps controller reconciles the new revision. Do not force a Git revert if it puts the cluster into an unrunnable state.

### 10.4. Sync Failure After Revert

If a revert commit is made but the controller cannot sync due to an unavailable registry, invalid manifest, or permission error, live state may keep running the candidate. Monitor controller sync status and cluster runtime; do not declare rollback complete merely because the revert PR merged.

### 10.5. Git History and Audit

Prefer new commits/revert commits instead of force-pushing to erase history. Retain release IDs, artifact digests, approvals, and rollback reasons for investigation. Repository protections and audit logs must be sufficient to identify who changed desired state.

## 11. Conflicts Between Pipelines, GitOps, and Runtime Controllers

### 11.1. Two Systems Applying the Same Deployment

If a CI pipeline runs `kubectl apply` directly while a GitOps controller also manages the same Deployment, both sides can overwrite images, replicas, labels, or annotations. One side can revert the other's changes on the next reconciliation.

Solutions:

- Choose a single owner for the desired spec.
- Have the pipeline update Git/PR instead of applying live resources if GitOps owns deployments.
- Separate resources/namespaces if temporary standalone workloads exist.
- Declare clear field ownership when using Server-Side Apply/field managers.
- Do not use broad ignore-diffs to mask conflicts.

### 11.2. HPA and Replica Count

If HPA manages replicas, GitOps should not continuously force `spec.replicas` to a static value. Depending on the GitOps tool, configure appropriate ignore-field rules or manifest patterns. Verify that HPA can still scale and GitOps still manages remaining fields.

### 11.3. Admission Webhooks and Mutating Controllers

Webhooks can add sidecars, security contexts, or default fields. Operators can update fields they manage. GitOps must compare semantically/by ownership and not continuously revert valid mutations.

### 11.4. Manual Hotfixes

When a production incident requires quick edits with `kubectl`, there must be a break-glass procedure:

1. Record the incident/change ID and operator.
2. Pause sync/self-heal if required by policy and authorized.
3. Make the smallest change needed for containment.
4. Capture the diff/live state.
5. Create a commit updating desired state immediately afterward.
6. Resume reconciliation and confirm no unintended drift remains.
7. Review temporary permissions and audit logs.

Do not leave hotfixes existing only in the live cluster, as the controller may delete them or other environments will not receive the fix.

## 12. GitOps and Supply Chain Security

### 12.1. The Git Repository Is a Critical Control Plane

Anyone authorized to merge into the production config repository can alter workloads, images, policies, or secret references. Protect the repository with:

- Branch protection and required reviews.
- CODEOWNERS/approvals by path or environment.
- Signed commits/tags if required by policy.
- Audit logs and individual identities.
- Policy checks for image digests, namespaces, privileges, and resource limits.
- Separation of duties between artifact builds and production promotion when needed.

### 12.2. Least Privilege for Controllers

A GitOps controller needs permission to read source and apply resources within its managed scope. Do not grant cluster-admin to every controller unnecessarily. Separate controller/project/namespace/cluster roles along trust boundaries.

Protect Git/repository credentials, TLS, tokens, and webhooks. Use short-lived tokens or workload identity mechanisms where supported. Revoke credentials if a controller or repository is compromised.

### 12.3. Artifact Provenance

A GitOps manifest specifying an image digest does not by itself prove the image is trustworthy. The pipeline must scan, sign artifacts/provenance, and use appropriate admission/verification policies to validate the build source.

Do not allow just any digest simply because it appears in Git. Gates must check registry, signature, provenance, and organizational policy.

### 12.4. Secrets

Do not store plaintext secrets in Git. Use an external secret manager, sealed/encrypted secret mechanism, or approved provider integration. Git can declare references, ExternalSecrets, or SecretStore policies; the controller has permissions to fetch secrets scoped to the workload/environment.

Do not log secrets during render/diff. Diff engines and controller statuses may store object contents; redaction and access control settings must be verified.

## 13. Observability for Pipelines and Reconciliation

### 13.1. Pipeline Telemetry

Track:

- Workflow run ID and source commit.
- Build/test/scan/sign/publish results.
- Artifact digest and provenance.
- PR/approval ID and wait duration.
- Environment promotion and release ID.
- Post-deploy test results.

### 13.2. GitOps Controller Telemetry

Track:

- Watched repository revision and synced revision.
- Fetch/render/manifest validation errors.
- Sync status, drift count, and reconcile duration.
- Apply conflicts, permission errors, and API throttling.
- Resource health/degraded status.
- Self-heal/prune events and actor/source.
- Controller queue, retry/backoff, and source connectivity.

### 13.3. Workload/Application Telemetry

Monitor Pod readiness, restarts, rollout progress, request SLIs/SLOs, business success, dependency saturation, queue lag, and traffic split. Combine release ID/config revision in telemetry to identify at which revision a regression began.

### 13.4. Distinguishing Three States

| Pipeline | GitOps Sync | Workload | Interpretation |
|---|---|---|---|
| Pass | Synced | Healthy | Release may meet promotion conditions if business gates also pass |
| Pass | Synced | Degraded | Desired state applied, but application is unhealthy |
| Pass | OutOfSync | Temporarily Healthy | Runtime may be serving, but source has not converged or controller errored |
| Failed | Synced | Healthy | Deploy may have succeeded, but another gate failed; determine release state |
| Pending | Synced | Healthy | Approval/post-check workflow may be incomplete; do not assume release is approved |
| Pass | Unknown | Unknown | Insufficient sync/runtime evidence; do not promote |

Do not use a single green pipeline status as sole proof of production health.

## 14. Multi-Environment and Multi-Cluster

### 14.1. One Repository or Multiple Repositories?

A GitOps monorepo facilitates reviewing changes across multiple services/clusters together, but requires proper path ownership and pipelines. Multiple repos isolate permissions and lifecycles, though cross-repo promotion may require automation and version synchronization.

Choose based on:

- Number of services/clusters and teams.
- Trust boundaries, compliance, and production permissions.
- Change frequency and commit blast radius.
- Need to promote the same release across multiple environments.
- Operational capacity for repositories and controllers.

### 14.2. Progressive Promotion

Promotion can follow dev → staging → canary production → full production. Each step creates a new desired revision or auditable promotion state change. Do not let a commit on the production branch automatically pick up experimental changes without passing gates.

### 14.3. Cluster Bootstrap

A GitOps controller must be installed and granted permissions before it can manage the rest. Bootstrapping typically uses an initial authorized process to install the controller, source credentials, and root application/tenant configs. Afterward, the controller manages subsequent app/platform resources.

Bootstrap is a trust root; credentials must be protected, repositories verified, and a recovery procedure prepared if the controller or source becomes unavailable.

### 14.4. Sync Order and Dependencies

Some resources must exist before others—for example, CRDs before custom resources, namespaces before workloads, secret providers before ExternalSecrets. Use the tool's sync wave/ordering/dependency features or separate a bootstrap stage. Do not rely on file ordering inside a directory.

## 15. Runbook When GitOps Fails to Converge

1. **Identify revision:** check repository/branch/path and desired commit.
2. **Check source:** are the Git/registry/chart repositories reachable?
3. **Check rendering:** are manifests/Helm/Kustomize valid with all dependencies present?
4. **Check permissions:** does the controller service account have permission to apply the resources?
5. **Check conflicts:** is another controller or pipeline managing the same field/resource?
6. **Check admission:** did a policy/webhook reject or mutate the resource?
7. **Check sync:** which resources applied, and which are pending/failed/pruned?
8. **Check workload:** Pod events, readiness, image pulls, config/secret references, and application logs.
9. **Reduce blast radius:** pause promotion or sync per policy; do not edit manually in parallel before identifying the owner.
10. **Fix desired state:** create a fix commit or controlled revert.
11. **Confirm convergence:** sync the new revision, workload health, and business SLIs.
12. **Record audit:** release ID, commit, action, actor, reason, and verification.

If the source repository is unavailable, the controller typically lacks a new revision to apply; existing live workloads can keep running. Do not delete cluster resources merely because the GitOps dashboard lost connectivity. Restore source/controller and verify the desired revision before altering live state.

## 16. Hands-On Exercise: CI Pipeline Updates Git, GitOps Controller Deploys

Perform in a staging cluster or local Kubernetes environment. Use test images and a dedicated namespace.

1. **Create an application repository.** Include a Dockerfile, source code, and a simple build/test pipeline.
2. **Create an environment repository.** Declare Deployment/Service via manifests or Kustomize base/overlays.
3. **Install a GitOps controller.** Configure the controller to watch only the staging path/branch and restrict namespace permissions.
4. **Bootstrap source.** Declare the application/root resource so the controller watches the environment repository.
5. **Build artifact.** CI runs tests, builds the image, and publishes an immutable digest.
6. **Update desired state.** The pipeline opens a PR changing the image digest in the staging overlay; attach build ID and test evidence.
7. **Review/merge.** After PR approval, the GitOps controller fetches the new revision and syncs.
8. **Observe workload.** Check Deployment/ReplicaSet/Pods, readiness, rollout status, and application smoke tests.
9. **Create controlled drift.** Edit replicas directly with `kubectl`; observe the controller detect and self-heal if policy is enabled. Note which fields should not be managed by GitOps when HPA is present.
10. **Simulate sync failure.** Use an invalid manifest or missing permission in the test namespace; verify the controller reports errors and retries.
11. **Roll back desired state.** Create a revert commit or PR restoring the previous image digest; verify the controller syncs the new revision and the workload actually runs the old artifact.
12. **Verify audit.** From a Pod, trace back to release ID, Git commit, artifact digest, config revision, and approval.

Results table:

| Field | Result |
|---|---|
| Application source commit | … |
| Pipeline run ID | … |
| Artifact digest | … |
| Environment repository/commit | … |
| GitOps application/source revision | … |
| Sync status and reconcile duration | … |
| Kubernetes Deployment/ReplicaSet revision | … |
| Actual Pod image digest | … |
| Readiness/rollout result | … |
| Drift detected/self-heal result | … |
| Sync failure reason and recovery | … |
| Rollback commit/revision | … |
| Business smoke test | … |

**Completion criteria:** learners can explain which steps the pipeline performed and where it stopped; where the GitOps controller gets desired state and how it reconciles; identify which controller owns each resource/field; prove drift is handled per policy; and confirm desired-state commit rollback at runtime.

## 17. CI/CD + GitOps Design Checklist

- [ ] CI builds/tests/scans/signs artifacts independently of production deploy permissions.
- [ ] Artifacts are pinned by immutable digest and have provenance.
- [ ] The environment repository is a protected source of truth.
- [ ] Promotion creates commits/PRs with reviews, approvals, and release metadata.
- [ ] GitOps controller watches only designated branches/paths/environments.
- [ ] Controller uses least privilege and controlled secret access.
- [ ] Desired state and live state are clearly distinguished.
- [ ] Every resource/field has an owner; pipeline/GitOps/HPA/operators do not contend for writes.
- [ ] Ignore-diff/self-heal/prune are configured intentionally and audited.
- [ ] Reconcile status, Kubernetes health, and application SLOs are tracked separately.
- [ ] Sync failures have retries, alerts, and runbooks.
- [ ] Progressive delivery controllers are distinguished from GitOps controllers.
- [ ] Rollbacks update desired state; live patches are not unexpectedly overwritten by the controller.
- [ ] Schema/data/message compatibility is checked before rollback.
- [ ] Break-glass actions are audited and update the source of truth.
- [ ] Multi-environment promotions preserve the same artifact digest where appropriate.
- [ ] CRD/bootstrap/sync order has a clear plan.
- [ ] Drift, sync failure, rollback, and controller/source outages have been rehearsed.

**Operational principle:** the pipeline orchestrates release tasks and produces desired revisions; the GitOps controller continuously reconciles desired state with live state; Kubernetes and specialized controllers manage workload/traffic lifecycles. Clearly assign the source of truth and ownership for every field so the loops cooperate rather than overwrite one another.
