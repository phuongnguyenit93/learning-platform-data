# Build Succeeds in IDE but Fails in Terminal or CI

A build that succeeds in the IDE yet fails when run from the terminal or CI usually indicates that the two environments are running the build with different configurations or conditions. The source code may be identical, yet the JVM, Gradle version, invoked tasks, environment variables, working directory, dependency cache, file permissions, and operating system can differ.

The first critical thing is determining whether the IDE is running a **real Gradle build** or using the IDE's own internal compiler/build system. One IDE report of Build Successful is not necessarily equivalent to `./gradlew clean build`. The IDE might compile only the open module, run a single test class, skip integration tests, or use an internal compiler.

To find the cause, reproduce the exact task and configuration the IDE runs, then compare each environment layer with terminal/CI. Do not rush to edit sources or add dependencies before knowing where the two builds actually differ.

## 1. Correctly Understanding "Build Works in IDE"

A Java IDE typically integrates multiple features: editor, compiler, test runner, debugger, Gradle/Maven integration, and application run configurations. These features may use different runtimes or execution paths.

For example, with IntelliJ IDEA:

- Build Project may use the IntelliJ compiler if build actions are not delegated to Gradle.
- The Gradle tool window may run tasks using the Gradle Wrapper.
- Run/Debug configurations may use an IDE-managed module classpath.
- Gradle sync only configures/imports the project; it does not necessarily run all tests or build tasks.
- The test runner may execute tests using the IDE runner or a Gradle test task.

In Eclipse or other IDEs, names and settings differ, yet the principle is the same: know which build action ran and which tool executed it.

### 1.1. Distinguishing the IDE compiler from a Gradle build

A project can have two build paths:

~~~text
                    Source code
                         |
             +-----------+-----------+
             |                       |
             v                       v
      IDE build system          Gradle Wrapper
             |                       |
      IDE compiler/model       Gradle task graph
             |                       |
       IDE output folder       Gradle build/tasks
             |                       |
      IDE test runner          Gradle test task
             |                       |
             +-----------+-----------+
                         |
                  Runtime/application
~~~

These two paths can both produce class files yet do not necessarily share the same:

- Compiler and compiler options.
- Annotation processors.
- Generated source directories.
- Dependency resolution.
- Test framework/runner.
- Java SDK or toolchain.
- Resource filtering and task ordering.

Thus, IDE compilation passing does not prove a Gradle build passes. Conversely, a Gradle build passing does not guarantee the IDE is using the right project model to run/debug.

### 1.2. Confirm whether the IDE delegates builds to Gradle

If the project uses Gradle, inspect the IDE's build/run settings to check whether build actions are executed by Gradle or the IDE compiler. In IntelliJ IDEA, you can choose to delegate build and run actions to Gradle and configure a dedicated Gradle JVM.

If the IDE uses Gradle, open the Gradle tool window and run the exact task failing in the terminal. If the IDE uses an internal compiler, run the Gradle Wrapper from the terminal to verify the real build.

| Action | What it proves |
|---|---|
| IDE Gradle sync succeeds | Gradle can configure/import the build inside the IDE environment |
| IDE Build Project succeeds | The build system chosen by the IDE compiled the requested scope |
| IDE runs one test successfully | That run's test runner and classpath work |
| `./gradlew build` succeeds | The invoked Gradle lifecycle task completed in the terminal environment |
| CI pipeline succeeds | The build succeeded in the runner environment and configured pipeline steps |

Compare the exact same task; do not compare IDE Build Project against a CI clean build and conclude CI is failing randomly.

## 2. Different JVMs and JDKs Are Selected

This is the most common cause. A machine may have multiple JDKs installed and each tool may choose a different one.

Java layers to distinguish:

1. **IDE runtime:** JVM running the IDE application itself.
2. **Gradle JVM/daemon:** JVM running Gradle and loading plugins/build logic.
3. **Java toolchain:** JDK used to compile and optionally run tests.
4. **Test launcher:** JVM executing test workers.
5. **Application runtime:** JVM running the application.
6. **CI runtime:** JDK used by the runner or container to run Gradle.
7. **Production runtime:** JDK/JRE on the deployment server or container.

The IDE might run on JDK 21 with Gradle JVM also configured as JDK 21, while the terminal picks up `JAVA_HOME` as JDK 17. Or the IDE uses JDK 17 for Gradle while the compile toolchain is JDK 21. CI uses JDK 11. The exact same source tree can therefore yield different results.

### 2.1. Collecting Java versions from the right environment

In the terminal, run:

~~~bash
java -version
javac -version
~~~

On Windows PowerShell:

~~~powershell
java -version
javac -version
Get-Command java
Get-Command javac
$env:JAVA_HOME
~~~

Then run the project's Gradle Wrapper:

~~~bash
./gradlew --version
~~~

On Windows:

~~~powershell
.\gradlew.bat --version
~~~

Read the JVM/Java home section in Gradle's output. Do not rely solely on `java -version`: the Gradle daemon can use a different JVM from the `java` command on `PATH`.

If the Java plugin is applied, you can view JDKs detected by Gradle:

~~~bash
./gradlew javaToolchains
~~~

In the IDE, inspect both the Gradle JVM setting and Project SDK/Project Structure. These two settings can differ.

### 2.2. Java toolchain is not the Gradle JVM

For example, the build uses JDK 21 to compile while the Gradle daemon runs on JDK 17:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

This can be a valid configuration if the Gradle version and plugins support JVM 17 and a JDK 21 toolchain is available. The toolchain selects the compiler/test launcher per task configuration; it does not automatically change the JVM running the Gradle daemon.

If a plugin requires Java 21 while the daemon only runs Java 17, the build can fail during the configuration phase before compile tasks execute.

### 2.3. Standardize toolchain and Java release

Explicitly declare the JDK used for Java tasks in the build script:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
~~~

The toolchain selects the compiler JDK. `options.release` constrains source language, bytecode target, and Java platform APIs to release 17. This prevents developers compiling with a newer JDK from accidentally calling APIs absent on the target runtime.

If the project includes Kotlin, Scala, or other compiler plugins, configure corresponding JVM targets. A Java toolchain does not automatically ensure every language compiler produces bytecode for the same baseline.

### 2.4. Gradle version must also be compatible with the JDK

The Gradle Wrapper locks the Gradle distribution version, yet the JVM running Gradle is still chosen from the environment or configuration. An old Gradle release may not support running on a newer JDK, or a new plugin may require a newer Gradle API/JDK.

Check three factors together:

- Gradle distribution in `gradle/wrapper/gradle-wrapper.properties`.
- JVM running Gradle in terminal/IDE/CI.
- Plugin versions and minimum JDK required by plugins.

Do not just upgrade the JDK on CI while keeping the wrapper and plugins without checking compatibility.

## 3. Terminal Uses a Different Gradle Version from the IDE

A project may run the Gradle Wrapper inside the IDE while running a globally installed `gradle` command in the terminal. Both commands can run different Gradle versions.

### 3.1. Always identify which Gradle command is invoked

In a project with a Wrapper, use:

~~~bash
./gradlew build
~~~

On Windows:

~~~powershell
.\gradlew.bat build
~~~

The `gradle build` command uses a Gradle installation found on `PATH`. It may not match the Gradle version locked in the Wrapper.

Check:

~~~bash
gradle --version
./gradlew --version
~~~

If the two outputs differ, use the Wrapper to reproduce the environment expected by the project.

### 3.2. Checking the Wrapper and distribution URL

Wrapper configuration lives in:

~~~text
gradle/
└── wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

Example:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
~~~

`distributionUrl` specifies the Gradle distribution that the Wrapper downloads and executes. If this file differs between local and CI, the two environments can run different Gradle versions.

The Wrapper JAR and properties should be managed in source control. If CI caches the wrapper, verify the distribution is downloaded with the right version and matches organizational integrity policy.

### 3.3. Stopping stale daemons when checking

The Gradle daemon is reused to reduce startup time. When changing JDK, JVM arguments, or environment, a new daemon may be spawned; older daemons can stay alive until stopped.

You can ask Gradle to stop daemons:

~~~bash
./gradlew --stop
~~~

Then re-run the exact build command and inspect `./gradlew --version`. This command helps rule out stale daemons during diagnosis. It does not fix an already wrong `JAVA_HOME`, toolchain, or plugin configuration.

You do not need to stop daemons after every build. Use it only when investigating JVM or daemon state discrepancies.

## 4. Tasks Run by IDE Differ from Terminal/CI Tasks

One of the most easily overlooked causes is that the two sides are not running the same tasks.

Examples:

- IDE compiles source yet does not run tests.
- IDE runs one test class, CI runs the full test suite.
- Terminal runs `build`, pulling in `check`/`test` and other lifecycle tasks.
- CI runs `clean build publish`, adding integration or packaging tasks.
- IDE builds only one subproject, CI builds from the root.
- CI has formatting checks, static analysis, or code generation tasks that the IDE skips.

### 4.1. Identifying the actual task graph

Run the specific task with detailed output:

~~~bash
./gradlew build --info --stacktrace
~~~

If the failure is in another task, run that exact task:

~~~bash
./gradlew :orders-service:test --info --stacktrace
~~~

You can list tasks in the build:

~~~bash
./gradlew tasks
~~~

Do not use `tasks` as a substitute for running the failing task; it only helps identify tasks and build structure.

### 4.2. Comparing the exact same command in IDE and terminal

In the IDE's Gradle tool window, run the task by exact name and inspect command/task output. Then run the exact same task using the Wrapper from the project root.

Example:

~~~bash
./gradlew :orders-service:check
~~~

If the IDE uses Gradle and this task passes while terminal `./gradlew build` fails, inspect the additional tasks invoked by the `build` lifecycle. The failure may sit in tests, checkstyle, integration tests, packaging, or a custom task rather than compilation.

### 4.3. Gradle sync is not a full build

Syncing/importing a project typically resolves plugins, reads settings, and builds the project model. It may not execute compile/test/verification tasks.

A project can sync cleanly yet fail compilation due to a missing toolchain, missing generated sources, or dependencies resolved only when tasks execute. Conversely, sync can fail because the IDE cannot reach a repository/plugin portal even though a terminal already has it cached.

Record explicitly which IDE operation succeeded: Sync, Build Project, Run, Debug, or a Gradle task. Saying "build succeeded" is too vague for diagnosis.

## 5. Working Directory and Project Root Differ

Gradle can behave differently when invoked from a different directory. This matters especially for multi-project builds, composite builds, and scripts using relative paths.

Example repository:

~~~text
commerce/
├── settings.gradle
├── build.gradle
├── services/
│   ├── orders/
│   │   └── build.gradle
│   └── payments/
│       └── build.gradle
└── libraries/
    └── common/
        └── build.gradle
~~~

The IDE may open the `commerce/` root, while the terminal is inside `services/orders/`. Running commands from an unexpected directory can cause Gradle to pick a different build root or project context.

### 5.1. Specifying the project directory explicitly

You can use `-p` or `--project-dir`:

~~~bash
./gradlew -p /workspace/commerce :services:orders:build
~~~

On Windows:

~~~powershell
.\gradlew.bat -p C:\workspace\commerce :services:orders:build
~~~

Absolute paths are used in the example to eliminate ambiguity about working directory. In CI, configure the job/step working directory to point to the right root.

### 5.2. Relative paths in build scripts

Relative paths may resolve against the project directory, settings directory, or current working directory depending on the API used. Scripts calling shell commands or reading files via relative paths are even more sensitive to the current working directory.

For tasks, prefer Gradle file properties/providers tied to the project or task rather than relying on the process current directory. For instance, use `layout.projectDirectory.file(...)` to reference a file belonging to the project.

~~~groovy
tasks.register('copyConfig') {
    def configFile = layout.projectDirectory.file('config/app.yml')
    inputs.file(configFile)
    // Task action uses the declared configFile
}
~~~

This keeps paths unambiguous and reusable across builds.

### 5.3. Multi-project and composite builds

In a multi-project build, the IDE may import the root project while the terminal accidentally runs a Wrapper from a subdirectory that has its own settings.

In a composite build, `includeBuild('../shared-library')` is resolved relative to the settings script containing the declaration. If CI checkout has a different directory layout from the IDE workspace, the included build may not exist.

Check paths and the actual checkout contents in CI, especially when using submodules, sparse checkouts, or checking out multiple repositories into different directories.

## 6. Environment Variables and Machine Configurations Differ

An IDE typically inherits the environment from when the IDE was launched, whereas a terminal inherits the environment from the current shell. CI uses the environment defined by the runner/pipeline.

Variables that can affect builds:

- `JAVA_HOME`, `PATH`.
- `GRADLE_USER_HOME`.
- `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`.
- Profile/configuration selector variables.
- Artifact repository access tokens.
- Dev/test/prod environment indicator variables.
- Locale, timezone, or encoding.
- Variables read inside custom task actions.

### 6.1. The IDE may not pick up new environment variables

If you change `JAVA_HOME` in a shell after the IDE is already open, the running IDE may still retain the old environment. Similarly, the integrated terminal inside an IDE may initialize shells with a different environment from an external terminal.

When in doubt, compare the environment inside the actual process running Gradle. Restarting the IDE may be necessary after changing system environment variables, though verify actual values first to avoid unnecessary changes.

### 6.2. Do not print the entire environment in CI

The environment can contain tokens, passwords, signing keys, or credentials. Do not run `env`, `printenv`, or dump all variables into CI logs.

Print only non-sensitive values needed for diagnosis, e.g.:

~~~bash
printf 'JAVA_HOME=%s\n' "$JAVA_HOME"
printf 'GRADLE_USER_HOME=%s\n' "$GRADLE_USER_HOME"
java -version
./gradlew --version
~~~

If you need to confirm credentials were supplied, check only whether the variable is non-empty or test access permissions without printing secret values.

### 6.3. Externalized configuration and .env files

An IDE run configuration may automatically load a `.env` file or define environment variables manually. Terminal and CI do not load those values automatically unless configured by scripts.

If the application reads `APP_PROFILE`, `DATABASE_URL`, or similar variables, document how to provide them in the README/pipeline. Do not rely on variables that exist only on one developer's machine.

### 6.4. Gradle properties and init scripts

Gradle can read configuration from multiple places:

- `gradle.properties` in the project.
- `gradle.properties` in Gradle User Home.
- System properties and command-line options.
- Gradle init scripts in Gradle User Home or the init script directory.
- Settings/build scripts and plugin management.

The IDE may use a different Gradle User Home from the terminal or configure different JVM/options. CI usually uses a fresh home directory or a separately cached Gradle User Home.

This can change repositories, proxies, credentials, plugin resolution, daemon JVM, parallelism, or build cache settings.

When comparing, record the relevant configuration files and their locations. Do not blindly copy `~/.gradle` or init scripts from a developer machine to CI; they may hold personal settings or credentials.

## 7. Dependency and Plugin Resolution Differ

The IDE may build cleanly because dependencies were downloaded and cached earlier. Terminal or CI uses a fresh Gradle User Home and must resolve from repositories again. If a repository is blocked, credentials are missing, or an artifact was deleted, the build can fail.

### 7.1. Checking the dependency graph

For runtime dependencies:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

To see why Gradle picked a version:

~~~bash
./gradlew dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~

Adjust module/configuration names per project. For plugins, inspect plugin management and plugin repositories; application runtime dependencies do not represent the plugin classpath.

### 7.2. Repository credentials and plugin repositories

Dependencies may resolve from Maven Central, internal repositories, or the plugin portal. The IDE may have credential helpers, proxies, or init scripts that CI lacks.

Check:

- `repositories` in project/settings.
- `pluginManagement.repositories` in settings.
- Credentials supplied via environment/secret stores.
- Proxies/firewalls and certificate trust.
- Whether repository URLs are reachable from the CI runner.
- Whether the dependency version actually exists in configured repositories.

Never put tokens into source control or logs. Use CI secret variables and configure credentials via appropriate Gradle mechanisms.

### 7.3. Dependency caches can mask configuration bugs

A developer who already downloaded dependencies can build offline or from cache even if the currently configured repository is no longer reachable. A clean CI agent lacks that cache and exposes the failure.

You can test building without cached dependencies by using a clean Gradle User Home or a dedicated cache in a test job. Do this in a temporary workspace without deleting your active personal Gradle cache.

The `--refresh-dependencies` option tells Gradle to re-verify dependencies per cache policy; it does not fix wrong credentials or repository URLs.

### 7.4. Plugin resolution happens before many tasks

If the failure occurs in settings/configuration or when applying a plugin, check plugin versions, plugin repositories, and Gradle compatibility. Compile tasks have not started yet, so changing application runtime dependencies is likely unrelated.

## 8. Operating System, Filesystem, and Shell Differences

Builds working on Windows yet failing on Linux CI are a frequent occurrence. Differences go beyond Java versions.

### 8.1. Case sensitivity in paths

Windows filesystems are typically case-insensitive by default, whereas Linux is usually case-sensitive.

For example, source imports or resource lookups:

~~~java
getResource("/Config/application.yml");
~~~

While the actual file in the repository is:

~~~text
config/application.yml
~~~

On a Windows machine, the path may still work; on Linux, it can fail to locate the resource.

Verify spelling and casing of packages, resources, directories, and files referenced by tasks. Git also has edge cases when renaming files with only casing changes that require care on case-insensitive filesystems.

### 8.2. File permissions and executable bits

Linux CI may execute shell scripts requiring executable permissions. Files checked out without the executable bit can trigger `Permission denied`.

Check:

~~~bash
git ls-files --stage
ls -l ./gradlew
~~~

The Gradle Wrapper on Unix needs the executable bit. If the bit was lost in Git, restore it with `git update-index --chmod=+x gradlew` and commit the file metadata change.

On Windows, script execution and permission models differ from Linux.

### 8.3. Path separators and path lengths

Windows uses backslashes in native paths, while Unix-like systems use forward slashes. Java usually provides portable path APIs, yet shell scripts, command lines, and custom tasks may hard-code separators.

Windows also has path length limits depending on version and configuration. CI checkouts at deep paths can cause some tools to fail while an IDE project at a shorter path succeeds.

Use Gradle/Java path APIs and avoid concatenating paths manually as strings. If failures occur only in CI with deep paths, check workspace paths and output directories.

### 8.4. Line endings and file encodings

Git may check out files with CRLF on Windows and LF on Linux. Shell scripts can fail if shebangs or line endings are wrong. Properties, YAML, SQL, templates, and source files can also be affected by encoding.

Declare conventions in `.gitattributes`, e.g.:

~~~gitattributes
*.sh text eol=lf
*.bat text eol=crlf
*.cmd text eol=crlf
*.java text
*.gradle text
*.gradle.kts text
~~~

Not every file should be forced to the same line ending. Choose rules matching each file type and the tools using it.

### 8.5. Default charset, locale, and timezone

JDK, OS, and environment may use different default charsets, locales, or timezones. This affects tasks reading/writing text when encoding is unspecified, number/date formatting, sorting, and tests comparing outputs.

Java 18 and newer default to UTF-8 across many standard charset APIs per JEP 400, whereas older runtimes may depend on platform defaults. If a task requires UTF-8, specify encoding explicitly instead of relying on the default charset.

If results depend on timezone/locale, configure them explicitly or declare them as task inputs. Do not let cached outputs vary by environment without Gradle knowing.

### 8.6. Shell and quoting differences

A command running in Bash does not necessarily run identically in PowerShell or cmd.exe. String quoting, environment variables, wildcards, colons in project paths, and argument passing can differ.

Bash example:

~~~bash
./gradlew :orders-service:test --tests 'com.example.orders.OrderServiceTest'
~~~

PowerShell:

~~~powershell
.\gradlew.bat :orders-service:test --tests 'com.example.orders.OrderServiceTest'
~~~

If build scripts invoke shell commands themselves, verify the actual shell used in CI. Avoid relying on aliases, functions, or commands existing only on developer machines.

## 9. Generated Sources and Annotation Processing

The IDE may automatically mark generated source directories or run annotation processors according to the project model. Terminal/CI only creates generated sources when Gradle tasks/plugins are properly configured.

Common examples:

- Lombok or other annotation processors.
- MapStruct.
- OpenAPI/Swagger generators.
- Protobuf/gRPC code generation.
- Kotlin kapt or KSP.
- Internal code generators.

If the IDE build passes while Gradle compilation fails with `cannot find symbol`, check whether generated sources are produced before compilation.

### 9.1. Do not rely on leftover generated files on the machine

A developer may have run a generator earlier, and the IDE sees outputs sitting in the build directory. A clean CI checkout lacks those files.

Generated sources should be outputs of Gradle tasks and properly wired into source sets and the task graph. Do not ask developers to commit temporary build outputs unless project convention dictates it.

### 9.2. Declare task dependencies explicitly

Gradle needs to know that compile tasks consume generator outputs. Use task providers/output properties to wire producer-consumer relationships rather than relying on manual run order.

If a generator creates files without declaring outputs, Gradle may not know when to re-run it or when outputs can be reused.

## 10. Caches and the Gradle Daemon Can Make Environments Differ

IDEs usually run repeated builds on the same workspace and Gradle User Home. CI may run in a clean workspace or use caches restored from an earlier job.

Related mechanisms:

- Up-to-date checking based on outputs and execution history in the workspace.
- Build cache restoring task outputs by cache key.
- Configuration cache reusing configuration/task graphs.
- Dependency cache storing resolved metadata and artifacts.
- Gradle daemon reusing JVM processes.

### 10.1. Testing a clean build to isolate

In a test workspace, you can run:

~~~bash
./gradlew clean build --no-build-cache --no-configuration-cache --stacktrace --info
~~~

Flags like `--no-configuration-cache` and some cache options depend on the Gradle version. If an older wrapper rejects a flag, omit unsupported flags and note the difference.

This command rules out several effects from existing outputs, the build cache, and the configuration cache. It does not delete the dependency cache, switch the JVM, or fix the environment.

Run `clean` only in a workspace dedicated to that build. Never run multiple concurrent invocations in the same build directory because one `clean` task can delete outputs of another invocation.

### 10.2. Comparing when re-enabling caches

If a clean build passes while regular builds fail, re-enable one mechanism at a time:

1. Re-run with normal up-to-date checking.
2. Enable build cache.
3. Enable configuration cache if the build supports it.
4. Use a Gradle User Home/cache matching CI to compare dependency resolution.

Enabling one mechanism at a time identifies which layer alters the outcome. Do not delete all caches right at the start because that destroys evidence of the cache entry or dependency state that caused the difference.

### 10.3. Remote build cache and CI

CI may read outputs from a remote cache populated by another build. Only tasks with complete inputs/outputs and proper cacheability should use the cache. If a custom task reads hidden environment variables or undeclared files, a cache hit can return unsuitable outputs.

If cache poisoning or bad cache entries are suspected, check push permissions and trust boundaries of the remote cache. Untrusted pull requests should normally only read cache; trusted pipelines should write per organizational policy.

## 11. Gradle Configuration Differences Between Local and CI

A build can be affected by Gradle properties, init scripts, daemon settings, and project configuration.

| Configuration | IDE/local | Terminal | CI |
|---|---|---|---|
| Gradle distribution | Likely uses Wrapper | May accidentally use global Gradle | Should use Wrapper |
| Gradle JVM | IDE Gradle JVM setting | JAVA_HOME/daemon criteria | Runner/container JDK |
| Toolchain | Detected/provisioned JDK | Same build config, may lack JDK | Runner needs provisioned/installed JDK |
| Gradle User Home | User home/IDE setting | May differ from shell | Dedicated runner/cached home |
| Init scripts | May have personal scripts | May differ | Usually minimal or org-managed |
| Credentials/proxy | IDE/helper may supply | Shell environment | CI secrets/proxy |
| Working directory | Project root in IDE | Current terminal directory | Job working directory |
| Cache | Local/remote cache | User cache | Restored cache/remote cache |
| OS/filesystem | Developer machine | Developer machine | Runner image/OS |

### 11.1. GRADLE_USER_HOME

Gradle User Home holds per-user data and settings, including the dependency cache, wrapper distributions, daemon state, init scripts, and global configurations.

You can check it:

~~~bash
echo "$GRADLE_USER_HOME"
~~~

PowerShell:

~~~powershell
$env:GRADLE_USER_HOME
~~~

If unset, Gradle uses the default location inside the user's home directory. CI may set a different directory or cache it across jobs.

A different Gradle User Home can explain why the IDE finds plugins/dependencies while CI cannot, or why both sides run different init scripts.

### 11.2. Do not copy personal configs into the repository

A `~/.gradle/init.gradle` file can configure internal repositories or plugin resolution on a developer's machine. CI lacks that file, so the build fails.

The long-term fix is placing mandatory project settings inside controlled settings/build logic, or supplying standard init scripts through CI infrastructure. Credentials must still come from a secret store.

### 11.3. Offline mode and dependency freshness

If the IDE runs offline using cached dependencies while CI must download them, builds can fail due to repository/proxy issues. Conversely, local may resolve dynamic versions differently from CI due to cache freshness.

Use dependency locking and pinned versions when reproducible builds are needed. For dynamic/changing dependencies, understand cache policies and control refresh timing.

## 12. CI Runners, Checkouts, and Pipelines Differ from Local

CI is not simply a terminal on another machine. Pipelines usually run in ephemeral environments with separate checkouts, users, permissions, and pre/post-build steps.

### 12.1. Incomplete checkouts

CI may check out sources with shallow clones, sparse checkouts, or skip Git submodules. Build scripts may read Git tags, commit history, submodule contents, or files produced by an earlier pipeline step.

Check:

~~~bash
git status --short
git rev-parse --show-toplevel
git rev-parse HEAD
git submodule status
~~~

If the build derives versions from Git tags/history, shallow checkouts can make version calculation fail or yield a different version from local.

### 12.2. Build depends on uncommitted files

A config file, test certificate, generated source, or local properties file may exist on a developer machine without being committed to the repository. The IDE uses that file and passes; a clean CI checkout lacks it.

Determine whether the file is an official build input. If so, track a template file and supply values via secrets/config. Never commit credentials or private keys just to make CI pass.

### 12.3. Runner images and system packages

Some tasks require tools outside Java: Node, Python, Docker CLI, native compilers, database clients, browsers, or system libraries. Developer IDEs may already have these installed; CI runner images do not.

Build scripts should explicitly check or provision needed tools. Record external tool versions if they affect artifacts.

### 12.4. Parallelism and resource limits

CI can run with different worker counts, CPU, memory, and file descriptor limits than local. Builds failing only when running in parallel can indicate custom task race conditions, shared outputs, or undeclared task ordering dependencies.

You can test diagnosis with:

~~~bash
./gradlew build --no-parallel --max-workers=1 --stacktrace --info
~~~

If the build passes sequentially yet fails in parallel, investigate shared mutable state, task output collisions, generated files, and external services. Do not treat reducing workers as the final fix if tasks still contain races.

Low CI memory limits can also cause OOMs or killed processes. Distinguish resource failures from compile/dependency failures.

## 13. Repeatable Diagnostic Workflow

When IDE passes yet terminal/CI fails, proceed in order. Each step gathers evidence before changing configuration.

### Step 1: Record the passing and failing commands

Record exactly:

- Which IDE action ran (Sync, Build, Run, test, or Gradle task).
- Specific Gradle task if applicable.
- Full terminal/CI command.
- Working directory.
- Commit/source revision.
- Timestamp and first error log.

Do not just write "IDE build passes" or "CI fails".

### Step 2: Confirm the source revision matches

Check commit, branch, uncommitted changes, submodules, and generated files. CI must be building the exact commit you are comparing against.

~~~bash
git rev-parse HEAD
git status --short
~~~

A single uncommitted file on a developer machine can be the sole difference.

### Step 3: Use the Gradle Wrapper and the same task

Run from the exact root:

~~~bash
./gradlew :orders-service:build --stacktrace --info
~~~

On Windows:

~~~powershell
.\gradlew.bat :orders-service:build --stacktrace --info
~~~

If the IDE ran a different task, adjust the comparison so both sides execute the same task graph.

### Step 4: Compare Java and Gradle runtimes

Collect:

~~~bash
java -version
javac -version
./gradlew --version
./gradlew javaToolchains
~~~

Record the IDE's Gradle JVM and CI's Java runtime. Check plugin/Gradle compatibility before changing bytecode targets.

### Step 5: Compare working directory and environment

Confirm project root, `JAVA_HOME`, `GRADLE_USER_HOME`, proxy, profiles, and required variables. Log only non-sensitive values.

Check relative paths, case-sensitive file paths, and local-only files.

### Step 6: Classify the failing phase

Determine whether the failure occurs at:

- Wrapper/Gradle startup.
- Settings/plugin resolution.
- Project configuration.
- Dependency resolution.
- Compilation/generated sources.
- Tests.
- Packaging/verification.
- Application startup/deployment.

The failing phase tells you which configuration/classpath to inspect.

### Step 7: Try a clean build in a separate workspace

Run a clean build with controlled caching. Do not share a build directory with another invocation. If needed, use a dedicated Gradle User Home to verify clean dependency resolution.

### Step 8: Compare OS and external tools

If local is Windows and CI is Linux, check casing, permissions, line endings, shells, paths, encoding, locale, and non-Java tools.

### Step 9: Fix the smallest root cause and re-run

Once the difference is identified, fix the right configuration source: Wrapper, toolchain, environment, repository, task inputs, paths, or CI image. Re-run the failing task and then the relevant lifecycle task.

## 14. Sample Commands to Collect Info for Terminal and CI

A diagnostic step can print non-sensitive environment details:

~~~bash
pwd
git rev-parse --show-toplevel
git rev-parse HEAD
git status --short
java -version
javac -version
./gradlew --version
./gradlew javaToolchains
~~~

In PowerShell:

~~~powershell
Get-Location
git rev-parse --show-toplevel
git rev-parse HEAD
git status --short
java -version
javac -version
.\gradlew.bat --version
.\gradlew.bat javaToolchains
~~~

Then run the failing task:

~~~bash
./gradlew :orders-service:build --stacktrace --info
~~~

Do not enable `--debug` by default or dump the entire environment into CI logs; overly verbose logs can expose internal URLs, headers, or sensitive plugin data. If Build Scans or log uploads to external services are used, follow your organization's data policy.

## 15. Minimal CI Configuration Example

A CI job should select the Java version explicitly and use the Wrapper. General shell step example:

~~~bash
java -version
./gradlew --version
./gradlew clean build --stacktrace
~~~

If the build uses toolchains, the runner must have the required JDK or a configured provisioning mechanism. If dependencies live in private repositories, the job needs credentials via secrets.

For multi-step pipelines, ensure each step uses the right working directory. If the build needs generated files or database services, declare setup steps before running corresponding tasks.

Do not write pipelines relying on implicit runner state, such as files manually created in an earlier run or unguaranteed dependency caches.

### 15.1. Use the same Wrapper and Java baseline

The repository should document:

- Gradle Wrapper version.
- JDK used to run Gradle.
- Java toolchain/compiler release.
- Minimum Java runtime of the artifact.
- Non-Java external tools and required versions.

CI should build/test on the committed baseline. If the product supports multiple Java runtimes, maintain a separate test matrix rather than testing solely on the newest JDK.

### 15.2. CI caches must be keyed appropriately by environment

If CI restores Gradle User Home or task caches, cache keys should reflect relevant factors such as Gradle wrapper version, OS/architecture, and key dependency/config files according to pipeline caching strategy.

Never directly share `build/` directories across parallel jobs. Use the Gradle build cache to share task outputs; each job still needs its own workspace.

## 16. Common Symptoms and Investigation Directions

| Symptom | Possible difference | Investigation direction |
|---|---|---|
| IDE compile passes, terminal `compileJava` fails | IDE compiler/JDK differs from Gradle toolchain | Check Gradle JVM, toolchain, compiler args |
| IDE sync passes, CI fails at plugin resolution | Plugin repository, credentials, or Gradle version differs | Check settings, Wrapper, and plugin repositories |
| IDE test passes, CI test fails | Test runner/JVM/classpath or full suite differs | Run same Gradle test task, check test launcher |
| Local passes, CI `cannot find symbol` | Missing generated sources or annotation processor | Check generator tasks and source set wiring |
| Windows passes, Linux fails | Path casing, permissions, line endings, or shell | Check Git metadata and filesystem |
| Local passes, CI cannot download dependency | Local cache, proxy, or credentials differ | Check repository access and secrets |
| IDE passes, terminal fails from subdirectory | Working directory/build root differs | Use `-p` and explicit project paths |
| Fails only in parallel | Task race or output collision | Run sequentially to isolate, fix task dependencies/outputs |
| Clean build fails yet regular build passes | Local/generated outputs or cache masks difference | Check untracked files and task inputs |
| CI fails after upgrading dependency | Different resolved version or higher JDK baseline | Run `dependencyInsight` and check runtime requirements |
| App runs locally yet fails in container | Runtime image/server JDK or environment differs | Check final image and `java.home` inside process |
| Fails only on new CI runner | External tools or OS image changed | Compare runner images, tool versions, and resource limits |

## 17. Designing Projects to Build Consistently Everywhere

A reliable build should not depend on hidden state in the IDE or developer machine. Express all required inputs inside the repository or pipeline.

### 17.1. Use the Gradle Wrapper

Commit Wrapper files and instruct contributors to use `./gradlew` or `gradlew.bat`. Avoid requiring every developer to install an exact global Gradle version.

### 17.2. Declare toolchains and Java release

Use Java toolchains for compiler/test launchers and `options.release` for the Java platform baseline. Document the JDK needed to run Gradle and plugins.

### 17.3. Declare dependencies and repositories explicitly

Use controlled versions, dependency locking where appropriate, and explicit repository settings. Never rely on artifacts already cached on developer machines.

### 17.4. Declare task inputs/outputs

Custom tasks must declare inputs, outputs, and task dependencies. Never read hidden files or environment variables and expect Gradle to automatically know when to re-run.

### 17.5. Standardize files and tools

Use `.gitattributes` for line endings, explicit encoding, and portable path APIs. Document external non-Java tools required by the build.

### 17.6. Provide one standard verification command

The README or contributor guide should provide a CI-equivalent command, such as:

~~~bash
./gradlew clean build
~~~

If CI runs extra mandatory tasks like integration tests or static analysis, document that exact command. Developers can run the exact same command before opening a pull request.

### 17.7. Test in a production-like environment

If production runs a Linux container with Java 17, include a CI job running on a compatible environment. Building on Windows/JDK 21 is no substitute for runtime testing on Linux/Java 17.

## 18. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| IDE Build Project passing means Gradle build passes | The IDE may use a different compiler and task graph |
| Gradle sync succeeding means all tests ran | Sync mainly configures/imports the project |
| `java -version` shows Gradle's JVM | Must check `./gradlew --version` and Gradle JVM setting |
| Having a newer JDK installed means Gradle uses it automatically | IDE, daemon criteria, `JAVA_HOME`, or `org.gradle.java.home` may select another JDK |
| Wrapper locks both Gradle and JDK | Wrapper locks the Gradle distribution; the JVM running Gradle is configured separately |
| Java toolchain changes Gradle daemon JVM | Toolchain selects compiler/test launcher for tasks |
| Local pass proves the source tree is clean | Untracked/generated files or personal configs may mask errors |
| CI failing is always CI's fault | CI often exposes undeclared dependencies or environment assumptions |
| Deleting cache fixes every local/CI issue | Cache is just one factor; it does not fix JDKs, paths, credentials, or task graphs |
| Reducing workers is a permanent fix for races | Fix shared state and output collisions inside tasks |
| Copying `.gradle` from developer machine to CI is good | Can leak personal init scripts, credentials, and local state |
| Build passing on newer JDK proves older JDK compatibility | Must compile with appropriate release and test on runtime baseline |

## 19. Checklist When Build Fails Only in Terminal or CI

Before changing configuration, collect:

- [ ] Which IDE action succeeded: Sync, Build, Run, test, or Gradle task?
- [ ] Does the IDE delegate build/run to Gradle?
- [ ] Do the IDE and terminal run the same Gradle Wrapper version?
- [ ] Are the IDE's Gradle JVM and terminal/CI JVM identical?
- [ ] Are Java toolchain and `options.release` explicitly declared?
- [ ] Does the test launcher use the right Java version?
- [ ] Are both environments building the exact same commit and source files?
- [ ] Are tasks and project paths identical?
- [ ] Is the working directory the right Gradle root?
- [ ] Are `JAVA_HOME`, `GRADLE_USER_HOME`, proxies, and profiles aligned?
- [ ] Does CI have credentials to access dependency/plugin repositories?
- [ ] Are generated sources and annotation processors invoked via Gradle?
- [ ] Are file paths case-sensitive or Windows-dependent?
- [ ] Do line endings, encoding, permissions, and shells differ?
- [ ] Are untracked files or personal configs making local pass?
- [ ] Does the CI runner have the required JDK and non-Java tools?
- [ ] Does the build race when running in parallel or when multiple jobs share outputs?
- [ ] Is caching masking missing dependencies or task inputs?
- [ ] Has it been reproduced via the Wrapper in a clean workspace?
- [ ] Has a smoke test been run on a production-like runtime?

## Conclusion

A build working in the IDE yet failing in the terminal or CI usually stems from differences in execution tools, JVMs, task graphs, working directories, environments, dependency resolution, filesystems, or cache states. The first step is determining whether the IDE actually ran Gradle or used its own compiler/test runner, then running the same Gradle Wrapper and task to establish a meaningful comparison.

Collect Java/Gradle versions from the actual process, verify toolchains and runtime baselines, inspect the root directory and environment, and then categorize the failure under configuration, dependencies, compilation, testing, or deployment. CI should use the Wrapper, clean checkouts, explicit JDKs/toolchains, credentials from secret stores, and isolated workspaces per job. Once builds stop relying on personal configurations or local-only files, results will stay consistent across IDE, terminal, and CI.
