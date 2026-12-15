# Goals of Distributing a Java Application with Its Required Runtime

## 1. Why Package the Runtime as Well?

When developing a Java application, a familiar command might be:

~~~bash
java -jar my-app.jar
~~~

However, that command **depends on the user's machine already having Java installed** or having a compatible runtime. The target machine must also have the right version, the right architecture, system libraries, and environment configuration. For desktop applications or tools installed for end users, requiring them to install and configure Java beforehand often increases support costs.

The goal of **distributing an application with its required runtime** is to create a release in which **the application and a Java runtime sufficient to run it** are packaged together. Users open a **launcher** or run a **native installer** like any ordinary application; they do not have to manually configure `JAVA_HOME`, `PATH`, or install a separate JDK/JRE to run that specific release.

Conceptual model:

~~~text
Developer / CI Machine                            User Machine
----------------------                            ------------
Java Source Code                                  Application Distribution
     |                                                   |
javac, jar / build tool                                  |
     |                                                   v
Application JAR or module                  +---------------------------+
     |                                     | Platform-specific launcher|
     +--> Analyze modules with jdeps       | App JAR / resources       |
     |                                     | Bundled Java runtime      |
     +--> jlink: create runtime image ---->| Required native libraries |
     |                                     +---------------------------+
     +--> jpackage: create app image                     |
                / installer                              v
                                                   Run application
                                               without system Java
~~~

**Key focus:** "With its runtime" does not mean bundling the entire development JDK. A good distribution typically contains a **runtime image** consisting of the required Java modules, launchers, and application files; it does not necessarily include `javac`, JDK source code, Javadoc, or development tools.

### Current Feature Status

- `jlink` is used to create a **custom runtime image** from JDK modules (along with compatible modules).
- `jpackage` creates an **application image** or **installer** containing a launcher, the application, and the runtime.
- `jpackage` was introduced in Java 14 as an incubating tool (JEP 343), and became a **standard tool starting in Java 16** (JEP 392). The standard release uses the `jdk.jpackage` module, not the historical incubating module.
- The workflows in this lesson work with **JDK 17+** on supported platforms, without using deprecated incubating syntax.

## 2. Distribution Goals That Must Be Met Together

Instead of merely asking "does it run on my machine?", define the **release contract**:

| Goal | Practical Meaning | How to Verify |
| --- | --- | --- |
| **No separate Java installation required** | Launcher runs using the runtime inside the distribution | Test on a clean machine without system Java |
| **Runtime version control** | Application runs with the corresponding bundled JDK/JRE | Check the runtime version and module list in the image |
| **Complete dependencies** | Includes required JDK modules, JARs, resources, and native libraries | Exercise all business flows, not just the startup screen |
| **OS / CPU match** | Image and launcher match Windows, macOS, or Linux and its architecture | Build and test on the target platform |
| **Easy to install and launch** | Provides a launcher/icon/installer if needed | Test launching, installing, and uninstalling |
| **Security updatability** | Has a rebuild process when the JDK or libraries receive patches | Manage versions, SBOM, and release lifecycle |
| **Diagnosability** | Knows app/runtime versions and logs as required | Smoke test + inspect logs/exceptions at runtime |
| **No unnecessary bloat** | Removes unneeded modules and files without breaking functionality | Compare size against real integration testing |

**Important trade-off:** A runtime with fewer modules can reduce size and attack surface, but **missing a dynamically used module** can let a program pass a smoke test and later fail in a rarely used feature. Do not trade correctness for a few megabytes without thorough testing.

## 3. Distinguishing Four Easily Confused Artifacts

### 3.1. Application-Only JAR

~~~text
my-app.jar
~~~

A JAR contains bytecode, resources, and metadata according to packaging conventions. An executable JAR has `Main-Class` in its manifest and can be run via `java -jar`, but it **does not contain a Java runtime by itself**.

If the program depends on third-party libraries, how the JAR is built also affects dependency loading: you might use a classpath of multiple JARs, a fat/uber JAR produced by a build tool, or a launcher-supported mechanism. Do not assume every `jar --create` automatically collects dependencies.

### 3.2. Runtime Image Created by `jlink`

~~~text
custom-runtime/
  bin/
  conf/
  legal/
  lib/
  release
  ...
~~~

This is a **Java runtime** linked from a set of modules. It can run classes/JARs if the required modules are present, but it **is not yet an application distribution with its own native launcher**. The actual directory layout may vary by JDK and platform.

### 3.3. Application Image Created by `jpackage`

~~~text
PackagedHello/
  PackagedHello.exe           (example on Windows)
  app/
    packaged-hello.jar
    ...
  runtime/
    lib/
      modules
    ...
~~~

This is an **illustrative directory layout** of a Windows application image. `jpackage` provides the launcher and arranges the application and runtime into a single distribution unit. Directory names and specific files may vary by JDK/platform; do not write automation that relies on every internal path without inspecting the specific image.

The **app image** can be tested directly. For end users, it can be distributed according to appropriate policy or used as input to create an installer.

### 3.4. Platform-Specific Installer

An installer uses the operating system's familiar format, for example:
- Windows: `exe` or `msi`.
- macOS: `pkg` or `dmg`.
- Linux: `deb` or `rpm`.

Installers typically provide installation, shortcut configuration, and uninstallation depending on the format, options, and supporting tools. **An installer is not a "single Java runtime that runs everywhere"**: each platform requires generating the appropriate format and runtime.

### Summary Table

| Artifact | Contains app code? | Contains Java runtime? | Intended for end users? |
| --- | --- | --- | --- |
| Regular JAR | Yes | **No** | Possible, but users need a compatible Java |
| `jlink` runtime image | Not necessarily | **Yes** | A component, insufficient without the app |
| `jpackage --type app-image` | Yes | **Yes** | Can be run from the image on the matching platform |
| `jpackage` native installer | Yes | **Yes** (under typical configuration) | Yes: installs the application the OS way |

## 4. Does `jpackage` Generate the Runtime Automatically or Use One You Provide?

`jpackage` takes **the application's JAR or modules** and creates an application image. You have two main choices:

### Option A — Let `jpackage` Generate the Runtime Automatically

~~~bash
jpackage --type app-image --name DemoApp --input input --main-jar demo.jar --main-class Main --dest release
~~~

This is a **sample command**: it assumes `input/demo.jar`, class `Main`, and a suitable output directory exist. Without **`--runtime-image`**, `jpackage` uses `jlink` internally to link a runtime. For non-modular applications running via the classpath, the default module set may be **broader** than actually needed. To add modules or customize linking, use `--add-modules`, `--module-path`, or `--jlink-options` as appropriate.

**Pros:** fewer steps, easy to get a first working build.

**Cons:** the auto-generated runtime is not necessarily the smallest or inclusive of all dynamic components of the app; testing is still required.

### Option B — Build a Custom Runtime with `jlink`, Then Pass It via `--runtime-image`

~~~bash
jlink --add-modules java.base,java.logging --output custom-runtime
jpackage --type app-image --name DemoApp --input input --main-jar demo.jar --main-class Main --runtime-image custom-runtime --dest release
~~~

This is a **sample command** when you know the application only needs those modules and `input/demo.jar` is available. `jlink` produces a runtime with an explicitly chosen module set; `jpackage` **embeds that runtime into the application image**.

**Pros:** full control over the module list, runtime policy, and size.

**Cons:** you are responsible for ensuring sufficient modules, service providers, native libraries, and compatibility.

**Do not confuse:** `--runtime-image` is the **path to an already-created runtime image**, not a direct path to an arbitrary JDK installation or a `.jar` file. For a runtime created by `jlink`, pass the **`jlink` output** directory.

## 5. Identifying the "Required Runtime" with `jdeps` and Understanding Its Limits

`jdeps` is a tool that analyzes bytecode dependencies. It can help find **JDK modules directly referenced** by an application/JAR.

For example, an application using `java.util.logging.Logger` will have a dependency on the `java.logging` module. For a simple JAR, the command:

~~~bash
jdeps --print-module-deps input/packaged-hello.jar
~~~

returns in the verified example:

~~~text
java.base,java.logging
~~~

From this, you can build a runtime with:

~~~bash
jlink --add-modules java.base,java.logging --strip-debug --no-man-pages --no-header-files --output runtime
~~~

Options:
- `--add-modules`: root modules to include in the image; `jlink` also resolves required module dependencies.
- `--strip-debug`: strips debug information in the image as supported by the tool.
- `--no-man-pages`: omits man pages.
- `--no-header-files`: omits development header files.
- `--output runtime`: path to the new runtime image directory (should not be a directory already holding arbitrary data).

### 5.1. `jdeps` Does Not See Every Dynamic Usage Path

Static analysis **has limits** if the application uses:
- Reflection such as `Class.forName("...")` with type names constructed at runtime.
- `ServiceLoader` or plugin mechanisms that locate implementations via service providers.
- JNI/native code, off-JVM libraries, and certain dynamic module-loading techniques.
- Frameworks that generate proxies or load classes from configuration, manifests, or string names.
- Features depending on charsets, security providers, locales, or database drivers that are rarely invoked.

Therefore, `jdeps` gives a **starting hint**, not proof that the runtime is complete. For service providers in the module layer, consider `jlink --bind-services` when appropriate, and add any required dependent modules. Only include providers that are actually meaningful to the product so you do not pull in too many modules.

### 5.2. Distinguishing JDK Modules from Third-Party Libraries

`java.base` and `java.logging` are Java platform modules. However, an application JAR may also depend on `jackson`, a JDBC driver, a logging backend, or internal libraries.

`jlink` **does not automatically package all third-party JARs into the application payload**. When using `jpackage --input input` for a non-modular application, you must place all required JARs/resources into `input` and ensure an appropriate classpath/manifest/launcher setup.

If the application is configured as **modular**, the module set and distribution approach differ; see Section 10. For modular JARs placed on the module path, module dependencies must resolve consistently.

## 6. Runnable Java Program: Building an Application to Package

We use a small program with a real dependency on `java.logging` so that `jdeps` detects both `java.base` and `java.logging`.

Save the following content to **`PackagedHello.java`**:

~~~java
import java.util.logging.Logger;

public class PackagedHello {
    public static void main(String[] args) {
        Logger logger = Logger.getLogger(PackagedHello.class.getName());
        System.out.println("App started");
        System.out.println("Logger: " + logger.getName());
        System.out.println("Arguments: " + String.join(",", args));
    }
}
~~~

This code uses official APIs available across many Java versions and runs on **Java 17+**. It intentionally does **not** print the runtime version so that the lesson's stdout stays consistent across compatible JDKs.

### 6.1. Compile and Create the JAR

Run the commands in **PowerShell on Windows**, from the directory containing `PackagedHello.java`, with JDK 17+ installed on the **build machine**:

~~~powershell
New-Item -ItemType Directory -Force -Path classes,input,release | Out-Null

javac -encoding UTF-8 --release 17 -d classes PackagedHello.java

jar --create --file input/packaged-hello.jar --main-class PackagedHello -C classes .

java -jar input/packaged-hello.jar course
~~~

**Verified test run stdout:**

~~~text
App started
Logger: PackagedHello
Arguments: course
~~~

`jar --create` with `--main-class PackagedHello` writes `Main-Class` to the manifest so the JAR can be run with `java -jar`. The `-C classes .` option adds the compiled files to the JAR. For larger applications, use a build tool such as Maven or Gradle to build artifacts and manage dependencies instead of copying manually.

### 6.2. Inspect Java Module Dependencies

~~~powershell
jdeps --print-module-deps input/packaged-hello.jar
~~~

**Verified output:**

~~~text
java.base,java.logging
~~~

`java.base` provides core APIs, and `java.logging` provides `Logger`. Do not automatically conclude that every other application needs only these two modules. `jdeps` output must be confirmed by an actual build and functional tests.

### 6.3. Create a Trimmed Runtime

~~~powershell
jlink --add-modules java.base,java.logging --strip-debug --no-man-pages --no-header-files --output runtime
~~~

After this command, the `runtime` directory contains a Java runtime image. A simple check on Windows:

~~~powershell
Test-Path .\runtime\lib\modules
.\runtime\bin\java.exe --list-modules
~~~

In the actual run on the verification environment, `--list-modules` showed `java.base@24.0.2` and `java.logging@24.0.2`, because the **JDK used to create the image was JDK 24**. If built with JDK 17 or 21, the **version in the runtime will differ accordingly**. The two modules were selected via `--add-modules`, not as two separate application artifacts.

**Important point:** `javac --release 17` only sets **Java 17 language/API and bytecode compatibility** for the program. It **does not downgrade the version of modules in the runtime** that `jlink`/`jpackage` builds from the active JDK. To distribute a runtime of a specific JDK version, use the toolchain and modules of that JDK version.

### 6.4. Create an Application Image with the Newly Built Runtime

~~~powershell
jpackage --type app-image --name PackagedHello --input input --main-jar packaged-hello.jar --main-class PackagedHello --runtime-image runtime --win-console --dest release
~~~

Explanation of each part:

| Option | Meaning |
| --- | --- |
| `--type app-image` | Creates an **application image** for testing, without creating an installer |
| `--name PackagedHello` | Application and launcher name |
| `--input input` | Directory containing JARs and resources to include in the app |
| `--main-jar packaged-hello.jar` | Main JAR, as a relative path **inside `input`** |
| `--main-class PackagedHello` | Class containing `public static void main(String[] args)` |
| `--runtime-image runtime` | Runtime created by `jlink` in the previous step |
| `--win-console` | Creates a console launcher on **Windows** so stdout is visible |
| `--dest release` | Output directory; the application image will be created underneath it |

`--win-console` is a **Windows-specific** option and is not portable to macOS/Linux. For GUI applications, enabling a console is unnecessary; for CLI examples where stdout must be seen, enabling it aids testing.

**Do not use `--module` and `--main-jar` together**: one specifies a **modular main application**, while the other specifies a **non-modular main JAR**.

### 6.5. Run the Packaged Launcher

~~~powershell
.\release\PackagedHello\PackagedHello.exe course

Test-Path .\release\PackagedHello\runtime\lib\modules
~~~

**Verified launcher stdout:**

~~~text
App started
Logger: PackagedHello
Arguments: course
~~~

**`Test-Path` result in the test run:**

~~~text
True
~~~

This verifies:
1. The launcher `PackagedHello.exe` was created.
2. The application runs from the **application image** rather than invoking `java -jar` directly.
3. The image has a **bundled runtime** directory containing the Java runtime image's `lib/modules`.

In the verification environment, the launcher worked after `jpackage` created the image with `--runtime-image`; the runtime used was linked from the JDK running the tool.

**Distinguishing local checks from deployment checks:** The build machine has a JDK installed. A real release must also be tested **on a compatible Windows machine without a separate Java installation**, to confirm that all paths and launchers work independently of system Java.

### 6.6. Verification Results in the Practice Environment

The full workflow was executed, not merely inferred from documentation:

| Step | Result |
| --- | --- |
| `javac -encoding UTF-8 --release 17` | Succeeded |
| `jar --create --main-class` | Succeeded |
| `java -jar ... course` | Printed the exact 3 lines |
| `jdeps --print-module-deps` | `java.base,java.logging` |
| `jlink --add-modules java.base,java.logging` | Runtime image created |
| `jpackage --type app-image --runtime-image` | Windows application image created |
| `PackagedHello.exe course` | Printed the exact 3 lines as the direct run |
| `runtime/lib/modules` inside application image | Present |

Note that the run was performed on **JDK 24 (toolchain) while compiling bytecode with `--release 17`**. This is an important point to state clearly when evaluating reproducibility: **the bundled runtime is the runtime of the linking JDK toolchain**, not "Java 17" simply because of the `--release 17` flag.

## 7. What If `--runtime-image` Is Omitted?

You can choose to let `jpackage` generate the Java runtime automatically:

~~~powershell
jpackage --type app-image --name PackagedHelloAuto --input input --main-jar packaged-hello.jar --main-class PackagedHello --win-console --dest release
~~~

The command above is a variant with the same program structure: `jpackage` creates the runtime using `jlink` when `--runtime-image` is omitted. This is often a good way to produce a **first working build** before optimizing modules.

A separate test on the build machine confirmed that when `--runtime-image` is omitted, `jpackage` still produces an app image with a launcher and `runtime/lib/modules`, and the launcher starts successfully.

**Comparing the two strategies:**

| Criterion | Auto-generated Runtime | Custom `jlink` Runtime |
| --- | --- | --- |
| Number of steps | Fewer | More |
| Module control | Based on `jpackage` defaults/options | Explicitly chosen via `jlink --add-modules` |
| Size | May be larger | May be smaller if only needed modules are included |
| Risk of missing dynamically used modules | Still present, requires testing | Needs closer testing due to aggressive trimming |
| Build reproducibility | Must pin JDK and options | Must pin JDK, module list, and options |
| Testability | Requires end-to-end testing | Requires end-to-end testing |

**There is no rule that "auto is always N times larger than custom"**. Size depends on the JDK version, modules, service providers, native libraries, and build options. Local tests showed a noticeable size difference between the two approaches, but one machine's megabyte count should not be treated as a universal benchmark for every application.

## 8. An Application Image Does Not Mean a Single Binary File

Sometimes users hear "self-contained" and assume "sending a single `.exe` file is enough." That is **not true** for a standard application image.

In a Windows app image, `PackagedHello.exe` is the **launcher**, which requires the accompanying files in the `app` and `runtime` directories. Copying the `.exe` alone to another directory or deleting `runtime` can prevent the application from running.

### When Distributing an App Image as a Directory

- Keep the directory tree produced by `jpackage` intact.
- Compress/distribute the entire directory if release policy allows.
- Extract and test the launcher from its final location.
- Ensure file permissions, execute permissions, and accompanying files are not broken during extraction.
- Do not assume internal file details are a stable API across versions.

### When a Standard Installation Experience Is Needed

Create a platform-specific native installer, either from the built application or from a tested app image. Example command pattern (platform-dependent, not an executed example):

~~~powershell
# Windows, when suitable installer creation tools are available:
jpackage --type exe --name PackagedHello --input input --main-jar packaged-hello.jar --main-class PackagedHello --runtime-image runtime --win-console --dest release
~~~

**Prerequisites:** Packaging `exe`/`msi` on Windows may require additional system tools (such as a WiX version compatible with the JDK), while macOS and Linux have their own requirements for code signing or packaging. Run `jpackage --help` and check the documentation for the **exact JDK version in use** before applying. Never assume that a machine with only a JDK can always build every installer format.

## 9. Building for the Right OS and Architecture

`jpackage` creates **platform-dependent** applications and installers; it is not an automatic cross-compiler. An app image built on Windows does not become a macOS/Linux application when copied to another system.

| Build Platform | Typical Launcher / App Image | Possible Installers |
| --- | --- | --- |
| Windows | `.exe` launcher with `app`/`runtime` directories | `exe`, `msi` |
| macOS | `.app` bundle with launcher, app, and runtime | `dmg`, `pkg` |
| Linux | Launcher and directory containing app/runtime | `deb`, `rpm` depending on distro and tooling |

**Important:** You must control both the **CPU architecture** (such as x64/arm64) and the OS name. If the application uses JNI or native libraries, those files must match the target OS/architecture.

### 9.1. Organizing a Release Pipeline

A relatively safe pipeline:

~~~text
Commit / release tag
    |
    +-- Build & test Java code
    |
    +-- Matrix:
          Windows x64   -> jpackage app-image -> smoke test -> installer -> sign -> publish
          macOS arm64   -> jpackage app-image -> smoke test -> installer -> sign/notarize -> publish
          Linux x64     -> jpackage app-image -> smoke test -> deb/rpm -> publish
    |
    +-- Security scan, manifest/SBOM, checksums, release notes
    |
    +-- Run tests in an environment without system JDK/JRE
~~~

This is a **suggested workflow diagram**, not directly executable commands. Build on runners/machines matching each OS and architecture. Code signing, notarization, licensing, and distribution steps depend on the release channel.

### 9.2. "No System Java Needed" Does Not Mean No OS Dependencies

The application may still depend on:
- Operating system libraries for graphics, audio, TLS, or native functionality.
- Native DLL/`.so`/`.dylib` files provided by the application or third parties.
- File/configuration access, certificates, or proxy settings on the target machine.
- CPU architecture, OS version, user permissions, and security restrictions.
- Resources such as fonts, codecs, GUI libraries, or specific drivers.

The bundled runtime resolves the **Java runtime dependency**; it does not automatically guarantee the application runs on **every OS version**.

## 10. Non-Modular JAR vs. Modular Application

### 10.1. Non-Modular: `--main-jar`

If the application runs via a standard classpath/JAR, use:

~~~bash
jpackage --type app-image --name DemoApp --input input --main-jar demo.jar --main-class com.example.Main --dest release
~~~

`--main-jar` looks up the JAR inside the `--input` directory. When an app has multiple JARs, resources, and config files, place all files needed for distribution into input. Do not forget database drivers or dependencies that only appear on rarely executed paths.

### 10.2. Modular: `--module`

If the application has `module-info.java` and is packaged according to the Java Platform Module System (JPMS), you can use:

~~~bash
jpackage --type app-image --name DemoApp --module-path mods --module com.example.app/com.example.app.Main --dest release
~~~

This is a **template command**, requiring a real modular application with a matching module name, main class, and module path. `jpackage` can include the main module and transitive module dependencies in the runtime. When additional JDK modules or providers are needed, specify `--add-modules`, `--module-path`, and `--jlink-options` as appropriate.

**Do not mix arbitrarily:** `--main-jar` and `--module` specify two **mutually exclusive** ways of selecting the main application.

### 10.3. Considering Converting to Modules Just for Packaging

It is not necessary to convert an entire legacy/classpath application to JPMS just to build an application image. `jpackage` supports **both non-modular and modular** applications. Choosing modules should be based on architecture, the ability to modularize dependencies, strong encapsulation needs, and maintainability—not solely to spare users from installing Java.

## 11. Version Compatibility: Four Different Questions

A distributed release involves multiple "versions":

1. **Source/bytecode target:** `javac --release 17` compiles classes and APIs targeting Java 17.
2. **JDK running the tools:** the JDK you use to invoke `jlink` and `jpackage`, e.g., 17, 21, or another supported release.
3. **Actual bundled runtime:** the runtime modules/binaries built or supplied via `--runtime-image`.
4. **Application version:** `--app-version` or the version recorded in manifest/release metadata.

Example: You can compile source with JDK 24 using `--release 17`, then run `jlink` with JDK 24. The resulting app image still bundles a **Java 24 runtime**, not Java 17. If users expect the runtime version to be a specific LTS release, the build pipeline must **pin the toolchain** and verify the output.

### 11.1. Why You Should Not Arbitrarily Mix Runtimes from Different JDKs

`jlink` operates on modules and runtime files belonging to a single JDK line. `jmods` modules and native libraries must be compatible and aligned in version and architecture. Do not manually mix JDK 17 modules with a different native runtime to form an unsupported configuration.

To safely control the runtime, use a verified JDK and build the image in a reproducible pipeline; when a build JDK differs from the target runtime, understand each tool's compatibility limits and test the final artifact.

### 11.2. A Distribution Does Not Auto-Update When System Java Is Upgraded

One benefit of a bundled runtime is independence from system Java. The flip side: **updating the system JDK/JRE does not automatically patch the runtime inside the application**. The application owner must:

- Track security patches for the JDK line in use.
- Rebuild the app image/installer with the updated runtime.
- Ship the new release through the application's update mechanism.
- Run regression tests on the target OS after changing the runtime.

This is a key operational responsibility of "self-contained" distribution.

## 12. Components to Verify Before Releasing

### 12.1. Java Modules

Run `jdeps`, use `jlink` or let `jpackage` link automatically, then verify with `--list-modules` and feature tests.

### 12.2. Java Libraries

Confirm all JARs/runtime resources are packaged. If using Maven/Gradle, check `runtimeClasspath` or the equivalent configuration, not just `compileClasspath`.

### 12.3. Service Providers and Reflection

Test:
- JDBC drivers loaded via `DriverManager`.
- `ServiceLoader`, and providers for logging/crypto/locale when present.
- Class names from configuration or reflection.
- Serialization, dependency injection, and framework proxies.

These mechanisms may not be fully captured by static `jdeps` alone; consider `--bind-services` or explicit module additions based on empirical evidence.

### 12.4. Native Libraries and Paths

Verify how DLL/`.so`/`.dylib` files are loaded, execute permissions, and where configurations/logs are written. **Do not assume the installation directory is always writable**; many OSes enforce strict permissions on application directories. User data should be stored in an OS-appropriate application data location, without modifying files directly inside the runtime image.

### 12.5. Operations and Distribution

- Copyrights and licenses of the Java runtime + bundled libraries.
- Code signing and installer notarization/trust mechanisms depending on OS.
- SBOM and checksums to verify artifacts.
- Metadata including app version, vendor, and description.
- Installation, launch, update, and uninstallation scenarios.
- Data protection checks and ensuring no secrets/API keys are packaged inside JARs or images.

## 13. When to Use Which Approach?

| Scenario | Suitable Starting Choice |
| --- | --- |
| Desktop app for users without Java | `jpackage --type app-image`, then create a native installer if needed |
| Internal CLI tool on Windows | App image with `--win-console` to see stdout/stderr |
| App needing only a few JDK modules, size matters | `jdeps` + `jlink` + `jpackage --runtime-image` |
| Non-modular app with many dependencies | Standardize JAR/input; let `jpackage` create the runtime first, then optimize once tested |
| Explicit JPMS/modular app | `jpackage --module-path --module` |
| Multiple OSes/CPUs | Corresponding build/test matrix; never reuse an image across OSes |
| Backend deployed only in containers | Can use a container image with a suitable runtime or other runtime mechanism; `jpackage` is not required |
| Delivering only a library for another Java app | Typically publish a JAR/library; no separate runtime needed per library |

**Note:** A Java backend running in a container or a web application served through a browser can have a completely different distribution model from a desktop app. "Bundling a runtime" still makes sense inside a container image, but creating a native launcher/installer with `jpackage` is not necessary for every case.

## 14. Common Mistakes and How to Fix Them

### Mistake A — Shipping Only a JAR and Telling Users Java Is Not Needed

~~~text
my-app.jar
~~~

This is just a JAR. If users run it with `java -jar`, they still need a suitable Java runtime on the target machine.

**Fix:** distribute an app image or installer with a bundled runtime, or provide a clear Java installation procedure if the product does not require being self-contained.

### Mistake B — Sending Only the `.exe` Launcher File

The launcher may depend on the `app` and `runtime` directories in the same image. Copying the `.exe` alone usually breaks the application.

**Fix:** keep the entire application image structure intact or ship a properly built installer.

### Mistake C — Believing `--release 17` Makes the Bundled Runtime Java 17

`--release` controls **compilation target**, not the JDK version used by `jlink`.

**Fix:** pin the desired toolchain/runtime and verify `runtime/bin/java --list-modules` or runtime metadata.

### Mistake D — Using Only `jdeps` Output as the Entire Runtime

The runtime may miss service providers, dynamically loaded modules, or rarely used features.

**Fix:** run integration tests; add required modules/providers to the image based on evidence. Do not shrink the runtime until you understand the full impact.

### Mistake E — Forgetting Dependency JARs and Resources

`jlink` handles runtime modules; it does not automatically bundle all application dependencies into the package.

**Fix:** prepare `--input` completely, verify classpath/manifest or JPMS packaging paths, and test the packaged artifact rather than only running in the IDE.

### Mistake F — Using a Windows-Built Image for a macOS Release

`jpackage` does not automatically produce multi-platform outputs from a single build.

**Fix:** build on runners matching the target OS and CPU architecture.

### Mistake G — Building an Installer Without Testing the App Image First

If the launcher or runtime image is broken, the installer will install an application that fails to start.

**Fix:** use `--type app-image` as a preliminary test step, run the launcher from the output directory, and run automated smoke tests.

### Mistake H — Missing Native Installer Creation Tools

On Windows, depending on the JDK and format, `jpackage` may require a compatible WiX. macOS/Linux have their own tools, certificates, or build environments.

**Fix:** check `jpackage --help` and the requirements of the specific OS / JDK. Do not equate building an app image with being able to build every installer.

### Mistake I — Believing Self-Contained Means Running on Every OS

An app image contains a native launcher and OS/CPU-specific native/JVM files.

**Fix:** explicitly declare the support matrix, build and test per target environment, and verify non-Java native dependencies.

### Mistake J — Forgetting to Update the Runtime

System Java gets patched while the app image still contains an outdated runtime.

**Fix:** include the runtime in security patch plans, rebuild, and re-release via versioned release processes.

### Mistake K — Optimizing by Arbitrarily Deleting Files Inside the Runtime

Runtime files contain components necessary for module loading or native code execution.

**Fix:** use officially supported `jlink` and `jpackage` options; do not manually delete files whose purpose you do not understand.

## 15. Self-Check Exercises

### Exercise 1 — Identifying the Artifact

You have `report.jar` and the command `java -jar report.jar`. Do users need Java?

**Answer:** Yes, under this model the target machine must have a compatible Java runtime. A JAR by itself **does not bundle a runtime**.

### Exercise 2 — Choosing the Fastest Way to Create an App Image

A non-modular application has `input/demo.jar` and `com.example.Main`. Create an app image without specifying a custom runtime.

**Model Answer:**

~~~bash
jpackage --type app-image --name Demo --input input --main-jar demo.jar --main-class com.example.Main --dest release
~~~

`jpackage` will create a runtime for the image from the tool's JDK according to current options. This is a **sample** command; real JAR and class names are required.

### Exercise 3 — Optimizing Modules

`jdeps --print-module-deps input/packaged-hello.jar` returns `java.base,java.logging`. Which `jlink` command fits the verified example?

**Answer:**

~~~bash
jlink --add-modules java.base,java.logging --output runtime
~~~

You can add `--strip-debug --no-man-pages --no-header-files` to reduce auxiliary data when building the runtime. Full testing is still required, especially if the program uses reflection/providers.

### Exercise 4 — Comparing Two Versions

An application is compiled with `javac --release 17`, but the image is created using `jlink` from JDK 24. Is the runtime in the image Java 17 or 24?

**Answer:** The runtime image is linked from **JDK 24 modules**, so it is a **24** runtime, while the application bytecode is compiled targeting **Java 17**. A program compiled for Java 17 can run on a Java 24 runtime if compatible, but the `--release` flag does not determine the runtime version.

### Exercise 5 — Why Is an App Image Larger Than a JAR?

A few-KB JAR produces an app image of tens of MB. Did `jpackage` make a mistake?

**Answer:** Not necessarily. An app image contains **Java runtime modules, a native launcher, and support files**, not just application bytecode. Size depends on modules/OS/JDK and can be substantial even for a simple app. To reduce it, identify needed modules and use `jlink` without dropping functionality.

### Exercise 6 — Testing on a Clean Machine

A Windows release runs on a developer machine that already has Java installed. Is that enough to claim "users don't need Java"?

**Answer:** **Not yet**. You must test on a compatible test machine without system Java, keep the full app image intact, verify the bundled runtime, and test key business flows. A developer machine can inadvertently mask missing dependencies.

### Exercise 7 — `ServiceLoader` and a Runtime Missing Providers

After linking a minimal runtime, the app opens its initial screen, but a feature using `ServiceLoader` fails. Why?

**Answer:** Static `jdeps` analysis may not reveal dynamically selected providers. Inspect services/providers, add modules or use `--bind-services` if appropriate, and re-test the packaged app.

### Exercise 8 — App-Image vs. Installer

You just created `release/PackagedHello` containing a launcher and runtime. Can it be treated as a ready-to-install `.msi` on Windows?

**Answer:** No. That is an **application image**. To get an `msi` or `exe` installer, run `jpackage` with the appropriate package type, meet the system's installer creation tool requirements, and test install/uninstall.

## 16. Release Checklist for Applications with a Bundled Runtime

- [ ] Clearly define supported **OS, CPU architecture, and minimum versions**.
- [ ] Verify application artifacts (JAR/modules/resources/dependencies) are complete.
- [ ] Pin JDK toolchain, build options, and runtime version per policy.
- [ ] Analyze JDK modules with `jdeps` and check dynamic dependencies.
- [ ] Choose `jpackage` auto-runtime or verified custom `jlink`.
- [ ] Build the app image first; run the launcher directly with real arguments.
- [ ] Confirm the image contains an **internal runtime**, not just a launcher file.
- [ ] Test on a clean machine **without system Java installed**.
- [ ] Test rarely used dependencies, service providers, native libraries, and data paths.
- [ ] Evaluate size, startup, resource usage, and overhead of the bundled runtime.
- [ ] Create the installer, code sign, and test install/uninstall when required by the distribution channel.
- [ ] Record version, checksums, SBOM, and release notes for traceability.
- [ ] Maintain a process to update the **bundled JDK runtime** when security patches appear.
- [ ] Do not embed secrets inside JARs or unprotected configuration files.

## 17. Conclusion

**The goal of packaging a Java application with its runtime is to simplify running and deploying the application for end users**, while keeping control over required Java dependencies. To achieve that goal:

1. A **JAR** contains application code, but typically does not include a runtime.
2. **`jlink`** creates a Java runtime image from selected modules.
3. **`jpackage`** combines the application, launcher, and runtime into an **app image** or **native installer**.
4. You can **let `jpackage` link the runtime automatically** or **supply a `jlink`-created runtime** via `--runtime-image`.
5. **`jdeps` is a starting point for finding modules**, not a replacement for testing dynamic loading, providers, and native dependencies.
6. A distribution **requiring no system Java** must still match the target **OS/CPU, permissions, native libraries, and security patches**.
7. Always test **the final product itself** on a clean machine; an app that runs in the IDE does not prove the release is complete.

**Official and current references:**
- [Oracle JDK 21 — `jpackage` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jpackage.html): package types, `--runtime-image`, `--main-jar`, `--module`, and link options.
- [Oracle JDK 21 — Packaging Overview](https://docs.oracle.com/en/java/javase/21/jpackage/packaging-overview.html): application image, bundled runtime, and OS-specific dependencies.
- [Oracle JDK 21 — Java Runtime Modifications](https://docs.oracle.com/en/java/javase/21/jpackage/java-runtime-modifications.html): creating and using custom runtimes.
- [Oracle JDK 21 — `jlink` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jlink.html): creating a custom runtime image.
- [Oracle JDK 21 — `jdeps` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html): inspecting module dependencies.
- [OpenJDK JEP 392 — Packaging Tool](https://openjdk.org/jeps/392): `jpackage` becoming an official tool in Java 16.
- [OpenJDK JEP 282 — jlink](https://openjdk.org/jeps/282): the Java runtime image linker.
