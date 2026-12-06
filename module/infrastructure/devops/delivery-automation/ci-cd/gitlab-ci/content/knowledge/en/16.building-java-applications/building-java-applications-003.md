# Building, Testing, and Packaging According to the Tool's Lifecycle

This lesson belongs to the **Building Java Applications** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches how to design GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

A Java application typically goes through fetching dependencies, compiling main source code, compiling tests, running tests, packaging a JAR/WAR, and verifying the output before release. Both Maven and Gradle automate these steps, but organize work differently: Maven uses lifecycles with ordered phases, while Gradle builds a task graph from tasks and their dependency relationships. When bringing this workflow into GitLab CI/CD, you must invoke the right tool commands, understand which steps each command triggers, and store the right build outputs.

## 1. What Does a Java Build Lifecycle Include?

Whether using Maven or Gradle, a Java build process typically includes these tasks:

1. **Preparation:** determine the JDK version, build tool, project configuration, and dependencies.
2. **Input validation:** verify project structure, configuration, and prerequisites before compiling.
3. **Compilation:** compile main source code and test source code.
4. **Testing:** run unit tests and configured integration checks.
5. **Packaging:** produce a JAR, WAR, or another archive format suited to the application.
6. **Verification:** run additional checks, inspect package contents, and generate reports.
7. **Storage or release:** save the build package as a pipeline artifact or publish it to a package repository.

Not every build command runs all of the steps above. For instance, a compile-only command may skip tests; a packaging command may not run checks bound after the package phase. You must know the command you are calling and the project's plugin/task configuration to determine exactly what will execute.

## 2. Maven: Lifecycles and Phases

Maven organizes builds around lifecycles. A lifecycle is a sequence of phases executed in order. When you invoke a phase, Maven runs that phase along with every preceding phase in the same lifecycle.

Three common standard lifecycles:

| Lifecycle | Purpose | Example Phases |
| --- | --- | --- |
| `clean` | Remove outputs from previous builds | `pre-clean`, `clean`, `post-clean` |
| `default` | Validate, compile, test, package, and install/deploy artifacts | `validate`, `compile`, `test`, `package`, `verify`, `install`, `deploy` |
| `site` | Generate and deploy the project documentation site | `pre-site`, `site`, `post-site`, `site-deploy` |

Key phases in the `default` lifecycle:

| Phase | Typical Work Bound to the Phase |
| --- | --- |
| `validate` | Check that the project is valid and all necessary information is available |
| `compile` | Compile the main source code |
| `test-compile` | Compile the test source code |
| `test` | Run unit tests using the configured test plugin, typically Maven Surefire Plugin |
| `package` | Package outputs into a JAR or WAR according to the project's packaging type |
| `verify` | Run additional checks to verify the package meets quality criteria; integration tests may be bound to related phases |
| `install` | Install the artifact into the local Maven repository so other projects in the same build environment can use it |
| `deploy` | Push the artifact to a configured remote Maven repository |

Example:

```bash
mvn clean verify
```

This command runs the `clean` lifecycle to remove old outputs, then executes the `default` lifecycle up through the `verify` phase. Preceding phases in the default lifecycle also run, including compilation, testing, and packaging according to the project's plugin configuration.

Common commands:

```bash
mvn validate
mvn test
mvn package
mvn verify
mvn install
mvn deploy
```

Choose the phase based on your goal. `mvn package` builds the archive after preceding phases, whereas `mvn verify` also runs verification steps bound after packaging. `mvn install` puts the artifact into the local repository. `mvn deploy` pushes the artifact to a remote repository; it does not automatically deploy the application to production servers or Kubernetes.

### Phases and Plugin Goals

A phase is a checkpoint in a lifecycle; a plugin goal is a specific action executed by a plugin. Maven binds goals to phases via plugin configuration and packaging type. For example, Maven Compiler Plugin binds its compile goal to the `compile` phase, while Maven Surefire Plugin runs tests in the `test` phase.

Because goals depend on plugins and project configuration, two projects running `mvn verify` may execute different detailed steps. When you need to know for sure, inspect `pom.xml`, active profiles, and Maven logs to see which goals are invoked.

## 3. Standardizing Maven Configuration for CI

Maven projects declare configuration in `pom.xml`. For consistent builds between developer machines and GitLab Runner, explicitly define the Java version and encoding. Example properties configuration:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <project.reporting.outputEncoding>UTF-8</project.reporting.outputEncoding>
</properties>
```

`maven.compiler.release` instructs the compiler to generate bytecode and enforce APIs for the selected Java version. The Maven Compiler Plugin version must support this property. The Runner's JDK version must also be compatible with the project's target release.

Commit Maven Wrapper to the repository (`mvnw`, `mvnw.cmd`, and `.mvn/wrapper`). The wrapper pins the Maven version specified by the project so developer machines and CI use the exact same version without relying on a host-installed Maven.

In GitLab CI, invoke the wrapper:

```bash
./mvnw --batch-mode --no-transfer-progress clean verify
```

On Windows, the equivalent script is `mvnw.cmd`. On Linux Runners, ensure `mvnw` has execute permissions. If the repository does not use a wrapper, you may invoke `mvn`, provided you control the Maven version in the image or Runner.

### Maven Output Locations

In a typical Maven project:

- Main source code is in `src/main/java/`.
- Test source code is in `src/test/java/`.
- Main resources are in `src/main/resources/`.
- Test resources are in `src/test/resources/`.
- Build outputs live under `target/`.
- JAR packages are typically at `target/<artifactId>-<version>.jar`.
- Surefire JUnit reports are typically in `target/surefire-reports/`.

Multi-module projects can create separate `target/` directories inside each module. When configuring pipeline artifacts, specify the actual output paths rather than assuming there is only a single `target/` directory at the root.

## 4. Gradle: Build Lifecycle and Task Graph

Gradle structures each build across three main phases:

1. **Initialization:** determine which projects participate in the build, load settings, and create project instances.
2. **Configuration:** read build scripts, configure projects, and determine which tasks need to run.
3. **Execution:** execute the constructed task graph according to task dependency relationships.

Gradle does not use a linear sequence of phases like Maven. When a task is requested, Gradle resolves the required dependent tasks and executes the task graph. The Java plugin adds common tasks:

| Task | Purpose |
| --- | --- |
| `clean` | Delete the build output directory |
| `compileJava` | Compile main source code |
| `compileTestJava` | Compile test source code |
| `test` | Run the configured test task |
| `jar` | Assemble a JAR from the main source set outputs |
| `assemble` | Assemble the project's artifacts |
| `check` | Run verification tasks, typically including `test` |
| `build` | Aggregate task depending on `check` and `assemble` |

Example:

```bash
./gradlew clean build
```

This command runs the `clean` task, followed by the `build` task. With the default Java plugin, `build` pulls in `check` and `assemble`; `check` includes tests and `assemble` creates packaged outputs. Other plugins can add tasks and dependency edges to the graph.

Useful commands:

```bash
./gradlew tasks
./gradlew test
./gradlew jar
./gradlew assemble
./gradlew check
./gradlew build
./gradlew clean build
```

`tasks` lists available tasks. `test` runs only the relevant test branch; `jar` produces the JAR; `build` is the standard aggregate choice in CI because it combines verification and packaging according to the project's task graph.

### Gradle Wrapper and Java Toolchain

Commit Gradle Wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle-wrapper.properties`) so every environment uses the same Gradle version. In CI, call `./gradlew` instead of relying on a globally installed Gradle.

You can declare a Java toolchain in `build.gradle`:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Toolchains let Gradle select the right JDK to compile and run tasks. The Runner must still be able to download or supply the toolchain according to network configuration and environment policy. Do not assume that merely using a particular JDK in the container means the project has configured the matching toolchain.

### Gradle Output Locations

With the standard Java plugin:

- Main source code is in `src/main/java/`.
- Test source code is in `src/test/java/`.
- Compilation outputs and reports live under `build/`.
- JARs are typically in `build/libs/`.
- HTML test reports are typically in `build/reports/tests/test/`.
- XML test results are typically in `build/test-results/test/`.

In multi-module projects, each subproject may have its own `build/` directory. Adjust artifact paths to match the actual layout, e.g., `app/build/libs/` instead of only `build/libs/`.

## 5. How Maven and Gradle Differ in Choosing the Endpoint

| Need | Maven | Gradle |
| --- | --- | --- |
| Remove old outputs | `mvn clean` | `./gradlew clean` |
| Run unit tests only | `mvn test` | `./gradlew test` |
| Create package | `mvn package` | `./gradlew assemble` or a specific packaging task like `jar` |
| Run checks before saving/publishing | `mvn verify` | `./gradlew check` |
| Combined verification and packaging | Typically `mvn verify` | Typically `./gradlew build` |
| Install artifact into local repository | `mvn install` | No direct equivalent phase; use publication/repository configuration if needed |
| Publish artifact to remote repository | `mvn deploy` per Maven config | Typically configure `publishing` and run the corresponding publish task |

Do not mechanically translate every Maven phase into a similarly named Gradle task. Maven phases are lifecycle milestones; Gradle tasks are nodes in a task graph. Each tool's plugins determine actual dependencies and behavior.

## 6. Testing and Packaging Must Be Explicitly Linked

In CI, a green pipeline is meaningful only if jobs actually ran the necessary steps. Common mistakes include:

- Running `compile` or `compileJava` and assuming testing was done. Successful compilation does not prove unit tests ran.
- Running Maven `package` while expecting checks bound to the `verify` phase to have executed.
- Running Gradle `jar` and assuming the `check` task executed as well. `jar` is not equivalent to `build`.
- Passing flags to skip tests to shorten CI time without a replacement test job.
- Saving artifacts from the wrong path or capturing stale files left over from a prior run.

With Maven, `mvn verify` is generally the right endpoint for a CI verification job because it runs earlier phases in the default lifecycle plus checks bound up to `verify`. With the Gradle Java plugin, `./gradlew build` is usually appropriate because it depends on both `check` and `assemble`.

If a pipeline splits testing and packaging into separate jobs, weigh the cost of rebuilding, artifact handoff, and whether both jobs use the same commit and configuration. For many projects, a single job running `clean verify` or `clean build` and saving outputs is simpler and easier to trace; split jobs when you need parallelism or distinct environments.

## 7. GitLab CI Example for a Maven Project

The example below assumes the project has Maven Wrapper, JDK 21, Maven Surefire producing JUnit XML, and a JAR packaged in `target/`:

```yaml
stages:
  - verify

maven_verify:
  stage: verify
  image: eclipse-temurin:21-jdk
  variables:
    MAVEN_REPO_LOCAL: "$CI_PROJECT_DIR/.m2/repository"
  cache:
    key:
      files:
        - pom.xml
    paths:
      - .m2/repository/
  script:
    - chmod +x mvnw
    - ./mvnw --batch-mode --no-transfer-progress -Dmaven.repo.local="$MAVEN_REPO_LOCAL" clean verify
  artifacts:
    when: always
    reports:
      junit: target/surefire-reports/TEST-*.xml
    paths:
      - target/*.jar
      - target/surefire-reports/
    expire_in: 1 week
```

Explanation:

1. The job runs in a JDK 21 image; Maven is downloaded at the version specified in the Wrapper.
2. The local Maven repository is placed in `.m2/repository/` inside the workspace so GitLab can cache dependencies.
3. The cache key is derived from `pom.xml`; when dependencies change, a fresh cache is created under the new key.
4. `clean verify` clears old outputs and runs build, test, package, and configured verify steps.
5. JUnit XML is declared via `reports:junit` so GitLab renders test results.
6. The JAR and Surefire reports directory are stored as artifacts for download or investigation. `when: always` retains paths on failure if the Runner reaches the upload step.

For multi-module Maven projects, adjust report and JAR paths per module, such as `module-a/target/surefire-reports/TEST-*.xml` or `module-a/target/*.jar`. If the project uses Maven Failsafe for integration tests, add the corresponding report path such as `target/failsafe-reports/TEST-*.xml`.

## 8. GitLab CI Example for a Gradle Project

The example below assumes the project has Gradle Wrapper, the Java plugin, and JDK 21:

```yaml
stages:
  - verify

gradle_build:
  stage: verify
  image: eclipse-temurin:21-jdk
  variables:
    GRADLE_USER_HOME: "$CI_PROJECT_DIR/.gradle"
  cache:
    key:
      files:
        - gradle/wrapper/gradle-wrapper.properties
    paths:
      - .gradle/caches/
      - .gradle/wrapper/
  script:
    - chmod +x gradlew
    - ./gradlew --no-daemon clean build
  artifacts:
    when: always
    reports:
      junit: build/test-results/test/*.xml
    paths:
      - build/libs/*.jar
      - build/reports/tests/test/
    expire_in: 1 week
```

Explanation:

1. `GRADLE_USER_HOME` places Gradle's cache inside the workspace so the Runner can store downloaded dependencies and distributions.
2. The cache key is based on `gradle-wrapper.properties`, separating caches by Wrapper version.
3. `./gradlew clean build` removes old outputs and executes the `build` task graph, typically including `check` and `assemble` with the Java plugin.
4. JUnit XML is sent to GitLab to display test results.
5. The JAR and HTML test reports are saved as artifacts for download or debugging.

For multi-module projects, adjust report and JAR paths per subproject. If the project uses Kotlin DSL (`build.gradle.kts`) or other test plugins, verify the actual report paths before declaring artifacts.

## 9. Caches, Artifacts, and Build Outputs

Both caches and artifacts can hold files produced during a build, but they serve different purposes:

| Mechanism | Used For | Examples |
| --- | --- | --- |
| Cache | Speeding up subsequent runs by reusing re-downloadable or re-creatable data | Maven local repository `.m2/repository/`, Gradle caches |
| Artifact | Storing outputs that need retrieval, inspection, or handoff to downstream jobs | JAR/WAR files, test reports, build metadata files |

Do not use cache as the sole channel to pass a JAR between jobs. A cache may fail to restore, change by key, or be evicted. If a deploy job needs the exact package built by an earlier job, use artifacts and declare `needs:artifacts` or the appropriate dependency.

A package should be built once and promoted across environments. Do not rebuild in the production job if the goal is to deploy the exact binary tested in earlier jobs; pass the artifact along with checksums/metadata to trace commit and version.

## 10. Publishing Packages and Deploying Applications Are Two Separate Tasks

In Maven, the `deploy` phase typically publishes artifacts to a remote Maven repository. In Gradle, tasks from the `maven-publish` plugin publish publications to a configured repository. This puts the build package into a distribution repository so other projects or systems can download it.

Deploying an application means delivering that package to a runtime environment such as staging, production, servers, or Kubernetes. These two tasks can live in different stages of GitLab CI/CD:

```mermaid
flowchart TD
    A[Build and test] --> B[Package JAR/WAR]
    B --> C[Store GitLab artifact]
    C --> D[Publish package to repository]
    D --> E[Deploy artifact to staging]
    E --> F[Verify staging and approve]
    F --> G[Deploy same artifact to production]
```

Credentials for package repositories or deployment environments must be stored in CI/CD variables or a secret manager, tightly scoped, and never printed to logs. For Maven, configure credentials in `settings.xml` supplied via a protected variable; for Gradle, read repository credentials from environment variables or a secret store. Never commit passwords or tokens into `pom.xml`, `build.gradle`, or the repository.

## 11. Troubleshooting Errors by Tool Step

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Wrapper fails to run | Missing execute permission, missing wrapper files, or broken wrapper config | Inspect `mvnw`/`gradlew`, files in `.mvn/wrapper` or `gradle/wrapper`, and executable mode |
| Cannot download dependencies | Network, proxy, repository credentials, or repository mirror | Check dependency download logs, settings, and environment variables; do not print secrets |
| Maven compile error | Incompatible JDK/release, source error, or dependency error | Check `maven.compiler.release`, Maven Compiler Plugin, and active JDK |
| Maven tests do not run | Test provider/plugin, naming pattern, or skip-tests configuration | Inspect Surefire/Failsafe, test classes, and test-skipping properties |
| Maven package succeeds but checks are missing | Pipeline stopped at `package` instead of `verify` | Run the appropriate phase and inspect goals bound to the lifecycle |
| Gradle `jar` runs but tests do not | Only the packaging task was invoked, not `check`/`build` | Run `./gradlew build` or an explicit test task as needed |
| Gradle picks the wrong JDK | Toolchain not configured or JDK unavailable/cannot be downloaded | Check toolchain config, toolchain repositories, and Runner environment |
| GitLab cannot find JAR/reports | `artifacts:paths` or `reports:junit` mismatches project layout | Inspect build logs and list actual outputs before adjusting paths |
| Downstream job uses wrong binary | Used cache or rebuilt instead of consuming verified artifact | Pass artifacts explicitly and attach commit/checksum metadata |

When troubleshooting, read logs in order: Wrapper/tool version, JDK, dependency resolution, compilation, tests, packaging, and artifact upload. This pinpoints whether the failure lies in environment setup, lifecycle/task graph execution, or output collection.

## 12. Self-Check Scenarios

**Scenario 1:** A team runs `mvn package` and sees the JAR produced. Can they conclude that all steps bound to the `verify` phase ran?

**Answer:** No. `package` stops before subsequent phases, including `verify`. If checks bound up to the verify phase are required, run `mvn verify` or `mvn clean verify`.

**Scenario 2:** A job runs `./gradlew jar` successfully. Does that guarantee the `test` task ran?

**Answer:** No. `jar` is a packaging task; do not assume it triggers `check` or `test`. Use `./gradlew build` or explicitly invoke the test task when testing is required.

**Scenario 3:** Why should CI use `./mvnw` or `./gradlew` instead of whatever Maven/Gradle version happens to be installed on the Runner?

**Answer:** Wrappers lock the tool version inside the repository, keeping builds consistent between developer machines and CI while reducing dependence on global Runner setup.

**Scenario 4:** A Maven job runs `mvn deploy`, yet the application has not appeared in production. Did Maven deploy fail?

**Answer:** Not necessarily. Maven `deploy` publishes artifacts to a remote Maven repository. Deploying the application to staging/production is a separate step requiring a deploy job and target runtime infrastructure.

**Scenario 5:** A build job creates `target/app.jar`, and a subsequent deploy job cannot find the file. What should you check?

**Answer:** Each job usually runs in its own workspace/container. Declare `target/*.jar` in the build job's artifacts and configure the deploy job to download artifacts via `needs:artifacts` or appropriate dependencies. Dependency caching does not replace output artifacts.

## Conclusion

Maven uses lifecycles and phases to define sequences of work; Gradle uses a task graph and task dependency relationships. With Maven, `clean verify` is usually appropriate for CI jobs that compile, test, package, and verify. With the Gradle Java plugin, `clean build` typically runs both checks and packaging. Use Wrappers to lock tool versions, configure compatible JDKs, save test reports and JAR/WAR packages as artifacts, and clearly separate publishing packages from deploying applications to runtime environments.
