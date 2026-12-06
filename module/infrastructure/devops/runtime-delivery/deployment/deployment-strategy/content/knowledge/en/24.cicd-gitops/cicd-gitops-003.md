# Promoting the Same Verified Artifact Across Environments

A safe release must ensure that the artifact tested in an earlier environment is the exact artifact deployed in the next environment. If CI builds one image for Dev, rebuilds from the same source for Staging, and builds again for Production, the three environments may run different binaries despite recording the same Git commit. Differences in dependency resolution, build arguments, base images, timestamps, toolchains, or networking can cause bugs to appear only after promotion.

The core principle is **build once, verify the artifact, and then promote that exact artifact**. CI produces an immutable artifact and attaches a verifiable identity; testing, security scanning, and quality gates generate evidence for that identity; CD/GitOps only changes deployment state per environment without silently rebuilding binaries. Environment configuration, secrets, and policies may differ, but they must be managed explicitly and linked to the release record.

This lesson places that principle within CI/CD and GitOps workflows for Kubernetes or the cloud. The content applies to container images, packages, Helm charts, and related deployment artifacts; it also shows how to handle configuration, migrations, approvals, rollbacks, and audits as a single release moves through Dev, Staging, and Production.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why you should build once and promote the same artifact across environments.
2. Distinguish source commit, build, package version, image tag, digest, and deployment revision.
3. Design CI to produce immutable artifacts along with test reports, SBOMs, provenance, and signatures.
4. Verify artifacts prior to promotion using policies, scans, and attestations.
5. Separate binaries/artifacts from environment-specific configurations, secrets, and parameters.
6. Use GitOps to change desired state with reviews and audits.
7. Ensure Dev, Staging, and Production are sufficiently similar for test results to be meaningful.
8. Design promotion gates, approvals, rollbacks, and procedures for handling revoked artifacts.

## 1. Build Once, Promote Many

### 1.1. The Problem with Rebuilding in Each Environment

Suppose the same source commit `abc123` is built three times:

| Environment | Approach | Risk |
| --- | --- | --- |
| Dev | CI builds image `orders-api:dev` | Dependencies or base image may differ in the next build |
| Staging | Rebuilds from commit `abc123` as `orders-api:staging` | Binary is not guaranteed to match Dev even though source is the same |
| Production | Builds again as `orders-api:prod` | An artifact never tested under that exact identity may run in production |

The same source commit does not prove the same binary. Builds can depend on changing package registries, mutable base image tags, compilers/toolchains, build timestamps, generated code, environment variables, network downloads, or non-deterministic scripts. A build bug appearing only in Production might not be reproducible on the artifact tested in Staging.

### 1.2. Build-Once Workflow

A sound pipeline can execute:

1. Fetch source at an immutable commit.
2. Build the artifact in a controlled build environment.
3. Produce the image/package and compute its digest/checksum.
4. Run appropriate unit, integration, contract, security, and performance tests.
5. Generate an SBOM, provenance, and signatures/attestations.
6. Store the artifact in a registry/repository with appropriate permissions and retention.
7. Promote the exact verified digest to Staging and then Production.
8. Change environment configuration and desired state under review, without rebuilding the binary.

```mermaid
flowchart TD
    A[Immutable source commit] --> B[CI builds once]
    B --> C[Artifact + digest]
    C --> D[Tests, scans, SBOM, provenance, signature]
    D --> E{Artifact policy pass?}
    E -- No --> F[Reject / quarantine]
    E -- Yes --> G[Deploy Dev with same digest]
    G --> H[Smoke and integration gate]
    H --> I[Promote same digest to Staging]
    I --> J[Acceptance / security / performance gate]
    J --> K[Approval + GitOps change]
    K --> L[Promote same digest to Production]
    L --> M[Observe SLOs and business checks]
```

### 1.3. What Does "Same Artifact" Mean?

For container images, the strong identity is the OCI image digest, for example:

```text
registry.example.com/commerce/orders-api@sha256:0123456789abcdef...
```

A digest identifies the manifest/image content per registry standards; a tag such as `2.8.1`, `staging`, or `latest` is just a reference name that can be overwritten if the registry permits. Tags are useful for humans, but should not be the sole basis for identifying production artifacts.

For multi-architecture images, the promoted digest can be an OCI image index pointing to per-platform manifests. `linux/amd64` and `linux/arm64` nodes may run different child manifest digests even when referenced by a single verified index digest. When reconciling, record the declared index digest in the release record and verify that the platform manifest/`imageID` belongs to that index; do not assume the `imageID` string must be identical across all architectures.

For packages, use immutable package versions and checksums. For Helm charts, use chart package/version with checksum or OCI digest. For binaries, store checksums and build metadata. For static frontends, store the bundle artifact and file manifest/hashes. Every artifact type needs an identity matching its distribution format.

### 1.4. Artifact and Deployment Configuration Are Two Different Things

Promoting the same artifact does not mean every configuration value must be identical. For example:

- Dev uses the Dev database endpoint; Production uses the Production database endpoint.
- Staging uses a payment sandbox; Production uses the real payment provider.
- Replica counts, resource requests/limits, and autoscaling vary by capacity.
- Secrets, certificates, and identity bindings are specific to each environment.
- Feature flags may be enabled per cohort or environment.

These differences must be managed as versioned, reviewed, and audited deployment configuration. Do not bake secrets or environment URLs into binaries, forcing image rebuilds for each environment.

## 2. Distinguishing Source, Build, Artifact, and Deployment

### 2.1. Identities to Track

| Concept | Meaning | Example |
| --- | --- | --- |
| Source revision | State of committed source code | Git SHA `abc123...` |
| Build ID | One execution of the build pipeline | `build-2026-0421` |
| Artifact version | Human-readable name/version | `orders-api:2.8.1` |
| Artifact digest | Immutable content identity | `sha256:...` |
| Provenance | Evidence of which source/build created the artifact | Builder, source, parameters, timestamp |
| SBOM | Inventory of components/dependencies in the artifact | Package, version, license |
| Deployment revision | A change to desired state/workload | Kubernetes Deployment revision or GitOps commit |
| Release ID | Cross-environment release identifier | `rel-2026-04-21-03` |

One source commit can have multiple build IDs; one build can produce multiple artifacts; one artifact digest can be deployed multiple times with different configs; one Deployment revision can change without changing the image. The release record must link these identities.

### 2.2. Tags Do Not Replace Digests

Example:

```yaml
image: registry.example.com/commerce/orders-api:2.8.1
```

If the registry allows overwriting tags, the manifest above could point to a different image on a subsequent pull. When exact pinning is required, declare the digest:

```yaml
image: registry.example.com/commerce/orders-api@sha256:0123456789abcdef...
```

You can keep the tag in annotations or release metadata for readability, but production workloads should deploy verified digests or use an admission policy verifying that tags resolve to allowed digests.

### 2.3. Linkable Build Metadata

A build record should at minimum include:

- Repository and source commit.
- Builder identity and pipeline definition/version.
- Non-secret build parameters.
- Base image digest and dependency lockfile.
- Artifact digest and package version.
- Test reports, scan reports, and SBOM.
- Provenance/attestations and signatures.
- Build timestamp and build environment.

Do not place tokens, passwords, private keys, or secret build arguments into provenance/logs. If builds require credentials, use secret mounts/short-lived identities and avoid storing secret values inside image layers.

## 3. Producing Reproducible and Verifiable Artifacts

### 3.1. Controlling Build Inputs

To reduce variance between builds:

- Pin base images by digest instead of mutable tags.
- Use lockfiles for dependencies and package managers.
- Pin compiler, SDK, builder image, and plugin versions.
- Avoid downloading unpinned dependencies directly from uncontrolled URLs.
- Store generated artifacts or clearly define the generation process.
- Control build arguments and environments affecting output.
- Restrict network access during builds when possible.
- Use a versioned builder pipeline with clear permissions.

Reproducible builds mean recreating the exact same output from the same inputs under defined conditions. Not all toolchains produce bit-for-bit deterministic binaries by default; test and configure if reproducibility is required. Even so, build-once/promote-same-digest still ensures environments receive the same verified artifact even when builds are not fully deterministic.

### 3.2. Multi-Stage Container Builds

Illustrative Dockerfile example:

```dockerfile
FROM golang:1.24@sha256:<pinned-builder-digest> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/orders-api ./cmd/orders-api

FROM gcr.io/distroless/static-debian12:nonroot@sha256:<pinned-runtime-digest>
COPY --from=build /out/orders-api /orders-api
USER nonroot:nonroot
ENTRYPOINT ["/orders-api"]
```

Digests in the example are placeholders and must be replaced with verified digests from a real registry. Multi-stage builds keep the toolchain in the build stage and place only the needed binary/runtime into the final image. Do not copy `.env`, credentials, kubeconfigs, or temporary build files into the final image.

### 3.3. Artifacts Should Not Contain Environment Configuration

Do not create `orders-api-dev`, `orders-api-staging`, and `orders-api-prod` differing only in endpoints or secrets. That produces three different digests and breaks the principle of promoting the same artifact.

Instead, read config from environment variables, mounted configs, secret managers, or service discovery. Startup schema/config validation is needed to detect missing keys or invalid values before receiving traffic.

### 3.4. Separating Build-Time and Runtime Configuration

Build-time configuration can affect artifact content: compiler flags, compile-time features, dependency selection, or static frontend public API base URLs baked into bundles. If these values change by environment, the bundle will differ and will no longer be the same artifact.

Prefer runtime configuration if the architecture allows. For static frontends unable to read runtime env directly, a separately served config document at startup can be used; that document is versioned, controlled, and recorded in the release record. If separate builds are architecturally mandatory, clearly document them as distinct artifacts and test the right artifact for each environment; do not claim to promote the same binary.

## 4. Verifying Artifacts Before Promotion

### 4.1. Testing on the Exact Digest

Test reports must link to the artifact digest, not just the source commit. For example, CI builds image `sha256:abc...` and then tests containers running that exact digest. If there is an image rebuild or layer change after testing, previous test results no longer prove the new artifact.

Test categories usually include:

- Unit tests and static analysis.
- Integration tests with databases, caches, queues, and service dependencies.
- Contract/API compatibility tests.
- End-to-end/smoke tests on key business flows.
- Security scans, dependency/license scans, and secret scans.
- Container/image configuration scans.
- Performance/load tests with representative workloads.
- Migration tests, backfills, and rollback compatibility.
- Business invariants and reconciliation checks.

Which tests are mandatory depends on the risk profile and release policy. Skipped results or missing evidence must be represented as unverified, not automatically treated as passing.

### 4.2. SBOM

A Software Bill of Materials (SBOM) lists components and dependencies inside an artifact. An SBOM helps:

- Determine whether an artifact contains a package affected by a CVE.
- Analyze the impact of licenses or revoked dependencies.
- Compare dependencies across releases.
- Support audits and incident response.

The SBOM must be tied to a specific digest. If the artifact changes, the old SBOM no longer represents the new content. Common formats include SPDX and CycloneDX; choose a format compatible with your toolchain and consumers.

### 4.3. Provenance and Attestation

Provenance records which source an artifact was built from, by which builder, and with which parameters. An attestation is a verifiable statement about an artifact or its creation process, such as tests executed or policies passed.

A promotion policy might require:

- Provenance from a trusted builder/identity.
- Allowed source repository and branch/tag.
- Reviewed build pipeline.
- SBOM present and scans free of policy violations.
- Test attestation bound to the exact digest.
- Valid artifact/attestation signatures.

Do not trust provenance merely because a JSON file exists. Verify the signature, signer identity, subject digest, and builder identity against trust policies.

### 4.4. Signing and Verifying Images

Illustrative example with Cosign:

```bash
# Sign image by digest after building and testing
cosign sign --key cosign.key \
  registry.example.com/commerce/orders-api@sha256:<digest>

# Verify signature using trusted public key
cosign verify --key cosign.pub \
  registry.example.com/commerce/orders-api@sha256:<digest>
```

In production, prefer keyless signing or KMS/HSM/secret managers aligned with the organization's identity system and policies. Do not store private keys in repositories or container images. Syntax and trust models depend on Cosign version/configuration; verify signer, issuer, and subject per policy, not just command exit codes.

### 4.5. Admission Policy

A Kubernetes admission policy can reject Pods if:

- The image is not pinned by digest per policy.
- The digest lacks a valid signature.
- Provenance is missing or the builder is not on the allowlist.
- The artifact has an unaccepted critical vulnerability.
- Production namespaces are not allowed to use registries outside an approved list.

Admission control is a deployment-time safeguard; it does not replace CI tests or approvals. Processes are needed to update trust roots, handle key rotation, and audit break-glass exceptions.

## 5. Promoting Artifacts Through Dev, Staging, and Production

### 5.1. Dev: Early Integration Checks

Dev is typically used to:

- Check whether the image starts with environment configuration.
- Verify connectivity to services, databases, caches, and queues.
- Run fast smoke/integration tests.
- Catch wiring, permission, and network policy errors.
- Test migrations on test data.

Dev may not match Production in scale, yet it must still use the same artifact digest. If Dev requires rebuilding due to different endpoints or secrets, inspect how config is separated.

### 5.2. Staging: Production-Like Verification

Staging should resemble Production in:

- Kubernetes/cloud versions and admission policies.
- Ingress, service mesh, DNS, network policies, and identities.
- Database engine/version, schema, and migration path.
- Cache/queue topology and client behavior.
- Resource requests/limits, autoscaling, and deployment strategy.
- Observability, alerts, and quality gates.

Staging need not have the exact same scale or production data. Use synthetic/masked data and representative workloads; ensure PII is not copied in violation of policy. If Staging differs too greatly from Production, the value of testing decreases.

### 5.3. Production: Controlled Promotion

Before promoting:

1. Verify the exact digest tested in Staging.
2. Check signatures, provenance, SBOM, and vulnerability policies.
3. Confirm integration/acceptance/performance gates.
4. Review production configuration, secret references, resources, and routing.
5. Verify migration compatibility and rollback constraints.
6. Obtain approval per risk/ownership policy.
7. Update GitOps desired state pointing to the same digest.
8. Monitor rollout, SLOs, business invariants, and quality gates.

### 5.4. Same Digest, Different Deployment Revisions

Dev, Staging, and Production can have different Deployment revisions because values, replica counts, config references, labels, or routing differ. That does not violate the same-artifact principle if the container image/package digest is identical and every configuration difference is recorded.

A release record should include a table:

| Environment | Artifact Digest | Config Revision | Deployment Revision | Gate |
| --- | --- | --- | --- | --- |
| Dev | `sha256:abc...` | `dev-config-42` | `rev-18` | Integration pass |
| Staging | `sha256:abc...` | `staging-config-16` | `rev-31` | Acceptance pass |
| Production | `sha256:abc...` | `prod-config-27` | `rev-54` | Approved + Canary pass |

The digests in the table must be the exact same actual value. Config/revision values are examples and must be recorded from the deployment system.

## 6. Managing Environment Configurations and Secrets

### 6.1. Configuration as Code

Store non-sensitive environment configuration in a versioned repository or config store:

- Replica counts, resource requests/limits, and autoscaling.
- Service endpoints and default feature flags.
- Timeouts, retries, connection pools, and rate limits.
- Ingress, routing weights, network policies, and service accounts.
- Observability sampling and alert thresholds.

All production changes require review, diffing, and auditing. Do not keep one values file containing all environments without access control; separate folders/branches or repositories per policy.

### 6.2. Secret Management

Secrets should be provided by a secret manager or an approved encryption mechanism. GitOps repositories should not hold plaintext secrets. Options can include:

- External Secrets Operator connected to a secret manager.
- Secrets Store CSI Driver.
- Sealed Secrets or SOPS with proper key management.
- Cloud workload identity to avoid storing long-lived credentials.

Secret references may vary by environment, but must share the same schema/contract. Record secret version/reference IDs if allowed by policy; do not write secret values into logs, annotations, provenance, or release notes.

### 6.3. Config Validation Before Serving Traffic

Applications should validate config at startup:

- Required keys are present.
- Data types and ranges are valid.
- URLs/endpoints belong to the right environment.
- Timeouts/retries do not exceed budgets.
- Feature flags and modes are schema-compatible.
- Identity holds the minimum required permissions.

Invalid config should fail startup/readiness with safe and clear error messages. Do not let an application start Ready only to discover later that a production endpoint is mispointed at Staging.

### 6.4. Config Drift

Config drift happens when actual configuration differs from desired state or from the release record. Causes can include manual edits, failed controller syncs, secret rotations, changing chart defaults, or operators mutating resources.

Track:

- Promoted Git commit/values revision.
- Live manifest diff.
- ConfigMap/Secret versions or checksums.
- Admission mutations and controller reconciliations.
- Manual change/audit events.

Do not assume the same image digest means identical environments. Misconfiguration can cause the same artifact to behave differently.

## 7. GitOps: Promoting by Changing Desired State

### 7.1. Git as the Desired-State Source

In GitOps, a repository contains the description of the cluster's desired state. Controllers such as Argo CD or Flux watch the repository and reconcile the cluster to match desired state. Promotion typically means changing the image digest/config reference in Git, reviewed and merged per procedure.

This creates an audit trail:

- Who changed the artifact/config?
- Which commit was reviewed/approved?
- Which environment was promoted?
- When did the controller sync and what was the status?
- Does the live cluster have drift?

### 7.2. Do Not Edit the Live Cluster and Forget Git

If an image is changed via `kubectl set image` while Git still declares the old digest, the GitOps controller may reconcile it back. During emergencies, break-glass may be used per policy, but Git desired state must be updated immediately afterward with an audit trail. Final state must remain consistent between Git and the cluster.

### 7.3. Promotion via Pull Request

One implementation pattern:

1. CI generates the artifact digest and release metadata.
2. CI updates the Dev environment file to point to the new digest.
3. After Dev gates pass, open a PR updating Staging with the same digest.
4. After acceptance/security/performance gates, open a Production PR with the same digest.
5. Reviewers inspect the digest, config diff, migrations, and rollout plan.
6. Merge the commit; the GitOps controller syncs the cluster.
7. Record sync results and post-deploy quality gates.

CI can open PRs or generate release manifests automatically; merge/approval permissions still adhere to policy. Avoid letting a job with broad credentials alter production desired state without proper audit/approval.

### 7.4. GitOps Sync vs. Health Status

Successful sync only proves the controller applied desired state at the layer it manages; it does not prove the application meets SLOs or business data is correct. Observe:

- Controller sync/health status.
- Pod readiness/startup/restarts.
- Rollout progress and endpoint routing.
- Errors/latency/saturation by version.
- Business checks and migration status.

A progressive delivery controller can be paired with GitOps to drive Canary/Blue-Green. Clearly define which controller owns traffic weights and how pausing/rolling back works so two systems do not mutate state simultaneously.

## 8. Reference Repository Structure and Manifests

### 8.1. Separating Artifacts from Values

An illustrative layout:

```text
deploy/
  base/
    deployment.yaml
    service.yaml
    hpa.yaml
  overlays/
    dev/
      kustomization.yaml
      values.yaml
    staging/
      kustomization.yaml
      values.yaml
    production/
      kustomization.yaml
      values.yaml
```

`base` describes common workloads; overlays contain only per-environment differences. Review carefully so overlays do not accidentally alter image digests or critical behaviors without a gate.

### 8.2. Kustomize Image Digest

Example `kustomization.yaml` for an overlay:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
images:
  - name: registry.example.com/commerce/orders-api
    digest: sha256:0123456789abcdef...
```

The digest must come from the release artifact record, not be derived independently from a tag. Kustomize versions and schemas can affect rendering; render manifests in CI and review the diff.

### 8.3. Deployment Manifest Using an Image Digest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
      annotations:
        release.example.com/id: "rel-2026-04-21-03"
        release.example.com/source-revision: "abc123..."
    spec:
      containers:
        - name: api
          image: registry.example.com/commerce/orders-api@sha256:0123456789abcdef...
          envFrom:
            - configMapRef:
                name: orders-api-runtime-config
```

The manifest contains no secret values. ConfigMaps should have versions/checksums so config changes trigger intentional rollouts; secrets are injected from appropriate managed sources. Release ID/source revision annotations aid investigation but do not replace digest and provenance verification.

### 8.4. Render and Diff Before Syncing

Before promoting, render manifests with the exact chart/Kustomize version and target environment values. Review the diff covering:

- Did the image digest stay the same?
- Are replicas/resources/autoscaling appropriate?
- Did service accounts, RBAC, and network policies change?
- Do secret references point to the right environment?
- Did ingress/traffic weights/probes change?
- Will migration Jobs/Hooks run in the proper order?

A PR meant only to update a digest that also changes chart versions or base manifests can introduce unintended changes. Split changes when needed to simplify review and rollback.

## 9. CI/CD Pipelines and Promotion Gates

### 9.1. CI Stages

A reference pipeline:

| Stage | Work | Output/Evidence |
| --- | --- | --- |
| Source | Checkout commit, verify branch/protection | Commit SHA, source metadata |
| Verify | Lint, unit tests, static analysis | Test/lint reports |
| Build | Build package/image once | Artifact digest |
| Inspect | SBOM, vulnerability/license/secret scans | Scan reports, SBOM |
| Attest | Provenance, signature, test attestations | Signed attestations |
| Integration | Test the exact artifact with test dependencies | Integration/contract reports |
| Publish | Push to a registry with immutable policy | Registry reference + digest |
| Release record | Link artifact, tests, source, and release ID | Release manifest |

Publish order may vary by system; you may push first and then test using the digest in the registry. What matters is that every test/attestation points to the final promoted digest.

### 9.2. CD/Promotion Stages

| Environment | Typical Gates | Post-Pass Action |
| --- | --- | --- |
| Dev | Startup, smoke, integration, and permissions | Allow creating a Staging promotion request |
| Staging | Contract, E2E, acceptance, performance, migration rehearsal | Create PR/approval for Production |
| Production | Approval, policy verification, capacity, rollout plan | Deploy Canary/Blue-Green/Rolling per risk |
| Post-deploy | SLOs, business invariants, error/latency, reconciliation | Complete promotion or pause/rollback |

Not every test must be re-run in full in every environment. However, each step requires evidence suited to that environment and tied to the same artifact identity.

### 9.3. Promotion Is Not Arbitrary Tag Copying

Some registries support copying artifacts between repositories/registries. When copying, verify that the digest remains identical and signatures/attestations still bind to the right subject. If a registry converts manifests or creates a new artifact, the digest may change; in that case, treat it as a new artifact and re-verify per policy.

Often a central registry can be maintained with pull permissions granted per environment. If replication to regional/air-gapped registries is required, use replication mechanisms that preserve OCI content and verify the digest upon receipt.

### 9.4. Do Not Rebuild in Deploy Stages

Deploy stages should receive the existing artifact reference from CI. Avoid:

- Running `docker build` again during Staging/Production deployment.
- Using `latest` to fetch the newest image.
- Running scripts that download new binaries from mutable URLs in init containers.
- Installing unpinned packages at Pod startup.
- Using Helm hooks to recompile/rebuild the application.

If the target environment requires transforming the artifact—such as frontend bundle substitution or binary patching—reconsider the design; transformations must be treated as creating a new artifact that is separately tested, signed, and recorded.

### 9.5. Same Artifact Across Deployment Strategies

The build-once/promote-same-digest principle applies to all four strategies; traffic shifting and release record tracking differ:

| Strategy | Using the Verified Artifact | Gates and Evidence to Store |
| --- | --- | --- |
| Recreate | Stop old workload then deploy promoted digest; downtime may occur while new Pods start | Record before/after digests, duration with zero endpoints, startup/readiness, and post-traffic smoke tests |
| Rolling Update | Replace Pods incrementally; old and new ReplicaSets may coexist while new Pods use promoted digest | Record digest per ReplicaSet, rollout revision, readiness, per-version error/latency, and mixed-version compatibility |
| Blue-Green | Deploy same digest into Green slot, verify, then switch routing from Blue to Green | Record slot, digest, config revision, traffic cutover, health/quality gates, and Blue's ability to read post-cutover data for rollback |
| Canary | Use verified candidate digest for a small Pod/route/cohort group before increasing traffic | Record digest, actual traffic weight, sample floor, observation window, error/latency, and business guardrails at each promotion |

Do not build a separate "canary" or "production" image just to alter routing. Canary/Blue-Green are deployment and traffic distribution strategies; they are not reasons to produce a different binary after testing. If configs or feature flags must change per stage, version those changes and record them in the release record.

## 10. Migrations and Data During Promotion

### 10.1. Same Image Does Not Mean Same Schema

Database schemas can be managed via migrations, and environments may be at different versions. An artifact tested in Staging may encounter larger data, longer transactions, or different extensions/versions in Production. Therefore:

- Migrations must be versioned and checksummed.
- Test against representative schemas/data.
- Use expand-migrate-contract when old and new code coexist.
- Estimate locks, runtime, disk, WAL/binlog, and replica lag.
- Maintain backups/PITR per policy and clear rollback constraints.
- Do not let CI deploy the application before migration prerequisites pass.

### 10.2. Ordering Migrations and Applications

For additive changes, expand the schema first, deploy the same new artifact, backfill, and contract in a later release. Destructive migrations should not run before old consumers and the rollback window have ended.

If migrations are a separate artifact/job, version and promote them with the release record. Do not run migrations arbitrarily on every Pod startup; use a job/controller with dedicated ownership, idempotency, and observability.

### 10.3. Staging Data Differs from Production

Staging should test with realistic data sizes/distributions where possible, using synthetic or masked data. For query/index/migration changes, benchmark on a controlled replica. Clearly document limitations if staging cannot simulate production load or data.

## 11. Approvals, Separation of Duties, and Supply Chain Security

### 11.1. Who Can Promote?

Promotion permissions should match roles and risk levels:

- Developers can trigger builds and open promotion requests.
- CI service identities can sign/publish artifacts per policy.
- Reviewers verify diffs and test evidence.
- Release managers/on-call/owners approve production per guidelines.
- GitOps controllers have sync permissions for their assigned repositories/paths/clusters.

Do not use a shared credential authorized to build, sign, approve, and deploy across all environments. Separation of duties reduces the risk that a compromised pipeline or account can push unverified artifacts into production.

### 11.2. Registry Permissions

- CI is permitted to push artifacts to designated repositories.
- Deploy environments only need to pull artifacts.
- Production registries may allow only signed/attested digests.
- Old artifacts undergo retention/quarantine per policy.
- Do not allow overwriting release tags or deleting referenced digests.

### 11.3. Supply-Chain Policies

Policies can check:

- Trusted builder identity and source repository.
- Commit passed branch protection/review.
- SBOM present and scans within thresholds.
- Provenance signed for the exact subject digest.
- Base images and dependencies compliant with policy.
- Artifact not revoked/quarantined.
- Production manifests use digests and permitted namespaces/registries.

Policies require versioning and auditing. When new CVEs emerge, deployed artifacts may need re-evaluation, new promotions blocked, or rebuilds required; do not automatically delete old build evidence.

## 12. Rollback and Handling Disallowed Artifacts

### 12.1. Rolling Back to a Verified Artifact

Rollbacks should reference the digest of a previous verified release, not just a `previous` tag. The release catalog or Git history must retain mappings among versions, digests, config revisions, and migrations.

Before rolling back, verify:

- Is the old artifact still permitted and are its signature/provenance valid?
- Is the current schema compatible with the old code?
- Have config/secret contracts changed?
- Do queues/messages and background jobs contain new payloads?
- Do already-occurred side effects need reconciliation?
- Has GitOps desired state been updated so it does not reconcile back to the faulty candidate?

### 12.2. Revoked or Vulnerable Artifacts

If a digest is found to have a severe vulnerability, do not re-promote it simply because it previously passed tests. Mark it revoked/quarantined in the release catalog or policy, identify environments running that digest, and plan replacement. You may retain the artifact for investigation while blocking deploy permissions.

### 12.3. Roll-Forward with a New Artifact

A hotfix creates a new build ID and digest. Re-run tests/security/provenance on the new digest; never modify the old image or bind different content to the same digest. Promote the hotfix through gates, keeping the release record linked to the incident and the superseded artifact.

## 13. Observing the Same Artifact Across Environments

### 13.1. Release Manifest

A release manifest can contain:

```yaml
release:
  id: rel-2026-04-21-03
  service: orders-api
  source:
    repository: commerce/orders-api
    commit: abc123def456
  artifact:
    type: oci-image
    reference: registry.example.com/commerce/orders-api@sha256:0123456789abcdef...
    version: 2.8.1
  evidence:
    sbom: sbom.spdx.json
    provenance: provenance.json
    signature: verified
    tests:
      unit: passed
      integration: passed
      contract: passed
      security: passed
  promotions:
    dev:
      config_revision: dev-config-42
      result: passed
    staging:
      config_revision: staging-config-16
      result: passed
    production:
      config_revision: prod-config-27
      result: pending
```

This is an illustrative structure; a single YAML file is not mandatory for the entire system. Artifact references and test evidence must be linked by verifiable digests/attestations. Do not embed secrets or sensitive private endpoints in public release manifests.

### 13.2. Version- and Environment-Scoped Telemetry

Logs/traces/metrics should record:

- `service.name` and `service.version`.
- Image digest or release ID via appropriate resources/annotations.
- Environment, cluster, namespace, and region.
- Config revision/feature flag variant when needed for investigation.
- Deployment events and promotion timestamps.

This enables comparing the same digest between Staging and Production, detecting when the same artifact behaves differently due to config, traffic, or dependencies. Avoid using digests/trace IDs as high-cardinality metric labels; use logs/traces or release metadata for detailed identifiers.

### 13.3. Checking Drift Across Environments

Compare factors that can influence behavior:

- Image digest and entrypoint.
- Chart/base manifest versions.
- Config schemas and non-secret values.
- Secret references/versions, identities, and RBAC.
- Database engine/schema/migration levels.
- Network policies, service mesh, and ingress.
- Resource limits, autoscaling, and node architectures.
- Feature flags, routing, and dependency endpoints.

Not all differences need to be eliminated; some are intentional for capacity/security. Document differences, owners, and reasons while ensuring semantics needing testing are preserved.

## 14. Operational Scenarios

### Scenario A — Staging Passes, Production Runs a Different Binary

Staging uses an image built at 09:00. The Production deploy stage rebuilds the same commit at 10:00 after the dependency registry updates a minor package version.

**Handling:** change the deploy stage to use the digest tested in Staging. Pin dependencies/base images, create a release record, and verify actual `imageID`/digest in production Pods.

### Scenario B — Same Tag, Different Digests

Tag `orders-api:2.8.1` is re-pushed. Staging and Production Pods both display the tag yet run two different image digests.

**Handling:** use digests in desired state, enable registry tag immutability, inspect container `imageID`, and quarantine unapproved digests. Do not treat tags as proof of the same artifact.

### Scenario C — GitOps Overwrites Manual Rollback

On-call runs `kubectl rollout undo`, but the repository still declares the faulty candidate. GitOps sync runs again and brings the candidate back.

**Handling:** update desired state via a revert/rollback commit, pause promotion appropriately, verify sync, and re-enable the controller only after the repository points to a safe digest.

### Scenario D — Runtime Config Makes the Same Image Behave Differently

Dev and Staging pass, while Production times out due to differing connection pool and endpoint settings. Image digests are identical, but production config has a 30-second timeout and an oversized pool.

**Handling:** review the config revision, validate budgets and capacity, test production config in a comparable environment. Keep the artifact and fix config via GitOps with review and a separate rollout if appropriate.

### Scenario E — SBOM/Provenance Mismatches Digest

The pipeline generates an SBOM for an image prior to a layer optimization step, then rebuilds the image and promotes the new image. The SBOM and signature no longer match the artifact.

**Handling:** generate SBOMs, provenance, and signatures after the final artifact is produced; all attestations must specify the subject digest. If the artifact changes, re-run relevant verification steps.

### Scenario F — Migration Passes Only on Small Data

Staging has 100,000 rows so the migration finishes quickly. Production has hundreds of millions of rows; DDL causes locking and replica lag.

**Handling:** rehearse on a data copy with representative scale/distribution, measure locks/runtime/WAL/disk/replica lag, use expand-migrate-contract, and backfill in batches. The same artifact does not substitute for checking data/environment differences.

## 15. Runbook for Promoting the Same Artifact

| Step | Action | Evidence to Store |
| --- | --- | --- |
| 1. Identify | Select source commit and release ID | Repository, commit, pipeline run |
| 2. Build | Build artifact once in a trusted builder | Artifact digest, build metadata |
| 3. Verify | Tests, scans, SBOM, provenance, and signatures | Reports/attestations bound to digest |
| 4. Publish | Push to a registry with immutable/retention policy | Registry reference and digest |
| 5. Dev | Deploy exact digest with Dev config | Live `imageID`, smoke/integration results |
| 6. Staging | Promote same digest, run acceptance/performance/migration gates | Digest match, test results, and config revision |
| 7. Review | Render diff, check migrations/secrets/routing, and approve | PR, reviewer, policy decision |
| 8. Production | GitOps syncs desired state pointing to verified digest | Git commit, sync result, `imageID` |
| 9. Observe | Monitor SLOs, business invariants, and rollout health | Metrics, traces, alerts, and gate results |
| 10. Record | Update release manifest and artifact mapping | Complete release record |

### 15.1. If Digests Do Not Match

If the target environment runs a digest different from the release record:

1. Stop promotion or traffic expansion.
2. Verify actual `imageID` and registry resolution.
3. Check mutable tags, mirrors/copies, admission mutations, and manifest rendering.
4. If the artifact is unapproved, return the workload to a verified digest per rollback policy.
5. Preserve logs, registry audits, and pipeline evidence.
6. Fix pipeline/registry policies before retrying.

Do not consider a deployment successful just because Pods are Ready if the digest is wrong.

## 16. CI/CD and GitOps Checklist

### Build and Artifact

- [ ] Source commit and pipeline definition are immutably identified.
- [ ] Base images, toolchains, and dependencies are appropriately pinned.
- [ ] Artifact is built once and has a digest/checksum.
- [ ] Deploy stages do not rebuild or fetch mutable dependencies.
- [ ] Registry has immutable tag/digest retention and access policies.
- [ ] SBOM, provenance, and signatures bind to the exact digest.

### Testing and Security

- [ ] Tests run on the exact final artifact.
- [ ] Unit, integration, contract, and smoke tests pass.
- [ ] Security/license/secret scans meet policy.
- [ ] Performance/migration tests match risk.
- [ ] Attestations and signer identities are verified.
- [ ] Admission policies block disallowed artifacts.

### Environment Promotion

- [ ] Dev, Staging, and Production use the same artifact digest.
- [ ] Configs/secrets are managed separately with versioning and auditing.
- [ ] Staging is sufficiently similar in engine, network, identity, and runtime behavior.
- [ ] Manifests are rendered/diffed with the exact tool/chart version.
- [ ] Migration compatibility and rollback constraints are reviewed.
- [ ] Approvals and separation of duties follow policy.

### GitOps and Operations

- [ ] Git is the desired-state source, or break-glass events are recorded.
- [ ] Promotion PRs clearly display digest/config diffs.
- [ ] Controller sync and live `imageID` are verified.
- [ ] Telemetry includes version, release ID, and environment.
- [ ] Quality gates, pause/rollback, and release records exist.
- [ ] Revoked artifacts can be blocked at registry/admission/promotion levels.

## 17. Practice Exercises

### Exercise 1 — Analyzing Per-Environment Rebuilds

CI builds from commit `abc123` three times for Dev, Staging, and Production. Why does the same commit not guarantee the same binary? Propose how to fix the pipeline.

**Hint:** dependencies/base images/toolchains/network/build args can change. Build once, pin inputs, save digest, test exact digest, and promote that reference across environments.

### Exercise 2 — Distinguishing Tags from Digests

Staging and Production both declare `orders-api:2.8.1`, but Pod `imageID`s differ. Explain possible causes and verification steps.

**Hint:** tags may be mutable or registry mirrors out of sync. Check digests in registry/audits, Pod `imageID`, pipeline pushes, and manifests. Switch desired state to digests and enable tag immutability.

### Exercise 3 — Designing a Promotion Policy

Propose gates from Dev to Staging and Staging to Production for a payment API. List needed tests, security evidence, business invariants, approvals, and quality gates.

**Hint:** contract/integration/E2E, scan/SBOM/signature, idempotency/payment amount reconciliation, migration compatibility, SLOs, and Canary gates; production approval with separation of duties.

### Exercise 4 — GitOps Reconciliation After Rollback

On-call rolls back a live Deployment to an old digest, while GitOps still points to the faulty digest. Describe how the controller can cause re-release and the remediation procedure.

**Hint:** reconciliation brings the cluster to Git desired state. Update desired state via reviewed commit, verify sync, pause promotion if needed, and keep an audit trail for break-glass.

### Exercise 5 — Same Artifact, Different Configs

Image digests match in Staging and Production. Staging passes, while Production times out due to pool/timeout configuration. Identify which data to compare and how to fix without rebuilding the image.

**Hint:** compare config revisions, endpoints, pools, timeouts, resources, networking, and dependency capacities. Fix runtime config via GitOps, validate, and roll out cleanly; record config revision in the release record.

## Key Takeaways

- Build once, verify the final artifact, and promote that exact digest across environments.
- Source commit, build ID, image tag, digest, and deployment revision are distinct identities.
- Tags can be mutable; digests/checksums precisely identify artifact content.
- Test reports, SBOMs, provenance, signatures, and attestations must bind to the promoted digest.
- Binaries/artifacts should be separated from runtime configs and secrets; environment-varying configs need versioning, review, and audit.
- GitOps promotion is a reviewed desired-state change; editing a live cluster while forgetting Git can be reconciled back.
- Staging must be sufficiently similar for tests to matter; the same artifact does not imply identical data, capacity, or dependencies.
- Migrations, queues, and side effects still require separate compatibility/rollback plans.
- Production promotion requires policies, approvals, admission verification, and post-deploy quality gates.
- When digests mismatch or an artifact is revoked, halt promotion, preserve evidence, and permit only newly verified artifacts.
