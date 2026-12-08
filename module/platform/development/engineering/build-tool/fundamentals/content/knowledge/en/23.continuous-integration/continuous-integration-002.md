# The Pipeline of Checkout, Environment Setup, Build, and Result Collection

A CI (Continuous Integration) pipeline receives source code from a specific revision, prepares the required environment, runs verification and build steps, and then collects the results so the team knows whether the change meets requirements. If a pipeline only runs build commands without managing checkout, JDK, dependencies, test reports, and artifacts, results can be difficult to reproduce or lack sufficient information to investigate failures.

A reliable CI pipeline needs to make four main stages explicit:

1. **Checkout:** retrieve the exact repository, branch, commit, and related source components.
2. **Environment setup:** select the JDK, build tool, configuration, credentials, and dependency cache.
3. **Build and verification:** compile, test, analyze, package, and verify outputs.
4. **Result collection:** store logs, test reports, artifacts, metadata, and pipeline status.

The stages must run in the proper order with clear dependency relationships. If a mandatory step fails, the pipeline must reflect a failed status rather than creating the impression that the product is ready.

## 1. What Is a CI Pipeline?

A CI pipeline is an automated sequence of jobs triggered by events such as pushing commits, opening pull requests, creating tags, or running on a schedule. For Java projects, pipelines typically check source code, compile, run tests, and produce artifacts.

A basic pipeline:

```mermaid
flowchart TD
    A["Trigger: push / pull request / tag"] --> B["Checkout revision"]
    B --> C["Prepare environment"]
    C --> D["Restore dependency cache"]
    D --> E["Compile and validate"]
    E --> F["Run tests"]
    F --> G["Package artifact"]
    G --> H["Collect reports and artifacts"]
    H --> I["Publish status"]
```

Each step produces inputs for the next. For example, the package step needs compiled class files; collecting test reports requires test tasks to have run; uploading artifacts requires output files to exist and be properly identified.

### 1.1. How Does CI Differ from CD?

CI focuses on integrating changes frequently and confirming they do not break the project. CD can refer to Continuous Delivery or Continuous Deployment depending on usage:

- Continuous Delivery: preparing software in a releasable state, where releasing may require approval.
- Continuous Deployment: automatically deploying qualifying changes into the deployment environment.

A pipeline can stop after creating artifacts and storing CI results. Production deployment is a separate stage requiring its own permissions, conditions, and controls.

### 1.2. Pipelines Need Clear Outputs

A CI run should be able to answer:

- Which commit was checked?
- Which JDK and build tool versions were used for the build?
- Which commands or tasks ran?
- Did compilation and tests succeed?
- How many tests passed, failed, or were skipped?
- Which artifacts were produced and where are they stored?
- If it failed, which step failed and why?
- Can logs, reports, and artifacts be downloaded for investigation?

Without collecting this information, a green or red pipeline status may not be enough to make decisions.

## 2. Stage 1: Checking Out the Exact Revision

Checkout is the step of bringing source code from the version control system into the runner's workspace.

With Git, you need to specify precisely:

- The repository to check out.
- The branch, tag, or commit.
- The pull request revision to verify.
- Submodules and Git LFS if used by the project.
- Access permissions for private repositories.
- Fetch depth rules and required history.

### 2.1. Building from a Specific Commit

A reproducible build needs to know the exact source revision. In CI logs, record the commit SHA:

```bash
git rev-parse HEAD
git status --short
```

The commit SHA links the artifact to the source code that produced it. Branch names can move over time; a SHA identifies a specific revision.

For pull requests, CI platforms may check out a temporary merge commit or the head commit of the contributing branch. You need to know which type of revision the pipeline is verifying so results accurately reflect the project's merge rules.

### 2.2. Fetch Depth and Git History

A shallow checkout fetches only partial history to save time and bandwidth. This is usually sufficient for compiling and testing, though some tasks require deeper history:

- Computing versions from Git tags.
- Generating changelogs.
- Finding the most recent commit.
- Generating release metadata.
- Running tools that analyze changes between revisions.

If a task needs tags or history that the checkout did not fetch, the build may fail or produce an incorrect version. Adjust fetch depth or fetch tags as needed.

### 2.3. Submodules and Git LFS

If the repository uses Git submodules, the pipeline must initialize and update them before building. If using Git LFS, the runner must fetch actual file contents rather than only checking out pointers.

Skipping this step can leave the build with missing files or incorrect data. External repository dependencies must be prepared explicitly in the pipeline.

### 2.4. Clean Checkout

A runner may reuse a workspace or create a fresh one. If reusing a workspace, leftover files from a previous run can affect the build.

A pipeline should ensure the workspace starts in a controlled state:

- Check out the exact revision.
- Avoid unintended reuse of old output files.
- Leave no local files or credentials from other jobs behind.
- Use clean tasks when outputs need clearing.
- Isolate workspaces between untrusted jobs.

It is not always necessary to delete all dependency caches. Dependency caches are reusable data that can be beneficial; distinguish them from project outputs that may hold stale state.

## 3. Stage 2: Environment Setup

After checkout, the pipeline prepares tools and configurations so the build runs consistently.

### 3.1. Selecting the JDK

Identify:

- The JDK used to launch Maven or Gradle.
- The JDK/toolchain used for compilation.
- The target Java release of the artifact.
- The JDK used to run tests.
- The JDK vendor and version if strict requirements apply.

Verification example:

```bash
java -version
javac -version
```

With Gradle:

```bash
./gradlew --version
```

With Maven:

```bash
./mvnw -version
```

These commands record the actual runtime. Do not rely solely on developer machine configurations because the runner may use a different JDK.

### 3.2. Using the Maven Wrapper or Gradle Wrapper

Wrappers ensure the pipeline runs the build tool version specified by the repository.

Gradle:

```bash
./gradlew clean build
```

Maven:

```bash
./mvnw clean verify
```

On Windows, use the corresponding script `gradlew.bat` or `mvnw.cmd`. On Linux CI, wrapper scripts typically need executable permissions.

A wrapper does not automatically pin the JDK, plugins, dependencies, or operating system. Those components must be managed separately.

### 3.3. Pinning the Runner Environment

The environment can affect build results:

- Operating system and CPU architecture.
- JDK vendor and patch level.
- Locale, timezone, and encoding.
- Shell and system utilities.
- Environment variables.
- Working directory.
- File permissions.
- Container image.
- Network and proxy configuration.

If the project needs consistent builds, select a runner image with an explicit version or immutable digest per CI policy. Avoid floating image tags like `latest` when traceability and reproducibility are required.

You can record the environment at the start of the pipeline:

```bash
git rev-parse HEAD
java -version
./gradlew --version
```

For Maven, replace the Gradle command with `./mvnw -version`.

### 3.4. Preparing Environment Variables and Configuration

Builds may require variables such as:

- `JAVA_HOME`.
- `CI` or `BUILD_NUMBER`.
- Profiles or feature flags.
- Internal repository URLs.
- Test configuration.
- Cache paths or temporary directories.

Values affecting output must be declared and controlled. Do not let builds depend on undocumented personal environment variables.

Never place passwords, tokens, or private keys in source code, build logs, or artifacts. Use the CI secret store and inject secrets only into jobs that need them.

### 3.5. Execution Permissions and Supporting Tools

Some pipelines require:

- Shell scripts.
- Docker or a container runtime.
- Zip/unzip.
- Native compilers.
- Artifact signing tools.
- Browsers or services for integration tests.

Install or choose a runner image that includes these tools. If missing, the pipeline should fail during the environment setup step with a clear message.

## 4. Stage 2: Dependency Cache and Repositories

Once the environment is ready, the build tool needs to resolve dependencies and plugins.

### 4.1. Gradle Dependency Cache

Gradle stores its dependency cache in Gradle User Home. You can enable task caching separately and cache dependencies via the runner or appropriate CI action.

A pipeline should not arbitrarily cache the entire workspace. Define which caches are shared:

- Gradle User Home or the appropriate dependency cache area.
- Maven local repository.
- Local/remote build cache.
- Do not use stale project outputs in place of a build step without an explicit policy.

Dependency caching reduces JAR and metadata download times. Build caching reuses task outputs; the two mechanisms serve different purposes.

### 4.2. Maven Local Repository

By default, Maven stores dependencies and plugins in the local repository, typically under `.m2/repository` in the runner's home directory.

CI can cache this directory keyed by OS, JDK, or appropriate configuration. On a cache miss, Maven re-downloads dependencies from configured repositories.

### 4.3. Cache Keys Must Reflect Configuration

If a cache key is too broad, an old cache might be restored in an incompatible environment. If a cache key is too narrow, cache misses occur frequently.

Factors that can affect the key:

- Operating system and architecture.
- JDK version.
- Gradle/Maven wrapper version.
- Build files or dependency lockfiles.
- Version catalogs or BOMs.
- Repository configuration.
- File checksums used to identify dependency declarations.

There is no need to include every source file in the dependency cache key if the goal is solely caching libraries. Task-level build caches have their own cache key logic managed by the build tool.

### 4.4. Caching Must Not Replace Dependency Declarations

A cache is only storage for downloaded data or generated outputs. The build must still resolve dependencies from managed build files, lockfiles, BOMs, or configurations.

If the cache is cleared, the build must still be able to download the correct dependencies from repositories. If using offline builds, pre-populate the cache completely and test the exact offline command.

### 4.5. Trusted Repositories

Use repositories approved by the team. If using an internal mirror, the pipeline must have the appropriate URL and credentials.

Do not embed credentials in URLs or print them to logs. Secrets should only be granted to jobs that need private repository access, with minimum read permissions.

## 5. Stage 3: Running Verification and Build Steps

After checkout and environment setup, the pipeline performs quality verification and artifact creation steps.

Typical order:

1. Configuration and format checks.
2. Compile.
3. Unit tests.
4. Integration tests if applicable.
5. Static analysis or coverage.
6. Package.
7. Artifact verification.
8. Build metadata generation.

Depending on the project, independent steps can run in parallel if they do not rely on each other's outputs. However, release artifacts should not be created before mandatory conditions pass.

### 5.1. Gradle Pipeline Command

Simple example:

```bash
./gradlew clean check build
```

The Java plugin provides tasks such as `compileJava`, `processResources`, `classes`, `test`, `check`, and `build`. Other plugins can add their own tasks.

If you want to run steps separately for clearer logs:

```bash
./gradlew clean
./gradlew test
./gradlew build
```

In real pipelines, running tests twice is not always necessary. Choose a task graph so tests run once and the artifact is produced from the same source state.

### 5.2. Maven Pipeline Command

Example:

```bash
./mvnw clean verify
```

Maven's `verify` lifecycle includes earlier phases such as `validate`, `compile`, `test`, `package`, and configured verification steps. Plugins bound to the lifecycle execute in phase order.

If only `package` is run, certain verification steps or integration tests may not execute. Choose the lifecycle suited to project policy.

### 5.3. Distinguishing check, test, package, and verify

Tasks and phases have different goals:

| Step | Purpose |
|---|---|
| Compile | Check source code and produce bytecode |
| Unit test | Verify behavior of small components |
| Integration test | Verify interaction across multiple components |
| Static analysis | Find bugs or rule violations without running the full application |
| Package | Produce JAR, WAR, or distribution |
| Verify | Run additional checks per lifecycle or build configuration |

A successful build only means the steps requested by the pipeline completed. If integration tests are not configured in the lifecycle, a green status does not prove integration tests ran.

## 6. Splitting Jobs and Stages by Dependencies

Large pipelines can be split into multiple jobs or stages:

- Checkout and prepare.
- Compile/test.
- Static analysis.
- Package.
- Publish artifacts or reports.

Independent checks can run in parallel to save time. However, each job needs explicit checkout, toolchain, and artifact inputs.

Example:

```mermaid
flowchart TD
    A["Checkout"] --> B["Prepare JDK and build tool"]
    B --> C["Resolve dependencies"]
    C --> D["Compile"]
    D --> E["Unit tests"]
    D --> F["Static analysis"]
    E --> G["Package"]
    F --> H["Quality result"]
    G --> I["Artifact inspection"]
    H --> J["Collect reports"]
    I --> J
```

If static analysis and unit tests do not depend on each other, they can run in parallel after compilation. Packaging can wait for tests to pass if policy requires building artifacts only after test success.

### 6.1. Passing Artifacts Between Jobs

Each job typically has its own workspace. If the package job needs class outputs from the compile job, artifacts must be transferred or checked out and rebuilt per the pipeline design.

Do not assume files created in job A's workspace automatically appear in job B. Use an artifact transfer mechanism or a controlled rebuild.

When transferring artifacts:

- Use clear names and paths.
- Record the commit and job that produced the artifact.
- Verify checksums.
- Do not transfer secret files or untrusted caches.
- Ensure the receiving job gets the artifact for the exact revision.

## 7. Error Handling and Stop Conditions

Pipelines need to distinguish mandatory failures from auxiliary steps.

### 7.1. Mandatory Failures

Examples:

- Checkout failure.
- Wrong JDK.
- Unresolved dependencies.
- Compilation error.
- Unit test failure.
- Packaging failure to produce an artifact.

These errors must normally fail the pipeline. Never proceed to publish an artifact as if the build passed requirements.

### 7.2. Collecting Results After Test Failures

Even when tests fail, the pipeline should still collect test reports and logs for developers to investigate. This is where the CI platform's `always`/`finally`/`post` step mechanism is used.

This does not mean ignoring test errors. The pipeline must still keep its failed status, while the report collection step runs even when the preceding step failed.

### 7.3. Non-Mandatory Steps

Some steps such as benchmarks, supplementary reports, or nightly checks may be configured not to block pull requests. Explicitly mark them as non-blocking and do not merge their status with mandatory release conditions.

### 7.4. Never Mask Exit Codes

If a script invokes multiple commands, ensure errors from critical commands propagate to the pipeline. Avoid running commands in a way where the shell always returns exit code 0 even when the build failed.

Bash example:

```bash
set -euo pipefail
./gradlew clean check build
```

With PowerShell, check the exit code of native executables and return an appropriate error status. Exact handling depends on the shell and runner.

## 8. Stage 4: Collecting Test Reports and Logs

When test tasks run, build tools usually generate reports in the build output directory.

The Gradle Java plugin typically writes XML and HTML test reports under `build/reports/tests/test`, depending on configuration.

Maven Surefire typically writes reports under `target/surefire-reports`. Maven Failsafe typically uses `target/failsafe-reports` for integration tests.

Reports must be preserved even when the pipeline fails to avoid losing evidence.

### 8.1. What Should a Test Report Show?

A useful report indicates:

- Total tests.
- Passed count.
- Failed count.
- Skipped count.
- Test suite and test case names.
- Stack traces or error messages.
- Execution duration.
- Module where the failure occurred.

When using JUnit XML, CI platforms can display test results directly in the pull request or job UI.

### 8.2. Storing Logs

Logs need enough information for traceability without containing secrets.

Record:

- Commit SHA.
- Build tool and JDK versions.
- Executed commands/tasks.
- Profiles or build variants.
- Dependency resolution failures if any.
- Stack traces and test failures.
- Timestamps and job IDs.

Do not print all environment variables, as doing so can expose credentials. If diagnostics are needed, print only pre-selected non-sensitive variables.

### 8.3. Saving Reports Even When Jobs Fail

Report upload configurations should run in the appropriate `post`/`always`/`finally` step of the CI system. If uploads only run when all prior steps succeed, the team may lose the exact reports needed for investigation.

The pipeline must still return a failed status if tests or builds fail. Collecting reports is a post-processing step.

## 9. Collecting and Storing Artifacts

An artifact is a file produced for use in a subsequent step, downloading, further testing, or releasing.

Examples:

- JAR or WAR.
- ZIP/TAR distribution.
- Test reports.
- Coverage reports.
- SBOM.
- Build metadata.
- Diagnostic logs.
- Checksum files.

Not every file in the workspace is an artifact worth saving. Explicitly choose paths and retention periods.

### 9.1. Identifying Output Artifacts

Gradle typically creates JARs in:

```text
build/libs/
```

Maven typically creates artifacts in:

```text
target/
```

Filenames may depend on project name, version, classifier, or plugin configuration. Do not assume a single filename if the build generates multiple artifacts.

You can list outputs before uploading:

```powershell
Get-ChildItem -Recurse build/libs
```

The command above is for PowerShell. In Bash, use `find` or `ls` depending on the project layout.

### 9.2. Upload Release Artifacts Only When Conditions Pass

Release artifacts should be uploaded after mandatory steps succeed:

- Compilation succeeds.
- Mandatory tests succeed.
- Static analysis or quality gates pass if required.
- Packaging succeeds.
- Artifact exists and has a reasonable size.
- Contains no unintended local config files or secrets.

If a build fails, diagnostic artifacts or temporary outputs can still be saved, but they must be clearly marked as failed-build artifacts and must not be treated as a qualifying release.

### 9.3. Attaching Metadata to Artifacts

Store information linking the artifact to the build:

- Repository.
- Commit SHA.
- Branch or tag.
- Build number/job ID.
- Application version.
- JDK and build tool.
- Creation timestamp.
- SHA-256 checksum.

Example of generating a checksum:

```bash
sha256sum build/libs/my-app.jar
```

On PowerShell:

```powershell
Get-FileHash build/libs/my-app.jar -Algorithm SHA256
```

Checksums help detect whether a file was altered during transfer or storage. They do not by themselves authenticate the release origin; checksums must be tied to metadata and a trusted CI system.

## 10. Inspecting Artifacts Before Storing

Do not rely solely on the exit code of the package task. Verify that the artifact has the expected contents.

Checks may include:

- File exists.
- Size greater than 0.
- Valid format.
- Contains `Main-Class` if an executable JAR is needed.
- Contains dependencies or distributions as designed.
- Contains no secrets.
- Contains no local files.
- Class files match the target Java release.
- Name/version matches the commit or release.

Listing JAR contents:

```bash
jar --list --file build/libs/my-app.jar
```

Checking the manifest:

```bash
unzip -p build/libs/my-app.jar META-INF/MANIFEST.MF
```

If the system lacks `unzip`, use an appropriate JDK tool or available extraction utility.

Inspecting a class file:

```bash
javap -verbose path/to/Main.class
```

Look up the major version to confirm the bytecode matches the target release.

## 11. Example Gradle CI Pipeline

A simple GitHub Actions pipeline can illustrate the sequence of checkout, selecting a JDK, running the wrapper, collecting reports, and uploading artifacts.

```yaml
name: Java CI

on:
  push:
    branches: [main]
  pull_request:

jobs:
  build:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Verify toolchain
        run: |
          java -version
          ./gradlew --version

      - name: Build and test
        run: ./gradlew clean check build

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: test-reports
          path: build/reports/tests/
          if-no-files-found: warn

      - name: Upload application artifact
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: application-jar
          path: build/libs/*.jar
          if-no-files-found: error
```

This is a structural example. In real projects, check action versions per organizational security policy, pin actions by commit SHA where appropriate, configure Gradle caching, set least-privilege permissions, and pick suitable runner images.

Notable points:

- Checkout occurs before any build steps.
- JDK is explicitly selected.
- Wrapper is used instead of a globally installed Gradle.
- Test reports are uploaded even when the build fails.
- The application artifact is uploaded only when the job succeeds.

If the project uses multiple modules or produces multiple artifacts, adjust paths and artifact names accordingly.

## 12. Example Maven CI Pipeline

A Maven pipeline can use the Maven Wrapper and a pinned JDK:

```yaml
name: Maven CI

on:
  push:
    branches: [main]
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up JDK
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Verify toolchain
        run: |
          java -version
          ./mvnw -version

      - name: Build and verify
        run: ./mvnw --batch-mode --no-transfer-progress clean verify

      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: maven-test-reports
          path: |
            **/target/surefire-reports/
            **/target/failsafe-reports/
          if-no-files-found: warn

      - name: Upload package
        if: success()
        uses: actions/upload-artifact@v4
        with:
          name: maven-package
          path: |
            **/target/*.jar
            **/target/*.war
          if-no-files-found: error
```

This is also an illustrative example. With multi-module Maven builds, avoid uploading unintended auxiliary JARs or intermediate artifacts. You can restrict paths to the release module.

## 13. Protecting Secrets and Data in Pipelines

Pipelines often have access to repositories, registries, signing services, or deployment environments. Therefore, sensitive data must be managed carefully.

Principles:

- Store credentials in the CI secret store.
- Grant secrets only to jobs that genuinely need them.
- Use tokens with least privilege and appropriate expiration.
- Never print secrets to logs.
- Never store secrets in test reports or artifacts.
- Never embed runtime secrets into JARs.
- Separate jobs running untrusted code from jobs with publish or deploy permissions.
- Control who can read artifacts and logs.
- Rotate secrets if exposure is suspected.

Pull requests from forks or untrusted contributors should generally not receive secrets with permissions to publish artifacts or deploy. Configure permissions according to the CI platform's protection mechanisms.

## 14. Artifact Retention and Traceability

Artifacts and reports usually have retention periods. Choose appropriate retention:

- Pull request test reports can be retained for a shorter period.
- Release artifacts must be retained according to release policy.
- Audit logs may require longer retention.
- Artifacts containing sensitive data require restricted access and retention.

For traceability, each artifact should link to the job and commit that created it. Do not name files solely by version if a version can be rebuilt multiple times with different contents.

You can include the build number or short commit SHA in the filename while keeping the product version in metadata.

Example artifact names:

```text
sample-app-1.4.0+build.182.jar
sample-app-1.4.0-4f2a91c.jar
```

The name is only part of the identification. CI metadata and checksums are what link an artifact to its source and creation process.

## 15. Distinguishing Logs, Reports, Artifacts, and Caches

These data types serve different purposes:

| Type | Examples | What Is It Used For? |
|---|---|---|
| Log | Console output, stack trace | Investigating execution progress and errors |
| Test report | JUnit XML, HTML report | Viewing passed/failed/skipped tests |
| Artifact | JAR, WAR, ZIP | Running, further testing, or releasing |
| Build cache | Stored task outputs | Reusing build results |
| Dependency cache | Library JARs and metadata | Avoiding repeated dependency downloads |
| Metadata | Commit SHA, version, checksum | Tracing source and outputs |

Do not upload a cache as if it were a release artifact. Nor should you delete reports after uploading artifacts if the team needs reports to confirm quality.

## 16. Designing Pipelines for Pull Requests, Main, and Releases

Not every trigger needs to run the same set of steps.

### Pull Request

The goal is fast feedback and catching errors before merging:

- Check out the revision to verify.
- Set up JDK and build tool.
- Compile.
- Unit tests.
- Mandatory static analysis.
- Save reports.
- Do not grant unnecessary publish/deploy permissions.

### Main Branch

After merging:

- Re-run appropriate integration checks.
- Produce artifacts with commit metadata.
- Store artifacts for further testing or deployment.
- Optionally generate SBOMs or security reports per policy.

### Release Tag

When creating a release:

- Check out the designated tag or commit.
- Verify the product version.
- Build in a controlled environment.
- Run all release checks.
- Generate artifacts and checksums.
- Sign artifacts if required by the process.
- Store artifacts in the release registry/repository.
- Record metadata and provenance.

Separating pipelines by trigger reduces unnecessary permissions and clarifies which artifacts are eligible for release.

## 17. When a Build Fails, What Should Be Collected for Investigation?

A useful failure report should include:

1. Repository and commit SHA.
2. Trigger and branch/pull request.
3. Runner image, OS, and architecture.
4. JDK version and build tool version.
5. Executed command/task/lifecycle.
6. Build log with relevant stack traces.
7. Test reports.
8. Dependency resolution output if the failure relates to dependencies.
9. List of artifacts produced before failure.
10. Timestamp and job ID.

Do not include credentials, tokens, or personal data in reports. If logs need to be shared outside the team, inspect and redact sensitive information.

## 18. An End-to-End Reference Workflow

```mermaid
flowchart TD
    A["CI trigger"] --> B["Checkout exact commit"]
    B --> C["Fetch submodules/LFS if needed"]
    C --> D["Select runner and JDK"]
    D --> E["Launch Maven/Gradle Wrapper"]
    E --> F["Verify versions and configuration"]
    F --> G["Restore dependency cache"]
    G --> H["Resolve dependencies"]
    H --> I["Compile"]
    I --> J["Unit and integration tests"]
    J --> K["Static analysis / quality gates"]
    K --> L["Package"]
    L --> M["Inspect artifact"]
    M --> N["Generate checksum and metadata"]
    N --> O["Upload reports and artifacts"]
    O --> P["Publish CI status"]
```

If a mandatory step fails, the pipeline needs to:

- Stop steps that depend on the failed result.
- Still collect generated logs and reports.
- Preserve the failed status.
- Not publish artifacts as qualifying releases.
- Clearly record the failed step and reason.

## 19. Takeaways

- A CI pipeline should explicitly express checkout, environment setup, build/verification, and result collection.
- Checkout must retrieve the exact commit and secondary components such as submodules or Git LFS if used by the project.
- JDK, build tool, plugins, and runner environment must be controlled.
- Maven Wrapper and Gradle Wrapper pin the build tool version.
- Dependency caches, build caches, logs, reports, and artifacts are distinct data types.
- Choose the appropriate task or lifecycle; a passing build does not prove unrun checks passed.
- Collect test reports even when the pipeline fails, while keeping the pipeline status failed.
- Upload release artifacts only when mandatory conditions pass.
- Artifacts should be tied to commit SHA, job ID, version, and checksum.
- Never place secrets in source, logs, reports, or artifacts.
- Workspaces across jobs do not automatically share files; an artifact transfer mechanism is needed.
- Pull request, main, and release pipelines can have different permissions and steps.
- CI results must contain enough information for traceability and reproducibility.

## 20. Self-Check

1. What are the four main stages of a Java CI pipeline?
2. Why record the commit SHA instead of only the branch name?
3. When can a shallow checkout cause errors?
4. How does the JDK running the build tool differ from the Java toolchain?
5. Which components do Wrappers control and which do they not?
6. How does a dependency cache differ from a build cache?
7. What are the goals of Gradle `check`/`build` and Maven `verify`?
8. Why collect test reports even when a pipeline fails?
9. When is an application artifact allowed to be uploaded as a qualifying output?
10. Why does a downstream job not automatically see files created in an upstream job's workspace?
11. Which metadata helps trace an artifact back to the exact source commit?
12. How can you prevent secrets from appearing in logs and artifacts?
13. In what ways do pull request pipelines differ from release pipelines?
14. If tests fail but report upload succeeds, what should the final pipeline status be?

When you can trace a revision from checkout, through proper environment setup, running full build and verification steps, to collecting reports and clearly metadata-tagged artifacts, you understand the foundational structure of a reliable Java CI pipeline.
