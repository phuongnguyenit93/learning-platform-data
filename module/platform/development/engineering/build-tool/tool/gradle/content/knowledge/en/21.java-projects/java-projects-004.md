# Application plugin, mainClass, and running an application with run in Gradle

## 1. When does a Java project need the Application plugin?

A Java project can compile successfully with the `java` plugin and still lack a convenient Gradle command to **run its `main` method**. If you run it manually with `java -cp ...`, the developer must assemble the compiled classes, resources, and dependency JARs onto the runtime classpath. In a project with many transitive libraries, maintaining that list by hand quickly becomes difficult.

The **Application plugin** provides Gradle's model for an **executable JVM application with an entry point**. It:

- Applies the Java plugin to manage source sets, compilation, and runtime dependencies.
- Applies the Distribution plugin to build distributions containing launcher scripts and libraries.
- Creates the `run` task of type `JavaExec` to run the application directly during development.
- Provides the `application` extension to declare `mainClass`, `mainModule` (if using Java modules), `applicationName`, and default JVM arguments.
- Creates `startScripts`, `installDist`, `distZip`, and `distTar` to ship the application to machines without Gradle.

Minimal syntax in `build.gradle.kts`:

~~~kotlin
plugins {
    application
}

application {
    mainClass.set("com.example.cli.Main")
}
~~~

Run from the project root with the Gradle Wrapper:

~~~bash
./gradlew run
~~~

Remember three points:

1. `application.mainClass` is the **name of the class containing `main`**, not a task, file path, or artifact name.
2. `run` is **a task that launches the application** in a child JVM with the runtime classpath; it does not require building an archive first.
3. `installDist` and `distZip` create **distributions**, which is not the same as `run`.

**Learning goals:** after this lesson, you will be able to configure `application`, run `run` and `--args`, distinguish JVM/application/Gradle properties, understand task/classpath structure, use distribution launchers, and debug common errors.

## 2. Distinguishing Java plugin, Java Library plugin, and Application plugin

| Plugin | Focus | Tasks/features |
| --- | --- | --- |
| `java` | Compiling, testing, and building JARs for Java source sets | `compileJava`, `classes`, `jar`, `test`, `build` |
| `java-library` | Developing and publishing libraries with a dedicated API | Adds `api`/`implementation` separation and library variants |
| `application` | Running and distributing JVM programs | `run`, `startScripts`, `installDist`, `distZip`, `distTar` |

The Application plugin **already applies `java`**, so you do not need to write:

~~~kotlin
plugins {
    java
    application
}
~~~

just to get `compileJava`: `plugins { application }` is sufficient for a Java application.

### 2.1. Core tasks

| Task | Typical type | Role |
| --- | --- | --- |
| `run` | `JavaExec` | Launches a child JVM with `mainClass` and the runtime classpath |
| `startScripts` | `CreateStartScripts` | Generates Unix-like and Windows launcher scripts |
| `installDist` | `Sync` | Installs the distribution into the build directory |
| `distZip` | `Zip` | Packages the application distribution as a ZIP |
| `distTar` | `Tar` | Packages the application distribution as a TAR |
| `assembleDist` | Lifecycle | Builds distribution archives |
| `jar` | `Jar` | Packages classes/resources into a regular JAR |
| `build` | Lifecycle | Aggregates build and verification tasks; normally includes distribution archives |

The `run` task depends on `classes` output when needed. `startScripts` and distribution tasks have separate dependency graphs to assemble scripts and JARs into the distribution. You do not need to manually run `jar` and then `run` in sequence.

A module used solely as a library does not need the Application plugin. In a multi-project build, only the module with an executable entry point normally owns an `:app:run` task.

## 3. Complete example with Java 17+ and Gradle Kotlin DSL

This example **requires no dependencies outside the JDK**. It prints a greeting, counts arguments, and reads a JVM system property passed in by the Application plugin. All source code below can serve as a standalone learning project.

### 3.1. Project structure

~~~text
hello-gradle-app/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
└── src/
    └── main/
        └── java/
            └── com/
                └── example/
                    └── hello/
                        └── Main.java
~~~

The Gradle Wrapper files must be **a real Wrapper generated from Gradle**, not empty `gradlew` placeholders. The machine needs JDK 17 or a matching toolchain and a Gradle Wrapper compatible with that JDK.

**`settings.gradle.kts`:**

~~~kotlin
rootProject.name = "hello-gradle-app"
~~~

**`build.gradle.kts`:**

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    application
}

group = "com.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
    options.release.set(17)
}

application {
    mainClass.set("com.example.hello.Main")
    applicationName = "hello-cli"
    applicationDefaultJvmArgs = listOf("-Ddemo.mode=development")
}
~~~

**`src/main/java/com/example/hello/Main.java`:**

~~~java
package com.example.hello;

import java.util.Locale;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "Gradle";
        boolean upper = args.length > 1
                && "--upper".equals(args[1]);

        if (upper) {
            name = name.toUpperCase(Locale.ROOT);
        }

        String mode = System.getProperty("demo.mode", "unset");

        System.out.println("Hello, " + name + "!");
        System.out.println("Mode: " + mode);
        System.out.println("Arguments: " + args.length);
    }
}
~~~

### 3.2. Understanding the configuration

- `plugins { application }` applies both the Java and Distribution models.
- `version = "1.0.0"` is used in artifact/distribution naming by convention.
- `java.toolchain` requests JDK major version 17. If Java 17 cannot be located or provisioned, the build can fail rather than silently picking another JDK.
- `options.encoding` and `options.release` make compilation explicit, avoiding unwanted charset or target API defaults.
- `mainClass` specifies the **fully qualified class name**. It must match `package com.example.hello;` and class `Main`.
- `applicationName` sets the launcher/distribution name. It does not change the Java package or class name.
- `applicationDefaultJvmArgs` passes `-Ddemo.mode=development` to the application JVM during `run` and embeds it into the distribution's generated start scripts.

There is no need for `repositories { mavenCentral() }` in this example because the Java code uses only the JDK. When external dependencies exist, declare repositories according to your project's policy.

### 3.3. Running without arguments

Linux/macOS:

~~~bash
./gradlew -q run
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q run
~~~

**Three lines printed by Java Main:**

~~~text
Hello, Gradle!
Mode: development
Arguments: 0
~~~

`-q` reduces Gradle logging, though warnings or JVM logs may still appear depending on the environment. Those three lines are **the program's output**, not Gradle's entire immutable console output.

### 3.4. Running with arguments

Linux/macOS:

~~~bash
./gradlew -q run --args="Lan --upper"
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat -q run --args="Lan --upper"
~~~

Output from Java:

~~~text
Hello, LAN!
Mode: development
Arguments: 2
~~~

Gradle passes `Lan` and `--upper` into `String[] args`. The application code itself inspects `args[1]` and uppercases the name. `--upper` **is not a Gradle option**; it is an argument to the Java program.

## 4. What is `mainClass`?

`application.mainClass` is a `Property<String>` holding the JVM class name to invoke as the entry point:

~~~kotlin
application {
    mainClass.set("com.example.hello.Main")
}
~~~

| Value | Suitable for demo? | Why |
| --- | --- | --- |
| `com.example.hello.Main` | Yes | Correct fully qualified name |
| `Main` | No | Missing package |
| `src/main/java/com/example/hello/Main.java` | No | Source file path |
| `com.example.hello.Main.class` | No | Extra suffix |
| `main` | No | Method name, not class |
| `hello-cli` | No | Application launcher name |

A Java 17 class with an explicit entry point like:

~~~java
package com.example.tool;

public class Launcher {
    public static void main(String[] args) {
        System.out.println("Started");
    }
}
~~~

needs `mainClass.set("com.example.tool.Launcher")`.

### 4.1. `mainClass` and manifest `Main-Class` are not the same

- `application.mainClass` tells `run` and generated launcher scripts which entry class to invoke.
- `Main-Class` in the **JAR manifest** is used by the Java launcher when calling `java -jar some.jar`.
- The Application plugin does not automatically turn a regular JAR into a **fat/uber-JAR** containing all runtime dependencies.

Even with `application.mainClass` set, `java -jar build/libs/...jar` may fail with `no main manifest attribute` or missing dependencies. Instead, use `run` during development and generated launcher scripts to run distributions.

For this specific demo **with no external dependencies**, you can run:

~~~bash
./gradlew jar
java -cp build/libs/hello-gradle-app-1.0.0.jar com.example.hello.Main
~~~

This runs the Java class via the classpath and **does not automatically pass** `applicationDefaultJvmArgs`, so Java prints `Mode: unset` unless `-Ddemo.mode=development` is provided on the command line.

### 4.2. If you genuinely need `java -jar`

You can add to `build.gradle.kts`:

~~~kotlin
import org.gradle.api.tasks.bundling.Jar

tasks.named<Jar>("jar") {
    manifest {
        attributes["Main-Class"] = "com.example.hello.Main"
    }
}
~~~

This is an **extension snippet**, not a standalone script. It adds entry point metadata to the JAR; **it does not package runtime dependencies**. For applications using external libraries, generated start scripts and the distribution `lib` folder are the standard Application plugin approach. If a single executable JAR is needed, design a proper dependency packaging strategy or use a well-maintained plugin for that purpose.

## 5. Under the hood, `run` is `JavaExec`

The Application plugin's `run` task has type `JavaExec`: it launches a **child Java process**, independent of the Gradle Daemon JVM.

~~~text
./gradlew run
       |
       v
Configuration / task graph
       |
       +--> compileJava (if needed)
       +--> processResources (if needed)
       +--> classes
       |
       v
run: JavaExec
       |
       +--> mainClass
       +--> main runtimeClasspath
       +--> JVM options
       +--> String[] args
       +--> environment / working directory
       |
       v
Java child process
       |
       v
Main.main(String[] args)
~~~

**Key points to understand:**

- `run` does not call `main` merely when Gradle evaluates the build script.
- `application { ... }` blocks are **configuration code**, not executing Java code.
- `run` uses the **main source set's `runtimeClasspath`**, including compiled classes, processed resources, and runtime dependencies.
- `run` is not a task producing deterministic files for output caching; whenever explicitly requested, it executes the program. Upstream compilation tasks can still be `UP-TO-DATE`.
- `JavaExec` forwards the child process's stdout/stderr to the console by default. If the JVM exits with a non-zero code, the task fails because `ignoreExitValue` defaults to `false`.
- If `main` starts a non-terminating server, the `run` task keeps the terminal/CI job busy until the process stops.

### 5.1. What is the runtime classpath?

Suppose you add external dependencies to the project:

~~~kotlin
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.17.0")
}
~~~

Gradle resolves JARs from Maven Central or a valid mirror when `run` requires `runtimeClasspath`. `run` uses the source set runtime model directly, without requiring developers to stitch every JAR onto `-cp` manually.

The snippet above is an **extension snippet**, not part of the demo `Main` because the demo does not call Commons Lang.

If a dependency is declared only as `compileOnly`, the class exists at compile time yet is absent at runtime, causing `NoClassDefFoundError` or related errors. Use `implementation`/`runtimeOnly` accurately according to actual needs instead of hardcoding JAR paths.

### 5.2. You do not need to build a JAR before `run`

`run` uses the result of `classes`; it does not require `jar`, `distZip`, or `installDist`. Once the Java classes compile, Gradle can launch the app using source set outputs and runtime dependencies without building a ZIP/TAR.

This is why `run` fits the edit–run–debug cycle well. Distribution tasks are a separate step for packaging.

## 6. Distinguishing arguments, JVM options, and Gradle project properties

A common mistake is using the right option name in the **wrong layer**.

| How it is passed | Recipient | How it is read |
| --- | --- | --- |
| `run --args="Lan --upper"` | Java application | `main(String[] args)` |
| JVM option `-Ddemo.mode=development` | Application JVM | `System.getProperty("demo.mode")` |
| `./gradlew -Pprofile=qa run` | Gradle project | Gradle project property `profile` |
| Environment `APP_PROFILE` | Inherited/configured process | `System.getenv("APP_PROFILE")` |
| `org.gradle.jvmargs` | Gradle Daemon | Not automatically JavaExec JVM args |
| `--debug-jvm` | Gradle `JavaExec` task | Enables debugger on application JVM |
| `--info`/`--stacktrace` | Gradle CLI | Build diagnostics |

### 6.1. `--args` are `main` parameters

Example:

~~~bash
./gradlew run --args="Lan --upper"
~~~

`JavaExec` splits this string into `args[0]="Lan"`, `args[1]="--upper"`. Quoting strings containing spaces differs across bash/PowerShell/CMD; account for **two parser layers** (the shell and JavaExec's argument parser).

`--args` is not an environment variable or a JVM system property. Do not pass secret passwords/tokens on the CLI where they could appear in process listings, shell history, or CI logs.

### 6.2. Default arguments in `run`

If you need to set default application args on the `run` task:

~~~kotlin
import org.gradle.api.tasks.JavaExec

tasks.named<JavaExec>("run") {
    args("DefaultUser")
}
~~~

This is an **optional configuration snippet**. `args(...)` sets program arguments; it differs from `applicationDefaultJvmArgs`, which are JVM arguments. When running with `--args`, Gradle sets the argument list from the CLI; do not rely on assuming both lists will always merge the way you expect.

### 6.3. `-P` does not automatically reach the program

The command:

~~~bash
./gradlew -Pprofile=qa run
~~~

creates Gradle project property `profile`. It **does not automatically** make Java's `System.getProperty("profile")` return `qa`. To pass values from Gradle into `JavaExec`, explicitly configure property mapping or use application arguments/environment/runtime config as appropriate.

## 7. `applicationDefaultJvmArgs`: shared configuration for `run` and start scripts

In the demo:

~~~kotlin
application {
    applicationDefaultJvmArgs = listOf("-Ddemo.mode=development")
}
~~~

Benefit: these options apply to **the `run` task** and are also embedded into **generated start scripts**. Thus the same Java `Main`, whether invoked via `run` or via the launcher in `installDist`, can read `demo.mode=development`.

| Option | Example | Effect |
| --- | --- | --- |
| Java system property | `-Ddemo.mode=development` | `System.getProperty` |
| Maximum heap limit | `-Xmx512m` | Application JVM memory |
| Java assertions | `-ea` | Enables assertions |
| Module access | `--add-opens=...` | Java Module System when genuinely required |

**Do not put API tokens, database passwords, or private keys** into `applicationDefaultJvmArgs`: they can end up baked into generated start scripts and distribution artifacts, as well as exposed via process listings/logs. Supply secrets from a properly scoped secret store/runtime environment.

### 7.1. Configuring only the `run` task

~~~kotlin
import org.gradle.api.tasks.JavaExec

tasks.named<JavaExec>("run") {
    systemProperty("demo.runOnly", "yes")
    maxHeapSize = "512m"
}
~~~

This snippet configures only the `run` task and does not alter generated launcher scripts with those values. If launcher scripts should also receive JVM defaults, use `applicationDefaultJvmArgs`.

Passing environment variables to `run` alone:

~~~kotlin
tasks.named<JavaExec>("run") {
    environment("APP_PROFILE", "local")
}
~~~

In Java, read via `System.getenv("APP_PROFILE")`, **not** `System.getProperty("APP_PROFILE")`. Generated launchers run in another process and inherit the environment where they are invoked; `environment(...)` on `run` is not packaged into launcher defaults.

## 8. Java toolchain: Gradle JVM vs. application JVM

A machine can run Gradle on JDK A while compiling/running the application on JDK B configured via toolchain.

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

Application/`JavaExec` integrates with the Java plugin's toolchain model. Therefore, do not inspect `JAVA_HOME` alone and conclude `run` will definitely use that JDK. When toolchains are used, the launcher can be a different JDK.

The command:

~~~bash
./gradlew --version
~~~

shows the version/JVM of the Gradle runtime. When you need to check which Java runs **inside the application process**, temporarily print:

~~~java
System.out.println(System.getProperty("java.version"));
System.out.println(System.getProperty("java.home"));
~~~

This is a debugging snippet, **not part of the fixed stdout** of the section 3 demo because versions and JVM paths depend on the environment.

### 8.1. `options.release` and runtime version

`options.release.set(17)` constrains the target API/bytecode of `JavaCompile`. It does not allow running Java 17 bytecode on JVM 11. If you see `UnsupportedClassVersionError`, check the process launcher and class file version instead of randomly editing `mainClass`.

If Gradle reports no matching toolchain, install/provision a valid Java 17 or configure toolchain downloads per organizational policy. `javaLauncher` is a property on `JavaExec` when a separate launcher is needed, though for foundational builds using a consistent toolchain model is best.

## 9. Running from a distribution: `installDist` and `distZip`

`run` is convenient during development. When delivering the program to users **without Gradle**, the Application plugin builds a standard distribution containing:

- Start scripts for Unix/macOS and Windows.
- The application JAR.
- Runtime dependency JARs in the `lib` directory.
- Extra files from `src/dist` and distribution CopySpecs.

With the demo's `rootProject.name="hello-gradle-app"`, `version="1.0.0"`, and `applicationName="hello-cli"`, default outputs typically look like:

~~~text
build/
├── libs/
│   └── hello-gradle-app-1.0.0.jar
├── install/
│   └── hello-cli/
│       ├── bin/
│       │   ├── hello-cli
│       │   └── hello-cli.bat
│       └── lib/
│           └── hello-gradle-app-1.0.0.jar
└── distributions/
    ├── hello-cli-1.0.0.zip
    └── hello-cli-1.0.0.tar
~~~

This is the **expected layout when running the relevant tasks**, not files automatically created by `run` alone. Depending on Gradle version and distribution/archive naming settings, names/paths can be customized.

### 9.1. `installDist`

Linux/macOS:

~~~bash
./gradlew installDist
./build/install/hello-cli/bin/hello-cli Lan --upper
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat installDist
.\build\install\hello-cli\bin\hello-cli.bat Lan --upper
~~~

Output from Main:

~~~text
Hello, LAN!
Mode: development
Arguments: 2
~~~

The generated launcher handles JVM options and classpath based on the distribution `lib`. The target machine needs a **compatible Java runtime**; the Application plugin does not bundle a JRE/JDK by default.

### 9.2. `distZip` and `distTar`

~~~bash
./gradlew distZip
./gradlew distTar
~~~

These archives package the application and launch scripts. Users normally extract them and run the OS-appropriate script. Unlike running a single fat JAR directly, a standard distribution keeps dependencies as separate files inside `lib`.

To build both archives via the model, use `assembleDist` or lifecycle `assemble`/`build` as appropriate; these tasks are wired into the distribution model, while `run` does not need to build ZIPs/TARs.

### 9.3. `src/dist` and accompanying documentation

You can place:

~~~text
src/dist/
├── README.txt
└── conf/
    └── example.properties
~~~

to include them in the distribution root. Add only **non-sensitive sample configs**; never package production secrets.

When adding files generated by another task, use the distribution `CopySpec` and an output provider instead of hardcoding an uncreated file path. Gradle can infer the producer task dependency when a `FileCollection`/`TaskProvider` is wired properly.

### 9.4. Launcher name vs. JAR name

`applicationName="hello-cli"` controls launch script names and distribution identity; `rootProject.name="hello-gradle-app"` and `version` normally affect the JAR filename. Do not rename Java packages or classes just to change launcher filenames.

## 10. Groovy DSL equivalent

If a project uses `build.gradle`, an equivalent build script to the demo is:

~~~groovy
plugins {
    id 'application'
}

group = 'com.example'
version = '1.0.0'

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
    mainClass = 'com.example.hello.Main'
    applicationName = 'hello-cli'
    applicationDefaultJvmArgs = ['-Ddemo.mode=development']
}
~~~

This is a **replacement** for `build.gradle.kts`; do not place both DSL scripts in the same root expecting to "double" plugins.

Configuring `run` in Groovy:

~~~groovy
tasks.named('run', JavaExec) {
    systemProperty 'demo.runOnly', 'yes'
    maxHeapSize = '512m'
}
~~~

Kotlin DSL uses `mainClass.set("...")` and `tasks.named<JavaExec>("run")`; Groovy DSL typically uses `mainClass = '...'` and closures. Both syntaxes share the same goal, though they are not verbatim interchangeable.

## 11. Multi-module application: running the right project

Suppose:

~~~text
workspace/
├── settings.gradle.kts
├── core/
│   └── build.gradle.kts
└── app/
    └── build.gradle.kts
~~~

`settings.gradle.kts`:

~~~kotlin
rootProject.name = "workspace"
include(":core", ":app")
~~~

`core/build.gradle.kts`:

~~~kotlin
plugins {
    id("java-library")
}
~~~

`app/build.gradle.kts`:

~~~kotlin
plugins {
    application
}

dependencies {
    implementation(project(":core"))
}

application {
    mainClass.set("com.example.app.Main")
}
~~~

This is a **snippet outline**; to run for real, create code for `com.example.app.Main` and classes in `core` when used. Command from root:

~~~bash
./gradlew :app:run
~~~

With program arguments:

~~~bash
./gradlew :app:run --args="Lan --upper"
~~~

The `:app:run` task path eliminates ambiguity over which project owns the task. The Application plugin belongs on `:app`, not necessarily on root or `:core`. `:app`'s runtime classpath includes outputs and dependencies from `:core` when the project dependency is declared properly.

## 12. Modular Java application: `mainModule` and `mainClass`

If a project uses the Java Module System (JPMS), declare the module name in addition to the main class name.

Example descriptor added to the demo:

**`src/main/java/module-info.java`:**

~~~java
module com.example.hello {
}
~~~

Configuration:

~~~kotlin
application {
    mainModule.set("com.example.hello")
    mainClass.set("com.example.hello.Main")
}
~~~

This is a **modular variant** of the demo. Add `mainModule` only if an actual valid module descriptor exists; in a typical classpath-only project, `mainClass` alone is enough. The Java module name must match the descriptor, while `mainClass` is the fully qualified class name.

With modular/non-modular dependencies, the module path can run into issues with exported packages, required modules, or reflection. Do not try to fix those by removing `mainClass`; distinguish module resolution errors from entry point errors.

## 13. Debugging the program with `--debug-jvm`

Because `run` is a `JavaExec`, Gradle provides the option:

~~~bash
./gradlew run --debug-jvm
~~~

Windows:

~~~powershell
.\gradlew.bat run --debug-jvm
~~~

In the default configuration, the Java process usually **waits for a debugger connection** on port **5005**. Basic steps:

1. Invoke `run --debug-jvm` in a local terminal.
2. In your IDE, create a Remote JVM Debug configuration pointing to the host/port printed in the log.
3. Set a breakpoint inside Java `Main.main`.
4. Attach so the JVM resumes, then debug.
5. Disconnect the session when done.

**Distinctions:**

- `--debug-jvm`: enables the Java remote debugger on the child JVM.
- `--debug`: increases Gradle's own logging verbosity.
- `--stacktrace`: prints error stack traces for Gradle tasks/builds.
- `--info`: adds build, resolution, and task execution details.

Do not expose debug ports to untrusted networks; JVM debugging grants powerful inspection and control over the process.

### 13.1. Custom `debugOptions`

~~~kotlin
import org.gradle.api.tasks.JavaExec

tasks.named<JavaExec>("run") {
    debugOptions {
        enabled.set(true)
        port.set(5006)
        server.set(true)
        suspend.set(false)
    }
}
~~~

**Optional snippet**, not part of the base demo. Enabling debug on every `run` is unsuitable for CI/production. `suspend=false` starts the JVM immediately, so early breakpoints might be missed before a debugger attaches.

## 14. `stdin`: programs that read interactive input

`JavaExec` provides an **empty input stream** to the application by default. If Java `main` calls `Scanner(System.in)` expecting interaction, it may hit EOF instead of waiting for terminal keystrokes.

For local runs you can forward `stdin`:

~~~kotlin
import org.gradle.api.tasks.JavaExec

tasks.named<JavaExec>("run") {
    standardInput = System.`in`
}
~~~

This is a **standalone configuration snippet**; `System.`in`` uses Kotlin backticks to access the Java field named `in` (since `in` is a Kotlin keyword). Using it requires a real program that reads `stdin`.

Some IDE/CI environments and Configuration Cache have limitations around forwarding process `stdin`. If an application is designed for sustained interactive input, you can run the **generated launcher** after `installDist` in a terminal instead of relying on a Gradle task. Never store passwords in source files to simulate interactive input.

## 15. `workingDir`, resources, and configuration files

The default working directory of `JavaExec` is typically the **project directory** owning the `run` task. In a multi-project build, `:app:run` normally resolves relative paths from the `app` directory, not the root.

Java:

~~~java
var path = java.nio.file.Path.of("config/local.properties");
System.out.println(path.toAbsolutePath());
~~~

This is an **environment-dependent illustrative snippet**, not fixed output of the section 3 demo.

If you want to specify a working directory that actually exists:

~~~kotlin
tasks.named<JavaExec>("run") {
    workingDir = layout.projectDirectory.dir("local-data").asFile
}
~~~

**However:** changing `workingDir` does not automatically make generated start scripts find configs at the same relative path. Application design should separate:

- **Classpath resources:** placed in `src/main/resources`, read with `ClassLoader` or `Class.getResourceAsStream`.
- **User-supplied runtime config:** explicit path/environment/arguments.
- **Writable data:** a dedicated runtime directory, never written inside the JAR or source tree.
- **Distribution extras:** templates under `src/dist`, containing no credentials.

Example snippet reading a classpath resource:

~~~java
try (var input = Main.class.getResourceAsStream("/banner.txt")) {
    if (input == null) {
        throw new IllegalStateException("banner.txt is missing");
    }
    String banner = new String(
            input.readAllBytes(),
            java.nio.charset.StandardCharsets.UTF_8
    );
    System.out.println(banner);
}
~~~

This snippet is **not standalone**: it needs `src/main/resources/banner.txt` and a method handling or declaring `IOException`. It illustrates the right way to read resources, rather than replacing `Main` in the demo without adding exception handling.

## 16. Application scripts and runtime JVM options

Generated start scripts are named according to `applicationName`, e.g., `hello-cli` and `hello-cli.bat`. Beyond the default JVM arguments configured in the build, they read an app-specific environment variable:

~~~text
<APPLICATION_NAME>_OPTS
~~~

The application name is uppercased, with non-alphanumeric characters turned into underscores. For `hello-cli`, the name is `HELLO_CLI_OPTS`.

Linux/macOS:

~~~bash
HELLO_CLI_OPTS="-Xmx512m -Ddemo.flag=1" \
  ./build/install/hello-cli/bin/hello-cli
~~~

PowerShell:

~~~powershell
$env:HELLO_CLI_OPTS = "-Xmx512m -Ddemo.flag=1"
.\build\install\hello-cli\bin\hello-cli.bat
~~~

This configures the generated **launcher**, without directly affecting `./gradlew run`. Never place sensitive secrets in JVM options or published scripts.

You can change the script folder inside the distribution:

~~~kotlin
application {
    executableDir = "scripts"
}
~~~

Scripts then appear under `scripts` instead of `bin` in the distribution; Java class names remain unchanged.

## 17. Common errors and troubleshooting

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `Task 'run' not found` | Missing `application` plugin in the invoked module | Apply plugin to the right project; use `:app:run` |
| Missing main class declaration | `application.mainClass` not set | Set fully qualified class name |
| `Could not find or load main class` | Wrong package/name or classpath | Check `package`, `src/main/java`, `mainClass` |
| `Main method not found` | `main` signature invalid for Java launcher | `public static void main(String[] args)` |
| `No matching toolchains found` | JDK 17 missing/misprovisioned | Check Java toolchains and JDK installation |
| `UnsupportedClassVersionError` | Runtime JVM older than bytecode | Use compatible runtime/toolchain |
| `NoClassDefFoundError` | Missing runtime dependency or binary mismatch | Check `runtimeClasspath` and dependency scopes |
| Program ignores arguments | Missing `--args` or bad quoting | Check CLI syntax and print `args.length` |
| Mode prints `unset` | Used Gradle `-P` instead of JVM `-D` | Supply property via `applicationDefaultJvmArgs`/`JavaExec` |
| Application hits EOF reading input | Empty `standardInput` in `JavaExec` | Forward `stdin` or use generated launcher |
| `java -jar` says no main manifest attribute | JAR lacks `Main-Class` | Use launcher or configure manifest |
| `java -jar` runs yet misses dependencies | JAR is not a fat JAR | Use distribution `lib`/proper classpath |
| Launcher works in IDE, fails after install | Different `workingDir`/JDK/resources/runtime libs | Smoke-test `installDist`/script |
| `run` never finishes | Long-running server or waiting for debugger | Check lifecycle and `--debug-jvm` |
| `--debug` does not pause at breakpoint | Confused Gradle logging with JVM debugger | Use `--debug-jvm` |
| Application heap differs from Gradle daemon heap | Misconfigured `org.gradle.jvmargs` | Configure the app's JVM options |
| `distZip` missing sample config file | File outside `src/dist` or wrong CopySpec | Check distribution contents |

### 17.1. Quick debugging workflow

1. Run `./gradlew tasks` and `./gradlew help --task run` on the target project.
2. Verify the fully qualified class in `application.mainClass`.
3. Verify `compileJava`/`classes` succeed.
4. Check `./gradlew --version` and the launcher/toolchain used by `run`.
5. Inspect `--args`, JVM properties, environment, and working directory.
6. For library errors, run `./gradlew dependencies --configuration runtimeClasspath` on the application project.
7. If errors occur after packaging, inspect `build/install/<name>/lib` and generated start scripts.
8. Re-run both `run` and `installDist`/launcher to confirm the exact scenario.

Not every error is fixed by editing `mainClass`. In particular, 401/403/PKIX or Maven dependency resolution issues are repository/proxy/TLS problems, not Java main method problems.

## 18. `run` in CI and real-world projects

`run` is great for **development** and quick-exiting CLI smoke tests; it is not a deployment manager.

- For long-running server applications, `run` blocks the terminal; in CI, use timeouts/lifecycles or proper deployment tooling.
- For distributable CLIs, build the distribution and test the generated scripts outside Gradle.
- For secrets, inject them at runtime from a secret manager with least privilege; never commit passwords to build scripts, `applicationDefaultJvmArgs`, or `src/dist`.
- For apps with external dependencies, enforce repository policies, dependency locking/verification, and clean `runtimeClasspath`.
- With multiple projects, task path `:app:run` clearly identifies the entry-point module.
- For cross-OS releases, verify Unix script permissions and Windows batch scripts in target environments; a compatible Java runtime must still be installed.
- For reproducibility, avoid embedding build timestamps or arbitrary absolute workspace paths into JARs/distributions.

Example verification script on Unix-like systems:

~~~bash
./gradlew clean test
./gradlew installDist
./build/install/hello-cli/bin/hello-cli Lan --upper
./gradlew distZip
~~~

This is a demo workflow; if the project has no test sources, `test` reports `NO-SOURCE`, which does not mean it is thoroughly tested. Real CI needs unit tests for business logic and integration smoke tests.

## 19. Practice exercises with answers

**Exercise 1.** You have a library without a `main` method; should you apply `application` to every module?  
**Answer:** No; `java-library` is better suited for library modules.

**Exercise 2.** Class `com.acme.tools.Start` has `public static void main(String[] args)`. Value for `mainClass`?  
**Answer:** `"com.acme.tools.Start"`.

**Exercise 3.** Want to run a single project from the shell using the Gradle Wrapper?  
**Answer:** `./gradlew run` on Unix-like systems, `.\gradlew.bat run` in PowerShell.

**Exercise 4.** With the example `run --args="Lan --upper"`, what are the first two output lines?  
**Answer:** `Hello, LAN!` and `Mode: development`.

**Exercise 5.** Why does the demo without arguments print `Arguments: 0`?  
**Answer:** `main` receives an empty `String[] args` array when `--args` is omitted.

**Exercise 6.** Where does `applicationDefaultJvmArgs` pass `-Ddemo.mode=development`?  
**Answer:** To the JVM of `run` and generated start scripts.

**Exercise 7.** Does `./gradlew -Pprofile=qa run` automatically make `System.getProperty("profile")` equal `"qa"`?  
**Answer:** No; `-P` sets a Gradle project property.

**Exercise 8.** Does the Application plugin automatically create `run` and `installDist`?  
**Answer:** Yes; `run` is of type `JavaExec`, and distribution tasks come from the applied Distribution plugin.

**Exercise 9.** Do you need to run `jar` before `run` to populate the classpath?  
**Answer:** No; `run` uses the `main` source set's runtime classpath.

**Exercise 10.** A multi-module project has the app in `:cli`; how do you invoke the task from root?  
**Answer:** `./gradlew :cli:run`.

**Exercise 11.** Want to build a runnable directory outside Gradle on a machine with a Java runtime?  
**Answer:** `./gradlew installDist`, then execute the script in `build/install/.../bin`.

**Exercise 12.** `java -jar` complains about missing `Main-Class` even though `application.mainClass` is set. Why?  
**Answer:** The `application` extension and the JAR manifest are two separate mechanisms.

**Exercise 13.** A JAR has `Main-Class` set, yet fails at runtime missing an external dependency. Is adding the manifest attribute enough?  
**Answer:** No; you need a proper runtime classpath or a packaging strategy that bundles dependencies.

**Exercise 14.** Want to debug `main` with IDE breakpoints?  
**Answer:** `./gradlew run --debug-jvm`, then attach Remote JVM Debug to the reported port (typically 5005).

**Exercise 15.** The program needs to read `stdin`, yet Gradle `run` gets EOF. Solution?  
**Answer:** Configure `standardInput` on `JavaExec` or run the generated launcher in an interactive terminal.

**Exercise 16.** Gradle Daemon runs on JDK 21, code targets Java toolchain 17. Can `run` use JDK 17?  
**Answer:** Yes, when the launcher is configured via toolchain and a matching JDK is present/provisionable.

**Exercise 17.** Does `applicationName="hello-cli"` change package `com.example.hello`?  
**Answer:** No; launcher/distribution identity is separate from the Java entry point.

**Exercise 18.** Why shouldn't you put an API token into `applicationDefaultJvmArgs`?  
**Answer:** The option can end up inside generated scripts, process logs, or published artifacts.

**Exercise 19.** `:app:run` succeeds, yet the launch script after `installDist` fails. What should you inspect?  
**Answer:** Runtime JDK, working directory, resources, generated scripts, the `lib` directory, and JVM/env args.

**Exercise 20.** Difference between `run` and `distZip`?  
**Answer:** `run` starts a Java process; `distZip` builds a ZIP distribution for transfer/installation.

## 20. Checklist and references

Before handing off a Gradle Java application:

- [ ] `application` applied on the proper executable module.
- [ ] `mainClass` is the fully qualified class containing `main`.
- [ ] Source paths/packages are correct and Java 17 toolchain is usable.
- [ ] `./gradlew -q run` produces verifiable output.
- [ ] `--args` is parsed properly and handles missing arguments.
- [ ] `applicationDefaultJvmArgs` contains no secrets.
- [ ] Program args, JVM args, Gradle `-P`, and environment variables are clearly distinguished.
- [ ] `runtimeClasspath` contains all required dependencies.
- [ ] `installDist` and generated start scripts run cleanly outside Gradle.
- [ ] Plain `jar` is not mistaken for a fat JAR.
- [ ] If using Java Module System, `mainModule` matches a real descriptor.
- [ ] JVM debug port is never exposed to untrusted networks.
- [ ] Distribution has smoke tests and real application testing.

Official documentation:

- [Gradle — The Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `--args`, `mainClass`, default JVM args, and distributions.
- [Gradle — JavaApplication DSL](https://docs.gradle.org/current/dsl/org.gradle.api.plugins.JavaApplication.html): `applicationName`, `mainModule`, `executableDir`, `applicationDistribution`.
- [Gradle — JavaExec DSL](https://docs.gradle.org/current/dsl/org.gradle.api.tasks.JavaExec.html): classpath, args, environment, working directory, stdin, and debugging.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html): source sets, `runtimeClasspath`, and lifecycle tasks.
- [Gradle — Distribution Plugin](https://docs.gradle.org/current/userguide/distribution_plugin.html): `installDist`, archive layout, and CopySpec.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): compiler/JVM launcher configuration.
- [Gradle — Java Module System](https://docs.gradle.org/current/userguide/java_library_plugin.html#sec:java_library_modular): module descriptors and module path.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): task paths, CLI flags, and debugging.

**Conclusion:** The Application plugin connects the **Java `mainClass` entry point** with the `run` task and packaging model. `run` uses `JavaExec` with `main.runtimeClasspath` to launch a child JVM; `--args` passes application arguments, `applicationDefaultJvmArgs` supplies JVM defaults shared by `run` and generated launchers, and `installDist`/`distZip` build distributions. Understanding these boundaries avoids classpath mistakes, `java -jar` confusion, missing dependencies, and mismatches between development and production.
