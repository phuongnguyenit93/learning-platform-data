# Gradle JVM Configuration and JVMs Launched by Tasks

## 1. Goal: Knowing Which JVM Receives Which Configuration

A Gradle build running on Java can involve multiple concurrent JVMs. If you see a `-Xmx` parameter and blindly raise its value, you can easily tune the wrong process: the Gradle Daemon may run fine while tests still hit `OutOfMemoryError`, or tests may get plenty of memory while Gradle still runs out of heap configuring the project.

After this lesson, you should be able to distinguish:

1. **Gradle Client JVM**: the Java process started by `./gradlew` or `gradlew.bat`; initializes and communicates with the build.
2. **Gradle Daemon JVM (build JVM)**: the process executing configuration and coordinating build execution, typically reused across invocations.
3. **Task JVM**: a child JVM spawned by a task, commonly seen with `Test`, `JavaExec`, forked compilers/workers, or external tools.
4. **Java toolchain**: selects the JDK / `javac` / `java` toolset for a type of work or task; does not automatically determine the JVM running Gradle.
5. **Heap / JVM args / system properties / environment variables**: each group has its own scope, passing mechanism, and precedence.

Examples use the **project's Gradle Wrapper** and **Groovy DSL** (`build.gradle`). Illustrative Java code targets Java 17. Sizes like 2 GiB/256 MiB are pedagogical numbers; real-world settings must be balanced against RAM, CPU, containers, plugins, and workload.

## 2. Diagram of a Single Gradle Run

~~~text
Terminal / CI / IDE
    |
    |  ./gradlew test
    v
gradlew / gradlew.bat  --->  Java starts Wrapper + Client JVM
                                     |
                                     |  finds/starts compatible Gradle Daemon
                                     v
                            Gradle Daemon JVM
                          (reads settings/build.gradle,
                           configures tasks, schedules work)
                                     |
                        +------------+-------------+
                        |                          |
                        v                          v
                 Test task                    JavaExec task
              forked test JVM               forked app JVM
                  (-Xmx)                        (-Xmx,
                                               -D, env, args)
                        |                          |
                        +------------+-------------+
                                     |
                       Results/logs sent back to Gradle
~~~

This diagram shows the typical case. Some compilation tasks or plugins may run inside the daemon, use a separate compiler daemon, use the Gradle Worker API, or launch external tools; do not assume **every** task forks a JVM. Conversely, Java `Test` and `JavaExec` tasks typically have their own JVMs when they execute.

| Subject | Responsibility | Common JDK/JVM Selection Source | Common Heap / JVM Args Source |
| --- | --- | --- | --- |
| Gradle Client | Launcher, CLI/daemon communication | `JAVA_HOME`, or `java` on `PATH`/IDE | `JAVA_OPTS`, `GRADLE_OPTS` for client |
| Gradle Daemon | Runs configuration and coordinates build | Daemon JVM criteria; `org.gradle.java.home`; defaults from Client env | `org.gradle.jvmargs` |
| `Test` task | Runs tests in forked processes | Java toolchain or `Test.javaLauncher` | `maxHeapSize`, `minHeapSize`, `jvmArgs`, `systemProperty` |
| `JavaExec` task | Runs a main class in a new JVM | Toolchain / `JavaExec.javaLauncher` | Same `JavaForkOptions` group as `Test` |
| `JavaCompile`/compiler | Compiles Java; execution mode varies by setting | `java.toolchain` / `javaCompiler` | `options.fork` and `options.forkOptions` when compiler fork is enabled |
| Gradle Worker API | Work action; may use threads, classloaders, or separate JVMs | Worker isolation and JVM configured for worker | `processIsolation { forkOptions { ... } }` when forking processes |

**Operational takeaway:** to fix an issue in a given process, locate where that process is configured; never take identical flag names as proof they affect the same JVM.

## 3. The JVM Launching Gradle: `JAVA_HOME`, `PATH`, and Client VM

The `gradlew`/`gradlew.bat` script must locate a Java executable to run the Wrapper and Client. In a terminal, it normally relies on:

- `JAVA_HOME` if set properly to a suitable JDK/JRE directory (the Java version must be compatible with that Gradle version).
- `java` found on `PATH` if `JAVA_HOME` is unset.
- IDEs/Tooling APIs, which may pick a different JDK from the terminal.

On Linux/macOS:

~~~bash
echo "$JAVA_HOME"
java -version
./gradlew --version
~~~

On Windows PowerShell:

~~~powershell
$env:JAVA_HOME
java -version
.\gradlew.bat --version
~~~

`java -version` and `./gradlew --version` can report different versions if the Gradle Daemon runs on a different JDK than the Client or if an IDE has its own setting. `./gradlew --version` shows the Gradle/JVM reported by that invocation, yet to know which JVM a specific task uses, inspect the task or dedicated diagnostic tools.

### 3.1. What Do `JAVA_OPTS` and `GRADLE_OPTS` Affect?

These two variables are normally applied by the Gradle launcher when starting the **Client VM**:

~~~bash
export JAVA_OPTS="-Xmx128m"
export GRADLE_OPTS="-Dfile.encoding=UTF-8"
./gradlew help
~~~

This is a Unix example; modifying global system variables for every project is not recommended. Setting `JAVA_OPTS=-Xmx2g` **does not mean** the Gradle Daemon gets a 2 GiB heap, nor does it automatically change the heap of `Test` or `JavaExec`.

`GRADLE_OPTS` can pass a **Gradle system property** like `-Dorg.gradle.jvmargs=...` to request Daemon settings; that is a separate mechanism from Client JVM flags. For reproducible builds, place Daemon settings in `gradle.properties` when appropriate.

**Watch out for `JAVA_TOOL_OPTIONS` or `JDK_JAVA_OPTIONS`**: these are handled by the JVM launcher/JDK itself and can be inherited by forked processes. They differ from `JAVA_OPTS`/`GRADLE_OPTS`. If a child JVM receives unexpected flags, check inherited environment variables before assuming Gradle automatically forwarded `org.gradle.jvmargs` to the task.

## 4. Configuring the Gradle Daemon JVM with `gradle.properties`

Place in the root project's `gradle.properties`, or in Gradle User Home per organizational policy:

~~~properties
# gradle.properties -- illustration for the Gradle Daemon
org.gradle.jvmargs=-Xms256m -Xmx2g -XX:MaxMetaspaceSize=512m -Dfile.encoding=UTF-8
org.gradle.daemon=true
org.gradle.workers.max=2
org.gradle.parallel=false
~~~

Explanation:

- `-Xms256m`: initial heap of the **build JVM**.
- `-Xmx2g`: maximum heap limit of the **build JVM**.
- `-XX:MaxMetaspaceSize=512m`: metaspace limit of that JVM; **not** an extra 512 MiB added inside `-Xmx` from the same heap pool.
- `-Dfile.encoding=UTF-8`: Java system property for the **build JVM**.
- `org.gradle.daemon=true`: enables the Gradle Daemon mode; true by default for a long time.
- `org.gradle.workers.max=2`: limits how many Gradle workers may run concurrently; does **not** cap RAM per worker at 2 GiB.
- `org.gradle.parallel=false`: disables parallel project execution across projects; not the sole toggle governing all forms of parallelism.

`org.gradle.jvmargs` controls only the JVM executing the Gradle build. It does **not automatically increase** `test.maxHeapSize = '2g'`, `JavaExec.maxHeapSize = '2g'`, or the heap of an app launched via `java -jar`.

### 4.1. Changing Settings for a Single Run

On Unix:

~~~bash
./gradlew help -Dorg.gradle.jvmargs="-Xms128m -Xmx1g -Dfile.encoding=UTF-8"
~~~

The `-D` flag passes a system property into Gradle's mechanism; when the key is `org.gradle.jvmargs`, Gradle interprets it to configure the build JVM. Quotes keep the space-separated string as **a single shell argument**. Do not use `-Porg.gradle.jvmargs=...` as a substitute: `-P` supplies a *project property*, not the primary mechanism for specifying Gradle daemon JVM args.

In multi-environment builds, clarify that settings can come from:

1. Command-line flags with appropriate precedence.
2. `GRADLE_USER_HOME/gradle.properties`.
3. `<root-project>/gradle.properties`.
4. `GRADLE_HOME/gradle.properties` (if a standalone Gradle installation exists).

This order describes the precedence of **Gradle properties** on key collisions. Do not apply it mechanically to every environment setting or task setting. For instance, `-PbuildFlavor=ci` is a user project property, not in the same category as `org.gradle.jvmargs`.

### 4.2. `--no-daemon` Does Not Guarantee Only One JVM

~~~bash
./gradlew --no-daemon help
~~~

If the JVM args needed by the build differ from what the Client is using, Gradle can start a **single-use daemon** to execute the build and stop it upon completion. Therefore an extra Java process may still appear despite `--no-daemon`.

When the daemon is enabled, Gradle looks for an existing daemon matching Gradle version, Java home/version, and significant JVM args to reuse; changing `org.gradle.jvmargs` or the JDK can spawn a new daemon. Reference commands:

~~~bash
./gradlew --status
./gradlew --stop
./gradlew help --info
~~~

`--status` and `--stop` primarily manage daemons for **the Gradle version being invoked**, not every Java process on the machine; `--stop` should be used only when diagnosing or changing the environment, not prepended to every build command.

## 5. Selecting the JDK Running Gradle vs. the Project's Java Toolchain

Three choices must be decided separately:

1. **Client launcher JDK**: `JAVA_HOME`/`PATH`/IDE used to launch Gradle.
2. **Daemon JDK**: defaults from the Client environment, or determined by `org.gradle.java.home`, Tooling API/IDE, and **Daemon JVM criteria**.
3. **Toolchain JDK**: used for compiling, running tests, and `JavaExec`/tasks using a Java launcher.

Example selecting Java for the Daemon:

~~~properties
# Illustrative line; replace with a real JDK path on your environment.
org.gradle.java.home=/opt/jdks/jdk-17
~~~

Machine-specific paths belong in user/CI configuration rather than committed shared `gradle.properties`. `org.gradle.java.home` changes the **build/daemon** Java, not the Client Java launching the Wrapper.

Modern Gradle supports **Daemon JVM criteria** stored in `gradle/gradle-daemon-jvm.properties`, managed by the `updateDaemonJvm` task. If a project defines these criteria, Gradle prioritizes them over `JAVA_HOME` and `org.gradle.java.home` when choosing the Daemon JVM. That is an important config file to check when "I changed `JAVA_HOME`, yet the build still runs the old Java".

Do not guess valid JDK combinations: the Gradle/Wrapper version must support the Java version running Gradle. In a project targeting Java 17, you can still use a different compatible JDK to **run Gradle** while letting **Java toolchain 17** compile and run the application/tests.

### 5.1. Declaring a Toolchain at the Project Level

In `build.gradle` using Groovy DSL:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

This configuration requests a Java 17 toolchain for Java plugin tasks; it does not mean the Gradle Daemon also runs Java 17. JDK 17 must be detected by Gradle, or the project must configure a toolchain repository for auto-provisioning if enabled.

To list JDKs detected by Gradle:

~~~bash
./gradlew -q javaToolchains
~~~

Merely setting `sourceCompatibility = JavaVersion.VERSION_17`/`targetCompatibility` does not guarantee Gradle actually compiles with JDK 17. If you need to constrain target API/bytecode to Java 17 while compiling with a newer JDK, you can combine `options.release = 17` on `JavaCompile`. Selecting the compiler JDK and constraining target bytecode are related yet distinct decisions.

### 5.2. Selecting a Specific JDK for Tasks

~~~groovy
tasks.withType(Test).configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaExec).configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

These two blocks instruct `Test` and `JavaExec` tasks to use a Java 17 launcher. They are additional configuration **in a project that already applies the Java plugin** with a compatible Gradle/toolchain setup. Manual configuration is unnecessary if the project toolchain already suffices, yet it is useful for certainty or when a specific task needs a distinct version.

A **Toolchain** supplies the requested compiler/launcher. It does not copy all `org.gradle.jvmargs` from the Daemon down to every task, nor does it guarantee child JVMs share the same system properties or environment.

## 6. `Test` Task: Configuring the JVM Running Tests

The Java plugin creates the `test` task (and custom `Test` tasks depending on the build). Gradle **forks a separate JVM for tests**, isolating classpath and resources from the build JVM. Example in `build.gradle`:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.named('test', Test) {
    minHeapSize = '128m'
    maxHeapSize = '512m'

    // JVM options for the test process; for flags without dedicated properties
    jvmArgs '-ea'
    systemProperty 'app.profile', 'test'

    // Up to two test JVMs running concurrently; not JUnit in-JVM parallel tests
    maxParallelForks = 2

    // Limit keeping too many test classes in the same fork
    forkEvery = 0
}
~~~

Meaningful properties:

| Property | Effect |
| --- | --- |
| `minHeapSize`, `maxHeapSize` | `-Xms`/`-Xmx` of each test JVM, not the Gradle Daemon heap |
| `jvmArgs(...)` | Additional JVM flags for the test process, e.g., `-ea` or `--add-opens=...` when genuinely needed |
| `systemProperty(name, value)` | Java system property visible inside the test JVM via `System.getProperty(...)` |
| `environment(name, value)` | Environment variable of the test process via `System.getenv(...)` |
| `javaLauncher` | JDK/`java` used to start the test JVM |
| `maxParallelForks` | Maximum number of test processes that may run concurrently for this task |
| `forkEvery` | Maximum number of test classes run in one test process before starting a fresh fork; 0 means no periodic re-fork by class count |
| `workingDir` | Working directory of the test process, usually the project directory; avoid using it as a loose input-passing mechanism |

For example, `maxParallelForks = 2` and `maxHeapSize = '512m'` allow up to **two test JVMs** concurrently, each with the configured max heap; beyond heap, there is metaspace, stacks, native memory, and compiler/GC threads. Thus you cannot simply multiply 2 × 512 MiB and treat that as the build's entire RAM footprint.

**Do not confuse two kinds of parallelism:**

- `maxParallelForks` is the number of **forked processes** of the Gradle `Test` task.
- JUnit 5 parallel execution is **multiple tests scheduled within one or more JVMs** via JUnit configuration; enabling one does not automatically enable the other.

When using JUnit Jupiter, add dependencies and configure the test engine (e.g., `useJUnitPlatform()`) as appropriate for the project. The `tasks.named('test', Test)` snippet above is only JVM configuration; it does not install JUnit or create test classes.

### 6.1. Test Snippet with Custom Properties and Toolchain

~~~groovy
tasks.named('test', Test) {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }
    maxHeapSize = '768m'
    systemProperty 'service.mode', 'integration-test'
    environment 'DEMO_TEST_STAGE', 'local'
}
~~~

Inside a Java test, the passed values are read as:

~~~java
String mode = System.getProperty("service.mode");
String stage = System.getenv("DEMO_TEST_STAGE");
~~~

Above is a **Java snippet**, not a standalone program. In the test JVM, `mode` can be `integration-test` and `stage` can be `local` unless overridden elsewhere. In the **Gradle Daemon**, there is no guarantee those two values are set the same way.

## 7. `JavaExec`: Running an Application/CLI in a Different JVM from Gradle

`JavaExec` executes a Java main class using its own Java launcher. It is an ideal task for learning JVM boundaries because you can explicitly set heap, system properties, environment, and arguments.

Task configuration snippet example:

~~~groovy
tasks.register('runProbe', JavaExec) {
    classpath = sourceSets.main.runtimeClasspath
    mainClass = 'demo.JvmProbe'
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }

    minHeapSize = '64m'
    maxHeapSize = '256m'
    jvmArgs '-ea'
    systemProperty 'demo.origin', 'javaexec-task'
    environment 'DEMO_STAGE', 'from-task'
    args 'alpha', 'beta'
}
~~~

Exact distinctions:

| Syntax in Task | Where Received and How Read |
| --- | --- |
| `maxHeapSize = '256m'` | JVM running `demo.JvmProbe` receives heap limit; does not alter Gradle Daemon |
| `jvmArgs '-ea'` | JVM running main class receives flag enabling assertions |
| `systemProperty 'demo.origin', 'javaexec-task'` | `System.getProperty("demo.origin")` in the **child JVM** |
| `environment 'DEMO_STAGE', 'from-task'` | `System.getenv("DEMO_STAGE")` in the **child process** |
| `args 'alpha', 'beta'` | `String[] args` of `main`; **not** JVM flags |
| `javaLauncher = ...` | Selects the `java` binary used to start the child JVM |
| `classpath` | Classpath to execute; does not become Gradle's buildscript classpath |
| `workingDir` | Working directory of the child process; does not change Gradle's root project |

Flags for the JVM (`-D...`, `-Xmx...`, `-XX:...`) belong to JVM configuration. Conversely, `args` are **application** arguments placed after the main class name. For example, if the program expects `--config=dev.yaml`, use `args '--config=dev.yaml'`; do not casually put it in `jvmArgs`.

### 7.1. `Exec` Differs from `JavaExec`

`Exec` runs **an arbitrary executable**. Example:

~~~groovy
tasks.register('printJavaVersion', Exec) {
    commandLine 'java', '-version'
}
~~~

This is an illustrative snippet: `Exec` asks the OS to locate `java` from the process environment, so it does not guarantee the JDK matches the project's Java toolchain. Because `Exec` is not `JavaForkOptions`, you do not configure it with `maxHeapSize` like `JavaExec`; if you truly invoke `java` through `Exec`, you must place JVM flags on the **command line** in the proper order, or switch to `JavaExec` to use dedicated Java APIs. `java -version` typically prints to stderr and the exact output depends on the JDK.

Other plugins such as the Kotlin compiler, Scala compiler, or Android Gradle Plugin have their own daemons/workers and memory rules. Consult each plugin's documentation before assuming `org.gradle.jvmargs` controls them.

## 8. Complete Runnable Java 17 Practical Example

This example uses **Groovy DSL** and `JavaExec`, requiring no external dependency downloads for the program to run (aside from the prepared Gradle Wrapper and JDK). Assume the demo repository already has all four Wrapper files: `gradlew`, `gradlew.bat`, `gradle/wrapper/gradle-wrapper.jar`, and `gradle/wrapper/gradle-wrapper.properties`.

### 8.1. Structure

~~~text
jvm-boundaries-demo/
├── settings.gradle
├── gradle.properties
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    └── main/
        └── java/
            └── demo/
                └── JvmProbe.java
~~~

### 8.2. `settings.gradle`

~~~groovy
rootProject.name = 'jvm-boundaries-demo'
~~~

### 8.3. `gradle.properties`

~~~properties
# Configures the JVM running the Gradle build; not the JavaExec JVM
org.gradle.jvmargs=-Xms128m -Xmx1024m -XX:MaxMetaspaceSize=384m -Ddemo.origin=gradle-daemon
org.gradle.daemon=true
~~~

To demonstrate isolation, `demo.origin=gradle-daemon` is declared **for the JVM executing the build**. In the `JavaExec` task below, we instead set `demo.origin=javaexec-task` for the child JVM. The two processes do not automatically share system properties.

### 8.4. `build.gradle`

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

// Prints the property of the JVM configuring Gradle.
tasks.register('showBuildJvmProperty') {
    doLast {
        println('build.origin=' + System.getProperty('demo.origin'))
    }
}

// This task launches a separate JVM using Java 17.
tasks.register('runProbe', JavaExec) {
    group = 'verification'
    description = 'Demonstrates JVM settings of a JavaExec child process.'

    classpath = sourceSets.main.runtimeClasspath
    mainClass = 'demo.JvmProbe'

    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(17)
    }

    minHeapSize = '64m'
    maxHeapSize = '256m'
    jvmArgs '-ea'

    systemProperty 'demo.origin', 'javaexec-task'
    environment 'DEMO_STAGE', 'from-task'
    args 'alpha', 'beta'
}
~~~

`JavaExec.classpath = sourceSets.main.runtimeClasspath` links the Java source set output to the task; the Java plugin creates the required compilation task. `mainClass` uses the fully qualified name including package. `javaLauncher` and `java.toolchain` both select Java 17, so behavior is consistent once JDK 17 is available.

The `showBuildJvmProperty` task is a demonstration task with no output files, merely printing a Java system property of the process running Gradle. Under normal Daemon mode, it runs inside the build JVM. Because this is a diagnostic snippet, do not treat it as a cacheable build task.

### 8.5. `src/main/java/demo/JvmProbe.java`

~~~java
package demo;

public final class JvmProbe {
    private JvmProbe() {
    }

    public static void main(String[] args) {
        System.out.println("child.origin="
                + System.getProperty("demo.origin"));
        System.out.println("child.env="
                + System.getenv("DEMO_STAGE"));
        System.out.println("child.args="
                + String.join(",", args));
    }
}
~~~

This is a standalone Java 17 program using no Gradle API and no external libraries. The filename must be `JvmProbe.java` inside the `demo` package directory.

You can compile and run it separately if JDK 17 is available in your terminal:

~~~bash
javac -d out src/main/java/demo/JvmProbe.java
java -Ddemo.origin=manual -cp out demo.JvmProbe alpha beta
~~~

With the manual Java command above, the program output is:

~~~text
child.origin=manual
child.env=null
child.args=alpha,beta
~~~

`child.env=null` holds only if `DEMO_STAGE` **is not set** in the manual command's environment. If the shell/CI already defines that variable, the value reflects the real environment; this is another example showing environment variables can differ across processes.

### 8.6. Running via Gradle Wrapper

On Linux/macOS, at the root project:

~~~bash
./gradlew -q showBuildJvmProperty
./gradlew -q runProbe
~~~

Output printed by the first task:

~~~text
build.origin=gradle-daemon
~~~

Output printed by the second task:

~~~text
child.origin=javaexec-task
child.env=from-task
child.args=alpha,beta
~~~

Assuming no higher-precedence JVM configuration overrides Gradle build's `demo.origin`, these lines demonstrate **two JVMs with different system properties**. `-q` reduces Gradle logs, though warnings or notices from the environment/plugins may still appear depending on setup; the three lines from `JvmProbe` are deterministic output from the source code and task configuration.

On Windows PowerShell:

~~~powershell
.\gradlew.bat -q showBuildJvmProperty
.\gradlew.bat -q runProbe
~~~

To experiment with changing child heap without changing Daemon heap, modify **only** `maxHeapSize` on `runProbe` and rerun. Do not try to use the output lines above to deduce the exact memory allocated by the JVM: `-Xmx` is a heap limit; total process RSS is typically larger and varies by JDK, GC, platform, threads, and workload.

## 9. Further Task Customization: Heap, System Properties, Environment, Working Directory, and Args

The APIs below have distinct meanings:

~~~groovy
tasks.named('runProbe', JavaExec) {
    maxHeapSize = '384m'                     // child JVM heap
    systemProperty 'demo.origin', 'manual'  // -D passed to child JVM
    environment 'DEMO_STAGE', 'training'    // child process environment variable
    args 'first', 'second'                  // app args, passed to main(String[])
    workingDir = projectDir                // child working directory
}
~~~

This is an **additional configuration snippet** for the `runProbe` task declared in the previous example, not a standalone runnable script. If applied after the original definition, new values overwrite the corresponding properties and change the output. Do not use it to predict the stdout shown in Section 8.

Distinguishing parameter families:

- **System property**: Java `System.getProperty("key")`; configured via `systemProperty` on `JavaExec`/`Test`, or `-Dkey=value` when invoking Java directly.
- **Environment variable**: Java `System.getenv("KEY")`; use `environment` on tasks or environment variables supplied by OS/CI.
- **Application arguments**: Java `main(String[] args)`; use `args`.
- **JVM options**: `-Xmx`, `-Xms`, `-XX:...`, `--add-opens`; use task JVM APIs. Prefer `maxHeapSize`/`minHeapSize` instead of stacking duplicate `-Xmx` flags in `jvmArgs`.
- **Build JVM args**: `org.gradle.jvmargs`, affects the Gradle JVM and does not replace the four lines above.

CI machine environment variables can be inherited by child JVMs and may contain secrets; pass only genuinely necessary values. To protect sensitive information, never print credential variables to logs and never commit them to the repo.

## 10. `JavaCompile`, Compiler Fork, and JVM Workers: Handling Cases Beyond `Test`/`JavaExec`

`JavaCompile` differs from `JavaExec`: its purpose is **compiling** classes, not running an application's `main`. When using a toolchain, Gradle resolves an appropriate `JavaCompiler`; how the compiler runs depends on Gradle/plugin details and fork configuration.

Example additional configuration in a Java project:

~~~groovy
tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17

    // Configure the compiler to run forked in a separate JVM from the build.
    options.fork = true
    options.forkOptions.memoryInitialSize = '128m'
    options.forkOptions.memoryMaximumSize = '768m'
}
~~~

`options.forkOptions` applies only when `options.fork` is enabled. Memory limits here govern the **forked compiler process**, not `Test` or `JavaExec`. Do not remove `options.release = 17` if the project needs to constrain the target Java API, and adjust it to match the actual target and compiler used.

**Gradle Worker API** offers these isolation modes:

- `noIsolation()`: work actions run with minimal isolation, not in a separate child JVM.
- `classLoaderIsolation()`: isolates classloaders, still not spawning a separate JVM process by default.
- `processIsolation()`: work runs in a dedicated worker JVM; configured via the worker's `forkOptions`.

For custom plugins using `processIsolation()`, you can configure that worker's `forkOptions.maxHeapSize`/system properties. Do not confuse these worker JVMs with the Gradle Daemon or test forks; they have their own lifecycle and limits, and may be reused within the same build.

Other tools (e.g., Javadoc, Kotlin compiler daemon, external annotation processors) have their own rules. If you hit `OutOfMemoryError` in a compiler or Kotlin daemon, confirm **which process actually** threw the error rather than blindly editing `test.maxHeapSize`.

## 11. Memory Is a System-Wide Budget, Not a Single `-Xmx` Number

Suppose a CI runner allocates 4 GiB RAM for a job. You configure:

~~~properties
# Maximum heap for Gradle Daemon
org.gradle.jvmargs=-Xmx2g
~~~

and:

~~~groovy
tasks.named('test', Test) {
    maxHeapSize = '1g'
    maxParallelForks = 3
}
~~~

These settings **allow** up to three test JVMs with 1 GiB max heap each, plus the Gradle Daemon with 2 GiB max heap. If all three test forks run simultaneously and use substantial heap, the heap ceilings alone reach 5 GiB—exceeding 4 GiB before counting metaspace, thread stacks, native memory, JVM code cache, filesystem cache, and other processes. OOM can occur even when no single process exceeded its own `-Xmx`.

Distinguish the symptoms:

| Symptom | First Suspect |
| --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` in Gradle Daemon logs | Build JVM heap, configuration/plugin overhead, project/task count |
| Java test stack trace reports `OutOfMemoryError` | `Test.maxHeapSize`, test fork count, memory leak in tests |
| Child `JavaExec` hits `OutOfMemoryError` | `JavaExec.maxHeapSize`, program data, GC |
| Linux/CI reports process killed, exit 137 | Container/cgroup or OS memory limit, **not necessarily** Java heap OOM |
| `GC overhead limit exceeded` in some process | Heap and GC pressure of that specific process, object lifetimes |
| `unable to create native thread` | Native memory, thread/process count, OS limits; raising `-Xmx` may leave even less native memory |
| JVM fails to start with `Unrecognized VM option` | Flag unsupported by the JDK running that process |

`-Xmx` is only a heap limit; total RSS of a JVM also includes metaspace, code cache, stacks, and native allocations. **Raising `-Xmx` does not always fix out-of-memory failures**: sometimes you must reduce `maxParallelForks`, `--max-workers`, plugin parallelism, or per-task footprint.

Note: `org.gradle.workers.max` and `Test.maxParallelForks` govern two different layers of concurrency; total active processes also depend on how Gradle schedules tasks, other tasks, and plugins. Measuring with OS/cgroup monitoring and daemon/test logs is far more accurate than assuming every worker is always one JVM.

## 12. Debugging Exactly Which JVM Is Running

### 12.1. Checking CLI, Gradle Daemon, and Toolchains

~~~bash
java -version
./gradlew --version
./gradlew --status
./gradlew -q javaToolchains
./gradlew test --info
~~~

- `java -version`: Java in the shell (does not prove the test JDK).
- `--version`: Gradle/JVM version info reported by the launcher.
- `--status`: daemons associated with this Gradle version; changing JVM args/JDK can show another daemon.
- `javaToolchains`: JDKs/JREs detected by Gradle for compile/test/run.
- `test --info`: detailed task logs and fork operations recorded by Gradle; succeeds only if the project has a `test` task.

Daemon logs are typically located at `<GRADLE_USER_HOME>/daemon/<gradle-version>/daemon-<pid>.out.log`. Inspect PID/logs when separating the build JVM from child JVMs. In an IDE, check the Gradle JVM and Java toolchain separately; the IDE may not use the same JDK as your terminal.

### 12.2. Printing Information Inside the Target Process

Inside a Java test or `JavaExec`:

~~~java
System.out.println(System.getProperty("java.home"));
System.out.println(System.getProperty("java.version"));
System.out.println(System.getProperty("demo.origin"));
System.out.println(Runtime.getRuntime().maxMemory());
~~~

This is a **snippet placed inside `main`/a test**, not a standalone Java class. `java.home` and `java.version` reveal the JDK of the JVM actually running that code. `Runtime.maxMemory()` returns the maximum heap bytes the JVM recognizes, which may not equal exact 1024^n bytes of `-Xmx` due to VM rounding.

For processes on a machine with a full JDK, tools like `jcmd <pid> VM.command_line` and `jcmd <pid> VM.flags` can inspect JVM flags; requires PID permissions and JDK support. Be careful because command lines/flags may contain internal info or secrets.

### 12.3. Distinguishing Log Source from Symptom

If logs report "Gradle build daemon disappeared unexpectedly", check **daemon logs and OS/container status** first. If XML test results or test stdout report an exception, inspect the **test worker JVM**; do not jump to assuming the build Daemon ran out of memory. If a `JavaExec` task fails at JVM startup, inspect `javaLauncher`, `jvmArgs`, `maxHeapSize`, and the task's JDK version.

When an issue appears only in CI, record: Gradle Wrapper version, daemon JDK, toolchain JDK, Gradle User Home/caches, command/tasks, container resources, max test forks, and relevant system/environment properties (without logging secrets).

## 13. Real-World Scenarios and Solutions

### Scenario A — Raised Gradle heap, yet tests still run out of memory

The build has:

~~~properties
org.gradle.jvmargs=-Xmx4g
~~~

However, `test` runs in a separate JVM with its own default heap limit. Tune the task itself:

~~~groovy
tasks.named('test', Test) {
    maxHeapSize = '768m'
    maxParallelForks = 1
}
~~~

Do not increase values arbitrarily; measure memory and test data. Limiting test forks is sometimes more effective than raising heap for every fork.

### Scenario B — Raised `test.maxHeapSize`, yet Gradle runs out of heap during configuration

If the Daemon JVM dies while loading/configuring the project before tests start, changing `Test` heap does not help because the test JVM has not even been created. Check `org.gradle.jvmargs`, dependencies/plugins/build logic, inspect daemon logs, and measure configuration memory.

### Scenario C — Tests run on Java 17 while Gradle runs on Java 21

You can run Gradle on JDK 21 (if supported by the Gradle version), while declaring:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

Then `JavaCompile`/`Test` managed by the Java plugin select toolchain 17 (unless overridden per task), while the Daemon can use JDK 21. This is designed behavior for building against different JVM targets. JDK 17 must be detected/provisioned by a toolchain resolver.

### Scenario D — `--no-daemon` still shows two JVMs

If the Client VM flags and the build's `org.gradle.jvmargs` requirements differ, Gradle can launch a disposable daemon to guarantee the build JVM has the exact requested options. Do not conclude Gradle ignored `--no-daemon`; check the console notices and Daemon logs.

### Scenario E — `JavaExec` does not see `-Penv=prod`

`-Penv=prod` is a Gradle **project property**; it does not automatically become a Java system property or environment variable of a child JVM. If the Java application needs to receive the value:

~~~groovy
tasks.named('runProbe', JavaExec) {
    def envName = providers.gradleProperty('env').orElse('dev')
    systemProperty 'app.env', envName.get()
}
~~~

This is an **additional configuration snippet**; the task exists in the Section 8 example. Running `./gradlew runProbe -Penv=prod` sets `app.env=prod` in the child JVM, though `JvmProbe` in the demo does not print that property unless `System.getProperty("app.env")` is added. In larger builds, prefer keeping the Provider lazy and declaring proper task inputs rather than calling `get()` early unnecessarily.

### Scenario F — Child JVM receives the wrong `-D` or is missing an env var

If the CLI runs `./gradlew -Dapp.mode=prod runProbe`, `-Dapp.mode=prod` targets the **Gradle build JVM**. For the `JavaExec` task's program to see it, pass it explicitly via the task's `systemProperty` or `jvmArgs`. Similarly, CI-provided environment variables may be inherited by child processes, yet Gradle can configure `environment` to override or use a different environment; do not treat every environment variable as portable configuration.

## 14. Checklist for Build Configurators and Reviewers

1. Identify **whether the failure comes from the Client, Gradle Daemon, Test/JavaExec, compiler, or worker JVM**; read the right process's log.
2. Use `JAVA_HOME`/`PATH` to launch the Wrapper; use `org.gradle.java.home` or Daemon JVM criteria when selecting a specific JVM for Gradle.
3. Use `org.gradle.jvmargs` to adjust Gradle Daemon heap/metaspace/JVM flags; check precedence between project and user-home `gradle.properties`.
4. Use **Java toolchains** and `javaLauncher`/`javaCompiler` to choose task JDKs rather than relying solely on Gradle's Java version.
5. Use `Test.maxHeapSize`/`JavaExec.maxHeapSize`, `jvmArgs`, `systemProperty`, `environment`, and `args` on the exact target task/child JVM.
6. Never mix up application `args` with JVM options; never mix up `-P` project properties with `-D` system properties.
7. When running in parallel, budget for **test forks + other workers/processes + native memory**, not just Daemon `-Xmx`.
8. Run the right diagnostic commands: `--version`, `--status`, `javaToolchains`, `--info`; verify inside the child JVM when needed.
9. If the build uses plugins that spawn separate compiler/worker processes, read **that plugin/task's** JVM configuration documentation.
10. When managing CI configuration, pin the Gradle Wrapper/JDK, keep credentials out of source/logs, and base parameters on measured verification.

## Official Documentation for Reference

- [Gradle — Build Environment Configuration](https://docs.gradle.org/current/userguide/build_environment.html): `org.gradle.jvmargs`, `org.gradle.java.home`, `JAVA_OPTS`, `GRADLE_OPTS`, and configuration precedence.
- [Gradle — Gradle Daemon](https://docs.gradle.org/current/userguide/gradle_daemon.html): Client/Daemon JVM, Daemon JVM criteria, `--no-daemon`, and compatible daemon sessions.
- [Gradle — Configuring Gradle: JVM Memory](https://docs.gradle.org/current/userguide/config_gradle.html): Gradle heap, launcher, test JVM.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html): selecting `JavaCompiler`/`JavaLauncher`, task toolchains.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): forked test JVM, `maxParallelForks`, test process isolation.
- [Gradle — Test DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.testing.Test.html) and [JavaExec DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.JavaExec.html): `JavaForkOptions` API, heap, JVM arguments, system properties.
- [Gradle — JavaCompile ForkOptions](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.compile.ForkOptions.html): options for compiler forks.
- [Gradle — Worker API](https://docs.gradle.org/current/userguide/worker_api.html): thread/classloader/process isolation and worker JVMs.
