# The Role of CI in Verifying a Source Code Change

When a developer makes a source code change, getting the code to run on a personal machine is only an initial check. A local environment might already have dependencies in its cache, use a different JDK than the release environment, contain uncommitted generated files, or have IDE-specific configurations. A change can also affect other modules, break integration tests, or violate quality rules that the author has not run.

Continuous Integration (CI) puts the change into an automated build and verification process, typically running in a clean environment after a commit or pull request. CI checks out the exact source revision, sets up the toolchain, resolves dependencies, compiles, runs tests, and executes the checks agreed upon by the team. The results are sent back as a pass/fail status, logs, and reports so the team can decide whether the change can be reviewed, merged, or released.

CI does not by itself prove a program is completely bug-free. The value of CI lies in applying the same verification process to every change, catching errors early, producing traceable evidence, and preventing changes that fail required conditions from moving forward in the development workflow.

## 1. What Is Continuous Integration?

Continuous Integration is the practice of integrating source code changes frequently into a shared branch and automatically verifying them using a build/test pipeline. Whenever an eligible change occurs, the CI system can check out the source, run the build, and report the results to the team.

~~~mermaid
flowchart TD
    A["Developer commits changes"] --> B["Push branch or open pull request"]
    B --> C["CI receives event"]
    C --> D["Checkout exact revision"]
    D --> E["Set up JDK and build tool"]
    E --> F["Compile and check"]
    F --> G["Unit / integration tests"]
    G --> H["Analyze and store reports"]
    H --> I{"Required checks pass?"}
    I -->|No| J["Return fail status and error details"]
    I -->|Yes| K["Allow review/merge per policy"]
~~~

CI is typically integrated with a source management system such as GitHub, GitLab, Bitbucket, or Azure DevOps. The pipeline is triggered by a push, pull request, merge request, tag, or scheduled run.

### 1.1. What Problems Does CI Solve?

- Detecting compile and test errors right after a change is pushed.
- Confirming that the source in the repository can be built in a controlled environment.
- Checking the impact of a change on other modules or consumers.
- Applying the same formatter, static analysis, tests, and security checks to every change.
- Providing logs/reports so reviewers understand the results of the change.
- Blocking merges when required checks have not passed.
- Creating an audit trail of the commit, environment, and produced artifacts.

Without CI, teams often rely on individual developers running different sets of commands manually. This makes results dependent on personal habits and environments, while causing integration errors to surface late.

### 1.2. CI and Continuous Delivery/Deployment

CI focuses on integrating and verifying changes. Continuous Delivery extends the workflow so that the verified product can be packaged and ready for release. Continuous Deployment automatically deploys qualifying changes to the target environment according to policy.

| Practice | Focus |
|---|---|
| Continuous Integration | Frequent integration and automated verification of changes |
| Continuous Delivery | Maintaining the ability to release the product after checks pass |
| Continuous Deployment | Automatically deploying qualifying changes to the selected environment |

A pipeline can perform CI without automatically deploying to production. Deployment requires additional environment controls, access permissions, approvals, rollback mechanisms, and post-deployment observability.

## 2. When Does CI Verify a Change?

Pipelines are typically event-driven to deliver feedback at the right time.

### 2.1. On Commit Push

When a developer pushes a commit to a branch, CI can run the build and tests for the new revision. This helps catch errors early before creating a pull request or merging into a shared branch.

### 2.2. On Opening or Updating a Pull Request

A pull request is a critical point for checking a change in an integration context. Depending on the platform, CI can run on the head commit of the pull request or on a simulated merge result between the source branch and target branch.

These two approaches answer different questions:

- Checking the head commit verifies the contents of the source branch in isolation.
- Checking the merge result helps detect issues that only appear when combined with the current target branch.

The platform may create a temporary merge commit to run CI. It is important to know which revision the pipeline is checking and to display that SHA in the logs/reports.

### 2.3. On Merge to the Main Branch

After merging, the pipeline on the main branch confirms the actual integrated state. Pre-merge pull request results do not completely replace post-merge builds, because the target branch may have changed or the merge process creates a new revision.

### 2.4. On Creating a Tag or Release

A release pipeline typically re-runs necessary checks on the release tag or commit, builds artifacts, and stores metadata. Releases should be tied to a specific revision so artifacts can be traced back to the source.

### 2.5. On a Schedule

Some checks do not need to run on every commit, such as long-running full integration tests, compatibility checks across multiple JDKs or OSes, comprehensive dependency vulnerability scans, performance checks, or dependency updates.

Scheduled pipelines complement pull request checks. Schedules should not be used as a substitute for fast checks required before merging.

## 3. CI Starts by Checking Out the Right Source

A pipeline is only meaningful if it knows which source it is verifying.

Information that should be recorded:

- Repository and commit SHA.
- Branch/tag or pull request number.
- Base revision and head revision if it is a pull request.
- Submodule commits if the repository uses submodules.
- Git LFS objects if present.
- Working tree status after checkout.

### 3.1. Clean Checkout

CI runners typically check out the source into a fresh workspace or a workspace cleaned before running. This avoids depending on uncommitted files or stale outputs from a previous build.

A clean checkout does not automatically guarantee the entire environment is clean: dependency caches, tool caches, Docker images, or remote services may still be reused. However, the source tree should reflect the exact requested revision.

### 3.2. Submodules and Git LFS

If a repository uses Git submodules, the pipeline must initialize and check out the exact referenced submodule commit. If using Git LFS, the pipeline must fetch the actual object contents rather than only retrieving pointer files. Missing submodules or LFS objects can cause the build to fail or tasks to process incorrect data.

### 3.3. Avoiding Checking Out the Wrong Revision

In pull requests, some platforms provide a special ref representing the merge result. Record the actual checked-out SHA in the log. When investigating failures, compare the revision CI ran against the revision reviewers thought was being checked.

## 4. Setting Up a Consistent Build Environment

CI needs to set up the build tool and JDK as required by the project. If using the Gradle or Maven Wrapper, the pipeline should run the Wrapper from the repository instead of relying on a global installation on the runner.

### 4.1. Gradle Wrapper

The Gradle Wrapper pins the project's Gradle distribution. Commonly committed files include:

    gradlew
    gradlew.bat
    gradle/wrapper/gradle-wrapper.jar
    gradle/wrapper/gradle-wrapper.properties

The pipeline can run:

    ./gradlew --version
    ./gradlew clean check

The Wrapper pins the Gradle version, but the JDK used to run Gradle and the compile toolchain still need to be configured separately.

### 4.2. Maven Wrapper

The Maven Wrapper ensures the project uses the Maven version declared in the repository:

    ./mvnw --version
    ./mvnw --batch-mode clean verify

On Windows, the pipeline can use mvnw.cmd. The Wrapper reduces differences between personal machines and CI caused by different locally installed Maven versions.

### 4.3. JDK and Java Toolchain

The pipeline should select a JDK vendor/version appropriate for the project. Distinguish between the JDK running Gradle/Maven, the JDK toolchain used for compiling/testing, the Java release targeted by bytecode/APIs, and the Java runtime used to run the artifact in the target environment.

For example, Gradle can run on JDK 21 while compiling for Java 17:

    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(21)
        }
    }

    tasks.withType(JavaCompile).configureEach {
        options.release = 17
    }

If local uses JDK 21 while CI uses JDK 17, the build may produce different results or fail to start Gradle/plugins. Log java -version, javac -version, and the Wrapper version at the start of the pipeline.

### 4.4. Operating System and Architecture

A pipeline using a Linux runner may miss errors that only occur on Windows or macOS. Factors such as filesystem case sensitivity, line endings, shells, executable permissions, native libraries, and CPU architecture can affect the build.

If the product supports multiple environments, a CI matrix can be used to run important OS/JDK combinations. It is not necessary to run every combination on every commit; choose a check suite suited to the risk and feedback time.

## 5. Common Verification Steps in a Java Pipeline

A Java pipeline can include multiple layers of checks. Each layer has a different goal and cost.

| Step | Goal | Examples |
|---|---|---|
| Validate build configuration | Verify configuration and plugins | Gradle help, Maven validate |
| Compile | Detect source/type/API errors | JavaCompile, Maven Compiler |
| Format check | Ensure source follows formatter | Spotless check |
| Style/lint | Check conventions and code patterns | Checkstyle, PMD |
| Static analysis | Find potential bugs | SpotBugs, Error Prone, Sonar analyzers |
| Unit test | Verify unit behavior | JUnit |
| Integration test | Verify interaction between components | Testcontainers, test database |
| Coverage | Measure code executed by tests | JaCoCo |
| Dependency/security scan | Detect risky dependencies | Dependency scanner, SBOM tooling |
| Package | Produce artifact | JAR, WAR |

Not every project needs all of the above steps on every run. What matters is that the team defines which steps are mandatory before merging, which run on a schedule, and which are required before release.

### 5.1. Compile

Compile checks whether the source is valid against the selected compiler, classpath, and Java release. This provides fast feedback and should generally run on every pull request.

### 5.2. Unit Test

Unit tests verify small behaviors with controlled inputs and dependencies. CI should run tests and save reports to know which tests failed, which assertions did not pass, and the associated stack traces.

### 5.3. Integration Test

Integration tests confirm that components work together, such as the application with a database, HTTP service, message broker, or file system. These tests may require service containers, credentials, or fixture data.

If integration tests are time-consuming, they can be split into a separate job, while still clearly deciding which tests are required checks before merging and which run in a deeper pipeline.

### 5.4. Static Analysis and Formatting

Formatter checks, Checkstyle, PMD, SpotBugs, or Sonar analysis help detect issues that compilation and tests may miss. Rules and thresholds should be managed in the repository or a quality profile system so every run enforces a consistent policy.

### 5.5. Coverage

JaCoCo can generate coverage reports and check thresholds. Coverage is a signal of how much code was executed, not a direct measure of assertion quality or remaining bugs. Look at coverage of new code and combine it with test reviews.

### 5.6. Security and Dependency Checks

Dependency scans can detect libraries containing known vulnerabilities. Results depend on the vulnerability database, dependency versions, and organizational policies. Record the scan timestamp, tool version, and advisory source to explain why the same source might yield different scan results on different days.

## 6. CI with Gradle

The Gradle Java plugin provides the check lifecycle task to aggregate verification steps. Plugins such as Checkstyle, PMD, JaCoCo, and Spotless can create their own tasks and wire them into check.

A build script can configure:

    plugins {
        id 'java'
        id 'checkstyle'
        id 'pmd'
        id 'jacoco'
        id 'com.diffplug.spotless' version '6.25.0'
    }

    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
        options.release = 17
    }

    spotless {
        java {
            googleJavaFormat()
        }
    }

    tasks.named('check') {
        dependsOn('spotlessCheck')
    }

This is an illustrative configuration; plugin versions must be chosen according to the Gradle/JDK versions supported by the project. Some plugins automatically wire their tasks into check, so inspect the task graph before adding duplicate dependencies.

Running verification:

    ./gradlew clean check

If packaging is needed:

    ./gradlew clean build

With the Java plugin, build typically depends on check and assemble, making build the combined entry point for verification and packaging by convention. Projects can customize the lifecycle, so verify that mandatory tasks are actually wired in.

### 6.1. Running Individual Tasks for Investigation

When a pipeline fails at a specific step, the corresponding task can be run directly:

    ./gradlew test
    ./gradlew checkstyleMain
    ./gradlew jacocoTestReport
    ./gradlew dependencies --configuration runtimeClasspath

Task paths can differ in multi-module projects. Use explicit project paths, such as :service:check or :library:test.

### 6.2. Build Scans and Logs

Gradle logs at info/debug levels help reveal which tasks ran, which were up-to-date, which were fetched from cache, and which dependencies were resolved. Build scans can provide deeper details on the task graph, timing, and environment, depending on the service and configuration.

Before publishing a build scan, review the organization's data policy because scans can contain project names, file paths, environment details, or build metadata.

## 7. CI with Maven

Maven has a default lifecycle with phases such as validate, compile, test, package, verify, install, and deploy. A pipeline can run up to the appropriate phase to trigger plugin goals bound to the lifecycle.

For example:

    ./mvnw --batch-mode clean verify

This command runs phases up to and including verify in the default lifecycle. If a plugin is declared without binding its goal to a phase or invoking it directly, it may not run during this command.

### 7.1. Why Is verify Commonly Used in CI?

Verify is an appropriate phase for running additional verification steps after test/package, such as integration checks, static analysis, or coverage verification. The project needs to configure plugin executions so these steps actually run in the corresponding phase.

### 7.2. Distinguishing verify, install, and deploy

- verify: runs checks bound up to the verify phase.
- install: installs the artifact into the local Maven repository.
- deploy: publishes the artifact to a remote repository according to configuration.

Pull request CI usually does not need to deploy production artifacts. A release pipeline performs publish/deploy under controlled permissions and approvals.

### 7.3. Inspecting Dependency Graph and Effective POM

When local and CI resolve dependencies differently, you can use:

    ./mvnw dependency:tree -Dverbose
    ./mvnw help:effective-pom

The dependency tree shows transitive dependencies and selected versions; the effective POM helps understand the merged parent, profiles, plugins, and dependency management.

## 8. Designing a Multi-Stage Pipeline

A pipeline does not have to run everything in a single job. It can be split into stages or jobs for fast feedback and environment isolation.

~~~mermaid
flowchart TD
    A["Checkout"] --> B["Compile and format"]
    B --> C["Unit tests"]
    C --> D["Static analysis and coverage"]
    D --> E["Integration tests"]
    E --> F["Package artifact"]
    F --> G["Store artifacts and reports"]
    G --> H["Controlled release/deploy stage"]
~~~

Example split:

- Fast job: compile, format, unit tests.
- Analysis job: static analysis, coverage, dependency scan.
- Integration job: database/service containers and integration tests.
- Package job: build JAR/WAR and store artifact.
- Release job: runs only from allowed tags or branches, with publish/deploy permissions.

A job can depend on the results of another job. If compilation fails, there is no need to run integration tests that use an artifact that was not created. However, if you want to collect multiple types of findings simultaneously, you can configure certain jobs to run in parallel and aggregate results afterward.

## 9. CI Matrix: Testing Multiple JDKs and Operating Systems

A CI matrix runs the same job across multiple combinations of values. For example, a library that needs to support Java 17 and 21 can have two corresponding jobs, each setting up a JDK and running the same verification command.

~~~yaml
strategy:
  matrix:
    java: [17, 21]
steps:
  - uses: actions/checkout@v4
  - uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: '21'
  - name: Verify
    run: ./gradlew clean check
~~~

This is a structural GitHub Actions example; in a real workflow, the matrix value needs to be passed into java-version using the platform's expression syntax. If the build tool only runs on certain JDKs, separate the JDK running Gradle from the compile toolchain.

A matrix is useful when a library supports multiple Java releases, an application runs on multiple OSes, there is native code/platform-specific resources, or compatibility must be verified across multiple databases/runtimes.

Do not create an overly large matrix for every pull request if the cost is high. You can run a fast combination on pull requests and expand the matrix on the main branch or on a recurring schedule.

## 10. Required Checks and Branch Protection

CI only prevents merges if pipeline results are linked to repository rules. A job can fail yet a pull request can still be merged if branch protection does not require that status.

Key concepts:

- **Status check:** a status reported by a CI job or integration back to the source management system.
- **Required check:** a status check that must succeed before merging.
- **Branch protection/ruleset:** branch protection policy specifying required checks, reviews, and other conditions.

A pull request might require build and unit tests to pass, formatting/static analysis to pass, required integration checks to pass, reviews from authorized approvers, and the branch to be up-to-date with the latest state of the base branch.

Required check names must be stable. If a job name in the workflow changes while branch protection still requires the old name, the repository might block merges or fail to enforce the intended check.

### 10.1. Avoiding Status Checks That Do Not Represent the Work

An aggregate job can report success even if a child job was unintentionally skipped. Check `if`/`needs` conditions and how the workflow handles skipped jobs. Required checks must accurately reflect the mandatory checks.

### 10.2. Re-runs and Latest Results

When CI fails due to a transient infrastructure error, the job can be re-run. However, the result must correspond to the same source revision, and it must be clear which run was used to decide the merge. Do not use a stale pass result for a modified commit.

## 11. CI Feedback Must Be Clear and Actionable

CI does not just execute commands; it must communicate information to the person responsible for fixing the change.

Good feedback includes the overall pass/fail status, the failed job/task/phase, the related commit SHA and pull request, sufficient logs to see the first meaningful error, test/static analysis/coverage reports, artifacts or output files when needed, and links to relevant documentation or rules.

### 11.1. Distinguishing Source Errors from Infrastructure Errors

A pipeline can fail due to a compile error or test assertion failure, a failed quality gate, a dependency repository timeout, an unavailable runner image, expired credentials, a service container failing to start, or exceeded CI quota/storage.

Do not blame every build failure on the developer's code. Classify the error before fixing it. If it is an infrastructure error, the team needs to restore the runner/repository/service and re-run the exact revision.

### 11.2. Saving Reports Even When a Job Fails

Test reports and static analysis reports may have been generated before the pipeline failed. Configuring uploads with a condition to always run while the job can still execute preserves investigation evidence.

GitHub Actions example:

~~~yaml
- name: Upload test reports
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: test-reports
    path: |
      **/build/reports/tests/**
      **/build/test-results/**
    if-no-files-found: ignore
~~~

These paths suit the Gradle example. With Maven, reports are usually under target; add the corresponding paths. Do not upload secrets or sensitive configuration files alongside reports.

### 11.3. Notifications Must Point to the Next Step

A notification saying only "Build failed" is not helpful enough. It should include links to the job, logs, reports, and commit. If there are multiple jobs, the summary should clearly state which job failed, which jobs were skipped, and why.

## 12. Stable Tests and Flaky Tests

A flaky test is a test that sometimes passes and sometimes fails with the same source and expected conditions. Causes can include race conditions, timing, randomness, network dependencies, shared test state, or execution order.

Flaky tests erode trust in CI. When teams routinely re-run until green, a real failure can be dismissed as noise.

### 12.1. Common Causes

- Tests depending on execution order.
- Sharing a database, file, or port between tests.
- Using fixed sleeps instead of waiting for a condition.
- Depending on external APIs or an unstable network.
- Not resetting state before/after tests.
- Using the current time or uncontrolled random seeds.
- Race conditions or overly tight timeouts.
- CI runner resources being more constrained than a local machine.

### 12.2. How to Investigate

1. Save the logs, seed, timestamp, and environment from the failure.
2. Re-run the test in isolation to determine if it depends on other tests.
3. Run the test repeatedly in an environment similar to CI.
4. Check resources, concurrency, ports, files, and shared data.
5. Remove external service dependencies using appropriate fakes/mocks/containers.
6. Fix the root cause of the race/timeout instead of arbitrarily increasing timeouts.

### 12.3. Controlled Re-runs

A single re-run can help distinguish a transient infrastructure failure from a repeatable error. However, do not automatically re-run every failure indefinitely. If policy allows retries, cap the retry count, preserve the initial result, and track which tests are flaky.

A quarantined test may temporarily avoid blocking the pipeline, but it must have an owner and a resolution deadline. Quarantine should not become a way to permanently ignore tests.

## 13. CI and Dependency/Build Caches

CI runners can use a dependency cache or Gradle build cache to reduce execution time. The two caches serve different roles:

- Dependency cache stores resolved JARs/POMs/module metadata.
- Gradle build cache stores outputs of cacheable tasks.
- A CI cache action can persist cache directories between runners/jobs.
- A remote build cache can share task outputs across multiple machines.

### 13.1. Caches Do Not Replace Verification

A build cache can restore task outputs when the cache key matches. Non-cacheable tasks still have to run. Tests depending on external state should not be cached if the goal is to verify the current state.

### 13.2. CI Cache Keys

If CI uses a cache action to store a dependency cache, the key usually needs to account for OS, JDK, or lockfiles/build tool versions depending on the cache contents. A cache key that is too broad can restore incompatible state; a key that is too narrow lowers the cache hit rate.

With Gradle's remote build cache, the cache key is computed by Gradle based on task inputs/implementation. Do not invent a CI cache key and confuse it with Gradle's task cache key.

### 13.3. Protecting the Remote Cache

Do not grant push permissions to the remote build cache for untrusted pull requests. A change from a fork could modify build logic or task implementations and write outputs that trusted builds later consume.

Separate read/write credentials, restrict writes to trusted branches/workflows, and monitor the cache backend. Cached outputs must be treated as data whose provenance requires control.

## 14. CI and Pipeline Security

Pipelines have access to source code, dependency repositories, package registries, deployment environments, and secrets. Therefore, CI workflows are also part of the security surface.

### 14.1. Least Privilege

Grant only the permissions needed for each job. A compile/test job typically does not need production deployment permissions. A job reading a dependency repository does not necessarily need a publish token.

### 14.2. Secrets

- Store secrets in the CI platform's secret manager.
- Never hardcode tokens/passwords in build scripts or source control.
- Never print secrets in logs.
- Restrict providing secrets to pull requests from forks.
- Separate credentials for reading repositories, publishing packages, and deploying.
- Rotate secrets according to organizational policy.

### 14.3. Untrusted Pull Requests

Pull requests from forks can modify workflows, build scripts, and tasks. Do not run untrusted code in a context that has permissions to write packages, deploy, or read sensitive secrets if the platform does not adequately isolate them.

Check event types, token permissions, and workflow triggers. A job that only needs to build/test should have read-only permissions or no secrets if dependencies are public.

### 14.4. Pinning Actions and Tools

Actions, container images, plugins, and tools downloaded in CI are all pipeline inputs. Pin versions or commit SHAs per the organization's supply chain policy. Review updates regularly and verify sources.

### 14.5. Artifacts and Provenance

Artifacts produced by CI should be tied to the commit SHA, build run ID, toolchain, and checksum. For release pipelines, SBOMs and provenance can be generated to show what components an artifact contains and which source/process produced it.

## 15. CI Artifacts and Build Outputs

An artifact is an output that a pipeline stores for another job or user to download. Examples include JARs/WARs, test and coverage reports, static analysis reports, SBOMs, Docker image digests, or generated documentation.

### 15.1. Distinguishing Temporary Artifacts from Release Artifacts

Pull request artifacts may only be used for testing or review. Release artifacts require explicit versions, checksums, provenance, and retention policies.

A snapshot artifact from a pull request should never automatically become a production artifact without passing a release gate.

### 15.2. Passing Artifacts Between Jobs

If a package job builds a JAR and an integration test job needs to use it, the pipeline should explicitly upload and download the artifact. This guarantees the downstream job tests the exact binary created by the upstream job, rather than rebuilding it in a potentially different environment.

### 15.3. Do Not Use Artifact Name as a Unique Identifier

Multiple builds can produce the same filename with different contents. Associate artifacts with run ID, commit SHA, version, and checksum. When downloading an artifact for investigation, verify its digest before using it.

## 16. CI in Multi-Module Projects

A multi-module Gradle/Maven repository can contain shared libraries and multiple applications. Changes in one module can impact other consumers.

### 16.1. Building the Right Scope Without Missing Consumers

Gradle can use project paths and the task graph to build a module along with its prerequisites:

    ./gradlew :order-app:check

Maven can select a module and its dependencies in the reactor:

    ./mvnw -pl order-app -am verify

This is an intentional scoped run. However, if a shared library changes, building just one consumer may not be enough. CI needs to identify affected consumers and run appropriate tests.

### 16.2. Full Builds vs. Affected-Module Builds

In large monorepos, running a full build on every pull request can be expensive. You can identify affected modules and dependent consumers to run only relevant parts, provided the affected-module detection logic is accurate.

If the dependency graph or script fails to recognize a relationship, the pipeline may miss a module that needs testing. A common strategy is running fast affected tests on pull requests and running full builds on a schedule or before releases.

### 16.3. Contract and Integration Tests

Shared libraries or API contracts should be tested alongside key consumers. When a public API changes, the pipeline can build/test modules using that API to catch compilation or behavioral errors early.

## 17. Feedback Time and Priority Ordering

Effective CI balances speed and coverage. If every pull request has to wait for a very long pipeline, developers may delay integrating or ignore results.

A generally useful order:

1. Configuration validation and compilation.
2. Format/style checks.
3. Fast unit tests.
4. Static analysis and coverage.
5. Integration tests.
6. Security scans and compatibility matrices.
7. Packaging and release-specific verification.

The exact order depends on task dependencies and feedback goals. Some independent jobs can run in parallel. Cheap steps that frequently catch errors should run early.

### 17.1. Do Not Trade Reliability for Speed

If a build is slow, measure which tasks take time. You can use the Gradle build cache, test partitioning, parallel execution, dependency caching, or appropriate runners. Do not drop required tests without assessing the risk.

### 17.2. Separating Fast and Deep Pipelines

- Pull request: compile, unit tests, formatting, basic static analysis.
- Main branch: full integration, key matrices, and deep scans.
- Nightly: compatibility, performance, dependency updates, and full test suite.
- Release: clean verification, packaging, SBOM/provenance, and controlled publish/deploy.

Tiering does not mean skipping critical checks. It determines the appropriate timing and execution conditions.

## 18. Example Gradle CI Pipeline on GitHub Actions

The illustrative workflow below runs on pull requests and pushes to main:

~~~yaml
name: Java CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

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
          java-version: '21'

      - name: Show toolchain
        run: |
          java -version
          ./gradlew --version

      - name: Verify
        run: ./gradlew clean check --build-cache

      - name: Upload reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: gradle-reports
          path: |
            **/build/reports/**
            **/build/test-results/**
          if-no-files-found: ignore
~~~

This is a minimal example. Action and JDK versions must be pinned according to organizational policy; real pipelines may require read permissions for dependency repositories, matrices, integration services, or remote cache credentials. If the build needs a Java toolchain different from the JDK running Gradle, configure the toolchain in the build script and provision the corresponding JDK.

To prevent merging when checks fail, configure branch protection/rulesets to require the status check of the verify job. Declaring the workflow alone does not enforce a merge-blocking policy.

## 19. Example Maven CI Pipeline

A Maven job can run:

~~~yaml
name: Maven CI

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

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
          java-version: '21'

      - name: Show versions
        run: |
          java -version
          ./mvnw --version

      - name: Verify
        run: ./mvnw --batch-mode --no-transfer-progress clean verify

      - name: Upload reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: maven-reports
          path: |
            **/target/surefire-reports/**
            **/target/failsafe-reports/**
            **/target/site/**
          if-no-files-found: ignore
~~~

This workflow assumes the repository has the Maven Wrapper and configured plugins/reports. Surefire typically stores unit test reports; Failsafe typically stores integration test reports. Other paths depend on plugins.

## 20. Managing Build Failures

When CI fails, the first goal is to identify the right category of cause.

### 20.1. Compile Failure

Read the first meaningful compiler diagnostic, identify the file/line, and check the JDK/release/classpath. Cascading errors afterward may be consequences of the first error.

### 20.2. Test Failure

Inspect test reports and stack traces to identify the assertion, setup, or external dependency involved. Re-run the failing test in isolation with the same JDK/properties if possible.

### 20.3. Quality Gate Failure

Inspect reports from the formatter, linter, static analyzer, or coverage tool. Identify the rule and its applicable scope; do not alter code just to silence warnings without understanding the root cause.

### 20.4. Infrastructure Failure

Errors such as repository timeouts, runner disconnects, service containers failing to start, or exceeded quotas need to be addressed at the infrastructure level. If retrying, keep the initial logs and note that the retry was due to infrastructure.

### 20.5. Do Not Mask Failures with continue-on-error

Some workflows allow a job to continue even if a previous step fails. This is useful for collecting multiple reports, but if a mandatory step is marked continue-on-error and the summary still reports success, the gate can be bypassed.

Use continuation conditions to collect information, then aggregate the failure status properly. Required checks must reflect all mandatory steps.

## 21. CI and the Quality of the Change, Not Just Build Status

A passing build only confirms that the configured checks passed at that revision/environment. It does not prove that the logic satisfies all business requirements, that tests cover every critical case, that the design is maintainable, that there are no unknown vulnerabilities, or that production performance will always meet targets.

Therefore, CI must be combined with code review, design, test strategy, security review, and runtime observability. CI provides repeatable evidence to support decisions, rather than replacing the engineering responsibility of the team.

### 21.1. Code Review Remains Essential

Reviewers evaluate the intent of the change, design, API, maintainability, risks, and edge cases not modeled by automated checks. CI saves reviewers from manually running every command so they can focus on substance.

### 21.2. Test Quality Matters More Than Quantity

A pipeline with thousands of tests can still miss bugs if assertions are weak or tests do not verify critical conditions. Review new tests as part of the change.

### 21.3. Post-Deployment Monitoring

Some bugs only appear under production traffic, data, or environments. Logging, metrics, tracing, alerts, and rollback are essential complements after CI/CD. A passing CI run should not be treated as the complete end of product verification.

## 22. Common Misconceptions

| Misconception | Reality |
|---|---|
| CI is just running builds on a server | CI is a workflow of integrating, verifying, reporting results, and enforcing policies |
| A passing local build means CI will definitely pass | JDK, dependencies, environment, source revision, and services may differ |
| Passing pull request checks mean post-merge builds are unnecessary | The merge result/main branch may be a different revision |
| Having a workflow automatically blocks merges on failure | Required checks/branch protection must be configured |
| A passing build proves the application has no bugs | Only the checks that were run are verified |
| Every test should run on every commit | Fast/deep tiers can be separated, but pre-merge gates must be defined |
| Re-running until passing fixes flaky tests | Initial failures must be preserved and root causes investigated |
| Caching lets CI skip all tests | Caching only applies to eligible tasks and does not replace required state checks |
| Artifacts with the same name have the same contents | Commit/version and checksum are required for identification |
| CI failures are always caused by source code | Failures can stem from toolchains, repositories, credentials, or runners |
| Continue-on-error only affects logs | It can prevent the gate status from reflecting mandatory failures |

## 23. Checklist for Designing CI for Code Changes

When setting up or reviewing a pipeline, verify:

1. Is the pipeline triggered by the right events and the right branches/PRs?
2. Do logs record the commit SHA and the actual checked-out revision?
3. Are submodules/LFS fetched properly if used by the project?
4. Are the Gradle/Maven Wrapper and JDK/toolchain pinned?
5. Are compilation, unit tests, and required checks executed?
6. Do necessary integration tests have appropriate services and fixtures?
7. Are formatter, static analysis, coverage, and security checks configured per policy?
8. Are logs and reports saved even when a job fails?
9. Is the CI status configured as a required check before merging?
10. Do jobs have least-privilege permissions and are secrets withheld from untrusted code?
11. Are caches used for their intended purpose and does the remote cache have appropriate read/write permissions?
12. Are artifacts tied to the commit, run ID, and checksum?
13. Are source failures distinguished from infrastructure failures?
14. Do flaky tests have an owner and a resolution process?
15. Do release/deploy stages have separate conditions and permissions?

CI serves as automated verification for each change by running the same process on a defined source revision and a managed environment. It helps catch compile/test/quality failures early, provides reports for review, and connects results to required checks to govern merges. A reliable pipeline requires pinning the Wrapper/JDK, identifying the exact revision, running appropriate steps, preserving evidence, protecting secrets/caches, and distinguishing source errors from infrastructure errors. CI is an important assurance layer in the development workflow; it supports code review and post-deployment verification rather than replacing them.
