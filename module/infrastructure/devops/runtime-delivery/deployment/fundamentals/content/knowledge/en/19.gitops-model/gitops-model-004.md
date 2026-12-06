# Updating Package Identity in Deployment Configuration

In the GitOps model, configuration stored in Git describes the desired state of the system. When releasing a new application version, the team updates the package identity in the deployment configuration; the GitOps controller reads the change, reconciles against the actual state, and brings the environment to the declared state.

This approach creates a traceable path from the built artifact to the running version. Instead of specifying only a mutable tag such as `latest`, configuration should reference a deterministic package identity, typically including the registry, repository, and immutable digest. Pull requests (PRs), reviews, commits, and reconciliation statuses become evidence for release decisions.

In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, updating package identity is a key operation connecting CI with GitOps-based CD. CI builds and validates the artifact; a Git configuration change specifies which artifact is permitted to run; the GitOps controller applies the configuration; observability confirms that the exact digest is deployed and workloads are ready.

## 1. What Is Package Identity?

Package identity is the information that uniquely identifies the exact software package being deployed. Depending on artifact type, identity can be:

- OCI container image: registry, repository, and image digest.
- Helm chart: chart name, version, and OCI digest or controlled repository.
- Application package: package name, version, and checksum.
- Binary or archive: controlled artifact URL paired with a checksum.
- Manifest bundle or package: content version, revision, and digest.

For a container image, a reference looks like:

~~~text
registry.example.com/platform/orders-api@sha256:0123...cdef
~~~

The part before `@` identifies the repository; the part after is the digest of the manifest or image index content. The digest ensures the reference points to the exact published content. Even if a tag is moved to different content, the digest reference still points to the original artifact.

### Distinguishing Tag, Version, and Digest

| Component | Example | Meaning |
|---|---|---|
| Repository | `registry.example.com/platform/orders-api` | Image storage location |
| Tag | `2.4.1` or `release-2026-12-02` | Human-readable label, can be mutable |
| Digest | `sha256:...` | Content-based identifier |
| Git commit | `a1b2c3d...` | Source configuration version |
| Chart version | `1.8.0` | Helm chart version |
| Chart digest | `sha256:...` | OCI chart content identifier |

Tags are useful for humans to recognize releases, but tags are not inherently immutable. A registry may allow re-pushing the same tag name. When reproducible deployments are required, pin by digest and retain the version/tag as lookup metadata.

### Application Identity May Span Multiple Artifacts

A release may include the application image, sidecars, init containers, Helm charts, and dependent packages. Identify every component that affects runtime. Pinning only the main image while leaving chart dependencies or sidecars on mutable tags can still cause deployment results to vary between reconciliations.

## 2. GitOps Keeps Deployment Configuration as the Source of Desired State

GitOps is an operating model where desired state is declared in Git and a controller inside the target environment continuously synchronizes actual state with the approved configuration.

Common principles:

- Deployment configuration is stored declaratively and versioned.
- Changes go through reviewed commits or PRs.
- The controller pulls configuration from a trusted source and reconciles.
- Actual state is compared against desired state.
- Drift is detected and handled according to policy.
- Git history provides a change audit trail and a basis for rollback.

Git is the source of desired state. The registry stores artifacts. The GitOps controller enforces desired state in the cluster or target environment. These three components have distinct roles and must be connected through a clear package identity.

~~~mermaid
flowchart LR
    A[Source code] --> B[CI build and test]
    B --> C[Publish artifact]
    C --> D[Digest, signature, provenance]
    D --> E[PR updates package identity in Git]
    E --> F[Review and merge]
    F --> G[GitOps controller]
    G --> H[Reconcile environment]
    H --> I[Runtime workload]
    I --> J[Verify digest and health]
~~~

CI does not need to write directly to the cluster to complete a deployment. In GitOps, CI typically builds the artifact and proposes a desired-state change; the controller is responsible for applying the change once Git is updated according to process.

## 3. Package Identity Update Workflow

A controlled release workflow can include:

1. CI checks out a specific source revision.
2. Runs tests, scans, and builds the artifact.
3. Publishes the artifact to the registry.
4. Obtains the digest from the publish result or registry.
5. Verifies signature, provenance, and SBOM per policy.
6. Opens a PR updating the package identity in the environment configuration.
7. Reviews the change content and artifact evidence.
8. Merges the approved commit.
9. The GitOps controller detects the new revision and reconciles.
10. Verifies that workloads are running the exact digest, readiness, and release metrics.

Every step must preserve the link across source revision, build, artifact digest, Git configuration, and runtime. Recording only a version string with no way to verify artifact content can break the chain of traceability.

### Why Should CI Update Git Instead of Deploying Directly?

When CI deploys directly via imperative commands, cluster state can change without a corresponding commit in desired state. The next reconciliation could overwrite that change, or operators may lose track of which configuration is authoritative.

A PR updating Git creates a change that can be reviewed, diffed, approved, audited, and reverted. It also clearly separates an artifact that has been built from an artifact accepted for an environment.

## 4. Pinning Images by Digest in Configuration

In Kubernetes manifests, the `image` field can hold a tag or a digest. Example using a digest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/platform/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

The digest in this example illustrates format only; projects must use the actual digest returned by the registry. Never fabricate or guess a digest.

When using a tag:

~~~yaml
image: registry.example.com/platform/orders-api:2.4.1
~~~

Tags make versions easier to read, but reliability depends on registry policy. If a tag can be overwritten, two clusters reconciling the same commit at different times may pull different content. Pinning digests eliminates this ambiguity.

### Tags and Digests Can Be Stored Together

Some systems store the version/tag in metadata for display while keeping the digest in the `image` field for deployment:

~~~yaml
metadata:
  annotations:
    delivery.example.com/release-version: "2.4.1"
    delivery.example.com/source-revision: "a1b2c3d"
spec:
  template:
    spec:
      containers:
        - name: orders-api
          image: registry.example.com/platform/orders-api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Annotations are metadata for traceability; runtime still pulls content by digest. Avoid storing conflicting values, such as an annotation stating `2.4.1` while the digest belongs to a different build.

## 5. Updating Images via Kustomize

Kustomize can manage image references inside each environment's overlay. A base declares the shared workload; the production overlay specifies the exact image to deploy.

Example configuration:

~~~yaml
# overlays/production/kustomization.yaml
resources:
  - ../../base

images:
  - name: registry.example.com/platform/orders-api
    newName: registry.example.com/platform/orders-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

This allows changing only the package identity in the production overlay while keeping the base structure shared. Check the Kustomize version and configuration schema used by the repository; syntax and rendering output must be verified via build output.

### Avoid Editing the Wrong Overlay

A repository may contain dev, staging, production, and region-specific overlays. The pipeline must target the exact file corresponding to the chosen release target. Avoid global find-and-replace on image strings across the entire repository, as it can update the wrong environment or component.

Before merging, check rendered manifests:

- Each container's image has the exact digest.
- No mutable tags remain on components that should be pinned.
- Namespaces, replicas, resources, and policies were not altered unexpectedly.
- Only the target overlay was updated.
- The diff reflects the newly built artifact accurately.

## 6. Updating Images via Helm Values

With Helm, the application's package identity typically lives in values consumed by the chart.

Example values:

~~~yaml
image:
  repository: registry.example.com/platform/orders-api
  digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  pullPolicy: IfNotPresent
~~~

The chart template can construct the image reference from `repository` and `digest`:

~~~yaml
image: "{{ .Values.image.repository }}@{{ .Values.image.digest }}"
~~~

This is an illustrative layout; charts may use different structures. Verify that the template renders into the exact `image@digest` string before updating an environment.

### Chart Package Identity vs. Application Image Identity

These two identities are not the same:

- Chart version identifies the templates and Kubernetes resource rendering logic.
- Chart digest identifies the exact packaged chart content.
- Image digest identifies the container content being run.

You can update an image digest without changing the chart version if templates did not change. Conversely, a chart may change deployment configuration even when the image stays the same. Release records should store both whenever both chart and image are deployment inputs.

### Pinning Chart Dependencies

If a chart declares dependencies, pin versions and verify dependency artifacts. Avoid broad version constraints or mutable repositories without policy controls. If a dependency changes unexpectedly, the same chart version can render differently depending on resolution.

## 7. Promoting Artifacts Across Environments

A key principle is building once and promoting the same artifact across environments. Do not rebuild source separately for staging and again for production if the goal is to deploy the exact tested content.

Example flow:

- CI builds the image and obtains digest D.
- The dev overlay references digest D.
- After tests pass, the staging overlay is updated with the same digest D.
- The production overlay is updated with the same digest D after approval.
- Runtime in each environment is checked to confirm it is running D.

Promotion can use the same digest with different environment configurations. Secrets, endpoints, replicas, and resource limits should not be baked into the image; they are managed per environment.

### Do Not Rebuild During Promotion

If staging runs digest D1 while production is rebuilt as D2 from the same commit, the two environments are no longer running the same artifact. Dependency resolution, base images, build timestamps, or toolchains can make the contents differ.

If a rebuild is necessary for security or policy reasons, that creates a new artifact with a new digest and must go through corresponding verification before promotion.

### Tracking the Release Manifest

A release manifest or metadata record can capture:

- Source commit.
- Build run ID.
- Artifact repository and digest.
- Display image tag.
- Signature/provenance reference.
- SBOM reference.
- Chart version/digest.
- Config commit.
- Promoted environments.
- Test results and approvals.

Not every piece of metadata needs to live inside manifests running in the cluster; it can be stored in a release record or metadata system with stable links.

## 8. Creating PRs to Update Package Identity

A PR is the review boundary between a built artifact and an artifact accepted for deployment.

The PR should show:

- Target service and environment.
- Old and new image/chart package identities.
- Full digest.
- Source revision and CI run.
- Test, scan, and provenance verification results.
- Modified configuration files.
- Expected impact and rollback plan.
- Any other configuration changes, if present.

### Reviewing the Diff

Reviewers should verify:

1. The new digest comes from a trusted registry.
2. The artifact ties back to a tested source revision.
3. Signatures and provenance satisfy policy.
4. The PR changes only package identity or explicitly stated configurations.
5. Overlay/namespace matches the target environment.
6. No secrets are committed.
7. No chart dependencies or sidecars changed unintentionally.
8. The old rollback digest remains available in the registry.

An automated PR still requires appropriate policy review. Automating PR creation does not mean bypassing controls.

## 9. GitOps Reconciliation After Merge

After a commit is merged, the GitOps controller observes the repository or receives a change notification, fetches the new revision, and reconciles cluster state.

A reconciliation cycle may:

1. Fetch or check out the configured revision.
2. Render manifests/Helm charts.
3. Compare desired state against live state.
4. Create or update resources.
5. Monitor health and readiness per policy.
6. Report sync/reconcile status.
7. Continue watching for drift.

Merging a commit only proves that desired state changed in Git. It does not by itself prove the controller applied it successfully or that every Pod is running the right digest.

### States to Distinguish

| State | Meaning |
|---|---|
| PR merged | Configuration change accepted into Git |
| Revision observed | Controller has seen the new commit |
| Reconcile applied | Controller has applied the configuration |
| Workload ready | Instances/Pods meet readiness conditions |
| Runtime verified | Actual image digest matches desired state |
| Release accepted | Technical and business gates passed |

Depending on the controller, state names and reporting mechanisms vary. Use the statuses corresponding to your platform, and do not equate `Synced` with "application healthy."

## 10. Verifying Runtime Is Running the Right Digest

After reconciliation, verify both the digest in configuration and the digest of the image actually pulled and run.

In Kubernetes, a Pod's `spec` field may display the desired image reference; container `status` has `imageID` reported by the runtime. Understand how the runtime formats `imageID`, especially with multi-architecture image indexes, because the value can differ from how the digest appears in the top-level manifest.

Checks to perform:

- Deployment/StatefulSet/DaemonSet has the desired image reference.
- A new ReplicaSet was created from the new template.
- New Pods pulled the image and are Ready.
- Container `imageID` corresponds to the expected artifact per registry/runtime semantics.
- No old Pods remain beyond the allowed rollout window.
- No `ImagePullBackOff` or admission errors occurred.
- Post-deploy smoke tests and metrics pass.

Do not compare only tags in the Pod spec. If a tag can be mutated, the spec will still display the same tag even if registry content was replaced.

### Image Index and Multi-Architecture

An image digest may point to an OCI index containing manifests for multiple CPU architectures. Runtimes on `amd64` and `arm64` pull different child manifests from the same index digest. This is normal behavior if the index was built and verified properly.

When verifying, distinguish the index digest from the platform-specific manifest digest. Release records should preserve the promoted index digest, and verification tools should understand the relationship between the two digest levels.

## 11. Verifying Provenance, Signatures, and SBOMs

A digest identifies artifact content, but by itself does not prove who built the artifact or which source it came from. Combine digests with supply chain evidence.

### Signature

Signatures verify that an artifact was signed by a trusted identity and its content was not altered after signing. Admission policies or pipelines can reject artifacts lacking valid signatures.

### Provenance

Provenance records the origin and build process of an artifact, such as source repository, commit, builder identity, build parameters, and materials. Policies can require production artifacts to come from approved workflows and reviewed source revisions.

### SBOM

A Software Bill of Materials lists the software components inside an artifact. SBOMs help evaluate dependencies, licenses, and vulnerabilities against policy.

A verification chain can:

1. Obtain the digest from publish output.
2. Fetch or query the signature and provenance attached to that digest.
3. Verify the signer/builder identity.
4. Check source revision and build workflow.
5. Check SBOM and vulnerability policies.
6. Attach evidence to the PR or release record.
7. Allow merge/reconciliation only when policies pass.

Do not check only tag names or self-reported metadata from the builder. Evidence must be bound to the digest.

## 12. Registry Management and Artifact Pull Availability

A configuration with the right digest can still fail to deploy if the registry is unavailable or the cluster lacks pull permissions.

Check:

- The repository exists and the digest is accessible.
- Registry retention does not delete artifacts currently deployed or needed for rollback.
- Image pull identities follow least privilege.
- Network/DNS/TLS from the cluster to the registry works.
- Rate limits and caches/mirrors have capacity.
- Multi-region replication has completed if clusters run in other regions.
- Artifacts are not quarantined or blocked by policy.

Do not delete old tags/digests immediately after promotion. Rollback depends on being able to pull the previous artifact. Retention policies should preserve running artifacts and releases within the rollback window.

## 13. Package Identity Changes and Rollout Strategy

The GitOps controller applies the new manifest, while the rollout strategy is executed by the Kubernetes controller, deployment controller, or another delivery mechanism.

With a Deployment rolling update:

- Updating the image digest changes the Pod template.
- Kubernetes creates a new ReplicaSet.
- New Pods start and run readiness checks.
- Traffic shifts according to Service/endpoint readiness.
- Old replicas scale down per strategy.

Configure `maxSurge`, `maxUnavailable`, readiness, startup, and termination grace periods appropriately. A successful GitOps sync does not mean the rollout met SLOs.

With canary or progressive delivery, the new package identity can be rolled out to a small subset first. The controller or delivery controller shifts traffic based on metrics and policies. Canary configuration must bind to a specific digest so you know precisely which artifact is under test.

## 14. Rollback via Git Changes

In GitOps, rollback is typically reverting the commit that updated package identity or creating a new commit restoring the previous digest. The controller reconciles the new desired state.

Example:

- Commit A: image digest D1.
- Commit B: updates to digest D2.
- D2 causes errors.
- Revert B or create commit C referencing D1 again.
- The controller applies D1 and the workload rolls out again.

This keeps Git history aligned with desired state. Rollback still requires checking schema, message, and data compatibility; returning to an old digest cannot automatically undo breaking migrations.

### Why Not Edit the Cluster Directly?

An imperative command changing an image in the cluster without updating Git creates drift. The controller can return the cluster to the digest declared in Git, overwriting the direct edit.

During emergencies, direct edits may be permitted by policy as a temporary measure, but they must be recorded, synchronized back into desired state in Git, and verified to have no remaining drift after recovery.

### Rollback Commits vs. Forward Fixes

Rollback via Git works when the previous artifact remains compatible with current data state. If schemas or events have changed incompatibly, a forward fix or bridge version may be required. Rollback decisions must rely on a compatibility matrix, not merely whether the old digest still exists.

## 15. Drift Detection and Out-of-Band Edits

Drift happens when actual state differs from desired state in Git. Causes can include:

- An operator editing a resource directly.
- Another controller changing a field.
- An admission webhook mutating a resource.
- An HPA modifying the replica count.
- Secrets/configs managed by a separate system.
- An imperative tool updating the image.
- The controller not reconciling or losing permissions.

Not all differences are errors. Some fields are designed to be managed by other controllers. Define clear ownership and ignore policies.

For package identity, if the actual image differs from the digest declared in Git, investigate:

1. Did someone modify the workload directly?
2. Is the GitOps controller actively reconciling?
3. Is the resource managed by another controller?
4. Are old Pods still within the rollout window or past the deadline?
5. Did an admission policy rewrite the image?
6. Is the registry/runtime displaying a different digest due to multi-arch?

Do not disable drift detection just to turn statuses green. Classify drift, identify owners, and restore desired state or update Git through proper workflow.

## 16. Automated Package Identity Updates

Some tools can detect new image tags and propose Git updates. Automated workflows should open PRs rather than pushing straight to a production branch if policy requires review.

Apply guardrails:

- Watch only approved registries/repositories.
- Accept only tags matching version conventions.
- Fetch actual digests and verify signatures/provenance.
- Do not automatically upgrade production without passing promotion gates.
- Generate PRs with clear diffs and CI evidence.
- Avoid bundling unrelated image updates into hard-to-review PRs.
- Use concurrency controls to prevent competing PRs from editing the same file.

### Update Bots and Git Write Permissions

Bots need least-privilege permissions to open PRs or update automated branches. Do not grant repository admin rights or direct deploy permissions unnecessarily. Bot tokens must be managed via a secret manager with expiration and auditing.

Automating package identity updates does not shift review responsibility. Service owners still need to confirm the artifact and target environment align with release plans.

## 17. End-to-End Example: Promoting orders-api from Staging to Production

Suppose CI builds `orders-api` from source commit `8f31c2a` and publishes the image to the registry. The registry returns digest D.

**Build and verify:** CI runs unit/integration tests, scans the image, generates an SBOM, signs the artifact, and emits provenance. Results are bound to D and the source commit.

**Staging:** A PR updates the staging overlay to `image@D`. After merging, the GitOps controller reconciles. The pipeline verifies Pod Ready status, runtime image identity matching D, and passing smoke tests.

**Production PR:** A bot creates a PR replacing the current production digest `D-old` with `D`. The PR records source commit, digest, build run, test results, signature/provenance, and staging verification. Reviewers inspect the diff and rollback plan.

**Reconcile production:** After merging, the controller observes the new commit, renders manifests, and applies the Deployment. Rolling update creates new Pods. The pipeline tracks the rollout and verifies runtime digests.

**Release verification:** Smoke tests over production routes, monitoring error rate, p95 latency, database connections, and business metrics within a defined window.

**Hypothetical rollback:** If D causes errors, the team creates a revert commit restoring desired state to `D-old`. The controller reconciles and rolls back to the previous artifact. The team verifies `D-old` is compatible with the current schema/data beforehand.

The evidence chain spans source commit, build, digest, PR, Git commit, reconcile revision, and runtime image identity. Thus, the team can trace the running version back to the approved artifact and configuration change.

## 18. Common Pitfalls

- **Using a mutable tag as the sole identity:** the same Git commit can pull different image content next time.
- **Rebuilding on promotion:** staging and production run different artifacts despite sharing the same source revision.
- **Pinning only the main image:** sidecars or init containers still use unspecified tags.
- **Updating the wrong overlay:** production receives a digest meant for staging or vice versa.
- **PRs lacking provenance:** reviewers do not know which source built the artifact.
- **Treating merge as deployment complete:** the controller may not have reconciled yet or workloads may not be Ready.
- **Checking only the Pod spec:** failing to verify runtime image identity.
- **Not retaining old digests in the registry:** rollback cannot pull the previous artifact.
- **Editing the cluster directly without updating Git:** the controller reverts state back to the old desired state.
- **Ignoring chart dependencies:** the same chart reference can resolve different dependencies.
- **Confusing chart digest and image digest:** release records fail to identify the full package.
- **Not verifying multi-arch digests:** mistakenly comparing an index digest against a platform manifest digest.
- **Over-privileged bots:** automation bugs can alter every environment.
- **Rolling back only the image:** overlooking changed schemas, messages, and data.

## 19. Checklist for Updating Package Identity in GitOps

### Artifact

- [ ] Artifact is built from a deterministic source revision.
- [ ] Registry returns the actual digest and the digest is recorded in the release record.
- [ ] Image/chart/package identity is pinned to appropriate immutable content.
- [ ] Signatures, provenance, and SBOMs are verified against policy.
- [ ] Secondary images and chart dependencies are also pinned/identified.
- [ ] Old artifacts are retained within the rollback window.

### Git configuration

- [ ] PR updates the correct overlay/environment.
- [ ] Diff includes only package identity and explicitly explained changes.
- [ ] Rendered manifests contain the exact digest.
- [ ] Tag/version metadata does not conflict with the digest.
- [ ] No secrets or credentials exist in Git.
- [ ] Reviews and approvals satisfy policy.

### Reconciliation and runtime

- [ ] GitOps controller has observed the exact commit.
- [ ] Reconcile/apply completed.
- [ ] Workload rollout and readiness passed.
- [ ] Runtime image identity matches the desired artifact.
- [ ] No lingering drift or old Pods beyond the allowed window.
- [ ] Smoke tests and SLO/business guardrails passed.

### Promotion and recovery

- [ ] Staging and production promote the exact same verified digest.
- [ ] Production target and approvals are clearly defined.
- [ ] Rollback commit/revert path is prepared.
- [ ] Old digest remains pullable.
- [ ] Database/message compatibility for rollback has been evaluated.
- [ ] Release record links source, artifact, Git, and runtime.

## Conclusion

In GitOps, updating package identity means modifying desired state in Git to specify precisely which artifact is allowed to run. CI builds and verifies the artifact; a PR places the digest into the right environment configuration; the GitOps controller reconciles; verification confirms the runtime is genuinely running the right package and meeting serving criteria.

Pinning by digest, promoting the same artifact across environments, reviewing diffs, verifying signatures/provenance, tracking reconciliation, and retaining old artifacts for rollback make releases reproducible and traceable. Git serves as the source of desired state, the registry holds package content, and runtime provides evidence of actual state; all three must align before marking a release complete.
