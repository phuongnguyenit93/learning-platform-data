# Automatic Import of `java.base` and Static Methods of `java.io.IO` in Java 24

## 1. Objectives and Version Scope

This lesson belongs to the **Simple Source Files** chapter of module `JAVA_VERSION_JAVA24`. When exploring Java 24 and new capabilities such as Stream Gatherers, the Class-File API, virtual threads, AOT, or post-quantum cryptography, small programs executed directly from source are a convenient way to quickly verify API behavior. However, **implicit imports and the `IO` class changed when Java 25 standardized this feature**. You must distinguish code specific to JDK 24 from idioms supported on maintained JDKs.

After this lesson, you will:

1. Understand precisely how `java.base` is implicitly imported in **JDK 24 simple source files**.
2. Properly use the `print`, `println`, and `readln` methods of **`java.io.IO` in JDK 24**.
3. Know when implicit imports apply and what is **not** automatically imported.
4. Run, diagnose errors in, and migrate Java 24 examples to **compact source files in JDK 25 and later**.
5. Choose stable idioms for learning examples, testing, and application code requiring long-term upgrades.

> **Current Note (November 2026):** This lesson explains the behavior of **Java 24**, where *Simple Source Files and Instance Main Methods* is in its **fourth preview** (JEP 495). Starting in **Java 25**, the feature was standardized under the name *Compact Source Files and Instance Main Methods* (JEP 512). The rule for automatically importing `java.base` types remains valid; however, **automatically importing the `static` methods of `java.io.IO` is an old mechanism that no longer applies from Java 25 onward**. This lesson always states the version of each example to avoid misusing syntax that has changed.

## 2. Background: What Is a Simple Source File?

In Java 24, a **simple source file** allows declaring methods and fields at the top level of the file without writing an enclosing class. The compiler generates an **implicitly declared class** to hold those members.

Create the file `ChaoBan.java`:

```java
void main() {
    println("Xin chào từ Java 24!");
}
```

Run with **JDK 24**:

```bash
java --enable-preview --source 24 ChaoBan.java
```

Output when a compatible console is available:

```text
Xin chào từ Java 24!
```

Three notable points:

- No `class ChaoBan` declaration: this is a simple source file, so it receives the implicit imports specific to this file kind.
- `void main()` serves as the program entry point without `public static`: in JDK 24, this syntax is a **preview** feature.
- `println(...)` invokes an implicitly imported `static` method of **`java.io.IO`**, **not** `System.out.println(...)`.

The `java ... ChaoBan.java` command uses **source-file mode**. Running `.java` files directly has been a stable capability since Java 11; what requires `--enable-preview` here is **Java 24's simple source file syntax**, not source-file mode itself.

## 3. Automatic Import of Public Types from `java.base`

### 3.1. Exact Rule

In every JDK 24 simple source file, the compiler behaves **as if** it had the declaration:

```java
import module java.base;
```

This makes **`public` top-level classes and interfaces** from **packages exported by the `java.base` module** usable directly by their simple names. This is an **on-demand module import**, not just importing a single package.

Commonly used examples:

| Types usable without explicit import | Package in `java.base` | Purpose |
| --- | --- | --- |
| `String`, `Math`, `System` | `java.lang` | Fundamental types and utilities |
| `List`, `Map`, `ArrayList`, `TreeMap` | `java.util` | Collections |
| `Stream`, `Collectors`, `Gatherers` | `java.util.stream` | Stream processing; `Gatherers` finalized in Java 24 |
| `Function`, `Predicate` | `java.util.function` | Functional interfaces |
| `Path`, `Files` | `java.nio.file` | Paths and files |
| `IOException`, `BufferedReader` | `java.io` | I/O |
| `LocalDate`, `Duration` | `java.time` | Date and time |
| `HttpClient` | *Not in* `java.base` (`java.net.http`) | **Not** implicitly imported by this rule |

**Example: a simple file using multiple packages without `import` declarations.** Create `ThongKeTen.java`:

```java
void main() {
    List<String> ten = List.of("An", "Bình", "Chi", "An");

    Map<String, Long> soLan =
        ten.stream().collect(
            Collectors.groupingBy(
                Function.identity(),
                TreeMap::new,
                Collectors.counting()
            )
        );

    println(soLan);
}
```

Run with **JDK 24**:

```bash
java --enable-preview --source 24 ThongKeTen.java
```

Output:

```text
{An=2, Bình=1, Chi=1}
```

In this example, `List`, `Map`, `Collectors`, `Function`, and `TreeMap` are visible thanks to `java.base`; `println` is visible thanks to a **separate implicit import rule for `java.io.IO`** explained in Section 4.

### 3.2. Implicit Import Does **Not** Mean Importing the Entire JDK

Distinguish these cases:

- **Yes:** `public` top-level types in packages exported by `java.base`; e.g., `List`, `Path`, `IOException`.
- **No:** types from other modules, such as `HttpClient` in `java.net.http`, `JFrame` in `java.desktop`, or third-party libraries. These still require explicit imports and module dependencies.
- **No:** types in internal packages not exported by the module; this rule **does not** break module encapsulation.
- **Not by default:** `static` methods or fields of classes in `java.base`. For example, `Math.max(2, 5)` still requires `Math.` or `import static java.lang.Math.max;`.
- **Not automatically applied:** to ordinary source files with an explicit top-level class. In those files, Java continues to implicitly import only `java.lang.*`, not all of `java.base`.

Example with `HttpClient` in a simple source file (JDK 24):

```java
import java.net.http.HttpClient;

void main() {
    HttpClient client = HttpClient.newHttpClient();
    println(client.version());
    client.close();
}
```

Only `import java.net.http.HttpClient;` needs to be imported explicitly. The `java.net.http` module is **not part of** `java.base`. Use a JDK compatible with the APIs called in the example; on JDK 24, `HttpClient.close()` is available.

### 3.3. Distinguishing Implicit Import from Explicit `import module`

In Java 24, `import module java.base;` is syntax from **Module Import Declarations (Second Preview, JEP 494)**. In a **simple source file**, the compiler applies this effect implicitly; you do not need to write that declaration.

If you want the same effect inside an **explicitly declared class**, you must add the appropriate import. Example for **JDK 24 with preview enabled**:

```java
import module java.base;

public class ThuModuleImport {
    public static void main(String[] args) {
        List<String> ten = List.of("An", "Bình");
        System.out.println(ten);
    }
}
```

```bash
java --enable-preview --source 24 ThuModuleImport.java
```

In **Java 25 and later**, `import module java.base;` is standard syntax (JEP 511), requiring no preview flag. Conversely, if you use a normal class **without** `import module java.base;` or `import java.util.List;`, the name `List` will not be resolved automatically.

> **Key takeaway:** An import is a **compile-time name resolution** rule. It does not download Maven libraries, make every Java module a dependency, or grant access to unexported APIs.

## 4. Automatic `static` Import from `java.io.IO` in **JDK 24**

### 4.1. Mechanism and Scope

In addition to importing `java.base`, every JDK 24 simple source file has an effect **equivalent to**:

```java
import static java.io.IO.*;
```

Thus, the utility methods of `java.io.IO` can be called directly without writing `IO.` or `System.out.`.

| Method in **Java 24** | Function | Example |
| --- | --- | --- |
| `println(Object)` | Prints value, newline, and flushes console | `println("Chào");` |
| `println()` | Prints newline and flushes console | `println();` |
| `print(Object)` | Prints value **without** newline and flushes console | `print("Tên: ");` |
| `readln(String)` | Prints prompt and reads a line | `readln("Nhập tên: ");` |
| `readln()` | Reads a line without printing a prompt | `readln();` |

The zero-argument `println()` and `readln()` overloads were added in Java 24. For input, `readln` returns a `String` without line-terminator characters, or `null` at end-of-stream.

**Very important difference in JDK 24:** `java.io.IO` is a **preview API**, its methods rely on **`System.console()`**, and it can throw `IOError` if no console is present (such as some embedded IDE terminals, CI environments, or when input/output is redirected). Therefore, `java.io.IO`'s `println(...)` is **not always a safe drop-in replacement** for `System.out.println(...)` in automation code.

### 4.2. Console Example with Input

Create `HoiTen24.java` (for **JDK 24 + preview** only):

```java
void main() {
    if (System.console() == null) {
        System.err.println("Chương trình này cần console tương tác.");
        return;
    }

    String ten = readln("Bạn tên gì? ");
    if (ten == null || ten.isBlank()) {
        println("Chưa có tên hợp lệ.");
        return;
    }

    print("Xin chào, ");
    println(ten.strip() + "!");
}
```

Run in a compatible terminal:

```bash
java --enable-preview --source 24 HoiTen24.java
```

Sample session:

```text
Bạn tên gì? An
Xin chào, An!
```

The program checks `System.console()` to avoid errors in console-less environments and checks `null` when reaching end-of-input. This is a practical requirement when evaluating Java 24 code that uses `java.io.IO`.

### 4.3. Why Is This Import Only for Simple Source Files?

Consider code with an **explicit class**:

```java
public class KhongPhaiSimpleSource {
    public static void main(String[] args) {
        println("Xin chào");
    }
}
```

On JDK 24, the snippet above **does not compile** because `println` is not automatically imported in an ordinary source file. It can be fixed with:

```java
import static java.io.IO.println;

public class CoImportTuongMinh {
    public static void main(String[] args) {
        println("Xin chào");
    }
}
```

`java.io.IO` is still a **preview API** in Java 24, so preview must be enabled when compiling/running, and the console constraints remain. If you do not need to test Java 24-specific behavior, choose the stable method:

```java
public class OnDinh {
    public static void main(String[] args) {
        System.out.println("Xin chào");
    }
}
```

The latter is compatible across many Java versions and does not depend on simple source file auto-imports or preview APIs.

## 5. What Changed in Java 25 and How to Upgrade

Starting in **Java 25**, JEP 512 finalized the concise source file form as **compact source files**. The `IO` class moved from `java.io.IO` to **`java.lang.IO`**, was standardized, and uses `System.in`/`System.out` instead of `System.console()`. The rule **automatically importing `IO`'s `static` methods was removed**. These changes continue to apply in JDK 26.

| Aspect | JDK 24 — JEP 495 (preview) | JDK 25+ — JEP 512 (standard) |
| --- | --- | --- |
| Feature name | Simple source files | Compact source files |
| `void main()` without class declaration | Yes, requires enabling preview | Yes, no preview flag needed |
| Implicit import of `public` types from `java.base` exports | Yes | **Still yes** |
| Implicit `static` import for `println`, `print`, `readln` | **Yes** | **No longer** |
| Location of `IO` class | `java.io.IO` (preview) | `java.lang.IO` (standard) |
| Quick print in compact/simple file | `println("Chào");` | `IO.println("Chào");` |
| Underlying I/O source of `IO` | `System.console()` | `System.in` and `System.out` |
| Running an example | `java --enable-preview --source 24 Ten.java` | `java Ten.java` |

### 5.1. Migrating JDK 24 Code to JDK 25+

**Java 24 code** (in `Chao24.java`):

```java
void main() {
    List<String> ten = List.of("An", "Bình");
    println(ten);
}
```

```bash
java --enable-preview --source 24 Chao24.java
```

**Equivalent Java 25+ code** (in `Chao25.java`):

```java
void main() {
    List<String> ten = List.of("An", "Bình");
    IO.println(ten);
}
```

```bash
java Chao25.java
```

`List` can still be written directly thanks to the implicit `java.base` import. Only how the print method is called changes. If you keep `println(ten)` and run the file on Java 25+, the compiler reports an error like **`cannot find symbol: method println(...)`** unless a matching method is imported or defined.

If you want to use the short name, explicitly import from the **new location**:

```java
import static java.lang.IO.*;

void main() {
    println("Chạy trên Java 25 trở lên");
}
```

However, writing `IO.println(...)` helps readers immediately recognize the method's origin and eases upgrades.

### 5.2. Most Version-Independent Style

When you want the same collections or Java API example to run on **both JDK 24 and JDK 25+** using compact/simple file syntax, use `System.out.println`:

```java
void main() {
    List<String> danhSach = List.of("Java", "JDK", "JShell");
    System.out.println(danhSach);
}
```

Run commands:

```bash
# JDK 24: needs preview for simple source file syntax
java --enable-preview --source 24 ViDu.java

# JDK 25 and later: compact file form is standard
java ViDu.java
```

If you also need to support JDKs **prior to the standardization of simple/compact source files**, use an **explicit class** and normal imports:

```java
import java.util.List;

public class ViDuOnDinh {
    public static void main(String[] args) {
        List<String> danhSach = List.of("Java", "JDK", "JShell");
        System.out.println(danhSach);
    }
}
```

This option integrates easily into builds, tests, CI, and larger projects. Using a supported JDK still depends on the other APIs the program calls.

### 5.3. Input Behavior Differences to Re-verify

Starting in Java 25, `java.lang.IO.readln(...)` reads from **`System.in`** and `IO.print/println` writes to **`System.out`**. Thus, applications reading from **redirected standard input** work better with the new `java.lang.IO`.

Java 25+ example:

```java
void main() {
    String ten = IO.readln("Nhập tên: ");
    IO.println(
        ten == null || ten.isBlank()
            ? "Chưa nhập tên"
            : "Xin chào, " + ten.strip()
    );
}
```

Run with `java HoiTen25.java` on JDK 25+. `readln` can still return `null` at end-of-stream. According to the `java.lang.IO` API documentation, after calling `readln` once, **do not mix it with other reading techniques directly on `System.in`** because input buffering can cause unspecified behavior. For applications needing charset control, binary I/O, sophisticated input testing, or large data processing, use `BufferedReader`/`Scanner` or dedicated I/O APIs.

## 6. Import Rules Through Comparative Examples

Place the example snippets in **separate files** to test each case accurately.

| Case | File type and JDK | `List.of(...)` without import | Unqualified `println("X")` | `IO.println("X")` |
| --- | --- | --- | --- | --- |
| A | JDK 24, simple source file, preview enabled | ✅ Yes | ✅ Yes (`java.io.IO`) | ✅ Yes (`java.io.IO` via implicit type import) |
| B | JDK 24, explicit class, no imports | ❌ No | ❌ No | ❌ No (missing import for `java.io.IO`) |
| C | JDK 25+, compact source file | ✅ Yes | ❌ No | ✅ Yes (`java.lang.IO`) |
| D | JDK 25+, explicit class, no imports | ❌ No | ❌ No | ✅ Yes (`java.lang.IO` is in `java.lang`) |

`✅` in the table indicates **name resolution**; applications using `java.io.IO` on JDK 24 remain subject to the preview and console conditions noted earlier.

### 6.1. Do Not Confuse `import module` with `import static`

Example (JDK 25+):

```java
import module java.base;      // Types exported by java.base
import static java.lang.Math.max; // A specific static method

public class PhanBietImport {
    public static void main(String[] args) {
        List<Integer> so = List.of(3, 7, 5);
        IO.println(max(so.get(0), so.get(1)));
    }
}
```

Here:

- `List` and `IO` are visible via `import module java.base;` (`IO` is also in `java.lang`).
- `max(...)` is visible via `import static java.lang.Math.max;`.
- Standalone `println(...)` is still **not** imported: you must write `IO.println(...)` or add `import static java.lang.IO.println;`.

In JDK 24, the simple source file's auto-import rule performed **both effects**, but that **does not** make the two kinds of imports synonymous.

### 6.2. Colliding Type Names and Source Code Clarity

Importing many packages at once can cause **type-name ambiguity** when exported packages share identical class names. When encountering `reference to ... is ambiguous`, specify the fully qualified name (such as `java.util.List`) or use an appropriate single-type import.

In documentation, learning examples, and quick experiments, auto-imports reduce ceremony. When writing APIs, production code, or complex projects, explicit imports improve readability, dependency management, and compatibility control.

## 7. Common Errors and Fixes

### `preview features are disabled` Error on JDK 24

**Cause:** running/compiling a simple source file or preview syntax without the required flags.

**Fix:**

```bash
java --enable-preview --source 24 TenTep.java
```

To compile explicitly with JDK 24:

```bash
javac --enable-preview --release 24 TenTep.java
```

`--source 24` in source-file mode and `--release 24` in `javac` specify the version for each tool. Check `java --version` and `javac --version` to verify you are running JDK 24.

### `cannot find symbol: method println(...)` Error on JDK 25+

**Cause:** still relying on the implicit `java.io.IO.*` import from Java 24 preview. That mechanism was removed when Java 25 standardized the feature.

**Fix:** use `IO.println(...)`, or `import static java.lang.IO.println;`. If you do not need the `IO` API, use `System.out.println(...)`.

### `package java.io does not contain IO` Error on JDK 25+

**Cause:** using the old `import static java.io.IO.*;`. **The new class is `java.lang.IO`.**

**Fix:** update to `import static java.lang.IO.*;` or call `IO.println(...)` directly.

### `List` or `Stream` Not Recognized in a Normal Class

**Cause:** implicit module-style import of `java.base` only applies automatically to compact/simple files; ordinary explicit classes do not get this effect.

**Fix:** add `import java.util.List;`, `import java.util.stream.Stream;`, or on JDK 25+, explicitly use `import module java.base;` if genuinely appropriate.

### `java.io.IO` Throws `IOError` on JDK 24 in IDE/CI

**Cause:** `System.console()` can return `null`. That is documented behavior of the Java 24 preview API, not a missing-import error.

**Fix:** check `System.console()` before calling; use `System.out` or an appropriate stable I/O API if targeting automation. When upgrading to JDK 25+, note that `java.lang.IO` uses standard streams so its behavior differs.

### `java.base` Auto-Imported, Yet `HttpClient` Reported Missing

**Cause:** `HttpClient` belongs to the `java.net.http` module, outside `java.base`.

**Fix:** `import java.net.http.HttpClient;` or use the corresponding module import mechanism when supported and appropriate for the project.

## 8. Practice Exercises

1. **JDK 24 — observing implicit imports:** create a simple source file with no `import` lines using `List.of(2, 4, 6)`, `Stream.of(1, 2, 3)`, and `println(...)`. Run with `--enable-preview --source 24`. Identify which parts rely on `java.base` and which rely on `java.io.IO`.
2. **JDK 24 — checking the console:** create a file with `void main()`, check `System.console() == null` before calling `readln("Tên: ")`. Test in an interactive terminal and inside an IDE to observe the difference.
3. **JDK 25+ — upgrading:** take the file from Exercise 1, change `println` to `IO.println`, and remove the preview flags. Keep `List` and `Stream` unchanged to confirm the `java.base` import still works.
4. **Explicit class:** write `public class ThuImport` with `public static void main(String[] args)` and `List.of("A", "B")`. Test without imports, add `import java.util.List;`, and finally try `import module java.base;` on JDK 25+.
5. **Compatibility levels:** rewrite the Exercise 3 example using `System.out.println`; identify which part still depends on the Java 24 preview and propose an explicit-class version if builds must target multiple JDKs.

**Self-check hints:** (1) `List` and `Stream` come from the implicit module import; `println` comes from the special `static` import of `java.io.IO`. (2) `System.console()` can be `null` without a compatible console. (3) Java 25+ uses `IO.println`, not `java.io.IO`. (4) Explicit classes need type imports or supported module imports. (5) `System.out.println` does not depend on the `IO` class; `void main()` outside a class is still a preview feature in Java 24.

## 9. Official Documentation for Cross-Reference

Version-specific sources matter because **the same `println` method name has different import and execution behavior**:

1. [Oracle JDK 24 — Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): implicit import mechanism for `java.base` and `java.io.IO`, source-file execution examples.
2. [Java Language Specification, JDK 24 — Fourth Preview (JEP 495)](https://docs.oracle.com/en/java/javase/24/docs/specs/simple-source-files-instance-main-methods-jls.html): exact specification of the rules equivalent to `import module java.base;` and `import static java.io.IO.*;`.
3. [Oracle API, JDK 24 — `java.io.IO`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/io/IO.html): signatures of the five methods, `System.console()` behavior, and `IOError`.
4. [Oracle JDK 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): standardized form of compact files and `java.base` imports.
5. [Oracle JDK 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): announcement moving `IO` to `java.lang`, removing implicit `static` imports, and finalizing JEP 512 and JEP 511.
6. [Oracle API, JDK 25 — `java.lang.IO`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): standard input/output APIs and notes on mixing `System.in` readers.
7. [OpenJDK — JEP 495](https://openjdk.org/jeps/495), [JEP 512](https://openjdk.org/jeps/512), [JEP 494](https://openjdk.org/jeps/494), [JEP 511](https://openjdk.org/jeps/511): preview history and changes upon standardization.
