# JEP 458: Running Multi-File Java Programs Directly with the Source Launcher

## Objectives

After this lesson, you can:

- Explain how the `java` launcher finds and compiles source files referenced by a program.
- Organize Java files by package to run a program without invoking `javac` separately.
- Combine the source launcher with external libraries and recognize the limitations of this launch mode.

## What Problem Does JEP 458 Solve?

In the standard Java workflow, you compile source code into bytecode before running the class containing the program entry point:

```bash
javac Main.java Helper.java
java Main
```

The source-file mode of the `java` launcher allows running a `.java` file directly. Before Java 22, this launch mode was best suited for programs contained in a single file; when splitting classes into other source files, you usually had to compile them first.

JEP 458, introduced in JDK 22, extends source-file mode: when the launched source file references types declared in other `.java` files, the launcher can locate, compile, and load the required source files within the same source tree. Therefore, you can organize an example or small utility across multiple files and still launch it with a single command:

```bash
java Main.java
```

Compilation still happens; the launcher performs it automatically at launch time. This is a standard feature starting in JDK 22, with no preview flag required.

## Setting Up the Environment

Use JDK 22 or later. Check the Java version invoked in your terminal:

```bash
java --version
```

Make sure the `java` command points to the intended JDK. Source-file mode requires the compiler included with the JDK.

When the first argument to the launcher is a path to an existing `.java` file, `java` selects source-file mode:

```bash
java Main.java
```

The following command has a different meaning: it runs the compiled `Main` class that can be found on the class path or module path.

```bash
java Main
```

## Running a Multi-File Program

Suppose you have the following directory structure:

```text
demo/
├── Main.java
├── model/
│   └── Person.java
└── service/
    └── GreetingService.java
```

`model/Person.java` declares a type in the `model` package:

```java
package model;

public record Person(String name) {
}
```

`service/GreetingService.java` uses the `Person` type:

```java
package service;

import model.Person;

public final class GreetingService {
    private GreetingService() {
    }

    public static String greet(Person person) {
        return "Xin chào, " + person.name() + "!";
    }
}
```

The launch file `Main.java` resides in the default package and references both of the types above:

```java
import model.Person;
import service.GreetingService;

public class Main {
    public static void main(String[] args) {
        String name = args.length == 0 ? "Java" : String.join(" ", args);
        Person person = new Person(name);

        System.out.println(GreetingService.greet(person));
    }
}
```

Open a terminal in the `demo` directory and run:

```bash
java Main.java Phuong
```

Output:

```text
Xin chào, Phuong!
```

You only pass `Main.java` to the launcher. When compiling `Main`, the compiler detects references to `Person` and `GreetingService`, then locates the corresponding source files in the source tree and compiles them as needed. There is no need to list `Person.java` and `GreetingService.java` on the command line.

## How the Launcher Finds Source Files

The launcher determines the root directory of the source tree (*source root*) from the package declared in the launched file and that file's location on the file system. This root directory is used as the source path to locate the required source files.

If the launched file does not declare a package, the directory containing that file is the source root. In the example above, `Main.java` has no `package` declaration, so `demo/` is the source root. Classes in the `model` and `service` packages must be placed in `demo/model/` and `demo/service/`, respectively.

For a launched file with a package, the directory structure must match the package name. For example:

```text
project/
└── src/
    └── com/
        └── example/
            ├── Main.java
            └── Greeter.java
```

If `Main.java` declares `package com.example;`, run from the `project` directory:

```bash
java src/com/example/Main.java
```

In this case, `src/` is the source root. A file declaring `package com.example` needs to reside in the `com/example` directory under the source root so that the launcher finds it according to the package structure.

## Passing Arguments and Using External Libraries

Arguments appearing after the `.java` file path are passed to the program's `main` method. For example:

```bash
java Main.java Nguyen Van An
```

In the sample program, `args` receives three elements and `String.join(" ", args)` joins them into the name `Nguyen Van An`.

The source launcher can also use libraries packaged as JARs. Place the JARs in the `lib` directory and add that directory to the class path:

```bash
java --class-path "lib/*" Main.java Phuong
```

The class path provides compiled classes for the compiler and program to use. The `.java` files belonging to the program are still searched in the source tree starting from the determined source root. For modular libraries, use the module path and corresponding module options.

## Programs Using the Java Platform Module System

If the source root contains a `module-info.java` file, the launcher uses the declaration in that file to place the compiled source classes into a named module. If there is no `module-info.java`, the classes are compiled in an unnamed module.

Compiled modular dependencies are provided via the module path. The source launcher supports the case where the source program belongs to a single module; organizing multiple modules, managing dependency versions, and packaging applications should still be handled by an appropriate build system.

## What Happens at Launch?

The process can be visualized through these steps:

1. `java` recognizes source-file mode from the `.java` path passed in.
2. The launcher determines the source root based on the package and location of the launched file.
3. The compiler compiles the launched file and the required referenced source files in the source tree.
4. The launcher loads the first top-level class in the launched file and invokes the appropriate `main` method.

The classes compiled for this run are stored in memory for loading and execution. This approach does not require you to create a `.class` output directory before running. The launched file must have its first top-level class contain a `main` entry point that the launcher can invoke.

## Limitations to Know

- **The package structure must be correct:** the launcher searches for source files according to the source root and package path. Files placed in the wrong directory can cause referenced types not to be found.
- **Annotation processing is not run:** source-file mode behaves as if `-proc:none` were enabled. Annotation processors such as code generators are not executed during this launch.
- **Not all `javac` options can be passed:** the launcher only handles compilation options supported in source-file mode. Advanced options such as annotation processor configurations or `-Werror` cannot be passed arbitrarily as when invoking `javac` directly.
- **Does not replace a full build workflow:** when an application requires multiple modules, code generation, versioned dependency management, test execution, packaging, or repeatable deployment, use `javac` with a build tool such as Maven or Gradle.
- **Compilation errors appear at launch time:** because compilation occurs during the run, an error in a dependent source file may only be detected when the launcher needs to compile that file.

## When Should You Use the Source Launcher?

The source launcher is suitable for exercises, teaching examples, API experiments, internal scripts, or small utilities with a multi-file structure that do not yet need build configuration. You can still separate classes by responsibility and package from the start, then run the program with a single command.

When a project requires stable compiler configuration, complex dependencies, automated testing, packaging, or a release process, switch to an explicit build workflow. JEP 458 helps you get started with less configuration; it does not eliminate the need to manage the lifecycle of a large Java project.

## Comparing Three Ways to Invoke `java`

| Command | Mode | Condition |
|---|---|---|
| `java Main.java` | Source-file mode | Source file exists; the launcher compiles that file and the required dependent sources. |
| `java Main` | Class mode | The `Main` class is already compiled and can be found on the class path or module path. |
| `javac Main.java` then `java Main` | Explicit compilation and execution | You actively control the compilation step, output directory, and compiler options. |

## Self-Check

1. Why does the command `java Main.java` work when `Main` references a class located in another `.java` file?
2. If `Main.java` declares `package com.example`, how is the source root determined?
3. What do you need to do for the source launcher to use a library packaged in a JAR?
4. Why is a project that uses annotation processors or requires multi-module packaging generally better suited to Maven or Gradle?

## References

- [JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458)
- [The `java` Command — Java SE 22](https://docs.oracle.com/en/java/javase/22/docs/specs/man/java.html)
- [Launching Simple Source-Code Programs — dev.java](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/)
