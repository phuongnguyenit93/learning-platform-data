# Distinguishing Application Packaging from Ahead-of-Time Compilation to Machine Code

## Lesson Objectives

When deploying Java, phrases like **"package into an EXE"**, **"build a JAR"**, **"compile Java"**, and **"create a native executable"** are easily confused. They describe **different operations** in the software development and distribution lifecycle. In particular, `jpackage` can produce an application with an `.exe` launcher on Windows, but that **does not mean the application's Java code has been ahead-of-time compiled into CPU machine code**.

After this lesson, you will be able to:

1. Distinguish **compiling Java source to bytecode**, **packaging classes/libraries into a JAR**, **creating an application image/installer with `jpackage`**, and **ahead-of-time (AOT) compiling into a native executable**.
2. Explain the roles of `javac`, `jar`, `java`, JVM/JIT, `jlink`, `jpackage`, and GraalVM `native-image` without confusing tool names with output artifacts.
3. Understand why having a platform-specific launcher and a bundled Java runtime **does not convert application bytecode into pre-compiled machine code inside a standalone file**.
4. Build a Java 17+ example with `javac` and `jar`, run it with `java -jar`, and then create an application image with `jpackage` to verify.
5. Know when to choose JAR distribution, a runtime-bundled app package, an OS installer, or AOT `native-image`.
6. Identify operating system, module, dependency, security, compatibility, and performance trade-offs when packaging.

**Current scope:** `jpackage` is a standard JDK tool, stable since **Java 16** and maintained across modern JDKs. Example steps use **JDK 17 or later**; do not use incubating `jpackage`, preview flags, or deprecated Java mechanisms. GraalVM Native Image concepts are presented according to current documentation and are **optional**, not assumed to be included in every JDK.

## 1. Four Very Different Operations

| Activity | Common Tools | Input | Primary Output | Converts Java code to machine code before running? |
| --- | --- | --- | --- | --- |
| Compiling Java source | `javac` | `.java` files | Bytecode in `.class` | **No**; `.class` is bytecode for the JVM |
| Bundling classes and resources | `jar`, Maven/Gradle | `.class`, resources, libraries | `.jar` file | **No**; a JAR is an archive format, not application machine code |
| Packaging for distribution | `jpackage` | JAR/modules and runtime image | Application image, launcher, OS installer | **Does not** compile the app into native machine code; includes a native launcher and runtime |
| AOT compiling to native | GraalVM `native-image` | Bytecode, metadata, libraries | Native executable for target OS/CPU | **Yes**, reachable code is compiled into an executable ahead of run time |

This is the most important distinction:

- **`javac`** is the standard Java compiler. It produces `.class` bytecode runnable on any JVM compatible with the target bytecode.
- **`jar`** merely organizes multiple files into an archive (ZIP-based in format) with a manifest/metadata. Giving a JAR a `Main-Class` tells `java -jar` the entry point; it **does not change the nature of bytecode**.
- **`jpackage`** produces an **application distribution**: an OS-appropriate launcher, application files, a generated/supplied Java runtime, and related resources. Even with a native launcher file, the application's Java classes still execute on the bundled JVM.
- **`native-image`** from GraalVM is an **AOT compilation** tool; it analyzes bytecode and creates a binary that runs directly on the target OS/CPU using runtime components embedded in the binary, **without starting a traditional Java JVM on the target machine**. It has its own limitations and configuration requirements, especially for reflection, dynamic proxies, JNI, and resources.

Using precise terminology prevents development teams from making false promises to end users—such as claiming "this app needs no JVM at all" when the installer simply **bundles a JVM**.

## 2. Flow from `.java` to the End User

```text
                Source HelloApp.java
                        |
                        v
                javac --release 17
                        |
                        v
                  HelloApp.class
                 (Java bytecode)
                        |
            +-----------+------------------+
            |                              |
            v                              v
        java -cp ...                  jar --create ...
      (JVM runs bytecode)                  |
                                           v
                                      hello-app.jar
                                           |
                           +---------------+-------------------+
                           |                                   |
                           v                                   v
                       java -jar                           jpackage
                           |                                   |
                           v                                   v
                JVM loads & runs bytecode              app image / installer
                 (interpreter / JIT)                   + OS launcher
                           |                           + JAR containing bytecode
                           |                           + bundled Java runtime
                           v                                   |
                  machine code at runtime                      v
                                                     run launcher -> bundled JVM
                                                         loads bytecode/JIT

               SEPARATE BRANCH: hello-app.jar
                           |
                           v
                   GraalVM native-image
                   (analyze and AOT compile)
                           |
                           v
                   Native executable
                   for target OS/CPU
```

Both `jpackage` and `native-image` can yield a file users double-click to launch, but their **execution mechanisms** differ. Looking only at the `.exe` extension, icon, or filename is not enough to tell whether an application was AOT-compiled.

### How Do Bytecode and Machine Code Differ?

Bytecode consists of intermediate instructions for the Java platform, with operations such as `getstatic`, `invokestatic`, or `invokevirtual`. These instructions are **not** the x86-64 or ARM64 instruction set. The JVM is the component that loads, verifies, and executes bytecode; the JVM can interpret instructions and/or use JIT compilation to produce machine code while the program runs.

Machine code consists of instructions for a **real CPU architecture**, loaded and executed by the operating system/processor. A native executable pre-built for a specific target typically does not have the same portability as Java bytecode.

### JIT Also Compiles to Machine Code — But at a Different Time

**Just-in-time compilation (JIT)** can translate hot/suitable bytecode into machine code **while the program is executing**. Its purpose is to optimize performance using runtime profiling; this does not mean `javac` emitted an `.exe` containing machine code for the whole app.

If a program is distributed with `jpackage`, the bundled JVM still uses JIT just as when running `java -jar`. Therefore, the accurate distinction is:

- **JIT:** runtime translation/optimization inside the JVM.
- **AOT Native Image:** creating a pre-compiled binary before the user runs it.
- **`jpackage`:** preparing a distribution artifact; not an AOT compiler for Java code.

## 3. What Does Packaging with jpackage Actually Produce?

`jpackage` is a JDK tool for creating a **self-contained Java application**. For a JAR application, the image typically contains:

- **Application:** the `.jar` file, dependency JARs, and other resources copied from the input directory.
- **Launcher:** a platform-appropriate launcher executable, such as `HelloBytecode.exe` on Windows or an executable inside `bin/` on Linux.
- **Runtime:** a generated or supplied Java runtime image so the app runs without requiring users to install a **separate system Java runtime**.
- **Configuration:** app metadata, main class/JAR, JVM options or arguments; optionally icons, shortcuts, and installer metadata.

`jpackage` can automatically invoke **`jlink`** to build the runtime when you do not pass `--runtime-image`. `jlink` links **Java runtime** modules into a runtime image; it is **not** a tool that compiles application Java classes into machine code.

An application image can look like:

```text
Linux (conceptual):
HelloBytecode/
  bin/HelloBytecode
  lib/
    app/hello-app.jar
    runtime/...

Windows (conceptual):
HelloBytecode/
  HelloBytecode.exe
  app/hello-app.jar
  runtime/...

macOS (conceptual):
HelloBytecode.app/
  Contents/MacOS/HelloBytecode
  Contents/app/hello-app.jar
  Contents/runtime/...
```

Internal directories and filenames can vary by JDK, configuration, and OS; do not rely on this internal layout as a stable API. The conceptual invariant is **a native launcher that starts a Java application running on the bundled runtime**.

**Important:** Seeing a native launcher file in `jpackage` output **does not prove the application code inside the JAR turned into machine code**. An `.msi`/`.exe` or `.dmg` installation file is an **OS native package/installer**, not automatically an AOT *native-image*.

## 4. Complete Java 17+ Example: From Source to Bytecode

Suppose you create a project directory with this layout:

```text
packaging-demo/
  src/
    lesson/
      packaging/
        HelloApp.java
  classes/      (created during compilation)
  input/        (holds the JAR for jpackage to read)
  dist/         (holds the app image)
```

Create **`src/lesson/packaging/HelloApp.java`**:

```java
package lesson.packaging;

public final class HelloApp {
    private HelloApp() {
    }

    private static int total(int a, int b) {
        return Math.addExact(a, b);
    }

    public static void main(String[] args) {
        System.out.println("message=Hello from Java");
        System.out.println("sum=" + total(7, 5));
    }
}
```

The program uses standard Java APIs in the `java.base` module. It does not depend on GUI, network, time, environment, or random numbers, so stdout is expected to be deterministic across all valid execution methods below.

### Step A — Prepare Directories

In a terminal inside `packaging-demo/`:

```bash
# Linux or macOS:
mkdir -p classes input dist
```

With **Windows PowerShell**, you can use:

```powershell
New-Item -ItemType Directory -Force -Path classes,input,dist | Out-Null
```

Create the source file at the exact path above (using an IDE or editor) before compiling; the example commands do not generate `HelloApp.java` themselves.

### Step B — javac: Compile to Bytecode

```bash
javac --release 17 -encoding UTF-8 -d classes src/lesson/packaging/HelloApp.java
```

`--release 17` tells the compiler to produce Java 17-compatible bytecode/APIs. `-d classes` specifies the destination directory, while package `lesson.packaging` determines the class path structure. After a successful run, you get:

```text
classes/
  lesson/
    packaging/
      HelloApp.class
```

This is a **Java bytecode** file, **not** a native executable `HelloApp.exe`. To verify using a JDK tool:

```bash
javap -c -classpath classes lesson.packaging.HelloApp
```

`javap -c` displays the **bytecode instructions** from the class file. That output is disassembly, not CPU machine code. You can check the target classfile version with `javap -verbose` if needed.

Run the class directly with the JVM:

```bash
java -cp classes lesson.packaging.HelloApp
```

**Expected exact stdout:**

```text
message=Hello from Java
sum=12
```

At this step, **there is no JAR, no installer, and no AOT native-image**. The JVM loads the class bytecode and executes it.

## 5. Next Step: `jar` Bundles Bytecode Without Changing Instruction Format

Create a JAR with `Main-Class` in the manifest:

```bash
jar --create --file input/hello-app.jar --main-class lesson.packaging.HelloApp -C classes .
```

Explanation:

- `--create`: creates a new JAR archive.
- `--file input/hello-app.jar`: specifies the output file.
- `--main-class lesson.packaging.HelloApp`: records the entry point in the manifest so `java -jar` knows which class to run.
- `-C classes .`: changes into `classes` while archiving, ensuring `lesson/packaging/HelloApp.class` sits at the proper path inside the archive.

Inspect the entries in the JAR:

```bash
jar --list --file input/hello-app.jar
```

You will see the `.class` file and manifest inside the archive (listing order may vary); you will **not** see application machine code merely because it was packaged as a JAR.

Run it:

```bash
java -jar input/hello-app.jar
```

**Expected stdout identical to running the class:**

```text
message=Hello from Java
sum=12
```

`java -jar` requires a compatible Java runtime on the running environment. A plain application JAR does not bundle a Java runtime unless you use another distribution workflow.

**A JAR is not a "Java exe" in the native sense:** it is an archive. `Main-Class` tells the Java launcher which program to start, but source code is not converted to CPU instructions when `jar` runs.

## 6. jpackage: Creating an Application Image with a Launcher and Bundled Runtime

Once `input/hello-app.jar` is ready, use **one** of the following two commands depending on your OS. Do not overwrite the output directory from a previous run without intentionally picking a new destination.

### On Linux or macOS

```bash
jpackage --type app-image --name HelloBytecode --input input --main-jar hello-app.jar --dest dist
```

### On Windows, When You Want to View Output in a Console

```powershell
jpackage --type app-image --name HelloBytecode --input input --main-jar hello-app.jar --dest dist --win-console
```

`--win-console` is Windows-only and appropriate for console demos. Do not pass it on Linux/macOS. For GUI applications, launcher/console setup differs.

**Option explanations:**

| Option | Meaning |
| --- | --- |
| `--type app-image` | Creates a runnable application directory/bundle, **not yet an OS installer** |
| `--name HelloBytecode` | Application/launcher name in the output |
| `--input input` | Directory containing application files to place into the image |
| `--main-jar hello-app.jar` | JAR filename inside `--input`, with manifest `Main-Class` |
| `--dest dist` | Location to write the application image |
| `--win-console` | On Windows: creates a launcher supporting console interaction |

Because `hello-app.jar` has `Main-Class`, `--main-class` is not needed here. If a JAR lacks a main class in its manifest, you can add `--main-class lesson.packaging.HelloApp` to specify it explicitly.

If `--runtime-image` is omitted, `jpackage` typically uses `jlink` to create the required Java runtime image based on the JDK configuration and app type. For a **non-modular JAR**, the runtime module set is chosen per the packaging JDK's rules; do not assume the runtime is automatically trimmed down to only `java.base` in every JDK version.

### Running the Application Image

On Linux, the launcher path is typically:

```bash
./dist/HelloBytecode/bin/HelloBytecode
```

On macOS:

```bash
./dist/HelloBytecode.app/Contents/MacOS/HelloBytecode
```

On Windows PowerShell:

```powershell
& ".\dist\HelloBytecode\HelloBytecode.exe"
```

**Expected stdout when the launcher runs in an appropriate console:**

```text
message=Hello from Java
sum=12
```

The exact launcher path should be confirmed on the image produced by your OS/JDK. In the Windows build, `--win-console` makes stdout observable in the console. For a desktop bundle started by double-clicking, there may be no console window to show output even while the program runs.

### What Changed After `jpackage`?

What changed is the **distribution method**: users receive a launcher, JAR, and bundled runtime. The target machine typically **does not need a separate JDK or JRE installed** to run the application from this image.

What did **not** change is the nature of `HelloApp`'s Java code: the `.class` file still resides in the JAR, and the bundled Java runtime still executes bytecode. Having a `.exe` launcher on Windows does **not** prove the body of `total(...)` was compiled into native machine instructions inside `HelloBytecode.exe`.

### Notes When External Library Dependencies Grow

If the program depends on other JARs, place all needed dependencies/resources into `--input` and ensure the classpath/module path configuration is right. `jpackage` **does not automatically resolve and download dependencies from Maven Central**, nor does it fix class-loading errors just because creating the launcher succeeded.

Testing must use the image itself on a machine/VM matching the target OS configuration. For complex desktop or modular apps, also check native libraries, permissions, services, fonts, locales, certificate stores, and drivers.

## 7. Packaging as an Installer Is a Separate Step

`--type app-image` creates an **application image**: a runnable/portable directory subject to OS constraints. If you want an **OS-compatible installer**, `jpackage` also supports:

| Build OS | Common Installer Formats |
| --- | --- |
| Windows | `--type exe`, `--type msi` |
| macOS | `--type dmg`, `--type pkg` |
| Linux | `--type deb`, `--type rpm` |

Example commands run **on the corresponding OS itself**:

```bash
# Windows:
jpackage --type msi --name HelloBytecode --input input --main-jar hello-app.jar --dest dist

# macOS:
jpackage --type dmg --name HelloBytecode --input input --main-jar hello-app.jar --dest dist

# Debian/Ubuntu Linux, when required packaging tools are installed:
jpackage --type deb --name HelloBytecode --input input --main-jar hello-app.jar --dest dist
```

These lines are **illustrative options per platform**, not all executed sequentially on one machine. Each format requires different auxiliary tools per OS/JDK (such as WiX on Windows or package-building tools on Linux). Check `jpackage --help` in the real environment for options and prerequisites.

**There is no direct cross-platform packaging support**: build compatible packages on the target OS itself. Producing a Windows MSI on Linux directly with `jpackage` is not a standard promised feature.

An installer can install shortcuts, add menu integration, supply app metadata, or run OS install/uninstall steps. This is a **distribution feature**, not a conversion of Java bytecode into native machine code.

## 8. `jlink` Builds a Runtime — It Does Not Compile the App to Machine Code

Another misconception: because `jpackage` invokes `jlink`, some people assume `jlink` is an AOT compiler. That is incorrect.

`jlink` creates a **custom Java runtime image** by assembling selected modules along with required Java runtime components. A simple application using only `java.base` can use:

```bash
jlink --add-modules java.base --output custom-runtime
```

Then pass that runtime to `jpackage` if appropriate:

```bash
jpackage --type app-image --name HelloBytecode --input input --main-jar hello-app.jar --runtime-image custom-runtime --dest dist
```

**Do not run this second `jpackage` command into the existing `dist/HelloBytecode` directory from Section 6** without picking a separate destination or intentionally cleaning first. Use a different output directory when comparing variants.

Keep in mind:

- `--runtime-image` requires a runtime image **matching the target OS/CPU**.
- Added modules must cover the real needs of the application, dependent libraries, and service providers. For larger apps, analyze modules with `jdeps` and test thoroughly on the image itself.
- `jlink` does not turn `lesson.packaging.HelloApp` into machine code ahead of run time; classes remain in the JAR.
- How `jpackage` automatically builds a runtime and handles service bindings can change across JDK versions. For example, starting in JDK 25, a runtime image auto-created by `jpackage` does not automatically bind all service providers as before; apps using `ServiceLoader` should explicitly verify modules/providers and configure `--jlink-options --bind-services` when needed. This is a current note, **not** a requirement for the `HelloApp` example that uses only `java.base`.

`jdeps --print-module-deps input/hello-app.jar` can check static module dependencies. However, with reflection, service loading, or optional features, static analysis **may not detect every runtime need**. Testing the packaged app remains essential.

## 9. AOT Native Compilation Is a Different Path: GraalVM Native Image

If the real requirement is **Java code compiled ahead of time into a native executable**, the appropriate tool may be **GraalVM Native Image**, not `jpackage`.

With a GraalVM installation including `native-image` and a complete native toolchain, you can try from the JAR that already has `Main-Class`:

```bash
native-image -jar input/hello-app.jar hello-native
```

This is an **optional step**, **not** included simply because a standard JDK 17 is installed. Check syntax and prerequisites against the GraalVM version you use. After a successful build, you typically get `hello-native` on Linux/macOS or `hello-native.exe` on Windows.

When running the executable built from this simple example, the **expected business stdout is still**:

```text
message=Hello from Java
sum=12
```

Under the hood, however, Native Image **analyzed and AOT-compiled** the bytecode along with required classes/runtime support for the target. It does not run by loading a JAR into a bundled HotSpot JVM like a `jpackage` bundle. The binary can still depend on the OS and environment native libraries, so "native" **does not automatically mean completely static or runnable on every OS**.

### Do Not Assume AOT Is Always Better

GraalVM Native Image can reduce startup time or memory footprint in many scenarios, but results depend on the application and configuration. Builds can consume more time and RAM; dynamic Java features such as reflection, dynamic class loading, proxies, resource access, JNI, and static initialization require explicit metadata or configuration.

Conversely, applications running on a JVM with JIT can optimize heavily for long-running workloads. **Do not assume one choice is always faster** simply because it does or does not have an `.exe` file; benchmark cold start, throughput, peak memory, and latency under realistic workloads.

### Summary Table

| Feature | JAR Run on JVM | Image/Installer from `jpackage` | Executable from Native Image |
| --- | --- | --- | --- |
| Main app code | `.class` bytecode | Bytecode inside JAR/module | AOT-compiled machine code |
| Execution mechanism | Pre-installed JVM | Bundled Java runtime/JVM | Native binary with Native Image runtime components |
| Separate Java needed on target machine? | Typically **yes**, a compatible runtime | **No**, runtime is bundled | **No** separate Java JVM needed, though OS libraries may be required |
| OS-specific launcher? | Not required | **Yes** | The native executable itself is the entry point |
| Can create OS installer? | Requires other tools or steps | **Yes**, that is `jpackage`'s purpose | Can be wrapped in an installer separately; Native Image primarily builds the binary |
| Artifact portability | Bytecode is relatively OS-independent if no native deps | Image/installer is OS/architecture-specific | Binary is OS/architecture-specific |
| Compiled to machine code at build time? | **No** | **No** | **Yes** |
| Can use JIT in a JVM runtime? | **Yes** | **Yes** | Does not run on the traditional HotSpot/JIT model |

"Has a bundled runtime" differs from "needs no runtime." An image from `jpackage` still runs **a Java runtime**—just one distributed alongside the product. Native Image also carries its own runtime support components, so avoid overclaiming that it has "no runtime at all."

## 10. Verifications to Perform Instead of Looking at File Extensions

### Verify the JAR Still Contains Class Bytecode

```bash
jar --list --file input/hello-app.jar
javap -c -classpath input/hello-app.jar lesson.packaging.HelloApp
```

`javap` output reveals JVM bytecode instructions. `jpackage` does not rewrite `.class` files into CPU machine code inside the JAR. You can inspect the app payload inside an image to confirm the JAR is still present; exact subpaths are layout details of the tool version.

### Verify the Image Contains a Runtime

Open the image directory and locate the Java runtime area; typical layouts in Section 3 illustrate the idea. Try running the image **on a test machine without a separate Java installation** matching the OS/architecture: the launcher can still run thanks to the bundled runtime (assuming other OS dependencies are satisfied).

### Verify Native Image Is Truly a Native Binary

Use `native-image` to build a binary, then run it **without calling `java -jar` or a JVM launcher**. On Linux you can use native file inspection tools (`file`, `ldd` where appropriate); on Windows check PE metadata; on macOS inspect Mach-O format. This is an artifact-inspection check, not a substitute for business-logic testing.

### Verify Performance with Metrics

Measure startup time, RSS/peak memory, warmup, throughput, distribution size, and build time. Compare under identical workloads and target OS/CPU. **Never conclude "EXE is faster than JAR"** when both files may boot the same JVM, or when timings mainly reflect disk cache and antivirus scanning.

## 11. Common Design Errors and Misplaced Expectations

**1. "`jpackage` compiles Java to machine code."** False. `jpackage` prepares a launcher, runtime, and application for distribution; `javac` already produced bytecode earlier. Having a native launcher does not mean business code was AOT-compiled.

**2. "`jar` creates a standalone program that needs no Java."** False. Manifest `Main-Class` indicates the entry point for `java -jar`; a JVM is still needed on the host unless a runtime is bundled separately.

**3. "`javac` always compiles to x86/ARM instructions."** False. `javac` produces Java class bytecode. JIT may produce machine code after the JVM starts running.

**4. "Not having to install a JRE means the program doesn't use a JVM."** False. A `jpackage` app image can contain its own Java runtime/JVM so users do not install one separately.

**5. "Any `.exe` file is native-compiled Java."** False. Installers, launchers, and AOT binaries can all carry the `.exe` extension while serving different roles.

**6. "You can build installers for every OS on one machine with `jpackage`."** False under official tool support: build each platform's formats on that platform itself with the matching toolchain.

**7. "`jlink` creates machine code for the application."** False. `jlink` creates a custom Java runtime from modules; it does not turn a JAR's logic into a native executable.

**8. "Packaging completely hides bytecode and intellectual property."** False. Bytecode inside JARs can still be extracted and analyzed with JDK tools or decompilers. Signing, obfuscation, access control, and threat modeling are separate topics.

**9. "One JAR automatically covers every dependency."** False. Required dependency JARs, native libraries, resources, and configs must be packaged properly. A successful build does not prove all runtime resources are present.

**10. "Native Image always runs faster than the JVM."** False as a blanket rule. It excels in certain metrics, whereas JVM/JIT can win on other workloads; verify with real benchmarks.

**11. "A generated installer is already code-signed."** False. Creating an installer does not automatically provide code signing, notarization, update policies, release certificates, or trusted download provenance. A controlled release pipeline is required.

**12. "An app image works on any OS just by renaming the launcher."** False. Runtimes, native launchers, libraries, and installers are bound to OS/architecture. `HelloBytecode.exe` on Windows does not become a Linux binary when renamed.

## 12. When to Choose Which Option?

### Distributing a JAR

Choose this when target servers or environments **already have an organization-managed Java runtime**, the app deploys via containers/orchestrators, or pipelines already manage the JVM. This is common for backends; Java bytecode is not locked into a desktop-specific installer.

### Distributing an App Image / Installer with `jpackage`

Choose this when **desktop users need convenient installation and launching** without managing a Java runtime themselves: icons, shortcuts, OS installers, and a bundled runtime. Users perceive it as a regular app, even though it still runs on the bundled Java runtime.

### Using GraalVM Native Image

Consider this when there are specific requirements around **cold start**, footprint, native binary deployment, or runtime constraints. Invest in verifying reflection/resources/native library compatibility and measuring real performance. Do not pick it just to get an `.exe`, since `jpackage` already solves launcher/installer creation without AOT.

### Using `jlink`

Use when you want to assemble a **module-trimmed Java runtime image** to bundle alongside an application. It complements `jpackage`; it is not a competitor replacing AOT `native-image`.

## 13. Practice Exercises with QA Criteria

### Exercise 1 — Three Ways to Run the Same Bytecode

From `HelloApp.java`, run `javac`, create a JAR with a manifest, and run with `java -cp` and `java -jar`. Compare both stdouts; they must match:

```text
message=Hello from Java
sum=12
```

Explain why both runs still use the JVM despite different command-line invocations.

### Exercise 2 — Creating an Application Image

Use `jpackage --type app-image` for your OS. Verify the image contains a launcher, app payload, and runtime; run the launcher on a compatible machine. Explain why the appearance of an `.exe` file or executable launcher **does not prove the entire application was AOT-compiled**.

### Exercise 3 — Identifying Bytecode Inside the JAR

Run `jar --list` and `javap -c` on the source JAR. List at least three kinds of bytecode instructions or JVM class components you observe. Answer: "Did any command from `jar` or `jpackage` translate `HelloApp.total(...)` into x86/ARM machine code?"

### Exercise 4 — Native Image as an Independent Option

If GraalVM Native Image is available, try `native-image -jar input/hello-app.jar hello-native`. Record the target OS/architecture and build prerequisites. Compare the artifact and runtime against the `jpackage` app image. If the tool is not installed, accurately describe the pipeline without falsely marking "binary built."

### Exercise 5 — Operating System Installer

On a matching OS with prerequisites installed, build an installer (`msi`, `dmg`, `deb`, or `rpm`). Distinguish launcher, app image, and installer. Test install/uninstall flows, shortcuts, and permissions instead of merely verifying a file appeared.

### Exercise 6 — Evaluating an Incorrect Statement

Evaluate the statement: "We used `jpackage` to output a Windows EXE, so the Java code is now machine code and the app no longer has a JVM." Break it down into **two independent claims**: (a) having an EXE launcher, and (b) bytecode and runtime execution mechanics. Provide a concise, accurate explanation.

### Exercise 7 — Real-World System

Suppose an application uses `ServiceLoader`, a JDBC driver, and resource files. Write a packaging dependency checklist covering runtime image/modules, service bindings, class path, and resource loading. Explain why a successful installer build does not guarantee all functional branches run correctly.

**Completion criteria:** Learners must accurately state the **input, output, compilation timing, and execution mechanism** of each tool, be able to run a Java class/JAR/app image themselves, and never equate "OS packaging" with "AOT compilation to machine code."

## 14. Official and Current References

- [Oracle Java SE 17 — javac](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html): compiling Java source to class bytecode, `--release` and `-d` options.
- [Oracle Java SE 17 — jar](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jar.html): creating archives, manifests, and main classes.
- [Oracle Java SE 17 — jpackage](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jpackage.html): `--type app-image`, `--input`, `--main-jar`, `--runtime-image`, installer formats.
- [Oracle Java SE 26 — Packaging Overview](https://docs.oracle.com/en/java/javase/26/jpackage/packaging-overview.html): application image structure, runtime requirements, per-OS build constraints, and building custom runtimes with `jlink`.
- [Oracle Java SE 17 — jlink](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jlink.html): creating custom runtime images from modules.
- [Oracle Java SE 17 — java](https://docs.oracle.com/en/java/javase/17/docs/specs/man/java.html): running classes, JARs, and modules with the Java launcher.
- [Oracle JAR File Specification](https://docs.oracle.com/en/java/javase/17/docs/specs/jar/jar.html): JAR archive format and `Main-Class` manifest attribute.
- [GraalVM Native Image — Reference Manual](https://www.graalvm.org/latest/reference-manual/native-image/): AOT from bytecode to native binary, runtime components, and reachability metadata requirements.

**Key takeaway:** **`javac` creates bytecode; `jar` packages bytecode; `jpackage` distributes an app with a launcher and Java runtime; `native-image` is an AOT tool that builds a native executable from bytecode.** An application can have an icon, an installer, and an `.exe` file while **Java code still runs on a bundled JVM**. Distinguish *packaging* from *compiling to machine code* by inspecting the artifact and execution mechanism, not by looking at file extensions.