# Compiling and Running Java Programs Manually via the Command Line

When working with Java, an IDE often helps create project structures, compile source code, and run programs with a single button click. Behind those actions, however, are still the JDK command-line tools. Understanding how to invoke these tools helps you grasp how a program goes from source files to running on the JVM, inspect your Java environment yourself, and troubleshoot errors reported by an IDE or build tool.

The basic workflow has three parts:

```text
.java source file
       |
       | javac
       v
.class bytecode file
       |
       | java
       v
JVM loads and executes the program
```

`javac` is the compiler bundled with the JDK. It reads Java source code and produces bytecode in `.class` files. The `java` command launches the JVM, loads the class containing the `main` method, and begins executing the program. These two commands are typically used separately: compile first, then run the compiled output.

## 1. Preparing the JDK and Checking the Environment

You need to install a **JDK (Java Development Kit)** to compile programs. The JDK provides the Java runtime launcher along with development tools such as `javac` and `jar`. The JVM is the component that executes bytecode; the Java standard library provides classes your program can use.

A machine that only has a Java runtime environment can execute already-compiled applications, but it may not have `javac`. Therefore, when learning to compile manually, verify that you are using a JDK.

Open Terminal, PowerShell, or Command Prompt and run:

```shell
java -version
javac -version
```

The first command displays the Java runtime version. The second displays the compiler version. Both commands must succeed. If `java` returns a result but `javac` reports command not found, double-check the installed JDK package and executable paths.

### `JAVA_HOME` and `PATH`

Two common environment variables serve different roles:

- `JAVA_HOME` points to the JDK root directory, such as the JDK installation folder on your machine. This value does not end with the `bin` directory.
- `PATH` contains directories the operating system searches when you type a command. Adding the JDK's `bin` directory to `PATH` enables the Terminal to find `java`, `javac`, and `jar`.

Example temporary setup in PowerShell, replacing the sample path with your actual JDK directory:

```powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-21'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
```

Example in a shell on Linux or macOS:

```shell
export JAVA_HOME=/path/to/jdk
export PATH="$JAVA_HOME/bin:$PATH"
```

The commands above only modify the environment of the current Terminal window. To persist configuration across new windows, update the environment variables in your operating system settings or the corresponding shell configuration file. After changing them, open a new Terminal and run both version-check commands again.

If your machine has multiple JDKs installed, check the exact executables your Terminal selects. In PowerShell you can use:

```powershell
Get-Command java, javac | Select-Object Name, Source
```

In Windows Command Prompt:

```bat
where java
where javac
```

On Linux or macOS:

```shell
command -v java
command -v javac
```

If `java` and `javac` come from two different JDK directories, reorder `PATH` so both commands use the same toolkit suited to the project.

## 2. Creating and Compiling Your First Java Program

First, create a working directory. In this example, source code lives in `src`, while compilation outputs live in `out`:

```text
hello-java/
├── src/
│   └── Hello.java
└── out/
```

Open a Terminal in the `hello-java` directory. Create both directories if they do not already exist.

PowerShell:

```powershell
New-Item -ItemType Directory -Force src, out | Out-Null
```

Linux or macOS:

```shell
mkdir -p src out
```

Create the file `src/Hello.java` with the following contents:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Xin chào Java!");
    }
}
```

The file is named `Hello.java` because the top-level public class is named `Hello`. In Java, the filename must match the name of that public class exactly, including uppercase and lowercase letters.

The `main` method is the familiar starting point of a standalone Java application:

```java
public static void main(String[] args)
```

- `public`: the JVM can access this method to start the program.
- `static`: the JVM invokes the method without creating an instance of the `Hello` class.
- `void`: the method does not return a value.
- `String[] args`: an array containing command-line arguments passed to the program.

### Compiling with `javac`

From the root `hello-java` directory, run:

```shell
javac -encoding UTF-8 -d out src/Hello.java
```

Meaning of the components:

- `javac`: invokes the Java compiler.
- `-encoding UTF-8`: reads the source file using UTF-8 encoding. This option is useful when the source code contains Vietnamese or non-ASCII characters.
- `-d out`: places the generated `.class` files in the `out` directory.
- `src/Hello.java`: path to the source file to compile.

If compilation succeeds, `javac` normally prints no output. Checking the `out` directory, you will see:

```text
out/
└── Hello.class
```

`Hello.class` contains bytecode that the JVM can load. It is not Java source code meant to be edited directly.

### Running with `java`

Remaining in the `hello-java` directory, run:

```shell
java -cp out Hello
```

Output:

```text
Xin chào Java!
```

Here:

- `java` launches the Java runtime environment.
- `-cp out` puts the `out` directory on the classpath so the JVM finds compiled classes.
- `Hello` is the name of the class to launch.

The class name passed to `java` does not have the `.class` extension, nor is it the path `out/Hello.class`. The JVM finds the class based on its class name and the classpath.

When you modify `Hello.java`, you must recompile before running so the program uses the new bytecode. If compilation fails while the `out` directory still holds `.class` files from a previous run, a subsequent run command might accidentally execute the old version. When you need to verify cleanly, delete or recreate the output directory and recompile.

## 3. Compiling and Running a Class with a Package Declaration

In real-world applications, classes are typically placed in packages to organize code and avoid name collisions. The package declaration at the top of a file determines the class's fully qualified name.

Create the file `src/com/example/app/Main.java`:

```java
package com.example.app;

public class Main {
    public static void main(String[] args) {
        System.out.println("The program is in package com.example.app");
    }
}
```

Corresponding source directory structure:

```text
src/
└── com/
    └── example/
        └── app/
            └── Main.java
```

From the project root directory, compile:

```shell
javac -encoding UTF-8 -d out src/com/example/app/Main.java
```

After compiling, the output structure is:

```text
out/
└── com/
    └── example/
        └── app/
            └── Main.class
```

The `-d out` option tells the compiler to create the package directory structure inside `out`. When running, use the fully qualified class name, consisting of the package and class name:

```shell
java -cp out com.example.app.Main
```

The classpath must point to the **root directory of the package tree**, which is `out`, rather than pointing directly to `out/com/example/app`. The JVM combines the fully qualified name `com.example.app.Main` with the classpath to locate `com/example/app/Main.class`.

## 4. Compiling Multiple Interdependent Classes

A program usually consists of multiple classes. When one class uses another, the compiler must be able to find the source code or bytecode of the referenced class.

Suppose the application has the following three classes.

File `src/com/example/model/User.java`:

```java
package com.example.model;

public class User {
    private final String name;

    public User(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
```

File `src/com/example/service/GreetingService.java`:

```java
package com.example.service;

import com.example.model.User;

public class GreetingService {
    public String greet(User user) {
        return "Hello, " + user.getName() + "!";
    }
}
```

File `src/com/example/app/Main.java`:

```java
package com.example.app;

import com.example.model.User;
import com.example.service.GreetingService;

public class Main {
    public static void main(String[] args) {
        User user = new User("Lan");
        GreetingService service = new GreetingService();
        System.out.println(service.greet(user));
    }
}
```

### Method 1: Listing the Source Files

You can pass all files to be compiled in a single command:

```shell
javac -encoding UTF-8 -d out \
  src/com/example/model/User.java \
  src/com/example/service/GreetingService.java \
  src/com/example/app/Main.java
```

The `\` at the end of a line is line continuation in Linux/macOS shells. In PowerShell, you can write the command on one line or use the backtick character for line continuation. Passing all three paths on a single line works in both environments:

```shell
javac -encoding UTF-8 -d out src/com/example/model/User.java src/com/example/service/GreetingService.java src/com/example/app/Main.java
```

Run the main class:

```shell
java -cp out com.example.app.Main
```

Output:

```text
Hello, Lan!
```

### Method 2: Declaring Where to Find Source Code with `-sourcepath`

When a project has many files, you can specify the source root directory so `javac` can locate required dependent classes:

```shell
javac -encoding UTF-8 -sourcepath src -d out src/com/example/app/Main.java
```

`-sourcepath src` tells the compiler that source code is organized under the `src` directory. When compiling `Main.java`, `javac` can locate `User.java` and `GreetingService.java` according to their respective packages.

`-sourcepath` only indicates where to look for **source code**. It does not replace the classpath used to find compiled classes or JAR libraries. When a project uses external libraries, you still need to configure the appropriate classpath.

## 5. Understanding and Using the Classpath

The classpath is a list of locations where the compiler or JVM searches for classes and resources. An entry on the classpath is typically:

- A root directory containing package folders and `.class` files.
- A JAR file containing compiled classes and resources.

The `-cp` option (short for `-classpath`) specifies the classpath for a single compilation or execution run. This is an explicit way to declare each command's dependencies.

### Using a JAR During Compilation

Suppose an external library is located at `lib/example-library.jar` and your source code calls classes in that library. Add the JAR to the classpath when compiling:

```shell
javac -encoding UTF-8 -cp "lib/example-library.jar" -d out src/com/example/app/Main.java
```

If the application also has internal source files in `src`, you can combine `-sourcepath`:

```shell
javac -encoding UTF-8 -sourcepath src -cp "lib/example-library.jar" -d out src/com/example/app/Main.java
```

### Using a JAR at Runtime

The JVM also needs to find the library at runtime. The runtime classpath must include the directory containing the application's bytecode as well as the JARs used by the application.

On Windows, the separator between classpath entries is a semicolon `;`:

```powershell
java -cp "out;lib/example-library.jar" com.example.app.Main
```

On Linux and macOS, the separator is a colon `:`:

```shell
java -cp "out:lib/example-library.jar" com.example.app.Main
```

If there are multiple JARs in a directory, Java supports the wildcard `*` to include all JARs directly inside that directory on the classpath:

Windows:

```powershell
java -cp "out;lib/*" com.example.app.Main
```

Linux or macOS:

```shell
java -cp "out:lib/*" com.example.app.Main
```

The `*` character here applies to JAR files directly inside `lib` and does not automatically search subdirectories.

When specifying `-cp`, declare all required locations for that command explicitly. Avoid relying on a hard-to-control global `CLASSPATH` environment variable, as it can make a program work on one machine while failing on another.

## 6. Useful `javac` Options

The following options commonly appear in compilation commands:

| Option | Purpose |
|---|---|
| `-d <dir>` | Places `.class` files into the output directory. |
| `-cp <path>` | Declares where to find compiled classes and libraries. |
| `-sourcepath <path>` | Declares where to find dependent source files. |
| `-encoding UTF-8` | Selects the character encoding used to read source code. |
| `-Xlint:all` | Asks the compiler to display additional common warnings. |
| `--release <version>` | Compiles for the target Java version, including that version's API boundaries. |

For example, if you are using a newer JDK but want to generate bytecode and only use Java 17 APIs:

```shell
javac --release 17 -encoding UTF-8 -Xlint:all -d out src/com/example/app/Main.java
```

The `--release` option has been available since JDK 9. The target version must be supported by the JDK in use. Choosing the target version must also align with dependent libraries and the deployment environment.

## 7. Packaging Compiled Classes into a Runnable JAR

Once you have `.class` files, you can use the JDK's `jar` tool to package them. With the example having main class `com.example.app.Main`, run the following command from the project directory:

```shell
jar --create --file app.jar --main-class com.example.app.Main -C out .
```

Meaning:

- `--create`: creates a new JAR file.
- `--file app.jar`: names the output file `app.jar`.
- `--main-class com.example.app.Main`: declares the main class in the JAR's manifest.
- `-C out .`: changes to the `out` directory and adds its contents to the JAR.

Run the application:

```shell
java -jar app.jar
```

When using `-jar`, the JVM reads the main class from the JAR's manifest. A standard JAR only contains what you packaged into it; the command above does not automatically bundle external libraries inside the JAR. If the application depends on other JARs, you need to package dependencies appropriately or declare dependency paths in the manifest. This is one of the tasks build tools commonly automate.

## 8. Running a Source File Directly with `java`

Since Java 11, the `java` command supports a mode to directly launch a single source file:

```shell
java src/Hello.java
```

In this mode, you do not need to invoke `javac` separately for a simple example. The `java` command compiles and runs the program from the source file in one operation. This is a quick way to test a standalone snippet.

However, when you need to observe the compilation step clearly, produce a bytecode output directory, organize packages, manage multiple source files, or configure dependencies, use the `javac` then `java` workflow described in the previous sections. Source-file launch mode does not remove requirements around JDK versions, packages, and libraries used by the program.

## 9. Reading Common Errors

When compiling or running a program, identify which step produced the error. Errors from `javac` usually relate to source code, source paths, or compile-time dependencies. Errors from `java` usually relate to the classpath, main class, bytecode version, or runtime dependencies.

| Message or Symptom | Common Cause | What to Check |
|---|---|---|
| `javac` is not recognized as a command | JDK is not installed or the JDK's `bin` directory is missing from `PATH`. | Check JDK, `JAVA_HOME`, `PATH`, and re-run `javac -version`. |
| `error: file not found` | Incorrect source file path or Terminal is in a different directory. | Run commands from the project directory and check relative paths. |
| `class ... is public, should be declared in a file named ...` | Filename does not match the public class name. | Rename the file or class so they match exactly. |
| `cannot find symbol` or `package ... does not exist` | Missing source file, missing library, or incorrect classpath. | Check imports, list of compiled files, `-sourcepath`, and `-cp`. |
| `Could not find or load main class` | JVM cannot find the class to run. | Check classpath, fully qualified class name, and output directory structure. |
| `NoClassDefFoundError` | A required class is missing from the runtime classpath, or the class failed initialization due to an earlier error. | Check the runtime classpath and the root cause in the stack trace. |
| `Main method not found` | Invoked class lacks a launch method with a matching signature. | Check `public static void main(String[] args)` and the class name being run. |
| `UnsupportedClassVersionError` | Running runtime does not support the compiled bytecode version. | Use a compatible JDK/runtime or compile with an appropriate `--release`. |
| Vietnamese characters display incorrectly | Source file or Terminal is using mismatched character encodings. | Save files as UTF-8, compile with `-encoding UTF-8`, and check Terminal configuration. |

A few principles help locate errors faster:

1. Read the first error message and its indicated line number. Later errors are sometimes just consequences of the first one.
2. Check the current directory before editing source code. Relative paths are resolved from the Terminal's current working directory.
3. Distinguish between compile-time classpath and runtime classpath. A JAR might have been visible to `javac` yet missing in the `java` command.
4. Check the versions of both `java` and `javac` when encountering bytecode compatibility errors.
5. If you suspect old bytecode is running, delete the output directory, recompile, and run again.

## 10. Good Habits When Working from the Command Line

- **Run commands from the project root directory.** Paths like `src/...`, `out`, and `lib/...` then retain consistent meanings.
- **Separate source code from compilation outputs.** Keep source code in `src` and bytecode in `out` or `build` for easier inspection and cleaning.
- **Recompile after editing source code.** The `java` command executes existing bytecode; it does not automatically detect `.java` modifications when running via `java -cp ... ClassName`.
- **Keep the classpath explicit.** Clearly state the output directory and required libraries in commands so others can reproduce how to run it.
- **Align Java versions.** The JDK version used for compiling must match or be compatible with the runtime version where the program runs.
- **Do not treat `.class` files as source code.** When behavior needs changing, edit `.java` files and recompile.
- **Do not commit compilation outputs to version control without a specific reason.** The `out` directory is typically reproducible from source code and can be excluded from Git.
- **Wrap paths containing spaces in quotes.** For example: `javac -d "build output" src/Hello.java`.

## 11. Connection to Build Tools

Invoking `javac`, `java`, and `jar` manually helps you understand the fundamental steps a Java project must perform. When a project has only a few classes, manual commands may suffice. As the number of classes, libraries, environments, and tasks grows, remembering and manually running each command becomes hard to maintain.

Build tools such as Gradle or Maven automate these tasks. Depending on project configuration, a build tool can:

- Identify source and resource directories.
- Discover classes needing compilation and their dependency order.
- Download and place libraries onto the classpath.
- Select Java versions or bytecode compatibility settings.
- Create output directories, JARs, or other distribution packages.
- Run tests and report results.

When a build tool reports a compilation error, knowledge of `javac`, classpath, packages, and bytecode helps you tell whether the issue lies in source code or build configuration. When an application runs inside an IDE but fails from the Terminal, re-check the launch command, working directory, classpath, and Java version. Those are the exact pieces an IDE and build tool configure behind their interfaces.

## 12. Hands-On Exercise

Perform the following steps in a new project directory:

1. Run `java -version` and `javac -version`, and note the displayed versions.
2. Create `src/Hello.java` with a class whose `main` method prints a Vietnamese sentence.
3. Create the `out` directory, then compile with `javac -encoding UTF-8 -d out src/Hello.java`.
4. Verify that `out/Hello.class` has been created.
5. Run with `java -cp out Hello` and verify the output.
6. Move the `Hello` class into package `com.example.app`, update its file location, and recompile.
7. Run the class by its fully qualified name `com.example.app.Hello` with the classpath pointing to the bytecode root directory.
8. Create an additional dependent class, compile both classes, or try using `-sourcepath`.
9. Intentionally omit the classpath when running, observe the error, and then restore the correct classpath.
10. Package the classes into a JAR declaring a main class and run it with `java -jar`.

After completing the exercise, you should be able to explain why a JDK is needed to compile, what files `javac` generates, how `java` locates classes via the classpath, how package names relate to directory structure, and why a library needs to be present at both compile time and runtime.
