# Building a Java Pipeline for Build, Testing, and Artifact Output

## 1. Practice Lab Objectives

In this lab, you will push a small Java application to Bitbucket Cloud and configure Bitbucket Pipelines to automatically:

1. Prepare a consistent Java and Maven environment using a Docker image.
2. Download dependencies, compile source code, and run unit tests.
3. Package a JAR after tests pass.
4. Export JUnit XML reports to view test results in Bitbucket.
5. Upload the JAR as a shared artifact so the next step can download and verify it.
6. Run the same workflow when a developer pushes a branch and when updating a Pull Request.

This lab belongs to the **Practice** chapter of the **COLLABORATION_BITBUCKET** module. The module teaches collaborative development on Bitbucket through workspaces, Git repositories, permissions, branches, pull requests, and code reviews; learners apply merge checks, Bitbucket Pipelines, webhooks, runners, and security controls to manage code changes and team releases.

Upon completion, you will have a minimal CI pipeline with complete evidence: commit SHA, build logs, test results, JAR file, and checksum. This provides a foundation for expanding into integration tests, code scanning, container builds, and deployments.

## 2. Expected Outcomes

<box>
  <title size="lg">Java Pipeline</title>
  <text color="secondary" size="sm">Maven 3.10.2 · Eclipse Temurin JDK 21 · JUnit 5</text>
  <row align="center" gap={2}>
    <badge color="success">Build</badge>
    <badge color="success">Test</badge>
    <badge color="success">Package</badge>
    <badge color="success">Artifact</badge>
  </row>
  <divider color="subtle"/>
  **Lab outputs**
  - JAR: target/bitbucket-java-pipeline-1.0.0.jar
  - JUnit XML: target/surefire-reports/TEST-*.xml
  - Artifact in Bitbucket: application-jar
  - Verification step: list JAR contents and generate a SHA-256 checksum.
</box>

## 3. Architecture and Execution Flow

Bitbucket Pipelines reads the configuration file at the repository root. Each step runs inside a fresh Docker container. The Maven cache helps reuse dependencies; artifacts pass output files from the build step to the verification step.

~~~mermaid
flowchart TD
    A["Developer pushes branch / updates Pull Request"] --> B["Bitbucket Pipelines"]
    B --> C["Build and test step<br/>Maven + JDK 21"]
    C --> D["Restore Maven cache"]
    D --> E["mvn clean verify"]
    E --> F{"Build and tests pass?"}
    F -->|No| G["Publish JUnit test report<br/>Mark pipeline failed"]
    F -->|Yes| H["Create JAR"]
    H --> I["Upload shared artifact"]
    I --> J["Verify artifact step"]
    J --> K["Download JAR"]
    K --> L["Check file, list classes,<br/>calculate SHA-256"]
    L --> M["Pipeline successful"]
~~~

### 3.1. Components Used

| Component | Role |
| --- | --- |
| Bitbucket Cloud repository | Stores source code, Maven project, and pipeline YAML. |
| Bitbucket Pipelines | Orchestrates builds/tests on commits or Pull Requests. |
| Docker image Maven + JDK 21 | Provides a consistent toolchain for every step. |
| Maven | Resolves dependencies, compiles, tests, and packages the JAR. |
| Maven cache | Caches dependencies in the local repository directory to reduce re-downloading. |
| JUnit 5 + Maven Surefire | Runs unit tests and generates XML reports. |
| Shared artifact | Transfers the JAR from the build step to the verification step and enables downloading. |
| Test reports artifact | Sends XML test results for display in the Pipelines/Tests UI. |

### 3.2. Prerequisites

- Permission to create repositories and enable Pipelines in a Bitbucket Cloud workspace.
- Developer workstation with Git and JDK 21; Maven 3.9+ for local runs.
- Access to Docker Hub or the registry hosting the chosen Maven image.
- Permission to push branches and create Pull Requests.
- Use a dedicated lab repository; do not put secrets or sensitive source code into this practice exercise.

**Product scope:** Bitbucket Pipelines is the integrated CI/CD service of Bitbucket Cloud. Bitbucket Data Center does not include native Pipelines; if an organization uses Data Center, the same Maven project can be run via Jenkins, Bamboo, or another CI server, though the pipeline configuration file will follow that CI product's syntax.

## 4. Creating the Maven Project

Create a new repository on Bitbucket Cloud, for example:

~~~text
Workspace: acme-engineering
Repository: bitbucket-java-pipeline
Default branch: main
Visibility: Private
~~~

Clone the repository locally:

~~~bash
git clone git@bitbucket.org:acme-engineering/bitbucket-java-pipeline.git
cd bitbucket-java-pipeline
~~~

Replace the workspace ID with your actual workspace and use the Clone URL provided by Bitbucket. If the repository already has a README or initial commit, clone the repository first and then add the files below.

### 4.1. Directory Structure

Create the following layout:

~~~text
bitbucket-java-pipeline/
├── bitbucket-pipelines.yml
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/
    │           └── example/
    │               └── GreetingService.java
    └── test/
        └── java/
            └── com/
                └── example/
                    └── GreetingServiceTest.java
~~~

This is the standard Maven layout. Maven automatically discovers source code under `src/main/java` and test code under `src/test/java`; you do not need to declare these directories separately in the POM.

## 5. Defining the Maven Project with pom.xml

Create `pom.xml` at the root directory:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>bitbucket-java-pipeline</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>21</release>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Explanation:

- `groupId` and `artifactId` identify the Maven project.
- `version` sets the version of the produced package.
- `packaging` set to `jar` instructs Maven to build a JAR.
- `release=21` tells the compiler to target Java 21.
- JUnit Jupiter provides the API for writing unit tests.
- Maven Surefire executes unit tests in the Maven lifecycle and produces XML reports.
- Maven JAR Plugin packages class files into a JAR.

Plugins and libraries are pinned to specific versions for reproducible builds. When upgrading versions, update intentionally and re-verify the pipeline.

## 6. Writing the Java Class

Create `src/main/java/com/example/GreetingService.java`:

~~~java
package com.example;

public class GreetingService {

    public String greet(String name) {
        if (name == null || name.isBlank()) {
            return "Hello, world!";
        }

        return "Hello, " + name.trim() + "!";
    }
}
~~~

The class implements a small rule:

- Valid names have leading and trailing whitespace trimmed.
- Null or blank values return a default greeting.
- Normal values return a personalized greeting.

## 7. Writing Unit Tests with JUnit 5

Create `src/test/java/com/example/GreetingServiceTest.java`:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingServiceTest {

    private final GreetingService service = new GreetingService();

    @Test
    void greetsName() {
        assertEquals("Hello, Linh!", service.greet("Linh"));
    }

    @Test
    void trimsName() {
        assertEquals("Hello, Minh!", service.greet("  Minh  "));
    }

    @Test
    void usesDefaultForBlankName() {
        assertEquals("Hello, world!", service.greet("   "));
    }

    @Test
    void usesDefaultForNullName() {
        assertEquals("Hello, world!", service.greet(null));
    }
}
~~~

Four test cases verify both valid inputs and boundary cases. Maven Surefire automatically discovers test classes following naming conventions such as `*Test` and writes XML reports under `target/surefire-reports`.

## 8. Running Locally on the Developer Machine

Before pushing, verify Java and Maven:

~~~bash
java -version
mvn -version
~~~

Run the full Maven verify lifecycle:

~~~bash
mvn -B -ntp clean verify
~~~

Meaning:

- `clean` removes old build outputs under `target`.
- `verify` runs preceding phases including validate, compile, test, package, and configured verification steps.
- `-B` runs in batch mode suitable for CI environments.
- `-ntp` suppresses Maven transfer progress so logs remain readable.

Inspect outputs:

~~~bash
find target -maxdepth 2 -type f -print
jar tf target/bitbucket-java-pipeline-1.0.0.jar
sha256sum target/bitbucket-java-pipeline-1.0.0.jar
~~~

Expected results:

- `target/bitbucket-java-pipeline-1.0.0.jar` exists.
- The JAR contains `com/example/GreetingService.class`.
- XML files exist matching `target/surefire-reports/TEST-*.xml`.
- Maven finishes with `BUILD SUCCESS`.

If a Windows machine lacks `find` or `sha256sum`, use PowerShell:

~~~powershell
Get-ChildItem target -Recurse -File
Get-FileHash target/bitbucket-java-pipeline-1.0.0.jar -Algorithm SHA256
~~~

Proceed only after the local build and tests pass. If the local build fails, fix Java/Maven issues first so source errors are not confused with Pipelines configuration errors.

## 9. Configuring bitbucket-pipelines.yml

Create `bitbucket-pipelines.yml` at the repository root:

~~~yaml
image: maven:3.10.2-eclipse-temurin-21-noble

definitions:
  steps:
    - step: &build-test
        name: Build, test and package Java
        caches:
          - maven
        script:
          - java -version
          - mvn -version
          - mvn -B -ntp clean verify
          - test -s target/bitbucket-java-pipeline-1.0.0.jar
          - find target/surefire-reports -maxdepth 1 -type f -name 'TEST-*.xml' -print
        artifacts:
          upload:
            - name: application-jar
              type: shared
              paths:
                - target/bitbucket-java-pipeline-1.0.0.jar
              capture-on: success
            - name: junit-test-reports
              type: test-reports
              paths:
                - target/surefire-reports/*.xml
              capture-on: always

    - step: &verify-artifact
        name: Download and verify JAR
        artifacts:
          download:
            - application-jar
        script:
          - test -s target/bitbucket-java-pipeline-1.0.0.jar
          - jar tf target/bitbucket-java-pipeline-1.0.0.jar | grep 'com/example/GreetingService.class'
          - sha256sum target/bitbucket-java-pipeline-1.0.0.jar

pipelines:
  default:
    - step: *build-test
    - step: *verify-artifact

  pull-requests:
    '**':
      - step: *build-test
      - step: *verify-artifact
~~~

### 9.1. Choosing the Docker Image

The image `maven:3.10.2-eclipse-temurin-21-noble` provides Maven 3.10.2 and JDK 21. This is a specific version tag used in the lab; before production use, confirm the tag/architecture remains published and update per your organization's patch policy.

Pipelines runs each step inside an isolated Docker container. As a result, builds do not depend on Maven/JDK installed on a developer's laptop.

### 9.2. Maven Cache

The predefined `maven` cache stores the local Maven repository at `~/.m2/repository`. When steps re-run, Pipelines can restore previously downloaded dependencies, reducing artifact resolution time.

Caches only optimize performance; builds must still succeed when the cache is empty or cleared. A cache is not an application artifact.

### 9.3. Build, Test, and Package

`mvn -B -ntp clean verify` executes the Maven lifecycle. Maven:

1. Cleans the old `target` directory.
2. Resolves dependencies and plugins.
3. Compiles source code.
4. Compiles test sources.
5. Runs JUnit tests via Surefire.
6. Builds the JAR in the `package` phase.
7. Completes `verify` if all prior phases succeed.

`test -s` verifies the JAR was created and is non-empty. `find` confirms Maven generated JUnit XML reports.

### 9.4. Uploading the JAR and JUnit Reports

The pipeline declares two distinct artifacts:

| Artifact | Type | Purpose |
| --- | --- | --- |
| application-jar | shared | Passes the JAR to subsequent steps and allows downloading from pipeline results. |
| junit-test-reports | test-reports | Sends XML test results for Bitbucket to parse and display in the test reporting UI. |

The JAR is uploaded only when the build succeeds via `capture-on: success`. JUnit reports use `capture-on: always` so they are still collected if tests fail after generating reports.

A `test-reports` artifact is step-scoped and is not downloaded as a shared artifact in later steps. The shared JAR artifact is what `verify-artifact` downloads.

### 9.5. Downloading and Verifying the Artifact

The second step downloads only the artifact named `application-jar`. Then:

- `test -s` confirms the file transferred into the step.
- `jar tf` lists archive contents.
- `grep` confirms the main class exists inside the JAR.
- `sha256sum` generates a checksum for verification or build evidence.

If the second step cannot find the JAR, check the exact artifact name and upload path in the first step.

### 9.6. Pipeline Triggers

- `default` runs for branch pushes that do not match a more specific branch rule.
- `pull-requests` with pattern `'**'` runs whenever a Pull Request is updated.
- YAML anchors `build-test` and `verify-artifact` reuse the same two steps without duplicating configuration.

When a repository has multiple branch rules, consult the pipeline configuration reference to understand which branch-specific pipeline applies. In this lab, keep the configuration simple for easy observation.

## 10. Pushing the Project to Bitbucket

Inspect files and commit:

~~~bash
git status --short
git add pom.xml src bitbucket-pipelines.yml
git commit -m "Add Java build and test pipeline"
git push -u origin main
~~~

If the repository's default branch is not `main`, use the actual current branch name. Do not force push just to trigger a pipeline.

In the Bitbucket repository:

1. Open the **Pipelines** tab.
2. Confirm a build was triggered from the commit just pushed.
3. Open the `Build, test and package Java` step.
4. Inspect Maven version, Java version, and Maven lifecycle logs.
5. Confirm `Download and verify JAR` runs after the build step.
6. Verify the overall status is Successful.

If Pipelines is not yet enabled, a workspace/repository admin must enable it in Repository settings → Pipelines per the current UI.

## 11. Inspecting Test Reports

Maven Surefire writes XML reports into `target/surefire-reports`. Bitbucket Pipelines automatically detects default Surefire directories; this lab also explicitly declares a `test-reports` artifact.

After the build:

1. Open the pipeline result.
2. Check the test summary or Tests section if displayed in the UI.
3. Confirm four test cases appear.
4. Open test execution details to inspect test names, statuses, and durations.
5. If any test fails, open the corresponding report and match the stack trace against build logs.

Not every test report appears immediately in the exact same tab or UI layout. If no test summary appears, verify the XML files exist and match supported paths.

## 12. Inspecting and Downloading the JAR Artifact

In the pipeline result:

1. Open the **Artifacts** tab.
2. Find the artifact named `application-jar`.
3. Download the JAR locally.
4. Compute its checksum locally:

~~~bash
sha256sum bitbucket-java-pipeline-1.0.0.jar
~~~

Compare the checksum with the output of the `Download and verify JAR` step. If the downloaded file was renamed, pass the actual file path.

Pipeline artifacts are suitable for build outputs and passing files between steps. They have a **1 GB** size limit and are retained for **14 days**. For packages needing long-term storage, formal releases, or sharing across systems, publish to an appropriate artifact repository/package registry rather than treating Pipelines artifacts as a permanent release store.

## 13. Testing the Pipeline on a Pull Request

Create a branch:

~~~bash
git switch -c feature/add-greeting-test
~~~

Make a small change, such as adding a test case for names with spaces or adding a new method. Then:

~~~bash
git add src
git commit -m "Add greeting test case"
git push -u origin feature/add-greeting-test
~~~

On Bitbucket:

1. Create a Pull Request from `feature/add-greeting-test` into `main`.
2. Confirm the Pull Request pipeline triggers.
3. View the build status linked to the commit/PR.
4. Open logs and test reports.
5. Verify the JAR artifact is produced if tests pass.
6. Merge only after review and repository merge checks pass.

If the pipeline runs on branch pushes but not when a PR is created, check the `pull-requests` block in YAML, branch patterns, Pipelines enablement, and repository settings.

## 14. Testing Controlled Failure Paths

A good pipeline must report failures when tests fail while still preserving evidence for investigation.

### 14.1. Intentionally Failing a Test

On the lab branch, change the expected value of one test:

~~~java
@Test
void greetsName() {
    assertEquals("Hello, Wrong!", service.greet("Linh"));
}
~~~

Commit and push the change. Expected results:

- Maven Surefire marks the test failed.
- Maven verify exits with a non-zero exit code.
- The build step is marked Failed.
- JUnit XML reports are still uploaded thanks to `capture-on: always`.
- The JAR artifact is not uploaded because of `capture-on: success`.
- The `verify-artifact` step does not run because the preceding step failed.

Restore the correct expected value after observing the failure and push a fix commit.

### 14.2. Testing a Cache Miss

Clear the repository's Maven cache in the Pipelines UI per your permissions, then re-run the pipeline:

- The first run after clearing cache downloads dependencies again.
- The build must still pass.
- After a successful build, the cache can be repopulated.
- Subsequent runs should reduce dependency resolution time.

Do not clear production caches to test without evaluating the impact on build times.

## 15. Troubleshooting Common Errors

| Symptom | Possible Cause | Inspection and Fix |
| --- | --- | --- |
| Docker image pull failed | Wrong tag, registry rate limit, or network issue | Check image tag on Docker Hub, registry access, and image architecture. |
| Unsupported class file version or release not supported | JDK in image is older than release declared in POM | Check `java -version` and image tag; align JDK with `maven.compiler.release`. |
| Maven dependency resolution failed | Maven Central/private repository unreachable or wrong version | Check transfer logs, repository URL, proxy, and dependency coordinates. |
| Maven build passes locally but fails on Pipelines | Different JDK/Maven, OS, env variables, or uncommitted local files | Compare tool versions, commit all source/POM files, and run the exact Docker image locally. |
| Tests not discovered | Test class name or path violates conventions | Check class name, `src/test/java`, and Surefire reports. |
| Missing test summary | No XML generated or unsupported report path | Check `target/surefire-reports` and `test-reports` artifact configuration. |
| JAR does not appear | Build failed before package phase or tests failed | Check Maven logs and target directory; upload JAR only on build success. |
| Verification step cannot find JAR | Shared artifact not uploaded or wrong artifact name/path | Compare `application-jar` name, upload path, and download list. |
| Artifact cannot be downloaded | Artifact expired or exceeded size limit | Check creation timestamp and size; use an artifact repository for long-term storage. |
| Pipeline does not run for PR | Missing `pull-requests` pattern or invalid YAML | Check `pull-requests` block and Bitbucket's YAML validator. |
| Maven downloads dependencies slowly | Cache missing, not saved, or cache miss | Check Maven cache, prior successful build, and `~/.m2/repository`. |
| Test reports missing when tests fail | Artifact lacks `capture-on: always` or tests generated no XML | Check Surefire output and `test-reports` upload configuration. |

### 15.1. Diagnosing the Maven Image and JDK

Temporarily add the following commands to the script if toolchain mismatches are suspected:

~~~bash
java -version
mvn -version
pwd
find . -maxdepth 4 -type f | sort | head -200
~~~

Do not print the entire environment if the repository or pipeline holds credentials. Print only what is needed to identify the toolchain and file layout.

### 15.2. Diagnosing Maven Dependencies

If Maven fails to download a dependency:

1. Identify which dependency/plugin failed in the log.
2. Check `groupId`, `artifactId`, `version`, and repository URL.
3. Verify DNS, proxy, TLS, and outbound network access from the build container.
4. If using a private Maven repository, configure `settings.xml` with a server ID matching the repository ID.
5. Put username/password into secured variables; never commit them into POM or `settings.xml`.
6. Re-run the pipeline after verifying credential scope.

Do not enable Maven debug mode or print `settings.xml` containing credentials in production logs.

## 16. Extending the Practice Lab

After the baseline pipeline succeeds, choose one or more extensions:

### 16.1. Splitting Unit Tests and Packaging

Create two steps:

- A unit test step running Maven `test` and publishing test reports.
- A package step running Maven `package` or `verify` after tests pass.

Split only when justified by parallelism or pipeline architecture. Maven cache and artifacts must be configured properly between steps.

### 16.2. Adding Integration Tests

Add the Maven Failsafe Plugin to run `integration-test` and `verify` phases. If tests require a database/service container, declare the corresponding service in Pipelines and use a dedicated test profile. Never use a production database for labs.

### 16.3. Adding Static Analysis

Add Checkstyle, SpotBugs, PMD, or Sonar analysis per team standards. Attach results to Pull Requests/quality gates if supported by the tool.

### 16.4. Publishing Packages

To distribute the JAR:

- Choose a Maven registry or artifact repository.
- Configure credentials via secured variables or least-privilege tokens.
- Publish only from authorized branches/tags.
- Use explicit release versions; do not publish snapshots from every Pull Request.
- Attach checksums and metadata with the package.

## 17. Lab Results Report

Record results using this template:

~~~text
Repository: ...
Workspace: ...
Default branch: ...
Commit SHA: ...
Pipeline build number: ...
Docker image: maven:3.10.2-eclipse-temurin-21-noble
Java version: ...
Maven version: ...
Maven command: mvn -B -ntp clean verify
Build result: PASS / FAIL
Unit tests: passed ... / failed ...
JUnit XML report path: target/surefire-reports/...
Test report visible in Bitbucket: PASS / FAIL
JAR path: target/bitbucket-java-pipeline-1.0.0.jar
JAR size: ...
Shared artifact uploaded: PASS / FAIL
Artifact downloaded in next step: PASS / FAIL
JAR contents verified: PASS / FAIL
SHA-256: ...
Pull Request pipeline: PASS / FAIL / NOT RUN
Intentional test failure: PASS / FAIL / NOT RUN
Cache restored: PASS / FAIL / NOT RUN
Issues and remediation: ...
Final result: COMPLETE / BLOCKED
~~~

Do not fill in PASS if a step was not executed. For parts not runnable due to missing permissions or environment access, record NOT RUN and state the missing prerequisites.

## 18. Completion Criteria

| Criterion | Passing Evidence |
| --- | --- |
| Maven project | Valid POM, Java source, and JUnit tests in proper layout. |
| Toolchain | Pipeline log shows Maven 3.10.2 and JDK 21. |
| Build | Maven verify completes with `BUILD SUCCESS`. |
| Tests | Four test cases run and produce XML reports. |
| Test reporting | Bitbucket receives Surefire XML reports. |
| Package | JAR exists at `target/bitbucket-java-pipeline-1.0.0.jar`. |
| Shared artifact | Artifact `application-jar` uploaded successfully. |
| Artifact transfer | Next step downloads JAR by artifact name. |
| Integrity check | JAR contains `GreetingService.class` and has a SHA-256 checksum. |
| Pull Request | Pipeline triggers and build status displays on the PR. |
| Failure handling | Test failure fails the pipeline while preserving JUnit reports. |
| Security | No secrets committed/printed; private repository credentials use secured variables. |

## 19. Pipeline Handover Checklist

- [ ] Repository has `pom.xml`, source code, test code, and `bitbucket-pipelines.yml` in the right locations.
- [ ] Maven compiler release matches the Docker image's JDK.
- [ ] Maven, JDK, and plugin versions are explicitly pinned.
- [ ] Maven cache uses the predefined cache or a verified path.
- [ ] Build runs with `mvn -B -ntp clean verify`.
- [ ] JUnit XML is generated under `target/surefire-reports`.
- [ ] JUnit `test-reports` artifact uses appropriate `capture-on`.
- [ ] JAR artifact uploads only when build/tests succeed.
- [ ] Shared artifact name matches the next step's download list.
- [ ] Verification step checks file existence, class entry, and checksum.
- [ ] Pull Request pipeline pattern has been tested.
- [ ] Build failures are not masked by shell scripts or commands returning exit code 0.
- [ ] Private Maven credentials are stored in secured variables.
- [ ] Secrets are never printed in build logs.
- [ ] Pipelines artifacts are not used as a long-term release repository.
- [ ] Lab results and any NOT RUN items are clearly documented.

## 20. Key Takeaways

- Bitbucket Pipelines reads `bitbucket-pipelines.yml` at the repository root and runs each step inside a Docker container.
- The Maven image packages Maven and JDK, keeping build environments consistent.
- Maven `verify` runs the phases needed to compile, test, and package the project.
- The predefined `maven` cache stores dependencies in `~/.m2/repository`; caching only accelerates builds and must not be treated as required build data.
- Maven Surefire writes JUnit XML reports in `target/surefire-reports`.
- Shared artifacts transfer the JAR between steps; `test-reports` artifacts are for test results and are not shared JARs.
- Artifact paths are relative to the clone directory; Pipelines artifacts have a 1 GB limit and 14-day retention.
- `default` and `pull-requests` pipelines validate both branch commits and Pull Request changes.
- Test failures must fail the pipeline; configure `capture-on` properly to preserve reports for investigation.
- Never commit credentials; use secured variables and safely configured `settings.xml` when private Maven repositories are required.
- When long-term storage or distribution of JARs is needed, publish to a Maven/artifact repository instead of relying solely on temporary pipeline artifacts.

## Official References

- [Atlassian — Java with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/java-with-bitbucket-pipelines/)
- [Atlassian — Get started with Bitbucket Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Atlassian — Caches](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Atlassian — Pipeline artifacts](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Atlassian — Test reporting in Pipelines](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines)
- [Atlassian — YAML anchors](https://support.atlassian.com/bitbucket-cloud/docs/yaml-anchors/)
- [Atlassian — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Maven Compiler Plugin](https://maven.apache.org/plugins/maven-compiler-plugin/)
- [Docker Official Image — Maven tags](https://hub.docker.com/_/maven/tags?name=3.10.2-eclipse-temurin-21-noble)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
