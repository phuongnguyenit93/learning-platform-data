# Packaging Modular JARs and Specifying the Main Class

## 1. Objective

A modular JAR is a JAR file containing a `module-info.class` module descriptor. The descriptor defines the module name, module dependencies, and exported packages. When packaging an application as a modular JAR, in addition to creating the JAR file, you must specify the launch class so the Java launcher knows which `main` method to invoke.

A modern workflow typically includes:

1. Organizing sources by package and declaring the module in `module-info.java`.
2. Compiling the module to produce `module-info.class` along with the application classes.
3. Packaging the classes into a JAR and attaching the main class.
4. Verifying that the module descriptor and main class have been recorded properly.
5. Running an executable JAR on the classpath with `java -jar` or running a named module under JPMS with `--module-path` and `--module`.

Java 9 was the first version to introduce JPMS, but new applications should not be deployed on JDK 9, which has reached end of support. The steps below use JDK syntax and tools that remain supported in modern JDKs; the examples are compiled targeting Java 17 for clear compatibility.

## 2. How Does a Modular JAR Differ from a Regular JAR?

| JAR Type | Characteristics | Typical Launch Command |
|---|---|---|
| Regular JAR | No explicit module descriptor; classes typically run on the classpath | java -cp app.jar com.acme.Main |
| Regular executable JAR | JAR with a manifest `Main-Class` | java -jar app.jar |
| Modular JAR | Has `module-info.class`, defining module and package boundaries | java --module-path app.jar --module com.acme.app |
| Modular JAR with main class | Has a module descriptor and `ModuleMainClass` | java --module-path app.jar --module com.acme.app |

A JAR containing `module-info.class` is still a JAR. The difference is that when placed on the module path, the JVM recognizes it as a named module and enforces JPMS module readability, dependency, and package accessibility rules.

If a modular JAR is placed on the classpath, its module descriptor is not used to establish module boundaries. Classes are loaded like regular classpath entries. Therefore, if the goal is to run under JPMS, use the module path.

## 3. Source Structure of a Module

Consider the `com.acme.hello` application with a public API package and a package containing an internal launch class:

~~~text
hello-app/
├── src/
│   ├── module-info.java
│   └── com/
│       └── acme/
│           └── hello/
│               ├── api/
│               │   └── Greeting.java
│               └── internal/
│                   └── Main.java
├── out/
└── build/
~~~

File `src/module-info.java`:

~~~java
module com.acme.hello {
    exports com.acme.hello.api;
}
~~~

The module name is `com.acme.hello`. Only the `com.acme.hello.api` package is exported for other modules to use. The `com.acme.hello.internal` package remains inside the module and does not become part of the public API.

File `src/com/acme/hello/api/Greeting.java`:

~~~java
package com.acme.hello.api;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello from modular JAR";
    }
}
~~~

File `src/com/acme/hello/internal/Main.java`:

~~~java
package com.acme.hello.internal;

import com.acme.hello.api.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("module=" + Main.class.getModule().getName());
        System.out.println("greeting=" + Greeting.message());
    }
}
~~~

The `Main` class resides in a non-exported package. The module launcher can still invoke a main class declared for the module; the package containing the main class does not need to be exported just to launch the application. Exporting should be reserved for APIs that other modules need to access.

## 4. Understanding Directives in module-info.java

The module descriptor is where a module's boundaries and dependencies are described.

| Directive | Purpose |
|---|---|
| requires module.name; | Declares a module required at compile time and runtime |
| requires transitive module.name; | Dependency module is transitively readable by modules reading the current module |
| requires static module.name; | Dependency required at compile time but optional at runtime |
| exports package.name; | Exposes a package to modules that read the current module |
| exports package.name to other.module; | Exposes a package only to the named modules |
| opens package.name; | Allows deep reflection into a package |
| opens package.name to framework.module; | Opens a package only to a specific framework module |
| uses service.Type; | Declares that the module consumes a service |
| provides service.Type with impl.Type; | Registers a service implementation |

There is no need to add `requires java.base;`; this module is implicitly required for every regular module.

`exports` and `opens` address two different needs. `exports` allows other modules to access the public types of a package under Java language rules. `opens` allows deeper reflection access, including non-public members within the opened scope. Do not use `opens` in place of `exports`, and only open packages when a framework actually needs reflection.

If a module uses an external library, declare `requires` for the corresponding module and provide that dependency on the module path at both compile time and runtime. The module name must match the name declared in the library's module descriptor.

## 5. Compiling the Module

From the `hello-app` root directory, create the output and build directories:

~~~bash
mkdir -p out build

javac --release 17 -d out \
  src/module-info.java \
  src/com/acme/hello/api/Greeting.java \
  src/com/acme/hello/internal/Main.java
~~~

`--release 17` restricts syntax, platform APIs, and bytecode format to Java 17. You can compile with a newer JDK while still producing artifacts compatible with the chosen release.

After compilation, the `out` directory contains the compiled module structure:

~~~text
out/
├── module-info.class
└── com/
    └── acme/
        └── hello/
            ├── api/
            │   └── Greeting.class
            └── internal/
                └── Main.class
~~~

`module-info.class` must reside at the root directory of the module contents when creating a modular JAR. Do not place the descriptor inside a package directory.

When using multiple modules, organize output per module and use `--module-source-path`, `--module-path`, or a build tool to manage dependencies. Do not bundle classes from multiple named modules into a single regular JAR; each named module needs its own module descriptor and artifact matching its module structure.

## 6. Packaging a Modular JAR and Declaring the Main Class

Use the `jar` tool included with the JDK:

~~~bash
jar --create \
  --file build/hello.jar \
  --main-class com.acme.hello.internal.Main \
  -C out .
~~~

Key components:

- `--create` creates a new JAR.
- `--file build/hello.jar` specifies the output file path and name.
- `--main-class` specifies the class with the `public static void main(String[] args)` method used as the default entry point.
- `-C out .` changes the working directory to `out` and adds all contents of that directory to the JAR.

For a modular JAR, `--main-class` records the module's main class information in the module descriptor (`ModuleMainClass`). The tool also generates appropriate manifest entries so the JAR can be launched in executable JAR mode. As a result, the launcher can determine the default main class when running the module.

Do not confuse `--main-class` with the module name. The module name comes from `module-info.java`; the main class is the fully qualified name of the Java class, including package and class name. In the example above:

- Module: com.acme.hello
- Main class: com.acme.hello.internal.Main
- JAR: build/hello.jar

The main class does not need to match the module name or the JAR filename.

## 7. Inspecting JAR Contents Before Running

Use `jar --describe-module` to view the module descriptor and main class:

~~~bash
jar --describe-module --file build/hello.jar
~~~

The output should display key details similar to:

~~~text
com.acme.hello
exports com.acme.hello.api
requires java.base mandated
main-class com.acme.hello.internal.Main
~~~

The `main-class` line confirms that the main class has been recorded for the module. The `exports` line confirms that the API package is exposed. The `requires java.base mandated` line is the platform dependency implicitly added by the system.

You can list the entries inside the JAR:

~~~bash
jar --list --file build/hello.jar
~~~

You should see `module-info.class` and the classes under their proper packages. If `module-info.class` is missing, the JAR is not an explicit modular JAR. If the main class is missing or placed under the wrong package, the launcher will fail to start the application.

## 8. Choosing the Right Launch Mode

### 8.1. Running the JAR with -jar on the classpath (unnamed module)

~~~bash
java -jar build/hello.jar
~~~

The launcher reads `Main-Class` in the manifest and runs the class on the class path. **Even when the JAR contains `module-info.class`, `-jar` mode launches the application in the unnamed module; the module descriptor does not participate in building the module graph.** Consequently, `Main.class.getModule().getName()` returns `null`. This mode is suitable when you need to run an executable JAR on the classpath without JPMS resolution.

Output:

~~~text
module=null
greeting=Hello from modular JAR
~~~

### 8.2. Running the module with --module-path and --module

~~~bash
java --module-path build/hello.jar --module com.acme.hello
~~~

`--module-path` specifies where modules are located. `--module` (short form `-m`) selects the module to run. Because the JAR stores the default main class, there is no need to write the class name after the module name.

This mode is suitable when an application consists of multiple modular JARs and requires module path control:

~~~bash
java --module-path "build/hello.jar:lib" --module com.acme.hello
~~~

The path separator in the example above is `:` on Linux/macOS. On Windows, use `;`:

~~~powershell
java --module-path "build\hello.jar;lib" --module com.acme.hello
~~~

Dependency modules must be present on the module path and must satisfy all `requires` declarations. If a module is missing or a module conflict occurs, the launcher reports an error when resolving the module graph.

### 8.3. Specifying the main class explicitly

You can specify the class to run directly on the command line:

~~~bash
java --module-path build/hello.jar \
  --module com.acme.hello/com.acme.hello.internal.Main
~~~

This is useful when a module has multiple entry points or when you need to run a main class other than the default main class recorded in the JAR. The name after `/` is the fully qualified class name.

When passing arguments to the program, place them after `module/class`:

~~~bash
java --module-path build/hello.jar \
  --module com.acme.hello/com.acme.hello.internal.Main --mode report
~~~

Arguments after `module/class` are passed to `main(String[] args)`.

### 8.4. Comparing -jar and -m

| Criterion | `java -jar` | `java --module-path ... --module ...` |
|---|---|---|
| Loading mechanism | Class path; JAR is loaded into the unnamed module | Module path; JAR is resolved as a named module |
| Module descriptor | Does not participate in the module graph in `-jar` mode | `module-info.class` is used to resolve `requires` and `exports` |
| Main class | `Main-Class` in the manifest | `ModuleMainClass` of the module or the class specified after `/` |
| Dependencies | Via classpath / manifest `Class-Path`; does not use `requires` relationships | Modules must be on the module path and satisfy the module graph |
| When to use | Executable JAR when JPMS resolution is not needed | Running an application under JPMS |

If you only need to run an executable JAR on the classpath, use `java -jar`. If you want to run the application as a named module so that the module descriptor, `requires`, `exports`, and module graph take effect, use `java --module-path ... --module ...` or `-m`.

## 9. Manifest and Module Main Class

A JAR has a manifest at `META-INF/MANIFEST.MF`. For a regular executable JAR, the `Main-Class` attribute indicates the launch class:

~~~text
Manifest-Version: 1.0
Main-Class: com.acme.app.Main
~~~

A modular JAR also has a module descriptor. When using `jar --main-class`, the tool records the main class for the module. This is the information displayed by `jar --describe-module` under the `main-class` line.

Do not inspect only the manifest and conclude a JAR is modular. Check for the presence of `module-info.class` and run `jar --describe-module`. A regular JAR can have `Main-Class` without having a module descriptor.

If building with Maven or Gradle, configure the packaging plugin to generate the manifest main class and ensure the module descriptor is preserved in the JAR. After building, always inspect the output artifact with `jar --describe-module`, `jar --list`, and test-run it using the intended deployment mode. Do not assume every plugin automatically sets `ModuleMainClass` simply because the manifest has `Main-Class`.

## 10. Dependencies and Packaging Multi-Module Applications

A single modular JAR does not self-contain all dependencies of an application. The example JAR above contains only the `com.acme.hello` module. If the module declares `requires com.acme.logging`, that dependency module must be distributed and present on the module path at runtime.

A simple deployment layout:

~~~text
distribution/
├── app/
│   └── hello.jar
└── lib/
    ├── logging.jar
    └── config.jar
~~~

Run the application:

~~~bash
java --module-path "app/hello.jar:lib" --module com.acme.hello
~~~

On Windows, replace `:` with `;`. If a dependency is not an explicit named module, check how it is recognized on the module path and understand the limitations of automatic modules. For new applications, prefer dependencies with explicit module descriptors or vendor JPMS support.

Avoid split packages: the same package should not be divided across multiple named modules. The module graph needs unique module names and resolvable dependencies. Inspect the dependency tree when upgrading libraries or migrating an application from the classpath to the module path.

## 11. Creating a Runtime Image with jlink When Appropriate

When the application and all required dependencies are named modules, `jlink` can create a runtime image containing only the necessary modules:

~~~bash
jlink \
  --module-path "$JAVA_HOME/jmods:build/hello.jar" \
  --add-modules com.acme.hello \
  --strip-debug \
  --no-header-files \
  --no-man-pages \
  --output build/runtime
~~~

Run the application using the runtime image:

~~~bash
build/runtime/bin/java --module com.acme.hello
~~~

On Windows, the executable is located at `build\runtime\bin\java.exe`.

`jlink` builds a runtime image from JDK modules and resolved application modules. It is not a tool for creating fat JARs and does not automatically bundle non-modular libraries into a single artifact. If an application has external non-JDK dependencies that are not yet named modules, address the packaging architecture before using `jlink`.

You do not need to use `jlink` for every application. If the deployment environment already has an appropriate JDK and shared runtime installation is well managed, distributing modular JARs along with dependencies on the module path is often simpler.

## 12. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| no main manifest attribute | Regular JAR lacks manifest `Main-Class` | Package as an executable JAR and set the main class |
| Module ... not found | Module path is missing the JAR or directory containing the module | Check `--module-path`, module name, and dependencies |
| Module ... does not have a main class | Module lacks `ModuleMainClass` and the command line omits the class | Use `jar --main-class` or `-m module/class` |
| Could not find or load main class | Wrong fully qualified class name or class is missing from the JAR | Check package, class name, and `jar --list` |
| Invalid or corrupt jarfile | JAR is corrupted or packaged incorrectly | Recreate the JAR and verify entries |
| Package ... is not visible | Package is not exported to the calling module | Declare appropriate `exports` in the module descriptor |
| module not found at compile time | Dependency module missing on the module path | Add the dependency and verify the module name |
| FindException or module resolution error | Duplicate module names, missing dependency, or split package | Inspect the entire module path and module graph |

Do not fix errors by opening every package or moving all dependencies back to the classpath without understanding the root cause. Identify whether the issue lies in the module descriptor, the artifact, the module path, or the main class.

## 13. Pre-Release Checklist

- [ ] `module-info.java` declares the correct module name and dependencies.
- [ ] Only public API packages that need exposure are exported.
- [ ] Internal packages are not exported unnecessarily.
- [ ] `module-info.class` resides at the root of the modular JAR.
- [ ] The main class has `public static void main(String[] args)` and is included in the artifact.
- [ ] The JAR is created using `jar --main-class` or an equivalent build tool configuration.
- [ ] `jar --describe-module` shows the expected module, exports, requires, and main class.
- [ ] `jar --list` confirms classes reside under their proper packages.
- [ ] Test classpath mode with `java -jar` and JPMS mode with `--module-path`/`-m` separately if the product supports both.
- [ ] All dependencies are present and resolvable on the module path.
- [ ] CI verifies the packaged artifact, not just classes in the build directory.
- [ ] If using `jlink`, the runtime image is tested in the actual deployment environment.

## References

- [The Java Platform Module System — JEP 261](https://openjdk.org/jeps/261)
- [The jar Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jar.html)
- [The java Launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [The javac Compiler](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)
- [The jlink Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html)
- [Module System — Java Platform Documentation](https://docs.oracle.com/en/java/javase/25/docs/)