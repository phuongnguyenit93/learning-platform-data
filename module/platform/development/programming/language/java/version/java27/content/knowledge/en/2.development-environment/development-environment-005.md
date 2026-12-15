# Compiling and Running Java Programs from the Command Line

The command line helps you clearly understand step by step how a Java program is compiled, loaded, and executed. With JDK 27, the primary tools for this workflow are **javac** (the compiler), **java** (the application launcher), and **jar** (the packaging tool).

This article uses the current syntax and tools of JDK 27. The examples use the familiar entry-point method form `public static void main(String[] args)`, which remains supported in Java 27.

## 1. Understanding the Compilation and Execution Workflow

Java source code typically resides in files with the `.java` extension. The `javac` compiler translates source code into bytecode and writes the output to `.class` files. When running the application, the `java` command launches the Java Virtual Machine (JVM), loads the required classes, and executes the program.

Basic workflow:

~~~text
Main.java
   |
   | javac
   v
Main.class (bytecode)
   |
   | java
   v
JVM executes the program
~~~

The three tools serve distinct roles:

| Tool | Role | When to Use |
|---|---|---|
| `javac` | Compiles `.java` source code into `.class` bytecode | When you want explicit control over the compilation step and output directory |
| `java` | Launches a compiled class, JAR application, module, or source code in source-file mode | When you want to execute the application |
| `jar` | Creates, lists, updates, or extracts JAR files | When you want to package classes and resources for distribution |

These tools are provided by the **JDK**. Therefore, to both compile and run programs, use a JDK installation that contains both `javac` and `java`.

## 2. Checking the Active JDK

Open Terminal, Command Prompt, or PowerShell and run:

~~~shell
java --version
javac --version
~~~

If using JDK 27, both commands should show version 27. The two commands may return different versions if the machine has multiple JDKs installed and the `PATH` environment variable points to different directories. Check both to ensure the compiler and launcher belong to the intended JDK.

You can check the command paths found by the operating system:

**Windows PowerShell**

~~~powershell
Get-Command java
Get-Command javac
~~~

**Windows Command Prompt**

~~~bat
where.exe java
where.exe javac
~~~

**Linux or macOS**

~~~shell
command -v java
command -v javac
~~~

If `java` runs but `javac` is not recognized, check whether a JDK is installed on the machine and whether `PATH` points to the `bin` directory of the right JDK. The `JAVA_HOME` variable, if configured, should point to the JDK root directory; `PATH` must contain the `bin` directory inside that folder. After changing environment variables, open a new Terminal window and verify again.

## 3. Compiling and Running a Program

### 3.1. Creating the Directory Structure and Source Code

Create a project directory with the following structure:

~~~text
java-cli-demo/
├── src/
│   └── hello/
│       ├── Greeter.java
│       └── Main.java
└── out/
~~~

The `src` directory holds source code. The `out` directory will hold bytecode files after compilation. The folder name `hello` corresponds to the `hello` package declared in the source code.

Contents of `src/hello/Greeter.java`:

~~~java
package hello;

public class Greeter {
    public String greet(String name) {
        return "Hello, " + name + "!";
    }
}
~~~

Contents of `src/hello/Main.java`:

~~~java
package hello;

import java.util.Arrays;

public class Main {
    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "Java 27";

        Greeter greeter = new Greeter();
        System.out.println(greeter.greet(name));
        System.out.println("Arguments: " + Arrays.toString(args));
    }
}
~~~

The `Main` class is the entry point of the example. The program takes the first command-line argument as the recipient's name for the greeting; if no argument is given, the program uses a default value.

### 3.2. Compiling with javac

From the `java-cli-demo` root directory, run:

~~~shell
javac --release 27 -encoding UTF-8 -d out src/hello/Greeter.java src/hello/Main.java
~~~

Meaning of each part:

- `javac`: invokes the Java compiler.
- `--release 27`: compiles against the language rules, bytecode format, and API set of Java SE 27.
- `-encoding UTF-8`: specifies the source file encoding, ensuring Unicode/Vietnamese characters in strings are read consistently.
- `-d out`: writes `.class` files into the `out` directory. The compiler creates this directory automatically if it does not exist.
- The final two paths are the source files to compile. You can pass multiple files in one command; the compiler processes them together and resolves dependencies among declarations across those files.

After successful compilation, the output structure looks like:

~~~text
out/
└── hello/
    ├── Greeter.class
    └── Main.class
~~~

The package structure is preserved beneath the output directory. Using a separate output directory keeps source code and bytecode from being mixed together.

**Why use `--release`?**

When compiling for a specific Java version, `--release N` simultaneously sets the language level, target bytecode version, and permitted API set for that version. The example above uses `--release 27` for Java 27. If the application needs to run on an older version, choose an `N` supported by your current compiler and test the application on the actual target runtime version.

Do not set only the language level and bytecode level separately and assume the program will not call newer APIs. `--release` also restricts APIs to the selected version.

### 3.3. Running the Compiled Class with java

After successful compilation, run:

~~~shell
java -cp out hello.Main Phuong 27
~~~

Output:

~~~text
Hello, Phuong!
Arguments: [Phuong, 27]
~~~

Explanation:

- `java` starts the JVM and the application.
- `-cp out` (written in full as `--class-path out`) adds the `out` directory to the class path so the JVM can find compiled classes.
- `hello.Main` is the fully qualified class name, consisting of the package and class name. When running by class name, do not append the `.class` extension and do not replace package dots with slashes.
- The values `Phuong` and `27` follow the class name, so they are passed into the `args` array of the `main` method.

When the class path is omitted, Java may use an environment default. In learning and automation commands, explicitly specify the class path so results do not depend on hidden machine configuration.

## 4. Running Source Files Directly with Source-File Mode

For small programs, the Java launcher can compile and run source code in a single command without invoking `javac` separately:

~~~shell
java src/hello/Main.java Phuong 27
~~~

You can explicitly specify the language and API version using the `--source` option:

~~~shell
java --source 27 src/hello/Main.java Phuong 27
~~~

In this mode, the launcher compiles the source code in memory and executes the first matching class in the source file. Arguments placed after the source file path are passed to the program. With a standard package directory structure, the launcher can also locate and compile other source files needed by the program. The ability to launch multi-file source programs was added in JDK 22 and continues in JDK 27.

Source-file mode is useful for quick experiments, learning syntax, or running small utilities. When you need to retain `.class` files, have full control over compiler options, run annotation processors, or produce packageable output, use the `javac` followed by `java` workflow from the previous section.

## 5. Working with Multiple Files and Libraries

### 5.1. Compiling Multiple Source Files

When a program consists of multiple classes, you can list the source files to compile in the same command:

~~~shell
javac --release 27 -encoding UTF-8 -d out src/hello/Greeter.java src/hello/Main.java
~~~

If one class references another, make sure the compiler can find the corresponding declaration. For small projects, passing the relevant source files directly is usually easiest to understand. For larger source trees, you can use `--source-path` to specify where to search for additional source files.

### 5.2. Using the Class Path for Libraries

An application may depend on external libraries provided as JAR files. During compilation, use `-cp` or `--class-path` to specify where to locate required classes and annotation processors.

For example, if the `lib` directory contains JAR libraries:

~~~shell
javac --release 27 -cp "lib/*" -d out src/hello/Greeter.java src/hello/Main.java
~~~

When running, you must provide both the directory containing application classes and the required libraries.

The separator between class path entries depends on the operating system:

| Operating System | Separator | Example Application Run |
|---|---|---|
| Windows | Semicolon `;` | `java -cp "out;lib/*" hello.Main Phuong` |
| Linux and macOS | Colon `:` | `java -cp "out:lib/*" hello.Main Phuong` |

The `*` character in `lib/*` allows the Java launcher to find JARs inside the `lib` directory. Enclose the entire class path in double quotes to prevent the shell from interpreting special characters unexpectedly.

The class path is used to locate classes and libraries not organized into modules. If a library or application uses the Java Platform Module System, configure the module path instead of treating every library as a class path entry.

## 6. Packaging and Running a JAR Application

When distributing a program as a JAR file, first compile the source files into `out`. For a standard executable JAR, create a manifest file with the following content and save it as `manifest.mf` in the project root directory:

~~~text
Main-Class: hello.Main

~~~

The `Main-Class` attribute declares the entry-point class. Then create the JAR with:

~~~shell
jar --create --file app.jar --manifest manifest.mf -C out .
~~~

Meaning:

- `--create`: creates a new archive file.
- `--file app.jar`: names the output file `app.jar`.
- `--manifest manifest.mf`: includes manifest metadata, including the entry-point class.
- `-C out .`: changes into the `out` directory and archives its contents into the JAR, preserving the package structure.

Run the application:

~~~shell
java -jar app.jar Phuong
~~~

You can list the contents of the JAR with:

~~~shell
jar --list --file app.jar
~~~

The `-jar` option requires the JAR to specify the main class in its manifest. When running this way, other class path settings on the command line are ignored. If the application requires external libraries, package or configure dependency paths appropriately during distribution; do not assume that creating a JAR from `out` alone automatically includes all libraries.

## 7. Running Applications Using Java Modules

For applications using the Java Platform Module System, the source tree typically includes a `module-info.java` file. Example structure:

~~~text
modular-demo/
└── src/
    └── hello.app/
        ├── module-info.java
        └── hello/
            └── Main.java
~~~

Contents of `src/hello.app/module-info.java`:

~~~java
module hello.app {
}
~~~

`src/hello.app/hello/Main.java` can use the `Main` class with the familiar entry-point method. Compile the module:

~~~shell
javac --module-source-path src -d out -m hello.app
~~~

Run the module:

~~~shell
java --module-path out -m hello.app/hello.Main
~~~

Here, `--module-source-path` specifies where module source code lives; `--module-path` specifies where to find compiled modules; `-m` selects the module and entry-point class. When an application has multiple interdependent modules, declare module relationships and provide all required modules on the module path.

For programs that do not use modules yet, the class path examples in the previous sections are usually simpler.

## 8. Common javac and java Options

| Option | Purpose |
|---|---|
| `--release 27` | Compiles against Java 27 language rules, bytecode, and APIs |
| `-d out` | Specifies the directory to write `.class` files |
| `-encoding UTF-8` | Specifies the source file character encoding |
| `-cp` or `--class-path` | Specifies where to locate classes and libraries on the class path |
| `-Xlint` | Enables recommended lint warnings to catch issues in source code |
| `--source-path` | Specifies where to search for additional source files during compilation |
| `--module-path` or `-p` | Specifies where to locate modules |
| `--enable-preview` | Allows using preview language features when combined with the appropriate release/source level |

If source code uses a Java 27 preview feature, preview must be enabled at both compilation and runtime. For example:

~~~shell
javac --enable-preview --release 27 -d out src/hello/Main.java
java --enable-preview -cp out hello.Main
~~~

Add this option only when the source code actually uses preview features. For standard Java code, preview does not need to be enabled.

To inspect options supported by the installed JDK, run:

~~~shell
javac --help
java --help
jar --help
~~~

## 9. Troubleshooting Common Errors

| Message or Symptom | Common Cause | Check and Resolution |
|---|---|---|
| `java` or `javac` is not recognized | JDK is not installed, or the JDK's `bin` directory is missing from `PATH` | Check paths with `Get-Command`, `where.exe`, or `command -v`; update JDK configuration and open a new Terminal |
| `javac` and `java` show different versions | The two commands resolve from different installations | Check the path of each command and configure them to use the same JDK |
| `error: file not found` | Source file path does not match the current working directory | Check the working directory and relative path; you can use an absolute path |
| `Could not find or load main class` | Class path does not contain the package root directory, or the launch class name is wrong | If the class is `hello.Main`, the class path must point to the parent directory of `hello`, such as `out`; run using the fully qualified name `hello.Main` |
| `NoClassDefFoundError` or `ClassNotFoundException` | Required class or library is missing at runtime | Add the missing directory or dependency JAR to the class path; if using modules, check the module path and module declarations |
| `UnsupportedClassVersionError` | The runtime in use does not support the bytecode version generated by the compiler | Run with a compatible JDK or recompile with `--release` matching the target runtime |
| Non-ASCII / Vietnamese characters display incorrectly | Source file encoding or Terminal encoding configuration mismatch | Save source files as UTF-8 and compile with `-encoding UTF-8`; check Terminal encoding |
| Entry-point method not found | Selected class has no valid entry point | Check the main class and entry-point method; in the basic examples of this article, use `public static void main(String[] args)` |

Distinguish compilation errors from runtime errors. Syntax errors, type mismatches, or missing declarations typically appear during the `javac` step. Missing libraries, unlocated main classes, or logic errors typically appear only during execution with `java`.

## 10. Recommended Practice Workflow

When working with a Java program from the command line, you can follow this sequence:

1. Open Terminal in the project directory.
2. Run `java --version` and `javac --version` to verify the right JDK.
3. Check source files, package names, and directory structure.
4. Compile with `javac`, specifying `--release`, encoding, and output directory when needed.
5. Once compilation succeeds, run the class with `java` using the appropriate class path or module path.
6. If distribution is needed, build a JAR and verify the manifest as well as library dependencies.
7. When an error occurs, identify whether it happened during compilation, class/library lookup, or execution to choose the right fix.

Source-file mode is a convenient option for quickly running a small program. When a project has multiple files, libraries, modules, packaging workflows, or needs reproducible results across environments, use explicit compilation and execution steps; for larger projects, combine this with a build tool to manage dependencies and the build lifecycle.

## Official References

- [The javac Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [The jar Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html)
- [Launching Simple Source-Code Programs — dev.java](https://dev.java/learn/first-steps/first-java-code/launch-simple-source-code-programs/)
- [Java SE 27 Specifications](https://docs.oracle.com/en/java/javase/27/docs/specs/index.html)
