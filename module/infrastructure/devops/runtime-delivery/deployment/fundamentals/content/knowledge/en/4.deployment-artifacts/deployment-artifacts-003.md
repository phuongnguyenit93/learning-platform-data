# Building Once and Promoting the Same Package Across Environments

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, deployment is the process of delivering an application version along with its configuration and required components into a target environment, then verifying that the service operates properly. A fundamental principle for making this process reliable is **build once, then promote that exact artifact across environments**.

This principle means the pipeline creates a deterministic deployment package from a single source code revision; the package is tested and sequentially moved through development, testing, staging, and production environments. When moving between environments, the team changes configuration and access permissions to match the target environment, while keeping the artifact content unchanged. Consequently, the version running in production is the exact artifact verified in earlier stages, rather than a new package rebuilt at release time.

This lesson focuses on structuring the build and promotion workflow, identifying immutable artifacts, managing environment-specific configuration, capturing evidence of deployment package origin, and establishing checks required before promotion.

After this lesson, learners can:

- Distinguish between build, packaging, deployment, and promotion across environments.
- Explain why building once and reusing the same artifact across the release lifecycle is recommended.
- Identify artifacts by version and digest rather than relying solely on mutable tags.
- Manage environment-specific configuration and secrets without modifying the artifact.
- Design verification gates, approvals, and validation checks for promotion.
- Trace a production version back to the commit, pipeline, dependencies, and test results that produced it.

## 1. Distinguishing Build, Artifact, Deployment, and Promotion

These activities are related but answer different questions.

| Activity | Meaning | Output or evidence |
|---|---|---|
| Build | Transforms source code and build inputs into a distributable product | Binary, package, container image, or bundle |
| Packaging | Places the application and required components into a deployment format | Named, versioned, and identified artifact |
| Artifact testing | Inspects the exact package that will be released | Test results, scans, signatures, or attestations |
| Deployment | Installs or launches the artifact in an environment | Running workload, instances, or version |
| Promotion | Authorizes the same artifact to advance to the next environment or release stage | Promotion record, approval, and deployment event |

For example, a commit produces a container image for a payment service. The pipeline builds the image, tags it with version 3.8.0, and stores it in a registry. The image is tested in an integration environment, then deployed to staging. Once staging meets requirements, the team promotes that exact image to production.

Promotion does not require recompiling source code. It updates the release state of the artifact: from a candidate under evaluation to an authorized version allowed to run in the next environment. The deployment process must still supply configuration and resources tailored to the target environment.

## 2. Why Build Once?

If each environment rebuilds the application independently, the resulting packages can differ even when starting from the exact same commit. Differences can arise from newly downloaded dependencies, changed base images, compiler versions, build parameters, timestamps, environment variables, or packaging tools.

When staging runs package A while production runs package B, staging test results are no longer direct evidence for the package serving end users. If production encounters a bug, the team also struggles to determine whether the fault stems from source code changes or differences between the two builds.

Building once solves this problem by keeping the output fixed:

1. Select a specific source commit or revision.
2. Build the artifact in a controlled pipeline.
3. Test and security-scan that exact artifact.
4. Store the artifact in a version-managed repository.
5. Promote the same artifact through each environment.
6. Record the digest or identifier to verify the artifact deployed at each stage.

| Rebuilding in each environment | Building once, promoting the same artifact |
|---|---|
| May produce different content from the same commit | Uses the exact same verified artifact content |
| Staging results may not apply to production | Test results are bound to the exact promoted artifact |
| Difficult to separate source bugs from build drift | Easy to trace origin and compare deployments |
| May pull different dependencies or base images per build | Build inputs are controlled at a single point in time |
| Wastes build time and increases variables | Builds once; subsequent stages focus on verification and deployment |

This principle does not require every environment to share identical configuration. It requires the artifact containing the application to remain unchanged. Environment-dependent values such as endpoints, resource limits, database names, or secrets are supplied separately at runtime.

## 3. Immutable Artifacts and Exact Identification

An immutable artifact is a package created and stored with unchanging content. If the content needs to change, the pipeline creates a new artifact with a new identifier. Never overwrite old content under the same release identifier.

Artifacts can be identified using multiple pieces of information:

- **Name and version:** e.g., `checkout-api 3.8.0`, easy for humans to read.
- **Commit ID:** points to the source code revision used to build.
- **Build run ID:** identifies the pipeline execution that produced the artifact.
- **Digest or checksum:** content-based identifier of the artifact.
- **Signature:** allows verifying the artifact was signed by a trusted identity or process.
- **Build provenance:** describes source, tools, parameters, and build environment.
- **SBOM:** lists software components and dependencies inside the artifact.

Tags like `3.8.0` or `stable` are useful for reading and searching, but depending on the registry, a tag can be moved to point to different content. Therefore, when proving that two environments run the same image, compare digests.

Example:

~~~text
registry.example.com/checkout-api:3.8.0
registry.example.com/checkout-api@sha256:8a4d...c21f
~~~

The first line is a reference by tag. The second line is a reference by digest. In deployment manifests, tags can be used for version visibility while digests serve as the true content identifier. If the registry supports tag immutability policies, enable them for release tags.

For multi-architecture container images, a digest may represent a manifest list or image index containing multiple per-architecture images. Nodes can pull the sub-manifest matching their architecture. For traceability, store the index digest and the actual selected image details if investigations require that level of granularity.

## 4. Flow from Commit to Production

A typical pipeline can be divided into two parts: artifact creation and artifact promotion.

~~~mermaid
flowchart TD
    A["Accepted commit"] --> B["CI verifies source code"]
    B --> C["Build artifact once"]
    C --> D["Assign version and digest"]
    D --> E["Unit, integration, and security scans"]
    E --> F["Store artifact and provenance"]
    F --> G["Deploy to testing environment"]
    G --> H{"Checks pass?"}
    H -->|No| X["Stop, fix issue, and create new build"]
    H -->|Yes| I["Promote same digest to staging"]
    I --> J["Smoke tests and acceptance checks"]
    J --> K{"Approved for release?"}
    K -->|No| Y["Hold or reject promotion"]
    K -->|Yes| L["Promote same digest to production"]
    L --> M["Rollout and post-release verification"]
    M --> N["Write release record"]
~~~

The workflow can be organized into the following steps:

1. **Select source.** Pipeline checks out a specific commit, verifies repository state, and records the commit ID.
2. **Pre-build checks.** Run linting, unit tests, dependency checks, and required policies.
3. **Build once.** Use version-locked toolchains, dependencies, and base images. The pipeline creates the artifact from the exact selected commit.
4. **Identify and store.** Attach version, compute digest, store in the artifact registry, and generate provenance.
5. **Verify artifact.** Run integration tests, vulnerability scans, signature checks, and appropriate verifications on the newly created artifact itself.
6. **Deploy to first environment.** Use the stored digest and that environment's configuration.
7. **Promote to next environment.** If verification gates pass, update the promotion state and deploy the same digest to the next environment.
8. **Release to production.** Execute rollout using an appropriate strategy, monitoring health checks, metrics, logs, and business workflows.
9. **Save evidence.** Record artifact digest, config revision, environment, timestamp, approval, and verification results.

If a defect is found in the artifact, the team fixes the source code or build process and creates a new artifact. Do not patch the stored package directly or replace content under the same release digest/tag.

## 5. Separating Artifacts from Environment Configuration

The same artifact can run across multiple environments while needing different configuration values. For instance, `checkout-api 3.8.0` uses the integration database when running in integration, the staging database in staging, and the production database in production.

Configuration may include:

- Endpoints for databases, message brokers, and external services.
- Bucket, namespace, topic, or queue names.
- Timeouts, connection pools, retry limits, and cache settings.
- Replica counts, CPU, memory, and autoscaling policies.
- Feature flags and runtime options.
- References to secrets and certificates.
- Network policies, TLS settings, and access permissions.

These values must be supplied from environment-specific configurations or a configuration management system at deploy/runtime. Never bake production endpoints, passwords, or tokens into the artifact.

| Component | Identical across environments? | Management approach |
|---|---|---|
| Binary or container image | Yes | Use the exact same digest |
| Packaged dependencies | Yes | Fixed inside the artifact |
| Non-sensitive default config files | Usually yes | Packaged if containing safe defaults |
| Service endpoints | May vary | Configured per environment |
| Secrets and credentials | Varies per environment | Secret manager or workload identity |
| Replica counts and resource limits | May vary | Per-environment manifests or policies |
| Feature flags | May vary | Flag management system, versioned and audited |

Distinguish packaged configuration from runtime-supplied configuration. Default values can reside inside the artifact if they contain no secrets and are environment-agnostic. Values that vary by environment should be injected via environment variables, mounted config files, secret references, or a configuration API.

A configuration change can affect application behavior just like a source code change. Therefore, configuration should have its own versioning, reviews, checks, and release records. Building once does not mean configuration escapes control.

## 6. Managing Artifact Registries and Promotion Permissions

An artifact registry stores built packages so pipelines and deployment environments can retrieve them. A solid registry should support version identification, digests, access control, retention policies, and traceability.

Management principles:

- **Do not overwrite released artifacts.** Every new content requires a new digest and version.
- **Separate write and read permissions.** Build pipelines have publish rights; deployment environments only need pull rights for approved artifacts.
- **Restrict promotion permissions.** Not every person or pipeline should be allowed to promote to production.
- **Store metadata.** Attach commit, build ID, timestamp, toolchain, SBOM, and provenance.
- **Control retention.** Retain currently running artifacts and versions needed for rollback per policy.
- **Protect the supply chain.** Verify signatures and provenance prior to deployment.
- **Verify registry replication.** When copying artifacts across registries or regions, verify digests after copying.

Promotion can be performed by updating a release manifest or metadata pointing to the approved digest. Some platforms copy the artifact to a dedicated registry for the target environment; when doing so, content must be verified to retain the identical digest. Changing a registry hostname does not constitute rebuilding the artifact if the content is copied intact.

## 7. Verification Gates Before Each Promotion

Promotion must be evidence-based. Verification gates may differ per environment because validation goals differ.

| Verification gate | Example conditions | Evidence |
|---|---|---|
| Source and build | Commit accepted, build succeeded, dependencies locked | Commit ID, build run ID, provenance |
| Quality | Unit tests, integration tests, and contract tests pass | Test report |
| Security | No vulnerabilities above threshold, valid artifact signature | Scan report, signature verification |
| Artifact identity | Deployed digest matches tested digest | Registry metadata and deployment record |
| Environment | Infrastructure, permissions, and configuration valid | Config revision, pre-deployment check |
| Business acceptance | Critical flows work in verification environment | Smoke tests, acceptance tests |
| Approval | Authorized person approves production release | Approval record |
| Post-rollout health | Error rate, latency, and business metrics within thresholds | Dashboards, alerts, and release verification |

Not every change requires the exact same approval workflow. However, production gates must clearly define the responsible person or role, passing criteria, rejection criteria, and retained evidence.

A verification gate should not rely solely on a previous pipeline turning green. It must verify the artifact identity in the current environment. If a manifest inadvertently points to a new tag or different digest, earlier test results no longer apply to the artifact being deployed.

## 8. Example Pipeline: Build Once and Promote the Same Image

The YAML snippet below illustrates a conceptual pipeline. Actual syntax depends on the CI/CD platform, but the key point is that the build step creates the image once; deploy steps receive the same digest variable.

~~~yaml
stages:
  - verify
  - build
  - test_artifact
  - deploy_integration
  - promote_staging
  - promote_production

variables:
  IMAGE_NAME: registry.example.com/checkout-api

verify_source:
  stage: verify
  script:
    - run-lint
    - run-unit-tests

build_image:
  stage: build
  script:
    - build-image --tag "$IMAGE_NAME:$COMMIT_SHA"
    - push-image "$IMAGE_NAME:$COMMIT_SHA"
    - resolve-digest "$IMAGE_NAME:$COMMIT_SHA" > image-digest.txt
  artifacts:
    paths:
      - image-digest.txt

test_artifact:
  stage: test_artifact
  needs:
    - build_image
  script:
    - verify-image-digest
    - run-integration-tests-on-image
    - scan-image

deploy_integration:
  stage: deploy_integration
  needs:
    - build_image
    - test_artifact
  script:
    - deploy --environment integration --image "$IMAGE_NAME@$IMAGE_DIGEST"

promote_staging:
  stage: promote_staging
  needs:
    - deploy_integration
  when: manual
  script:
    - verify-promotion-evidence
    - deploy --environment staging --image "$IMAGE_NAME@$IMAGE_DIGEST"

promote_production:
  stage: promote_production
  needs:
    - promote_staging
  when: manual
  script:
    - verify-approval-and-health
    - deploy --environment production --image "$IMAGE_NAME@$IMAGE_DIGEST"
~~~

This is pseudocode illustrating the flow, not a configuration runnable directly on a specific CI provider. In real pipelines, securely pass the digest between jobs, verify the digest resolved properly, confirm the artifact exists in the registry, and avoid re-pulling images via mutable tags.

Note that all three deploy commands use the exact same `IMAGE_DIGEST`. If staging and production receive different digests, the pipeline has violated the same-artifact promotion goal and must stop for investigation.

## 9. Release Manifests for Promotion Traceability

A release manifest records the relationship between source, artifact, configuration, and environments. Example:

~~~yaml
release:
  service: checkout-api
  version: "3.8.0"
  source:
    repository: example/checkout-api
    commit: "a91f2c7..."
  build:
    pipeline: checkout-api-ci
    run_id: "build-2841"
    toolchain: "builder-7.2"
  artifact:
    image: registry.example.com/checkout-api
    digest: "sha256:8a4d...c21f"
  verification:
    unit_tests: passed
    integration_tests: passed
    vulnerability_scan: passed
    signature: verified
  promotions:
    integration:
      status: deployed
      config_revision: "integration-42"
    staging:
      status: approved
      config_revision: "staging-68"
    production:
      status: pending
      config_revision: "production-91"
~~~

The manifest contains only metadata and configuration references. Never put passwords, private keys, or tokens into this file.

A release record can be appended upon each promotion rather than overwriting history. For example, when staging is approved, the system adds a promotion event with approver, timestamp, digest, and config revision. When production is deployed, a new event records the rollout strategy, traffic shift, and verification outcome.

Consequently, during an incident, the team can answer:

- Which digest is production running?
- Which commit and pipeline produced that digest?
- Which tests and scans did the artifact pass?
- Has staging verified that exact digest?
- Which configuration was applied in production?
- Who or which process approved the promotion?
- Which previous digest and compatible configuration can we roll back to?

## 10. Controlling Data Changes When Promoting the Same Artifact

Building once keeps application code unchanged, but does not automatically solve database schema and data compatibility. Migrations are typically managed as part of the release, with explicit versions and execution order.

Suppose version 3.8.0 needs to add a `discount_code` column to the `orders` table. If the migration only adds the column while retaining existing columns, the previous application version can continue operating. The team can deploy the compatible migration, promote the new artifact through staging, verify, and then deploy to production. Once the new version is stable and no older application relies on the previous structure, a later release can drop the old column if needed.

Several principles:

- Design migrations to remain compatible between old and new versions during the transition period.
- Do not run destructive migrations during the build step; migrations must be executed under control in the target environment.
- Record migration versions and execution results in the release record.
- Verify backups and restore capabilities prior to high-risk changes.
- Distinguish artifact rollback from data rollback. Reverting an old image does not automatically undo modified data.
- When safe rollback is impossible, prepare a roll-forward or forward-fix plan.

The same artifact can be promoted across environments, but migrations must be applied per environment against its own state and data. Pipelines must ensure proper ordering and avoid re-running non-idempotent operations.

## 11. Verifying That Environments Actually Use the Same Artifact

Do not rely solely on version names to conclude artifacts are identical. Check the digest at each deployment point.

A verification procedure may follow these steps:

1. Obtain the digest produced by the build job and save it in the release record.
2. Verify the digest exists in the registry before deploying.
3. Deploy using a digest reference instead of a mutable tag.
4. After deployment, read back the image reference or metadata of the running workload.
5. Compare the actual digest with the digest in the release record.
6. Repeat the check in staging and production.
7. Record the result with timestamp, environment, and deployment ID.

On container platforms, inspect both the image declared in the workload and the actual container image ID. Depending on the runtime and platform, the image ID may display the manifest digest or a corresponding internal digest; understand the platform's format before comparing.

For packages or binaries, SHA-256 checksums or equivalent signing/verification mechanisms can be used. If an artifact is unpacked, edited, or repackaged after testing, it becomes a different artifact and must be re-verified.

## 12. Handling Promotion Failures

Promotion can fail for many reasons: insufficient environment resources, misconfiguration, inaccessible secrets, migration errors, failing health checks, or proxies failing to pick up traffic rules.

The handling procedure should include:

1. **Halt further promotion.** Prevent the pipeline from advancing the artifact to higher-impact environments.
2. **Identify artifact and environment.** Record digest, deployment ID, config revision, and failing stage.
3. **Classify the error.** Determine whether the issue belongs to the artifact, configuration, permissions, infrastructure, migration, or traffic routing.
4. **Preserve evidence.** Retain logs, events, scan reports, and deployment states for investigation.
5. **Choose action.** Fix configuration if the artifact remains valid; create a new artifact if the bug lies in the application; roll back or roll forward if the release has already affected production.
6. **Re-verify.** Check digest, health checks, business workflows, and data after remediation.
7. **Record outcomes.** Document confirmed root cause, impact scope, and preventive actions.

If an error surfaces in staging, the artifact must not be promoted to production. If an error occurs after a partial production rollout, halt traffic expansion, evaluate compatibility, and recover according to plan. Never modify released artifact contents in place to continue promotion.

## 13. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rebuilding image in production | Artifact differs from tested package | Promote the same digest from the registry |
| Relying only on mutable tags | Tags can point to new content | Deploy and verify using digests |
| Modifying artifact after scanning | Scan results no longer represent final package | Build a new artifact and re-run checks |
| Hardcoding production endpoints in image | Difficult to reuse across environments and leaks info | Externalize configuration |
| Packaging secrets into artifact | Hard to rotate secrets and risks exposure | Use a secret manager or workload identity |
| Not storing build provenance | Hard to determine how artifact was built | Save commit, build ID, toolchain, and dependencies |
| Checking only pipeline pass status | Might deploy wrong digest despite prior job succeeding | Verify digest in the target environment |
| Copying artifacts across registries without checking | Content might not replicate as expected | Verify digests after replication |
| Deleting old artifacts too soon | Unable to roll back or investigate running versions | Apply appropriate retention policies |
| Promoting without approval or audit | Difficult to trace accountability and release history | Record approvals and promotion events |

## 14. Checklist for Build Once, Promote Many

### Before building

- [ ] Source commit is identified and traceable.
- [ ] Dependencies, compiler, runtime, and base image versions are properly locked.
- [ ] Build pipeline permissions and execution environment are controlled.
- [ ] No secrets or production-specific configurations exist in source code or artifacts.

### After building

- [ ] Artifact is built once with a clear version.
- [ ] Digest or checksum is calculated and recorded.
- [ ] Unit tests, integration tests, and scans run against the artifact to be released.
- [ ] Provenance, SBOM, and signatures are stored if required by process.
- [ ] Artifact is stored in a registry with overwrite-protection policies.

### Before each promotion

- [ ] Digest is retrieved from the approved release record.
- [ ] Artifact exists and is retrievable from the target environment.
- [ ] Environment configuration is reviewed and versioned with a revision.
- [ ] Secrets are securely referenced and access permissions are verified.
- [ ] Migrations and data compatibility have been assessed.
- [ ] Test, scan, approval, and health check gates meet requirements.

### After deploying

- [ ] Actual running workload uses the exact expected digest.
- [ ] Actual configuration matches the approved revision.
- [ ] Health checks and smoke tests pass.
- [ ] Error rate, latency, and business metrics are within thresholds.
- [ ] Release record logs environment, digest, timestamp, approval, and verification results.
- [ ] Previous artifact and recovery plan are readily available.

## 15. Conclusion

Building once and promoting the same artifact directly ties test results to the package delivered to production. To apply this principle, teams must produce immutable artifacts, identify them by digest, store provenance, manage environment-specific configuration and secrets separately, and enforce verification and approval gates at each promotion stage.

A release can be considered traceable when the team can identify which artifact is running, which commit and pipeline produced it, what checks it passed, which configuration it was deployed with, and who authorized its promotion. When the exact same artifact travels across all environments and every accompanying change has evidence, the deployment process becomes more consistent, easier to investigate, and safer.
