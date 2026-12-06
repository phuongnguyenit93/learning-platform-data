# Avoiding Rebuilding Products When Promoting to the Next Environment

## Objectives

After this lesson, you can design a pipeline that builds once and promotes that exact product through staging and production. You will learn how to save outputs as artifacts, pass artifacts to multiple deployment jobs, verify integrity with checksums, and choose an appropriate storage mechanism when promoting across multiple pipelines.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`—from jobs, stages, and runners to building, testing, packaging, and deploying. The build-once, promote-many principle reduces discrepancies between environments: teams build and test one product, then deploy that same product across environments with environment-specific configuration and secrets.

## Why Should You Not Rebuild for Each Environment?

Imagine a pipeline running `mvn package` once to deploy to staging, then running `mvn package` again inside the production job. Even though both jobs use the same commit, the outputs can differ if dependencies, base images, timestamps, build configurations, or external sources change between runs.

If staging tested binary A while production receives binary B, staging results no longer directly validate the released product. Building once and saving the output ensures every environment receives the exact same artifact.

Desired flow:

```mermaid
flowchart LR
    A[Commit] --> B[Build and test once]
    B --> C[Artifact + checksum]
    C --> D[Deploy staging]
    C --> E[Deploy production]
    D -->|Staging meets criteria| E
```

Staging and production may use different endpoints, databases, secrets, and feature configurations. These values are supplied at deploy time or runtime; never bake production passwords or environment-specific settings into a shared binary.

## Producing the Artifact Once in the Build Job

The example below assumes a Java application using Maven, producing `target/orders-api.jar` with Maven's `finalName` configured as `orders-api`. The build job runs tests, creates the JAR, and generates a checksum:

```yaml
stages:
  - build
  - deploy_staging
  - deploy_production

build_package:
  stage: build
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode clean verify
    - test -f target/orders-api.jar
    - sha256sum target/orders-api.jar > target/orders-api.jar.sha256
  artifacts:
    name: "orders-api-$CI_COMMIT_SHORT_SHA"
    paths:
      - target/orders-api.jar
      - target/orders-api.jar.sha256
    reports:
      junit: target/surefire-reports/TEST-*.xml
    expire_in: 30 days
```

In this configuration:

- `mvn --batch-mode clean verify` runs the Maven lifecycle through `verify`, including verification steps configured in the project.
- `test -f` confirms the expected output was produced. If your project produces a different filename or path, adjust the command and `artifacts:paths` accordingly.
- `sha256sum` generates a checksum from the newly built JAR file.
- `artifacts:paths` saves the JAR and checksum file for downstream jobs to download.
- `artifacts:reports:junit` lets GitLab parse test results.
- `expire_in` sets the artifact retention duration. Choose a duration long enough to cover review and release approval windows.

Maven needs a matching output filename configuration, for example:

```xml
<build>
  <finalName>orders-api</finalName>
</build>
```

Artifacts under `paths` are uploaded only when the job succeeds by default. JUnit reports under `reports` are handled separately by GitLab and can be uploaded even when a job fails if execution reaches the upload step. This ensures the pipeline retains failed test reports without accidentally releasing a JAR from an unsuccessful build.

Downstream deploy jobs do not run `mvn package` or `mvn verify` again. They simply download the JAR stored by `build_package` and deploy that exact file.

## Delivering the Same Artifact to Staging and Production

Within the same pipeline, use `needs` with `artifacts: true` to instruct GitLab to download artifacts from the build job into each deploy job's workspace. Both staging and production receive files from the same source job.

```yaml
deploy_staging:
  stage: deploy_staging
  image: alpine:3.21
  needs:
    - job: build_package
      artifacts: true
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
    - when: never
  environment:
    name: staging
  script:
    - sha256sum --check target/orders-api.jar.sha256
    - ./ci/deploy.sh staging target/orders-api.jar

deploy_production:
  stage: deploy_production
  image: alpine:3.21
  needs:
    - job: build_package
      artifacts: true
    - job: deploy_staging
      artifacts: false
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
    - when: never
  environment:
    name: production
  resource_group: production
  script:
    - sha256sum --check target/orders-api.jar.sha256
    - ./ci/deploy.sh production target/orders-api.jar
```

Key points:

- `deploy_staging` downloads the JAR and checksum from `build_package`.
- `deploy_production` also downloads the JAR and checksum directly from `build_package`; it does not receive a fresh build from staging.
- `needs` referencing `deploy_staging` with `artifacts: false` enforces waiting for staging to succeed without downloading artifacts from the staging deploy job.
- `when: manual` combined with `allow_failure: false` creates a manual, pipeline-blocking gate for production deployment.
- `resource_group: production` serializes deploy jobs sharing the same resource group, preventing concurrent production deployments.

`./ci/deploy.sh` is the project's deployment script. The `alpine` image is suitable only if the script and required tools exist in the image; if SSH clients, cloud CLIs, or custom tools are needed, use a prepared deployment image pinned to an explicit version. Connection secrets for staging and production must be provided via CI/CD variables or a secret manager with appropriate scopes, never saved into artifacts.

In the example, both deploy jobs run only on the default branch. Production serves as a manual gate after staging finishes. Also configure protected environments and deployment permissions in GitLab so only authorized users can trigger production releases.

## Verifying That Both Environments Receive the Same Product

Checksums detect files altered or corrupted in transit. The build job generates a `.sha256` file alongside the JAR; each deploy job runs:

```bash
sha256sum --check target/orders-api.jar.sha256
```

If the JAR differs from the contents recorded in the checksum, the command fails and halts the job before deploying. Because the checksum is generated from the build output and stored alongside the artifact, it effectively catches unintended discrepancies between steps.

A checksum is not a digital signature and does not independently prove trusted provenance if both the JAR and checksum file are replaced. For stronger software supply chain guarantees, add artifact signing, provenance/attestation, and signature verification at deployment time.

You can also record product metadata for traceability:

- Commit SHA used for the build.
- Pipeline ID and job ID that produced the artifact.
- JDK, Maven, and build image versions.
- Dependency lock or resolved dependency state.
- SHA-256 of the JAR.
- Build timestamp and target deployment environment.

Metadata can be stored in a manifest accompanying the artifact. Never include secrets, tokens, or credentials in the manifest.

## Artifacts and Retention Limits

GitLab artifacts are bound to the job and pipeline that created them. Downstream jobs in the same pipeline can download artifacts if dependencies are configured properly. However, artifacts can expire per `expire_in`, be deleted under storage policies, or be unavailable when a promotion occurs much later.

Therefore:

- Set `expire_in` longer than the window needed for testing, review, and production approval.
- Monitor artifact status in the build job and confirm upload succeeded.
- Avoid relying on short-lived artifacts when promotions happen days or weeks later.
- Do not assume artifacts persist forever simply because the pipeline remains visible in GitLab.

If production must be released from a separate pipeline or at a much later time, publish the product to a package/container registry with an appropriate lifecycle.

## Promoting Across Multiple Pipelines Using the Package Registry

With the Generic Package Registry, a build job can upload the JAR and checksum under a package version tied to the commit SHA. A promotion pipeline can then download that exact package version instead of rebuilding.

Example upload from the job that built the JAR:

```bash
PACKAGE_VERSION="$CI_COMMIT_SHA"
PACKAGE_NAME="orders-api"
FILE_NAME="orders-api.jar"
PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/${PACKAGE_NAME}/${PACKAGE_VERSION}"

curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" \
  --upload-file target/orders-api.jar \
  "${PACKAGE_URL}/${FILE_NAME}"

curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" \
  --upload-file target/orders-api.jar.sha256 \
  "${PACKAGE_URL}/${FILE_NAME}.sha256"
```

A pipeline in the promotion stage can fetch the package by the exact version:

```bash
PACKAGE_VERSION="<full-commit-sha>"
PACKAGE_URL="${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/packages/generic/orders-api/${PACKAGE_VERSION}"
mkdir -p target

curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" \
  "${PACKAGE_URL}/orders-api.jar" \
  --output target/orders-api.jar

curl --fail --header "JOB-TOKEN: ${CI_JOB_TOKEN}" \
  "${PACKAGE_URL}/orders-api.jar.sha256" \
  --output target/orders-api.jar.sha256

sha256sum --check target/orders-api.jar.sha256
```

This pattern applies to packages within the same project. If the package resides in another project, configure job token permissions and package read access appropriately. `CI_JOB_TOKEN` is issued to the job by GitLab; never print the token to logs.

Using the full commit SHA as the package version gives each revision a unique address. Control upload permissions and duplicate-package policies so another job cannot overwrite an already published product. If your organization uses SemVer versions, maintain a mapping between release version, commit SHA, and checksum.

For container images, the same principle applies: build the image once, push it to the Container Registry, record the digest, and deploy the identical digest across environments. Never rebuild separate images for staging and production when the goal is promoting the same product.

## Separating Environment Configuration from Artifacts

The same binary can run across multiple environments when runtime configuration is supplied outside the build package. For example:

| Setting | Staging | Production | Where Provided |
| --- | --- | --- | --- |
| Database URL | Staging database endpoint | Production database endpoint | Environment-scoped CI/CD variable or secret manager |
| API credentials | Test credentials | Production credentials | Secret manager or protected variables |
| Feature flags | May enable experimental features | Follows release policy | Runtime configuration |
| JAR and checksum | Same artifact from build job | Same artifact from build job | GitLab artifact or Package Registry |

Never bundle database passwords, private keys, or tokens into a JAR, Docker image, or artifact file. If configuration is baked in at build time, two environments require two different builds, defeating the goal of promoting a single product.

## Rollbacks Also Require Known Artifacts

When a new deployment fails, rollbacks should point to a previously stored and verified artifact/version. Avoid re-running a build from an older branch while assuming the output will be identical to the earlier release.

Maintain release metadata containing commit SHA, package version, checksum, and deployed environment. In a package registry or container registry, retain necessary versions under retention policies. Check database migrations and data compatibility before rolling back an application; reverting to an older binary does not automatically undo database schema changes.

## Diagnosing Common Errors

| Symptom | Possible Cause | How to Check and Fix |
| --- | --- | --- |
| Deploy job cannot find JAR | Job did not download artifacts from `build_package`, wrong artifact path, or artifact expired. | Check `needs:artifacts`, `artifacts:paths`, upload status, and `expire_in`. |
| Staging and production show different checksums | A job rebuilt, downloaded the wrong package version, or artifact was replaced. | Download strictly from the same build job/package version and compare checksums before deploy. |
| Production runs before staging finishes | Missing `needs` dependency or staging gate does not block the pipeline. | Add `needs` pointing to the staging job and configure manual/protected gates properly. |
| Checksum verification fails | JAR and checksum are not from the same build or file is corrupted. | Halt deployment, re-download source artifact, and investigate why it changed. |
| Artifact disappears before approval | `expire_in` is shorter than promotion wait time. | Increase retention or publish the product to a Package/Container Registry. |
| Deploy job triggers a rebuild | Deploy script invokes Maven/Gradle or rebuilds the image. | Remove build steps from deploy jobs; only verify and deploy the downloaded artifact. |
| Same artifact behaves differently | Runtime config, secrets, feature flags, or external dependencies differ. | Compare environment configurations and keep them separate from the binary. |

When investigating, cross-reference the commit SHA, artifact-producing pipeline/job, artifact name, checksum, deploy job, and environment. These details confirm whether the product was built once and promoted cleanly across environments.

## Hands-On Lab

1. Configure Maven to output `target/orders-api.jar` with a stable filename.
2. Create a `build_package` job that runs `mvn clean verify`, generates a checksum, and saves the JAR and checksum as artifacts.
3. Create `deploy_staging` to download artifacts from `build_package`, verify the checksum, and deploy to staging.
4. Create `deploy_production` to download the same artifacts from `build_package`, wait for `deploy_staging` to succeed, and require manual trigger.
5. Print/record the checksum in both deploy jobs and confirm they are identical.
6. Temporarily omit `needs:artifacts` or specify a wrong path in a test environment to observe the failure, then fix the configuration.
7. Test setting a short artifact expiration in a test project and observe the impact on delayed promotions.
8. If using multiple pipelines, upload the JAR to the Generic Package Registry by commit SHA and create a promotion job that downloads that exact version.

Once completed, you can build and test once, save the product with metadata, and promote that exact artifact through staging and production. Separating the binary from environment configuration ensures what was validated in staging is the exact product released to production.
