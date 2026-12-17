# Building Java Pipelines with JDK, Gradle, or Maven

## 1. Lesson Objectives

In Bitbucket Cloud, Java development teams typically collaborate via Git repositories, branches, pull requests (PRs), code reviews, and merge checks. **Bitbucket Pipelines** automates compilation, testing, and packaging whenever matching commits or PR events arrive. This gives reviewers evidence that proposed code builds cleanly in a reproducible environment rather than depending on the author's local machine.

This lesson belongs to the **Pipelines Basics** chapter of the Bitbucket collaboration module. After this lesson, you will be able to:

- Explain the roles of **Docker images**, **JDK**, **Maven/Gradle**, **step**, **script**, **cache**, **artifact**, and **trigger**.
- Prepare a suitable Java repository and enable Pipelines before adding configuration.
- Write `bitbucket-pipelines.yml` to run **Maven** on an image with compatible Maven and JDK.
- Write an alternative configuration for the **Gradle Wrapper**, using an appropriate JDK image and locking the Gradle version.
- Distinguish `mvn test`/`mvn verify` from `gradlew test`/`gradlew build`; know how to inspect JUnit reports.
- Configure dependency caching without confusing caches with build artifacts or accidentally skipping tests.
- Choose `default`, `branches`, and `pull-requests` intentionally; avoid duplicate pipelines.
- Troubleshoot common errors such as wrong Java version, non-executable wrapper, missing dependencies, failing tests, missing artifacts, or missing secrets.
- Relate build status to PR reviews and merge checks without treating a green pipeline as a guarantee of bug-free code.

> **Scope:** Bitbucket **Cloud Pipelines** with build steps running in **Linux Docker containers**. Certain self-hosted runners (Linux shell, Windows, macOS) provision environments differently. Docker versions/tags in examples are illustrative choices; before applying to a real project, verify tag availability, compatibility, and security policy compliance. Never modify production projects or branches just for practice.

## 2. How Does a Java Pipeline Work?

```text
Developer pushes commit to feature/API-142
                    |
                    v
             Bitbucket Cloud
            bitbucket-pipelines.yml
                    |
                    v
       Select pipeline by trigger
          default / branches / PR
                    |
                    v
     Create step in Linux Docker image
       JDK + Maven or JDK + Gradle
                    |
               clone source
                    |
         restore dependency cache
                    |
                    v
        Compile -> Test -> Package
                    |
        +-----------+-----------+
        |                       |
      SUCCESS                 FAILED
        |                       |
   Upload artifact         Logs/test reports
   JAR/test report         to investigate error
        |                       |
        +-----------+-----------+
                    |
                    v
         Build status attached to commit
         Reviewer inspects results on PR
         Merge checks may evaluate it
```

Pipelines are defined in **`bitbucket-pipelines.yml` at the repository root**, alongside `pom.xml` or `settings.gradle`. The YAML file describes **when to run** and **what commands to execute**; Java code, tests, and build tools remain configured per the project's Maven/Gradle standards.

| Component | Meaning | Example |
| --- | --- | --- |
| `image` | Container environment used for the step | `maven:3.9-eclipse-temurin-21` |
| JDK | Java compiler/runtime required for the build | Java 17 or Java 21 |
| Maven | Tool reading `pom.xml` | `mvn -B -ntp verify` |
| Gradle | Tool reading `build.gradle`/`build.gradle.kts` | `./gradlew build` |
| `pipelines` | Execution flow definitions | `default`, `branches`, `pull-requests` |
| `step` | Unit of work with environment/script/logs | Build and test |
| `script` | Ordered sequence of shell commands | `java -version`, `mvn verify` |
| `caches` | Saves dependencies to avoid re-downloading later | `maven`, `gradle` |
| `artifacts` | Stores JARs/reports or passes files to next step | `target/*.jar` |
| Build status | Reflects run outcome on the commit | Successful, in progress, failed |

**Distinction to keep clear:** `bitbucket-pipelines.yml` is neither `pom.xml` nor `build.gradle`. YAML selects the CI environment and commands; Maven/Gradle handles the task graph, dependency downloads, testing, and packaging.

## 3. Preparing the Repository and Confirming Build Tool Choice

### 3.1. Identifying Maven vs. Gradle Projects

| Indicator in Repository | Maven | Gradle |
| --- | --- | --- |
| Primary build file | `pom.xml` | `build.gradle` or `build.gradle.kts` |
| Wrapper | `mvnw`, `.mvn/wrapper/` | `gradlew`, `gradle/wrapper/` |
| Test command | `mvn test` or `./mvnw test` | `./gradlew test` |
| Full lifecycle build command | `mvn verify` | `./gradlew build` |
| Typical output directory | `target/` | `build/` |
| Common unit test XML | `target/surefire-reports/` | `build/test-results/test/` |

Check the active build file and compatible commands on a development machine first. Do not **add both Maven and Gradle simultaneously** just because a CI template shows both: pick the pipeline matching the tool the repo actually uses.

### 3.2. Minimum Requirements

1. A Bitbucket Cloud repository and permission to edit an assigned feature branch.
2. Pipelines enabled in the repository per workspace policies and build-minute limits.
3. Repository holds a Java project buildable with Maven or Gradle; required tests are declared.
4. Knowledge of the Java version required by the project: Java 17, 21, or another version.
5. CI runtime image includes a **JDK** compatible with `maven-compiler-plugin`, Gradle toolchains, or Java source/target release.
6. If using private dependency repositories, credentials must be managed via **secured variables**; never commit passwords into `pom.xml` or YAML.

Example Maven layout:

```text
api-service/
├── bitbucket-pipelines.yml
├── pom.xml
├── src/
│   ├── main/java/...
│   └── test/java/...
└── .gitignore
```

Example Gradle layout:

```text
api-service/
├── bitbucket-pipelines.yml
├── build.gradle.kts
├── settings.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
└── src/
    ├── main/java/...
    └── test/java/...
```

These two layouts are **alternatives only**. If the repository is multi-module, root files and output/test paths may differ; adjust commands and artifact patterns accordingly.

### 3.3. Checking Java Version and Reproducibility

Do not guess the JDK from your personal laptop. Read requirements in `pom.xml`, Maven Compiler Plugin/Toolchains configuration, or Gradle Java toolchains. Example project requiring Java 21:

```xml
<!-- Illustrative pom.xml excerpt: not a complete file -->
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

With the Gradle Java plugin:

```kotlin
// Illustrative build.gradle.kts excerpt
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
```

The Gradle Wrapper must be a version **supported on the chosen JDK**; Java language/toolchain compatibility and the JVM running Gradle itself are two separate questions. Confirm against the official Gradle compatibility matrix and run CI test builds.

## 4. Enabling Pipelines and Creating the Configuration File

### 4.1. Steps on Bitbucket Cloud

1. Log in to the right workspace and open the repository.
2. Select **Pipelines** in the navigation bar.
3. If not enabled, select **Create your first pipeline** or ask an administrator to enable Pipelines in **Repository settings → Pipelines → Settings** depending on UI/permissions.
4. Pick a Java template or **Start from scratch** to edit YAML.
5. Create `bitbucket-pipelines.yml` at the **repository root** on a **feature branch**.
6. Use the **YAML validator** provided by Bitbucket to verify structure before committing.
7. Commit/push the branch and open **Pipelines** to view the run, steps, logs, and status.
8. Open a PR into protected branches only after test builds succeed.

Never edit `bitbucket-pipelines.yml` directly on `main` if branch policies require PRs. CI files also require code review, because altering shell commands or images can execute untrusted code with sensitive privileges/secrets.

### 4.2. Minimal YAML Structure

```yaml
image: eclipse-temurin:21-jdk

pipelines:
  default:
    - step:
        name: Check Java environment
        script:
          - java -version
          - echo "Checking build environment"
```

Notes:

- Use **spaces** for indentation, never tabs.
- Declare `pipelines` **once at the root**.
- `default` is the regular pipeline for branches not matching a dedicated `branches` config.
- `script` is a command list; steps normally **fail when a command returns a non-zero exit code**.
- The image used on Linux Docker steps can be set globally or overridden per step.
- `java -version` only verifies the JDK; it **does not yet** build or test the application.

## 5. Maven Pipeline: Compiling, Testing, and Packaging a JAR

### 5.1. Complete Config for a Basic Maven Project

This is **one** `bitbucket-pipelines.yml` option, used when the repository has `pom.xml` at root and packages a JAR under `target/`:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Maven - verify Java 21
        caches:
          - maven
        script:
          - java -version
          - mvn -version
          - mvn -B -ntp -V clean verify
        artifacts:
          - "target/*.jar"
          - "target/surefire-reports/**"
```

**Explanation of each part:**

- `image: maven:3.9-eclipse-temurin-21` selects a Docker image with Maven 3.9 and JDK 21 per the specified tag; verify the tag exists in the registry before applying.
- `mvn -version` prints the exact Maven and Java versions the step uses, useful when investigating version mismatches.
- `-B` enables batch mode, suited for non-interactive CI terminals.
- `-ntp` reduces download progress noise and `-V` prints Maven version info.
- `clean verify` removes old outputs and runs Maven phases through `verify`: compile, test, package, and additional checks **if the project configures corresponding plugins**.
- `caches: - maven` uses the default Maven cache at `~/.m2/repository` to avoid re-downloading dependencies.
- `artifacts` saves JARs and test reports produced in the respective build directories, useful for downloading from Pipelines or passing to subsequent steps.

**Do not equate `verify` with "all quality verified".** Maven only runs tests, plugins, and rules actually declared in `pom.xml`. Integration tests may not execute unless Failsafe or an appropriate profile is configured.

### 5.2. Maven Lifecycle Related to CI

| Command | Goal | Notes |
| --- | --- | --- |
| `mvn -B test` | Compile and run regular unit tests | Typically generates Surefire XML. |
| `mvn -B package` | Test and package artifact | With `jar` packaging, builds JAR in `target/`. |
| `mvn -B verify` | Check through verify phase | Can run integration tests if matching plugin is configured. |
| `mvn -B clean verify` | Remove prior outputs then build/check | Good for CI to prevent stale outputs causing false results. |
| `mvn -B -ntp -V clean verify` | Same task, CI-friendly logs | Used in the main example. |

Never add `-DskipTests` or `-Dmaven.test.skip=true` to PR verification pipelines just to turn jobs green. If a test-free build is ever needed, define **a separate job with a clear purpose** while keeping mandatory test jobs per policy.

### 5.3. Maven Wrapper If Used by the Project

When a repository already includes the Maven Wrapper, replace `mvn` with `./mvnw`:

```bash
# On Linux environments:
chmod +x mvnw
./mvnw -B -ntp clean verify
```

The wrapper locks the Maven version for the project, yet still requires a JDK and may download the Maven distribution when uncached. Inspect wrapper files and download URLs; never use untrusted runtime download scripts solely to patch CI errors.

### 5.4. Maven Multi-Module and Artifact Paths

If the layout is:

```text
repo/
├── pom.xml
├── common/pom.xml
└── api-service/pom.xml
```

outputs may live in `api-service/target/*.jar` rather than root `target/*.jar`. You can specify explicit paths:

```yaml
artifacts:
  - "api-service/target/*.jar"
  - "api-service/target/surefire-reports/**"
```

Or use controlled globs across multiple modules. Inspect actual artifacts in build logs; do not assume every Maven project builds a single runnable JAR.

## 6. Gradle Pipeline: JDK and Gradle Wrapper

### 6.1. Why Prefer the Gradle Wrapper?

`gradlew` and `gradle/wrapper/` are the standard mechanism for a project to pin its own Gradle version. Builds do not need Gradle pre-installed in the image as long as the image provides a **JDK**, necessary OS commands, and compliant distribution download access.

Projects should commit:

- `gradlew` and `gradlew.bat`.
- `gradle/wrapper/gradle-wrapper.properties`.
- `gradle/wrapper/gradle-wrapper.jar` from a trusted source.

Before committing, inspect wrapper scripts and distribution URLs/checksums; the wrapper executes inside CI and must also be reviewed.

### 6.2. Gradle Configuration Using JDK 21

This is an **alternative configuration** to Maven in Section 5, used when the project includes the Gradle Wrapper:

```yaml
image: eclipse-temurin:21-jdk

pipelines:
  default:
    - step:
        name: Gradle - build Java 21
        caches:
          - gradle
        script:
          - java -version
          - chmod +x gradlew
          - ./gradlew --version
          - ./gradlew --no-daemon --console=plain clean build
        artifacts:
          - "build/libs/**"
          - "build/test-results/**"
```

Where:

- `eclipse-temurin:21-jdk` provides JDK 21 **without assuming Gradle is pre-installed**.
- `chmod +x gradlew` ensures execute permission inside the container; long-term, commit the proper executable bit in Git.
- `./gradlew --version` logs Gradle and JVM versions, catching wrapper/version mismatches.
- `--no-daemon` suits ephemeral CI containers; `--console=plain` yields readable logs.
- `clean build` runs tasks declared by the Java/Gradle project, normally including `test` and `jar` under the Java plugin.
- `caches: - gradle` caches `~/.gradle/caches`, allowing Gradle to reuse dependencies.
- `build/libs/` typically holds JARs; `build/test-results/` typically holds test XML when Java test tasks are active.

**Never promise every Gradle build shares identical tasks/files**: Kotlin, Android, Spring Boot, multi-project, or custom-plugin builds output differently. Rely on `./gradlew tasks` and logs from the actual repository.

### 6.3. Gradle Commands Worth Knowing

```bash
./gradlew --version
./gradlew --no-daemon test
./gradlew --no-daemon clean build
./gradlew --no-daemon tasks
```

| Command | When Used |
| --- | --- |
| `test` | Runs configured test tasks. |
| `build` | Lifecycle build, normally including compile/test/package for Java plugin. |
| `clean build` | Deletes prior outputs and rebuilds cleanly. |
| `tasks` | Lists available tasks if unsure whether `build` or `test` exists. |

If the container reports `Permission denied` on `./gradlew`, check the executable bit and line endings; you can try `bash ./gradlew` to diagnose, though you should commit proper permissions in the repo. If it reports `Unsupported class file major version`, check compatibility across **Gradle Wrapper, running JDK, compiler target, and plugins**.

### 6.4. Gradle Wrapper Cache vs. Gradle Dependency Cache

The default `gradle` cache points to `~/.gradle/caches`. Gradle Wrapper distributions usually live in `~/.gradle/wrapper/dists` and are **not necessarily covered by the default cache**. If downloading the wrapper slows builds, consider a custom cache for distributions per Bitbucket guidance, while controlling versions/checksums, storage size, and stale cache risks.

## 7. Caches, Artifacts, and Test Reports: Three Distinct Data Types

| Type | When Used? | Maven | Gradle |
| --- | --- | --- | --- |
| **Dependency cache** | Speeds up future runs; does not guarantee holding build code | `~/.m2/repository` | `~/.gradle/caches` |
| **Build artifact** | Download files from CI or pass to next step | `target/*.jar` | `build/libs/*.jar` |
| **Test report** | Reviewers inspect failed/passed tests and stack traces | `target/surefire-reports/*.xml` | `build/test-results/test/*.xml` |

### 7.1. Caches Only Speed Things Up, Not Replace Tests

Atlassian provides predefined caches:

```yaml
# Pick the one matching your tool:
caches:
  - maven
```

Or:

```yaml
caches:
  - gradle
```

Caches may not exist on the first run, may expire, be refreshed, or mismatch new dependency versions. Builds must **work properly even on an empty cache**. Never cache credential directories or stale outputs just to make builds green; caches are not release artifact storage.

To key caches by lockfiles/build files, use custom caches with file-based keys and check current docs. Never randomly attach both `maven` and `gradle` when the project only uses one tool.

### 7.2. Artifacts Pass JARs Between Steps

Standalone Maven example where after successful testing, the next step consumes the artifact instead of rebuilding from scratch:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  branches:
    main:
      - step:
          name: Verify and package
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
          artifacts:
            - "target/*.jar"
      - step:
          name: Inspect built artifacts
          script:
            - ls -la target
            - test -n "$(find target -maxdepth 1 -name '*.jar' -print -quit)"
```

Each step has an isolated environment; files created in the previous step **do not automatically persist** unless transferred via configured artifacts. Artifact paths must lie inside the clone directory (relative to `BITBUCKET_CLONE_DIR`); files must exist before the step finishes. Artifacts have retention limits per Bitbucket policy and are not long-term production storage.

### 7.3. JUnit and Maven Surefire in the Pipelines UI

Bitbucket Pipelines can automatically detect **JUnit XML/Maven Surefire XML** at default paths (within supported directory depth), for example:

```text
target/surefire-reports/TEST-*.xml
build/test-results/test/TEST-*.xml
module-a/target/surefire-reports/TEST-*.xml
```

When a step has failing tests, the test reporting UI can show test names, failures, and stack traces. Depending on features/plan and UI version, the **Tests** tab for failed tests may not appear if all tests pass; read logs and XML when exact verification is needed. Never assume "no Tests tab visible" means "tests didn't run".

If reports reside outside auto-scanned paths, declare an artifact with `type: test-reports` and `paths` per current docs. **Pipelines test reporting does not automatically create Code Insights reports** on PRs; Code Insights/annotations require separate integration.

## 8. Triggers for Branches, Pull Requests, and `main` Builds

### 8.1. Choosing the Trigger Matching the Goal

| Trigger | When It Runs | Example |
| --- | --- | --- |
| `pipelines.default` | Push to branch **not matching** a dedicated `branches` selector | Fallback build/verify for all feature branches. |
| `pipelines.branches` | Push to matching branch/pattern | Validate `main` or `release/*`. |
| `pipelines.pull-requests` | PR created/updated whose source branch matches selector | Run tests in PR context before merge. |
| `pipelines.tags` | Git tag created | Package release by tag. |
| `pipelines.custom` | Run manually or on schedule when configured | Run heavy checks on demand. |

PR pipelines run in **source branch** context and may attempt to merge destination code into the working branch before testing. PRs from forks do not trigger PR pipelines under the standard mechanism described by Atlassian. If both `default`/`branches` and `pull-requests` apply, **one commit can start two pipelines**; accept the cost or design triggers to prevent unnecessary duplication.

### 8.2. Example Running Only on PRs

This is an **alternative configuration** to `default` if the team only wants automated CI on internal PRs:

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  pull-requests:
    "**":
      - step:
          name: Maven PR verification
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
```

`"**"` is a pattern matching multiple **source branch** names. To target destination branches or advanced conditions, use dedicated supported features/triggers rather than assuming YAML key `"**"` means "all PRs into `main`".

### 8.3. Example Separating `main` and Other Branches

```yaml
image: maven:3.9-eclipse-temurin-21

pipelines:
  default:
    - step:
        name: Verify feature branches
        caches:
          - maven
        script:
          - mvn -B -ntp clean verify
  branches:
    main:
      - step:
          name: Verify main
          caches:
            - maven
          script:
            - mvn -B -ntp clean verify
          artifacts:
            - "target/*.jar"
```

For `main`, the dedicated branch selector runs; for unmatched branches, `default` runs. This config **does not auto-deploy production**. Protected branches still require branch permissions and merge checks per policy.

## 9. Checking Results on Bitbucket and Linking to PRs

After pushing the YAML file to a permitted feature branch:

1. Open **Repository → Pipelines**; locate the run matching the pushed branch and commit.
2. Open the run and select a **step**; check `java -version`, `mvn -version`, or `./gradlew --version`.
3. Read logs in sequence: **dependency resolution → compile → tests → package**.
4. Inspect exit codes/step statuses and test failures; check JUnit/Surefire XML if available.
5. If artifacts exist, open the **Artifacts** tab and confirm real JARs/reports were saved.
6. Open the PR; cross-check the **source commit** under review with **Builds** and executed pipeline runs.
7. If the author pushes new commits, require re-testing on the new commit/diff rather than relying on an old commit's green result.
8. When merge checks are enabled, read every rule: required successful builds, approvals, tasks, and in-progress states.

A **SUCCESSFUL** build only means **configured** commands/checks completed cleanly. If `mvn verify` ran no integration tests or `gradlew build` was configured to skip tests, a green icon does not prove everything was tested.

### 9.1. How to Confirm Maven/Gradle Tests Actually Ran

Maven:
- Inspect `Tests run`, `Failures`, and `Errors` in Surefire/Failsafe logs.
- Confirm `target/surefire-reports` or `target/failsafe-reports` contains corresponding XML files.
- If it reports `No tests to run`, check test names/paths and plugin configuration.

Gradle:
- Check output of `:test` or relevant test tasks.
- Inspect reports in `build/test-results/test/` or the project-configured directory.
- If tasks report `UP-TO-DATE` or `NO-SOURCE`, note clearly that while valid Gradle behavior, **it does not mean tests were freshly executed**.

## 10. Projects Needing Private Dependencies or External Services

### 10.1. Private Maven Repositories

Projects may fetch dependencies from an internal artifact registry. In that case:

- Store `MAVEN_REPO_USER`/`MAVEN_REPO_TOKEN` as **secured repository variables** or via a managed secret mechanism.
- Use a Maven `settings.xml` generated safely at runtime or a config file **containing no real credentials**.
- If keeping `settings.xml` in the repository, store only structure/repository IDs referencing environment variables, never raw tokens.
- Pass `-s` accurately to `mvn` when needed.
- Never print `settings.xml` contents after substituting passwords, and never upload credential files as artifacts.

Illustrative example invoking Maven when `settings-ci.xml` is safely prepared without static secrets:

```bash
mvn -B -ntp -s settings-ci.xml clean verify
```

### 10.2. Private Gradle Repositories

Gradle can read users/tokens from environment variables when configuring repositories, yet never hardcode passwords into `build.gradle.kts` or upload full project logs containing credentials.

Specifically, **pull requests from untrusted code** must have restricted access to secured variables and privileged runners. `bitbucket-pipelines.yml` and build scripts are **executable code**, not safe metadata. Never let CI steps automatically hold deploy rights simply because tests run on feature branches.

### 10.3. Integration Tests Needing Databases or Services

If tests need PostgreSQL, Redis, or other services, configure **service containers** in Pipelines (or supply approved test endpoints). Never substitute production DB hosts into CI tests. Pin service image versions and test fixtures appropriately, ensuring no sensitive data enters artifacts or logs.

## 11. Common Errors and Resolutions

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Pipeline does not start | Pipelines disabled, YAML misplaced, trigger mismatch | Check Pipelines settings, root `bitbucket-pipelines.yml`, and selector/branch. |
| YAML rejected | Bad indentation/tabs, duplicate `pipelines`, `script` at wrong level | Use Bitbucket YAML validator; verify root/step syntax. |
| Docker image fails to pull | Nonexistent tag, registry/network blocked | Verify image tag/digest and registry reachability. |
| `mvn: command not found` | Using JDK-only image or missing Maven | Pick a Maven image or use a valid Maven Wrapper. |
| `java: command not found` | Image lacks required JDK/runtime | Pick a compatible Java/JDK image, log `java -version`. |
| `invalid target release: 21` | JDK older than compiler release | Check `java -version`, switch image or adjust toolchain per project. |
| `Unsupported class file major version` | JDK/Gradle/plugin mismatch | Check Gradle Wrapper, Java runtime, and plugin versions. |
| `./gradlew: Permission denied` | Script lacks executable bit | `chmod +x gradlew` and commit proper file mode. |
| `/bin/sh^M: bad interpreter` | CRLF line endings in shell script | Convert scripts to LF and configure Git accordingly. |
| Missing wrapper JAR or properties | `gradle/wrapper` or Maven wrapper files omitted from commit | Add valid wrapper files from trusted source; review checksums/URLs. |
| Maven `Could not resolve dependencies` | Registry unavailable, proxy, credentials, or cache | Inspect network/401 errors, verify settings and secrets; never print tokens. |
| Slow Gradle distribution download | Wrapper distribution uncached | Check network, consider properly scoped custom cache. |
| Tests fail in CI yet pass locally | JDK, timezone, locale, test data, or race conditions | Compare environment versions, reproduce in matching image, fix flaky tests. |
| `No tests to run` or `NO-SOURCE` | No tests found or config skips tests | Check test names, plugins, and source sets. |
| JAR artifact missing | No JAR built, wrong path, multi-module output | Inspect `target`/`build/libs` and fix glob path. |
| Test logs exist yet Tests tab missing | Test parser did not detect XML or zero failed tests to display | Verify XML path, parser limits, use logs/artifacts. |
| Cache unused | First run, expired cache, path mismatch | Check cache logs; builds must still work on empty cache. |
| Two pipelines on PR | `default` and `pull-requests` both match | Review selectors; decide whether to keep both or adjust. |
| CI green yet PR unmergeable | Missing approvals/tasks/other build checks or merge permissions | Check PR merge checklist, branch restrictions, and merge checks. |
| Build queued / no worker | Quota, runner config, or capacity | Check Pipelines settings, online runners/labels, and limits. |

## 12. Guided Hands-On Practice

### 12.1. Context

The team has a Java lab repository `nhom-san-pham/java-ci-lab`, protected destination branch `main`, Write permission on feature branches, and permission to view Pipelines. Pick **either** Maven or Gradle depending on the real project; do not mix two build files just to "test".

### 12.2. Part A — Identify JDK / Build Tool

1. Inspect `pom.xml` or `build.gradle(.kts)`.
2. Identify Java release/toolchain: 17, 21, or another version.
3. For Gradle, check `gradlew` and wrapper files; for Maven, check `mvnw` if present.
4. On your dev machine, run **one** flow:

```bash
# Maven project:
java -version
mvn -version
mvn -B -ntp clean verify

# Or Gradle project:
java -version
./gradlew --version
./gradlew --no-daemon clean build
```

You do not need to run both on the same repository; these commands only apply when corresponding build files and tools exist.

### 12.3. Part B — Create the Pipeline

1. Create feature branch `feature/java-ci` from a team-approved base branch.
2. Add `bitbucket-pipelines.yml` choosing Maven (**Section 5**) or Gradle (**Section 6**).
3. Select an image with the right JDK and verify `java -version`.
4. Configure build-tool caching, test execution, and artifact paths matching real folders.
5. Validate YAML with the validator, commit, and push to the lab repository.
6. Open Pipelines and record run URL, commit hash, step status, and duration.
7. If CI fails, read logs and fix the root cause; never add `|| true` or skip tests just for a "green" build.
8. Open a PR to `main`, attaching test result evidence from the commit under review.

### 12.4. Part C — Verify Cache, Artifacts, and Intentional Failure

In the permitted lab environment:

- Run two consecutive builds without changing dependencies; compare cache restoration and download logs without assuming the second run is always faster.
- Confirm JAR and XML test files exist at expected paths; adjust artifact globs for multi-module projects.
- Introduce **one intentionally failing test** on the feature branch and push; confirm the step turns FAILED and logs/test reports record the failure.
- Fix the test, push a new commit, and confirm the new build is SUCCESSFUL.
- Never disable tests, alter log outputs, or auto-deploy the app.

### 12.5. Result Report Template

| Field | Value to Record |
| --- | --- |
| Repository / PR | Workspace, repository, PR ID |
| Source / destination | Source branch and destination branch |
| Build tool | Maven or Gradle; version |
| JDK | Java release and image/tag or digest |
| Verified commit | Full commit hash |
| Pipeline config | Trigger, cache, step script |
| Tests | Tests run, pass/fail, XML report |
| Artifact | Confirmed JAR/report name and path |
| Outcome | SUCCESSFUL or FAILED with root cause |
| Security | No exposed tokens, secrets, or credentials |
| Assessment | Sufficient evidence for review/merge checks? |

### 12.6. Completion Criteria

The lab passes when learners demonstrate:
- YAML is accepted by Pipelines and executes on the **right Java version**.
- Maven `verify` or Gradle `build` genuinely runs project tests.
- CI fails when tests fail and succeeds after fixing.
- Caches do not corrupt results; artifacts/reports appear in expected locations.
- Reviewers can match results to the **exact commit** in the PR.

## 13. Self-Check Questions

1. Which file configures Bitbucket Pipelines, and where must it live?
2. Why verify `java -version` and `mvn/gradlew --version` during builds?
3. How do Maven `test`, `package`, and `verify` differ?
4. Why is the Gradle Wrapper usually more reliable than installing the latest Gradle on every run?
5. If `./gradlew build` runs on a project declaring zero tests, what does a green pipeline prove?
6. Where are `maven` and `gradle` caches stored, and how do they differ from artifacts?
7. If the actual JAR lives in `service/target/`, why is `target/*.jar` empty?
8. Why can `default` plus `pull-requests` trigger two pipelines?
9. How does Bitbucket Cloud handle PR pipelines from forks under the standard mechanism?
10. Is an absent Tests tab sufficient to conclude tests did not run?
11. Why must secured variables never be printed to logs or embedded in PR YAML?
12. Does a successful pipeline automatically replace approvals, branch permissions, and merge checks?
13. If a new commit is pushed after a green build, what must reviewers do?
14. How does incompatibility between Java 21 and an older Gradle Wrapper manifest?

## 14. Completion Checklist

- [ ] I can identify whether a project uses Maven or Gradle from its build files.
- [ ] I know how to pick a Linux Docker image with the right JDK and verify versions in logs.
- [ ] I place `bitbucket-pipelines.yml` at root and understand image/pipelines/step/script structure.
- [ ] I can write a Maven pipeline using `mvn -B -ntp clean verify`.
- [ ] I can write a Gradle pipeline using the Wrapper and `./gradlew --no-daemon clean build`.
- [ ] I know how to select `default`, `branches`, and `pull-requests` while avoiding needless duplicates.
- [ ] I distinguish dependency caches, JAR artifacts, and XML test reports.
- [ ] I verify tests actually ran and know how to find stack traces in logs.
- [ ] I can troubleshoot Java version, Gradle Wrapper, dependency, registry, and artifact path errors.
- [ ] I keep secrets out of YAML, Git, and logs, and avoid excessive Admin privileges.
- [ ] I cross-check pipeline builds against commits and PR merge checklists.
- [ ] I practiced a failing test and fixed it to green on a permitted repository.

**Conclusion:** A reliable Java pipeline in Bitbucket Cloud is more than a runnable build command. It requires **compatible JDK and build tools**, **proper trigger configuration**, **verifiable tests**, **clear caches/artifacts**, and **safe CI permissions**. Combined with PR reviews, branch permissions, and merge checks, Pipelines helps teams catch bugs early before merging and releasing.

## Official References

- [Java with Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/java-with-bitbucket-pipelines/)
- [Get started with Bitbucket Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/get-started-with-bitbucket-pipelines/)
- [Configure your first pipeline — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/configure-your-first-pipeline/)
- [Pipeline start conditions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/)
- [Caches — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/cache-dependencies/)
- [Pipeline artifacts — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/use-bitbucket-artifacts-in-step/)
- [Test reporting in Pipelines — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/test-reporting-in-pipelines/)
- [Variables and secrets — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/)
- [Docker image options — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/docker-image-options/)
- [Gradle: Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html)
- [Apache Maven: Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Gradle Wrapper — Gradle documentation](https://docs.gradle.org/current/userguide/gradle_wrapper.html)
