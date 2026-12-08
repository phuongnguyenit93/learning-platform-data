# Identifying Whether an Error Belongs to Environment, Configuration, or Task Execution

When a Gradle command fails, the final message usually only indicates where the build stopped. To find the real cause, you need to determine which phase the error appeared in and which component is responsible: the Gradle runtime environment, build configuration, dependency resolution, or a task's action.

For example, a missing JDK error can occur before Gradle reads the build script. A plugin-not-found error usually occurs when Gradle configures the build and resolves plugins. A Java compilation error occurs when the compiler task executes. All three cause the build command to return an error code, yet the troubleshooting steps are completely different.

This lesson presents a diagnostic workflow aligned with the build lifecycle to help narrow down the cause before modifying code or configuration.

## 1. Start from the Lifecycle of a Gradle Build

A Gradle invocation typically goes through three main phases: initialization, configuration, and execution. Before these phases, the Gradle Wrapper and JVM must also start successfully.

~~~text
Command ./gradlew ...
       |
       v
Gradle Wrapper / JVM startup
Locate wrapper, download distribution if needed,
select JVM, and start Gradle
       |
       v
1. Initialization
Read settings.gradle(.kts)
Create Gradle and Project models
Identify projects in the build
       |
       v
2. Configuration
Read build.gradle(.kts)
Apply plugins
Configure tasks and dependencies
Build task graph
       |
       v
Dependency / variant resolution
Find matching components, versions, and artifacts
       |
       v
3. Execution
Run tasks according to the graph
Compile, test, package, copy, deploy...
       |
       v
Build result
SUCCESS or FAILED
~~~

| Phase | What is Gradle doing? | Common error examples |
|---|---|---|
| Wrapper/JVM startup | Locate Gradle distribution, choose JVM, and start up | Failed to download distribution, wrong JDK, JVM fails to start |
| Initialization | Read settings, determine root project, included builds, and subprojects | Cannot read settings, invalid project path |
| Configuration | Read build scripts, apply plugins, configure tasks | Syntax error, plugin not found, invalid task configuration |
| Dependency resolution | Find modules, versions, metadata, variants, and artifacts | Repository error, missing credentials, no compatible variant |
| Execution | Execute tasks and external programs | Compile error, test failure, permission denied writing output |

Dependency resolution can be triggered at different times because Gradle uses lazy configuration. Some configurations are only resolved when a task requires them. Therefore, a dependency resolution error may appear while Gradle prepares a task or right before the task runs.

Point to remember: a task name appearing in the log does not automatically mean the error is inside the task action. Gradle might be resolving inputs or configuring that task prior to execution.

## 2. Three Main Cause Categories

You can start with three broad categories:

**Environment errors** occur when the machine or Gradle process lacks the conditions required to run: incompatible JDK, missing permissions, out of disk space, network/proxy errors, locked files, or process startup failures.

**Configuration errors** occur when Gradle cannot construct a valid build model: broken settings/build scripts, inapplicable plugins, non-existent project paths, missing properties, or invalid task configurations.

**Task execution errors** occur after Gradle has constructed the task graph and started executing work: compiler failure, test failure, task file read/write errors, or a child process returning a non-zero exit code.

Dependency resolution is a distinct area to identify during diagnosis. It is often tied to dependency and repository configuration, yet it is also affected by network environment, credentials, metadata, and variants.

| Category | First question | Common evidence |
|---|---|---|
| Environment | Can Gradle/JVM start and access required resources? | Wrapper, JVM, permissions, network, disk, file locks |
| Configuration | Can Gradle read and configure a valid build? | Settings, build scripts, plugins, properties, task configuration |
| Resolution | Can Gradle find the required dependencies/variants? | Repositories, versions, metadata, credentials, variants |
| Execution | Which task action or process failed? | Compiler, test worker, archive, external process, output files |

An error can involve multiple categories. For instance, a compile task reporting a missing class could stem from a wrong import in code, a missing dependency on the compile classpath, or failed dependency resolution. Follow the evidence rather than categorizing from a single message line.

## 3. First Step: Identify the Command and Environment Actually Used

Before editing the build, record how the command was invoked. The same repository can be run in different environments:

- Gradle Wrapper in the terminal.
- Globally installed Gradle.
- Gradle run from the IDE.
- CI runner with its own environment variables and secrets.
- Container or remote build agent.

If the terminal uses the Wrapper while the IDE uses a different Gradle distribution, results may differ. If the terminal and IDE pick different JDKs, the error might only appear in one place.

### Always check the Gradle Wrapper

In a project with a Wrapper, prefer running:

~~~shell
./gradlew build
~~~

On Windows:

~~~powershell
.\gradlew.bat build
~~~

The Wrapper selects the Gradle distribution declared in:

~~~text
gradle/wrapper/gradle-wrapper.properties
~~~

Example:

~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
~~~

If the Wrapper fails to download the distribution, the build can fail before reading settings or build scripts. In this case, check the URL, network, proxy, TLS certificates, write permissions to Gradle User Home, and disk space.

Do not swap the Wrapper for a globally installed Gradle command just for a quick test without recording the version difference. Doing so can hide compatibility issues between the Wrapper and the environment.

### Record versions and JVM

Run:

~~~shell
./gradlew --version
~~~

This command helps determine the Gradle version, the JVM running Gradle, and related environment details. If this command also fails, resolve the Wrapper/JVM issue before investigating tasks.

Cross-check further:

~~~shell
java -version
javac -version
~~~

These two commands show the Java found on PATH. They are not necessarily the JDK that the Gradle daemon or IDE is using.

## 4. Distinguishing the JVM Running Gradle from Java Toolchains

A common source of confusion is that a project can use multiple JDKs for different purposes.

- **Gradle JVM**: the JVM running the Gradle daemon and build logic.
- **Java toolchain**: the JDK/JRE selected by Java tasks to compile, test, or run Java tools.
- **IDE Gradle JVM**: the JVM the IDE uses when importing/syncing or running Gradle from the IDE.
- **JAVA_HOME/PATH**: affects how the shell locates Java and how the Wrapper/Gradle is launched, depending on configuration.

Example:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
~~~

The project requires a Java 21 toolchain for compatible Java tasks. That does not automatically mean the Gradle daemon must also run on Java 21. The Gradle daemon needs a JVM compatible with the Gradle version in use; the toolchain serves the project's compiler/runtime.

### Signs of JDK/JVM errors

| Message or symptom | Investigation direction |
|---|---|
| JAVA_HOME is set to an invalid directory | Check the path and JDK at JAVA_HOME |
| Could not determine java version | Check the Java selected by Wrapper/Gradle and compatibility |
| Unsupported class file major version | Check which JDK/Gradle/plugin is reading or running which bytecode version |
| No matching toolchains found | Check required toolchain, installed JDKs, and toolchain download configuration |
| Build works in terminal but fails in IDE | Compare the IDE's Gradle JVM and Gradle distribution |
| Compiler uses wrong Java version | Check Java toolchain and compiler task configuration |

### Check Java configuration

Look up the relevant settings:

- Terminal's JAVA_HOME and PATH.
- org.gradle.java.home in gradle.properties or user configuration.
- Java toolchain in build scripts/convention plugins.
- Gradle JVM in the IDE.
- JDKs installed on the machine or provided by the CI image.

Do not change all settings simultaneously. First identify which JVM is actually being used at the failing stage.

## 5. Environment Errors: Wrapper, Daemon, Network, and Machine Resources

If Gradle cannot start yet or cannot access required resources, investigate the environment first.

### Wrapper fails to download Gradle distribution

Possible causes include:

- Cannot reach the distribution URL.
- Proxy is not configured for the Gradle process.
- TLS inspection or corporate certificate is not trusted by the JVM.
- Distribution server is temporarily unavailable.
- No write permissions in Gradle User Home.
- Insufficient disk space to download/extract the distribution.

Check distributionUrl, network/proxy, and Wrapper logs. If the machine only fails when downloading the distribution the first time, yet runs fine once the distribution is cached, this points to network access or cache write permissions.

### Gradle daemon

The Gradle daemon is a background process reused between builds. It avoids repeated JVM startup and build logic loading overhead.

You can check status:

~~~shell
./gradlew --status
~~~

Stop the daemon:

~~~shell
./gradlew --stop
~~~

Then re-run the build to see whether the error is related to background process state.

Situations worth checking:

- The daemon was killed due to out-of-memory.
- The daemon JVM uses incompatible options.
- An old daemon holds stale environment state or file handles.
- A plugin or build logic causes an error inside the daemon process.
- The machine has process/thread limits or system resource constraints.

Stopping the daemon is a controlled test; it does not fix configuration or code bugs by itself. If the error recurs, inspect the daemon log corresponding to the Gradle version and timestamp.

Daemon logs are usually in Gradle User Home under the structure:

~~~text
caches/
  ...
daemon/
  <gradle-version>/
    daemon-<pid>.out.log
~~~

The actual location depends on Gradle User Home. You can determine Gradle User Home via environment variables or user configuration.

### Network, proxy, and repositories

A network error can occur when resolving plugins or dependencies. Distinguish between:

- Cannot reach the Gradle distribution.
- Cannot reach the plugin repository.
- Cannot reach the dependency repository.
- DNS/TLS/proxy errors.
- Repository requires authentication.
- Server returns HTTP 401, 403, 404, or 5xx.

Different repository types can be configured in different places. The Plugin DSL typically uses pluginManagement.repositories in settings; project dependencies use repositories in build scripts or dependency resolution management.

If a plugin cannot be resolved, adding a repository to the project's repositories block may not solve the problem. Check the repository at the right layer.

### Permissions, file locks, and disk space

Messages such as AccessDeniedException, Permission denied, Read-only file system, No space left on device, or directory creation errors usually indicate environment/filesystem issues.

Check:

- Does the user running Gradle have permissions to read sources and write to the build directory?
- Is Gradle User Home writable?
- Is an antivirus/indexer locking output files?
- Is another process using the files?
- Are disk space and inodes sufficient?
- Is the path too long or containing characters unsupported by external tools?
- Does the CI workspace have the right ownership?

Do not delete the Gradle cache or build directories wholesale without identifying which file is failing. First read the full exception and pinpoint the exact path.

## 6. Initialization and Settings Errors

Initialization happens before Gradle configures individual projects. Issues here usually relate to settings and build structure.

Common files to inspect:

~~~text
settings.gradle
settings.gradle.kts
gradle.properties
buildSrc/
build-logic/
included build settings
~~~

### Non-existent project path

Example settings:

~~~groovy
rootProject.name = 'shop'
include 'app', 'domain', 'shared'
~~~

If a project is included but the directory does not exist or projectDir is mapped incorrectly, Gradle may fail to create the expected project model.

Mapping a project directory:

~~~groovy
include 'domain'
project(':domain').projectDir = file('modules/domain-core')
~~~

When encountering a project-not-found error, check:

- Is the project path spelled correctly?
- Is the project included in settings?
- Does projectDir point to a valid directory?
- Are settings in included builds valid?
- Is the command being run from the correct root build directory?

### Settings plugin and pluginManagement errors

Plugins declared in settings or via the plugin DSL may need dedicated repositories.

Example:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~

If a settings plugin or a plugin applied via the plugins block fails to resolve, check pluginManagement, plugin ID, version, and repositories. Do not confuse the plugin resolution layer with project dependency repositories.

### Included builds and build logic

A build can include separate build logic:

~~~groovy
pluginManagement {
    includeBuild('build-logic')
}
~~~

An included build is still a separate build with its own settings, project model, and lifecycle. Gradle can wire components between builds via composite build substitution or plugin management according to configuration.

If the included build has broken settings or build scripts, the root build can fail right during initialization or configuration. In that case, the error might not be inside the app project being built.

Read the project path and file path in the stack trace to determine which build actually failed.

## 7. Configuration Errors: Build Scripts, Plugins, and Project Model

The configuration phase reads build scripts, applies plugins, creates tasks, and sets properties. Errors in this phase usually happen before any task actions run.

Example:

~~~groovy
plugins {
    id 'java'
}

tasks.register('packageApp') {
    dependsOn tasks.named('jar')
}
~~~

If the build script has a syntax error, calls a non-existent API, or references a task incorrectly, Gradle can fail during configuration.

### DSL syntax errors

Groovy DSL example:

~~~groovy
dependencies {
    implementation 'org.example:library:1.0'
}
~~~

Kotlin DSL example:

~~~kotlin
dependencies {
    implementation("org.example:library:1.0")
}
~~~

You cannot use Groovy syntax directly in Kotlin DSL or vice versa. Identify the exact file type:

- build.gradle: Groovy DSL.
- build.gradle.kts: Kotlin DSL.
- settings.gradle: Groovy settings DSL.
- settings.gradle.kts: Kotlin settings DSL.

Compile/syntax error messages may point to a specific line, though the cause sometimes lies in an applied script from elsewhere or a convention plugin.

### Plugin not found or incompatible

Example:

~~~groovy
plugins {
    id 'com.example.custom-plugin' version '1.4'
}
~~~

Possibilities:

- Incorrect plugin ID.
- Version does not exist.
- Plugin repository is not declared.
- Repository is unreachable.
- Plugin requires a different Gradle/JDK version.
- Plugin is declared in buildSrc or an included build, and that build logic has an error.
- Plugin is already provided elsewhere and cannot declare a version in the current way.

Read the plugin resolution message and stack trace before changing versions randomly. If the plugin resolves successfully but fails when applied, that is a plugin configuration error, distinct from an artifact-not-found error.

### Missing required property

Build scripts or plugins may require a project property:

~~~groovy
def environmentName = providers.gradleProperty('environmentName')
    .get()
~~~

If the property is not passed, Gradle may report an error during the configuration phase.

It can be provided via the command line:

~~~shell
./gradlew build -PenvironmentName=staging
~~~

Or configured according to project/user/CI policy. Determine where the property is read and what values are valid; do not invent dummy values just to make the build pass.

### Invalid task configuration

For example, a task requires an input file that has not been configured:

~~~groovy
tasks.register('inspectConfig') {
    inputs.file(layout.projectDirectory.file('config/app.json'))
}
~~~

If task configuration or a plugin accesses a required property too early, the build may fail before execution. Distinguish between an unset property, a missing file, and a task action failing to read the file at runtime.

## 8. Dependency Resolution: Distinguishing Repositories, Versions, and Variants

Dependency resolution often sits at the boundary between configuration and execution. Gradle may have configured the tasks but cannot execute them because input dependencies cannot be resolved.

Example:

~~~groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.example:service-client:2.0'
}
~~~

Messages like:

~~~text
Could not resolve all files for configuration ':app:runtimeClasspath'.
Could not find org.example:service-client:2.0.
~~~

indicate that the configuration could not obtain the dependency. Investigate:

- Are the group/module/version coordinates accurate?
- Does the version exist in the repository?
- Is the repository declared in the right scope?
- Are network, proxy, TLS, and DNS working?
- Are credentials valid and authorized to read the artifact?
- Is the module metadata valid?
- Are dependency constraints or resolution rules taking effect?
- Does the variant requested by the consumer exist?

### Plugin repositories and dependency repositories

These two repository groups cannot be substituted arbitrarily:

| Type | Common configuration location | Purpose |
|---|---|---|
| Plugin repository | pluginManagement.repositories in settings | Resolve plugins declared via the plugins DSL |
| Dependency repository | repositories in project or dependencyResolutionManagement | Resolve libraries and project artifacts |
| Buildscript repository | buildscript.repositories | Resolve classpath for legacy buildscript dependencies |

If a plugin cannot be found, check the plugin repository. If a runtime library cannot be found, check the dependency repository of the corresponding configuration.

### No matching variant

A dependency may exist, yet Gradle still fails to select a matching variant.

For example, the consumer requires Java 21 while the producer only publishes a variant targeting a lower JVM or with different attributes. The message usually states that no matching variant was found or lists incompatible consumer/producer attributes.

Troubleshooting steps:

1. Identify the consumer configuration, e.g., compileClasspath or runtimeClasspath.
2. Read the attributes the consumer is requesting.
3. Read the variants the producer publishes.
4. Check target JVM, usage, category, library elements, and custom attributes.
5. Fix the metadata/toolchain/variant alignment on the proper side.

Do not add a JAR via a raw file path to bypass a variant mismatch if the dependency needs to participate in resolution as a component.

### Version conflicts are not necessarily errors

Gradle can pick one version out of multiple requested versions according to resolution rules. To see why a version was chosen:

~~~shell
./gradlew :app:dependencyInsight --dependency service-client --configuration runtimeClasspath
~~~

This command shows dependency paths and the reason a version was selected. If the build actually fails due to a strict constraint or resolution rule, the report helps locate the source of the requirement.

## 9. Execution Errors: Identifying Which Task Action Failed

Once Gradle has configured the build and started execution, logs normally show the task paths running.

Example:

~~~text
> Task :domain:compileJava FAILED
> Task :app:test SKIPPED
~~~

Task :domain:compileJava is where the error is reported. However, you still need to read the exception to distinguish source code errors, compile classpath issues, toolchains, or filesystem errors.

### Compile tasks

Compiler errors usually include details such as:

- cannot find symbol
- package ... does not exist
- incompatible types
- error: ...
- Compiler process exited with non-zero code

Possible causes include:

- Invalid Java code.
- Wrong import or package.
- Missing compile dependency.
- Incorrect compile classpath/variant.
- Annotation processor not running.
- Incorrect JDK/toolchain.
- Generated sources not yet created or not wired into the source set.

If the error is cannot find symbol, do not jump to the conclusion that it is solely a code bug. Check the classpath and generated sources if the symbol comes from another module/dependency.

### Test tasks

A test task can fail because of:

- Assertion failure.
- Exception in test or application code.
- Test engine cannot find tests.
- Test worker fails to start.
- Test JVM process was killed or ran out of memory.
- Test depends on an external service/database.
- Test uses resources or files missing in the CI environment.

Distinguish test assertion failures from worker startup errors. Test reports and worker logs usually provide more detail than the :test FAILED line.

Example running tests with logs:

~~~shell
./gradlew :app:test --info --stacktrace
~~~

If you need to focus on one test:

~~~shell
./gradlew :app:test --tests "com.example.OrderServiceTest"
~~~

A test filter helps isolate a subset of tests; it does not fix environment issues or missing dependencies.

### Tasks running external processes

A task may invoke a compiler, Node, Docker, shell script, database migration tool, or another program. When the process returns a non-zero exit code, Gradle may report:

~~~text
Process 'command ...' finished with non-zero exit value 1
~~~

This indicates the child process failed. Read the process stdout/stderr, actual command line, working directory, environment, and input files.

Check:

- Does the executable exist on PATH?
- Is the tool version right?
- Does the process have file read/write permissions?
- Is the working directory correct?
- Are environment variables and credentials passed through?
- Are external services ready?
- What does the exit code mean according to the tool's documentation?

Do not modify the Gradle task just because it is the reporting point if the real cause lies inside the child program.

## 10. Reading Logs: Start from the First Meaningful Error

A failed build can print many lines of exceptions. Downstream tasks may be skipped or fail because an output was not produced. The last line is not necessarily the root cause.

A useful reading order:

1. Find the line `FAILURE: Build failed with an exception.`
2. Read the `What went wrong?` section.
3. Identify the task/project path if present.
4. Read the first meaningful exception and its `Caused by` lines.
5. Cross-reference with the executing task or Gradle phase.
6. Ignore downstream errors that are mere consequences until there is independent evidence.

Example:

~~~text
> Task :app:compileJava FAILED

Execution failed for task ':app:compileJava'.
> Compilation failed; see the compiler output below.

error: package com.example.domain does not exist
~~~

This indicates the compile task failed because the compiler could not see the package. Inspect compileClasspath, project dependencies, and source/package declarations before changing task execution.

Another example:

~~~text
Could not resolve all files for configuration ':app:compileClasspath'.
Could not find com.example:domain-api:2.0.
~~~

Here, the compile task may not have run the compiler at all. The error occurred while resolving input classpath dependencies. Investigate repositories, dependency coordinates, and network first.

### Caused by and nested exceptions

A Gradle exception can wrap exceptions from the compiler, filesystem, network, or child processes. Read through the exception layers to locate the concrete cause.

Example:

- A Gradle task exception wraps an IOException.
- The IOException wraps an AccessDeniedException.
- Task failure is just the outermost layer; the actual issue is filesystem permissions.

The full stack trace helps connect these layers.

## 11. Choosing the Appropriate Log Level

You do not need to start with the most verbose logs. Increase the level of detail according to the question you are trying to answer.

| Option | Purpose |
|---|---|
| No extra option | View basic errors and task outcomes |
| --stacktrace | View the error stack trace |
| --info | View additional details on configuration, tasks, and dependency/cache behavior |
| --debug | Very detailed logging for deep investigation |
| --scan | Generate a Build Scan to inspect the build if the service/plugin is configured and permitted |

Example:

~~~shell
./gradlew build --stacktrace
~~~

When more context is needed:

~~~shell
./gradlew build --info --stacktrace
~~~

Use debug selectively:

~~~shell
./gradlew build --debug
~~~

Debug logs can be very long and may contain internal paths, repository details, environment variables, or sensitive data written by plugins/tasks. Before sharing logs, review and redact credentials/tokens, internal URLs, and sensitive data.

A Build Scan provides detailed timelines and task information, but generating a scan may send build data to a configured service. Follow your organization's policy before publishing or sharing scans.

## 12. Using the Task Graph to Scope the Error

The task graph shows which tasks Gradle plans to run and the dependencies between them.

List tasks:

~~~shell
./gradlew tasks --all
~~~

Inspect task details:

~~~shell
./gradlew help --task test
~~~

Preview the graph without executing task actions:

~~~shell
./gradlew build --dry-run
~~~

In multi-project builds, use explicit task paths:

~~~shell
./gradlew :app:compileJava
~~~

This narrows the scope of investigation. Calling just `build` can select many tasks across multiple projects, causing errors to appear in a project unrelated to the change under inspection.

### Distinguishing task dependencies from task ordering

`dependsOn` adds a task dependency to the graph. `mustRunAfter` and `shouldRunAfter` only constrain ordering if the relevant tasks are already selected. If a consumer needs a producer's output, you must declare proper dependencies/input-output wiring; ordering alone does not guarantee the output is produced.

When a task is skipped, check the skip reason and its dependencies. UP-TO-DATE, FROM-CACHE, NO-SOURCE, and SKIPPED have distinct meanings; not every status is an error.

## 13. Isolating the Error with a Smaller Command

After reading the error, reduce the build scope while keeping the necessary conditions intact.

For example, if the full build fails compiling `:app`:

~~~shell
./gradlew :app:compileJava --stacktrace
~~~

If the compile task still fails, inspect the classpath:

~~~shell
./gradlew :app:dependencies --configuration compileClasspath
~~~

If a specific dependency is suspected:

~~~shell
./gradlew :app:dependencyInsight --dependency domain-api --configuration compileClasspath
~~~

If a task depends on output generated by a generator, invoke the consumer directly to inspect the graph:

~~~shell
./gradlew :app:compileJava --dry-run
~~~

Then run the actual task with `--info` to confirm the producer and consumer execute properly.

### Controlled isolation

Do not change JDK, dependency versions, plugin versions, and repositories simultaneously just to try things out. If the build starts passing, it will be difficult to know which change fixed the root cause.

Instead:

- Record the original command and environment.
- Pick one hypothesis.
- Change one factor.
- Re-run the minimal reproducible command.
- Compare errors before and after.
- Keep notes so results are reproducible.

## 14. Symptom and Investigation Matrix

| Symptom | First group to check | Next step |
|---|---|---|
| Wrapper fails to download distribution | Environment | URL, proxy, TLS, write permissions, disk |
| Wrong JAVA_HOME or JVM fails to start | Environment | JDK path, Gradle JVM, Gradle version |
| Build fails only in IDE | Environment/IDE configuration | Gradle JVM, Wrapper setting, environment |
| Cannot read settings file | Initialization/environment | File path, permissions, syntax |
| Project path does not exist | Settings configuration | include, projectDir, root build |
| Plugin not found | Plugin resolution/configuration | Plugin ID/version, pluginManagement.repositories |
| Cannot resolve dependency | Dependency resolution | Coordinates, repositories, credentials, network |
| No matching variant | Dependency/variant configuration | Attributes, target JVM, producer variants |
| Build script syntax error | Configuration | DSL, error line, applied files |
| Task/property not configured | Configuration | Provider/property conventions and required values |
| Compiler reports cannot find symbol | Compile execution or compile classpath | Sources, imports, dependencies, generated sources |
| Test assertion fails | Test execution | Test report, application behavior |
| Test worker fails to start | Environment/test execution | Test JVM, memory, process logs |
| AccessDeniedException writing output | Environment/execution | Directory permissions, file locks, antivirus |
| External process non-zero exit code | Child process execution | Command, stdout/stderr, environment |
| Configuration cache cannot be stored | Configuration/build logic | Plugin/task compatibility and report |
| Task keeps re-running | Task inputs/outputs or cache | Input snapshots, outputs, cacheability |

The matrix only identifies where to start. An error can cross multiple layers; use stack traces and logs to confirm.

## 15. Diagnostic Example: Build Fails Due to JDK

Suppose CI reports an error when running the Wrapper:

~~~text
Could not determine java version from '...'
~~~

Workflow:

1. Run `./gradlew --version` to see if the Wrapper starts.
2. Check the JDK used by the CI process via JAVA_HOME and PATH.
3. Check the Gradle Wrapper version in `gradle-wrapper.properties`.
4. Cross-check the JDK requirements for that Gradle version.
5. Check whether the CI image and IDE are using the same JDK.

If the Wrapper fails to start, there is no need to investigate compileJava or test yet. The error happens before execution.

## 16. Diagnostic Example: Plugin Not Found

Suppose the build reports:

~~~text
Plugin [id: 'com.example.company-plugin', version: '1.2'] was not found
~~~

Workflow:

1. Verify the plugin ID and version are accurate.
2. Check `pluginManagement.repositories` in settings.
3. Check if the plugin marker/artifact is published to the expected repository.
4. Check credentials, proxy, and network.
5. If the plugin lives in an included build or internal build logic, confirm the included build is properly declared and configured.

Do not start by adding a dependency to `implementation`. Plugin resolution and project dependency resolution are two different mechanisms.

## 17. Diagnostic Example: Compile Cannot Find Package

Suppose the compiler reports:

~~~text
error: package com.example.domain.api does not exist
~~~

There are at least three directions to check:

**Source code:** Are the package declaration and imports correct? Is the class/interface actually in the compiled source set?

**Compile classpath:** Did the consumer project declare `implementation project(':domain')` or the corresponding dependency? Does the producer project export the needed package through its module/variant?

**Dependency resolution:** Does the `compileClasspath` configuration resolve the producer/dependency? Is there a variant mismatch or version conflict?

Run:

~~~shell
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencyInsight --dependency domain-api --configuration compileClasspath
~~~

If the dependency is missing from the graph, investigate declarations and resolution. If the dependency is present yet the package still does not exist, inspect the actual artifact, source sets, package names, and module encapsulation if using JPMS.

## 18. Diagnostic Example: Task Fails Writing a File

Suppose:

~~~text
Execution failed for task ':app:generateConfig'.
> java.nio.file.AccessDeniedException: ...
~~~

The message points to the executing task and the filesystem denying the operation. Investigation direction:

1. Read the full path in the exception.
2. Identify where the task is writing output.
3. Check if the Gradle process user has directory write permissions.
4. Check if another process is locking the file.
5. Check antivirus or CI runner policies.
6. Check if the task is writing into source directories or another project's directory.
7. Check if the output property points to a valid location.

If the error only occurs on CI, compare the runner's user, workspace permissions, and filesystem with the local machine. There is no need to change dependency versions when the exception clearly indicates a write permission issue.

## 19. Configuration Cache and Plugin Compatibility Errors

If configuration cache is enabled and the build reports it cannot store or reuse the configuration cache, that does not necessarily mean task execution failed.

You can run a comparison:

~~~shell
./gradlew build --no-configuration-cache
~~~

If the build succeeds with configuration cache disabled yet fails when enabled, focus on build logic, plugins, and task configuration compatibility.

Some causes:

- A plugin accesses the Gradle model in an incompatible way.
- A task action captures or accesses unsupported configuration objects.
- The build script reads external state that configuration cache cannot track.
- A custom task does not declare inputs/configuration properly.
- An older plugin version does not yet fully support configuration cache.

Disabling configuration cache can help confirm the hypothesis and unblock work temporarily. For a permanent fix, inspect the configuration cache report and fix the relevant plugin/build logic.

Do not confuse configuration cache errors with the build cache. `--no-configuration-cache` only disables reusing configuration results for that invocation; it does not disable the task output build cache.

## 20. Commonly Used Diagnostic Options

| Command/option | When to use |
|---|---|
| ./gradlew --version | Identify the Gradle version and JVM actually used |
| ./gradlew --status | View running daemons |
| ./gradlew --stop | Stop daemons to retry with a fresh process |
| --stacktrace | View exceptions and nested causes |
| --info | Add logs about configuration, resolution, and tasks |
| --debug | Deep investigation when standard logs are insufficient |
| --dry-run | Preview the planned task graph |
| --offline | Determine whether the build depends on uncached artifacts |
| --refresh-dependencies | Re-check dependency resolution state |
| --no-configuration-cache | Compare whether the error relates to configuration cache |
| --no-build-cache | Compare behavior without restoring outputs from build cache |
| --rerun-tasks | Force selected tasks to re-run instead of being up-to-date |

Example of a basic diagnostic pass:

~~~shell
./gradlew --version
./gradlew :app:build --stacktrace
./gradlew :app:build --info --stacktrace
./gradlew :app:build --dry-run
~~~

You do not need to run every command in the table for every error. Choose commands that match the suspected phase.

## 21. An End-to-End Diagnostic Workflow

When receiving a Gradle error, follow this sequence.

### Step 1 — Record the reproduction conditions

Record:

- The exact command executed.
- Working directory/build root.
- Gradle Wrapper version.
- JVM running Gradle.
- OS, shell, and CI/IDE/container if relevant.
- Commit/source state.
- Whether the error appears locally, in the IDE, or on CI.

Do not start by modifying code; first establish where the error can be reproduced.

### Step 2 — Determine if Gradle has started

Run `./gradlew --version`.

- If it fails to run: focus on Wrapper, JVM, network, and Gradle User Home.
- If it runs: proceed to check initialization/configuration.

### Step 3 — Identify the failing phase

Read `What went wrong?`, task path, and stack trace.

- Cannot read settings: initialization.
- Build script/plugin error: configuration.
- Cannot resolve dependencies: resolution.
- Task action/compiler/test/process error: execution.

### Step 4 — Identify the specific project and task

Use the full task path such as `:app:compileJava`. If needed, check `tasks --all` and `--dry-run`.

### Step 5 — Separate dependency errors from task errors

If the error mentions a configuration like `compileClasspath` or `runtimeClasspath`, inspect the dependency report and `dependencyInsight`. If the compiler ran and emitted source errors, inspect the compiler output.

### Step 6 — Check relevant environment factors

Inspect only the factors consistent with the exception: JDK, permissions, network, disk, processes, services, or toolchains.

### Step 7 — Create a small test

Run the minimal task that reproduces the error. Do not change multiple variables at once.

### Step 8 — Confirm the cause and the fix

After fixing, re-run the exact command that reproduced the error. If the error originally occurred on CI, verify it on the same runner type or an equivalent environment.

### Step 9 — Document preventive measures

If the error was caused by unstable configuration or environment issues, document the required JDK, properties, repositories, credentials, toolchain, or services so others can reproduce the build.

## 22. Common Misconceptions

| Easy to mistake | Correct understanding |
|---|---|
| Task name compileJava appearing means the error is definitely in source code | Compile classpath, toolchain, or generated sources can also cause compile tasks to fail |
| Every build error is a code bug | Wrapper, JVM, settings, plugins, repositories, and filesystem can all cause failures |
| Plugin not found means an implementation dependency is missing | Plugin resolution has its own repositories and lifecycle |
| JAVA_HOME dictates every JDK in the build | Gradle JVM, IDE JVM, and Java toolchain can be different |
| Cached dependencies mean the build does not need network access | Metadata/versions may need refreshing or other artifacts may be missing |
| --stacktrace automatically reveals the fix | It provides the exception path; you must read the root cause and context |
| Task failure is always caused by the task action | Resolution or input validation can fail before the action runs |
| --dry-run proves tasks will succeed | It only shows the planned graph without executing task logic |
| --stop fixes Gradle daemon errors | It only stops the daemon; the underlying cause may still remain |
| Disabling caches fixes build errors | Useful only when errors involve cache behavior; it does not fix broken code or configuration |
| Errors on CI are always CI's fault | Compare JDK, properties, repositories, permissions, and services across environments |
| The last log line is the root cause | The cause may be in the first exception or a deeper Caused by |

## 23. Quick Lookup Table

| Want to determine... | Start from... |
|---|---|
| Can Gradle/JVM start? | ./gradlew --version |
| Where does Wrapper download distributions? | gradle-wrapper.properties |
| Which JVM runs Gradle? | --version, JAVA_HOME, org.gradle.java.home, IDE settings |
| Which projects belong to the build? | settings.gradle(.kts) |
| Where are plugins resolved from? | pluginManagement.repositories |
| Where are dependencies resolved from? | repositories, configurations, and dependency reports |
| Which tasks are selected? | tasks --all, task paths, --dry-run |
| Why did a task fail? | --stacktrace, --info, compiler/test/process output |
| File access denied? | Exception path, permissions, file locks |
| Daemon having issues? | --status, --stop, daemon log |
| Configuration cache error? | Cache report and test --no-configuration-cache |
| Build cache error? | Task outcome, --no-build-cache, input/output model |

## 24. Investigation Principles

A build failure message is the starting point of diagnosis. Determine how far Gradle progressed, which project/task was being processed, and what the first meaningful exception is. Then inspect the appropriate layer: environment, configuration, dependency resolution, or task execution.

Once properly categorized, the scope of fixes usually narrows considerably. Wrapper/JDK errors require inspecting startup processes; plugin/settings errors require inspecting the build model; dependency errors require inspecting repositories and variants; compile/test/process errors require inspecting inputs, toolchains, and task outputs. A phased approach avoids changing unrelated configurations and preserves reproducibility.
