# Choosing the Entry-Point File and Running a Program with the `java` Command Using Source Files

Starting in Java 22, the `java` command can launch programs organized across multiple `.java` source files without running `javac` first. This is the subject of JEP 458, *Launch Multi-File Source-Code Programs*. You specify the source file containing the entry point; the launcher automatically locates and compiles other source files referenced by the program within the same source tree.

This feature is an official part of the JDK as of Java 22, not a preview or incubator feature. Using `java Main.java` and the source-file mode rules still apply on modern JDKs, including JDK 27. As of November 25, 2026, JDK 27 is the latest feature release and JDK 25 is the latest LTS. This lesson uses the traditional `public static void main(String[] args)` syntax so the examples can run on Java 22 and later.

## 1. Choosing the Source File Containing the Entry Point

When running in source-file mode, the first non-option argument to the launcher is the path to the source file used to launch the program. For a traditional source file, the first top-level class in the file is the class that gets executed and must have an entry `main` method.

Example with a single-file program:

```java
// Main.java
public class Main {
    public static void main(String[] args) {
        System.out.println("Hello, Java!");
    }
}
```

Run directly from the directory containing the file:

```bash
java Main.java
```

The launcher compiles the source code into memory and then runs the entry-point class. There is no need to create a directory of `.class` files with `javac` beforehand.

If a file contains multiple top-level classes, the first class in the file is the one selected by the launcher. Therefore, place the class containing `main` first and specify the right source file when running. The file name does not strictly have to match the top-level class name under the usual rule for public classes in standard compilation, but using a clear file name like `Main.java` helps readers identify the entry point.

**Note for JDK 25 and later:** JEP 512 adds *compact source files* and instance `main` methods. A source file can declare top-level methods/fields without explicitly writing `class`; the compiler generates an implicitly declared class as the entry point. `main` can also be an instance method, such as `void main()` or `void main(String[] args)`. This syntax is a standard feature starting in Java 25. The main examples in this lesson continue to use `public static void main(String[] args)` so they work from Java 22 onward.

Example of a compact source file on JDK 25 and later:

```java
// Main.java
void main(String[] args) {
    String name = args.length == 0 ? "Bạn" : args[0];
    IO.println("Xin chào, " + Greeter.greet(name) + "!");
}
```

```java
// Greeter.java
class Greeter {
    static String greet(String name) {
        return name;
    }
}
```

Run with `java Main.java Lan` on JDK 25 and later. On Java 22–24, use the traditional class form because compact source files and instance `main` are not yet standard API/language features in those releases.

## 2. Organizing a Program Across Multiple Files

JEP 458 extends source-file mode from a single file to a source tree. When the entry-point class references a class not yet found among already-compiled classes or libraries, the launcher/compiler can locate the corresponding `.java` file in the source tree and compile it along with the program.

For example, suppose a program is organized as follows:

```text
project/
└── src/
    └── demo/
        ├── Main.java
        ├── model/
        │   └── User.java
        └── service/
            └── GreetingService.java
```

`Main.java` contains the entry point and uses two classes located in subpackages:

```java
// src/demo/Main.java
package demo;

import demo.model.User;
import demo.service.GreetingService;

public class Main {
    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "Bạn";

        User user = new User(name);
        GreetingService service = new GreetingService();

        System.out.println(service.greet(user));
    }
}
```

```java
// src/demo/model/User.java
package demo.model;

public record User(String name) { }
```

```java
// src/demo/service/GreetingService.java
package demo.service;

import demo.model.User;

public class GreetingService {
    public String greet(User user) {
        return "Xin chào, " + user.name() + "!";
    }
}
```

From the `project` directory, run:

```bash
java src/demo/Main.java Lan
```

Output:

```text
Xin chào, Lan!
```

You only specify `Main.java`. The launcher infers the source root to be `src` from the package `demo` and the location `src/demo/Main.java`. The remaining packages and subdirectories follow the package structure, so `demo.model.User` is found in `src/demo/model/User.java`, and `demo.service.GreetingService` is found in `src/demo/service/GreetingService.java`.

**You do not need to list every source file on the command line.** Dependent files are located automatically as needed within the source tree. This is a key difference from compiling multiple files with `javac`, where you typically specify the file list or configure a source path.

## 3. Source Root and Package Rules

The launcher determines the source root based on the package of the launched class. The directory containing the source file must reflect the package path:

| Declaration in `Main.java` | File location | Source root |
| --- | --- | --- |
| No `package` | `project/Main.java` | `project/` |
| `package demo;` | `project/src/demo/Main.java` | `project/src/` |
| `package com.example.app;` | `project/src/com/example/app/Main.java` | `project/src/` |

With a named package, run using the path to the source file itself:

```bash
java src/com/example/app/Main.java
```

Source files are searched in the source tree starting from that source root. Dependent files need to be placed in the directory corresponding to their package. If a class lies outside the source tree or the directory structure does not match the package, the launcher may fail to find the source file.

## 4. Distinguishing Launcher Options from Program Arguments

Options required for the JVM or compilation environment must be placed before the source file. Arguments appearing after the source file are passed to `main(String[] args)`.

Example passing an external library via the class path:

```bash
java --class-path "lib/*" src/demo/Main.java Lan
```

In the command above:

- `--class-path "lib/*"` is a launcher option, used to find compiled dependent classes/JARs.
- `src/demo/Main.java` is the source file containing the entry point.
- `Lan` is a program argument, appearing in `args[0]`.

Some commonly used options before the source file:

| Option | Purpose |
| --- | --- |
| `-cp`, `-classpath`, `--class-path` | Specifies the class path for compiled libraries. |
| `-p`, `--module-path` | Specifies the module path for dependent modules. |
| `--add-modules` | Adds modules to the set of resolved modules. |
| `-Dname=value` | Sets a system property for the JVM. |
| `-ea` | Enables assertions at runtime. |
| `--source N` | Selects source/API release N for compiling source files. |

Example receiving both a system property and application arguments:

```bash
java -Dapp.env=dev --class-path "lib/*" src/demo/Main.java Lan 25
```

In `main`, `args` contains `"Lan"` and `"25"`; the system property is read with `System.getProperty("app.env")`.

Placing options after the source file causes those tokens to be treated as program arguments. Therefore, place JVM, class path, and module path options before the source file.

## 5. Selecting the Language Version with `--source`

By default, the launcher uses the source version corresponding to the running JDK. You can use `--source N` to select a source/API release supported by the current JDK:

```bash
java --source 27 src/demo/Main.java Lan
```

`--source N` does not merely restrict language syntax. It also restricts the public APIs that the source code is allowed to use according to JDK N, equivalent to the compiler applying the corresponding release. For example, if you need to check a program against the API of an older JDK, choose that release instead of changing only the syntax level.

The list of supported `N` values varies by JDK. Check `java --help` or the documentation of the exact JDK installed before using an older release. Do not assume that every new JDK continues to support every source version that has ever existed.

If a source file uses a name that does not end in `.java`, you must specify `--source` so the launcher recognizes it as a source file:

```bash
java --source 27 script
```

This is intended for source files named like scripts. For regular Java programs, keeping the `.java` extension makes the command line clearer.

## 6. Using with Modules

If the source root contains `module-info.java`, the launcher uses that module declaration to place classes compiled from the source tree into a named module. If there is no `module-info.java`, compiled classes belong to an unnamed module.

Example of a source tree with a module descriptor:

```text
project/
└── src/
    ├── module-info.java
    └── demo/
        └── Main.java
```

`module-info.java` can declare the module and the exported/required packages according to the application's needs. When launching `src/demo/Main.java`, the source root is determined as `src`, so the launcher looks for `module-info.java` there.

For small programs that do not need their own module, there is no need to create `module-info.java`. When using the module path for dependent libraries, place `--module-path` before the source file. For complex modular applications, multiple source modules, or build workflows requiring strict configuration, use `javac` together with a build tool to control the module graph clearly.

## 7. Limitations to Know

Source-file mode is designed for quickly running programs from source code, not for replacing the entire build workflow of a large application.

### 7.1. Annotation Processing Is Disabled

In source-file mode, annotation processing is disabled as if the compiler received `-proc:none`. Therefore, do not rely on the source launcher to run code-generating annotation processors during compilation. Tools that require annotation processing such as Lombok or MapStruct need to be configured through an appropriate build workflow.

### 7.2. Not All Compiler Options Can Be Passed

The launcher accepts certain compilation-environment options such as class path, module path, and source release. It does not provide a general mechanism to pass every `javac`-specific option, such as `-processor` or `-Werror`. If you need full control over compiler flags, invoke `javac` directly or use Maven/Gradle.

### 7.3. Compiled Classes Cannot Depend Back on Classes Compiled from the Source Tree

Classes generated from source files are loaded by a custom class loader, which delegates to the application class loader. Consequently, classes already on the application class path cannot reference classes compiled only in source-file mode. The reverse direction works: source files can reference classes/JARs already on the class path.

### 7.4. Name Collisions with Classes on the Class Path

If the application class path already contains a class with the same name as the entry-point class, the launcher reports an error rather than silently choosing one of them. Check the class path and source tree to avoid duplicates.

### 7.5. No `.class` File Output Directory Like `javac -d`

Source files are compiled into memory to run. If you need to save `.class` files, package JARs, control artifacts, run tests in a pipeline, or deploy, use `javac`/a build tool.

### 7.6. Limited Source Tree Scope

The launcher only searches for dependent sources in the source tree determined from the entry-point file's package. For sources spanning multiple roots, multiple source modules, or generated during build steps, source launcher configuration cannot replace a full build system.

## 8. When Should You Use the Source Launcher?

| Situation | Appropriate Approach |
| --- | --- |
| Learning Java, trying APIs, or running small examples with a few classes | `java Main.java` |
| Programs with multiple packages inside a single simple source tree | `java path/to/Main.java` |
| Needing to use existing external JARs | Source launcher combined with `--class-path` |
| Needing annotation processing, custom compiler flags, or code generation | `javac` or a build tool |
| Needing reproducible builds, testing, dependency management, packaging, and releases | Maven, Gradle, or an equivalent build system |
| Projects with multiple source modules or complex compilation workflows | A build tool and `javac` with explicit module configuration |

The source launcher reduces setup steps when experimenting or learning. When a project requires dependency management, testing, packaging, and consistent deployment, switch to a dedicated build workflow.

## Takeaways

- JEP 458 introduces the ability to run multi-file source programs in Java 22; this is an official feature, not a preview feature.
- Specify the source file containing the entry point with `java path/to/Main.java`; for traditional source files, the first top-level class is selected. Starting in Java 25, compact source files can also provide an entry point via an implicitly declared class and an instance `main`.
- The launcher automatically finds and compiles dependent source files in the source tree; there is no need to list each `.java` file on the command line.
- The source root is inferred from the entry-point class's package, and the directory structure must match the package.
- Place JVM/compiler options before the source file; tokens after the source file are passed to `main(String[] args)`.
- `--source N` selects a source/API release supported by the current JDK; the default is the release of the running JDK.
- Annotation processing is disabled and not all `javac` compiler options can be passed through the launcher.
- Use the source launcher for small programs, examples, and experiments; use a build tool when you need a full build, test, and release workflow.

## References

- [JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458)
- [Java SE 27 — The `java` Command, Using Source-File Mode](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#using-source-file-mode-to-launch-source-code-programs)
- [Java SE 22 — The `java` Command](https://docs.oracle.com/en/java/javase/22/docs/specs/man/java.html)
- [Java SE 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html)
- [Dev.java — Launching Simple and Multi-File Source-Code Programs](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/)
