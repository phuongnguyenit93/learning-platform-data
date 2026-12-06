# Tracing Source Commits, Images, Configurations, and Running Versions

In the `DEVOPS_ORCHESTRATION_FUNDAMENTALS` module, a Kubernetes workload is assembled from many inputs: source code, the build process, container images, deployment configurations, Secret references, and controller-reconciled state. When an error occurs or a release must be audited, knowing only an image name or application version number is not enough. Operations teams need to trace a running Pod back to the commit it was built from, the pipeline that built it, the image digest it uses, the commit that supplied its configuration, and the exact cluster and namespace where it runs.

Release traceability establishes a verifiable link across source code, artifacts, configuration, and runtime. This chain supports incident investigation, rollbacks, change audits, drift detection, and proof that running artifacts passed required testing and policy checks.

## 1. The Traceability Chain from Source to Runtime

A typical release chain:

1. A developer commits and pushes source code to Git.
2. CI identifies the repository, commit SHA, branch/tag, and working tree status.
3. The pipeline runs tests, scans, builds the image, and generates an SBOM and provenance.
4. The image is pushed to the registry, receives an immutable digest, and is signed.
5. Release promotion updates the image digest and chart/config reference in the GitOps repository.
6. The GitOps controller syncs that exact configuration commit to the cluster.
7. The Deployment controller creates a ReplicaSet and Pods from the Pod template.
8. Kubelet/container runtime pulls the image, starts containers, and reports `imageID`.
9. Observability attaches service version/release IDs to logs, traces, and metrics to verify the version serving traffic.

~~~mermaid
flowchart LR
    A[Source repository<br/>commit SHA] --> B[CI pipeline<br/>tests and build]
    B --> C[OCI image<br/>digest]
    B --> D[SBOM and provenance]
    C --> E[Registry<br/>signature]
    D --> E
    E --> F[GitOps repository<br/>config commit]
    F --> G[GitOps controller<br/>sync revision]
    G --> H[Deployment / ReplicaSet]
    H --> I[Pod on node<br/>runtime imageID]
    I --> J[Logs, traces, metrics<br/>release verification]
~~~

Every arrow requires a queryable ID or piece of evidence. If a pipeline merely logs "build succeeded" without saving the commit SHA and digest, or if manifests use mutable tags, the traceability chain breaks.

## 2. Distinguishing Frequently Confused Versions

A single release carries several distinct version values:

| Value | Example | Question Answered |
|---|---|---|
| Source revision | Git commit SHA | Which exact source code was built? |
| Application version | `2.8.1` | Which product version did the development team announce? |
| Build ID | `pipeline-1842` | Which pipeline run built the artifact? |
| Image tag | `2.8.1` or `release-2026-12` | Which registry tag is used for lookup? |
| Image digest | `sha256:...` | Which immutable image content is referenced? |
| Chart/package version | Helm chart `4.3.0` | Which deployment template was used? |
| Config revision | Git commit of config repo | Which environment configuration was applied? |
| GitOps sync revision | Commit synced by controller | Which revision is the controller reconciling? |
| Deployment revision | ReplicaSet revision number | Which rollout of the Deployment is this? |
| Runtime `imageID` | Image ID reported by container runtime | Which image is actually running in the container on the node? |

These values are related yet non-interchangeable. A Deployment revision is not a source commit; an image tag is not an image digest; an application version does not reveal the config revision; a GitOps sync revision does not prove every Pod is already running the new image.

## 3. Using Commit SHAs as Source Identifiers

Every build should record:

- Repository URL or stable repository identifier.
- Full commit SHA, not just a short SHA where exact matching is required.
- Branch and tag at build time.
- Pull request/change reference if applicable.
- Working tree status and submodule revisions.
- Build workflow, pipeline run ID, and builder identity.
- Build timestamp and toolchain versions.

Example Git commands:

~~~bash
# Current commit
git rev-parse HEAD

# Commit details
git show -s --format=fuller HEAD

# Check for uncommitted files
git status --short

# List submodules and revisions
git submodule status
~~~

Production pipelines should build from reviewed/merged commits with a clean, deterministic working tree. If a build runs from a workspace with uncommitted edits, the commit SHA fails to describe everything packaged. Prohibit or explicitly flag dirty builds; never stamp a clean commit SHA onto an artifact containing out-of-commit files.

## 4. Separating Application Version from Source Revision

An application version is typically a semantic version like `2.8.1`; the source revision is a commit SHA. Multiple commits can belong to the same version during development, and a single commit rebuilt with a different toolchain can produce a different artifact.

Store both:

- Application version for product communication, release notes, and API compatibility.
- Source revision for investigating exact source contents.
- Build ID for tracing logs, test results, and pipeline runs.
- Image digest for identifying immutable artifacts.

An application's version info endpoint can return version, commit, and build ID. Never expose credentials, sensitive internal paths, or secret environment variables on such endpoints.

## 5. Attaching Metadata to Container Images

OCI image configs support labels for storing build metadata. Common keys include:

| OCI Label | Content |
|---|---|
| `org.opencontainers.image.source` | Source repository URL |
| `org.opencontainers.image.revision` | Commit SHA |
| `org.opencontainers.image.version` | Application version |
| `org.opencontainers.image.created` | Image creation timestamp |
| `org.opencontainers.image.title` | Artifact name |
| `org.opencontainers.image.licenses` | License metadata if applicable |

Example in a Dockerfile:

~~~dockerfile
ARG APP_VERSION
ARG VCS_REF
ARG BUILD_DATE

LABEL org.opencontainers.image.title="payments-api"
LABEL org.opencontainers.image.version="$APP_VERSION"
LABEL org.opencontainers.image.revision="$VCS_REF"
LABEL org.opencontainers.image.created="$BUILD_DATE"
LABEL org.opencontainers.image.source="https://git.example.com/platform/payments-api"
~~~

The build pipeline passes these values from verified commit and release metadata. Dockerfile labels are builder-written metadata; they do not independently prove authenticity. Signed provenance/attestations bound to the digest are needed to verify origin.

Never put tokens, passwords, private keys, or Secret contents into build arguments, image labels, or image layers. Build arguments can appear in metadata or logs depending on the builder and build configuration.

## 6. Image Tags vs. Digests

Tags help humans locate artifacts, such as `2.8.1`, `stable`, or `production`. A tag can be repointed to a different digest if the registry permits overwriting. Therefore, tags alone are insufficient to prove that a running image contains tested content.

A digest is the content hash of an OCI manifest. When deploying, prefer digest references:

~~~yaml
containers:
  - name: api
    image: registry.example.com/payments/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

The digest above is illustrative and should be replaced with the real digest returned by the registry. A tag can be kept for readability, while the digest must serve as the immutable identifier for promotion and deployment.

Workflows should build once and promote the exact same digest across dev, staging, and production. Rebuilding images per environment can yield different artifacts from the same source commit, reducing reproducibility and complicating investigations.

## 7. Multi-Architecture Images and `imageID`

An image tag or digest can reference an OCI image index containing multiple architecture-specific manifests, such as `linux/amd64` and `linux/arm64`. Each node selects the manifest matching its platform.

Consequently:

- The image index digest may differ from the platform-specific manifest digest.
- Runtime `imageID` may show either the repo digest or the specific manifest identifier used by the runtime.
- Two nodes of different architectures may report different `imageID` values while belonging to the same released image index.

When reconciling, know whether the digest pinned in the Pod spec is an index digest or a single manifest digest. Use registry tooling to inspect indexes and child manifests; do not conclude an image was tampered with merely because `imageID` displays a child digest format instead of the index digest.

## 8. Storing SBOMs and Provenance Alongside Artifacts

An SBOM (Software Bill of Materials) inventories software components inside an image, such as OS packages, libraries, and dependencies. It can be exported in SPDX or CycloneDX format.

Provenance describes how an artifact was created:

- Source repository and commit.
- Builder identity and build workflow.
- Build parameters and dependencies/materials.
- Output artifact digest.
- Build timestamp and attestation verification details.

An SBOM answers "what components are in the artifact"; provenance answers "where and by what process was the artifact built." Both should be linked to the image digest rather than only to a tag.

Pipelines can store SBOMs and provenance as OCI artifacts/attestations in the registry or in an artifact system with matching retention. Retain them at least as long as releases are supported and security investigations may occur.

## 9. Signing and Verifying Images

Image signatures verify that an artifact came from a trusted signer and was not altered after signing. Using a tool like `cosign`, an illustrative flow looks like:

~~~bash
# Sign image by digest using configured key or keyless identity
cosign sign registry.example.com/payments/api@sha256:<digest>

# Verify signature against expected identity and issuer
cosign verify \
  --certificate-identity=<expected-builder-identity> \
  --certificate-oidc-issuer=<expected-issuer> \
  registry.example.com/payments/api@sha256:<digest>
~~~

Identity names, issuers, and key management must match the actual CI setup. Never accept a signature simply because one exists; policies must validate the expected signer, repository, workflow, and digest.

Admission policies can reject Pods using images without valid signatures or compliant provenance. Roll out policies in audit/warn mode before enforcing to avoid unexpectedly blocking legitimate workloads.

## 10. Separating Source Repositories from GitOps Configuration Repositories

Many organizations separate application code from deployment configuration:

| Repository | Contents | Primary Owner |
|---|---|---|
| Application source | Source code, tests, Dockerfile, build workflow | Application team |
| Platform configuration | Helm values, Kustomize overlays, policies, and namespace configs | Platform/application owner per governance |
| Release metadata/artifacts | SBOM, provenance, test reports, and release records | CI/release engineering |

Separating repositories lets production configuration be reviewed independently from code. However, both commits must be linked: the source commit that built the image and the config commit referencing that image digest.

A release can use source commit A alongside config commit B. That is normal; the two values answer two different questions. During an investigation, retrieve both accurately.

## 11. Tracing Deployment Configuration

A configuration revision may include:

- Git commit of the GitOps repository.
- Helm chart version and values revision.
- Kustomize base/overlay revision.
- Image digest and replica/resource configuration.
- ConfigMap reference or version.
- Secret reference and secret manager version ID.
- Feature flag/config service revision if the application uses external runtime configuration.

Never store Secret values in release records. Store only safe identifiers such as secret names, external secret references, or version IDs if allowed by policy. Even hashes of Secrets can leak information for low-entropy values; never treat hashing as a substitute for secret management.

With Helm, the chart version does not necessarily equal the application version. With Kustomize, record the repository commit and environment overlay. If manifests are pre-rendered in a pipeline, save the rendered artifact or hash to compare against applied objects.

## 12. GitOps Controllers and Sync Revisions

In GitOps, Git is the source of desired state; controllers such as Argo CD or Flux watch repositories and reconcile clusters.

A GitOps record should capture:

- Monitored repository URL and branch/tag.
- Config commit SHA read by the controller.
- Path or application/kustomization name.
- Sync/reconciliation status and success timestamp.
- Commit or revision reported as currently applied by the controller.
- Workload drift or health status.

A successful sync indicates the controller applied desired state per its mechanics. It does not by itself prove that all Pods have started the new image, passed readiness, or succeeded in serving business traffic.

Avoid having CI pipelines and GitOps controllers directly modify fields of the same Deployment. CI should build/push images and update the GitOps repo via pull requests or release automation; the GitOps controller reconciles the cluster.

## 13. Attaching Release Metadata to Deployments and Pods

Annotations can carry traceability metadata on Deployments and Pod templates. Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
  namespace: payments-prod
  annotations:
    platform.example.com/source-revision: "7f31c0a9..."
    platform.example.com/build-id: "pipeline-1842"
    platform.example.com/release-id: "payments-2026.12.02-3"
    platform.example.com/config-revision: "b2e6d8f1..."
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
      annotations:
        platform.example.com/source-revision: "7f31c0a9..."
        platform.example.com/build-id: "pipeline-1842"
        platform.example.com/release-id: "payments-2026.12.02-3"
        platform.example.com/config-revision: "b2e6d8f1..."
    spec:
      containers:
        - name: api
          image: registry.example.com/payments/api@sha256:<digest>
~~~

Commit/build/release values are illustrative. Attach metadata to the Pod template so metadata updates trigger a new rollout and new Pods carry the corresponding release context. Annotations suit lookup metadata not used for selection; reserve labels for selection/filtering attributes with controlled cardinality.

Do not let one controller overwrite another controller's annotations. Pick one authoritative source per field and clarify whether CI, the GitOps controller, or an admission mutation is responsible for adding metadata.

## 14. Deployment Revisions Are Not Source Revisions

The Deployment controller creates a new ReplicaSet whenever the Pod template changes. Kubernetes assigns a revision number to track Deployment rollout history. Revisions increment on Pod template changes and are not Git commit SHAs.

Example:

~~~bash
# View rollout history
kubectl rollout history deployment/payments-api -n payments-prod

# Inspect a specific revision
kubectl rollout history deployment/payments-api -n payments-prod --revision=7

# View ReplicaSets and replica counts
kubectl get replicasets -n payments-prod -l app=payments-api

# View Deployment generation and rollout status
kubectl get deployment payments-api -n payments-prod -o wide
kubectl rollout status deployment/payments-api -n payments-prod
~~~

A Deployment revision can be triggered by changing an image, environment variable, resource limit, annotation, or any Pod template field. To find the source commit, inspect annotations/provenance/release records associated with that revision.

## 15. Verifying Images in Pod Specs and Runtime

Check at least two layers:

1. The Pod spec shows the image reference requested by Kubernetes.
2. Container status shows the `imageID` reported by the runtime after pulling/resolving.

Command to inspect Deployment image:

~~~bash
kubectl get deployment payments-api -n payments-prod \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="api")].image}'
~~~

Command to inspect Pod image and `imageID`:

~~~bash
kubectl get pods -n payments-prod -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
~~~

Inspect further with `describe`:

~~~bash
kubectl describe pod <pod-name> -n payments-prod
~~~

If Pods include init containers or sidecars, inspect images for all containers, not only the primary container. For multi-replica workloads, inspect individual Pods because a rollout may be in a mixed-version state.

## 16. Verifying GitOps Revisions and Reconciliation Status

Commands vary by tool:

~~~bash
# Argo CD: inspect application, sync revision, and health
argocd app get payments-prod

# Flux: inspect Kustomization status
flux get kustomizations -A

# Inspect GitOps API objects if cluster runs Flux
kubectl get kustomizations.kustomize.toolkit.fluxcd.io -A
~~~

Argo CD/Flux commands work only when the corresponding CLI, access permissions, and controllers are installed. Record the exact commit/revision reported by the controller rather than just a branch name like `main`, as branches continue moving.

If the controller reports `OutOfSync` or `Reconciling`, inspect the specific diff. If it reports `Synced` while workloads remain outdated, check controller ownership, field managers, rollout strategy, and Pod readiness.

## 17. Creating a Unified Release Record

A unified release record connects scattered evidence across Git, CI, registries, GitOps, and clusters. Example structure:

~~~yaml
release:
  service: payments-api
  environment: production
  release_id: payments-2026.12.02-3
  source:
    repository: https://git.example.com/platform/payments-api
    commit: 7f31c0a9...
  build:
    pipeline: ci/payments-api
    run_id: pipeline-1842
    builder_identity: ci-release-builder
  artifact:
    image: registry.example.com/payments/api
    digest: sha256:0123456789abcdef...
    sbom: registry.example.com/payments/api-sbom@sha256:...
    provenance: registry.example.com/payments/api-attestation@sha256:...
    signature_verified: true
  configuration:
    repository: https://git.example.com/platform/cluster-config
    commit: b2e6d8f1...
    path: clusters/prod/payments
    chart_version: 4.3.0
  deployment:
    cluster: prod-ap-southeast
    namespace: payments-prod
    name: payments-api
    revision: "7"
  verification:
    rollout_complete: true
    ready_replicas: 3
    runtime_image_digest_verified: true
~~~

This is an illustrative template. Real records should be generated automatically from CI, the registry, the GitOps controller, and the Kubernetes API. Do not let users arbitrarily overwrite provenance fields; each field needs an authoritative data source and timestamp.

## 18. Tracking Releases in Logs, Metrics, and Traces

At startup, applications can emit version metadata into:

- Structured logs: service, environment, release ID, source revision, and build ID.
- Distributed traces: resource attributes or service tags.
- Metrics: version labels only when cardinality is strictly controlled.
- Health/info endpoints: non-sensitive version, commit, and build ID.
- Dashboards: desired release, observed Pod versions, and rollout status.

Avoid attaching high-churn commit SHAs, Pod UIDs, request IDs, or release IDs to every metric if doing so creates high cardinality. Store detailed versions in logs/traces or metadata inventories; keep metric label sets bounded.

After deployment, check traces from live requests to confirm which Pods served traffic and their corresponding release metadata. Inspecting the Deployment spec alone does not prove traffic reached the new Pods.

## 19. Distinguishing Desired State, Observed State, and Served Version

Three states to compare:

| State | Data Source | Meaning |
|---|---|---|
| Desired | GitOps commit and object spec in API | Version the system intends to run |
| Observed | ReplicaSet, Pod status, and runtime `imageID` | Container version actually created and running |
| Served | Endpoints/traces/logs or version endpoint via live traffic | Version actually serving requests |

During a rolling update, both old and new Pods can coexist. Services may send traffic to both as long as they are Ready. If mixed versions are not permitted, use an appropriate rollout/canary strategy and verify traffic routing.

## 20. Promotion Across Dev, Staging, and Production

A promotion workflow can follow:

1. CI builds the image from a reviewed source commit.
2. Tests and scans run against the image.
3. SBOM, provenance, and signatures are generated.
4. Artifact is pushed and digest recorded.
5. That digest is deployed to dev.
6. Integration, contract, performance, and security tests execute.
7. A pull request updates the digest in staging configuration.
8. After approval, the same digest is promoted to production configuration.
9. The GitOps controller syncs the configuration commit.
10. Pod `imageID`, readiness, synthetic checks, and business metrics are verified.

Never rebuild the image when promoting across environments. Update only necessary environment configs and record separate config revisions. If a rebuild is required for a security patch or dependency update, treat it as a new artifact with a new digest and release record.

## 21. Controlling Configuration and Secret Changes

ConfigMaps, Helm values, Kustomize overlays, and external configuration can alter application behavior even when the image does not change.

To maintain traceability:

- Store config sources in Git and record applied commits.
- Attach checksums/config revisions to Pod templates when configuration changes must trigger rollouts.
- For Secrets, record safe secret references/version IDs, never secret values.
- Record feature flag/config service revisions if they influence runtime behavior.
- Audit who changed configurations and who approved them.
- Distinguish volume-mounted configs from environment-injected configs; runtime reload behavior differs.

A projected Secret volume can be updated on disk by kubelet, yet the application must re-read the file to pick up new values. Environment variables do not update inside running processes; new Pods must generally be created to load updated values.

## 22. Rollback Must Restore Both Image and Configuration

Rolling back only the image while keeping newer configuration may fail to return the application to its pre-release state. Record pairs of:

- Image digest and release ID.
- Config repo commit/chart version/overlay.
- Secret reference versions if credentials changed.
- Database schema migration state.
- Feature flag states if relevant.

On rollback, restore the corresponding config commit and redeploy the previous digest. Check database migration compatibility: destructive migrations may not roll back safely merely by running the older image.

In GitOps, rollback typically means reverting the config commit or creating a new commit pointing to the prior digest/config. Do not edit objects directly with `kubectl` only for the GitOps controller to immediately reconcile them back.

## 23. Investigating When Running Images Do Not Match Desired Release

Investigation steps:

1. Record namespace, Deployment, Pod, node, and failure timestamps.
2. Read the image reference in the Deployment spec.
3. Inspect ReplicaSet revisions and Pod template annotations.
4. Read the image reference and `imageID` of each Pod.
5. Cross-check digests against the registry and release record.
6. Check source commit/build ID in provenance.
7. Check GitOps sync revision and config diff.
8. Inspect rollout status, readiness, old replicas, and events.
9. Check traffic routing and traces to see which Pods serve requests.
10. Determine whether sidecars/init containers or config/feature flags differ.

Common root causes:

- Deployment has not been synced by GitOps yet.
- Old Pods remain Ready during an ongoing rolling update.
- An image tag was overwritten in the registry.
- A node failed to pull the new image and Pods still run the old image.
- CI built from a dirty workspace or wrong commit.
- GitOps repo points to the right digest while an environment overlay uses wrong values.
- Admission policies or image pull errors prevent new Pods from being created.
- Another controller overwrote the image or Pod template.
- Runtime `imageID` shows a child manifest digest of a multi-arch image.

## 24. End-to-End Investigation Commands

~~~bash
# Source repository: inspect commit and working tree state
git rev-parse HEAD
git status --short

# Kubernetes: desired image in Deployment
kubectl get deployment payments-api -n payments-prod \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="api")].image}'

# Kubernetes: rollout history
kubectl rollout history deployment/payments-api -n payments-prod

# Kubernetes: ReplicaSet revisions
kubectl get replicasets -n payments-prod -l app=payments-api

# Kubernetes: image spec and runtime imageID per Pod
kubectl get pods -n payments-prod -l app=payments-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'

# Kubernetes: annotations and template metadata
kubectl get deployment payments-api -n payments-prod -o yaml

# Kubernetes: rollout status and events
kubectl rollout status deployment/payments-api -n payments-prod
kubectl get events -n payments-prod --sort-by=.lastTimestamp

# Argo CD or Flux: run corresponding CLI only if installed
argocd app get payments-prod
flux get kustomizations -A
~~~

Run Git commands inside the source repository. `kubectl` commands require the right context and permissions; verify the target cluster before reading or operating on production. Argo CD/Flux commands are optional depending on the GitOps tool in use.

## 25. Ensuring Integrity of the Traceability Chain

The traceability chain can be falsified if user-supplied metadata goes unverified. Ensure:

- Image digests and provenance are signed by a trusted builder identity.
- Pipeline definitions and workflow edit permissions are protected.
- Protected branches/reviews guard both source and GitOps repositories.
- Artifacts are stored by digest with appropriate registry retention.
- Signatures/provenance are verified prior to admission allowing deployment.
- Changes to Deployments, ConfigMaps, Secret references, and RoleBindings are audited.
- Release records are protected from unauthorized edits or deletion.
- Clocks are synchronized across Git, CI, registries, clusters, and observability.
- Log/audit access controls prevent releasers from erasing evidence.

Metadata in annotations aids lookup rather than providing cryptographic proof. To prove origin, require signatures/attestations verified against a trust policy.

## 26. Testing Traceability in Pipelines

Every release should verify the chain:

1. Commit SHA in the pipeline matches the approved commit.
2. Build record reflects the expected builder identity and workflow.
3. Image digest in the registry matches the digest emitted by the pipeline.
4. SBOM and provenance reference that exact digest.
5. Signature validates against the expected trust root.
6. GitOps config commit points to that exact digest.
7. Controller reports syncing that exact config revision.
8. Deployment Pod template carries source/build/release/config metadata.
9. Pod runtime `imageID` corresponds to the released image digest.
10. Synthetic requests/traces prove the new version is serving.

If any step lacks evidence, flag the release as insufficiently traceable and handle per policy before expanding production traffic.

## 27. Common Anti-Patterns

| Anti-Pattern | Risk | Remedy |
|---|---|---|
| Relying only on mutable tags like `latest` | Unknown actual image content | Pin digests |
| Rebuilding images per environment | Artifacts differ despite identical source | Build once, promote the same digest |
| Recording only application version | Cannot trace to commit or build | Store commit SHA, build ID, and digest |
| Treating Deployment revision as Git commit | Broken source correlation | Store source/config revisions separately |
| Omitting GitOps sync revision | Unknown which config was applied | Capture revision from the controller |
| Inspecting only Deployment spec | Old Pods may still serve traffic | Check ReplicaSets, Pod `imageID`, and traffic |
| Putting Secrets into annotations/logs | Credential exposure | Store only safe references/version IDs |
| Trusting unverified user-declared metadata | Origin cannot be proven | Use signed provenance and admission verification |
| CI and GitOps editing live objects | Drift and reconcile loops | Make GitOps the desired-state source |
| Omitting SBOM/provenance | Difficult dependency risk assessment | Generate and retain digest-bound evidence |
| Omitting config revisions | Rolling back image leaves incompatible config | Roll back both image and config via release record |

## 28. Checklist for a Traceable Release

**Source and build**

- Repository and full commit SHA recorded?
- Clean working tree and explicit submodule revisions?
- Build ID, builder identity, and pipeline definition stored?
- Test/scan reports linked to commit and artifact?

**Artifact**

- Image referenced by digest?
- Immutable tag policy enabled, or tags not used as sole identifiers?
- Appropriate OCI labels for source/revision/version?
- SBOM and provenance generated and bound to digest?
- Signature signed and verified against trust policy?

**Configuration and deployment**

- Config repo commit, chart version, and overlay recorded?
- GitOps controller synced the right revision?
- Deployment/Pod template carries release metadata?
- Pod image spec and runtime `imageID` reconciled?
- All replicas and sidecars/init containers running the right version?

**Runtime and operations**

- Rollout completed and Pods Ready?
- Service/EndpointSlice/traffic routing to the right Pods?
- Logs/traces/metrics include release metadata?
- Rollback specifies matching image digest and config revision?
- Release record contains no Secrets and is auditable?

## 29. Key Takeaways

- Release traceability must connect source commit, build run, image digest, config commit, GitOps sync, Deployment revision, Pod, and runtime `imageID`.
- Commit SHA, application version, build ID, image tag, image digest, and Deployment revision are distinct identifiers.
- Image tags can change; digests are the content identifiers suited for cross-environment promotion.
- Multi-architecture images have distinct index digests and manifest digests; account for this when comparing `imageID`.
- SBOMs describe artifact composition; provenance describes source and build process; signatures establish trust.
- GitOps config revisions are independent of source revisions and must be tracked separately.
- Deployment revisions are not source commits; runtime `imageID` and traffic observation verify actual running Pods.
- Annotations aid lookup but do not replace signed attestations.
- Rollbacks must consider images, configs, Secret references, feature flags, and database migrations.
- Traceability should be tested automatically in pipelines and verified with runtime evidence.

A release is truly traceable only when operations teams can start from a live request or running Pod and trace backward to the exact image digest, build pipeline, source commit, and applied configuration—and prove that every piece of evidence belongs to the same release.
