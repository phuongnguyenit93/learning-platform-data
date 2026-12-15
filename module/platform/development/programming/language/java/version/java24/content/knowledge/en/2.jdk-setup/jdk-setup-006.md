# Running Source Files Directly and Evaluating Expressions with JShell on JDK 24

## 1. Objectives and Role of This Lesson

When learning or evaluating a Java API, you do not always need to create a Maven/Gradle project and compile an entire application. JDK 24 provides two fast ways to experiment:

- **Source-file mode:** run a program directly from a `.java` source file using `java TenTep.java`. Java compiles the required source code and launches the program in a single command.
- **JShell:** open an interactive shell to enter expressions, variables, methods, and types and see results immediately, without writing a class containing `main`.

This lesson belongs to the **JDK 24 Environment** chapter of module `JAVA_VERSION_JAVA24`. After completing it, you will be able to verify the active JDK, execute a source file with arguments, distinguish stable execution from Java 24 preview syntax, use JShell to explore APIs, and choose the right tool when testing capabilities such as Stream Gatherers, the Class-File API, virtual threads, AOT, or post-quantum cryptographic APIs.

> **Version scope:** Java 24 is a non-LTS release whose regular Oracle support period ended in September 2025. At study time, use JDK 24 when you need to reproduce exact behavior of this release; new projects for production environments should choose an actively maintained JDK version such as JDK 25 LTS. The core examples below remain valid for modern Java, though preview syntax must be checked separately per version.

## 2. Preparing and Verifying the Active JDK

You need a **JDK**—the toolkit containing `java`, `javac`, and `jshell`. Open Terminal, PowerShell, or Command Prompt and run:

```text
java --version
javac --version
jshell --version
```

For hands-on exercises reproducing Java 24, all three commands must point to **JDK 24** (for example, showing `24` or `24.0.x`). Do not infer the version from directory names or IDE settings: a machine can have multiple JDKs installed while `PATH` points to a different one.

If the versions do not match, check which executables are actually resolved:

| OS / shell | Check executable path |
| --- | --- |
| Windows PowerShell | `Get-Command java`; `Get-Command jshell` |
| Windows Command Prompt | `where java`; `where jshell` |
| Linux/macOS | `command -v java`; `command -v jshell` |

Update `JAVA_HOME` and `PATH` for your terminal session or IDE so they consistently point to your intended JDK, then open a new terminal and verify again. Maven, Gradle, or an IDE are not required for this lesson.

## 3. Running a `.java` File Directly

### 3.1. First Example

Create **`XinChao.java`** in your working directory with the following contents:

```java
public class XinChao {
    public static void main(String[] args) {
        String ten = args.length > 0 ? args[0] : "Java 24";
        System.out.printf("Xin chào, %s!%n", ten);
    }
}
```

From the directory containing the file, run:

```console
java XinChao.java
```

Output:

```text
Xin chào, Java 24!
```

Pass arguments to the program by placing them **after the source filename**:

```console
java XinChao.java Minh
```

Output:

```text
Xin chào, Minh!
```

This is **source-file mode** in the `java` launcher. The program is compiled and executed directly from source; you do not have to create a `.class` file beforehand. This capability has existed since Java 11 and is not a preview feature exclusive to JDK 24.

### 3.2. What Happens Under the Hood?

```mermaid
flowchart LR
    A["XinChao.java"] --> B["java: compile source code"]
    B --> C["Class loaded to run in JVM"]
    C --> D["main(args)"]
    D --> E["Output in terminal"]
```

In source-file mode, `java` recognizes the `.java` file, invokes the compiler during startup, and executes the entry class of the file. The compiled class serves that run, so the workflow does not require writing a `.class` file to the working directory.

Compare this with the explicit compilation workflow:

```console
javac XinChao.java
java XinChao Minh
```

These two commands produce `XinChao.class` and then run by **class name** `XinChao`. Note the difference between `java XinChao.java` (the argument is a **source file**) and `java XinChao` (the argument is a **compiled class name**, which must be found on the classpath).

| Criterion | `java XinChao.java` | `javac XinChao.java` then `java XinChao` |
| --- | --- | --- |
| Preparation | One source file; one command | Two explicit steps |
| `.class` file in directory | Not required to be created | Created by `javac` |
| Passing program arguments | After the `.java` filename | After the class name |
| Best suited for | Quick tests, examples, small utilities | Project builds, testing, packaging, and deployment |
| Compilation control | More limited | Full control via `javac` and build systems |

### 3.3. Java Options vs. Application Arguments

Options intended for the JVM or launcher must appear **before the filename**:

```console
java -Xmx256m XinChao.java Mai
```

Here `-Xmx256m` caps the JVM heap, while `Mai` becomes `args[0]` inside the program. If `-Xmx256m` were placed after the filename, the program would receive it as an application argument instead of JVM configuration.

To specify the language/API level explicitly on JDK 24:

```console
java --source 24 XinChao.java Mai
```

`--source 24` does not mean every future JDK will support compiling for 24 indefinitely: a compiler only accepts a finite range of source versions. When you need to verify exact Java 24 behavior, run with the JDK 24 installation verified during setup.

### 3.4. Multi-File Source Programs

From Java 22 onward, source-file mode can locate and compile dependent source files within an appropriate source tree. For example, create **two files in the same directory**:

**`ChayThu.java`**

```java
public class ChayThu {
    public static void main(String[] args) {
        String ten = args.length > 0 ? args[0] : "bạn";
        System.out.println(DinhDang.loiChao(ten));
    }
}
```

**`DinhDang.java`**

```java
class DinhDang {
    static String loiChao(String ten) {
        return "Xin chào, " + ten.strip() + "!";
    }
}
```

Run:

```console
java ChayThu.java An
```

Output:

```text
Xin chào, An!
```

JDK 24 can locate `DinhDang.java` in the source tree and compile the needed class. This is convenient for a handful of simple files, but it does not replace dependency resolution, annotation processing, resource management, and testing in a structured project. In particular, **annotation processing is disabled in source-file mode**; applications relying on code generated by annotation processors require a proper build pipeline.

## 4. Distinguishing Stable Source-File Mode from Preview Syntax in JDK 24

The following two examples look similar because both run via `java TenTep.java`, yet their **language stability levels differ**.

**Stable form, usable without enabling preview:**

```java
public class CoDien {
    public static void main(String[] args) {
        System.out.println("Chương trình Java thông thường");
    }
}
```

```console
java CoDien.java
```

**Compact form belonging to preview in JDK 24 (JEP 495):**

Create `DonGian.java`:

```java
void main() {
    println("Chạy chương trình ngắn với Java 24");
}
```

Run with **JDK 24**:

```console
java --enable-preview --source 24 DonGian.java
```

In Java 24, *Simple Source Files and Instance Main Methods (Fourth Preview)* allows declaring `main` as an instance method without an enclosing class declaration; simple console print/read methods from `java.io.IO` are also automatically imported in simple source files. Because this is a preview feature, `--enable-preview` is required; `--source 24` specifies the version being tested. Preview warnings may appear at compile or run time.

If you want to compile a preview program explicitly with JDK 24:

```console
javac --enable-preview --release 24 DonGian.java
java --enable-preview DonGian
```

**Upgrade note:** compact program syntax continued evolving after Java 24 and was finalized in Java 25 (JEP 512, under the name *Compact Source Files and Instance Main Methods*). When moving to a newer JDK, follow the documentation for that exact version and its finalized features; do not assume every JDK 24 preview example requires the exact same flags on another version.

## 5. JShell: Entering Java Statements and Seeing Results Immediately

JShell is a **REPL** (*Read–Eval–Print Loop*): you enter a code snippet, JShell evaluates it and prints feedback, while keeping active variables and declarations available for subsequent commands.

Start it:

```console
jshell
```

Try the following snippets one by one at the `jshell>` prompt; **do not include `jshell>`** if copying code into a program:

```java
2 + 3 * 4

var donGia = 125_000;
var soLuong = 3;
donGia * soLuong

"  Java 24  ".strip().toUpperCase()
```

JShell displays the respective results: `14`, two variable declarations, `375000`, and the string `"JAVA 24"`. For unnamed expressions, JShell creates synthetic names such as `$1` and `$2`; the numbers depend on session history and are not part of your domain result.

Key difference: in JShell you can enter **standalone expressions or declarations**, such as `2 + 3`, without writing a `class` or `main`. Regular `.java` files, however, must still follow Java program structure rules for their language version.

### 5.1. Exploring Collections, Streams, and Standard APIs

Enter sequentially:

```java
import java.util.List;

var diem = List.of(12, 15, 8, 19);
diem.stream().filter(x -> x >= 12).mapToInt(Integer::intValue).sum()
```

The final expression returns `46`, since the matching elements are `12`, `15`, and `19`.

JShell is also great for exploring APIs introduced in JDK 24. For instance, **Stream Gatherers (JEP 485)** is a standard feature in JDK 24:

```java
import java.util.stream.Gatherers;
import java.util.stream.Stream;

Stream.of("A", "B", "C", "D", "E")
      .gather(Gatherers.windowFixed(2))
      .toList()
```

Result:

```text
[[A, B], [C, D], [E]]
```

This shows how JShell works well for quickly verifying API behavior before moving code into production sources. You can inspect other Java 24 APIs the same way, though APIs still in preview/incubator or requiring extra modules or flags must be checked against their own documentation.

### 5.2. Declaring Methods and Data Types

You can declare and reuse methods or `record` types right inside a JShell session:

```java
record SanPham(String ten, int gia) {}

int thanhTien(SanPham sp, int soLuong) {
    return sp.gia() * soLuong;
}

var sach = new SanPham("Sách Java", 80_000);
thanhTien(sach, 2)
```

The final result is `160000`. `record` was standardized prior to Java 24, so this example **does not require** enabling preview. When redefining a snippet with the same name, JShell can replace the previous declaration; use `/list` and `/methods` to inspect which declarations are active.

### 5.3. JShell Session Management Commands

Commands starting with `/` are **JShell commands**, not Java statements:

| Command | Purpose |
| --- | --- |
| `/help` or `/help command-name` | Display usage help |
| `/list` | List entered snippets |
| `/vars` | Display active variables |
| `/methods` | Display declared methods |
| `/types` | Display declared classes, interfaces, records, etc. |
| `/imports` | View active imports |
| `/edit` | Open the snippet editor |
| `/drop name-or-id` | Remove a snippet from the current state |
| `/save thu-nghiem.jsh` | Save active snippets to a file |
| `/open thu-nghiem.jsh` | Read and execute snippets from a file |
| `/reload` | Reinitialize the session and replay valid snippet history |
| `/reset` | Clear current snippet state and reinitialize |
| `/exit` | Exit JShell |

For example, after trying several calculations:

```text
jshell> /vars
jshell> /methods
jshell> /save thuc-hanh.jsh
jshell> /reset
jshell> /open thuc-hanh.jsh
```

`/reset` discards variables, methods, and types entered in the current session; `/open` reloads saved snippets. When you want to **replay history** after adjusting an approach, use `/reload`. `/save` saves snippets, not a packaged Java application.

### 5.4. Running a Reusable JShell Script

Create `tinh-gia.jsh` in a text editor:

```java
var donGia = 12_500;
var soLuong = 4;
System.out.println("Tổng tiền: " + donGia * soLuong);
```

From a terminal in the same directory, open JShell and load it:

```text
jshell
jshell> /open tinh-gia.jsh
```

Printed output:

```text
Tổng tiền: 50000
```

You can also run `jshell tinh-gia.jsh` directly from the terminal to load the file at startup. If your goal is a standalone CLI utility that accepts arguments and integrates cleanly into CI workflows, write a `.java` program with a `main` entry point and run it via source-file mode or a standard build pipeline.

### 5.5. Configuring JShell When Needed

Useful options include:

```console
jshell --feedback verbose
jshell --class-path path/to/library.jar
jshell --enable-preview
```

- `--feedback verbose` gives beginners more detailed feedback; `/set feedback concise` switches verbosity mid-session.
- `--class-path` grants access to compiled classes or external JAR libraries beyond the JDK. Paths must exist; multiple classpath entries are separated by `;` on Windows and `:` on Linux/macOS.
- `--enable-preview` should be used only when a snippet actually depends on a preview feature of the **exact running JDK**. Do not enable it when testing stable APIs.
- `/env --class-path path/to/library.jar` updates the session environment, resetting execution state and replaying valid snippets per JShell rules.

JShell supports **Tab** completion and up/down arrow history navigation, speeding up API exploration. Run `/help` to see options supported by your installed version.

## 6. Choosing the Right Exploration Tool

| Need | Tool to use | Reason |
| --- | --- | --- |
| Quickly evaluate an expression or test `List`, `Stream`, `String` | JShell | No file or `main` required; preserves state across experiments |
| Compare behavior of JDK 24 APIs like `Gatherers.windowFixed` | JShell | Easy to vary inputs and observe results immediately |
| Write a utility accepting command-line arguments | `java TenTep.java ...` | Has `main`, accepts `args`, convenient to invoke |
| Small example with a few supporting source files | JDK 24 source-file mode | Can compile dependent classes found in the source tree |
| Test a JDK 24 preview syntax feature | Source-file mode / `jshell` with `--enable-preview` | Lets you evaluate syntax for that exact release |
| Project with annotation processing, multiple dependencies, tests, JAR distribution | `javac` and Maven/Gradle or equivalent build system | Full control over builds and reproducibility |

**Recommended practice workflow:** start in JShell to learn how an API behaves; once the code idea is clear, move it into a tested method inside a source file or project; for small tools, run via `java TenTep.java`; for production software, place code in a standard build and test pipeline.

## 7. Common Errors and How to Fix Them

### `java` works, but `jshell` is not recognized

Usually the terminal is picking up another Java runtime or JDK, or `PATH` is incomplete. Re-run `java --version`, `javac --version`, and `jshell --version` and check the resolved executable paths; ensure all three come from a matching JDK.

### Running `java XinChao` when only `XinChao.java` exists

`java XinChao` looks for a compiled class; `java XinChao.java` launches from source. Use the matching command, or compile first with `javac XinChao.java` if running by class name.

### Source file not found error

Check your current working directory, filename, and `.java` extension. `java XinChao.java` resolves paths relative to the current directory. Change into the directory containing the file or supply a valid path to it.

### `void main()` syntax fails on JDK 24

This syntax is a preview feature in Java 24; run `java --enable-preview --source 24 DonGian.java` and confirm `java --version` is JDK 24. If using another JDK, check that version's documentation because syntax and preview status may differ.

### JShell reports class or package not found

Ensure needed imports are entered, such as `import java.util.List;`; for external libraries, pass the JAR or classes directory via `--class-path`. Also verify the API actually exists in the JDK version you are running.

### JShell gives unexpected results due to stale values

Use `/vars` and `/list` to inspect active snippets. Use `/reset` for a clean slate, or `/reload` to replay valid history.

## 8. Self-Check Exercises

1. Create `DoiDonVi.java` with `public static void main(String[] args)`. Parse an integer from `args[0]` using `Integer.parseInt`, convert minutes to seconds, and print the result. Test `java DoiDonVi.java 15`; expected output is `900` seconds.
2. In JShell, create `var phut = 15;` and compute `phut * 60`. Then reassign `phut` to `30` and re-evaluate to observe how session state is retained.
3. In JDK 24 JShell, use `Gatherers.windowFixed(3)` to split `Stream.of(1, 2, 3, 4, 5, 6, 7)` into groups. Predict the output before executing.
4. Save your snippets from Exercise 2 with `/save`, run `/reset`, and reload with `/open`. Inspect variables with `/vars`.
5. Write `void main() { println("Xin chào"); }` in a separate file, run it with JDK 24's preview flag, then convert it to an explicit class with `public static void main(String[] args)` to compare launch requirements.

**Suggested answers:** Exercise 1 uses `int giay = Integer.parseInt(args[0]) * 60;`; Exercise 2 outputs `900` then `1800`; Exercise 3 outputs `[[1, 2, 3], [4, 5, 6], [7]]`. In Exercise 5, only the compact variant requires enabling preview on JDK 24.

## 9. Reference Documentation

- [Oracle — The `java` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html): source-file mode, command-line arguments, dependent file compilation, and annotation processing limits.
- [Oracle — The `jshell` Command, JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jshell.html): REPL syntax, CLI options, snippet management, and environment commands.
- [Oracle — Simple Source Files and Instance Main Methods, JDK 24](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): compact `main` examples and preview status.
- [Oracle — Preview Features, JDK 24](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): enabling preview when compiling, running, and using JShell.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): LTS status and support timelines across JDK branches.
- [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485) and [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): distinguishing capabilities finalized in Java 24/25 from earlier preview iterations.
