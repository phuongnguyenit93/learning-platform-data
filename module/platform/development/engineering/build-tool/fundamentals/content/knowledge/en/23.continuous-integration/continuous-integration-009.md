# Build Once and Promote the Exact Artifact Across Environments

In a CI/CD workflow, the same application version typically moves through multiple environments: integration testing, staging, pre-production, and production. A fundamental principle is to **build the artifact once, then promote that exact artifact across environments**. Each environment supplies its own runtime configuration and secrets; the pipeline does not recompile or repackage the source solely to produce a different file for the next environment.

For example, commit `a1b2c3d` produces `order-service-2.4.0.jar`. The pipeline tests this exact JAR in staging, then promotes that same file to production. If production rebuilt from the same commit, the new artifact could still differ because the JDK, dependency metadata, timestamps, build plugins, environment variables, or repository state changed.

The goal of the build-once, promote-many workflow is to preserve an explicit link between the source revision, tested artifact, and running artifact. This reduces discrepancies across environments, enables rollbacks, and provides evidence for investigating incidents.

## 1. What Does Build Once, Promote Many Mean?

This workflow separates two activities:

- **Build:** turns source code and controlled inputs into an artifact with a concrete version/identity.
- **Promote:** moves the already-built, verified artifact to the next stage or environment without altering artifact contents.

Conceptual flow:

```text
Source revision
      |
      v
CI build + tests
      |
      v
Immutable artifact
      |
      v
Store in artifact repository
      |
      v
Deploy to test/staging
      |
      v
Verify the same artifact
      |
      v
Promote to production
      |
      v
Run with production configuration
```

The artifact can be a JAR, WAR, ZIP distribution, native executable, or container image. What matters is keeping the product's identity and contents unchanged throughout promotion.

### 1.1. Never Rebuild per Environment

A common yet risky approach is running:

```text
Build for test       -> order-service-test.jar
Build for staging    -> order-service-staging.jar
Build for production -> order-service-prod.jar
```

Three files built from the same source revision are not guaranteed to be identical. They can differ in dependencies, build flags, generated resources, timestamps, or configuration values embedded at build time.

With build-once, the pipeline produces one artifact:

```text
Build once -> order-service-2.4.0.jar
                 |
                 +--> deploy to test
                 |
                 +--> promote to staging
                 |
                 +--> promote to production
```

Each environment can use different endpoints, credentials, feature flags, and resource limits. Those values are supplied at deployment or runtime, without producing a separate JAR per environment.

## 2. Why Can Rebuilding the Same Source Produce Different Artifacts?

The same commit does not guarantee identical bytes across builds. Factors that can alter an artifact include:

- Different JDK, compiler, Gradle/Maven, or plugin versions.
- Dynamic dependencies, SNAPSHOTs, or changing repository metadata.
- Generated resources embedding build timestamps, hostnames, usernames, or workspace paths.
- Different timestamps and file ordering inside archives.
- Environment variables/profiles changing packaged contents.
- Tasks reading external state without declaring inputs.
- Build scripts or dependencies downloaded from unpinned sources.

Even when a project achieves reproducible builds and two builds yield identical bytes, rebuilding per environment still increases cost and introduces more opportunities for drift. Build-once uses a single produced and verified result as the unit of promotion.

Reproducible builds and build-once are complementary concepts:

| Concept | Primary Question |
|---|---|
| Reproducible build | Can identical inputs regenerate an identical artifact? |
| Build once, promote many | Are environments running the exact artifact that was built and verified? |

An organization may need both: producing reproducible artifacts, then storing and promoting those exact artifacts.

## 3. Artifacts Are the Unit Promoted Across the Pipeline

An artifact is a packaged output stored for subsequent steps to consume. In Java, common types include:

| Artifact | Example | Typical Deployment Method |
|---|---|---|
| Library JAR | `order-domain-2.4.0.jar` | Publish to a Maven repository for other applications |
| Executable JAR | `order-service-2.4.0.jar` | Run via `java -jar` or wrapper script |
| WAR | `order-service-2.4.0.war` | Deploy to a servlet container/application server |
| Distribution ZIP | `order-service-2.4.0.zip` | Extract and run scripts in `bin/` |
| Container image | `registry.example.com/order-service:2.4.0` | Deploy image by digest or immutable reference |

Artifacts should have unique identities tied to versions and source revisions. Never overwrite an already-released version with different contents while keeping the same coordinates/version.

## 4. Separating Artifacts, Environment Config, and Secrets

To run the same artifact across multiple environments, separate immutable components from environment-varying ones.

**Artifacts** hold compiled code, non-sensitive default resources, and release metadata.

**Environment configuration** holds operational values per environment, such as database URLs, service endpoints, feature flags, ports, and log levels.

**Secrets** hold passwords, API tokens, private keys, or credentials. Secrets are supplied via secret managers, protected environment variables, or secure mounts at deploy time.

| Data Type | Examples | Suitable Source |
|---|---|---|
| Code and libraries | `OrderService.class`, dependency JARs | Artifact |
| Non-sensitive defaults | Application name, default timeouts | Artifact or default config |
| Database endpoint | `jdbc:postgresql://staging-db/...` | Runtime configuration |
| Feature flags | Toggling features per environment | Runtime config/feature management |
| Database password | Connection password | Secret manager/secret injection |
| Signing key | Private artifact signing key | Signing system/secret manager, never packaged into JARs |

If database URLs or credentials are baked into JARs at build time, every environment needs a distinct artifact and secrets risk being distributed inside the file. Make the application read configuration at runtime.

### 4.1. Reading Configuration via Environment Variables

Simple Java example:

```java
public final class DatabaseSettings {
    public static String jdbcUrl() {
        String value = System.getenv("DATABASE_URL");
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("DATABASE_URL is required");
        }
        return value;
    }
}
```

Running the same JAR in staging:

```bash
DATABASE_URL='jdbc:postgresql://staging-db:5432/orders' \
  java -jar order-service-2.4.0.jar
```

In production, the same JAR runs with values supplied by the deployment system:

```bash
DATABASE_URL='jdbc:postgresql://production-db:5432/orders' \
  java -jar order-service-2.4.0.jar
```

The example above illustrates environment variables; never put real passwords directly on the command line because command/process metadata can be observed. Secrets must be supplied through the platform's secure injection mechanism.

### 4.2. Using External Configuration Files

Applications can also accept configuration paths at startup:

```bash
java -jar order-service-2.4.0.jar \
  --spring.config.additional-location=file:/etc/order-service/application.yml
```

This is an example for a Spring Boot application. The config file is mounted or provisioned by the deployment environment. The same artifact can use different configuration files in staging and production.

Never mutate JAR contents after building to swap configurations. When external config is needed, explicitly define its path and precedence inside the application.

## 5. Building an Artifact Once in Gradle

With the Gradle Java plugin, the `build` task generally produces the JAR and executes verification tasks wired into the lifecycle. CI can generate the artifact after checks:

```bash
./gradlew clean check build
```

In the Java plugin, `build` depends on the corresponding verification and assembly tasks. If the project already configures `check` to encompass unit tests, integration tests, static analysis, and artifact validation, a single standard entry point can be used:

```bash
./gradlew clean build
```

Artifacts typically reside in:

```text
build/libs/
```

Filenames depend on project name, version, classifier, and archive settings. Obtain paths from task output providers rather than hardcoding assumed filenames.

### 5.1. Using the Gradle Application Plugin

For applications with distributions, you can use:

```groovy
plugins {
    id 'application'
}

group = 'com.example'
version = '2.4.0'

application {
    mainClass = 'com.example.orders.Application'
}
```

Building the distribution:

```bash
./gradlew clean check installDist
```

The distribution is generated under `build/install/` with a layout typically containing `bin/` and `lib/`. CI can archive the distribution package as the promoted artifact. Do not rebuild separate distributions per environment.

### 5.2. Packaging Default Config vs. Runtime Config

Non-sensitive default resources can live in `src/main/resources`. Environment-specific values such as database URLs should be overridden via environment variables or external files.

Do not use build profiles to create different JARs merely to swap production/staging endpoints when the same artifact can read those values at runtime.

## 6. Building an Artifact Once in Maven

With Maven, `package` creates the artifact in `target/`, while `verify` runs checks configured in earlier phases and at the `verify` phase.

Example:

```bash
mvn clean verify
```

The JAR artifact usually resides at:

```text
target/<artifactId>-<version>.jar
```

If using Maven Failsafe for integration tests, run `verify` to execute the `integration-test` phase and validate test results per plugin configuration.

### 6.1. Publishing Artifacts to a Repository

Maven provides the `deploy` lifecycle phase to publish artifacts and metadata to a configured remote repository. In practice, separate build/verification from publish permissions, or run `deploy` only after verification passes.

Example publish command:

```bash
mvn deploy
```

In pipelines, build and verify once, then publish that exact output. If CI runs Maven again in a separate job to publish, ensure the job consumes the exact artifact saved from the build job rather than silently recompiling/repackaging source.

In multi-module Maven builds, `install` places artifacts in the runner's local repository; `deploy` pushes artifacts to a remote repository. They serve different roles. Local repositories are not shared promotion channels across environments.

### 6.2. Gradle Publishing

With `maven-publish`, built components can be published:

```groovy
plugins {
    id 'java-library'
    id 'maven-publish'
}

group = 'com.example'
version = '2.4.0'

publishing {
    publications {
        create('mavenJava', MavenPublication) {
            from components.java
        }
    }

    repositories {
        maven {
            name = 'internal'
            url = uri('https://repo.example.com/releases')
            credentials {
                username = providers.environmentVariable('REPO_USER').orNull
                password = providers.environmentVariable('REPO_TOKEN').orNull
            }
        }
    }
}
```

Once configured, the corresponding publish task pushes artifacts and metadata to the repository. URLs and credentials in this example are placeholders; secrets must be supplied safely in CI.

In the build-once model, the publish/promote step must consume the exact output that passed verification. Never alter versions or dependencies after staging has already tested the artifact.

## 7. Storing Artifacts Where They Can Be Reliably Retrieved

Artifacts should not stay solely inside ephemeral CI workspaces. After building and verifying, the pipeline must store products somewhere with explicit retention and access controls.

Common options:

- Maven repository managers such as Nexus or Artifactory.
- Package registries on source hosting platforms.
- CI artifact storage with appropriate retention.
- Container registries for OCI images.
- Object storage with versioning and access controls.

Storage must support:

- Clear artifact identification.
- Downloading exact versions or digests.
- Publish and read access controls.
- Appropriate retention policies.
- Checksums or signatures.
- Audit logs showing who published and who downloaded artifacts.

### 7.1. CI Artifact Storage vs. Artifact Repositories

CI artifact storage usually holds files attached to a single pipeline run, such as test reports, logs, and JARs. Artifact repositories specialize in managing packages by coordinates/version, metadata, and dependency resolution.

| Aspect | CI Artifact Storage | Artifact Repository |
|---|---|---|
| Identification | Run/job/build ID | Group/artifact/version/classifier or image digest |
| Goal | Sharing outputs across jobs and keeping pipeline evidence | Long-term package distribution for consumers/deployments |
| Dependency resolution | Usually not a primary feature | Provides metadata and protocols for package managers |
| Retention | Typically bound to CI limits | Follows release/package policy |
| Promotion | Download artifact from a specific run | Promote/copy packages across repositories/stages |

A pipeline can use CI artifact storage to transfer outputs between jobs, then publish to an official repository once verification succeeds.

## 8. Identifying Artifacts by Version and Checksum

An artifact needs a stable identity. With Maven coordinates:

```text
groupId:    com.example
artifactId: order-service
version:    2.4.0
classifier: (none)
extension:  jar
```

Artifact paths in Maven repositories typically reflect `groupId`, `artifactId`, and `version`. Example:

```text
com/example/order-service/2.4.0/order-service-2.4.0.jar
```

Never overwrite the contents of `2.4.0` after release. If code fixes are needed, release a new version such as `2.4.1` or follow your organization's versioning policy.

### 8.1. Checksums Confirm Contents

Compute SHA-256 after building:

```bash
sha256sum build/libs/order-service-2.4.0.jar
```

PowerShell:

```powershell
Get-FileHash .\build\libs\order-service-2.4.0.jar -Algorithm SHA256
```

When the artifact is downloaded at deployment time, recompute the checksum and compare it against the value saved at build time. If they differ, halt promotion and investigate.

Checksums prove the received file has identical bytes to the hashed file. They do not alone prove who produced the artifact; to verify origin, trusted signatures or provenance are required.

### 8.2. Never Use Mutable Tags as Unique Identifiers

For container images, tags such as `latest`, `staging`, or `2.4.0` can be updated to point to different images depending on registry policy. If a deployment pipeline records only a tag, it may accidentally run different contents after the tag moves.

OCI image digests identify the image manifest content, such as:

```text
registry.example.com/order-service@sha256:<digest>
```

Promotion should preserve the exact digest. Tags can be added for human readability, while digests provide an immutable content reference.

## 9. Promotion Is a State Transition, Not a Rebuild

Promotion means authorizing a verified artifact to advance to the next environment or attaching it to a release channel. Depending on the platform, promotion can mean:

- Copying an artifact from a staging repository to a release repository without altering bytes.
- Updating metadata/approval state in a release management system.
- Updating a deployment manifest to point to the verified version/digest.
- Granting production environments read access to the artifact.

When copying artifacts across repositories, confirm checksums match between source and destination. Some repository managers support repository/build promotion or moving packages across hosted repositories; exact mechanics depend on the product.

Never check out a source revision and run `mvn package` or `gradle build` again inside a production deployment step. If production needs a different file, revisit the boundary between artifacts and runtime configuration.

## 10. Verifying Artifacts Before Promotion

Artifacts must pass appropriate checks before being eligible for promotion.

Common checks:

- Unit tests and integration tests in the build pipeline.
- Static analysis, dependency/license/security scans.
- Manifest, class, resource, and archive layout checks.
- Checksum or signature verification.
- Smoke tests on the packaged artifact.
- Consumer tests for published libraries.
- Deployment tests in a compatible environment.
- SBOM and provenance checks per policy.

Crucially, staging tests must run against the stored artifact, and the promoted artifact must share the exact checksum/digest of the tested file.

### 10.1. Do Not Test Only Source Outputs

Unit tests running from `build/classes` or `target/classes` may pass even when the packaged JAR lacks resources or dependencies. Therefore, include a step exercising the packaged product when packaging risk is significant.

Example:

```bash
java -jar build/libs/order-service-2.4.0.jar --self-test
```

Or deploy the JAR/WAR/container image into staging and call a health endpoint or minimal business flow.

### 10.2. Does Re-Testing in the Next Environment Alter the Artifact?

You can run smoke tests in staging and production-like environments repeatedly, always using the exact same artifact. Checks may vary because configurations, dependent services, and environment loads differ; package contents must remain untouched.

## 11. Runtime Configuration per Environment

An application typically needs different values in each environment. Design a configuration mechanism with clear precedence.

Example:

```text
Artifact:
  order-service-2.4.0.jar

Test environment:
  DATABASE_URL -> test database
  PAYMENT_API  -> mock/test endpoint
  LOG_LEVEL    -> DEBUG

Staging environment:
  DATABASE_URL -> staging database
  PAYMENT_API  -> staging endpoint
  LOG_LEVEL    -> INFO

Production environment:
  DATABASE_URL -> production database
  PAYMENT_API  -> production endpoint
  LOG_LEVEL    -> WARN
```

Values are supplied by the deployment platform, environment variables, mounted configuration, or a configuration service.

### 11.1. Avoid Build Profiles Producing Separate Artifacts

Maven profiles or Gradle properties can influence builds. They are appropriate for selecting toolchains, enabling plugins, or configuring build workflows by intent. However, if profiles merely swap environment endpoints/credentials, they make artifacts vary by environment.

Example to avoid—using a profile to embed a production database URL into resources during packaging:

```xml
<profiles>
  <profile>
    <id>production</id>
    <properties>
      <database.url>jdbc:postgresql://prod-db/orders</database.url>
    </properties>
  </profile>
</profiles>
```

If resources are filtered with this property during build, the production JAR differs from the staging JAR. Prefer having the application read `DATABASE_URL` at runtime or load an external configuration file.

### 11.2. Secrets Do Not Belong in Artifacts

Never bundle passwords, tokens, private keys, or credentials into JARs, WARs, Docker image layers, or version-controlled config files. Secrets must be provisioned from a secret manager or deployment system with least-privilege access.

If a secret enters an artifact, changing environments or deleting the secret from source later does not remove the value published in the old package. You must revoke the secret and re-release following proper security procedures.

## 12. Database Migrations and Cross-Version Compatibility

Build-once does not mean everything in every environment is identical. Database schemas, message formats, and dependent services can differ between staging and production.

When promoting artifacts, verify migration compatibility:

- Migrations are versioned and ship alongside releases or are managed by a dedicated tool.
- Migration execution order is controlled.
- Migrations remain compatible with currently running application instances during rolling deployments.
- Rollback or forward-fix plans exist if migrations are irreversible.
- Staging uses a schema close to production to catch issues prior to promotion.

With rolling/blue-green deployments, an expand-and-contract strategy may be needed:

1. Add new columns/tables while the old version still operates.
2. Deploy the new version using the new schema.
3. Shift traffic and observe.
4. Once no old instances remain, drop old structures in a later release.

This prevents a new artifact from introducing schema changes that break live older instances.

## 13. Artifact Promotion with Container Images

Many Java applications are packaged as container images. In this case, build-once means preserving the exact image digest across environments.

Example workflow:

```text
Source + Dockerfile + dependencies
               |
               v
       Build image once
               |
               v
       Push to registry
               |
               v
       Record image digest
               |
               v
       Deploy same digest to staging
               |
               v
       Verify and approve
               |
               v
       Deploy same digest to production
```

Example build and push:

```bash
docker build -t registry.example.com/order-service:2.4.0 .
docker push registry.example.com/order-service:2.4.0
```

After pushing, retrieve the digest from the registry/build output per your tooling. When deploying, prefer referencing:

```text
registry.example.com/order-service@sha256:<digest>
```

Never rebuild images from the Dockerfile per environment. Rebuilding can pull changed base image tags, package repositories, build arguments, or layer caches.

### 13.1. Environment-Specific Config Should Not Be Baked Into Images

Docker images should hold the application and needed dependencies. Endpoints, secrets, and environment-specific settings should be supplied at container creation via environment variables, secret mounts, config maps, or platform equivalents.

Example:

```bash
docker run --rm \
  -e DATABASE_URL='jdbc:postgresql://staging-db:5432/orders' \
  registry.example.com/order-service@sha256:<digest>
```

This example illustrates passing non-sensitive variables only; never place real passwords on command lines or inside images. Use the platform's secret injection.

## 14. Provenance, SBOM, and Artifact Signing

As artifacts move across environments, teams need to know where they originated and whether they were altered.

**Provenance** describes artifact origin: source revision, build system, workflow, builder identity, and related inputs.

**SBOM (Software Bill of Materials)** lists software components/dependencies contained in or used to build the product within the tool's scope.

**Artifact signing** verifies that an artifact was signed by a trusted identity/key and contents did not change after signing.

A pipeline can:

1. Build the artifact from a specific commit.
2. Generate an SBOM.
3. Generate provenance/attestation bound to the artifact digest.
4. Scan dependencies and artifacts.
5. Sign the artifact or image per policy.
6. Store the artifact and metadata.
7. Verify signatures/provenance before deploying to production.

Never re-sign an artifact per environment if signatures certify the released content. If separate promotion metadata exists, store it externally alongside the digest.

## 15. Rolling Back with Previously Released Artifacts

If production encounters an incident, rollbacks should point back to a previously stored and verified artifact version/digest. Never rebuild an old commit during an active incident if the released artifact is still available.

Example:

```text
Current production: order-service 2.4.1 (digest X)
Previous version:   order-service 2.4.0 (digest Y)

Rollback:
  Redeploy exact digest Y
```

Rollbacks are safe only if the application and database schema remain compatible. If a migration irreversibly dropped or altered data, a forward-fix or data recovery procedure may be required instead of merely swapping the artifact.

Retain old artifacts long enough to support rollbacks and investigations. Never overwrite old versions in repositories.

## 16. Governing Promotion Between Environments

Each environment can enforce its own gates:

| Stage | Common Checks/Conditions |
|---|---|
| Build | Compile, unit tests, static analysis, package |
| Artifact verification | Inspect contents, checksum, signature, SBOM |
| Integration/test | Integration tests and contract tests on the packaged artifact |
| Staging | Smoke tests, migration rehearsal, config and observability checks |
| Approval | Review results, change record, or policy-required approval |
| Production | Deploy exact digest/version, health/readiness, and post-release monitoring |

Promotion gates can verify metadata and test outcomes tied to the artifact digest. Never check version strings alone, because mutable tags can be overwritten if repositories do not enforce immutability.

## 17. Generic Pipeline Example

The pseudocode below illustrates separating build and deployment:

```text
JOB: build
  checkout source revision
  setup pinned JDK and build tool
  run clean verification
  create application artifact
  inspect archive
  run packaged-artifact smoke test
  calculate SHA-256
  upload artifact + checksum + reports

JOB: deploy-staging
  download artifact from build job
  verify SHA-256
  inject staging configuration/secrets
  deploy exact artifact
  run staging smoke/integration checks
  record approval evidence

JOB: deploy-production
  download same artifact by immutable ID/digest
  verify SHA-256 again
  inject production configuration/secrets
  deploy exact artifact
  run health/readiness checks
  record deployed version/digest
```

Key takeaways:

- Deploy jobs do not check out source and rebuild.
- Artifacts are fetched by an explicit build ID/version/digest.
- Checksums are verified across storage/copy boundaries.
- Configurations and secrets are supplied per environment.
- Test/staging outcomes link to the exact same artifact identity.

## 18. Example Using CI Artifacts Between Jobs

Exact action/task names depend on the CI platform, yet the logic can be expressed as:

```yaml
jobs:
  build:
    steps:
      - checkout
      - setup-java
      - run: ./gradlew clean build
      - run: sha256sum build/libs/order-service-2.4.0.jar > artifact.sha256
      - upload-artifact:
          path: |
            build/libs/order-service-2.4.0.jar
            artifact.sha256

  deploy-staging:
    needs: build
    steps:
      - download-artifact
      - run: sha256sum --check artifact.sha256
      - run: deploy-to-staging order-service-2.4.0.jar

  deploy-production:
    needs: deploy-staging
    steps:
      - download-same-build-artifact
      - run: sha256sum --check artifact.sha256
      - run: deploy-to-production order-service-2.4.0.jar
```

This is illustrative YAML, not copy/paste config for a specific CI vendor. Upload/download syntax and inter-job file passing must match your platform. Ensure `deploy-production` downloads the exact artifact from the initial build job, rather than fetching a "latest" file by generic name or rebuilding.

### 18.1. Using Build ID or Artifact Digest

Never deploy by picking the "latest artifact" in a shared directory. Two concurrent pipelines can overwrite or pick the wrong file.

Tie artifacts to:

- CI run/build ID.
- Source commit.
- Release version.
- SHA-256 or OCI digest.
- Repository coordinates.

Deployment records should capture at least the version/digest and target environment.

## 19. Common Mistakes

| Mistake | Consequence | Recommended Practice |
|---|---|---|
| Rebuilding in staging and production | Artifacts may differ despite sharing source commit | Build once, store artifact, and promote the exact file |
| Using profiles to embed endpoints/secrets | Each environment receives a different JAR; secrets risk leaking into packages | Supply runtime config and secrets at deploy time |
| Deploying the `latest` tag | Tag can point to different images over time | Deploy by immutable digest |
| Overwriting release versions | Same version holds altered contents, breaking traceability | Keep release versions immutable; publish new versions for fixes |
| Keeping artifacts only in temporary workspaces | Cannot be retrieved after the job finishes | Store in CI artifact storage/repositories with retention |
| Testing source outputs without testing artifacts | Packaging/runtime errors may slip through | Run smoke/consumer tests on the built artifact |
| Copying artifacts without verifying checksums | Files may corrupt or mismatch | Compute and verify digests at key boundaries |
| Production job checks out source and packages | Builds a fresh artifact differing from tested binary | Download artifact from build job by ID/digest |
| Omitting provenance/SBOM | Hard to trace which sources/dependencies built the product | Store metadata and attestations linked to digest |
| Rolling back by rebuilding an old commit | Can produce outputs differing from the previously released artifact | Redeploy the stored and verified old artifact |
| Swapping artifacts while ignoring DB migrations | Application may be incompatible with schema | Manage migrations and compatibility per release |

## 20. Workflow for Designing Build-Once Promotion in a Java Project

Apply these steps:

1. **Identify release artifacts:** JAR, WAR, distribution, or container image; define version/digest.
2. **Separate environment configuration:** endpoints, feature flags, and secrets are supplied at deploy/runtime.
3. **Pin build inputs:** source revision, JDK/toolchain, wrapper, plugins, and dependencies.
4. **Run verification:** compile, unit/integration tests, static analysis, and required checks.
5. **Package once:** produce the artifact from the verified build.
6. **Inspect the artifact:** archive layout, manifest, dependencies, smoke tests, and metadata.
7. **Generate evidence:** checksums, signatures, SBOM, and provenance as required.
8. **Store immutable artifacts:** CI artifact storage or package/container registry.
9. **Deploy staging using stored artifact:** verify checksum/digest prior to deployment.
10. **Verify in staging:** use staging config and record results bound to the artifact identity.
11. **Promote after approval:** keep artifact/digest untouched, changing only approval state or deployment target.
12. **Deploy production:** inject production config/secrets, run health checks, and record version/digest.
13. **Preserve rollback capability:** retain prior artifacts and assess schema/data compatibility.

## 21. Practical Example for a Spring Boot Application

Suppose CI produces:

```text
order-service-2.4.0.jar
SHA-256: <recorded-digest>
Source commit: a1b2c3d
```

The artifact is stored in a release repository or CI artifact storage. In staging:

```bash
java -jar order-service-2.4.0.jar \
  --spring.config.additional-location=file:/etc/order-service/staging.yml
```

`staging.yml` holds staging endpoints and references secrets supplied by the environment. Once smoke tests and integration tests pass, the pipeline promotes the exact same JAR to production:

```bash
java -jar order-service-2.4.0.jar \
  --spring.config.additional-location=file:/etc/order-service/production.yml
```

The JAR stays untouched. Only runtime configuration and backing services differ. Deployment records capture the version, digest, commit, and deployment timestamp.

## 22. Conclusion

Building once and promoting the exact artifact across environments ensures every CI/CD stage tests and deploys the exact same product. CI builds the artifact from a controlled source revision and toolchain, executes tests/verification, inspects contents, computes checksums, and stores it in retrievable storage. Staging and production steps fetch the exact artifact by version or digest, verify contents, and deploy it.

Differences between environments should be expressed via runtime configuration and secret injection. Never rebuild or mutate JARs/images directly to bake in environment-specific endpoints and credentials. For containers, use image digests to lock contents; for Maven/Gradle artifacts, use immutable version coordinates and checksums to verify files.

Combining artifact immutability, packaged-artifact testing, provenance, approval gates, and rollback plans lets pipelines prove clearly which source created which product and confirm that exact product reached the live environment.
