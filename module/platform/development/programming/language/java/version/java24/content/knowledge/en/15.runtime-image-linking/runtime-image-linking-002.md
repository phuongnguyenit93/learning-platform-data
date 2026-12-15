# Distinguishing JMOD, Modular JAR, jimage, and Runtime Image

## 1. Four Terms Easily Confused When Using `jlink`

In the Java Platform Module System (JPMS), modules can be **packaged** for distribution, **passed into the linking tool**, or **already reside inside a Java runtime**. The terms **modular JAR**, **JMOD**, **jimage**, and **runtime image** are not four names for the same file type:

- **Modular JAR (`.jar`)**: a ZIP/JAR package containing `.class` files, resources, and **`module-info.class`** at the root; usable on the **module path at compile time and runtime**, and also usable as input to `jlink`.
- **JMOD (`.jmod`)**: a module package intended primarily for **compile time / link time**, capable of containing native libraries, native commands, headers, and configuration; **not an artifact for `java` to load/run directly at runtime**.
- **jimage**: the **JDK/HotSpot implementation-specific container format** storing classes/resources of multiple linked modules, typically found at **`<runtime>/lib/modules`**. The `jimage` tool reads/inspects this container.
- **Runtime image**: the **entire linked runtime directory tree** such as `bin/java`, `lib/modules`, native libraries, configuration, and legal notices. It is the **output of `jlink`**, not a single `.jimage` file.

This lesson is part of the **Runtime Image Linking** chapter of module **JAVA_VERSION_JAVA24**. The goal is to choose the right format for **development, library distribution, creating minimal runtimes, and operating applications**, while understanding the changes introduced by **JEP 493 — Linking Run-Time Images without JMODs** in Java 24.

> **Current status (November 29, 2026):** JPMS, `jmod`, `jlink`, and runtime images all remain valid across JDK 24–27. **JEP 493 was integrated in Java 24**, allowing certain JDK builds to link runtime images **without the JDK's own JMOD set**. This feature **must be enabled when building the JDK distribution**; not every JDK omits `jmods`. Since Java 24, Eclipse Temurin is an example distribution that enables this mechanism. Do not write new pipelines with a hard assumption that `$JAVA_HOME/jmods` always exists.

After this lesson, you will be able to answer: *"In what format should a library be published?"*, *"What does `lib/modules` contain?"*, *"Why does `jlink` still run without `jmods`?"*, *"Why is an image missing modules?"*, and *"Which tool should be used for inspection?"*

Authoritative sources: [JEP 493](https://openjdk.org/jeps/493), [Oracle JDK 24 — `jlink`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html), [Oracle JDK 24 — `jmod`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jmod.html), [Oracle JDK 24 — `jdk.jlink` module](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jlink/module-summary.html).

## 2. The Big Picture: From Source Code to Runtime Image

```mermaid
flowchart TD
    A[Java source + module-info.java] -->|javac| B[Compiled classes + module-info.class]
    B -->|jar --create| C[Modular JAR]
    B -->|jmod create| D[JMOD]
    C -->|jlink inputs| E[jlink resolves modules + dependencies]
    D -->|jlink inputs| E
    F[JDK modules: JMOD files OR linkable existing runtime] --> E
    E --> G[Custom runtime image directory]
    G --> H[bin/java and optional app launcher]
    G --> I[lib/modules: jimage container]
    G --> J[Native libraries / conf / legal / other runtime files]
    I -->|jimage list / info / verify| K[Inspect linked module resources]
```

In this diagram:

1. **`javac`** turns source files and `module-info.java` into `.class` files and `module-info.class`.
2. **`jar`** and **`jmod`** package a module for **two different purposes**.
3. **`jlink`** resolves the root module set and transitive dependencies (`requires` in `module-info.class`), then builds a **runtime image**. It accepts modular JARs, JMODs, or exploded modules as link inputs.
4. Inside the runtime image, many classes/resources are stored in **`lib/modules` in the jimage format**. This is **one part** of the runtime, not representative of the entire image.

Do not confuse a "**module image**" (the `lib/modules` container) with a "**runtime image**" (the entire directory). The name `jimage` is also used for the **CLI command** to inspect the container; the tool and format are related, though not the same concept.

## 3. Comparison Table of the Four Artifact Types

| Aspect | Modular JAR | JMOD | jimage (`lib/modules`) | Runtime image |
| --- | --- | --- | --- | --- |
| Form | A single `.jar` file | A single `.jmod` file | A single JDK-proprietary container file | **An entire directory** containing launchers, libraries, and resources |
| Core contents | `module-info.class`, bytecode, resources; ZIP/JAR-based | Module classes + native libs/commands, config, legal, headers… | Classes/resources of **multiple linked modules** | `bin/java`, `lib/modules`, native libs, `conf`, `legal`… depending on modules |
| Creation/packaging tool | `jar`; often via Maven/Gradle | `jmod create` | Created by the image build/link tool; **not** created with `jar` | `jlink`; sometimes `jpackage` invokes `jlink` |
| Inspection tool | `jar --list`, `jar --describe-module` | `jmod list`, `jmod describe` | `jimage list`, `jimage info`, `jimage verify` | `<image>/bin/java --list-modules`, inspect structure on disk |
| Used to **run modules** on the module path? | **Yes** with `java --module-path` | **No** (not a runtime module archive) | Do not pass this file directly to `--module-path` | **Yes**: run via `<image>/bin/java` |
| Used as **`jlink` input**? | **Yes** if explicit/linkable module | **Yes** | **No** passing an arbitrary `lib/modules` directly as a JMOD | **Conditionally from JDK 24**: a JDK built with `JEP 493` support can link from **its own runtime** |
| OS/CPU dependent? | Usually portable if bytecode-only | May contain native files/platform metadata | Tied to the JDK build and target platform | Usually **OS/CPU-dependent** and tied to deployment environment |
| Should it be published to Maven Central? | **Yes**, the standard choice | Usually **no** | No | Not as a Java library; can be published as a deployment bundle/container/image |

**In summary:** A modular JAR or JMOD is a **module source**; `jlink` creates a **runtime image**; jimage is **how the runtime stores module code/resources** inside that image. It is not "convert `.jar` into `.jimage` and run with `java -jar`."

## 4. Modular JAR: How to Publish a Module Usable at Runtime

### 4.1. Modular JARs Are Identified by `module-info.class`

An **explicit module** has a `module-info.java` descriptor compiled into `module-info.class` placed at the **root of the JAR**, for example:

```text
demo.app.jar
├── META-INF/MANIFEST.MF
├── module-info.class
└── demo/app/Main.class
```

A file with `Automatic-Module-Name` in its manifest **but missing `module-info.class`** is not an explicit modular JAR; it becomes an **automatic module** when placed on the module path. Automatic modules are convenient during JPMS migration, but **`jlink` does not support linking them as explicit modules**. For applications with such dependencies, a modularization strategy is needed, or non-modular libraries must stay outside the runtime image and be placed on the classpath as properly configured.

A modular JAR can:

- Be compiled as a dependency of another module via `javac --module-path`.
- Run directly with `java --module-path ... --module module/name.Main`.
- Be distributed via Maven/Gradle like a regular Java library.
- Be fed into `jlink` to be packaged alongside JDK modules into a runtime image.

**Not** all JARs with `Main-Class` in their manifest are modular JARs. Conversely, a modular JAR may have **no** entry point if it is a library module.

### 4.2. Example Declaring a Real Module

Create a source directory following this structure:

```text
src/
├── module-info.java
└── demo/
    └── app/
        └── Main.java
```

File `src/module-info.java`:

```java
module demo.app {
    requires java.logging;
}
```

File `src/demo/app/Main.java`:

```java
package demo.app;

import java.util.logging.Logger;

public class Main {
    private static final Logger LOG =
            Logger.getLogger(Main.class.getName());

    public static void main(String[] args) {
        LOG.info("Module demo.app is running");
        System.out.println("Java " + Runtime.version());
    }
}
```

`requires java.logging;` is an **explicit** dependency. `java.base` remains an implicit dependency of every normal Java module, so `jlink` must include it in the runtime image.

Example **bash commands on Linux/macOS** (run in the directory containing `src`):

```bash
java --version
javac --version
mkdir -p classes mlib
javac --release 24 -d classes src/module-info.java src/demo/app/Main.java
jar --create --file mlib/demo.app.jar -C classes .

# Verify a real descriptor is present
jar --describe-module --file mlib/demo.app.jar
jar --list --file mlib/demo.app.jar

# Run explicit module from modular JAR, WITHOUT jlink yet
java --module-path mlib --module demo.app/demo.app.Main
```

Here `--release 24` is for this Java 24 lesson; if publishing a library supporting older runtimes, choose a compatible `--release` and avoid new APIs/bytecode that do not exist on the target JDK. The `java` command prints the logging message and the actual runtime version; **do not hardcode the version number** if running on a different JDK.

**On Windows PowerShell**, you can create the two directories with `New-Item -ItemType Directory -Force classes,mlib`; the remaining `javac`, `jar`, and `java` commands have equivalent syntax. In a Windows terminal, the separator between **multiple entries** on the module path/classpath is `;`, whereas on Linux/macOS it is `:`. Since the example only has the `mlib` directory, no separator is needed.

## 5. JMOD: Packaging Modules for Compile/Link, Not for Running with `java`

### 5.1. Why Does a Separate Format Exist?

JARs suit portable Java classes and resources. However, the JDK itself and some specialized modules also need:

- **Native libraries** tied to an operating system and architecture.
- **Native commands** or launchers.
- **Header files**, JVM configuration, licenses, and deployment resources.
- **Target platform** metadata when preparing a runtime.

`jmod` allows collecting these parts into an artifact meant for **build/link time**. According to Oracle JDK 24, **JMOD is a transportable archive, not an executable/runtime module format**: you cannot use `java --module-path ... --module ...` to run a `.jmod` directly the way you run a modular JAR.

### 5.2. Creating and Inspecting an Experimental JMOD

From the `classes` compiled in Section 4, create **a JMOD of the `demo.app` module itself**:

```bash
mkdir -p jmod-out
jmod create --class-path classes jmod-out/demo.app.jmod
jmod describe jmod-out/demo.app.jmod
jmod list jmod-out/demo.app.jmod
```

These steps are **a format-distinction exercise**, not the recommended way to publish a pure Java library. In applications without native resources, **modular JAR remains the simpler choice**.

If native resources must be packaged, `jmod create` also supports `--libs`, `--cmds`, `--config`, `--header-files`, `--legal-notices`, and `--target-platform`. However, placing a native library inside a JMOD **does not automatically make it runnable on another OS**; you must build/test the image for the target platform.

**Test running with `jlink`** (into a **different** directory from the previously created output image):

```bash
jlink --module-path jmod-out \
      --add-modules demo.app \
      --launcher demo=demo.app/demo.app.Main \
      --output image-from-jmod

./image-from-jmod/bin/demo
```

The command runs successfully **thanks to the runtime image created by `jlink`**, not because the JVM reads `.jmod` directly at startup. Distinguish the three layers of operation: **JMOD is input → `jlink` is the tool → runtime image is the output**.

### 5.3. Is JMOD Still Needed Starting in Java 24?

**Yes, though not mandatory for every JDK or every workflow.** JMOD remains a valid `jlink` input, important for native resources and when linking an image for **another target platform** using an appropriate JMOD set. JEP 493 only removes **the mandatory dependency on the JMODs of the JDK running `jlink` itself**, on builds with the feature enabled; **it does not eliminate the JMOD format entirely**.

Do not "fix" a Temurin 24+ build without `jmods` by downloading random JMODs from another JDK and stuffing them into `$JAVA_HOME`. Version/vendor/platform mismatches can render the image invalid; use the built-in `jlink` mechanism or a compatible JMOD set tailored to the specific need.

## 6. `jimage`: Deployment Container at `lib/modules`

### 6.1. What Does the `lib/modules` File Contain?

Since JDK 9, a runtime image has a **`lib/modules`** file in the **jimage** format, containing many classes/resources of the modules included in the image. This is an **implementation-specific** format, not a ZIP/JAR and not a Maven artifact. In a normal JDK, this container holds parts of `java.base` and many JDK modules; in a minimal custom image, it holds only the linked modules.

Example:

```text
app-runtime/
├── bin/
│   ├── java
│   └── demo                 # launcher if jlink --launcher demo=... was used
├── conf/
├── legal/
└── lib/
    ├── modules              # A SINGLE jimage FILE; not a folder of JARs
    └── ...                  # shared libraries, config/internal data depending on platform
```

This is a **simplified diagram**. Executable names may be `java.exe`/`demo.exe` on Windows; actual directories and native libraries depend on the JDK, OS, and `jlink` configuration.

### 6.2. Inspecting Contents via the `jimage` Tool

After creating the custom runtime:

```bash
# Use jimage from the development JDK (minimal images usually lack the jimage tool)
jimage info app-runtime/lib/modules
jimage list app-runtime/lib/modules
jimage verify app-runtime/lib/modules
```

Main commands of `jimage`:

| Command | Purpose | Proves the application runs correctly? |
| --- | --- | --- |
| `jimage info image/lib/modules` | Reads metadata in the header | **No** |
| `jimage list image/lib/modules` | Lists entries/classes/resources by module | **No** |
| `jimage verify image/lib/modules` | Checks certain format conditions of `.class` entries | **No**, application still must be run |
| `jimage extract --dir out image/lib/modules` | Extracts entries for inspection | **No**; diagnostic use only, do not edit production images directly |

On Windows, pass a path like `.\\app-runtime\\lib\\modules` to `jimage.exe` appropriate for the shell. The `lib/modules` file is **not** designed to be opened with `jar --list`; likewise, `jimage` is not the command to inspect a normal modular JAR.

**Safety note:** `jimage extract` can create a very large number of files. Only use it in a separate inspection directory; never extract on top of a JDK installation directory or a deployed image.

### 6.3. The `jrt:/` Path Differs from a JAR Directory

The `jrt:/` filesystem API represents **the module resources of the current runtime**. For example, in `jlink --verbose` output when using JEP 493, the `java.base` module may appear as:

```text
Linking based on the current run-time image
java.base jrt:/java.base (run-time image)
```

This means `jlink` reads the module from **the runtime image prepared by the JDK build for linkable mode**, **not** that `jrt:/java.base` is a path to a modular JAR or a `.jmod`.

## 7. Runtime Image: Product Used to Run Applications

`jlink` combines a set of root modules with their transitive `requires` dependencies to produce a **runtime image**. A minimal image contains the Java launcher, VM native libraries, the `lib/modules` file, and necessary resources. When you want to **run an application without requiring users to install a full JDK**, you can distribute this runtime (and the application if needed) inside an appropriate installer package or container.

### 7.1. Creating a Runtime Containing the Application Module Itself

Continuing with the modular JAR from Section 4:

```bash
jlink \
    --module-path mlib \
    --add-modules demo.app \
    --launcher demo=demo.app/demo.app.Main \
    --output app-runtime \
    --no-header-files --no-man-pages

# Run the linked image
./app-runtime/bin/demo

# Or invoke the java launcher specifying module/main class explicitly
./app-runtime/bin/java --module demo.app/demo.app.Main

# Observe the modules present in the image
./app-runtime/bin/java --list-modules
```

This is illustrated on **JDK 24 or a newer JDK with the full `jlink` tool**. Depending on the distribution:

- JDK **with JMOD files**: `jlink` can use the application module in `mlib` and JDK modules from `$JAVA_HOME/jmods` if needed (following the tool's module path rules).
- JDK **without `jmods` but with JEP 493 enabled**: `jlink` can use the application module in `mlib`, while taking JDK modules from the **current runtime image**. There is no need to create `java.base.jmod` manually.
- If neither packaged modules nor the **link from runtime image** capability is present, a **suitable JDK build** must be used rather than just adding a JVM option when running the application.

Because module `demo.app` has `requires java.logging`, the image must contain at least `demo.app`, `java.logging`, and `java.base`. Running `--list-modules` is a direct verification step. You can use `jdeps --print-module-deps mlib/demo.app.jar` to check dependencies before linking; however, with an **explicit root module**, `jlink --add-modules demo.app` automatically computes the closure from the module graph.

**Important:** `jlink --output` requires an output path that **does not yet exist**. When creating a new image, use a new versioned directory name or clean the old image through a path-verified build step; do not directly overwrite a live running image.

### 7.2. Runtime Image Differs from Container Image and `jpackage`

A **runtime image** is a Java runtime directory tree; a **container image** such as OCI/Docker also includes layers, a base OS, an entrypoint, and deployment configuration. `jpackage` can create an **application image**, installer, or bundle containing a runtime and application launcher; if no runtime image is provided, `jpackage` typically uses `jlink` underneath.

Therefore:

- `jlink`: builds a **runtime image** from the module graph.
- `jpackage`: packages an **application with a runtime** and an installation/distribution experience.
- OCI/Docker: packages a **filesystem and OS environment** to run in container infrastructure.

A custom runtime image is not a **native executable of all application logic** and does not replace runtime testing. Other results such as **AOT class loading/linking cache (JEP 483)** in Java 24 are also **completely different** from `jlink` creating a runtime image: the AOT cache optimizes JVM work at startup, whereas `jlink` determines the **set of modules and runtime structure**.

## 8. JEP 493: Why `jlink` from Java 24 No Longer Always Needs `jmods`

### 8.1. Situation Before and After JEP 493

Before JDK 24, a JDK typically had two representations containing much duplicate content:

1. **`$JAVA_HOME/jmods/*.jmod`**: packaged modules for `jlink`.
2. **`$JAVA_HOME/lib/modules`**: classes/resources of modules **already linked** in the JDK runtime, in jimage format.

Due to duplication, a JDK distribution could consume considerable extra download/storage space. **JEP 493** allows a JDK build to have the capability of **linking from the current runtime image**, instead of always having to retain JMOD files as well. This is a **packaging and tooling optimization**; it does not change `requires`/`exports` semantics or turn a jimage into a modular JAR.

**Crucially:** `--enable-linkable-runtime` is an **option when building the JDK from OpenJDK source**, for example:

```bash
# Example for JDK distribution builders, NOT a java/jlink user command:
bash configure --enable-linkable-runtime
make images
```

That is **not** a command regular users should run in a normal Java project. There is no `java --enable-linkable-runtime` or `jlink --enable-linkable-runtime` syntax to "turn on" the feature in a prebuilt JDK that lacks support.

### 8.2. Checking the Current JDK Before Writing a Pipeline

```bash
java --version
jlink --help
```

In a JDK built with JEP 493 capability, the end of `jlink --help` may contain:

```text
Capabilities:
      Linking from run-time image enabled
```

Try linking a minimal runtime on the same platform:

```bash
jlink --add-modules java.base --output image-base --verbose
./image-base/bin/java --version
```

If using runtime-linking mode, `--verbose` may print `Linking based on the current run-time image` and list `jrt:/...` sources. On a JDK with JMODs, the sources may be `.jmod`. **Do not conclude that all JDK 24/25/26/27 releases print the same line**: it depends on the **vendor and how the JDK was built**.

### 8.3. Practical Limitations of JEP 493 to Know

1. **Does not allow including `jdk.jlink` again when linking from the runtime image under JEP 493.** This mechanism prevents creating a new image that could continue self-linking in an unsupported manner. If a build requires `jdk.jlink` or uses `--bind-services` and pulls it in, review the module graph, JDK build, and tool error.
2. **Cross-platform linking requires native modules for the target platform.** A JMOD-less JDK on Linux x64 does not contain Windows x64 native binaries to create a Windows image. For that need, you require a **target-platform JMOD set** compatible with the JDK used to link, or to build directly on the target platform.
3. **`ALL-MODULE-PATH` has a new requirement starting in JDK 24.** `jlink --add-modules ALL-MODULE-PATH` without an explicit `--module-path` reports an error; do not use the old trick to "link all JDK modules." For a small image, select only the root modules truly needed.
4. **Not a tool for linking arbitrary JARs.** Automatic modules on the module path cannot be directly linked by `jlink` as explicit modules. When legacy libraries must be packaged, check classpath execution or use a more suitable tool.
5. **JDK builds may still retain `jmods`.** `JEP 493` allows omitting them, **not forcing** every vendor to adopt that model; do not treat seeing `jmods` as an error or as a JDK "lacking Java 24."

**Real-world example, without extrapolating to every vendor:** [Eclipse Temurin 24 announced enabling JEP 493 starting in 24.0.0+36](https://adoptium.net/en-GB/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled). The distributor's article notes that download archives and installed sizes can decrease, and explains the `jdk.jlink` and `ALL-MODULE-PATH` errors. The size reduction figures are **specific to the distribution and packaging**, not an SLA for every custom runtime.

## 9. When to Choose Which Format and Tool?

| Practical goal | Where to start | Reason |
| --- | --- | --- |
| Publish a library or application module to Maven/Gradle | **Modular JAR** | Portable, usable on the module path at runtime and with `jlink` |
| Bundle native libraries, commands, headers into a module for linking | **JMOD** | Supports resource types outside normal JARs |
| Find out which modules/classes/resources are inside a custom runtime | **`jimage list`** on `lib/modules` | Inspects the actual container used by the runtime |
| Run Java without a full JDK on servers or containers | **`jlink` → runtime image** | Contains only required root modules and dependencies |
| Package an app/installer with a launcher and dedicated runtime | **`jpackage`** | Supports product distribution workflows; can accept an image from `jlink` |
| Compute root JDK modules of a JAR before linking | **`jdeps --print-module-deps`** | Analyzes statically determinable dependencies; requires testing reflection/services |
| Optimize JVM startup with class-loading profiles | **JEP 483 AOT cache**, not jimage/JMOD | Different optimization mechanism from image module selection |
| Create an image for a different OS/CPU from the build machine | **Build on target OS or use target JMOD set** | Runtime native binaries must match the platform |

**Choosing based on long-term support:** `jlink` and `jpackage` remain useful tools on newer JDKs. Java 24 has ended its regular release cycle, so in production choose a JDK/vendor still receiving security updates and use **that JDK's own toolchain/runtime** to build images. Do not take a Java 24 runtime image and graft Java 27 modules onto it merely because both are modular Java.

## 10. Troubleshooting Common Errors

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| Script reports `$JAVA_HOME/jmods` missing | JEP 493-built JDK omits packaged modules | Run `jlink --help`, look for `Linking from run-time image enabled`; do not fabricate dummy JMODs |
| `Error: module java.base not found` | `jlink` cannot find JDK modules and JDK lacks link-from-current-runtime support, or module path is misconfigured | Check JDK build, paths, `--verbose`; use a suitable JDK/linking source |
| `automatic module cannot be used with jlink` | Dependency is an automatic-module JAR lacking a real descriptor | Use an explicit modular JAR or leave legacy JARs outside the image via classpath strategy |
| `jlink ... jdk.jlink module` errors on a JMOD-less JDK | JEP 493 restriction when linking from runtime image, possibly pulled in via service binding | Exclude `jdk.jlink` from the image in this mode; if a toolchain is needed, keep a full JDK |
| `--add-modules ALL-MODULE-PATH` says module path must be specified | JDK 24+ behavior requires an explicit `--module-path` | Use an actual list of root modules; only use `ALL-MODULE-PATH` with an explicit module path |
| `java --module-path x.jmod` fails to run | JMOD is not a runtime format recognized by the module loader | Link into an image first, or use a modular JAR to run directly |
| `jar tf image/lib/modules` fails | `lib/modules` is **not a ZIP/JAR** | Use `jimage list image/lib/modules` |
| Image has `java.base` but app fails missing `java.sql`, `java.net.http`… | Insufficient root modules selected; dynamic/reflection/service providers missed | Run `java --list-modules` on the image; use `jdeps`, `--bind-services` where appropriate, integration tests |
| Image runs on Linux x64, fails on Windows/ARM | Runtime image contains platform-specific native binaries | Build the image for the target platform rather than copying images arbitrarily |
| Image is missing application `com.example` | Only JDK modules were linked; app stays in external JAR or omitted from `--add-modules` | Pick one strategy: link explicit app module or ship app JAR separately + matching launcher |
| `jimage` command does not exist in minimal custom image | The `jimage` tool resides in the JDK, not necessarily included in the image | Use `$JAVA_HOME/bin/jimage` from the development JDK to inspect `lib/modules` |
| Output image already exists | `jlink --output` does not overwrite an existing image | Create a new output directory, manage revisions, and test before deploying |

### 10.1. Why `jdeps` Alone Is Not Enough

`jdeps` analyzes known bytecode/descriptor dependencies. However, in an application using **reflection, `ServiceLoader`, JCA providers, JDBC drivers, serialization, or dynamic class loading**, modules needed at runtime may not show up fully in static analysis. Use `--bind-services` when providers need to be included, but verify the **actual module graph** and JEP 493's restriction on `jdk.jlink`. Run the image through integration tests in a production-like environment.

### 10.2. Verifying the Image on a Real Deployment Path

```bash
./app-runtime/bin/java --version
./app-runtime/bin/java --list-modules
./app-runtime/bin/demo
```

Minimum steps should include checking **exit codes**, class/module graph, native library configuration, TLS certificates, locales, providers, and business functionality. Do not evaluate solely by output directory size; shrinking size while dropping `jdk.crypto.ec` or `jdk.localedata` can break real features.

## 11. Relation to Java 24 and Current Releases

**What remains true on JDK 25–27:** modular JARs are a useful runtime module format; JMODs are valid for compile/link; `lib/modules` is a jimage container; `jlink` builds custom runtime images; `jpackage` supports app distribution. The JEP 493 capability of **not needing the JDK's own JMODs** continues to be an option determined by **how the distributor builds the JDK**, so always check `jlink --help` rather than relying on a single version number.

**What requires re-reading on upgrade:** `jlink` options and plugins can change. For instance, Java 24 `jlink` Javadoc still lists compression values `--compress=0/1/2`, whereas Java 27 recommends `--compress=zip-{0..9}` and marks the older numeric values as deprecated. Therefore, the main examples in this lesson **do not** depend on a specific compression flag; when optimizing size, consult `jlink --help` on the **JDK actually running**.

**Do not conflate mechanisms:** JDK 24 also includes **AOT class loading/linking (JEP 483)**, **Class-File API (JEP 484)**, **virtual threads improvements (JEP 491)**, Stream Gatherers, and post-quantum cryptography algorithms. Those features do not turn a JMOD/JAR into a jimage and do not automatically determine a runtime's module graph. Test image-linking, program correctness, startup/throughput, and security separately when upgrading.

## 12. Implementation Checklist and References

1. **Know the formats:** modular JARs have a descriptor for running/linking; JMODs are for compile/link; jimage lives at `lib/modules`; runtime images comprise the entire directory tree.
2. **Match the target JDK:** check `java --version`, `jlink --version`, platform, and vendor. Use a compatible toolchain and target modules.
3. **Detect JEP 493:** run `jlink --help`; **do not assume** `$JAVA_HOME/jmods` exists starting in JDK 24.
4. **Prepare root modules:** write `module-info.java` properly, put explicit modules on `--module-path`, and select appropriate `--add-modules`.
5. **Create image at a new path:** `jlink --module-path ... --add-modules ... --output ...`; avoid mixing JARs/JMODs from different JDK releases.
6. **Verify contents:** `<image>/bin/java --list-modules`, `jimage list <image>/lib/modules`, and runnable tests on the actual image.
7. **Check dynamic dependencies:** reflection, service providers, JDBC, security, locales, native libraries, and modules only used under specific inputs.
8. **Distribute safely:** pin versions, store provenance/SBOM, sign artifacts if required; release and update the **entire runtime image** when patching the JDK or libraries, rather than copying `lib/modules` piecemeal.
9. **If cross-platform:** build on target OS/CPU or use platform-matching JMODs; do not treat JEP 493 as a tool that compiles native binaries for other systems.
10. **Make sensible choices:** prefer modular JARs when publishing Java libraries; JMOD when native resources are truly needed; `jlink`/`jpackage` when a standalone runtime/installer is needed.

### Official Sources and Versioned Documentation

1. [OpenJDK — JEP 493: Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493): goal of reducing JDK size, supporting `jlink` using modules from the runtime image when built with this feature; limitations.
2. [Oracle Java 24 — `jlink` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html): describes linking modules, `--module-path`, `--add-modules`, `--output`, `--launcher`, and image options.
3. [Oracle Java 24 — `jmod` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jmod.html): JMOD as a **compile/link** format, not runtime; `create`, `list`, `describe` modes and native resources.
4. [Oracle Java 24 — `jdk.jlink` module](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.jlink/module-summary.html): roles of `jlink`, `jmod`, `jimage`, noting `jimage` is CLI-only without a corresponding `ToolProvider` API.
5. [Oracle Java 24 — `jdeps` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jdeps.html): `--print-module-deps` assists in identifying module sets for use with `jlink`.
6. [Oracle Java 27 — `jlink` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html): current `jlink` functionality, `--compress` value changes, reminder to read per release.
7. [Eclipse Temurin — JDK 24 enables JEP 493](https://adoptium.net/en-GB/news/2025/08/eclipse-temurin-jdk24-JEP493-enabled): vendor example **omitting the `jmods` directory**, recognizing `Linking from run-time image enabled`, `jdk.jlink`/`ALL-MODULE-PATH` errors, and cross-platform linking.
8. [Oracle Java 24 — Packaging Overview](https://docs.oracle.com/en/java/javase/24/jpackage/packaging-overview.html): distinguishes runtime images created by `jlink` from application images/installers created by `jpackage`.
9. [JEP 220 — Modular Run-Time Images](https://openjdk.org/jeps/220): origin of the runtime image format since Java 9; use only for foundational understanding, not to copy obsolete `rt.jar` management patterns.
