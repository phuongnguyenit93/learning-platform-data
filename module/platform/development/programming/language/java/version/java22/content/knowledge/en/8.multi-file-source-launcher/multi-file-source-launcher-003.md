# How the Launcher Finds and Compiles Source Files Referenced by a Program

Starting in Java 22, the `java` command can run a program written across multiple `.java` files without invoking `javac` first. When launching a source file, the launcher determines the root directory of the source tree from the package of the class being run, then uses that directory as the source path to locate and compile other source files referenced by the program.

This capability was introduced in JDK 22 under JEP 458 and remains the official behavior of source-file mode in JDK 27. It extends the single-file source launch mode available since Java 11. It is a convenient way to run examples, small tools, prototypes, or multi-class exercises. For projects requiring dependency management, annotation processors, resources, testing, and repeatable packaging, Maven, Gradle, or an equivalent build workflow remains more appropriate.

After this lesson, you can:

- Run a multi-file program with a single `java` command.
- Explain how the launcher infers the source root from the launched class's package.
- Organize directories by package so the launcher can locate referenced classes.
- Pass classpath, module path, and program arguments in the right positions.
- Recognize the limitations of source-file mode regarding annotation processing, class loaders, and modules.

## 1. Source-File Mode and Multi-File Execution

Before Java 22, source-file mode was primarily convenient for programs contained in a single file:

```bash
java Hello.java
```

The launcher compiles the source file into memory and then runs the main class. When a program grows and references a class you wrote in another file, the standard approach was to compile the files with `javac` and then run the main class with `java`.

JEP 458 extends source-file mode so the launcher can locate other source files in the same source tree as needed. For example, if `Main.java` imports `demo.model.Person`, the launcher finds the file defining `Person` by its package and compiles it together with the required sources.

The launch command still takes the form:

```bash
java path/to/Main.java [arguments...]
```

You specify the source file containing the launched class. Dependent source files are automatically found and compiled relative to the source root; there is no need to list every `.java` file on the command line.

The launched source file must contain at least one top-level class. The launcher selects the first top-level class in that file to run, and this class must declare an entry `main` method. Therefore, place the class with `main` before any other top-level classes in the same file if you intentionally declare multiple classes there.

## 2. Directory Structure and How the Launcher Finds the Source Root

The launcher computes the source root based on the package declared in the launched source file. The path segment corresponding to the package sits beneath the source root.

For example, suppose the program has the structure:

```text
project/
└── src/
    └── demo/
        ├── Main.java
        ├── model/
        │   └── Person.java
        └── service/
            └── Greeter.java
```

The launched file declares package `demo` and resides in `src/demo/Main.java`. Thus, the launcher infers `src` as the source root. The packages `demo.model` and `demo.service` correspond to the subdirectories `src/demo/model` and `src/demo/service`.

**Main.java**

```java
package demo;

import demo.model.Person;
import demo.service.Greeter;

public class Main {
    public static void main(String[] args) {
        String name = args.length == 0 ? "Bạn" : args[0];
        Person person = new Person(name);
        System.out.println(Greeter.greet(person));
    }
}
```

**model/Person.java**

```java
package demo.model;

public record Person(String name) {}
```

**service/Greeter.java**

```java
package demo.service;

import demo.model.Person;

public class Greeter {
    public static String greet(Person person) {
        return "Xin chào, " + person.name() + "!";
    }
}
```

Run from the `project` directory:

```bash
java src/demo/Main.java "Nguyễn An"
```

Output:

```text
Xin chào, Nguyễn An!
```

The launcher sees that `Main.java` belongs to package `demo`, infers the source root as `src`, and then locates the required sources for `demo.model.Person` and `demo.service.Greeter`. The classes are compiled in memory and loaded for execution; you do not need to create an `out` directory or `.class` files beforehand.

If the launched class does not declare a package, the directory containing that source file is the source root. Whether using named packages or the unnamed package, keep the directory structure aligned with the package so that locating dependent sources remains predictable.

## 3. Which Files Does the Launcher Compile?

The launcher does not simply compile every `.java` file in the directory. The source root becomes the source path for compilation; the compiler searches for the source files needed to resolve the types referenced by the program.

For example, if `Main` only uses `Person` and `Greeter`, the source files declaring those types will be compiled. An unreferenced file like `demo.tools.UnusedTool` is not necessarily compiled during that run.

High-level workflow:

```text
java src/demo/Main.java
        |
        v
Read package of launched class: demo
        |
        v
Infer source root: src
        |
        v
Set src as source path
        |
        v
Find and compile required dependent sources
        |
        v
Load compiled classes and invoke main
```

This is a high-level description. The launcher and compiler still apply Java's rules for type resolution, packages, modules, and classpath. If a type cannot be found, a package does not match the directory structure, or the source code has errors, compilation fails and the launcher returns a non-`0` exit code.

## 4. Using External Libraries via Classpath

Source-file mode can use compiled libraries such as JARs. Place the classpath option before the source file path:

```bash
java --class-path "lib/json-library.jar" src/demo/Main.java input.json
```

The launcher uses the classpath for both the compilation and execution environments. On Windows, the separator for multiple classpath entries is a semicolon (`;`); on Linux and macOS, it is a colon (`:`). Use quotes when paths contain spaces or when the shell needs to preserve special characters.

If a library is a module on the module path, you can use `--module-path` and the appropriate module options before the source file. Compilation-environment options supported in source-file mode include `--class-path`, `--module-path`, `--add-exports`, `--add-modules`, `--limit-modules`, `--patch-module`, and `--upgrade-module-path`.

An important limitation involves the class loader: classes compiled from source files are loaded by a dedicated class loader that delegates to the application class loader. Consequently, the running source code can reference libraries on the classpath, but classes already on the application classpath cannot reference back to classes compiled only from source files in that launch. Additionally, if the classpath already contains a class with the same name as the launched class, the launcher reports an error.

## 5. Position of Launcher Options and Program Arguments

In source-file mode, required launcher options must be placed before the source file. Arguments after the source file are passed to the program's `main`.

```bash
java -Dapp.mode=demo --class-path "lib/*" src/demo/Main.java "Nguyễn An" --verbose
```

In this example:

- `-Dapp.mode=demo` is a JVM option.
- `--class-path "lib/*"` provides libraries for compilation and execution.
- `src/demo/Main.java` selects source-file mode and specifies the launched class.
- `"Nguyễn An"` and `--verbose` are program arguments, readable from `args`.

Do not place program arguments before the source file because the launcher may interpret them as class names or launcher options. Similarly, do not place `--class-path` after the source file name expecting to configure the classpath; in that position, it belongs to the list of arguments passed to the program.

If the source file does not have a `.java` extension, you must specify `--source` so the launcher recognizes source-file mode. The `--source N` option also specifies the language version and the set of public APIs allowed during compilation. Supported `N` values vary by JDK; current JDKs only support the current version and several previous versions. Do not assume every new JDK still accepts `--source 22`.

## 6. Running a Program with `module-info.java`

If the source root contains `module-info.java`, the launcher uses that module declaration to compile the source classes in the tree and run them in a named module. If there is no `module-info.java`, the source classes are compiled in an unnamed module.

Example of how a source root can be organized:

```text
project/
└── src/
    ├── module-info.java
    └── demo/
        └── Main.java
```

**module-info.java**

```java
module demo.app {
    exports demo;
}
```

**Main.java**

```java
package demo;

public class Main {
    public static void main(String[] args) {
        System.out.println("Running in a named module");
    }
}
```

When `module-info.java` is at the source root, classes compiled from the source tree belong to the module declared there. If you need to depend on another module, declare `requires` in the module descriptor and provide the module on the module path using the corresponding launcher option.

For complex modular applications, multiple source modules, or packaging and deployment needs, use a standard build/module workflow. Source-file mode is useful for small examples, but it does not replace a project's full module management tooling.

## 7. Limitations to Know Before Using

Source-file mode has several limitations that make it unsuitable for every project:

| Limitation | Practical Impact |
|---|---|
| Annotation processing is disabled (equivalent to `-proc:none`) | Cannot use the source launcher to run workflows relying on code-generating annotation processors. |
| Cannot pass arbitrary compiler options such as `-processor` or `-Werror` | If full control over `javac` is needed, invoke `javac` or a build tool. |
| Source root is inferred from the launched class's package | Package and directory structure must be clear; not every arbitrary source tree can be resolved automatically. |
| Classes from the application classpath cannot reference back to classes only in the source tree compiled by the launcher | Avoid two-way dependencies between precompiled JARs and transiently compiled sources. |
| Only required sources are compiled | An unreferenced source file may not be checked during the run. |
| Compilation results reside in memory | Does not produce a deployable output directory like a regular build. |
| Special rules apply when the classpath contains a class with the same name as the launched class | Avoid class name conflicts between source code and dependencies. |

In addition, source-file mode does not resolve dependency versions, download libraries from repositories, manage packaged resources, run test suites, or produce release artifacts. These are responsibilities typically handled by Maven, Gradle, or the project's build tool.

## 8. When Should You Use the Multi-File Source Launcher?

| Situation | Recommendation |
|---|---|
| Lessons with `Main`, model, and service in separate files | Very suitable; run the `Main.java` file directly. |
| Small prototypes to quickly test an API | Suitable, especially when dependencies are already available on the classpath. |
| Internal scripts with a few helper classes | Usable if package structure and file permissions are clear. |
| Projects needing annotation processors or code generation | Use `javac` or a build tool. |
| Applications with multiple modules, resources, tests, and complex dependencies | Use Maven, Gradle, or an equivalent build workflow. |
| Needing reproducible `.class`, JAR, or deployment image artifacts | Use a standard compilation and packaging workflow. |

The convenience of the source launcher lies in reducing setup steps when learning or experimenting. When a program becomes part of a product, moving to a build tool provides clearer control over versions, dependencies, testing, and packaging.

## 9. Java Versions and Current Status

| Version | Source Launcher Capability |
|---|---|
| Java 11 | Has source-file mode for single-file programs. |
| Java 22 | JEP 458 adds the ability to find and compile dependent source files in the source tree. This is an official feature, not a preview. |
| Current JDK (Java SE 27) | Supports multi-file source-file mode; rules are described in the `java` command documentation. |

`--enable-preview` is not required to use JEP 458. With JDK 22, you can run the example using `java src/demo/Main.java`. On newer JDKs, the same source-file mode syntax remains supported; check the launcher documentation of the deployment version if you depend on a specific option or source level.

If you want to understand how the launcher works, you can view source-file mode as an implicit compilation workflow conceptually equivalent to invoking `javac` on the launched file with a source path, then running the compiled class. However, the launcher manages compiled classes in memory and applies its own class loader, so it should not be treated as identical to a manual build command.

## 10. Conclusion

JEP 458 enables the `java` launcher to run multi-file programs by automatically finding and compiling dependent sources. The launcher infers the source root from the package of the launched class, uses that directory as the source path, and compiles the files needed to execute the program.

To use it effectively, organize directories by package, place classpath or module path options before the source file, and place program arguments after the source file. Keep in mind the limitations regarding annotation processing, compiler options, and class loaders. The multi-file source launcher is an official feature since Java 22 and remains useful on modern JDKs for small programs, examples, and prototypes.

## References

- [JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458)
- [Java SE 22: The `java` Command — Source-File Mode](https://docs.oracle.com/en/java/javase/22/docs/specs/man/java.html)
- [Java SE 27: The `java` Command — Using Source-File Mode](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [Dev.java: Launching a Multi-File Program](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/)
