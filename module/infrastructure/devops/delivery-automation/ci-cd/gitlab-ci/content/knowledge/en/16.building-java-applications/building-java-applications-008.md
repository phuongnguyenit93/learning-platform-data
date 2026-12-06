# Ensuring Deployment Jobs Use the Exact Verified Artifact

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. For Java applications, a pipeline may pass tests only for the deployment job to compile the source code all over again. When that happens, the artifact pushed to an environment can differ from the file that was tested due to changed dependencies, build flags, toolchain differences, or repository state.

This lesson shows how to build the artifact once, test that exact artifact, and promote the identical file unchanged through staging to production. After this lesson, you will be able to:

- Explain the risks of rebuilding inside a deployment job.
- Structure a build job to produce a traceable JAR or WAR.
- Use `artifacts` and `needs` to pass the exact built file to test and deployment jobs.
- Verify file integrity with checksums.
- Distinguish testing source code from testing the actual release package.
- Deploy the same artifact across multiple environments without recompiling.
- Apply the same principle to container images using immutable tags and digests.

## 1. Why Must You Deploy the Exact Verified Artifact?

Suppose a pipeline has three jobs: `test`, `build`, and `deploy`. If `test` compiles and tests the source code while `deploy` runs `mvn package` again, the two jobs produce two independent artifacts. Even for the same commit, the outputs can differ because:

- Dependencies pulled from external repositories changed or were not fully version-locked.
- Jobs used different versions of JDK, Maven/Gradle, or plugins.
- Build flags, profiles, environment variables, or packaging configurations differed.
- Code generation, metadata injection, or external resource fetching produced different results.
- The deployment job ran against a different source tree or workspace state than the test job.

Therefore, a "test passed" status only applies to the product actually tested. If `deploy` builds a new package, the pipeline no longer proves that the released package passed verification.

The right workflow is:

1. Build once from a specific commit.
2. Save the build output as a traceable artifact.
3. Verify the checksum and run tests on that exact package.
4. Promote the unmodified artifact to staging.
5. Once staging is verified, promote the exact same artifact to production.

```mermaid
flowchart LR
    A[Specific commit] --> B[Build Java once]
    B --> C[JAR/WAR + checksum]
    C --> D[Test the exact build package]
    D --> E[Deploy staging]
    E --> F[Release approval]
    F --> G[Deploy production]
```

An artifact is the output of a single build. When GitLab downloads the artifact from an upstream job into downstream jobs, every job operates on the identical file instead of rebuilding it.

## 2. Distinguishing Source, Build Output, and Artifact

These three concepts are related but not interchangeable:

| Item | Contents | Role in Release |
| --- | --- | --- |
| Source code | Code, config files, and build scripts in the repository. | Input used to produce the artifact. |
| Build output | JAR, WAR, or packaging directory produced by the build tool. | Product to verify and release. |
| GitLab job artifact | Stored copy of build output uploaded to GitLab by the job. | Passes the product between jobs and preserves it for traceability. |

Caching is unsuitable for passing release deliverables because a cache may be missing, overwritten, or restored from another run. For deployable files, use `artifacts:paths` and explicit job dependencies.

For Maven applications, you can configure a consistent JAR name in `pom.xml`:

```xml
<build>
  <finalName>app</finalName>
</build>
```

After running `mvn package` or `mvn verify`, the output file will be `target/app.jar` (if project packaging is JAR). For WARs, packaging and filename differ, e.g., `target/app.war`. Identify the exact output of your project instead of assuming every Java project outputs the same filename.

## 3. Building the Artifact Once in the Build Job

The build job should be responsible for creating the package, running lifecycle checks, and uploading the resulting file. Maven example:

```yaml
stages:
  - package
  - verify
  - deploy

package_java:
  stage: package
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode --no-transfer-progress clean verify
    - test -f target/app.jar
    - sha256sum target/app.jar > target/app.jar.sha256
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - target/app.jar
      - target/app.jar.sha256
    expire_in: 30 days
```

In this example:

- Maven runs `clean verify`, executing phases prior to `verify`, including compilation, tests, and packaging per project config.
- `target/app.jar` is the created package to be verified.
- `sha256sum` writes a checksum file so downstream jobs can confirm the downloaded file has not been altered.
- `artifacts:paths` uploads both the JAR and its checksum.
- The artifact name includes the short commit SHA so operators can identify it easily.

`test -f` fails the job immediately if the output file is missing, preventing a green pipeline with no deployable package. `expire_in` must be long enough for manual reviews and releases to finish; if the artifact expires before production deployment is triggered, the deploy job will have no file to download.

In real projects, pin the JDK version, Maven wrapper, or build image appropriately. If the repository includes `./mvnw`, prefer the committed wrapper so the project controls the Maven version.

## 4. Passing Artifacts Using `needs`

Downstream jobs can declare `needs` to depend on the build job and download its artifacts:

```yaml
verify_package:
  stage: verify
  image: maven:3.9-eclipse-temurin-21
  needs:
    - job: package_java
      artifacts: true
  script:
    - sha256sum -c target/app.jar.sha256
    - java -version
    - ./scripts/test-packaged-app.sh target/app.jar
```

`needs:artifacts: true` instructs GitLab to download artifacts from `package_java` into the verification job's workspace. The script checks the checksum and then tests the exact `target/app.jar` that was built. This job does not re-run `mvn package`, so it never produces a second package.

If a job only needs to wait for an upstream job to complete without needing its files, set `artifacts: false`. When a job needs the JAR file, ensure the dependency pulls artifacts. Do not combine `dependencies` with `needs` in the same job; in a DAG using `needs`, control artifact downloads via `needs:artifacts`.

## 5. Testing the Exact Release JAR or WAR

Testing source code and testing the packaged archive answer two different questions. Unit tests in Maven/Gradle verify code logic against a test suite. However, the actual JAR/WAR package can still fail due to manifest issues, dependency packaging, missing resources, configuration, or entry point errors.

Therefore, include post-packaging checks:

- Verify the checksum of the downloaded artifact.
- Confirm the file is readable and matches the expected format.
- Start the application or container from that exact package.
- Run smoke tests or integration tests against the running process.
- Check health endpoints, core business flows, and required configuration.

For example, `test-packaged-app.sh` can launch the JAR, wait for readiness, call test endpoints, and shut down the process. The script should accept the JAR path as an argument rather than searching for or rebuilding another file.

A simple workflow:

```bash
#!/usr/bin/env bash
set -euo pipefail

jar_path="${1:?Usage: test-packaged-app.sh path/to/app.jar}"
test -f "$jar_path"

java -jar "$jar_path" > app.log 2>&1 &
app_pid=$!
cleanup() {
  kill "$app_pid" 2>/dev/null || true
  wait "$app_pid" 2>/dev/null || true
}
trap cleanup EXIT

./scripts/wait-for-health.sh http://127.0.0.1:8080/actuator/health
./scripts/smoke-test.sh http://127.0.0.1:8080
```

This script is illustrative; endpoints, ports, timeouts, and test commands must match your application. If the job uses a different image, ensure it includes a Java runtime and required tools. The crucial outcome is that the process starts from the exact JAR delivered by the artifact.

## 6. Deploying to Staging Using the Exact Verified Artifact

The staging job must download the artifact from the build job and wait for the package verification job to pass:

```yaml
deploy_staging:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: package_java
      artifacts: true
    - job: verify_package
      artifacts: false
  script:
    - sha256sum -c target/app.jar.sha256
    - ./scripts/deploy.sh staging target/app.jar
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

The staging job pulls the JAR and checksum from `package_java`. It waits for `verify_package` to finish without needing artifacts from the verification job. Before deploying, the job re-verifies the checksum and deploys the exact `target/app.jar` to staging.

Never place `mvn package`, `mvn verify`, `gradle build`, or similar compile commands inside deployment jobs. A deploy job should only take the verified product and perform the deployment action.

## 7. Promoting the Same Artifact from Staging to Production

Once staging is verified, production must pull the artifact from the exact same build job. Example:

```yaml
deploy_production:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: package_java
      artifacts: true
    - job: verify_package
      artifacts: false
    - job: deploy_staging
      artifacts: false
  script:
    - sha256sum -c target/app.jar.sha256
    - ./scripts/deploy.sh production target/app.jar
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

The production job re-downloads the JAR from `package_java`, waits for package verification and staging to complete, and requires manual triggering by an authorized user. It neither pulls a different JAR from the staging workspace nor rebuilds from source.

Using the identical artifact in staging and production eliminates binary drift between environments. Environment-specific settings such as database URLs, credentials, or feature flags may differ, while the deployed application binary remains the exact same artifact. Secrets must be supplied through CI/CD variables or an appropriate secret manager; never embed secrets inside the JAR or artifacts.

## 8. Complete Maven Pipeline

The example below ties together building, package verification, staging, and production into one flow. It assumes Maven is configured to create `target/app.jar` and the repository provides the corresponding test and deploy scripts.

```yaml
stages:
  - package
  - verify
  - deploy

package_java:
  stage: package
  image: maven:3.9-eclipse-temurin-21
  script:
    - mvn --batch-mode --no-transfer-progress clean verify
    - test -f target/app.jar
    - sha256sum target/app.jar > target/app.jar.sha256
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - target/app.jar
      - target/app.jar.sha256
    expire_in: 30 days

verify_package:
  stage: verify
  image: maven:3.9-eclipse-temurin-21
  needs:
    - job: package_java
      artifacts: true
  script:
    - sha256sum -c target/app.jar.sha256
    - ./scripts/test-packaged-app.sh target/app.jar

deploy_staging:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: package_java
      artifacts: true
    - job: verify_package
      artifacts: false
  script:
    - sha256sum -c target/app.jar.sha256
    - ./scripts/deploy.sh staging target/app.jar
  environment:
    name: staging
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'

deploy_production:
  stage: deploy
  image: alpine:3.20
  needs:
    - job: package_java
      artifacts: true
    - job: verify_package
      artifacts: false
    - job: deploy_staging
      artifacts: false
  script:
    - sha256sum -c target/app.jar.sha256
    - ./scripts/deploy.sh production target/app.jar
  environment:
    name: production
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
      allow_failure: false
```

Data and dependency flow:

```mermaid
flowchart TD
    A[package_java: clean verify] --> B[JAR + SHA256 artifact]
    B --> C[verify_package: test exact JAR]
    B --> D[deploy_staging]
    C --> D
    B --> E[deploy_production]
    C --> E
    D --> E
```

Key checks when applying this pattern:

- `package_java` builds a single JAR and uploads that exact file.
- `verify_package` pulls the artifact, verifies the checksum, and tests the package.
- `deploy_staging` pulls the artifact from `package_java` without rebuilding.
- `deploy_production` pulls the identical artifact, waits for staging, and requires manual approval.
- `rules` conditions ensure referenced jobs exist in the pipeline. This example restricts deploy jobs to the default branch.
- Artifact retention is long enough to cover production approval wait times.

In a real environment, configure appropriate runners, deploy permissions, file-transfer tools, and protected environments. Infrastructure provider specifics are omitted here because `deploy.sh` depends on your project's target platform.

## 9. Applying the Same Principle with Gradle

With Gradle, the principle is unchanged: build the package in one job, upload the artifact, test the created file, and promote that exact file across environments.

Example build job:

```yaml
package_gradle:
  stage: package
  image: gradle:8.10-jdk21
  script:
    - ./gradlew --no-daemon clean test bootJar
    - test -f build/libs/app.jar
    - sha256sum build/libs/app.jar > build/libs/app.jar.sha256
  artifacts:
    paths:
      - build/libs/app.jar
      - build/libs/app.jar.sha256
    expire_in: 30 days
```

To keep `build/libs/app.jar` deterministic, configure the archive filename in `build.gradle` or `build.gradle.kts` per your project. Example using Gradle Kotlin DSL:

```kotlin
tasks.bootJar {
    archiveFileName.set("app.jar")
}
```

Test and deploy jobs then declare `needs` on `package_gradle`, download `build/libs/app.jar`, and verify the checksum just like the Maven example. Never re-run `./gradlew bootJar` inside a deploy job.

## 10. When the Release Deliverable Is a Container Image

For Java applications packaged as container images, the promoted product is the built and tested image. Never rebuild a separate image for production after staging tested a different image.

One approach:

1. Build the image once from the already-verified JAR.
2. Push the image to the Container Registry with a unique commit-bound tag, such as `$CI_COMMIT_SHA`.
3. Capture the image digest after pushing and store it in artifact metadata or a dotenv report.
4. The staging test job runs that exact image digest.
5. The production job deploys that exact verified digest.

Tags can be overwritten if the registry permits pushing the same tag again. A digest is an immutable content identifier of the image manifest, so deploying by digest (`registry.example/app@sha256:...`) pinpoints the exact tested image. If passing tags only, enforce policies preventing tag overwrites.

Never rely on a mutable tag like `latest` as proof that production will run the same image as staging. Record the digest and reference that digest in deployment configs or release manifests.

## 11. Verifying Integrity and Product Provenance

A SHA-256 checksum detects whether a file changed between build time and when downstream jobs download it. In the build job:

```bash
sha256sum target/app.jar > target/app.jar.sha256
```

In the verification or deployment job:

```bash
sha256sum -c target/app.jar.sha256
```

If file contents differ from when the checksum was computed, verification fails and the job must abort before deploying. A checksum proves the received file matches the checksummed file; it does not by itself prove the source code is trusted or the build wasn't tampered with. To strengthen traceability, also store metadata such as:

- Full commit SHA.
- Application version.
- JDK and build tool versions.
- Build job ID or pipeline ID.
- Dependency lockfiles or resolved dependency details.
- JAR/WAR checksum or container image digest.

Metadata can be saved in a manifest bundled with the artifact. Never write credentials or secrets into the manifest.

## 12. Common Errors When Deploying the Wrong Artifact

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Deploy job re-runs Maven/Gradle build | Deploy job was designed to both build and release. | Separate the package job and only download artifacts in deploy. |
| Test and deploy jobs use different files | Test builds its own copy, deploy downloads another artifact or omits dependency. | Have both test and deploy pull artifacts from the same producer. |
| Downstream job cannot find JAR | Missing `artifacts:paths`, wrong path, or `needs:artifacts: false`. | Check producer paths and declare `artifacts: true`. |
| Checksum mismatch | File was altered, wrong artifact fetched, or checksum created from another file. | Halt deploy, inspect job ID, path, and artifact origin. |
| Production cannot download artifact | Artifact expired before manual job was triggered. | Increase `expire_in`, publish to a long-lived package registry, or adjust approval flow. |
| Staging and production run different images | Mutable tags used or images rebuilt per environment. | Build once, capture digest, and deploy by digest. |
| Pipeline fails to create deploy job | `needs` references a job excluded by `rules`. | Align job creation rules and test each pipeline type. |
| JAR works in test but fails on deploy | Runtime or environment configuration differs. | Use a compatible runtime, externalize environment config from the binary, and run smoke tests on the actual package. |

When investigating, compare commit SHA, pipeline ID, artifact producer, filename, and checksum across jobs. If any field mismatches, halt the release until the artifact's origin is confirmed.

## 13. Principles for Releasing the Exact Same Artifact

- Build once from a specific commit with pinned JDK and build tool versions.
- Run unit tests during the build lifecycle and also test the packaged JAR/WAR directly.
- Upload release files using `artifacts:paths`; never use cache to pass required deliverables.
- Use `needs:artifacts: true` so consumers download the exact artifact from the producer.
- Verify checksums before testing and before deploying.
- Never re-run Maven/Gradle builds inside deployment jobs.
- Promote the exact JAR/WAR from staging to production; change only the necessary environment configuration.
- For containers, reference image digests rather than mutable tags.
- Save provenance metadata and set artifact retention long enough for approval workflows.
- Protect production jobs with appropriate permissions, protected environments, and approvals.

When a pipeline builds a single artifact, tests that exact artifact, and carries it unchanged across environments, a "pipeline succeeded" result carries clear meaning: the released package is the exact one that passed every defined check. That is the foundation for traceable, repeatable, and risk-controlled Java releases.

## References

- [GitLab Docs: Job artifacts](https://docs.gitlab.com/ci/jobs/job_artifacts/)
- [GitLab Docs: `needs` keyword](https://docs.gitlab.com/ci/yaml/needs/)
- [GitLab Docs: Environments](https://docs.gitlab.com/ci/environments/)
- [Maven: Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Gradle: Java plugin](https://docs.gradle.org/current/userguide/java_plugin.html)
