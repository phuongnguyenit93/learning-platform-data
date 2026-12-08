# Application Distribution, Start Scripts, `installDist`, and `distZip` in Gradle

## 1. Why a Single JAR File Is Rarely a Ready-to-Deliver Application

A Java project may compile cleanly, run through Gradle, and emit a `.jar` file. Yet when handing that JAR to someone on another machine, users still need to know:

- Which **`main` class** should run, and which Java runtime must be present?
- Where are the **runtime dependency JARs**, and are they compatible?
- How must the classpath and JVM options be configured?
- Which commands launch the app on Linux/macOS versus Windows?
- Where are supporting files (guides, licenses, sample configs) shipped with the release?
- How do you package everything into a **ZIP/TAR archive with a predictable layout** for distribution and CI verification?

Gradle's **Application plugin** solves a major part of this problem by producing a runnable JVM application distribution containing **launcher scripts, the application JAR, runtime dependencies, and extra documentation/files**. The key tasks are `run`, `startScripts`, `installDist`, `distZip`, `distTar`, and `assembleDist`.

**An application distribution** does not mean bundling a Java runtime inside the ZIP, nor does it produce a native executable by default. A standard Application plugin distribution requires a compatible JVM on the target machine to execute the scripts.

### 1.1. Distinguishing Key Concepts

| Concept | Primary output | When to use |
| --- | --- | --- |
| `jar` | JAR holding the project's bytecode and resources | Library or application component |
| `run` | Runs the app immediately inside Gradle via `JavaExec` | Fast local development/testing |
| `startScripts` | Generates Unix and Windows launchers | Preparing execution scripts prior to packaging |
| `installDist` | Builds an unpacked distribution directory | Smoke-testing the installed layout, local staging |
| `distZip` | Builds a ZIP archive containing the distribution | Delivering artifacts to users/CI/deployment |
| `distTar` | Builds a TAR archive containing the distribution | TAR-based distribution workflows |
| `assembleDist` | Requests both ZIP and TAR for the main distribution | Producing both formats in one command |
| `assemble` | Lifecycle task building configured artifacts, typically including distribution archives | Assembling multiple outputs |
| `build` | Lifecycle task combining packaging and verification per applied plugins | Full aggregate build |
| `check` | Lifecycle task focused on verification | Running tests/checks without intentionally creating all archives |

A JAR can be used by both `distZip` and `installDist`, yet **not every JAR can run on its own via `java -jar`**. Having `Main-Class` in the manifest and resolving all runtime dependencies are separate concerns. The Application plugin's launcher scripts set up both the entry point and the classpath for the distribution.

## 2. How the Application Plugin Combines the Java and Distribution Plugins

Applying the Application plugin in Kotlin DSL:

```kotlin
plugins {
    application
}

application {
    mainClass.set("demo.Main")
}
```

Equivalent Groovy DSL:

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.Main'
}
```

The Application plugin automatically applies the **Java plugin** and the **Distribution plugin**, giving the build standard Java source sets along with distribution packaging tasks.

`mainClass` is the required entry-point setting: the name of the class with `public static void main(String[] args)` (or an entry point supported by Java/Gradle per the configuration).

Java 17 class example:

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Hello, Gradle!");
    }
}
```

A class in `package demo` must reside at `src/main/java/demo/Main.java` with fully qualified class name `demo.Main`. Setting `mainClass.set("Main")` when the source declares `package demo;` will fail at launch because the class cannot be found.

### 2.1. What the Application Plugin Configures Automatically

Under a standard Java layout:

- `src/main/java`: Java source files of the application.
- `src/main/resources`: resources placed on the application's classpath.
- `src/test/java` and `src/test/resources`: test sources and resources.
- `src/dist`: extra files copied into the **root of the distribution** by the Application/Distribution plugins.
- `lib` inside the distribution: the application JAR and runtime dependency JARs.
- `bin` inside the distribution: Unix and Windows start scripts.

An application may use custom source sets, the Java Module System, or additional plugins; in those cases, distribution contents and classpath/module path depend on the actual configuration. This lesson uses a **traditional classpath application** first to cover the core mechanics.

## 3. Anatomy of an Application Distribution

For a project named `distribution-demo` with version `1.0.0`, the ZIP usually has a layout like:

```text
distribution-demo-1.0.0/
├── bin/
│   ├── distribution-demo
│   └── distribution-demo.bat
├── lib/
│   ├── distribution-demo-1.0.0.jar
│   └── commons-lang3-3.14.0.jar
├── README.txt
└── conf/
    └── example.properties
```

Meaning:

- `bin/distribution-demo`: launch script for Unix-like systems (Linux/macOS).
- `bin/distribution-demo.bat`: batch launch script for Windows.
- `lib/distribution-demo-1.0.0.jar`: JAR holding the application's classes and resources.
- `lib/commons-lang3-3.14.0.jar`: external runtime dependency in this example.
- `README.txt` and `conf/example.properties`: static files copied from the project's `src/dist`.

This is an **illustrative diagram for the project built in section 7**, not an exhaustive listing for every distribution. When more runtime dependencies are added, `lib` will contain more JARs. Archive and script names depend on `project.name`, `project.version`, `applicationName`, and distribution customizations.

### 3.1. Source Resources vs. Distribution Files

| Source | Typical destination | Role |
| --- | --- | --- |
| `src/main/java` | Classes inside application JAR | Executable code |
| `src/main/resources` | Resources inside application JAR | Data loaded from Java classpath |
| `src/dist/README.txt` | `README.txt` at distribution root | Install/run instructions |
| `src/dist/conf/example.properties` | `conf/example.properties` at distribution root | Sample config outside the JAR |
| `implementation(...)`/`runtimeOnly(...)` | Matching JARs in `lib` when needed at runtime | Runtime libraries |
| `src/test/java`/`testImplementation(...)` | Separate test outputs/classpath | Excluded from main distribution by default |

A file at `src/dist/conf/example.properties` **does not automatically appear on the Java classpath**. For the program to read it, you must design explicit filesystem path handling or a config-file selection mechanism. In this example, it is a sample config file for operators and is not loaded automatically by the program.

### 3.2. Distributions Do Not Bundle a JRE/JDK by Default

Even if a project configures:

```kotlin
java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}
```

that **selects the JDK used by the build's Java tasks**; it does not bundle a JVM 17 inside the ZIP. Users still need a compatible runtime on the target machine, or the project must adopt an additional solution such as `jlink`/`jpackage`, a container image, or a runtime-image tool based on requirements.

## 4. Key Tasks and Task Dependencies

With the Application plugin, typical tasks include:

| Task | Task type | Notable dependencies / intent | Output |
| --- | --- | --- | --- |
| `run` | `JavaExec` | Needs main source set classes | Runs a Java process |
| `startScripts` | `CreateStartScripts` | Needs app metadata/classpath, usually wired to `jar` | Generates Unix/Windows launchers |
| `installDist` | `Sync` | Needs application JAR and start scripts | Unpacked installed distribution directory |
| `distZip` | `Zip` | Needs application JAR and start scripts | ZIP of the main distribution |
| `distTar` | `Tar` | Needs application JAR and start scripts | TAR of the main distribution |
| `assembleDist` | Lifecycle task | Depends on `distZip` and `distTar` | Both archives |
| `assemble` | Lifecycle task | Includes distribution archives wired by Distribution plugin | Configured artifacts |
| `build` | Lifecycle task | Typically requires `assemble` and `check` | Build + verification |

Model:

```text
                  Java source + resources
                             |
                             v
                   compileJava / classes
                             |
                +------------+-------------+
                |                          |
                v                          v
               run                        jar
                                           |
                                           v
                                      startScripts
                                           |
                      +--------------------+-------------------+
                      |                    |                   |
                      v                    v                   v
                  installDist            distZip             distTar
                                           \                  /
                                            \                /
                                             v              v
                                               assembleDist
```

This is a **conceptual diagram**, not a rigid execution sequence for every build: Gradle derives dependencies from plugins and may execute independent branches in parallel. If a task is `UP-TO-DATE` or `FROM-CACHE`, Gradle skips re-running its actions as long as outputs remain valid.

### 4.1. `run` Is Not `installDist`

`./gradlew run` is a fast way to run from Gradle using build-managed outputs/classes and runtime classpath. It **does not need** to create a ZIP or install a distribution.

`./gradlew installDist` builds **an unpacked distribution directory mirroring what users receive**, including scripts and dependency JARs. You then execute **the script inside the install directory** to verify the actual distribution.

Always test both when packaging an application: succeeding with `run` does not prove the archive is valid (for example, missing runtime JARs or misplaced extra files).

### 4.2. `distZip` Differs from `distTar` in Archive Format

`distZip` creates a ZIP, convenient for cross-platform sharing. `distTar` creates a TAR, commonly used in Unix tooling workflows. Both draw content from the same main distribution specification, so conceptually they carry the same scripts, libs, and extra files, though archive metadata, file permissions, extraction rules, and tooling can differ.

Do not assume `distZip` and `distTar` produce **the same file with two extensions**; they are two separate archive artifacts with distinct formats and metadata.

### 4.3. `assembleDist` and `assemble`

`assembleDist` is created by the Distribution plugin to group `distZip` and `distTar` for the main distribution. `assemble` is the build's lifecycle task, and the Distribution plugin wires distribution archive tasks into it. Consequently, on a typical Java Application build, running:

```bash
./gradlew assemble
```

can create **both ZIP and TAR**, not just the application JAR. If CI only wants a ZIP to upload, invoke `distZip` directly instead of running `assemble` and having to filter artifacts afterward.

Conversely, `check` runs verification tasks without intentionally requiring all distribution archives to be built; you can cleanly separate test jobs from packaging jobs.

## 5. How Generated Start Scripts Work

The `startScripts` task generates two launcher scripts for the application. They locate the application home / distribution layout, construct the classpath from the app JAR and libraries under `lib`, and invoke the JVM with the configured main class.

This is why you can ship **the entire distribution directory** to another machine and run the script without installing Gradle there.

### 5.1. Unix Launcher and Windows Launcher

Example invocations after `installDist`:

```bash
./build/install/distribution-demo/bin/distribution-demo gradle
```

Windows PowerShell:

```powershell
.\build\install\distribution-demo\bin\distribution-demo.bat gradle
```

The two scripts are generated for their respective operating systems; they are not Java source code. They configure the classpath, JVM options, command-line arguments, and relative `APP_HOME` paths.

If you copy only `bin/distribution-demo` while leaving behind the `lib` directory, the application will fail to find the main class or libraries. **Keep the relative `bin` and `lib` structure intact** when distributing.

### 5.2. `applicationDefaultJvmArgs` and `JAVA_OPTS`

Configuration:

```kotlin
application {
    mainClass.set("demo.Main")
    applicationDefaultJvmArgs = listOf("-Ddemo.channel=demo")
}
```

`applicationDefaultJvmArgs` supplies JVM options to both **`run` and the generated start scripts**. In this example, the application can read:

```java
String channel = System.getProperty("demo.channel", "unset");
```

The scripts also support passing extra JVM options at runtime, such as via `JAVA_OPTS` or an application-named environment variable. Those variables supply **JVM flags**, distinct from **application arguments** passed after the script name.

### 5.3. Application-Specific Environment Variable

The Application plugin supports an environment variable named **`<APPLICATION_NAME>_OPTS`** (application name uppercased, with non-alphanumeric characters replaced by `_`). For application name `distribution-demo`, the variable is:

```text
DISTRIBUTION_DEMO_OPTS
```

Linux/macOS example:

```bash
export DISTRIBUTION_DEMO_OPTS="-Xmx512m"
./build/install/distribution-demo/bin/distribution-demo gradle
```

Adding `-Xmx512m` adjusts the JVM heap limit rather than becoming `args[0]` in `Main.main`. These options append to the script's default options.

**Security:** avoid passing passwords or tokens via JVM `-Dsecret=...`, `JAVA_OPTS`, or the command line whenever unnecessary; they can leak through process listings, logs, crash dumps, or the generated script itself. For secrets, use controlled runtime injection or a secret manager.

### 5.4. `--args` Is Only for `run`

When running via Gradle:

```bash
./gradlew run --args="gradle"
```

`--args` is an option on the `run`/`JavaExec` task for passing **application arguments**.

When running the installed script:

```bash
./build/install/distribution-demo/bin/distribution-demo gradle
```

pass `gradle` directly to the launcher—**do not** write `--args="gradle"` unless the application itself defines an option with that name.

### 5.5. Deep Template Customization Requires Testing Both Operating Systems

`CreateStartScripts` supports customizing scripts and script generators/templates. This is a powerful extension point, yet it is easy to introduce bugs with quoting, spaces in paths, Windows batch escaping, and classpath construction.

Start with the default scripts and customize only when genuinely needed. If overriding templates, always test on both Unix and Windows, including arguments with spaces, install directories containing spaces, and JVM options on target hosts.

## 6. Files Outside the JAR: `src/dist` and `distributions { main { contents { ... } } }`

The Application plugin creates a distribution named **`main`**. Files in `src/dist` are placed at the **root of the distribution**, rather than automatically becoming classpath resources.

Example:

```text
src/dist/
├── README.txt
└── conf/
    └── example.properties
```

After `installDist`:

```text
build/install/distribution-demo/
├── README.txt
└── conf/example.properties
```

alongside `bin` and `lib`.

### 6.1. Customizing via the Main Distribution's `CopySpec`

Kotlin DSL illustration:

```kotlin
distributions {
    main {
        contents {
            from("legal") {
                into("legal")
            }
        }
    }
}
```

When a `legal` directory exists in the project, its contents are copied into `legal` at the distribution root. This block belongs inside `build.gradle.kts` of a project applying `application`.

Equivalent Groovy DSL:

```groovy
distributions {
    main {
        contents {
            from('legal') {
                into 'legal'
            }
        }
    }
}
```

You do not need `from("src/dist")` to re-add its contents when the Application plugin already configures that directory. Never add the same file twice and try to "patch" it with `duplicatesStrategy = INCLUDE` arbitrarily: ZIP archives can end up with duplicate entries, causing unpredictable behavior for consumers.

### 6.2. Data Produced by Another Task

You can add generated documentation to the distribution if task dependencies and outputs are modeled properly, e.g., in Kotlin DSL:

```kotlin
val generateInfo = tasks.register("generateInfo") {
    val outputDir = layout.buildDirectory.dir("generated-distribution-info")
    outputs.dir(outputDir)

    doLast {
        val directory = outputDir.get().asFile
        directory.mkdirs()
        directory.resolve("build-info.txt").writeText("Distribution example")
    }
}

distributions {
    main {
        contents {
            from(generateInfo) {
                into("docs")
            }
        }
    }
}
```

When `from(taskProvider)` is passed to a Gradle `CopySpec` for a task with output files, Gradle automatically wires the dependency to the producer task so archiving/installing receives the generated data. In production builds, define a typed task with proper input/output annotations; this is just a brief example of the producer task → distribution content relationship.

**Never** write files directly into `src/dist` from undeclared actions expecting Gradle to always detect changes. For generated content, write under `build/` and connect outputs via providers/tasks.

## 7. Complete Java 17 Example: From `run` to a Distributable ZIP

Now let us build an application with a real external dependency (`commons-lang3`), a JUnit 5 test, a default JVM option, and two extra distribution files. Goals:

- Both `run` and generated scripts execute `demo.Main`.
- The application JAR and `commons-lang3` reside in `lib`.
- `README.txt` and `conf/example.properties` appear at the distribution root.
- `installDist` lets us test the unpacked distribution.
- `distZip` produces an archive structured like a deliverable product.
- `check` runs real tests so CI can gate artifact uploads.

### 7.1. Directory Tree

```text
distribution-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── src/
│   ├── main/
│   │   └── java/
│   │       └── demo/
│   │           └── Main.java
│   ├── test/
│   │   └── java/
│   │       └── demo/
│   │           └── MainTest.java
│   └── dist/
│       ├── README.txt
│       └── conf/
│           └── example.properties
└── gradle/wrapper/...  (generated if using the Wrapper)
```

Do not create `build/` manually upfront; Gradle creates outputs as tasks run. Here, project name `distribution-demo` also serves as the default application name and default distribution base name.

### 7.2. Settings

**File `settings.gradle.kts`:**

```kotlin
rootProject.name = "distribution-demo"
```

Setting a fixed name makes script and archive names predictable in the example. If your organization uses another project name, inspect actual output names rather than copying paths mechanically.

### 7.3. Build Script

**File `build.gradle.kts`:**

```kotlin
plugins {
    application
}

group = "demo"
version = "1.0.0"

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")

    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

application {
    mainClass.set("demo.Main")
    applicationDefaultJvmArgs = listOf("-Ddemo.channel=demo")
}

tasks.test {
    useJUnitPlatform()
}
```

Explanation:

- `application` applies both the Java and Distribution plugins; do not list `java` and `distribution` again.
- `version = "1.0.0"` gives stable artifact names for the exercise.
- `toolchain.languageVersion = 17` selects a JDK 17 compiler when Gradle finds one; it **does not** bundle JDK 17 into the ZIP.
- `implementation("...commons-lang3...")` is required at runtime and placed in distribution `lib` beside the application JAR.
- `testImplementation` and `testRuntimeOnly` apply only to the test classpath and never become application runtime dependencies.
- `applicationDefaultJvmArgs` applies to `run` and the generated launch scripts; `demo.channel` is a non-sensitive illustrative property.
- `tasks.test { useJUnitPlatform() }` configures `test` to execute JUnit Jupiter.

### 7.4. Runnable Java Code

**File `src/main/java/demo/Main.java`:**

```java
package demo;

import org.apache.commons.lang3.StringUtils;

public final class Main {
    private Main() {
    }

    public static String greeting(String name) {
        return "Hello, " + StringUtils.capitalize(name) + "!";
    }

    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "world";
        String channel = System.getProperty("demo.channel", "unset");

        System.out.println(greeting(name));
        System.out.println("Channel: " + channel);
    }
}
```

Running with no arguments greets `World`; passing `gradle` causes `StringUtils.capitalize` to turn it into `Gradle`. The program reads JVM system property `demo.channel` set by `applicationDefaultJvmArgs`.

**File `src/test/java/demo/MainTest.java`:**

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

final class MainTest {
    @Test
    void producesGreeting() {
        assertEquals("Hello, Gradle!", Main.greeting("gradle"));
        assertEquals("Hello, World!", Main.greeting("world"));
    }
}
```

The test verifies greeting logic without intercepting `System.out`. It does not verify ZIP contents directly; that is checked via `installDist`/`distZip`.

### 7.5. Distribution Extras

**File `src/dist/README.txt`:**

```text
Distribution Demo 1.0.0

Unix/Linux/macOS:
  bin/distribution-demo gradle

Windows:
  bin\distribution-demo.bat gradle

Requires a compatible Java runtime (Java 17 for this sample).
```

**File `src/dist/conf/example.properties`:**

```properties
app.mode=example
app.docs=https://example.org/docs
```

`example.properties` is merely a **public sample configuration** with no secrets. The sample app **does not read this file**; it uses JVM property `demo.channel`. If a real app needs to read external files, implement explicit path resolution and document working directory/permission expectations.

### 7.6. Running During Development

If the project already has a Gradle Wrapper, use the Wrapper. If you just created the files above, use a compatible pre-installed Gradle to generate the Wrapper once:

```bash
gradle wrapper
```

Then on Linux/macOS:

```bash
./gradlew --version
./gradlew --quiet run --args="gradle"
```

On Windows PowerShell:

```powershell
.\gradlew.bat --version
.\gradlew.bat --quiet run --args="gradle"
```

When dependency resolution, toolchain, and compilation succeed, **stdout printed by `Main.main`** is:

```text
Hello, Gradle!
Channel: demo
```

This is program stdout, not a promise that Gradle/Wrapper logs on every machine contain only two lines. The first run may need network access to download Maven modules or the Gradle distribution, depending on cache state.

### 7.7. Running Tests and Contrasting with `run`

```bash
./gradlew test --console=plain
```

The `producesGreeting` test should pass. JUnit reports typically live under:

```text
build/reports/tests/test/index.html
build/test-results/test/
```

The `run` task is not a comprehensive automated test suite; an app might succeed on one input and fail on others. CI should run `check`/`test` before accepting the ZIP.

## 8. The `startScripts` Task: Generating Launchers Before Install/Archive

Run:

```bash
./gradlew startScripts --console=plain
```

Under the standard Application plugin layout, the task generates scripts under `build/scripts`:

```text
build/scripts/
├── distribution-demo
└── distribution-demo.bat
```

This is the **intermediate output of `startScripts`**, not yet a complete distribution directory. It does not yet contain `lib` or `README.txt` for an end user to take and run.

Inspect the generated scripts per OS:

```bash
ls build/scripts
```

PowerShell:

```powershell
Get-ChildItem build\scripts
```

You can open the files in a text editor to see how the launcher constructs the Java command and classpath from application metadata. **Never edit files inside `build/scripts` directly for persistent customization**: Gradle regenerates and overwrites outputs on subsequent runs. Make changes in `build.gradle.kts`, the `application` extension, or official `CreateStartScripts` configuration.

### 8.1. Failure When `mainClass` Is Wrong

In a copy of the project, change:

```kotlin
application {
    mainClass.set("demo.DoesNotExist")
}
```

The `startScripts` task **may still succeed**: it does not necessarily load the main class to verify it exists. Yet running the script makes Java fail with class-not-found for the entry point. This shows that **generating a launcher does not prove the application runs**.

Restore `mainClass.set("demo.Main")`, then run `installDist` and execute the script.

### 8.2. Failure When Copying Only the Scripts

Even when generated properly, a script still needs the application JAR and runtime dependency JARs inside `lib`. Uploading only `build/scripts/distribution-demo` to a server is rarely enough. Always distribute **the full distribution** rather than a lone script file.

## 9. The `installDist` Task: Staging an Unpacked Build to Test Like an End User

Run:

```bash
./gradlew installDist --console=plain
```

With project name `distribution-demo` and default settings, Gradle creates:

```text
build/install/distribution-demo/
├── bin/
│   ├── distribution-demo
│   └── distribution-demo.bat
├── lib/
│   ├── distribution-demo-1.0.0.jar
│   └── commons-lang3-3.14.0.jar
├── README.txt
└── conf/
    └── example.properties
```

The default install path derives from the main distribution/project name; if you customize distributions, base names, or the install task destination, use the actual path.

### 9.1. Running from the Installed Distribution

Linux/macOS:

```bash
./build/install/distribution-demo/bin/distribution-demo gradle
```

Windows PowerShell:

```powershell
.\build\install\distribution-demo\bin\distribution-demo.bat gradle
```

Expected stdout:

```text
Hello, Gradle!
Channel: demo
```

Crucially, this **is not `./gradlew run`**. It actually executes the generated script and classpath from the distribution directory, surfacing packaging issues that `run` might hide.

### 9.2. Why Is `installDist` a `Sync` Task?

The install task uses `Sync` mechanics to mirror distribution files into a target directory. Existing files in the destination that are no longer in the source can be deleted during sync.

**Operational consequence:** installing into `build/install` by default is safe for staging tests. If customizing the destination to a shared directory or production directory, be extremely careful: a `Sync` task can delete files not belonging to the distribution. Never point `installDist` at directories holding user data, logs, or runtime configs that must persist.

### 9.3. Verifying Extra Files

Linux/macOS:

```bash
cat build/install/distribution-demo/README.txt
cat build/install/distribution-demo/conf/example.properties
```

Windows PowerShell:

```powershell
Get-Content build\install\distribution-demo\README.txt
Get-Content build\install\distribution-demo\conf\example.properties
```

If files are missing, verify `src/dist` naming/paths, confirm `application` is applied, and check that no `exclude` rules or `CopySpec` settings altered the layout.

## 10. The `distZip` Task: Packaging a Deliverable Release

Run:

```bash
./gradlew distZip --console=plain
```

With project `distribution-demo` version `1.0.0` and unaltered archive base name, the default ZIP typically lands at:

```text
build/distributions/distribution-demo-1.0.0.zip
```

Inside the ZIP is a **root directory named with the distribution name and version**, containing `bin`, `lib`, `README.txt`, and `conf`.

### 10.1. Inspecting the ZIP Without Extracting

Since we are using JDK 17, you can list the ZIP with `jar tf`:

```bash
jar tf build/distributions/distribution-demo-1.0.0.zip
```

Key paths to look for in the output:

```text
distribution-demo-1.0.0/bin/distribution-demo
distribution-demo-1.0.0/bin/distribution-demo.bat
distribution-demo-1.0.0/lib/distribution-demo-1.0.0.jar
distribution-demo-1.0.0/lib/commons-lang3-3.14.0.jar
distribution-demo-1.0.0/README.txt
distribution-demo-1.0.0/conf/example.properties
```

These are **entries to verify**, not the entire output or required ordering: the ZIP may include directory entries and other metadata. If plugins/Gradle rename the archive or dependencies are added, the actual list may be longer.

If `jar` on `PATH` belongs to another JDK that still reads ZIPs, it can list entries; check `jar --help` and installed JDKs if needed.

### 10.2. Extracting and Running Like a Recipient

Linux/macOS with `unzip` installed:

```bash
mkdir -p staging
unzip -q build/distributions/distribution-demo-1.0.0.zip -d staging
./staging/distribution-demo-1.0.0/bin/distribution-demo gradle
```

App stdout:

```text
Hello, Gradle!
Channel: demo
```

Windows PowerShell:

```powershell
Expand-Archive -Path build\distributions\distribution-demo-1.0.0.zip -DestinationPath staging
.\staging\distribution-demo-1.0.0\bin\distribution-demo.bat gradle
```

If running the Unix script hits a permission error after extracting with a tool that drops execute bits, inspect permissions and run `chmod +x` on the verified script before executing. Never use `chmod -R 777` or disable system security protections just to bypass permission errors.

### 10.3. A ZIP Is Neither an Installer Nor a Fat JAR

A ZIP distribution differs from:

- **GUI/OS installer packages:** may require MSI, DEB, RPM, or dedicated packagers.
- **Native executables:** require specialized runtime/launcher packaging.
- **Fat/uber JARs:** merge dependency classes into one JAR; the Distribution plugin defaults to separate JARs under `lib`.
- **Container images:** package filesystem layers and container/runtime configuration, usually built via Docker/OCI tooling.

For traditional JVM applications, a ZIP distribution provides a **structured, runnable bundle** without packing all dependencies into one JAR. It still requires a supported Java runtime on the target machine.

## 11. `distTar` and `assembleDist`

`distTar` creates a TAR of the main distribution:

```bash
./gradlew distTar --console=plain
```

A corresponding file appears under `build/distributions`, for example:

```text
build/distributions/distribution-demo-1.0.0.tar
```

List it with a compatible `tar` tool:

```bash
tar -tf build/distributions/distribution-demo-1.0.0.tar
```

`assembleDist` requests both ZIP and TAR:

```bash
./gradlew assembleDist --console=plain
```

When only a ZIP is needed, `distZip` saves packaging work. When both formats are needed for a release, `assembleDist` or `assemble` is a better fit.

### 11.1. Running `assemble` and `build`

The Application plugin pulls in the Distribution plugin, wiring archive tasks into the `assemble` lifecycle task. Thus for this project, `./gradlew assemble` builds the application JAR, ZIP, and TAR; `./gradlew build` also runs verification tasks via `check`.

Do not assume `distZip` automatically runs `test`: `distZip` needs artifacts and launchers, yet **is not a quality gate by default**. A solid pipeline runs:

```bash
./gradlew clean check distZip --console=plain
```

This runs verification and creates the ZIP in one invocation. CI should check the exit code to block uploads if verification fails, and store test reports per policy.

## 12. Renaming the Application and Scripts Directory

The Application plugin provides properties such as `applicationName` and `executableDir`.

### 12.1. `applicationName`

Kotlin DSL:

```kotlin
application {
    mainClass.set("demo.Main")
    applicationName = "greeter"
}
```

Groovy DSL:

```groovy
application {
    mainClass = 'demo.Main'
    applicationName = 'greeter'
}
```

`applicationName` defaults to `project.name`. Changing it updates the generated script names—for example, `greeter` and `greeter.bat`. The application environment variable also changes to `GREETER_OPTS`.

**Do not apply this snippet to the section 7 practice project if you still expect the old `bin/distribution-demo` path.** This is a separate customization option; after renaming the app, verify actual script names and archive/distribution naming generated by Gradle.

### 12.2. `executableDir`

Kotlin DSL:

```kotlin
application {
    executableDir = "scripts"
}
```

With this setting, launchers are placed under `scripts` inside the distribution instead of `bin`. All operational instructions must be updated accordingly, for example:

```text
.../scripts/distribution-demo
.../scripts/distribution-demo.bat
```

Do not confuse `executableDir` with `src/main/java` or compiled classes output directories. It specifies the **launcher directory inside the distribution**.

### 12.3. `applicationDefaultJvmArgs`

Kotlin DSL:

```kotlin
application {
    applicationDefaultJvmArgs = listOf(
        "-Xmx256m",
        "-Ddemo.channel=demo"
    )
}
```

These are default JVM flags injected into `run` and start scripts. Never put sensitive credentials directly in `applicationDefaultJvmArgs`, because the generated scripts will embed those flags. Sensitive values must be supplied at runtime through managed mechanisms.

## 13. Adding Another Named Distribution

The Distribution plugin supports multiple distributions. Suppose a project with `application` applied also wants a separate bundle containing operations documentation:

```kotlin
distributions {
    create("ops") {
        contents {
            from("operations") {
                into("operations")
            }
        }
    }
}
```

The additional tasks can include:

- `opsDistZip`: ZIP of the `ops` distribution.
- `opsDistTar`: TAR of the `ops` distribution.
- `assembleOpsDist`: builds both ZIP and TAR.
- `installOpsDist`: builds its separate install directory.

**Important:** a new named distribution is not preconfigured like the Application plugin's `main` distribution. If you want `ops` to also contain the application JAR, start scripts, and runtime libraries, you must configure its contents explicitly. The snippet above illustrates a documentation bundle, not a second full launcher distribution.

Archive names for secondary distributions like `ops` normally include both project name and distribution name, e.g., `distribution-demo-ops-1.0.0.zip`. If you customize `distributionBaseName` or archive naming, verify the actual output.

### 13.1. When Should You Use a Secondary Distribution?

Examples:

- A separate offline documentation or sample config bundle.
- Deployment scripts distinct from the application package.
- Operational tooling aimed at a different audience.
- Assets that should not bloat the application runtime ZIP.

If you only need to add `README.txt` or `conf/example.properties` to the main distribution, using `src/dist` or `distributions.main.contents` is simpler than creating a new distribution.

## 14. How Runtime Dependencies Reach `lib`

When using the Application plugin, the main distribution collects the application's **runtime dependencies** alongside the built JAR into `lib`.

Example:

```kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
```

This library is needed at both compile time and runtime, so it appears on the runtime classpath and in the distribution.

If a dependency is only needed at runtime, use:

```kotlin
dependencies {
    runtimeOnly("org.example:runtime-adapter:1.0.0")
}
```

This is an **illustrative coordinate**, not claiming such a dummy artifact exists in a repository. `runtimeOnly` adds the dependency to the runtime classpath without exposing it on the compile classpath. For the hands-on exercise, keep the real `commons-lang3` dependency.

Conversely:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
```

is for tests and is not copied into the main application distribution just because it exists in the build. Since JUnit is not an app runtime dependency, JUnit JARs do not belong in the distribution's `lib`.

### 14.1. Project Dependencies in a Multi-Project Build

If application `:app` depends on an internal library project `:core`:

```kotlin
dependencies {
    implementation(project(":core"))
}
```

Gradle uses the appropriate variant/output of `:core` to populate the runtime classpath. `:app`'s distribution carries the required runtime JARs/outputs when the Application plugin and projects are configured properly. Never manually copy `.class` files from `:core` into `src/dist/lib` when project dependencies already model the producer–consumer relationship.

This example is a **configuration fragment for a multi-project build including `:core`**, not for the single-module project in section 7.

### 14.2. Colliding JAR Names or Runtime Versions

If `lib` ends up with JARs holding duplicate classes, incompatible versions, or colliding filenames, the launcher can misbehave or distribution packaging can fail. Inspect `runtimeClasspath` with:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

Never resolve classpath conflicts by dropping arbitrary JARs into `src/dist/lib`. Gradle dependency resolution, constraints/platforms/locking, and selected versions are where dependency relationships belong.

### 14.3. Why `java -jar` Is Insufficient in Many Cases

`./gradlew jar` builds the application JAR. However:

- The JAR normally does not include third-party runtime dependencies.
- Manifest `Main-Class` is not necessarily configured for direct execution.
- The JVM needs the proper classpath/module path.
- JVM options and arguments may need configuration.

Therefore, `java -jar build/libs/distribution-demo-1.0.0.jar` **is not an equivalent check** to running the generated start script. For the example using `commons-lang3`, even if the JAR defines `Main-Class`, running the JAR alone without supplying the dependency throws `NoClassDefFoundError`. Always test `installDist` or the extracted ZIP to verify the real distribution package.

## 15. Checking Java Compatibility on Target Machines

With the Java 17 application in this example:

- Java toolchain 17 is used to compile.
- Output classes may require a Java 17 runtime unless a lower release target is explicitly configured and code/dependencies remain compatible.
- The ZIP contains start scripts and JARs, **no JVM** by default.
- The generated script locates a JVM on the target machine via configuration, environment variables, or `PATH`.

If a user has Java 11 while the application JAR was compiled for Java 17, they may hit `UnsupportedClassVersionError`. Do not try to fix that by changing `executableDir` or re-running `distZip`: either provide a compatible Java runtime or compile targeting a lower baseline.

### 15.1. Checking the JVM Before Running a Distribution

Linux/macOS:

```bash
java -version
./build/install/distribution-demo/bin/distribution-demo gradle
```

PowerShell:

```powershell
java -version
.\build\install\distribution-demo\bin\distribution-demo.bat gradle
```

If `java -version` in the terminal differs from the JVM selected by the script via `JAVA_HOME` or script environment, inspect `JAVA_HOME` and script execution. Do not assume "built with JDK 17" guarantees the deployment machine has Java 17.

### 15.2. Distributions and Docker Images

When building container images, you can copy the distribution ZIP or installed directory into an image **providing a compatible Java runtime**. However, the Application plugin **does not build Docker images**; that belongs to Docker/OCI tooling or another plugin. Check user permissions, execute bits, layer caching, secret injection, and base image CVEs separately.

### 15.3. Java Module System

If an application uses `module-info.java` and the module path, the Application plugin supports modular applications via `mainModule`. That is a distinct deployment path from the classpath demo. Never copy `mainModule` blindly into a project without a module descriptor; check module names, exports/requires, and reflective access rules. Modular Java launchers may also need extra runtime flags; test the distribution on target hosts.

## 16. Reproducible Archives and CI Distribution

An important goal is ensuring identical sources, dependencies, and configuration yield reliable, verifiable distributions.

### 16.1. Pinning Output Versions

In the example:

```kotlin
version = "1.0.0"
```

Versioning makes artifact names predictable and distinguishes releases. Never embed random timestamps or personal machine paths into JARs, resources, or scripts if byte-for-byte reproducibility is required.

### 16.2. Configuring Reproducible Archive Metadata

Common Kotlin DSL fragment for archive tasks:

```kotlin
tasks.withType<org.gradle.api.tasks.bundling.AbstractArchiveTask>()
    .configureEach {
        isPreserveFileTimestamps = false
        isReproducibleFileOrder = true
    }
```

This is an **optional supplementary fragment** to control archive timestamps and file ordering using Gradle's API. It does not by itself guarantee identical bytes if dynamic metadata, unstable generated content, changing dependency sources, or timestamp-injecting plugins exist.

Check `SHA-256` checksums in CI when verifying artifacts remain unaltered across stages. Also control dependency versions, repositories, toolchains, and the Gradle Wrapper for stronger reproducibility.

### 16.3. Recommended CI Workflow

Commands on Linux/macOS:

```bash
./gradlew --version
./gradlew clean check distZip --console=plain
jar tf build/distributions/distribution-demo-1.0.0.zip
```

Next, the pipeline can:

1. Confirm `test` and quality checks actually ran and passed.
2. Verify the ZIP contains `bin`, `lib`, and required docs.
3. Extract the ZIP into a clean directory and run the launcher with the standard Java runtime.
4. Check stdout, exit code, and meaningful logs.
5. Generate and store a SHA-256 checksum alongside the artifact.
6. Upload **the verified ZIP** to an artifact repository or release storage.
7. Ensure deployers download the exact verified artifact hash rather than rebuilding in another environment.
8. Never upload the entire workspace if it holds sensitive files or private test data.

**The `distZip` step does not verify tests automatically.** CI must request `check` explicitly or run `build` as appropriate; running only `distZip` can produce an archive even if unit tests never ran.

### 16.4. Why You Should Not Rebuild per Environment

One reliable strategy is **build once, deploy many**:

```text
Source + reviewed dependencies
            |
            v
        Gradle check
            |
            v
         distZip
            |
            v
  immutable ZIP + checksum
      /             \
     v               v
  Staging         Production
  runtime         runtime
  config          config
```

Sensitive configuration (DB passwords, access tokens, private keys) should be supplied at **runtime**, never packaged into the ZIP via `src/dist` or `applicationDefaultJvmArgs`. Archives are typically uploaded, cached, copied, and accessible to far more systems than the production host.

## 17. Distribution Security and File Permissions

Distribution artifacts generally have broader read access than a secret store. Files that must never go into `src/dist` or a distribution:

```text
src/dist/.env
src/dist/credentials.json
src/dist/private.key
src/dist/conf/application-prod-with-password.properties
src/dist/secret-token.txt
```

If sensitive data is inside a ZIP, renaming or compressing the file does not make it secure. Anyone receiving it can extract and read its contents. Instead:

- Package only sample configurations **free of credentials**.
- Inspect contents with `jar tf` and scan rendered files.
- Supply tokens via runtime environment, a secret manager, or managed volumes.
- Never put secrets in `applicationDefaultJvmArgs` or hardcode them into scripts.
- Never ship test fixtures containing real credentials.
- Restrict artifact retention and download permissions for releases.
- If a secret has leaked, rotate/revoke it and purge published archives, logs, and caches; deleting only the local file is insufficient.

### 17.1. Paths with Spaces and Special Filenames

Generated scripts generally handle relative paths and spaces in paths better than hastily handwritten scripts. Still, manual template customizations can break quoting.

In CI, test installing the distribution into a path containing spaces on both Windows and Unix-like systems if both platforms are supported. Never hardcode `/home/user/app/lib` or `C:\app\lib` in cross-platform distributed scripts.

### 17.2. Execute Permissions on Unix

The Unix launcher needs appropriate execute permissions after extraction or copying. ZIP/TAR tools and operating systems handle permission metadata differently. If `Permission denied` occurs, inspect execute bits and the source archive. Never grant overly broad permissions across `lib` or config files just to get a script running.

## 18. Common Errors When Using Application Distributions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Task 'run' not found` | `application` not applied to the right project | Check `plugins` and project path |
| `No main class specified` | `application.mainClass` missing or empty | Configure fully qualified class name |
| `ClassNotFoundException: demo.Main` | Wrong package/class name or JAR missing class | Inspect `src/main/java` and `jar tf` |
| `NoClassDefFoundError: StringUtils` | Missing runtime JAR or distribution copied without `lib` | Inspect `runtimeClasspath` and distribution `lib` |
| `run` succeeds yet installed script fails | Scripts/classpath/extras/working dir differ from Gradle run | Test `installDist` and launcher |
| `startScripts` succeeds yet app fails to launch | Generator does not always verify main class exists | Run actual script after `installDist` |
| Script reports `JAVA_HOME is set to an invalid directory` | Target machine has invalid `JAVA_HOME` | Fix runtime environment / JDK path |
| `UnsupportedClassVersionError` | Target JVM is older than bytecode | Supply compatible Java runtime or adjust Java baseline |
| `Permission denied` running Unix script | Missing execute bit after extraction/copy | Check `chmod`/permissions and archive tooling |
| `distZip` contains JAR yet misses README | File not in `src/dist` or wrong `CopySpec` | Check source/path and `jar tf ZIP` |
| App does not read `conf/example.properties` automatically | Extra distribution files are not classpath resources | Implement explicit runtime config reader |
| `installDist` deletes existing files at destination | `Sync` mirrors directory and removes unowned files | Never point destination at data directories |
| `distZip` succeeds yet tests fail when run separately | Packaging is not automatically a verification gate | Run `check` in CI before publishing |
| Script name differs from `distribution-demo` | `applicationName` or project name changed | Inspect `build/scripts`/`bin` outputs |
| Scripts appear outside `bin` | `executableDir` customized | Inspect `application` extension |
| `distZip` has two copies of the same library | Manually placed JAR in `src/dist/lib` alongside runtime dependency | Remove duplicate copy; rely on dependency graph |
| ZIP and TAR differ from expected contents | Differing customizations/filters/permissions | Compare entry listings of both archives |
| `distZip` produces different archive name than CI expects | Project/version/archive base name changed | Inspect `build/distributions` instead of hardcoding |
| `check` does not run when invoking only `distZip` | `distZip` is packaging, not a quality gate | Require `check` in pipeline |
| Build is slow creating both ZIP and TAR | Invoking `assemble`/`build` when only one archive is needed | Invoke `distZip` directly after `check` |
| Windows script uses broken paths | Quoting or custom script template broken | Test on Windows; revert to default template |
| Java 21 library ends up in Java 17 distribution | Incompatible dependency JVM target | Check runtime graph/variants/Java baseline |
| Secret config file leaked in ZIP | Accidentally placed in `src/dist` or `CopySpec` | Rotate secret, retract artifact, fix pipeline |

## 19. Step-by-Step Debugging Workflow

### 19.1. Confirm Project and Task Names

```bash
./gradlew tasks --all
./gradlew help --task startScripts
./gradlew help --task installDist
./gradlew help --task distZip
```

For multi-project builds, use fully qualified task paths such as `:app:distZip` and `:app:installDist`. Do not invoke root tasks assuming subprojects all share the plugin.

### 19.2. Inspect the Task Graph Without Executing

```bash
./gradlew distZip --dry-run --console=plain
```

`--dry-run` prints planned tasks without creating the ZIP or verifying launchers. Never treat `--dry-run` as a test of packaged deliverables.

### 19.3. Isolate the Smallest Failing Step

```bash
./gradlew compileJava --console=plain
./gradlew jar --console=plain
./gradlew startScripts --console=plain
./gradlew installDist --console=plain
./gradlew distZip --console=plain
```

If `compileJava` fails: check JDK/toolchain/sources. If `startScripts` fails: check `mainClass`, `application` extension, and metadata/task settings. If `installDist` fails: check `CopySpec`/destination/file collisions. If `distZip` fails: check file paths, duplicate entries, permissions, or archive settings.

### 19.4. Inspect Runtime Dependencies

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency commons-lang3 --configuration runtimeClasspath
```

These commands show the actual resolved module versions on the runtime graph. Files in `testRuntimeClasspath` but absent from `runtimeClasspath` will not appear in the distribution.

### 19.5. Execute Both Installed and Extracted Builds

This step cannot be replaced by `./gradlew run` passing. Run both:

```bash
./build/install/distribution-demo/bin/distribution-demo gradle
./staging/distribution-demo-1.0.0/bin/distribution-demo gradle
```

only after running `installDist` and extracting the ZIP as shown in sections 9–10. If the installed version runs while the unpacked ZIP fails, suspect file permissions, extraction tooling, or archive contents.

## 20. Practice Exercises

**Exercise A — Task mapping.** Map "run inside Gradle," "generate launchers," "stage unpacked directory," "package ZIP," "package TAR," and "build both archives" to `run`, `startScripts`, `installDist`, `distZip`, `distTar`, and `assembleDist`.

**Exercise B — Build the Java 17 example.** Create the files from section 7 and run `./gradlew --quiet run --args="gradle"`. Explain why the output shows `Hello, Gradle!` and `Channel: demo`.

**Exercise C — Inspect launchers.** Run `startScripts`, open both files in `build/scripts`, and identify the application name, Java command, classpath, and JVM flags. Why is copying only the Unix script file not a complete distribution?

**Exercise D — Install.** Run `installDist`, inspect `bin` and `lib`, then run the script. Compare its output with `run`. When can the two execution modes behave differently?

**Exercise E — ZIP.** Run `distZip`, inspect with `jar tf` to confirm the application JAR, `commons-lang3` JAR, both launcher scripts, and both extra files are present. Extract to a clean directory and run.

**Exercise F — TAR.** Run `distTar` and list entries with `tar -tf`. Compare contents against the ZIP and note differences in file permission preservation.

**Exercise G — Change `applicationName`.** Set `applicationName = "greeter"` in a copy, rebuild scripts/distribution, and identify the new script names and `GREETER_OPTS` environment variable. Update the distribution README to match actual names.

**Exercise H — Customize `executableDir`.** Set `executableDir = "scripts"` and rerun `installDist`. Why do the old `bin/distribution-demo` instructions no longer apply?

**Exercise I — Add extra files.** Create a `legal` directory with a license and use `distributions.main.contents.from(...)` to place it under `legal` in the distribution. Verify both ZIP and `installDist`.

**Exercise J — Wrong main class.** Temporarily set `mainClass` to `demo.DoesNotExist`, run `startScripts`, and run the launcher. Explain why script generation succeeding does not prove the app runs. Restore `demo.Main`.

**Exercise K — Missing runtime dependency.** In an extracted copy of the archive, temporarily move the `commons-lang3` JAR out of `lib` and run the launcher. Why does the application throw `NoClassDefFoundError` even though the application JAR still exists? Restore the JAR afterward.

**Exercise L — CI verification.** Design a pipeline that runs `check`, `distZip`, inspects ZIP contents, extracts and runs a smoke test, computes a checksum, and uploads the artifact only when mandatory steps pass.

**Exercise M — Security.** Someone wants to put `APP_API_TOKEN` inside `src/dist/conf/prod.properties`. List at least four places the token could end up after release, and design a runtime injection alternative.

**Exercise N — Secondary distribution.** Create an `ops` distribution containing only documentation, and verify `opsDistZip` and `installOpsDist`. Why does it not automatically include the main application's launchers?

**Exercise O — Distinguishing artifacts.** Compare `java -jar build/libs/distribution-demo-1.0.0.jar` with running `bin/distribution-demo`. Why do distribution scripts provide a better runtime classpath for projects with external dependencies?

### Self-Check Questions

1. Which two foundational plugins does the Application plugin automatically apply?
2. What is the role of `application.mainClass`?
3. What task type is `run`, and how does it differ from `installDist`?
4. Which types of launchers does `startScripts` generate?
5. Does `installDist` produce an unpacked directory or an archive file?
6. Does `distZip` package only the application JAR?
7. How do `distTar` and `assembleDist` differ?
8. Why can `assemble` produce both ZIP and TAR?
9. Where are files from `src/dist` placed inside a distribution?
10. Are `src/main/resources` and `src/dist` the same?
11. Where are runtime dependency JARs placed?
12. Does `testImplementation` automatically go into `lib` of the main distribution?
13. What is `DISTRIBUTION_DEMO_OPTS` used for?
14. Does `applicationDefaultJvmArgs` affect both `run` and generated scripts?
15. How does Gradle's `--args="foo"` differ from `bin/app foo`?
16. Why do generated scripts not supply a JDK/JRE automatically?
17. How does `applicationName` affect launchers?
18. Does `executableDir` affect `src/main/java`?
19. When do you need `distributions.main.contents` instead of plain `src/dist`?
20. Why is a newly created named distribution not a second complete application by default?
21. Why should you never point `installDist` at a directory holding user data?
22. Which verification steps prove a ZIP actually runs on a target machine?
23. Why should a CI quality gate run `check` before publishing `distZip`?
24. What happens if a dependency's Java class version is higher than the target runtime?
25. Why is an artifact containing secrets unsafe even when compressed into a ZIP?
26. Why must archive paths and scripts be tested on both Windows and Unix-like systems?
27. How does `java -jar` differ from generated launchers in setting up the classpath?
28. Besides `distZip`, what additional factors must be controlled to release a reproducible ZIP?

**Official Documentation:** [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html), [Gradle — Distribution Plugin](https://docs.gradle.org/current/userguide/distribution_plugin.html), [Gradle — JavaApplication DSL](https://docs.gradle.org/current/dsl/org.gradle.api.plugins.JavaApplication.html), [Gradle — CreateStartScripts](https://docs.gradle.org/current/dsl/org.gradle.jvm.application.tasks.CreateStartScripts.html), [Gradle — Building Java projects](https://docs.gradle.org/current/userguide/building_java_projects.html).

**Takeaway:** The Application plugin helps build an **operational JVM distribution** with generated scripts in `bin`, the application JAR and runtime dependencies in `lib`, and extra files from `src/dist`. `startScripts` generates launchers; `installDist` builds an unpacked directory; `distZip` and `distTar` create archives; `assembleDist` builds both. Test **the actual distribution** on the target Java runtime, verify dependencies, files, permissions, and CI gates, and never confuse a ZIP distribution with a fat JAR or a self-contained JVM bundle.