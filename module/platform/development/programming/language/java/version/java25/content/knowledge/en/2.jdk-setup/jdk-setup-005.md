# Running Source Files, Compiling Classes, and Packaging Java 25 Programs

## 1. Lesson Objectives and Scope

In **JAVA_VERSION_JAVA25**, learners explore Java 25 capabilities that remain relevant in modern Java development: compact source files, module import declarations, flexible constructor bodies, `ScopedValue`, the Key Derivation Function API, AOT cache, and observability with Java Flight Recorder (JFR). Before diving into these APIs, you need a solid grasp of the **three ways to turn Java source code into a runnable program**:

1. **Run source directly** with `java FileName.java`, suited for experiments and small programs.
2. **Compile to `.class` files** with `javac`, then run with `java` using a classpath or module path.
3. **Package and distribute** with `jar`; when needed, build a runtime image with `jlink` and an application image/installer with `jpackage`.

These three steps serve different needs rather than being mutually exclusive choices. A project may begin as a single Java file and later evolve into packages and a build tool as it grows.

This lesson belongs to the **JDK 25 Setup** chapter. It uses only practices and syntax **still supported and appropriate in JDK 25**. Specifically, *compact source files and instance main methods* (JEP 512) are finalized in Java 25, so this lesson's examples **do not require** `--enable-preview`.

### After this lesson you will be able to

- Verify the terminal is using the right JDK 25, distinguishing `java`, `javac`, `jar`, and the JDK runtime.
- Run a `Hello.java` file with `void main()` without an explicit class declaration.
- Compile source code into a separate output directory and run a class by its fully qualified name.
- Create a JAR with an entry point, inspect its contents, validate it, and run it via `java -jar`.
- Compile, package, and run a **named Java module** with `module-info.java`.
- Recognize when to choose `jlink` or `jpackage` and avoid common setup mistakes.
- Verify reproducibility, target platform, dependencies, and bytecode compatibility.

> `java`, `javac`, `jar`, `jlink`, and `jpackage` are all **JDK tools**. The examples below require an installed JDK 25, not just a minimal runtime environment. Placeholder paths and names are stated explicitly, with no reliance on deprecated resources.

## 2. Understanding the Pipeline from .java to a Running Program

~~~mermaid
flowchart TD
    A[.java source file] --> B{Execution approach}
    B -->|java Hello.java| C[Compile in memory and run]
    B -->|javac -d out ...| D[.class files on disk]
    D --> E[java --class-path out MainClass]
    D --> F[jar --create ...]
    F --> G[java -jar app.jar]
    F --> H[jpackage or distribute JAR]
    D --> I[.class + module-info.class]
    I --> J[Modular JAR]
    J --> K[java --module-path ... -m ...]
    J --> L[jlink builds runtime image]
~~~

| Concept | File or Command | Role |
| --- | --- | --- |
| **Source code** | `Hello.java` | Contains human-readable Java syntax |
| **Compiler** | `javac` | Produces Java bytecode in `.class` files |
| **Launcher** | `java` | Initializes the JVM and invokes `main` |
| **Bytecode** | `Hello.class` | Input executed by a JVM supporting that class file version |
| **Classpath** | `--class-path out` | Locates classes and resources in directories and JARs |
| **Module path** | `--module-path mods` | Locates named Java modules |
| **JAR** | `app.jar` | Packages `.class` files, resources, and metadata in one archive |
| **Modular JAR** | JAR containing `module-info.class` | Module artifact usable on the module path |
| **Runtime image** | `jlink` | Selects required Java modules to assemble a custom runtime |
| **Application image/package** | `jpackage` | Bundles launcher, runtime, and app for the target OS |

**A JAR is not the JVM itself.** An ordinary JAR packages only code and resources; the target machine still needs a compatible Java runtime unless you package a bundled runtime with it.

## 3. Verifying JDK 25 Before Practicing

### 3.1. Cross-Platform Verification Commands

Open a terminal and run:

~~~bash
java -version
javac -version
jar --version
jlink --version
jpackage --version
~~~

Each version command should report **25** or a `25.0.x` update. Vendor strings vary—such as Eclipse Temurin, Oracle, Microsoft Build of OpenJDK, or another actively maintained OpenJDK distribution.

Never assume a specific JDK 25 patch number stays the “latest” forever: at installation time, choose the **latest 25.x security update** supported by your vendor for your platform.

In **Windows PowerShell**:

~~~powershell
Get-Command java
Get-Command javac
Get-Command jar
$env:JAVA_HOME
~~~

In **Bash/zsh (Linux/macOS)**:

~~~bash
command -v java
command -v javac
command -v jar
printf '%s\n' "$JAVA_HOME"
~~~

If `java -version` reports 25 while `javac -version` reports another version, your `PATH` may point to **two different JDKs**. Fix `PATH`/`JAVA_HOME`, open a new terminal, and verify again.

### 3.2. JAVA_HOME and PATH on Windows

Suppose JDK 25 is installed in an actual folder such as `C:\Java\jdk-25`; in a PowerShell session you can configure it temporarily:

~~~powershell
$env:JAVA_HOME = "C:\Java\jdk-25"
$env:Path = "$env:JAVA_HOME\bin;$env:Path"

java -version
javac -version
~~~

This path is **only an example**; substitute your actual JDK 25 install directory. Updating `$env:Path` this way affects only the current PowerShell session. For persistent setup, use Windows environment settings or your organization/IDE's JDK management mechanism.

On Windows, `where.exe java` shows matching executables in `PATH` search order; use `Get-Command java` to see which command PowerShell selects.

### 3.3. Separating the Compilation JDK from the Execution Java

To use syntax or APIs introduced in Java 25, the compiler must support that version; **JDK 25** is the direct choice. Bytecode compiled for Java 25 has **class-file major version 69** and requires a JVM supporting Java 25 or newer, unless you intentionally cross-compiled for an older release via `--release` with compatible source code.

To select a specific toolchain in Maven/Gradle/IDE, configure **the JDK and release target** for the project rather than relying solely on whichever JDK your terminal happens to point to.

## 4. Approach 1 — Running a Java 25 Source File Directly

### 4.1. Your First Compact Source File Program

Create a practice directory containing **`Hello.java`**:

~~~java
void main() {
    IO.println("Xin chào Java 25!");
}
~~~

Run from the directory containing the file:

~~~bash
java Hello.java
~~~

Output:

~~~text
Xin chào Java 25!
~~~

In Java 25, this is valid Java because:

- `void main()` can be an **instance main method**; writing `public static void main(String[] args)` is no longer mandatory.
- A file with top-level methods and no explicit `class` declaration is called a **compact source file**. The compiler synthesizes an implicit class for it.
- `IO.println` belongs to `java.lang.IO`, added for straightforward console output.
- Compact source files automatically inherit imports of exported public types from `java.base`, equivalent to `import module java.base;`.

**Key point:** this is a finalized feature in Java 25 (JEP 512), requiring no preview flags. Older articles mentioning preview flags reflect earlier preview iterations in prior JDK releases.

### 4.2. Command-Line Arguments and Helper Methods

Replace the contents of **`Hello.java`** with:

~~~java
String greet(String name) {
    return "Xin chào, " + name + "!";
}

void main(String[] args) {
    String name = args.length == 0 ? "Java 25" : args[0];
    IO.println(greet(name));
}
~~~

Run:

~~~bash
java Hello.java Lan
java Hello.java
~~~

Outputs in order:

~~~text
Xin chào, Lan!
Xin chào, Java 25!
~~~

Arguments after the source filename are passed into `args`. Do not place `--class-path` or launcher options intended for compilation **after** the filename; JVM/launcher options must precede the source file when needed.

### 4.3. What Does java Source-File Mode Do?

When you run `java Hello.java`, the Java launcher:

1. Recognizes the argument as a `.java` source file.
2. Compiles the source using the active JDK's compiler in **source-file mode**.
3. Locates a launchable `main` according to Java 25 rules.
4. Runs the program without requiring a separate `javac` step from you.

In this mode, compilation serves **the current run**; do not expect a persistent `Hello.class` on disk afterward. This is handy for small examples, development scripts, and quick API tests. For larger projects, repeated runs, and packaged distribution, compiling to `.class` files separately remains valuable.

To specify the source version explicitly:

~~~bash
java --source 25 Hello.java Lan
~~~

This is still **source-file mode**. On JDK 25 with a normal `.java` file, `--source 25` is optional.

### 4.4. Compiling a Compact Source File When You Need .class Files

You can also compile a file with an implicit class:

~~~bash
javac --release 25 Hello.java
java Hello Lan
~~~

After `javac`, the compiler generates a class file named after the file, such as `Hello.class`. Here `Hello` is a compiler/launcher output detail; **other source files cannot directly reference that implicit class by name as a public API**.

Compile into a dedicated output folder to keep `.class` files separate from source:

~~~bash
javac --release 25 -d out Hello.java
java --class-path out Hello Lan
~~~

Here `out` must be a directory the compiler can create or write to. `javac -d out` creates package subdirectories under `out`, though preparing the output directory beforehand is good practice. In PowerShell, create it with `New-Item -ItemType Directory -Force out`; in Bash, use `mkdir -p out`.

### 4.5. When Should You Outgrow Compact Source Files?

Compact source files suit standalone programs, learning exercises, and small tools. Once you need public package declarations, multiple reusable classes, API tests, or a packaged JAR with an explicit entry point, **gradually migrate to explicit classes in named packages**. That is standard structuring for scale, not because compact source syntax is obsolete.

## 5. Approach 2 — Compiling a Class in a Named Package

Let us create a separate application from `Hello.java` above to trace the path from source to bytecode and then JAR.

### 5.1. Directory Structure

~~~text
java25-packaging/
└── src/
    └── main/
        └── java/
            └── vn/
                └── example/
                    └── java25/
                        └── Main.java
~~~

Contents of **`src/main/java/vn/example/java25/Main.java`**:

~~~java
package vn.example.java25;

public final class Main {

    public static void main(String[] args) {
        String who = args.length == 0 ? "Java 25" : args[0];
        System.out.println("Xin chào, " + who + "!");
    }
}
~~~

`public static void main(String[] args)` **remains modern and fully supported Java**. Java 25 adds new `main` forms; it does not remove the familiar signature. For applications needing a clear entry point and JAR distribution, this form is immediately recognized across tools and teams.

### 5.2. Using javac --release 25

From the **`java25-packaging`** root directory, create the output folder:

~~~powershell
# Windows PowerShell
New-Item -ItemType Directory -Force out | Out-Null
~~~

Or in Bash:

~~~bash
mkdir -p out
~~~

Compile (the Java command is identical across operating systems):

~~~bash
javac --release 25 -encoding UTF-8 -d out src/main/java/vn/example/java25/Main.java
~~~

Explanation:

- `--release 25`: compiles against **Java 25** rules, including supported APIs and class-file target.
- `-encoding UTF-8`: explicitly specifies encoding for source files containing Vietnamese text.
- `-d out`: writes `.class` files into a separate output directory.
- The final argument is the **actual source file** to compile.

Resulting structure:

~~~text
out/
└── vn/
    └── example/
        └── java25/
            └── Main.class
~~~

### 5.3. Running the Compiled Class

~~~bash
java --class-path out vn.example.java25.Main Minh
~~~

Output:

~~~text
Xin chào, Minh!
~~~

Breakdown:

- `out` is the **classpath root**, not the path to `Main.class`.
- `vn.example.java25.Main` is the **fully qualified class name (FQCN)**, without the `.class` suffix.
- The Java launcher resolves the class at `vn/example/java25/Main.class` beneath the classpath root.
- `Minh` is passed into `main(String[] args)`.

Running `java Main` from the root directory fails to locate a class in package `vn.example.java25`. Specifying `--class-path out/vn/example/java25` also fails because that root does not match the package root.

### 5.4. Inspecting Bytecode and Class-File Version

~~~bash
javap --class-path out vn.example.java25.Main
javap -verbose --class-path out vn.example.java25.Main
~~~

`javap` inspects class and method signatures. In `-verbose` output, a class file compiled for Java 25 shows:

~~~text
major version: 69
~~~

Checking the major version is useful when targeting different JVM versions. If the application requires Java 25 APIs, compiling with `--release 25` is appropriate; if you intentionally target Java 21, you must stick to Java 21 syntax/APIs and compile with `--release 21`. You cannot merely lower the target version while continuing to use features exclusive to Java 25.

## 6. Approach 3 — Creating an Executable JAR and Running with java -jar

JAR uses an archive format to package `.class` files, resources, and metadata. Create a JAR from the compiled `out` directory:

~~~bash
jar --create --file hello-java25.jar \
    --main-class vn.example.java25.Main \
    -C out .
~~~

In **Windows PowerShell**, to avoid Bash line-continuation issues, write it on one line:

~~~powershell
jar --create --file hello-java25.jar --main-class vn.example.java25.Main -C out .
~~~

`--main-class` declares the entry point. The `jar` tool generates a manifest containing `Main-Class` so the Java launcher knows which class to invoke. `-C out .` tells `jar` to change into `out` and include its contents at the archive root, avoiding an extra `out/` prefix ahead of the package path.

### 6.1. Listing and Validating the Artifact

~~~bash
jar --list --file hello-java25.jar
jar --validate --file hello-java25.jar
~~~

The archive listing resembles:

~~~text
META-INF/
META-INF/MANIFEST.MF
vn/
vn/example/
vn/example/java25/
vn/example/java25/Main.class
~~~

`jar --validate` checks archive integrity per rules supported by the JDK tool. It does **not** replace unit tests, security scanning, or application-wide dependency checks.

Run the JAR:

~~~bash
java -jar hello-java25.jar Huy
~~~

Output:

~~~text
Xin chào, Huy!
~~~

### 6.2. JAR with Resources

Suppose you have **`src/main/resources/application.properties`**:

~~~properties
app.greeting=Xin chao tu resource
~~~

Include both classes and resources in the JAR:

~~~bash
jar --create --file hello-java25.jar \
    --main-class vn.example.java25.Main \
    -C out . \
    -C src/main/resources .
~~~

PowerShell single-line equivalent:

~~~powershell
jar --create --file hello-java25.jar --main-class vn.example.java25.Main -C out . -C src/main/resources .
~~~

The resource sits at the archive root and can be loaded via `Main.class.getResourceAsStream("/application.properties")`. This separates configuration/resources from source code; for operational secrets, inject them externally rather than baking passwords into the JAR.

### 6.3. What If the Program Uses External Libraries?

The current example uses only **Java standard APIs**, so a JAR containing `Main.class` suffices. With JDBC drivers, JSON libraries, or frameworks, a JAR built with `jar --create` **does not automatically** bundle transitive dependencies.

Two common strategies remain standard:

1. **JAR alongside a libraries directory:** distribute `app.jar` and dependency JARs in `lib/`, running via classpath or an application launcher script.
2. **Executable/fat JAR built by a build tool:** use the appropriate Maven/Gradle/framework plugin (such as the Spring Boot plugin for Spring Boot apps), then launch as documented by that plugin.

For example, running a class with external libraries in `lib/`:

~~~bash
# Linux/macOS: colon : separates classpath entries
java --class-path "hello-java25.jar:lib/*" vn.example.java25.Main
~~~

~~~powershell
# Windows: semicolon ; separates classpath entries
java --class-path "hello-java25.jar;lib/*" vn.example.java25.Main
~~~

When running `java -jar hello-java25.jar`, an external `--class-path` option **is ignored and does not add dependencies** the way classpath mode does. Running a JAR with external dependencies requires a valid manifest `Class-Path` entry, a supporting launcher, or an artifact packaged properly by a build tool.

**Never assume a JAR created by the JDK `jar` tool is a fat JAR.** For real applications, letting Maven/Gradle manage versions and dependencies is the right approach for reproducible builds.

## 7. Maven/Gradle in Real Projects

Practicing with `javac` and `jar` builds an understanding of the pipeline. Once a project has multiple source files, dependencies, unit tests, and multiple environments, use a build tool.

### 7.1. Configuring Maven for JDK 25

A typical compilation target configuration in `pom.xml`:

~~~xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
~~~

Run with the Maven Wrapper when present:

~~~bash
./mvnw -version
./mvnw clean package
~~~

In Windows PowerShell, use `.\mvnw.cmd -version` and `.\mvnw.cmd clean package`. The project requires a `pom.xml`, an appropriate Maven Compiler Plugin version, and a JDK 25 toolchain/environment. This snippet **does not generate** a complete Maven project; an executable JAR entry point also requires configuring the relevant plugin/manifest.

### 7.2. Configuring Gradle for JDK 25

In `build.gradle` (Groovy DSL):

~~~groovy
plugins {
    id 'java'
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

application {
    mainClass = 'vn.example.java25.Main'
}

tasks.withType(JavaCompile).configureEach {
    options.release = 25
    options.encoding = 'UTF-8'
}
~~~

With a **Gradle version supporting JDK 25**, run:

~~~bash
./gradlew clean build
./gradlew run --args="Lan"
~~~

On Windows, substitute `.\gradlew.bat` for `./gradlew`. The `application` plugin creates distributions containing dependencies and start scripts; the plain `jar` task does not build a fat JAR on its own.

**Distinguish two settings:**

- **Toolchain 25** selects the JDK/compiler used.
- **`options.release = 25`** enforces the Java API, syntax, and bytecode target of release 25.

Matching both values keeps the setup clear. If an application must run on multiple Java versions, decide the release target separately based on supported APIs rather than blindly picking the newest JDK.

## 8. Compiling and Running a Java Module with module-info.java

The Java Platform Module System (JPMS) remains a modern option for projects requiring explicit module dependencies and encapsulation. This refers to **Java modules**, distinct from business-level application modules such as Spring Modulith.

### 8.1. Sample Module Structure

Create a standalone project **`java25-modular`**:

~~~text
java25-modular/
└── src-modules/
    └── vn.example.greeting/
        ├── module-info.java
        └── vn/
            └── example/
                └── greeting/
                    └── Main.java
~~~

`src-modules/vn.example.greeting/module-info.java`:

~~~java
module vn.example.greeting {
}
~~~

`src-modules/vn.example.greeting/vn/example/greeting/Main.java`:

~~~java
package vn.example.greeting;

public final class Main {

    public static void main(String[] args) {
        String name = args.length == 0 ? "Java 25" : args[0];
        System.out.println("Module xin chào " + name + "!");
    }
}
~~~

This module uses only `java.base`, which is implicitly read under JPMS rules, so `requires java.base;` is unnecessary. It also needs no `exports` since it exposes no public API to other modules; invoking the main class via the launcher works separately.

### 8.2. Compiling a Named Module

From `java25-modular`:

~~~bash
javac --release 25 --module-source-path src-modules \
    -d mods -m vn.example.greeting
~~~

PowerShell single-line equivalent:

~~~powershell
javac --release 25 --module-source-path src-modules -d mods -m vn.example.greeting
~~~

Output layout:

~~~text
mods/
└── vn.example.greeting/
    ├── module-info.class
    └── vn/example/greeting/Main.class
~~~

`--module-source-path` informs the compiler of the module source layout; `-m` selects the module to compile. For larger projects, use a module-aware build tool rather than writing commands manually for dozens of modules.

### 8.3. Running the Module with -m

~~~bash
java --module-path mods \
    --module vn.example.greeting/vn.example.greeting.Main Mai
~~~

PowerShell single-line equivalent:

~~~powershell
java --module-path mods --module vn.example.greeting/vn.example.greeting.Main Mai
~~~

Output:

~~~text
Module xin chào Mai!
~~~

The syntax `--module moduleName/mainClass` or `-m moduleName/mainClass` specifies both the Java module and the entry-point class. If a module contains multiple classes with `main`, specify the class explicitly to avoid ambiguity.

### 8.4. Creating a Modular JAR

~~~bash
jar --create --file greeting-modular.jar \
    --main-class vn.example.greeting.Main \
    -C mods/vn.example.greeting .
~~~

PowerShell single-line equivalent:

~~~powershell
jar --create --file greeting-modular.jar --main-class vn.example.greeting.Main -C mods/vn.example.greeting .
~~~

Inspect:

~~~bash
jar --describe-module --file greeting-modular.jar
jar --list --file greeting-modular.jar
jar --validate --file greeting-modular.jar
~~~

A **modular JAR** includes `module-info.class` at the archive root, distinguishing it from an ordinary JAR without a module descriptor. `--main-class` records the module's main class without manually assembling manifest text.

Run the modular JAR on the module path:

~~~bash
java --module-path greeting-modular.jar \
    --module vn.example.greeting
~~~

PowerShell single-line equivalent:

~~~powershell
java --module-path greeting-modular.jar --module vn.example.greeting
~~~

Or specify the entry point explicitly:

~~~bash
java --module-path greeting-modular.jar \
    --module vn.example.greeting/vn.example.greeting.Main
~~~

Do not drop `module-info.java` onto a legacy ordinary classpath and assume JPMS checks will apply. On the module path, the compiler and launcher enforce **module readability, exports, and opens** per the declared descriptor.

## 9. Building a Custom Runtime Image with jlink

A Java JAR normally requires a Java runtime on the target host. For a **modular application**, `jlink` combines the required JDK modules and application modules into a tailored runtime image.

From `java25-modular`, after creating `greeting-modular.jar`:

~~~bash
jlink --module-path greeting-modular.jar \
    --add-modules vn.example.greeting \
    --launcher greeting=vn.example.greeting/vn.example.greeting.Main \
    --output runtime-image
~~~

PowerShell single-line equivalent:

~~~powershell
jlink --module-path greeting-modular.jar --add-modules vn.example.greeting --launcher greeting=vn.example.greeting/vn.example.greeting.Main --output runtime-image
~~~

`jlink` locates standard JDK modules in the running JDK's `jmods` directory if not supplied separately. Verify the generated runtime image:

~~~bash
runtime-image/bin/java --list-modules
runtime-image/bin/greeting An
~~~

On Windows, invoke the executables as:

~~~powershell
.\runtime-image\bin\java.exe --list-modules
.\runtime-image\bin\greeting.exe An
~~~

Keep in mind:

- A runtime image is built for the **OS and architecture matching the JDK and linking tools**; do not copy a Windows image onto Linux.
- Not all libraries in large applications include JPMS module descriptors. Evaluate how to handle non-modular dependencies; `jlink` enforces strict module graph rules and is not an automatic drop-in for every classpath app.
- A custom runtime image is a deployment artifact; you must still monitor Java 25 security updates and **rebuild the image** whenever the underlying JDK is patched.
- `jlink` handles runtime composition; it does not replace OS-native package/installer systems.

## 10. Packaging an Application with jpackage

`jpackage` creates an application image or native installer tailored to the target operating system. It is a good fit when distributing **desktop or command-line applications** with a bundled launcher and runtime.

For the ordinary JAR `hello-java25.jar` built in Section 6, copy the JAR into a dedicated input directory named `package-input`:

In Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force package-input | Out-Null
Copy-Item hello-java25.jar package-input/
~~~

In Bash:

~~~bash
mkdir -p package-input
cp hello-java25.jar package-input/
~~~

~~~text
java25-packaging/
├── hello-java25.jar
└── package-input/
    └── hello-java25.jar
~~~

Then run:

~~~bash
jpackage --type app-image \
    --name Java25Hello \
    --input package-input \
    --main-jar hello-java25.jar \
    --main-class vn.example.java25.Main \
    --dest packages
~~~

PowerShell single-line equivalent:

~~~powershell
jpackage --type app-image --name Java25Hello --input package-input --main-jar hello-java25.jar --main-class vn.example.java25.Main --dest packages --win-console
~~~

`--type app-image` creates an **application image directory** containing the launcher and runtime; it does not produce an MSI/DEB/DMG installer. For native installers, pick the OS-appropriate package type and prepare that OS's packaging toolchain.

On Windows, pass `--win-console` for command-line programs that need console output and interaction. This is a **Windows-specific option**; omit it from `jpackage` commands on Linux or macOS.

**Practical warning:** never pass `--input .` when the project folder contains source files, test reports, secrets, or unrelated build outputs, because `jpackage` bundles the contents of the input directory. Always use a staging folder holding only distributable artifacts.

For named Java module apps, `jpackage` also supports `--module-path` and `--module`; you do not need to flatten everything into an ordinary JAR just to build a launcher.

## 11. Verifying Outputs and Reproducibility

### 11.1. Minimal Verification Matrix

| Test Case | Command or Action | Expected Outcome |
| --- | --- | --- |
| Correct JDK | `java -version`, `javac -version` | Both match selected JDK 25 |
| Run compact source | `java Hello.java` | Prints message, no preview needed |
| Pass arguments | `java Hello.java Lan` | `Lan` read from `args` |
| Generate class file | `javac --release 25 -d out ...` | `.class` placed under matching package path |
| Run class | `java --class-path out vn.example.java25.Main` | `main` runs successfully |
| Check bytecode | `javap -verbose ...` | Class-file major 69 for Java 25 target |
| Build JAR | `jar --create --file ... --main-class ...` | Valid manifest, classes in right paths |
| Run JAR | `java -jar hello-java25.jar` | Program runs properly |
| Compile module | `javac --module-source-path ... -m ...` | `module-info.class` generated |
| Run modular JAR | `java --module-path ... --module ...` | Module resolves and launcher runs |
| jlink | Create runtime image and run launcher | Runtime includes required modules |
| jpackage | `--type app-image` | OS-matching app image created |

### 11.2. Why Not Check Only “exit code = 0”?

For distributed applications, verify:

1. **Bytecode target:** check with `javap` and `--release`.
2. **Main-Class/ModuleMainClass:** ensure the launcher resolves the right entry point.
3. **Resources:** config and resource files are present at the expected archive paths.
4. **Dependency resolution:** every required library is available at runtime.
5. **Execution behavior:** run a smoke test of the final artifact with representative arguments.
6. **Target environment:** matching JDK/runtime, architecture, paths, and permissions.
7. **Reproducibility:** record JDK distribution + patch, build tool/plugin versions, and artifact checksums in CI/CD.
8. **Supply-chain security:** verify dependency provenance and apply security patches when rebuilding images.

A JAR that runs on a developer laptop can still fail on a server if the runtime or an external dependency is missing. Testing the final artifact in a production-like environment is part of packaging.

## 12. Common Errors and Troubleshooting

### 12.1. 'java' works but 'javac' is not recognized

**Cause:** `PATH` points to a runtime-only install, no JDK is installed, or `JAVA_HOME/bin` is missing from `PATH`.

**Resolution:** inspect `java -version`, `javac -version`, and which executables the shell resolves. Use a real JDK 25 for compilation; do not rely on IDE messages if the terminal uses a different JDK.

### 12.2. error: release version 25 not supported

**Cause:** the active `javac` compiler is older than needed to support `--release 25`.

**Resolution:** switch to JDK 25 or a newer toolchain supporting release 25; confirm with `javac -version`. Do not change the command to `--release 17` if the source uses Java 25 APIs or features.

### 12.3. preview features are disabled

You may be using an older JDK to compile compact source files or features that were still in preview prior to Java 25. In Java 25, compact source files and instance main methods are **final**, so verify you are actually using **JDK 25** rather than adding `--enable-preview` from outdated guides.

**Exception:** if your application uses *another feature* that is still in preview in your JDK, it needs its own opt-in rules. This lesson does not use preview features.

### 12.4. Could not find or load main class

**Common causes:** wrong classpath root, typing `Main` instead of `vn.example.java25.Main`, or omitting `-d out` so classes end up in the wrong folder hierarchy.

**Resolution:** inspect `jar --list` or the `out` folder, compare against the `package` declaration, and launch using the FQCN.

### 12.5. no main manifest attribute

**Cause:** the JAR lacks an appropriate `Main-Class` manifest entry, or the wrong class was packaged.

**Resolution:** rebuild with `jar --create --main-class vn.example.java25.Main ...`, check the manifest, and run `java -jar`. For modular JARs, verify via `jar --describe-module` and launch via the module path as needed.

### 12.6. UnsupportedClassVersionError

**Cause:** the running JVM cannot load the bytecode's major version—for example, class version 69 on a Java runtime older than 25.

**Resolution:** upgrade the target runtime to the required version, or intentionally compile for an older release if code and APIs are compatible. Never manually hex-edit `.class` files.

### 12.7. NoClassDefFoundError when running a JAR

**Cause:** missing runtime dependencies or version conflicts; `jar --create` for an ordinary JAR does not bundle libraries from `lib`.

**Resolution:** check the classpath/module path, manifest `Class-Path`, Maven/Gradle dependency graph, and packaging plugin. Avoid copying ad-hoc JARs from a personal laptop into production.

### 12.8. Confusing Classpath and Module Path

**Symptom:** `java -jar` skips module readability enforcement performed by `java --module-path ... -m ...`, or modules fail to resolve.

**Resolution:** when using JPMS, keep `module-info.class` at the modular JAR root, configure the module path, and declare dependencies/exports/opens deliberately. Do not treat classpath and module path semantics as equivalent.

### 12.9. jlink or jpackage Fails on Another Machine

**Cause:** OS/CPU architecture mismatch, missing packaging tools, invalid module graph, or missing resources/native libraries.

**Resolution:** build on the matching target OS/architecture, inspect with `--list-modules` and `jar --describe-module`, and verify package contents. For installers, review the OS toolchain prerequisites for `jpackage` in the JDK 25 documentation.

## 13. Recommended Progression as a Project Grows

~~~mermaid
flowchart TD
    A[Prototype idea with compact source] --> B{Does the program need to grow?}
    B -- Not yet --> C[java FileName.java]
    B -- Yes --> D[Named packages + classes]
    D --> E[Maven/Gradle JDK 25 toolchain]
    E --> F[javac --release 25 and tests]
    F --> G{Need named JPMS modules?}
    G -- No --> H[Executable JAR / distribution]
    G -- Yes --> I[Modular JAR]
    I --> J[jlink runtime image when appropriate]
    H --> K[jpackage if bundling app with runtime]
    J --> K
    K --> L[Test artifact on target OS]
~~~

Choose the approach based on **scale and distribution needs**:

- Quick algorithm test or Java 25 experiment: `java Hello.java`.
- Simple internal CLI: explicit classes, Maven/Gradle, and a JAR with `Main-Class`.
- Multiple packages/APIs and dependencies: use a build tool to manage compilation, tests, and distribution.
- Application needing strict JPMS boundaries: named modules and modular JARs.
- Desktop/CLI product requiring a bundled runtime: `jpackage`, or `jlink` combined with packaging.
- Spring Boot server app: use the framework's packaging plugin and runtime/container per operational standards—do not replace dependency management with hand-rolled `jar` commands.

Java 25 also brings enhancements like **ScopedValue, the KDF API, AOT cache, and JFR**. Their presence does not change the fundamentals of `java`, `javac`, classpath, modules, and JARs. When adopting any new feature, check that **feature's finalized/preview status** before choosing compiler flags.

## 14. Exercises and Completion Criteria

### Exercise A — Compact Source File

Create `Hello.java` without a class declaration, using `void main(String[] args)` and `IO.println`. Run it with 0 and 1 arguments and explain how the JVM locates and invokes `main`.

**Pass criteria:** `java Hello.java` runs on JDK 25 with no preview flag and reads `args` accurately.

### Exercise B — Source vs. Class

Compile `Hello.java` into `out`, then switch to `Main.java` in package `vn.example.java25`. Compare running in source-file mode against persistent `.class` files on disk.

**Pass criteria:** `java --class-path out vn.example.java25.Main` runs cleanly, and you can explain FQCN and `--release 25`.

### Exercise C — Executable JAR

Build `hello-java25.jar` with `jar --create --main-class`, inspect contents via `jar --list`, and run with `java -jar`. Add a resource file and verify its path inside the archive.

**Pass criteria:** the JAR executes independently of the source folder with a valid manifest and no hardcoded classpath to loose `.class` files.

### Exercise D — Java Module

Create `module-info.java` and compile module `vn.example.greeting`. Run the module from `mods`, package a modular JAR, and inspect its module descriptor.

**Pass criteria:** `jar --describe-module` displays the named module and `java --module-path ... -m ...` runs cleanly.

### Exercise E — Runtime/Application Image

Create a runtime image via `jlink` for the modular JAR, or an app image via `jpackage` for the ordinary JAR. Record the JDK build, OS, architecture, and smoke-test results.

**Pass criteria:** the launcher runs on the intended target environment and you can distinguish portable JARs from OS-specific images.

### Self-Assessment Checklist

- [ ] `java`, `javac`, `jar`, `jlink`, and `jpackage` all come from the chosen JDK 25.
- [ ] Can run a compact source file (`void main()` / `IO.println`) without enabling preview.
- [ ] Understand when source-file mode compiles transiently versus when `javac` writes persistent `.class` files.
- [ ] Can compile a named package using `javac --release 25 -d out` and launch by FQCN.
- [ ] Can check class-file major version 69 for Java 25 targets.
- [ ] Can build a JAR with `Main-Class`, validate the archive, and run `java -jar`.
- [ ] Can distinguish external dependencies from code packaged in an ordinary JAR.
- [ ] Can compile, run, and package a named Java module when JPMS is needed.
- [ ] Understand the roles of `jlink` and `jpackage`, including OS/architecture constraints.
- [ ] Test final output artifacts, dependency lists, and JDK patch levels.

## 15. Official References

Guidance and syntax in this lesson are based on **JDK 25** documentation, focusing on tools still current in modern Java:

1. [Oracle Java 25 – Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): writing compact sources, `java.lang.IO`, launcher rules, and compilation.
2. [JEP 512 – Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): finalized feature status in Java 25.
3. [Oracle Java 25 – The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): source-file mode, class launcher, JAR, and module launcher.
4. [Oracle Java 25 – The javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `-d`, classpath, and module path.
5. [Oracle Java 25 – The jar Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html): `--create`, `--main-class`, `--list`, `--validate`, and modular JARs.
6. [Oracle Java 25 – The jlink Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html): building runtime images from modules.
7. [Oracle Java 25 – The jpackage Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jpackage.html): application images and native packages.
8. [Oracle Java 25 – Basic Packaging](https://docs.oracle.com/en/java/javase/25/jpackage/basic-packaging.html): packaging examples with and without Java modules.

**Expected outcome:** learners can walk through the complete cycle—**Java 25 source → direct execution → class files → executable/modular JAR → runtime/application image when needed**—understanding each entry point, classpath/module path semantics, and deployment constraints. These practices remain directly applicable for building, testing, and distributing modern Java applications and lay a solid foundation before adopting advanced Java 25 APIs.
