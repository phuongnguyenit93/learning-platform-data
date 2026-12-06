# Rolling Back Using Known-Good Artifacts Instead of Rebuilding from Scratch

When a release causes production errors, the operations team needs to restore service quickly and verifiably. An intuitive approach is to check out the old commit and rerun the build pipeline. However, rebuilding from the same source does not guarantee producing the exact artifact that previously ran well. Dependency versions, base images, compilers, build tools, package registries, or configuration variables may have changed. The newly built output may differ from the binary that was tested and released earlier.

Rolling back is far more reliable when redeploying the exact known-good artifact: a container image by digest, a package by immutable version, or a binary stored and verified from the previous build. The pipeline must record the link between source commit, artifact, tests, deployment configuration, and environment. When an incident occurs, the team selects an approved release, verifies the artifact identifier, and redeploys that product without rebuilding from source.

This lesson belongs to the module on practicing GitLab CI/CD pipeline design with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. In the Releases and Rollbacks chapter, learners design a build-once workflow, store immutable outputs, select a known-good version, roll back in a controlled way, and handle data or configuration changes that cannot be trivially reversed.

## Learning Objectives

After this lesson, learners will be able to:

- Explain why rebuilding old source code is not equivalent to redeploying a tested artifact.
- Distinguish source revision, artifact version, image tag, and image digest.
- Design a workflow that builds once and promotes the same artifact across environments.
- Store a release manifest to trace source, artifact, digest, and test results.
- Select a known-good release and redeploy it via a rollback job.
- Control permissions, approvals, and serialization of production rollback operations.
- Assess compatibility of databases, schemas, configurations, and external state.
- Verify the service after rollback and record incident history.

## Why Should You Not Rebuild During a Rollback?

Suppose version 2.8.4 ran well in production. Version 2.8.5 is then released and causes errors. The team finds the commit for 2.8.4 and reruns the build pipeline. Even with identical source code, the output may differ because:

- Dependencies are declared with version ranges, or lockfiles are not enforced properly.
- Base images are referenced with mutable tags such as `latest`.
- A package registry modified or removed an older dependency version.
- Compilers, runtimes, plugins, or build tools were updated.
- Build scripts fetch data from the network or embed timestamps, random seeds, and environment state.
- Build arguments, feature flags, or packaging configuration differ from the original release.
- The runner or operating system changed.

Therefore, a source commit only identifies the input source code. It is not proof that a rebuilt binary or image will be identical to the artifact that previously ran well.

The appropriate release philosophy is:

1. Build the artifact once from a specific source revision.
2. Test that exact artifact.
3. Store the artifact in a registry or package repository with immutable versions.
4. Record the digest, checksum, and metadata of the build.
5. Promote that same artifact across staging and production.
6. When a rollback is needed, redeploy the stored and approved artifact.

Rebuilding may be necessary to produce a new patch, but that is a new release. When rapid recovery is needed, prioritize restoring the exact previously tested product.

## Distinguishing Source, Tag, and Digest

The following identifiers serve different roles:

| Identifier | Description | Sufficient to Pinpoint Exact Product? |
|---|---|---|
| Commit SHA | Identifies a revision in Git | Not enough; the same source can produce different artifacts |
| Release version | Release label managed by the team, e.g. 2.8.4 | Sufficient only if the version maps immutably to the artifact |
| Image tag | Label in a container registry, e.g. app:2.8.4 | Not necessarily; tags can be overwritten |
| Image digest | Content hash of the image manifest, e.g. sha256:... | Yes; identifies the exact stored image content |
| Package checksum | Hash of a package or binary | Verifies the downloaded file matches the published file |

Tags are easy to read and convenient for humans, but they are not always immutable. If someone pushes a new image to tag 2.8.4, redeploying by that tag can pull different content. For containers, recording the digest and deploying by digest identifies the exact image:

~~~text
registry.example.com/team/app@sha256:0123456789abcdef...
~~~

For packages or binaries, store the version alongside a checksum and verify the checksum after downloading. Do not rely solely on filename or tag name.

## Storing Artifacts and the Release Manifest

Artifacts must be stored in a location with a retention period matching the product's support lifecycle. Depending on output type, you can use:

- GitLab Container Registry for container images.
- GitLab Package Registry for ecosystem-specific or generic packages.
- Dedicated artifact repositories or object storage for binaries, bundles, and manifests.
- Job artifacts for intermediate outputs or pipeline evidence, with explicit expiration policies.

Do not treat short-lived job artifacts as the sole storage for releases that may require rollback months later. Check retention policies, delete permissions, registry cleanup rules, and recovery options if the registry experiences an outage.

### Release Manifest

Each release should produce a manifest recording what was built and tested. Example:

~~~yaml
release:
  version: "2.8.4"
  source:
    project: "acme/product"
    commit: "a1b2c3d4e5f6"
  artifact:
    type: "container"
    image: "registry.example.com/acme/product@sha256:0123456789abcdef..."
  build:
    pipeline_id: "18452"
    job_id: "99127"
    builder_version: "buildkit-vX"
  verification:
    unit_tests: "passed"
    integration_tests: "passed"
    image_scan: "passed"
  deployed:
    environment: "production"
    deployment_id: "deploy-2.8.4"
~~~

This is an illustrative structure; real manifests must use values collected by the pipeline rather than manually guessed entries. Do not include tokens, passwords, or private keys in the manifest. Store the manifest with the release in a repository with appropriate access controls and retention.

The manifest helps answer:

- Which project and commit was the artifact built from?
- Which pipeline and job created the artifact?
- What digest or checksum does the artifact have?
- Which tests and security checks passed?
- Which environments has the artifact been deployed to?
- Which release is the most recent known-good version?

### Ensuring Artifacts Cannot Be Replaced

To be able to roll back to the exact product:

- Use unique tags per commit or release version; configure the registry to restrict overwrites if supported by the platform.
- Record the image digest immediately after pushing and store it in the manifest.
- Never use `latest` as a release or rollback identifier.
- Restrict push and delete permissions on the registry; deploy jobs should need only pull permissions where possible.
- Protect package versions and manifests from modification outside the release process.
- Enable retention or immutability policies aligned with audit requirements.
- Verify signatures or provenance if used by the workflow.

If an artifact has been deleted or is no longer accessible, it cannot be accurately restored from only a tag or commit. Maintain backups or long enough retention policies for all supported releases.

## Build Once, Promote the Same Artifact

Pipelines should separate building from deploying. The build job creates the image or package, pushes it to the registry, and records the digest. Staging and production deploy jobs retrieve that exact digest. Thus, the product that ran through staging tests is the exact product promoted to production.

Condensed example:

~~~yaml
stages:
  - build
  - test
  - deploy

build_image:
  stage: build
  script:
    - ./ci/build-and-push-image.sh "$CI_COMMIT_SHA"
    - ./ci/write-release-manifest.sh "$CI_COMMIT_SHA"
  artifacts:
    paths:
      - release-manifest.yml
    expire_in: 30 days

test_image:
  stage: test
  needs:
    - job: build_image
      artifacts: true
  script:
    - ./ci/test-image-from-manifest.sh release-manifest.yml

deploy_staging:
  stage: deploy
  needs:
    - job: build_image
      artifacts: true
    - job: test_image
  environment:
    name: staging
  script:
    - ./ci/deploy-from-manifest.sh release-manifest.yml
~~~

The scripts in the example are project-specific scripts that must be implemented and tested. What matters is that the build creates the manifest once; test and deploy read the same manifest to obtain the image digest. The deploy job never runs a rebuild.

Job artifacts in this example only pass the manifest between jobs within the pipeline. The actual image lives in the registry. If the manifest must be used for rollbacks beyond 30 days, store it in a release catalog or package registry with longer retention.

## Identifying a Known-Good Release

A known-good release is one that has been approved and has sufficient evidence to be redeployed. The version immediately preceding the current one is not automatically safe.

Selection criteria:

- The artifact still exists in the registry or package repository.
- The digest or checksum matches the stored manifest.
- The release passed all required tests.
- The release previously ran stably in an appropriate environment or was confirmed by the release process.
- Current database schemas and configurations remain compatible with that version.
- No critical security vulnerability or other restriction prohibits deploying the old release.
- The commit, artifact, configuration, and accompanying migrations can be accurately identified.

A catalog of recent releases can be maintained:

| Version | Artifact Digest | Status | Notes |
|---|---|---|---|
| 2.8.2 | sha256:aaa... | Known-good | Ran stably in production |
| 2.8.3 | sha256:bbb... | Known-good | Ran stably in production |
| 2.8.4 | sha256:ccc... | Current | Currently running |
| 2.8.5 | sha256:ddd... | Rejected | Startup failure after deploy |

When 2.8.5 fails, the team can choose 2.8.4 if current data state remains compatible. If 2.8.4 has a known issue or the schema changed incompatibly, select another verified version or roll forward with a patch.

## Designing a Rollback Job in GitLab CI/CD

Rollback should be a dedicated, clearly named job attached to the production environment and sharing the same serialization mechanism as normal deploy jobs. This job receives an approved release ID, retrieves the manifest from the release catalog, verifies the artifact, and redeploys it.

Example:

~~~yaml
stages:
  - deploy

rollback_production:
  stage: deploy
  image: alpine:3.20
  environment:
    name: production
    deployment_tier: production
  resource_group: production
  when: manual
  allow_failure: false
  script:
    - test -n "$ROLLBACK_RELEASE_ID"
    - ./ci/fetch-release-manifest.sh "$ROLLBACK_RELEASE_ID" > rollback-manifest.yml
    - ./ci/verify-release-manifest.sh rollback-manifest.yml
    - ./ci/verify-artifact-digest.sh rollback-manifest.yml
    - ./ci/deploy-from-manifest.sh rollback-manifest.yml
    - ./ci/verify-production-health.sh
~~~

This is an implementation skeleton; the scripts must fetch from the catalog and verify manifests according to organizational procedures. The `ROLLBACK_RELEASE_ID` variable should only select a release already present in the trusted catalog. Never accept an arbitrary image reference from a user and deploy it directly.

Key points to note:

- `when: manual` creates a manual gate so an authorized person initiates the rollback.
- `allow_failure: false` makes the manual job blocking in this job's context; the team should explicitly decide whether the pipeline must wait for the rollback.
- `environment:name: production` binds the action to the production environment so environment protection policies apply.
- `resource_group: production` serializes the rollback with other jobs using that same resource group in the project.
- The script fetches the manifest and verifies the digest before deploying.
- A health check runs after deployment to confirm the service has recovered.

Protected environments and deployment approvals must be configured in the project. A bare `when: manual` job does not itself restrict who can click the button. Restrict who can run rollbacks, who can approve them, and which refs can create the job.

### Safely Selecting a Release ID

The release ID can be chosen via a pipeline variable or a managed release list. If allowing variable input:

- Validate the ID against an allowed format.
- Look up the ID in a trusted release catalog.
- Reject releases that do not exist, were revoked, or were not approved.
- Verify the project, environment, and artifact digest in the manifest.
- Never pass user-supplied strings directly as shell commands or image names.

If stricter control is required, generate rollback jobs per catalog-approved release or use a release controller system to select versions.

## Rolling Back Container Images

For containers, the reliable approach is deploying images by digest rather than solely by tag. The release manifest stores the image digest:

~~~yaml
artifact:
  image: "registry.example.com/acme/product@sha256:0123456789abcdef..."
~~~

The deploy script reads the manifest and updates the workload with this image reference. When rolling back, the script reads the manifest of the known-good release and reapplies the corresponding digest. There is no need to check out old source code or build a new image.

If the deployment platform uses Kubernetes, the action can update the Deployment's image or revert to a previous revision. Whether using `rollout undo` or updating the image directly, confirm the old image still exists and has the right digest. Kubernetes `rollout undo` only restores saved workload configuration; it does not automatically reverse database migrations or external side effects.

After updating, monitor rollout status, readiness/liveness probes, error rates, latency, and logs. If the old image is incompatible with current data or configuration, rolling back the application may worsen the situation.

## Rolling Back Packages and Binaries

For packages or binaries, keep immutable versions in a package registry. Each release should include:

- Package version.
- Checksum or signature.
- Source commit and build pipeline/job.
- Metadata about runtime or target platform.
- Test results.
- Deployment manifest.

The rollback job downloads the exact version from the package registry, verifies the checksum/signature, and reinstalls it. Do not download a file with the same name from a shared build directory without verifying origin.

Example flow:

~~~sh
./ci/download-package.sh "$ROLLBACK_RELEASE_ID" ./rollback/app.tar.gz
sha256sum --check ./rollback/app.tar.gz.sha256
./ci/install-package.sh ./rollback/app.tar.gz
./ci/verify-service.sh
~~~

These commands are illustrative; ensure the checksum comes from a trusted manifest or that signatures are verified with a trusted public key. If both the checksum and package are downloaded from the same compromised source, a checksum alone does not prove origin.

## Database Migrations and State That Cannot Simply Roll Back

Rolling back an application does not mean rolling back the entire system. Database migrations, queued messages, uploaded files, user data, and calls to external systems may have altered state irreversibly.

For instance, a new version adds a database column and writes data into it. The old version may not understand the new structure or may ignore the newly written data. If a migration dropped a column or changed data formats, redeploying the old binary can cause errors.

### Expand-Contract Migrations

One way to reduce risk is implementing schema changes in multiple compatible steps:

1. **Expand:** add new columns or tables while the old application version continues to work.
2. **Dual compatibility:** release a new application capable of reading/writing compatibly during the transition.
3. **Backfill:** copy old data to the new structure using an observable, safely resumable job.
4. **Switch:** switch the application to use the new structure after verifying the data.
5. **Contract:** remove old structures only after no application version needs them and the rollback window has ended.

During the window when rollback may be needed, keep the schema compatible with both the current and previous versions. Avoid running destructive migrations alongside the initial deployment without a data recovery plan.

### When Is Roll-Forward Needed?

Rollback may be unsafe if:

- A database migration deleted or transformed data irreversibly.
- New data was written in a format understood only by the new version.
- An external system received side effects that cannot be cancelled.
- The old version contains a critical security vulnerability.
- The old artifact is no longer compatible with APIs or dependent services.

In such cases, the team may choose roll-forward: deploying a new fix built on top of the current version while preserving existing data and schema. Choosing between rollback and roll-forward must be based on compatibility and data impact, not merely on whether an old artifact exists.

## Rolling Back Configuration and Feature Flags

An incident may stem from configuration or a feature flag rather than the binary itself. If supported by the system, disabling the faulty feature flag or restoring configuration to a known-good version can be done before rolling back the entire application.

Manage configuration as a versioned product:

- Store configuration by release or commit.
- Record who changed what, when, and in which environment.
- Validate schemas and values before applying.
- Never store plaintext secrets in manifests.
- Maintain the ability to restore a previous configuration version.
- Verify whether the old configuration remains compatible with the current binary.

Feature flags limit blast radius when a new feature misbehaves. However, turning off a flag does not replace fixing already-mutated data or recovering a broken service.

## Post-Rollback Verification

A rollback is considered complete only when the service is verified. Do not stop at a green job status.

Checks should include:

- Workloads are running the selected image digest or package version.
- The deployment rollout finished and all required instances are healthy.
- Health endpoints and smoke tests pass.
- Error rate, latency, and success rate return to acceptable thresholds.
- Queues are not backing up abnormally; consumers are processing messages.
- Database and migration state are compatible with the running application.
- External integrations operate normally.
- Logs no longer repeat the error that triggered the rollback.

Monitor long enough to catch delayed failures. If health checks fail, halt further automatic deploys, preserve logs, and determine the next remediation step rather than looping rollbacks repeatedly.

## Concurrency Control and Deployment History

Rollbacks and new deploys must not overwrite each other. Use the same resource group for all jobs modifying production:

~~~yaml
deploy_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  script:
    - ./ci/deploy-current-release.sh

rollback_production:
  stage: deploy
  resource_group: production
  environment:
    name: production
  when: manual
  script:
    - ./ci/rollback-known-good.sh
~~~

A resource group serializes jobs sharing that group within the project. It does not lock deployments triggered from other projects or external tools. If multiple pipelines/projects manage the same environment, use a shared locking mechanism or release controller.

Maintain history including:

- Releases running before and after the operation.
- Deployed artifact digest/version.
- Who requested and approved the rollback.
- Pipeline/job URL and execution timestamp.
- Reason, incident ID, and health check results.
- Relevant database/configuration changes.

This information supports auditing and helps decide whether to retry a new release.

## Example Release and Rollback Workflow

Suppose release 2.8.5 is deployed, but error rates spike. The release catalog still holds manifests for 2.8.4 and 2.8.3.

Handling procedure:

1. Halt or limit the 2.8.5 rollout to stop adding faulty instances.
2. Determine incident scope and check whether the error comes from code, config, database, or dependencies.
3. Inspect the 2.8.4 manifest, known-good status, image digest, and compatibility with the current database.
4. Create a rollback request linked to the incident ID and select release 2.8.4.
5. An authorized production operator approves the rollback job.
6. The pipeline fetches the stored manifest, verifies the digest, and deploys image 2.8.4.
7. Run smoke tests, health checks, and monitor metrics.
8. Record the outcome, recovery time, and root cause of the incident.
9. After service stabilizes, build a new fix and release it through the normal build/test pipeline.

Do not rebuild 2.8.4 during incident response. If the 2.8.4 manifest or artifact is no longer trustworthy, do not use it merely because its version number is lower; select another verified release or roll forward.

## Common Errors and Fixes

### Rolling Back Using the `latest` Tag

The `latest` tag may already point to a newer image. Store the digest in the release manifest and deploy by immutable digest.

### Checking Out an Old Commit and Rebuilding

Rebuilding can change dependencies, base images, or toolchains. Retrieve the stored artifact of a known-good release and verify its checksum/digest.

### Artifact Expired or Deleted

Job artifacts can expire according to `expire_in` or be cleaned up by instance policies. Store release artifacts and manifests in registries/package repositories with long-term retention; verify restore capability.

### Manifest Does Not Match Artifact

Verify the digest or checksum after downloading. Ensure the manifest was generated and stored by a trusted pipeline and cannot be altered alongside the artifact.

### Old Version Incompatible with Database

Inspect migrations and data written after deployment. Use expand-contract, controlled backup/restore, or choose roll-forward if rollback could cause data loss.

### Rollback Job Runs Concurrently with Deploy

Use the same resource group for all jobs modifying the environment. If multiple projects deploy to one target, add shared coordination locks.

### Rollback Job Runs Without Sufficient Permissions

Check protected environments, user permissions, protected refs, artifact pull permissions, and target system update permissions. Do not solve this by granting broad admin tokens to all runners.

### Job Is Green but Service Still Fails

The job may only confirm the deploy command succeeded. Add health checks, smoke tests, and post-rollout metric monitoring; verify database and external integrations.

## Rollback Design Process

When building rollback capability for an application, follow this order:

1. Identify the artifact type released and its long-term storage location.
2. Choose immutable identifiers: image digest or package version with checksum/signature.
3. Generate a release manifest linking source commit, pipeline, artifact, tests, and deployment.
4. Design a pipeline that builds once, tests the artifact, and promotes that same artifact across environments.
5. Maintain a catalog of known-good releases and retention policies.
6. Create a rollback job with appropriate permissions, approvals, environment, and resource group.
7. Verify release ID, manifest, and artifact before deploying.
8. Evaluate database migrations, configuration, feature flags, and side effects.
9. Run health checks, smoke tests, and monitor metrics after rollback.
10. Record the incident, approver, deployed digest, and recovery outcome.
11. Practice rollbacks periodically to confirm artifacts still exist and the workflow completes within required recovery times.

## Key Takeaways

- Rebuilding old source code does not guarantee producing the same tested artifact.
- Build once, store immutable artifacts, and promote the same product across environments.
- Commit SHAs and release tags do not replace image digests or package checksums.
- A release manifest links source, pipeline, artifact, tests, and deployed environments.
- Rollback retrieves the artifact from a known-good release, verifies its identifier, and redeploys it; do not rebuild during recovery.
- Protected environments, approvals, and resource groups control who can roll back and prevent concurrent deploy actions within the same project.
- Application rollback does not automatically reverse database migrations, data, queues, or external side effects.
- Use expand-contract to maintain compatibility during the rollback window; choose roll-forward if data cannot safely revert.
- Check health, metrics, and integrations after rollback; a green deploy job alone does not prove service recovery.

## Self-Check Questions

1. Why can rebuilding the same commit produce an artifact different from the previous release?
2. How do image tags and image digests differ when selecting an artifact to roll back to?
3. What information should a release manifest contain to identify a known-good release?
4. Why should a rollback job use the same resource group as the production deploy job?
5. A database migration dropped a column required by the old version. Why can rolling back the binary make the system fail worse?
6. When should roll-forward be chosen instead of rollback?
