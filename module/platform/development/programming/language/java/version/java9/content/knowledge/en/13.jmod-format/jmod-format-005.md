# Limitations of Using JMOD Directly at Runtime

## 1. Objectives

JMOD is the JDK's module archive format. It is used in packaging and runtime linking workflows, especially when creating custom runtime images with `jlink`. A JMOD can contain classes, a module descriptor, and auxiliary components such as native libraries, headers, commands, configuration, man pages, or legal notices.

Key takeaway when deploying applications: **JMOD is not a module format that the Java launcher loads directly at runtime**. Passing a `.jmod` file to the `--module-path` option of the `java` command will be rejected. JMOD serves as an input for linking tools like `jlink`; the resulting runtime image is what users actually run.

For applications that need to run directly on an installed JDK/JRE, distribute modular JARs or exploded modules on the runtime module path. If you want to package a dedicated runtime, use `jlink` to create a runtime image from modules, which can take input modules from JMODs.

## 2. What is JMOD?

JMOD is a module packaging format introduced alongside the Java Platform Module System. The `jmod` tool in the JDK can create, list, describe, and extract archives:

~~~bash
jmod create ...
jmod list ...
jmod describe ...
jmod extract ...
~~~

A JMOD can contain multiple content groups:

| Component | Example Contents |
|---|---|
| classes | class files, resources, and `module-info.class` |
| libs | native libraries |
| cmds | native commands |
| config | configuration files |
| header-files | headers used for native integration |
| man-pages | command documentation |
| legal-notices | license information |

JMOD is designed to support building the JDK and linking runtimes. For example, JDKs typically have a `$JAVA_HOME/jmods` directory containing the JMODs for platform modules. `jlink` uses these archives to select and combine the necessary modules.

JMOD is not a JAR with a different file extension. Although both are archives containing classes, their formats and intended uses are different.

## 3. Why Can't JMOD Be Used Directly with the Java Launcher?

The Java launcher supports a module path containing modular JARs, exploded modules, and modules suitable for runtime formats. JMOD does not belong to the group of formats loaded directly at application startup.

For example, the following command is invalid:

~~~bash
java --module-path dist/hello.jmod --module com.acme.hello
~~~

On OpenJDK 24.0.2, the actual error looks like:

~~~text
Error occurred during initialization of boot layer
java.lang.module.FindException: JMOD format not supported at execution time: dist\hello.jmod
~~~

The message clearly states the limitation: the JMOD format is not supported at execution time. This is a limitation of the Java launcher, not an indication that the archive is corrupted or the module descriptor is invalid.

Do not use JMOD directly in the following ways:

- Do not place a `.jmod` file on the runtime `--module-path` and call `java -m`.
- Do not use a `.jmod` file as a classpath like an ordinary JAR.
- Do not use `java -jar` to run a JMOD.
- Do not rename the `.jmod` extension to `.jar`; renaming does not convert the archive format.

If you want to inspect a JMOD, use `jmod list`, `jmod describe`, or `jmod extract`. If you want to run a module, use a modular JAR/exploded module or create a runtime image with `jlink`.

## 4. Distinguishing the Module Path of java and jlink

Both `java` and `jlink` have a `--module-path` option, but the set of supported input formats differs.

| Tool | JMOD on Module Path | Purpose |
|---|---|---|
| java | Not supported | Loads modules to execute an application |
| jlink | Supported | Links modules into a custom runtime image |
| jmod | Accepts JMOD as input archive for list/describe/extract/hash | Manages JMOD contents |

Therefore, do not assume that a file accepted by `jlink --module-path` will also be accepted by `java --module-path`.

The `$JAVA_HOME/jmods` directory is a classic example. It holds JMODs that `jlink` can use to build a runtime image. The Java launcher runs applications on the already-installed runtime; it does not read this JMOD directory directly to construct the boot layer.

## 5. Creating a Modular JAR to Run Directly

If an application needs to run as a named module on an existing JDK, a modular JAR is the standard choice.

Example structure:

~~~text
hello-app/
├── src/
│   └── com.acme.hello/
│       ├── module-info.java
│       └── com/acme/hello/Main.java
├── mods/
└── dist/
~~~

File `src/com.acme.hello/module-info.java`:

~~~java
module com.acme.hello {
    exports com.acme.hello;
}
~~~

File `src/com.acme.hello/com/acme/hello/Main.java`:

~~~java
package com.acme.hello;

public final class Main {
    public static void main(String[] args) {
        System.out.println("module=" + Main.class.getModule().getName());
        System.out.println("hello=JMOD linked runtime");
    }
}
~~~

Compile with JDK 17 or later:

~~~bash
mkdir -p mods dist

javac --release 17 \
  --module-source-path src \
  -d mods \
  -m com.acme.hello
~~~

Package the module into a JAR:

~~~bash
jar --create \
  --file dist/hello.jar \
  --main-class com.acme.hello.Main \
  -C mods/com.acme.hello .
~~~

Run the JAR on the module path:

~~~bash
java --module-path dist/hello.jar --module com.acme.hello
~~~

Output:

~~~text
module=com.acme.hello
hello=JMOD linked runtime
~~~

When you need to preserve JPMS semantics, run the modular JAR via `--module-path` and `--module`. Do not confuse this with `java -jar`: `-jar` launches the JAR on the classpath/unnamed module, so `module-info.class` does not establish a named module boundary for that execution.

## 6. Creating a JMOD from a Compiled Module

When you need to feed a module into the `jlink` workflow, create a JMOD with the `jmod` tool:

~~~bash
jmod create \
  --class-path mods/com.acme.hello \
  --main-class com.acme.hello.Main \
  dist/hello.jmod
~~~

Meaning:

- `create` requests creation of a JMOD archive.
- `--class-path` specifies the directory containing the classes and `module-info.class` of the compiled module.
- `--main-class` records the module's main class so the linking tool can generate an appropriate launcher.
- `dist/hello.jmod` is the output JMOD file.

A JMOD is an artifact for the packaging/linking step. The command above does not produce a file that the Java launcher can run directly.

If the module requires native libraries, commands, configuration, or headers, you can supply the corresponding directories via `jmod create` options such as `--libs`, `--cmds`, `--config`, and `--header-files`. Only add components the module actually needs; verify the target platform if the archive contains native components.

## 7. Inspecting a JMOD

List entries:

~~~bash
jmod list dist/hello.jmod
~~~

Output for the example:

~~~text
classes/module-info.class
classes/com/acme/hello/Main.class
~~~

View the descriptor:

~~~bash
jmod describe dist/hello.jmod
~~~

Output:

~~~text
com.acme.hello
exports com.acme.hello
requires java.base mandated
main-class com.acme.hello.Main
~~~

These commands help verify that the module name, exported packages, dependencies, and main class were written into the JMOD.

You can extract the archive to inspect its contents:

~~~bash
mkdir extracted
jmod extract --dir extracted dist/hello.jmod
~~~

After extraction, the contents are organized according to the JMOD sections. Extraction is only for inspecting or processing the artifact; it does not turn the archive into a complete runtime module unless the contents are placed into an appropriate module layout.

## 8. Creating a Custom Runtime Image with jlink

This is the intended use of JMOD. `jlink` reads modules from JDK `jmods` and the application's JMOD, resolves dependencies, and creates a runtime image containing only the necessary modules.

Example on Linux/macOS:

~~~bash
jlink \
  --module-path "$JAVA_HOME/jmods:dist/hello.jmod" \
  --add-modules com.acme.hello \
  --output runtime \
  --launcher hello=com.acme.hello
~~~

On Windows PowerShell, the module path separator is a semicolon:

~~~powershell
jlink --module-path "$env:JAVA_HOME\jmods;dist\hello.jmod" --add-modules com.acme.hello --output runtime --launcher hello=com.acme.hello
~~~

`--add-modules` selects the root modules to link. `jlink` automatically resolves the required dependency modules. `--output` specifies the runtime image directory. `--launcher` creates a launch command named `hello` pointing to the module.

After linking, you can run using the dedicated runtime:

~~~bash
runtime/bin/java --module com.acme.hello
runtime/bin/hello
~~~

On Windows:

~~~powershell
.\runtime\bin\java.exe --module com.acme.hello
.\runtime\bin\hello.exe
~~~

Output:

~~~text
module=com.acme.hello
hello=JMOD linked runtime
~~~

The runtime image contains the JVM and the linked modules. Users run the program from this runtime image; they no longer need to put `.jmod` files on the runtime module path.

## 9. What jlink Does and Does Not Do

`jlink` builds a runtime image from resolved modules. It does not merely rename a JMOD to a JAR, nor does it create a fat JAR.

`jlink` can:

- Select required JDK and application modules.
- Resolve dependencies of the module graph.
- Combine modules into a runtime image.
- Strip unnecessary components such as debug information, header files, or man pages via options.
- Generate launchers for modules and main classes.

`jlink` does not automatically:

- Convert arbitrary traditional classpath libraries into named modules.
- Discover all dependencies loaded via reflection or class names in configuration files.
- Package data outside the module graph needed by the application, unless organized and supplied appropriately.
- Guarantee that the runtime image runs on every operating system or architecture.
- Replace testing the artifact and runtime image in the deployment environment.

If an application has dependencies outside the JDK, ensure they have module descriptors or are converted/packaged appropriately for `jlink` to resolve. If non-modular libraries remain, consider keeping the application on the classpath or modularizing dependencies before choosing a `jlink` workflow.

## 10. Native Libraries and Target Platform

A key distinction of JMOD is that it can contain native libraries, native commands, and header files. This is why JMOD is useful when building runtime images and distributing platform-bound modules.

If a JMOD contains native components, the artifact is typically tied to the target OS and architecture. Do not use a JMOD with Windows native libraries assuming it will work in a Linux runtime image. The `--target-platform` option of `jmod create` allows recording the target platform when needed.

Check that:

- The JDK/JMODs used to build match the target platform.
- Native libraries have the right architecture and ABI.
- `jlink` can resolve modules and native dependencies.
- The runtime image runs on the target environment.

For modules containing only pure Java classes and resources, platform issues may be less complex, though you should still use a compatible toolchain and test on the target runtime.

## 11. Choosing the Right Artifact for Deployment

| Need | Artifact / Approach |
|---|---|
| Run application on an installed JDK | Modular JAR or exploded module on `java --module-path` |
| Run traditional classpath application | JAR and classpath per application configuration |
| Create a dedicated runtime, trimming unneeded modules | JMOD/input modules + `jlink` |
| Package native libraries, headers, commands for a linking workflow | JMOD |
| Inspect module descriptor in a JMOD | `jmod describe` |
| View or extract JMOD contents | `jmod list` or `jmod extract` |

Do not ship a JMOD file as if it were a standalone executable for end users. If you want to distribute a dedicated runtime, ship the runtime image directory produced by `jlink` along with the application and required resources.

## 12. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| `JMOD format not supported at execution time` | Passing JMOD to `java --module-path` | Use modular JAR/exploded module or pass JMOD to `jlink` |
| `Module not found` when running | Module path missing modular JAR or module directory | Check module name and runtime module path |
| `jlink` cannot find dependency | Missing module on `jlink` module path | Add JMOD/modular JAR/exploded module containing the dependency |
| JMOD missing `module-info.class` | Packaged input is not a properly compiled module | Check `javac` output and `jmod list` |
| Launcher in runtime image fails to run | Missing main class or incorrect launcher declaration | Check `jmod describe` and `--launcher` option |
| Runtime image native library error | Native artifact has wrong OS/architecture or missing dependency | Rebuild for target platform and test on target machine |
| JAR runs but JMOD does not run directly | The two artifacts have different roles and formats | Use JAR for runtime module path, JMOD for link time |

## 13. Pre-Release Checklist

- [ ] Determine whether the goal is running on an existing JDK or distributing a custom runtime.
- [ ] Use modular JAR/exploded module when the Java launcher must load the module directly.
- [ ] Use JMOD only as input for `jmod`/`jlink` and corresponding build tools.
- [ ] Inspect module descriptor and main class with `jmod describe`.
- [ ] Inspect the archive with `jmod list` or `jmod extract`.
- [ ] Resolve all dependencies before running `jlink`.
- [ ] If native components exist, verify target platform and ABI.
- [ ] Test running the generated runtime image in the actual deployment environment.
- [ ] Do not place `.jmod` on the runtime `--module-path` or classpath.
- [ ] Maintain the supported JDK/toolchain for the build and linking workflow.

## References

- [jmod Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jmod.html)
- [jlink Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html)
- [java Launcher — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html)
- [jar Command — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html)
- [Java Platform Module System — JEP 261](https://openjdk.org/jeps/261)