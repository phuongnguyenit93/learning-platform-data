# Limitations When Working with Modules, Annotation Processors, and Complex Compilation Workflows

The Java launcher can compile and run programs from multiple `.java` files without creating a project configuration beforehand. This mode is called *source-file mode* and was extended to support multiple files starting in Java 22 under JEP 458. When running `java Main.java`, the launcher compiles the main file along with the required source files in the source tree and then runs the program.

Source-file mode is very convenient for examples, small tools, experiments, and moderately structured programs. However, it has its own rules regarding source tree scope, modules, class loaders, and compiler options. In particular, annotation processing is disabled and the launcher does not expose all options of `javac`. Therefore, for projects requiring multiple source modules, code generation, or tightly controlled build workflows, use `javac` directly or a build tool.

JEP 458 is an official feature as of Java 22, not a preview feature. The limitations and examples in this lesson are aligned with the `java` documentation for JDK 27, the latest feature release at the time of writing.

## 1. How Does Source-File Mode Compile Multiple Files?

Suppose a project has the structure:

```text
project/
└── src/
    └── com/
        └── example/
            └── app/
                ├── Main.java
                └── Greeter.java
```

`Main.java`:

```java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        String name = args.length == 0 ? "Java" : args[0];
        System.out.println(new Greeter().greet(name));
    }
}
```

`Greeter.java`:

```java
package com.example.app;

public class Greeter {
    public String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

Run from the `project` directory:

```bash
java src/com/example/app/Main.java Phuong
```

Output:

```text
Xin chào, Phuong!
```

The launcher selects source-file mode because the first argument is a `.java` file. It compiles `Main.java` in memory and looks up `Greeter.java` in the source tree when the `Greeter` type is needed. Other source files are compiled on demand during class loading, rather than necessarily compiling everything up front before the program begins running.

If the program needs compiled libraries, you can pass the class path before the source file:

```bash
java --class-path "lib/*" src/com/example/app/Main.java Phuong
```

Arguments appearing after the source file name are passed to `main`. Thus, place launcher options before the `.java` file and place application arguments after that file.

## 2. Source Root Is Determined from the Launched File's Package

The launcher infers the root of the source tree from the package declared in the launched file. For example, if `Main.java` declares `package com.example.app` and resides at `src/com/example/app/Main.java`, the inferred source root is `src`.

This source root is used as the source path to locate other `.java` files needed by the program. Therefore:

- Source files should be placed in the directory corresponding to their package.
- Other packages should reside beneath the same source root according to the corresponding directory structure.
- Only source files discoverable within the source tree inferred from the launched file participate in this on-demand compilation mechanism.
- Source-file mode does not provide a general compiler option to arbitrarily pass a different source path as when invoking `javac`.

The launched file must contain one or more top-level classes; the first top-level class is chosen as the class to run and must have a valid `main` entry point. The launcher also uses a separate class loader for classes compiled from the source tree. Compiled classes on the application class path cannot reference back to classes declared only in the source files of that run. If the class path already has a class with the same name as the launched class, execution fails with an error.

Because of on-demand compilation, a compilation error in an auxiliary file may only surface when the program first needs to load that class. This differs from standard build workflows, which typically compile the entire source set before running the application.

## 3. Limitations When Working with Modules

Source-file mode can still run a program belonging to a named module. If `module-info.java` resides at the inferred source root, the launcher uses that module declaration to place all source files compiled within the source tree into the same module. If there is no `module-info.java`, the source files are compiled in an unnamed module.

Example of a source tree belonging to one module:

```text
project/
└── src/
    ├── module-info.java
    └── com/
        └── example/
            └── app/
                └── Main.java
```

`module-info.java`:

```java
module com.example.app {
    exports com.example.app;
}
```

`Main.java` still declares `package com.example.app`. You can run the source module and provide compiled dependencies on the module path:

```bash
java --module-path mods src/com/example/app/Main.java
```

The key point to remember is that `module-info.java` must sit directly at the source root. When this file is present, source files compiled from the source tree belong to the module declared there. Source-file mode is not a workflow for compiling multiple independent source modules in a single invocation; for example, you cannot use a single source tree to compile both `com.example.app` and `com.example.lib` simultaneously like a module-source-path build.

If a project has multiple source modules, use `javac` with `--module-source-path`:

```text
project/
└── src/
    ├── com.example.lib/
    │   ├── module-info.java
    │   └── com/example/lib/Formatter.java
    └── com.example.app/
        ├── module-info.java
        └── com/example/app/Main.java
```

`src/com.example.lib/module-info.java`:

```java
module com.example.lib {
    exports com.example.lib;
}
```

`src/com.example.app/module-info.java`:

```java
module com.example.app {
    requires com.example.lib;
}
```

Example compiling both modules:

```bash
javac -d out --module-source-path src -m com.example.lib,com.example.app
```

Then run the application module:

```bash
java --module-path out -m com.example.app/com.example.app.Main
```

`--module-path` in source-file mode remains useful for finding packaged or compiled module dependencies. The limitation lies in organizing and compiling multiple independent source modules, which requires a module-aware workflow with `javac` or a build tool.

## 4. Annotation Processing Is Disabled

In source-file mode, annotation processing is disabled, equivalent to `javac -proc:none`. The launcher does not run annotation processors to analyze annotations and generate additional sources or classes.

This affects projects that depend on compile-time code generation tools, for example:

- Processors that generate mappers or implementations from interfaces and annotations.
- Processors that generate metamodels, registries, or data-access code.
- Processors that enforce custom rules and emit compilation errors.
- Tools that must generate source files for other classes to use in the same compilation pass.

Placing a processor file or its library on the class path does not cause annotation processing to run automatically. Source-file mode has no mechanism to enable processors during its internal compilation step.

When annotation processing is needed, invoke `javac` and explicitly specify the processor path, processor name, and directory for generated source code:

```bash
javac \
  --source-path src \
  --class-path "lib/*" \
  --processor-path "processors/*" \
  --processor com.example.processor.GenerateProcessor \
  -s generated-src \
  -d out \
  src/com/example/app/Main.java
```

After compilation and code generation succeed, run the compiled class:

```bash
java --class-path "out:lib/*" com.example.app.Main
```

The example uses `:` to separate class path entries on Linux and macOS; on Windows, use `;`. In a real project, configure the processor path and dependencies appropriately for the tool being used.

## 5. Not All `javac` Options Can Be Passed

The Java launcher only forwards a set of options related to the compilation environment to the internal compiler, such as:

- `--class-path` / `-cp` to locate classes and libraries.
- `--module-path` / `-p` to locate module dependencies.
- `--add-exports`, `--add-modules`, `--limit-modules`.
- `--patch-module`, `--upgrade-module-path`.
- `--enable-preview` when the program uses a preview feature of that exact JDK version.

The launcher provides no way to pass arbitrary compiler options such as `-processor` or `-Werror`. Options controlling lint, warnings, processors, output directories, and code generation workflows must be placed directly in a `javac` command or build tool configuration.

For example, if CI requires all warnings to be addressed and must fail when warnings occur, compile explicitly:

```bash
javac -Xlint:all -Werror -d out --source-path src \
  src/com/example/app/Main.java
```

You cannot add `-Werror` to `java Main.java` to instruct the internal compiler to enforce the same rule.

## 6. Other Limitations of On-Demand Compilation

Source-file mode is optimized for quick execution, so several capabilities of a full build workflow are not provided directly:

| Need | Source-File Mode | Appropriate Workflow |
| --- | --- | --- |
| Run a program from multiple source files | Yes, finds files in the source tree on demand | No build tool needed for small examples |
| Use compiled libraries | Yes, via `--class-path` or `--module-path` | Use prebuilt dependencies |
| Run a source tree belonging to a named module | Yes, if `module-info.java` is at the source root | Use the module path for compiled dependencies |
| Compile multiple independent source modules | No, not in a single source-file invocation | `javac --module-source-path` or a build tool |
| Run annotation processors | No; processing is disabled | `javac --processor-path` / build tool |
| Set class output and generated source directories | No general compiler option to configure | `javac -d`, `javac -s`, or a build tool |
| Apply `-Werror`, `-processor`, and other `javac` options | No | Invoke `javac` directly |
| Manage tests, resources, JAR packaging, and multi-stage builds | Not a goal of source-file mode | Maven, Gradle, or an equivalent build system |

Classes compiled in source-file mode are kept in memory for that run. This is not a workflow for producing an output directory or release artifacts. If you need exact control over which files are compiled, generated sources, saving class files, packaging JARs, or reproducible builds in CI, use an explicit build workflow.

## 7. Choosing Tools by Situation

| Situation | What to Use |
| --- | --- |
| Trying a Java example with a few source files | `java Main.java` |
| Splitting an example into multiple packages within one source tree | Source-file mode |
| Using a small source module with compiled module dependencies | Source-file mode with `module-info.java` and `--module-path` |
| Projects with multiple source modules | `javac --module-source-path` or Maven/Gradle |
| Projects needing Lombok, MapStruct, or other annotation processors | `javac` with processors or a configured build tool |
| CI requiring lint, warnings-as-errors, generated sources, tests, and packaging | Maven, Gradle, or a full `javac` workflow |

Source-file mode remains useful in large projects for creating bug reproducers, writing maintenance scripts, or testing a small API. You can keep compiled dependencies on the class path/module path and run standalone source files. When a program needs a deterministic compilation workflow, switch to `javac` or a build tool rather than trying to turn the launcher into a build system.

## 8. Practical Example: From Quick Run to Controlled Build

During experimentation, you can organize `src` into multiple packages and run directly:

```bash
java src/com/example/app/Main.java
```

When the program begins needing annotation processors, multiple modules, or strict warning checks, switch to explicit compilation:

```bash
javac -Xlint:all -Werror \
  --module-source-path src \
  --processor-path processors \
  -s generated-src \
  -d out \
  -m com.example.lib,com.example.app
```

Then run the compiled module:

```bash
java --module-path out -m com.example.app/com.example.app.Main
```

For real-world projects, Maven or Gradle can manage dependencies, compilation stage ordering, annotation processors, tests, resources, packaging, and CI configuration. These tools help the entire team share a repeatable build workflow.

## 9. Versions and Feature Status

JEP 458 was finalized in Java 22. Multi-file source-file mode is an official feature, so `--enable-preview` is not required to use it on JDK 22 and later.

Preview options accepted by the `java` launcher only serve programs using another preview feature of that exact JDK version. They do not make annotation processing supported in source-file mode, nor do they expand the set of compiler options forwarded by the launcher.

Current JDK 27 documentation still describes the same limitations regarding annotation processing, compiler option sets, and source tree/module organization as above. When upgrading JDKs, re-check the `java` command page for that exact version to confirm launcher behavior.

## 10. References

- [JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458) — goals and design of multi-file source-file mode, finalized in Java 22.
- [JDK 27 — The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — source-file mode, source root, `module-info`, annotation processing, and options forwarded to the compiler.
- [JDK 27 — The `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — compilation options, module source path, and annotation processing.
- [JDK 27 — Introduction to Modules](https://dev.java/learn/modules/intro/) — how to compile and launch modular applications.
