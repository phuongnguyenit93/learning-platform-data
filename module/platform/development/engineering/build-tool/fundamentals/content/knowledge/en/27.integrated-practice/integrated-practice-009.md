# Designing a CI Pipeline That Retains Reports and Traceable Artifacts

A good CI pipeline does not just run a build command and return a green or red status. It must produce evidence showing which source revision was verified, which tools and dependencies participated in the build, which tests ran, which artifact was created, whether that artifact has the right contents, and which exact file was promoted to the next environment.

When a pipeline keeps only job statuses without saving reports or artifacts, the team may know a build failed yet struggle to find why; or know a build succeeded yet be unable to identify which exact file was released. CI design must treat **reports** and **identifiable artifacts** as primary outputs of the build.

A CI pipeline can be structured along this flow:

```text
Commit / Pull request
        |
        v
Checkout + record revision
        |
        v
Setup JDK + build tool wrapper
        |
        v
Compile + unit tests + static checks
        |
        v
Integration tests + package
        |
        v
Inspect artifact + smoke test
        |
        v
Create checksum + provenance + SBOM
        |
        v
Upload reports + immutable artifact
        |
        v
Promote/deploy exact artifact
```

The pipeline must retain reports even when a step fails, within retention limits fitting policy. When succeeding, it must store the exact verified artifact alongside checksums and traceability metadata. As a result, anyone can trace from commit to build run, from build run to reports, and from reports to artifact and deployment record.

## 1. Goals of a Traceable CI Pipeline

A traceable pipeline must be able to answer:

- Which commit/tag was the artifact built from?
- In which workflow/job and at what time did the build run?
- Which JDK, Gradle/Maven Wrapper, plugins, and key dependencies were used?
- Which unit tests, integration tests, static analysis, and quality gates ran?
- Did any tests fail, skip, retry, or fail to execute?
- Where are reports stored and how long are they retained?
- In which step was the artifact created, what version/digest does it have, and where is it stored?
- Which content checks, checksums, signatures, or smoke tests did the artifact pass?
- To which environment was the artifact deployed, and does it match the verified digest?
- Who or which workflow published/promoted the artifact?

These goals support multiple activities:

| Goal | Value |
|---|---|
| Build debugging | Logs, test reports, and environment info available to find root cause |
| Change review | Reviewers see tests and quality gates actually ran |
| Release | Knowing which artifact is authorized for release |
| Incident response | Tracing a deployment back to artifact, commit, and dependencies |
| Rollback | Retrieving the exact artifact of a previous version |
| Audit/compliance | Evidence of building, testing, approval, and publishing |
| CI optimization | Task durations, cache behavior, and build history for analysis |

## 2. Distinguishing Logs, Reports, and Artifacts

These output types serve different roles.

| Type | Contents | Examples |
|---|---|---|
| Log | Execution progression and messages while running | Gradle console output, Maven output, daemon logs |
| Report | Structured results of a check/analysis activity | JUnit XML, HTML test reports, coverage reports, static analysis reports |
| Artifact | Build product usable, distributable, or deployable | JAR, WAR, ZIP distribution, container image |
| Metadata/provenance | Identity and origin info of an artifact | Commit SHA, build ID, checksum, SBOM, attestation |

Logs help investigate the sequence of events. Reports help read outcomes by test, rule, or metric. Artifacts are the built products. Metadata links these pieces into a chain of evidence.

Do not treat a log file as a test report or treat a JAR file as sufficient evidence for release. A JAR can exist even if integration tests did not run; a test report can pass while the uploaded artifact is a different file.

## 3. Defining Pipeline Inputs and Outputs

Before writing CI YAML or scripts, define the pipeline's contract.

### 3.1. Inputs

Common inputs include:

- Source revision or tag.
- Build scripts and wrapper.
- JDK/toolchain version.
- Dependency declarations, lockfiles, and verification metadata.
- Intentional build parameters/profiles.
- CI environment and repository access permissions.
- Test services such as databases, message brokers, or containers.

### 3.2. Outputs

Possible outputs include:

- Build logs.
- Unit test reports.
- Integration test reports.
- Coverage/static analysis/security reports.
- JAR/WAR/distribution or container image references.
- Checksums/signatures.
- SBOM and provenance/attestation.
- Release/deployment metadata.

Not every project needs every report type. Choose based on quality requirements and product risk, yet clearly define which files must exist on pipeline success and which files must be retained on pipeline failure.

## 4. Recommended Stages in Java CI

A Java pipeline typically has the following stages. Depending on the project, some stages can be combined or split into separate jobs.

| Stage | Work | Evidence/Outputs |
|---|---|---|
| Checkout | Fetch exact source revision | Commit SHA, branch/tag, working tree status |
| Toolchain | Install/select JDK and build tool wrapper | Java/Maven/Gradle versions, toolchain info |
| Compile | Compile sources and generated sources | Compile log, task results |
| Unit tests | Run fast and isolated tests | JUnit XML, HTML reports |
| Static analysis | Check style, bug patterns, coverage, or policies | Analysis reports, quality gate outcomes |
| Integration tests | Verify interaction with services/databases | Integration test reports, service logs if needed |
| Package | Create JAR/WAR/distribution | Artifact files and metadata |
| Artifact verification | Inspect archive, manifest, dependencies, smoke test | Verification log/report, checksum |
| Publish/store | Store artifacts and evidence | Repository coordinates or artifact run ID |
| Promotion/deploy | Deliver exact artifact to environments | Deployment record, digest, health check |

### 4.1. Fail Fast While Still Retaining Reports

If compilation fails, there is no need to run steps depending on an unbuilt artifact. However, reports already produced earlier still need to be saved. For example, unit tests may finish and then integration tests fail; the pipeline should retain both unit and integration reports.

A good CI configuration separates two decisions:

- **Whether to continue dependent stages?** Usually depends on exit codes and quality gates.
- **Whether to upload existing reports?** Usually needs to happen even when the job fails.

Many CI platforms have mechanisms like `always`, `when: always`, `if: always()`, or post-job actions. Use the appropriate mechanism to upload reports after build commands finish, even when the exit code is non-zero.

## 5. Recording Source Revision and Build Identity

Every CI run needs an unambiguous identity. Fields that should be recorded:

- Repository/project name.
- Full commit SHA.
- Branch or tag.
- CI provider and run/build ID.
- Job/stage ID.
- Start and end timestamps.
- User or event triggering the pipeline if provided by the platform.
- Working tree status, if the build may use generated/uncommitted inputs.

Example metadata file:

```properties
project=order-service
version=2.4.0
source.revision=a1b2c3d4e5f6...
source.branch=release/2.4
ci.provider=example-ci
ci.run=18427
build.jdk=21
build.tool=Gradle 8.x
```

This is an example of metadata that can be stored alongside the artifact or in provenance. Do not record tokens, passwords, internal hostnames, or workspace paths without a clear reason. If adding a build timestamp, understand that it alters artifact bytes across builds; timestamps can be stored in CI metadata outside the artifact to preserve reproducibility.

### 5.1. Build ID Does Not Replace Commit SHA

The build ID identifies a single pipeline run. The same commit can be built multiple times, so each run has a different build ID. The commit SHA identifies the source revision yet does not itself identify the JDK, dependencies, build parameters, or artifact bytes.

Store both:

```text
source revision: a1b2c3d...
CI run:          18427
artifact:        order-service-2.4.0.jar
SHA-256:         7f9e...
```

## 6. Standardizing the Build Environment

CI builds must use the exact toolchain supported by the project. If developer machines use JDK 21 yet the runner automatically picks JDK 17, results may differ or compilation may fail.

Record:

```bash
java -version
javac -version
```

Gradle:

```bash
./gradlew --version
```

Maven:

```bash
mvn -version
```

Commit the wrapper and use `./gradlew`/`mvnw` rather than relying on globally installed versions. With Gradle Java toolchains, declare the appropriate language version. With Maven, configure compiler release and plugin versions explicitly.

### 6.1. Do Not Record Only the Shell's JDK

The Gradle daemon can run on one JVM while a Java toolchain uses another JDK to compile/test. Maven can run on a CI-selected JDK while the compiler plugin or toolchain configuration selects a different compiler. When diagnosing issues, record both the build tool's runtime JVM and the actual toolchain if they differ.

### 6.2. Pinning Dependencies

For repeatable pipelines, avoid uncontrolled dynamic versions like `1.+` or dependencies whose content mutates without version changes. Use explicit versions, appropriate dependency locking/verification, and managed repositories.

## 7. Collecting Test Reports with Gradle

The Gradle Java plugin uses the `Test` task and normally generates:

```text
build/reports/tests/test/index.html
build/test-results/test/TEST-*.xml
```

HTML reports are convenient for humans. XML reports suit CI platforms to ingest outcomes and display individual test cases.

Example configuration:

```kotlin
tasks.test {
    useJUnitPlatform()
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
```

After running:

```bash
./gradlew test
```

CI should upload both HTML and XML reports. In multi-module pipelines, reports may live in multiple corresponding `build/` directories; configure matching globs/paths so none are missed.

### 7.1. Separate Integration Tests

If the project has an `integrationTest` source set and separate task, enable reporting for that task:

```kotlin
tasks.withType<Test>().configureEach {
    reports {
        junitXml.required.set(true)
        html.required.set(true)
    }
}
```

This applies to configured `Test` tasks in the build. Confirm the integration test task is actually wired into a lifecycle like `check` or invoked directly in CI.

Do not upload only `build/test-results/test/**` if integration tests write reports to `build/test-results/integrationTest/**` or another directory.

### 7.2. Test Reports Still Need Uploading When Tests Fail

Test tasks normally return a non-zero exit code when tests fail. If the report upload step runs only on job success, the most valuable report is lost.

CI should have a post-step uploading reports configured to run even when the test step fails. Retain:

- XML reports.
- HTML reports.
- Console logs of test tasks.
- Service/container logs if integration tests use supporting services.
- Test retry or flaky test info if present.

## 8. Collecting Test Reports with Maven

Maven Surefire normally stores unit test reports in:

```text
target/surefire-reports/
```

Maven Failsafe normally stores integration test reports in:

```text
target/failsafe-reports/
```

XML files are named `TEST-*.xml`; text reports may also be generated depending on configuration. CI can parse XML to show total tests and pass/fail/error/skipped counts.

Example Surefire/Failsafe wired to lifecycle:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.2.5</version>
    </plugin>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.2.5</version>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
```

Run:

```bash
mvn clean verify
```

Surefire runs unit tests in the `test` phase; Failsafe runs `integration-test` and verifies results in the `verify` phase per configuration. Running only `mvn package` may not verify integration tests under Failsafe's lifecycle.

### 8.1. Multi-Module Maven

With multi-module projects, reports are usually generated inside each module's `target/`. CI needs to collect reports from all modules, e.g., an equivalent glob:

```text
**/target/surefire-reports/TEST-*.xml
**/target/failsafe-reports/TEST-*.xml
```

Verify whether the CI platform supports recursive globs and how it handles missing files. Do not let the upload step fail just because one module has no integration tests if that is valid; conversely, do not silently ignore missing reports from a module that ought to run tests.

## 9. Coverage and Static Analysis Reports

Test reports show which tests ran and their outcomes. Coverage reports show which code was executed during tests; static analysis reports catch code, style, or bug-pattern issues.

Report types can include:

- JaCoCo XML/HTML coverage.
- Checkstyle/PMD/SpotBugs reports.
- SonarQube or quality platform analyses.
- Dependency vulnerability reports.
- License compliance reports.
- SBOMs.

JaCoCo example with Gradle:

```kotlin
plugins {
    jacoco
}

tasks.test {
    finalizedBy(tasks.jacocoTestReport)
}

tasks.jacocoTestReport {
    dependsOn(tasks.test)
    reports {
        xml.required.set(true)
        html.required.set(true)
    }
}
```

CI can upload:

```text
build/reports/jacoco/test/html/**
build/reports/jacoco/test/jacocoTestReport.xml
```

Paths depend on task/configuration and plugin version. Check the project's actual outputs.

### 9.1. Quality Gates Must Be Explicit

A report can be generated without automatically failing the build when metrics violate thresholds. Configure quality gates in plugins or CI. For instance, if coverage is below threshold, the verification task must fail or CI must mark the gate failed.

Do not merely upload a report and consider it checked. Define which metrics are mandatory gates, what thresholds apply, and who owns handling exceptions.

## 10. Retaining Logs and Diagnosing Pipeline Failures

When a job fails, retain enough logs to identify the failing task and root cause. With Gradle:

```bash
./gradlew clean check build --stacktrace --info --console=plain
```

With Maven:

```bash
mvn clean verify -e
```

Only enable deep debugging (`--debug` or Maven `-X`) when needed because logs become huge and may contain URLs, paths, or sensitive info. Redact before uploading/sharing.

Retain:

- Full console logs.
- Test reports.
- Build profiles/scans if permitted.
- Dependency trees on resolution errors.
- Thread dumps if jobs hang.
- Service/container logs for integration tests.
- Exit codes and execution durations.

### 10.1. Uploading Reports on Job Failure

General logic:

```text
Run build/test command
        |
        +--> Exit 0: continue pipeline
        |
        +--> Exit non-zero: mark job failed
        |
        v
Always collect available logs and reports
        |
        v
Upload diagnostics
        |
        v
Stop downstream release/publish stages
```

Uploading reports after failure must not turn the pipeline from failed to succeeded. The evidence-collection step should preserve the original failure status.

## 11. Creating and Inspecting Artifacts

After verification, the pipeline builds the artifact to store. With Gradle:

```bash
./gradlew clean check build
```

JARs typically reside in `build/libs/`. With Maven:

```bash
mvn clean verify
```

JAR/WARs typically reside in `target/`.

Do not assume hardcoded filenames if versions, classifiers, or archive configurations change. Pipelines should obtain exact outputs from task/build metadata or confirmed naming conventions.

### 11.1. Inspecting Archive Contents

For JAR/WARs:

```bash
jar tf build/libs/order-service-2.4.0.jar
```

Check:

- Manifest and `Main-Class` if traditional executable JAR.
- Mandatory classes/resources.
- Dependency layout if fat JAR or distribution.
- Version metadata.
- Absence of temp files or secrets.

With Maven, substitute the path with the file in `target/`.

### 11.2. Smoke Testing Packaged Artifacts

Unit tests running against class outputs may miss missing resources or dependencies inside the JAR. If the application has a self-test:

```bash
java -jar build/libs/order-service-2.4.0.jar --self-test
```

If the application is a server, launch the process in a test environment, wait for the health endpoint to become ready, send requests, and shut down with a timeout. For WARs, deploy to a compatible servlet container and verify endpoints. For distribution ZIPs, extract into a temp directory and run the included script.

Smoke tests must run against the exact artifact that will be uploaded. Do not substitute IDE classpaths or other output directories.

## 12. Identifying Artifacts with Version and Build Metadata

Artifacts should be linked with:

- Project/module name.
- Release version.
- Classifier/extension if any.
- Source commit.
- CI run/build ID.
- JDK/build tool version.
- Dependency lock/verification state or SBOM.
- Checksum.

Example `build-info.properties` file might contain:

```properties
application=order-service
version=2.4.0
commit=a1b2c3d4e5f6
ci.run=18427
java.release=21
```

Embed only non-sensitive, stable metadata. Build IDs can change across two builds of the same commit; if byte-for-byte reproducibility is required, store build IDs in sidecar metadata/provenance rather than inside the artifact. If a project intentionally embeds the build ID, treat it as part of the output and do not expect two builds to produce identical bytes.

## 13. Checksums and Integrity Verification

After creating the artifact, compute SHA-256:

```bash
sha256sum build/libs/order-service-2.4.0.jar > order-service-2.4.0.jar.sha256
```

PowerShell:

```powershell
Get-FileHash .\build\libs\order-service-2.4.0.jar -Algorithm SHA256
```

When an artifact is downloaded in another job, recompute the hash and compare. If mismatched, halt publishing/deployment.

Checksums verify a file has not changed relative to the saved value. If an attacker can alter both the artifact and checksum in the same place, checksums do not prove provenance. For critical releases, use signatures and provenance verified via trusted identities/keys.

## 14. Provenance and SBOM

**Provenance** records how an artifact was created: source revision, builder, workflow, timestamps, parameters, and related details. It can be stored as an attestation following organizational standards/tools.

**SBOM** lists software components in an artifact or dependency graph. Common formats are CycloneDX or SPDX.

A release bundle might include:

```text
release-2.4.0/
├── order-service-2.4.0.jar
├── order-service-2.4.0.jar.sha256
├── sbom.cdx.json
├── provenance.json
├── test-summary.json
└── release-metadata.json
```

Filenames are illustrative. Organizations may store provenance/SBOM in artifact repositories, OCI registries, CI artifact storage, or dedicated attestation systems. Link them to the artifact's digest to avoid confusing one build's metadata with another file.

### 14.1. Do Not Fabricate Self-Asserted Provenance

A self-written JSON file saying `builder=trusted` does not prove a build is trustworthy. Provenance has value when generated by a trusted build/attestation system, with verifiable signatures or identities and accurately bound to the artifact's digest.

If no attestation system is in place yet, basic metadata such as commit, CI run, toolchain, checksum, and logs can still be stored; describe it as build metadata rather than calling it cryptographic proof.

## 15. Uploading Artifacts and Reports to CI Storage

CI platforms usually provide per-workflow-run artifact upload/download features. Distinguish:

- **CI artifact storage:** stores files from one pipeline run for downstream jobs to fetch or reviewers to inspect.
- **Package/artifact repository:** stores packages by coordinates/version for long-term consumer resolution.
- **Container registry:** stores images by tag/digest.

CI artifact storage fits transferring JARs and reports across jobs within the same workflow. Long-term releases should normally be published to an official repository/registry.

### 15.1. Storing Reports Separately from Packages

Reports can be stored as a separate CI artifact:

```text
ci-run-18427-reports.zip
  ├── unit-test-report/
  ├── integration-test-report/
  ├── coverage/
  └── build.log
```

And the package separately:

```text
order-service-2.4.0.jar
order-service-2.4.0.jar.sha256
```

Separating them allows setting different retention policies. Test reports/logs can be retained shorter or per investigation policy; release artifacts may need longer retention for rollback and audit.

### 15.2. Do Not Arbitrarily Upload the Entire Workspace

Upload only necessary files. Uploading an entire directory can accidentally expose:

- `settings.xml` or `gradle.properties` containing credentials.
- `.env` and secret files.
- Large caches.
- Temporary files and sensitive test data.
- Debug dumps not permitted for sharing.

Prefer an allowlist of report and artifact paths. Before uploading, verify no secrets exist in logs or config files.

## 16. Retention and Retrievability

A report has little long-term value if deleted before the team needs to investigate. A release artifact cannot be rolled back if the repository purged old versions.

Define retention by data type:

| Data | Retention Considerations |
|---|---|
| Pull request console logs | Per CI retention limits and debugging needs |
| Unit/integration test reports | Long enough to investigate failures and observe trends |
| Coverage/static analysis reports | Per quality tracking cycles |
| Build artifacts of unreleased commits | Per testing/review needs and storage capacity |
| Release artifacts | Per release, rollback, and audit policies |
| SBOM/provenance/signatures | Per product lifecycle and supply-chain requirements |
| Deployment records | Per operational/audit requirements |

No single retention period fits every organization. Define owners, storage quotas, access controls, and deletion/archival procedures. For release artifacts, avoid overwriting the same version and ensure exact contents remain retrievable.

## 17. Organizing Report Filenames and Directories

Report names should indicate module, test type, and build identity when CI collects reports from multiple modules.

Example:

```text
reports/
├── order-domain/
│   ├── unit-tests/
│   └── coverage/
├── order-service/
│   ├── unit-tests/
│   └── integration-tests/
└── build/
    ├── build.log
    └── dependency-report.txt
```

If CI uploads each job as a separate artifact, artifact names can include project, run ID, and data type, such as `order-service-18427-test-reports`. Avoid generic names like `reports.zip` if multiple jobs might overwrite them or make them hard to distinguish.

## 18. Gradle Pipeline Example: Build, Reports, Checksum, and Upload

The build command can be:

```bash
./gradlew clean check build --stacktrace --console=plain
```

After success, the pipeline locates the JAR, verifies the file, and generates a checksum:

```bash
test -s build/libs/order-service-2.4.0.jar
jar tf build/libs/order-service-2.4.0.jar > artifact-contents.txt
sha256sum build/libs/order-service-2.4.0.jar > artifact.sha256
```

The filenames above are examples; extract artifact names from actual build configuration or task output providers. If the build produces multiple classifiers/versions, pick the exact right file.

Reports can reside at:

```text
build/reports/tests/**
build/test-results/**
build/reports/jacoco/**
```

In CI, upload reports with an always-run condition, while publish/deploy steps run only when build and quality gates succeed.

### 18.1. Illustrative GitHub Actions Example

The snippet below illustrates a workflow using the Gradle Wrapper, saving test reports even on job failure, and uploading the JAR only after the build succeeds. Adjust JDK, artifact names, versions, retention, and action versions per the actual repository.

```yaml
name: Java CI

on:
  pull_request:
  push:
    branches: [main]

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - name: Record build identity
        run: |
          mkdir -p ci-metadata
          printf 'commit=%s\n' "$GITHUB_SHA" > ci-metadata/build-info.txt
          printf 'run_id=%s\n' "$GITHUB_RUN_ID" >> ci-metadata/build-info.txt
          java -version 2> ci-metadata/java-version.txt
          ./gradlew --version > ci-metadata/gradle-version.txt

      - name: Build and verify
        run: ./gradlew clean check build --stacktrace --console=plain

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports-${{ github.run_id }}
          path: |
            **/build/reports/tests/**
            **/build/test-results/**
            **/build/reports/jacoco/**
            ci-metadata/**
          if-no-files-found: warn
          retention-days: 14

      - name: Create artifact checksum
        if: success()
        run: |
          sha256sum build/libs/order-service-2.4.0.jar > artifact.sha256

      - name: Upload application artifact
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: order-service-${{ github.sha }}
          path: |
            build/libs/order-service-2.4.0.jar
            artifact.sha256
            ci-metadata/**
          retention-days: 30
```

This workflow illustrates saving reports even when the build fails. The JAR name is hardcoded for readability; in real projects synchronize with version and archive naming from build logic. If the build fails before creating the JAR, the checksum/package upload steps will not run. If needing to keep a partial artifact for debugging, separate it and clearly mark it as not a release candidate.

Do not grant publish credentials to this pull request job. Publish/release should be a separate job with appropriate permissions and approvals.

## 19. Maven Pipeline Example: Verify and Collect Reports

Standard build command:

```bash
mvn -B -ntp clean verify -e
```

`-B` enables batch mode suitable for CI; `-ntp` reduces transfer progress noise on supported Maven versions; `verify` runs the lifecycle through the verification phase. If the project uses Failsafe, integration tests run per plugin configuration.

Report paths:

```text
**/target/surefire-reports/**
**/target/failsafe-reports/**
**/target/site/jacoco/**
```

Create artifact checksum:

```bash
sha256sum target/order-service-2.4.0.jar > artifact.sha256
```

CI should upload test reports after the Maven command finishes even if the exit code is non-zero. Release artifacts are uploaded/published only when verification passes.

### 19.1. Maven Multi-Module

With multiple modules, artifacts may reside in multiple `target/` directories, as do test reports. Identify which module creates the release package and which modules only create library dependencies.

If a release consists of multiple JARs, store a release manifest/metadata listing each coordinate, checksum, and corresponding module. Do not merely upload the first file matched by a wildcard.

## 20. Splitting Build, Report, and Release Jobs

Large pipelines can be split into multiple jobs:

```text
                 +--------------------+
                 | Checkout + Build   |
                 +--------------------+
                           |
                           v
                 +--------------------+
                 | Unit/Integration   |
                 | Test + Analysis    |
                 +--------------------+
                           |
                           v
                 +--------------------+
                 | Package + Verify   |
                 +--------------------+
                           |
                           v
                 +--------------------+
                 | Store Artifact     |
                 | + Reports          |
                 +--------------------+
                           |
                     approval/gate
                           |
                           v
                 +--------------------+
                 | Promote / Deploy   |
                 +--------------------+
```

When splitting jobs, transfer the exact files across jobs. The deploy job should not check out source and rebuild if the goal is deploying the already-tested artifact.

### 20.1. Identifying Artifacts Across Jobs

Do not use a generic "latest artifact" if multiple pipelines can run concurrently. Use:

- CI run ID.
- Commit SHA.
- Artifact name/version.
- Checksum or image digest.
- Repository coordinates.

Downstream jobs must fetch the artifact belonging to the exact upstream run. After downloading, verify the checksum before using it.

## 21. Build Once, Promote Many

If the same release progresses through test, staging, and production, build once and then promote that exact artifact.

```text
Build commit A
    |
    v
order-service-2.4.0.jar (SHA-256 = H)
    |
    +--> Deploy to test, verify H
    |
    +--> Deploy to staging, verify H
    |
    +--> Approve release
    |
    +--> Deploy to production, verify H
```

Environments receive their own configuration and secrets at runtime. Do not patch the JAR to embed production endpoints or rebuild a separate JAR for staging.

For containers, use image digests rather than relying solely on mutable tags. For Maven/Gradle artifacts, use immutable versions and checksums.

## 22. Binding Deployment Records to Artifacts

After deploying, record:

- Environment.
- Artifact name/version/digest.
- Source commit.
- CI run/build ID.
- Deployment timestamp.
- Workflow/job or release identity.
- Health/readiness/smoke check results.
- Approval/change reference if applicable.

Example deployment record:

```json
{
  "application": "order-service",
  "environment": "staging",
  "version": "2.4.0",
  "commit": "a1b2c3d4e5f6",
  "ciRun": "18427",
  "artifact": "order-service-2.4.0.jar",
  "sha256": "7f9e...",
  "deploymentStatus": "succeeded"
}
```

The JSON above only illustrates the schema. Real data should be written to a deployment platform, release record, or audit system. Do not store it solely in logs without retention.

## 23. Protecting Reports and Artifacts

Reports and artifacts can also contain sensitive information:

- Test reports may contain test data or request/response values.
- Logs may print URLs, usernames, tokens, or configuration.
- Heap dumps/thread dumps may contain runtime data.
- Artifacts may accidentally package `.env`, private keys, or local files.
- SBOM/provenance may disclose internal dependencies and build environment info.

Safeguards:

- Upload only necessary files.
- Inspect logs before broad sharing.
- Redact secrets at the source and revoke tokens if exposed.
- Restrict read permissions on artifacts/reports.
- Set appropriate retention.
- Do not grant publish permissions to jobs running untrusted code.
- Use HTTPS, repository access control, and audit logs.
- Do not rely on log masking as the sole protection for secrets.

## 24. Handling Pipeline Failures

A failed pipeline should still produce a useful diagnostic bundle. However, the report upload step must never turn the job green again or let downstream deployments continue.

Common policy:

| Result | Upload Reports/Logs | Upload Release Artifact | Deploy |
|---|---|---|---|
| Compile fails | Yes, if logs exist | No | No |
| Unit test fails | Yes | No, unless partial artifact explicitly marked | No |
| Integration test fails | Yes | Do not release | No |
| Static analysis gate fails | Yes | Per policy; do not promote | No |
| Package fails | Yes | No | No |
| Artifact verification fails | Yes | Not a release candidate | No |
| All gates pass | Yes | Yes | Possible after approval |

If wanting to retain an artifact created prior to test failure for debugging, store it in a separate area, mark it `failed` or `non-release`, and prevent downstream release jobs from accidentally selecting it.

## 25. Test Status and Reports Must Reflect Actual Results

Do not infer "tests passed" just because a job exited 0 if test tasks were skipped or expected reports were not produced.

Verify:

- Count of discovered and executed tests.
- Pass/fail/error/skipped counts.
- Whether any test suite did not run.
- Whether integration tests were invoked in the lifecycle.
- Whether retries are masking flaky tests.
- Whether reports carry matching timestamps/build identities.
- Whether CI imported XML reports successfully.

If a module has no tests, an absent report may be valid. Yet for modules required to have tests, missing reports must be investigated or fail the quality gate.

## 26. Reproducibility and Build Comparability

When wanting to compare artifacts across builds, control:

- Wrapper/build tool and JDK.
- Plugin/dependency versions.
- Repositories and dependency locking.
- Timestamps and file order inside archives.
- Locale/timezone/encoding/line endings.
- Generated resources and absolute paths.
- Environment variables affecting output.

Gradle archive tasks can normalize timestamps and file order. Compatible Maven plugins can use `project.build.outputTimestamp`. These settings help produce more deterministic artifacts.

However, build-once/promotion does not require rebuilding in every environment to compare checksums. It requires preserving the built artifact unchanged. Reproducible builds add a layer allowing an independent party to recreate the artifact from the same inputs.

## 27. Tracking Pipeline Performance and Reliability

Beyond pass/fail status, record metrics:

- Total pipeline duration.
- Queue time and job duration.
- Compile/test/package task durations.
- Cache hit/miss rates.
- Test counts and failure rates.
- Flaky test/retry counts.
- Artifact sizes.
- Report upload/download durations.
- Build success rate by branch/repository.
- Time from commit to ready artifact.

Metrics help identify where pipelines are slow and whether they are stable. Do not optimize by removing quality gates to cut duration; optimize tasks, caching, test isolation, or job splitting while keeping the build contract intact.

## 28. Directory Structure for Storing Release Evidence

Example of a release evidence package:

```text
release-evidence/
└── order-service/2.4.0/
    ├── artifact/
    │   ├── order-service-2.4.0.jar
    │   └── order-service-2.4.0.jar.sha256
    ├── reports/
    │   ├── unit-tests/
    │   ├── integration-tests/
    │   ├── coverage/
    │   └── static-analysis/
    ├── metadata/
    │   ├── build-info.json
    │   ├── sbom.cdx.json
    │   └── provenance.json
    └── deployment/
        ├── staging.json
        └── production.json
```

This is a logical organization; files can live across multiple different systems. What matters is linking every file by version, run ID, and digest.

## 29. Traceable CI Design Checklist

### Source and Environment

- [ ] Record commit SHA, branch/tag, and CI run ID.
- [ ] Use Gradle/Maven Wrapper.
- [ ] Record runtime JDK and toolchain/compiler version.
- [ ] Pin plugins/dependencies and repository policies.
- [ ] Record build parameters affecting outputs.

### Tests and Reports

- [ ] Unit tests run and produce XML/HTML reports.
- [ ] Integration tests are wired into the right lifecycle/tasks.
- [ ] Coverage/static analysis reports are produced if required by the project.
- [ ] Reports are uploaded even when the job fails.
- [ ] Upload steps do not mask the original failure status.
- [ ] Reports can be traced back to commit and run ID.

### Artifacts

- [ ] Artifacts are built after mandatory verifications.
- [ ] Archive/manifest/resource contents are inspected.
- [ ] Smoke tests run on the packaged artifact if appropriate.
- [ ] Versions and checksums/digests exist.
- [ ] Artifacts are stored with retention and access control.
- [ ] Deploy jobs download the exact artifact from a verified build run.
- [ ] Artifacts are not rebuilt or altered separately per environment.

### Supply Chain and Operations

- [ ] SBOM/provenance/signatures exist per requirements.
- [ ] Credentials are scoped by job/environment.
- [ ] Logs/reports/artifacts do not leak secrets.
- [ ] Deployment records store version/digest and health results.
- [ ] Retention and rollback procedures exist.
- [ ] Metrics exist for duration, cache, and failure rates.

## 30. Common Mistakes

| Design Mistake | Consequence | Fix |
|---|---|---|
| Saving only job status | Cannot tell which test failed or which task errored | Upload console logs and test reports |
| Uploading reports only on job success | Losing reports of failed runs needing investigation | Use post-steps that always run after failure |
| Saving only JAR without commit/run ID | Cannot trace back to source and build run | Bind artifact to commit and CI run |
| Uploading entire workspace | Risk exposing secrets/caches/personal files | Use allowlists for artifact/report paths |
| Testing only class outputs | Missing manifest/resource/dependency bugs | Smoke test the generated package |
| Deploying artifact from another job unchecked | Risk grabbing wrong file or tampered file | Use run ID/digest and verify checksum |
| Using `latest` tag for releases | Artifact contents can be overwritten | Use immutable versions or digests |
| Rebuilding in staging/production | Artifact may differ from tested build | Build once, promote exact artifact |
| Uploading reports without enforcing quality gates | Report shows warnings yet pipeline stays green | Configure task/quality gates to fail at threshold |
| Skipped tests yet job passes | Missing verification goes unnoticed | Verify test counts and report expectations |
| No retention policy | Reports/artifacts vanish too early or storage grows unchecked | Set retention by data type |
| Provenance is merely self-declared file | Does not prove origin | Use trusted attestation/signatures and identity |

## 31. Implementation Roadmap from Minimal to Complete

There is no need to introduce every supply-chain system at once. Pipelines can evolve incrementally:

1. **Basic level:** checkout, wrapper, build/test, and retain console logs.
2. **Reporting:** upload JUnit XML/HTML and coverage/static analysis reports.
3. **Artifacts:** produce JAR/WAR/distributions, inspect archives, and store files.
4. **Traceability:** attach commit SHA, CI run ID, version, and checksums.
5. **Artifact testing:** run smoke tests on the packaged artifact.
6. **Repositories:** publish immutable versions and verify re-fetching via consumers.
7. **Supply chain:** generate SBOM, provenance, and signatures.
8. **Promotion:** deploy the same digest across staging/production and save deployment records.
9. **Governance:** establish retention, approvals, access control, and rollback policies.

After each level, confirm the pipeline still preserves failure statuses properly, reports remain readable, and artifacts are not altered unexpectedly.

## 32. Key Principles to Remember

- CI must store logs, reports, artifacts, and metadata; each serves a distinct role.
- Bind every output to a commit SHA and CI run/build ID.
- Use wrappers and controlled toolchains; record actual versions.
- Gradle typically stores test reports under `build/reports/tests/` and `build/test-results/`; Maven Surefire/Failsafe typically stores them under `target/surefire-reports/` and `target/failsafe-reports/`.
- Upload reports even when builds/tests fail, without letting upload steps mask failure status.
- Artifacts may be released only after quality gates and appropriate package checks pass.
- Inspect archives and run smoke tests on the exact packaged artifact.
- Compute checksums/digests, store SBOM/provenance/signatures as required, and bind them to the artifact.
- Downstream jobs must download the exact artifact of a verified build run; never use `latest` or rebuild per environment.
- Store deployment records containing version/digest, environment, and health results.
- Enforce retention, access permissions, and redaction for reports/logs/artifacts.
- Track pipeline durations, caching, test failures, and retries to improve without dropping quality gates.

A CI pipeline that retains reports and traceable artifacts turns build outputs into auditable evidence. When source revision, environment, test reports, artifact digests, and deployment records are clearly linked, the team can explain precisely which product was verified, which product was released, and where to roll back when incidents occur.
