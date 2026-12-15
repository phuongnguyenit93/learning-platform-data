# Creating a Modular Runtime Image with jlink

> **Scope:** Java 27 — chapter **Packaging and Deployment**. This lesson guides you through using `jlink` to link **named modules** and their required dependencies into a **custom Java runtime image** capable of running an application with its bundled JVM. It distinguishes a runtime image from a JAR, JDK, `jpackage`, and native executable; provides hands-on examples from source to image, diagnosing missing modules, service providers, non-modular libraries, size, platform compatibility, and security maintenance. Only options still supported in Java 27 are used; legacy deprecated flags are not presented as default choices.

## 1. What Problem Does jlink Solve?

When deploying a Java application, you typically need both the **application code** and a **Java runtime** containing the modules and JVM components the application uses. Copying the entire development JDK to the runtime environment can carry along many tools and modules that do not serve the application.

`jlink` is a JDK tool for **linking a set of modules and their transitive dependencies into a custom runtime image**:

~~~text
        JDK 27 (system modules)
                  │
       ┌──────────┴──────────┐
       │                     │
  Application module    Library module
  com.example.app       com.example.greetings
       │                     ▲
       └─────────requires────┘
                  │
                  ▼
        jlink --add-modules
                  │
                  ▼
       Custom runtime image
       ├── bin/java
       ├── bin/hello (optional launcher)
       ├── lib/modules
       ├── conf/
       └── required runtime components
                  │
                  ▼
          Run with bundled JVM
       No separate JDK needed on target machine
       (but OS/native dependencies are still required)
~~~

If you only run `jlink` on some **JDK modules**, the image contains the corresponding JVM runtime. If the root module is an **explicit application module** and is linked into the image, the application's classes and resources also reside inside the image. These two strategies are different and should not be conflated.

### 1.1. Practical Advantages

- Carries only the **resolved named modules**, rather than every module of a full JDK.
- Can generate a launcher to run the app, allowing distribution together with the **chosen JVM/runtime**.
- Reduces unnecessary deployment surface by eliminating unused modules and tools.
- Pins the runtime version to the artifact, benefiting testing and repeatable deployments.
- Integrates with `jpackage` or container packaging in release pipelines.
- Can strip headers/manpages, strip debug data, or compress resources using supported options to optimize size.

**Size reduction is not guaranteed at a fixed ratio**: the number of modules, native dependencies, compression settings, services, and application functionality determine the actual image size.

### 1.2. What jlink Does Not Do

| Task | Does jlink perform it? |
| --- | --- |
| Select, resolve, and link existing named modules | **Yes** |
| Generate a custom JVM runtime image | **Yes** |
| Compile `.java` source code | **No**; use `javac`/a build tool |
| Download JAR dependencies from Maven Central | **No**; the build tool prepares artifacts |
| Turn bytecode into a standalone AOT-compiled native executable | **No** |
| Automatically create `.msi`/`.pkg`/`.deb` installers | **No**; see `jpackage` |
| Automatically package every non-modular JAR into the image | **No** |
| Automatically discover all classes invoked only via reflection | **No** |
| Automatically update the image when the JDK receives security patches | **No** |
| Turn a Windows image into a compatible Linux image | **No** |

`jlink` has been an official tool since JPMS and continues to be supported in Java 27. It is a **custom runtime** solution, not a guide for using a standalone JRE in the style of older Java releases.

## 2. Prerequisites: Named Modules and the Module Graph

An explicit Java module is declared using `module-info.java`:

~~~java
module com.example.greetings {
    exports com.example.greetings;
}
~~~

A module that uses that library:

~~~java
module com.example.app {
    requires com.example.greetings;
}
~~~

In JPMS:

- `requires` declares a dependency on a **module name**, not a Maven `artifactId` or JAR filename.
- `exports` allows other named modules to read the **public/protected API** in the exported package.
- `opens` supports deep reflection at runtime within the declared scope.
- Every named module (except `java.base`) has an implicit dependency on `java.base`.
- `requires transitive` can propagate readability of a dependency to modules consuming the API; it does not automatically export all packages.
- `requires static` expresses a dependency required at compile time that may be absent at runtime; check carefully whether the code actually invokes the dependency.
- `uses` and `provides ... with` serve service loading — and can affect the set of modules that must be linked.

**Three sets must be distinguished:**

1. **Observable modules:** modules that module finders can locate in the JDK or module path.
2. **Root modules:** names selected via `--add-modules` and related options.
3. **Resolved modules:** the dependency closure that jlink actually places into the image according to JPMS rules, along with additional providers if service binding is requested.

For example, if `com.example.app` is selected as the root and has `requires com.example.greetings;`, `jlink` resolves `com.example.greetings` and the required `java.base`. **A JAR present on the module path that is not in the resolved graph is not automatically included in the image.**

### 2.1. What Can the Module Path Contain?

According to the Java SE 27 documentation, `jlink --module-path` observes:

- **Modular JARs** containing a `module-info.class` descriptor.
- **Exploded module directories** (output directories containing `module-info.class`).
- **JMOD files**, which typically contain system modules and may include specific native libraries or configuration files.

On a full JDK that has a `jmods/` directory, `jlink` can locate system modules from there. For special images/JDKs supporting linking from the runtime image (JEP 493), the source of system modules may differ — Section 11 explains how to check.

Do **not** treat the module path as an uncompiled `src/` source directory. `jlink` is a **linker**, not a compiler.

### 2.2. Not Every JAR on the Module Path Can Be Linked

A JAR **without `module-info.class`** can act as an **automatic module** in an application run with `java -p`, but `jlink` currently does not link automatic modules directly into an image. An explicit module descriptor or another distribution approach is required.

Example error scenario:

~~~text
Error: automatic module cannot be used with jlink: <module-name>
~~~

Valid approaches and limitations when using non-modularized libraries are covered in Section 16.

## 3. How Does a Runtime Image Differ from a JAR, JMOD, and JDK?

| Concept | What does it contain? | What is it used for? |
| --- | --- | --- |
| Class file `.class` | Bytecode and class metadata | Unit loaded/linked by the JVM |
| **Modular JAR** | Classes/resources and `module-info.class` | Distributing a module, compiling/running, and as input to jlink |
| **JMOD** | Module content, possibly including native/config files | Input for linking/module packaging; **not** run directly with `java -jar` |
| **Full JDK** | JVM, system modules, developer tools such as `javac`, `jlink` | Development, compiling, diagnostics, creating images |
| **Custom runtime image** | JVM and linked modules, appropriate configurations/native libs | Running the application on the target platform |
| **Application image / installer** | Runtime, launcher, payload/resources, and installation metadata | Distributing to end users; typically using `jpackage` |

When `jlink` generates output, the directory may look like:

~~~text
dist/hello-runtime/
├── bin/
│   ├── java                   # java.exe on Windows
│   └── hello                  # hello.exe on Windows, when --launcher is used
├── conf/
├── legal/
├── lib/
│   ├── modules                # runtime module image data
│   └── other runtime libraries depending on OS/JDK
└── release                    # runtime image metadata
~~~

**The exact structure depends on the JDK distribution and operating system.** Do not write production scripts that rely on a fixed, hardcoded list of files beyond what is guaranteed by the runtime/tooling.

- The image **has its own JVM**; use `dist/hello-runtime/bin/java` rather than whatever `java` is on `PATH`.
- It typically **does not contain `javac`, `jar`, or `jlink`** unless you explicitly link the corresponding developer tools/modules.
- `lib/modules` is an internal runtime image format, **not** equivalent to keeping plain JARs inside `lib/`.
- Application code is only available inside the image if it has been linked as a named module, or if you distribute the **app/JAR payload separately**.

## 4. Self-Contained Example: A Two-Module Application

The following example uses **two explicit named modules** and requires no dependencies outside the JDK. This is a **practice layout for learners to create themselves**, not a command to write files into the current lesson module.

### 4.1. Directory Layout

~~~text
jlink-demo/
├── src/
│   ├── com.example.greetings/
│   │   ├── module-info.java
│   │   └── com/example/greetings/Greeter.java
│   └── com.example.app/
│       ├── module-info.java
│       └── com/example/app/Main.java
├── mods/                # compile output (created during practice)
├── lib/                 # modular JAR output (optional)
└── dist/                # runtime images (created during practice)
~~~

The two module names are `com.example.greetings` and `com.example.app`, each with its corresponding package and class.

### 4.2. Library Module

File `src/com.example.greetings/module-info.java`:

~~~java
module com.example.greetings {
    exports com.example.greetings;
}
~~~

File `src/com.example.greetings/com/example/greetings/Greeter.java`:

~~~java
package com.example.greetings;

import java.util.Objects;

public final class Greeter {
    private Greeter() {}

    public static String greet(String name) {
        return "Hello, " + Objects.requireNonNull(name, "name");
    }
}
~~~

### 4.3. Application Module

File `src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.greetings;
}
~~~

File `src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.greetings.Greeter;

public final class Main {
    private Main() {}

    public static void main(String[] args) {
        String name = args.length == 0 ? "Java 27" : args[0];
        System.out.println(Greeter.greet(name));
    }
}
~~~

**What this example demonstrates:**

- The app is not on the classpath; it has `module-info.java`.
- The library exports its public API package.
- The app declares `requires` on the library.
- The entry point is `com.example.app/com.example.app.Main` (module name `/` main class FQN).
- There are no preview APIs or I/O operations beyond the console, so the example focuses on module resolution and linking.

## 5. Compiling and Running from Exploded Modules

Run commands from the `jlink-demo/` directory. First confirm your JDK:

~~~bash
java -version
javac -version
jlink --version
~~~

All three tools should belong to your chosen JDK 27 installation. If `java -version` points to JDK 27 but `jlink` belongs to a different JDK, you may link an unexpected image.

### 5.1. Preparing Output Directories

Linux/macOS (Bash):

~~~bash
mkdir -p mods lib dist
~~~

Windows (PowerShell):

~~~powershell
New-Item -ItemType Directory -Force -Path mods,lib,dist | Out-Null
~~~

In these examples, paths are relative to `jlink-demo/`, not fixed paths on the learner's machine.

### 5.2. Compiling Both Modules

~~~bash
javac --module-source-path src -d mods --module com.example.greetings,com.example.app
~~~

`--module-source-path src` informs the compiler of the modular source layout; `--module` selects the modules to compile. The compiler reads `requires com.example.greetings;` and compiles and resolves both modules according to the declared relationship.

Expected output:

~~~text
mods/
├── com.example.greetings/
│   ├── module-info.class
│   └── com/example/greetings/Greeter.class
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
~~~

When using Gradle/Maven in a real project, they may compile modules into different output paths. The core requirement is that module artifacts are properly prepared, not that the output directory must always be named `mods`.

### 5.3. Running Before jlink

~~~bash
java --module-path mods --module com.example.app/com.example.app.Main
~~~

Output:

~~~text
Hello, Java 27
~~~

Passing an argument:

~~~bash
java --module-path mods --module com.example.app/com.example.app.Main "Linh"
~~~

Output:

~~~text
Hello, Linh
~~~

**Test before linking**: if the app does not already run with `java --module-path`, switching to `jlink` will not automatically fix broken `module-info`, missing JARs, or a wrong main class.

### 5.4. Inspecting Descriptors and Dependencies

~~~bash
java --module-path mods --describe-module com.example.app
java --module-path mods --describe-module com.example.greetings
jdeps --module-path mods --check com.example.app
~~~

- `java --describe-module` inspects the descriptor and associated `requires`/`exports`.
- `jdeps --check` analyzes module dependencies and the graph; it does not replace runtime testing for dependencies accessed via reflection or service loading.

## 6. Using jlink to Create a Runtime Image

From the example root (after successful compilation):

~~~bash
jlink --module-path mods --add-modules com.example.app --launcher hello=com.example.app/com.example.app.Main --output dist/hello-runtime --strip-debug --no-header-files --no-man-pages --compress=zip-6
~~~

This is the **primary command**:

| Component | Meaning |
| --- | --- |
| `jlink` | Invokes the linker of the selected JDK |
| `--module-path mods` | Points to where the two compiled application modules live |
| `--add-modules com.example.app` | Selects the application as the **root module**; dependencies are resolved |
| `--launcher hello=com.example.app/com.example.app.Main` | Generates a `hello` launcher pointing to the module/main class |
| `--output dist/hello-runtime` | Specifies the runtime image directory to create |
| `--strip-debug` | Strips debug information from the output image |
| `--no-header-files` | Excludes developer header files |
| `--no-man-pages` | Excludes man pages |
| `--compress=zip-6` | Compresses resources using current Java 27 syntax |

**Note on system modules:** on a standard JDK 27 with `jmods/`, `jlink` can automatically add the system modules source when `java.base` is not resolved from the supplied module path (per the manpage). If a JDK vendor built the distribution for linking from the runtime image per JEP 493, how system modules are sourced may differ. Check `jlink --help` and the JDK distribution docs for actual capabilities.

**Note on output:** `--output` creates a new image. If `dist/hello-runtime` already exists from a previous build, jlink may report an error. In pipelines, use a fresh output directory per build or explicitly clean only the artifact directory owned by the pipeline; **do not** blindly delete directories not owned by the build.

### 6.1. How Linking Works in the Command Above

~~~text
Root: com.example.app
  ├── requires com.example.greetings
  │     └── implicitly requires java.base
  └── implicitly requires java.base
               │
               ▼
Resolved set (minimal example):
  com.example.app
  com.example.greetings
  java.base
               │
               ▼
jlink creates an image containing app code, library code, and JVM
~~~

This list holds for an **example with minimal descriptors**. In real applications, providers, JDK modules for networking/SQL/management, and library dependencies can expand the graph. `--add-modules` accepts module names, **not** class FQNs or JAR filenames.

### 6.2. Explicitly Specifying the JMOD Source on the Host JDK

On a JDK that has a `jmods/` directory, you can specify both application module artifacts and system modules:

Linux/macOS:

~~~bash
jlink --module-path "mods:$JAVA_HOME/jmods" --add-modules com.example.app --output dist/explicit-runtime
~~~

Windows PowerShell:

~~~powershell
jlink --module-path "mods;$env:JAVA_HOME\jmods" --add-modules com.example.app --output dist/explicit-runtime
~~~

This example is **only for JDKs that include `jmods`**. Do not assume `jmods` must exist in every JDK 27 distribution, as JEP 493 allows JMOD-less linking when enabled by the vendor.

The separator between module-path entries is `;` on Windows and `:` on Linux/macOS; do not confuse it with the `/` inside module/main-class notation.

## 7. Running and Verifying the Generated Image

Inside the image, use the linked `bin/java`.

Linux/macOS:

~~~bash
./dist/hello-runtime/bin/java --version
./dist/hello-runtime/bin/java --list-modules
./dist/hello-runtime/bin/java --module com.example.app/com.example.app.Main
./dist/hello-runtime/bin/hello "Mai"
~~~

Windows PowerShell:

~~~powershell
.\dist\hello-runtime\bin\java.exe --version
.\dist\hello-runtime\bin\java.exe --list-modules
.\dist\hello-runtime\bin\java.exe --module com.example.app/com.example.app.Main
.\dist\hello-runtime\bin\hello.exe "Mai"
~~~

Output from the last launcher command:

~~~text
Hello, Mai
~~~

**Do not accidentally test using the `java` on `PATH`**. Check `./dist/hello-runtime/bin/java` (or `java.exe`) to confirm the image contains the runtime and required modules.

### 7.1. Inspecting the Exact Module Graph Inside the Image

~~~bash
./dist/hello-runtime/bin/java --list-modules
./dist/hello-runtime/bin/java --describe-module com.example.app
./dist/hello-runtime/bin/java --show-module-resolution --module com.example.app/com.example.app.Main
~~~

This syntax is for Linux/macOS; on Windows, simply substitute the executable path as shown above. The module graph displayed by the launcher may include additional system modules if the image was built with services or other root modules.

### 7.2. No Separate JDK Needed When Running the Image

Once the entire image directory is distributed for the **matching platform**, the `bin/java` launcher inside includes the JVM and module runtime needed to run. The target machine does not need a separate full JDK installed.

However, the image is **not independent of the operating system**: it still depends on binary architecture, system libraries, execution permissions, filesystem layout, and external resources such as databases, native drivers, or certificate stores.

### 7.3. Do Not Copy Only bin/java

Running `bin/java` typically requires `lib/modules`, native libraries, security configuration, and related files inside the image. Copying **only the java binary** to another directory can fail immediately at startup. Distribute the **entire runtime image** with its structure intact, without arbitrarily trimming files whose purpose you do not understand.

## 8. Linking Modular JARs Instead of Exploded Modules

In real projects, build tools usually produce **modular JARs**. You can package the two compiled modules from the example into JARs:

~~~bash
jar --create --file lib/com.example.greetings.jar -C mods/com.example.greetings .
jar --create --file lib/com.example.app.jar -C mods/com.example.app .
~~~

Each JAR must contain `module-info.class` at the root of the archive. Verify:

~~~bash
jar --describe-module --file lib/com.example.greetings.jar
jar --describe-module --file lib/com.example.app.jar
jar --list --file lib/com.example.app.jar
~~~

Run directly from the module path before linking:

~~~bash
java --module-path lib --module com.example.app/com.example.app.Main
~~~

Create a new image from the JAR artifacts:

~~~bash
jlink --module-path lib --add-modules com.example.app --launcher hello=com.example.app/com.example.app.Main --output dist/hello-jar-runtime --compress=zip-6
~~~

After linking:

~~~bash
./dist/hello-jar-runtime/bin/java --module com.example.app/com.example.app.Main
~~~

The final run command is for Linux/macOS; on Windows use `.\dist\hello-jar-runtime\bin\java.exe`. You do **not** need to pass `--module-path lib` when the app module is already linked inside the image, unless the design depends on modules external to the image.

### 8.1. Module Name Differs from JAR Filename

For example, the file `my-greetings-2.0.jar` may contain the explicit module `com.example.greetings`. `jlink --add-modules` must use the **module name**, not the filename or a guessed package name.

For a modular JAR:

~~~bash
jar --describe-module --file lib/com.example.greetings.jar
~~~

Read the module name from the descriptor. Guessing from a Maven `artifactId` or Gradle filename can be wrong.

### 8.2. Are JMODs Necessary for Application Libraries?

Usually **no**. The Java SE 27 `jmod` documentation recommends packaging most libraries as **modular JARs** for publishing to repositories or using on the module path.

`JMOD` is better suited for modules that need to bundle native libs, configuration files, or support runtime linking in specialized ways. A JMOD is **not an executable JAR**; do not use `java -jar foo.jmod` to run a program.

### 8.3. Maven and Gradle Can Prepare Inputs

Conceptual workflow:

~~~text
mvn package / ./gradlew jar
             │
             ▼
    Modular JAR artifacts
             │
             ▼
   jlink --module-path <artifact-directory>
         --add-modules <app-module>
             │
             ▼
       Runtime image
             │
             ▼
    Smoke test with image/bin/java
~~~

Actual paths may be `target/*.jar` or `build/libs/*.jar`; many projects also place dependency artifacts in a separate staging directory. Do not assume `--module-path build/libs` is sufficient if third-party module JARs reside in a repository cache and have not been copied to staging. The build pipeline needs to **prepare a complete, deterministic module path** before linking.

## 9. Analyzing the Dependency Graph with jdeps

`jdeps` is a JDK-bundled tool for analyzing class/module dependencies at the bytecode level. It is useful before linking an image, especially when a project has many libraries.

### 9.1. With Explicit Modules

~~~bash
jdeps --module-path mods --check com.example.app
jdeps --module-path mods --module com.example.app --list-deps
~~~

`--check` reports the descriptor, the related graph, and can flag issues in the dependency graph. Depending on app structure, `--list-deps` lists observable module/package dependencies in the bytecode.

You can request a comma-separated module list suitable as input to `jlink`:

~~~bash
jdeps --module-path mods --print-module-deps --module com.example.app
~~~

**Important:** the exact output must be verified against the real JDK and artifacts; `jdeps` is not a command that automatically creates a runtime image, and `--print-module-deps` cannot infer classes loaded only dynamically.

### 9.2. With Non-Modular JARs

If `app.jar` is a classpath JAR that depends on JARs in `lib/`:

~~~bash
jdeps --multi-release 27 --class-path "lib/*" --print-module-deps app.jar
~~~

Using `--multi-release 27` is helpful when artifacts are multi-release JARs. `jdeps` analyzes visible class references and helps list the required **JDK modules** at the bytecode level.

Do not rush to add `--ignore-missing-deps` just to get clean-looking output: if classes or JARs are missing during analysis, verify the dependency set first, because ignoring dependencies can produce a runtime image missing essential components.

### 9.3. Why jdeps Output May Be Incomplete

Some dependencies do not appear as static class references in the app's bytecode:

- `Class.forName("...")` with a class name read from config/strings.
- `ServiceLoader` selecting provider modules at runtime.
- JDBC drivers loaded via service discovery.
- Providers related to cryptography, charsets, locales, and security.
- Plugins, JNI/FFM libraries, or environment-conditionally loaded libraries.
- Reflection used by frameworks (ORM, JSON, DI, logging).
- Multi-release JARs with code paths that vary by JDK release.
- Native dependencies requiring external shared libraries, certificates, or config.

**The right formula:** `jdeps` for an **initial static map** + inspecting `module-info.java`/`uses`/`provides` + integration tests on the **actual image**. Do not mistake `jdeps --print-module-deps` for a complete runtime list for every workload.

## 10. ServiceLoader and Service Provider Modules

JPMS provides a service mechanism:

~~~java
module com.example.app {
    requires com.example.spi;
    uses com.example.spi.GreetingService;
}
~~~

Provider module supplying an implementation:

~~~java
module com.example.provider {
    requires com.example.spi;

    provides com.example.spi.GreetingService
        with com.example.provider.VietnameseGreetingService;
}
~~~

Module `com.example.spi` contains the `GreetingService` interface and exports the API package; `com.example.provider` contains the class implementing the interface. These names are **descriptor examples only**; to run them for real, you must create and compile the full API, provider, and app modules.

### 10.1. Why Are Providers Easily Missed?

An app can declare `uses` and then call:

~~~java
var loader = java.util.ServiceLoader.load(
        com.example.spi.GreetingService.class);
~~~

Having a provider JAR on the module path **does not mean** it will automatically be linked into the image if it is not in the resolved graph. If the provider is missing, iterating over `ServiceLoader` may find no implementations even though the code compiled successfully.

Two appropriate approaches:

1. **Add the provider module to root modules** when you know exactly which provider is needed.
2. **Use `--bind-services`** when you want the linker to resolve and bind observable providers matching service declarations.

Example with a specific provider:

~~~bash
jlink --module-path lib --add-modules com.example.app,com.example.provider --output dist/with-provider
~~~

Or choose graph-based service binding:

~~~bash
jlink --module-path lib --add-modules com.example.app --bind-services --output dist/with-services
~~~

### 10.2. Do Not Reflexively Enable bind-services

`--bind-services` can pull in **many provider modules and transitive dependencies**, including JDK modules unrelated to the feature you intend to use. This can significantly inflate image size and alter the set of available services.

Before deciding:

~~~bash
jlink --suggest-providers java.security.Provider
~~~

This command lists provider modules matching the queried service within the observable module path. Depending on your needs, **selecting explicit provider modules** may be preferable to linking all providers.

### 10.3. JDBC Drivers Are a Practical Example

An app using `java.sql` typically also needs a specific JDBC driver. `requires java.sql;` does **not** automatically bring a third-party JDBC driver into the image.

If the driver is an **explicit named module** with an appropriate service provider declaration, the provider module can be linked explicitly. However, many driver JARs lack an explicit descriptor and work only as automatic modules; those cannot be linked directly into the image by `jlink`.

In that case, you need to:

- Choose a JDBC driver distribution with an appropriate explicit module descriptor, **or**
- Use a custom JDK runtime image and distribute the JDBC/app JARs separately on the classpath/module path under a tested model.

An image containing only `java.sql` without a driver cannot access a database by linker magic alone.

## 11. Java 27: JMODs and Linking from the Runtime Image (JEP 493)

This is an important change compared to learning `jlink` solely from older JDK releases.

### 11.1. Traditionally: jlink Uses Full JDK JMODs

A full JDK typically has:

~~~text
jdk-27/
├── bin/
│   ├── java
│   ├── javac
│   └── jlink
├── jmods/
│   ├── java.base.jmod
│   ├── java.logging.jmod
│   ├── java.sql.jmod
│   └── ...
└── lib/
~~~

`jlink` uses JMODs and user modules to create a new image. This explains why running `jlink` from a minimal runtime image does **not by default** have enough information to create a second image.

### 11.2. JEP 493: JMODs Not Required in Every JDK Vendor Build

[JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493), introduced in JDK 24, allows a JDK **built with the appropriate capability** to link runtime images without keeping the JDK's JMOD files.

Key points:

- This is a **capability enabled when building the JDK distribution**, not a user flag you simply pass to `jlink` on any JDK.
- Not every JDK vendor/build enables it; what is available depends on the distribution.
- How the linker reads system module data may differ from a JDK that has `jmods/`.
- When using runtime-image linking, there may be **additional limitations** for certain modules or chaining multi-tier images. Read your distribution's documentation and verify directly on the actual tool.

### 11.3. Checking Actual jlink Capabilities

~~~bash
jlink --help
~~~

On builds that support it, the end of the output may show:

~~~text
Capabilities:
    Linking from run-time image enabled
~~~

Or:

~~~text
Capabilities:
    Linking from run-time image disabled
~~~

From `--help`, you learn the capability of that **exact `jlink` executable**. **Do not conclude** that every JDK 27 has JMODs, or that every JDK 27 links from its runtime image, without checking the specific vendor build.

### 11.4. Safe Practice Guidelines

- If `$JAVA_HOME/jmods` exists, use the standard module path workflow.
- If it does not exist, check the linker capabilities and vendor documentation before running.
- If the JDK lacks JMODs **and** the linker does not support runtime-image linking, use a more suitable JDK distribution as your **build/link environment**.
- Only document “linkable from runtime image” in deployment docs if CI has verified it with that **exact distribution**.
- Avoid hardcoding procedures that copy JMODs from a different JDK vendor/update to mix into the module graph; doing so can cause compatibility errors in native/runtime components.

## 12. jlink Options Still Applicable in Java 27

| Option | Meaning | Caution Required |
| --- | --- | --- |
| `--module-path` / `-p` | Source of named modules/JMODs | Must cover app modules and system modules |
| `--add-modules` | Root modules to link | Specify only module names actually needed |
| `--output` | Output runtime image directory | Do not overwrite an existing image |
| `--launcher` | Generate launcher for module/main class | Must match module/class FQN |
| `--bind-services` | Resolve/bind provider modules | Can significantly enlarge the image |
| `--suggest-providers` | Suggest provider modules for a service | Use to inspect before binding |
| `--compress=zip-N` | Compress resources at level 0–9 | Size vs startup/decompression CPU |
| `--strip-debug` | Strip debug information | May reduce diagnostic capability |
| `--no-header-files` | Exclude header files | Do not use that image as a developer SDK |
| `--no-man-pages` | Exclude man pages | Affects offline reference lookup |
| `--include-locales` | Select locale data with `jdk.localedata` | Must use valid BCP 47 tags |
| `--generate-cds-archive` | Generate CDS archive if supported by image | Depends on JDK/plugin; measure startup and size |
| `--limit-modules` | Limit the set of observable modules | May prevent modules/services from resolving |
| `--save-opts` | Write options to a file | Do not put secrets in options files |
| `--list-plugins` | View plugins supported by the tool | Do not assume plugins from other versions still exist |
| `--ignore-signing-information` | Allow linking in some signed modular JAR cases | **Strips signature-related data**; do not use casually |

To see which plugin options are **actually available**:

~~~bash
jlink --list-plugins
jlink --help
~~~

### 12.1. Compression: Use the Current zip-N Syntax

In Java 27, the documented supported forms are:

~~~bash
--compress=zip-0
--compress=zip-6
--compress=zip-9
~~~

- `zip-0`: no compression.
- `zip-6`: documented default compression level.
- `zip-9`: stronger compression; may cost CPU and is not guaranteed to reduce total size significantly for all workloads.

**Do not recommend `--compress=2` in new guidance**: numeric levels `0/1/2` are **deprecated and planned for removal** in a future release. This is an important difference to watch for when reading `jlink` tutorials written for older JDKs.

### 12.2. Stripping Headers and Manpages Does Not Mean Unlimited Cleanup

A moderate size-reduction command:

~~~bash
jlink --module-path mods --add-modules com.example.app --output dist/slim-runtime --strip-debug --no-header-files --no-man-pages --compress=zip-6
~~~

Do not randomly delete additional directories such as `lib/`, `conf/security/`, `legal/`, or `release` after the linker finishes. Remaining files may be required for JVM startup, TLS/crypto, timezones, native libraries, licensing, or operations.

### 12.3. The include-locales Option

Example for an application requiring localization data for Vietnamese and English:

~~~bash
jlink --module-path mods --add-modules com.example.app,jdk.localedata --include-locales=vi,en --output dist/localized-runtime
~~~

The tags in `--include-locales` are **BCP 47 language tags**. The `include-locales` plugin requires the `jdk.localedata` module. Some locale data still resides in `java.base`; for applications needing full localization, **verify the actual output** rather than inferring solely from the language tag list.

If the program uses `DateTimeFormatter`, `NumberFormat`, or `ResourceBundle` for multiple markets, run integration tests with specific `Locale` values directly on the image. Do not assume custom resource bundle data is modified for you by the linker.

### 12.4. JFR/CDS and Monitoring Tools

A runtime image may lack tools or modules useful for production diagnostics unless you add them. For example:

- `jdk.jfr` supports Java Flight Recorder, when appropriately supported by the runtime/JDK distribution.
- `jdk.management` or other JDK modules may be needed for specific observability mechanisms.
- `jcmd` is a JDK command-line tool; it is **not included by default** in a minimal image.
- `--generate-cds-archive` can aid startup when supported by the image and VM; measure in practice after enabling rather than judging by single-file size.

If running the application in production, define **observability and troubleshooting scenarios** before stripping out needed modules or diagnostic capabilities. A good minimal image is one with **sufficient functionality and operability**, not merely the smallest size.

## 13. Modules Commonly Missed in Real Applications

| Application Need | Module/Provider to Consider | Notes |
| --- | --- | --- |
| HTTP networking | `java.net.http` if using JDK HttpClient | `java.base` still contains basic socket APIs |
| JDBC API | `java.sql` | Does **not** automatically bundle vendor drivers |
| JNDI | `java.naming` | Also depends on provider/config |
| XML parsing | `java.xml` | XML APIs reside in this module |
| Standard JDK logging | `java.logging` | External logging frameworks require separate JARs |
| Management/JMX | `java.management` | Check monitoring integration |
| Extended locale data | `jdk.localedata` | Use with `--include-locales` when needed |
| Extended charsets | `jdk.charsets` | Charsets in `java.base` remain; test special charsets |
| Crypto/TLS providers | Appropriate provider modules, e.g., `jdk.crypto.ec` | Depends on algorithm/protocol/security provider |
| JFR | `jdk.jfr` | Check profiling/recording needs |
| Java desktop APIs | `java.desktop` | UI, font/image-related APIs when needed |

**Do not blindly add all modules from the table**. The table is a checklist, not a universal configuration for every service. The modules you add must serve code or providers actually used.

### 13.1. Runtime Configuration and Resources

A custom image may require:

- Certificate truststores and trust anchors matching the environment.
- Timezone information and locale data.
- Security providers for TLS, key/certificate algorithms.
- Native libraries required for database drivers, crypto, media, or JNI.
- `ServiceLoader` providers, resource bundles, config files, templates, static assets.
- JVM flags, resource limits, logging/tracing setup.
- External connections and secrets from the runtime environment.

**`jlink` does not automatically discover application configuration files residing outside modular artifacts.** If the app reads `./config/application.yml` or `/var/secrets/token` at runtime, the pipeline must distribute/supply that data via an explicit mechanism **outside the image**, or package resources into a module/JAR when appropriate and safe.

### 13.2. TLS/Crypto Is an Easy Place to Go Wrong

An image can run `System.out.println(...)` successfully yet fail on HTTPS connections because providers, algorithms, truststores, or configuration do not match the environment.

When an app uses HTTPS/TLS:

1. Identify the proper JDK security providers and keystore/truststore setup.
2. Ensure the image contains the required modules/providers.
3. Test hostname verification, certificate chains, and cipher suites against target endpoints.
4. Do not disable TLS certificate validation to “fix” an image missing a provider.
5. Do not embed private keys or production secrets inside the runtime image.

## 14. Measuring Size and Performance Properly

Optimizing `jlink` requires measurement. Do not conclude “a 30 MB image is definitely faster than a 70 MB image” solely from disk footprint.

### 14.1. Controlled Comparison

Create two images from the same source/JDK:

~~~bash
jlink --module-path mods --add-modules com.example.app --output dist/base-runtime
jlink --module-path mods --add-modules com.example.app --output dist/compressed-runtime --strip-debug --no-man-pages --no-header-files --compress=zip-9
~~~

Compare sizes on Linux/macOS:

~~~bash
du -sh dist/base-runtime dist/compressed-runtime
~~~

On Windows PowerShell:

~~~powershell
Get-ChildItem -Recurse -File dist/base-runtime |
    Measure-Object -Property Length -Sum

Get-ChildItem -Recurse -File dist/compressed-runtime |
    Measure-Object -Property Length -Sum
~~~

**No fixed size result is guaranteed.** JDK vendor, OS, architecture, included modules, plugins, compression, and developer tools determine the footprint.

### 14.2. Measure Multiple Metrics

| Metric | Why It Matters |
| --- | --- |
| Runtime directory size | Disk/artifact storage cost |
| ZIP/TAR/image layer size | Transfer/caching cost |
| Startup latency | Critical for CLI/serverless/short-lived jobs |
| Warm throughput and p95/p99 latency | Determines performance under real workload |
| Peak RSS / process memory | JVM + native memory + heap |
| Startup CPU load | Impact of decompression/JIT initialization |
| GC allocation/pauses | Cannot be inferred from module count |
| Time to first successful request | Includes runtime + app startup + dependencies |

When verifying, use identical JVM flags, identical workloads, warmups, and run counts. Do not use a single `time bin/java -version` run as evidence for a complex server's startup performance.

### 14.3. Fewer Modules Does Not Mean Less Heap Needed

`--add-modules` determines which modules exist in the image; it does not turn `-Xmx4g` into a 128 MB heap or make objects disappear. Heap/native memory and throughput still depend on workload, object graph, JVM flags, and GC.

A smaller image may help packaging and cold-start somewhat, yet may also demand more CPU for decompression. **Benchmarks decide**; there is no single flag suitable for every service.

## 15. Runtime Images Are Platform-Specific: OS, Architecture, and Distribution

`jlink` generates native runtime components matching the **input JDK's platform**: OS, CPU architecture, and related system libraries. Unlike highly portable JAR bytecode, a Windows x64 image cannot simply be copied to Linux ARM64 and expected to run.

### 15.1. Build Strategy

- Build the image on the same OS/architecture/ABI matching the target environment, or use a supported and verified cross-platform toolkit.
- Check dependencies on the C runtime/glibc, OS native libs, and platform-dependent providers.
- For Linux containers, build and runtime base images should have matching **ABI and native runtime compatibility**.
- For macOS/Windows, consider execution permissions, signing/notarization, or platform-specific native redistributables.
- Do not distribute a single image for every OS without a specific multi-platform solution.
- Record the provenance of the JDK distribution (vendor/version/build/architecture) in release metadata.

### 15.2. Distributing the Image as an Artifact

On Linux/macOS, example of creating an archive after building the image:

~~~bash
tar -C dist -czf hello-runtime-linux-archive.tar.gz hello-runtime
~~~

This example is for an image already linked **for a compatible platform**; the name `linux` must reflect the actual target OS, not something `tar` magically transforms.

On a compatible target machine, extract the entire directory and run the launcher:

~~~bash
tar -xzf hello-runtime-linux-archive.tar.gz
./hello-runtime/bin/hello
~~~

When distributing TAR/ZIP/container layers, preserve **permission bits, symlinks, directory hierarchy, and native libraries**. Do not copy only the executable inside `bin/`.

### 15.3. jlink vs jpackage and Containers

| Tool/Approach | Output |
| --- | --- |
| `jlink` | Custom Java runtime image from a module graph |
| `jpackage` | Application image/native installer; can use jlink internally or a pre-built runtime image |
| Container image | Packages filesystem, OS user/config, app/runtime, and deployment metadata |
| Native-image/AOT compiler outside JDK | Native executable under a separate tool model, not equivalent to jlink |

For desktop apps using `jpackage`, you can build a custom runtime image with `jlink` and pass it in:

~~~bash
jpackage --type app-image --name HelloApp --module-path lib --module com.example.app/com.example.app.Main --runtime-image dist/hello-jar-runtime --dest dist/packages
~~~

**The command above is an integration example**, requiring the input module artifacts and runtime image to actually exist, a JDK with `jpackage`, and appropriate OS permissions. `jpackage` has its own rules for layout, launchers, and resource paths, so test the resulting installer/app image rather than extrapolating from `jlink`.

In containers, you must still choose a base OS runtime compatible with native libs and use a non-root user where appropriate. `jlink` does not replace container security policies, resource limits, or graceful shutdown.

## 16. Non-Modular Applications and Automatic Modules: Practical Options

Not every modern Java library has an explicit descriptor. A JAR placed on `--module-path` may be an **automatic module**; that works for running under JPMS, **but is insufficient for `jlink` to link that module**.

Example error:

~~~text
Error: automatic module cannot be used with jlink: commons.math3
~~~

This is an example of the error type, not a claim that your project uses that artifact. Inspect each real JAR:

~~~bash
jar --describe-module --file lib/some-library.jar
~~~

### 16.1. Three Suitable Options

**Option A — Use a library version with an explicit descriptor.**

If the vendor provides an appropriate modular JAR, prefer upgrading/switching to a verified release containing `module-info.class`. Check transitive dependencies and public APIs before updating. A module descriptor does not guarantee a library is bug-free, but it enables the linker to resolve the graph explicitly.

**Option B — Modularize libraries you own.**

If you own the source, you can author `module-info.java`, define `requires`/`exports`/`opens`/`uses`/`provides`, compile to an explicit modular JAR, and link it. `jdeps --generate-module-info` can suggest a descriptor for **review**, though it cannot automatically understand all reflection, service providers, native requirements, and API semantics.

Do not modify a signed third-party JAR to inject a descriptor and claim signature/binary compatibility remains valid. Perform modularization in accordance with the license and release a tested new artifact version if permitted.

**Option C — Create a runtime image containing only JDK modules, keeping app/JARs external.**

This is a supported solution when you must use JARs that still run on the classpath. For example:

~~~bash
jdeps --multi-release 27 --class-path "lib/*" --print-module-deps app.jar
~~~

The output is a starting point identifying statically referenced JDK modules. Suppose you have verified the application requires `java.base`, `java.sql`, and `java.naming`:

~~~bash
jlink --add-modules java.base,java.sql,java.naming --output dist/jdk-only-runtime --compress=zip-6
~~~

Run with app/JARs **distributed outside the image**:

Linux/macOS:

~~~bash
./dist/jdk-only-runtime/bin/java --class-path "app.jar:lib/*" com.example.app.Main
~~~

Windows PowerShell:

~~~powershell
.\dist\jdk-only-runtime\bin\java.exe --class-path "app.jar;lib/*" com.example.app.Main
~~~

Here `com.example.app.Main` is an **illustrative class name of a non-modular app**, not a module name. These commands only run when `app.jar`, all runtime JARs, and the entry point actually exist. You must distribute **both the image and the JARs**, and verify the classpath and native resources.

### 16.2. Image Containing App Module vs Runtime Containing Only JDK Modules

| Question | App linked inside image | Link JDK runtime only + external JARs |
| --- | --- | --- |
| Does the app need an explicit module descriptor? | Mandatory for an app module linked by jlink | Not required if running on the classpath |
| Does application code live in `lib/modules`? | Yes, if the app module is linked | No; app is distributed separately |
| Running the app | `image/bin/java -m module/class` or `--launcher` | `image/bin/java -cp ... MainClass` |
| Can third-party automatic JARs be linked directly? | No | Can be distributed separately as classpath JARs |
| Need to manage dependencies at deploy time? | Modules are linked; external files still needed if used by app | All JARs, versions, and resources outside the runtime |
| Easy to update app without rebuilding image? | Usually requires relinking when updating in-image modules | Can update app JAR, though compatibility must still be checked |
| Who maintains JDK patches? | Image owner | Image owner |

**Do not call Option C “an app jlink’d into a module image”**; it is a **custom JDK runtime** used to run an external JAR application.

### 16.3. If the App Also Uses Named Modules Outside the Image

You can build a runtime containing only JDK modules and supply application modular JARs on `--module-path` at run time. This is valid provided the graph/runtime image includes sufficient system modules and libraries are distributed properly. However, when the app uses external automatic modules, `jlink` still **cannot link them into the image** — keep them external and verify a valid execution setup.

Do not arbitrarily mix classpath and module path if dependencies cannot resolve. For an explicit named app module, `requires` on an unnamed module is generally **invalid**; JPMS migration requires reviewing the entire graph.

## 17. Integrating jlink into Maven, Gradle, and CI Workflows

A reliable pipeline should separate these steps:

~~~text
Checkout source
      │
      ▼
Select exact JDK 27 (vendor + build + OS/arch)
      │
      ▼
Maven/Gradle:
  compile → unit tests → package modular JARs
      │
      ▼
Prepare module-path with all artifacts/dependencies
      │
      ▼
jdeps / module graph checks (when needed)
      │
      ▼
jlink into a clean image directory
      │
      ▼
Smoke test using image/bin/java, bin/launcher
      │
      ▼
Integration tests: I/O, services, crypto, locale, DB...
      │
      ▼
Sign / checksum / SBOM / archive or container
      │
      ▼
Publish approved artifact, deploy per platform
~~~

### 17.1. Maven: Do Not Confuse the package Phase with jlink

`mvn package` normally produces a JAR/WAR; it **does not automatically** create a custom runtime image without a plugin or build integration running `jlink`.

Conceptual task sequence:

~~~bash
mvn verify
# After producing modular JARs, prepare the module-path in a staging directory.
jlink --module-path staging/modules --add-modules com.example.app --launcher hello=com.example.app/com.example.app.Main --output dist/hello-runtime
~~~

`staging/modules` is an **illustrative path** that the pipeline must populate with complete modular JARs. Do not assume `target/` already holds all dependencies or that all JARs are modularized.

A Maven plugin may support `jlink` as part of the lifecycle, but version, goal names, and plugin capabilities depend on the chosen plugin. Check current plugin documentation; do not copy legacy plugin configs untested on Java 27.

### 17.2. Gradle: The Task Graph Must Bind Inputs/Outputs

Similarly, `./gradlew build` produces/verifies artifacts according to configured tasks and **does not automatically create a jlink image** unless the build includes a task/plugin for it.

A Gradle task/link integration design should:

- Depend on the tasks producing modular JAR artifacts.
- Resolve runtime modules into a reproducible set of inputs.
- Explicitly specify the appropriate JDK toolchain/linker.
- Declare the output directory and ensure the task does not silently mutate another task's outputs.
- Include a smoke-test task that actually launches the **launcher inside the runtime image**.
- Not execute `jlink` during the configuration phase simply because a build script is evaluated.
- Verify real caching/incremental behavior; custom tasks with side effects require clear task inputs/outputs.

If using an existing plugin, verify that it supports Java 27, module naming, service binding, and the intended JDK distribution. Do not rely solely on a Gradle task succeeding once on a developer machine.

### 17.3. Reproducible Step-by-Step Script Example

With the source files from Section 4 created on Linux/macOS:

~~~bash
mkdir -p mods dist
javac --module-source-path src -d mods --module com.example.greetings,com.example.app
java --module-path mods --module com.example.app/com.example.app.Main
jdeps --module-path mods --check com.example.app
jlink --module-path mods --add-modules com.example.app --launcher hello=com.example.app/com.example.app.Main --output dist/hello-runtime --compress=zip-6
./dist/hello-runtime/bin/java --list-modules
./dist/hello-runtime/bin/hello "CI"
~~~

Output of the final line:

~~~text
Hello, CI
~~~

**Conditions:** `dist/hello-runtime` must not yet exist, and the JDK/build environment must support linking. In CI, use a separate staging/output directory per run so you do not have to arbitrarily delete another build's artifacts.

The Windows equivalent replaces the image executable with `.\dist\hello-runtime\bin\hello.exe`; the JDK commands `javac`/`jdeps`/`jlink` use the same module arguments.

### 17.4. Separate Publishing from Building/Testing

Finishing linking **does not automatically publish** the image to a registry/repository or deploy it. CI should:

1. Produce an artifact with a clear version/build identifier.
2. Run smoke and integration tests against that artifact.
3. Compute checksums, generate metadata/SBOM, and sign per policy.
4. Store the tested artifact in a controlled repository.
5. Only publish/deploy through a stage with appropriate authorization.

Do not rebuild with a different JDK in the deploy stage and assume the new image matches the tested image.

## 18. Maintaining and Securing Custom Runtime Images

**This is a mandatory responsibility when using `jlink`:** the owner must **update the runtime image themselves**. Updating the JDK on the build machine or runtime host **does not automatically replace the linked runtime binaries inside an existing image**.

### 18.1. When a JDK Patch Arrives

The proper process:

1. Select a **patched JDK 27 build** from a trusted source, or a new target release per the organization's support lifecycle policy.
2. Update build provenance and toolchain version.
3. Rebuild modular artifacts if compiler/toolchain changes require it.
4. Re-run `jlink` from the patched JDK to create a **new image**.
5. Test behavior, security providers, locale/timezone, native libraries, and startup.
6. Release the new artifact/image and deploy in a controlled manner.
7. Verify `image/bin/java --version` on the actual production artifact.

**Do not** manually patch `lib/modules` or copy individual `.dll`/`.so` files from another JDK update and consider the runtime patched. Native components and modules can depend on each other.

### 18.2. A Minimal Image Does Not Mean a Secure Image

An image containing only a few modules can still:

- Include libraries with CVEs if the JDK version is unpatched.
- Use an incorrect or incomplete TLS truststore/certificates.
- Be configured to run with overly broad root privileges.
- Contain accidentally packaged secrets.
- Use a vulnerable third-party native library or JAR.
- Lack the logging/monitoring capabilities needed to detect incidents.

**Reducing attack surface by removing unused modules** is a benefit, but you must still perform dependency scanning, container hardening, secret management, and patch management.

### 18.3. Signatures and License Information

`--ignore-signing-information` can cause the linker to drop signature-related entries from signed modular JARs. It is not a harmless “speed up the build” flag. If you encounter an error with a signed JAR:

- Verify the genuine JAR, its publishing source, and its signature.
- Check policy for handling signed artifacts when linking.
- Do not enable this flag in production CI without security/legal approval.
- Retain license notices and attribution when distributing runtimes/JARs as required by the distribution.

Files under `legal/` may fulfill license terms. Do not delete the legal directory just to save a few KB.

### 18.4. Reproducible Artifact Policy

Record in release metadata:

- JDK vendor, `java.version`, `java.runtime.version`, and build.
- OS, architecture, and native runtime requirements.
- Maven/Gradle toolchain and plugin versions.
- Module graph / `--add-modules` / `--bind-services` / compression flags.
- Versions, checksums, and provenance of modular JARs.
- Binary checksum of the image archive or container artifact.
- Smoke/integration test results and security scan outcomes.

Pinning all inputs helps recreate the image during incidents. **Do not assume** two textually identical `jlink` commands always yield byte-for-byte identical archives across different JDK vendors or OSes.

## 19. Diagnosing Common jlink Errors

| Symptom | Common Cause | How to Investigate |
| --- | --- | --- |
| `Module ... not found` | Wrong module name; missing user JAR or system module | `jar --describe-module`, `--module-path`, `jlink --help` |
| `automatic module cannot be used with jlink` | JAR lacks an explicit descriptor | Use a true modular JAR or a runtime-only image |
| `java.base` not found | JDK lacks JMODs and doesn't support linking-from-runtime, or wrong path | `jlink --help` capabilities; verify JDK |
| `Error: directory ... already exists` | Output directory already exists | Use a new output or controlled clean staging |
| Split package / reads conflict | Two modules own/export the same conflicting package | Read descriptors, remove duplicate JARs, fix module graph |
| Image runs `java --version` but app fails | App module not linked, wrong main class, or missing dependency | `image/bin/java --list-modules`, launcher, `-m` |
| `NoClassDefFoundError` after linking | Dynamic dependency or external JAR missing | JFR/stack trace, `jdeps`, and runtime classpath |
| `ServiceConfigurationError` | Missing provider, bad descriptor, or provider fails to initialize | `uses`/`provides`, `--bind-services`, `--suggest-providers` |
| JDBC reports no driver | `java.sql` present but driver provider/JAR missing | Driver module name, classpath/service discovery |
| HTTPS/TLS fails in image | Missing crypto provider, truststore, or native/security config | Security modules, trust anchors, endpoint test |
| Wrong locale/charset | Required module/data stripped | `jdk.localedata`/`jdk.charsets`, integration tests |
| `UnsatisfiedLinkError` | Native library wrong OS/arch or not packaged | Runtime architecture, system libs, and JNI paths |
| Image runs on build host but fails on target | Different OS/CPU/ABI or missing shared libs | Build platform matrix, `file`/`ldd` on target platform |
| `jpackage` fails after jlink | Runtime image unsuitable for packaging/launcher | `jpackage --verbose`, image layout, tool versions |
| Image too large | `--bind-services`/`ALL-MODULE-PATH` or too many providers | `--list-modules`, compare graphs, refine roots |
| Cannot use `jcmd` inside container | Minimal image omits diagnostic tools | Use external JDK tools or appropriate observability setup |
| Rebuilt image still has CVEs | CI uses stale JDK base or unpatched dependencies | `image/bin/java --version`, provenance, security scan |

### 19.1. Check the Right Tool First

~~~bash
java -version
jlink --version
jlink --help
jlink --list-plugins
~~~

If the JDK on `PATH` does not match the JDK selected by your toolchain/CI, specify the full path to the appropriate JDK's `bin/jlink`. Do not assume `JAVA_HOME` and `PATH` are always aligned.

### 19.2. Check Inputs Before Linking

~~~bash
java --module-path lib --list-modules
jar --describe-module --file lib/com.example.app.jar
jdeps --module-path lib --check com.example.app
~~~

`java --list-modules` displays observable modules in the given configuration; **it does not mean all of them will be linked**. `jdeps` helps check static dependencies but cannot discover every config-driven service or provider.

### 19.3. Check the Image After Linking

Linux/macOS:

~~~bash
./dist/hello-runtime/bin/java --version
./dist/hello-runtime/bin/java --list-modules
./dist/hello-runtime/bin/java --module com.example.app/com.example.app.Main
~~~

Windows PowerShell:

~~~powershell
.\dist\hello-runtime\bin\java.exe --version
.\dist\hello-runtime\bin\java.exe --list-modules
.\dist\hello-runtime\bin\java.exe -m com.example.app/com.example.app.Main
~~~

If the third command works but `bin/hello` fails, check the `--launcher` mapping and native executable permissions. If both fail, inspect the main class, module descriptor, and exception message.

### 19.4. Do Not Unconditionally “Fix” Missing Modules with ALL-MODULE-PATH

`--add-modules ALL-MODULE-PATH` can pull in too many observable modules, bloating the image and causing conflicts. It is a meaningful option in certain technical tasks, **not a default fix** for a misspelled dependency or missing provider.

A better fix:

1. Identify the module actually missing.
2. Find out why that dependency was not resolved.
3. Declare `requires`/`uses`/`provides` properly if you own the code.
4. Add the exact provider root or controlled service binding when justified.
5. Re-run `jlink` and integration tests.

## 20. Functional Testing Scenarios for a Runtime Image

A successfully generated image is not guaranteed to run a production application. You need a test suite verifying critical modules and resources.

### 20.1. Basic Verification Layer

- `image/bin/java --version` reports the expected runtime version and vendor.
- `image/bin/java --list-modules` contains the root module and required dependencies.
- The launcher generated via `--launcher` starts the app with sample input and returns the expected exit code.
- The app image directory contains all needed files; it does not implicitly depend on a full JDK on `PATH`.
- On a compatible target machine, test running when **no other JDK** is configured on `PATH`.

### 20.2. Application Functional Layer

- HTTP client/server connects under the required security/TLS policy.
- JDBC driver is discovered and connects to a test database.
- JSON/DI/ORM/reflection can still access appropriately exported/opened modules and packages.
- `ServiceLoader` finds all required providers.
- Locale, charset, timezone, and resource bundles yield expected results.
- Native/JNI dependencies load cleanly.
- Config files, templates, and application resources exist at the right paths.
- Logging/tracing/metrics/profiling operate according to operational requirements.
- Graceful shutdown and signal handling behave as expected when launched via the launcher.

### 20.3. Deployment and Maintenance Layer

- Artifact runs on the intended OS/arch/ABI.
- Execute permissions and file ownership are set properly, without excessive privileges.
- No secrets exist inside the image, JARs, or logged command-line arguments.
- Dependencies and JDK modules are scanned against an up-to-date CVE database.
- A path exists to rebuild the image from a patched JDK and version-pinned module artifacts.
- Rollback/roll-forward instructions exist across image versions.
- Checksums, SBOM/provenance, and license notices are archived.
- Performance tests confirm size/startup/throughput remain within budget.

## 21. Practical jlink Checklist on Java 27

- [ ] Clearly define the goal: **link the app into the image** or build a **JDK-only runtime image for external JARs**.
- [ ] Use the exact JDK 27 build/toolchain, verifying `java` and `jlink` come from the same matching source.
- [ ] Check whether the JDK has `jmods` or has `Linking from run-time image enabled` per JEP 493.
- [ ] Have valid explicit module descriptors for all application/library modules to be linked.
- [ ] Do not confuse an automatic module with an explicit module that `jlink` can link.
- [ ] `--module-path` includes all required input modules.
- [ ] `--add-modules` uses **module names**, not JAR filenames or class names.
- [ ] Each module has accurate `requires`/`exports`/`opens` matching its API contract.
- [ ] Checked the module graph with `jdeps` and ran the app on the module path before linking.
- [ ] Accounted for service loading: `uses`/`provides`, explicit providers, or controlled `--bind-services`.
- [ ] Verified provider modules: JDBC, crypto, charset, locale, logging, and other actually used services.
- [ ] Use current compression syntax `--compress=zip-0` through `zip-9`; do not put `--compress=2` in new configs.
- [ ] Do not manually strip `lib/`, `conf/security/`, or legal notices just to shave size.
- [ ] Build the image into a fresh output directory, isolated across build jobs.
- [ ] Able to run `image/bin/java --list-modules` and the entry point **from the image itself**.
- [ ] Tested on the target machine's exact OS/architecture/runtime dependencies.
- [ ] Distribute the **entire image directory**, preserving permissions/symlinks.
- [ ] If using `jpackage`, verified the resulting application image/installer actually installs and runs.
- [ ] Confirmed config, certificates, secrets, and external resources are supplied properly.
- [ ] Verified startup, functionality, GC/memory/performance, and required diagnostics.
- [ ] Have CI rebuild the image when the JDK receives patches, rather than relying on updating a JDK outside the image.
- [ ] Maintain metadata on JDK vendor/build, module graph, input artifacts, checksums, and provenance.
- [ ] Do not use `--ignore-signing-information` or `ALL-MODULE-PATH` unconditionally to mask errors.
- [ ] If the image is smaller, measured startup/throughput and confirmed features remain intact.

## 22. Official Documentation and References

- [Java SE 27 — The jlink Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html) — syntax, module path, root modules, launchers, compression, plugins, service binding, and runtime images.
- [Java SE 27 — The jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — analyzing module graphs, `--check`, and `--print-module-deps`.
- [Java SE 27 — The jmod Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jmod.html) — JMOD files, native/config resources, and distinguishing JMODs from runtime JARs.
- [Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `--module-path`, `--module`, `--list-modules`, and `--describe-module`.
- [Java SE 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--module-source-path` and compiling modular Java sources.
- [Java SE 27 — The jar Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html) — creating and validating modular JARs.
- [Java SE 27 — The jpackage Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html) — creating application images/native installers and using `--runtime-image`.
- [Java SE 27 — java.lang.module](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/module/package-summary.html) — JPMS resolution and configuration model.
- [Java SE 27 — java.util.ServiceLoader](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/ServiceLoader.html) — mechanism for discovering/initializing service providers.
- [JEP 282 — jlink: The Java Linker](https://openjdk.org/jeps/282) — design of the Java linker tool.
- [JEP 261 — Module System](https://openjdk.org/jeps/261) — semantics of the Java Platform Module System.
- [JEP 493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) — JDK vendor build capability requiring no JMODs when enabled.

**Conclusion:** `jlink` in Java 27 transforms a **set of named modules and a valid dependency graph** into a **custom runtime image** containing the JVM and the exact selected modules. A safe workflow is **compile to modular artifacts → verify the module graph → link with `jlink` → run/test with the in-image JVM → package for the platform → release and maintain patches**. Do not confuse the image with a native executable, do not assume automatic JARs or dynamic service providers are always linked, and do not use outdated compression flags or JMOD assumptions when the JDK distribution supports the newer model.
