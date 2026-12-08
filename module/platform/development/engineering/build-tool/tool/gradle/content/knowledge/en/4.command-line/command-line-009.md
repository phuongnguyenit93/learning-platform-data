# Controlling Working Directory, Gradle User Home, and Process Configuration in Gradle

## 1. Why Are These Three Configuration Groups Easily Confused?

A Gradle invocation is simultaneously influenced by **where the command is invoked**, **where Gradle stores user-level configuration/caches**, and **the Java process environment executing the build**. These three groups are independent of one another:

- **Execution directory / build start directory**: which project Gradle reads and which project serves as the context for selecting tasks; primarily governed by the current directory and `-p`/`--project-dir`.
- **Gradle User Home**: where Wrapper distributions, dependency caches, daemon logs, user configuration, and init scripts live; selectable via `GRADLE_USER_HOME` or `-g`/`--gradle-user-home`.
- **Process configuration**: which Java runs the Gradle Client JVM and Gradle Daemon JVM, how much heap is allocated, whether daemons are reused, and max parallel workers; governed by `JAVA_HOME`, `org.gradle.jvmargs`, `org.gradle.java.home`, `--daemon`, `--no-daemon`, `--max-workers`, and other properties.

Changing one group **does not automatically change the others**. For example, `-g /tmp/gradle-cache` does not make Gradle read a project at `/tmp/gradle-cache`; `-p ./service` does not move the user cache into `./service`; `--no-daemon` does not mean Gradle runs without a JVM.

Use the project's own Gradle Wrapper: `./gradlew` on Linux/macOS, `.\gradlew.bat` on Windows. If a project lacks a Wrapper, generate it first with the proper Gradle workflow; do not substitute a globally installed `gradle` by default when the project pins a version.

## 2. Distinguishing Important Directories

Suppose a repository has the following layout:

~~~text
/work/store/
├── gradlew
├── gradlew.bat
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── app/
│   └── build.gradle.kts
└── .gradle/                  # build-specific cache directory, typically ignored in Git
~~~

In `settings.gradle.kts`, suppose `include("app")` is declared. The following paths serve different roles:

| Concept | Example | What Is It Used For? |
| --- | --- | --- |
| Shell working directory | `/work/store` after `cd /work/store` | Determines where the OS runs the command and how relative paths passed in the shell are resolved |
| Gradle start directory | Defaults to shell working directory; settable via `-p` | Gradle determines the initial project context for running the command |
| Root project directory | `/work/store` | Root project of a multi-project build; holds settings and usually build-level `gradle.properties` |
| Subproject directory | `/work/store/app` | Directory and build script belonging to subproject `:app` |
| Project-local cache | `/work/store/.gradle/` | Build-scoped state and cache; adjustable via `--project-cache-dir` |
| Gradle User Home | e.g., `/home/linh/.gradle` | Cache of Gradle distributions, dependencies, user settings, init scripts, and daemons |
| Gradle installation home | Gradle install/distribution directory | Contains the running Gradle binaries; **distinct** from Gradle User Home |
| `build/` | `/work/store/app/build/` | Build outputs of a project; not the user cache |

Do not conflate `GRADLE_HOME` (the Gradle installation directory, if set) with `GRADLE_USER_HOME` (user data directory). Also do not confuse `.gradle` **inside the repository** with `~/.gradle` **in the user's home directory**.

## 3. Controlling the Start Directory with `cd` and `-p`

By default, Gradle uses the current directory as the **start directory**. The path to the Wrapper script only specifies *which script* to run, not that Gradle should automatically treat the script's directory as the start directory.

### Running from the Root Directory

~~~bash
cd /work/store
./gradlew help
./gradlew :app:tasks
~~~

In this example, `help` runs in the root context. The absolute task path `:app:tasks` explicitly targets subproject `app`; in multi-module builds, task names with `:` avoid dependence on invocation location.

### Running from a Subdirectory

~~~bash
cd /work/store/app
../gradlew help
../gradlew :app:tasks
~~~

`../gradlew` is used because the Wrapper actually resides in the parent directory. Gradle can discover the root build via settings, yet the start directory is now `app`. An unqualified task name can be resolved relative to the current project context. In CI guides or shared scripts, prefer explicit task paths such as `:app:test` or run from root to avoid varying interpretations.

### Running from Another Directory Using `-p`

~~~bash
cd /work
./store/gradlew --project-dir=./store help
./store/gradlew -p ./store :app:tasks
~~~

`-p` is the short form of `--project-dir`; it sets **Gradle's start directory**, which defaults to the current directory. The `./store` path in the example is relative to where the shell is currently located. In automation/CI scripts, use absolute paths or ensure explicit `cd` steps to avoid context sensitivity.

In a multi-project build:

~~~bash
cd /work/store
./gradlew -p ./app help
./gradlew :app:help
~~~

These two commands illustrate specifying start directory vs. task path. They may not behave identically for all task types or project logic; an unqualified task selector without `:` may still select child tasks depending on project context. To target one exact task, prefer the full project path.

**Do not confuse `-p` with `-P`:** `-p ./app` selects the start directory; `-Penv=dev` passes the project property `env` with value `dev`. Casing matters.

### Path-Handling Rules in Build Scripts

Gradle APIs like `layout.projectDirectory.file("config/app.yaml")` resolve from the **project directory**, making them suitable for reading module resources. Avoid assuming `System.getProperty("user.dir")` is always the module directory, especially when a daemon is reused. Avoid relying on the shell working directory to find input files inside tasks; declare paths through `layout`, `projectDir`, and Gradle task inputs/outputs.

## 4. Gradle User Home: Contents and Purpose

By default, Gradle User Home is at `~/.gradle` on Linux/macOS or `%USERPROFILE%\.gradle` on Windows (unless configured otherwise). This is shared space across builds for a given user environment.

~~~text
GRADLE_USER_HOME/
├── gradle.properties               # user-level Gradle settings
├── init.d/                         # init scripts applied to builds using this home
├── caches/                         # dependency resolution, script, and Gradle caches
├── wrapper/
│   └── dists/                      # Gradle distributions downloaded/unpacked by Wrapper
├── daemon/
│   └── <gradle-version>/           # daemon registry and logs by Gradle version
└── jdks/                           # JDKs managed by Gradle when relevant features are used
~~~

Actual structure varies with Gradle version and active features. The presence of a directory does not imply the project uses every feature associated with it.

A **fresh** `GRADLE_USER_HOME` typically makes the first run slower because it must re-download the Gradle distribution, plugins/dependencies, and recompile uncached parts. Separating user homes isolates caches or settings for experiments/CI, though it can also change build behavior if the old home held repository credentials, init scripts, or required user properties.

## 5. Selecting Gradle User Home via `-g` or Environment Variable

Two common approaches:

1. `-g DIR` or `--gradle-user-home=DIR`: selects Gradle User Home **for that command invocation**.
2. Environment variable `GRADLE_USER_HOME`: selects the home for invocations inheriting that environment variable, unless overridden by a direct option.

### Linux/macOS — Setting for One Command

~~~bash
cd /work/store

# Affects only this invocation; use an absolute path in CI
GRADLE_USER_HOME=/tmp/gradle-lab ./gradlew help

# Equivalent intent for a single command
./gradlew --gradle-user-home=/tmp/gradle-lab help

# Choose a different home while fixing the start directory
./gradlew -p /work/store -g /tmp/gradle-lab :app:tasks
~~~

In the third command, `-p` controls the start directory and `-g` controls the user home. Neither option alters the parent shell's working directory.

### Linux/macOS — Setting for a Shell Session

~~~bash
export GRADLE_USER_HOME="$HOME/.gradle-experiments"
./gradlew help
./gradlew --status

# When you no longer want the variable to affect subsequent commands:
unset GRADLE_USER_HOME
~~~

### Windows PowerShell — Setting and Restoring

~~~powershell
Set-Location C:\work\store

# Single command with explicit directory
.\gradlew.bat -g C:\gradle-lab help

# Set environment variable for the current PowerShell session
$previousGradleHome = $env:GRADLE_USER_HOME
$env:GRADLE_USER_HOME = 'C:\gradle-lab'
.\gradlew.bat help

# Restore previous value (remove variable if it was unset before)
if ($null -eq $previousGradleHome) {
    Remove-Item Env:GRADLE_USER_HOME -ErrorAction SilentlyContinue
} else {
    $env:GRADLE_USER_HOME = $previousGradleHome
}
~~~

If paths contain spaces, quote them according to your shell's rules. In CI, configure the environment variable per job/container, key caches appropriately on Gradle/JDK/OS, and never commit user-home directories containing sensitive data to Git. Do not casually place Gradle User Home inside a committed workspace.

**Additional option:** `--project-cache-dir DIR` configures the **build-specific** cache, defaulting to `.gradle` under the root project. It does not replace `-g`, does not change `GRADLE_USER_HOME`, and does not control where Wrapper distributions are stored.

## 6. `gradle.properties`: Same Filename, Different Scopes

Gradle can look for `gradle.properties` in several locations:

| Location | Scope and Usage |
| --- | --- |
| `<GRADLE_USER_HOME>/gradle.properties` | User/CI-specific settings; avoid committing credentials or personal machine paths |
| `<ROOT_PROJECT>/gradle.properties` | Shared project settings; safe to commit non-secret properties |
| `<GRADLE_HOME>/gradle.properties` | Settings per Gradle installation, rarely used in Wrapper-based projects |

If the same **Gradle property** exists in all three files, Gradle gives user configuration higher precedence than root project configuration, followed by Gradle installation configuration. Direct command-line options and relevant system properties can take even higher precedence; do not infer from the precedence of these three files that all flags, environment variables, project properties, and JVM arguments share one single rule.

Example `gradle.properties` at the **root project**:

~~~properties
# Illustrative values; tune to machine/runner capacity
org.gradle.jvmargs=-Xmx2g -XX:MaxMetaspaceSize=512m -Dfile.encoding=UTF-8
org.gradle.daemon=true
org.gradle.parallel=false
org.gradle.workers.max=2
org.gradle.caching=true
~~~

Explanation:

- `org.gradle.jvmargs`: JVM arguments for the **Gradle/Daemon build process**, not the default heap setting for every Java application or test JVM.
- `org.gradle.daemon`: controls default daemon usage for the build; `--daemon`/`--no-daemon` applies per invocation.
- `org.gradle.parallel`: enables parallel execution of eligible projects in multi-project builds; effectiveness depends on task structure, resources, and Gradle version.
- `org.gradle.workers.max`: caps the number of workers Gradle uses for parallel work; not equivalent to physical core count or heap settings.
- `org.gradle.caching`: enables the build cache for eligible tasks; **distinct** from Gradle's dependency cache in user home.

`gradle/wrapper/gradle-wrapper.properties` is different: it selects the **Gradle distribution** for the Wrapper. Put `org.gradle.jvmargs` in `gradle.properties`, not confused with the Wrapper URL file.

## 7. Gradle Client and Gradle Daemon Are Different Processes

Running `./gradlew help` typically follows this flow:

~~~text
Terminal / Shell
    │
    ├─ executes gradlew or gradlew.bat
    │       │
    │       └─ Java starts Gradle Client / Wrapper
    │                 │
    │                 ├─ reads version, Java choice, and build config
    │                 └─ connects to compatible daemon
    │                        or starts a new daemon
    │                                  │
    │                                  ▼
    │                         Gradle Daemon JVM
    │                         configures project, runs tasks
    │                                  │
    │                       may spawn child processes:
    │                         test JVM, compiler, workers
    └─ receives logs / exit status
~~~

The **Gradle Client JVM** handles initialization, connecting, and communicating with the daemon; it is normally launched with the Java specified by `JAVA_HOME` or `PATH`/IDE. `JAVA_OPTS` and `GRADLE_OPTS` usually affect the Gradle Client JVM; do not simply raise `JAVA_OPTS=-Xmx...` expecting the Daemon heap to change accordingly.

The **Gradle Daemon JVM** performs configuration and builds; by default Gradle prefers reusing a daemon matching the Gradle version, Java version, and JVM arguments. Changing `org.gradle.jvmargs` or the selected Java may cause Gradle to launch a different daemon. This explains why multiple Gradle daemons can exist on one machine.

Java processes spawned by tasks (such as the `Test` JVM or a forked compiler) have their own memory settings. Increasing `org.gradle.jvmargs` **does not automatically raise the heap for all test processes**. If the `test` task runs out of memory, check the `Test` task configuration, such as `maxHeapSize`, rather than only adjusting the Gradle daemon heap.

## 8. Process Flags You Should Know

| Command / Setting | Effect | When to Use |
| --- | --- | --- |
| `./gradlew --status` | Shows daemons for the invoked Gradle version | Diagnosing multiple daemons, IDLE/BUSY states |
| `./gradlew --stop` | Requests stopping daemons of the **same Gradle version** | After config/JDK changes or when a daemon misbehaves |
| `./gradlew help --daemon` | Allows daemon usage for this run | Using the daemon as in modern Gradle defaults |
| `./gradlew help --no-daemon` | Does not keep a long-lived daemon for this run | Testing to isolate daemon issues or in specialized environments |
| `./gradlew help --max-workers=2` | Caps maximum workers | Small CI runners, low CPU/RAM machines, performance tuning |
| `./gradlew help --parallel` | Enables parallel project execution | Suitable multi-project builds with adequate resources |
| `./gradlew help --no-parallel` | Disables parallel project execution | Reproducing resource-contention errors |
| `./gradlew help --console=plain` | Prints CI-friendly readable logs | Log files, terminals without rich console support |
| `./gradlew help --info` | Increases diagnostic output | When troubleshooting JVM/daemon choice, resolution, or tasks |

The `help` commands in the table are low-plugin-dependency examples; `help` is built into Gradle. **`--no-daemon` does not guarantee only a single JVM runs:** if the build's JVM requirements differ from the Client JVM, Gradle can launch a **single-use daemon** and stop it when the build finishes to honor the JVM configuration.

`--stop` and `--status` do not manage daemons across all Gradle versions; if two builds use different Gradle versions, each has its own daemon pool. Daemon logs usually reside at `<GRADLE_USER_HOME>/daemon/<gradle-version>/daemon-<pid>.out.log`. Inspect them to distinguish connection errors, startup issues, out-of-memory failures, unexpected exits, and JVM warnings.

Additionally, `--foreground` launches the Gradle Daemon in the foreground, useful when you need to observe the process directly; it is not an everyday build flag. Tuning log verbosity and worker counts should be based on symptoms and measurements rather than maxing parallelism blindly under limited RAM.

## 9. Choosing the JVM: `JAVA_HOME`, `org.gradle.java.home`, and Daemon JVM Criteria

There are **three separate questions**:

1. **Which Java launches the Wrapper / Gradle Client?** Usually taken from `JAVA_HOME` or `java` on `PATH` (or the IDE's JDK setting).
2. **Which Java runs the Gradle Daemon?** If the project does not specify otherwise, it typically comes from the Client environment. You can set `org.gradle.java.home=/path/to/jdk` in `gradle.properties` or pass `-Dorg.gradle.java.home=/path/to/jdk` when testing. That JDK must be compatible with the Gradle version in use.
3. **Which Java compiles/runs the application and tests?** This can be determined by Java Toolchains and `JavaCompile`/`Test` configuration in the project; it does not default to the daemon's Java.

Example commands to check the terminal's JVM environment:

~~~bash
java -version
./gradlew --version
./gradlew --status
~~~

`java -version` reflects the Java command resolved by the shell. `./gradlew --version` reports the Gradle version and JVM seen by Gradle; consult Daemon configuration and logs if you need to verify the exact JVM used by the build process. In an IDE, the JDK chosen by the IDE can differ from the terminal's `JAVA_HOME`.

**Note on modern Gradle:** if a build has `gradle/gradle-daemon-jvm.properties` (Daemon JVM criteria managed by the `updateDaemonJvm` task), these JVM criteria take precedence over `JAVA_HOME` and `org.gradle.java.home` when selecting Java for the Daemon. Therefore, if you change Java yet the Daemon still uses another version, check that file before concluding your environment variable was ignored.

Example of overriding JVM arguments temporarily for one run:

~~~bash
./gradlew help -Dorg.gradle.jvmargs="-Xmx2g -XX:MaxMetaspaceSize=512m"
~~~

Quotes keep the space-separated JVM args as a single shell argument. This configures **Gradle's heap**, not JDK selection; put it in the project's `gradle.properties` when long-term consistency across team members and CI is needed.

## 10. Practice: Seeing Both Directories Used by Gradle

In a demo project **that already has a Wrapper**, add to the root `build.gradle.kts`:

~~~kotlin
// build.gradle.kts (root project)
val demoProjectDirectory = layout.projectDirectory.asFile.absolutePath
val demoRootDirectory = rootProject.layout.projectDirectory.asFile.absolutePath
val demoUserHome = gradle.gradleUserHomeDir.absolutePath

tasks.register("whereGradleRuns") {
    doLast {
        println("projectDir = " + demoProjectDirectory)
        println("rootDir = " + demoRootDirectory)
        println("gradleUserHome = " + demoUserHome)
    }
}
~~~

The variables are captured during the configuration phase, and the task simply prints three path strings; this Kotlin DSL snippet is independent of the Java plugin. `rootDir` and `projectDir` match when the task is defined on the root project; if placed in a subproject, `projectDir` will be the subproject directory. Output depends on the machine, so do not treat a particular concrete path as fixed stdout.

Run at the root project on Linux/macOS:

~~~bash
./gradlew whereGradleRuns
./gradlew -g /tmp/gradle-demo-home whereGradleRuns
~~~

Expected results to verify:

~~~text
projectDir = <root project path>
rootDir = <root project path>
gradleUserHome = <Gradle User Home directory for that invocation>
~~~

Lines containing `<...>` are **format placeholders, not verbatim stdout**. The second command must print `gradleUserHome` as `/tmp/gradle-demo-home` (possibly normalized); the project/root paths remain unchanged. If you point `-p` to a subproject and run a matching task declared in that subproject, `projectDir` changes to the selected project while Gradle User Home does not change as a result.

To verify cache effects, inspect `wrapper/dists`, `caches`, and `daemon` inside the user home **after** running; no manual cache modification or deletion is needed for the experiment. Remove the demo task if you added it purely for learning, and never print sensitive local environment details or credentials into public pipeline stdout.

## 11. Pattern for CI and Automation Scripts

Example setup for a Linux runner with the repository at `/work/store`:

~~~bash
# Paths in this example illustrate a real machine/runner setup
cd /work/store

# Isolate Gradle User Home for the job or restore from a trusted CI cache
export GRADLE_USER_HOME=/work/gradle-user-home

# Set start directory explicitly, limit workers, and use parseable logs
./gradlew -p /work/store --no-daemon --max-workers=2 --console=plain :app:build
~~~

**Preconditions:** the project has an `app` module and an `:app:build` task (for example via the Java plugin); the runner has a compatible Java installed; the Wrapper has execute permission and access to the required distribution/dependencies. This is a CLI configuration example and is not guaranteed to run on repositories lacking that module or task.

Key decisions for stable builds:

- **Pin the start directory** via `cd` and/or `-p`; do not rely on varying runner defaults.
- **Use the Wrapper** to enforce the repository-controlled Gradle version.
- **Set `GRADLE_USER_HOME` explicitly** when caching or isolating per job; note that a cached home may hold sensitive data and init scripts that alter build behavior.
- **Control Java versions**: configure the runner JDK, Daemon JVM criteria, and project Java toolchains for their respective targets. Do not rely solely on `java -version` to infer the JDK used by every task.
- **Right-size process limits**: Gradle Daemon heap, worker count, parallel execution, and test JVM heap are separate settings. Size them to available RAM/CPU rather than raising them indiscriminately.
- **Preserve diagnostic logs**: on failure, capture Gradle/JDK versions, command line, start directory, chosen Gradle User Home, and relevant daemon logs. Avoid leaking secrets or sensitive internal paths into public logs.

`--offline` works reliably only when the distribution and required dependencies are already present; switching to an empty Gradle User Home can cause the Wrapper to fail downloading Gradle or Gradle to fail resolving dependencies. Do not use `--offline` as an automatic fix for network errors.

## 12. Common Misconceptions and Errors

| Symptom | What to Check | Resolution |
| --- | --- | --- |
| `./gradlew: No such file or directory` | Where is the shell, and where is the Wrapper script? | `cd` to root or invoke the exact script path, e.g., `../gradlew`; `-p` does not locate the script |
| Task runs in the wrong module | Start directory, root project, and task path | Specify `:app:taskName` or `-p` explicitly; avoid ambiguous task names |
| Gradle re-downloads distribution/dependencies every run | Did `GRADLE_USER_HOME`, `-g`, write permissions, or CI cache keys change? | Use a stable home/cache setup if appropriate; check `wrapper/dists` and `caches` |
| Seeing two different `.gradle` directories | One is inside the root project, one is `~/.gradle` | Distinguish project-local cache from Gradle User Home by role; do not delete the wrong one |
| Changed `JAVA_HOME` yet daemon still uses another JVM | `org.gradle.java.home`, Daemon JVM criteria, IDE Gradle JDK | Check JVM selection precedence and build config; run `--status`/inspect logs if needed |
| Edited `org.gradle.jvmargs` yet multiple daemons coexist | Old daemon is incompatible with the new JVM args | Check daemon/version/JDK; when appropriate run `./gradlew --stop` with the right Gradle version |
| `--no-daemon` still shows a Java build process | Gradle may spawn a single-use daemon to honor JVM args | This can be valid behavior; check logs and JVM config |
| CI runs out of RAM or forks too many processes | `--max-workers`, `org.gradle.parallel`, Daemon heap, test `maxHeapSize` | Limit workers and tune heap per process type |
| Build behaves differently on identical code | User-home `gradle.properties`, init scripts, repository credentials | Compare environment/home configs; move shared rules into the project and protect secrets |
| Enabled `-g` yet a task cannot find project files | Task uses relative paths or relies on shell working directory | Check `layout.projectDirectory`, `rootProject.layout.projectDirectory`, and proper file inputs |
| Set `--project-cache-dir` yet dependency cache did not move | Only moves the build-local cache, not user home | Use `-g`/`GRADLE_USER_HOME` for shared caches |
| `-P` did not change the directory | `-P` is a project property, not `-p` | Use lowercase `-p` |

When troubleshooting, inspect layers in order: **invoked script → start directory & task path → Gradle User Home/cache → properties config → Client/Daemon JVM → worker/test process**. Separating layers avoids "fixing" the wrong layer, such as wiping caches when the task was simply running in the wrong module.

## 13. Memory Checklist

1. Identify the repository location and **current working directory**; invoke the proper `./gradlew` or `.\gradlew.bat`.
2. When running from elsewhere, pass `-p` to set the start directory and use absolute task paths like `:module:task` when needed.
3. Check `GRADLE_USER_HOME`/`-g` to know which user caches, init scripts, and properties Gradle is using.
4. Do not confuse `-p`, `-P`, `-g`, `--project-cache-dir`, `GRADLE_HOME`, and `GRADLE_USER_HOME`.
5. Distinguish the Java running the **Client**, the Java running the **Daemon**, and the Java used by **toolchains/tests**.
6. Use `org.gradle.jvmargs` for the Gradle execution JVM, `--max-workers` for worker limits, and task-level configuration for test JVM heap.
7. After changing JVM/properties, check matching daemons and logs; remember `--no-daemon` may still spawn a short-lived daemon.
8. In CI, pin the working directory, JDK, and home/cache paths; never commit credentials or Gradle User Home contents.

## Reference Documentation

- [Gradle User Manual — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `-p`, `-g`, `--project-cache-dir`, daemon, and worker flags.
- [Gradle User Manual — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): property sources, precedence order, `JAVA_HOME`, `GRADLE_USER_HOME`, and JVM arguments.
- [Gradle User Manual — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): Client/Daemon JVMs, single-use daemons, `--status`, `--stop`, and Daemon JVM criteria.
- [Gradle User Manual — Gradle-managed Directories and Caches](https://docs.gradle.org/current/userguide/directory_layout.html): layout of Gradle User Home and project-local caches.
- [Gradle API — Gradle.getGradleUserHomeDir](https://docs.gradle.org/current/javadoc/org/gradle/api/invocation/Gradle.html): API used to access Gradle User Home in the demo task.