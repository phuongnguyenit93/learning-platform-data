# Compiling and Running Your First Program with javac and java

> **Scope:** JDK 24 environment — a foundational hands-on lesson in the Java 24 learning path. You will write a `.java` file, compile it with `javac`, run it with `java`, pass arguments, manage output directories, and distinguish direct source-file execution. These operations still apply to modern JDKs.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Verify that your machine is using the right **JDK** for both the compiler and the Java launcher.
2. Create and compile a program with a `public static void main(String[] args)` method.
3. Explain the relationship between `Hello.java`, `Hello.class`, the JVM, and the classpath.
4. Pass command-line arguments to a program, modify the code, and recompile.
5. Use `-d`, `-cp`, and `--release 24` for a package-structured layout.
6. Distinguish `java Hello.java` from `javac Hello.java` followed by `java Hello`; identify which parts are standard features and which are Java 24 preview features.

**Prerequisites:** JDK 24 installed, a terminal (PowerShell, Command Prompt, Bash, or equivalent), and a text editor capable of saving UTF-8. This lesson does not require an IDE, Maven, or Gradle.

> **Version note:** Java 24 is a non-LTS release. Since Java 25 LTS launched, JDK 24 is no longer the default choice for production projects requiring long-term security updates. This hands-on lesson uses JDK 24 to learn within that release's exact context; the compile/run syntax covered here remains foundational knowledge when moving to a maintained JDK.

## 2. Checking the JDK Before Writing Code

Open a terminal and run:

~~~shell
java --version
javac --version
~~~

When using JDK 24, the version output of both commands must show major version **24** (patch numbers, vendors, and build strings may vary).

- `java` is the launcher that runs applications on the Java Virtual Machine (JVM).
- `javac` is the compiler that translates Java source code into `.class` bytecode files.
- Having `java` without `javac` usually means you are pointing to a runtime without a compiler, or `PATH` does not point to a JDK's `bin` directory.

If multiple JDKs are installed, locate the actual executables invoked by the terminal:

~~~powershell
# PowerShell or Command Prompt on Windows
where.exe java
where.exe javac
~~~

~~~bash
# macOS/Linux (shells supporting command -v)
command -v java
command -v javac
~~~

Verify the paths match your intended JDK. After editing `PATH` or `JAVA_HOME`, open a **new terminal** and re-run the two checks. `JAVA_HOME` should point to the JDK root directory, while `PATH` contains that JDK's `bin` directory. You do not need to alter system-wide configuration just to test a snippet if a terminal already points to the right JDK.

## 3. Writing Your First Hello Program

Create a new study directory, navigate into it, and use a text editor to create **`Hello.java`**:

~~~shell
mkdir hello-java24
cd hello-java24
~~~

Contents of `Hello.java`:

~~~java
public class Hello {
    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "Java 24";
        System.out.println("Xin chào, " + name + "!");
    }
}
~~~

Explanation of each part:

| Element | Meaning |
|---|---|
| `public class Hello` | Declares a class named `Hello`. Because the class is `public`, the filename must be `Hello.java` (matching case exactly). |
| `public static void main(String[] args)` | Program entry point using traditional, stable, widely supported Java syntax. |
| `String[] args` | Array of arguments passed by the user after the class name at launch. |
| `args.length > 0 ? args[0] : "Java 24"` | Takes the first argument if provided; otherwise uses the default value. |
| `System.out.println(...)` | Writes one line to standard output (the terminal). |

Save the source file as **UTF-8**. The Vietnamese text inside `"Xin chào"` is also source data, so the file encoding must match what the compiler expects.

### Step 1: Compile

From inside `hello-java24`, run:

~~~shell
javac -encoding UTF-8 Hello.java
~~~

If there are no errors, `javac` normally **prints no success message**. Your working directory will contain:

~~~text
hello-java24/
├── Hello.java
└── Hello.class
~~~

`Hello.class` holds bytecode that the JVM can load and execute; it is neither source code nor a standalone executable like `.exe`. The `-encoding UTF-8` option specifies how to decode the source file; even if the environment already defaults to UTF-8, specifying it explicitly makes the exercise reproducible.

### Step 2: Run the Compiled Class

~~~shell
java -cp . Hello
~~~

Output:

~~~text
Xin chào, Java 24!
~~~

`-cp .` (long form `--class-path .`) tells Java to search for classes in the **current directory**; `Hello` is the class name to run, **not** the filename `Hello.class`. With default settings and no custom classpath configuration, `java Hello` will also usually work, but passing `-cp .` explicitly limits interference from any `CLASSPATH` environment variable.

### Step 3: Pass Arguments

~~~shell
java -cp . Hello Minh
java -cp . Hello "Lập trình viên"
~~~

Outputs respectively:

~~~text
Xin chào, Minh!
Xin chào, Lập trình viên!
~~~

Quotation marks in the second command ensure the phrase containing spaces is passed as a **single** argument. Here `args[0]` receives `Minh` or `Lập trình viên`. Arguments appear **after the class name**, so they are not confused with options for `java`.

### Step 4: Modify Source Code and Recompile

Try changing `"Xin chào, "` to `"Chúc mừng bạn, "`, save `Hello.java`, and run:

~~~shell
javac -encoding UTF-8 Hello.java
java -cp . Hello
~~~

The output will change to `Chúc mừng bạn, Java 24!`. If you edit `.java` and re-run `java -cp . Hello` without recompiling, the JVM still loads the **old** `.class` bytecode, so the output will not reflect your edit.

## 4. Understanding the Execution Flow

~~~mermaid
flowchart LR
    A["Hello.java<br/>Java source code"] -->|"javac"| B["Hello.class<br/>Bytecode"]
    B -->|"java -cp . Hello"| C["JVM<br/>Load and run class"]
    C --> D["Terminal<br/>Xin chào, Java 24!"]
~~~

| Command | Primary input | Result |
|---|---|---|
| `javac -encoding UTF-8 Hello.java` | `.java` source code | Checks syntax and types, and writes `.class` if compilation succeeds. |
| `java -cp . Hello` | Class name `Hello` and classpath | Starts the JVM, locates the class, and invokes `main`. |
| `java Hello.java` | Path to `.java` source file | Activates **source-file mode**, compiles at launch, and executes; no need to create `Hello.class` beforehand. |

Bytecode produced by JDK 24 in default mode has **class-file major version 68**. JVMs older than Java 24 cannot understand this format. Conversely, when using a newer JDK, you can compile for a specific target version if the compiler still supports that target.

## 5. Running a `.java` File Directly: Source-File Mode

For small programs, JDK 24 lets you run:

~~~shell
java Hello.java
java Hello.java Linh
~~~

Corresponding output:

~~~text
Xin chào, Java 24!
Xin chào, Linh!
~~~

This is a **standard feature that existed prior to Java 24** and does not require `--enable-preview`. The Java launcher recognizes the `.java` extension, compiles the source code automatically, and runs the entry class. In source-file mode, the compiled result is used for that run; no pre-existing `Hello.class` is needed, and no `.class` file is written alongside the source file as `javac Hello.java` does.

You can also specify the language/API level explicitly when running directly:

~~~shell
java --source 24 Hello.java
~~~

When `--source 24` is passed, the Java launcher applies semantics equivalent to `--release 24` for the source-file mode compilation step. On JDK 24 itself, this simple example does not require `--source`; the option is useful when you want to state the target version explicitly.

**Which approach should you choose?** `java Hello.java` is convenient for testing examples, small exercises, and scripts. The `javac` → `java` workflow gives you control over `.class` output, the classpath, build directories, and testing/packaging steps; it is the foundation for larger applications. JDK 24's source-file mode can also locate and compile dependent source files in an appropriate source tree, but it does not replace a full project build system with complex configurations or dependencies.

## 6. Separating Source Code and Bytecode with `-d` and Package Layout

Real projects typically do not mix source files and `.class` files. Create a **separate example** with this structure:

~~~text
demo-project/
└── src/
    └── demo/
        └── Greeter.java
~~~

Contents of `src/demo/Greeter.java`:

~~~java
package demo;

public class Greeter {
    public static void main(String[] args) {
        String who = args.length == 0 ? "bạn" : args[0];
        System.out.println("Chào " + who + "!");
    }
}
~~~

From the `demo-project` root directory, compile:

~~~shell
mkdir out
javac --release 24 -encoding UTF-8 -d out src/demo/Greeter.java
~~~

Then run:

~~~shell
java -cp out demo.Greeter
java -cp out demo.Greeter Hà
~~~

Output:

~~~text
Chào bạn!
Chào Hà!
~~~

Directory structure now looks like:

~~~text
demo-project/
├── src/
│   └── demo/
│       └── Greeter.java
└── out/
    └── demo/
        └── Greeter.class
~~~

Three key details to understand:

- `package demo;` places the class in package `demo`. The fully qualified class name is `demo.Greeter`; therefore the run command must use the **fully qualified name**, not just `Greeter`.
- `-d out` places bytecode into the output directory while creating subdirectories matching the package hierarchy. Use `-cp out` so the JVM resolves `demo/Greeter.class` from the **classpath root**.
- `--release 24` instructs the compiler to emit class files and enforce language/API rules for Java 24. On JDK 24, this documents the target explicitly; on a newer JDK, it works only if the compiler still supports target `24`. Do not combine `--release` with `--source` or `--target` in the same command.

For Java code **not belonging to a named module** like this example, `-cp` is the right way to set the classpath. When a project uses the Java Platform Module System with `module-info.java`, configuration shifts to `--module-path` and related flags; no module path is needed for this basic lesson.

### Classpath Separators Across Operating Systems

When you later need multiple directories or JARs, classpath entries are separated by:

| Operating system | Example |
|---|---|
| Windows | `java -cp "out;libs/example.jar" demo.Greeter` |
| macOS/Linux | `java -cp "out:libs/example.jar" demo.Greeter` |

This is a **syntax example**: `libs/example.jar` must actually exist when you run that command. In the current lesson, the program uses only the standard library, so `-cp out` is sufficient. Specify the classpath **explicitly on the command line** rather than relying on a hard-to-control system-wide `CLASSPATH` variable.

## 7. Standard Syntax vs. Java 24 Version-Dependent Features

Java 24 includes important new capabilities for learners, but not every syntax seen in Java 24 examples was standardized at release time.

| Capability | Status in JDK 24 | How used in this lesson |
|---|---|---|
| `public static void main(String[] args)` | Standard, long-compatible syntax | Used in both examples. |
| `javac`, `java`, `-d`, `-cp`, `--release` | Standard, everyday JDK tools and options | Used throughout the workflow. |
| `java Hello.java` (source-file mode) | Stable feature prior to JDK 24 | Used for quick test runs. |
| *Simple Source Files and Instance Main Methods* (JEP 495) | **Fourth Preview** in Java 24 | Mentioned only for scope; omitted to avoid relying on preview syntax. |

If you intentionally want to test a preview language feature **on JDK 24**, enable it in both compilation and execution of the generated class, as shown in this general command pattern:

~~~shell
javac --enable-preview --release 24 TenLop.java
java --enable-preview -cp . TenLop
~~~

This only illustrates **flag placement**; `TenLop.java` must contain valid code using the relevant syntax and matching class name. In source-file mode, place the preview flag before the filename, e.g., `java --enable-preview TenLop.java`. Preview features can change or be standardized differently in later JDKs; do not treat Java 24 preview syntax as a long-term compatibility contract.

The core takeaway is that **preview is not required** to learn, compile, or run a Hello program using the traditional `main` signature.

## 8. Common Errors and How to Diagnose Them

| Symptom | Common cause | Resolution |
|---|---|---|
| `javac` not recognized (`command not found` / `not recognized`) | Full JDK is not installed or `PATH` does not point to JDK `bin` | Check `javac --version`, executable paths, and `JAVA_HOME`/`PATH` settings, then open a new terminal. |
| `class Hello is public, should be declared in a file named Hello.java` | `public` class name and filename do not match | Name the file `Hello.java` with exact spelling and capitalization. |
| `Could not find or load main class Hello` | Wrong working directory, wrong classpath, or wrong class/package name | Check `Hello.class`; run `java -cp . Hello` in the right directory, or use `java -cp out demo.Greeter`. |
| `Main method not found` | No entry point matching how the class is launched | Use `public static void main(String[] args)` for basic programs. |
| `UnsupportedClassVersionError` | The JVM running the app is older than the compiled bytecode level | Compare `java --version` and `javac --version`; use a newer runtime or recompile with an appropriate `--release`. |
| `unmappable character for encoding` or garbled Vietnamese text | Mismatched source file / terminal encoding | Save source as UTF-8 and compile with `-encoding UTF-8`; if compilation succeeds but terminal text is garbled, check terminal display encoding. |
| Re-running still shows old output | `.java` was edited without updating `.class` | Recompile, or use source-file mode `java Hello.java` for quick tests. |
| `package ... does not exist` | Missing source, class, or library on the compiler's search path | Check dependent files and configure `--class-path` or `--source-path` as needed. |

Exact messages may vary slightly across JDK versions and distributions. Read the **first error line with file and line-number location** when `javac` fails, check your command inputs, and re-run; you do not need to delete the whole project folder to fix basic errors.

## 9. Hands-On Practice and Self-Check

1. **Arguments:** Run `java -cp . Hello "Người học Java"`. Explain why the string with spaces is still received as `args[0]`.
2. **Edit–compile–run cycle:** Change the message in `Hello.java`. Try running the class before recompiling, then recompile and compare the outputs.
3. **Source-file execution:** Temporarily move `Hello.class` out of the working directory, run `java Hello.java`, and explain why the command still works. Restore the file if you still want to run the compiled class.
4. **Package/classpath:** In `demo-project`, try `java -cp out Greeter` and then `java -cp out demo.Greeter`; explain why only the second command works.
5. **Build output:** Open `out/demo` and verify `Greeter.class` is placed in the matching package structure.
6. **Compatibility:** Run `javac --help` to check the `--release` values your compiler supports; explain why Java 24 bytecode cannot arbitrarily run on a Java 23 runtime.

You have completed this lesson when you can **create a new source file, compile it into a separate output directory, launch it by its fully qualified class name, and explain the output or any errors** without relying on an IDE's Run button.

## 10. Takeaways for Real-World Projects

- For a simple program: `javac -encoding UTF-8 Hello.java` → `java -cp . Hello`.
- For a package-structured layout: `javac --release 24 -encoding UTF-8 -d out src/demo/Greeter.java` → `java -cp out demo.Greeter`.
- For quick testing: `java Hello.java` uses stable source-file mode without enabling preview features.
- Verify the **matching pair** `java`/`javac`; if a project has version requirements, define the `--release` level and target runtime explicitly.
- For systems requiring long-term maintenance, use an actively supported JDK line; upgrading JDKs should include re-running builds, tests, and library compatibility checks.

## Official References

1. Oracle, [The javac Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/javac.html): `javac` syntax, `-d`, `-encoding`, `--release`, and classpath.
2. Oracle, [The java Command — JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): running classes, passing arguments, source-file mode, and classpath.
3. Oracle, [Simple Source Files and Instance Main Methods — Java 24](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): confirming JEP 495 is a preview feature in Java 24.
4. Oracle, [Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): distinguishing long-term support releases from short-term feature releases.
