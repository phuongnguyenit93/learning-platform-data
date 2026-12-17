# Promoting Artifacts with Preserved Package Identity Instead of Environment-Specific Rebuilds

CI/CD pipelines commonly deploy the same application across multiple environments: testing, staging, pre-production, and production. A risky approach is re-running builds for each environment—passing a branch name or version and producing a new package for every deployment. Even when the source code appears identical, separate builds may resolve different dependencies, use different toolchains, pick up different environment variables, or run altered scripts. Consequently, the artifact tested in staging may not be the exact artifact shipped to production.

Promotion solves this by building the artifact once in a trusted process, assigning an immutable content identifier, and advancing that exact artifact through each stage. Every environment receives the same package identity and digest; approval decisions, deployment configurations, and check statuses are recorded separately per promotion. Environment-specific configuration is handled outside the artifact via versioned and separately controlled runtime or deployment configuration.

Package identity must be preserved throughout promotion. For OCI images, the manifest or image index digest identifies the exact consumed content; for other packages, use package/version coordinates paired with registry-supported checksums or digests. Tags like `latest`, `stable`, or `production` can shift, so they are insufficient to prove two environments are running the exact same artifact.

This lesson guides the design of identity-preserving promotion rather than environment-specific rebuilds. Topics include build once/promote many, package identity, provenance and signatures, separating configuration from artifacts, registry copy semantics, security gates, deployment records, rollbacks, and integrity testing.

## Learning Objectives

After completing this lesson, learners will be able to:

- Explain why rebuilding per environment weakens proof that an artifact was verified.
- Define package identity using coordinates, versions, digests, manifests, and related metadata.
- Design a build-once workflow that promotes the exact same artifact across environments.
- Distinguish immutable artifacts from mutable tags/aliases.
- Preserve and verify provenance, signatures, SBOMs, and attestations during promotion.
- Separate environment configuration, secrets, and deployment parameters from released binaries/packages.
- Handle registry differences, manifest conversions, and referrers when copying artifacts.
- Record approvals, promotion events, deployment digests, and rollbacks for auditing.
- Test that staging and production artifacts share the exact same content identity.

## 1. Why You Should Not Rebuild Packages per Environment

### Rebuilds Create a New Input

A fresh build can produce different content even when the source revision has not changed. Causes include:

- Dependency ranges re-resolve to newer versions.
- Registries or mirrors return a different package.
- Base images, compilers, SDKs, or build plugins changed.
- Build scripts incorporate timestamps, random values, or external data.
- Environment variables or build arguments differ between staging and production.
- Caches hold different contents or were populated by a job in another trust tier.
- Signing, packaging, or archive-normalization tools produce differing output.
- The build pulls extra source or submodules from mutable branches.

If staging was verified on digest A while production is rebuilt as digest B, A's scan results and approvals do not prove B is safe. Sharing the same source commit is only partial evidence; it does not prove two artifacts share identical bytes or manifests.

### Build Once, Promote Many

Recommended model:

1. Build the artifact from an accepted source revision on an appropriately trusted runner.
2. Lock dependencies and toolchain; produce an immutable artifact.
3. Compute the digest and generate provenance/SBOM/signatures bound to that artifact.
4. Push the artifact to a candidate or release-candidate repository.
5. Scan and evaluate policies against that exact digest.
6. Promote that exact digest through staging and subsequent environments.
7. Apply environment-specific deployment configuration separately, with versioning and approvals.
8. Deploy the exact promoted digest and record the outcome.

Each promotion is an auditable event. Promotion may attach metadata or attestations recording which gates the artifact passed, but it must never silently alter package contents.

### When Rebuilding Is Required

A rebuild is warranted when source, dependencies, toolchain, or build definitions change; when an artifact is defective or vulnerable; or when a genuinely distinct variant is required. In those cases, the new artifact must be treated as a new candidate: new digest, new provenance, new scans, and new approvals.

Never call a rebuild a promotion. If content changes, generate a new artifact identifier and rerun relevant gates. Moving an old tag onto a new artifact does not transfer prior approval.

## 2. Defining Package Identity

### Identity Combines Coordinates and Content

A package name or version alone does not always uniquely determine bytes. A reliable identifier combines ecosystem-appropriate attributes:

| Component | Role |
|---|---|
| Ecosystem/type | OCI image, npm, Maven, NuGet, Python wheel, binary bundle, or other format |
| Registry/repository | Artifact storage location |
| Namespace/package name | Logical package coordinates |
| Version/tag | Version label or alias |
| Digest/checksum | Immutable content identifier |
| Manifest/index | Description of package, layers, or sub-artifact set |
| Platform | OS/architecture/variant if multi-platform |
| Provenance | Source, builder, workflow, and build parameters |
| Signature/attestation | Verification evidence and related checks |

In traditional package managers, version plus lockfile checksum can identify a package. For container images, the manifest or image index digest typically identifies what is pulled and deployed. Be explicit about which digest is measured: manifest, index, config, and layer digests have distinct meanings.

### Digests Are the Basis for Deployment

Tags can change over time. A tag like `1.4`, `stable`, or `production` can be updated to point to a new digest. Therefore:

- Use digests when promoting and deploying.
- Record tags as search metadata, never as sole evidence.
- Verify the digest after downloading from the target repository.
- Tie deployment records to the actual digest received by the runtime.
- When using multi-platform image indexes, record both the index digest and the platform manifest selected by the runtime for investigations.

Never infer identical content simply because two registries display the same name and tag. Compare digests according to registry format and canonicalization rules.

### Multi-Platform Artifacts

An image index can reference multiple manifests for different architectures. Promotion must preserve the index and child manifests, or clearly prove that any conversion preserved per-platform content. If deploying on `amd64` and `arm64`, verify the runtime selects the proper child manifest from the approved index.

If a target registry lacks support for a platform or media type, do not rebuild ad hoc in the target environment. Build the platform variant as a separate artifact in the trusted build pipeline, record separate provenance, and run it through the same security gates before promoting.

## 3. Designing a Build-Once Workflow

### Locking Build Inputs

To keep artifacts reproducible and verifiable:

- Pin source revisions, submodules, and generated sources.
- Use lockfiles or immutable dependency constraints.
- Pin base images, compilers, SDKs, build plugins, and actions/tools.
- Record build arguments that influence output.
- Restrict build network egress; use controlled dependency proxies.
- Never fetch scripts or tools from mutable URLs during builds.
- Keep secrets out of build outputs and never bake credentials into image layers.
- Record builder identity, workflow run ID, and build timestamp.

Hermetic or near-hermetic builds reduce reliance on external state. If a build requires network access, record dependency origins and exact consumed digests.

### Producing a Single Candidate

A build job should create a candidate artifact with a unique identifier, such as commit ID plus build run ID. Once produced:

1. Compute the digest from the final artifact.
2. Generate an SBOM for that exact digest.
3. Generate provenance describing source, builder, workflow, and parameters.
4. Sign the artifact or attestation per trust policy.
5. Upload to a candidate repository with restricted write access.
6. Read back the artifact by digest and verify content post-upload.

Never produce one candidate for staging and a different candidate for production. All environments must reference the exact same verified digest.

### Never Let Environment Configuration Alter the Package

Values such as service URLs, feature flags, endpoints, cluster names, and log levels should be supplied at deploy time or runtime wherever architecture allows. Never embed production secrets or environment-specific endpoints into binaries during build.

If an application requires packaged config files, separate immutable product defaults from environment-specific deployment configuration. Deployment configuration must be versioned, reviewed, and controlled independently; it must never change the digest of the promoted artifact.

## 4. Separating Artifacts from Environment Configuration

### Runtime and Deployment Configuration

Each environment may require distinct:

- API/database/message broker endpoints.
- Secret references or workload identity bindings.
- Resource requests/limits and autoscaling policies.
- Feature flags, logging levels, and telemetry destinations.
- Network policies, ingress/egress, and certificate references.
- Replica counts, rollout strategies, and health checks.
- Backup, retention, or data migration policies.

These values belong in deployment configuration or a secret manager and should never force rebuilding the application package.

For example, a deployment manifest can reference an image by digest while configuring endpoints and replicas at the deployment layer:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: service-a
spec:
  template:
    spec:
      containers:
        - name: app
          image: registry.example/release/service-a@sha256:<APPROVED_DIGEST>
          env:
            - name: SERVICE_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: service-a-runtime
                  key: endpoint
```

This is an illustrative structure; schemas and secret management depend on the platform. Secrets should be referenced via a secret manager or workload identity, never committed directly into repository manifests.

### Versioning Configuration Separately

To track which configuration a deployment used, record:

- Deployment configuration repository and commit.
- Config bundle version or digest.
- Secret reference/version if supported, without logging secret values.
- Environment and approval record.
- Deployed artifact digest.
- Deployment run ID and timestamp.

The same application digest can be deployed with different configurations in staging and production. That does not alter package identity, but it must be governed and audited as a separate deployment change.

### Avoiding Build-Time Environment Branching

Patterns like `if ENV=production then compile ...` or substituting endpoints into binaries during packaging produce different artifacts per environment. If compile-time features or platform-specific outputs are genuinely required, treat each variant as a distinct artifact with explicit justification, origin, digest, provenance, and gates. Never claim distinct variants share the same package identity.

## 5. Promoting Across Repositories and Environments

### Candidate, Staging, and Release Repositories

A registry can partition repositories by lifecycle state:

| Zone | Purpose | Typical Write Access |
|---|---|---|
| Candidate | Stores freshly built artifacts awaiting verification | Trusted build publisher |
| Verified/staging | Stores scanned artifacts awaiting staging deployment | Promotion service |
| Release | Stores artifacts eligible for production deployment | Release promotion principal |
| Retained/archive | Retains artifacts for rollback and auditing | Retention service or approved admin |

Splitting repositories creates permission boundaries when the registry lacks fine-grained action scoping. However, repository names alone do not enforce policy; configure matching ACLs, tokens, and network controls.

### Copy, Retag, and Promote

Common operations carry distinct semantics:

- **Retag:** creates or updates a tag pointing to the same manifest/digest. Content stays identical, though mutable tags can shift.
- **Copy/replicate:** transfers manifests and blobs to another repository or registry. Requires post-copy digest verification.
- **Promote:** advances an artifact to a higher-trust state or repository after policies/approvals pass.
- **Rebuild:** produces a new artifact from source/build inputs; digest may differ and requires fresh verification.

Never label a rebuild as a promotion. In audit records, log the actual operation type and before/after digests.

### Promotion Must Preserve Digests

When copying between repositories:

1. Verify the source artifact by digest.
2. Copy the manifest and all required blobs/layers.
3. Verify the destination registry stored the complete content.
4. Read back the digest from the destination repository.
5. Compare it against the source digest.
6. Verify signatures, provenance, SBOM, and attestations are retrievable at the destination.
7. Write a promotion record with principal, source/destination, digest, approval, and timestamp.

If the digest changes because the registry converts media types, re-serializes manifests, or alters content, halt automated promotion. Investigate the cause and determine whether this represents a new artifact or a canonicalized equivalent per verifiable rules. Never treat two different digests as identical simply because names/tags match.

## 6. Preserving Signatures, Provenance, SBOMs, and Attestations

### Signatures Bind to Specific Content

Artifact or attestation signatures typically bind to a digest. If the digest remains unchanged, the signature continues verifying content after promotion—provided verifiers can locate the signature and trust policies remain valid. If the digest changes, old signatures do not validate new content.

Some registries store signatures/referrers in specific namespaces or repositories. Copying an image does not guarantee signatures and attestations are copied automatically. Check:

- Are signatures transferred alongside the artifact?
- Are referrers or linked artifacts replicated?
- Are the trust root and signer identity accepted at the target repository?
- Does policy check source repository and builder?
- Does the SBOM reference the exact subject digest?
- Were attestations dropped because the registry lacks media type support?

If the target registry drops referrers, copy attestations through a controlled process and re-verify subject digests. Never fabricate evidence as if generated during the original build; record promotion events as separate attestations when supplementary metadata is needed.

### Provenance Describes Artifact Origin

Provenance should identify:

- Source repository and immutable revision.
- Builder identity and build platform.
- Workflow/run ID and executed definition.
- Critical dependencies and materials.
- Build parameters influencing output.
- Artifact subject digest.
- Build timestamp and status.

Promotion does not alter original source or builder provenance. You can issue an additional promotion attestation recording which environments the artifact traversed, via which principal, and following which gates/approvals. Keep the two evidence types distinct so creation is never confused with distribution.

### SBOMs Must Match the Promoted Artifact

An SBOM must reference the digest of the artifact it describes. When promoting the same digest, the SBOM still describes the same content, but you must ensure the SBOM file and subject link are stored and transferred intact. If a package is transformed, repackaged, or has layers altered, generate a new SBOM and re-verify.

Never simply copy an SBOM file matching the package name. Verify subject digest, format, producer identity, and storage origin.

## 7. Security Gates Before Every Promotion

### Content and Evidence Verification Gates

Before elevating an artifact to the next trust tier, verify:

- Candidate digest matches the digest recorded at build time.
- Provenance is valid and source revision is acceptable.
- Builder/workflow is on the allowlist.
- Signature is valid against the trust root.
- SBOM exists and its subject digest matches.
- Vulnerability, malware, license, and policy scans meet thresholds.
- Required reviews/approvals are complete.
- Artifact is neither quarantined nor revoked.
- Version/tag was not modified outside policy.
- Destination artifact post-copy digest matches source digest.

Gates must evaluate the exact artifact to be deployed. If scans ran against a tag that subsequently moved before deployment, re-verify the digest.

### Environment-Specific Gates

Staging may admit candidates after automated scans. Production may add manual approvals, soak windows, change records, stricter provenance checks, or rollout verification. Gates may differ per environment, yet the artifact identity remains identical.

| Stage | Minimum Checks | Advancement Condition |
|---|---|---|
| Candidate | Digest, build provenance, SBOM, vulnerability scan | Candidate satisfies policy |
| Staging | Post-copy digest, smoke/integration tests, config review | Tests pass, no artifact drift |
| Pre-production | Regression, performance, operational readiness | Approval per release policy |
| Production | Provenance/signature, approval/change record, digest pin | Promotion/deploy approved |

Environment test outcomes never modify the artifact. If testing uncovers bugs requiring code or binary fixes, produce a new build candidate and rerun gates.

### Approvals Must Bind to the Digest

An approval applies only to the reviewed content. Record digest, source revision, environment, policy version, and approver inside the approval record. If the digest changes post-approval, require new gates and approvals per policy.

Never approve a mutable tag without recording the actual digest at approval time.

## 8. Separating Promotion and Deployment Permissions

### Separating Build Publisher, Promoter, and Deployer

Each principal has a distinct responsibility:

- Build publisher: creates candidates and uploads to the candidate repository.
- Scanner: reads candidates and writes check results.
- Promotion service: copies/promotes gate-passed digests.
- Approver: authorizes advancing to the next environment.
- Deploy job: reads approved digests and deploys.
- Registry administrator: administers policies, retention, and principals outside application workflows.

Build publishers must not self-grant permission to promote to production. Deploy jobs do not need push or overwrite permissions. Promotion services should not hold delete rights on release artifacts if only copying is needed.

### Environment-Scoped Credentials

Use workload identities or short-lived tokens with clear scopes. Production promotion/deploy identities should enforce conditions such as protected repository/workflow, valid ref, environment approval, and exact audience.

Never store production credentials in candidate jobs or shared staging runners. Issue credentials just in time for promotion/deployment and expire them upon job completion.

### Independent Approval

For production, the approver should not be the same principal that created the candidate or can modify artifact content. Separate approving people/roles from the promotion service account to establish separation of duties.

Automated approvals via a policy engine are acceptable when conditions are met, provided policy version, outcome, and rationale are logged.

## 9. Deployment Records and Rollback Capability

### Recording Exactly What Was Deployed

Every deployment record must link:

- Service and environment.
- Artifact package coordinates and digest.
- Platform/manifest digest if applicable.
- Source revision, build run, and provenance reference.
- SBOM, signature, and scan result references.
- Deployment configuration revision/digest.
- Secret reference/version or identity binding, without logging secret values.
- Approval/change record.
- Promotion event ID and deploy run ID.
- Timestamp, principal, and rollout status.

This record answers which artifact is running, which source produced it, which gates it passed, and which deployment configuration was applied.

### Rollback Using Known Digests

Rollbacks should select a previously verified digest still retained in the registry. Never rebuild from an old tag or old branch and assume the output matches the prior release.

- Retain digests of deployed releases.
- Preserve artifacts and signatures/provenance per retention policy.
- Check database/schema and config compatibility before rolling back.
- Record a new deployment event referencing the rollback digest.
- Maintain an audit trail linking the current release and the rollback target.

If an old artifact was revoked due to a vulnerability or compromise, never automatically roll back to it. Follow incident procedures to choose a safe version.

### Rolling Back Configuration Independently

Because configuration is decoupled from the artifact, you may need to roll back both the application digest and deployment configuration to compatible versions. Record both in the deployment record and check dependencies between them. Never mutate configuration directly outside GitOps or audited systems.

## 10. Example: Promoting the Same Image Digest from Candidate to Production

Suppose Service A builds a container image from a merged commit. The pipeline creates a candidate, scans it, and deploys through staging to production.

Workflow:

1. A trusted build job builds the image once and pushes to `candidate/service-a`.
2. The pipeline records the image index/manifest digest and verifies the digest post-upload.
3. The build job generates provenance, SBOM, and signature referencing that digest.
4. The scanner pulls the image by digest and stores scan results bound to the exact same digest.
5. The release gate checks source, builder, signature, SBOM, vulnerability policy, and approvals.
6. The promotion service copies the manifest and layers to the `staging` repository.
7. The promotion service reads back the digest in staging; if it differs from source digest, it halts.
8. The staging deploy job uses that exact digest and applies separate staging configuration.
9. Smoke/integration tests run against the deployment; results are linked to the digest.
10. Production approval references the exact same digest and reviewed deployment configuration revision.
11. The promotion service advances that exact digest to the `release` repository; verifies signature/referrers and digest.
12. The production deploy job pulls the image by digest—never via mutable tags.
13. The deployment record persists digest, provenance, SBOM, config revision, approval, and run ID.

Example image reference:

```yaml
image: registry.example/release/service-a@sha256:<APPROVED_DIGEST>
```

A tag like `v2.7.1` may be attached for search convenience, while the deployment manifest stays pinned to the digest. When staging and production reference that identical digest, there is proof that the exact same image content is deployed in both environments.

Flow model:

```mermaid
flowchart TD
    SRC["Accepted source revision"] --> BUILD["Build once"]
    BUILD --> CAND["Candidate artifact + digest"]
    CAND --> EVID["Provenance + SBOM + signature"]
    CAND --> SCAN["Scan exact digest"]
    EVID --> GATE{"Security gate"}
    SCAN --> GATE
    GATE -->|Pass| PROMOTE1["Promote same digest"]
    GATE -->|Fail| HOLD["Quarantine / fix and build new candidate"]
    PROMOTE1 --> STAGE["Staging deploy + staging config"]
    STAGE --> TEST["Smoke/integration tests"]
    TEST --> APPROVAL{"Production approval"}
    APPROVAL -->|Pass| PROMOTE2["Promote same digest"]
    APPROVAL -->|Fail| HOLD
    PROMOTE2 --> PROD["Production deploy + production config"]
    PROD --> RECORD["Deployment record"]
```

If the artifact must be fixed after staging tests, build a new candidate from updated source and repeat scanning/promotion. Never patch a package directly in the registry and reuse prior approvals.

## 11. Testing Identity-Preserving Promotion

Test in staging repositories and environments before applying to production.

| Test Scenario | Expected Outcome |
|---|---|
| Candidate promoted to staging | Destination digest equals source digest |
| Candidate promoted to production | Destination digest equals gate/approval digest |
| Destination registry alters manifest/media type | Promotion halts or requires verifiable conversion workflow |
| Tag moved after scan | Gate/deploy detects digest mismatch |
| Provenance subject digest mismatches artifact | Promotion rejected |
| Signature fails verification at destination repository | Promotion halts or transfers referrers per policy |
| SBOM references a different digest | Gate rejects |
| Staging and production use different configs | Allowed if configs are versioned and approved separately |
| Job attempts to rebuild in production | Policy rejects; only approved digests may deploy |
| Approval bound to old digest while candidate changed | Fresh approval required |
| Multi-platform index missing child manifest | Promotion fails or artifact flagged incomplete |
| Rollback selects previously stored digest | Deploys exact prior digest and records new deployment event |
| Artifact quarantined/revoked | Cannot promote or deploy |
| Deploy job attempts push/overwrite | Registry denies |

### Acceptance Criteria

- Artifacts are built once from pinned source revisions and dependencies.
- Digests are recorded after build and verified after upload.
- All environments reference the exact same artifact digest unless variants are explicitly declared.
- Mutable tags are never used as the sole deployment identifier.
- Provenance, signatures, SBOMs, and attestations reference the exact subject digest.
- Copy/promote preserves digests or halts on unapproved transformations.
- Environment configuration and secrets are managed separately from artifacts.
- Security gates and approvals bind to explicit digests.
- Build, promotion, and deployment use separate principals/credentials.
- Deployment records link digest, config revision, approval, and run ID.
- Rollbacks use stored, verified artifacts rather than rebuilding from old tags.
- Digest, signature, SBOM, config, and permission tests all pass.

## 12. Monitoring and Responding When Artifact Identity Changes

### Signals to Monitor

Alert when:

- The same version/tag yields different digests across two fetches.
- Staging and production artifacts hold different digests outside policy.
- Registry copying drops signatures/referrers or SBOMs.
- A candidate is modified after scanning or approval.
- A deploy job references a mutable tag instead of a digest.
- A new build executes during promotion/deployment stages.
- Approval does not bind to the deployed digest.
- An artifact is deleted or quarantined mid-promotion.
- A deployment record lacks source, provenance, or config revision.

### Response

When a digest change or improper promotion is detected:

1. Halt further promotion/deployment.
2. Record source digest, target digest, tag, repository, and timestamp.
3. Identify which step altered the artifact: build, copy, retag, manifest conversion, or deploy.
4. Quarantine the target artifact if integrity cannot be proven.
5. Revoke credentials of any principal that could have modified the package.
6. Identify environments and consumers that pulled the wrong digest.
7. Inspect related signatures, provenance, SBOMs, and scan records.
8. Re-promote a verified artifact from a trusted candidate/release store.
9. If content genuinely changed, establish a new artifact identity and rerun gates and approvals.
10. Update deployment records and notify owners of affected environments.

Never merely repoint a tag back to the old digest and consider the incident closed. Identify every consumer that pulled content while the tag was altered.

## 13. Promotion Review Checklist

- [ ] Built once from pinned source revision and dependencies.
- [ ] Candidate artifact has a recorded immutable digest.
- [ ] Provenance, SBOM, and signature bind to the exact digest.
- [ ] Candidate scanned prior to promotion.
- [ ] Promotion copy/replication preserves manifest and digest.
- [ ] Signatures/referrers/attestations verified at destination repository.
- [ ] Mutable tags act solely as aliases; deployments pin digests.
- [ ] Environment config, secrets, and deployment parameters managed separately.
- [ ] Each environment has its own approvals/gates while referencing the same artifact identity.
- [ ] Build publisher, promotion service, approver, and deployer have separated permissions.
- [ ] Production approval references explicit digest and config revision.
- [ ] Deployment records capture artifact digest, source, evidence, config, and principal.
- [ ] Rollbacks select stored, verified digests rather than rebuilding from old tags.
- [ ] Alerts configured when digests, signatures, provenance, or SBOMs mismatch.
- [ ] Multi-platform manifests, registry copies, and tag-movement scenarios tested.
- [ ] Procedures exist for quarantine and handling artifact identity changes.

Promoting with preserved package identity binds test and verification outcomes to the exact content deployed. When a pipeline builds once, identifies artifacts by digest, preserves provenance/signatures/SBOMs, separates environment configuration, and logs approvals per promotion event, staging and production share a single package identity with a clear audit history. Whenever content must change, the pipeline creates a new candidate and reruns gates rather than inheriting approvals from an old artifact.
