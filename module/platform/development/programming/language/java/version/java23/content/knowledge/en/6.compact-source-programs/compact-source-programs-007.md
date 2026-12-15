# Running Source Files Directly and Compiling to Class Files

> **Topic “Compact Source Programs” · Java 23 — updated 29/11/2026.** Writing Java programs without an explicit class declaration was prototyped in **Java 23 (JEP 477, third preview)**, continued in **Java 24 (JEP 495, fourth preview)**, and became **Compact Source Files and Instance Main Methods — an official feature in Java 25 (JEP 512)**. This lesson uses **JDK 25 LTS or JDK 27**, requiring no `--enable-preview`. Distinguish two operations clearly: **`java Hello.java` compiles in memory and runs immediately**, whereas **`javac Hello.java` produces `Hello.class` which can be run repeatedly with `java Hello`**. These are two ways of using the same Java source, not two different languages.

## 1. Objectives, Prerequisites, and Target Outcomes

After completing this lesson, you will be able to:

1. Create a **compact source file** with `void main()`, use standard `IO.println` from **`java.lang.IO`**, and run it directly with `java Hello.java`.
2. Compile that exact file using `javac --release 25`; confirm **`Hello.class`** is created and run it again with `java Hello` or `java -cp out Hello`.
3. Distinguish the launcher's **source-file mode** from **class-file mode**, even when both **`Hello.java` and `Hello.class`** exist in the same directory.
4. Understand the compiler-generated **implicit class** (execution name derived from filename as an implementation detail, not a type name referenceable in Java source).
5. Use `void main(String[] args)` to receive command-line arguments, validate input, and recognize how the launcher chooses `main` when overloads exist.
6. Know why compact source automatically imports public types in packages exported by **`java.base`**, yet **does not import static methods of `IO`**.
7. Use `-d` to separate `.class` output from source, inspect class-file metadata via `javap`, and understand target Java 25 corresponds to **major version 69**.
8. Categorize errors across JDK version, file location, syntax, missing `main`, invalid arguments, classpath, and binary incompatibility.
9. Choose **direct execution** when quickly testing ideas and **compiling artifacts** for repeated testing, distribution, CI, or operations.

### Environment Preparation

Use **JDK 25 or later** (not just a Java Runtime), confirming `java`, `javac`, and `javap` belong to the right toolchain:

```bash
java -version
javac -version
javap -version
```

**Note:** `javap -version` displays the tool's release info. Use `java -version` along with toolchain config to cross-check the actual JDK running. **Do not** run `javac --release 25` with JDK 21; older compilers do not accept newer source levels.

| Milestone | Status of Compact Source / Instance Main | Recommended Learning Approach in 2026 |
|---|---|---|
| JDK 21/22 | Preview steps prior to Java 23; console I/O APIs differed. | Historical reference only; do not use old preview code as current examples. |
| **JDK 23** | **JEP 477 — third preview**, named *Implicitly Declared Classes and Instance Main Methods* at the time. | Understand origin of the idea; do not instruct running Java 23 in production. |
| **JDK 24** | **JEP 495 — fourth preview**, named *Simple Source Files and Instance Main Methods*. | Next design stage; do not mix 24's `--enable-preview` into JDK 25. |
| **JDK 25 LTS** | **JEP 512 — final**, named *Compact Source Files and Instance Main Methods*. | **Recommended practice baseline**: compile/run without preview. |
| **JDK 26/27** | Inherits JDK 25's **official** syntax. | Can use `--release 25` to build target-25 classfiles when tools support it. |

### Exercise Scope

All commands below are run by the learner in a **dedicated lab directory** containing files like `Hello.java`, `ArgsDemo.java`, and `ReportCli.java`. **They are not commands the Worker runs on the learning platform repository**. Programs are standalone sources unless explicitly noted as snippets/intentionally broken. On Windows, use **PowerShell**; on Linux/macOS, use a Bash-compatible shell.

## 2. Mental Model: One Source, Two Execution Paths

```text
                       Hello.java
             (compact compilation unit)
                           |
            +--------------+---------------+
            |                              |
            v                              v
    java Hello.java                 javac --release 25
     SOURCE-FILE MODE                     Hello.java
            |                              |
      internal javac                       v
        in memory                      Hello.class
            |                         (saved on disk)
            v                              |
        JVM runs                           v
      program right away               java Hello
            |                         CLASS-FILE MODE
            v                              |
      Prints output, exits                 v
      DOES NOT emit .class             JVM loads class
                                      from classpath
```

Do not conflate these two paths into a vague description like “`java` runs source code so Java doesn't compile”. **Java still needs compilation into an executable form for the JVM**. In **source-file mode**, `java` orchestrates compilation **in memory** and runs the result; in the **explicit `javac` path**, the `.class` artifact exists on disk and can be packaged/inspected/re-run.

### Direct Comparison

| Criterion | `java Hello.java` | `javac Hello.java` then `java Hello` |
|---|---|---|
| Purpose | Quickly test/run a source-file program. | Build reusable bytecode for running/testing/packaging. |
| Where does compilation happen? | `java` triggers compiler **in memory**. | `javac` compiles explicitly. |
| Does `Hello.class` exist afterwards? | **Not created by source-file mode**. | **Yes** when compilation succeeds. |
| Launcher input | **Path to `.java`**. | **Launchable class name** on classpath/module path. |
| After editing source | Next `java Hello.java` uses new source. | **Must re-run `javac`** for `.class` to include changes. |
| When source has errors | Compiler reports errors during launch step. | `javac` reports errors; old class may linger if build isn't cleaned. |
| JDK dependency | JDK must understand source syntax/APIs. | Compiler JDK understands source; runtime must understand classfile and build APIs. |
| Can inspect bytecode file? | No default `.class` output to inspect. | Yes, using `javap`, `jar`, and class-file analyzers. |
| Needs preview in Java 25+? | **No.** | **No.** |

**Easy-to-miss detail:** if `Hello.class` already exists in the directory from an earlier build, running `java Hello.java` still **prioritizes source-file mode** because the argument is a `.java` file; running `java Hello` finds the **compiled class**, which may be an **older version**. This is a common cause of “I edited the code but output didn't change” bugs.

## 3. Minimal Example: Running `Hello.java` Directly

Create a file named **`Hello.java`**, UTF-8 encoded, with:

```java
void main() {
    IO.println("Xin chào từ compact source Java 25!");
}
```

**No** `package`, no explicit `class Hello`, no `public static`. This is still a **valid Java program** on JDK 25+. The compiler generates an **implicitly declared class** to house `main`.

From the directory containing the file, run:

```bash
java Hello.java
```

Output:

```text
Xin chào từ compact source Java 25!
```

### 3.1. Steps Performed by the JVM / Launcher

1. The launcher receives the first non-option argument **`Hello.java`**.
2. Because it is an existing file ending in `.java`, the launcher enters **source-file mode**.
3. The Java compiler interprets `void main()` in a **compact compilation unit** and the implicitly declared class.
4. The compiler generates the class representation **in memory**, without writing `Hello.class` to the source directory as an output of this invocation.
5. The launcher selects the launchable `void main()`, creates an instance of the implicit class, and invokes the method.
6. The JVM executes `IO.println` and terminates the process.

**Important:** `IO` in the example is **`java.lang.IO` finalized in JDK 25**, not an arbitrary helper, and you should not use the `java.io.IO` path from certain Java 23 preview materials. `IO.println(Object)` is a static method called via **the `IO` class name**; JDK 25 **does not auto-import static methods of `IO`**. Writing `println("...");` without a matching static import can make the compiler report `cannot find symbol`.

### 3.2. Pinning the Source Version While Using JDK 27

If the machine runs **JDK 27** while a project wants the Java 25 contract:

```bash
java --source 25 Hello.java
```

`--source 25` in **source-file mode** instructs the compiler to apply source/APIs corresponding to **Java 25** (effectively imposing constraints equivalent to `--release 25` on the launcher's compilation). It **does not force the running JVM to become JDK 25**: you are still executing on JDK 27. To verify a real Java 25 runtime, run on **JDK 25** or a CI job using that runtime.

**Do not run `java --release 25 Hello.java`**: `--release` is a **`javac`** option, whereas the `java` source-file launcher takes **`--source 25`**.

### 3.3. Both Ways to Run Need No Preview

```bash
# Valid with JDK 25/27:
java Hello.java
java --source 25 Hello.java

# No need to enable for compact source alone:
# java --enable-preview Hello.java
```

If old documentation requires `java --enable-preview Hello.java` because the syntax was preview in Java 23/24, update the practice lesson to **JDK 25+**, rather than continuing to publish a preview-dependent example.

## 4. Explicitly Compiling to `Hello.class` and Re-Running

Use the **exact same `Hello.java`** from Section 3, without adding `class`.

### 4.1. Simplest Way: Emit Class Beside Source

```bash
javac --release 25 Hello.java
java Hello
```

After `javac` succeeds, standard JDK 25/27 implementations typically produce:

```text
practice/
  Hello.java
  Hello.class
```

Output of `java Hello`:

```text
Xin chào từ compact source Java 25!
```

**Do not run `java Hello.class`.** In **class-file mode**, the main argument is the **binary name of the class**, not a `.class` filename path. Meanwhile `java Hello.java` selects source-file mode, compiling the source right before running. The file extension in the command matters.

### 4.2. Recommended Approach for Multi-File Exercises: Separate `out/`

Create the output directory **using the command suited to your OS**:

**Bash (Linux/macOS):**

```bash
mkdir -p out
javac --release 25 -d out Hello.java
java -cp out Hello
```

**PowerShell (Windows):**

```powershell
New-Item -ItemType Directory -Force -Path out | Out-Null
javac --release 25 -d out Hello.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }
java -cp out Hello
if ($LASTEXITCODE -ne 0) { throw "java failed" }
```

Verify:

```text
practice/
  Hello.java
  out/
    Hello.class
```

`-d out` instructs `javac` to output compiled files into the prepared directory. `-cp out` tells the JVM to search for binaries in **out**; if files are in another directory, pick the matching classpath. Using `-d` avoids **mixing `.class` with `.java`** and reduces the risk of accidentally running stale binaries.

### 4.3. The Name `Hello.class` Is an Implementation Detail, Not an Arbitrary API Type

Oracle documents that compilers typically pick **`Hello`** from the `Hello.java` filename as the **implicit class name for execution**, but naming of an implicitly declared class is determined by the **host system/implementation**. Therefore:

- In instructions using javac/JDK 25, **`Hello.class`** and **`java Hello`** represent **common behavior documented and supported by Oracle**.
- In **Java source**, you **cannot use `new Hello()`, `Hello.class`, or declare `Hello x;` to reference the implicit class by name** like a user-defined class; the JLS does not expose the implicit class name as an explicit source reference.
- Do not turn the compiler-chosen binary name into a **public library API** or design package/module architecture around it.
- When needing APIs reusable from other sources, use ordinary **explicit named classes, packages, and tests** following standard Java architecture.

### 4.4. Spotting Stale Output

Try in an isolated environment:

1. Compile `javac --release 25 Hello.java`.
2. Edit the literal from `"Java 25!"` to `"Java mới!"` and **save the file**.
3. Run **`java Hello.java`**: sees the new text because the compiler processes the updated source.
4. Run **`java Hello`**: may still show the old text because `Hello.class` has not been recompiled.
5. Re-run `javac --release 25 Hello.java`, then `java Hello`: now both match.

This is an experiment in **artifact freshness**, not Java caches “going wrong”. Use a build tool/CI with an explicit compilation step so stale outputs are never distributed.

## 5. Using `javap` to Inspect the Generated Class File

When `javac` compiles compact source, the output is still a **class file conforming to the JVM class-file format**. You can verify that directly instead of guessing that compact source is interpreted directly by the JVM.

### 5.1. Compile Before Inspecting

```bash
# Run in the directory containing Hello.java.
javac --release 25 Hello.java
javap -p -c Hello
```

Depending on the compiler, output may include:

```text
final class Hello {
  Hello();
  void main();
  ...
}
```

**This is an illustrative excerpt**, not reproducing all bytecode instructions: names, flags, method order, and compiler optimizations can differ across JDKs. Key facts:

- A **real class** is generated, typically **`Hello`** on the current JDK.
- The class has a **default zero-argument constructor** provided by the compiler.
- `main` can be an **instance method**; the JVM launcher has the mechanism to select and invoke it.
- `javap` analyzes the compiled file and **does not modify** source or class.

### 5.2. Viewing Class-File Version

```bash
javap -verbose Hello
```

In the verbose output, locate:

```text
major version: 69
```

**69** is the **major version corresponding to Java 25**. If recompiled with **JDK 27** using `javac --release 25`, the target remains Java 25, so classfile major remains **69** (if the compiler supports it). If compiled targeting Java 27 via `javac --release 27`, classfile major is **71**. These numbers help identify binary/runtime mismatch errors, not the “modernity” of the algorithm inside.

| Target | Compiler Command | Class File Major | Required Runtime |
|---|---|---|---|
| JDK 25 | `javac --release 25 Hello.java` | **69** | Compatible Java 25+. |
| JDK 27 | `javac --release 27 Hello.java` | **71** | Compatible Java 27+. |
| Target 25 build on JDK 27 | `javac --release 25 Hello.java` | **69** | Compatible Java 25+; still requires runtime tests. |

**Do not use `javac --release 23`** for the **final** compact source program here. In Java 23, this source form was still preview, and a JDK 25/27 compiler **does not re-enable past release preview syntax** via `--release 23`.

### 5.3. Checking Where Files Live When Using `-d out`

```bash
# After creating the out directory and compiling:
javap -classpath out -p -c Hello
javap -classpath out -verbose Hello
```

`javap -classpath out` reads `Hello.class` from the output directory, not from source. Omitting `-classpath out` may cause the tool to:

- Fail to find the class if the current directory contains no output.
- Read **a different old `Hello.class`** on the default classpath, yielding unexpected results.

Therefore, **supply the right classpath** to inspection tools, just as with `java -cp out Hello`.

### 5.4. Do Not Confuse Binary Name With Java Source-Level Name

Learners sometimes assume:

```java
// INTENTIONALLY INVALID in other Java source:
// Hello demo = new Hello();
// System.out.println(Hello.class);
```

An implicitly declared class does not allow programmers to **reference it directly by name in source**, even though `javap` may display the binary name `Hello`. It exists to yield a runnable program, **not to become a public API that other classes can import**. When needing a reusable class, create an explicit named class.

## 6. Receiving Command-Line Arguments With `void main(String[] args)`

Compact source files are not limited to `void main()`. An **instance `main` method with a `String[]` parameter** is also a valid entry point on JDK 25+.

### 6.1. Complete Code: `ArgsDemo.java`

Create file:

```java
void main(String[] args) {
    if (args.length != 2) {
        System.err.println(
                "Usage: java ArgsDemo.java <label> <count>");
        System.exit(2);
        return;
    }

    String label = args[0];
    int count;
    try {
        count = Integer.parseInt(args[1]);
    } catch (NumberFormatException badNumber) {
        System.err.println("count must be an integer");
        System.exit(2);
        return;
    }

    if (label.isBlank() || count < 1 || count > 5) {
        System.err.println("label must be nonblank; count must be 1..5");
        System.exit(2);
        return;
    }

    for (int index = 1; index <= count; index++) {
        IO.println(index + ": " + label);
    }
}
```

**Run directly:**

```bash
java ArgsDemo.java Java 3
```

Output:

```text
1: Java
2: Java
3: Java
```

**Explicitly compile then run with same args:**

```bash
javac --release 25 ArgsDemo.java
java ArgsDemo Java 3
```

Output remains the three lines above. In class-file mode, `ArgsDemo` is the **binary launch target**; the two strings `Java` and `3` are still passed into `String[] args` of instance `main`.

### 6.2. Placing Arguments After the Source Filename

```bash
java ArgsDemo.java "Hello World" 2
java --source 25 ArgsDemo.java "Hello World" 2
```

Both commands pass **two arguments** to the program: `"Hello World"` and `"2"`. The quotes belong to the shell, not characters inside `args[0]`. Output:

```text
1: Hello World
2: Hello World
```

**Place JVM options before the source file**:

```bash
java -Xmx256m ArgsDemo.java Java 2
```

`-Xmx256m` is a **JVM option**; after `ArgsDemo.java`, `Java 2` is treated as **program arguments**. If you write `java ArgsDemo.java -Xmx256m`, then `-Xmx256m` becomes a **program argument**, no longer configuring the JVM heap.

### 6.3. Input Validation Remains Necessary

Try these commands:

```bash
java ArgsDemo.java
java ArgsDemo.java Java not-a-number
java ArgsDemo.java Java 1000000000
java ArgsDemo.java "" 1
```

These are **negative tests**: examples intentionally handling invalid input, printing messages to **stderr**, and exiting with **exit code 2**. In Bash, check `echo $?` right after the command; in PowerShell, check `$LASTEXITCODE`. Do not copy commands containing sensitive data into console logs; real products require argument sanitization and logging policies.

**Caution:** `Integer.parseInt` can throw `NumberFormatException` when input is non-numeric or outside `int` range. The code catches that error. Never treat command-line args as trustworthy just because the source is short.

### 6.4. Why Not Pick `void main()` When Needing `args`?

With `void main()`, the method **has no parameters**, so it receives no `String[] args` from the launcher. If the program needs CLI input, declaring **`void main(String[] args)`** is the direct, explicit path. Do not rely on internal APIs or global state to retrieve arguments the launcher can already supply directly.

## 7. Java 25+ `main` Selection Rules: Avoiding “Wrong Class Ran” Mistakes

Java 25 expands the **launch protocol**. `main` no longer has to be written `public static void main(String[] args)` as in old Java tutorials. A method is **launchable** when named `main`, returning `void`, with suitable visibility, accepting **one `String[]`** or **no parameters**; it can be **static or instance**.

### 7.1. If Both `main`s Exist, the `String[]` Version Is Selected

Create **`MainChoice.java`**:

```java
void main() {
    IO.println("MAIN no args");
}

void main(String[] args) {
    IO.println("MAIN with String[]: " + args.length);
}
```

Run:

```bash
java MainChoice.java
java MainChoice.java a b
```

Output:

```text
MAIN with String[]: 0
MAIN with String[]: 2
```

**Explanation:** If a launchable `main(String[] args)` exists, the launcher **prioritizes it**, even when the actual argument count is 0. `void main()` is selected only when **no suitable `main(String[])` exists**.

### 7.2. Instance or Static?

```java
// Both styles can launch in appropriate sources/classes:
void main() {
    IO.println("instance");
}
```

```java
static void main() {
    IO.println("static");
}
```

The two blocks are **two separate examples**; do not merge them into one file because their `main()` signatures would collide. With an instance method, the launcher creates a suitable instance and invokes the method; with a static method, no instance is needed to invoke the method.

**Do not use `private void main()` as an entry point.** Java 25 rules for launchable methods require **public/protected/package** visibility, not `private`. Do not infer from a class being able to call its own private methods that the launcher is allowed to as well.

### 7.3. Signatures to Avoid in Compact Programs

| Declaration | Launchable? | Why |
|---|---|---|
| `void main()` | **Yes** | Parameterless instance main, standard JDK 25+. |
| `void main(String[] args)` | **Yes** | Instance main receiving arguments. |
| `static void main(String[] args)` | **Yes** | Static main receiving arguments. |
| `public static void main(String... args)` | **Yes** | Varargs equivalent in signature to array parameter. |
| `int main()` | **No** | Return type must be `void`. |
| `void main(int value)` | **No** | Accepts only no-args or `String[]`. |
| `private void main()` | **No** | Visibility unsuitable for launch protocol. |
| `void start()` | **No** | Entry method name must be `main`. |

**Checking tip:** for “no main method” errors or compiler rejection of compact source, verify **signature and visibility** before debugging classpath or JVM issues.

## 8. Implicit Imports, Helper Methods, and Instance State

Java 25 compact source allows declaring **fields, methods, nested classes, and interfaces** directly outside an explicit top-level class; the compiler treats them as **members of the implicit class**. This works nicely for short scripts/CLIs without making every helper method `static`.

### 8.1. Complete File `WordsReport.java` — Zero `import` Lines

```java
String title = "Thống kê từ";

Map<String, Long> countWords(List<String> words) {
    return words.stream().collect(Collectors.groupingBy(
            Function.identity(),
            TreeMap::new,
            Collectors.counting()));
}

void main() {
    List<String> words = List.of("java", "compact", "java");
    Map<String, Long> counts = countWords(words);

    IO.println(title);
    IO.println(counts);

    if (!counts.equals(Map.of("compact", 1L, "java", 2L))) {
        throw new AssertionError("Wrong counts");
    }
}
```

Run:

```bash
java WordsReport.java
```

Output:

```text
Thống kê từ
{compact=1, java=2}
```

**Why do `List`, `Map`, `TreeMap`, `Function`, and `Collectors` need no imports?** JDK 25 applies an **implicit module import `import module java.base;`** to every **compact compilation unit**; public types exported from `java.base` packages are brought into on-demand import scope. Ordinary classes **do not automatically receive that whole implicit module import**.

### 8.2. `java.lang.IO` Is a Standard Class, Not a Static Import

```java
void main() {
    IO.println("Đúng cú pháp JDK 25+");
    // println("Không có implicit static import"); // INTENTIONALLY INVALID.
}
```

Writing `IO.` explicitly is the current standard. If preferring to call unqualified `println(...)`, you can **write explicitly**:

```java
import static java.lang.IO.println;

void main() {
    println("Đã import static rõ ràng");
}
```

**Do not treat auto-imported `println(...)` as a final feature of compact source.** Earlier preview versions had different console I/O mechanisms, whereas current Java 25/27 guides use **`java.lang.IO`**; source-file mode is solely a launch mode, **not automatically enabling arbitrary static imports**.

### 8.3. Accessing APIs Outside `java.base` Still Requires Imports/Configuration

`java.sql.Date` belongs to **module `java.sql`**, not `java.base`. Example:

```java
import java.sql.Date;

void main() {
    Date date = Date.valueOf("2025-09-16");
    IO.println(date.toLocalDate());
}
```

Run directly with full JDK 25:

```bash
java SqlDateDemo.java
```

**Prerequisite:** the source above is saved as `SqlDateDemo.java`. `import java.sql.Date;` is a **single-type import**, cleanly selecting `java.sql.Date` and avoiding collision with `java.util.Date` implicitly module-imported from `java.base`. When using libraries/modules not in default module roots or a stripped-down runtime image, configure classpath/module path and module resolution accordingly; `import` does not add missing modules to a runtime image.

### 8.4. Limitations of the Implicit Class

Under JEP 512 and the Java Language Specification, an implicitly declared class:

- Is a **final top-level class** in the **unnamed package**, belonging to the **unnamed module**, with non-public access.
- **Extends `Object`**, declaring no additional interfaces on the implicit class itself.
- Has an implicitly generated **default zero-parameter constructor**; you **cannot declare custom constructors** for the implicit class.
- Can contain **fields, methods, and nested declarations** per valid class-member rules; **does not** allow writing a package declaration to put the implicit class into a named package.
- Must have **at least one launchable `main`**.
- Cannot be referenced directly by a source-level type name, making it suited as a **program entry point**, not a shared public type.

**Note on side effects:** instance field initialization still executes when the launcher creates an instance to invoke `main`. Avoid putting unexpected network calls, file writes, or secret accesses into initializers merely because the program is short. Helpers should have clear side effects, be testable, and follow proper permission models.

## 9. Reading Input With `java.lang.IO` and Handling EOF

In introductory exercises, input sometimes comes from **keyboard/standard input** rather than command-line args. JDK 25 adds the standard **`java.lang.IO`** class with static methods:

| Method | Effect | Notes |
|---|---|---|
| `IO.print(Object)` | Prints value without trailing newline. | For simple console output only. |
| `IO.println(Object)` | Prints value followed by newline. | Does not replace structured logging systems. |
| `IO.println()` | Prints an empty line. | Similar console operation. |
| `IO.readln()` | Reads one line from `System.in`. | Returns `null` when EOF is reached with no data. |
| `IO.readln(String prompt)` | Prints prompt then reads one line. | Does not validate input; may block indefinitely if user enters nothing. |

### 9.1. Complete File `AskName.java`

```java
void main() {
    String name = IO.readln("Tên của bạn: ");

    if (name == null) {
        System.err.println("Đã hết dữ liệu nhập (EOF).");
        return;
    }

    name = name.strip();
    if (name.isEmpty()) {
        System.err.println("Tên không được để trống.");
        return;
    }

    IO.println("Xin chào, " + name + "!");
}
```

**Run interactively:**

```bash
java AskName.java
```

When prompted, enter e.g. `An` and press Enter:

```text
Tên của bạn: An
Xin chào, An!
```

**Run non-interactively** (ASCII string, safe for shell demos):

```bash
echo An | java AskName.java
```

With standard input piped in, display may differ regarding how the terminal echoes the prompt and typed line, while the processed greeting remains `Xin chào, An!`. `echo` works in Bash and PowerShell for simple ASCII examples; for Unicode/complex data in CI, check shell and input-source encodings.

### 9.2. Do Not Mix Multiple Mechanisms Reading the Same `System.in`

The `java.lang.IO` Javadoc warns: `readln` methods may **buffer more bytes than needed for the current line**. After calling `IO.readln`, continuing to use other readers on `System.in` has **unspecified behavior** under this contract.

**Do not write:**

```java
// Not recommended to mix readers on the same System.in:
// String first = IO.readln();
// Scanner scanner = new Scanner(System.in);
// String second = scanner.nextLine();
```

**Choose one reading mechanism** and use it consistently throughout the program's lifecycle. For complex parsers or data streams, use `BufferedReader` or another suitable API instead of `IO`, but never mix it with `IO.readln` on the same input source.

### 9.3. Watch Out for EOF and Sensitive Inputs

`IO.readln` can return **`null`**, not always an empty string. Programs must check `null` **before calling `strip()`/`isBlank()`**. Do not use `IO.readln("Mật khẩu: ")` to collect real passwords assuming it is safe input: the terminal may echo characters, logs may capture them, and data still requires protection. When capturing secrets interactively, use an appropriate console mechanism, manage retention, and avoid echoing/displaying sensitive data.

## 10. Capstone Exercise: `ReportCli.java` Runnable in Both Modes

**Purpose:** provide an example larger than `Hello` yet still suited to compact source: reads command-line arguments, validates input, calculates accurately with `BigDecimal`, prints deterministic output, and verifies the compiled class matches source-file mode. This is an **illustrative billing exercise**, not a production invoicing/financial system.

### 10.1. Problem Statement

The CLI takes three arguments:

```text
<sku> <quantity> <unit-price>
```

Example: `ITEM-1 3 19.50`. Business rules:

- `sku` is not empty or whitespace-only.
- `quantity` is an integer from **1 to 1000**.
- `unit-price` is a **nonnegative** decimal with at most two decimal places.
- `total = quantity × unit-price`, printed with two decimal places.
- On invalid input: print message to **stderr**, return **exit code 2**.

### 10.2. Complete Source `ReportCli.java`

```java
record Receipt(
        String sku,
        int quantity,
        BigDecimal unitPrice,
        BigDecimal total) { }

Receipt calculate(
        String sku, int quantity, BigDecimal unitPrice) {
    if (sku == null || sku.isBlank()) {
        throw new IllegalArgumentException("SKU is blank");
    }
    if (quantity < 1 || quantity > 1000) {
        throw new IllegalArgumentException("Quantity must be 1..1000");
    }
    if (unitPrice.signum() < 0 || unitPrice.scale() > 2) {
        throw new IllegalArgumentException(
                "Unit price must be nonnegative with at most 2 decimals");
    }

    BigDecimal normalized = unitPrice.setScale(2);
    BigDecimal total = normalized
            .multiply(BigDecimal.valueOf(quantity))
            .setScale(2);

    return new Receipt(sku.strip(), quantity, normalized, total);
}

void main(String[] args) {
    if (args.length != 3) {
        System.err.println(
                "Usage: java ReportCli.java <sku> <quantity> <price>");
        System.exit(2);
        return;
    }

    try {
        int quantity = Integer.parseInt(args[1]);
        BigDecimal unitPrice = new BigDecimal(args[2]);
        Receipt report = calculate(args[0], quantity, unitPrice);

        IO.println("SKU: " + report.sku());
        IO.println("Quantity: " + report.quantity());
        IO.println("Unit price: " + report.unitPrice());
        IO.println("Total: " + report.total());
    } catch (IllegalArgumentException error) {
        System.err.println("Invalid input: " + error.getMessage());
        System.exit(2);
    }
}
```

**Note:** `NumberFormatException` **extends `IllegalArgumentException`**, so `catch (IllegalArgumentException error)` in the full program already catches **both number-parsing errors and business-validation errors**. Do not write `catch (NumberFormatException | IllegalArgumentException)` because multi-catch cannot contain two alternatives in a parent–child relationship. **The source above already uses a valid `catch` and can be copied directly.**

### 10.3. Run Directly (Source-File Mode)

From the directory containing `ReportCli.java`:

```bash
java ReportCli.java ITEM-1 3 19.50
```

Output:

```text
SKU: ITEM-1
Quantity: 3
Unit price: 19.50
Total: 58.50
```

### 10.4. Compile Explicitly and Run Classfile

**Bash:**

```bash
mkdir -p out
javac --release 25 -d out ReportCli.java
java -cp out ReportCli ITEM-1 3 19.50
```

**PowerShell:**

```powershell
New-Item -ItemType Directory -Force -Path out | Out-Null
javac --release 25 -d out ReportCli.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }
java -cp out ReportCli ITEM-1 3 19.50
if ($LASTEXITCODE -ne 0) { throw "java failed" }
```

The output matches Section 10.3, because it uses **the exact same source and business logic**. The `out/` output typically contains:

```text
out/
  ReportCli.class
  ReportCli$Receipt.class
```

Why are there **two class files**? `Receipt` is a **nested record declaration** at member level inside the implicitly declared class; it also needs its own JVM representation. Compilers may emit additional helper files depending on implementation; the takeaway is that **one source does not necessarily emit just one `.class`**, especially with nested types.

### 10.5. Negative Comparison: Invalid Input

```bash
java ReportCli.java ITEM-1 0 19.50
java ReportCli.java ITEM-1 3 -1.00
java ReportCli.java ITEM-1 3 19.999
java ReportCli.java ITEM-1 not-int 19.50
java ReportCli.java "" 3 19.50
```

Each line is a **negative test** and should yield **exit code 2** with an appropriate message. Switch to class-file mode via:

```bash
java -cp out ReportCli ITEM-1 0 19.50
```

and verify **equivalent** errors. Do not compare entire stderr byte-for-byte across JDKs if error messages vary by version/JVM; assert **exit code, error category, and business response**.

### 10.6. Key Takeaways

- Even without a top-level class declaration, the source still has a **helper method `calculate`**, record `Receipt`, and full input validation.
- `BigDecimal` and `List`/`String` come from `java.base`, so they are usable via implicit module import.
- Monetary values are constructed from the **string `"19.50"`**, avoiding `double` binary rounding inaccuracies.
- Only decimals with scale at most 2 are accepted; real financial logic also requires **currency, rounding, tax, overflow/range, authorization, and audit**.
- Running source mode and compiled mode **must yield identical application results**, though their artifacts and lifecycles differ.

## 11. From a Single Script File to a Structured Application

Compact source files support **learning/programming in the small**: a short entry point, helper methods, fields, and nested types, without declaring a class on line one. As requirements grow, using **explicit named classes/packages/modules** generally improves code management and testing.

### 11.1. Rewriting `Hello.java` Into an Ordinary Class

**Compact version:**

```java
String greeting() {
    return "Xin chào!";
}

void main() {
    IO.println(greeting());
}
```

**Ordinary class version `HelloApp.java`:**

```java
public final class HelloApp {
    String greeting() {
        return "Xin chào!";
    }

    void main() {
        IO.println(greeting());
    }
}
```

Starting in JDK 25, an **instance `main` method** can still serve as the entry point of an **ordinary class**, not just compact source. Run:

```bash
javac --release 25 HelloApp.java
java HelloApp
```

What changed is that you **have the explicit type `HelloApp`** to organize sources, add packages, tests, or other contracts. Code does not become “a different Java language” when moving from compact to ordinary.

### 11.2. Compiling a Class Into a Package Directory

When a package is needed:

```java
package example.app;

public final class HelloApp {
    public static void main(String[] args) {
        System.out.println("Hello app");
    }
}
```

Save under **`src/example/app/HelloApp.java`** and run:

```bash
mkdir -p out
javac --release 25 -d out src/example/app/HelloApp.java
java -cp out example.app.HelloApp
```

This is an **ordinary source** with a named package; use the **fully qualified class name** `example.app.HelloApp` when launching the compiled binary. Unlike an implicitly declared class in compact source, the `HelloApp` type in package `example.app` now has a **source-level name usable** by other accessible code.

**Do not add `package example.app;` to the compact file `Hello.java` expecting it to remain an implicit-class compact compilation unit.** Compact compilation units belong to the unnamed package per the JLS; when needing a package, write an ordinary class.

### 11.3. When Should You Upgrade Structure?

| Scenario | Compact Source | Ordinary Class / Package / Module |
|---|---|---|
| 10–100 line demos, textbook examples, API trials | **Very suitable**. | May feel like too much boilerplate. |
| Personal CLI using a few helpers | **Suitable** if handling args, I/O, and errors properly. | Use if needing multiple files and broad tests. |
| Public library/API with `javadoc` and binary compatibility | **Not suitable as a public type**. | **Prefer** explicit types/packages and API contracts. |
| Service with DI, security, multi-module builds, deployments | Only suits prototypes or tiny entry points. | **Prefer** clear architecture and lifecycle tests. |
| Artifact needing stable main class in manifest/package | Works once toolchain-tested, though implicit class name is an implementation detail. | **Prefer** explicit class to avoid ambiguity. |
| Java 25 lesson introducing `List` without packages yet | **Yes**, implicit module import `java.base`. | Ordinary source must explicitly/module-import `List`. |

**Principle:** transition from compact source to ordinary class when **system complexity** demands it, not because compact source is a “toy” or because class syntax is universally superior. Shared objects, module configuration, security/authorization, and testability are the real drivers.

## 12. Common Errors When Running Source and Classfiles

| Symptom / Command | Cause | Fix |
|---|---|---|
| `java Hello.java` says file not found | Wrong CWD, file in another directory, or actual extension is `.txt`. | `cd` to right directory; use exact path and `.java`. |
| `javac --release 25` reports invalid/unsupported source release | `javac` belongs to an older JDK. | Upgrade to **JDK 25+**, verify `javac -version`. |
| `void main()` rejected on JDK 21 | Compact source syntax was not final/supported on older baselines. | Learn with JDK 25+, or use ordinary `public static void main` if Java 21 is required. |
| `IO.println` cannot find `IO` | Runtime/compiler too old or source target older than Java 25. | Use `java.lang.IO` of JDK 25+, or `System.out.println` on older Java. |
| Calling `println(...)` without `IO.` errors | Static methods of `IO` are **not** implicitly static-imported. | `IO.println(...)` or `import static java.lang.IO.println;`. |
| `javac` succeeds yet `java Hello` cannot find class | `Hello.class` is not on the classpath. | Use `java -cp out Hello` if built with `-d out`. |
| `java Hello.class` errors | Launcher expects **class name**, not `.class` file. | Write `java Hello` or `java -cp out Hello`. |
| `java Hello` prints old output after editing `Hello.java` | `Hello.class` **was not recompiled**. | Re-run `javac` or run `java Hello.java` for updated source. |
| `java Hello.java` does not create `Hello.class` | Source-file mode compiles **in memory**, emitting no classfile by default. | Use `javac Hello.java` if needing an on-disk artifact. |
| `java -cp out Hello` fails though `Hello.java` exists | `out/` lacks compiled class or wrong name. | Compile `javac --release 25 -d out Hello.java`, check output. |
| `java --release 25 Hello.java` reports unknown option | `java` launcher uses `--source`, `javac` uses `--release`. | `java --source 25 Hello.java` or `javac --release 25`. |
| Running `ArgsDemo.java` missing arguments | Code indexes `args` yet CLI did not supply enough. | Check `args.length` and print usage before accessing. |
| `Integer.parseInt` throws error | Input is non-integer or out of range. | Catch `NumberFormatException` and return proper exit code. |
| `IO.readln()` returns `null` | Standard input reached EOF. | Check `null` before string operations. |
| Java 25 target classfile fails on JDK 21 | Classfile major **69** is unsupported by older JVM. | Choose minimum runtime 25 or keep source/APIs JDK 21 compatible. |
| Adding `package` to compact source errors | Compact compilation unit belongs to unnamed package. | Use an ordinary named class if needing a package. |
| Referencing `new Hello()` from other Java source fails | Implicitly declared class has no referenceable source-level name. | Create an explicit named class to share. |
| `javadoc` emits no public docs for implicit class | Implicit class does not define a public reusable API. | Use an ordinary explicit class when public API docs are needed. |
| `java Hello.java` does not run annotation processors like Gradle build | Source-file mode **does not replace full build pipelines**; annotation processing is disabled per launcher contract. | Build via `javac`/Maven/Gradle if processors and generated sources are needed. |

### Distinguishing Errors by Stage

```text
java Hello.java                 javac Hello.java && java Hello
     |                                  |
     v                                  v
Source-file mode                      Compile step
  parse/source/API errors  <--------- compiler diagnostics
     |                                  |
     v                                  v
  in-memory class                  persistent Hello.class
     |                                  |
     v                                  v
  JVM execute                       JVM class loading
     |                                  |
 runtime exceptions              classpath/version/errors
```

For any error, record the **full command**, `java -version`/`javac -version`, working directory, args with **secrets redacted**, output path, and stderr. Do not bypass JDK checks or suppress errors with “magic” flags while ignoring root causes.

## 13. Integrating Source-File Mode and Compiled Mode Testing

A project using compact source in CI should not merely check “`Hello.java` prints right”. It should verify **each pipeline stage**: syntax/APIs, input/output, binary target, runtime version, and re-running the artifact without source.

### 13.1. Acceptance Matrix

| Test | Key Command | Passing Condition |
|---|---|---|
| **S1: run source** | `java Hello.java` | Prints greeting; no explicit `javac` step needed. |
| **S2: no class emitted** | Run S1 in a **fresh, clean** directory then inspect filesystem. | Source-file mode does not emit `Hello.class` onto disk like `javac`. |
| **C1: build bytecode** | `javac --release 25 Hello.java` | `Hello.class` exists and exit code 0. |
| **C2: run binary** | `java Hello` | Identical behavior to source-file mode. |
| **C3: separate build output** | `javac --release 25 -d out Hello.java`, `java -cp out Hello` | Runs properly when classpath points to `out`. |
| **C4: class-file major** | `javap -classpath out -verbose Hello` | Target 25 yields major **69**. |
| **A1: CLI arguments** | `java ArgsDemo.java Java 3` and `java ArgsDemo Java 3` | Identical three output lines; binary precompiled. |
| **A2: CLI invalid input** | `java ArgsDemo.java Java xxx` | Clear stderr and **exit code 2**. |
| **M1: `main` overload** | `java MainChoice.java a b` and no args | Launcher prioritizes `main(String[])` in both cases. |
| **I1: implicit imports** | `java WordsReport.java` | `List/Map/Collectors` work from `java.base` without explicit import. |
| **I2: `IO` class** | `java AskName.java` | Reads input line, handles EOF and blank names properly. |
| **R1: report** | `java ReportCli.java ITEM-1 3 19.50` | Total **58.50**, prints exact SKU/quantity/price. |
| **R2: report binary** | `javac --release 25 -d out ReportCli.java` then `java -cp out ReportCli ...` | Matches R1; nested record gets its own classfile. |
| **V1: JDK 27 target 25** | Run JDK 27 `javac` with `--release 25` | Valid source, bytecode major **69**. |
| **V2: runtime 25** | Run target-25 classfile on real JDK 25 | No accidental reliance on JDK 27 APIs. |
| **N1: no main** | Compact file missing launchable `main` | Compiler rejects or launcher reports proper error. |
| **N2: wrong classpath** | Run `java -cp missing Hello` | Clear class-loading error, distinct from compiler. |
| **N3: stale class** | Edit source then run only `java Hello` | Confirms artifact wasn't rebuilt; `java Hello.java` uses new content. |

### 13.2. Comparing Output Between the Two Execution Paths

**Bash**, once `Hello.java` exists:

```bash
mkdir -p out
java Hello.java > direct.txt
javac --release 25 -d out Hello.java
java -cp out Hello > compiled.txt
diff -u direct.txt compiled.txt
```

If `diff` shows no differences, stdout from both paths matches. In **real CI**, check exit codes of each command, not only the diff. `direct.txt` and `compiled.txt` are **artifacts learners create in their practice directory**, not files the Worker saves into the Knowledge module.

**PowerShell**:

```powershell
New-Item -ItemType Directory -Force -Path out | Out-Null
$direct = & java Hello.java
if ($LASTEXITCODE -ne 0) { throw "direct run failed" }

javac --release 25 -d out Hello.java
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

$compiled = & java -cp out Hello
if ($LASTEXITCODE -ne 0) { throw "compiled run failed" }

if (($direct -join [Environment]::NewLine) -ne
        ($compiled -join [Environment]::NewLine)) {
    throw "Different stdout between direct and compiled modes"
}
Write-Output "PASS: direct output equals compiled output"
```

**Note:** `Hello` only prints one line, keeping this comparison simple. For larger CLIs, check stderr, exit codes, locale/encoding, blank lines, and multiple arguments. Do not compare timestamps, random UUIDs, or non-deterministic outputs by string equality across independent runs.

### 13.3. Positive and Negative Tests Must Be Kept Separate

Do not put `BadMain.java`, `MissingMain.java`, or intentionally broken files into the main build's `javac *.java` glob, or all valid exercises will be blocked. Separate them:

```text
practice/
  positive/
    Hello.java
    ArgsDemo.java
    WordsReport.java
    ReportCli.java
  negative/
    MissingMain.java
    BadSignature.java
  out/
```

This is a suggested layout. **Negative compiler tests** pass when the compiler rejects **for the intended reason**, not simply because the shell command failed to find the file.

### 13.4. Source-File Mode Does Not Replace a Full Build Tool

Per JDK 27 launcher docs, source-file mode:

- Compiles source **in memory**, convenient for direct execution.
- Processes environment options like classpath/module path placed before the filename.
- **Does not run full annotation processing** like builds via `javac`/Maven/Gradle; source-file mode **disables annotation processing** per launcher contract.
- Does not replace **unit/integration tests, resource packaging, code generation, dependency locking, SBOM, signing, or vulnerability scanning**.

For projects needing artifacts runnable on other machines, **compile explicitly**, verify runtime versions, and package with reproducible tooling. `java Hello.java` is a fast, language-compliant tool, not a production distribution system.

## 14. Security, Performance, and Operations

### 14.1. Running Source Is Executing Code, Not a Sandbox

A `.java` file can **read files, make network calls, spawn processes, and read environment variables**, according to the Java process privileges. Running `java unknown.java` **does not isolate untrusted content** just because compilation happens in memory:

- Do not run `.java` files from unverified websites/emails/gists.
- Do not run untrusted demos with administrator/root privileges or in environments holding secrets.
- Use isolated environments with restricted filesystem/network/resources per organizational policy.
- Vet third-party dependencies and native libraries if the app uses external classpath/module path entries.

**Compact source reduces boilerplate; it does not make code inherently safer.**

### 14.2. CLI Arguments and Sensitive Information

Arguments can be exposed in **process listings, shell history, or CI logs** depending on OS/tooling. Do not place passwords, API tokens, or private keys directly in command-line args; use proper secret management and never print secrets to stdout/stderr. `ReportCli.java` uses mock data only.

### 14.3. Do Not Infer Performance From Execution Mode

| Claim | True / False? | Reason |
|---|---|---|
| “`java Hello.java` does not compile.” | **False.** | Compiler runs in source-file mode. |
| “Running `javac` first makes every run much faster.” | **Insufficient basis.** | Eliminates launch-time compile, yet startup/JIT/workload still dominate. |
| “Compact source makes algorithms run faster.” | **False.** | Primarily reduces source boilerplate. |
| “`-d out` makes the program faster.” | **False causality.** | Only changes class file output directory. |
| “A single timing of `Hello` suffices to compare both modes.” | **No.** | Need multiple samples, separating compile, startup, and execution time. |

If a CLI is invoked repeatedly in succession, compiling once to `.class` avoids repeated compile overhead. Still, never cite fixed speedup factors without benchmarking under representative conditions.

### 14.4. Encoding, Locale, and Resources

For sources containing Vietnamese text, save as UTF-8 and optionally compile with:

```bash
javac -encoding UTF-8 --release 25 Hello.java
```

Terminal/font/OS code pages can also affect Unicode output even when the source is valid. If garbled characters appear, inspect encoding across input, output, and console.

For CLIs performing file/network I/O, still apply **timeouts, size limits, input validation, try-with-resources, exit codes, observability, and resource cleanup**. A short file can cause leaks/side effects just like a large program.

### 14.5. Public APIs Should Have Explicit Named Types

An implicit class **cannot be named in Java source** and is unsuitable for export as a public reusable API. JDK 25 Javadoc also states that implicit classes do not define public APIs like explicit classes. When building a library/SDK, use named packages/classes, public contracts, and binary compatibility tests, rather than publishing a compact source's binary name as a long-term promise.

## 15. Hands-On Labs, Grading Rubric, and Review Questions

### 15.1. Lab A — Run Source File Then Generate Classfile

Create `Hello.java` as in Section 3. Record results step by step:

1. Verify practice directory **has no `Hello.class` yet**.
2. Run `java Hello.java`, confirm the greeting line.
3. Verify **no classfile was created by source-file mode**.
4. Run `javac --release 25 Hello.java`.
5. Confirm `Hello.class` exists.
6. Run `java Hello`, compare output with step 2.
7. Run `javap -verbose Hello`, locate **major version 69**.

**Pass:** explain why **`java Hello.java` and `java Hello` are not equivalent**, even when their initial outputs match.

### 15.2. Lab B — Running From an Output Directory

Compile:

```bash
# Create out before running -d.
javac --release 25 -d out Hello.java
java -cp out Hello
```

**Task:** try omitting `-cp out` in a directory **with no old `Hello.class`**, and explain the error. Restore `-cp out`, run `javap -classpath out -p -c Hello`, and describe the **default constructor** and instance `main`.

**Pass:** know that classpath is an explicit input to the launcher/`javap`, not the JVM “automatically knowing the output directory”.

### 15.3. Lab C — Predicting Behavior After Source Changes

After compiling `Hello.java`, edit the output string in `Hello.java` to new content **without recompiling**.

| Command | Which Content Runs? |
|---|---|
| `java Hello.java` | **Newly edited source**. |
| `java Hello` | **Binary from previous compilation**. |
| `javac --release 25 Hello.java` then `java Hello` | **New binary**, reflecting edited source. |

**Pass:** do not confuse stale artifacts with JVM caching or a JDK bug.

### 15.4. Lab D — Using Command-Line Arguments

From `ArgsDemo.java` in Section 6:

1. Run `java ArgsDemo.java Java 3`; must print three lines.
2. Run `java ArgsDemo.java "Hello World" 2`; must print two lines.
3. Run `java ArgsDemo.java Java 0` and `java ArgsDemo.java Java x`; must fail cleanly.
4. Compile `javac --release 25 ArgsDemo.java` and re-run with `java ArgsDemo ...`.
5. Inspect exit codes and stderr; do not look only at stdout.

**Pass:** explain arguments go **after** filename/class name, while JVM options go **before** target.

### 15.5. Lab E — Choosing `main` by Signature

Create `MainChoice.java` from Section 7. Explain why **`void main(String[] args)` is chosen** even when zero arguments are passed. Replace both `main`s with **only `void main()`**, re-run, and compare. Then try replacing `void main()` with `int main()` in a separate test file and predict what the compiler/launcher reports.

**Pass:** know the rule **prioritizing `main(String[])`**, never confusing “zero command-line arguments” with “picking zero-parameter main”.

### 15.6. Lab F — Line Input and EOF

From `AskName.java`:

1. Run interactively, enter a valid name.
2. Try an empty line.
3. Send EOF (in an appropriate shell) and observe how the code handles `null`.
4. Explain why you must not open `Scanner(System.in)` after calling `IO.readln`.
5. Write a version using only `BufferedReader` instead of `IO` and compare semantics.

**Pass:** no `NullPointerException` on EOF, never mixing two readers on one input source.

### 15.7. Lab G — Price Calculation and Data Validation

Run `ReportCli.java` from Section 10 with:

```text
ITEM-1 3 19.50     -> Total: 58.50
ITEM-2 5 0         -> Total: 0.00
ITEM-3 1 0.99      -> Total: 0.99
ITEM-4 0 19.50     -> Error, exit code 2
ITEM-5 2 19.999    -> Error, exit code 2
ITEM-6 x 19.50     -> Error, exit code 2
```

Compare **source mode** and **compiled mode** results, then use `javap` to inspect `ReportCli.class` and `ReportCli$Receipt.class` if emitted under those names by your JDK compiler.

**Pass:** understand a single compact source can emit **multiple class files** when declaring nested records; test exit codes and data rather than merely checking text output exists.

### 15.8. Lab H — Migrating a Compact Program to an Ordinary Class

Convert `WordsReport.java` into:

```java
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public final class WordsReportApp {
    // Move field, helper, and main from compact source here.
    // Instance main can be retained on JDK 25+.
}
```

This is an **exercise skeleton**, not standalone runnable source. Goals:

- Write explicit imports since ordinary classes lack implicit module import of all `java.base`.
- Keep the count map check and output as before.
- Compile `javac --release 25 WordsReportApp.java`, run `java WordsReportApp`.
- If needing a package, move to `src/example/app/WordsReportApp.java` and launch by **fully qualified name**.

**Pass:** do not depend on implicit class names when moving toward larger APIs/distribution.

### 15.9. Self-Check Questions

1. Does `java Hello.java` enter **source-file mode** or class-file mode?
2. Does source-file mode compile Java? Are classfile outputs written to disk by default?
3. What artifact does `javac --release 25 Hello.java` produce?
4. Why is `java Hello.class` not equivalent to `java Hello`?
5. After `javac --release 25 -d out Hello.java`, what is the right launcher command to run?
6. If you edit `Hello.java` and run `java Hello` yet see old output, what is the usual cause?
7. Was compact source in Java 23 final or preview? When did it become final?
8. Is `--enable-preview` needed to run `void main()` in compact source on JDK 25/27?
9. Which package does `IO.println` belong to in JDK 25? Can bare `println(...)` be written by default?
10. Why can `List`/`Map` be used in compact source without declaring imports?
11. Does an ordinary class in JDK 25 auto-import the entire `java.base` module like compact source?
12. Must `void main(String[] args)` be `static` or `public`?
13. If both `main()` and `main(String[])` exist, which method takes precedence?
14. Why can the launcher run an instance `main` method?
15. Is `Hello` in `Hello.class` a valid Java source-level name for another class to write `new Hello()`?
16. Will a compact file with a nested `record Receipt` produce one or multiple `.class` files?
17. How does `javap -verbose` help distinguish major **69** and **71**?
18. Why does `java --source 25 Hello.java` on JDK 27 still not mean “running on JVM 25”?
19. Is `java --release 25 Hello.java` valid launcher syntax?
20. Under what circumstance can `IO.readln` return `null`?
21. Why should you not use `IO.readln` and then continue reading `System.in` via another reader?
22. Why is running source not considered a sandbox for code downloaded from the Internet?
23. Does running a `.java` file directly replace Maven/Gradle annotation processing and dependency management?
24. When needing a public reusable library API, should you use a compact implicit class or an ordinary named class?

### 15.10. Guided Answers

| Question | Key Answer |
|---|---|
| **1–3** | Source-file mode compiles **in memory**; `javac` produces persistent `.class`. |
| **4–6** | Launcher class mode takes a **binary class name**; `-cp out` when building with `-d out`; stale classes need recompiling. |
| **7–9** | Java 23 preview JEP 477, final JDK 25 JEP 512; no preview flag; `java.lang.IO`, static methods are not implicitly static-imported. |
| **10–11** | Compact source has implicit `import module java.base;`; ordinary classes do not automatically have that module import. |
| **12–14** | Instance main is supported; if both exist, picks `main(String[])`, launcher instantiates an object for non-static methods. |
| **15–16** | Implicit class name is chosen by host/compiler, not a referenceable source-level type; nested record gets its own classfile. |
| **17–19** | 69 = Java 25, 71 = Java 27; `--source` belongs to launcher, `--release` belongs to `javac`; target source does not swap the JVM. |
| **20–21** | EOF → `null`; reader may buffer extra bytes, do not mix on `System.in`. |
| **22–24** | Source execution carries process privileges, not a sandbox/build pipeline; public APIs should use explicit named classes. |

### 15.11. Lesson Assessment Rubric

| Criterion | Needs Improvement | Proficient | Advanced |
|---|---|---|---|
| **Two execution modes** | Cannot distinguish `java Hello.java`/`java Hello`. | Runs both and explains output artifact differences. | Identifies stale-class and classpath bugs. |
| **Class files** | Unaware of `.class` location. | Uses `javac -d` and `javap`. | Explains major version/implicit name/nested record. |
| **Input** | Does not validate args/EOF. | Has error paths, exit codes, validation. | Separates stdout/stderr, logs no secrets, writes negative tests. |
| **JDK versions** | Uses legacy preview on JDK 25. | Knows JEP 512 is final, no preview needed. | Builds `--release 25` on JDK 27 and tests on real 25 runtime. |
| **Design** | Uses implicit class as public API. | Picks compact for small programs. | Knows when to move to named packages/modules. |

## 16. Official Sources and Summary

### 16.1. Feature Evolution Roadmap

- [OpenJDK — JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477): **JDK 23**, origin of compact/implicit class examples.
- [OpenJDK — JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): **JDK 24**, continued language prototyping.
- [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): **JDK 25**, finalizes syntax and launchable `main` rules.
- [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511): **JDK 25**, basis for implicit `java.base` module import in compact source files.

### 16.2. Java Guides and Language Specifications

- [Oracle — Compact Source Files and Instance Main Methods, JDK 25](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): **`java HelloWorld.java`**, **`javac HelloWorld.java; java HelloWorld`** examples, main selection rules, implicit class, and `IO`.
- [Oracle — Compact Source Files and Instance Main Methods, JDK 27](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html): confirms final feature continues to be supported in current JDK.
- [JLS Java SE 25 — §7.3 Compilation Units](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3): compact compilation unit and implicit `java.base` import.
- [JLS Java SE 25 — §8.1.8 Implicitly Declared Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8): final class, unnamed package, implicit constructor, source naming restrictions.
- [JLS Java SE 25 — §12.1.4 Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4): launchable instance/static `main` selection, `String[]` priority.
- [Oracle — `java.lang.IO` API, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): `print`, `println`, `readln`, EOF, and warning against mixing `System.in` readers.

### 16.3. Compilation and Inspection Tools

- [Oracle — `java` Launcher, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `java Hello.java` selects **source-file mode**, `--source`, arguments, and in-memory compiler.
- [Oracle — `java` Launcher, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): current source-file mode, classpath/module path options, annotation processing, and launcher behavior.
- [Oracle — `javac` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `-encoding`, `-d`, and class-file outputs.
- [Oracle — `javap` Command, JDK 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javap.html): `-p`, `-c`, `-verbose`, and `-classpath` to inspect compiled classes.
- [Oracle — JVM Class File Format, Java SE 25](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-4.html): `.class` structure and major/minor versions.
- [Oracle — Java Language Changes JDK 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): milestone where compact source files/instance main left preview.

### 16.4. Four Principles to Remember

**One — Java still compiles:** `java Hello.java` uses the compiler **in memory** and runs; `javac Hello.java` produces **`Hello.class` on disk**. Both can yield the same output, yet **artifacts and build workflows** differ.

**Two — Launch name is not a public type:** JDKs typically choose `Hello` from the filename as an implicit binary name, yet **Java source cannot reference the implicit class by that name**. When building public libraries/APIs, switch to explicit named classes.

**Three — Current features are final:** compact source files, instance main methods, and `java.lang.IO` became official in **JDK 25**. Do not copy JDK 23/24 preview tutorials, do not add `--enable-preview` unnecessarily, and do not use old preview `java.io.IO`/unqualified `println` syntax.

**Four — Verify both paths:** use **source-file mode** for quick experiments, **`javac --release 25` + classpath** for reusable artifacts; verify **`javap`, arguments, EOF, exit codes, binary versions, and stale builds** before promoting to CI/production.

**Conclusion:** Compact programs let you learn and write modern Java with less ceremony, yet **do not eliminate Java's classfile/JVM mechanics**. Knowing precisely when the launcher compiles implicitly, when the compiler writes `.class`, and how to run the right artifact is the foundation for growing small demos into testable, maintainable, and reliably deployable applications.
