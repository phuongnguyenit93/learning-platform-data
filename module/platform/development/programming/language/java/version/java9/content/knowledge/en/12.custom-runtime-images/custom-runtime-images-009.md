# Constraints by Operating System, Architecture, and Input JDK

## 1. Why Is jlink Platform-Dependent?

`jlink` creates a custom **runtime image** by selecting required modules, resolving dependencies, and packaging the corresponding runtime components. The output is not just Java bytecode files. A runtime image also contains the JVM, native launchers, native libraries, and internal JDK data structures.

Because it contains native components, a runtime image is built for a specific platform. For example, an image built on Windows x64 cannot be copied as-is to Linux x64 or Windows ARM64.

When preparing a build, three independent factors must be determined:

1. **Target platform:** the operating system and CPU architecture where the image will run.
2. **Target JDK:** the feature release of the runtime to create, such as Java 17 or Java 25.
3. **Input module set:** JMODs/JARs and native libraries must be compatible with the target platform and target JDK.

Do not confuse the application's bytecode version with the generated runtime version. `javac --release 17` can produce bytecode compatible with Java 17, but if `jlink` and JMODs from JDK 25 are used, the runtime image is still Java 25.

## 2. Concepts to Distinguish

| Component | Role |
|---|---|
| JDK | Java Development Kit, containing `javac`, `jlink`, `jmod`, and JDK modules |
| `jlink` | Tool for linking modules into a runtime image |
| JMOD | Module archive format that can contain classes, native libraries, commands, headers, and bundled resources |
| Modular JAR | JAR containing `module-info.class`, declaring the module name and dependencies |
| Module path | Location where `jlink` searches for input modules |
| `java.base.jmod` | Mandatory foundational module defining the feature release and platform constraints of the input JDK |
| Runtime image | Linked runtime distribution capable of running an application without installing a full JDK |

A full JDK typically has the following layout:

~~~text
jdk/
├── bin/
│   ├── java
│   ├── javac
│   ├── jlink
│   └── jmod
└── jmods/
    ├── java.base.jmod
    ├── java.logging.jmod
    ├── java.sql.jmod
    └── ...
~~~

When using `jlink`, both the linker tool and appropriate input modules are required. A stripped-down runtime image does not necessarily retain a `jmods` directory, so an arbitrary runtime image cannot serve as a replacement input for a JDK.

## 3. Constraints by Operating System and CPU Architecture

JDK JMODs carry target platform metadata. You can inspect it with:

~~~bash
jmod describe "$JAVA_HOME/jmods/java.base.jmod"
~~~

Example on a Windows x64 JDK:

~~~text
java.base@25.0.1
...
platform windows-amd64
~~~

The platform name indicates both the operating system and architecture. Some common forms look like:

| Platform | Example Platform Name |
|---|---|
| Windows x64 | `windows-amd64` |
| Windows ARM64 | `windows-aarch64` |
| Linux x64 | `linux-amd64` |

Exact names depend on the JDK distribution and supported platforms. Read the metadata of the actual JMOD rather than guessing the name.

During module resolution, `jlink` checks the target platform constraints of modules. If the base module is `windows-amd64` while another JMOD is marked `linux-amd64`, linking is rejected. An architecture mismatch is also rejected, even when the operating system is the same.

Example error when mixing a Windows x64 module with a Linux x64 module:

~~~text
Error: Module java.base has constraints on target platform
(windows-amd64) that conflict with other modules: linux-amd64
~~~

Example error when mixing Windows x64 with Windows ARM64:

~~~text
Error: Module java.base has constraints on target platform
(windows-amd64) that conflict with other modules: windows-aarch64
~~~

This is a real module graph constraint, not a path syntax error. Changing path separators or renaming JMOD files does not make native binaries compatible with one another.

### 3.1. jlink Is Not a Runtime Cross-Compilation Tool

The `--module-path` option specifies where to locate modules; it does not choose the target operating system. `jlink` has no general option to turn a Windows JMOD set into a Linux runtime or convert an x64 runtime into ARM64.

The `--endian little|big` option controls the byte order of `jimage` data; it does not change the operating system, CPU architecture, or native executable format.

If you need to distribute across multiple platforms, build a separate runtime image for each target using the corresponding JDK/JMODs. In practice, CI runners, virtual machines, or build environments running on each target OS/architecture are typically used.

## 4. Native Libraries Make Images Platform-Dependent

Java bytecode inside `.class` files and modular JARs is generally usable across multiple operating systems. However, the following components are platform-dependent:

- The JVM and native launchers.
- JDK native libraries.
- JNI libraries provided by the application or third-party libraries.
- Native commands or libraries packaged inside JMODs.
- ABI, CPU architecture, and operating system requirements.

For example, a JNI library compiled as a `.dll` for Windows cannot be loaded directly as a `.so` on Linux. An x64 native library is also not automatically compatible with ARM64.

When creating a custom JMOD containing native libraries, you can declare the target platform at creation time:

~~~bash
jmod create --class-path build/classes --libs build/native --target-platform windows-amd64 build/my.native.module.jmod
~~~

`--target-platform` records platform metadata for the JMOD. It does not convert native libraries; the files inside `build/native` must still be compiled for the exact operating system and architecture declared.

Application JMODs containing only Java bytecode and declaring no native platform may not require a separate target-platform. When a module contains native binaries, declare it accurately and build an appropriate variant for each platform.

## 5. Constraints by Input JDK Version

A runtime image is constructed from the modules of a specific feature release. The foundational `java.base` module is the key anchor determining that release.

You can check both versions:

~~~bash
jlink --version
jmod describe "$JAVA_HOME/jmods/java.base.jmod"
~~~

For example, if the linker belongs to JDK 25 while `java.base.jmod` belongs to JDK 24, `jlink` refuses:

~~~text
Error: jlink version 25.0 does not match target java.base version 24.0
~~~

Similarly, a JDK 24 linker cannot produce a Java 17 runtime simply by pointing the module path to Java 17 JMODs:

~~~text
Error: jlink version 24.0 does not match target java.base version 17.0
~~~

A newer JDK can also contain module descriptors that an older linker cannot read. For example, a JDK 24 linker reading JDK 25 JMODs may encounter:

~~~text
Unsupported major.minor version 69.0
~~~

Therefore, to build a Java 17 runtime, use `jlink` and JMODs from JDK 17. To build a Java 25 runtime, use `jlink` and JMODs from JDK 25.

### 5.1. Patch Releases and Feature Releases

Distinguish feature releases such as 17, 21, 24, and 25 from patch releases such as 24.0.1 and 24.0.2.

Testing shows a 24.0.2 linker can use `java.base.jmod` 24.0.1; the generated image carries runtime version 24.0.1. Thus, `jlink`'s compatibility check focuses on the feature release, while the image's patch version follows the input module set.

Even though patch levels within the same feature release can link, the most reproducible build approach is to use `jlink` and all JMODs from the same JDK installation. This avoids mixing security patches, native libraries, and module metadata across distributions.

## 6. Distinguishing `javac --release` from the JDK Used for jlink

`javac --release N` controls the Java API level and bytecode format that source code is permitted to use. It does not change the JDK module set that `jlink` uses to build the image.

Example:

~~~bash
javac --release 17 --module-source-path src -d build/mods -m com.example.app
~~~

This command compiles the application against Java 17 APIs. If linked afterward with JDK 25:

~~~bash
jlink --module-path "$JDK25_HOME/jmods:build/mods" --add-modules com.example.app --output build/runtime
~~~

the result is still a Java 25 runtime, because the input `java.base` belongs to JDK 25.

| Configuration | Result |
|---|---|
| `javac --release 17` + JDK 25 `jlink` and JMOD 25 | Application targets Java 17 APIs; runtime image is Java 25 |
| `javac --release 17` + JDK 17 `jlink` and JMOD 17 | Application targets Java 17 APIs; runtime image is Java 17 |
| `javac --release 25` + JDK 17 runtime | Incompatible; application may use bytecode/APIs unsupported by Java 17 |

If the deployment target is Java 17, you cannot simply pass `--release 17` to compilation and then use JDK 25 to build the image. You must select JDK 17 for the runtime linking step.

## 7. Which Module Types Can Be Passed to jlink?

`jlink` links named modules and resolves their dependencies. Common inputs:

- JDK JMODs, such as `java.base.jmod`.
- Application or library JMODs.
- Modular JARs containing `module-info.class`.
- Compiled modules structured properly on the module path.

A modular JAR can be used as a module path input. Conversely, a JAR treated only as an automatic module cannot be put directly into a runtime image by `jlink`:

~~~text
Error: automatic module cannot be used with jlink: plain
~~~

A JAR on the classpath also does not automatically become a named module just by being placed in a module path directory. To include a library in the runtime image, use a modular JAR version with a module descriptor or package it into an appropriate module.

If a dependency cannot yet be modularized, you can keep that JAR outside the runtime image and configure the classpath at runtime, though module readability relationships must be handled explicitly if the main application is a named module.

## 8. Selecting the Input JDK and Checking Before Building

Before running `jlink`, check the following information:

~~~bash
java --version
javac --version
jlink --version
jmod describe "$JAVA_HOME/jmods/java.base.jmod"
~~~

These commands confirm:

- The active Java runtime being used.
- The compiler version.
- The linker version.
- The version and target platform of the foundational module in the JMOD set.

Ensure `JAVA_HOME` points to the exact JDK used to create the image. On a machine with multiple JDKs, calling `java` from `PATH` while calling `jlink` from another directory can produce an inconsistent combination.

You can invoke the tools by absolute path to prevent mix-ups:

On Windows PowerShell:

~~~powershell
$env:JAVA_HOME = "C:\Program Files\Java\jdk-25"
& "$env:JAVA_HOME\bin\java.exe" --version
& "$env:JAVA_HOME\bin\jlink.exe" --version
& "$env:JAVA_HOME\bin\jmod.exe" describe "$env:JAVA_HOME\jmods\java.base.jmod"
~~~

On Linux or macOS:

~~~bash
export JAVA_HOME=/opt/jdk-25
"$JAVA_HOME/bin/java" --version
"$JAVA_HOME/bin/jlink" --version
"$JAVA_HOME/bin/jmod" describe "$JAVA_HOME/jmods/java.base.jmod"
~~~

If the `jmods` directory does not exist or `java.base.jmod` is missing, the installation may be a runtime image or a JDK stripped of required components. Use a full JDK with `jlink` and matching JMODs.

## 9. Complete Example: Creating a Java 25 Runtime for a Module

This example builds a simple application and packages it into a runtime image. The application is compiled targeting Java 17 APIs, while the output image uses JDK 25.

### 9.1. Source Structure

~~~text
src/
└── com.example.runtimeapp/
    ├── module-info.java
    └── com/example/runtimeapp/
        └── Main.java
~~~

File `src/com.example.runtimeapp/module-info.java`:

~~~java
module com.example.runtimeapp {
}
~~~

File `src/com.example.runtimeapp/com/example/runtimeapp/Main.java`:

~~~java
package com.example.runtimeapp;

public final class Main {
    public static void main(String[] args) {
        System.out.println("runtime-image-ok");
    }
}
~~~

The module does not declare `requires java.base` because that module is implicitly required for every named module.

### 9.2. Compiling and Creating the Modular JAR

Compile targeting Java 17 APIs:

~~~bash
javac --release 17 --module-source-path src -d build/mods -m com.example.runtimeapp
~~~

Package the module into a JAR with its descriptor:

~~~bash
jar --create --file build/runtimeapp.jar -C build/mods/com.example.runtimeapp .
~~~

You can inspect the module descriptor:

~~~bash
jar --describe-module --file build/runtimeapp.jar
~~~

The output should show module name `com.example.runtimeapp` and the main class if declared during packaging. In this example, the main class is specified via `jlink`'s launcher option.

### 9.3. Creating an Image on Windows x64

Point `JAVA_HOME` to JDK 25 for Windows x64:

~~~powershell
$env:JAVA_HOME = "C:\Program Files\Java\jdk-25"
$modulePath = "$env:JAVA_HOME\jmods;build\runtimeapp.jar"
& "$env:JAVA_HOME\bin\jlink.exe" --module-path $modulePath --add-modules com.example.runtimeapp --launcher app=com.example.runtimeapp/com.example.runtimeapp.Main --output build\runtime
~~~

Run the launcher:

~~~powershell
& "build\runtime\bin\app.bat"
~~~

Output:

~~~text
runtime-image-ok
~~~

Check the generated runtime version:

~~~powershell
& "build\runtime\bin\java.exe" --version
~~~

The image carries the Java version of the JDK 25 JMOD set used for linking.

### 9.4. Creating an Image on Linux x64

Use JDK 25 for Linux x64 and a colon-separated module path:

~~~bash
export JAVA_HOME=/opt/jdk-25

"$JAVA_HOME/bin/jlink" \
  --module-path "$JAVA_HOME/jmods:build/runtimeapp.jar" \
  --add-modules com.example.runtimeapp \
  --launcher app=com.example.runtimeapp/com.example.runtimeapp.Main \
  --output build/runtime
~~~

Run:

~~~bash
./build/runtime/bin/app
~~~

Output:

~~~text
runtime-image-ok
~~~

The Java source compilation and modular JAR steps can be reused if the application contains no platform-dependent native binaries. The `jlink` step must use the JDK/JMODs matching the target release platform.

## 10. Multi-Platform Build Matrix

If runtimes must be released for multiple operating systems or architectures, organize separate pipelines per target:

| Artifact | Build Environment | JDK/JMOD Set |
|---|---|---|
| Windows x64 | Windows x64 runner | Windows x64 JDK |
| Windows ARM64 | Windows ARM64 runner | Windows ARM64 JDK |
| Linux x64 | Linux x64 runner | Linux x64 JDK |
| Linux ARM64 | Linux ARM64 runner | Linux ARM64 JDK |
| macOS ARM64 | macOS ARM64 runner | macOS ARM64 JDK |

Actual runner names and platform names depend on the CI service and JDK vendor.

A pipeline typically follows these steps:

1. Select the JDK with the right feature release and target platform.
2. Compile the application targeting the minimum Java API level to support using `--release`.
3. Create modular JARs or JMODs for the application.
4. Inspect `java.base.jmod` to verify version and platform.
5. Run `jlink` with the target JDK's JMODs and the application modules.
6. Test the image on a runner with the same platform.
7. Package the artifact per OS/architecture.

Do not build an image on Windows and rename or archive it for Linux distribution. Re-run the linking step using the corresponding Linux JDK/JMODs.

## 11. Common Errors and Troubleshooting

| Error | Cause | Resolution |
|---|---|---|
| `Module java.base has constraints on target platform ...` | JMODs are for different OSes or architectures | Use all JMODs matching the target platform |
| `jlink version ... does not match target java.base version ...` | Feature releases of linker and JMODs do not match | Select `jlink` from the same feature release as `java.base.jmod` |
| `Unsupported major.minor version` when reading JMOD | Linker is too old for the input module descriptor | Use a JDK linker from the same or compatible newer release |
| `automatic module cannot be used with jlink` | Input is only an automatic module | Convert the library to an explicit named module or modular JAR |
| `Module ... not found` | Missing module or wrong module path | Check JMODs, modular JARs, and module names |
| `java.base.jmod` not found | Using a runtime image or a JDK missing its JMOD directory | Install a full JDK for the right platform |
| `UnsatisfiedLinkError` when running image | Missing native library or native library has wrong OS/architecture | Package the right DLL/SO/dylib and ABI for the target |
| App runs on dev JDK but fails in image | Image is missing modules or runtime is older than APIs used by app | Check dependencies, `--add-modules`, and `javac --release` |
| Launcher runs on Windows but no matching file on Linux | Launcher names and formats differ by OS | Use a launcher built on the target platform; check `bin/app.bat` or `bin/app` |

When encountering platform errors, check `jmod describe` first. When encountering version errors, check `jlink --version` and the `java.base@...` line. Do not rename JMODs or strip platform metadata to work around errors, as that does not fix the native binaries inside.

## 12. Principles for Safe and Reproducible Builds

- Explicitly specify target OS, CPU architecture, and runtime feature release in the build configuration.
- Choose a full JDK containing `jlink`, `jmod`, and the `jmods` directory.
- Use `jlink` and JMODs from the exact same JDK installation whenever possible.
- Verify `java.base.jmod` before linking.
- Do not mix JMODs from different feature releases.
- Do not mix JMODs with different target platforms.
- Package dependencies as explicit named modules if they need to go into the runtime image.
- Use `javac --release N` to maintain API/bytecode compatibility with the minimum supported Java level.
- Verify JNI and native libraries separately per OS/architecture.
- Build a separate artifact for each target platform.
- Test the runtime image in an environment matching the artifact.
- Record the JDK version, vendor, patch level, and input module list to reproduce builds.

## 13. Pre-Release Checklist

- [ ] Target OS and CPU architecture are identified.
- [ ] Input JDK matches the platform and contains the `jmods` directory.
- [ ] `jlink --version` is compatible with the feature release of `java.base.jmod`.
- [ ] `jmod describe java.base.jmod` reports the expected platform.
- [ ] All native JMODs share the same target platform.
- [ ] Dependencies to be linked are explicit named modules.
- [ ] The application is compiled against Java APIs supported by the runtime.
- [ ] Third-party native libraries match the target format and architecture.
- [ ] The runtime image has been tested on the target platform.
- [ ] Artifacts and input JDK details are recorded for reproducibility.

## 14. References

- [The jlink Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html) — module path options, root modules, launchers, and creating runtime images.
- [The jmod Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jmod.html) — creating, describing, and declaring target platforms for JMODs.
- [Java Platform Module System — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/module/package-summary.html) — module concepts and module descriptors.
- [javac — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release` option and compiling modules.
