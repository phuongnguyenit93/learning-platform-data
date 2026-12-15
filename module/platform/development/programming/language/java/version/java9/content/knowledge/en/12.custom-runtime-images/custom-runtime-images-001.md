# Role of jlink in the Linking Phase

## Objectives

In a modular Java application, compiling and packaging JARs are only the first two steps. At deployment time, the application still needs a runtime containing the Java modules the program uses. The **jlink** tool performs the linking phase: it resolves the input set of modules, pulls in the required dependencies, and creates a **custom runtime image** containing the runtime along with the selected application modules.

This lesson presents the role of jlink in the JPMS development and deployment workflow, how to select root modules, how to handle service providers, how to configure a runtime image, and how to verify the image after creation.

After this lesson, you will be able to:

- Distinguish between compile, package, link, and run.
- Prepare a module path for jlink using JDK modules and modular JARs.
- Select root modules with `--add-modules` and understand dependency closure.
- Decide when `--bind-services` is needed.
- Create a runtime image with a custom launcher.
- Tune the image size using current options.
- Verify the modules, launcher, and behavior of the image before release.

## 1. Where Does jlink Fit in the Modular Java Workflow?

The deployment workflow for a modular application typically has four phases:

1. **Compile:** javac compiles source code into bytecode and module descriptors.
2. **Package:** jar packages classes and `module-info.class` into a modular JAR.
3. **Link:** jlink resolves modules and creates a runtime image.
4. **Run:** users launch the application using the created runtime image.

Example:

~~~text
Java source code
    |
    v
javac
    |
    v
Compiled modules
    |
    v
jar
    |
    v
Modular JAR
    |
    v
jlink + JDK jmods
    |
    v
Custom runtime image
    |
    v
Application launcher
~~~

**javac** is responsible for compiling source code. **jar** packages modules. **jlink** links modules into a deployable runtime image. jlink neither compiles Java source code nor turns bytecode into a native executable.

A runtime image typically contains:

- The Java runtime needed to run the application.
- The resolved platform modules.
- The application modules selected for linking.
- Native libraries, runtime configuration, and bundled data.
- Java commands or custom launchers generated inside the image.

The goal is to provide a runtime tailored to the set of modules the application needs. The image can be smaller than a full JDK, though the actual size depends on dependencies, service binding, resources, and optimization options.

jlink was introduced alongside JPMS in Java 9 and remains a current tool in modern JDKs. It is shipped inside the JDK, not as a standalone runtime tool.

## 2. What Inputs Does jlink Accept?

jlink works with modules. The module path during linking usually consists of two groups of inputs:

- The **jmods** directory of the JDK being used for linking.
- The directory containing the modular JARs or JMODs of the application and its dependencies.

Example structure:

~~~text
project/
├── src/
│   └── com.acme.cli/
│       ├── module-info.java
│       └── com/acme/cli/Main.java
├── out/
│   └── com.acme.cli/
│       ├── module-info.class
│       └── com/acme/cli/Main.class
├── mods/
│   └── com.acme.cli.jar
└── image/
    └── runtime image created by jlink
~~~

The JDK has a `jmods` directory containing platform modules in JMOD format. An application's modular JAR has a module descriptor at the root of the JAR. jlink uses these modules to resolve and link.

An explicit application module has a descriptor, for example:

~~~java
module com.acme.cli {
    requires java.logging;
}
~~~

The module name in the descriptor is the identifier used when selecting roots or declaring dependencies. The JAR filename may differ, but the module name must match.

### Inputs That Cannot Replace the Module Path

jlink is not a tool for arbitrarily packaging any JAR on the classpath. A library without a module descriptor or one that is only an automatic module cannot be placed directly into a runtime image as an input named module. Convert the dependency to be linked into a module with an appropriate descriptor, or use a different packaging solution for unmodularized code.

If the application still has dependencies that only run on the classpath, address the architecture and distribution strategy for those dependencies before choosing jlink as the image creation tool.

## 3. Selecting Root Modules with --add-modules

The most important option to start linking is:

~~~bash
jlink --module-path PATH --add-modules MODULES --output IMAGE
~~~

**--add-modules** specifies the root modules that the image must contain. From those roots, the module resolver automatically pulls in the required `requires` dependencies.

For example, the application has the descriptor:

~~~java
module com.acme.cli {
    requires java.logging;
}
~~~

When selecting `com.acme.cli` as the root, the `java.logging` dependency and its subsequent dependencies are resolved. `java.base` is the foundational platform module and is always present in the runtime image.

If the application has multiple root modules, list them separated by commas:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.acme.cli,com.acme.reporting \
      --output image
~~~

The selected modules can reside within the same application. jlink will link the dependency closure of those roots.

### ALL-MODULE-PATH

You can use:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules ALL-MODULE-PATH \
      --output image
~~~

`ALL-MODULE-PATH` adds every module found on the module path to the root set. This can be useful in certain testing workflows, but it easily causes the runtime image to contain unnecessary application modules. When the entry point is known, prefer declaring the exact root modules explicitly.

### --limit-modules

`--limit-modules` restricts the set of modules observable to the resolver during linking:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.acme.cli \
      --limit-modules java.base,java.logging,com.acme.cli \
      --output image
~~~

This option can help restrict the module universe for a specialized image. The list must include the modules required to resolve the roots and dependencies. If the limit omits a required module, linking will fail.

## 4. The jlink Module Path

The `--module-path` option specifies where to locate modules:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.acme.cli \
      --output image
~~~

In this example:

- `$JAVA_HOME/jmods` contains the JDK modules.
- `mods` contains the application's modular JARs.
- `com.acme.cli` is the root module.
- `image` is the generated runtime image directory.

The separator between multiple entries in the module path depends on the operating system:

| Environment | Separator |
|---|---|
| Windows | Semicolon `;` |
| Linux | Colon `:` |
| macOS | Colon `:` |

PowerShell example on Windows:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.acme.cli --output image
~~~

Example on Linux or macOS:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" --add-modules com.acme.cli --output image
~~~

Specify both the JDK `jmods` and the application module path explicitly so the command is easy to read, verify, and reproduce. Use the JDK matching the runtime version you intend to distribute.

## 5. Service Binding with --bind-services

A module can declare `uses` to consume a service:

~~~java
module com.acme.app {
    requires com.acme.api;
    uses com.acme.spi.Formatter;
}
~~~

Another module provides the implementation:

~~~java
module com.acme.provider {
    requires com.acme.api;
    provides com.acme.spi.Formatter
        with com.acme.provider.UpperFormatter;
}
~~~

If only the roots and `requires` dependencies are linked, the provider is not automatically added to the image simply because the application declares `uses`. When you want jlink to include service providers observable on the module path, use:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.acme.app \
      --bind-services \
      --output image
~~~

**--bind-services** instructs jlink to link the modules that provide services along with their dependencies. This is useful when the application needs service implementations directly inside the runtime image.

Note the following:

- The provider must be present on the module path at link time.
- The provider must declare `provides` in its module descriptor or use an equivalent provider mechanism supported by JPMS.
- The service consumer must declare `uses`.
- Service binding can bring many additional modules into the image, including providers of platform services.
- Always inspect the module list after linking to know what the image actually contains.

`--bind-services` is a link-time decision. It does not automatically turn an external plugin directory into a dynamic plugin loading mechanism. If the application needs to discover plugins installed after the runtime image has been released, design `ModuleLayer` and `ServiceLoader` separately at runtime.

## 6. Creating a Launcher for the Application

A runtime image can include the general `java` command. So users do not have to remember the module name and main class, you can create a custom launcher using `--launcher`:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.acme.cli \
      --launcher demo=com.acme.cli/com.acme.cli.Main \
      --output image
~~~

Syntax:

~~~text
--launcher <name>=<module>[/<mainclass>]
~~~

Where:

- `name` is the name of the generated launcher command.
- `module` is the application module.
- `mainclass` is the class containing `main` if it needs to be specified explicitly.

The launcher uses the linked runtime image. On Linux/macOS, the command is typically located at `image/bin/demo`. On Windows, jlink generates an executable launcher and a corresponding batch file, such as `image/bin/demo.bat`.

Application arguments can be passed after the launcher name just like when running `java` normally. The launcher does not require the user to specify an external JDK module path because the runtime is already contained in the image.

## 7. Options for Tuning the Runtime Image

jlink provides options to adjust the size and contents of the runtime image. Choose them according to product requirements and test the image after applying them.

| Option | Role |
|---|---|
| `--output` | Target directory for the runtime image |
| `--add-modules` | Root modules to link |
| `--module-path` | Location to search for input modules |
| `--bind-services` | Includes service provider modules and their dependencies |
| `--launcher` | Creates an application launch command |
| `--strip-debug` | Strips debug information |
| `--no-header-files` | Excludes C header files from the image |
| `--no-man-pages` | Excludes manual pages from the image |
| `--compress=zip-N` | Compresses resources in the image at the specified zip level |
| `--limit-modules` | Limits the observable set of modules |
| `--verbose` | Prints detailed information during linking |
| `--list-plugins` | Lists optimization plugins supported by the current JDK |

### Compression

In modern JDKs, the compression syntax uses `zip-N` values:

~~~bash
--compress=zip-6
~~~

Common levels:

- `zip-0`: no resource compression.
- `zip-6`: default compression level in JDK 24.
- `zip-9`: higher compression level.

Do not use old numeric forms like `--compress=2` in new builds. JDK 24 warns that these numeric values are deprecated and may be removed in a future release. Use `zip-0` through `zip-9` to express intent clearly.

Compression can reduce storage size, but decompression time and application loading characteristics must be weighed. Measure image size and check startup time in the target environment.

### Stripping Debug Info and Removing Development Documentation

Example:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.acme.cli \
      --strip-debug \
      --no-header-files \
      --no-man-pages \
      --output image
~~~

`--strip-debug` removes debug information from eligible components of the image. `--no-header-files` and `--no-man-pages` remove headers/documentation meant for native development. Enable these only when the deployed application does not need those components.

### jlink Plugins

Several optimization options are provided as plugins. The available list can vary by JDK and vendor. Use:

~~~bash
jlink --list-plugins
~~~

to check which plugins are actually available in the JDK being used for the build. Do not copy options from another JDK without verifying support.

## 8. Using jdeps to Identify Dependencies to Link

When unsure which platform modules an application needs, `jdeps` can analyze the dependencies of a modular application.

Example:

~~~bash
jdeps --print-module-deps --module-path mods --module com.acme.cli
~~~

For the example using `java.logging`, the output on JDK 24 is:

~~~text
java.base,java.logging
~~~

This list helps inspect the platform modules referenced by the application. It is useful when preparing a `jlink` command or reviewing dependencies after code changes.

`jdeps` analyzes bytecode dependencies and module descriptors. Its output should be cross-checked against actual runtime behavior, especially when the application uses reflection, `ServiceLoader`, dynamically loaded resources by name, or libraries integrated via configuration.

Do not omit a module solely because `jdeps` does not detect a static reference if the application requires that module through a dynamic mechanism.

## 9. Complete Example: Creating a Custom Runtime Image

This example creates a modular application that uses `java.logging`, packages it into a JAR, and links a runtime image with a custom launcher.

### Source Structure

~~~text
src/
└── com.acme.cli/
    ├── module-info.java
    └── com/acme/cli/Main.java
~~~

File `src/com.acme.cli/module-info.java`:

~~~java
module com.acme.cli {
    requires java.logging;
}
~~~

File `src/com.acme.cli/com/acme/cli/Main.java`:

~~~java
package com.acme.cli;

import java.util.logging.Logger;

public class Main {
    public static void main(String[] args) {
        Logger.getLogger(Main.class.getName())
                .info("Linked runtime ready");
        System.out.println("Hello from custom runtime");
    }
}
~~~

### Compiling the Module

Run from the project root directory:

~~~bash
javac --release 17 -d out --module-source-path src -m com.acme.cli
~~~

This command creates class files and `module-info.class` under `out/com.acme.cli`.

### Packaging the Modular JAR

~~~bash
mkdir mods
jar --create --file mods/com.acme.cli.jar -C out/com.acme.cli .
~~~

You can verify the module descriptor:

~~~bash
jar --describe-module --file mods/com.acme.cli.jar
~~~

The output should show the `com.acme.cli` module and its `java.logging` dependency.

### Linking the Runtime Image

On Linux/macOS:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.acme.cli \
      --launcher demo=com.acme.cli/com.acme.cli.Main \
      --strip-debug \
      --no-header-files \
      --no-man-pages \
      --compress=zip-6 \
      --output image
~~~

On Windows PowerShell:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;mods" --add-modules com.acme.cli --launcher demo=com.acme.cli/com.acme.cli.Main --strip-debug --no-header-files --no-man-pages --compress=zip-6 --output image
~~~

This command:

1. Reads platform modules from the JDK `jmods` and the application module from `mods`.
2. Selects `com.acme.cli` as the root.
3. Automatically resolves `java.logging` and required dependencies.
4. Creates the `demo` launcher.
5. Strips debug information, header files, and man pages.
6. Compresses resources using `zip-6`.
7. Writes the runtime image to `image`.

The output directory must meet jlink's requirement: it must not exist yet or must be an empty directory. Choose a fresh output path for each build to avoid accidentally overwriting an image currently in use.

### Running the Application from the Image

Linux/macOS:

~~~bash
./image/bin/demo
~~~

Windows:

~~~powershell
.\image\bin\demo.bat
~~~

Program stdout:

~~~text
Hello from custom runtime
~~~

The logger also writes an `INFO` line to stderr. When run on JDK 24, the message looks like:

~~~text
INFO: Linked runtime ready
~~~

You can run the main class directly using `java` inside the image:

~~~bash
./image/bin/java --module com.acme.cli/com.acme.cli.Main
~~~

On Windows:

~~~powershell
.\image\bin\java.exe --module com.acme.cli/com.acme.cli.Main
~~~

### Inspecting Modules in the Image

Use the image's own `java` executable:

~~~bash
./image/bin/java --list-modules
~~~

With JDK 24 and the example above, the list includes:

~~~text
com.acme.cli
java.base@24.0.2
java.logging@24.0.2
~~~

This shows that the image contains the application, `java.base`, and `java.logging`. JDK modules unrelated to the application's dependencies do not appear in this list.

The example was compiled with `javac --release 17` and linked using `jlink` from JDK 24. The generated runtime image is a JDK 24 runtime; the `--release 17` option only sets the compilation baseline for the source code's bytecode/API and does not turn the image into a Java 17 runtime.

## 10. Service Binding in a Runtime Image: Conceptual Example

Suppose an application has a service consumer:

~~~java
module com.acme.app {
    requires com.acme.api;
    uses com.acme.spi.Formatter;
}
~~~

and a provider module:

~~~java
module com.acme.provider {
    requires com.acme.api;
    provides com.acme.spi.Formatter
        with com.acme.provider.UpperFormatter;
}
~~~

If `com.acme.provider` is on the module path at link time, you can ask jlink to include the provider:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" \
      --add-modules com.acme.app \
      --bind-services \
      --output image
~~~

After linking, run `java --list-modules` to confirm the provider is present. When the application calls `ServiceLoader.load(Formatter.class)`, the provider linked into the image can be discovered according to the service configuration.

In testing on JDK 24, the application used `Formatter` and the `UpperFormatter` provider was linked via `--bind-services`. When running the application inside the image, stdout was:

~~~text
JLINK
~~~

Service binding can bring many additional platform modules into the image because they also provide services used within the module graph. Therefore, compare the module list and image size before and after enabling this option.

## 11. jlink and jpackage Have Different Roles

jlink creates a runtime image containing the Java runtime and linked application modules. `jpackage` is used to create platform-specific application distribution packages, such as installers or OS-appropriate application bundles.

| Tool | Role |
|---|---|
| `javac` | Compiles source code |
| `jar` | Packages modular JARs |
| `jlink` | Links modules into a custom runtime image |
| `jpackage` | Packages the application into an installer/distribution package |

A workflow can use `jlink` to create a runtime image and then use `jpackage` to build an installer containing that application and runtime. `jlink` itself does not create OS installers.

## 12. Limitations to Consider

### Runtime Images Are Platform-Specific

A runtime image contains native libraries and platform-dependent components. Build and test the image for the exact operating system, CPU architecture, and target deployment environment. Do not assume a Windows image can run as-is on Linux or macOS.

### JDK Version Used for Linking

A runtime image is created from the modules of the JDK providing `jmods` to the `jlink` command. If JDK 24 is used to link, the image will contain a JDK 24 runtime. Compiling code with `--release 17` does not change this runtime version.

If the product must run on Java 17, use an appropriate JDK 17 to link the image and test against that exact baseline.

### Dynamic Dependencies and Reflection

`jdeps` primarily analyzes dependencies observable from bytecode and module descriptors. Applications using reflection, `ServiceLoader`, class names from configuration, or dynamic resources may need modules that static analysis does not automatically detect.

Inspect the module list and run integration tests on the actual image. Add root modules or enable service binding when the application design requires it.

### Size Is Not Always Smaller

An image can be larger than expected if root modules pull in many dependencies, `--bind-services` is enabled, or large resources are retained. Do not assume enabling every optimization option will always make the application faster or smaller.

Measure image size, startup time, and behavior on the target environment before choosing a release configuration.

### The Module Path Must Contain All Required Modules

If jlink reports that a module is not found or dependencies cannot be resolved, check the module name in `module-info.java`, the JAR/JMOD locations, and the module path. The JAR filename does not necessarily match the module name.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Module not found | Module path is missing a JAR/JMOD or the root name is wrong | Check `--module-path` and `jar --describe-module` |
| Module resolution failed | Missing `requires` dependency or conflicting module graph | Check `module-info.java` and dependency closure |
| Automatic module not accepted | Input lacks an explicit descriptor suitable for linking | Modularize the dependency or choose a different distribution approach |
| Image missing provider | Provider was not linked or `--bind-services` is missing | Check `uses`/`provides` and the module path at link time |
| Launcher fails to run | Wrong module/main class or wrong launcher name called on OS | Check `--launcher` and files in `image/bin` |
| Image missing resources or locales | Optimization removed required components or corresponding plugin not configured | Check the plugin list and run integration tests |
| Invalid output path | Target directory already contains data | Use a new output directory or clean the managed build directory properly |
| Image runs on build machine but fails on target | Different OS, architecture, native dependencies, or runtime expectations | Build the image for the target platform and test in the matching environment |

A good diagnostic workflow is to verify the module path, verify the root modules, read resolution errors, inspect the module list inside the image, and run the exact launcher being released.

## 14. Reproducible Build and Verification Workflow

A linking pipeline should perform:

1. Compile modules using the chosen JDK baseline.
2. Package modular JARs.
3. Use `jdeps --print-module-deps` to assist in reviewing dependencies.
4. Select the exact root modules for the application.
5. Decide whether `--bind-services` is required.
6. Run `jlink` with the JDK `jmods` and application modules on the module path.
7. Create a launcher with `--launcher` if needed.
8. Run `java --list-modules` from the newly created image.
9. Run integration tests using the image's launcher.
10. Verify the image on the actual deployment operating system and architecture.
11. Record the JDK version, module roots, jlink options, and list of plugins used.

Build options can be saved in a script or argument file for reproducibility. jlink supports reading options from a file using the `@filename` syntax; manage this file alongside the build configuration.

## Conclusion

jlink handles the linking phase in the JPMS application deployment workflow. It takes root modules, resolves dependencies, optionally adds service providers, and creates a runtime image capable of running the application without requiring a full JDK installation on the target machine.

When using jlink, specify the module path and root modules accurately, use `--bind-services` when the application needs providers inside the image, create an appropriate launcher, and verify the runtime image using the image's own Java executable. Use current compression syntax such as `zip-6`, test on the target platform and JDK version, and only then promote the image into the distribution pipeline.
