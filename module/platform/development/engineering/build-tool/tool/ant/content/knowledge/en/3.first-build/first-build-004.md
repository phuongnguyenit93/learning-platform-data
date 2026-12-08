# Compiling Your First Java Program with `javac`

Before using a build tool like Apache Ant, you should understand how Java compiles and runs a program using basic commands. In this lesson, we will create a small Java program, use `javac` to compile the source code into bytecode, and then use the `java` command to run the program.

After this lesson, you will be able to:

- Check whether your computer has the Java Development Kit (JDK) installed.
- Create a Java source file containing a `main` method.
- Compile a `.java` file with `javac` and obtain a `.class` file.
- Run the compiled class using the `java` command.
- Keep source code and output files in separate directories.
- Recognize several common errors when compiling and running programs.

## 1. Understanding the Java Compilation and Execution Process

Java is typically executed in two distinct steps:

1. **Compile:** the `javac` compiler reads source code in `.java` files, checks syntax and data types, and then produces bytecode in `.class` files.
2. **Run:** the `java` command launches the Java Virtual Machine (JVM), loads the bytecode, and executes the program.

The workflow can be visualized as follows:

```text
HelloWorld.java
      |
      | javac HelloWorld.java
      v
HelloWorld.class  (bytecode)
      |
      | java HelloWorld
      v
JVM executes the program
      |
      v
Xin chao Java!
```

The two commands have different responsibilities. `javac` produces bytecode files; `java` runs the compiled class. Successful compilation alone does not automatically run the program; you still need to invoke the `java` command.

### JDK, `javac`, and `java`

To compile programs, the computer needs the **Java Development Kit (JDK)**. The JDK provides development tools, including:

- `javac`: the Java source code compiler.
- `java`: the command that launches a Java application on the JVM.

Therefore, if a machine only has a Java runtime environment without a compiler, the `java` command may work while `javac` is not found. Install a JDK version suitable for your operating system and project requirements.

## 2. Checking the JDK on Your Machine

Open Terminal, Command Prompt, or PowerShell and run:

```bash
java -version
javac -version
```

If the JDK is installed and configured properly, both commands display version information. The exact version depends on the JDK you installed.

For example, the output might look like:

```text
java version "..."
...
javac ...
```

The output does not have to match the example verbatim; what you need to verify is that both `java` and `javac` are found by the operating system.

### If the System Cannot Find `javac`

If you receive a message like `javac is not recognized` on Windows or `command not found` on macOS/Linux, check the following points:

1. Whether you installed the JDK or only a Java runtime environment.
2. Whether the `bin` directory inside the JDK installation directory has been added to the `PATH` environment variable.
3. Whether you opened a new Terminal window after modifying environment variables.

`PATH` helps the operating system locate programs like `java` and `javac` when you type commands. Some tools also use the `JAVA_HOME` variable to locate the JDK root directory. If configuring `JAVA_HOME`, its value usually points to the JDK directory; `PATH` needs to include that JDK's `bin` directory.

On Windows, you can use the following commands to see the paths found by the system:

```powershell
where.exe java
where.exe javac
```

On macOS or Linux:

```bash
which java
which javac
```

If these commands do not return valid paths, fix your JDK installation or `PATH`, then open a new Terminal and check again.

## 3. Creating Your First Java Program

Create a working directory, for example `first-java`. Inside that directory, create a file named exactly `HelloWorld.java`.

File contents:

```java
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Xin chao Java!");
    }
}
```

Save the file with UTF-8 encoding. In this example, the printed string uses unaccented characters to focus on the initial compilation steps; you can replace it with accented text after configuring encoding appropriately.

### Reading the Program Structure

- `public class HelloWorld` declares a class named `HelloWorld`. A public class name must match the filename, including case: `HelloWorld.java`.
- `public static void main(String[] args)` declares the entry point that the Java launcher looks for to execute this kind of application.
- `System.out.println(...)` prints text to standard output and adds a newline afterward.
- Braces `{` and `}` define the scope of the class and method; the semicolon `;` ends a Java statement.

Filenames and class names are case-sensitive. `HelloWorld.java`, `Helloworld.java`, and `helloWorld.java` are different names on many filesystems. Keep the exact spelling `HelloWorld` in both the filename and the class name.

## 4. Compiling with `javac`

Open a Terminal in the directory containing `HelloWorld.java`. Verify your current location if needed, then run:

```bash
javac HelloWorld.java
```

If the source code is valid, the command normally finishes without printing a success message. A new file named `HelloWorld.class` will appear in the same directory.

After compiling, the directory looks like:

```text
first-java/
├── HelloWorld.java
└── HelloWorld.class
```

`HelloWorld.java` is the source code you wrote. `HelloWorld.class` contains the bytecode generated by the compiler. You normally do not need to open or edit `.class` files manually.

If there is a syntax error or compilation error, `javac` displays a message with the location near where the error was detected. Read the filename, line number, and message content, fix the source code, and re-run the compile command.

## 5. Running the Program with `java`

After compiling successfully, still in the directory containing `HelloWorld.class`, run:

```bash
java HelloWorld
```

Expected output:

```text
Xin chao Java!
```

When running, remember:

- Type the class name `HelloWorld`, without adding the `.class` extension.
- The `java` command needs to locate the compiled class via the classpath.
- When no classpath is specified, Java typically uses the current directory as the default classpath.

Therefore, for this simple example, running the command from the directory containing `HelloWorld.class` is sufficient.

## 6. Separating Source Code and Compilation Outputs

As a project grows, `.class` files should not be mixed with source code. We can place source code in `src` and compilation outputs in `out`.

Create the directory structure:

```text
first-java/
├── src/
│   └── HelloWorld.java
└── out/
```

Open a Terminal in `first-java`, then compile:

```bash
javac -encoding UTF-8 -d out src/HelloWorld.java
```

Meaning of each part of the command:

- `javac` invokes the Java compiler.
- `-encoding UTF-8` specifies the character encoding of the source file.
- `-d out` tells the compiler to place `.class` files in the `out` directory.
- `src/HelloWorld.java` is the path to the source file to compile.

After compiling, the directory structure will be:

```text
first-java/
├── src/
│   └── HelloWorld.java
└── out/
    └── HelloWorld.class
```

Run the program by specifying the classpath:

```bash
java -cp out HelloWorld
```

Here, `-cp` is short for `-classpath`; the value `out` tells Java where to find the compiled classes. The class name is still `HelloWorld`, not `out.HelloWorld`, because this example does not declare a package yet.

On Windows, the separator between multiple classpath entries is a semicolon (`;`). On macOS and Linux, the separator is a colon (`:`). For example, when adding two entries to the classpath:

```powershell
java -cp "out;lib/example.jar" HelloWorld
```

```bash
java -cp "out:lib/example.jar" HelloWorld
```

You do not need to add libraries in this first lesson; these two examples simply illustrate how the classpath expands when a project needs external libraries.

## 7. Compiling Multiple Source Files

A Java program can consist of multiple classes located in different source files. When classes depend on one another, you can pass multiple `.java` files to `javac` in the same command.

For example, create two files inside `src`.

File `src/Greeter.java`:

```java
public class Greeter {
    public String message() {
        return "Xin chao tu lop Greeter!";
    }
}
```

File `src/HelloWorld.java`:

```java
public class HelloWorld {
    public static void main(String[] args) {
        Greeter greeter = new Greeter();
        System.out.println(greeter.message());
    }
}
```

Compile both files:

```bash
javac -encoding UTF-8 -d out src/Greeter.java src/HelloWorld.java
```

Run the class that has the `main` method:

```bash
java -cp out HelloWorld
```

Output:

```text
Xin chao tu lop Greeter!
```

After compilation, the `out` directory contains both `Greeter.class` and `HelloWorld.class`. When running `HelloWorld`, the JVM can load the `Greeter` class from the same `out` classpath when the program needs it.

## 8. Common Errors

| Message or Symptom | Common Cause | Resolution |
|---|---|---|
| `javac is not recognized` or `command not found` | JDK is not installed or `PATH` does not point to the JDK `bin` directory. | Install the JDK, check `PATH`, open a new Terminal, and re-run `javac -version`. |
| `error: file not found: HelloWorld.java` | Terminal is in the wrong directory or the filename is misspelled. | Navigate to the directory containing the file and verify the exact name and case. |
| `class HelloWorld is public, should be declared in a file named HelloWorld.java` | The `public` class name does not match the filename. | Rename either the file or the class so they match. |
| `Could not find or load main class HelloWorld` | Java cannot find the class on the classpath, or the class name was mistyped. | Check `.class` file location; use `java -cp out HelloWorld` if the class is in `out`. |
| `Main method not found` | The class lacks a `main` method with the exact signature or you ran the wrong class. | Check the `public static void main(String[] args)` declaration and run the right class name. |
| `UnsupportedClassVersionError` | The class was compiled with a newer Java version than the JVM running it. | Use a compatible JDK/JVM or compile targeting an appropriate version level. |

Another error can appear when the program uses non-ASCII characters. If characters in source code are misread, save the file as UTF-8 and compile with the `-encoding UTF-8` option.

When encountering errors, distinguish compilation errors from runtime errors:

- If `javac` reports an error, fix the source code or compile command first. A new `.class` file may not have been produced.
- If `javac` succeeds but `java` reports an error, check the classpath, class name, `main` method, and JVM version.
- If the program runs but the result is not as expected, check the logic in the source code. This may be a program bug rather than a compilation error.

## 9. Useful `javac` Options

In the early lessons, you only need a few basic options:

| Option | Purpose | Example |
|---|---|---|
| `-d` | Choose the directory to store `.class` files. | `javac -d out src/HelloWorld.java` |
| `-cp` or `-classpath` | Specify where to find classes and libraries needed for compilation. | `javac -cp "lib/example.jar" -d out src/HelloWorld.java` |
| `-encoding` | Specify the encoding of source files. | `javac -encoding UTF-8 HelloWorld.java` |
| `-version` | Display the compiler version. | `javac -version` |
| `-help` | Display help about options. | `javac -help` |

The compile-time classpath and runtime classpath are related but serve two different phases. `javac -cp ...` helps the compiler find classes needed during compilation; `java -cp ...` helps the JVM find classes at runtime. If an application requires external libraries, the appropriate libraries must be present in both steps.

## 10. From `javac` to Apache Ant

At this point, you have manually performed the core operations of a small build workflow: locating source code, compiling, and placing outputs into an output directory. In a project with many files, libraries, and processing steps, retyping multiple commands becomes time-consuming and error-prone.

Apache Ant lets you describe those steps in `build.xml`. Ant has a `<javac>` task to invoke the Java compiler. Minimal example:

```xml
<project name="first-java" default="compile">
    <property name="src.dir" value="src" />
    <property name="build.dir" value="out" />

    <target name="compile">
        <mkdir dir="${build.dir}" />
        <javac
            srcdir="${src.dir}"
            destdir="${build.dir}"
            encoding="UTF-8"
            includeantruntime="false" />
    </target>
</project>
```

In this example:

- `src.dir` specifies the directory containing source code.
- `build.dir` specifies the directory receiving compiled files.
- `<mkdir>` creates the output directory if it does not yet exist.
- `<javac>` performs work similar to the `javac -encoding UTF-8 -d out ...` command you just ran manually.
- `default="compile"` specifies the default target when running Ant without specifying another target.

This example demonstrates the connection between the `javac` command and Ant's `<javac>` task. To run the build file, the machine needs Ant and the JDK installed, with the environment configured properly. Subsequent lessons can extend `build.xml` with targets such as `clean`, `compile`, and `run`.

## 11. Practice Exercise

Repeat the workflow without copying each command verbatim:

1. Create directories `first-java/src` and `first-java/out`.
2. Create the `HelloWorld` class in `src/HelloWorld.java`.
3. Replace the printed text with a greeting containing your name.
4. Compile with `javac -encoding UTF-8 -d out src/HelloWorld.java`.
5. Run with `java -cp out HelloWorld`.
6. Create an additional `Greeter` class, call it from `HelloWorld`, and compile both files.

To self-check your understanding, answer these questions:

- Which command produces `.class` files?
- Which command launches the program?
- What is the `-d` option used for?
- Why, when running `java -cp out HelloWorld`, do we write only the class name and not `HelloWorld.class`?
- If compilation succeeds but the class cannot run, what information will you check?

## Conclusion

`javac` is the tool used to compile Java source code into bytecode; `java` uses the JVM to execute that bytecode. Make sure you master the workflow of creating `.java` files, compiling them into `.class` files, and running the class using a classpath. This is the foundation for understanding how Apache Ant and other build tools automate compilation in larger Java projects.
