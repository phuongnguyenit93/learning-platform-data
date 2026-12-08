# Minimal Error Reproduction and Preserving Diagnostic Evidence

When a Java build fails, the most effective approach usually begins with reproducing the error in a controlled way. An error message appearing in CI can involve source code, dependencies, JDKs, build plugins, caches, environment settings, task ordering, or external services. Changing multiple things at once, deleting caches immediately, or re-running with a different command can erase original traces and make the cause harder to pinpoint.

**Minimal error reproduction** means narrowing the failing scenario down to the smallest part that still exhibits the problem. **Preserving diagnostic evidence** means recording enough information for others to understand, verify, and repeat the failure.

These two practices reinforce each other:

- Stable reproduction separates real bugs from transient incidents.
- Narrowing scope reduces the number of variables to investigate.
- Complete evidence lets others verify results without guessing the environment or command run.
- A small reproducer verifies the fix and prevents changing unrelated parts.

The goal is not to build a tiny project at all costs. The goal is to preserve **the exact conditions needed for the error to keep occurring**, while eliminating parts that do not affect the failure.

## 1. Why Reproduce Before Fixing?

A build failure is typically detected via one of these symptoms:

- A compile or test task fails.
- The build runs unusually slowly or hangs.
- A developer machine builds fine yet CI fails.
- Only one module in a multi-project build fails.
- The build fails only when parallel execution or the build cache is enabled.
- Dependency resolution selects a different version than expected.
- An artifact is produced yet behaves incorrectly at runtime.
- A test passes sometimes and fails other times despite unchanged source code.

Without establishing reproduction conditions, a code change can accidentally make the failure disappear on the current run without fixing the root cause. For example, running `clean` can hide a bug caused by stale outputs; increasing a timeout can mask a race condition; disabling a task can turn the build green while skipping a required check.

Reproducing before fixing gives a clear baseline for comparison:

```text
Before fix: command X + environment Y -> error E
After fix:  command X + environment Y -> success
```

If the command, environment, or inputs change between runs, confidence in the fix's effectiveness drops.

## 2. Distinguishing Symptoms, Causes, and Trigger Conditions

A stack trace or `BUILD FAILED` line is a symptom. It does not necessarily point directly to the root cause.

Example:

```text
Execution failed for task ':service:compileJava'.
> Could not resolve all files for configuration ':service:compileClasspath'.
```

The symptom is that the compile task failed. The cause may be an unreachable repository, missing credentials, a non-existent dependency version, or invalid metadata. Editing Java source code in this case will not resolve the failure.

Record three layers of information:

| Layer | Question | Example |
|---|---|---|
| Symptom | What happened? | `compileJava` failed with `Could not resolve` |
| Trigger condition | When does the error appear? | Only on CI, only when running offline, or only with JDK 21 |
| Root cause | What puts the system into the error state? | Expired repository token or incompletely published dependency |

Do not infer the cause solely from the first task reporting an error. Look for the underlying message at the end of the stack trace, plugin logs, or services the task invokes.

## 3. Preserve Evidence Before Attempting Fixes

When an error first happens, save the initial state and logs before performing actions that alter the environment.

Keep:

- The exact build command and the directory it was run from.
- The process exit code.
- Full stdout/stderr or generated log files.
- Timestamp of the failure and commit/revision being built.
- Working tree status, uncommitted changes, and related generated files.
- JDK, Gradle/Maven Wrapper, and OS versions.
- Influencing arguments, profiles, and environment variables (record only names and non-sensitive values).
- Test reports, daemon logs, build scans, or dependent service logs if available.
- Failure frequency: always occurs, intermittent, or environment-specific.

Avoid deleting `build/`, `.gradle/`, `~/.gradle/caches`, `~/.m2/repository`, containers, or test databases before recording needed evidence. Those areas may hold stale outputs, caches, or state needed to reproduce the bug. If you need to test in a clean environment, create a separate copy/workspace or save evidence first before changing state.

### 3.1. Capturing commands and logs to a file

Linux/macOS:

```bash
./gradlew :service:test --stacktrace --info --console=plain \
  > diagnostics-gradle.log 2>&1
status=$?
printf 'exit_code=%s\n' "$status" >> diagnostics-gradle.log
```

Windows PowerShell:

```powershell
& .\gradlew.bat :service:test --stacktrace --info --console=plain *> diagnostics-gradle.log
$buildExitCode = $LASTEXITCODE
Add-Content diagnostics-gradle.log "exit_code=$buildExitCode"
```

With Maven:

```bash
mvn -pl service -am test -e \
  > diagnostics-maven.log 2>&1
status=$?
printf 'exit_code=%s\n' "$status" >> diagnostics-maven.log
```

These examples capture both standard output and errors into a single file. In PowerShell, `$LASTEXITCODE` holds the exit code of the last native program; capture it immediately after the Maven/Gradle command.

Do not copy only the last few lines of the log. Earlier lines may show which task produced bad state or which dependencies were resolved before the error occurred.

### 3.2. Preserve timing and revision details

Record the commit:

```bash
git rev-parse HEAD
git status --short
```

These two commands identify the revision and uncommitted changes. If the error occurs only with local changes, preserve the relevant diff so others can reproduce it.

Do not include files containing secrets or personal data in a diagnostic bundle. You can store raw logs in a controlled internal location and create a redacted copy for sharing.

## 4. Recording the Build Environment

An error may depend on tool versions or the operating system. Document the environment in enough detail so others do not have to guess.

### 4.1. Java and JDK

```bash
java -version
javac -version
```

If the build uses Java toolchains, the JDK running Gradle/Maven may differ from the JDK used for compilation. Record both when that difference is meaningful.

With Gradle:

```bash
./gradlew --version
```

Output shows the Gradle version, JVM, and related environment details. Check toolchain settings in build scripts or task logs to identify the actual compiler.

With Maven:

```bash
mvn -version
```

This displays Maven version, Java version, Java home, and OS. If Maven runs in a CI container, record the image/version or digest when possible.

### 4.2. Operating system and architecture

Linux:

```bash
uname -a
```

PowerShell:

```powershell
Get-CimInstance Win32_OperatingSystem |
    Select-Object Caption, Version, OSArchitecture
```

For native library or cross-compilation bugs, also record CPU architecture, compiler, and target platform. A pure Java JAR can run across OSes, whereas plugins/native tasks can produce platform-dependent outputs.

### 4.3. Build tool and project configuration

Record:

- Gradle Wrapper or Maven Wrapper version.
- Plugin versions related to the failing task.
- `gradle.properties`, `settings.gradle`, `pom.xml`, and active profiles (non-sensitive parts only).
- Dependency lock/verification metadata if present.
- Configured repositories and mirrors.
- Whether daemon, parallelism, configuration cache, or build cache are enabled.

You do not need to send entire config files if they are huge or contain unrelated internal details. Save the parts required to reproduce and keep the values affecting the failure intact.

## 5. Reproduce with the Exact Failing Command

The first step is re-running the exact same command, commit, and environment if possible. Do not change tasks, profiles, JDKs, or cache policies before confirming the initial failure.

Gradle example:

```bash
./gradlew clean build
```

If the error occurred with this command, the first reproduction should use the exact same command. Once confirmed, you can run a variant with more verbose logging:

```bash
./gradlew clean build --stacktrace --info --console=plain
```

Maven example:

```bash
mvn clean verify
```

Then:

```bash
mvn clean verify -e
```

`-e` shows fuller exceptions. `-X` enables very verbose debug logging, useful when `-e` is insufficient, yet it can print URLs, headers, paths, or sensitive info. Use only when needed and inspect logs before sharing.

### 5.1. Controlled repetition

If the error occurs consistently, one reproduction may suffice to begin narrowing down. If intermittent, run repeatedly and record pass/fail counts.

Example tracking:

| Run | Commit | Command | Result | Notes |
|---|---|---|---|---|
| 1 | `abc123` | `./gradlew test` | Fail | `OrderServiceTest` timed out |
| 2 | `abc123` | `./gradlew test` | Pass | No input changes |
| 3 | `abc123` | `./gradlew test` | Fail | Same test, different completion time |

This pattern suggests a flaky test or environment dependency. Never keep only the final passing run.

## 6. Narrowing Scope Layer by Layer

After preserving the initial error, reduce scope step by step. A useful progression:

1. **From entire pipeline to stage:** identify the failing job or phase.
2. **From stage to task:** identify the first task that did not complete.
3. **From task to source set/module:** run only the relevant module or source set.
4. **From source set to test/class:** run only the relevant test or class.
5. **From class to method/input:** retain the minimal data that still triggers the failure.
6. **From project to reproducer:** remove plugins, dependencies, or files that have no effect.

After each step, record the command and result. If the failure vanishes, the part just removed likely contained a required condition; restore it and try narrowing in another direction.

### 6.1. Narrowing Gradle tasks

Preview the task graph:

```bash
./gradlew build --dry-run
```

`--dry-run` prints scheduled tasks without running task actions. Then invoke the specific task:

```bash
./gradlew :service:compileJava --stacktrace --info
```

Or run tests for just one module:

```bash
./gradlew :service:test --stacktrace --info
```

Run a specific test with JUnit/Gradle Test:

```bash
./gradlew :service:test --tests 'com.example.OrderServiceTest.rejectsEmptyOrder'
```

If the error only occurs when running the project-wide `build`, do not assume a standalone task will reproduce it. The failure may depend on task ordering, another project's output, root configuration, or parallel task execution.

### 6.2. Narrowing Maven modules

In a multi-module Maven build, select one project with `-pl` and pull in required upstream modules with `-am`:

```bash
mvn -pl service -am test -e
```

To run one specific test with Surefire:

```bash
mvn -pl service -am -Dtest=OrderServiceTest#rejectsEmptyOrder test
```

If the failure occurs in integration tests using Failsafe, test selection is normally controlled via `-Dit.test=...` and the build must reach `verify` per plugin configuration:

```bash
mvn -pl service -am -Dit.test=OrderApiIT verify
```

Module name, test class, and phase must match project configuration. If a task depends on plugin executions or lifecycle phases after `package`, running `test` alone may not reproduce it.

## 7. Building a Minimal Reproducer Without Losing Failure Conditions

A good reproducer preserves everything needed for the error to appear and drops unrelated parts. You do not always need to create a brand-new project. You can start by running a smaller task inside the existing project.

Reproducer levels:

| Level | What is kept | When appropriate |
|---|---|---|
| Minimal command | Same project, running only the failing task/test | Error is tied to a specific task or test |
| Minimal module | One module and mandatory dependencies | Error appears inside a multi-project build |
| Minimal source | Smallest class/test/input | Error lies in logic or compiler behavior |
| Standalone sample build | Minimal Wrapper/POM/build script and reproducer source | Reporting bugs to plugins, Gradle/Maven, or external libraries |
| Minimal container/fixture | Pinned JDK, OS image, and dependent services | Error depends on environment or integration |

### 7.1. Keep critical build files

When creating a sample project, do not immediately strip:

- Gradle/Maven Wrapper and matching version.
- Required repository declarations or mirrors.
- Relevant plugin versions.
- Java toolchain/compiler release.
- Dependency locks or version constraints.
- Profiles, source sets, or custom tasks causing the error.
- Related annotation processors or code generators.

If the error involves a plugin, a reproducer without that plugin will no longer reproduce it. If the error involves dependency resolution, dropping repositories or lockfiles can alter the selected versions.

### 7.2. Removing one factor at a time

A controlled reduction approach:

1. Create a copy of the reproducer or a dedicated branch.
2. Re-run and verify the error still occurs.
3. Remove one unsuspected plugin/dependency/source/resource.
4. Re-run the exact same command.
5. If the error remains, keep the removal; if the error vanishes, restore the removed factor.
6. Continue until nothing else can be removed while keeping the error alive.

This is practical delta debugging. Changing one small piece at a time tells you which part caused the error to vanish.

### 7.3. Minimal Gradle reproducer example

Suppose a failure occurs only when a custom task reads resources and generates an index file. The project can be reduced to:

```text
reproducer/
├── gradlew
├── gradlew.bat
├── gradle/wrapper/
│   ├── gradle-wrapper.jar
│   └── gradle-wrapper.properties
├── settings.gradle
├── build.gradle
└── src/main/resources/
    └── sample.yml
```

`settings.gradle`:

```groovy
rootProject.name = 'resource-index-reproducer'
```

`build.gradle`:

```groovy
tasks.register('generateIndex') {
    def sourceDirectory = layout.projectDirectory.dir('src/main/resources')
    def outputFile = layout.buildDirectory.file('generated/index.txt')

    inputs.dir(sourceDirectory)
    outputs.file(outputFile)

    doLast {
        def files = fileTree(sourceDirectory).files
        def output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.text = files.collect { it.name }.join('\n')
    }
}
```

Run:

```bash
./gradlew generateIndex --stacktrace --info
```

This example is only a reproducer skeleton. To reproduce a real bug, keep the exact implementation/task properties/Gradle version causing the failure. Do not swap the implementation for a "similar" task and conclude you reproduced the same issue.

### 7.4. Minimal Maven reproducer example

If the bug lies inside a Maven plugin, the sample project should keep the exact plugin version and execution:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>
  <groupId>com.example.repro</groupId>
  <artifactId>plugin-reproducer</artifactId>
  <version>1.0-SNAPSHOT</version>

  <build>
    <plugins>
      <plugin>
        <groupId>org.example</groupId>
        <artifactId>example-plugin</artifactId>
        <version>1.2.3</version>
        <executions>
          <execution>
            <goals>
              <goal>run</goal>
            </goals>
          </execution>
        </executions>
      </plugin>
    </plugins>
  </build>
</project>
```

`org.example:example-plugin:1.2.3` is an illustrative placeholder. A real reproducer must use the actual coordinates/version and plugin configuration causing the error, along with the minimal required source/resources.

## 8. Separating Source, Build Logic, Dependency, and Environment Failures

Not all failures require the same reproduction strategy. Categorize before narrowing.

| Error group | Symptoms | Reproduction direction |
|---|---|---|
| Source/compile | Compiler reports syntax, type, or annotation processing errors | Run compile task/module; preserve source and compiler options |
| Test | Assertion, exception, or timeout in tests | Run test/class individually; preserve test data and runtime classpath |
| Dependency resolution | Cannot download module or version | Keep repositories, mirrors, non-sensitive credential context, and dependency declarations |
| Plugin/task | Custom task or plugin execution fails | Keep plugin versions, task graph, inputs/outputs, and build tool version |
| Cache/incremental | Wrong only after input changes or cache restore | Compare clean, incremental, cache off/on, and input fingerprints |
| Parallelism | Fails only when tasks/tests run concurrently | Repeat with same parallel settings; test sequentially to isolate |
| Runtime/package | Build passes yet JAR/WAR fails to run | Keep artifact, manifest, runtime classpath, and launch command |
| Environment/OS | Fails only on one runner or OS | Keep JDK, OS, architecture, environment, and characteristic filesystem |
| Network/service | Timeout, 401/403, unavailable API/database | Save safe request metadata, status, latency, and service health |

Categorizing does not replace investigation; it helps pick the smallest useful experiment.

## 9. Using Clean Builds and Incremental Builds Properly

`clean` is a useful experiment, yet should not be the first step for every incident.

### 9.1. Errors appearing only in incremental builds

If a clean build passes yet an incremental build produces wrong outputs, a task may declare incomplete inputs/outputs or handle incremental changes improperly.

Experiment:

1. Build once to produce outputs.
2. Modify exactly one input.
3. Re-run the task without cleaning.
4. Check whether the task re-ran.
5. Compare outputs with those from a clean build.

If incremental output differs from clean output, that is strong evidence of an incremental/task state bug.

### 9.2. Errors disappearing only after clean

This can point to stale outputs, stale generated sources, improperly cleaned task outputs, or cache state. Do not just note "clean fixed it." Identify which file/state was removed by `clean` and why it broke the build.

### 9.3. Distinguishing project clean from build cache clean

In Gradle:

```bash
./gradlew clean build --no-build-cache --rerun-tasks
```

This command deletes project outputs, disables the build cache for the run, and forces task re-execution. It helps verify a build executing from scratch, yet may still use the dependency cache and configuration cache depending on the command/configuration.

You do not need to delete all of `~/.gradle` or `~/.m2` to run a clean project test. When inspecting dependency caches, use a dedicated Gradle User Home or Maven local repository for the reproducer rather than deleting shared data.

## 10. Investigating Dependency Resolution

When failures involve dependencies, trace which module/version was requested and why the build picked that source/version.

### 10.1. Gradle

View the dependency graph:

```bash
./gradlew :service:dependencies --configuration runtimeClasspath
```

View why a dependency was chosen:

```bash
./gradlew :service:dependencyInsight \
  --dependency jackson-databind \
  --configuration runtimeClasspath
```

For compile errors, replace `runtimeClasspath` with `compileClasspath` accordingly. If the dependency is in tests, inspect `testRuntimeClasspath` or `testCompileClasspath`.

Record repository declarations and version selectors. Dynamic versions, SNAPSHOTs, changing modules, or cached metadata can yield different results across runs.

### 10.2. Maven

View the dependency tree:

```bash
mvn -pl service dependency:tree
```

View the effective POM when suspecting parent POM/profiles/plugin management altered configuration:

```bash
mvn -pl service help:effective-pom
```

The effective POM can be very long and contain internal URLs or values; share only relevant excerpts after checking for sensitive info.

If failures occur only when downloading dependencies, record repository/mirror, HTTP status, version, and timestamp. Never put tokens or passwords into shared logs.

## 11. Investigating Cache and Incremental Execution Errors

Caching can make bugs hard to reproduce if task outputs depend on undeclared inputs or stale state remains.

With Gradle, compare cases:

```bash
# Build with current cache configuration
./gradlew :service:compileJava --info

# Without build cache
./gradlew :service:compileJava --no-build-cache --rerun-tasks --info

# Refresh dependency resolution when suspecting cached metadata/artifacts
./gradlew :service:dependencies --refresh-dependencies
```

These commands answer different questions:

- `--no-build-cache` avoids restoring task outputs from the build cache.
- `--rerun-tasks` forces eligible tasks to re-execute.
- `--refresh-dependencies` refreshes dependency resolution state.

Do not flip all flags on at once if the goal is identifying the cause. Change one factor at a time to see whether the failure ties to the build cache, incremental state, or dependency cache.

With Maven, `-U` instructs Maven to check for updated snapshots and previously missing artifacts per Maven rules:

```bash
mvn -U -pl service verify
```

This does not wipe the entire local repository. If you need to reproduce against a clean repository, configure a separate local repository with `-Dmaven.repo.local=...` and populate only needed dependencies for that environment.

## 12. Investigating Parallelism and Race Condition Errors

If failures appear only with parallel execution enabled, preserve the original settings and run repeatedly before switching to sequential.

Then compare:

```bash
# Current parallel configuration
./gradlew build --parallel --stacktrace --info

# Try sequential to isolate
./gradlew build --no-parallel --stacktrace --info
```

Depending on Gradle version and settings, parallel behavior can come from project parallelism, the Worker API, or test forks; `--no-parallel` does not necessarily disable all concurrency inside plugins/tasks.

For tests, check:

- Are files/databases/ports shared?
- Do tests depend on execution order or static state?
- Do tasks write to a shared output file?
- Is a task missing a dependency edge and running before its input is ready?
- Do workers/processes share a temporary directory?

If the error disappears when running sequentially, that is a concurrency clue, not proof that disabling parallelism is the final fix.

## 13. Investigating Flaky Tests

When the same test passes sometimes and fails other times, record:

- Test name and test suite.
- Run count, pass/fail counts, and failure rate.
- Seed if the test uses random data.
- Start/end timestamps and timeouts.
- Worker/fork/thread counts.
- Ports, database schemas, or shared resources.
- Network/service dependencies and status.
- Stack traces, stdout/stderr, and test reports for each failure.

Running an isolated test repeatedly can help scope it:

```bash
./gradlew :service:test --tests 'com.example.OrderServiceTest' --rerun-tasks
```

With Maven Surefire:

```bash
mvn -pl service -Dtest=OrderServiceTest test
```

If the test fails only when run as part of the full suite, the cause may be shared state or ordering. If it fails only under load, it may involve races, timeouts, or resource exhaustion. Do not simply raise retry counts to make pass rates look better.

## 14. Investigating Hanging Builds or Excessively Slow Tasks

A hanging build differs from a fast failure. While the process has not exited yet, collect evidence while it remains in the hung state.

Record:

- Currently executing task and elapsed time.
- CPU/memory usage of Gradle/Maven/JVM processes.
- JVM thread dump if suspecting deadlock or lock contention.
- Last log lines before progress stopped.
- Status of networks, databases, or child processes the task is waiting on.

Find JVM PIDs:

```bash
jcmd -l
```

Capture thread dump:

```bash
jcmd <pid> Thread.print > thread-dump.txt
```

Or:

```bash
jstack <pid> > thread-dump.txt
```

Replace `<pid>` with the actual process ID. If the build spawns multiple JVMs/workers, identify the specific hung process.

For the Gradle daemon, check logs in Gradle User Home under `daemon/<gradle-version>/`. Paths and filenames depend on version/config. Save logs before stopping the daemon or clearing caches.

Do not share thread dumps publicly without reviewing contents: they can contain internal class names, paths, URLs, or data from stack frames.

## 15. Using Binary Search to Find the Introducing Commit

If you know an older commit built cleanly and a newer commit fails, you can use `git bisect` to pinpoint the first commit introducing the failure.

Workflow:

1. Pick a known good revision confirmed to pass.
2. Pick a known bad revision confirmed to fail.
3. Run `git bisect start` and mark good/bad.
4. At each midpoint commit, run the exact same verification command.
5. Mark `good` or `bad` based on reproduction outcome.
6. Finish with `git bisect reset` to return to the original revision.

Example:

```bash
git bisect start
git bisect bad HEAD
git bisect good <known-good-commit>
```

Then at each revision:

```bash
./gradlew :service:test --no-build-cache
```

Mark result:

```bash
git bisect good
# or
git bisect bad
```

When finished:

```bash
git bisect reset
```

Only use `git bisect run` when you have a reliable verification script that returns stable exit codes and does not mutate repository state in a way affecting subsequent runs. If the failure is flaky, automated binary search can misclassify commits.

## 16. Keeping Shareable and Reusable Evidence

A diagnostic bundle should have a clear structure so reviewers do not have to hunt through scattered files.

Example:

```text
diagnostics/
├── README.md
├── command.txt
├── environment.txt
├── git-revision.txt
├── build.log
├── test-reports/
│   ├── index.html
│   └── TEST-*.xml
├── daemon-or-plugin-logs/
├── thread-dump.txt              # Only when build hangs
├── dependency-tree.txt          # When error involves dependencies
└── reproducer/
    ├── gradlew
    ├── gradle/wrapper/
    ├── settings.gradle
    ├── build.gradle
    └── src/
```

Not every bug needs every file. Store only relevant evidence so the diagnostic package stays concise and readable.

### 16.1. Contents of the diagnostic README

The README should answer:

- What is the error and what is its impact?
- What is the exact command to reproduce?
- Which directory must it be run from?
- Which revision was checked?
- Which JDK/build tool/OS was used?
- Does the error happen every time or intermittently?
- What are the expected and actual outcomes?
- Which log/report files hold the evidence?
- Do any steps require services, credentials, or environment variables?
- Which experiments were run and what was each experiment's result?

### 16.2. Never include secrets in evidence

Debug logs can contain:

- Authorization headers or access tokens.
- Passwords in connection string URLs.
- Internal repository URLs.
- Usernames, home directories, or hostnames.
- Test data copied from production systems.
- Config file contents holding sensitive details.

Before sharing, review and redact sensitive values. Keep variable names and structure when needed for diagnosis, replacing secrets with placeholders like `<REDACTED>`. Do not strip crucial error lines during redaction; replace only the secret values.

## 17. Choosing the Right Log Level

More verbose logs carry more clues yet grow larger and may expose sensitive data. Escalate log levels step by step.

| Level | Gradle | Maven | When to use |
|---|---|---|---|
| Default | No extra flag | No extra flag | Capture initial symptoms |
| Stack trace/exception | `--stacktrace` | `-e` | View exception chain and error location |
| Detailed info | `--info` | Plugin-dependent; usually default output plus `-e` | View task/configuration and related activity |
| Deep debug | `--debug` | `-X` | Investigate plugins, resolution, or internal behavior when standard logs are insufficient |

Do not start every investigation with deep debug logging. Logs can become huge, hard to read, and leak environment info. Store raw logs in controlled storage and share only reviewed copies.

## 18. Using Build Scans and Tool Reports

Gradle Build Scans can provide task timelines, dependency resolution, cache behavior, environment details, and other build insights:

```bash
./gradlew build --scan
```

Build Scans help when bugs depend on task ordering, caching, or CI environments. However, scans can upload build data to a configured service; follow organizational policy before sharing links.

Gradle profile:

```bash
./gradlew build --profile
```

Maven can generate dependency trees or effective POMs:

```bash
mvn dependency:tree
mvn help:effective-pom
```

These reports do not replace raw logs. They supplement configuration and dependency graph information.

## 19. A Controlled Error Reproduction Workflow

You can apply this workflow to most Java build incidents:

1. **Stop mutating the environment:** do not delete caches, outputs, or containers before saving evidence.
2. **Record symptoms:** task, error message, timestamp, frequency, and impact.
3. **Record revision:** commit, working tree, and related local files.
4. **Record environment:** OS/architecture, JDK, build tool, plugins, and cache state.
5. **Save command and logs:** preserve exact command, cwd, stdout/stderr, and exit code.
6. **Reproduce as-is:** re-run the exact command under the same conditions.
7. **Classify the error:** source, test, dependency, plugin, cache, parallelism, runtime, or environment.
8. **Narrow layer by layer:** pipeline → task → module → test/source/input.
9. **Build a reproducer:** remove one unrelated factor at a time and verify the error persists.
10. **Test one variable at a time:** toggle cache, parallelism, JDK, or dependency independently.
11. **Record each experiment:** command, conditions, outcome, and evidence.
12. **Verify the fix:** re-run the reproducer and broader test/contract suites.
13. **Package diagnostics:** README, logs, reports, and redacted reproducer.

## 20. Example: Failure Occurs Only on CI

Suppose a developer runs:

```bash
./gradlew clean check
```

and the build passes, yet CI reports `Could not resolve com.example:internal-api:2.1.0`.

Do not immediately add another dependency or edit source code. Compare:

| Info | Developer | CI |
|---|---|---|
| Commit | `abc123` | `abc123` |
| Gradle version | Wrapper version | Wrapper version |
| JDK | Record `java -version` | Record `java -version` |
| Repository | May have local Maven/Gradle cache | Remote repository in job |
| Credentials | May come from user settings | CI secret variable |
| Cache | Previously downloaded dependencies | Restored cache or clean cache |

Next steps:

1. Save the full CI log and failing task.
2. Check repository URL/mirror and credential names without printing secrets.
3. Run `dependencyInsight` to identify the module/version being resolved.
4. Try building in a fresh workspace with a dedicated Gradle User Home to rule out local state.
5. If the failure is solely CI lacking credentials, reproduce using a test environment with equivalent read permissions.

The desired result is a reproducer demonstrating dependency resolution failing when lacking specific permissions/sources. Then the fix can focus on CI credential/repository configuration rather than altering application code.

## 21. Example: Error Appears Only After Incremental Builds

Suppose task `generateConfig` generates `build/generated/app.properties` from `src/main/config/app.yml`. A clean build produces valid output, yet after editing YAML and rebuilding, the output remains stale.

Workflow:

1. Build the first time and save the output.
2. Modify one value in the YAML.
3. Re-run the task without `clean`.
4. Check whether the task became `UP-TO-DATE` or `FROM-CACHE`.
5. Re-run with `--no-build-cache --rerun-tasks`.
6. Compare outputs between incremental and forced execution.

If forced execution produces updated output while incremental skipped running the task, the YAML input may be undeclared. If cache restored stale output, inspect input fingerprints and cache keys.

The minimal reproducer needs only the build logic of `generateConfig`, the initial YAML file, and the small edit triggering the bug. There is no need to keep the rest of the application if other modules do not affect the task.

## 22. Example: Test Fails Only When Running in Parallel

A test writes to a fixed file `build/test-data/result.json`. Two test workers writing to this file concurrently can overwrite or read each other's data.

To reproduce:

1. Record worker/fork count and test class.
2. Run the suite repeatedly under the original parallel settings.
3. Save reports and logs from failing runs.
4. Run the failing test individually.
5. Run the same test with lower parallelism to compare.
6. Check shared files, ports, databases, and static state.

The fix is usually creating a dedicated temp directory per test/worker, allocating dynamic ports, or isolating test data. After fixing, re-run under the original parallel settings to prove the bug is solved under the actual trigger condition.

## 23. Common Mistakes When Reproducing and Saving Evidence

| Mistake | Consequence | Better practice |
|---|---|---|
| Deleting cache right when build fails | Loses state possibly needed to reproduce | Save logs and create a separate copy/workspace first |
| Sending only a screenshot of the last few lines | Missing task, dependencies, and root exception | Save full log alongside exit code |
| Changing multiple configs at once | Unknown which change made the error disappear | Change one variable at a time |
| Stripping too early and removing the failing plugin/version | Reproducer no longer shares the condition | Keep relevant toolchain, plugins, dependencies, and configs |
| Running `clean` for incremental-only bugs | Wipes the broken state before observing it | Reproduce incrementally first, then compare with clean |
| Running a flaky test only once | Can miss intermittent trigger conditions | Repeat and record frequency/seed/resources |
| Using `--debug` and sharing raw logs | Can expose credentials/URLs/internal data | Escalate log level only when needed and redact before sharing |
| Checking only the exit code | Misses test reports or wrong output with passing process | Check logs, reports, artifacts, and behavior |
| Using `--offline` to mask repository errors | Fails to identify network/credential source | Compare online/offline as two separate experiments |
| Disabling tasks/tests to turn build green | Alters build contract, hides bugs | Keep mandatory verification and narrow properly |
| Omitting commit/JDK/tool versions | Others cannot reproduce the same environment | Record revision and toolchain in diagnostic README |

## 24. Reproducible Bug Report Template

You can use this template when sending a bug report to teammates or plugin/build tool maintainers:

```text
Title:
[Brief description of symptom]

Impact:
[Which task/module/pipeline is affected? Does it block releases?]

Environment:
- OS / architecture:
- JDK (runtime):
- Java toolchain/compiler (if different):
- Gradle/Maven Wrapper:
- Relevant plugin versions:
- CI runner/container (if any):

Revision:
- Commit:
- Working tree changes:

Command:
[Full command, including arguments and working directory]

Expected:
[Expected outcome]

Actual:
[Actual outcome and exit code]

Reproduction rate:
[Always / N out of M runs / environment-specific]

Minimal reproduction:
[Required files and run steps]

Evidence:
- Build log:
- Test report:
- Dependency tree / task graph:
- Thread dump / scan / other diagnostics:

Experiments:
- [Changed one factor and outcome]
- [Changed another factor and outcome]

Sensitive data:
[Credentials/tokens and non-shareable data redacted]
```

This template helps recipients distinguish symptoms from root-cause hypotheses while providing complete reproduction details.

## 25. Principles to Remember

- Reproduce the error using the exact initial command, revision, and conditions before altering the environment.
- Save logs, exit code, test reports, task/dependency evidence, and toolchain details before running `clean` or deleting caches.
- Narrow from pipeline to task, module, test, and input; remove one factor at a time.
- A minimal reproducer must preserve the plugins, versions, repositories, toolchains, and configs required for the error to appear.
- Distinguish clean builds, incremental builds, build caches, and dependency caches; they can surface errors differently.
- For flaky or parallel failures, record frequency, workers, seeds, and shared resources.
- For hangs, capture thread dumps and logs before killing the process.
- Use `dependencyInsight`, `dependency:tree`, task graphs, and appropriate reports to test hypotheses.
- Never share debug logs, Build Scans, or configs containing secrets before reviewing and redacting.
- A fix is confirmed only when the original reproduction command no longer fails and broader checks still pass.

Minimal error reproduction turns a confusing incident into a testable case. By preserving failure conditions, narrowing step by step, and saving thorough evidence, teams can pinpoint causes more accurately, evaluate fixes more reliably, and avoid repeating the same investigation in future builds.
