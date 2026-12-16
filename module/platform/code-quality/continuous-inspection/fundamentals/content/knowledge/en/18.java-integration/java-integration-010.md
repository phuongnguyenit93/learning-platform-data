# Reusing the Same Verification Configuration and Commands Locally

In a Java project with continuous code quality inspection, developers typically run builds, tests, formatters, linters, static analysis, and coverage locally before opening a pull request (PR). CI reruns those checks on a runner to confirm changes meet team standards. If local machines and CI use different configurations, tool versions, or commands, results can diverge: code works on one machine yet fails on another, findings appear only in CI, or coverage reports fail to match analyzed code.

The goal of Java integration is to **define verification configuration and commands in a single shareable place** so both developers and CI use them. With Maven or Gradle, project wrappers, build configuration managed in Git, and versioned analysis rules reduce drift. Teams can still allow fast checks during development, yet must maintain a standard verification command to produce consistent evidence before merging.

## 1. Why Do Local Machines and CI Need the Same Configuration?

When configuration is fragmented, each environment may unintentionally enforce different standards:

- The IDE formats code using personal rules, while CI uses Checkstyle or a formatter with a different configuration.
- Developer machines run a newer or older JDK than the runner.
- Local machines run one set of tests, while CI runs another or uses a different Maven profile.
- Static analysis plugins have differing versions, causing findings to shift.
- Coverage reports are generated locally, yet CI fails to pick them up due to different paths or formats.
- Some rules run only in CI, causing errors to surface late in the review cycle.
- Local scripts and pipeline configs each hold separate commands that gradually drift apart when edited.

When the same configuration is stored in the repository and the same standard command is used both locally and in CI, teams can:

1. Catch violations early before creating a PR.
2. Reproduce CI failures locally more easily.
3. Reduce discrepancies caused by build tool and plugin versions.
4. Review rule changes as part of code changes.
5. Track quality history by commit and applied configuration.

"Same configuration" does not mean every environment detail is identical. Local machines and CI may differ in OS, paths, credentials, or resources. What must align are tool versions, quality rules, verification targets, and report generation; environment differences must be managed explicitly.

## 2. Components That Should Be Managed in the Repository

A Java project may use Maven or Gradle. Specific structures differ, yet the general principle is to keep settings affecting verification outcomes in the repository and review them via Git.

| Component | Examples | Purpose |
|---|---|---|
| Build tool wrapper | `mvnw`, `mvnw.cmd`, `gradlew`, `gradlew.bat`, wrapper directory | Uses the Maven/Gradle version selected for the project |
| Build configuration | `pom.xml`, `build.gradle`, `build.gradle.kts` | Declares dependencies, plugins, tasks, and lifecycle |
| Toolchain/JDK | Java toolchain or Maven toolchains config | Specifies the right JDK for compilation/testing |
| Rule configuration | `checkstyle.xml`, PMD, SpotBugs, or formatter configs | Shares analysis and formatting rules |
| Test configuration | JUnit, Surefire/Failsafe, or test task config | Keeps test execution consistent |
| Coverage configuration | JaCoCo configuration and coverage thresholds | Generates and checks coverage reports |
| Dependency versions | Parent POM, version catalog, dependency constraints, or lockfile | Limits divergence caused by dependency version drift |
| CI definition | Workflow/pipeline file | Invokes the repository's wrapper and standard tasks |

Do not commit files containing passwords, tokens, private keys, or personal paths into Git. Shared configurations should contain only environment variable names and non-sensitive defaults; CI fetches secrets from a secret store, while developers use appropriate local security mechanisms.

## 3. Using Maven Wrapper or Gradle Wrapper

Wrappers let a project specify the build tool version and provide a unified command without depending on pre-installed Maven/Gradle versions on individual machines.

### Maven Wrapper

Repositories typically contain files such as:

```text
mvnw
mvnw.cmd
.mvn/wrapper/maven-wrapper.properties
pom.xml
```

In `maven-wrapper.properties`, the project declares the Maven distribution to use. Developers and CI invoke the wrapper:

```bash
# Linux/macOS
./mvnw -B verify
```

```powershell
# Windows PowerShell
.\mvnw.cmd -B verify
```

`verify` runs preceding phases in the Maven lifecycle, including compile, test, and plugins bound to the lifecycle. Checkstyle, SpotBugs, or JaCoCo steps run only if the project has declared appropriate plugins and executions in the POM or parent POM. Simply calling `verify` does not automatically enable every quality tool.

### Gradle Wrapper

Repositories typically contain:

```text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.properties
settings.gradle.kts
build.gradle.kts
```

Developers and CI invoke the wrapper:

```bash
# Linux/macOS
./gradlew check
```

```powershell
# Windows PowerShell
.\gradlew.bat check
```

The `check` task is the entry point for project checks. Additional plugins and tasks must be configured as dependencies of `check` if the team wants them to run in the standard command. For example, coverage checks must be explicitly configured if `check` should enforce JaCoCo thresholds.

### What Wrappers Solve and What They Do Not Solve

Wrappers pin the Maven or Gradle version downloaded and executed. They do not automatically pin the JDK, environment variables, OS, backing services, or all application dependencies. Therefore, combine wrappers with JDK/toolchain, dependency, and test environment configuration.

## 4. Standardizing JDK and Java Toolchains

JDK differences are a common reason builds or analyzers yield different results. For instance, a developer uses JDK 21 while CI uses JDK 17; code may compile locally yet use APIs absent in CI's runtime.

### Selecting an Explicit JDK

Teams should agree on:

- Supported JDK version.
- Version used to compile and test.
- Target runtime version.
- How CI installs or selects the JDK.
- How IDEs and local machines pick the right toolchain.

### Gradle Java Toolchain

Example configuration in `build.gradle.kts`:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
```

Gradle uses the selected toolchain for appropriate Java tasks. If a project needs a separate compiler or test launcher, configure per task. Automatic JDK downloads depend on resolver configuration and environment; CI still must ensure the toolchain is available or permitted to download.

### Maven

In Maven, `maven.compiler.release` can specify language level, Java APIs, and target bytecode:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

This property alone does not guarantee Maven is running on JDK 21. If a specific JDK is needed for the compiler, projects can use the Maven Toolchains Plugin and configure toolchains per machine/runner. JDK installation paths typically differ between local machines and CI, so never commit machine-specific absolute paths into the repository.

### Checking the Environment Before Verification

These commands help detect mismatches:

```bash
java -version
```

```bash
# Maven
./mvnw -version
```

```bash
# Gradle
./gradlew --version
```

JDK info reported by the build tool should be compared with the target toolchain. `JAVA_HOME` can affect the JVM running Maven/Gradle; compiler toolchains can pick a different JDK for compile/test depending on configuration.

## 5. Placing Quality Rules and Plugins in a Single Source of Configuration

Rules that must be applied consistently should be declared in build configuration or version-controlled configuration files.

Examples of common Java components:

- **Checkstyle:** checks code conventions and structure against a rule set.
- **PMD:** detects certain code patterns risking maintainability issues or bugs.
- **SpotBugs:** analyzes bytecode to find potential bugs.
- **Formatter:** checks or formats code according to shared conventions.
- **JaCoCo:** collects coverage and can check coverage thresholds.
- **JUnit:** executes tests and produces test results.

These tools serve different purposes. Do not treat a formatter as a static analyzer or treat coverage as a substitute for test assertions. Choose the toolset according to language, architecture, and project risk.

### Maven: Declaring Plugins in POM

Conceptual example of centralized plugin management:

```xml
<properties>
    <checkstyle.plugin.version>PINNED_VERSION</checkstyle.plugin.version>
    <jacoco.plugin.version>PINNED_VERSION</jacoco.plugin.version>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-checkstyle-plugin</artifactId>
            <version>${checkstyle.plugin.version}</version>
            <configuration>
                <configLocation>config/checkstyle.xml</configLocation>
            </configuration>
            <executions>
                <execution>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

`PINNED_VERSION` is a placeholder for the plugin version selected by the project; replace it with a concrete version when implementing. This is a structural example, not a complete setup for every project. Declare other plugins such as JaCoCo, SpotBugs, or PMD separately, specify suitable phases, and configure thresholds per requirements.

For multi-module projects, plugin versions and shared configurations can be managed in a parent POM. Child modules inherit settings and declare only module-specific parts. Avoid duplicating the same plugin configuration across modules because they easily drift apart.

### Gradle: Declaring Plugins and Tasks in Build Scripts

Conceptual example:

```kotlin
plugins {
    java
    checkstyle
    jacoco
}

checkstyle {
    configFile = file("config/checkstyle.xml")
}

tasks.test {
    finalizedBy(tasks.jacocoTestReport)
}

tasks.check {
    dependsOn(tasks.jacocoTestCoverageVerification)
}
```

This example illustrates setting Checkstyle configuration and wiring JaCoCo reports/checks into the task lifecycle. Projects must declare appropriate plugin versions, configure reports, and set thresholds inside `jacocoTestCoverageVerification`. When using Gradle Kotlin DSL, verify available accessors and tasks against the actual Gradle/plugin versions.

### Do Not Duplicate Rules Across Tools

If the IDE, Maven/Gradle, and CI each define the same rule independently, they can gradually diverge. Do the following:

- Store shared rule files in the repository.
- Configure plugins to reference those exact files.
- Configure IDEs to import or use the corresponding rule sets when IDE plugins support it.
- Have CI invoke the build wrapper rather than maintaining a separate set of analysis commands.
- Review all changes to rules, thresholds, and plugin versions as technical changes affecting the whole team.

## 6. Choosing a Standard Verification Command

Every repository should have one standard command that developers can run before pushing and CI invokes as well. This command should cover mandatory project checks such as compilation, testing, lint/static analysis, and coverage verification.

Examples:

| Build Tool | Reference Standard Command | Contents Depend on Configuration |
|---|---|---|
| Maven | `./mvnw -B verify` | Plugin executions bound to the Maven lifecycle |
| Gradle | `./gradlew check` | Verification tasks wired into the `check` task |

Do not document one command in onboarding docs while the pipeline uses another. Preferably place commands in version-controlled scripts or invoke the wrapper and standard task directly from both local and CI.

### Fast Checks and Full Verification

While writing code, developers can run a fast subset of checks, such as tests for the module being edited or formatter checks. This reduces feedback time. Before creating a PR or merging, run the full command required by CI.

Name these two levels clearly:

- **Fast feedback:** a small set of checks for rapid feedback during development.
- **Full verification:** all required checks of the repository, using the same command as CI.

Fast feedback does not replace full verification. If a check runs only in CI because it is slow or requires backing services, state that clearly in documentation so developers know how to reproduce it when needed.

## 7. Example: Maven Using the Same Command Locally and in CI

Suppose a Maven project has a wrapper and a parent POM configuring compiler, Surefire, Checkstyle, SpotBugs, and JaCoCo. Plugins are bound to the lifecycle so `verify` runs all mandatory checks.

Developers on Windows run:

```powershell
.\mvnw.cmd -B verify
```

Developers on Linux/macOS run:

```bash
./mvnw -B verify
```

CI invokes the corresponding wrapper in the repository checkout:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4

  - name: Set up JDK
    uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: "21"
      cache: maven

  - name: Verify
    run: ./mvnw -B verify
```

This example uses GitHub Actions syntax; action names and versions must be verified and updated per repository policy. On Windows runners, use `mvnw.cmd`. What matters is that the wrapper command and lifecycle match local instructions, while CI explicitly declares the JDK and environment.

If the Checkstyle plugin runs only in a Maven profile, that profile must be activated in the standard command both locally and in CI, such as `./mvnw -B -Pquality verify`. Do not let local runs use the default profile while CI silently activates a quality profile undocumentedly.

## 8. Example: Gradle Using the Same Command Locally and in CI

With Gradle, teams can configure verification tasks and wire them into `check`. Developers run:

```powershell
.\gradlew.bat check
```

Or on Linux/macOS:

```bash
./gradlew check
```

CI invokes the same task:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4

  - name: Set up JDK
    uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: "21"

  - name: Verify
    run: ./gradlew check
```

If the project has a custom task like `qualityCheck`, decide whether that is the standard command and invoke the exact same task locally and in CI. Avoid having CI invoke `checkstyleMain`, `test`, and `jacocoTestCoverageVerification` separately while local docs instruct `check`; when tasks are added or removed, the two places can drift.

## 9. Synchronizing IDE Configuration with the Official Build

IDEs such as IntelliJ IDEA or Eclipse can surface errors and formatting immediately as developers write code. This is helpful feedback, yet IDEs can have their own plugins, caches, or settings.

To reduce drift:

- Import the project from `pom.xml` or Gradle build files rather than manually creating unsynchronized module configs.
- Select the exact JDK/project SDK and Gradle/Maven JVM required by the project.
- Use Checkstyle/formatter files in the repository if supported by IDE plugins.
- Synchronize code style, line endings, and encoding.
- Do not treat IDE warnings as a replacement for the standard wrapper command.
- If IDE and CLI yield different results, run the standard command from a terminal and check plugin versions, JDK, and import configuration.

IDEs assist early detection; build tools and CI remain the reproducible, reviewable source of verification.

## 10. Managing Environment Configuration Without Drifting Rules

Local machines and CI need the same quality rules, yet may need different environment values. Separate shared configuration from machine-dependent configuration.

### Configuration That Should Be Shared

- Maven/Gradle Wrapper version.
- Java toolchain or target JDK version.
- Plugin and dependency versions.
- Rule sets, coverage thresholds, and quality profiles.
- Test commands and report generation.
- Encoding, locale, or timezone if they affect results.

### Configuration That May Differ by Environment

- JDK installation paths and cache directories.
- Test service or database URLs.
- Credentials and tokens.
- Worker counts, memory limits, or timeouts per runner resources.
- Proxy or dependency mirror configuration.

Environment-specific values must be supplied via environment variables or managed configuration mechanisms. Never hardcode personal paths or secrets into POMs, Gradle build scripts, or rule files.

### Avoiding Machine-Dependent Tests

Tests can produce different results if they depend on timezones, locales, filesystem case sensitivity, fixed network ports, or external services. Do the following:

- Set timezone and locale explicitly if logic depends on them.
- Use temporary directories instead of absolute paths.
- Avoid assuming file ordering or test ordering unless guaranteed.
- Use versioned test containers or backing services when integration tests are needed.
- Clean up test data and resources after each run.
- Keep tests independent so they run reliably in parallel.

## 11. Keeping Dependencies and Plugins Reproducible

Wrappers pin the build tool, yet dependencies can still shift if dynamic versions are declared or controls are missing. To keep local/CI results stable:

- Declare plugin and dependency versions explicitly.
- Use dependency management or a parent POM for multi-module Maven projects.
- Use version catalogs, constraints, or dependency locking where appropriate in Gradle.
- Review dependency changes alongside build and test results.
- Update wrappers/plugins on a schedule and rerun full verification.
- Avoid `latest`, `+`, or uncontrolled version ranges in mandatory builds.

If CI uses dependency caches, caching is only for speed. Build results must not rely on stale unverified artifacts; maintain a way to refresh caches and re-resolve dependencies when discrepancies arise.

## 12. Handling Discrepancies Between Local and CI

When local commands pass yet CI fails, or vice versa, compare from environment down to inputs rather than guessing fixes.

| Symptom | Common Cause | How to Check |
|---|---|---|
| Local compile passes, CI compile fails | Different JDK, wrong toolchain, dependencies, or profile | Compare `java -version`, wrapper version, and full command |
| Local tests pass, CI tests fail | Timezone, locale, race conditions, services, or different test data | Check test reports, logs, environment, and parallel execution |
| CI has Checkstyle findings absent locally | Different plugin or rule config, or local missed that task | Confirm same wrapper, plugin version, config file, and lifecycle/task |
| Local has coverage yet CI does not | Wrong report path, artifact transfer, or import config | Check report file, scanner logs, and source path mapping |
| Findings shift between two runs | Analyzer/plugin version or rule profile changed | Compare versions, baseline, exclusions, and commit SHA |
| Fails only on Windows machines | Path case sensitivity, line endings, or shell scripts | Check paths, encoding, and use OS-appropriate wrapper scripts |
| Build passes only with local cache | Dependencies or generated artifacts missing in clean builds | Run a clean build and verify dependencies are fully declared |

### Investigation Procedure

1. Record the commit SHA and exact commands locally and in CI.
2. Compare JDK, Maven/Gradle Wrapper, plugin, and dependency versions.
3. Compare profiles, environment variables, and test configurations.
4. Inspect logs of the exact failing job and produced artifacts.
5. Try rerunning the same wrapper command in a clean environment or container matching CI.
6. Fix the root cause, add tests, or update instructions if needed.
7. Rerun the standard command and verify results on the new revision.

Do not work around discrepancies by disabling rules or dropping tests from CI without identifying the cause. If differences stem from valid environment requirements, document them clearly and ensure CI reflects supported configurations.

## 13. Updating Quality Configuration in a Controlled Way

Changing Checkstyle, PMD, SpotBugs, formatters, JaCoCo, or JDK versions can change finding counts and quality gate status. Treat such changes as team-wide impacts:

1. State the reason for the change and the problem being solved.
2. Update configuration or versions in the repository.
3. Run the standard command on the project or a representative module.
4. Review new findings, false positives, build time, and coverage.
5. Update local guidelines if commands or environment requirements change.
6. Review and merge the configuration change like a normal PR.
7. Monitor CI results after rollout.

For legacy projects, baselines or applying new rules to new code first may be needed. Even then, mandatory security and correctness rules must follow organizational policy; exceptions require rationale, an owner, and a review deadline.

## 14. Checklist for Consistent Local and CI Verification

- [ ] Repository has Maven Wrapper or Gradle Wrapper fully committed.
- [ ] Target JDK version is clearly documented and configured with toolchains where appropriate.
- [ ] Plugin, dependency, and build tool versions are pinned or centrally managed.
- [ ] Rule sets and formatter configurations live in the repository.
- [ ] Checkstyle/PMD/SpotBugs/JaCoCo are explicitly attached to the standard lifecycle or task.
- [ ] A single full verification command is documented and used in CI.
- [ ] Developers can run the same command via the wrapper on supported operating systems.
- [ ] Fast feedback is distinguished from full verification.
- [ ] IDEs import the exact build configuration and project JDK.
- [ ] Coverage/test reports are generated, stored, and imported for the exact revision.
- [ ] Environment variables and secrets are separated from shared configuration.
- [ ] Tests do not depend on personal paths, timezones, or unstable execution order.
- [ ] CI records commit SHA, tool versions, and links to reports.
- [ ] A comparison and reproduction workflow exists when local and CI diverge.
- [ ] Changes to rules/profiles/plugins are reviewed and impact-assessed before broad rollout.

## Conclusion

For consistent Java verification, teams must manage wrappers, JDK/toolchains, plugins, rule sets, tests, and coverage configuration in the repository, then standardize on one command invoked by both developers and CI. Maven can use `mvnw verify` and Gradle can use `gradlew check` once verification plugins are properly wired into the lifecycle/task. IDEs provide early feedback, while the wrapper command serves as the reproducible verification point. When versions, configurations, and revisions are recorded, teams reduce local–CI drift, catch issues earlier, and keep quality gate results trustworthy across commit, PR, and CI workflows.
