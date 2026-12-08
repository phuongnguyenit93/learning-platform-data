# Saving Test Reports, Logs, and Checksums for Traceability

A CI build does not merely produce a JAR, WAR, or container image. It also produces evidence showing which source code was built, which tests ran, where failures occurred, and whether the final artifact remained intact after storage or transfer to another environment.

Three types of data typically need saving alongside each build:

- **Test reports:** show which tests were discovered, executed, failed, skipped, or not run.
- **Build logs:** record commands, tasks, phases, messages, errors, and execution context.
- **Checksums:** cryptographic fingerprints of artifacts or evidence bundles, helping detect content tampering or corruption during storage and transfer.

Keeping only artifacts without saving reports and logs lets the team see which files were built, yet makes it hard to explain why a build failed or assess test quality. Keeping only logs without recording checksums makes it hard to confirm whether a deployed file is the exact artifact produced and verified.

Proper archival supports incident investigation, comparing builds, tracing released artifacts back to origin, audits, and reproducing failures. Stored contents should tie to a unique build identifier with clear paths, suitable retention periods, and secure access controls.

## 1. What Constitutes Evidence of a Build?

A build can produce several groups of outputs:

| Data Group | Examples | Question Answered |
| --- | --- | --- |
| Artifact | JAR, WAR, ZIP, container image | Which product was produced? |
| Test report | JUnit XML, HTML report | Which tests ran and what were the outcomes? |
| Log | Console output, `build.log`, test logs | Which steps did the build perform and where did errors occur? |
| Checksum | SHA-256 file, checksum manifest | Was the artifact content altered? |
| Build metadata | Commit, branch, build ID, JDK, Gradle/Maven version | From which inputs and environment was the artifact built? |
| Dependency evidence | Dependency tree, lockfile, resolved versions | Which libraries did the build use? |

Not every project needs to save every type of data on every run. However, for release-capable CI, keep at minimum artifacts, test reports, logs, and checksums linked to the same build ID.

### Distinguishing Logs, Reports, and Checksums

- Logs are records of events and messages emitted during execution.
- Reports are structured data produced by test tools summarizing test cases, statuses, and durations.
- Checksums are values computed from a file's raw bytes; they do not explain file contents or why a build succeeded or failed.

These data types complement one another. An XML report shows which test failed; logs can hold stack traces and environment details; checksums confirm the analyzed or deployed artifact is the exact file that was built.

## 2. Tying All Outputs to a Single Build ID

Each CI run should have a unique identifier, such as:

    project-api/
      2026-11-13/
        build-1842/
          metadata/
            build-info.txt
            dependency-tree.txt
          reports/
            unit-tests/
            integration-tests/
          logs/
            build.log
          artifacts/
            application.jar
            SHA256SUMS

Actual folder names depend on the CI platform. You can use build number, pipeline ID, run ID, or a combination of commit and attempt.

Do not use generic names like `latest` or `test-report.xml` as the sole storage location, because subsequent builds can overwrite prior build evidence. Build-ID-scoped naming helps:

- Link reports, logs, and artifacts to the exact run.
- Keep retry results separate.
- Compare builds across different commits.
- Trace deployed files later on.
- Prevent multiple jobs from overwriting the same path.

If a pipeline has multiple jobs or matrices by JDK, OS, module, or architecture, include those attributes in names or metadata. For example, `build-1842-jdk21-linux` and `build-1842-jdk17-windows` need separate reports and logs.

## 3. Saving Test Reports to Know Exactly Which Tests Ran

Test reports help teams answer:

- How many tests were discovered?
- How many tests passed, failed, errored, or were skipped?
- Which tests failed and what were their stack traces?
- In which module or suite did tests run?
- How long did each test take?
- Were any tests omitted due to filters, skips, or broken discovery?

Structured reports are usually preferred because CI can parse and render results automatically. JUnit XML is a common interchange format, even though many non-JUnit frameworks can export reports in this format too.

HTML reports are convenient for human reading, while XML suits CI, aggregators, and automated analysis. Save both when storage costs allow.

## 4. Maven Surefire Report Paths

Maven Surefire runs unit tests during the `test` phase. Default reports are typically written to:

    target/surefire-reports/

This directory usually contains:

- XML files per test class or suite.
- TXT files with result summaries and failure details.
- Auxiliary data depending on plugin version and configuration.

Example:

    target/
      surefire-reports/
        TEST-com.example.OrderServiceTest.xml
        com.example.OrderServiceTest.txt

In multi-module projects, each module typically has its own `target` directory:

    api/target/surefire-reports/
    service/target/surefire-reports/
    web/target/surefire-reports/

When uploading reports in CI, collect from all required modules. Uploading only `target/surefire-reports` at the root can miss submodule reports.

### Configuring Surefire

Example plugin configuration:

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
                <configuration>
                    <reportsDirectory>
                        ${project.build.directory}/surefire-reports
                    </reportsDirectory>
                    <trimStackTrace>false</trimStackTrace>
                </configuration>
            </plugin>
        </plugins>
    </build>

`reportsDirectory` specifies where the plugin writes reports. `trimStackTrace=false` preserves fuller stack traces in reports, which helps when investigating errors. Actual configuration must be compatible with your project's plugin version.

### Saving Reports When Tests Fail

Surefire generally writes reports even when tests fail and exits Maven with an error code. The pipeline needs a report upload step that executes even when the test step returns a failure.

Do not add options forcing the build to succeed solely so reports can upload. Preserve the failure exit code so CI accurately reflects test status; configure the artifact archival step using the CI platform's `always`/`finally` condition.

## 5. Maven Failsafe Report Paths

Maven Failsafe typically runs integration tests during the `integration-test` and `verify` phases. Default reports usually reside at:

    target/failsafe-reports/

Example:

    target/
      failsafe-reports/
        TEST-com.example.OrderApiIT.xml
        com.example.OrderApiIT.txt

Do not merge Surefire and Failsafe reports in a way that loses the distinction between test types. Unit tests and integration tests differ in goals, environments, durations, and failure handling.

You can store them separately:

    reports/unit-tests/
    reports/integration-tests/

In multi-module builds, preserve module names to prevent overwriting identically named reports.

### Running Up to the Right Phase

The command:

    mvn test

runs unit tests bound to the `test` phase, but does not necessarily run Failsafe integration tests.

The command:

    mvn verify

progresses through the `integration-test` and `verify` phases, making it the appropriate command when configured integration tests must run.

If invoking only `compile` or `package` with custom configurations, verify that plugins and phases actually execute. Missing reports may mean tests were never requested to run, rather than an artifact upload failure.

## 6. Test Reports in Gradle

With the Java Plugin, Gradle's `Test` task typically creates:

    build/reports/tests/test/
    build/test-results/test/

Where:

- `build/reports/tests/test/index.html` is the standard default HTML report.
- `build/test-results/test/` contains XML results and related data.

If the project has multiple modules:

    api/build/reports/tests/test/
    service/build/reports/tests/test/
    web/build/reports/tests/test/

Test tasks can be configured individually for unit, integration, or other suites, so output directory names may vary. Check the task path and `reports` configuration of each suite.

### Configuring HTML and JUnit XML

Example with Gradle Kotlin DSL:

    tasks.withType<Test>().configureEach {
        reports {
            junitXml.required.set(true)
            html.required.set(true)
        }
        testLogging {
            events("passed", "skipped", "failed")
            exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
        }
    }

With Groovy DSL:

    tasks.withType(Test).configureEach {
        reports {
            junitXml.required = true
            html.required = true
        }
        testLogging {
            events "passed", "skipped", "failed"
            exceptionFormat "full"
        }
    }

Exact syntax can vary across Gradle versions. Check documentation for your Gradle Wrapper version if `reports` or `testLogging` APIs change.

### Multiple Test Tasks

A project might define tasks:

    test
    integrationTest
    functionalTest

Each task can have its own results and report directory. When uploading, preserve suite and module names:

    reports/
      app/
        unit/
        integration/
      domain/
        unit/

Do not flatten all XML files into one directory if filename collisions are possible. Keeping module/task structure helps CI and investigators identify report origins.

## 7. Checking Test Counts and Statuses

The existence of a report does not guarantee tests ran. A report might be created with zero tests, all tests skipped, or stale reports leftover from an earlier build.

When collecting results, record or aggregate at least:

- `tests`: total reported test cases.
- `failures`: failed assertions.
- `errors`: execution errors or exceptions.
- `skipped`: unexecuted tests.
- Total duration and per-test/suite duration if available.

In JUnit XML, these numbers typically sit in attributes of `<testsuite>` or `<testsuites>`. CI can parse XML to summarize results, taking care not to double-count if the same test appears across multiple reports or retries.

### Skipped Tests vs. Undiscovered Tests

These two cases are distinct:

- Discovered tests that were skipped may have reasons such as `@Disabled`, assumptions, or environment conditions.
- Zero discovered tests may stem from wrong source directories, naming patterns, engines, filters, or tasks.

Save original reports and logs to tell them apart. Do not record solely a combined pass/fail count while discarding other states.

### Stale Reports

If a build does not run tests, old report directories might still exist. On upload, CI might accidentally archive reports from an earlier run.

To avoid confusion:

- Use a clean workspace or clean outputs of the targeted modules before running when appropriate.
- Record report generation timestamps.
- Tie reports to build ID and commit.
- Never share a common artifact directory across multiple jobs.
- Check logs to confirm the test task ran in the current execution.

## 8. Saving Build Logs

Build logs record the execution flow. They can contain:

- Invoked build commands and tasks/phases.
- JDK, Gradle/Maven, and plugin versions.
- Dependency resolution or repository messages.
- Compiler and annotation processor diagnostics.
- Test results and stack traces.
- Deprecation or configuration warnings.
- System errors, timeouts, OOMs, or network failures.
- Final exit code.

CI normally retains default console output, yet keeping a dedicated log file as an artifact helps if logs must outlive job UI retention.

### Maven: CI-Readable Logs

Example:

    mvn -B -ntp clean verify

- `-B` enables batch mode, suitable for CI.
- `-ntp` disables download transfer progress bars, keeping logs clean.
- `clean verify` executes lifecycle phases from `clean` through `verify`.

You can tee stdout/stderr to a file depending on shell and CI runner. On PowerShell:

    mvn -B -ntp clean verify *>&1 |
        Tee-Object -FilePath build.log

`Tee-Object` both displays logs and writes to `build.log`. Check how the PowerShell pipeline handles exit codes so saving logs never drops Maven's failure status. In CI, prefer the runner's standard log capture mechanism if it preserves stdout, stderr, and exit codes.

### Gradle: Stable Logs for CI

Example:

    ./gradlew clean build --console=plain --stacktrace

- `--console=plain` avoids interactive console UI and keeps logs readable/archivable.
- `--stacktrace` prints stack traces on failures.
- `--info` adds diagnostic detail.
- `--debug` produces verbose logs that may contain sensitive data or internal URLs.

Enable debug mode only when necessary and audit contents before storing where broad audiences can access them.

### Never Lose Exit Codes When Capturing Logs

A common mistake is piping output to capture logs while inadvertently letting CI see only the exit code of the file-writing command instead of the build tool.

For example, in some shells:

    mvn verify | tee build.log

can prevent the pipeline status from reflecting Maven's exit code unless `pipefail` is enabled or handled explicitly.

Use the CI system's native output capture or configure shells to preserve the build command's exit code. Saving logs must never turn a failed build into a passing one.

## 9. Log Verbosity Levels

Debug-level logs are not always needed.

| Log Level | When Appropriate | Notes |
| --- | --- | --- |
| Lifecycle/default | Normal builds | Sufficient for status and common errors |
| Info | Investigating tasks, dependencies, or config | More detail while remaining readable |
| Debug | Investigating hard-to-reproduce bugs | May contain paths, URLs, properties, or sensitive data |
| Full stack trace | Analyzing exceptions | Preserves helpful causes and stack frames |

Save default logs for every build and raise verbosity only during investigations or in dedicated diagnostic jobs. If debug logs are archived, restrict access permissions and retention periods.

Never print all environment variables, `settings.xml`, credential stores, or secrets into logs. CI platforms often support secret masking yet cannot guarantee catching every encoding or transformation. Build scripts must avoid echoing tokens, passwords, private keys, and URLs containing credentials.

## 10. Saving Test Logs Separately from Build Logs

Build logs show that the test task ran and overall results. Test reports provide structured test case outcomes. Certain frameworks or test harnesses produce their own logs, such as:

- Test JVM fork logs.
- Application startup logs during integration tests.
- Container or test service logs.
- UI test browser/driver logs.
- Temporary server or database logs.

If these logs are needed for investigation, configure them to write into a clearly named artifact directory tied to the test suite. Avoid writing everything into one shared file, as parallel tests can interleave lines and scramble event order.

When tests run in parallel, each worker may need its own log file or structured logging tagged with thread/process IDs. Record timestamps in a consistent format and keep timezone or UTC details in metadata for cross-machine comparisons.

## 11. What Is a Checksum?

A cryptographic checksum is a value computed from a file's byte contents using a hash algorithm. With SHA-256, identical inputs yield the same digest; changing even a single byte produces a different digest with practically negligible collision probability.

Example:

    SHA256(application.jar) = 8f...a2

Checksums can be used to:

- Verify a downloaded artifact matches the built file.
- Detect file corruption or tampering during copying.
- Compare artifacts across two environments.
- Confirm deployed files match approved artifacts.
- Build a checksum catalog for multiple artifacts.

SHA-256 is a common choice. Do not use MD5 or SHA-1 for integrity protection against intentional tampering, as those algorithms are no longer suitable for that purpose.

### Checksums Are Not Digital Signatures

A checksum only proves bytes match a known digest. If an attacker can swap both the artifact and an unprotected checksum file, the checksum does not prove a trusted release origin.

To authenticate release origin, you may need digital signatures, signed provenance/attestations, or storing checksums in an access-controlled metadata system with immutable history.

## 12. Generating SHA-256 Checksums on Linux and macOS

After the artifact has been finalized:

    sha256sum application.jar

Example output:

    8f2c...a2  application.jar

Write the result to a file:

    sha256sum application.jar > SHA256SUMS

For multiple artifacts:

    sha256sum artifacts/*.jar > SHA256SUMS

Verify later:

    sha256sum -c SHA256SUMS

If contents match, the tool reports `OK`. If the file changed or is missing, verification fails.

On macOS, you can use:

    shasum -a 256 application.jar
    shasum -a 256 application.jar > SHA256SUMS
    shasum -a 256 -c SHA256SUMS

Generate checksums only after all final repackaging, signing, or artifact modifications complete. Computing checksums before modifying a JAR or repackaging makes the digest stale relative to the final file.

## 13. Generating and Verifying Checksums on Windows

PowerShell provides `Get-FileHash`:

    Get-FileHash -Algorithm SHA256 -LiteralPath '.\artifacts\application.jar'

To write a simple manifest:

    $hash = Get-FileHash -Algorithm SHA256 -LiteralPath '.\artifacts\application.jar'
    "$($hash.Hash)  application.jar" |
        Set-Content -Encoding ascii '.\artifacts\SHA256SUMS'

Verify later:

    $expected = (Get-Content -LiteralPath '.\artifacts\SHA256SUMS').Split(' ')[0]
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath '.\artifacts\application.jar').Hash
    if ($expected -ne $actual) {
        throw 'SHA-256 checksum mismatch'
    }

For multiple files, build a manifest using stable relative paths and verify every line. Never put absolute workspace paths into manifests if artifacts will be downloaded or verified on another machine.

PowerShell can also export metadata objects as JSON or CSV if an artifact catalog is needed, yet checksums must always be computed over raw file bytes rather than filenames or metadata.

## 14. Artifact and Checksum Manifests

A manifest tells recipients which files belong to a build and their corresponding digests.

Example:

    algorithm: SHA-256
    buildId: 1842
    commit: 7f3c2a1
    artifacts:
      - path: application.jar
        sizeBytes: 482193
        checksum: 8f2c...a2
      - path: application-sources.jar
        sizeBytes: 182044
        checksum: 6a10...9b

This structure is illustrative; use JSON, YAML, or your organization's standard manifest format. Record:

- Artifact name and relative path.
- Size in bytes.
- Hash algorithm.
- Digest.
- Build ID and commit.
- Creation timestamp.
- JDK and build tool versions if needed.

Do not embed a manifest's own checksum inside the manifest in a self-referential loop. To protect the manifest itself, sign it or store its digest in external metadata.

## 15. When Are Checksums Needed for Reports and Logs?

Normally, checksums matter most for released or deployed artifacts. However, a CI evidence bundle can also be compressed into an archive:

    evidence-build-1842.zip

You can generate a checksum for the archive:

    sha256sum evidence-build-1842.zip > evidence-build-1842.zip.sha256

This confirms downloaded report/log bundles were not altered. For individual reports/logs, checksums are generally needed only for audit requirements, immutable archiving, or multi-system transfers.

If reports and logs contain sensitive data, computing checksums does not make them more secure. Access control, encryption at rest/in transit, and retention still apply.

## 16. Generating Artifacts and Checksums in the Right Order

Operation order matters. A pipeline can be structured as:

    Build and test
         |
         v
    Create artifact
         |
         v
    Repackage / sign / finalize
         |
         v
    Inspect final artifact
         |
         v
    Compute SHA-256
         |
         v
    Create manifest and metadata
         |
         v
    Store artifact + reports + logs + checksums
         |
         v
    Verify on download or deployment

If signing artifacts, agree on whether checksums are computed before or after signing. Normally, checksums for the final distributed file should be computed after all final modifications. If both unsigned and signed files exist, record separate digests for each.

Never modify an artifact after its checksum is created. Any copy, compression, or transformation that alters bytes requires computing a fresh checksum on the final output file.

## 17. Generic Maven Pipeline Example

A Maven pipeline can perform:

1. Check out the exact commit.
2. Record build metadata.
3. Run Maven `verify` and save console logs.
4. Collect Surefire/Failsafe reports even when tests fail.
5. If the build succeeds, collect artifacts.
6. Compute checksums for artifacts.
7. Upload reports, logs, artifacts, and checksums tagged with the build ID.

Build command:

    mvn -B -ntp clean verify

Outputs to store:

    target/surefire-reports/**
    target/failsafe-reports/**
    **/target/surefire-reports/**
    **/target/failsafe-reports/**
    **/target/*.jar
    **/target/*.war
    build.log

In multi-module builds, globs must match repository structure and avoid uploading unnecessary intermediate artifacts. You can create a dedicated evidence folder to copy only the needed files before uploading.

### PowerShell Example for Collecting Evidence

    New-Item -ItemType Directory -Force -Path 'evidence\reports' | Out-Null
    New-Item -ItemType Directory -Force -Path 'evidence\artifacts' | Out-Null
    Get-ChildItem -Path . -Directory -Recurse -Filter surefire-reports |
        ForEach-Object {
            Copy-Item -Path $_.FullName -Destination 'evidence\reports' -Recurse -Force
        }

This snippet illustrates collecting reports; in real projects, preserve module names to avoid overwriting identically named directories. Also handle Failsafe reports and copy only final deliverable artifacts.

If Maven fails on tests, report/log upload steps must still run. Release artifacts may not exist or must not be published; the pipeline should clearly distinguish diagnostic evidence from release-eligible artifacts.

## 18. Generic Gradle Pipeline Example

Command:

    ./gradlew clean build --console=plain --stacktrace

Outputs typically needing storage:

    **/build/reports/tests/**
    **/build/test-results/**
    **/build/libs/*.jar
    build.log

In multi-project builds, collect reports from all required modules or suites. When a test task fails, Gradle still generally writes reports for executed tests. Upload steps must run even when the build command returns a non-zero exit code.

### PowerShell Example for Collecting Reports

    New-Item -ItemType Directory -Force -Path 'evidence\reports' | Out-Null
    Get-ChildItem -Path . -Directory -Recurse -Filter test-results |
        ForEach-Object {
            $destination = Join-Path 'evidence\reports' $_.Parent.Name
            Copy-Item -Path $_.FullName -Destination $destination -Recurse -Force
        }

This is a basic example; if multiple projects share names, use full project paths or task names to prevent collisions. HTML reports should also be copied if human-readable copies are desired.

## 19. Uploading Artifacts Even When Builds Fail

A common CI mistake is running uploads only when builds succeed. When tests fail, the pipeline stops before saving reports and logs, losing the most critical evidence.

Separate:

- Build/test step: preserves accurate exit code.
- Evidence collection and upload step: runs unconditionally after the build step, even on failure or cancellation if supported by the platform.
- Publish/deploy step: runs only when mandatory gates pass.

### GitHub Actions Example

    - name: Build and test
      run: ./gradlew clean build --console=plain --stacktrace

    - name: Upload test reports and logs
      if: always()
      uses: actions/upload-artifact@v4
      with:
        name: evidence-${{ github.run_id }}-${{ github.run_attempt }}
        path: |
          **/build/reports/tests/**
          **/build/test-results/**
          build.log
        if-no-files-found: warn

The `always()` condition lets the upload step run after the previous step fails. Artifact names include run ID and attempt to avoid collisions across re-runs.

This example illustrates structure only; verify globs, working directories, and action versions against your repository. If build logs are not written to `build.log`, add a log-capture step or rely on the platform's console logs.

### GitLab CI Example

    build_and_test:
      script:
        - ./gradlew clean build --console=plain --stacktrace
      artifacts:
        when: always
        paths:
          - '**/build/reports/tests/'
          - '**/build/test-results/'
          - build.log
        reports:
          junit:
            - '**/build/test-results/test/*.xml'

`when: always` retains artifacts even when the job fails. `reports:junit` lets GitLab render test reports if XML matches format and paths. Adjust paths to match actual module layout.

### Never Mask Errors Just to Upload

Never write:

    ./gradlew build || true

just to let the pipeline keep running to the upload step. That erases the build's failed status unless another check restores the exit code.

Let build/test fail normally, use an `always` condition for evidence uploads, and keep publish/deploy in a branch that runs only when builds pass.

## 20. Separating Test Evidence from Release Artifacts

Not every saved file is eligible for release.

Example:

    evidence/
      reports/
      logs/
      metadata/
      dependency/
    release/
      application.jar
      SHA256SUMS
      provenance.json

Reports, logs, and dependency trees are evidence of the build process. Release artifacts are distributed products. They can live in the same build record while distinguishing type, access permissions, and retention.

When tests fail, reports and logs still need saving for investigation, yet artifacts are not necessarily eligible for publishing. Pipelines must explicitly surface:

- Build/test status.
- Whether the artifact was generated.
- Whether the artifact is approved for release.
- Evidence upload status.

Never treat successful upload as proof of a successful build.

## 21. Build Metadata for Origin Traceability

Reports and logs become far more useful when linked with metadata:

- Build ID, pipeline ID, and attempt.
- Repository URL or project name.
- Commit SHA and branch/tag.
- Start/end timestamps.
- Triggering user or system if policy permits.
- Runner OS and architecture.
- JDK version.
- Gradle/Maven Wrapper version.
- Build command and tasks/phases.
- Significant profiles or build properties.
- Test status.
- Artifact name and checksum.

Example `build-info.txt`:

    buildId=1842
    commit=7f3c2a1
    branch=main
    javaVersion=21
    buildTool=Gradle 8.x
    command=./gradlew clean build
    testStatus=PASSED
    artifact=application.jar
    checksumAlgorithm=SHA-256

Never write credentials, tokens, private keys, session cookies, or unnecessary personal data into metadata.

## 22. Saving Dependency Evidence

When investigating post-release bugs, knowing only the commit and JAR may not suffice. Dependency graphs reveal the exact libraries and versions used by the build.

Maven:

    mvn dependency:tree -DoutputFile=dependency-tree.txt
    mvn help:effective-pom -Doutput=effective-pom.xml

Gradle:

    ./gradlew dependencies --configuration runtimeClasspath
    ./gradlew dependencies --configuration testRuntimeClasspath

You can store:

- Dependency trees for compile/runtime/test configurations.
- Gradle lockfiles if the project uses dependency locking.
- Maven effective POM or BOM/version management details.
- Version catalogs and plugin versions.

Tie these files to the same build ID and commit. They explain why a machine chose a specific version or variant.

You do not need to upload the entire dependency cache or local repository for every build. Those can be huge, contain unrelated data, and remain hard to audit. Usually it is better to save dependency reports and key metadata rather than entire caches.

## 23. Protecting Logs and Reports from Leaking Secrets

Logs and reports may contain:

- Internal repository URLs.
- Workspace paths and hostnames.
- Usernames or environment details.
- Integration test request/response payloads.
- Tokens or passwords accidentally printed by build scripts.
- Sample data holding personal information.
- Stack traces revealing internal system details.

Before storing in broadly accessible locations, apply:

- Secret masking in CI.
- No echoing credentials or entire environments.
- No indefinite debug logging.
- Dummy or anonymized data for tests.
- Restricted read permissions on sensitive reports/logs.
- Encryption at rest/in transit for artifacts if required by policy.
- Retention matched to sensitivity.

Never alter original reports in ways that falsify evidence. If redacted copies are needed, save a separate redacted version and restrict access to originals per security policy.

## 24. Retention and Long-Term Archival

Not all evidence needs identical retention durations.

| Data | Policy-Suggested Retention | Reason |
| --- | --- | --- |
| Routine build logs | Short to medium | Investigating recent failures |
| Test reports | Medium or per release lifecycle | Tracking test trends and regressions |
| Release artifacts | Per release/product policy | Rollback and redeployment capability |
| Release checksums and provenance | Long-term matching artifact | Origin tracing and integrity verification |
| Verbose debug logs | Short and access-controlled | May hold sensitive data and large volume |
| Security/compliance reports | Per organizational or regulatory rules | Audits and compliance evidence |

Exact retention spans must follow company policy, legal requirements, and storage costs. Never apply a single retention period blindly to every data category.

For critical releases, store artifacts, checksums, metadata, and test evidence in storage with longer retention than experimental builds. Use versioned or immutable-retention storage when evidence must be protected from overwrite or deletion.

## 25. Traceable Filenames and Directory Structures

Suggested layout:

    evidence/
      project-api/
        build-1842/
          metadata/
            build-info.json
            dependency-tree.txt
          reports/
            unit/
              module-api/
              module-service/
            integration/
              module-api/
          logs/
            build.log
            test-service.log
          artifacts/
            application.jar
            SHA256SUMS
            provenance.json

Folder names should include build ID or pipeline attempt. If the same job runs across multiple JDKs/OSes, add matrix dimensions into paths.

Avoid:

- Writing all reports into one flat directory.
- Using static filenames in shared storage.
- Overwriting old build artifacts with new builds.
- Overwriting initial run reports with retry reports.
- Saving only links to ephemeral workspaces that CI deletes.

## 26. Verifying Checksums When Downloading Artifacts

When artifacts are downloaded into staging or production environments, verify digests before deploying.

Linux:

    sha256sum -c SHA256SUMS

macOS:

    shasum -a 256 -c SHA256SUMS

Windows PowerShell:

    $expected = '8F2C...A2'
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath '.\application.jar').Hash
    if ($actual -ne $expected) {
        throw 'Artifact checksum verification failed'
    }

If the checksum does not match:

1. Halt deployment of that artifact.
2. Check whether the downloaded file was corrupted or truncated.
3. Confirm the manifest belongs to the exact build ID and artifact path.
4. Re-download from the trusted artifact store.
5. Inspect upload/download logs and storage write permissions.
6. Investigate potential tampering with the artifact or manifest.

Never update a manifest with the digest of an unverified file just to bypass errors. Confirm which artifact was actually built and approved.

## 27. Checksums, Signatures, and Provenance

These three concepts complement one another:

- **Checksum:** checks whether bytes match a known digest.
- **Digital signature:** authenticates that contents or metadata were signed by the holder of the corresponding signing key.
- **Build provenance/attestation:** describes which source, builder, workflow, and parameters produced the artifact.

A standalone checksum does not reveal who built an artifact. A signature confirms the signer without fully describing the build environment. Provenance links the artifact to its origin and process.

For critical releases, you might store:

    application.jar
    SHA256SUMS
    SHA256SUMS.sig
    provenance.json
    test-reports/

Signatures must be verified against independently distributed public keys or trusted roots. Never store private signing keys in artifacts or logs.

## 28. When Builds Fail at Different Stages

Pipelines should retain evidence tailored to the failing stage:

| Failing Stage | Evidence to Retain |
| --- | --- |
| Dependency resolution | Build log, effective settings/POM, or Gradle dependency diagnostics |
| Compile | Compiler log, source/test compile task output, toolchain metadata |
| Unit test | Surefire/Gradle test XML, HTML report, test worker logs |
| Integration test | Failsafe reports, service/container logs, test environment metadata |
| Package | Build log, artifact if created, manifest/checksum if artifact is complete |
| Upload/publish | Local artifact, checksum, upload log, and remote object identifier |
| Deploy/startup | Artifact checksum, deploy log, startup log, and runtime metadata |

Not every stage produces complete final artifacts. For instance, if compilation fails, no valid release JAR exists, yet build logs and compiler diagnostics must still be saved.

If checksum steps did not run because the build failed before packaging, do not fabricate a fake manifest. Metadata should reflect that the artifact was not produced or checksums are absent.

## 29. Handling Retries and Flaky Tests

A test may fail on the first attempt and pass on retry. Keeping only the final report discards evidence of the initial failure.

When retrying:

- Save the first run's results.
- Save retry results separately.
- Record attempt count and retry reason.
- Keep test names, modules, and commits consistent.
- Distinguish flaky tests from stably passing tests.

Never overwrite attempt 1 reports with attempt 2. Use paths such as:

    reports/attempt-1/
    reports/attempt-2/

Or corresponding metadata. Final summaries may show overall outcomes, while preserving raw data for stability analysis.

## 30. Automatically Validating Evidence Before Upload

A pipeline can check:

- Are XML reports present for mandatory suites?
- Do reports show reasonable test counts?
- Are there unusual failures or skips?
- Was the build log created and non-empty?
- Does the expected artifact exist?
- Were checksums generated after artifact finalization?
- Does the manifest list the exact artifacts?
- Do all evidence files belong to the same build ID?

Avoid a blanket check like "at least one XML exists" for the entire project. One critical module might skip tests while another produces reports. Define mandatory suites/modules and validate within each scope.

If a module is intentionally allowed to have no tests, document the exception explicitly. What matters is preventing green builds when mandatory tests did not run.

## 31. Example Complete Pipeline Structure

A generic workflow can be structured as follows:

    Checkout source
         |
         v
    Capture build metadata
         |
         v
    Run compile and tests
         |
         +----> Save console log
         |
         +----> Generate test reports
         |
         v
    If successful: package final artifact
         |
         v
    Inspect artifact and create checksum
         |
         v
    Build evidence manifest
         |
         v
    Upload evidence (always)
         |
         v
    Verify artifact/checksum
         |
         v
    Publish/deploy only if gates pass

Key points:

- Save logs and test reports even when tests fail.
- Publish artifacts only when release gates pass.
- Compute checksums on final files after all modifying steps.
- Tie every output to build ID, commit, and attempt.
- Preserve the build's original exit code.
- Upload evidence in a step that always runs after the build.

## 32. Checklist for a Traceable Build

| Question | Required Evidence |
| --- | --- |
| Which commit built it? | Commit SHA, branch/tag |
| Which tools were used? | JDK, Maven/Gradle Wrapper, OS |
| Which commands ran? | Commands/tasks/phases in metadata and logs |
| Which tests ran? | JUnit XML and HTML reports |
| Did any tests fail/skip? | Counts and test lists in reports |
| Where did the build fail? | Console/build logs and stack traces |
| Which artifacts were built? | Names, sizes, paths, and build ID |
| Is the artifact intact? | SHA-256 manifest and verification results |
| Which build produced the artifact? | Metadata/provenance |
| Can evidence be retrieved later? | CI artifact store, retention, and access controls |
| Do logs leak secrets? | Masking, redaction, and access policies |

## 33. Common Mistakes

### Saving Reports Only When Builds Succeed

When tests fail, reports are the single most important evidence. Upload steps must run even on build failure.

### Relying Solely on Console Logs in the CI UI

Jobs can expire past retention or logs can be hard to locate. For releases and major incidents, save logs as artifacts tied to the build ID.

### Uploading Reports Only at the Root Project

Multi-module builds store reports inside individual modules. Collect all relevant paths properly.

### Reusing Stale Reports

Leftover output directories from earlier runs can cause CI to upload wrong results. Use clean workspaces or verify timestamps and build IDs.

### Computing Checksums Before Repackaging

Checksums will no longer match the final artifact. Compute them after all content-modifying steps.

### Thinking Checksums Prove Artifact Trustworthiness

Checksums only verify bytes match a digest. Protect digests or use signatures/provenance to authenticate origin.

### Overwriting Retry Evidence

Keep separate reports/logs per attempt and build summaries if needed.

### Forcing Builds to Succeed to Upload Reports

Never mask exit codes. Evidence upload must be a separate step running under an `always` condition.

### Saving Debug Logs Without Access Controls

Debug logs can expose internal URLs, properties, and sensitive data. Limit verbosity, read permissions, and retention periods.

## 34. Practical Principles

- Tie artifacts, reports, logs, checksums, and metadata to a unique build ID.
- Save both JUnit XML and HTML reports when both machine- and human-readable views are needed.
- Collect Surefire, Failsafe, and Gradle reports from all relevant modules/suites.
- Upload reports and logs even when tests or builds fail.
- Preserve build exit codes so CI accurately reflects results.
- Record CI-readable logs; enable debug only when needed and protect sensitive data.
- Compute SHA-256 after artifacts are finalized, repackaged, or signed.
- Verify checksums before deploying or distributing.
- Keep manifests containing names, sizes, digests, commit, and build ID.
- Separate retry reports and never overwrite original evidence.
- Set retention and access permissions by data category.
- Use signatures/provenance when authenticating release origins, not checksums alone.

Saving test reports, logs, and checksums keeps every build explainable and traceable long after the pipeline finishes. Reports reveal test quality, logs reveal execution steps and failure causes, and checksums verify artifacts remained unaltered. When everything links to the same build ID and resides in storage with appropriate retention and access controls, teams can investigate incidents, verify artifacts, and reproduce releases far more reliably.
