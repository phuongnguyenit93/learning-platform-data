# CD Workflow for Proposing or Applying a New Declarative Version

Continuous Delivery (CD) takes an application version that has already been built and tested and delivers it to runtime environments through a controlled, traceable, and repeatable process. For Kubernetes workloads managed via declarative configuration, the target version is expressed in manifests, Helm values, or Kustomize overlays. A CD workflow can either propose configuration changes for responsible owners to review or automatically apply changes permitted by policy.

The key principle is decoupling the built artifact from the decision to deploy that artifact. CI builds an immutable image, tests it, and outputs provenance metadata. CD selects the exact image digest, updates environment configuration, validates the change, and delivers the desired state to the cluster. An in-cluster controller or an authorized deployment pipeline executes the rollout; observability systems confirm that the new version is genuinely serving traffic.

In a GitOps model, the Git repository holding the desired state is the authoritative configuration source. Agents like Argo CD or Flux watch the repository and reconcile the cluster toward the declared state. In a push-based pipeline model, the pipeline calls the Kubernetes API or Helm to apply configurations directly. Both models share the requirement that version changes must have clear provenance, access control, and post-apply verification.

## 1. Distinguishing CI, CD, and Reconciliation

Three activities are often combined in a release process yet carry distinct responsibilities:

| Activity | Responsibility | Output |
| --- | --- | --- |
| Continuous Integration (CI) | Build, test, scan, and package the application | Immutable image/package, digest, SBOM, and provenance |
| Continuous Delivery/Deployment (CD) | Select version, update environment config, review/approve, and trigger deployment | Commit/PR changing desired state or a controlled deployment command |
| Reconciliation | Compare desired state against actual state and converge the cluster toward declared state | Workloads created/updated, drift detected or remediated |

CI should not arbitrarily modify production workloads simply because a build succeeded. An artifact can be built once and promoted through dev, staging, and production; each environment has its own configuration while running the exact same digest if release policy requires it.

CD is also more than running a manifest apply command. A complete workflow must track:

- Which artifact is being proposed or applied?
- Which environment/cluster does the change target?
- Who or what policy authorizes the change?
- Is the change valid and compatible with the current workload?
- Has the cluster received the desired state?
- Is the rollout progressing and is the new version healthy?
- If it fails, how do we revert to the previous desired state?

## 2. End-to-End Flow from Artifact to Workload

A typical GitOps flow:

~~~mermaid
flowchart TD
    A[Developer merges source code] --> B[CI build and test]
    B --> C[Scan, SBOM, sign image]
    C --> D[Push image and record digest]
    D --> E[CD creates manifest change]
    E --> F[Pull request proposes version]
    F --> G[Review, policy and approval]
    G --> H[Merge desired state into Git]
    H --> I[GitOps controller detects new commit]
    I --> J[Render and validate manifests]
    J --> K[Reconcile cluster]
    K --> L[Deployment/StatefulSet rollout]
    L --> M[Health, SLO and smoke verification]
    M -->|Pass| N[Release confirmed]
    M -->|Fail| O[Rollback desired state]
    O --> I
~~~

A push-based flow can replace steps I–K with a pipeline using credentials to call the API server, Helm, or a deployment tool. Regardless of the choice, establish a single clear source managing desired state and prevent pipelines, GitOps controllers, and human operators from overwriting the same configuration fields simultaneously.

## 3. Artifacts Must Be Immutable and Traceable

CI should produce artifacts with stable identifiers. For container images, mutable tags like `latest` or overwritable tags are insufficient to prove exact running content.

Deploy using image digests:

~~~yaml
containers:
  - name: api
    image: registry.example.com/orders/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

A digest identifies image content; a tag can be moved to point to a different image. Using digests:

- Ensures staging and production run the exact same artifact.
- Identifies the exact image for rollback.
- Traces the image back to its commit, build, and pipeline.
- Limits the risk of a tag being overwritten after review.
- Applies signature and provenance policies to the exact artifact.

A release record should contain at minimum:

| Field | Purpose |
| --- | --- |
| Application/service | Identifies the workload |
| Source revision | Source commit that built the artifact |
| Image digest | Immutable identifier of the artifact |
| Build run | Link to the build/test/scan pipeline |
| SBOM/provenance | Describes components and build origin |
| Target environment | Target environment/cluster/namespace |
| Desired-state revision | Promoted manifest commit |
| Approver/change reference | Who or what policy approved the change |
| Deployment result | Sync, rollout, and health verification status |

Never put credentials, Secrets, private keys, or tokens into manifests or repositories. Use a secret manager, sealed/encrypted secret workflow, or external secret controller per platform standards.

## 4. Desired-State Repository

The deployment configuration repository expresses the desired version and configuration of workloads. It can be organized by environment:

~~~text
deploy/
  base/
    orders-api/
      deployment.yaml
      service.yaml
  overlays/
    dev/
      kustomization.yaml
      image-patch.yaml
    staging/
      kustomization.yaml
      image-patch.yaml
    production/
      kustomization.yaml
      image-patch.yaml
~~~

Alternatively, use Helm charts with per-environment values files. What matters is that changes can be rendered, reviewed, and clearly scoped to a target.

### 4.1. Example Kustomize Image Override

The base Deployment can use a placeholder or default image; the production overlay specifies the digest to run:

~~~yaml
# overlays/production/kustomization.yaml
resources:
  - ../../base/orders-api
images:
  - name: registry.example.com/orders/api
    newName: registry.example.com/orders/api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Kustomize renders the final manifest with the specific image digest. In practice, validate syntax and output using the same tool version as the pipeline/controller.

### 4.2. Example Helm Values

~~~yaml
image:
  repository: registry.example.com/orders/api
  digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  pullPolicy: IfNotPresent

replicaCount: 3

resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: "1"
    memory: 1Gi
~~~

The chart must be designed to render images by digest. Do not assume every chart supports a `digest` field the same way; inspect the actual templates and rendered output.

## 5. Proposing Versions via Pull Request

A safe CD approach is having automation open a Pull Request updating the image digest or version reference in the desired-state repository. PRs allow humans and policy checks to inspect changes before the cluster receives them.

A PR should display:

- Target service and environment.
- Old digest and new digest.
- Source commit and build pipeline.
- Test, scan, SBOM, and artifact signature status.
- Accompanying configuration changes.
- Migrations or deployment ordering requirements.
- Rendered manifest output and policy check results.
- Rollout, observation, and rollback plans.

Example diff:

~~~diff
 images:
   - name: registry.example.com/orders/api
     newName: registry.example.com/orders/api
-    digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
+    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

The PR should be checked like an infrastructure change:

1. Confirm the digest exists and belongs to a trusted registry.
2. Verify source revision/build provenance.
3. Run manifest rendering and schema validation.
4. Run policy checks for resources, security context, image registry, and namespace.
5. Check whether the change exceeds quotas or increases capacity demand.
6. Check migration/config compatibility.
7. Require approval commensurate with environment sensitivity.
8. Merge and let the controller/pipeline deploy per policy.

### 5.1. Separating Proposal Permissions from Approval Permissions

Automation may have permission to create branches/PRs without having permission to self-approve production changes. Production merge permissions should be governed by branch protection, required reviews, `CODEOWNERS`, or equivalent approval mechanisms.

For low-risk changes, policies can auto-approve if all conditions are satisfied. For changes affecting databases, security boundaries, or production critical paths, review by service/platform owners is required.

Do not share a single all-powerful credential across all pipelines. Separate permissions for registry reads, PR creation, merges, cluster updates, and controller administration according to least privilege.

## 6. Automated Version Application

Not every environment requires manual PR review. Desired state can be updated automatically when policy permits—for instance, in a development environment after CI passes.

Automated flow:

1. CI builds the image and records the digest.
2. CI runs tests, scans, and generates provenance.
3. The promotion service verifies branch, commit, test results, and policies.
4. A bot updates the image digest in the dev overlay.
5. The commit is signed or attributed to the automation identity.
6. The GitOps controller detects the commit and reconciles.
7. Smoke tests and integration tests verify the environment.
8. When passing, the system proposes or automatically promotes the same digest to staging.
9. Production requires approval per policy.

If a pipeline pushes directly to the cluster, ensure:

- Short-lived credentials scoped to specific namespaces/resources.
- Manifest validation prior to apply.
- Audit logs linked to a release/change ID.
- Concurrency rules preventing two pipelines from writing to the same workload simultaneously.
- A mechanism to determine actual state if the pipeline times out after the API server already accepted the change.
- A rollback procedure based on desired state.

### 6.1. Do Not Rebuild Artifacts Per Environment

Rebuilding an image for staging or production can produce a different artifact even from the same source commit because base images, dependencies, or build environments may have changed. Promotion should carry the exact same image digest across environments, changing only separately managed environment configurations.

If a different build is technically required, treat it as a separate artifact and re-run full testing, scanning, provenance, and approval.

## 7. GitOps Reconciliation: Desired State vs. Actual State

In GitOps, a controller continuously or periodically compares declared configuration with cluster state. When a new commit arrives, the controller renders manifests and applies changes. If someone edits a resource directly in the cluster, the controller can detect drift and restore the resource to the desired state in Git if self-heal is enabled.

Common terms:

- **Desired state:** the committed configuration tracked by the controller.
- **Actual state:** the current resource state in the API server/cluster.
- **Sync status:** how closely actual state matches desired state.
- **Health status:** evaluation of whether resources are operating healthily per health rules.
- **Drift:** divergence between desired state and actual state.
- **Reconciliation:** the process of detecting and correcting divergence.

Successful sync does not mean the application is healthy. For example, a Deployment object may apply cleanly while Pods fail to schedule, fail readiness probes, or fail smoke tests. Inspect controller status, rollout progress, and runtime signals together.

### 7.1. Example Argo CD Application

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-api-production
  namespace: argocd
spec:
  project: production
  source:
    repoURL: https://git.example.com/platform/deployments.git
    targetRevision: main
    path: deploy/overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-prod
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
    syncOptions:
      - CreateNamespace=false
~~~

This example illustrates an Application tracking a production overlay. Replace repository, revision, project, and destination with actual environment values. Automated sync applies committed changes automatically; `selfHeal` corrects drift; `prune: false` prevents automatic deletion of resources removed from source. Enable pruning only when ownership and resource deletion workflows are controlled.

With Flux, resources like `GitRepository`, `Kustomization`, or `HelmRelease` express sources and reconciliation rules. While the structure differs, the principles remain declaring source, revision, target, and apply policies.

### 7.2. Managing Intentional Drift

Not every in-cluster difference is drift that should be auto-reverted. Some fields are managed by other controllers or updated at runtime. Define field ownership and configure controlled ignore/diff rules.

Do not use overly broad ignore rules to hide all differences. Ignoring too many fields can prevent the controller from detecting unauthorized changes. Every exception needs an owner, rationale, and review deadline.

## 8. Pre-Reconciliation Checks

Before applying a new desired state, pipelines/controllers should validate multiple layers:

| Check Layer | Examples |
| --- | --- |
| Structure | YAML parsing, schema, API versions, and Kustomize/Helm render |
| Kubernetes policy | Namespaces, RBAC, Pod Security, admission constraints |
| Resources | Requests/limits, quotas, replicas, surge capacity |
| Scheduling | Node selectors, affinity, topology spread, tolerations |
| Storage | PVCs, StorageClasses, access modes, migrations |
| Networking | Services, ingress, NetworkPolicies, dependency endpoints |
| Artifact | Image digest, registry allowlist, signature, provenance |
| Compatibility | Config schemas, API contracts, database migrations |
| Process | Approvals, change windows, owners, and rollback references |

Some checks run pre-merge; others can only be confirmed once workloads run in the cluster. Never treat a clean render as proof that Pods will schedule or become Ready.

## 9. Rollout and Verifying the New Version

Once desired state is applied, Kubernetes controllers execute a rollout according to workload type.

For Deployments, the `RollingUpdate` strategy uses `maxSurge` and `maxUnavailable` to control new/old Pod counts during transition. Readiness probes and `minReadySeconds` govern when a Pod counts as available.

Example:

~~~yaml
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

`progressDeadlineSeconds` marks a Deployment rollout as stalled if it fails to progress within the time limit. It does not automatically roll back; the pipeline or a rollout controller must decide the next action.

### 9.1. Distinguishing Sync, Rollout, and Application Verification

A release should only be confirmed after all layers pass:

1. The controller picked up the desired-state revision.
2. Resource manifests were validly applied.
3. Deployment/StatefulSet achieved desired progress.
4. New Pods scheduled, containers started, and became Ready.
5. Service/EndpointSlice points to the appropriate new backends.
6. Smoke tests or synthetic checks succeeded.
7. Error rate, latency, and business metrics remain within thresholds.
8. No abnormal migrations, queue backlogs, or dependency regressions appeared.

### 9.2. Progressive Delivery

For critical services, shifting all traffic at once is not always necessary. Deployment strategies include:

- **Rolling update:** replacing Pods in batches within the same Deployment.
- **Canary:** routing a small percentage of traffic to the new version, observing, and gradually increasing.
- **Blue/green:** preparing a new environment/workload group and switching traffic when conditions pass.
- **Ring deployment:** rolling out sequentially across clusters/regions/tenants.

Canary and blue/green typically require an ingress/service mesh or a dedicated controller like Argo Rollouts or Flagger; standard Kubernetes Deployments do not natively provide percentage-based traffic splitting. Clarify who controls traffic and who owns desired state for the rollout.

## 10. Rolling Back by Restoring Desired State

In GitOps, the cleanest rollback is usually reverting the version-change commit or creating a new commit pointing to a known-good digest. The controller reconciles the cluster back to the restored desired state.

Procedure:

1. Identify the failing release revision and image digest.
2. Correlate release timestamp with error rates, latency, and business metrics.
3. Revert the manifest to the previous digest or select a verified release.
4. Review/approve per emergency procedures.
5. Merge the rollback change.
6. Wait for the controller to reconcile and workloads to roll back.
7. Run smoke tests and verify endpoints and business flows.
8. Reconcile data if the faulty version produced side effects.

Do not use `kubectl set image` as a long-term rollback in a GitOps-managed cluster. Direct changes can be overwritten by the controller and are missing from desired-state history. In emergencies, direct edits should only be temporary audited actions followed immediately by syncing the repository.

Application rollbacks do not automatically reverse database migrations. Use the expand/contract pattern:

1. Add new schema elements in a way compatible with old code.
2. Deploy new code and gradually switch to the new schema.
3. Verify no consumers remain on the old schema.
4. Remove the old schema only in a later release after the rollback window closes.

## 11. Troubleshooting Common CD Workflow Failures

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| PR creation fails | Bot lacks branch/repo permissions or hit a merge conflict | Check token scope, branch protection, and base revision |
| Manifest render fails | Invalid Helm values/Kustomize patch or invalid API schema | Render with exact tool version and run schema validation |
| Merge succeeds but cluster unchanged | Controller has not polled/received webhook, source auth failed, or reconcile paused | Check source revision, controller logs, and sync status |
| Application perpetually OutOfSync | Manual live edits or field ownership conflict | Identify field writer, fix source, or configure controlled ownership |
| Sync succeeds but Pods Pending | Insufficient capacity, quotas, affinity, taints, or PVCs | Check scheduler events and node capacity |
| Pods not Ready | Probe, config, Secret, image, or dependency error | Check events, logs, and startup/readiness |
| Rollout stalls | New Pods unavailable, quota/capacity shortfall, or image pull error | Check Deployment conditions and ReplicaSet |
| Image cannot be pulled | Wrong digest, registry auth, or network failure | Check image reference, pull secret, and registry |
| Release runs wrong version | Overwritten tag or wrong environment overlay | Use digests, check target path and release metadata |
| Rollback fails to restore service | Incompatible database/schema or side effects | Execute migration recovery and business reconciliation |
| Two pipelines overwrite each other | Concurrent updates to the same overlay/workload | Serialize promotion or use optimistic concurrency/rebase |
| Controller reverts hotfix | Git desired state was not updated | Commit controlled change to source of truth |

## 12. Security and Permissions in CD Workflows

CD has the power to alter running application state, making deployment credentials and permissions sensitive assets.

Practices:

- Use workload identity or short-lived credentials instead of long-lived static tokens.
- Separate permissions for PR creation, merging, syncing, and cluster administration.
- Scope controllers to the specific clusters/projects/namespaces they need to manage.
- Do not grant `cluster-admin` to an application pipeline if it only needs to update Deployments.
- Protect branches, release tags, and environment approvals.
- Verify image signatures, provenance, and registry allowlists.
- Maintain audit trails for commits, approvers, controller revisions, and rollout results.
- Never store plaintext Secrets in Git or pipeline logs.
- Control who can edit Argo CD Projects, Flux sources, and sync policies.
- Review resource deletion/pruning permissions and cluster-scoped object permissions.

An overly privileged GitOps controller can become a privilege-escalation path if a repository or credential is compromised. Repository protections, controller RBAC, and admission policies must be designed together.

## 13. End-to-End Release Observability

A release should carry a correlation ID or release ID across:

- CI build run.
- Artifact digest and provenance.
- Desired-state Pull Request/commit.
- GitOps reconciliation events.
- Deployment revision/ReplicaSet.
- Pod labels/annotations.
- Smoke tests and telemetry.

A release dashboard should display:

| Stage | Status to Observe |
| --- | --- |
| Build | Commit, test results, scan results, artifact digest |
| Propose | PR URL/ID, diff, review, and approval |
| Promote | Target environment, desired-state commit |
| Reconcile | Controller, source revision, sync status, drift |
| Rollout | Desired/updated/ready/available replicas, progress |
| Verify | Smoke tests, SLI/SLO, business metrics |
| Close/rollback | Release outcome, rollback commit, and follow-up |

Key metrics to track:

- Lead time from source merge to artifact readiness.
- Time from desired-state PR to controller sync.
- Time from sync to Pod Ready.
- Rollout duration and rollout failure rate.
- Change failure rate and rollback frequency.
- Error rate/latency before and after release.
- Drift occurrences and drift duration.

Do not use "sync succeeded" as the sole release success metric. Tie release completion to health and business outcomes.

## 14. Standard Procedure for Proposing a New Version

1. Developer merges source code after CI checks pass.
2. CI builds the image, tests, scans, signs the artifact, and records the digest.
3. Promotion automation verifies provenance and policies.
4. Automation updates the digest in the target environment's overlay or values.
5. A PR is opened with the diff, release notes, test evidence, and rollback reference.
6. Reviewers inspect scope, capacity, compatibility, and grant approval.
7. Merging the PR promotes the desired state to a managed revision.
8. The GitOps controller renders, validates, and reconciles; or the pipeline deploys within granted permissions.
9. Kubernetes controllers execute the rollout.
10. Monitor Pod scheduling, startup, readiness, events, and workload health.
11. Run smoke/integration checks and evaluate SLOs/business metrics.
12. Mark the release successful or revert desired state on failure.
13. Store audit records, release metadata, and verification results.

For development environments, some review steps can be automated. For production, require approvals, change windows, or progressive delivery commensurate with risk.

## 15. Runbook When CD Stops Mid-Flight

A pipeline can time out after a commit has merged or after the controller has already applied resources. Never assume deployment failure solely from pipeline status; verify actual cluster state.

1. Record the pipeline run ID, commit, and image digest.
2. Check whether the PR was merged.
3. Check the desired-state revision currently tracked by the controller.
4. Check sync status, health status, and controller logs.
5. Inspect Deployment/StatefulSet conditions, ReplicaSets, and Pod events.
6. Determine whether a rollout is still progressing or has stalled.
7. Check smoke tests and business metrics.
8. If retrying the pipeline, ensure operations are idempotent and do not create uncontrolled duplicate commits/rollouts.
9. If the release is faulty, revert desired state per procedure.
10. Record the outcome and synchronize release status with the change-tracking system.

Do not blindly delete resources or repeatedly run apply without first knowing which revision the controller is reconciling.

## 16. Hands-On Labs

### Lab 1: Build an Image Digest Proposal Flow

Deploy a lab application. After CI builds the image, open a PR replacing the digest in the dev Kustomize overlay. Inspect the diff, render manifests, and verify reviewers have complete source commit/build details.

Answer: Why is using a digest preferable to a mutable tag?

### Lab 2: GitOps Reconciliation

Connect a lab repository to a GitOps controller. Merge a digest change, observe the controller pick up the revision, sync resources, and roll out the Deployment. Modify a field directly in the cluster and observe drift/self-heal behavior per policy.

Answer: When can direct cluster edits be overwritten? Where does the desired state live?

### Lab 3: Distinguish Sync from Health

Create a new version with a failing readiness probe. Observe how manifest sync succeeds while the Deployment fails to become available. Define a release success condition requiring sync, rollout, and smoke tests.

### Lab 4: Desired-State Rollback

Deploy two lab digests in sequence. When the second version fails, revert the manifest commit back to the first digest. Confirm the controller reconciles and the workload returns to the previous version.

Answer: Why does rolling back manifests not automatically reverse database migrations?

### Lab 5: Cross-Environment Promotion

Promote the same image digest from dev to staging and then production. Each environment uses separate values/configs. Record approvals, desired-state commits, and Pod Ready timestamps.

Answer: Which parts must remain identical across environments, and which parts are allowed to differ?

## 17. Pre- and Post-CD Checklists

**Before proposing or applying**

- [ ] Does the artifact have an immutable digest and traceable provenance?
- [ ] Did CI tests, scans, SBOM, and signatures pass policy?
- [ ] Are target environment, cluster, namespace, and owner clear?
- [ ] Did manifest rendering/schema validation succeed?
- [ ] Are requests, quotas, `maxSurge`, and node headroom sufficient for rollout?
- [ ] Are Configs/Secrets and API contracts compatible?
- [ ] Are database migrations rollback-compatible?
- [ ] Does the PR include diff, release notes, evidence, approver, and rollback reference?
- [ ] Do credentials/pipelines/controllers have least-privilege permissions?
- [ ] Will promotion avoid overwriting concurrent changes from another release?

**After applying**

- [ ] Is the controller tracking the correct desired-state revision?
- [ ] Have sync status and health status been verified separately?
- [ ] Did the Deployment/StatefulSet reach its desired replica count?
- [ ] Did new Pods schedule, start, and become Ready within limits?
- [ ] Did Service/EndpointSlice route traffic to the new version?
- [ ] Did smoke tests and business flows succeed?
- [ ] Have error rates, latency, and SLOs remained healthy?
- [ ] Are there no unexpected drifts or admission errors?
- [ ] Have release ID, commit, digest, approver, and results been recorded?
- [ ] Can desired state be reverted and service restored if needed?

Learners master this topic when they can describe and operate a CD workflow from immutable artifacts to desired state, know when to propose changes via PRs versus when policy permits automated application, explain the role of GitOps reconciliation, and verify rollouts using both health and business signals. The objective is for every version change to have clear origin, governance, observability, and a reliable recovery path.
