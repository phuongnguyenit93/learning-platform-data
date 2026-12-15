# Hands-On Practice Using Java 25+ Compact Source Files and Instance Main

> **Chapter:** Compact Source Programs · **Module:** `JAVA_VERSION_JAVA23` · **Updated:** 29/11/2026.  
> This hands-on lesson focuses on the **syntax standardized in Java 25** under **JEP 512 — Compact Source Files and Instance Main Methods** and still usable on **JDK 26–27**. This feature was previously previewed in **Java 23** as *Implicitly Declared Classes and Instance Main Methods (Third Preview, JEP 477)*; **do not take old preview syntax as the solution for new exercises**. Learners will create, run, compile, and inspect small programs, use `IO` and `java.base` types, process input data, understand the `instance main` lifecycle, and finally migrate gradually to ordinary classes/packages as the application grows.

## 1. Learning Outcomes and How to Use This Lesson

After this lesson, you will be able to:

1. Write a `Hello.java` file containing only `void main()` **without declaring `class`**, and run it with `java Hello.java` on JDK 25+.
2. Use `void main(String[] args)` to receive command-line arguments, and check for missing parameters and invalid data.
3. Create fields and helper methods at the same level as `main`, understanding that they are actually members of an **implicitly declared class**.
4. Use `java.lang.IO.println`, `IO.print`, and `IO.readln` following the standard JDK 25+ API, avoiding unqualified `println(...)`.
5. Use `List`, `Map`, `Stream`, `Files`, and `Path` **without declaring per-package imports** in a compact source file thanks to automatic import of `java.base`.
6. Compare `java File.java` (compile-and-run via source-file mode) with `javac File.java` followed by `java File` (explicit compilation); know how to pick the appropriate approach when testing/building.
7. Distinguish **instance main** from static main; apply the launch protocol when multiple overloads exist.
8. Identify the limitations of an implicit class: unnamed package, cannot be referenced by class name from source, cannot directly act as a reusable public library.
9. Migrate from Java 23 preview to **JEP 512 final**; recognize when to transition to ordinary classes, build tools, packages, and modules.

**Scope:** Java SE/JDK **25 and later**, without using any preview features to demonstrate compact source files. The commands below assume files are saved in UTF-8, the terminal is positioned in the directory containing the files, and JDK 25/26/27 is installed. **The code was not actually executed during the authoring of this lesson**, so outputs are marked as *expected results* for learners to verify.

## 2. Version Map: Why Does a Java 23 Lesson Use Java 25?

| Version | Development Track Name | Status at Release | Usage in This Lesson |
| --- | --- | --- | --- |
| **Java 21** | JEP 445 — Unnamed Classes and Instance Main Methods | First preview | Historical milestone; **do not** copy preview flags for new exercises |
| **Java 22** | JEP 463 — Implicitly Declared Classes and Instance Main Methods | Second preview | Historical milestone |
| **Java 23** | JEP 477 — Implicitly Declared Classes and Instance Main Methods | **Third Preview** | Explains origin of the idea; do not use preview mechanism now superseded |
| **Java 24** | JEP 495 — Simple Source Files and Instance Main Methods | Fourth preview | Naming bridge; further adjustments before standardization |
| **Java 25** | **JEP 512 — Compact Source Files and Instance Main Methods** | **Final, permanent** | **Main practice baseline**, no `--enable-preview` needed |
| **Java 26–27** | Continues supporting JEP 512 | Standard feature in Java Language Updates | Same syntax applies; verify behavior with a real JDK |

**Upgrade detail not to miss:** in Java 23 preview, some guides used `java.io.IO` and called `println("...")` directly via implicit static imports. **Starting in Java 25 final**, the `IO` class belongs to **`java.lang.IO`**, and methods `IO.println`/`IO.readln` **are no longer automatically static-imported**. Therefore, use **`IO.println("Xin chào")`** or `System.out.println(...)`; do not write bare `println(...)` unless you have `import static java.lang.IO.println;`.

The **Module Import Declarations — JEP 511** feature also became standard in Java 25. A compact source file automatically has the effect of importing all public top-level types from packages exported by `java.base`, equivalent to `import module java.base;`. This is an important convenience during practice, but **does not mean every library outside Java SE is automatically available**.

References: [JEP 512](https://openjdk.org/jeps/512), [JEP 477](https://openjdk.org/jeps/477), [Oracle JDK 25 Language Updates](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html), [Oracle JDK 27 Language Changes](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html).

## 3. Preparing the JDK and Practice Directory

Choose a JDK still receiving security updates; for example, as of late 2026, **JDK 25 LTS** suits a stable roadmap, while **JDK 27** is the latest non-LTS release at the time of writing. JDK 25 LTS does not mean every vendor provides the same support duration; organizations must check JDK vendor policies.

**Verification commands:**

```bash
java -version
javac -version
java --help
javac --help
```

The output of the two version commands must show **25 or higher**, not JDK 23. When multiple JDK versions are installed, check that `JAVA_HOME`, `PATH`, and the actual `java` and `javac` executables match the same version. A machine using `java` 25 but `javac` 21 could succeed in source-file mode and then fail when compiling with the older tool.

**Suggested directory structure (each exercise in a separate file):**

```text
compact-lab/
  Hello.java
  Arguments.java
  State.java
  Greeting.java
  CollectionsDemo.java
  TempFileDemo.java
  MainPriority.java
  App.java
```

All Java files in the initial exercises **have no `package` declaration** and **do not declare a top-level class wrapping main**. Do not copy all the examples below into the same file: the programs have different `main` methods and fields and need to be tried one by one.

## 4. Practice 1 — Hello World With Only `void main()`

Create `Hello.java`:

```java
void main() {
    IO.println("Xin chào từ Java 25+!");
}
```

Run directly:

```bash
java Hello.java
```

Expected output:

```text
Xin chào từ Java 25+!
```

No need to write `public class Hello`, `static`, `String[] args`, import `java.lang.IO`, or `--enable-preview`. `IO` is auto-imported like other classes in `java.lang`, while `println` is a **static method that must be called via `IO.`** (or with an explicit static import).

**Analysis:**

- `void main()` is **an instance method**, because `static` is not declared.
- The source file does not contain a class declaration, but the compiler creates an **implicit class** containing this method.
- On launch, the JVM creates an instance of the implicit class and calls `main()` on that instance.
- Calling `IO.println(...)` has the same output effect as `System.out.println(...)` for this simple display case.
- There is no separate Java sub-language called “script Java”; this is still the **Java language**, simplified for learning and small programs.

### 4.1. Compared to the Traditional Pattern

The familiar approach remains completely valid on JDK 25+:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Xin chào từ Java 25+!");
    }
}
```

**The old syntax is not removed.** The traditional style fits when deploying applications/modules or libraries with clear class names and public APIs. Compact source suits exercises, small utilities, experiments, and introductory learning; you can still migrate smoothly to ordinary classes.

### 4.2. Short Exercise

Change the message to a Vietnamese sentence of your choice and run `java Hello.java` again. Then change `IO.println(...)` to `System.out.println(...)`. Both variants should print the same line of text. Answer: which part of `Hello.java` is **Java source**, and which part is generated implicitly by the compiler?

## 5. The Implicit Class Mechanism: What Does a `compact source file` Really Contain?

Under JLS 25, when the compiler sees methods/fields **not inside a class declaration**, the source file is interpreted as a **compact compilation unit** and an **implicitly declared class** is generated to enclose the members.

That implicit class:

- Is a **top-level final class** in the **unnamed package** of the **unnamed module**.
- Inherits `Object`; does not inherit another class or directly implement other interfaces.
- Has a **default no-argument constructor**; custom constructors cannot be declared.
- Contains the fields, methods, and member type declarations placed at source level in the compact file.
- Must have a **launchable `main`** for the file to be a runnable program.
- Cannot be referred to in **Java source** by the compiler-chosen name; you cannot use `new Hello()` to instantiate the implicit class, nor use it as a public reusable type.
- Can use `this` and method references to **instance methods** because a real instance still exists.

Diagram:

```mermaid
flowchart TD
    A["State.java: fields, helpers, void main()"] --> B["javac / source-file launcher"]
    B --> C["Implicit final class in unnamed package"]
    C --> D["Default no-arg constructor"]
    D --> E["Instantiate object"]
    E --> F["Invoke instance main"]
    F --> G["Execute helpers, fields, IO"]
```

**Do not misunderstand:** “not declaring `class`” does not mean the JVM runs free-floating statements at file level like some scripting languages. `main` is still a **method of a class**, and fields still have Java visibility/instance/static semantics.

### 5.1. What Can Be Declared at Compact File Level

```java
int counter = 0;              // instance field
static final int LIMIT = 3;   // static field
String title() {              // instance method
    return "Đếm";
}

void main() {                 // instance main
    while (counter < LIMIT) {
        IO.println(title() + ": " + ++counter);
    }
}
```

Methods/fields can have valid modifiers such as `private`, `static`, `final`, and annotations in positions corresponding to class members. You can also declare nested classes/records/interfaces to group types for exercises; **you cannot declare a constructor for the implicit class using the filename**.

**What cannot be done:** adding `package com.example;` to a compact compilation unit to turn the implicit class into a public type of a package. When needing packages/named modules and access contracts, switch to an **ordinary class** (Section 14).

## 6. `main` Selection Rules in JDK 25+

JEP 512 does not just allow omitting `class`; it also **expands the launch protocol** for explicit classes.

A valid `main` candidate has:

- Name **`main`**, return type **`void`**.
- **No parameters** or **one parameter of type `String[]`** (`String...` syntax is equivalent).
- Access **`public`, `protected`, or package-private**; **`private` is not a launchable main**.
- Can be **static** or **instance**; may have a `throws` clause.

| Declaration | Candidate on JDK 25+? | How Launcher Invokes It |
| --- | --- | --- |
| `void main()` | Yes | Creates instance and invokes method |
| `void main(String[] args)` | Yes | Creates instance then passes args |
| `void main(String... args)` | Yes | Same as `String[]` |
| `static void main()` | Yes | Calls static method |
| `static void main(String[] args)` | Yes | Calls static method with args |
| `public static void main(String[] args)` | Yes | Traditional form |
| `private void main()` | **No** | Not selected as entry point |
| `int main()` | **No** | Wrong return type |
| `void main(int n)` | **No** | Wrong parameter type |
| `void main(String arg)` | **No** | Must be `String[]` array or no parameters |

**Selection order when two candidates have different signatures:** `main(String[])` is prioritized **even if the command-line args list is empty**; only when no candidate takes a string array is `main()` chosen. Allowing `main` to have `throws` does not mean all errors will be handled automatically by the launcher.

### 6.1. Practicing With Priority Order

Create `MainPriority.java`:

```java
void main() {
    IO.println("main() không tham số");
}

void main(String[] args) {
    IO.println("main(String[]) được chọn, số args = " + args.length);
}
```

Run:

```bash
java MainPriority.java
java MainPriority.java one two
```

Expected output:

```text
main(String[]) được chọn, số args = 0
main(String[]) được chọn, số args = 2
```

Those are **two separate runs**, each printing one line. The launcher does not invoke both overloads. Do not use `void main(String[] args)` just because you like having an args array while forgetting to check `args.length` before accessing elements.

### 6.2. Instance `main` Is Not Limited to Compact Files

An explicitly declared class can also use instance main:

```java
class ExplicitEntry {
    void main() {
        IO.println("Instance main trong ordinary class");
    }
}
```

Usage:

```bash
java ExplicitEntry.java
```

This form is supported from JDK 25 final, provided the launcher can create a suitable instance; ensure an **accessible no-arg constructor**, and do not define a private-only constructor expecting instance main to always start. The `public static void main(String[] args)` pattern remains valuable for projects wanting compatibility with older runtimes.

Sources: [JLS 25 — Section 12.1.4, Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html), [JEP 512](https://openjdk.org/jeps/512).

## 7. Practice 2 — Reading Command-Line Arguments With Validation

Create `Arguments.java`:

```java
void main(String[] args) {
    if (args.length == 0) {
        IO.println("Cách dùng: java Arguments.java <tên>");
        return;
    }

    String name = args[0].strip();

    if (name.isBlank()) {
        IO.println("Tên không được trống.");
        return;
    }

    IO.println("Xin chào, " + name + "!");

    if (args.length > 1) {
        IO.println("Có thêm " + (args.length - 1) + " tham số.");
    }
}
```

Run:

```bash
java Arguments.java
java Arguments.java Linh
java Arguments.java Linh them
```

Expected output:

```text
Cách dùng: java Arguments.java <tên>
Xin chào, Linh!
Xin chào, Linh!
Có thêm 1 tham số.
```

Note that the three runs above produce **1 + 1 + 2 = 4 lines**; `<tên>` in the usage output is a placeholder explaining usage, **not a shell argument to type with angle brackets**. To pass a name containing spaces, quote it according to the shell, e.g., `java Arguments.java "Nguyen Van A"`.

**Why validate input?** If you write `args[0]` when the user passes nothing, the JVM throws `ArrayIndexOutOfBoundsException`. Compact syntax does not alter Java's data safety rules.

### 7.1. Advancing the Exercise: Parsing an Integer

Example `Repeat.java`, another compact source:

```java
void main(String[] args) {
    if (args.length != 2) {
        IO.println("Cách dùng: java Repeat.java <số-lần> <lời-chào>");
        return;
    }

    final int count;
    try {
        count = Integer.parseInt(args[0]);
    } catch (NumberFormatException ex) {
        IO.println("Số lần phải là số nguyên.");
        return;
    }

    if (count < 1 || count > 20) {
        IO.println("Số lần phải nằm trong đoạn 1..20.");
        return;
    }

    for (int i = 0; i < count; i++) {
        IO.println((i + 1) + ". " + args[1]);
    }
}
```

```bash
java Repeat.java 3 "Chào Java"
java Repeat.java x "Chào Java"
java Repeat.java 30 "Chào Java"
```

Expected results: the first prints three numbered lines; the second prints an invalid integer message; the third prints the 1..20 bound. This is **standard Java data processing**, with no special rules solely for compact programs.

## 8. Practice 3 — Fields, Helper Methods, and Instance State

Create `State.java`:

```java
int counter = 0;              // state of an instance
final int limit = 4;

void increment() {
    counter++;
}

String status() {
    return "Đã đếm: " + counter;
}

void main() {
    while (counter < limit) {
        increment();
        IO.println(status());
    }
}
```

```bash
java State.java
```

Expected output:

```text
Đã đếm: 1
Đã đếm: 2
Đã đếm: 3
Đã đếm: 4
```

**What to understand:** `counter`/`limit` are instance fields and `increment()`/`status()`/`main()` are instance methods of the **same implicit class**. Therefore, you can call `increment()` directly in `main()` without turning every helper into `static`.

### 8.1. Compared to `static`

You can create `static` helpers in a compact class:

```java
static int square(int value) {
    return Math.multiplyExact(value, value);
}

void main() {
    IO.println(square(7)); // 49
}
```

`static` fits when logic does not depend on instance state; it is **not a requirement** of the `main` method on JDK 25+. `Math.multiplyExact` illustrates a standard API capable of detecting overflow; running with 7 yields 49, whereas large numbers can throw `ArithmeticException`.

### 8.2. Avoid Abusing Global State for Larger Tools

A compact source file still has mutable fields and side effects. If the program grows to handle multiple requests/threads, consider explicit classes, immutable data, injected dependencies, and testable services. Syntactic brevity does not automatically guarantee thread safety or good design.

## 9. Practice 4 — `java.lang.IO`: Output, Input, and EOF

On JDK 25+, `java.lang.IO` provides these static methods:

| Standard API | Meaning | Points to Remember |
| --- | --- | --- |
| `IO.println(Object)` | Prints object and ends line | Use `IO.` or explicit static import |
| `IO.println()` | Prints an empty line | No need for `System.out.println()` |
| `IO.print(Object)` | Prints without appending newline | Useful for prompts |
| `IO.readln()` | Reads one line from `System.in` | Returns **`null`** on EOF |
| `IO.readln(String prompt)` | Prints prompt then reads one line | Does not throw `NumberFormatException` automatically when parsing numbers |

**Exact per Java 25 Javadoc:** read methods use the charset of `stdin.encoding` if available, otherwise UTF-8; after the first call to `readln`, **do not mix with other operations that read `System.in` directly**, because `IO` may buffer additional bytes and mixed interactions have unspecified behavior.

### 9.1. Greeting Program

Create `Greeting.java`:

```java
void main() {
    String name = IO.readln("Bạn tên gì? ");

    if (name == null) {
        IO.println("Không có dữ liệu: đã gặp cuối luồng (EOF).");
        return;
    }

    name = name.strip();

    if (name.isEmpty()) {
        IO.println("Bạn chưa nhập tên.");
        return;
    }

    IO.println("Chào, " + name + "!");
}
```

Run:

```bash
java Greeting.java
```

If typing `Linh` then Enter, expected:

```text
Bạn tên gì? Linh
Chào, Linh!
```

**The prompt and input are displayed by the terminal**, not the entire `Bạn tên gì? Linh` line printed by the program itself. In CI or when stdin is not connected to a console, `readln` can encounter EOF and return `null`; the example handles it properly rather than calling `strip()` on null.

### 9.2. Math Exercise With Error Catching

Create `SquareInput.java`:

```java
void main() {
    String raw = IO.readln("Nhập số nguyên: ");

    if (raw == null || raw.isBlank()) {
        IO.println("Chưa có số hợp lệ.");
        return;
    }

    try {
        int input = Integer.parseInt(raw.strip());
        int result = Math.multiplyExact(input, input);
        IO.println("Bình phương: " + result);
    } catch (NumberFormatException ex) {
        IO.println("Chuỗi nhập không phải số nguyên int.");
    } catch (ArithmeticException ex) {
        IO.println("Kết quả vượt phạm vi của int.");
    }
}
```

On JDK 25+, there is no need to import `Math` or `Integer` since `java.lang` is auto-imported in every source file. `IO.readln` **does not automatically convert strings to numbers**; you need `parseInt` and invalid-input/overflow handling.

### 9.3. Do Not Confuse With `Console.readLine` or `Scanner`

- `IO.readln` is simple, suited for line-by-line input examples.
- `Scanner` has token parsing, locale, and its own buffering; choose it if the problem requires complex tokenization.
- `System.console()` can return `null` when running in IDEs/CI/pipes; `IO` relies on standard streams, suiting simpler scenarios.
- Do not combine **`IO.readln` and `Scanner(System.in)`** on the same stream without a clear buffering design.
- Do not use console input as the default method for capturing production passwords; prefer a secret manager/controlled secret-input mechanism and avoid logging input.

Sources: [Oracle JDK 25 `java.lang.IO` Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html), [Oracle JDK 27 Compact Source Files Guide](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html).

## 10. Practice 5 — Auto-Importing `java.base` Types

For a **compact source file**, the compiler automatically imports on demand **top-level public types in packages exported by `java.base`**, as if an `import module java.base;` declaration appeared at the top of the file. This capability was standardized via JEP 512 combined with JEP 511 in JDK 25.

Because `java.base` contains `java.util` and `java.util.stream`, you can use `List`, `Map`, `TreeMap`, `Stream`, `Collectors`, `Function`, `Path`, and `Files` **without writing manual imports**.

### 10.1. Summarizing a List With Streams

Create `CollectionsDemo.java`:

```java
void main() {
    List<String> names = List.of("An", "Bình", "An", "Linh", "Bình", "An");

    Map<String, Long> counts = names.stream()
            .collect(Collectors.groupingBy(
                    name -> name,
                    TreeMap::new,
                    Collectors.counting()));

    counts.forEach((name, count) ->
            IO.println(name + " xuất hiện " + count + " lần"));
}
```

```bash
java CollectionsDemo.java
```

Expected output (in key order from `TreeMap`):

```text
An xuất hiện 3 lần
Bình xuất hiện 2 lần
Linh xuất hiện 1 lần
```

This snippet **has no `import java.util.*;` or `import java.util.stream.*;`**, yet still uses `List`, `Map`, `Collectors`, and `TreeMap` in a compact file. `TreeMap` is chosen so output has deterministic key order, avoiding assuming `HashMap` always iterates in a fixed order.

**Comparison experiment:**

1. Run `java CollectionsDemo.java` on JDK 25+.
2. Wrap all methods inside `class CollectionsDemo { ... }`, **without adding imports**, and try compiling. `List`/`Map`/`Collectors` cannot be found because an ordinary class **does not auto-import all of `java.base`**.
3. Add `import module java.base;` (JDK 25+) at the top of the ordinary source **or** individual imports such as `import java.util.List;`, `import java.util.Map;`, `import java.util.TreeMap;`, `import java.util.stream.Collectors;`.
4. Run again and explain: automatic module import is a **property of a compact compilation unit**, not every ordinary Java source file.

### 10.2. Is `import module` Still Useful in Compact Source?

`import module java.base;` in compact source is **redundant** since the equivalent automatic import is already active. However, when needing libraries from another module, such as `java.sql`, you can use `import module java.sql;` per JEP 511 (or import individual types); projects using the module path must ensure modules/dependencies are resolved.

**Beware of name collisions:** module imports can bring into scope multiple types with the same simple name (for example `java.awt.List` and `java.util.List`). When the compiler reports an **ambiguous reference**, use a **fully qualified type** or more explicit imports. **Do not** treat automatic import as a substitute for understanding packages/modules and dependency management.

**External libraries outside the JDK are not included automatically.** `com.fasterxml.jackson.databind.ObjectMapper`, third-party JDBC drivers, framework annotations, etc. require separate dependencies and classpath/module path; compact syntax does not download JARs from the Internet.

Sources: [Oracle JDK 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html), [JEP 511](https://openjdk.org/jeps/511).

## 11. Practice 6 — Writing and Reading a Temp File With `Path`/`Files`

This example shows a small tool performing **real file I/O** without creating an ordinary class. Create `TempFileDemo.java`:

```java
void main() throws java.io.IOException {
    Path temp = Files.createTempFile("compact-java-", ".txt");

    try {
        Files.writeString(temp, "Java 25: compact source file\n");
        String content = Files.readString(temp);

        IO.println("Nội dung: " + content.strip());
        IO.println("Tên file: " + temp.getFileName());
    } finally {
        Files.deleteIfExists(temp);
    }
}
```

Run:

```bash
java TempFileDemo.java
```

One valid output (filename contains OS-generated random digits):

```text
Nội dung: Java 25: compact source file
Tên file: compact-java-1234567890123456789.txt
```

**Explanation:**

- `Path` belongs to `java.nio.file` and `Files` also belongs to `java.nio.file`; they are auto-imported via `java.base`.
- `throws java.io.IOException` is valid on instance `main()`. Writing `throws IOException` is also valid because the compact file auto-imports `java.base`.
- `Files.createTempFile` uses the OS/runtime temporary directory; it does not pick a production directory or overwrite a valuable file.
- `finally` attempts to delete the file after reading, even if `readString` fails; if deletion fails, the exception can propagate.
- `Files.writeString`/`readString` default to UTF-8; when handling text with a specific encoding, specify the charset explicitly.
- The path and digits in the filename are examples; results will differ across runs. **Do not verify output by matching the exact filename**.

### 11.1. Changing Requirements: Reading a User-Provided File

If you want to switch to accepting a `Path` from command-line args, you must consider:

- Does the file path exist, and does the application have read permission?
- Could the file size be too large? `Files.readString` loads the entire content into memory.
- Could the path point to a secret file or symlink outside the allowed scope?
- With data from untrusted users, enforce an `allowed root` and prevent path traversal, not merely `Path.normalize()`.

**Compact syntax grants no extra security privileges**; the process still has the filesystem/network privileges of the OS user running the JVM.

## 12. Two Ways to Run: `java File.java` and `javac` + `java`

| Method | Command | Characteristics |
| --- | --- | --- |
| **Source-file mode** | `java Hello.java` | Launcher compiles source into memory and runs; convenient for lessons/scripts |
| **Explicit compile** | `javac Hello.java`, then `java Hello` | Generates `Hello.class` on the filesystem in standard JDK implementations |
| **Build with target version** | `javac --release 25 -d out Hello.java`, then `java -cp out Hello` | Can package/control bytecode/output; still test on JVM 25+ |
| **Explicit ordinary class** | `javac -d out src/com/example/App.java` then `java -cp out com.example.App` | Sensible for applications with packages, tests, dependencies, and build tools |

### 12.1. Explicit Compilation Practice

With `Hello.java` from Section 4:

```bash
# Run from the directory containing Hello.java; JDK must be 25+:
mkdir -p out
javac --release 25 -d out Hello.java

# Run the class generated by this JDK's javac:
java -cp out Hello
```

Expected output remains:

```text
Xin chào từ Java 25+!
```

On JDK 25, standard compilers take the `Hello.java` filename to name the implicit class `Hello` in the class-file output. **However, Java programs should not rely on that name as a public, discoverable API type**: the implicit class still cannot be referenced directly in Java source. Thus `java Hello.java` is clearer for practicing compact files, while `java Hello` is a launcher operation on compiled output.

You can inspect the classfile:

```bash
javap -private -classpath out Hello
javap -verbose -classpath out Hello
```

`javap` reveals the methods/fields/major version; it **does not turn the implicit class into a class that external Java source can import/call by contract**. With `--release 25`, the typical classfile major version is **69**; on JDK 26/27, `javac --release 25` still produces output targeting Java 25 if code/APIs are compatible.

### 12.2. Notable Points About Source-File Mode

According to the JDK 25 `java` man page:

- A `*.java` path after JVM options activates **source-file mode**; `java Hello.java` does not require a pre-existing `Hello.class`.
- The launcher compiles source into **memory** and runs it; it does not write `Hello.class` to the current directory by default like `javac Hello.java`.
- Command-line arguments appearing **after the source filename** are passed to `main(String[] args)` when a matching candidate exists.
- `--source N` can specify the source/API release when supported by the launcher; for instance, to explicitly state JDK 25 you can use `java --source 25 Hello.java`, **without preview**.
- The launcher can handle **multi-file source programs** (JEP 458, Java 22+), compiling dependent sources under the appropriate source-root; compact files do not force every helper into one file, though **public APIs from an implicit class remain restricted**.
- Source-file mode **does not run annotation processing** (equivalent to `-proc:none`). For processor-generated code or complex pipelines, prefer `javac`/Maven/Gradle with explicit processor configuration.
- The source-file launcher still accepts `--class-path`, `--module-path`, and needed JVM/launcher options **before the source filename**, though it does not automatically download third-party dependencies.

Avoid confusing:

```bash
java Hello.java       # Compile source and run
java Hello            # Run existing class on classpath (if already compiled with javac)
javac Hello.java      # Compile only, do not run main
```

Some IDEs have a **Run File** button that uses a different configuration than the terminal; when encountering an error only in the IDE, compare the actual toolchain and command line.

### 12.3. How to Verify Results Under CI Policy

For a program with deterministic output like `Hello.java`, CI can exercise both paths:

```bash
java Hello.java

mkdir -p out
javac --release 25 -d out Hello.java
java -cp out Hello
```

**Important:** in a real project, compare output or exit codes via a reviewed test script, rather than merely checking that it compiles. If an exercise involves console input, use a test harness supplying stdin, check EOF/blank lines, and keep secrets out of logs. **The commands in this lesson are instructions for learners, not evidence that they were executed during Markdown authoring.**

Sources: [JDK 25 — `java` Source-File Mode](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html), [JDK 27 `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html), [JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458).

## 13. Migrating from Java 23 Preview to Java 25 Final

This is the core of `SPECIAL_NOTE`: **keep only still-applicable knowledge**, treat Java 23 preview as history, and do not teach temporary flags/API names as the current production path.

| Issue | Old Guidance Around Java 23 (Preview) | Correct Approach on Java 25+ |
| --- | --- | --- |
| Feature status | **JEP 477 Third Preview**, required preview flags | **JEP 512 Final**, **no** `--enable-preview` needed |
| Feature name | Implicitly Declared Classes and Instance Main Methods | **Compact Source Files and Instance Main Methods** |
| `void main()` syntax | Experimental via preview | **Standardized**, use normally |
| Console helper type | `java.io.IO` during preview phase | **`java.lang.IO`** in JDK 25+ |
| Printing short text | `println("...")` worked via preview auto static imports | Use **`IO.println("...")`** or explicit `import static java.lang.IO.println;` |
| IO implementation | Based on `Console` in preview | Uses `System.out` and `System.in`, supports stdin pipes |
| Java base types | Auto-imported many types from `java.base` in compact source | Continues stably in Java 25+ |
| Module import | JEP 476 preview in Java 23 | **JEP 511 Final** in Java 25+ |
| Build/runtime | Tied to preview binary and release | Compile with `javac --release 25` (or newer), test against minimum runtime |
| Long-term maintenance | API/behavior subject to change across preview versions | Standardized; still requires JDK patch updates and dependency reviews |

### 13.1. Direct Conversion Example

Pattern seen in some Java 23 preview materials:

```java
// HISTORICAL ILLUSTRATION — DO NOT use as a JDK 25+ template
void main() {
    println("Hello");
}
```

**Current** pattern:

```java
// Hello.java — JDK 25+ FINAL
void main() {
    IO.println("Hello");
}
```

Or write the classic yet always valid Java SE API:

```java
void main() {
    System.out.println("Hello");
}
```

**Do not try to “fix” Java 23 preview with `--enable-preview` on JDK 25**: preview syntax/libraries may differ from the finalized version, and classfiles carrying one release's preview marker do not become portable binaries for another release. **Updating the source to final syntax and rebuilding** is the right path.

### 13.2. When Target JDK Is Lower Than 25

If an application/library must run on **Java 21** or **Java 23**, do not use JDK 25 final `void main()` in production code for that release expecting `--release 21`/`--release 23` to automatically downgrade the new syntax to old.

Solution: retain an **ordinary class** and `public static void main(String[] args)` when broad compatibility is needed, isolate Java 25+ demo classes from legacy build modules, or raise the minimum Java runtime with a migration plan. Non-LTS Java 23 should not be a long-term operational target when LTS releases are receiving security fixes.

**Core principle:** pick the **source/target API contract** based on the minimum supported runtime, not unconditionally on the newest compiler.

## 14. From Compact Script to Ordinary Class/Package as the Application Grows

A compact source file **is not the final design for every system**. It is a starting point to learn variables/loops/methods, or convenient for writing small scripts. When public types, packages, testability, and dependency injection are needed, move to an **ordinary class**.

### 14.1. Stage 1 — Compact Source

`App.java`:

```java
List<String> users = List.of("An", "Bình", "Linh");

void main() {
    users.forEach(IO::println);
}
```

```bash
java App.java
```

### 14.2. Stage 2 — Create an Explicit Class, Keeping Instance Main

`App.java` (replaces the content in 14.1; do not keep both at once):

```java
import java.util.List;

public final class App {
    private final List<String> users = List.of("An", "Bình", "Linh");

    public App() {}  // no-argument constructor usable by the launcher

    public void main() {
        users.forEach(IO::println);
    }
}
```

```bash
java App.java
```

**Differences:**

- `List` is no longer auto-imported from all of `java.base`; `import java.util.List;` or `import module java.base;` on JDK 25+ is required.
- `IO` is still recognized because it belongs to `java.lang`, so an ordinary class can also use `IO::println`.
- `App` is now a Java type **with a real name in source**, able to be referenced by other classes/modules under accessibility rules.
- `public void main()` remains valid on JDK 25+, with an explicit no-arg constructor so readers do not worry about the launcher being unable to instantiate it.

**Do not turn the transition above into “Java 25 requires static main”**. JEP 512 permits instance main in ordinary classes; switch to a static entry point when architecture/compatibility demands it.

### 14.3. Stage 3 — Package and Entry Point Suited for Applications

`src/com/example/app/App.java`:

```java
package com.example.app;

import java.util.List;

public final class App {
    private App() {}  // static main does not need instantiation

    public static void main(String[] args) {
        List<String> users = List.of("An", "Bình", "Linh");
        users.forEach(System.out::println);
    }
}
```

Compile/run:

```bash
mkdir -p out
javac --release 25 -d out src/com/example/app/App.java
java -cp out com.example.app.App
```

This is an **ordinary class in a named package**. Next steps may include a `module-info.java` module, Maven/Gradle, tests, library packaging, command-line argument parsers, and production observability. Using `public static void main(String[] args)` here is a **design/compatibility choice**, not a sign that instance main is obsolete.

### 14.4. Recommended Transition Milestones

| When | Is Compact Source Still Suitable? | Next Step |
| --- | --- | --- |
| Hello World / single-file lesson | Very suitable | Keep `void main()` |
| Short data-checking command, small internal script | Possible | Keep controlled source file with tests |
| Code needing to be imported by another module as public API | **Not suitable** | Create named class/package |
| Multiple classes, dependency graph, and build profiles | Reconsider | Maven/Gradle, packages, modules |
| Multiple developers, versioning, release pipeline | Usually not the focus | Ordinary classes and clear architecture |
| Must support Java 21 runtime | **Do not use 25 final syntax** | Compatible entry point, compile/test Java 21 |
| Running untrusted user-supplied source | **Do not treat compact syntax as a sandbox** | Process isolation, restrict OS/network privileges |

## 15. Testing, Compilation Errors, and Reading Diagnostics

A compact file is still Java source, so you verify it with the compiler/launcher as usual. For each exercise, have **at least one positive case and one negative input case**.

### 15.1. Suggested Test Matrix

| File | Positive Case | Negative Case | What to Verify |
| --- | --- | --- | --- |
| `Hello.java` | `java Hello.java` | Run with JDK 21 lacking final syntax | JDK version and exit status |
| `Arguments.java` | `java Arguments.java Linh` | No args, empty name | No uncaught exception |
| `Repeat.java` | `java Repeat.java 3 Chao` | `x`, `-1`, `999` | Parse and bounds checks |
| `MainPriority.java` | With and without args | — | Always selects `main(String[])` |
| `State.java` | Counts 1..4 | Change `limit=0` | Loop, state |
| `Greeting.java` | stdin with a name line | EOF or blank line | `null` handling |
| `SquareInput.java` | Input 7, gets 49 | Input x or 50000 | `NumberFormatException`/overflow |
| `CollectionsDemo.java` | Counts 3, 2, 1 | Empty list | Map counts and `TreeMap` ordering |
| `TempFileDemo.java` | Reads valid UTF-8 | No write permission on temp | `IOException` and cleanup |
| `App.java` (ordinary) | Lists output | Remove `List` import | Confirm auto-import is compact-only |

**Do not run negative cases by editing a production file and committing the error.** Create a learning test fixture/branch, compare results, and restore the source.

### 15.2. Diagnosing by Message, Not Mechanically “Trying Preview”

| Symptom | Possible Cause | Proper Fix |
| --- | --- | --- |
| `java Hello.java` reports syntax error at `void main()` | `java`/`javac` older than Java 25; using final syntax on old JDK | Choose JDK 25+; check `java -version` and `javac -version` |
| `cannot find symbol: IO` | Toolchain lacks final `java.lang.IO` | Use JDK 25+, or use `System.out.println` in compatible source |
| `cannot find symbol: println` | Bare `println(...)` copied from old preview tutorial | Change to `IO.println(...)` or explicit static import |
| `cannot find symbol: List` | Wrapped into ordinary class and forgot import | Add `import java.util.List;` or `import module java.base;` |
| `main method not found` | Missing launchable main, `private`/wrong return type/args | Check the `main` candidate table |
| `ArrayIndexOutOfBoundsException` | Reading `args[0]` when no args passed | Check `args.length` |
| `NullPointerException` after `IO.readln` | Hit EOF, got `null` | Check null before `strip`/`parseInt` |
| `NumberFormatException` | String cannot be parsed as a number | `try/catch` and appropriate message |
| `ArithmeticException` | Overflow from `Math.multiplyExact`/`addExact` | Check range or use `long`/`BigInteger` as appropriate |
| `FileNotFound`/`AccessDeniedException` | Wrong path/access permissions | Check cwd, OS permissions, and input |
| `ClassNotFoundException` on `java Hello` | Not compiled to classfile or wrong classpath | Run `java Hello.java` or `javac -d out` + `-cp out` |
| `UnsupportedClassVersionError` | Newer classfile run on older JVM | Check `--release` target and min runtime |
| `cannot declare constructor` in compact source | Tried writing `Hello()` like an ordinary class | No explicit ctor for implicit class; switch to ordinary class |
| `package declaration` invalid | Used compact compilation unit but wanted named package | Convert to named class/ordinary compilation unit |
| Cannot import link to implicit class | Implicit class has no source-visible name | Extract logic into ordinary public class/interface |
| IO prompt loses data | Mixed `IO.readln` with `Scanner(System.in)`/direct `System.in` reads | Use a single unified input mechanism |
| IDE run differs from terminal | IDE uses different JDK or build flags | Compare toolchain, main target, and launch command |
| `--enable-preview` still used from Java 23 sample | Following Third Preview guide after standardization | Remove preview flags, update IO API, build with JDK 25+ |

### 15.3. Does Inspecting Classfiles/Bytecode Help?

You can use `javap -p` after explicit compilation to see that `void main()` resides inside a JVM class file. **However, the classfile format is an implementation artifact**, not proof that the implicit class has a public name other Java source can import.

JDK 25 classfile major is **69**, JDK 26 major is **70**, JDK 27 major is **71**; **pick the right `--release`** to constrain the classfile and Java SE API target. Do not drop Java 27 bytecode into a Java 25 runtime project expecting JVM 25 to load it.

## 16. Misconceptions to Eliminate

| Misconception | Explanation |
| --- | --- |
| “A compact source file is a new scripting language with no classes.” | **False:** the compiler still creates an implicit class, and instance main is a method of that class |
| “`void main()` only runs when `--enable-preview` is enabled.” | **False on JDK 25+:** JEP 512 is final |
| “Java 23 already had `java.lang.IO` and identical syntax to JDK 25.” | **False:** API/implicit static import changed across previews |
| “`IO.println` only works inside compact source files.” | **False:** `java.lang.IO` is a public API; ordinary classes can use it too |
| “`IO.println` is a built-in keyword.” | **False:** `IO` is a class, `println` is a static method |
| “No imports needed means every third-party JAR is available.” | **False:** automatic import only covers exported types in `java.base` |
| “No `static` means no object exists.” | **False:** the launcher creates an implicit-class instance to call instance main |
| “The name `Hello.java` is a public class name you can `new Hello()` in source.” | **False:** the implicit class cannot be referenced by name in Java source |
| “With two `main`s, the launcher runs both sequentially.” | **False:** it picks one candidate, prioritizing `main(String[])` |
| “`java Foo.java` must create `Foo.class` on disk.” | **False:** source-file mode compiles into memory in the current launcher design |
| “`javac Foo.java` also runs the program automatically.” | **False:** `javac` only compiles, it does not launch |
| “Compact source solves security when running user-submitted source.” | **False:** code runs with the JVM process privileges; OS/process isolation is needed |
| “JDK 25+ forces converting every class to `void main()`.” | **False:** the `public static void main(String[])` entry point remains supported and useful |
| “A single-file exercise can grow indefinitely without changing design.” | **False:** when libraries/modules/APIs are needed, migrate to ordinary classes and dependency/test structures |

## 17. Capstone Exercise — Mini Task-Scoring Tool

Goal: create a utility **without declaring a class**, having a **member record**, **parameterized instance main**, **auto-imported `List`/`ArrayList`**, input validation logic, and score totaling.

Create `Tasks.java`:

```java
record Task(String name, int points) {}

void main(String[] args) {
    if (args.length == 0) {
        IO.println("Cách dùng: java Tasks.java docs:3 tests:5");
        return;
    }

    List<Task> tasks = new ArrayList<>();

    for (String token : args) {
        String[] pair = token.split(":", 2);

        if (pair.length != 2 || pair[0].isBlank()) {
            IO.println("Sai định dạng: " + token);
            return;
        }

        try {
            int points = Integer.parseInt(pair[1]);
            if (points < 0 || points > 1000) {
                IO.println("Điểm phải trong đoạn 0..1000.");
                return;
            }

            tasks.add(new Task(pair[0].strip(), points));
        } catch (NumberFormatException ex) {
            IO.println("Điểm không phải số nguyên: " + pair[1]);
            return;
        }
    }

    int total = 0;
    for (Task task : tasks) {
        total = Math.addExact(total, task.points());
    }

    IO.println("Số nhiệm vụ: " + tasks.size());
    IO.println("Tổng điểm: " + total);

    for (Task task : tasks) {
        IO.println("- " + task.name() + ": " + task.points());
    }
}
```

Run:

```bash
java Tasks.java docs:3 tests:5
```

Expected output:

```text
Số nhiệm vụ: 2
Tổng điểm: 8
- docs: 3
- tests: 5
```

**Points to explain for yourself:**

- `record Task(...)` is a **member type declaration** of the implicit class, not a top-level public class in package `com.example`.
- `List` and `ArrayList` reside in `java.base`, so no import is needed while in a compact source file.
- `void main(String[] args)` is an instance method with a valid candidate signature.
- `split(":", 2)` splits only at the first `:`; a name containing `:` in the second part will fail `Integer.parseInt`, an input rule that can be documented in a README.
- `Math.addExact` adds with overflow checking; practical shell argument counts are bounded, though serious products still need error handling/cost bounds.
- The code stops on the first error; an application processing thousands of lines needs location-aware error reporting, skip/retry, and appropriate tests.

### 17.1. Progressive Extension Tasks

1. **Level 1:** run `java Tasks.java docs:3 bad:test`; verify output reports a parse error without printing a bogus total.
2. **Level 2:** run `java Tasks.java "x:0" "y:1000"`; verify both boundaries are valid.
3. **Level 3:** output the list sorted by descending points using `tasks.stream().sorted(Comparator.comparingInt(Task::points).reversed()).toList()`; every type used in the expression resides in `java.base`.
4. **Level 4:** change source to `public final class Tasks`, add `java.util.List`/`java.util.ArrayList` imports, keep instance main; test via `java Tasks.java`.
5. **Level 5:** extract `Task` into a reusable public record in a package, add `public static void main(String[])` to the entry-point class, create a Maven/Gradle project and unit tests.

**Do not use `Java 23 --enable-preview`** to complete the capstone exercise. When needing to run on a JDK older than 25, **rewrite to compatible source code**, rather than forcing an old JVM to accept a new JDK's classfile/preview.

## 18. Practice Completion Checklist

- [ ] `java -version`/`javac -version` show **JDK 25+**.
- [ ] `Hello.java` has only `void main()` and runs via `java Hello.java` **without preview flags**.
- [ ] Understand the compiler generates an **implicit final class** in the unnamed package/module, rather than source interpreted directly by the JVM like a script.
- [ ] Do not call the implicit class via `new Hello()` from Java source.
- [ ] `MainPriority.java` always selects `main(String[])` when both launchable overloads coexist.
- [ ] `Arguments.java` handles empty args and missing content without throwing `ArrayIndexOutOfBoundsException`.
- [ ] `State.java` uses instance fields/helpers without forcing every method to be static.
- [ ] `IO.println` is called **via `IO.`**, not copying bare `println` from Java 23 preview.
- [ ] `IO.readln` handles `null`/EOF, blank input, and invalid numeric input; does not mix `System.in` buffering mechanisms.
- [ ] `CollectionsDemo.java` uses `List`/`Map`/`Collectors` without declaring imports.
- [ ] `TempFileDemo.java` uses `Path`/`Files`, with `finally` cleanup and `IOException` handling.
- [ ] Distinguish source-file mode `java File.java` from `javac` compile + classpath launch `java File`.
- [ ] If using `javac --release 25`, only promise running on JDK 25+ runtimes, not JDK 23.
- [ ] Know `JEP 477` was Java 23 preview, `JEP 495` was Java 24 preview, and **`JEP 512` is Java 25 final**.
- [ ] Migrate preview `java.io.IO` to final `java.lang.IO` and drop implicit static import assumptions.
- [ ] When converting to an ordinary class, add appropriate `java.util.*` imports or `import module java.base;` if targeting JDK 25+.
- [ ] Do not treat a compact file as a public API, production architecture, or automatic security sandbox.
- [ ] Complete `Tasks.java` with two valid cases and at least two error cases.
- [ ] Verify behavior against an **actual JDK build** and Oracle/JLS docs; do not rely solely on IDE highlighting.

## 19. Review Questions

**1. Did Java 23 have final compact source files?** No. Java 23 had **JEP 477 Third Preview**; final came in **JDK 25 — JEP 512**.

**2. Is `--enable-preview` needed to run `void main()` in `Hello.java` on JDK 25/27?** No. This is standard syntax.

**3. Without writing a class, does the JVM execute methods “outside a class”?** No. The compiler creates an implicitly declared class containing the methods/fields; the launcher selects `main` of that class.

**4. Is `void main()` a static or instance method?** **Instance method**, because it lacks the `static` keyword.

**5. With both `void main()` and `void main(String[] args)`, which does the launcher pick?** `main(String[])`, even when no args are passed.

**6. Is `private void main()` launchable?** No; a candidate requires `public`, `protected`, or package access.

**7. Why can `List.of(...)` be used in a compact file without an import?** The compiler auto-imports public top-level types from packages exported by `java.base`, equivalent to `import module java.base;`.

**8. How does `IO.println` differ from `println` in the Java 23 preview?** JDK 25 final places `IO` in `java.lang` and **does not auto static-import methods**, so call via `IO.` or an explicit static import.

**9. What does `IO.readln` return on input EOF?** `null`. Must check before `strip()`/parsing.

**10. Should `System.in` be read with `Scanner` after `IO.readln`?** Do not mix; `IO.readln` buffers and documentation warns about behavior when reading the same standard input by other means.

**11. How do `java Hello.java` and `javac Hello.java` differ?** The first does source-file compile + launch; the latter only compiles to a classfile.

**12. Can `package com.example;` be written in a compact file to export a public implicit class?** No; move to an ordinary class in a named package/module.

**13. Does `javac --release 25` make bytecode run on JVM 21?** No. It targets Java 25 classfile/APIs, which older JVMs do not support.

**14. When should you migrate from a compact file to an ordinary class?** When needing reusable APIs, named packages/modules, multiple classes/libraries, tests/build profiles, and clear contracts.

**15. Why not use compact syntax to sandbox user-uploaded code?** Because code runs with the OS/JVM privileges of the process; real process isolation and policies are needed.

## 20. Still-Applicable Official Documentation

1. [JEP 512 — Compact Source Files and Instance Main Methods (Final, JDK 25)](https://openjdk.org/jeps/512): goals, implicit class, main launch, and transition from preview.
2. [Oracle JDK 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): full syntax and standard Java 25 examples.
3. [Oracle JDK 27 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html): evidence the feature continues working in the current JDK.
4. [Oracle JDK 27 — Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html): Java 23 JEP 477, Java 24 JEP 495, Java 25 JEP 512 final.
5. [JEP 477 — Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477): Java 23 milestone, for historical comparison only.
6. [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): Java 24 milestone.
7. [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511), [Oracle JDK 25 Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): automatic imports and `import module` declarations.
8. [JLS 25 — Compact Compilation Units, Section 7.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html): source file semantics and implicit class declaration.
9. [JLS 25 — Implicitly Declared Classes, Section 8.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html): implicit class properties.
10. [JLS 25 — Invoke a main Method, Section 12.1.4](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html): candidate main, `String[]` priority, and instantiation requirements.
11. [Oracle JDK 25 — `java.lang.IO`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): `print`/`println`/`readln`, EOF, encoding, and buffering.
12. [Oracle JDK 25 — `java` Source-File Mode](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): in-memory compile, command-line arguments, multi-file source mode, and annotation processing.
13. [Oracle JDK 27 — `javac`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) and [`javap`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javap.html): source/target classfiles, disassembly.
14. [JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458): source launcher handling source dependencies.
15. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): context for choosing JDK updates/LTS matching lifecycle needs.

> **Takeaway:** On **JDK 25 and later**, short programs can be written concisely in a file containing only **`void main()`** or **`void main(String[] args)`**, run via **`java File.java`** **without enabling preview**. The compiler still creates an **implicit final class**, and the launcher instantiates it when `main` is an instance method. Use **`java.lang.IO`** with **`IO.println(...)`/`IO.readln(...)`** calls, leverage automatic imports from `java.base`, and maintain args/EOF/error checks just like standard Java. When requirements shift toward large APIs/libraries/modules, **transition gradually to ordinary named classes**, without forcing compact files to do what they were not designed for.
