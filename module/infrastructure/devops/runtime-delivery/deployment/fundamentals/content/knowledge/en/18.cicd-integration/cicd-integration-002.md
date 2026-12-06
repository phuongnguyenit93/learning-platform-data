# Binding Deployment Stages to Verified Packages

A reliable CI/CD pipeline must ensure that the package deployed to production is the exact package built, tested, and approved in earlier stages. If the pipeline rebuilds in each environment, the production artifact can differ from the artifact that ran through tests or staging even from the same source commit. Differences in dependencies, base images, build timestamps, or packaging parameters can introduce hard-to-trace bugs.

Therefore, a key principle is **build once, test, and promote the same artifact across environments**. Each deployment stage receives an immutable artifact identifier along with corresponding test evidence; each environment supplies its own configuration and secrets. In DEVOPS_DEPLOYMENT_FUNDAMENTALS, this integration links CI activities with CD decisions, providing exact control over release contents and traceability for why a package was allowed to advance.

## 1. CI produces a releasable package, CD deploys that package

Continuous Integration (CI) automatically integrates and checks source code changes. Continuous Delivery/Deployment (CD) orchestrates delivering qualified packages to target environments.

A general flow includes:

1. Fetch changes from the repository and identify the source commit.
2. Build the application and dependencies through a controlled process.
3. Run required tests and quality checks.
4. Package the artifact, generate an immutable identifier, and publish to a registry.
5. Attach build, test, scan, and provenance evidence to the artifact.
6. Verify the artifact before deploying to the first environment.
7. Promote the same artifact through test, staging, and production according to control gates.
8. Verify post-deployment state and record the release outcome.

```mermaid
flowchart TD
    A[Source commit] --> B[Build once]
    B --> C[Unit and integration tests]
    C --> D[Package and publish immutable artifact]
    D --> E[Attach test and provenance evidence]
    E --> F[Verify artifact identity]
    F --> G[Deploy to test]
    G --> H[Test deployed package]
    H --> I{Quality gate passes?}
    I -- No --> X[Stop and report]
    I -- Yes --> J[Promote same artifact to staging]
    J --> K[Staging verification and approval]
    K --> L[Promote same artifact to production]
    L --> M[Post-deployment verification]
```

CI and CD may run within a single pipeline system or across integrated systems. Regardless of architecture, the handoff boundary must be clear: CI provides the artifact and evidence; CD verifies them and deploys the exact artifact to the chosen target.

## 2. Why build once and promote the same artifact?

If each environment rebuilds separately, the same commit can yield different packages because:

- Dependencies are unpinned or the registry returns different contents.
- Base images, compilers, SDKs, or build tools have changed.
- Build timing alters metadata, timestamps, or packaged contents.
- Build scripts receive different environment variables and produce different outputs.
- Runners or build environments differ in architecture and operating system.

When building once, the pipeline tests a specific artifact and moves that exact artifact through environments. Staging and production can use different endpoints, secrets, and configurations, while the software payload being deployed stays identical.

This creates an auditable chain of evidence: source commit → build pipeline → artifact digest → test results → deployments. If production fails, the team can identify the exact package running and compare it with the package that was tested.

Building once does not mean environment configurations must be identical. Runtime settings, secret references, replica counts, routing, and resource limits are provided per environment, provided they do not alter the verified artifact content.

## 3. Immutable artifact identifiers

Each release package needs an identifier precise enough that CD cannot accidentally pull different content. Human-readable tags such as `4.2.0` are useful for people, but if the registry allows tag overwrites, a tag does not guarantee immutable content.

For container images, reference by digest:

```text
registry.example.com/orders-api@sha256:0123456789abcdef...
```

For packages or binaries, use the corresponding checksum or content hash. The pipeline should capture the digest/checksum returned by the registry or packaging tool and store it in release metadata. Do not fabricate values or infer digests from tag names.

Principles to apply:

- Release artifacts are never overwritten after publishing.
- Important release tags are protected by registry policy.
- Deployment manifests reference verified digests/checksums.
- Each build carries a build ID, source commit, and creation timestamp.
- Retries or promotions reuse the exact approved artifact identifier.
- Old artifacts are retained for the duration needed for rollback and investigation.

If a fix is needed after a package is published, produce a new build and artifact with a new identifier. Do not replace content under the same digest or release tag already used by earlier environments.

## 4. Binding test evidence to the exact artifact

A pipeline should not merely record "green build" and allow deployment. It must know exactly which artifact was tested, where it was tested, with which tool versions, and whether the results remain valid.

Evidence typically includes:

| Evidence | Question answered |
|---|---|
| Build record | Which commit and pipeline run produced the artifact? |
| Unit/integration test results | Which tests ran and what were the outcomes? |
| Package/deployment test | Can the actual package be installed and started? |
| Security scan | Are there vulnerabilities or policy violations to address? |
| SBOM | Which software components are inside the artifact? |
| Signature/provenance | Can the artifact's origin and integrity be verified? |
| Compatibility evidence | Is the artifact compatible with supported schemas, APIs, and consumers? |
| Environment verification | With what configuration did the package operate in a test environment? |

Evidence must be tied to the artifact's digest or content identifier. Scan results for digest A do not automatically prove digest B is safe, even if both artifacts share a tag or commit. When policy requires re-evaluation due to newly disclosed vulnerabilities or risk changes, the pipeline should re-run the appropriate assessment against the stored artifact.

## 5. Release metadata and handoff manifests

Release metadata is the record describing an artifact and its promotion eligibility. Metadata enables CD stages to share a single source of truth instead of passing scattered version strings through pipeline variables.

An illustrative manifest:

```yaml
release:
  id: orders-api-4.2.0
  source:
    repository: platform/orders-api
    commit: 4f8a2c1
  artifact:
    uri: registry.example.com/orders-api
    digest: sha256:0123456789abcdef...
  build:
    run_id: build-1842
    status: passed
  evidence:
    unit_tests: passed
    integration_tests: passed
    security_scan: passed
    sbom: available
    provenance: verified
  promotion:
    eligible_for_staging: true
    eligible_for_production: false
```

These values illustrate structure only, not a mandatory schema for a specific tool. The `eligible_for_production` status should be updated only once additional gates—such as staging verification and approval—have completed. A user-entered boolean should never substitute for system-verified results.

Manifests may be stored alongside the artifact or in a release management system. Protect integrity, maintain change history, and link metadata to the digest to prevent altering release records without an audit trail.

## 6. CD stages and promotion conditions

Each environment verifies a distinct set of conditions. The pipeline must clearly define what has to pass before an artifact advances.

### Post-build verification stage

Before deploying, verify that the artifact is published, its digest matches, signatures are valid, and required tests succeeded. If the package cannot be downloaded, has the wrong architecture, or lacks required files, stop before touching any environment.

### Test/integration stage

Deploy the artifact into a test environment and verify the published package itself. Run smoke tests, integration tests, contract tests, or migration checks as appropriate. Testing the packaged artifact catches issues unit tests miss, such as wrong entrypoints, missing files, or invalid runtime configuration.

### Staging stage

Promote the same digest to staging with staging configuration. Verify startup, readiness, dependency connectivity, critical business flows, performance, and rollout behavior. Staging should mirror production in key characteristics while using isolated data and credentials.

### Production stage

Before deploying, re-verify the digest, target ID, configuration, capacity, approval, and change window if required. Execute the rollout per the chosen strategy, monitor health and traffic, and mark the release complete only after post-deployment verification meets criteria.

Not every project requires a separate environment for every step. However, mandatory evidence and promotion criteria must be defined according to the service's risk.

## 7. Separating artifacts from environment configuration

An artifact contains the application payload and dependencies needed to run. Environment configuration describes how the application connects and operates at a specific target.

For example, the same image `orders-api@sha256:...` can be deployed with:

- Staging or production database endpoints.
- Different replica counts and CPU/memory requests and limits.
- Environment-specific feature flags and routing policies.
- Secret references from the corresponding secret manager.
- Timeouts, connection pools, and concurrency limits sized for capacity.

Never bake passwords, tokens, or private keys into the artifact. The pipeline should retrieve secrets using a least-privilege identity and only in the step that needs them. Sensitive values must never be written to release manifests or logs.

If configuration is packaged separately as an artifact, it also requires versioning and integrity checks. The release record should specify which configuration version was applied alongside the application artifact so deployments are reproducible.

## 8. Quality gates and stop conditions

A quality gate is a check the pipeline must evaluate before allowing progression to the next stage. Gates should be defined as automatically verifiable outcomes tied to a specific artifact, environment, or deployment plan.

Example gates:

- Required build and tests succeeded.
- Artifact digest matches release metadata.
- Signature and provenance are verified.
- Security scan has no violations exceeding policy thresholds.
- Package installs and starts in the test environment.
- API contracts and schema migrations are compatible with supported versions.
- Staging smoke tests and performance metrics meet thresholds.
- Production target, capacity, configuration, and approval are valid.
- Post-deployment health and business metrics remain within guardrails.

Gates must distinguish blockers from warnings. For example, a digest mismatch is a blocker; a minor performance warning might be handled under an approved policy. Operators should not be allowed to bypass critical gates by toggling pipeline variables without proper authorization and an audit trail.

When a gate fails, the pipeline must halt promotion and record the failed condition, artifact, and stage. Do not automatically build a different artifact and continue remaining stages under the same release ID.

## 9. Approvals must bind to the artifact and deployment plan

Production approval must authorize a specific change. Minimum review contents should include:

- Artifact URI and digest.
- Source commit, build run, and test evidence.
- Target environment, account/project, region, and cluster.
- Service and scope of resources to be modified.
- Applied configuration or secret references.
- Rollout strategy, traffic weights, and guardrails.
- Data migrations, compatibility risks, and recovery plan.

If the digest, target, or scope changes after approval, the pipeline should generate a new deployment plan and require re-review per policy. An approval for one release must not automatically apply to a different artifact merely because the version name is identical.

Approvals may be automated in lower-risk environments, while preserving traceability: who or which policy authorized the next stage, based on what evidence, and at what timestamp.

## 10. Integrating deployment with pipelines idempotently

Pipelines can be re-run due to timeouts, runner restarts, or connection failures. Retries must continue the same selected release and artifact without unintentionally creating a new build.

Key principles:

- Use the release ID and artifact digest as the identifying key for release contents.
- Persist per-stage status: pending, running, succeeded, failed, or rolled back.
- Before applying, inspect the target and current deployment state.
- Use declarative apply or upsert operations where appropriate.
- Migrations and one-off tasks require migration versions, locks, or idempotency keys.
- If a deploy succeeded but the pipeline lost connectivity before recording the result, the retry must read actual state before acting again.
- Do not advance stages until the prior stage has a verified success result.

Idempotence does not mean every operation can be safely repeated without checks. Rotating secrets, taking snapshots, sending notifications, or running migrations requires dedicated deduplication mechanisms.

## 11. Handling failures across stages

A release can fail at any stage. The pipeline should distinguish build errors, test failures, publish failures, deploy failures, and post-deploy verification failures.

**Build or test failure:** do not publish a qualifying artifact or permit promotion. Fix the source and create a new build with a new release identity.

**Publish or integrity check failure:** inspect the registry, permissions, and digest. Never deploy an unverified artifact.

**Test/staging deploy failure:** preserve the artifact and logs for investigation; if caused by environment configuration, fix configuration and re-run the stage with the same artifact after verification. If caused by package contents, create a new artifact.

**Production rollout failure:** halt expansion, preserve deployment records, and evaluate health and data state. Decide between rollback or roll-forward based on compatibility and data state.

**Interrupted pipeline:** recover stage state from the release record and observe the live environment. Do not assume the last operation never occurred just because the pipeline failed to record its outcome.

Each retry should record its reason, stage, attempt number, and result. This prevents infinite pipeline loops or masking systemic failures.

## 12. Linking deployment results to the release record

After each stage, the pipeline should store a deployment record containing:

- Release ID and artifact digest.
- Environment and target ID.
- Stage, start/end timestamps, and status.
- Deployment plan revision and applied configuration.
- Approving person or policy.
- Readiness, smoke test, health, and guardrail results.
- Errors, retries, rollbacks, or remediation actions.

Release records answer key questions: which digest is running in production? What tests did it pass? Who approved it? Did staging run the same artifact? If rollback is needed, what were the previous artifact and corresponding configuration?

Records should be queryable by release, service, environment, and time. Avoid logging secrets or unnecessary personal data in pipeline history.

## 13. Example: promoting Orders API from test to production

Suppose CI builds `orders-api` from commit `4f8a2c1`, runs unit tests, integration tests, and security scans, and publishes an image with a defined digest. The pipeline stores the SBOM, provenance, and test results bound to this digest.

CD reads the release record, verifies the signature and digest, and deploys the image to test. Smoke tests and API contract tests run against the published package. Once gates pass, the pipeline promotes the same digest to staging; staging uses isolated databases and secrets, executing order creation, status updates, and performance checks.

After staging verification succeeds, a production deployment plan is created with target ID, scope, configuration, rolling strategy, and readiness thresholds. An authorized reviewer inspects the digest alongside test evidence and approves that exact plan. CD deploys the same image digest to production, monitors the rollout, and runs post-deployment checks.

If the production rollout fails due to misconfigured production settings, the team can fix the configuration and re-run the stage with the same digest after preflight checks pass. If the fault lies in packaged code or dependencies, a new artifact must be built, re-tested, and started as a new release. The pipeline never alters artifact contents under an existing release identity.

## 14. Common mistakes when integrating CI/CD

**Rebuilding in each environment:** the production artifact is no longer the tested package. Use the same digest across stages.

**Passing only mutable tags:** the pipeline may pull content different from what was approved. Verify digests/checksums.

**Test evidence not bound to the artifact:** test results from one build are mistakenly applied to another. Link evidence to artifact identity.

**Deploying before the prior stage completes:** parallel execution or bypassed gates let unqualified packages advance. Manage stage dependencies.

**Embedding secrets in packages:** the same artifact is no longer safe to promote and secrets may leak. Separate sensitive configuration from artifacts.

**Generic approvals:** reviewers cannot tell which digest or scope is being approved. Bind approvals to a specific deployment plan.

**Retries unintentionally creating new releases:** the pipeline rebuilds or re-runs migrations. Persist release state and design idempotent operations.

**Not storing deployment records:** hard to identify running contents or trace incidents. Record release ID, digest, target, and per-stage outcomes.

## 15. Promotion pipeline design checklist

Before putting a CI/CD workflow into operation, confirm:

- CI identifies the source commit and builds artifacts through a reproducible process.
- Artifacts are published once with immutable digests/checksums.
- Test results, scans, SBOMs, signatures, and provenance are bound to the exact artifact.
- CD fetches artifacts from release metadata and verifies identity prior to deployment.
- Deployment stages promote the same artifact digest without per-environment rebuilds.
- Configurations and secrets are supplied separately per environment.
- Each stage has quality gates, timeouts, stop conditions, and machine-readable results.
- Staging verification tests the published package in a production-like environment.
- Production approval binds to the digest, target, scope, and plan revision.
- Retries continue the same release and inspect actual state before re-applying.
- Rollback/roll-forward plans have compatible artifacts, configurations, and data.
- Release records store evidence, approvers, targets, and deployment results.

Binding deployment stages to verified packages turns CI/CD into an evidence-backed handoff chain. When artifacts are built once, immutably identified, checked at every gate, and promoted intact across environments, teams know exactly what is running, why it was permitted to release, and how to trace it during an incident.
