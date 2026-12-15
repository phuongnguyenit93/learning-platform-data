# Diagnosing Missing Sources, Wrong Packages, Class-Not-Found, and Compilation Errors

## Objectives

Starting in JDK 22, the `java` command can launch a program consisting of multiple Java source files without manually compiling each file beforehand. This feature was introduced by JEP 458 – Launch Multi-File Source-Code Programs and is an official feature as of JDK 22.

When running in source-file mode, the launcher compiles the specified source file along with other source files needed by the program, then loads the compiled classes in memory and invokes the entry point. This mechanism is convenient for examples, small tools, and experimental programs. When an error occurs, you need to identify whether the failure happened during source file lookup, compilation, class loading, or execution.

This lesson focuses on four groups of issues:

- Cannot find the specified source file or a dependent source file.
- Directory paths do not match package declarations.
- Class or library not found at runtime.
- Compilation errors in one or more source files.

Source-file mode rules were finalized in JDK 22 and still apply on modern JDKs. The current documentation used in this lesson is Java SE 27. Enabling preview is not required for the multi-file source launch feature.

At the time of writing (November 25, 2026), JDK 27 is the latest feature release and reached GA on September 15, 2026; JDK 25 is the latest LTS release. Accordingly, current guidance in this lesson is aligned with the Java SE 27 launcher and compiler.

## First, Distinguish Source-File Mode from Class Mode

The following two commands have different meanings:

~~~bash
# Source-file mode: pass the path to a .java file
java src/app/Main.java

# Class mode: pass the fully qualified name of a compiled class
java -cp out app.Main
~~~

In source-file mode, the launcher compiles the source code into memory and then runs the first class declared in the specified source file. In class mode, the launcher looks for the compiled `.class` file by class name and classpath/module path.

The specified source file needs to contain one or more top-level classes; the first class is the one selected by the launcher to run and must have a valid `main` entry point. For broad compatibility across versions, examples in this lesson use the `public static void main(String[] args)` form.

If you accidentally run `java app.Main` when `app/Main.class` is not yet on the classpath, the error usually involves failing to find the main class. That is not a dependent source file lookup error. Check whether the command being used passes a `.java` path or a class name.

You can check which JDK is being used:

~~~bash
java --version
javac --version
~~~

Make sure `java` and `javac` belong to the intended JDK. If the two commands point to different JDK installations, compilation and execution results may not match expectations.

## Sample Directory Structure

The example has three source files belonging to three packages:

~~~text
project/
└── src/
    ├── app/
    │   └── Main.java
    ├── service/
    │   └── OrderService.java
    └── model/
        └── Order.java
~~~

`Main.java`:

~~~java
package app;

import service.OrderService;

public class Main {
    public static void main(String[] args) {
        OrderService service = new OrderService();
        System.out.println(service.summary());
    }
}
~~~

`OrderService.java`:

~~~java
package service;

import model.Order;

public class OrderService {
    public String summary() {
        Order order = new Order(42, "Lan");
        return "Order " + order.id() + " for " + order.customer();
    }
}
~~~

`Order.java`:

~~~java
package model;

public record Order(long id, String customer) {
}
~~~

Run the command from the `project` directory:

~~~bash
java src/app/Main.java
~~~

The launcher determines the package of the launched class to be `app`, from which it infers the source root is `src`. Dependent source files are looked up by package beneath the source root:

- `app.Main` → `src/app/Main.java`
- `service.OrderService` → `src/service/OrderService.java`
- `model.Order` → `src/model/Order.java`

The launcher can automatically locate and compile the required source files in this source tree. There is no need to list each dependent file in the `java` command.

## How to Classify Errors Before Fixing Them

Determine which stage the program stopped at:

| Symptom | Stage | Where to Check |
|---|---|---|
| Cannot open `.java` file or command reports main class not found | Selecting source file / choosing launch mode | Path, current directory, file extension, and command syntax |
| `package ... does not exist`, `cannot find symbol`, `bad source file` | Compilation | Source root, package, file name, dependent files, and classpath |
| `ClassNotFoundException`, `NoClassDefFoundError` | Class loading at runtime | Classpath, module path, external libraries, and class loaders |
| Stack trace from code in `main` | Application execution | Input data and program logic |

Compilation errors occur before `main` is called. Therefore, if the launcher prints compiler errors and exits with a non-zero code, fix the source code or lookup configuration before investigating runtime logic.

## Error 1: Specified Source File Not Found

### Cause

The source-file mode command takes a path to a source file. Relative paths are resolved from the terminal's current working directory. Common cases:

- Standing in a directory other than the project directory.
- Typo in a file name or directory name.
- Wrong uppercase/lowercase letters on a case-sensitive file system.
- Path contains spaces but is not enclosed in quotes.
- Confusing a class name with a source file path.

For example, suppose the structure is:

~~~text
project/
└── src/
    └── app/
        └── Main.java
~~~

If the terminal is in `project`, the correct command is:

~~~bash
java src/app/Main.java
~~~

If the terminal is in `project/src`, the corresponding command is:

~~~bash
java app/Main.java
~~~

If the path contains spaces:

~~~bash
java "source files/app/Main.java"
~~~

### Resolution

1. Check the current directory with `pwd` on Linux/macOS or `Get-Location` in PowerShell.
2. List files to confirm the actual names and locations.
3. Use a relative path from the current directory or an absolute path.
4. Enclose the path in quotes if it contains spaces.
5. Check that the file has a `.java` extension when you want the launcher to automatically select source-file mode.

You can pass `--source` to request source-file mode when a file does not have a `.java` extension:

~~~bash
java --source 27 scripts/run-task
~~~

The version value must be supported by the running JDK. This option also sets the language version and platform APIs used for compilation. For ordinary `.java` files, there is no need to add `--source` unless you need to select a specific version.

## Error 2: Dependent Source File Not Found

### Cause

Source-file mode automatically searches for dependent source files in the source tree whose root is inferred from the launched file's package. The launcher does not arbitrarily scan the entire disk or every directory in the project.

For example, `Main.java` has:

~~~java
package app;

import service.OrderService;
~~~

But `OrderService.java` is located at:

~~~text
project/
└── src/
    ├── app/Main.java
    └── helpers/OrderService.java
~~~

While the package declared in the file is `service`, the launcher searches for sources by package `service` under the source root, namely `src/service/OrderService.java`. The file in `src/helpers` does not match the expected location.

When the imported type cannot be found, the compiler may report:

~~~text
error: package service does not exist
error: cannot find symbol
~~~

### How to Fix

Arrange files according to their package:

~~~text
project/
└── src/
    ├── app/Main.java
    └── service/OrderService.java
~~~

And make sure the top of the file declares the right package:

~~~java
package service;
~~~

If the dependency resides in a compiled library, add the library to the classpath instead of placing it in the source tree:

~~~bash
java --class-path "lib/*" src/app/Main.java
~~~

Compilation-environment options such as `--class-path` or `--module-path` must be placed before the source file on the command line. Arguments after the source file name are passed to the program.

## Error 3: Package Does Not Match Directory

### Rule

The package name describes the corresponding directory path from the source root. For example:

| Declaration in File | Expected Path |
|---|---|
| `package app;` | `src/app/Main.java` |
| `package service;` | `src/service/OrderService.java` |
| `package com.example.model;` | `src/com/example/model/Order.java` |
| No package declared | File sits directly in the source root |

With source-file mode, the source root of the executed file is inferred from its package. If `Main.java` declares `package app;`, the standard location is `src/app/Main.java`; the source root is `src`.

### Incorrect Example

~~~text
project/
└── src/
    ├── Main.java
    └── service/OrderService.java
~~~

Yet `Main.java` declares:

~~~java
package app;
~~~

While the dependent file declares `package service;`. The launched file's location does not match its package, so the inferred source root does not match the intended project structure. Dependent packages may not be found.

### Correct Fix

~~~text
project/
└── src/
    ├── app/
    │   └── Main.java
    └── service/
        └── OrderService.java
~~~

Run from `project`:

~~~bash
java src/app/Main.java
~~~

Note: the launcher does not enforce certain optional JLS file-naming constraints on the specified entry-point source file itself. However, proper package and directory alignment is still necessary for the launcher to infer the source root and find dependent files. For dependent files discovered automatically by the compiler, keep file names and packages consistent.

## Error 4: Class Not Found at Runtime

Not every "class not found" error is a missing source file error. Distinguish compilation errors from class-loading errors at runtime.

### Missing External Library

For example, the program uses a class from a third-party library:

~~~java
import org.apache.commons.lang3.StringUtils;
~~~

If the library is not on the classpath, the compiler may report:

~~~text
error: package org.apache.commons.lang3 does not exist
error: cannot find symbol
~~~

Add the JAR to the classpath before the source file:

~~~bash
java --class-path "lib/commons-lang3.jar" src/app/Main.java
~~~

If there are multiple JARs in the `lib` directory, you can use a wildcard:

~~~bash
java --class-path "lib/*" src/app/Main.java
~~~

On Windows, the separator between multiple classpath entries is a semicolon (`;`); on Linux/macOS it is a colon (`:`).

### `ClassNotFoundException` and `NoClassDefFoundError`

Two common errors:

- `ClassNotFoundException`: usually occurs when the program actively looks up a class using `Class.forName` or a class loader, but the class with the requested name cannot be found.
- `NoClassDefFoundError`: the JVM needs to load a class that the code referenced, but the class definition is unavailable at runtime. A common cause is a missing JAR on the runtime classpath.

If the error occurs after `main` starts running, check the classpath/module path and how classes are loaded. If the error is `package does not exist` or `cannot find symbol` before the program runs, check the compile-time lookup configuration.

### Class Loader Limitations in Source-File Mode

Classes compiled from the source tree are loaded by a dedicated class loader that delegates to the application class loader. Therefore:

- Source code compiled by the launcher can reference classes on the application classpath.
- Classes already on the application classpath cannot reference back to classes declared only in the running source files.
- If the application classpath already contains a class with the same name as the main class run from the source file, that is an error.

If compiled classes and classes from source files need to reference each other in complex ways, compile the entire application into class files and run in class mode.

## Error 5: Compilation Error in a Source File

Source-file mode still performs compilation before running. Syntax or type errors are still caught by the compiler.

Example:

~~~java
package app;

public class Main {
    public static void main(String[] args) {
        int total = "42";
        System.out.println(total);
    }
}
~~~

The compiler will report an incompatible types error because `String` cannot be assigned to `int`.

Common errors:

| Common Message | Cause | How to Fix |
|---|---|---|
| `';' expected` | Missing semicolon or incomplete syntax | Check the indicated line and the line immediately before it |
| `cannot find symbol` | Misspelled variable, method, class, or missing declaration | Check spelling, imports, and dependent source files |
| `package ... does not exist` | Package not found in the source tree or classpath | Check the package path and dependencies |
| `incompatible types` | Incompatible data types | Fix the type or convert explicitly |
| `method ... cannot be applied` | Wrong number or types of arguments | Compare against the method signature |
| `bad source file` | File was found but does not declare the type the compiler is looking for | Check the package and top-level type name |
| `reached end of file while parsing` | Missing brace or unclosed construct | Check pairs of `{}`, `()`, and `[]` |

Do not fix only the first reported line. A single missing brace or erroneous declaration earlier can trigger a cascade of messages.

## Error 6: Selecting the Wrong Source or API Version

You can use `--source N` to choose the language version and platform APIs used by the compiler in source-file mode:

~~~bash
java --source 27 src/app/Main.java
~~~

If the code uses an API available only in a newer version than the selected one, the compiler may report that the method or class cannot be found even though the running JDK has that API. Check the `N` values supported by the current JDK and ensure the required API exists in that version.

If you do not need to pin a source release, you can omit `--source` to use the running JDK's default.

The multi-file execution feature is not a preview feature. Do not add `--enable-preview` just for the launcher to find and compile dependent source files.

## Error 7: Program Requires Annotation Processing or `javac` Options

In source-file mode, annotation processing is disabled as if `-proc:none` were used. The launcher also provides no way to pass every compiler-specific option, such as `-processor` or `-Werror`.

If a project relies on annotation processors to generate sources or classes—such as mapper, metamodel, or data-access code generators—source-file mode may fail to produce the types the program needs.

When annotation processing or full control over compilation options is needed, switch to explicit `javac`:

~~~bash
javac -d out --source-path src src/app/Main.java
~~~

Then run the compiled class:

~~~bash
java -cp out app.Main
~~~

If external libraries are needed:

~~~bash
javac -cp "lib/*" -d out --source-path src src/app/Main.java
java -cp "out;lib/*" app.Main
~~~

The second command above uses a semicolon following Windows classpath syntax. On Linux/macOS, replace it with a colon:

~~~bash
java -cp "out:lib/*" app.Main
~~~

This approach is also useful when you need to retain `.class` files, specify an output directory, enable lint, enable annotation processors, or inspect the compilation process precisely.

## Error 8: Modules and Module Path

If the source root contains `module-info.java`, the launcher uses that module declaration to compile the source files in the source tree into a named module. If there is no `module-info.java`, they are compiled in an unnamed module.

When using a library that is a named module, you must place that module on the module path and ensure the application module reads the required module:

~~~bash
java --module-path "mods" src/app/Main.java
~~~

This is only a skeleton command form; the module descriptor, module name, and `requires` relationships must be declared properly. If the application does not need the module system, keep the entire source tree in the unnamed module and use the classpath for classpath libraries.

Common signs of a misconfigured module are that a module cannot be found, a package is not exported, or a module does not read the module containing the referenced type. In this case, check `module-info.java`, module names, `requires`, `exports`, and `--module-path`.

## Option and Argument Ordering Rules

In source-file mode, options related to the compilation environment must be placed before the source file name:

~~~bash
java --class-path "lib/*" src/app/Main.java input.txt
~~~

Here:

- `--class-path "lib/*"` is a launcher option, applied to compilation and the runtime environment.
- `src/app/Main.java` is the source file compiled and executed.
- `input.txt` is an argument passed into the program.

If you place an option after the source file name, the launcher treats it as an application argument, not a compilation option.

Source-file mode does not support passing every compiler option. If you need `-processor`, `-Werror`, or advanced `javac` configuration, compile explicitly using `javac`.

## Step-by-Step Diagnostic Workflow

When a multi-file program fails to run, you can follow this sequence:

1. **Verify the JDK:** run `java --version` and `javac --version`; verify both belong to the intended JDK.
2. **Verify the launch mode:** use a `.java` path to run in source-file mode; use a class name only when already compiled.
3. **Verify the main file:** check the source file path from the terminal's current directory.
4. **Verify packages:** compare package declarations against the directory structure and source root.
5. **Verify source dependencies:** ensure dependent `.java` files reside inside the inferred source tree.
6. **Verify libraries:** add JARs to `--class-path` or modules to `--module-path` before the source file.
7. **Read compiler errors:** resolve `package does not exist`, `cannot find symbol`, type errors, and syntax errors first.
8. **Check runtime lookup:** if compilation passed but class loading failed, check classpath, module path, reflection, and class loaders.
9. **Switch to `javac` when needed:** use `javac -d out --source-path src ...` if annotation processing or full compiler options are required.

## When to Use Source-File Mode vs. Explicit Compilation?

| Situation | Appropriate Approach |
|---|---|
| Small example with a few source files in one source tree | `java path/to/Main.java` |
| Want to quickly test a change without keeping class outputs | Source-file mode |
| Project using annotation processors | `javac` or a build tool |
| Need `-Werror`, lint, or detailed compiler options | `javac` |
| Need control over class output and artifact packaging | `javac -d ...` and build tools |
| Application with multiple modules or complex build workflows | Module-aware compilation or a build tool |
| Class on the classpath needs to reference back to application classes | Compile the entire application and run in class mode |

Source-file mode is a convenient way to run and test multi-file programs. When a workflow requires build reproducibility, annotation processing, packaging, or output control, explicit compilation remains the right choice.

## References

- [JEP 458 – Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458)
- [The java Command – Java SE 27, Source-File Mode](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [The javac Command – Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [Launching a Multi-File Program – dev.java](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/)
