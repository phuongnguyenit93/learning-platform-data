# Separating Product Creation, Deployment, and Release Publication

## Objectives

After this lesson, you will be able to organize a pipeline around three distinct responsibilities: building and testing a product, deploying the product across environments, and publishing release information. You will know how to preserve the tested artifact, store it in a retrievable location, verify its checksum before deploying, and create a Release record tied to the exact tag, commit, and package.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. Separating these steps helps the team know exactly which product was created, which product is running in each environment, and which release has been published.

## Three Responsibilities in the Release Process

**Product creation (build/package)** turns source code into a deployable artifact, such as a JAR, binary, or container image. This step runs builds and tests, generates metadata and checksums, and then stores the product in artifact storage or a registry.

**Deployment (deploy)** retrieves the already-built artifact, verifies it, and installs it into staging or production. The deploy job does not recompile source code. Environment configuration and secrets are provided separately at deployment time.

**Release publication (publish release)** creates searchable release information, such as a tag, version name, release notes, and links to the package or image. A Release record describes the published product; it does not replace the build or deploy steps.

```mermaid
flowchart LR
    A[Source commit / protected tag] --> B[Build + test]
    B --> C[Immutable artifact + checksum]
    C --> D[Package Registry]
    D --> E[Deploy staging]
    E --> F[Approval / deploy production]
    F --> G[Publish Release record]
    G --> H[Release notes + package links]
```

The exact order depends on organizational policy. The example below publishes the Release record after a successful production deploy. Another team may publish release metadata before deploying to mark that the release has been approved, but should clearly state the deployment status to avoid the misunderstanding that the release is already running in production.

## Choosing an Immutable Identifier for the Product

A product needs an identifier precise enough for downstream jobs to download the exact same content. You can use the full commit SHA as the package version, and then associate a release tag such as `v2.4.1` with that commit.

You should not use only a branch name like `main` or a movable tag as the sole identifier for an artifact. Branches change with new commits; tags also need to be protected so they cannot be deleted or re-pointed to different content.

Information that should be stored alongside the product:

- The full commit SHA that created the artifact.
- The release tag or intended version.
- The name and version of the runtime/toolchain used to build it.
- The SHA-256 checksum or digest of the artifact.
- The pipeline ID and job ID that created the product.
- The dependency manifest or metadata needed for traceability.

For container images, store and deploy by `sha256:...` digest to ensure all environments use the exact same image content. Tags like `latest` are convenient for humans to read, but can point to a different image on a subsequent push.

## Build and Test Once

This example uses Maven to build a Java application. The pipeline accepts only protected version tags matching the `vMAJOR.MINOR.PATCH` format:

```yaml
workflow:
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
    - when: never

stages:
  - verify
  - package
  - deploy_staging
  - deploy_production
  - release

build_and_test:
  stage: verify
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode clean verify
    - test -f target/orders-api.jar
    - cd target
    - sha256sum orders-api.jar > orders-api.jar.sha256
  artifacts:
    paths:
      - target/orders-api.jar
      - target/orders-api.jar.sha256
    reports:
      junit: target/surefire-reports/TEST-*.xml
    expire_in: 7 days
```

The example assumes Maven has `finalName` configured to produce `target/orders-api.jar`. If your project produces a different name or path, update `test -f` and `artifacts:paths` accordingly. `mvn clean verify` runs the test lifecycle declared in `pom.xml`; only tests configured in that lifecycle are executed.

Artifact `paths` are uploaded when the job succeeds. JUnit reports are handled via `artifacts:reports:junit` and can be uploaded when tests fail if the job reaches the upload step. Deploy jobs in later stages receive artifacts only when the build job succeeds, so a build that fails tests will not advance into the release flow.

Release tags should be created from reviewed commits and protected using protected tags. The `workflow` rules above restrict the example pipeline to SemVer tags; if a project also needs MR pipelines and branch pipelines, add those rules according to its own policy rather than using this release-only configuration for all of CI.

## Storing the Product in the Package Registry

Job-attached artifacts can expire according to `expire_in`. For promotion workflows that span longer durations or run across multiple pipelines, publish the product to a Package Registry or Container Registry. The example below uses the Generic Package Registry and the commit SHA as the package version:

```yaml
publish_package:
  stage: package
  image: alpine:3.21
  needs:
    - job: build_and_test
      artifacts: true
  script:
    - apk add --no-cache curl
    - |
      set -eu
      PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}"
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" --upload-file target/orders-api.jar "${PACKAGE_URL}/orders-api.jar"
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" --upload-file target/orders-api.jar.sha256 "${PACKAGE_URL}/orders-api.jar.sha256"
```

`CI_JOB_TOKEN` is issued by GitLab for the job. This example downloads the build job's artifacts via `needs`, then uploads the JAR and checksum to a package version identified by the commit SHA. For packages in a different project, appropriate job token permissions must be configured.

Do not assume the Package Registry automatically guarantees immutable package versions. Restrict upload permissions, check whether a version already exists before publishing, and enforce a no-overwrite policy per project workflow. If the system allows re-uploading to the same path, prevent job retries or other pipelines from replacing already-published content.

## Deploying to Staging from the Built Package

The staging job downloads the product from the registry by the exact commit SHA, verifies the checksum, and then invokes the deploy script:

```yaml
deploy_staging:
  stage: deploy_staging
  image: alpine:3.21
  needs:
    - job: publish_package
      artifacts: false
  environment:
    name: staging
  resource_group: staging
  script:
    - apk add --no-cache curl
    - mkdir -p target
    - |
      set -eu
      PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}"
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" "${PACKAGE_URL}/orders-api.jar" --output target/orders-api.jar
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" "${PACKAGE_URL}/orders-api.jar.sha256" --output target/orders-api.jar.sha256
      (cd target && sha256sum --check orders-api.jar.sha256)
    - ./ci/deploy.sh staging target/orders-api.jar
```

The deploy job does not run Maven and does not create a new JAR. It downloads the package stored under the commit SHA and halts if the checksum does not match. The `ci/deploy.sh` script is a project-specific example; the actual deploy image needs the tools required to connect to the target platform.

Staging credentials should be provided via environment-scoped CI/CD variables or a secret manager. Do not place passwords, tokens, or private keys inside the JAR, package metadata, or artifacts.

## Deploying the Same Product to Production

Production needs to download the exact same package version and checksum as staging. You can place the production job in a stage after staging, require manual triggering, and restrict access through a protected environment:

```yaml
deploy_production:
  stage: deploy_production
  image: alpine:3.21
  needs:
    - job: publish_package
      artifacts: false
    - job: deploy_staging
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
      when: manual
      allow_failure: false
    - when: never
  environment:
    name: production
  resource_group: production
  script:
    - apk add --no-cache curl
    - mkdir -p target
    - |
      set -eu
      PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}"
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" "${PACKAGE_URL}/orders-api.jar" --output target/orders-api.jar
      curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" "${PACKAGE_URL}/orders-api.jar.sha256" --output target/orders-api.jar.sha256
      (cd target && sha256sum --check orders-api.jar.sha256)
    - ./ci/deploy.sh production target/orders-api.jar
```

`needs` requires that the package has been published and the staging deploy has succeeded. `artifacts: false` indicates the job only needs the dependency relationship and does not download artifacts from those two jobs; the product is downloaded using the same commit SHA from the registry.

`when: manual` together with `allow_failure: false` creates a blocking production step. Configure the `production` protected environment so only authorized individuals or groups can trigger the deploy; if the project uses deployment approvals, enable them and configure approvers according to policy.

`resource_group: production` serializes deployments sharing the same resource group. It prevents two production deploy jobs from running concurrently, but does not automatically prevent duplicate pipelines or guarantee that older jobs are always skipped. If you need to prioritize the latest release, add policies to check versions and handle outdated deployments.

## Publishing the Release Record

After the production deploy succeeds, you can create a GitLab Release record attached to the tag and linked to the package. GitLab supports the `release` keyword in a job:

```yaml
publish_release:
  stage: release
  image: alpine:3.21
  needs:
    - job: deploy_production
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG =~ /^v[0-9]+\.[0-9]+\.[0-9]+$/ && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - echo "Publishing release ${CI_COMMIT_TAG}"
  release:
    tag_name: '$CI_COMMIT_TAG'
    name: 'Release $CI_COMMIT_TAG'
    description: 'Release created by the protected tag pipeline.'
    assets:
      links:
        - name: 'orders-api.jar'
          url: '${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}/orders-api.jar'
          link_type: package
        - name: 'SHA-256 checksum'
          url: '${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${CI_COMMIT_SHA}/orders-api.jar.sha256'
          link_type: other
```

GitLab creates or updates the Release record when the job completes successfully. The tag used here must exist in the repository; in this flow, the pipeline is triggered from a tag that was created and protected beforehand. The asset links point to the package by commit SHA, enabling readers to download the exact product the pipeline deployed.

A Release record is release metadata and a collection of links. It does not deploy the application itself, does not verify artifact quality itself, and does not replace protected tags or deployment approvals. If an organization wants to publish release notes before production deployment, separate the job that creates release metadata from the job that records production deployment and clearly represent the status.

## Tags, Versions, and Release Permissions

Versioning conventions help users identify releases. SemVer commonly uses the `MAJOR.MINOR.PATCH` format, such as `v2.4.1`; tags need to be protected to restrict creation, modification, or deletion by unauthorized users.

The release process should enforce the following controls:

- Only authorized people or automation may create protected release tags.
- Tags must point to commits that have passed review and required checks.
- The pipeline validates the tag format and confirms the package was built from that exact commit.
- Package versions are tied to the commit SHA or an equivalent immutable identifier.
- The Release record points to the verified tag and package version.
- Never reuse a release version for different content.

Tags are human-readable names; commit SHAs and checksums precisely identify the content. When stronger provenance guarantees are required, add artifact signing, provenance, or attestation and verify them before deployment.

## Separating Environment Configuration from the Product

The same JAR or image can run in both staging and production if runtime configuration is supplied separately:

| Component | Staging | Production |
| --- | --- | --- |
| Artifact | Same package from tested commit SHA | Same package from tested commit SHA |
| Database URL | Staging endpoint | Production endpoint |
| Credentials | Staging secret | Production secret |
| Feature flags | Values for testing | Values per release policy |
| Deploy permissions | Authorized dev/QA team | Approved release team |

Do not build a separate JAR just to embed production endpoints or passwords. Use environment variables or a secret manager to keep the binary consistent and configuration decoupled.

## Tracking and Rollback

When releasing, record the tag, commit SHA, package version, checksum, pipeline ID, environment, and deployment timestamp. This information enables tracing backward from a Release record to the package, build job, and source code.

If a new release causes errors, a rollback should redeploy a known-good artifact/version from the registry. Do not rebuild an old branch and assume the output will match the previously released binary. Before rolling back, verify schema and data compatibility: reverting an application does not automatically reverse database migrations.

Retain old packages under a retention policy long enough to cover the support and rollback window. If a package is deleted or expires, the release record may remain, but the product download link will no longer work.

## Troubleshooting Common Issues

| Symptom | Possible Cause | How to Check and Resolve |
| --- | --- | --- |
| Deploy job cannot find package | Package was not uploaded, version path is wrong, or job token lacks read permission. | Check the publish job, package URL, project ID, and job token permissions. |
| Checksum mismatch | JAR and checksum came from different builds, or the package was overwritten. | Stop the deploy, compare commit SHAs, and re-download both files from the same package version. |
| Staging and production run different binaries | One environment rebuilt the product or used a movable image tag. | Download only the same package version or container digest and record checksums in both environments. |
| Production job does not appear | Tag does not match the rule or ref does not meet conditions. | Check the tag name, pipeline source, and protected tag policy. |
| Production job waits in manual state | This is a blocking approval gate by design. | An authorized deployer inspects and triggers the job. |
| Release record is not created | Production deploy has not succeeded, release job was skipped, or release API/job failed. | Check dependencies, rules, and logs of `publish_release`. |
| Release exists but package link cannot be downloaded | Package expired, was deleted, or access permissions are insufficient. | Check retention, package path, and user permissions. |
| Rollback fails to restore the application | Old artifact is gone or database schema is incompatible. | Retain old packages and design migrations with a compatibility/rollback strategy. |

When investigating, follow the chain of identifiers: release tag → commit SHA → pipeline/build job → package version → checksum → deployment environment. If any link in the chain does not match, halt the release and verify the product before proceeding.

## Practice Exercise

1. Create a protected tag `v2.4.1` from a reviewed commit.
2. Configure the `build_and_test` job to run `mvn clean verify` and produce the JAR and SHA-256 checksum.
3. Save the JAR and checksum as job artifacts, then upload the same product to the Generic Package Registry under the commit SHA.
4. Create `deploy_staging` to download the package by SHA, verify the checksum, and deploy to staging.
5. Create `deploy_production` to download that exact same package, wait for staging to succeed, and require manual approval on a protected environment.
6. Compare the checksums in staging and production to confirm both environments received the same artifact.
7. Create `publish_release` after the production deployment, attaching the Release record to the tag and package links.
8. Try modifying the package version or checksum in a test environment; verify that the job stops before deploying.
9. Practice rolling back by redeploying an older package version and checking database compatibility.

Once complete, you will be able to clearly separate product creation, deployment, and release publication. Building and testing produce an identifiable artifact; environments deploy that same artifact; and the Release record provides the information and links for users to retrieve the exact release.
