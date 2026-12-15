# Analyzing Dependencies and Creating a Runtime Image with `jlink` (Java 9+)

`jdeps` and `jlink` are two core tools in the **Java Platform Module System (JPMS)** ecosystem, introduced in Java 9 and still essential in modern JDKs. `jdeps` analyzes which modules and classes an application depends on; `jlink` combines application modules and their dependencies into a **custom runtime image** containing just enough of the Java runtime to execute the selected modules. This lab walks through a complete workflow from source to runtime image with two Java modules, runnable on JDK 17+.

The goal is not merely running commands. You will learn why `jdeps` is a **static analyzer** that misses reflection and service providers, why `jlink` needs your application module as a root, how to verify the output using the Java binary **inside the image**, and how to integrate images safely into your release pipeline.

## 1. Expected Outcome

After this lesson, you will be able to:

- Build two modules, `com.example.greeter` and `com.example.app`, with accurate `exports`/`requires` directives.
- Compile with `javac --module-source-path` and run the app with `java --module-path --module`.
- Use `jdeps --print-module-deps` to inspect the dependency graph and interpret the listed modules.
- Build a runtime image using `jlink --module-path --add-modules --launcher --output`.
- Verify that the runtime image contains only the required modules and runs independently of any Java installation on the development machine's `PATH`.
- Identify the limits of static analysis with automatic modules, services, reflection, and native libraries.
- Know when to rebuild images, what to verify in CI/target OS environments, and how `jlink` relates to `jpackage`.

The practice output is a `build/runtime/` directory containing `bin/java` and an `app` launcher (`app.bat` on Windows in this example). Running the launcher prints a Vietnamese greeting.

## 2. End-to-End Mental Model: Source → Dependencies → Image

```text
src/ (module-info.java, Java code)
            │
            ▼
javac --module-source-path
            │
            ▼
build/mods/ (exploded named modules)
            │
     ┌──────┴─────────────┐
     ▼                    ▼
   jdeps                 jlink ◄── JDK/jmods
     │                    │
     ▼                    ▼
Module list           build/runtime/
to review             bin/java, bin/app, lib, ...
                           │
                           ▼
                    Run app from image
```

| Tool | Primary Responsibility | What It Does Not Do Automatically |
| --- | --- | --- |
| `javac` | Compiles module sources into `.class` and `module-info.class` | Does not create a runtime image |
| `jdeps` | Analyzes class/module dependencies and outputs graphs or module lists | Does not guarantee every dynamic dependency is detected |
| `jlink` | Links root modules and dependencies into a runtime image | Does not modify source code or create cross-platform installers |
| `java` inside image | Executes modules using the linked runtime | Does not auto-update when a newer JDK patch is released |
| `jpackage` | Packages applications into platform-native installers/bundles | Serves a different purpose than `jdeps`, and does not replace testing the image |

`jlink` accepts **root modules** via `--add-modules` and resolves their dependencies automatically. For an application whose entry point lives in `com.example.app`, passing that module as the root is usually the clearest choice. The module set printed by `jdeps` helps you inspect and audit dependencies, though it may exclude **the root module itself** when printing a list of *dependencies*.

## 3. Preparing the JDK and Understanding Runtime Versions

You need a **full JDK**, not just a minimal Java runtime. Use JDK 17 or newer:

```bash
java -version
javac -version
jdeps --version
jlink --version
```

Verify `JAVA_HOME` and the `jmods` directory:

```bash
# Bash / zsh
echo "$JAVA_HOME"
ls "$JAVA_HOME/jmods"
```

```powershell
# PowerShell
$env:JAVA_HOME
Test-Path "$env:JAVA_HOME\jmods"
```

`jmods` contains the standard platform and JDK modules read by `jlink`. If `JAVA_HOME` is unset, locate the exact JDK installation containing `jlink` and `jmods`. Avoid inadvertently mixing tools across different JDK vendors or versions.

**Crucial distinction:** `javac --release 17` emits bytecode compatible with Java 17, yet if you invoke `jlink` from JDK 24 against JDK 24 `jmods`, the resulting runtime image contains a **Java 24 runtime**. `--release 17` does not downgrade the linked runtime to 17. When your product requires a Java 17 runtime, build and link with an appropriate **JDK 17**.

Runtime images contain native binaries tied to the **OS, CPU architecture, and JDK build**. An image built on Windows cannot be expected to run on Linux or macOS; multi-target products require per-platform build and test pipelines.

## 4. Building the Two-Module Project

To see both an application module and a library module packaged into the image, create:

| Module | Purpose | Dependencies |
| --- | --- | --- |
| `com.example.greeter` | Exports `Greeter.greet` API | Implicit `java.base` |
| `com.example.app` | Entry point using `Greeter` and `Logger` | `com.example.greeter`, `java.logging`, `java.base` |

Directory layout starting from `project/`:

```text
project/
└── src/
    ├── com.example.greeter/
    │   ├── module-info.java
    │   └── com/example/greeter/api/
    │       └── Greeter.java
    └── com.example.app/
        ├── module-info.java
        └── com/example/app/
            └── Main.java
```

### 4.1. Library `com.example.greeter`

File **`src/com.example.greeter/module-info.java`**:

```java
module com.example.greeter {
    exports com.example.greeter.api;
}
```

`exports` makes public types in package `com.example.greeter.api` accessible to modules that read this module. `java.base` is read implicitly and does not need to be declared.

File **`src/com.example.greeter/com/example/greeter/api/Greeter.java`**:

```java
package com.example.greeter.api;

public final class Greeter {
    private Greeter() {
    }

    public static String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

### 4.2. Application `com.example.app`

File **`src/com.example.app/module-info.java`**:

```java
module com.example.app {
    requires com.example.greeter;
    requires java.logging;
}
```

The application needs to read both the library module and the JDK's `java.logging` module. If `requires com.example.greeter` is omitted, `javac` rejects access to packages outside the modules read by the app.

File **`src/com.example.app/com/example/app/Main.java`**:

```java
package com.example.app;

import com.example.greeter.api.Greeter;
import java.util.logging.Logger;

public final class Main {
    private static final Logger LOGGER = Logger.getLogger(
            Main.class.getName());

    private Main() {
    }

    public static void main(String[] args) {
        if (!Main.class.getName().equals(LOGGER.getName())) {
            throw new AssertionError("Logger was not initialized");
        }

        String name = args.length == 0 ? "Java 9+" : args[0];
        System.out.println(Greeter.greet(name));
    }
}
```

`Logger` introduces a real dependency on `java.logging` while intentionally omitting log output so stdout stays clean to verify. `Greeter` is a public class exported by the library module. Module names differ from package names and must be spelled accurately in `module-info.java`.

## 5. Compiling and Running on the Full JDK

Run all commands below from `project/`, where `src/` resides.

### 5.1. Compiling both modules

Bash/zsh:

```bash
javac --release 17 -encoding UTF-8 \
  --module-source-path src \
  -d build/mods \
  --module com.example.greeter,com.example.app
```

PowerShell/CMD on a single line:

```text
javac --release 17 -encoding UTF-8 --module-source-path src -d build/mods --module com.example.greeter,com.example.app
```

Primary output:

```text
build/mods/
├── com.example.greeter/
│   ├── module-info.class
│   └── com/example/greeter/api/Greeter.class
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
```

These are **exploded modules**: compiled modules in directories, without yet packaging into JARs. `jlink` accepts exploded modules, modular JARs, and JMODs provided valid module metadata is present. When distributing libraries, modular JARs are also common; the packaging format does not alter `requires`/`exports` semantics.

If `javac` reports `Module ... not found`, check directory names directly under `src`, `module-info.java`, `requires`, source paths, and module name spelling. When Java files contain Vietnamese characters, `-encoding UTF-8` prevents platform-charset mismatches.

### 5.2. Running the app before linking

Bash:

```bash
java --module-path build/mods \
  --module com.example.app/com.example.app.Main
```

PowerShell/CMD:

```text
java --module-path build/mods --module com.example.app/com.example.app.Main
```

Stdout:

```text
Xin chào, Java 9+!
```

Test with an argument:

```bash
java --module-path build/mods --module com.example.app/com.example.app.Main Lan
```

Stdout:

```text
Xin chào, Lan!
```

Proceed to `jdeps`/`jlink` only after confirming the app runs cleanly on the module path. When an image fails later, having a passing baseline run separates code/descriptor bugs from packaging issues.

## 6. Analyzing Dependencies with `jdeps`

### 6.1. Module dependencies

```bash
jdeps --module-path build/mods \
  --module com.example.app \
  --print-module-deps
```

PowerShell/CMD:

```text
jdeps --module-path build/mods --module com.example.app --print-module-deps
```

For this sample project, the listed module set is:

```text
com.example.greeter,java.base,java.logging
```

Display order may vary, while the meaning stays the same:

- `com.example.greeter`: our custom library module.
- `java.logging`: standard JDK module providing `Logger`.
- `java.base`: foundational Java module.

`--print-module-deps` prints a comma-separated list suited for auditing or build scripts. It does not necessarily include the **root module** `com.example.app` because the command focuses on the root's *dependencies*.

Do not read this output as "since `java.base` is listed, include only `java.base`": to link an application containing `Main`, `--add-modules` must still include the application module as a root.

### 6.2. Other analysis modes

```bash
jdeps --module-path build/mods \
  --module com.example.app \
  --list-deps
```

`--list-deps` enumerates dependencies with additional context. `--list-reduced-deps` omits edges already implied by the module graph; `--print-module-deps` is convenient when you want comma-separated output. When scripting manifest generation, inspect `jdeps` exit codes, missing-dependency warnings, and analysis scope.

To scan a JAR for usage of internal JDK APIs:

```bash
jdeps --jdk-internals path/to/library.jar
```

`path/to/library.jar` is an **example placeholder**—replace it with a real artifact path. Do not rely on `jdk.internal.*` APIs just because tooling can resolve them; internal APIs carry no stability guarantees like public APIs.

**Multi-release JARs:** if a JAR ships different class implementations per Java version, pass `jdeps --multi-release <version>` for the target version so the wrong variant is not analyzed. Dependency analysis must match your supported Java versions, not merely whatever JDK happens to be on a laptop.

### 6.3. Limits of static analysis

`jdeps` inspects class files, static references, and module metadata. It cannot reliably discover items loaded dynamically via:

- `Class.forName("com.vendor.Driver")` or string-based reflection;
- `ServiceLoader` and **provider modules** discovered only at runtime;
- Native libraries/JNI, resource files, security providers, or configuration-driven loading;
- Framework plugin loaders, generated classes, or conditionally loaded packages;
- Rare code paths triggered only on specific operating systems or environments.

Therefore **always verify the image with integration tests**. `jdeps` gives a solid map of the static graph, yet is never a guarantee that every runtime execution path works.

## 7. Building a Runtime Image with `jlink`

With both modules compiled into `build/mods`, invoke `jlink` with **`com.example.app` as the root module**. The linker pulls in its static dependencies automatically.

Bash/zsh:

```bash
jlink \
  --module-path "$JAVA_HOME/jmods:build/mods" \
  --add-modules com.example.app \
  --launcher app=com.example.app/com.example.app.Main \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output build/runtime
```

PowerShell:

```powershell
$mp = "$env:JAVA_HOME\jmods;build\mods"
jlink --module-path $mp `
  --add-modules com.example.app `
  --launcher app=com.example.app/com.example.app.Main `
  --strip-debug --no-header-files --no-man-pages `
  --output build/runtime
```

PowerShell separates module path entries with `;`, whereas Bash on Unix uses `:`. The trailing backtick in PowerShell is a line-continuation character; you may write the command on one line.

| Option | Meaning |
| --- | --- |
| `--module-path` | Where to find JDK modules and project modules |
| `--add-modules com.example.app` | Selects the application module as root; `jlink` resolves dependencies |
| `--launcher app=com.example.app/com.example.app.Main` | Generates an `app` launcher running the specified entry point |
| `--strip-debug` | Strips debug attributes from the image when appropriate |
| `--no-header-files` | Excludes development C/C++ header files |
| `--no-man-pages` | Excludes manual pages |
| `--output build/runtime` | New output directory for the custom Java runtime |

**Why does `--module-path` have two entries?** `build/mods` contains the two project modules, while `$JAVA_HOME/jmods` supplies `java.base`, `java.logging`, and platform modules. Missing either prevents `jlink` from resolving the full graph.

**Why only `--add-modules com.example.app`?** Because the app declares `requires com.example.greeter; requires java.logging;`, the linker pulls in both required modules and all transitively resolved dependencies. You may pass additional independent roots when needed without enumerating the entire graph for a minimal app.

`jlink` refuses to overwrite an existing `--output` directory. In CI, build into a fresh artifact directory or clean only the output **owned by the job** beforehand; never delete unrelated user runtime directories arbitrarily.

## 8. Verifying the Output Using the Runtime Inside the Image

The image is a self-contained runtime directory, not a single executable file:

```text
build/runtime/
├── bin/
│   ├── java        (java.exe on Windows)
│   └── app         (app.bat on Windows)
├── conf/
├── legal/
├── lib/
└── release
```

Exact files vary by JDK and OS. Never copy only `bin/java` or `bin/app` without `lib` and expect the application to run standalone.

### 8.1. Inspecting modules inside the image

Unix:

```bash
./build/runtime/bin/java --list-modules
```

PowerShell:

```powershell
& .\build\runtime\bin\java.exe --list-modules
```

For this two-module example without service binding, you will see:

```text
com.example.app
com.example.greeter
java.base@<JDK-version>
java.logging@<JDK-version>
```

`<JDK-version>` stands for the version of the JDK used **to link the image**. Do not hardcode `17` if the image was linked with JDK 24. The list grows when you add modules, plugins, or service binding.

### 8.2. Running the launcher from the image

Bash/zsh:

```bash
./build/runtime/bin/app
```

PowerShell:

```powershell
& .\build\runtime\bin\app.bat
```

Stdout:

```text
Xin chào, Java 9+!
```

You can also invoke the embedded `java` launcher directly:

```bash
./build/runtime/bin/java --module com.example.app/com.example.app.Main
```

PowerShell:

```powershell
& .\build\runtime\bin\java.exe --module com.example.app/com.example.app.Main
```

Stdout is identical. Both invocations prove the runtime image includes the application modules and resolves the module graph without relying on any `java` on `PATH`. Running plain `java` in a terminal might invoke the system JDK by accident, invalidating the smoke test.

### 8.3. Testing a dependency change

Add usage of an API from `java.net.http` (such as `HttpClient.newBuilder()`) to the app and declare `requires java.net.http;`. Then:

1. Re-run `javac` on the modified sources;
2. Run `jdeps --print-module-deps` against the updated bytecode;
3. Create a **new image** with `jlink` rather than reusing an existing output directory;
4. List modules in the new image and re-run the entry point and relevant features.

You will now see `java.net.http` in the dependency graph and image once the API is used and declared properly. This exercise demonstrates that `jdeps` inspects compiled artifacts, not uncompiled source edits.

## 9. ServiceLoader, Reflection, and Dynamic Modules

An application may contain code such as:

```java
// Illustrative snippet; MyService is an application-defined interface.
for (MyService service : java.util.ServiceLoader.load(MyService.class)) {
    service.perform();
}
```

This is **not** a standalone runnable program because `MyService` is omitted. In JPMS, the consumer typically declares `uses com.example.spi.MyService`, and the provider declares `provides ... with ...`. These modules may lack static `requires` edges visible to `jdeps`.

If the image omits required provider modules, the application may start cleanly yet fail later at runtime reporting missing drivers, providers, or plugins. In that case:

- Identify the actual provider modules from the API/framework and module descriptors;
- Add required provider modules explicitly via `--add-modules`; or
- Use `jlink --bind-services` so the linker resolves service providers and their transitive dependencies, **then audit the resulting image size and module list**.

Example building a separate image:

```bash
jlink --module-path "$JAVA_HOME/jmods:build/mods" \
  --add-modules com.example.app \
  --bind-services \
  --output build/runtime-with-services
```

`--bind-services` is unnecessary for the simple greeter demo. Enabling it can pull in extra JDK or provider modules outside static `requires` edges, enlarging the image. Choose based on verified application needs rather than enabling or stripping blindly.

**String-based reflection** (`Class.forName`), native libraries, JDBC drivers, TLS/crypto providers, locale data, extended charsets/fonts, and framework plugin loaders all require matching smoke/integration tests. `jdeps` helps audit static dependencies but cannot validate these dynamic paths via static inspection alone.

## 10. Handling Non-Modularized JARs

Not every third-party JAR includes `module-info.class`. On the module path, a JAR lacking a descriptor becomes an **automatic module** for migration compatibility, yet **automatic modules generally cannot be linked into a `jlink` runtime image**.

Recommended approaches:

1. Prefer library releases that include an explicit module descriptor from the maintainer.
2. If your team owns the source, add `module-info.java` with accurate `exports`, `requires`, `uses`, and `provides`, and test before release.
3. For components that must remain on the classpath or be loaded dynamically, package them alongside the runtime image appropriately for your architecture and test them against that runtime image.

`jdeps` can generate draft module descriptors for JARs, yet generated descriptors must always be **reviewed**. Reflection, service providers, JNI, runtime plugins, and config-driven dependencies may not be captured completely.

Never suppress missing-dependency errors just to "get a green build" and treat the image as valid. When a module is missing, find out why and resolve, package, or declare it according to product behavior.

## 11. Runtime Size and Optimization Choices

Custom images are generally smaller than a full JDK because they include only the selected module graph, though **there is no fixed megabyte figure**. Size depends on JDK vendor/build, OS, module count, service bindings, locale data, and plugins.

Flags like `--strip-debug`, `--no-header-files`, and `--no-man-pages` help trim size. Never strip a module merely because it wasn't hit in unit tests: a driver or provider might be needed only in rare error paths or production environments.

Recent JDKs support compression flags such as `--compress=zip-N` (for example `zip-6`) depending on plugin and version. Check `jlink --help` on your exact JDK; avoid outdated numeric compression syntax from legacy tutorials. This practice omits compression so the commands run consistently across JDK 17+ installations.

When you need platform installers, shortcuts, icons, and OS integration, look at **`jpackage`**. `jlink` creates runtime images; `jpackage` packages end-user distributions. They complement each other rather than one fully replacing the other.

## 12. CI Testing and Release Workflow

Recommended pipeline:

```text
1. Select the JDK for target OS/CPU; record vendor and version.
2. Build modular code via javac or your build tool.
3. Run unit and integration tests on the full JDK.
4. Run jdeps; review the module graph and unexpected dependencies.
5. Run jlink with explicit root application modules and module path.
6. Execute `build/runtime/bin/java --list-modules`.
7. Run the image's actual launcher and verify output/functionality.
8. Test paths exercising reflection, service providers, native code, TLS, and JDBC.
9. Archive the entire image directory, record checksums, and publish per platform.
10. Whenever a JDK security patch is released, rebuild, re-test, and redistribute the image.
```

| Record to Retain | Practical Value |
| --- | --- |
| JDK version and vendor | Identifies the exact runtime code embedded in the image |
| Target OS/CPU | Native runtime artifacts are platform-specific |
| Root modules and module path | Reproduces the `jlink` build |
| Module list inside the image | Tracks dependency growth or shrinkage |
| Execution results **from inside the image** | Proves the packaged artifact runs the tested paths |
| Artifact version and checksum | Detects corrupted or incomplete packages |
| JDK update and rebuild schedule | Images **do not inherit** patches applied to a system JDK |

When you upgrade the JDK to mitigate a CVE, previously built images **are not patched automatically**. Rebuild and redistribute updated images. For multi-OS targets, run builds and smoke tests on each target environment or dedicated pipeline; never ship a Windows image to Linux expecting it to work.

## 13. Common Errors and Fixes

| Error | Common Cause | Resolution |
| --- | --- | --- |
| `Module ... not found` during compile | Wrong `module-info.java` or `--module-source-path` | Fix directory/module names, `requires`, `exports` |
| Runs on classpath, fails on module path | Incomplete module graph or unexported package | Fix module descriptors and module path |
| `jdeps` misses dynamically loaded libraries | Reflection or dynamic class loading | Audit configuration and runtime behavior |
| `jlink` cannot find `java.base` | Missing JDK modules or wrong `JAVA_HOME` | Check `JAVA_HOME/jmods` |
| `jlink` cannot find the app module | Passed only JDK JMODs, forgot `build/mods` | Include application modules on `--module-path` |
| Automatic module fails to link | JAR lacks an explicit module descriptor | Use a modularized release or alternative packaging |
| `--output` directory already exists | `jlink` requires a non-existent output path | Build into a fresh job-managed output directory |
| Launcher fails to run | Wrong `module/mainClass`, missing module or provider | Check `--launcher` argument and module list |
| Works on full JDK, fails inside image | Unpackaged dependency, provider, or resource | Test via the image's `bin/java` and fix the graph |
| `--bind-services` inflates image unexpectedly | Pulled in extra service provider modules | Review `--list-modules` against actual runtime requirements |
| Built Windows image, deploying to Linux | Native runtime binaries are platform-specific | Build per target OS and architecture |
| `--release 17` produced a Java 24 image | Linker read JMODs from JDK 24 | Build and link with the exact target JDK version |
| Image still contains a patched JDK bug | Stale image was never rebuilt | Rebuild, re-test, and redistribute |

## 14. Self-Check Exercises

**Exercise A — modifying the graph:** add `java.net.http` to the app along with code calling an API from that module. Record `jdeps --print-module-deps` before and after, link a new image, and compare module lists. Recompilation is required because `jdeps` does not inspect uncompiled source edits.

**Exercise B — missing `requires`:** temporarily remove `requires com.example.greeter;` and compile. Observe the unreadable-module error; restore `requires`, rebuild, and confirm execution succeeds. The aim is understanding JPMS explicitness rather than memorizing `jlink` flags.

**Exercise C — inspecting the image:** compare `java --list-modules` on the full JDK against `build/runtime/bin/java --list-modules` inside the image. Do not merely count modules: evaluate whether each module is genuinely needed for functionality and service providers.

**Exercise D — deployment verification:** copy **the entire image directory** to another machine matching the OS and architecture, and run the launcher with no Java on `PATH`. If your project uses plugins, TLS, native libraries, or JDBC, test those specifically in the target environment.

## 15. Pre-Completion Checklist

- [ ] Using a full JDK providing `javac`, `jdeps`, `jlink`, and `jmods`; vendor and version recorded.
- [ ] `module-info.java` accurately reflects public APIs and dependencies.
- [ ] Modules compile with `--release` matching the supported version.
- [ ] Application runs successfully on the module path prior to linking.
- [ ] Dependencies analyzed via `jdeps` with static-analysis limitations understood.
- [ ] `jlink --module-path` includes both JDK `jmods` and modular application/library outputs.
- [ ] `--add-modules` includes the **application module as a root**.
- [ ] Linked cleanly into a fresh output directory with a working entry-point launcher.
- [ ] Verified `--list-modules` and executed the app using the runtime inside the image.
- [ ] Integration tests cover reflection, services, native libs, drivers, charsets, and TLS if used.
- [ ] Target OS/architecture verified and the entire image directory packaged together.
- [ ] Rebuild process established whenever upgrading the JDK or patching CVEs.

## Official Documentation

- [The jdeps Command — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jdeps.html) — dependency analysis and `--print-module-deps`.
- [The jlink Command — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jlink.html) — creating runtime images, module path, launchers.
- [The javac Command — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/specs/man/javac.html) — compiling modular sources.
- [JEP 261: Module System](https://openjdk.org/jeps/261) — module system mechanics since Java 9.
- [Dev.java — Jlink](https://dev.java/learn/jvm/core-tools/jlink/) — custom runtime creation tool.
- [Dev.java — Creating Runtime and Application Images](https://dev.java/learn/jlink/) — advanced examples and service binding.

**Key takeaway:** `jdeps` answers "which modules can static analysis see that the application depends on?", while `jlink` answers "given root modules and a resolved graph, how do we build the custom runtime image?". The final step is always **running and testing the actual release image**, and rebuilding it whenever the JDK is updated.
