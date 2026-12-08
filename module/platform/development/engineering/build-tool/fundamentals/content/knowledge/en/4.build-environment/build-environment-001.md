# Where the Build Process Runs and What Environment It Uses

When running a Gradle command, the computer must start one or more processes to read the build configuration, resolve dependencies, and execute tasks. These processes use a specific environment: operating system, JVM, JDK, working directory, environment variables, file permissions, network, and hardware resources.

The build environment can be a developer's machine, a CI server, a virtual machine, or a container. It is important to identify **where the Gradle process actually runs**, **which JVM runs Gradle**, **which JDK is used to compile/run tests**, and **whether tasks spawn their own processes**. These questions help explain why a build succeeds on one machine but fails on another.

## 1. The Build Does Not Run Inside the Java Application

A build is a software development activity that takes place before the application is run or deployed. When you type:

~~~shell
./gradlew clean build
~~~

or on Windows:

~~~powershell
.\gradlew.bat clean build
~~~

this command launches Gradle from the environment of the machine executing the command. Gradle reads the build script, creates the task graph, and then performs work such as compiling source code, running tests, and packaging artifacts.

The resulting Java application is an output of that process. After the build completes, the application can be run in a different JVM, on a different machine, or in a different container.

Two phases can be distinguished:

| Phase | Purpose | Typical Processes |
|---|---|---|
| Build time | Compile, test, package, generate documentation, or generate code | Gradle daemon, compiler process, test worker, external tool process |
| Runtime | Run the packaged application | Application JVM, application server, or container runtime |

For example, Gradle can run on a development machine to produce `app.jar`. Then `app.jar` is copied to a Linux server and run using a JVM on that server. These two environments do not need to be completely identical. They need to be compatible with the artifact's requirements and how the application is deployed.

Therefore, when you see a build error, investigate the environment running Gradle and its child processes first. Do not assume that the error comes from the JVM running the application in production.

## 2. Processes Involved When Running Gradle

A Gradle command usually goes through a chain of processes. Overview diagram:

~~~text
Terminal / IDE / CI job
        |
        v
Gradle Wrapper script
        |
        v
Gradle client process
        |
        v
Gradle daemon (JVM running the build)
        |
        +-------------------------+
        |                         |
        v                         v
Task running in daemon      Separate process
                            - test worker JVM
                            - JavaExec JVM
                            - worker process
                            - OS command
        |                         |
        +------------+------------+
                     |
                     v
             Build outputs
          class / report / JAR / ZIP
~~~

Not every build creates every type of process in the diagram. Task and plugin configurations determine which processes are actually needed.

### Gradle Wrapper and Client Process

The **Gradle Wrapper** is a set of scripts included with the repository, usually consisting of `gradlew`, `gradlew.bat`, and configuration in `gradle/wrapper/`. The Wrapper helps a project select a specific Gradle version without requiring users to install that version system-wide.

When running the Wrapper:

1. The script identifies a Java executable that can be used to launch Gradle.
2. If the requested Gradle distribution is not yet in Gradle User Home, the Wrapper downloads the distribution from the configured URL.
3. The Wrapper launches the Gradle client and passes the command-line arguments to Gradle.
4. Gradle connects to a compatible daemon or starts a new daemon to execute the build.

The Wrapper is not a standalone build server. It is the entry point that helps select and launch the right Gradle distribution.

### Gradle Daemon

The **Gradle daemon** is a background JVM process that executes builds. A daemon can be reused for subsequent runs if the Gradle version, JVM, and compatibility conditions match.

The daemon reduces startup time because Gradle does not have to recreate an entire JVM and reload every component from scratch for each command. It can also keep certain data in memory between builds.

Key points to remember:

- The daemon typically runs under the user account that launched the build.
- The daemon runs on the machine or environment where the Wrapper/Gradle was launched.
- The daemon uses a separate JVM for the Gradle build.
- A daemon is not necessarily shared across all Gradle versions or all JVM configurations.
- The daemon can stop after being idle for the configured timeout, or be stopped explicitly.

Command to check the daemons for the current Gradle version:

~~~shell
./gradlew --status
~~~

Stop the daemons belonging to the current Gradle version:

~~~shell
./gradlew --stop
~~~

On Windows, replace `./gradlew` with `gradlew.bat` or `.\gradlew.bat` depending on the shell.

### What Does `--no-daemon` Mean?

The `--no-daemon` option tells Gradle not to reuse a background daemon in the usual way. However, when the build requires a different set of JVM arguments than the client process, Gradle can still start a **single-use daemon** to execute the build and terminate that process after completion.

Therefore, `--no-daemon` should not be understood as a guarantee that all tasks will run directly inside the initial terminal process. The primary purpose of the option is to avoid reusing a background daemon across invocations.

In CI, you can choose between using the daemon or `--no-daemon` depending on policy and how runners are managed. If a runner is long-lived and runs many compatible builds, the daemon can save time. If each job runs in a disposable environment, the benefit of reusing the daemon may be smaller.

## 3. Distinguishing the JVM Running Gradle from the JDK Used for the Project

This is one of the most important aspects of the build environment.

Gradle needs a JVM to run itself. Meanwhile, a Java project may require a different JDK to compile source code or run tests. These two roles can use the same JDK, but they are not required to be the same.

| Component | What Is It Used For? | Selected By |
|---|---|---|
| JVM running Gradle | Runs the Gradle client/daemon, build logic, and most task actions | Java used to launch Gradle, Gradle JVM configuration |
| Java toolchain | Provides the appropriate JDK/compiler to compile, run tests, or run Java tools | Toolchain declaration in the build script and installed/downloadable toolchains |
| JVM running tests | Runs tests inside test worker processes | Test task and toolchain configuration |
| JVM running the application | Runs the artifact after building | Deployment environment and application startup command |

For example, a project can run Gradle with JDK 21 while using Java toolchain 17 to compile and run tests. The resulting artifact must then adhere to the Java compatibility level configured by the project. The production machine can use a JVM compatible with the artifact's bytecode and libraries.

### Java Used to Launch Gradle

Gradle needs a JVM that meets the requirements of the Gradle version being used. The Java chosen to launch the Wrapper is usually determined from the calling process's environment, such as `JAVA_HOME` or `PATH`; Gradle's JVM configuration can also specify the JVM for the build daemon.

Common configuration sources:

- `JAVA_HOME`: usually points to the JDK installation directory used by the shell or Java launcher tools.
- `PATH`: helps the operating system locate the `java` command when an absolute path is not used.
- `org.gradle.java.home`: can be configured in `gradle.properties` to select the Java home for the Gradle build process.
- `org.gradle.jvmargs`: configures JVM arguments for the Gradle daemon, such as heap size or encoding.

Example snippet in `gradle.properties`:

~~~properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
~~~

This setting adjusts the JVM arguments of the Gradle daemon. It does not automatically set the Java toolchain for every compilation task in the project.

### Java Toolchain

**Java toolchain** allows a project to declare the Java version needed for Java tasks without forcing the JVM running Gradle to have that same version.

Example with Groovy DSL:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

This configuration tells Gradle to select a compatible Java 17 toolchain for tasks integrated with Java toolchains. Gradle looks for matching JDKs already installed on the machine; if the project also configures a toolchain resolver, Gradle can download the toolchain through that mechanism. If no matching toolchain is found and no download mechanism is configured, tasks requiring the toolchain will not be able to run.

A toolchain can be used for:

- Compiling Java with the selected JDK's compiler.
- Running tests in a JVM of the appropriate version.
- Running a Java application or Java tool via a task integrated with toolchains.

Configuring a toolchain does not change the JVM currently running the Gradle daemon. If the Gradle daemon is incompatible with the Java version required to run Gradle itself, declaring a toolchain will not fix that issue.

### Source Compatibility, Target Compatibility, and Toolchain

These three concepts are related but not identical:

- **Toolchain** selects the JDK/Java tools used for a task.
- **Source compatibility** specifies the Java syntax/language level accepted by the compiler.
- **Target compatibility** specifies the target bytecode level generated by the compiler in the corresponding cases.

With modern Java compilers, the `--release` option can be used to simultaneously control the language level, bytecode level, and standard Java APIs allowed. It should be configured appropriately for the project's Gradle and plugin versions.

A newer toolchain does not automatically mean the artifact will require that exact newer JDK version at runtime. That depends on the bytecode level, APIs, and libraries the project actually uses.

## 4. Which Processes Can Tasks Run In?

The Gradle daemon is the primary execution environment for most build configuration and orchestration work. However, some tasks can spawn separate processes or use isolation mechanisms to perform their work.

| Type of Work | Typical Environment | Example |
|---|---|---|
| Normal build logic and task actions | Gradle daemon JVM | Task configuration, small data processing |
| Java compilation | Compiler from the Java toolchain; by default often integrated with the build process, depending on fork settings | `compileJava` |
| Testing | Separate test worker JVM | `test` |
| Running a Java application | Separate JVM | `JavaExec`, `run` task |
| Worker API | Can use the same process, an isolated classloader, or a separate process depending on mode | Parallel processing tasks |
| Operating system command | Child OS process | `Exec`, invoking a shell script or external tool |

### Test Worker

Gradle's `Test` task runs tests in one or more separate test worker JVMs. This isolates tests from the Gradle daemon's JVM and allows configuring the number of parallel test processes.

Example:

~~~groovy
tasks.test {
    maxParallelForks = 2
}
~~~

The configuration above allows up to two test processes to run in parallel for the corresponding task, subject to the number of workers and resources Gradle can allocate. This is the number of test processes, not the number of Gradle daemons.

Because tests run in a separate JVM, errors that only appear when running tests may relate to the test worker's JVM, system properties, environment variables, or test classpath. Not every test issue is a Gradle JVM error.

### JavaExec and Operating System Processes

The `JavaExec` task runs a Java main class in a separate JVM. Example:

~~~groovy
tasks.register('runSample', JavaExec) {
    classpath = sourceSets.main.runtimeClasspath
    mainClass = 'com.example.SampleApplication'
}
~~~

When this task runs, Gradle orchestrates launching a Java process with the configured classpath and arguments. The sample application's JVM is a child process, separate from the Gradle daemon.

The `Exec` task can launch an arbitrary operating system program, such as a script, native compiler, or packaging tool. Successful execution depends on the executable being available, permissions, environment variables, and operating system rules.

### Worker API

The Gradle Worker API allows plugins to execute work in different isolation modes:

- **No isolation**: work runs inside Gradle's current JVM environment.
- **Classloader isolation**: work is isolated using its own classloader.
- **Process isolation**: work runs in a separate worker process.

The isolation level affects the classpath, memory, process lifecycle, and how state is shared. Do not assume that every worker is a new JVM; check the isolation mode that the plugin uses.

## 5. What Makes Up the Build Environment?

The build environment is not just the Java version. It is the set of conditions that Gradle and tasks observe during execution.

### Operating System and Machine Architecture

Gradle runs on the operating system where the process is launched: Windows, Linux, or macOS. Tasks are also affected by CPU architecture, filesystem, and available tools.

Common differences that cause errors:

- Windows paths typically use `\`, whereas Linux/macOS typically use `/`.
- Filesystems may differ in case sensitivity. Filenames differing only in letter case can work on one machine but conflict on another.
- Script execute permissions and file read/write permissions differ across operating systems.
- Shell scripts like `.sh` do not run natively in PowerShell without a compatible environment.
- Native libraries or executables built for one OS/architecture may not run in another environment.
- Locale, timezone, charset, and line endings can change the output of certain tasks.

For stable builds, use Gradle's APIs and tasks instead of unnecessarily relying on an OS-specific command. If an external tool must be invoked, clearly determine where that tool is installed and which version it is.

### Working Directory and Filesystem

A build uses several storage areas with distinct roles:

| Location | Role |
|---|---|
| Project directory | Contains source code, build scripts, and resources managed by the project |
| `build/` | Contains generated project outputs, typically classes, reports, and archives |
| Project `.gradle/` | Contains Gradle data tied to the project, such as state and internal caches |
| Gradle User Home | Contains Gradle distributions, dependency caches, daemon data, logs, init scripts, and user configuration |

The default Gradle User Home is usually the `.gradle` directory inside the user's home directory. Its location can be changed using the `GRADLE_USER_HOME` environment variable.

On Windows, the home directory is usually under the user's profile folder; on Linux/macOS it is usually the home directory. Do not confuse Gradle User Home with the project's `build/` directory:

- Deleting `build/` usually deletes project outputs.
- Deleting caches in Gradle User Home may force Gradle to re-download distributions or dependencies.
- Modifying Project `.gradle/` can discard project-specific state/cache and cause some steps to be recomputed.

Relative paths in build scripts are usually resolved against the project or the file object used by the task. If a task depends on the shell's current working directory, explicitly establish the directory where the command is run. You can explicitly select the project directory with the `-p`/`--project-dir` option.

### Environment Variables and Gradle Properties

Environment variables are passed by the launching process to Gradle and child processes according to operating system rules. Build scripts can read environment variables to obtain configuration such as endpoints, execution modes, or credentials.

Common variables:

| Variable | Common Role |
|---|---|
| `JAVA_HOME` | Specifies the Java installation for Java launcher tools |
| `PATH` | List of directories for the OS to search for executables |
| `GRADLE_USER_HOME` | Selects Gradle User Home |
| `CI` | Set by some CI providers to identify a CI environment |
| `ORG_GRADLE_PROJECT_name` | Way to pass a project property named `name` via an environment variable |

Gradle also has its own ways to pass configuration:

- `-Pname=value` passes a project property.
- `-Dname=value` passes a system property to the JVM/Gradle according to the corresponding rules.
- `gradle.properties` stores Gradle configuration or project properties.
- `ORG_GRADLE_PROJECT_name=value` can be used to supply a project property via the environment.

Example:

~~~shell
./gradlew -PdeploymentEnv=staging build
~~~

The build script can read the `deploymentEnv` project property to select the appropriate configuration. For sensitive information, use the CI secret store or an appropriate credential management mechanism, avoiding writing passwords/tokens into source code or logs.

Distinguish between **environment variables**, **system properties**, and **project properties**. They have different sources and scopes; having the same name does not make them the same type of data.

### Network and Dependency Repositories

When a build needs a dependency not yet in the cache, Gradle must access repositories to fetch metadata and artifacts. Therefore, the build environment may need:

- Network connectivity to Maven repositories or plugin repositories.
- An appropriate proxy if the internal network requires a proxy.
- Valid credentials for private repositories.
- Proper TLS certificates and trust configuration.
- Access to services called by custom tasks.

Offline mode:

~~~shell
./gradlew --offline build
~~~

instructs Gradle to use only dependencies already present in the cache. If a required dependency or metadata is not cached, the build may fail. Offline mode does not download new dependencies and does not guarantee every custom task will succeed, because tasks may require separate network access.

## 6. Does the Build Run on a Developer Machine, IDE, CI, or Container?

The same repository can be built in multiple environments. How Gradle executes still relies on processes and JVMs, but the host owning the processes and filesystem differs.

### Developer Machine

When running the Wrapper from a terminal, the build usually takes place on a personal machine:

~~~text
Laptop
  ├── Terminal
  ├── JDK
  ├── Gradle Wrapper
  ├── Gradle daemon
  ├── Project files
  └── build/
~~~

The build uses that user's resources, file permissions, environment variables, proxy settings, and dependency cache. Because each developer may have different JDKs, IDEs, shells, and tools installed, a build that works on one machine may not work on another.

Using the Gradle Wrapper, Java toolchains, and explicit dependency configuration helps reduce differences across machines.

### IDE

IntelliJ IDEA, Eclipse, or VS Code can invoke Gradle to sync the project, run tasks, or execute tests. When using the Gradle Wrapper, the IDE can use the repository's Wrapper distribution.

Example:

~~~text
IDE
  |
  +--> Gradle Wrapper
          |
          +--> Gradle daemon
                  |
                  +--> compile/test/package
~~~

The IDE is where the user initiates the action; it is not necessarily the process executing the entire build. The Gradle daemon can still be a separate JVM process. The IDE may also use a separate JDK to run the IDE itself; that JDK does not automatically equal the Gradle daemon's JDK or the Java toolchain.

When the IDE reports errors different from the terminal, check which Gradle distribution, which Gradle JVM, and which project JDK the IDE is using, and whether it is using the Wrapper or a globally installed Gradle.

### CI Runner

In CI, builds run on a machine or runner environment provided by the CI platform. General example:

~~~text
Git push / Pull request
        |
        v
CI workflow
        |
        v
Provisioned runner
        |
        +--> Checkout source
        +--> Select JDK
        +--> Run Gradle Wrapper
        +--> Test and package
        +--> Save artifacts / reports
~~~

A runner can be an ephemeral virtual machine, a container, or a self-hosted runner. When the job ends, an ephemeral environment may be destroyed. At that point, the daemon, temporary files, and local cache are gone unless the pipeline actively saves or restores them.

A CI pipeline usually needs to specify clearly:

1. The JDK version used to run Gradle.
2. The Gradle version via the Wrapper.
3. The toolchain required for compile/test.
4. Dependency repositories and credentials.
5. Environment variables, system properties, and project properties.
6. Worker count, heap, and runner CPU/RAM limits.
7. Which outputs need to be saved as artifacts or reports.

Self-hosted runners can retain caches and tools across jobs, but they also risk accumulating stale state or differing configurations between runs. Ephemeral runners are cleaner but usually need a caching strategy to reduce dependency download times.

### Container

If a Gradle command is run inside a container, Gradle processes and child processes run inside that container environment. The container provides the filesystem, process namespace, environment variables, user, and resource limits according to the container configuration.

~~~text
Host machine
  |
  +--> Container runtime
          |
          +--> Container
                  ├── JDK
                  ├── Gradle Wrapper
                  ├── Gradle daemon
                  ├── Source mount / checkout
                  └── build/
~~~

In this model, the build does not automatically use the JDK installed on the host. It uses the JDK visible inside the container. If the source is mounted from the host, outputs may appear on the host filesystem through the mount; otherwise, outputs may exist only inside the container filesystem until copied out or packaged.

Containers help standardize parts of the environment such as OS image, JDK, and tools. However, containers still need clear configuration: image tag or digest, user, mounts, network, proxy, credentials, and resource limits. Using a mutable tag over time can cause the same pipeline to pull different images on different runs.

## 7. Remote Cache Does Not Mean Remote Build Execution

A build can interact with remote services while tasks still run on the local machine. Distinguish between:

- **Dependency repository**: provides dependencies and plugins.
- **Remote build cache**: stores or serves cached task outputs.
- **Remote build execution**: offloads task execution to another machine environment through supporting infrastructure.

For example, when a task can retrieve valid outputs from a remote build cache, Gradle downloads those outputs instead of re-executing the action on the current machine. This does not mean the task just ran on the cache server.

Gradle supports the build cache mechanism; remote execution/distributed execution systems may require additional platforms or plugins. Do not assume that simply configuring a remote cache means the entire build runs on a server.

This distinction is useful when investigating performance:

- Build is fast because dependencies are cached: reduces dependency download time.
- Task shows `FROM-CACHE`: outputs were retrieved from the build cache.
- Task runs in a worker process: can still be a process on the same machine.
- Task is remotely executed: requires infrastructure actually orchestrating execution on another machine.

## 8. Environment Resources and Limits

Builds consume CPU, RAM, disk space, file descriptors/handles, and network connections. When builds run in containers or CI runners, these resources may be capped by the platform.

Commonly relevant settings:

| Setting | Impact |
|---|---|
| `org.gradle.jvmargs` | Memory and JVM arguments of the Gradle daemon |
| `org.gradle.workers.max` | Limits the number of worker leases Gradle uses concurrently |
| `org.gradle.parallel` | Allows Gradle to execute eligible work/projects in parallel |
| `maxParallelForks` | Maximum number of test processes for a Test task |
| Container CPU/memory limits | Limits the resources that processes inside the container can use |

Increasing the number of workers does not always make a build faster. If a runner lacks RAM, multiple compiler/test processes can contend for memory and cause the build to slow down or be killed by the OS/container. If the disk is slow or out of space, tasks that produce large outputs can also fail.

When encountering errors like `OutOfMemoryError`, killed processes, timeouts, or inability to create files, compare the environment's actual limits against the heap, worker count, and running test processes. Do not simply increase `-Xmx` without checking the total RAM used by all processes.

## 9. Why Does a Build Work on One Machine but Fail on Another?

A build depends on many conditions outside source code. Common causes include:

| Difference | Possible Symptom | Where to Check |
|---|---|---|
| Gradle version | Incompatible plugin or DSL | Check Wrapper and `./gradlew --version` |
| JVM running Gradle | Gradle fails to start or JVM compatibility error | Check `JAVA_HOME`, `org.gradle.java.home`, daemon JVM |
| Java toolchain | Required compiler/JDK not found | Check declared toolchain and installed JDKs |
| Operating system | Script, path, or native executable fails to run | Check command, file permissions, and paths |
| Environment variables | Build selects wrong endpoint or missing config | Check environment variables in the exact terminal/runner |
| Credentials/proxy | Unable to download plugins or private dependencies | Check secrets, proxy, TLS, and repositories |
| Cache | One machine has old dependencies/outputs, the other does not | Try a clean build or controlled offline/online run |
| RAM/CPU/disk | Build times out, gets killed, or runs out of memory | Check runner/container limits and worker count |
| Locale/timezone/charset | Tests or outputs differ | Standardize encoding, locale, and timezone if tasks depend on them |

A reliable build needs to reduce reliance on implicit machine state. Useful practices include:

- Commit the Gradle Wrapper and use the Wrapper locally and in CI.
- Declare Java toolchains for tasks that need a specific JDK.
- Manage dependency versions explicitly; consider dependency locking and dependency verification.
- Declare repositories explicitly; do not rely on dependencies only available on a personal machine.
- Pass environment configuration through controlled mechanisms; do not store secrets in source code.
- Standardize OS images/containers when a fixed OS environment is needed.
- Do not rely on temporary files or undeclared outputs from a previous build.
- Save CI reports and artifacts so results can be inspected after the runner exits.

## 10. How to Determine Which Environment a Build Is Using

When investigating a build, inspect in order: Gradle version, JVM running Gradle, toolchain, daemon, and the failing task's environment.

### Checking Gradle and JVM

~~~shell
./gradlew --version
~~~

This command displays the Gradle version, the JVM Gradle uses, and operating system information. This is the first step to know which Gradle/JVM the build is running with.

Check the Java found by the shell:

On macOS/Linux:

~~~shell
echo "$JAVA_HOME"
which java
java -version
~~~

On PowerShell:

~~~powershell
$env:JAVA_HOME
Get-Command java
java -version
~~~

The output of `java -version` shows the Java found via the current shell. If Gradle has `org.gradle.java.home` or the IDE selects a separate Gradle JVM, the actual JVM running the build may differ; compare with `./gradlew --version`.

### Checking the Daemon

~~~shell
./gradlew --status
~~~

This command displays the status of daemons belonging to the current Gradle version. If you just changed JDKs or JVM settings and suspect an old daemon is still being reused, you can stop the daemons and run again:

~~~shell
./gradlew --stop
./gradlew --version
~~~

### Checking Java Toolchains

For a project with the Java plugin applied, you can view the toolchains Gradle detects:

~~~shell
./gradlew -q javaToolchains
~~~

This command helps identify which JDKs are available for Gradle to select. If a compile/test task still selects the wrong desired toolchain, run the relevant task with info logging:

~~~shell
./gradlew :app:compileJava --info
~~~

Replace `:app` with the actual project path. `--info` logs typically provide additional details about toolchain selection and execution. Avoid sharing logs that contain internal URLs, usernames, or sensitive information.

### Checking Tasks and Execution Environment

~~~shell
./gradlew :app:test --info
~~~

Logs can be used to see which tasks ran, which tasks were retrieved from cache or skipped, and some process details. If errors occur only in tests, check the Test task configuration, toolchain, JVM arguments, system properties, environment variables, and test worker.

`--debug` produces more detailed logs, but debug logs can contain sensitive data written by plugins or build scripts. Only use it when truly necessary and review logs before sharing.

### Checking Dependencies and Offline Mode

If an error occurs while downloading plugins or libraries, check repositories, network, proxy, and credentials. You can try:

~~~shell
./gradlew --offline build
~~~

If the offline build succeeds, the required dependencies are already in the cache for that run; this result does not prove the repository or current network connection works. If the offline build fails due to missing dependencies, check repository accessibility in online mode.

## 11. An Example Comparison Between Local and CI

Suppose the same commit is built on a laptop and on CI:

| Component | Laptop | CI Runner |
|---|---|---|
| Source code | Local working tree | Checked-out commit |
| Gradle | Repository Wrapper | Repository Wrapper |
| JVM running Gradle | JDK selected on laptop | JDK installed/selected by workflow |
| Java toolchain | JDK detected or downloaded by Gradle | JDK installed on runner or provided by toolchain resolver |
| Gradle User Home | User's cache | Runner's own cache or restored cache |
| Credentials | Local credentials | CI secrets/service account |
| Filesystem | Local disk | Runner/container filesystem |
| Output | Project `build/` | Project `build/`, then uploaded as artifacts if needed |

If the laptop build succeeds but CI fails, compare the columns in order: commit/source, Wrapper, JVM, toolchain, repository/credentials, OS, and resources. This comparison narrows down the root cause faster than randomly changing multiple configurations.

If you need to reproduce CI locally, you can use the same JDK, the same Wrapper, and the same container image as the pipeline. Even so, remember that credentials, network policies, CPU/RAM, and filesystems may still differ.

## 12. Common Misconceptions

| Easy to Misunderstand | Correct Understanding |
|---|---|
| Gradle runs inside the application's JVM | Gradle runs in the build process JVM; the produced application can run in a different JVM |
| The IDE's JDK is always Gradle's JDK | The IDE can have its own JDK, while Gradle JVM is selected according to Gradle/Wrapper settings |
| Java toolchain changes the JVM running Gradle | Toolchain selects the JDK for integrated tasks; the JVM running Gradle remains a separate setting |
| `--no-daemon` always runs the build in the terminal process | Gradle may use a single-use daemon to satisfy JVM arguments |
| Every task runs inside the Gradle daemon | Test, JavaExec, Exec, and worker processes can run in separate processes |
| A container uses the host's JDK | Processes inside a container see the JDK inside the container, unless provided via mount/configuration |
| Remote build cache means the build runs on the server | The cache may only supply outputs; tasks may not be re-executed |
| A successful local build proves CI will succeed | CI has its own OS, JDK, credentials, filesystem, network, and resources |
| Deleting `build/` deletes all Gradle caches | `build/`, project `.gradle/`, and Gradle User Home are different areas |

When a task fails, identify the process executing that task first. Then identify the JVM/JDK that process uses, the operating system and filesystem it sees, the environment variables and credentials provided to it, and only then examine the task configuration or source code. Tracing the execution environment this way helps pinpoint concrete causes and makes builds more consistent across developer machines, IDEs, CI, and containers.
