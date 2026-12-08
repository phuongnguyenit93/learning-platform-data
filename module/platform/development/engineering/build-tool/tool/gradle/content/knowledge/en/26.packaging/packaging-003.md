# Manifest, `Main-Class`, and How to Run a JAR in Gradle

## 1. The Problem: The JAR Builds Successfully, Yet Fails to Run

In Gradle, you can run `./gradlew jar` and see a `.jar` file in `build/libs/`, yet when typing:

```bash
java -jar build/libs/manifest-lab-1.0.0.jar
```

the JVM reports:

```text
no main manifest attribute, in build/libs/manifest-lab-1.0.0.jar
```

This message **does not mean the JAR file is corrupted**. A JAR is an archive holding Java classes, resources, and metadata. A library JAR can be completely valid without having an application entry point to run. To execute via `java -jar`, the JVM must read **`Main-Class`** from the manifest, then locate that class and a valid `main` method.

In the **Build Tool Gradle → Packaging** module, this lesson focuses on three questions:

1. **Packaging:** which files does Gradle take from `sourceSets.main` to build a JAR, and where does the manifest live?
2. **Entry point:** how does `Main-Class` differ from `application.mainClass`, and when should you use `java -jar` versus `java -cp`?
3. **Runtime dependencies:** why does `implementation` not make a plain JAR carry all dependent libraries; when do you need a manifest `Class-Path`, a distribution, or a fat JAR?

After this lesson, the reader will be able to build a real runnable Java 17+ JAR; extract and inspect its manifest; run it on Linux/macOS/Windows; pass arguments; handle missing classes or resources; and understand the boundaries between a thin JAR, an executable JAR, an application distribution, and an uber JAR.

Examples use **Gradle Groovy DSL** (`build.gradle`), Java 17+, and the Gradle Wrapper. The baseline Java examples require no external libraries; the Commons Lang exercise is a **separate variant** requiring Maven Central.

## 2. Structure of a JAR File

**JAR (Java ARchive)** is based on the ZIP format. A small application might contain:

```text
manifest-lab-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
├── example/
│   └── JarHello.class
└── messages.properties
```

- `example/JarHello.class`: bytecode of the Java class `example.JarHello`.
- `messages.properties`: resource from `src/main/resources`, placed at the classpath root inside the archive.
- `META-INF/MANIFEST.MF`: metadata file per the JAR File Specification; can contain `Main-Class`, `Class-Path`, and packaging details.
- A larger JAR may also include `META-INF/services`, native resources, module metadata, or signature files.

**Distinction:** the entry name `example/JarHello.class` uses `/` inside the archive; the Java class name in the manifest uses dots: `example.JarHello`. Do not paste a `.class` file path into `Main-Class`.

With the Java plugin, the `jar` task packages **`sourceSets.main.output`**: main compiled classes and processed resources. By default, it does not stuff `.java` files, test sources, test resources, or all external dependency JARs inside.

### 2.1. Three Common JAR Roles

| Package type | What it contains | How it runs |
| --- | --- | --- |
| **Library JAR** | Classes/resources for other projects to consume. | Placed on the classpath/module path; may omit `Main-Class`. |
| **Executable thin JAR** | App classes/resources and `Main-Class`, usually without external libs. | `java -jar` when no external libs are needed or the classpath is supplied properly. |
| **Fat/uber JAR** | App classes plus dependency classes/resources packaged together. | Can use `java -jar` when launcher/manifest and resource merging are correct. |

Meanwhile, an **application distribution** is a folder or ZIP/TAR containing the app JAR, runtime dependency JARs, and startup scripts; it is not necessarily a fat JAR.

## 3. The Manifest and Key Headers

The manifest resides at the standard path:

```text
META-INF/MANIFEST.MF
```

For this lab, the notable lines will look similar to:

```text
Manifest-Version: 1.0
Main-Class: example.JarHello
Implementation-Title: manifest-lab
Implementation-Version: 1.0.0
```

This is a **content excerpt** and does not guarantee exact ordering or all headers; Gradle/JDK may add metadata and different line endings.

| Header | Role |
| --- | --- |
| `Manifest-Version: 1.0` | Version of the **manifest format**, not Java 1.0, Gradle 1.0, or the application version. |
| `Main-Class: example.JarHello` | Fully qualified name of the Java class containing `main`; used by the launcher with `java -jar`. |
| `Implementation-Title` | Descriptive title of the component; optional, does not affect Java class loading. |
| `Implementation-Version` | Descriptive version of the component; optional, does not govern the Java runtime. |
| `Class-Path` | Relative URLs of external JARs/directories to append to the search path. |
| `Automatic-Module-Name` | Module name for an automatic module on the JPMS module path; not `Main-Class`. |
| `Multi-Release: true` | Lets the JDK recognize version-specific entries under `META-INF/versions`; does not replace `Main-Class`. |

A manifest has a **main section** and may have sections for individual entries. The specification requires headers of the form `Name: value`, one space after the colon, and sections separated by blank lines. Long manifest lines wrap per the **72-byte/line** rule with continuation lines starting with a space; do not hand-edit a JAR binary with a plain text editor trying to preserve headers manually.

**Do not try to fix the manifest by placing a `manifest.txt` at the JAR root**: the JVM only recognizes the exact standard path. Use Gradle's `Jar.manifest` API to generate a compliant structure.

### 3.1. `Main-Class` Must Match the Java Binary Class Name

In Java 17, a broadly compatible entry point pattern is:

```java
package example;

public final class JarHello {
    private JarHello() {
    }

    public static void main(String[] args) {
        System.out.println("Hello, Gradle!");
    }
}
```

`package example` makes the class name `example.JarHello`. `public static void main(String[] args)` lets the Java launcher invoke the entry point without instantiating the class, while passing CLI arguments via the `String[]` array.

Typical invalid values:

| `Main-Class` value | Result |
| --- | --- |
| `example.JarHello` | Correct for the lab. |
| `JarHello` | Wrong because the package is missing. |
| `example/JarHello` | Wrong because it uses a path separator. |
| `example.JarHello.class` | Wrong because it includes the file extension. |
| `src.main.java.example.JarHello` | Wrong because it includes the source root in the Java package. |
| `example.DoesNotExist` | Wrong because the class is not in the archive. |

When a class cannot be found or lacks a valid `main` method, errors are typically `Could not find or load main class`, `ClassNotFoundException`, or a missing `main` method message; read the actual error and inspect the archive entries.

## 4. The `java` Plugin vs. the `application` Plugin

### 4.1. The `java` Plugin and the `jar` Task

```groovy
plugins {
    id 'java'
}
```

The Java plugin creates `compileJava`, `processResources`, `classes`, `jar`, `test`, and `build`. `jar` takes compiled main classes and resources and creates the archive. The plugin does not guess an entry point: a library JAR does not necessarily have a `main` method.

Diagram:

```text
src/main/java/*.java        -> compileJava      -> build/classes/java/main
src/main/resources/**       -> processResources -> build/resources/main
                                                |
                                                v
                                             jar task
                                                |
                                                v
                                   build/libs/<name>-<version>.jar
```

`src/test/java`/`src/test/resources` belong to the test source set; by convention, they do not enter the main JAR.

### 4.2. The `application` Plugin

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'example.JarHello'
}
```

The `application` plugin applies the Java and Distribution plugins, adding:

- `run` (`JavaExec`): runs the class in `application.mainClass` with `sourceSets.main.runtimeClasspath`.
- `startScripts`: generates Unix-like shell scripts and Windows `.bat` scripts.
- `installDist`: creates a directory distribution containing the app JAR, runtime libs, and scripts.
- `distZip`, `distTar`: packages the distribution into ZIP/TAR.

**Important:** `application.mainClass` tells `run` and generated scripts which class to run. It **is not a guarantee that the `jar` task has a `Main-Class` header**. If `java -jar` is required, you must configure the JAR manifest explicitly.

| Action | Class lookup mechanism |
| --- | --- |
| `./gradlew run` | Application plugin uses `application.mainClass` and the runtime classpath. |
| `java -jar app.jar` | JVM reads `Main-Class` from `META-INF/MANIFEST.MF`. |
| `java -cp app.jar example.JarHello` | Java launcher runs the explicitly specified class; no `Main-Class` needed. |
| `installDist` startup script | Generated script configures main class and runtime libraries per the distribution. |

## 5. Configuring `Main-Class` in Gradle Groovy DSL

Minimal configuration for an app JAR:

```groovy
tasks.named('jar', Jar) {
    manifest {
        attributes(
            'Main-Class': 'example.JarHello'
        )
    }
}
```

- `tasks.named('jar', Jar)` configures the existing task; it does not create a new task.
- `manifest` holds metadata for Gradle's `Jar` task.
- `attributes` accepts a map of header name → value.
- `Main-Class` must be a Java class **present in the archive with a valid `main` method**.
- `java -jar` does not require Gradle to be installed on the receiving machine, though it still requires a suitable Java runtime and available runtime dependencies.

You can add metadata:

```groovy
tasks.named('jar', Jar) {
    manifest {
        attributes(
            'Main-Class': 'example.JarHello',
            'Implementation-Title': project.name,
            'Implementation-Version': project.version.toString()
        )
    }
}
```

This is a **complete alternative to the minimal approach**; do not copy both blocks simultaneously. `Implementation-Version` is **optional** metadata; setting a project version does not guarantee the JAR has this header unless you configure it.

### 5.1. Avoiding Inconsistent Dual `Main-Class` Declarations

If already using the Application plugin:

```groovy
application {
    mainClass = 'example.JarHello'
}
```

You can reuse the same value to configure `Jar`:

```groovy
tasks.named('jar', Jar) {
    manifest {
        attributes('Main-Class': application.mainClass.get())
    }
}
```

This is an **alternative** to the literal header; it assumes `mainClass` has been assigned before `.get()` is called. Gradle supports the Provider API for manifest attributes when laziness must be preserved, and you should never eagerly resolve network- or environment-dependent values during the configuration phase just to populate a header.

### 5.2. Changing the Archive Filename Does Not Make an Executable JAR

```groovy
tasks.named('jar', Jar) {
    archiveFileName = 'app.jar'
}
```

This changes the output name to `build/libs/app.jar` (unless the build directory changed); it **does not** set `Main-Class`. When renaming, all commands and deployment scripts must switch to the new filename. An alternative is using `archiveBaseName`, `archiveVersion`, and `archiveClassifier` on the archive task.

## 6. Complete Runnable Project: Java 17+, Gradle, and Resource

This example **has no external library dependencies**, making it easy to see the difference between Java errors, manifest errors, and runtime classpath errors. JDK 17+ and a compatible Gradle Wrapper are required. With Gradle 9, the JVM running Gradle must be Java 17+.

### 6.1. Project Structure

```text
manifest-lab/
├── gradlew
├── gradlew.bat
├── gradle/wrapper/gradle-wrapper.jar
├── gradle/wrapper/gradle-wrapper.properties
├── settings.gradle
├── build.gradle
└── src/
    └── main/
        ├── java/example/JarHello.java
        └── resources/messages.properties
```

The Wrapper must be generated via `gradle wrapper` using a compatible Gradle installation or included via `gradle init`. Creating `build.gradle` alone does not automatically create `gradlew`.

### 6.2. `settings.gradle` File

```groovy
rootProject.name = 'manifest-lab'
```

### 6.3. Complete `build.gradle` File

```groovy
plugins {
    id 'application'
}

group = 'example'
version = '1.0.0'

application {
    mainClass = 'example.JarHello'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}

tasks.named('jar', Jar) {
    manifest {
        attributes(
            'Main-Class': 'example.JarHello',
            'Implementation-Title': project.name,
            'Implementation-Version': project.version.toString()
        )
    }
}
```

**Line-by-line reading:**

1. `application` includes the Java plugin, creating compile, resources, JAR, `run`, and distribution tasks.
2. `group='example'` is group metadata and does not have to match the Java package. `version='1.0.0'` affects the archive filename convention.
3. `application.mainClass` is used by Gradle `run` and startup scripts.
4. `options.release=17` validates Java source/API targeting Java 17 using a supporting compiler; **it does not download JDK 17**. You can compile with JDK 21 to emit Java 17 bytecode.
5. `jar.manifest.attributes` writes the actual `Main-Class` into the archive, independent of the `run` task.
6. No `repositories` block is needed because the baseline code uses only the Java standard library; no dependencies need to be resolved from Maven Central.

### 6.4. `src/main/resources/messages.properties`

```properties
greeting=Hello
```

Java looks up the resource named `messages.properties` at the classpath root. After `processResources`, the resource is typically at `build/resources/main/messages.properties`; inside the JAR it is packaged at `messages.properties`.

### 6.5. `src/main/java/example/JarHello.java`

```java
package example;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class JarHello {
    private JarHello() {
    }

    public static void main(String[] args) throws IOException {
        String who = args.length == 0 ? "Gradle" : args[0];

        Properties messages = new Properties();
        try (InputStream in = JarHello.class.getClassLoader()
                .getResourceAsStream("messages.properties")) {
            if (in == null) {
                throw new IllegalStateException(
                        "Missing classpath resource: messages.properties");
            }
            messages.load(new InputStreamReader(
                    in, StandardCharsets.UTF_8));
        }

        System.out.println(
                messages.getProperty("greeting") + ", " + who + "!");
    }
}
```

**Key mechanisms:**

- `args.length == 0` selects `Gradle`, whereas when an argument is supplied, `args[0]` is used.
- `getResourceAsStream("messages.properties")` reads from the **classpath/JAR**, not the project source path.
- `Properties.load(Reader)` reads UTF-8 text; key `greeting` has value `Hello`.
- The null check produces a clear error if the resource was forgotten during packaging.
- `println` prints a single line with a newline. There is no randomness, time, or environment-dependent locale.

### 6.6. Building and Running on Linux/macOS

```bash
./gradlew clean jar --console=plain
java -jar build/libs/manifest-lab-1.0.0.jar
java -jar build/libs/manifest-lab-1.0.0.jar Team
```

The first command builds the JAR; the next two are **two separate program executions**. Stdout without arguments:

```text
Hello, Gradle!
```

Stdout with `Team`:

```text
Hello, Team!
```

Gradle may print daemon messages, task outcomes, or `BUILD SUCCESSFUL`; those are not stdout from `JarHello.main`. If the Java version used to run does not support Java 17 bytecode, it will fail before printing output.

### 6.7. Running on Windows PowerShell

```powershell
.\gradlew.bat clean jar --console=plain
java -jar .\build\libs\manifest-lab-1.0.0.jar
java -jar .\build\libs\manifest-lab-1.0.0.jar Team
```

PowerShell paths use `\` per Windows convention, yet the Java manifest still stores the class name `example.JarHello` with dots, not `\`.

### 6.8. Comparing with Gradle `run`

```bash
./gradlew -q run
./gradlew -q run --args="Team"
```

Corresponding Java output:

```text
Hello, Gradle!
Hello, Team!
```

The two lines come from **two separate commands**. `run` uses `application.mainClass` and the main source set's classpath without opening the JAR to read its manifest. Thus, a build **can succeed with `run` while `java -jar` fails** if the manifest lacks `Main-Class`.

## 7. Inspecting JAR Contents with JDK Tools

### 7.1. Listing Archive Entries

```bash
jar tf build/libs/manifest-lab-1.0.0.jar
```

The output will include the important entries:

```text
META-INF/
META-INF/MANIFEST.MF
example/JarHello.class
messages.properties
```

Entry order and directory entries may vary by Gradle version. Equivalent modern syntax:

```bash
jar --list --file build/libs/manifest-lab-1.0.0.jar
```

`jar tf` proves the files are in the ZIP; it does not by itself prove the Java launcher will run it or that external dependencies are present.

### 7.2. Extracting Only the Manifest on Linux/macOS

```bash
mkdir -p jar-inspect
cd jar-inspect
jar xf ../build/libs/manifest-lab-1.0.0.jar META-INF/MANIFEST.MF
cat META-INF/MANIFEST.MF
cd ..
```

Look for:

```text
Manifest-Version: 1.0
Main-Class: example.JarHello
Implementation-Title: manifest-lab
Implementation-Version: 1.0.0
```

These are just the headers to verify; they may appear in another order or include extra metadata such as `Created-By`. `jar xf` extracts into `jar-inspect` without modifying the original archive. Do not edit the extracted manifest and expect the source JAR to change.

### 7.3. Extracting the Manifest on Windows PowerShell

```powershell
New-Item -ItemType Directory -Force -Path jar-inspect | Out-Null
Push-Location jar-inspect
jar xf ..\build\libs\manifest-lab-1.0.0.jar META-INF/MANIFEST.MF
Get-Content META-INF/MANIFEST.MF
Pop-Location
```

`Push-Location` and `Pop-Location` return to the project root to continue running Gradle. You do not need an external `unzip` utility when the JDK `jar` tool is available.

### 7.4. Checking Resources

If the code reads `messages.properties`, the archive must contain the entry `messages.properties`. Do not place the file only in `src/test/resources` and expect the main JAR to contain it. If you move the file to `config/messages.properties` in resources, Java must read `config/messages.properties`, not the original source tree path.

**Avoid:**

```java
new java.io.File("src/main/resources/messages.properties");
```

That looks up a source path relative to the current working directory. When running a JAR on another machine, `src/main/resources` typically does not exist. **Use the `ClassLoader` resource API** in production code.

## 8. Distinguishing `java -jar`, `java -cp`, and JVM/App Arguments

### 8.1. `java -jar` Relies on `Main-Class`

```bash
java -jar build/libs/manifest-lab-1.0.0.jar Alice
```

The Java launcher reads `Main-Class` from `META-INF/MANIFEST.MF`, loads the class, invokes `main`, and passes `Alice` as `args[0]`. Stdout:

```text
Hello, Alice!
```

When using `-jar`, user classpath settings such as `-cp` or the `CLASSPATH` environment variable are not applied under normal classpath rules; **valid entries in the manifest's `Class-Path` are still processed by the JVM**.

### 8.2. `java -cp` Specifies the Class Directly

```bash
java -cp build/libs/manifest-lab-1.0.0.jar example.JarHello Alice
```

Stdout is still:

```text
Hello, Alice!
```

`-cp` tells where to find classes and resources; `example.JarHello` specifies the main class name, and `Alice` is an application argument. This command **does not need `Main-Class` in the manifest**. Thus, when `-cp` succeeds while `-jar` reports a missing main manifest attribute, the cause is **entry point metadata**, not a missing class in source.

### 8.3. Classpath Separators Differ on Unix and Windows

After `./gradlew classes`, you can run directly from the class and resource directories:

Linux/macOS:

```bash
java -cp "build/classes/java/main:build/resources/main" example.JarHello
```

Windows PowerShell:

```powershell
java -cp "build\classes\java\main;build\resources\main" example.JarHello
```

Both print:

```text
Hello, Gradle!
```

A **colon** is the classpath separator on Unix; a **semicolon** is used on Windows. Both `build/classes/java/main` and `build/resources/main` are required; omitting resources triggers `Missing classpath resource`.

### 8.4. Distinguishing JVM Options from Application Arguments

```bash
java -Duser.language=vi -jar build/libs/manifest-lab-1.0.0.jar Team
```

`-Duser.language=vi` appears **before** `-jar`, so it is a JVM system property. In contrast:

```bash
java -jar build/libs/manifest-lab-1.0.0.jar -Duser.language=vi
```

In the second command, `-Duser.language=vi` becomes **`args[0]`** of the program (and in this lab is printed as a name), rather than setting a system property. This is one reason running a JAR from the terminal behaves differently from Gradle `run`.

### 8.5. A JAR with `Main-Class` Is Not Automatically Runnable as `./app.jar`

The manifest does not grant Unix execute permissions, add a shebang, or create a native launcher. The safe, portable command is `java -jar app.jar`. Some packaging tools build custom wrappers or native launchers; do not assume every JAR can be invoked directly with `./app.jar`.

## 9. The Biggest Pitfall: External Dependencies Are Missing from a Plain JAR

This is an **extended experiment on a copy of the lab**; do not apply it to the baseline if you only want to test `Main-Class`.

### 9.1. Adding a Real Dependency

Append to the end of `build.gradle`:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

`implementation` puts Commons Lang onto Gradle's compile and runtime dependency graphs. It **does not** automatically embed the dependency JAR into the plain application JAR.

### 9.2. Updating Code to Actually Use the Dependency

In `src/main/java/example/JarHello.java`, add after the `package` line:

```java
import org.apache.commons.lang3.StringUtils;
```

Then **replace** the print statement at the end of `main`:

```java
System.out.println(
        messages.getProperty("greeting") + ", " + who + "!");
```

with:

```java
String greeting = StringUtils.capitalize(
        messages.getProperty("greeting"));
System.out.println(greeting + ", " + who + "!");
```

These are **two edits in the same Java file**, not a new class. `StringUtils.capitalize("Hello")` still evaluates to `Hello`, so the output stays identical when the dependency is present.

### 9.3. Reproducible Failure

```bash
./gradlew clean jar --console=plain
./gradlew -q run
java -jar build/libs/manifest-lab-1.0.0.jar
```

With Maven Central reachable, `run` succeeds and prints:

```text
Hello, Gradle!
```

However, `java -jar` on the **plain JAR** is expected to fail:

```text
Exception in thread "main" java.lang.NoClassDefFoundError: org/apache/commons/lang3/StringUtils
```

The actual stack trace may also contain `Caused by` and line numbers. The failure **is not a missing `Main-Class`**: the JVM loaded the app's main class, yet upon reaching `StringUtils` could not find the Commons Lang class on the runtime classpath.

Because `jar` packages only main outputs, `jar tf build/libs/manifest-lab-1.0.0.jar` does not contain `org/apache/commons/lang3/StringUtils.class`. This matches the intended design of a plain JAR.

**Diagnostic question:** `./gradlew run` works, yet `java -jar` fails? Check **runtime dependency packaging**, not just `Main-Class`.

## 10. Three Ways to Resolve Runtime Dependencies

### 10.1. Approach A — Application Distribution (Preferred for Multiple Dependent JARs)

The baseline `application` plugin already provides:

```bash
./gradlew installDist --console=plain
```

Typical output layout:

```text
build/install/manifest-lab/
├── bin/
│   ├── manifest-lab
│   └── manifest-lab.bat
└── lib/
    ├── manifest-lab-1.0.0.jar
    └── commons-lang3-3.17.0.jar
```

Run the script on Linux/macOS:

```bash
./build/install/manifest-lab/bin/manifest-lab
```

Windows PowerShell:

```powershell
.\build\install\manifest-lab\bin\manifest-lab.bat
```

The Java output is `Hello, Gradle!`. Generated startup scripts compute the classpath from the app JAR and runtime dependencies without requiring you to manually list every version in `Class-Path`. If transitive libraries are added later, the distribution plugin automatically places their runtime artifacts into `lib/`.

Related tasks:

- `installDist`: creates an unpacked installation directory.
- `distZip`/`distTar`: ZIP/TAR containing the distribution.
- `startScripts`: Unix/Windows launchers.
- `run`: runs inside the project build without building a JAR and unpacking a distribution.

**Do not run `java -jar` directly on the app JAR inside `lib/` assuming the JVM will automatically discover the other JARs.** The distribution scripts are what actively configure the classpath.

### 10.2. Approach B — `java -cp` with a Wildcard on the `lib` Directory

After `installDist`, the `lib/` directory holds the app JAR and runtime dependency JARs.

Linux/macOS:

```bash
java -cp 'build/install/manifest-lab/lib/*' example.JarHello
```

Windows PowerShell:

```powershell
java -cp "build\install\manifest-lab\lib\*" example.JarHello
```

Output:

```text
Hello, Gradle!
```

Here, `*` is **supported by the Java launcher inside `-cp`**, expanding to all JARs directly in that directory. Quote the path so the shell does not expand the wildcard itself. Do not confuse this with `Class-Path: lib/*` in a manifest: **manifest `Class-Path` does not share the same wildcard rule**.

### 10.3. Approach C — Manifest `Class-Path` + Copying Runtime Libs

The JAR File Specification allows the header:

```text
Class-Path: lib/commons-lang3-3.17.0.jar
```

It points to files **outside the JAR**, relative to the directory containing the JAR. For `java -jar` to succeed, you must have:

```text
build/libs/
├── manifest-lab-1.0.0.jar
└── lib/
    └── commons-lang3-3.17.0.jar
```

Append to the end of `build.gradle` in the **dependency lab**:

```groovy
tasks.register('copyRuntimeLibs', Copy) {
    from(configurations.runtimeClasspath)
    into(layout.buildDirectory.dir('libs/lib'))
}

tasks.named('jar', Jar) {
    manifest {
        attributes('Class-Path': 'lib/commons-lang3-3.17.0.jar')
    }
}
```

The earlier `Jar` configuration still sets `Main-Class`; this addition only adds `Class-Path`.

Run **both tasks**:

```bash
./gradlew clean jar copyRuntimeLibs --console=plain
java -jar build/libs/manifest-lab-1.0.0.jar
```

When the directory and files are in place, the program prints:

```text
Hello, Gradle!
```

**Note:** this script hardcodes **one** specific JAR and is therefore only a conceptual illustration. When dependencies bring transitive JARs, you must update the manifest `Class-Path` to list **every runtime JAR actually required**. `copyRuntimeLibs` copies the graph automatically, yet **does not update the header**. Also, running only `./gradlew jar` on a clean workspace will **not** run `copyRuntimeLibs` because the snippet defines no `dependsOn` between them; for a single distribution command, register a proper distribution or `Sync` task.

### 10.4. `Class-Path` in the Manifest Differs from `PATH` and `-cp`

A valid header:

```text
Class-Path: lib/a.jar lib/b.jar
```

- Entries are separated by **spaces**, following relative URL syntax.
- Do not use OS separators `:` or `;` as in `java -cp`.
- `lib/a.jar` is resolved relative to **the app JAR**, not the shell's current working directory.
- Do not write `C:\somewhere\lib.jar` or arbitrary remote URLs expecting the launcher to fetch libraries automatically.
- Do not expect wildcard `lib/*` to work in the manifest.
- Manifest `Class-Path` **does not embed bytes**: when moving the archive to another machine, you must move the libraries in the matching layout.

Moving a JAR out of a distribution's `lib/` breaks dependency lookup even if the manifest header is valid, because relative paths no longer match.

## 11. Fat JAR / Uber JAR: When Is It Needed?

A **fat (uber) JAR** places compiled app classes together with classes/resources from runtime dependencies into a single archive. It is an option when deployment requires a single file for `java -jar`, though **it is not** the default output of the Java or Application plugin.

Gradle documentation highlights the **Shadow** plugin (`com.gradleup.shadow`) for this use case. Do not assume that writing:

```groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
```

creates a fat JAR; it only declares a dependency.

**Why not hastily unpack all dependencies with `zipTree`?**

- Many libraries include `META-INF/services/...`, which must be merged so `ServiceLoader` finds all implementations.
- Duplicate `META-INF/MANIFEST.MF` files exist across JARs; the right archive manifest must be chosen.
- Signature files `META-INF/*.SF`, `*.RSA` may become invalid after repacking.
- Package relocation may be needed to avoid class conflicts.
- Multi-release entries, native libraries, licenses/notices, `module-info`, and duplicate resources must be handled carefully.
- A monolithic JAR carries trade-offs in build time, deployment, and auditing.

**Do not confuse framework executable JARs with plain JARs.** Spring Boot `bootJar` has its own launcher and nested-library mechanism; do not copy plain `jar` `Main-Class` configurations onto `bootJar` without consulting framework documentation.

| Need | Reasonable choice |
| --- | --- |
| Run/debug code during development | `./gradlew run` |
| Publish a Java library | Plain library JAR + POM/Gradle metadata |
| Run an app with multiple runtime JARs in a directory | `installDist` or `distZip` |
| Manage JAR + `lib` directory manually | Manifest `Class-Path` and controlled copying of runtime dependencies |
| Deploy a single archive | Reliable fat JAR plugin with proper `Main-Class`/resource-merging config |
| Frameworks like Spring Boot | The framework's dedicated packaging plugin |

## 12. Errors When Running a JAR: Symptoms and Checks

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| `no main manifest attribute` | No `Main-Class` in the executed archive. | Read actual manifest, add `jar.manifest.attributes`, rebuild. |
| `Could not find or load main class` | Wrong package/class name or missing bytecode. | Compare `Main-Class` against `jar tf` entries. |
| `Main method not found` | `main` signature does not match launcher expectations. | Use `public static void main(String[] args)` on Java 17. |
| `NoClassDefFoundError` | External class or transitive dependency missing at runtime. | Use distribution/scripts, `-cp`, proper manifest `Class-Path`, or fat JAR. |
| `ClassNotFoundException` | Class absent from runtime search path. | Inspect archive entries, runtime graph, and launch mode. |
| `UnsupportedClassVersionError` | Running JVM is older than the class file target. | Check `java -version`, compiler, and `options.release`. |
| `Missing classpath resource` | Resource missing or wrong path. | Check `processResources` and `jar tf`; use `ClassLoader` path. |
| `./gradlew run` works, yet `java -jar` fails | Gradle `run` uses `runtimeClasspath`; JAR lacks proper manifest/classpath. | Check `Main-Class` and external libs separately. |
| `Class-Path: lib/*` does not work | Manifest does not expand wildcards like `-cp`. | List relative JAR URLs or use startup scripts. |
| `Main-Class` is right, yet moved dependency JAR fails | Relative paths broken. | Preserve the release directory tree relative to the app JAR. |
| `jar tf` unavailable | Shell only has a JRE or wrong toolchain. | Check JDK `JAVA_HOME`, `PATH`, and version. |
| `gradlew jar` missing expected filename | Changed `archiveFileName`, project version, `buildDirectory`, or build failed. | Inspect `archiveFile` task property and `build/libs`. |
| `Invalid or corrupt jarfile` | File is not a valid archive, or copy/download corrupted. | Run `jar tf`, verify checksum and source artifact. |
| Tests pass, yet deployed artifact fails | Tests run against classes/resources under Gradle; packaging wrong or libs missing. | Smoke test **the actual JAR/distribution file** on the target JVM. |
| Service discovery fails after making a fat JAR | `META-INF/services` or signatures merged improperly. | Use a dedicated packaging plugin and verify at runtime. |

### 12.1. 7-Step Process

1. **Identify the exact file** being executed: fresh build, path, and version? Do not debug a stale JAR.
2. Run `java -version` in the execution environment, and `./gradlew --version` if needed to distinguish Gradle's JVM.
3. Run `jar tf ...` to verify `META-INF/MANIFEST.MF`, the main class, and resources.
4. Extract the manifest and inspect `Main-Class` and `Class-Path`.
5. Compare `./gradlew run`, `java -cp`, and `java -jar`. Each loads entry points and classpaths differently.
6. If classes are missing, inspect `./gradlew -q dependencies --configuration runtimeClasspath` and pick an explicit dependency distribution strategy.
7. Rebuild, execute the actual artifact from another directory, and record stdout and exit code rather than stopping at `BUILD SUCCESSFUL`.

### 12.2. Useful Diagnostic Commands

```bash
java -version
./gradlew --version
./gradlew clean jar --console=plain
jar tf build/libs/manifest-lab-1.0.0.jar
java -jar build/libs/manifest-lab-1.0.0.jar
./gradlew -q dependencies --configuration runtimeClasspath
```

`dependencies` shows which runtime dependencies Gradle resolves; it **does not mean they are all inside the JAR**. Only inspecting the archive or distribution answers that.

## 13. Testing Artifacts and Release Metadata

### 13.1. Smoke Test the JAR, Not Just Java Methods

An application can pass unit tests while the JAR lacks `Main-Class` or a resource. Before releasing, verify:

1. `jar` produces the archive with the expected name and version.
2. `jar tf` lists main class bytecode, `META-INF/MANIFEST.MF`, and required resources.
3. Manifest contains `Main-Class` with the right package/name.
4. `java -jar` runs cleanly using **the deployment environment's JVM**.
5. Output, exit code, and argument handling are verified.
6. If external dependencies exist, smoke test the startup script or complete `Class-Path` bundle, not a lone app JAR detached from its libs.
7. Run from a different current working directory to catch hardcoded source paths.
8. CI archives the exact tested artifact file, its hash, and build metadata; never deploy a different JAR than the one that passed.

### 13.2. Running from Another Directory to Verify `ClassLoader` Resources

From the project root on Unix:

```bash
cd ..
java -jar manifest-lab/build/libs/manifest-lab-1.0.0.jar Team
```

Stdout:

```text
Hello, Team!
```

Because Java reads the resource from the archive, the program **does not depend** on the terminal being inside the source root. Run `cd manifest-lab` afterward if continuing to work there.

### 13.3. Project Version, Filename, and Manifest Version Differ

```groovy
group = 'example'
version = '1.0.0'
```

This can yield a JAR named `manifest-lab-1.0.0.jar` by convention. The header `Implementation-Version: 1.0.0` only appears because you configured it in the JAR manifest. `Manifest-Version: 1.0` is the manifest format version—**do not change it to `1.0.0`**.

To publish an artifact to a Maven repository, add `maven-publish` or another publishing system; `./gradlew jar` **only builds a local file**. The manifest does not replace POM, Gradle Module Metadata, or consumer dependency constraints.

### 13.4. Security and Reproducibility

Manifest metadata does not verify the artifact's author. A JAR with a clean `Implementation-Title` can still be untrusted. When downloading JARs from external sources, verify repositories, checksums/signatures, and dependency verification policies rather than merely reading `Main-Class`.

When reproducible outputs are needed, Gradle archive tasks offer options:

```groovy
tasks.withType(AbstractArchiveTask).configureEach {
    preserveFileTimestamps = false
    reproducibleFileOrder = true
}
```

This is an **optional addition**, not required in the baseline. It stabilizes file order and timestamps, though it does not guarantee identical hashes if compiler versions, generated code, annotation processors, or manifest data vary. Avoid putting random build times into the manifest if bit-for-bit reproducibility is the goal.

Be especially careful when repacking signed JARs or merging dependencies: signatures can become invalid, service metadata needs merging, and licenses must be respected.

## 14. Building a JAR Manually with the JDK: Comparing with Gradle

To test the Java code alone before a Gradle build, from the baseline lab root:

Linux/macOS:

```bash
javac --release 17 -d out src/main/java/example/JarHello.java
java -cp "out:src/main/resources" example.JarHello Team
```

Windows PowerShell:

```powershell
javac --release 17 -d out src\main\java\example\JarHello.java
java -cp "out;src\main\resources" example.JarHello Team
```

Output:

```text
Hello, Team!
```

These commands **do not create a JAR**; they only compile Java into `out/` and instruct the runtime to load classes/resources from directories.

To create an executable JAR using only the JDK `jar` tool (with **baseline** sources only, not after adding Commons Lang):

Linux/macOS:

```bash
jar --create --file hello-manual.jar \
  --main-class example.JarHello \
  -C out . -C src/main/resources .
java -jar hello-manual.jar Team
```

Windows PowerShell uses a single line without Bash line continuations:

```powershell
jar --create --file hello-manual.jar --main-class example.JarHello -C out . -C src/main/resources .
java -jar hello-manual.jar Team
```

Stdout:

```text
Hello, Team!
```

`jar --main-class` writes the manifest entry point into the archive, `-C out .` places compiled classes at the archive root, and `-C src/main/resources .` adds resources. While a JAR can be built manually this way, Gradle manages source sets, tasks, dependencies, outputs, and build reproducibility far better in real projects.

**Do not run the manual commands after changing source to `StringUtils`** unless you also supply Commons Lang to `javac`/`java`. This manual lab is only self-contained when the code relies strictly on the Java standard library as in the baseline.

## 15. Practice Exercises with Guided Answers

**Exercise 1 — From library JAR to executable JAR.** Remove the `Main-Class` configuration from `jar.manifest`, rebuild, and try `java -jar`. Why does it report `no main manifest attribute`? Run `java -cp build/libs/manifest-lab-1.0.0.jar example.JarHello` to prove the class still exists.

**Exercise 2 — Wrong class name.** Change `Main-Class` to `JarHello` while keeping `package example`. Observe the error, inspect `jar tf`, then fix it to `example.JarHello`.

**Exercise 3 — Arguments.** Run `java -jar ... Alice`. Predict the output. Answer: `Hello, Alice!`.

**Exercise 4 — Resources.** Change `greeting=Hello` to `greeting=Welcome`, rebuild, and run. Expected stdout is `Welcome, Gradle!`. Why can the program read the resource even when invoked from another directory?

**Exercise 5 — Missing resource.** Move `messages.properties` into `src/test/resources` and rebuild the main JAR. Predict the error and explain why the main JAR does not package test resources.

**Exercise 6 — Manifest metadata.** Change `version='2.0.0'` and rebuild. Distinguish archive filename, `Implementation-Version`, and `Manifest-Version`.

**Exercise 7 — `run` vs. `-jar`.** Keep `application.mainClass` but remove `Main-Class` from the `jar` task. Why does `run` still succeed while `java -jar` can fail?

**Exercise 8 — Runtime dependency.** Complete section 9 with Commons Lang. Compare `./gradlew run` and plain `java -jar`. Which class is missing at runtime? How does `installDist` help?

**Exercise 9 — Relative `Class-Path`.** App JAR is at `release/app.jar` and library at `release/lib/x.jar`. The manifest needs `Class-Path: lib/x.jar`. What happens if the JAR is copied to another directory without copying `lib/`?

**Exercise 10 — Wildcards.** Why are `java -cp 'lib/*'` and manifest `Class-Path: lib/*` not equivalent? Which ways expand JAR names automatically?

**Exercise 11 — Startup scripts.** Run `installDist` and execute the Unix/Windows script. Why is this often a better choice than manually maintaining manifest `Class-Path` for 20 runtime JARs?

**Exercise 12 — CI.** Design a smoke test after `jar`: read the manifest, check JAR entries, run the real file on Java 17+, verify stdout and exit code, and record the artifact hash.

### Quick Self-Check

1. Must every JAR have `Main-Class`? **No**, library JARs usually do not need it.
2. Where does the standard manifest live? **`META-INF/MANIFEST.MF`**.
3. What is `Main-Class` in the lab? **`example.JarHello`**.
4. Does `Main-Class` include `.class`? **No**.
5. Does `Manifest-Version: 1.0` mean Java 1.0? **No**.
6. What does `jar` package by default? **Main compiled classes + resources**.
7. What is `application.mainClass` for? **Gradle `run`/scripts**.
8. What is `Main-Class` in the manifest for? **`java -jar`**.
9. Does `implementation` automatically create a fat JAR? **No**.
10. Does `java -jar` apply external `-cp` normally? **No; it uses valid manifest `Class-Path` entries**.
11. Does manifest `Class-Path` embed external JARs? **No**.
12. What is manifest `Class-Path` relative to? **The directory containing the app JAR**.
13. Does `java -cp 'lib/*'` differ from `Class-Path: lib/*`? **Yes**.
14. What does `installDist` create? **A distribution containing app JAR, runtime libs, and startup scripts**.
15. What is `jar tf` used for? **Listing archive entries**.
16. What error can a missing external class cause? **`NoClassDefFoundError`**.
17. What can an overly old JVM report? **`UnsupportedClassVersionError`**.
18. Does changing `archiveFileName` automatically set `Main-Class`? **No**.
19. Where are production resources placed by default? **`src/main/resources`**.
20. Is a fat JAR always better than a distribution? **No**.

## 16. Official References

- **Gradle — Building Java & JVM Projects**: JAR packaging, customizing manifest, classes/resources layout: https://docs.gradle.org/current/userguide/building_java_projects.html
- **Gradle — Java Plugin**: `sourceSets.main.output`, `jar`, dependency configurations: https://docs.gradle.org/current/userguide/java_plugin.html
- **Gradle — Application Plugin**: `run`, `application.mainClass`, `installDist`, `distZip`, startup scripts: https://docs.gradle.org/current/userguide/application_plugin.html
- **Gradle — Jar task DSL**: `manifest`, `archiveFileName`: https://docs.gradle.org/current/dsl/org.gradle.jvm.tasks.Jar.html
- **Gradle — Working With Files**: Copy/Sync, reproducible archives, fat JAR and Shadow plugin: https://docs.gradle.org/current/userguide/working_with_files.html
- **Gradle — Dependency Configurations**: `implementation` and `runtimeClasspath`: https://docs.gradle.org/current/userguide/declaring_configurations.html
- **Gradle — Shadow plugin**: packaging uber JARs and merging service descriptors: https://gradleup.com/shadow/
- **Oracle/OpenJDK Java 17 — JAR File Specification**: `Manifest-Version`, `Main-Class`, `Class-Path`, and relative URLs: https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html
- **Oracle/OpenJDK Java 17 — `jar` Command**: `--create`, `--list`, `--main-class`: https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html
- **Oracle/OpenJDK Java 17 — `java` Launcher**: `-jar`, `-cp`, and argument order: https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html

**Conclusion:** A JAR is a Java archive, yet running **`java -jar`** requires a manifest with a valid **`Main-Class`** and a class containing a valid `main` method. Gradle's `application.mainClass` configures `run`/scripts and is distinct from `jar.manifest`. When external libraries exist, a plain JAR normally does not include them: choose an Application distribution, proper classpath, managed manifest `Class-Path`, or a dedicated fat JAR. When debugging, the most important step is inspecting **the actual artifact** using `jar tf`, reading its manifest, and running the exact archive on the target JVM.