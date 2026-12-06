# Handing Off Digests, Required Configuration, and Verification Criteria to Deployment

In the **Integrating Images into Continuous Integration and Delivery** chapter, this lesson explains the handoff contract between the build pipeline and the deployment step. The build pipeline produces and verifies an image; the deploy step receives the exact identified artifact, required runtime configuration, and evidence needed to decide whether the artifact is authorized to enter an environment. A solid handoff provides everything required for deployments to be repeatable, verifiable, and reversible to a known version.

The **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, while distinguishing containers from virtual machines. Learners practice building, distributing, and running images, as well as managing networking, storage, resources, security, and the deployment lifecycle. In the container delivery chain, the digest identifies the artifact; configuration describes how to run the artifact in a given environment; and verification criteria determine whether both artifact and configuration meet release requirements.

## 1. The Build-to-Deploy Handoff Contract

The build pipeline and the deployment step have distinct goals:

- **Build pipeline** takes a source revision, build definition, and dependencies to produce an image; runs tests and scans; and publishes the image alongside metadata and attestations.
- **Deploy step** receives the published artifact, target environment configuration, and policies; validates those inputs; and deploys and verifies the running application.

Never let the deploy step guess the latest image from a mutable tag or rebuild a different image. It must consume an explicit, recordable, and verifiable set of inputs.

A minimal handoff contract must answer:

1. **Which artifact?** Registry, repository, and image digest.
2. **Where did it come from?** Source repository, commit/revision, build run, and builder identity.
3. **What was verified?** Test results, vulnerability scans, SBOM, signatures, and provenance per policy.
4. **How does it run?** Runtime configuration, secret references, networking, ports, mounts, resource limits, and health/readiness settings.
5. **Where is it deployed?** Environment, platform/architecture, namespace/project, and deployment target.
6. **What defines success?** Pre-deploy gates, readiness, smoke tests, and post-deploy observability thresholds.
7. **How to roll back?** Previous digest, config version, and migration/data compatibility.

```mermaid
flowchart LR
    SRC[Source revision] --> BUILD[Build pipeline]
    BUILD --> IMG[Image + digest]
    BUILD --> EVIDENCE[Tests / SBOM / provenance / signature]
    IMG --> HANDOFF[Release handoff manifest]
    EVIDENCE --> HANDOFF
    CFG[Environment config + secret references] --> HANDOFF
    HANDOFF --> VERIFY[Deploy preflight and policy gates]
    VERIFY -->|Pass| DEPLOY[Deploy exact digest]
    VERIFY -->|Fail| REJECT[Reject / hold release]
    DEPLOY --> RUNTIME[Health, readiness and smoke checks]
    RUNTIME -->|Pass| PROMOTE[Complete / promote]
    RUNTIME -->|Fail| ROLLBACK[Rollback or stop rollout]
```

## 2. Digest as the Deployable Artifact Identifier

Image tags like `orders-api:1.5.0`, `stable`, or `latest` are reference names. Registries can update tags to point to different images. If a pipeline builds today and deploys tomorrow using only a tag, the deploy step may pull different content than the artifact that was tested.

A digest is the hash of a specific OCI object. An image can be referenced as:

```text
registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

The digest string in this example is a placeholder. In real handoffs, capture the digest from push/build outputs or the registry; never derive a digest from a tag.

### 2.1. Manifest Digests and Image Index Digests

A single-platform image is typically identified in a registry by its manifest digest. A multi-platform image can be published as an OCI image index (or Docker manifest list) pointing to individual manifests per platform, such as `linux/amd64` and `linux/arm64`.

The handoff contract must specify whether the digest used is:

- The digest of the OCI image index/multi-platform manifest; or
- The digest of the specific manifest for the target platform.

When deploying by index digest, the runtime selects the manifest matching the host platform. When policy requires per-platform manifest verification, reconcile the selected child digest against corresponding attestations and policies. Never swap an index digest for a child manifest digest without explicitly recording platform selection.

### 2.2. Do Not Confuse Image Digests with Image IDs or Layer Digests

| Value | Role in Handoff |
|---|---|
| Tag | Human-readable name for finding a release; not an immutable identifier |
| Docker image ID | Usually identifies the image configuration object in the local image store |
| Manifest digest | Identifies an image/platform manifest in a registry |
| Index digest | Identifies a set of manifests across multiple platforms |
| Layer digest | Identifies a single filesystem blob, not the full image |

For deployments, use the registry reference by digest corresponding to the verified artifact. Retain the tag for human readability, but never rely solely on tags to identify the artifact.

### 2.3. Verifying the Digest Before Deployment

Inspect the manifest/index:

```bash
docker buildx imagetools inspect registry.example.com/platform/orders-api:1.5.0
```

Once the digest is confirmed from the registry:

```bash
docker pull registry.example.com/platform/orders-api@sha256:0123456789abcdef...
```

After pulling, record the retrieved digest and compare it with the digest in the release handoff. If they do not match, halt deployment and investigate instead of substituting the latest value.

## 3. Contents of a Release Handoff Manifest

A release handoff manifest is a structured document describing the artifact, provenance, configuration, and deployment criteria. Organizations may use JSON, YAML, pipeline artifacts, or release records in a release management system. No single schema is mandatory across every platform; what matters is defining required fields clearly and validating them.

A manifest may contain these sections:

| Section | Typical Fields | Purpose |
|---|---|---|
| Artifact | Registry, repository, digest, media type | Pinpoints the image to deploy |
| Platform | OS, architecture, variant | Identifies compatible image manifests |
| Source | Repository URI, commit ID, release ref | Traces the source revision |
| Build | Build run ID, builder identity, build definition | Traces the pipeline that built the image |
| Evidence | Signatures, provenance, SBOM, scan reports, test reports | Supplies evidence for policy gates |
| Runtime config | Config bundle/version, non-secret parameters | Describes how to run in the target environment |
| Secrets | Secret references and version/rotation policy | Identifies needed credentials without embedding secret values |
| Deployment | Target environment, ports, networks, mounts, resources | Specifies destination and runtime requirements |
| Validation | Readiness path, smoke tests, thresholds | Defines acceptance criteria |
| Rollback | Previous digest, previous config version, migration notes | Supports controlled rollback |

### 3.1. Illustrative Manifest Example

```yaml
release:
  name: orders-api
  version: "1.5.0"
  artifact:
    image: registry.example.com/platform/orders-api
    digest: "sha256:0123456789abcdef..."
    reference: "registry.example.com/platform/orders-api@sha256:0123456789abcdef..."
    mediaType: "application/vnd.oci.image.index.v1+json"
    platforms:
      - "linux/amd64"
      - "linux/arm64"

  source:
    repository: "https://git.example.com/platform/orders-api"
    revision: "8f3a...c91d"
    releaseRef: "refs/tags/v1.5.0"

  build:
    runId: "build-18452"
    builderId: "https://ci.example.com/builders/container-release"
    buildDefinition: "pipelines/container-release.yml"

  evidence:
    signature: "required"
    provenance: "oci://registry.example.com/platform/orders-api-attestations"
    sbom: "oci://registry.example.com/platform/orders-api-sbom"
    testReport: "artifacts/test-results/orders-api.xml"
    vulnerabilityReport: "artifacts/security/orders-api.json"

  runtime:
    configVersion: "orders-api-prod-v12"
    environment:
      APP_PROFILE: "production"
      LOG_LEVEL: "INFO"
      DB_HOST: "orders-db.internal"
    secretRefs:
      - name: "orders-db-password"
        version: "current"
    ports:
      - "8080/tcp"
    resources:
      cpu: "1"
      memory: "768Mi"
    readinessPath: "/health/ready"

  deployment:
    environment: "production"
    platform: "linux/amd64"
    strategy: "rolling-or-blue-green"
    rollback:
      previousDigest: "sha256:fedcba9876543210..."
      previousConfigVersion: "orders-api-prod-v11"
```

Digests, URIs, and version names in this example only illustrate the structure, not usable artifacts or secrets. Real manifests must be validated against organizational schemas. Never put passwords, tokens, private keys, or secret values into the manifest; record only references to the secret provider along with necessary version/rotation metadata.

## 4. Separating Artifacts, Runtime Configuration, and Secrets

Images should contain code, runtimes, and dependencies required to run the application. Environment-dependent configuration is typically supplied at deployment time so the same image runs across dev, staging, and production.

### 4.1. Immutable Artifacts

Artifacts are identified by digest and should not be altered after the pipeline releases them. If code, dependencies, or packaged files must change, produce a new artifact and new digest.

### 4.2. Runtime Configuration

Runtime configuration can include:

- Non-sensitive environment variables.
- Service endpoints, database hosts, feature flags, and log levels.
- Ports, networks, DNS aliases, and mount configurations.
- CPU/memory/PID limits and restart policies.
- User, capabilities, read-only filesystems, and security options.
- Health checks, readiness/liveness probes, and shutdown grace periods.
- Config bundle versions or references to managed configurations.

Document clearly which values are build-time and which are runtime. Never pass production environment configuration via Docker build `ARG` while expecting to change it without rebuilding the image.

### 4.3. Secret References

Secrets such as database passwords, API tokens, TLS private keys, and signing credentials must be provisioned through a secret management mechanism. Handoffs should contain only the reference name/ID/version, required access scope, and mount/injection method.

Never place secrets into:

- Handoff manifests or public pipeline artifacts.
- Dockerfile `ARG`/`ENV` or image layers.
- Build logs, deployment logs, or easily captured command lines.
- Committed Compose files when values are real secrets.

The deploy step must confirm that secret references exist, versions are authorized, and the service identity has read access. When a secret rotates, verify which version new containers receive and whether the application requires a restart or reload to adopt new credentials.

## 5. Handing Off Environment-Specific Configuration

The same image digest can run across multiple environments using different configurations. Handoffs should separate shared configuration from environment-specific configuration and specify each bundle's version.

| Component | Dev | Staging | Production |
|---|---|---|---|
| Image digest | Same promoted digest | Same digest | Same digest |
| Database endpoint | Dev DB | Staging DB | Production DB |
| Secret reference | Dev secret | Staging secret | Production secret |
| Resource limits | Small/lab-sized | Production-like | Sized for capacity/SLO |
| Ingress/hostnames | Internal dev | Staging domain | Production domain |
| Feature flags | Experimental toggles | Test scenario toggles | Release-approved flags |

If an environment genuinely needs a different image, the pipeline must produce and verify that corresponding artifact; never silently swap images during promotion. The standard rule is build once, promote the same digest, and vary runtime configuration per environment.

### 5.1. Versioning Config Bundles

Instead of saying "use current config," handoffs should specify an explicit version identifier, such as `orders-api-prod-v12`. This allows teams to:

- Identify which configuration ran during a deployment.
- Diff changes between earlier and later releases.
- Roll back configuration independently when appropriate.
- Investigate config drift across hosts/replicas.

If a config bundle references secrets, version references can point to a secret provider rather than embedding secret values into plain-text bundles.

### 5.2. Validating Config Before Deployment

Deployment preflight checks should verify:

- All required keys are provided.
- Values conform to valid types and formats.
- Endpoints/hostnames belong to the target environment.
- Ports/networks/mounts do not conflict with the host or other services.
- Secret references exist and permissions are granted.
- Config schema is compatible with the image version.
- No plaintext secrets or unauthorized debug settings are present.

Do not merely check whether a variable exists; validate ranges, URIs, enums, and cross-field relationships. For example, `DB_HOST` could be defined yet mistakenly point a staging deployment at a production database.

## 6. Pre-Deployment Verification Criteria

The deploy step should execute validation gates prior to mutating workloads. Every gate should produce an explicit result: pass, fail, or not applicable under defined policy.

### 6.1. Artifact Identity Gate

- Image reference contains a valid digest.
- Digest resolves from an authorized registry.
- Manifest/index includes a platform compatible with the target.
- Handoff digest matches the digest from the registry and pipeline output.
- Image was not replaced by another tag during promotion.

### 6.2. Authenticity and Provenance Gate

- Image/attestation signatures are valid.
- Certificate identity or signer matches trust policy.
- Provenance subject digest matches the image digest being deployed.
- Source repository/revision and builder identity are authorized.
- Build definition/workflow is of an approved type.
- Materials/base images/dependencies satisfy dependency policies.

A valid signature alone does not prove the source is safe. Verifiers must inspect predicates and enforce policies on repository, revision, builder, workflow, and digest.

### 6.3. Security and Quality Gate

- Unit/integration/contract tests passed.
- Vulnerability scans contain no findings exceeding policy thresholds.
- SBOM was generated and is retrievable if required by policy.
- License policy is satisfied.
- Image does not run with excessive privileges; user/capabilities/security options are appropriate.
- No secrets are packaged inside the image or metadata.

Scan thresholds must be versioned or recorded alongside policy version and scan timestamp. An outdated report may not reflect the latest vulnerability database.

### 6.4. Runtime Compatibility Gate

- Target OS/architecture is compatible with the image.
- Required ports, networks, volumes, and mount paths are provisioned.
- Resource requests/limits fit host capacity.
- Secret/config references are available.
- Database/schema migrations are compatible.
- Health/readiness endpoints and shutdown behavior are defined.

### 6.5. Release Policy Gate

- Release has organizational approvals.
- Target environment and rollout strategy are correct.
- Previous digest/config version is recorded.
- Rollback criteria and responsible person/role are defined.
- No conflicting deployment is mutating the same target if concurrency is unsupported.

## 7. Post-Deployment Verification Criteria

Pre-deploy gates confirm inputs are acceptable. After deployment, verify the live runtime:

1. Containers/processes have started.
2. Runtimes are executing the expected image digest.
3. Config version and secret references match the target environment.
4. Volume/network/port/security settings match the manifest.
5. Readiness succeeds before accepting traffic.
6. Smoke tests or synthetic transactions pass.
7. Error rates, latency, and resource usage remain within thresholds.
8. Logs show no migration, dependency, or permission errors.

Never treat container `Up` status as proof of a successful deployment. A process may be alive while the application is not ready or required dependencies are unreachable.

### 7.1. Readiness and Smoke Tests

Example endpoint check:

```bash
curl --fail --silent --show-error \
  --max-time 5 \
  https://orders.example.test/health/ready
```

Smoke tests should exercise a representative path rather than just static health responses. For an order-processing API, run a test request with isolated test data and validate the response. Avoid generating real transactions or irreversible side effects in probes.

### 7.2. Verifying the Runtime Digest

After container creation, inspect runtime image references/config:

```bash
docker inspect orders-api --format '{{.Config.Image}}'
docker inspect orders-api --format '{{.Image}}'
```

`.Config.Image` shows the reference supplied at creation time; `.Image` is the image ID in the local store. To verify the registry artifact, reconcile the resolved/pulled digest and image metadata against the release handoff. Never compare a local image ID against a registry manifest digest as if they were always the same identifier type.

### 7.3. Post-Rollout Observation

During the observation window, monitor:

- 5xx error rates and timeouts.
- p50/p95/p99 latency.
- Readiness transitions and restart counts.
- CPU, memory, OOM events, and disk usage.
- Database connection errors, queue lag, and dependency health.
- Application and reverse proxy error logs.

Success thresholds must be defined prior to release. Without pre-set thresholds, keep-or-rollback decisions become subjective.

## 8. Promoting the Same Digest Across Environments

Building once and promoting the same digest reduces the risk of environments running different artifacts under identical version labels.

```mermaid
flowchart LR
    BUILD[Build once] --> DIGEST[Immutable image digest]
    DIGEST --> DEV[Deploy dev]
    DEV -->|Gates pass| STAGE[Deploy staging]
    STAGE -->|Gates pass| PROD[Deploy production]
    DEV -. same digest .-> STAGE
    STAGE -. same digest .-> PROD
```

In each environment, the deployment pipeline uses the identical image digest while supplying environment-specific config and secret references. Additional smoke tests or approval gates can run before each subsequent promotion.

Never rebuild the image when moving from staging to production just to bake in production URLs or secrets. Supply runtime configuration instead. If code or dependencies must change, that produces a new artifact requiring fresh build/test/sign/attestation steps.

### 8.1. Promotion Records

Record:

- Digest deployed in each environment.
- Config bundle version.
- Release manifest version.
- Deployment run ID and timestamp.
- Gate results and approval identity.
- Runtime verification results.
- Previous digest/config for rollback.

These records establish an audit trail from artifact build to each live environment.

## 9. Rollback Contract

Rollback requires enough data to restore a known-good state:

- Previous image digest and registry reference.
- Previous runtime config version.
- Appropriate secret references/versions or credential restoration procedure.
- Database/schema version and backward compatibility status.
- Migration state and backup/restore instructions if needed.
- Previous deployment manifest and routing settings.

Rollback is not simply resetting a tag to `latest` or restarting old containers. If the new release altered schemas, data, or message formats, the older version may be incompatible.

### 9.1. Rollback Triggers

Example rollback criteria:

- Readiness fails within the startup deadline.
- Smoke tests fail.
- Error rate exceeds threshold during the observation window.
- p95/p99 latency breaches SLO.
- OOM/restart loops occur.
- Dependency connections or business transactions fail.
- Runtime digest/config does not match the handoff.

Thresholds and windows must be tailored per service. Do not apply one arbitrary number to all workloads.

### 9.2. Rollback and Data

If migrations are backward-compatible, rolling back the image and config is viable. If migrations break compatibility, execute a forward-fix or restore data per a tested runbook. Handoffs must state whether migrations are reversible and whether pre-deploy backups/snapshots are required.

## 10. Example Build Pipeline Producing a Handoff Artifact

A conceptual pipeline may perform:

```text
checkout approved commit
        |
run tests and policy checks
        |
build container image
        |
push image to registry
        |
capture immutable digest
        |
generate SBOM and provenance
        |
sign image / attestations
        |
validate evidence and release policy
        |
publish release handoff manifest
        |
deploy step consumes manifest
```

Example Buildx command generating the image and metadata:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/platform/orders-api:1.5.0 \
  --push \
  --provenance=mode=max \
  --sbom=true \
  --metadata-file build-metadata.json \
  .
```

The pipeline extracts the digest from build metadata/output, stores test and scan reports, verifies signatures and provenance, and publishes the handoff manifest. The deploy step strictly consumes that published manifest and re-verifies the digest/evidence against policy without swapping in another tag.

## 11. Example Deploy Step Consuming the Handoff

A deploy script might follow these conceptual steps:

```bash
set -euo pipefail

IMAGE_REF="registry.example.com/platform/orders-api@sha256:0123456789abcdef..."
CONFIG_VERSION="orders-api-prod-v12"

# 1. Validate release manifest and target environment.
# 2. Verify image signature and provenance against policy.
# 3. Confirm required secret references are available.
# 4. Pull the exact digest, never resolve a mutable tag again.
docker pull "$IMAGE_REF"

# 5. Render/validate runtime configuration without printing secrets.
# 6. Apply deployment using the selected rollout strategy.
# 7. Verify runtime digest, readiness and smoke tests.
```

Comments denote placeholders for your organization's policy/deployment tooling rather than complete verification commands. `IMAGE_REF` must be read from the validated manifest rather than hard-coded as a placeholder. Never echo secrets or dump entire environments into logs.

## 12. Example Compose File Using Digest and Runtime Configuration

```yaml
services:
  api:
    image: registry.example.com/platform/orders-api@sha256:0123456789abcdef...
    restart: unless-stopped
    environment:
      APP_PROFILE: production
      LOG_LEVEL: INFO
      DB_HOST: orders-db.internal
    secrets:
      - db_password
    ports:
      - "127.0.0.1:8080:8080"
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:8080/health/ready"]
      interval: 15s
      timeout: 3s
      retries: 3
      start_period: 30s

secrets:
  db_password:
    file: ./secrets/db_password
```

The digest is a placeholder. File-based secrets in this example suit protected local/lab setups; production should use a secret provider or platform credential management. Compose secret mounts do not uniformly encrypt or manage lifecycles for every secret type across all platforms.

The handoff must verify secret files/references exist on the deploy target with proper permissions and are never committed to source repositories. Also confirm `curl` exists in the image if using this healthcheck; for minimal images lacking `curl`, select an appropriate probe binary/endpoint.

## 13. What Must Not Be Included in Handoffs

Keep unnecessary or sensitive data out of release manifests:

- Passwords, API tokens, private keys, or private certificates.
- Full environment dumps that may contain secrets.
- Registry or CI runner credentials.
- Production data or user records.
- Unfiltered log contents potentially containing request bodies or `Authorization` headers.
- Mutable runtime values lacking an owner or version.

Include only references, metadata, and minimal evidence allowing the deploy step to fetch data through controlled systems. If an artifact accidentally contains embedded secrets from a build mistake, treat it as a supply chain incident: revoke/rotate the secret, build a new image, and verify the old artifact is no longer deployed.

## 14. Common Handoff Failures

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Deploy runs a different image than tested | Used mutable tag that moved after build | Hand off and deploy by digest |
| Digest in manifest fails to resolve | Wrong registry/repo, missing digest, or deleted artifact | Reconcile build output, registry retention, and manifest |
| Index digest lacks target platform | Image not built for host architecture/OS | Build/publish needed platform or select compatible target |
| Valid signature yet release rejected | Signer identity outside trust policy | Verify certificate identity/issuer and workflow allowlist |
| Provenance subject differs from deployed digest | Attestation bound to different artifact/index/platform | Check exact subject digest and platform selection |
| Deployment missing config variables | Handoff failed to list required runtime keys | Version config schemas and validate required fields |
| Secret fails to mount | Wrong reference, missing version, or identity lacks permission | Check secret provider, ACLs, and version references |
| Staging works but production fails | Differing configs/environments or dependencies | Compare config versions, endpoints, secret refs, and runtime constraints |
| Runtime never reaches readiness | Wrong dependency, port, mount, or config | Check readiness, logs, dependencies, and inspect runtime |
| Rollback fails to work | Previous digest/config not saved or schema incompatible | Record rollback contract and test restore/migration plans |
| Artifact deleted before rollback | Registry retention purged deployed digest | Configure retention covering active releases and rollback windows |
| Manifest contains secrets | Pipeline injected sensitive values into metadata | Rotate secrets, scrub manifests, and use secret references |

## 15. Build → Deploy Handoff Checklist

**Artifact**

- Accurate registry/repository.
- Image reference uses digest, not tag alone.
- Explicitly specifies index vs. platform manifest digest.
- Platform/architecture compatible with target.
- Artifact still retained in registry per retention policy.

**Origin and Evidence**

- Source repository and commit/revision.
- Build run ID, builder identity, and build definition.
- Signature and signer identity matching trust policy.
- Provenance subject matches digest.
- SBOM, test reports, and vulnerability reports retrievable.
- Policy version and gate outcomes recorded.

**Runtime Configuration**

- Explicit config bundle/version for the environment.
- Required environment keys and schema.
- Secret references/versions, no plaintext secrets.
- Ports, networks, mounts, resource limits, and security settings.
- Health/readiness and shutdown behavior.
- Database/schema migration compatibility.

**Deployment and Rollback**

- Clear target environment/platform.
- Rollout strategy and approval requirements.
- Post-deploy smoke tests, readiness, and metric thresholds.
- Previous digest/config version.
- Rollback triggers and data recovery plan.
- Deployment run ID and audit record.

## 16. Practice: Creating a Verifiable Release Handoff

Perform inside an authorized lab repository/registry, without production secrets.

### 16.1. Identify Source Revision

```bash
git status --short
git rev-parse HEAD
git remote get-url origin
```

Record the repository URI and commit ID. Confirm the build context holds no unexpected local files.

### 16.2. Build/Push Image and Capture Digest

```bash
docker buildx build \
  --tag registry.example.com/lab/orders-api:1.5.0 \
  --push \
  --provenance=mode=max \
  --sbom=true \
  --metadata-file build-metadata.json \
  .
```

Read the digest from build metadata or registry inspect. Note explicitly whether an index or platform digest was chosen.

### 16.3. Gather Evidence

Collect test reports, vulnerability scan reports, SBOM, provenance, and signatures. Verify signatures, signer identity, provenance subject, and source revision against lab policy.

### 16.4. Create the Handoff Manifest

Create a manifest containing the artifact digest, source/build metadata, evidence references, config version, secret references, target environment, readiness checks, and previous digest. Validate the manifest against its defined schema.

### 16.5. Run Deploy Preflight

Verify registry access, digest availability, platform compatibility, signature/provenance, config keys, secret permissions, ports/networks/volumes, and resource capacity. If any mandatory gate fails, hold the release as rejected/on hold; never swap the digest for a `latest` tag to push through.

### 16.6. Deploy and Verify

Pull the exact digest, deploy with lab runtime config, and verify runtime image, readiness, and smoke tests. Record the actual digest/config version alongside verification results.

### 16.7. Test Rollback

Use the previous digest/config version from the handoff to revert to the prior release. Verify data/schema compatibility and retain evidence from the failed deployment for investigation.

## 17. Operational Principles

- Build pipelines publish artifacts and evidence; deploy steps consume exact published artifacts.
- Use immutable digests as deployment identifiers; retain tags as human-readable metadata.
- Explicitly note index digest vs. platform manifest digest.
- Promote the exact digest across environments; supply environment-specific runtime configurations separately.
- Version config bundles and schemas; record secret references instead of secret values.
- Verify signatures, identities, provenance subjects, source revisions, and builders per policy.
- Check SBOMs, vulnerability reports, test evidence, and policy versions.
- Validate platforms, resources, ports, networks, mounts, health/readiness, and migration compatibility.
- Never deploy if digests/evidence/configs fail to match the release manifest.
- Post-deploy, verify runtime digest, config version, readiness, smoke tests, and metrics.
- Retain previous digests/configs, registry retention, and data rollback plans.
- Maintain audit records sufficient to trace from source commit to running environment.

## 18. Conclusion

Handing off from build to deploy requires an explicit contract encompassing the image digest, build provenance, verification evidence, runtime configuration, secret references, target environment, acceptance criteria, and rollback information. The digest pinpoints the exact artifact; configuration defines how that artifact runs in a specific environment; gates ensure both artifact and configuration satisfy policy before altering workloads.

When pipelines build once and promote the exact same digest while versioning configurations per environment, organizations achieve stronger traceability and release repeatability. The deploy step must re-verify the digest, signature/provenance, platform, secret/config availability, and runtime readiness. Complete a release only when the running image, live configuration, and verification outcomes all align with the approved handoff.
