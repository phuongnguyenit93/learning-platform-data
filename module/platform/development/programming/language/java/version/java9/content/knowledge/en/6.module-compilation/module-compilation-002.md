# Compiling One Module or Multiple Related Modules

## 1. Overview

The Java Platform Module System (JPMS) allows `javac` to compile a single named module, multiple interdependent modules in a single pass, or a module against previously compiled modules.

When compiling modularly, three locations must be distinguished:

- **Module source path (`--module-source-path`)**: where the source code of named modules resides. Each module has its own directory containing `module-info.java` and its packages.
- **Module path (`--module-path`)**: where `javac` looks for already compiled modules, such as exploded modules or modular JARs.
- **Destination (`-d`)**: the directory receiving the `.class` files. When compiling multiple modules, `javac` creates a separate output directory for each module.

A module can be compiled on its own if its required dependencies are already available. When modules depend on one another, they can be compiled together in a single command, or the dependencies can be compiled first and their output placed on the module path.

The examples below use current JPMS syntax and source code compatible with Java 17 and later.

## 2. Source Tree Structure for Named Modules

With the `--module-source-path` option, the common layout is one subdirectory per module:

~~~text
project/
└── src/
    ├── com.example.greeting/
    │   ├── module-info.java
    │   └── com/
    │       └── example/
    │           └── greeting/
    │               └── api/
    │                   └── Greeter.java
    └── com.example.app/
        ├── module-info.java
        └── com/
            └── example/
                └── app/
                    └── Main.java
~~~

Rules to remember:

- The module directory name corresponds to the module name declared in `module-info.java`.
- `module-info.java` resides at the root of the module directory, alongside the package directories.
- Do not place `module-info.java` inside a package, and do not declare a `package` statement in this file.
- Java files belonging to a package follow the package's directory hierarchy.
- Each named module has its own module descriptor.

For example, `src/com.example.greeting/module-info.java`:

~~~java
module com.example.greeting {
    exports com.example.greeting.api;
}
~~~

File `src/com.example.greeting/com/example/greeting/api/Greeter.java`:

~~~java
package com.example.greeting.api;

public final class Greeter {
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

The application module has its descriptor at `src/com.example.app/module-info.java`:

~~~java
module com.example.app {
    requires com.example.greeting;
}
~~~

File `src/com.example.app/com/example/app/Main.java`:

~~~java
package com.example.app;

import com.example.greeting.api.Greeter;

public final class Main {
    public static void main(String[] args) {
        System.out.println(new Greeter().greet("Java modules"));
    }
}
~~~

The application requires the library module using `requires`. The library exports its API package so that the application module can read the public types in that package.

## 3. Essential javac Options

| Option | Purpose |
|---|---|
| `--module-source-path` | Specifies where the source trees of named modules are located |
| `--module-path` or `-p` | Specifies where to find compiled modules or modular JARs |
| `--module` or `-m` | Selects one or more modules to compile |
| `-d` | Specifies the output directory for class files |
| `--release N` | Compiles against the API and rules of Java release N |
| `-g` | Generates debugging information in class files |
| `-verbose` | Displays detailed information about compilation operations |

Distinguishing the options:

- `--module-source-path` points to module source code.
- `--module-path` points to compiled modules or JARs that can serve as dependencies.
- `-m` accepts module names, not package names or class names.
- Multiple modules can be specified for `-m`, separated by commas.
- `-d` is the root output directory; `javac` automatically creates subdirectories named after each module.

General example:

~~~bash
javac --module-source-path src -d out -m module.one,module.two
~~~

`javac` searches for source modules in `src`, compiles the selected modules, and places the results under `out`.

## 4. Compiling a Single Module

When only the library module `com.example.greeting` needs to be compiled, use:

~~~bash
javac --module-source-path src -d out -m com.example.greeting
~~~

This command performs the following steps:

1. Reads the source tree in `src`.
2. Locates the source module named `com.example.greeting`.
3. Reads `module-info.java` to determine the module name and directives.
4. Compiles the Java files belonging to the module.
5. Writes `module-info.class` and the class files into the module directory inside `out`.

Result:

~~~text
out/
└── com.example.greeting/
    ├── module-info.class
    └── com/example/greeting/api/
        └── Greeter.class
~~~

This is the output of a library module. Because this module has no main class, it cannot be launched directly as an application. The module will be placed on the module path when compiling or running other modules that need it.

If a source module depends on another module, that dependency must also be findable during compilation, via either the module source path or the module path.

## 5. Compiling Multiple Related Modules in One Pass

When both the library module and the application module are present, you can specify both modules in the same command:

~~~bash
javac --module-source-path src -d out -m com.example.greeting,com.example.app
~~~

`javac` processes the specified modules and the dependency relationships between them. In the example:

- `com.example.greeting` provides the API.
- `com.example.app` declares `requires com.example.greeting`.
- Both modules have their source under `src`.
- The output of each module is written to its own directory under `out`.

Output structure:

~~~text
out/
├── com.example.greeting/
│   ├── module-info.class
│   └── com/example/greeting/api/Greeter.class
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
~~~

Run the application:

~~~bash
java --module-path out -m com.example.app/com.example.app.Main
~~~

Result:

~~~text
Hello, Java modules!
~~~

Explicitly listing modules in `-m` lets anyone reading the build script know exactly which modules are requested for compilation in that pass.

## 6. Compiling the Application Module and Letting javac Locate Source Dependencies

When the application module declares `requires` on another module and both source modules exist on the module source path, `javac` can locate and compile the source dependency according to the module graph.

For example, specifying only the application module:

~~~bash
javac --module-source-path src -d out -m com.example.app
~~~

If `com.example.app` declares:

~~~java
module com.example.app {
    requires com.example.greeting;
}
~~~

and `com.example.greeting` has valid source in `src`, `javac` locates that source module to satisfy the dependency. The output can contain both modules:

~~~text
out/
├── com.example.greeting/
└── com.example.app/
~~~

This approach is useful when you want to start a build from the application or root module. If you want explicit control over the list of modules requested for compilation, you can list multiple modules explicitly as shown in the previous section.

## 7. Staged Compilation with Pre-Built Dependencies

In large projects, libraries are typically built first, and then the application is compiled against the library output.

### 7.1. Stage 1: Compiling the library module

~~~bash
javac --module-source-path src -d lib-out -m com.example.greeting
~~~

Result:

~~~text
lib-out/
└── com.example.greeting/
    ├── module-info.class
    └── com/example/greeting/api/Greeter.class
~~~

### 7.2. Stage 2: Compiling the application module

Place the library output on the module path:

~~~bash
javac --module-path lib-out --module-source-path src -d app-out -m com.example.app
~~~

`javac` reads the descriptor and class files in `lib-out` to verify the application's `requires` directive, then writes the application output into `app-out`.

Result:

~~~text
app-out/
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
~~~

### 7.3. Running the application with two output directories

On Linux or macOS, the separator for module path entries is a colon:

~~~bash
java --module-path lib-out:app-out -m com.example.app/com.example.app.Main
~~~

On Windows PowerShell, the separator is a semicolon:

~~~powershell
java --module-path "lib-out;app-out" -m com.example.app/com.example.app.Main
~~~

Result on both operating systems:

~~~text
Hello, Java modules!
~~~

Staged builds are useful when libraries and applications belong to separate projects or build pipelines. When a dependency changes, affected modules must be rebuilt and the runtime module path must contain all required modules.

## 8. Choosing the Right Compilation Approach

| Scenario | Approach |
|---|---|
| A standalone module | Use `--module-source-path`, `-d`, and `-m module.name` |
| Multiple modules with source in the same project | Use a single `javac` command and list modules with `-m module.one,module.two` |
| Application requiring another source module | Place the source modules in the module source path and select the application module as root |
| Application depending on a pre-built module | Put the dependency output on `--module-path` when compiling the application |
| Dependency packaged as a modular JAR | Put the JAR on `--module-path` |
| Building per project or pipeline | Compile dependencies first, then compile the consuming module |
| Targeting a specific Java API version | Add `--release 17` or the release matching the deployment environment |

There is no need to place source modules and compiled modules in the same location if the build process cleanly separates the two stages. Use the module source path for source code and the module path for compiled dependencies to avoid confusion.

## 9. Using a Modular JAR as a Dependency

After compiling a library module into an exploded module, it can be packaged into a modular JAR.

~~~bash
jar --create --file greeting.jar -C lib-out/com.example.greeting .
~~~

The `com.example.greeting` directory contains `module-info.class` at its root, so the resulting JAR preserves the module descriptor and can be placed on the module path.

Inspect the JAR's descriptor:

~~~bash
jar --describe-module --file greeting.jar
~~~

Compile the application using the JAR as a dependency:

~~~bash
javac --module-path greeting.jar --module-source-path src -d app-out -m com.example.app
~~~

Run the application on Windows PowerShell:

~~~powershell
java --module-path "greeting.jar;app-out" -m com.example.app/com.example.app.Main
~~~

On Linux or macOS, use `greeting.jar:app-out` as the module path value.

If a JAR lacks `module-info.class` and is placed on the module path, the JDK may treat it as an automatic module according to module naming rules. For libraries designed for JPMS, a modular JAR with an explicit descriptor provides a more stable module name and API boundary.

## 10. Distinguishing Classpath and Module Path During Compilation

Classpath and module path serve two different resolution models:

- **Classpath (`--class-path` or `-cp`)**: used for classes and JARs on the classpath, typically belonging to the unnamed module.
- **Module path (`--module-path` or `-p`)**: used to locate named modules and automatic modules.
- **Module source path (`--module-source-path`)**: used to locate the source trees of named modules.

For source code that has `module-info.java`, organize the sources by module and compile using the module source path. Compiled modular dependencies should be placed on the module path.

Do not place a named module dependency onto the classpath and expect `javac` to enforce its `requires` and `exports` directives. If a project currently uses the classpath, migrating to JPMS requires designing module descriptors and updating the build configuration accordingly.

## 11. Common Errors

| Error | Cause | Resolution |
|---|---|---|
| `module not found` | Dependency is missing from the module source path or module path | Check the module name and the location of the source/JAR/output |
| `module ... not found, required by ...` | Descriptor declares `requires` on a module that cannot be found | Add the dependency to the appropriate module path or source path |
| `package ... is not visible` | Dependency module does not export the imported package | Check the `exports` directive of the API-providing module |
| `module ... does not read ...` | Current module lacks the necessary `requires` relationship | Declare the dependency in `module-info.java` |
| `module-info.java` not found | Directory structure does not match the module source path | Check the root directory and module name |
| Class files written to wrong location | Wrong output directory used or compiled like standard classpath sources | Use `-d` and `--module-source-path` consistently |
| Application compiles but fails at runtime due to missing module | Runtime module path does not contain all dependencies | Add the output or modular JARs to `--module-path` at runtime |
| Package appears in multiple named modules | Project layout creates a split package | Reorganize packages so each package belongs to a single appropriate named module |
| Confusing module name with package name | `-m` takes a module name, while the main class is specified separately at runtime | Use the name in `module-info.java` for `-m`; use the fully qualified main class name after the slash |

When encountering errors, check in order: module names, `module-info.java` locations, `requires`/`exports` directives, source path, module path, and output directory.

## 12. Verifying Build Output

After compiling, verify the output structure:

~~~text
out/
├── com.example.greeting/
│   ├── module-info.class
│   └── com/example/greeting/api/Greeter.class
└── com.example.app/
    ├── module-info.class
    └── com/example/app/Main.class
~~~

Use `jar --describe-module` to inspect the name and directives of a modular JAR:

~~~bash
jar --describe-module --file greeting.jar
~~~

Use `javap -v` to inspect a compiled module descriptor class file:

~~~bash
javap -v out/com.example.greeting/module-info.class
~~~

When verifying a build, check that:

- Each module has exactly one `module-info.class` at the root of its output directory.
- Class files reside under their corresponding package directories.
- The application module can read the packages exported by its dependencies.
- The runtime module path includes all required modules.
- The launch command selects the right module and main class.
- The application's stdout matches the expected output.

## 13. Practical Checklist

- Create a separate source directory for each named module.
- Place `module-info.java` at the root of each module directory.
- Determine which modules need to be compiled in the current build pass.
- Use `--module-source-path` for source modules.
- Use `--module-path` for compiled dependencies or modular JARs.
- Use `-m` to select one or more modules.
- Use `-d` to place output into the build directory.
- For interdependent modules, compile together or build dependencies first.
- Run the application with `java --module-path ... -m module/main-class`.
- Verify the descriptor, output tree, and execution output.

## References

- [Java Compiler — javac](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html) — compilation options, module source path, module path, and module selection.
- [Java Archive Tool — jar](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jar.html) — packaging and inspecting modular JARs.
- [Java Platform Module System](https://docs.oracle.com/javase/9/docs/api/java/lang/module/package-summary.html) — foundational module concepts and APIs.