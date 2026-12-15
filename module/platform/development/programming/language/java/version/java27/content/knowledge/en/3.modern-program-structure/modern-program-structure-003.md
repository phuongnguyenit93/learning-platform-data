# Running Source Files Directly and Determining Scope of Use

Java 27 allows launching a program directly from a `.java` source file using the `java` command itself, without invoking `javac` first. This mode of execution is called **source-file mode**. The launcher compiles the source code and then executes the program on the JVM; therefore, "running directly" still involves a compilation step, only that step is performed automatically by the launcher.

This feature is useful when learning Java, trying out a small idea, running examples, or writing short command-line utilities. Java 27 also supports running programs spanning multiple related source files and compact source file syntax, which became an official feature in Java 25. To use it effectively, you need to understand how to choose the execution mode, how to pass arguments, and the limitations of source-file mode.

## 1. How Does Source-File Mode Work?

Source-file mode was introduced in Java 11 via JEP 330. When the `java` command receives a path to a `.java` file, the launcher recognizes it as a source-code program, invokes the compiler to compile the code, and then launches the class containing a suitable `main` method. According to the JDK 27 documentation, the effect is equivalent to compiling into memory and then running those compiled classes.

```mermaid
flowchart LR
    A[Source file .java] --> B[Java launcher]
    B --> C[Compile source]
    C --> D[Load compiled classes]
    D --> E[Run on JVM]
    E --> F[Program output]
```

For example, create the file `Hello.java`:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, Java 27!");
    }
}
```

Run directly from the directory containing the file:

```bash
java Hello.java
```

The launcher compiles and runs the program automatically. You do not need to run `javac` and `java` separately, nor do you need to specify an output directory for intermediate class files.

## 2. Invoking the Launcher and Passing Arguments

General syntax:

```text
java [launcher options] <source-file> [program arguments...]
```

If the first non-option argument is a path to an existing file with the `.java` extension, the launcher selects source-file mode. You can explicitly specify the language version using `--source`:

```bash
java --source 27 Hello.java
```

`--source 27` requests compilation at the Java 27 language level and restricts usable public APIs to the JDK 27 API surface. This option does not install JDK 27 and does not turn an older runtime into a 27 runtime; the `java` command being run still determines the JVM executing the program. Accepted version values vary by JDK release; JDK 27 supports 27 along with certain still-maintained earlier versions.

If the filename does not have a `.java` extension, you must explicitly specify `--source` so the launcher knows to treat the file as Java source code:

```bash
java --source 27 greeting-script
```

Example of passing arguments to the program. Modify `Hello.java` to:

```java
public class Hello {
    public static void main(String[] args) {
        String name = args.length == 0 ? "Java" : args[0];
        System.out.println("Hello, " + name + "!");
    }
}
```

Run:

```bash
java Hello.java Phuong
```

The string `Phuong` appears after the source filename, so it is passed into `main` as an element of `args`. Options intended for the JVM or compilation environment must be placed before the source filename; arguments placed after the file are passed to the program.

## 3. Using Compact Source Files in Java 27

Since Java 25, **Compact Source Files and Instance Main Methods** (JEP 512) has been an official feature, no longer in preview. Java 27 continues to support this feature. Consequently, small programs can omit the explicit class declaration and use an instance `main` method:

```java
void main() {
    IO.println("Hello, Java 27!");
}
```

Save the code above in `Hello.java` and run:

```bash
java Hello.java
```

The compiler treats top-level members in the file as members of an implicitly declared class. This class resides in the unnamed package and has a default constructor. The launcher instantiates an object when it needs to invoke the instance `main`. The implicit class serves only as the program's starting point; that class name cannot be referenced from other source code.

Key points to remember:

- You can declare methods and fields directly in the file without wrapping them in a `class`.
- `main` can be an instance method and is not required to be `static` or `public`.
- You can use `void main()` when no parameters are needed; you can also use `void main(String[] args)` to receive command-line arguments.
- `IO.println(...)` and `IO.readln(...)` are the simple console I/O APIs in Java 25 and later; the `IO` class belongs to `java.lang` and is automatically imported.
- Compact syntax suits small programs, learning examples, and standalone utilities. When a program needs multiple data types, namespaces, encapsulation, or reuse across components, you should switch to an explicit class, package, and module structure.

The traditional `main` style remains completely valid:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, Java 27!");
    }
}
```

Java 25 expanded the launch method lookup rules to support `main` forms with or without parameters, `static` or instance, with appropriate access levels. For regular classes, you should keep `public static void main(String[] args)` when clear compatibility with older Java tools and environments is required. Compact source files and the new `main` forms require a JDK supporting Java 25 or later.

## 4. Running Programs Comprising Multiple Source Files

Since Java 22, JEP 458 extended the launcher to run programs supplied across multiple source files. When running a source file, the launcher determines the **source root** based on the package of the launched class. That root directory is used as the source path; other `.java` files in the directory tree are located and compiled as needed to resolve types referenced by the program.

Example directory structure:

```text
project/
└── src/
    └── com/
        └── example/
            ├── App.java
            └── Greeting.java
```

`App.java`:

```java
package com.example;

public class App {
    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
```

`Greeting.java`:

```java
package com.example;

public class Greeting {
    static String message() {
        return "Hello from another source file";
    }
}
```

From the `project` directory, run:

```bash
java src/com/example/App.java
```

Because `App.java` declares the `com.example` package and resides in `src/com/example`, the launcher infers `src` as the source root. When compiling `App`, the launcher can find and compile `Greeting.java` because the `App` class uses `Greeting`. You do not need to list every source file on the command line.

For compiled libraries outside the source tree, pass the class path before the source file:

```bash
java --class-path "lib/*" src/com/example/App.java
```

If the program uses modules, a `module-info.java` placed at the source root defines the module containing the classes compiled from that source tree. Dependent modules can be passed via `--module-path`. If there is no `module-info.java`, classes are compiled in the unnamed module.

## 5. Commonly Used Options

| Option | Purpose When Running Source-File Mode |
|---|---|
| `--source 27` | Selects the Java 27 language and API level for compilation |
| `--class-path` or `-cp` | Provides directories or JARs containing compiled classes required by the source code |
| `--module-path` or `-p` | Provides dependent modules |
| `--add-modules` | Adds modules to be resolved at launch |
| `--enable-preview` | Enables preview features of the exact running JDK version, if the program actually needs them |

Example combining class path and source-file mode:

```bash
java --class-path "lib/*" --source 27 src/com/example/App.java input.txt
```

In this example, `lib/*` serves compilation and library loading; `input.txt` is an argument to the program. On Windows, the separator between class path entries is a semicolon (`;`); on Linux and macOS, it is a colon (`:`). The wildcard syntax `lib/*` tells the launcher to include JARs in the `lib` directory on the class path.

## 6. Distinguishing Java Launch Modes

The following command forms all use the `java` launcher, but select different inputs and workflows:

| Execution Mode | Input | When to Use |
|---|---|---|
| `java Hello.java` | Source file | Quick runs of examples or small programs; the launcher compiles automatically |
| `javac --release 27 -d out Hello.java` then `java -cp out Hello` | Explicitly compiled class files | When you need control over compiler output, warnings, annotation processing, or build workflows |
| `java -jar app.jar` | JAR declaring `Main-Class` | Running an application packaged for distribution |
| `java -m module.name/com.example.App` | Compiled module | Running an application organized under the Java Platform Module System |

Source-file mode is a convenient way to launch programs. It does not replace a project's build process. For packaged applications, the launcher typically runs class files, JARs, or modules according to how the application is deployed.

## 7. Limitations and Appropriate Scope of Use

Source-file mode can automatically compile required source files in the source tree, but it does not perform all the tasks of Maven, Gradle, or an equivalent build system. Important limitations include:

- **Annotation processing is disabled:** source-file mode behaves as if `-proc:none` is enabled. Workflows requiring annotation processors, such as compile-time code generation, must use an explicit compilation/build process.
- **Does not accept all `javac` options:** the launcher forwards certain compilation-environment options such as class path, module path, and preview; there is no general mechanism to pass compiler options like `-processor` or `-Werror`.
- **Does not automatically manage dependencies from artifact repositories:** external libraries must already be present and declared via class path or module path. The launcher does not replace Maven/Gradle for downloading, locking versions, and validating dependency trees.
- **Source scope tied to the source root:** the launcher locates required source files within the source tree inferred from the package. A multi-module project, multiple source sets, auto-generated source code, or resource processing pipelines typically require a build tool.
- **Requires an environment with a compiler:** the launcher must be capable of compiling source code. A minimal runtime image built without the compiler component may not be able to run source-file mode.
- **Possible class collisions:** if the class path already contains a class with the same name as the class selected to run from the source file, launching may fail.

| Need | Suitable Approach |
|---|---|
| Learning syntax, demonstrating an API, or testing a snippet | Source-file mode |
| Writing a Java script or small command-line utility | Source-file mode, optionally combined with `--source` and command-line arguments |
| Trying a small program with a few source classes in the same package | Source-file mode with a properly package-organized source tree |
| Code generation with annotation processors | Explicit compilation or Maven/Gradle |
| Applications with many libraries, tests, resources, and multi-step builds | Maven or Gradle |
| Distributing stable applications to deployment environments | Explicitly built and tested JAR, module, or runtime image |

## 8. Practice and Verification Workflow

When running a source file, you can verify in the following order:

1. Confirm the JDK in use with `java --version`.
2. Check that the source file has the `.java` extension; if not, add `--source 27`.
3. Verify the package and file location so the source root is inferred correctly.
4. Confirm the file has a launchable `main` method; for compact source files, use Java 25+ compact source file syntax.
5. Add `--class-path` or `--module-path` before the filename if external libraries are used.
6. Place program arguments after the source filename.
7. If an error occurs, distinguish between compilation errors, missing dependency errors, and JVM runtime errors.

Quick check example:

```bash
java --version
java --source 27 Hello.java Phuong
```

If the program needs repeatable CI builds, automated test execution, packaging, annotation processor control, or multi-environment deployment, switch to Maven/Gradle and specify the target JDK version. For those needs, explicit compilation provides clearer control over outputs and artifact creation steps.

## 9. Official References

- [The `java` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — launcher syntax, source-file mode, compilation options, and source tree handling.
- [JEP 330: Launch Single-File Source-Code Programs](https://openjdk.org/jeps/330) — introduced source-file mode in JDK 11.
- [JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458) — extended the launcher to locate and compile dependent source files in JDK 22.
- [Compact Source Files and Instance Main Methods — Java SE 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — compact source file syntax, instance `main`, and the `java.lang.IO` API, official features since Java 25.
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — status of language changes across Java releases.
