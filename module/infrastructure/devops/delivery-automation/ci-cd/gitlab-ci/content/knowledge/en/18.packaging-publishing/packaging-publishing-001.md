# Distinguishing Job Artifacts from Published Releases in a Package Registry

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module guides hands-on GitLab CI/CD pipeline design using `.gitlab-ci.yml`, covering jobs, stages, rules, and runners through to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate a safe software delivery workflow.

In a pipeline, a job can produce build files, test reports, or installation packages. GitLab job artifacts store those outputs tied to a job/pipeline for downloading or passing to another job. Once a product passes testing and needs to be installed by other pipelines, environments, or users, teams typically publish it to a package registry under a defined name and version.

The two mechanisms are related but serve different stages. An artifact is the output of a single CI run; a package in a registry is a published product meant to be consumed and managed across a release lifecycle. Using the right mechanism avoids depending on expired artifacts while preserving traceability from a package back to the job and commit that produced it.

After this lesson, learners can distinguish between job artifacts, caches, and published packages; design a build-test-publish flow; choose a registry by package type; publish and download packages using appropriate tokens; and manage versions, access permissions, retention, and provenance metadata.

## 1. Distinguishing Three Types of Pipeline Data

| Type | Purpose | Lifecycle and Usage | Examples |
| --- | --- | --- | --- |
| Job artifact | Stores a job's output for download or passing to another job | Tied to a job/pipeline, governed by `expire_in` and GitLab's artifact retention policy | `dist/app.jar`, JUnit report, build package consumed by a publish job |
| Cache | Speeds up execution by reusing regenerable data | Restored/saved by cache key and policy; may miss, be overwritten, or expire | Maven local repository, npm download cache, Gradle dependency cache |
| Published package | Distributes a named, versioned product for consumers to install or download | Stored in a package registry, with dedicated access permissions and retention/cleanup policies | Maven artifact, npm package, NuGet package, Generic Package |

Artifacts and caches should not be used in place of a package registry when long-term product distribution is required. Caches do not guarantee output correctness; artifacts can expire under retention rules. A package registry provides a stable address and version identifier so other pipelines, deployment systems, or users can retrieve the exact published product.

```mermaid
flowchart TD
    A[Source code at commit] --> B[Build job]
    B --> C[Job artifact]
    C --> D[Tests and quality checks]
    D --> E{Meets release criteria?}
    E -- No --> F[Stop pipeline or fix issues]
    E -- Yes --> G[Publish job]
    G --> H[Package registry]
    H --> I[Consumer pipeline or application]
    H --> J[Environment deployment]
    B -. regenerable data .-> K[Cache]
```

In this flow, the artifact passes the product from the build job to test/publish. After passing quality gates, the publish job pushes the package to the registry. Cache only helps reduce dependency download time during build steps.

## 2. Job Artifacts: Output of a Single CI Run

GitLab Runner collects files matching `artifacts:paths` when a job finishes and uploads them to GitLab. An artifact is attached to the job that created it. Other jobs can download artifacts based on stage order, `dependencies`, or `needs`.

```yaml
build-app:
  stage: build
  script:
    - ./mvnw -B -ntp clean package
    - mkdir -p dist
    - cp target/app.jar dist/
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/app.jar
    expire_in: 1 week
```

`paths` specifies the outputs to store. Paths are relative to `CI_PROJECT_DIR`. `name` helps identify the artifact in the UI, and `expire_in` defines the retention period. If `expire_in` is omitted, GitLab applies the default expiration configured for the project/instance. Depending on settings, artifacts from the latest successful pipeline on a ref may be kept longer than the standard expiration.

### Sharing Artifacts Between Jobs

A publish job can download the build job's artifact within the same pipeline:

```yaml
publish-app:
  stage: publish
  needs:
    - job: build-app
      artifacts: true
  script:
    - test -f dist/app.jar
    - ./scripts/publish-package.sh dist/app.jar
```

With `needs`, GitLab downloads artifacts only from the listed jobs that have `artifacts: true`. A job can use the artifact as input for verification or publishing. There is no need to rebuild in the publish job if the goal is to release the exact binary that was tested.

### Artifacts Are Not a Long-Term Release Store

Artifacts are suited for passing data within a pipeline or storing outputs for short-term review. They can be deleted upon expiration, administrator cleanup, or storage policies. Users also need access permissions on the corresponding job/project to download artifacts.

If a package must be retained across multiple pipelines, multiple deployments, or shared with other projects, publish it to a package registry or appropriate release repository. Do not set `expire_in: never` on every artifact as a substitute for a registry; doing so increases storage consumption and makes version management difficult.

## 3. Package Registry: Published Products for Consumption

A package registry stores packages by identifiers such as package type, name, version, and file. Consumers can retrieve packages via a package manager or registry API without opening the original CI job.

Examples of common registry types in GitLab:

| Package Type | Typical Consumer | Example Product |
| --- | --- | --- |
| Maven | Maven/Gradle | JAR, POM, Java library |
| npm | npm/yarn/pnpm | JavaScript/TypeScript library |
| NuGet | NuGet/dotnet | .NET library or internal package |
| PyPI | pip/twine | Python wheel or source distribution |
| Composer | Composer | PHP library |
| Generic | HTTP/API or download script | Binary, archive, installer, CLI bundle |

GitLab Container Registry is a related registry service for OCI/Docker images, with its own tags, manifests, and digests. It does not share the same endpoint or format as the Maven/npm/Generic Package Registry, even though both can serve as distribution points for build products.

### Package Versions and Identifiers

A package should have a version reflecting the release policy. You can use a semantic version such as `2.4.1`, a pre-release version such as `2.4.1-rc.2`, or a commit/build-tied version such as `sha-<short-sha>`.

| Version Style | Purpose | Notes |
| --- | --- | --- |
| Semantic version | Releasing to consumers under a compatibility contract | Requires consistent major/minor/patch increment rules |
| Pre-release version | Testing alpha, beta, or release candidate builds | Do not confuse with a stable production version |
| Commit/build version | Tracing an exact build run | Useful for snapshot/internal builds; does not replace a product version when an API contract exists |
| Container tag + digest | Identifying an image and manifest content | Use the digest to pin content; tags can be updated per registry policy |

Do not publish every commit to the same stable version unless the registry or consumer has clear duplicate-handling rules. Some registries allow multiple files under the same version, while others enforce blocking or different duplicate policies. Verify the behavior of the package format and project settings; do not assume re-uploading the same version will safely overwrite it.

## 4. Choosing Where to Store Release Products

A package registry is appropriate when a product needs to be installed or downloaded by version. Choose the registry type based on the format consumers use:

- Java libraries consumed via Maven/Gradle should be published as Maven packages, including the POM and required metadata.
- JavaScript libraries should be published to the npm registry so consumers can install them via a package manager.
- Binaries or installers that do not belong to a package manager format can use the Generic Package Registry.
- Container images should be pushed to the Container Registry by repository/tag/digest.
- Releases that require release notes and a summary page can create a GitLab Release and link to the published package or image.

Do not choose the Generic Package Registry solely because it is easy to upload if consumers require Maven/npm metadata to resolve dependencies. Conversely, do not force a standalone binary into Maven/npm format if there is no need to consume it through that ecosystem.

## 5. Publishing a Generic Package from GitLab CI

The Generic Package Registry is well-suited for versioned files such as archives, binaries, or installers. The upload API uses the project ID, package name, package version, and filename.

Example pipeline that publishes only when running on a protected tag:

```yaml
stages:
  - build
  - test
  - publish

build-bundle:
  stage: build
  script:
    - ./scripts/build-release.sh
    - mkdir -p dist
    - tar -czf dist/app.tar.gz build/
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
  artifacts:
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
    expire_in: 7 days

test-bundle:
  stage: test
  needs:
    - job: build-bundle
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - ./scripts/smoke-test-bundle.sh dist/app.tar.gz

publish-bundle:
  stage: publish
  needs:
    - job: build-bundle
      artifacts: true
    - job: test-bundle
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - test -n "$CI_COMMIT_TAG"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.tar.gz "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.tar.gz.sha256 "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz.sha256"
```

This flow builds the bundle once, stores it temporarily as an artifact, verifies the checksum and tests the bundle, and then publishes the exact file when the pipeline runs on a protected tag. `CI_JOB_TOKEN` is sent in the `JOB-TOKEN` header; the token must not be printed to logs. The project must allow job tokens to perform package registry operations according to the current GitLab configuration.

The package path has the form:

```text
${CI_API_V4_URL}/projects/<project-id>/packages/generic/<package-name>/<package-version>/<file-name>
```

In the example, `my-app` is the package name and `$CI_COMMIT_TAG` is the package version. Choose an appropriate versioning rule; if tags do not follow package conventions, normalize or validate them before publishing. Do not allow pipelines from untrusted branches to publish into a stable release namespace.

### Downloading a Generic Package in Another Job

A consumer job can download the package via the API using the same package identifier:

```yaml
download-release:
  stage: deploy
  script:
    - mkdir -p release
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --output release/app.tar.gz "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$APP_VERSION/app.tar.gz"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --output release/app.tar.gz.sha256 "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$APP_VERSION/app.tar.gz.sha256"
    - cd release && sha256sum -c app.tar.gz.sha256
```

If the consumer is in another project, check package access permissions and job token allowlist/cross-project permission policies. Do not assume that `CI_JOB_TOKEN` from any project can read every private package.

## 6. Publishing a Maven or npm Package

When the product is a library installed by consumers via a package manager, publishing in the native package format allows dependencies and versions to resolve naturally.

### Maven Package

Maven projects typically declare `distributionManagement` in `pom.xml` to specify the target repository. Credentials are provided via Maven `settings.xml` or an appropriate CI mechanism—never commit passwords/tokens into the POM.

Example POM configuration snippet:

```xml
<distributionManagement>
  <repository>
    <id>gitlab-maven</id>
    <url>${env.CI_API_V4_URL}/projects/${env.CI_PROJECT_ID}/packages/maven</url>
  </repository>
</distributionManagement>
```

`id` must match the server ID in Maven settings. Example job creating a temporary settings file using environment variables:

```yaml
publish-maven:
  image: maven:3.9-eclipse-temurin-21
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - mkdir -p "$CI_PROJECT_DIR/.m2"
    - |
      cat > "$CI_PROJECT_DIR/.m2/settings.xml" <<EOF
      <settings>
        <servers>
          <server>
            <id>gitlab-maven</id>
            <username>gitlab-ci-token</username>
            <password>${CI_JOB_TOKEN}</password>
          </server>
        </servers>
      </settings>
      EOF
    - mvn -B -ntp -s "$CI_PROJECT_DIR/.m2/settings.xml" deploy
    - rm -f "$CI_PROJECT_DIR/.m2/settings.xml"
```

This is an illustrative pattern showing how to pass credentials into temporary settings; verify the Maven endpoint, token permissions, and project Maven configuration for your GitLab version. Do not enable shell tracing around the settings creation step. The temporary file must not be declared as an artifact/cache and should be removed after publishing. For more strictly controlled environments, use a secret file or an organization-approved credential helper mechanism.

### npm Package

GitLab supports an npm registry. The project needs to configure the registry URL and credentials for the appropriate scope/package. Do not commit tokens into `.npmrc`; you can generate a temporary configuration file during the job and delete it after publishing.

```yaml
publish-npm:
  image: node:22
  stage: publish
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - printf '//%s/api/v4/projects/%s/packages/npm/:_authToken=%s\n' "$CI_SERVER_HOST" "$CI_PROJECT_ID" "$CI_JOB_TOKEN" > .npmrc
    - npm publish
    - rm -f .npmrc
```

The `.npmrc` template must match the registry URL and package scope configuration in the project. If the package lives under a namespace or group, use the endpoint and configuration documented by GitLab for the corresponding project/group registry. Do not include `.npmrc` in artifacts or caches; do not print file contents to logs.

## 7. Container Images as Release Products in the Container Registry

For containerized applications, the release product is typically an image pushed to the GitLab Container Registry. Job artifacts can store a tar file to pass between jobs, but deployment consumers generally pull the image from the registry by tag or digest.

Example general workflow:

```yaml
build-image:
  stage: publish
  image: docker:27-cli
  services:
    - name: docker:27-dind
      alias: docker
  variables:
    DOCKER_HOST: tcp://docker:2375
    DOCKER_TLS_CERTDIR: ""
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - echo "$CI_REGISTRY_PASSWORD" | docker login "$CI_REGISTRY" -u "$CI_REGISTRY_USER" --password-stdin
    - docker build -t "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG" .
    - docker push "$CI_REGISTRY_IMAGE:$CI_COMMIT_TAG"
```

This example requires the runner and Docker-in-Docker to be properly configured; certain unprivileged build models or alternative builders may be more suitable. Do not enable privileged mode just to make an example work without evaluating runner security boundaries. GitLab provides predefined variables for the registry; avoid printing credentials to logs.

Image tags help users locate releases, while digests identify image content. For deployments requiring immutability, record and deploy by digest after the image is verified, rather than relying solely on tags that can be updated.

## 8. GitLab Releases and Release Assets

A GitLab Release is a release object tied to a tag that can hold a description, release notes, and links to assets. A Release does not replace a package registry. A common structure is:

1. Build job produces the binary and checksum.
2. Test job verifies the binary.
3. Publish job pushes the package to the Generic/Maven/npm or Container Registry.
4. Release job creates a GitLab Release for the tag and adds links to the published package.

Thus, the registry stores downloadable/installable products; GitLab Release provides a summary page of release information and links. If an asset link points to a job artifact, that asset remains subject to the source artifact's lifecycle and access permissions. For long-term distribution, link to a package registry or release store with appropriate retention.

## 9. Tracing a Package Back to the Exact Build

When publishing, retain enough metadata to identify which commit and pipeline produced the package. At minimum, record:

- Package name and version.
- Commit SHA and source ref/tag.
- Pipeline ID and job ID that created the package.
- Build tool, JDK/runtime, dependency lock, and image digest if applicable.
- File checksum or image digest.
- Test/quality gate results executed before publishing.

Metadata can be packaged into a `build-info.txt` file:

```bash
cat > dist/build-info.txt <<EOF
project=$CI_PROJECT_PATH
commit=$CI_COMMIT_SHA
ref=$CI_COMMIT_REF_NAME
pipeline=$CI_PIPELINE_ID
job=$CI_JOB_ID
EOF
```

This metadata file contains no credentials and can be published alongside the package. Do not write all environment variables or tokens into build info. For stricter software supply chain requirements, generate provenance/SBOM and sign packages/images using securely managed keys; consumers verify signatures before deploying.

### Build Once, Promote the Same Package

A key release principle is to build the product once, then test and promote that exact same product across environments. Avoid rebuilding separately for staging and production from the same source unless toolchain, dependencies, timestamps, and build configuration are guaranteed to be identical.

Recommended flow:

1. Build from a defined commit/tag.
2. Create a temporary artifact and test that artifact.
3. Publish the package with a unique version or digest per policy.
4. Deploy to staging using the exact published package version/digest.
5. After approval, deploy to production using that same package.
6. Record the version/digest and the environment that received the package.

If runtime configuration differs between environments, pass configuration via environment variables/secrets at deployment time; do not rebuild the binary just to embed per-environment endpoints or credentials.

## 10. Access Permissions and Version Policies

A package registry may contain internal products or compiled source code. Manage publish and download permissions by role:

- Only release jobs on protected branches/tags or approved pipelines should have permission to publish stable versions.
- Merge request/fork jobs should only build/test; do not grant permission to publish production packages.
- Consumers should receive only the read permissions they need; do not use a deploy token with broad write access across every pipeline.
- Use `CI_JOB_TOKEN` where supported by endpoints and GitLab policies, restricting cross-project access/allowlists.
- Long-lived credentials should be managed via CI/CD variables/secrets or a secret manager with rotation and least privilege.
- Do not publish secrets, `.env` files, debug logs, or test data into packages.

Version rules should be validated automatically. For example, release tags should follow semantic versioning, package versions must not be empty, and published packages should not be silently replaced. If a fix is needed, create a new version or follow a clearly audited remediation process.

## 11. Retention and Cleanup

Artifacts and package registries have separate retention policies:

| Item | Lifecycle Management |
| --- | --- |
| Job artifact | `expire_in`, option to keep artifacts from the latest successful pipeline, Keep action, and instance/project limits |
| Cache | Cache key, clear cache, backend lifecycle, and cache storage policy |
| Package registry | Package cleanup policy, delete permissions, version rules, and registry/storage retention |
| Container image | Image cleanup policy, tag retention, manifest/layer storage, and processes to retain release digests |
| GitLab Release | Release/tag management workflow and associated asset links |

`expire_in` under `artifacts:` does not automatically set an expiration on published packages. When a build artifact is deleted after one week, the package uploaded to the registry can still exist. Conversely, package registry cleanup can delete packages under its own policy without altering the original job artifact.

Before enabling cleanup, identify which versions are currently deployed in staging/production, which versions are needed for rollback, and which packages must be kept for audit. Do not delete all old packages based solely on creation date if environments still reference them.

## 12. Diagnosing Publish and Download Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Publish job cannot find file | Artifact was not downloaded or path is wrong | Check `needs:artifacts`, `artifacts:paths`, `pwd`, and files in the workspace |
| Package upload returns 401/403 | Invalid token or job token lacks permission | Check token type, scope, job token permissions/allowlist, and project permissions |
| Upload returns 404 | Wrong project ID, package endpoint, package name, or URL | Check `CI_API_V4_URL`, project path/ID, and endpoint format |
| Package version publish rejected | Duplicate/version policy or invalid package metadata | Check existing packages and registry duplicate rules |
| Consumer cannot download private package | Missing read permission or cross-project token is not allowed | Check package visibility and cross-project job token access |
| Download succeeds but file is wrong | Version/tag points to a different package or package was replaced | Check checksum, metadata, commit SHA, and source pipeline |
| Artifact expired before publish | Publish job ran late or producer retention was too short | Increase `expire_in` sufficiently for the pipeline; publish promptly after quality gates |
| Package disappears after some time | Cleanup policy or manual registry deletion | Check package cleanup, retention, and audit logs |

Investigation procedure:

1. Confirm the build job created the expected file and uploaded the artifact successfully.
2. Confirm the publish job downloaded the artifact from the correct producer in the same pipeline.
3. Print non-sensitive metadata: project, ref, commit, pipeline ID, and package version.
4. Check the endpoint, registry type, and package format.
5. Check the token and publish/download permissions; do not print tokens to logs.
6. After upload, re-download the package or inspect registry metadata and compare checksums.
7. Record the package version/digest for deployment and rollback.

## 13. Sample Pipeline: Build, Test, Publish, and Deploy

The combined example below uses the Generic Package Registry. The build job creates the file and checksum; the test job verifies it; the publish job uploads on a protected tag; and the deploy job downloads the exact version from the registry.

```yaml
stages:
  - build
  - test
  - publish
  - deploy

build-release:
  stage: build
  script:
    - ./scripts/build-release.sh
    - mkdir -p dist
    - cp build/app.tar.gz dist/
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
  artifacts:
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
    expire_in: 3 days

test-release:
  stage: test
  needs:
    - job: build-release
      artifacts: true
  script:
    - sha256sum -c dist/app.tar.gz.sha256
    - ./scripts/test-release.sh dist/app.tar.gz

publish-release:
  stage: publish
  needs:
    - job: build-release
      artifacts: true
    - job: test-release
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.tar.gz "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --upload-file dist/app.tar.gz.sha256 "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz.sha256"

deploy-staging:
  stage: deploy
  needs:
    - job: publish-release
      artifacts: false
  rules:
    - if: '$CI_COMMIT_TAG && $CI_COMMIT_REF_PROTECTED == "true"'
  script:
    - mkdir -p release
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --output release/app.tar.gz "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz"
    - curl --fail --show-error --header "JOB-TOKEN: $CI_JOB_TOKEN" --output release/app.tar.gz.sha256 "$CI_API_V4_URL/projects/$CI_PROJECT_ID/packages/generic/my-app/$CI_COMMIT_TAG/app.tar.gz.sha256"
    - cd release && sha256sum -c app.tar.gz.sha256
    - ./scripts/deploy-staging.sh release/app.tar.gz
```

This is a sample illustrating publish and download. `deploy-staging` declares a dependency on `publish-release`, so it downloads the package only after the publish job completes. When deploying to production, add a protected environment and approvals per organizational policy. The deployment script path must exist in the job's image/workspace; if the deploy job needs source code, check out or provide the script appropriately.

## 14. Key Takeaways for Designing Packaging and Publishing

- Job artifacts store the output of a single CI run and follow artifact retention rules.
- Cache only speeds up regenerable data; never use cache as a release product.
- A package registry stores products by name/version for consumers to download or install across pipelines.
- Choose the registry based on consumer format: Maven, npm, NuGet, PyPI, Generic, or Container Registry.
- Use `needs:artifacts` to publish the exact binary built and tested in the current pipeline.
- Publish stable versions from protected tags/branches using jobs with appropriate permissions.
- Associate packages with commit SHA, pipeline ID, checksum, or image digest for traceability.
- Job artifact `expire_in` does not control package registry retention.
- GitLab Releases provide release notes and asset links; the package registry remains the store for formatted/versioned packages.
- Build once, test once, and promote the same package across environments.

Artifacts help jobs coordinate within a single pipeline; a package registry enables products to be published and consumed across multiple pipelines or environments. When versioning, access permissions, metadata, and retention are clearly designed, the release process becomes traceable, repeatable, and capable of rolling back to the exact verified product.
