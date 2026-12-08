# Build Scripts and Plugins Are Executable Code on the Build Machine: Build Security Principles with Gradle

## 1. The Nature of a Gradle Build

When a user types `./gradlew test`, Gradle does not merely read a static configuration file and run the Java compiler. `settings.gradle`, `build.gradle`, additional scripts, `buildSrc`, included builds, and binary plugins are **executable code**. They can call Java/Groovy APIs, spawn processes, access the filesystem, read the environment, and make network connections within the **permissions of the account running Gradle**.

This is the core principle of **Build Security**:

> **Running a build for an untrusted repository means running code from that repository on your laptop or CI runner.** The Gradle DSL does not by itself provide an operating system sandbox to restrict the privileges of build scripts or plugins.

This happens even before the `compileJava`, `test`, or `build` task executes. During the configuration phase, Gradle evaluates build scripts and applies plugins. A plugin can execute logic immediately inside `Plugin.apply(Project)`. When an IDE automatically runs Gradle sync, build logic can run as well. The Wrapper shell/JAR is even executed **before** any Gradle build logic.

### 1.1. Lesson Objectives

After this lesson, you will be able to:
1. Explain why build scripts/plugins are executable code and are not automatically sandboxed.
2. Distinguish between Wrapper bootstrap, initialization, configuration, task execution, and configuration cache reuse.
3. Identify code execution points: `gradlew`, `settings.gradle`, `build.gradle`, `buildSrc`, included builds, init scripts, plugins, annotation processors, and tasks.
4. Assess OS/CI runner permissions, secrets, filesystem, network, and Gradle User Home.
5. Write and run a **Gradle Groovy DSL + Java 17 lab** with a harmless local Java plugin demonstrating that `Plugin.apply` runs during configuration, while `@TaskAction` only runs when the task is selected.
6. Verify the Wrapper JAR and Gradle distribution SHA-256 as two distinct bootstrap boundaries.
7. Control plugin/dependency repositories, versions, verification metadata, and build caches.
8. Design least-privilege CI for Pull Requests and separate the release pipeline.
9. Avoid false assumptions about `--offline`, `--dry-run`, `--no-daemon`, and `--configuration-cache`.
10. Know what to do if you suspect a build script/plugin has accessed data without authorization.

This lesson uses a Gradle Wrapper compatible with **Java 17**; the Java source can be run standalone with `javac`/`java`, and the plugin examples only write harmless logs; **there are no examples that read credentials or exfiltrate data**.

## 2. Trust Boundaries Model in Gradle

A Gradle run can pass through the following layers:

~~~text
Developer or CI runner
        |
        v
gradlew / gradlew.bat            (shell/batch executable)
        |
        v
gradle-wrapper.jar               (Java executable binary)
        |
        v
Gradle distribution / daemon
        |
        v
init scripts + settings.gradle   (initialization/configuration)
        |
        +--> pluginManagement, settings plugins
        +--> buildSrc / included plugin builds
        |
        v
build.gradle + binary plugins    (configuration)
        |
        +--> Plugin.apply(Project) runs
        +--> task registration/configuration
        |
        v
Selected tasks                    (execution)
        |
        +--> @TaskAction, Test, JavaCompile, Exec...
        |
        v
Build outputs, reports, caches, published artifacts
~~~

This is a **conceptual model**; not every project has every layer, and it does not assert the exact ordering of each included build. However, the common point is that many pieces of code run **before** a task action.

### 2.1. `settings.gradle` Is Also Code

~~~groovy
rootProject.name = 'security-lab'

println '[demo/settings] settings.gradle is being evaluated'
~~~

The `println` line runs when Gradle evaluates settings. It is not inside any task. If it were replaced with an I/O operation that has side effects, those side effects would also occur early. Therefore, review settings scripts with the same trust level as other automation scripts.

### 2.2. `build.gradle` Does Not Just Contain "Declarations"

~~~groovy
plugins {
    id 'java'
}

tasks.register('hello') {
    doLast {
        println 'Hello Gradle'
    }
}
~~~

In this example:
- The `java` plugin is applied when configuring the project.
- `tasks.register` registers a task, typically deferring configuration until needed.
- The code inside `doLast` runs when `hello` is executed.

However, `build.gradle` can also contain Groovy statements **outside** task actions. A binary Java plugin can do work immediately inside `apply`. You cannot infer permissions from task names alone.

### 2.3. `help` Is Not a Sandbox Mode

The following commands can evaluate build scripts/plugins:

~~~bash
./gradlew help
./gradlew tasks
./gradlew dependencies
./gradlew build --dry-run
~~~

`--dry-run` does not run normal task actions, but it does not prevent Gradle configuration code. `--offline` restricts dependency resolution network access; it **does not block plugin or script code already on the classpath**, nor is it an OS firewall. `--no-daemon` changes the process lifecycle; it **does not strip privileges** from the build code in that invocation.

`./gradlew --version` usually does not evaluate all project scripts, but **still executes the Wrapper script/JAR and Gradle bootstrap**. Do not use that command to inspect an untrusted Wrapper on its own.

### 2.4. Configuration Cache Does Not Make Code Safe

The Gradle configuration cache can skip the configuration phase when reusing a valid entry. However, the initial cache miss/population still runs scripts and applies plugins. The cache only optimizes configuration, not sandboxing; cache entries also carry their own risks regarding secrets and task state contents.

## 3. Sources of Executable Code to Review

| Source | Example | Security Implication |
| --- | --- | --- |
| Wrapper shell/batch | `gradlew`, `gradlew.bat` | First code executed when invoking the Wrapper |
| Wrapper Java binary | `gradle/wrapper/gradle-wrapper.jar` | Executes before distribution verification |
| Gradle settings | `settings.gradle(.kts)` | Can execute logic during initialization |
| Project build script | `build.gradle(.kts)` | Groovy/Kotlin code during configuration |
| Init scripts | `~/.gradle/init.d/*.gradle`, `-I` | Can apply across many of a user's builds |
| `buildSrc` | `buildSrc/src/main/java` | Code runs in the build runtime when used |
| Included builds | `pluginManagement.includeBuild('build-logic')` | Build logic from an independent source is loaded |
| Binary plugins | JAR and transitive dependencies | Implementation can run when applied |
| Precompiled convention plugins | Code from an included build | Also plugin code, not automatically sandboxed |
| Remote script plugin | `apply from:` | Another script source that can execute |
| Compile-time processors | Annotation processor JAR | Code executed during compilation |
| Test code/tools | JUnit, code generators | Code executed on the runner when tasks run |
| Tasks | `@TaskAction`, `Exec`, `JavaExec` | Can invoke OS/process/network depending on permissions |

**Do not equate** downloading a JAR with it necessarily running immediately. A Java library dependency might only be used at runtime, whereas a plugin dependency is loaded during configuration or an annotation processor is invoked in the compile phase. You must evaluate **the path from artifact to execution point**.

### 3.1. `buildSrc` and Included Builds

`buildSrc` is processed by Gradle to provide build logic; the source inside it is not "just for IDE support." An included build also has its own Gradle settings/build files, plugin implementations, and external dependencies. A PR changing `buildSrc` or `build-logic` can change the code running on CI before tests begin.

### 3.2. Init Scripts

The Gradle User Home, typically `~/.gradle`, stores init scripts, caches, daemon logs, Wrapper distributions, and `gradle.properties`. Init scripts can come from `GRADLE_USER_HOME/init.d` or be passed via the command line. If a shared CI runner for jobs with different trust levels writes to the same Gradle User Home, one job can affect another.

### 3.3. Plugin DSL and Plugin Markers

~~~groovy
plugins {
    id 'dev.example.quality' version '2.4.0'
}
~~~

This is **illustrative syntax only**, not a recommendation to download this plugin ID. Plugin resolution can look up a marker module that points to an implementation JAR and transitive classpath. Pinning a version reduces automatic changes, but does not prove the plugin code has been reviewed. You must inspect the ID, publisher, repository, marker mapping, and dependencies.

### 3.4. A Convention Plugin Is Not Harmless Configuration

A convention plugin in a monorepo can help standardize the Java toolchain, tests, and artifacts. However, it is still executable code. Review a plugin's permissions just like other automation scripts: where it runs, what it reads, what it writes, whether it makes network/process calls, and whether it accesses other projects.

## 4. What Permissions Does Gradle Code Have?

A Gradle daemon/JVM and its subprocesses typically operate with **the permissions of the OS user/CI service account** that launched Gradle. Whatever data that user can read or write, build code can leverage those permissions unless restricted by OS/container/network policy.

Examples of permissions that may exist:
- Read/modify workspace files.
- Read files in the home directory that the user is permitted to access.
- Retrieve environment variables, system properties, and Gradle properties.
- Use credentials granted to the build job.
- Access the network and service endpoints allowed by the runner.
- Execute subprocesses via Java/Groovy/Gradle APIs.
- Write to artifacts/reports/caches.
- Access the Docker socket or mounted volumes if granted by CI.

**Gradle Plugin Portal, Maven Central, or a valid checksum do not strip these permissions from a plugin.** Trust policies, OS permissions, container isolation, and CI separation are what limit the blast radius.

### 4.1. Least Privilege

A unit-test job usually **does not need**:
- Production cloud credentials.
- Signing keys and package publish tokens.
- SSH private keys with deploy permissions.
- The host's Docker daemon socket.
- Mutable caches belonging to a release job.
- Root/Administrator privileges.
- Write access to protected branches.

Use a read-only repository token, ephemeral runners/containers, restrict network egress, and mount only the required directories. Do not use a high-privilege CI job to run unapproved Pull Request code and hope a quality gate catches every behavior.

### 4.2. Secrets Not in Git Can Still Be Read

CI often injects secrets into the environment as variables, files, or cloud identities. A plugin running in the same environment can access them according to process permissions. Masking a secret in logs **does not** prevent code from reading it. Do not provide secrets to a Gradle verification step if that step does not genuinely need them.

## 5. Safe Java 17 Lab: Proving Code Runs Before TaskAction

We will write a local binary Gradle plugin:
- The plugin only emits two kinds of logs: configuration and task execution.
- No credential access, no network/exec, no file writes outside the build.
- When running `help`, plugin `apply` still runs even though the demo task has not run.
- A Java 17 application has deterministic stdout so learners can distinguish app output from Gradle logs.

### 5.1. Structure

~~~text
security-boundaries-lab/
├── settings.gradle
├── build.gradle
├── build-logic/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/main/java/dev/example/buildlogic/StageAuditPlugin.java
├── src/main/java/dev/example/app/App.java
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

A verified Gradle Wrapper is needed before running, along with JDK 17. Gradle 8.14.3 or a compatible version is used as an example, without claiming 8.14.3 is the latest version.

### 5.2. Root `settings.gradle`

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'security-boundaries-lab'

println '[demo/settings] settings.gradle is being evaluated'
~~~

Note that `pluginManagement.includeBuild` registers a **plugin-producing included build**, rather than declaring `include 'build-logic'` as a subproject. The harmless `println` runs during configuration/initialization and makes the evaluation timing clearly visible.

### 5.3. `build-logic/settings.gradle`

~~~groovy
rootProject.name = 'security-build-logic'
~~~

### 5.4. `build-logic/build.gradle`

~~~groovy
plugins {
    id 'java-gradle-plugin'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

gradlePlugin {
    plugins {
        register('stageAuditPlugin') {
            id = 'dev.example.stage-audit'
            implementationClass =
                'dev.example.buildlogic.StageAuditPlugin'
        }
    }
}
~~~

`java-gradle-plugin` provides the Gradle API for Java sources and generates the descriptor mapping the plugin ID to the implementation class. Because the plugin code lives in a reviewed included build, there is no need to download an unknown third-party plugin. However, that Java class itself is still loaded and executed by Gradle.

### 5.5. `build-logic/src/main/java/dev/example/buildlogic/StageAuditPlugin.java`

~~~java
package dev.example.buildlogic;

import org.gradle.api.DefaultTask;
import org.gradle.api.Plugin;
import org.gradle.api.Project;
import org.gradle.api.tasks.TaskAction;

/** Harmless training plugin: logs only. */
public final class StageAuditPlugin implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        project.getLogger().lifecycle(
            "[demo/config] Plugin.apply is running at configuration time"
        );

        project.getTasks().register(
            "stageAudit",
            StageAuditTask.class,
            task -> {
                task.setGroup("verification");
                task.setDescription(
                    "Observe task execution phase without side effects"
                );
            }
        );
    }

    public abstract static class StageAuditTask extends DefaultTask {

        @TaskAction
        public void audit() {
            getLogger().lifecycle(
                "[demo/task] stageAudit is running at execution time"
            );
        }
    }
}
~~~

Explanation:
- `StageAuditPlugin implements Plugin<Project>` is the binary plugin class.
- `apply(Project)` is called by Gradle when applying the plugin during the configuration phase.
- `getLogger().lifecycle` only produces an observable log; it does not read files, run processes, or access the network.
- `tasks.register` lazily registers the `stageAudit` task.
- The nested static `StageAuditTask` is the Gradle task implementation.
- `@TaskAction` only runs when the task is selected for execution.
- Plugin sources cannot compile with only the standard JDK classpath because they depend on Gradle APIs; `java-gradle-plugin` provides them.

**Security connection:** A plugin can do far more than logging inside `apply` because it is Java code with the build process's permissions. This lab **only** logs to illustrate timing without touching sensitive data.

### 5.6. Root `build.gradle`

~~~groovy
plugins {
    id 'application'
    id 'dev.example.stage-audit'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

application {
    mainClass = 'dev.example.app.App'
}
~~~

`application` is a core plugin that creates Java source sets and the `run` task. `dev.example.stage-audit` is resolved from `build-logic`. No third-party dependencies are used in the lab. The Java toolchain selects the compiler/runtime; it **does not strip OS privileges from a plugin**.

### 5.7. `src/main/java/dev/example/app/App.java`

~~~java
package dev.example.app;

public final class App {

    private App() {
    }

    public static void main(String[] args) {
        System.out.println("Security boundary demo: OK");
    }
}
~~~

The Java code is a complete, standalone-compilable program.

### 5.8. Running `help`: Configuration Code Executes

~~~bash
./gradlew help --no-configuration-cache --console=plain
~~~

The **demo lines** observable in the log:

~~~text
[demo/settings] settings.gradle is being evaluated
[demo/config] Plugin.apply is running at configuration time
~~~

There is no `[demo/task]` line because `stageAudit` was not selected. Gradle may print additional task/build logs or output from the included build; do not treat these two lines as the **entire byte-for-byte stdout**.

`--no-configuration-cache` prevents Gradle from reusing the configuration cache on subsequent runs and skipping `apply` during the experiment. Do not mistake this flag for a sandboxing mechanism.

### 5.9. Running the Task: TaskAction Executes

~~~bash
./gradlew stageAudit --no-configuration-cache --console=plain
~~~

The demo logs appear:

~~~text
[demo/settings] settings.gradle is being evaluated
[demo/config] Plugin.apply is running at configuration time
[demo/task] stageAudit is running at execution time
~~~

The task line appears only when the task is executed. The ordering of other Gradle logs is not fixed, but the configuration and execution phases are clearly distinguished.

### 5.10. Running the App via Gradle

~~~bash
./gradlew run --quiet
~~~

**Java application stdout:**

~~~text
Security boundary demo: OK
~~~

`--quiet` hides lifecycle logs from Gradle in many cases, but plugin `apply` can still run. Not seeing configuration logs in quiet mode **does not prove** the plugin did not run.

### 5.11. Running Java Standalone with Java 17

~~~bash
javac --release 17 -encoding UTF-8 -d standalone src/main/java/dev/example/app/App.java
java -cp standalone dev.example.app.App
~~~

**Exact stdout:**

~~~text
Security boundary demo: OK
~~~

The Java-only commands test `App.java` without running Gradle; they do not verify the Wrapper or plugin trust chain. This is the difference between **running application code** and **running the build system**.

### 5.12. Configuration Cache Test

~~~bash
./gradlew help --configuration-cache
./gradlew help --configuration-cache
~~~

With a valid configuration cache, the second run may not show `[demo/config]` because Gradle skips the configuration phase. This is not a control that blocks dangerous code: creating the cache still executes the code, and the cache can miss after build logic changes.

### 5.13. Actions **Not** to Perform in the Lab

Do not replace the demo logs with code that reads all of `System.getenv()`, credential files, cloud metadata endpoints, or subprocesses. The goal of the lab is **to understand privileges and timing**, not to demonstrate privileges via risky behavior. If you need to inspect a suspicious third-party plugin, do so through a separate security review/isolated investigation process.

## 6. Wrapper: An Execution Point Even Before Gradle Build Scripts

A complete Gradle repository has four key files:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

- `gradlew`/`gradlew.bat`: scripts executed by the OS shell/batch interpreter.
- `gradle-wrapper.jar`: Java code that downloads/runs the distribution.
- `gradle-wrapper.properties`: URL/version/checksum.
- Gradle distribution ZIP: the main build tool binary.

**Review all four files** when receiving untrusted source or a Pull Request upgrading the Wrapper. A modified script/JAR can execute before any Gradle task and before dependency verification.

### 6.1. Example Wrapper Pinned with an Official SHA-256

Example **Gradle 8.14.3 binary-only distribution**:

~~~properties
distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\://services.gradle.org/distributions/gradle-8.14.3-bin.zip
distributionSha256Sum=bd71102213493060956ec229d946beee57158dbd89d0e62b91bca0fa2c5f3531
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
~~~

This is the official SHA-256 of the **exact `gradle-8.14.3-bin.zip`**, looked up from [Gradle Release Checksums](https://gradle.org/release-checksums/). **Do not** keep this hash if changing to `-all.zip` or another version.

`distributionSha256Sum` checks the downloaded distribution ZIP when the Wrapper downloads a new distribution; it does not automatically check the Wrapper JAR/scripts, plugin JARs, or other cache entries.

### 6.2. Wrapper JAR Checksum Differs from ZIP Checksum

The official Gradle 8.14.3 Wrapper JAR checksum is:

~~~text
7d3a4ac4de1c32b59bc6a4eb8ecb8e612ccd0cf1ae1e99f66902da64df296172
~~~

Compute the SHA-256 of the file in the repository using OS tools:

~~~bash
sha256sum gradle/wrapper/gradle-wrapper.jar
~~~

PowerShell:

~~~powershell
(Get-FileHash 'gradle/wrapper/gradle-wrapper.jar' -Algorithm SHA256).Hash.ToLower()
~~~

Compare with the official release checksums. Note that `gradle-wrapper.jar` might have been generated from a different version than the one in `distributionUrl` if a project only updated properties; in that case, check whether the JAR is in the official list for the **version that generated the JAR**. Do not overwrite the JAR with a binary from an unknown source just to make the hash "match."

### 6.3. Do Not Run an Unknown Wrapper to Inspect Itself

Do not invoke `./gradlew --version` or `./gradlew wrapper` on an untrusted repository before reading/comparing the Wrapper scripts/JAR. That command already executes bootstrap code. Use file inspection and independent hash tools first, or a trusted CI validation step.

### 6.4. CI Wrapper Validation

Supported versions of the Gradle `setup-gradle` GitHub Action can automatically validate Wrapper JAR checksums before running the build. Combine this with `distributionSha256Sum` and source review. These two layers of defense **do not replace each other**.

## 7. Plugins/Dependencies: JAR Sources Are Also a Trust Boundary

### 7.1. Plugin Resolution vs Library Resolution

In `settings.gradle` of an illustrative build **different from the Section 5 lab**:

~~~groovy
import org.gradle.api.initialization.resolve.RepositoriesMode

pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'reviewed-build'
~~~

- `pluginManagement.repositories` specifies where to look for **plugins**.
- `dependencyResolutionManagement.repositories` specifies where to look for **library dependencies**.
- `RepositoriesMode.FAIL_ON_PROJECT_REPOS` prevents subprojects from adding other repositories outside the policy.
- Gradle Plugin Portal/Maven Central are legitimate public repositories, **not a guarantee that every plugin/library is safe code**.
- In enterprises, you can use a private Maven mirror/repository content filters and `exclusiveContent` to prevent internal coordinates from being spoofed by a public repository.

Do not copy this settings snippet over the Section 5 lab and drop `pluginManagement.includeBuild('build-logic')`; this is an **example configuration for a different context**.

### 7.2. Pin Versions and Control Publishers

When adding a plugin:
1. Verify the plugin ID, publisher, and release source.
2. Review the binary/plugin source, release notes, and transitive dependencies.
3. Pin exact versions; avoid dynamic versions such as `+` or `latest.release` in release pipelines.
4. Use trusted repositories over HTTPS.
5. Verify the plugin marker artifact and its mapping to the implementation JAR.
6. Have a security upgrade/rollback process and test plugins in a least-privilege runner.

A "format," "lint," "license," or "test" plugin is still code. A plugin's name does not determine its privilege level.

### 7.3. Dependency Verification

Gradle uses:

~~~text
gradle/verification-metadata.xml
~~~

to declare checksums/signatures of external artifacts. According to the Gradle docs, dependency verification can apply to project/settings plugins resolved through the Gradle dependency engine, in addition to library JARs/POMs/metadata.

Generate a baseline **only on a reviewed/trusted build**:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

After generating the file, you must:
- Review the diff.
- Cross-check critical checksums against trusted upstream sources.
- Confirm the exact IDs/versions/repositories.
- Commit the verification metadata.
- Run strict verification in CI.

~~~bash
./gradlew --dependency-verification strict check
~~~

**Crucial limitation:** the metadata bootstrap command also runs the Wrapper + configuration code. It is **not a safety scanner for executing an unknown repository**. If an artifact is already tampered with at bootstrap time, Gradle can record the bad artifact's checksum; therefore you must review the metadata before trusting it.

### 7.4. Checksums Are Not a Code-Security Audit

- Checksum/signature verification protects **integrity/provenance** according to trusted metadata.
- It does not detect all CVEs or intentionally malicious code.
- It does not sandbox `Plugin.apply`.
- It does not protect against a Wrapper script/JAR that ran earlier.
- It does not make local `buildSrc`/included build source code trusted.
- It has limitations with changing/SNAPSHOT/local artifacts.
- A plugin with a "valid" checksum can still contain logic unauthorized by your organization.

### 7.5. Locking Differs from Verification

**Dependency locking** controls the **version graph**. **Dependency verification** controls artifact **bytes/signatures**. **Vulnerability scanning** checks for known risks. **OS/CI isolation** limits the impact if a component is still untrustworthy.

You need all four layers combined rather than relying on a single feature.

## 8. Gradle User Home, Caches, and Secrets

### 8.1. `GRADLE_USER_HOME`

Typically `~/.gradle` stores:
- `gradle.properties` (which may contain plaintext credentials).
- `init.d` scripts.
- Downloaded Gradle distributions.
- Plugin/dependency caches.
- Provisioned JDK toolchains.
- Daemon logs/registries.

If multiple jobs with different trust levels share a **writable** Gradle User Home, a low-trust job can affect a high-privilege job. Use separate homes per job/trust domain and appropriate OS permissions.

On Linux/macOS, illustrative commands to set owner permissions:

~~~bash
chmod 700 "$HOME/.gradle"
chmod 600 "$HOME/.gradle/gradle.properties"
~~~

Run these only when the files/directories exist and you have permission; on Windows, use appropriate ACLs. This is a file access protection measure, not a substitute for code review.

### 8.2. Secrets and Gradle Properties

Do not commit passwords/tokens into the repository's `gradle.properties`, `build.gradle`, or CI scripts. Prefer a CI secrets store and Gradle's credentials API/lazy Provider wiring. However, if malicious code is already running as the same OS user, a Provider is not a sandbox that blocks reading secrets provided to the process. **Do not pass secrets to a job if the job does not need them.**

### 8.3. Configuration Cache Can Contain Sensitive Data

The configuration cache can serialize configured task state and values stored in it, encrypted by Gradle via its own mechanism. The key and caches under Gradle User Home/the build directory must be protected; if an attacker obtains both the key and cached data, the data can be read.

Do not share `.gradle/configuration-cache` or encryption keys between untrusted and trusted jobs. Avoid eagerly resolving secrets during the configuration phase. See [Configuration Cache Security](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html).

### 8.4. Build Cache Poisoning

Local/remote build caches can hold outputs from previously run tasks; if cache writes do not separate trust domains, an untrusted build can affect the outputs of another build. You must:
- Prevent untrusted PRs from writing to the release remote cache.
- Restrict cache permissions/keys.
- Ensure tasks have complete input declarations.
- Never treat a cache hit as proof that an output has been reviewed.
- Verify the provenance/hash of release artifacts.

### 8.5. Gradle Daemon

The daemon reuses a JVM/process to speed up builds. `--no-daemon` can change process lifetime, but **does not strip build code of permissions during that run**. For shared CI agents, protect OS user/Gradle home/process isolation.

## 9. CI Workflows: Separating Untrusted PRs from Trusted Releases

A Pull Request can modify build scripts, the Wrapper, CI YAML, plugin sources, or test code. Therefore, choose **permissions before running Gradle**, rather than waiting for tests to PASS before thinking about security.

### 9.1. Least-Privilege GitHub Actions Verification

~~~yaml
name: Verify Gradle

on:
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Set up Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'

      - name: Validate Gradle Wrapper and prepare cache
        uses: gradle/actions/setup-gradle@v4
        with:
          gradle-version: wrapper
          cache-read-only: true

      - name: Run checks without deployment credentials
        run: ./gradlew check --dependency-verification strict
~~~

Explanation:
- `pull_request` + `contents: read` fits a basic verification workflow with no publishing token.
- Supported versions of `gradle/actions/setup-gradle` include Wrapper validation.
- `cache-read-only: true` restricts writes to the action-managed cache; it **does not** replace runner isolation.
- `check` is provided by the Java/Application plugin and matches the Section 5 lab.
- Strict verification requires reviewed verification metadata to be fully effective; the flag does not generate metadata on its own.
- Action tags are illustrative choices; production should consider pinning full commit SHAs per policy.
- Even when a job has no secrets, build code still runs on the runner. Restricting permissions, network, and mounts remains important.

### 9.2. Avoid a Special Trap: `pull_request_target`

GitHub `pull_request_target` has different permission/trust semantics from `pull_request`. If a workflow uses this event in a high-privilege context, checks out, and executes an untrusted PR head with Gradle, the PR code can run with those privileges. Do not design pipelines that way. When a privileged workflow is needed, clearly separate the code being executed and the approval/trust boundaries.

### 9.3. Separate Release/Deploy Pipeline

A release job should:
1. Run only from a reviewed/protected revision/tag.
2. Validate Wrapper/integrity/dependency metadata.
3. Run full tests, scans, and quality gates.
4. Produce artifacts with source/version provenance.
5. Grant signing/cloud/publishing credentials **at the exact step and scope needed**.
6. Never run untrusted PR build logic in an environment containing release secrets.
7. Never publish artifacts from an untrusted job without proper provenance/verification.
8. Never reuse a PR-writable cache as a trusted release cache.

Simply adding `if: success()` at the end of a job **does not protect secrets** if untrusted build code already ran earlier in the same job that had access to secrets.

### 9.4. GitLab/Jenkins/Containers

The same principles apply:
- Use ephemeral runners or least-privilege containers.
- Do not run Gradle as root/Administrator when unnecessary.
- Do not mount the Docker socket, SSH keys, or host home into an untrusted job.
- Provide a separate `GRADLE_USER_HOME` per trust domain.
- Grant publish/deploy permissions only to reviewed jobs.
- Restrict network egress if the environment permits.
- Archive logs/reports without sharing secrets.
- Protect caches, dependency mirrors, and artifact repositories.

## 10. Changes That Must Be Reviewed Like Privileged Code

When a Pull Request modifies any of the following groups, do not review it just to check that "the build still runs":

- `gradlew`, `gradlew.bat`, `gradle-wrapper.jar`, `gradle-wrapper.properties`.
- `settings.gradle(.kts)` and `build.gradle(.kts)` of all subprojects.
- `buildSrc/**` or `build-logic/**`, custom Java/Groovy/Kotlin Gradle plugins.
- `gradle/libs.versions.toml` when plugin/dependency versions change.
- `gradle/verification-metadata.xml`, dependency locks.
- `gradle.properties`, init scripts if present in source/CI image.
- `.github/workflows/**`, `Jenkinsfile`, `.gitlab-ci.yml`.
- Dockerfiles, build images, toolchain resolver plugins.
- Annotation processors, test runners, code generation tools.

### 10.1. Review Questions

1. Does the new code run at bootstrap, configuration, or execution?
2. Which files, environment variables, and network endpoints does it need to read?
3. Does it spawn subprocesses or write directories outside build outputs?
4. Is there a new unreviewed plugin/repository/version?
5. Can it run when a developer opens IDE sync or `./gradlew help`?
6. Which CI job will execute it, and with what token/cloud role?
7. Are Gradle User Home/caches modified or shared across trust domains?
8. Does it disable dependency verification, change the Wrapper checksum, or loosen repositories?
9. Could outputs and logs contain secrets?
10. Is there a rollback/blast-radius containment plan if the plugin is compromised?

### 10.2. Signs Worth Investigating

- A new repository not on the allowlist, over plain HTTP.
- Unusual plugin ID/publisher change or dynamic dependency version.
- Obfuscated/encoded script code with no justification.
- Unreviewed remote `apply from:`.
- `buildSrc` or an included build trying to access secrets/environment during configuration.
- Wrapper JAR/script changes even though the PR is described as docs-only.
- New init scripts in a shared runner home.
- A CI workflow granting write/cloud production tokens to unit tests.
- Verification switched to `lenient`/`off` just to suppress a checksum error.
- Logs or artifacts containing credentials/absolute paths/unusual provenance.

A single indicator **does not automatically prove malicious code**. Legitimate plugins may need network/Exec access, but the permissions, source, and purpose must be clearly justified.

## 11. Responding When a Build Script/Plugin Is Suspected of Compromise

1. Stop running Gradle on the suspected machine/runner; do not "run it one more time" with higher privileges to debug.
2. Isolate the runner/workspace/Gradle User Home per incident-response policy.
3. Revoke/rotate potentially exposed credentials; review audit logs and cloud access.
4. Preserve necessary evidence: commit SHA, diff, artifact hashes, CI logs, repository URLs, plugin IDs.
5. Compare Wrapper JAR and distribution checksums using trusted tools/sources **outside** the suspected build.
6. Review settings/build/init scripts, `buildSrc`, included builds, and plugin/transitive dependencies.
7. Check remote caches/artifact repositories if the job ever had write access.
8. Only rerun inside an isolated investigation environment without production secrets.
9. Identify the root cause; fix permissions, plugin sources, verification metadata, and CI isolation.
10. Do not promote/reuse artifacts from a compromised build for release before confirming provenance.
11. Document lessons learned and re-audit all pipeline trust boundaries.

Do not use `./gradlew help --info` on a suspected repo as a "harmless analysis" before addressing the threat model.

## 12. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Build scripts only declare configuration" | They are executable Groovy/Kotlin code |
| "Only TaskAction runs code" | Settings/scripts/plugins can already run earlier |
| "`./gradlew help` is guaranteed safe" | Configuration and plugin application occur |
| "`--dry-run` makes the build read-only" | It only skips normal task actions |
| "`--offline` blocks all network code" | Not an OS firewall/sandbox |
| "`--no-daemon` gives build code fewer privileges" | Only changes process lifetime |
| "Plugin Portal automatically sandboxes plugins" | No; plugins have build process privileges |
| "Pinning a version is enough" | You need source/integrity/review and isolation |
| "Dependency verification catches every CVE" | It only verifies artifacts against trusted metadata |
| "The ZIP checksum protects the Wrapper JAR" | They are two different bootstrap components |
| "`buildSrc` is internal code so it needs no review" | It still runs in the build runtime |
| "A configuration cache hit means a plugin is harmless" | Code already ran when building the cache and will run on a miss |
| "Passing CI tests proves a build is secure" | Security/trust/provenance are separate requirements |
| "No secrets in Git means build code cannot read secrets" | The CI process may still hold secrets via env/files/identity |

## 13. Exercises with Solutions

### Exercise 1 — `help` and Plugins
**Question:** A project applies the `dev.example.stage-audit` plugin. Does `./gradlew help` run `Plugin.apply`?

**Answer:** Yes, when the build is configured. The `stageAudit` task action does not run if the task is not selected.

### Exercise 2 — Wrapper Bootstrap
**Question:** Should you run `./gradlew --version` of an unverified repository first and only then check the JAR checksum?

**Answer:** No. The Wrapper script/JAR has already executed before the version output is printed.

### Exercise 3 — `buildSrc`
**Question:** A PR only changes `buildSrc/src/main/java`, without touching application source. Does it need a security review?

**Answer:** Yes. It can alter executable build logic that runs on CI.

### Exercise 4 — Init Scripts
**Question:** Why avoid sharing a writable `GRADLE_USER_HOME` between PR and release jobs?

**Answer:** The home contains init scripts, caches, and potentially credentials. A low-privilege job can affect a high-privilege job.

### Exercise 5 — Plugin Markers
**Question:** What JARs can a plugin ID/version in `plugins {}` pull in?

**Answer:** Plugin marker metadata can point to an implementation artifact and transitive dependencies; the mapping/source must be verified.

### Exercise 6 — Dependency Verification
**Question:** Does `verification-metadata.xml` make `build.gradle` code in an untrusted repo safe?

**Answer:** No. Local build scripts are executable source code and are not sandboxed by artifact checksums.

### Exercise 7 — Checksum
**Question:** What happens if the distribution URL points to `gradle-8.14.3-all.zip` but the checksum was taken from `-bin.zip`?

**Answer:** Hash mismatch; Wrapper download verification fails. Each ZIP has its own checksum.

### Exercise 8 — PR Secrets
**Question:** Should a production registry token be passed to `./gradlew test` on a fork PR?

**Answer:** No. Build code can read the token before tests run.

### Exercise 9 — `pull_request_target`
**Question:** What is the risk of checking out an untrusted PR head and running Gradle in a privileged job for this event?

**Answer:** PR code can execute with the job's elevated privileges; trust boundaries must be separated.

### Exercise 10 — Offline
**Question:** Does `--offline` prevent a local plugin from using OS APIs?

**Answer:** No. Offline only affects dependency resolution; it does not sandbox code.

### Exercise 11 — Configuration Cache
**Question:** Why might the second run not show the `Plugin.apply` log?

**Answer:** Configuration cache reuse or logging level; it does not prove the code did not run on the first invocation.

### Exercise 12 — Lab `help`
**Question:** Running `help --no-configuration-cache` produces which demo logs?

**Answer:** `[demo/settings] settings.gradle is being evaluated` and `[demo/config] Plugin.apply is running at configuration time`, with no task action log.

### Exercise 13 — Lab `stageAudit`
**Question:** Running `stageAudit --no-configuration-cache` adds which log?

**Answer:** `[demo/task] stageAudit is running at execution time`.

### Exercise 14 — Java Stdout
**Question:** What does Java `App.main` print exactly?

**Answer:** One line `Security boundary demo: OK` with a trailing newline.

### Exercise 15 — Code Review
**Question:** A new plugin has a valid checksum. Are review and least privilege still required?

**Answer:** Yes. A checksum verifies bytes against metadata; it does not evaluate code behavior.

### Exercise 16 — Incident
**Question:** You suspect a plugin accessed secrets on a release runner. Should you keep running Gradle with `--info` on that runner?

**Answer:** No. Stop/isolate and handle secrets/evidence first; analyze in an isolated environment.

### Exercise 17 — End-to-End Practice
1. Create all files from Section 5, using a Wrapper/JDK 17 from a trusted source.
2. Verify the Wrapper script/JAR and SHA-256.
3. Run `./gradlew help --no-configuration-cache --console=plain`.
4. Confirm the settings/plugin logs appear while the task action has not run.
5. Run `./gradlew stageAudit --no-configuration-cache --console=plain`; check the task log.
6. Run `./gradlew run --quiet`; compare the Java stdout.
7. Run `javac`/`java` standalone; compare stdout.
8. Run `help --configuration-cache` twice; explain when the cache is reused.
9. Analyze a hypothetical PR adding a new plugin/repository **without downloading or executing it**, listing the review steps.
10. Design read-only PR verification with no publish secrets and a separate trusted release job.
11. Explain the limitations of dependency verification and Wrapper checksums.
12. Write a response checklist for when a checksum mismatch occurs or build artifact provenance is questioned.

**Passing criteria:** The learner can distinguish the privileges of executable build code, execution phases, Wrapper/plugin/CI trust boundaries, and apply least-privilege principles before running Gradle.

## 14. Build Security Checklist for Real Projects

- [ ] Do not run the Wrapper of an untrusted repository before inspecting scripts/JAR.
- [ ] Wrapper distribution URL pins an exact version and has an official `distributionSha256Sum`.
- [ ] Wrapper JAR is verified against official checksums/CI validation.
- [ ] Gradle distribution still receives security fixes per policy.
- [ ] `settings.gradle`/`build.gradle`/`buildSrc`/included builds/init scripts are reviewed as code.
- [ ] Plugin IDs, versions, publishers, and transitive classpaths are verified.
- [ ] Repositories are centralized, HTTPS, and filtered/exclusive content is used when needed.
- [ ] Dynamic plugin/dependency versions are restricted.
- [ ] Dependency verification metadata is reviewed, with strict mode in CI.
- [ ] Dependency locking/vulnerability scanning is used per build policy.
- [ ] Checksum verification is not treated as a sandbox or full code audit.
- [ ] Untrusted PR builds use ephemeral runners and read-only credentials.
- [ ] No production/deploy secrets exist in untrusted Gradle jobs.
- [ ] Release workflows run only on reviewed/trusted sources.
- [ ] Gradle User Home/init scripts/caches are not shared writable across trust domains.
- [ ] Docker socket/SSH keys/host volumes are not mounted unnecessarily.
- [ ] Gradle configuration cache has a clear permissions/encryption key policy.
- [ ] Logs, Build Scans, and test reports do not leak secrets.
- [ ] Do not rely on `--offline`/`--dry-run`/`--no-daemon` for protection.
- [ ] Annotation processors/test tools/custom Exec are treated as build-time executable code.
- [ ] Incident response and artifact provenance are in place if the build supply chain is suspected.

## 15. Official Gradle Documentation

- [Gradle — Securing Gradle Builds](https://docs.gradle.org/current/userguide/security.html): overview of securing repositories, dependencies, and the build tool.
- [Gradle — Securing the Build Tool](https://docs.gradle.org/current/userguide/securing_build_tool.html): unsandboxed build scripts, Wrapper, init scripts, User Home, caches, and daemon.
- [Gradle — Best Practices for Security](https://docs.gradle.org/current/userguide/best_practices_security.html): avoiding running untrusted Wrappers and reviewing build logic.
- [Gradle — Securing Repositories](https://docs.gradle.org/current/userguide/securing_repositories.html): repositories, HTTPS, filters, and exclusive content.
- [Gradle — Securing Dependencies](https://docs.gradle.org/current/userguide/dependency_verification.html): metadata, SHA-256/PGP, and strict verification.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html): scripts/JAR/distribution integrity.
- [Gradle — Release Checksums](https://gradle.org/release-checksums/): official Gradle ZIP/Wrapper JAR SHA-256.
- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): initialization, configuration, execution.
- [Gradle — Implementing Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins.html): `Plugin<Project>` behavior.
- [Gradle — Java Gradle Plugin Development Plugin](https://docs.gradle.org/current/userguide/java_gradle_plugin.html): plugin ID, implementation class, generated descriptor.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html): included plugin builds.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): secrets in cache.
- [Gradle — Gradle Directory Layout](https://docs.gradle.org/current/userguide/directory_layout.html): User Home and init scripts.
- [Gradle — Dependency Locking](https://docs.gradle.org/current/userguide/dependency_locking.html): controlling resolved versions.
