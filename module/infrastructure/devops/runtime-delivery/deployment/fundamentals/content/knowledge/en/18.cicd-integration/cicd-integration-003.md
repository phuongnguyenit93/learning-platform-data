# Promoting the Same Package Identity Across Environments

A reliable CI/CD workflow must guarantee that the version tested in staging is the exact version promoted to production. If a pipeline rebuilds source code for each environment, outputs can differ even from the same commit: dependencies resolve at different times, base images change, build tool versions drift, or environment variables accidentally leak into the artifact. During an incident, teams also struggle to prove which exact binary was tested and which is currently running.

The solution is to build the artifact once, establish its identity with an immutable digest, and promote that same artifact across environments. Each environment can use its own configuration, secrets, quotas, and endpoints, while artifact contents remain unchanged. CI produces the artifact and build evidence; CD selects targets, applies approved configuration, evaluates release conditions, and records results.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this lesson focuses on connecting CI to CD so the same artifact moves from development/test to staging and production. Key topics include artifact identity, digests, registries, signatures, provenance, per-environment configuration, promotion gates, release evidence, and traceability during rollbacks.

## 1. What is artifact identity?

An artifact is the deployable output of a build process. Depending on the application, an artifact may be a container image, package, binary, archive, chart, frontend bundle, or packaged set of manifests.

Artifact identity is the information that uniquely specifies exact artifact contents. For container images, a digest is typically represented by a hash algorithm and value, such as `sha256:...`. For packages or archive files, a checksum computed from file contents can be used.

Common identifiers include:

- **Source revision:** the commit or revision of source code used to build.
- **Build ID:** the identifier of the pipeline run that created the artifact.
- **Version/tag:** a human-readable name, such as `2.4.1` or `release-2026.12`.
- **Digest/checksum:** an immutable content identifier.
- **Registry/repository:** where the artifact is stored.
- **Platform metadata:** CPU architecture, operating system, or manifest platforms supported by the artifact.

Tags help humans recognize versions, but they can be moved if the registry permits overwriting. Digests are tied to specific content and are therefore far better suited as deployment identifiers. A release record should store both the tag for readability and the digest to pinpoint exact contents.

### 1.1. How do tags and digests differ?

For example:

~~~text
registry.example.com/payments/api:2.4.1
registry.example.com/payments/api@sha256:8b1f...d920
~~~

Tag `2.4.1` is a reference name. If the registry permits overwriting tags, the same tag can point to different digests at different times. Referencing by digest identifies the exact content that was tested.

In a pipeline:

- Images can be built and pushed with a tag containing the commit or build number.
- After pushing, capture the digest returned by the registry.
- Record the digest in release metadata.
- Use that digest in all subsequent deployment steps.
- Never re-resolve mutable tags in each environment.

Do not store only tags in deployment manifests and assume they always point to the original contents.

### 1.2. Digests of multi-platform images

An OCI image index can reference multiple child image manifests, such as `linux/amd64` and `linux/arm64`. When deploying the same index digest across environments, the runtime can select the child manifest matching the node architecture.

What must remain consistent is the digest of the index that was tested and promoted. If a pipeline replaces the index with a child manifest or rebuilds images separately per architecture, the relationship between the index-level digest and per-platform digests must be explicitly recorded. Two images with different digests must never be treated as the same artifact merely because they share a tag.

## 2. Build once, promote many

The build-once, promote-many model decouples creating software content from deploying that content.

### 2.1. Build stage

CI performs:

1. Check out the defined source revision.
2. Use a controlled build toolchain and dependency policy.
3. Run compilation, unit tests, static analysis, and required checks.
4. Package the artifact.
5. Compute the digest or capture the digest from the registry.
6. Generate SBOM, provenance, and related evidence.
7. Sign the artifact or generate attestations per policy.
8. Store the artifact and release metadata where they can be retrieved.

After this stage, the artifact has an identity. The CD pipeline does not need to recompile source code to deliver the same content to another environment.

### 2.2. Promotion stage

CD receives the artifact identity and target environment. Each promotion should:

- Verify that the artifact exists and its digest matches.
- Verify signatures, provenance, and build policy if required.
- Select environment-specific configuration.
- Check permissions, quotas, dependencies, and preflight conditions.
- Run approval or policy gates.
- Deploy the exact selected digest.
- Verify the runtime is running the right digest.
- Record release events and outcomes.

Promotion does not mean copying source code or rebuilding packages. It is the process of authorizing the same artifact to be deployed into a new environment after meeting conditions.

### 2.3. General flow

~~~mermaid
flowchart TD
    A["Locked source revision"] --> B["CI builds once"]
    B --> C["Test, scan, and package"]
    C --> D["Push artifact to registry"]
    D --> E["Record digest, SBOM, provenance, and signature"]
    E --> F["Deploy digest to test"]
    F --> G{"Test gate passes?"}
    G -->|No| H["Stop promotion and handle failure"]
    G -->|Yes| I["Promote same digest to staging"]
    I --> J{"Staging gate and approval pass?"}
    J -->|No| H
    J -->|Yes| K["Promote same digest to production"]
    K --> L["Post-deployment verification"]
    L --> M["Record release evidence"]
~~~

Environments may not follow this exact sequence in every organization. There may be dedicated integration, performance, security, or pre-production stages. The principle remains that the same artifact identity is preserved across promotion stages.

## 3. Why not rebuild in each environment?

Rebuilding per environment can produce multiple distinct artifacts from the same source revision. Differences can arise from:

- Dependencies downloaded from repositories at different times.
- Changes in base images or package managers.
- Different compiler, SDK, or build plugin versions.
- Different file ordering, timestamps, or metadata inside archives.
- Build scripts reading environment variables or secrets that alter package contents.
- An unpinned dependency or a registry serving a different version.
- Builds running on runners with different toolchains.

When that happens, staging tests are no longer direct evidence for the artifact running in production. Investigation also becomes harder because digests cannot be matched.

### 3.1. When are different artifacts intentional?

Some systems generate separate artifacts per platform, CPU architecture, or runtime. This can be valid if each artifact is clearly identified and backed by a corresponding test matrix. However, never silently build differently just because target environments differ.

If separate artifacts are genuinely necessary:

- Specify the platform/variant and digest of each artifact.
- Prove each variant was built from the corresponding source revision.
- Run tests on the exact variant to be deployed.
- Bind each variant to promotion policies and release records.
- Never claim artifacts are identical if their digests differ.

For multi-platform containers, a shared image index digest can be kept while allowing the runtime to select the appropriate platform manifest, provided the pipeline strictly controls the child manifests.

## 4. Registries and immutability rules

An artifact registry stores packages or images for CI/CD consumption. Registries should support access controls, retention, auditing, and retrieval by digest.

### 4.1. Organizing repositories by purpose

Repositories can be organized by service or domain:

~~~text
registry.example.com/platform/order-api
registry.example.com/platform/catalog-api
registry.example.com/platform/web-frontend
~~~

Separate repositories for dev, staging, and production are not strictly required. A shared repository with immutable digests allows the same artifact to be referenced across environments. Pull/promotion permissions can be scoped by pipeline and target identity.

### 4.2. Do not overwrite released artifacts

Rules to enforce:

- Published release tags cannot be overwritten.
- Digests serve as the primary identity in deployment records.
- Push permissions and promotion permissions are separated when needed.
- Artifacts used in production have appropriate retention.
- Artifact deletion accounts for rollback windows and audit requirements.
- The registry logs who pushed, pulled, tagged, deleted, or modified policies.

If the registry does not support immutable tags, the pipeline must use digests and tag-control policies. Digests do not replace delete permissions; an artifact can still become unavailable if deleted from the registry.

### 4.3. Retention and rollback capability

Artifacts from prior versions must be kept for as long as the organization commits to supporting rollbacks. Retention should consider:

- Number of releases retained.
- Support duration per release.
- Audit/compliance retention periods.
- Recovery capability from registry backups.
- Dependencies or base images that may have been retracted.

Do not clean up old artifacts immediately after a new release succeeds while the rollback window remains open.

## 5. Environment configuration without altering the artifact

The same artifact often needs to connect to different endpoints and resources in each environment. For example:

- Development uses local or dev databases.
- Test uses isolated test databases and dependencies.
- Staging uses a sandbox or production-like environment.
- Production uses live endpoints, identities, and quotas.

These values belong to deployment or runtime configuration and should not be hardcoded into the artifact when they can be supplied externally.

### 5.1. Configuration categories

| Category | Examples | Management approach |
|---|---|---|
| Runtime config | Port, log level, timeouts, feature flags | Per-environment config files or config service |
| Endpoints | Database host, API URL, broker address | Environment-specific configuration |
| Secrets | Passwords, tokens, private keys | Secret manager or workload identity |
| Resource policy | Replicas, CPU/memory, autoscaling | Manifests/overlays or platform policy |
| Business policy | Business limits, rollout percentages | Reviewed and versioned configuration |
| Deployment metadata | Target, release ID, digest | Release manifest or deployment record |

Never bake production passwords, API keys, or certificate private keys into image layers, persisted build arguments, or source repositories. Artifacts must preserve the same identity; secrets are provided at runtime according to permissions and target.

### 5.2. Externalized configuration

An example release manifest referencing the same image digest with different per-environment configuration:

~~~yaml
artifact:
  image: registry.example.com/order-api@sha256:8b1f...d920
  source_revision: 7d92a1f
  build_id: build-1842

targets:
  staging:
    replicas: 2
    config_ref: config://order-api/staging/rev-18
    secret_ref: secret://order-api/staging
  production:
    replicas: 6
    config_ref: config://order-api/production/rev-42
    secret_ref: secret://order-api/production
~~~

This is an illustrative example, not a standard schema for a particular tool. The key point is that the image digest stays constant while config references and secret references are selected per target.

### 5.3. Config revisions must also be traceable

If the artifact remains unchanged while production configuration changes, runtime behavior can still change. Therefore, release records should capture:

- Artifact digest.
- Config revision/hash.
- Secret version or secret reference, without storing secret values.
- Feature flag snapshot or revision.
- Infrastructure/manifest revision.
- Target environment identity.

This enables investigations to distinguish code-induced differences from configuration-induced differences.

## 6. Provenance, SBOM, and artifact signatures

A digest identifies artifact contents. Assessing whether the artifact is trustworthy requires additional evidence about its origin and how it was produced.

### 6.1. Build provenance

Provenance describes how an artifact was built and from what inputs. Depending on the system, evidence may include:

- Source repository and commit.
- Build workflow or pipeline identity.
- Builder image/toolchain.
- Dependencies and base images.
- Build parameters.
- Build timestamp and environment.
- Resulting artifact digest.

Provenance should be generated by a trusted builder or system identity. A self-reported JSON file written by a user does not inherently prove the build ran as described.

### 6.2. SBOM

A Software Bill of Materials lists packaged software components, such as libraries, packages, versions, and dependency relationships. SBOMs help assess components for vulnerabilities or license obligations.

SBOMs should be bound to the artifact digest. If the artifact changes, an old SBOM may no longer describe its contents accurately. Formats such as SPDX or CycloneDX can be used depending on tooling and requirements.

### 6.3. Signatures and attestations

Digital signatures verify that an artifact or statement was signed by a trusted identity and has not been modified after signing. Attestations can carry claims about builds, tests, scans, or policy outcomes.

During promotion:

1. Identify the target digest.
2. Locate signatures and attestations attached to the digest.
3. Verify signer identity and trust policy.
4. Verify provenance points to an allowed source/workflow.
5. Check SBOM and security policy results.
6. Reject promotion if evidence is missing, mismatched on digest, or non-compliant with policy.

Never verify a signature merely by checking that a signature file exists. Verify the cryptographic signature, identity, issuer, expiration, and trust policy.

### 6.4. Test evidence must bind to the right artifact

A test report is meaningful only for the artifact against which the tests executed. Release evidence should link:

- Artifact digest.
- Test suite and test run ID.
- Environment/test data revision.
- Results and execution timestamp.
- Test harness version.
- Applied policy version or thresholds.

If tests run against a mutable image tag that is later overwritten, it becomes difficult to prove the test report applies to the production digest. Therefore, tests should pull artifacts by digest or record the exact digest tested.

## 7. Promotion gates between environments

A promotion gate is a set of conditions that must pass before the same artifact advances to the next environment. Gates can be automated or require human approval.

### 7.1. Gates at each stage

| Stage | Common checks | Evidence |
|---|---|---|
| Build | Compile, unit tests, lint, static analysis | Build record and test reports |
| Artifact publication | Digest, signature, provenance, SBOM | Registry metadata and attestations |
| Integration/test | Contract tests, integration, migration tests | Digest-bound test runs |
| Staging | Smoke, performance, security, operational readiness | Staging verification record |
| Production approval | Change window, risk, owner, approval | Approval record and release plan |
| Post-deploy | Runtime digest, health, SLI/SLO, business checks | Deployment verification evidence |

Gates need unambiguous pass/fail criteria. If observability systems lose data or sample size is insufficient, the outcome should be inconclusive/pause rather than automatically passing.

### 7.2. Promotion does not mean auto-deploying every environment

A pipeline may automatically promote to test and staging while requiring approval before production. Approval must bind to:

- Artifact digest.
- Target environment.
- Config/manifest revision.
- Validity window.
- Rollout scope and strategy.

If the artifact or plan changes after approval, re-review is required per policy. Never reuse an old approval for a different digest.

### 7.3. Limited reuse of check results

Some evidence can be reused across environments if the artifact digest has not changed, such as unit tests, static analysis, or SBOMs. Environment-dependent checks still need to run again:

- Endpoints and network connectivity.
- Secret access and identity.
- Database migration readiness.
- Capacity and quotas.
- Smoke tests and health checks.
- Production-specific policies or compliance checks.

Build-once does not mean verify-once. The artifact stays the same, but target environments have different conditions requiring appropriate preflight and post-deploy verification.

## 8. Example digest-based promotion pipeline

The following example illustrates pipeline structure conceptually:

~~~yaml
release:
  source_revision: 7d92a1f
  artifact:
    repository: registry.example.com/order-api
    digest: sha256:8b1f...d920
    tag: 5.7.0
  evidence:
    build_id: build-1842
    sbom: sbom/order-api-5.7.0.cdx.json
    provenance: attestations/build-1842.json
    signature: signatures/sha256-8b1f.sig

promotion:
  - environment: test
    deploy: registry.example.com/order-api@sha256:8b1f...d920
    gates:
      - integration-tests
      - contract-tests
  - environment: staging
    deploy: registry.example.com/order-api@sha256:8b1f...d920
    gates:
      - smoke-tests
      - performance-policy
      - security-policy
  - environment: production
    deploy: registry.example.com/order-api@sha256:8b1f...d920
    approval: required
    gates:
      - preflight
      - rollout-health
      - business-verification
~~~

This example uses the same digest across all three environments. Actual gate names, syntax, and YAML structure depend on the CI/CD platform. Never store secret values in release manifests.

### 8.1. Detailed pipeline steps

1. **Checkout:** fetch the locked source revision.
2. **Build:** run the builder with pinned toolchains and dependencies.
3. **Test:** run pre-publish tests.
4. **Publish:** push the artifact to the registry.
5. **Resolve identity:** capture the exact digest from the registry.
6. **Attest:** generate digest-bound SBOM, provenance, and signature.
7. **Test by digest:** deploy to the test environment using that digest.
8. **Promote:** pass the same digest to staging after gates pass.
9. **Approve:** require approval bound to the release digest and target.
10. **Deploy production:** deploy the same digest with production configuration.
11. **Verify:** confirm runtime digest and health/business gates.
12. **Record:** store complete release evidence.

## 9. Verifying the same artifact is actually running

A pipeline may declare the right digest while the runtime runs a different image due to tag re-resolution, caching, wrong manifests, or manual changes. Therefore, actual state must be checked after deployment.

### 9.1. Workload-level verification

On container platforms, read the image reference in the workload spec and the image identity reported by the runtime. Understand the difference between:

- Image reference declared in the manifest.
- Digest of the image index.
- Digest of the platform-specific manifest.
- Image ID displayed by the runtime.

Comparisons must respect registry and runtime semantics. Do not compare strings at mismatched levels and misidentify the artifact.

### 9.2. Release metadata verification

A deployment record should link:

- Release ID.
- Artifact repository and digest.
- Source revision.
- Build ID.
- Config revision.
- Target environment.
- Deployment ID.
- Runtime-observed image identity.
- Rollout outcome and timestamp.

If the runtime digest differs from the approved digest, pause or investigate before marking the release successful.

### 9.3. Detecting tag drift

Tag drift occurs when a tag that previously pointed to one digest is updated to point to another digest. Reduce this risk by:

- Using digests in deployment manifests.
- Enabling immutable tag policies if supported by the registry.
- Restricting tag overwrite permissions.
- Recording digests at publish time and deploy time.
- Auditing tag modifications.
- Checking runtime identity after deployment.

## 10. Same artifact, yet environments still differ

Keeping the same digest controls software contents, but it does not make all runtime factors identical. Behavior may differ due to:

- Configuration or feature flags.
- Secrets and service identities.
- Database or dependency versions.
- Scale and topology.
- Data and traffic.
- Network policies, TLS certificates, or DNS.
- Access permissions and quotas.

Therefore, when staging tests pass but production fails, do not assume the artifact changed. Compare config revisions, target metadata, dependency versions, data shapes, and runtime observations.

### 10.1. Config drift

If the same artifact has differing staging and production configurations, clearly document accepted differences. Any new production config revision following approval must also be recorded in the release record.

### 10.2. Secrets and identity

Secrets must not reside inside artifacts. Each environment uses appropriate secret references and workload identities. Release evidence records only versions/references or necessary metadata, never secret values.

### 10.3. Migrations and compatibility

Having the same artifact does not guarantee the database schema is ready. Migrations must be managed separately, ordered, and compatible with coexisting versions. Release records should specify executed migrations, schema versions, and verification results.

## 11. Rolling back using a known artifact identity

When a new release causes failures, rollback must select the verified artifact digest from a prior release. Do not simply redeploy a tag like `latest` or `stable`, as the tag may have changed.

A rollback workflow:

1. Identify the previous stable release from deployment history.
2. Retrieve its artifact digest and corresponding config revision.
3. Verify the artifact still exists in the registry and its signature/provenance remain valid.
4. Assess compatibility with current schemas, sessions, caches, messages, and dependencies.
5. Select rollback configuration appropriate for current production state.
6. Shift traffic or roll out back to the prior digest.
7. Verify runtime digest, health, SLIs, and business state.
8. Record the rollback event and root cause.

Rolling back code does not automatically revert migrations or written data. Separate artifact rollback from database/config/traffic recovery and evaluate each part.

### 11.1. Artifact retention is a prerequisite for rollback

A digest is useful only if the artifact still exists and can be pulled. Registry retention must keep releases within the rollback window, including images, packages, charts, and associated evidence. Metadata can be retained longer than artifacts, but when rollback is needed, ensure the actual content can be restored.

## 12. Securing the promotion pipeline

Promotion pipelines hold permissions to deliver software into critical environments, so both artifacts and approval workflows must be protected.

### 12.1. Separating CI and CD permissions

- CI has permission to build and publish to appropriate repositories.
- CD has permission to pull artifacts and deploy to designated targets.
- Production deployment identities hold the minimum permissions required.
- Approvers do not necessarily hold permission to modify artifacts.
- Artifact deletion and retention policy modification are separately restricted.

Never use a single credential with administrative access over the entire registry, cluster, and production secrets for every job.

### 12.2. Protecting pipeline definitions

Pipeline definitions, reusable workflows, runner images, and deployment scripts are part of the software supply chain. Ensure you:

- Review pipeline changes like code changes.
- Pin actions/plugins to appropriate versions or digests.
- Restrict runner privileges and isolate runners for sensitive environments.
- Never run untrusted code with production credentials.
- Audit approvals and deployments.
- Protect artifacts and attestations from tampering or replacement.

### 12.3. Promotion policies

Policies can require:

- Digest must exist in an allowed registry.
- Signature comes from a trusted signer identity.
- Provenance points to an approved repository, branch, and workflow.
- SBOM does not violate vulnerability/license thresholds.
- Test evidence binds to the exact digest.
- Artifact is promoted in environment order or holds an approved exception.
- Production target has valid approval and change window.

If a policy fails, the pipeline must store the reason and evidence for investigation; never bypass gates via an unaudited environment variable.

## 13. Common mistakes when promoting artifacts

| Mistake | Consequence | Improvement |
|---|---|---|
| Rebuilding source in each environment | Different artifacts despite same commit | Build once and promote digest |
| Storing only tags | Tag may point to different content | Record and deploy by digest |
| Registry allows overwriting release tags | Test evidence no longer matches artifact | Immutable tag policy and digest verification |
| Test reports not bound to digest | Cannot prove production artifact was tested | Bind reports to digest/build ID |
| Baking config or secrets into images | Same artifact cannot be safely reused across environments | Externalize config and secrets |
| Sharing CI/CD credentials | Runners or jobs gain excessive privileges | Separate identities and least privilege |
| Promoting with missing signature/provenance | Artifact lacks trusted origin | Policy verification before deployment |
| Cleaning up old artifacts too early | Cannot roll back to known releases | Retention aligned with rollback window |
| Not checking runtime digest | Declared and actual state may diverge | Post-deploy identity verification |
| Approvals not bound to digest/target | Approvals may be wrongly reused | Bind approvals to specific release records |
| Assuming same digest means identical environments | Overlooks config, data, and dependency drift | Record config revisions and environment metadata |
| Not storing deployment history | Hard to determine prior releases | Store queryable release/deployment records |

## 14. Build-once, promote-many checklist

### Build and artifact

- [ ] Source revision and build toolchain are defined.
- [ ] Dependencies and base images are pinned per policy.
- [ ] Artifact is built once per release.
- [ ] Digest is captured from the registry after publishing.
- [ ] Release tags cannot be overwritten or the pipeline uses digests as identity.
- [ ] Multi-platform image indexes and child manifests are properly handled.

### Evidence and security

- [ ] Test reports are bound to the exact artifact digest.
- [ ] SBOM is generated for the artifact.
- [ ] Provenance identifies source, builder, and workflow.
- [ ] Signatures/attestations are verified against trust policy.
- [ ] CI and CD use least-privilege identities.
- [ ] No secret values appear in artifacts or release metadata.

### Promotion

- [ ] Each environment receives the same artifact digest.
- [ ] Configuration, secret references, and resource policies are selected per target.
- [ ] Preflight and environment-specific gates pass.
- [ ] Approval binds to digest, target, and plan revision.
- [ ] Artifacts are never rebuilt during promotion.
- [ ] Exceptions are recorded with an owner.

### Post-deployment and rollback

- [ ] Runtime-observed image identity matches the approved digest.
- [ ] Config revision and target metadata are stored.
- [ ] Health, SLI/SLO, and business verifications pass.
- [ ] Release evidence and deployment history are retrievable.
- [ ] Prior artifacts remain in the registry per rollback policy.
- [ ] Rollback compatibility with schemas, sessions, caches, and dependencies has been assessed.

## 15. Measuring promotion pipeline quality

Useful metrics include:

- **Artifact identity consistency:** percentage of environments running the exact approved digest.
- **Build-once compliance:** percentage of releases that do not rebuild artifacts between environments.
- **Promotion lead time:** time from when an artifact becomes eligible to when it is promoted.
- **Gate pass/fail rate:** percentage of releases passing or blocked at each stage.
- **Provenance/signature verification rate:** percentage of artifacts with valid evidence.
- **Runtime digest mismatch count:** number of times actual runtime differs from the release record digest.
- **Rollback artifact availability:** percentage of prior releases still pullable within the rollback window.
- **Configuration drift count:** number of unplanned configuration differences between environments.
- **Evidence completeness:** percentage of releases with complete source, digest, test, approval, and deployment records.

Metrics must be interpreted alongside risk level and application type. Fast promotion is meaningless if gates are skipped; build-once is insufficient if runtime configuration is uncontrolled; high digest consistency does not prove data and dependencies are compatible.

## 16. Conclusion

Promoting the same artifact identity across environments directly links test results to what runs in production. CI should build and publish once, capture the digest, generate SBOM/provenance/signatures, and bind test evidence to that digest. CD promotes the exact digest across targets, applies separate configuration, runs appropriate gates, and records release metadata.

Artifact identity must remain immutable; tags only help humans read versions, while digests identify contents. Configuration, secrets, resource policies, and migrations are managed separately per environment. After deployment, verify the runtime digest and business state; during rollback, use a known release digest and check data compatibility. Organized this way, CI/CD can prove which artifact was built, tested, approved, deployed, and recovered.
