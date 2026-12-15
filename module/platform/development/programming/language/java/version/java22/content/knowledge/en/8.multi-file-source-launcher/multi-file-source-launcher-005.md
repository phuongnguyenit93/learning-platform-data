# Program Arguments, JVM Options, and Selecting the Language Version with `--source`

## 1. Command Structure When Running a Program from Source Code

Starting in Java 22, the `java` launcher can compile and run a program consisting of multiple `.java` files without invoking `javac` beforehand. This feature was standardized in JEP 458: Launch Multi-File Source-Code Programs.

General syntax in source-file mode:

```text
java [JVM options] [compile options] [--source N] source-file [program arguments...]
```

The components have distinct roles:

| Component | Purpose | Example |
|---|---|---|
| JVM options | Configures the virtual machine when running the program. | `-Xmx512m`, `-Dapp.env=dev`, `-ea` |
| Compile options | Provides the class path, module path, or module configuration required when the launcher compiles the source. | `--class-path lib/*`, `--module-path mods` |
| `--source N` | Selects the Java syntax version and platform APIs that the source code is permitted to use. | `--source 22` |
| `source-file` | The source file containing the launched class. | `app/Main.java` |
| Program arguments | Arguments passed into `main(String[] args)`. | `--limit 10`, `"Nguyen An"` |

The critical boundary is the **source file**. Launcher options must precede the source file. Items after the source file are passed to the program as `args` arguments.

## 2. Multi-File Program Example

Suppose a program has the following directory structure:

```text
greeting-app/
├── app/
│   └── Main.java
└── service/
    └── Greeter.java
```

File `app/Main.java`:

```java
package app;

import service.Greeter;

public class Main {
    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "Java";
        System.out.println(Greeter.greet(name));
    }
}
```

File `service/Greeter.java`:

```java
package service;

public class Greeter {
    public static String greet(String name) {
        return "Xin chào, " + name + "!";
    }
}
```

Open a terminal in the `greeting-app` directory and run:

```bash
java app/Main.java
```

The launcher identifies package `app` from the launched file, infers the source root to be the `greeting-app` directory, locates the source file for `service.Greeter`, compiles the necessary sources in memory, and runs `app.Main`.

Output:

```text
Xin chào, Java!
```

There is no need to run `javac app/Main.java service/Greeter.java` first and no need to create an `out` directory to store `.class` files. The launcher only compiles the sources needed to resolve the program's references; by default it does not compile every unrelated `.java` file in the directory.

## 3. Passing Arguments to `main(String[] args)`

Program arguments are placed after the source file path. Each argument is turned into an element of the `String[] args` array:

```bash
java app/Main.java "Nguyen An" 3 --verbose
```

In `main`:

```java
public static void main(String[] args) {
    System.out.println(args.length); // 3
    System.out.println(args[0]);     // Nguyen An
    System.out.println(args[1]);     // 3
    System.out.println(args[2]);     // --verbose
}
```

The shell processes quotes before invoking the launcher. Therefore, `"Nguyen An"` is passed as a single argument containing a space. If you write `Nguyen An` without quotes in a standard shell, the program receives two separate arguments.

Arguments always have type `String`; if integers, floating-point numbers, or boolean values are needed, the program must parse and validate them itself:

```java
public static void main(String[] args) {
    if (args.length < 2) {
        System.err.println("Cách dùng: Main.java <name> <limit>");
        return;
    }

    String name = args[0];
    int limit;
    try {
        limit = Integer.parseInt(args[1]);
    } catch (NumberFormatException exception) {
        System.err.println("limit phải là số nguyên");
        return;
    }

    System.out.println(name + ": " + limit);
}
```

## 4. JVM Options Must Be Placed Before the Source File

JVM configuration options are placed before the source file, just as when running a compiled class:

```bash
java -Xmx512m -Dapp.env=dev -ea app/Main.java "Nguyen An"
```

Meaning:

- `-Xmx512m`: sets the maximum heap size to 512 MB.
- `-Dapp.env=dev`: creates a system property `app.env` with value `dev`.
- `-ea`: enables Java assertions.

The program can read the system property using `System.getProperty("app.env")` and use `assert` when checking internal conditions.

```java
public static void main(String[] args) {
    System.out.println(System.getProperty("app.env")); // dev
    assert args.length > 0 : "Cần truyền tên người dùng";
}
```

If you place JVM options after the source file, the launcher treats them as program arguments:

```bash
java app/Main.java -Xmx512m -Dapp.env=dev
```

In this command, `args[0]` is `-Xmx512m` and `args[1]` is `-Dapp.env=dev`. Heap size and the system property are not configured by those two strings.

## 5. Class Path and Module Path with External Libraries

The launcher automatically finds dependent sources in the source tree by package, but it does not download or manage external libraries. If the program uses a library packaged as a JAR, provide the class path or module path before the source file.

Example with a library on the class path:

```bash
java -Xmx512m --class-path "lib/*" app/Main.java "Nguyen An"
```

`--class-path` (abbreviated `-cp`) specifies where to find library classes and JARs. The `*` wildcard in `lib/*` allows the launcher to load JARs in the `lib` directory according to Java's class path rules.

With modular libraries:

```bash
java --module-path mods --add-modules com.example.reporting app/Main.java
```

`--module-path` (abbreviated `-p`) specifies the module path; `--add-modules` adds the required module to the application's module configuration. Compilation-related options such as `--class-path`, `--module-path`, `--add-modules`, `--add-exports`, `--limit-modules`, and `--patch-module` must appear before the source file so the launcher uses them during compilation.

If the source root contains `module-info.java`, the launcher uses that module declaration to compile the sources in the source tree into a named module. If not, the sources are compiled in an unnamed module. For modular programs, organize `module-info.java` at the source root and declare appropriate `requires`/`exports`.

## 6. Selecting the Language Version and API with `--source`

If `--source` is not specified, the launcher uses the default language version of the running JDK. You can select a specific release with:

```bash
java --source 22 app/Main.java "Nguyen An"
```

`--source 22` has two effects in source-file mode:

1. Compiles according to the syntax rules of Java 22.
2. Restricts the platform APIs that can be used to those defined in Java 22.

From a compilation standpoint, the launcher treats `--source N` as an implicit `--release N`. This matters more than syntax checking alone: source code cannot accidentally call new APIs added in JDK 23, 24, or 27 when source/API level 22 is selected.

**`--source` does not change the running JVM.** If the `java` command points to JDK 27, the program still runs on JVM 27; `--source 22` only restricts the language version and API during in-memory compilation. It also does not automatically enable Java 22 preview features.

JEP 458 is an official feature as of Java 22, not a preview feature. If the source code requires another preview feature, `--source 22` does not enable it. Preview features can only be used with the JDK of the exact release providing that preview; on JDK 27, for example, configuring a preview requires `--enable-preview` together with source release 27:

```bash
java --enable-preview --source 27 app/Main.java
```

You cannot use JDK 27 to re-enable a preview feature that appeared in JDK 22.

Supported `N` values vary by JDK. JDK 27 documentation specifies that the launcher supports the current release and several previous releases; if you select a value that is no longer supported, the command reports an error. Check the list of supported releases with `javac --help` for the exact JDK you are using before pinning `--source` in scripts.

If the source file name does not have a `.java` extension, you need to specify `--source` so the launcher recognizes source-file mode:

```bash
java --source 27 tools/report "monthly.csv"
```

In this example, `tools/report` is a file containing source code, not a class name. The value `27` is only an example for JDK 27; replace it with a source release supported by the current JDK and appropriate for the source code.

## 7. Distinguishing Launcher Options from Program Arguments

Argument order determines how the launcher interprets the command line:

```bash
java -Xmx256m --class-path "lib/*" --source 22 app/Main.java --limit 10 "monthly report.csv"
```

| Position | Value | Handled by |
|---|---|---|
| Before source file | `-Xmx256m` | JVM: configures heap |
| Before source file | `--class-path "lib/*"` | Launcher/compiler: locates libraries |
| Before source file | `--source 22` | Launcher/compiler: selects source/API release |
| Boundary | `app/Main.java` | Launcher: launched source file |
| After source file | `--limit` | Program: `args[0]` |
| After source file | `10` | Program: `args[1]` |
| After source file | `monthly report.csv` | Program: `args[2]` |

A common mistake is placing `--source` or `--class-path` after the source file and expecting the launcher to apply them. Once the launcher encounters the source file, subsequent strings are program data. Check the order before editing Java code if the program receives the wrong arguments or cannot find a library.

## 8. Limitations of Source-File Mode to Know

The multi-file source launcher is very useful for learning, experimenting, small internal tools, and quickly running programs with package structure. It does not completely replace the build workflow of a large application.

| Limitation | Practical Meaning |
|---|---|
| Source tree must follow packages | Files in `package service` must reside in the `service` directory beneath the source root inferred from the launched file's package. |
| Only required sources are compiled | Unreferenced `.java` files do not automatically become part of the program. |
| External libraries must be provided | Use class path or module path; the launcher does not automatically resolve and download dependencies from Maven Central. |
| Annotation processing is disabled | Source-file mode behaves as when using `-proc:none`; do not expect annotation processors to run. |
| Not all `javac` options can be passed | Options such as `-processor` or `-Werror` have no mechanism to be passed directly through `java` source-file mode. |
| Separate class loader for sources | Classes already on the application class path cannot reference back to classes compiled only from source files in this launch. |
| Duplicate class names | If the application class path already contains a class with the same name as the launched class in the source file, the launcher reports an error. |
| Does not produce normal build artifacts | Source classes are compiled in memory; if JARs, distribution, testing, and repeatable builds are needed, use `javac` or a build tool. |

The specified source file must contain at least one top-level class; the first top-level class is selected by the launcher to run and must have a valid `main` entry point.

If the source root contains `module-info.java`, `.java` files in the source tree are compiled in the corresponding named module. If not, they belong to an unnamed module. Do not use source-file mode to replace complex module configuration or multi-module build systems when a project already needs dependency management, annotation processing, and packaging.

JEP 458 does not extend the shebang launcher to multi-file programs. Being able to run multi-file sources with `java` does not mean you can run an entire source tree as a shell script with a shebang.

## 9. Practical Usage Workflow

When running a multi-file source program, you can follow this order:

1. Choose the file containing the class with `main` as the launched source file.
2. Place files according to the package hierarchy and put dependent sources in the corresponding source root.
3. Determine the required syntax/API version; specify `--source N` if you need to pin the release.
4. Place JVM options such as `-Xmx`, `-D...`, `-ea` before the source file.
5. Place `--class-path` or `--module-path` before the source file if external libraries are used.
6. Place the source file, and then place the business arguments intended for `main`.
7. If annotation processing, reproducible builds, testing, or artifact packaging are needed, switch to an appropriate `javac`/build-tool workflow.

Complete command example:

```bash
java -Xmx512m -Dapp.env=dev -ea --class-path "lib/*" --source 22 app/Main.java "Nguyen An" 10
```

This command uses the current JVM, restricts source code to Java 22, loads libraries from `lib`, runs `app/Main.java`, and passes the two arguments `Nguyen An` and `10` to the program.

## 10. References

- [JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458) — describes the feature introduced in JDK 22.
- [Java SE 27: The `java` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — launcher syntax, source-file mode, handling of options and arguments, source root, and compilation limitations.
- [Java SE 27: The `javac` Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — releases supported by `--source` and `--release`.
- [Dev.java: Launching Simple Source-Code Programs](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/) — practical guide to running single-file and multi-file programs.
