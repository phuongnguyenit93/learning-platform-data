# Java 23 Third Preview; Official Form Is Compact Source Files Starting in Java 25

## 1. What Does This Lesson Solve?

In traditional Java, a program that only needs to print a greeting usually starts with many concepts:

```java
public class HelloWorld {
    public static void main(String[] args) {
        System.out.println("Xin chào, Java!");
    }
}
```

This code is completely valid and **continues to be supported**. However, for small exercises, one-off scripts, or introductory sessions, having to immediately introduce `class`, `public`, `static`, and `String[] args` obscures the main point: **writing Java statements**.

The improvement direction prototyped around **Java 23** allows a more compact program:

```java
void main() {
    System.out.println("Xin chào, Java!");
}
```

Starting in **Java 25**, the form above is **official (final)**: it is a **compact source file** with an **implicitly declared class** and an **instance main method** (`main` without requiring `static`). The code still compiles into a **JVM class** and runs on the JVM normally; this is **not a sub-language**, JavaScript, or the JVM allowing statements outside any class.

The exact topic of this lesson is **“Java 23 preview lần 3; hình thức chính thức là compact source file từ Java 25”** (*Java 23 third preview; official form is compact source files starting in Java 25*), part of the **Compact Source Programs** chapter of the **JAVA_VERSION_JAVA23** module. Following the module's direction, we learn Java 23 history to **understand and recognize legacy code**, while **choosing the official Java 25+ syntax for examples intended to be applied today**. For applications using a different JDK, respect the actual language and toolchain rather than copying flags from previews that have changed.

**Objectives after this lesson:**

1. Know the milestones **JEP 477 → JEP 495 → JEP 512** and the meaning of “third preview” versus “official (final)”.
2. Write, run, and compile a **compact source file** on JDK 25+ **without `--enable-preview`**.
3. Understand the implicit class, instance `main`, `main` overload selection, automatic imports, and `java.lang.IO`.
4. Distinguish **compact source files** from **source-file mode**, JShell, and traditional Java classes.
5. Avoid pitfalls when upgrading code from Java 23/24 preview to Java 25–27.
6. Identify the boundaries of the model: suitable for **programming-in-the-small**, not automatically replacing class/package/module structure in large products.

> **Status as of 29/11/2026:** The Oracle Java 25 Language Guide and Java 27 Language Guide still describe **Compact Source Files and Instance Main Methods** as a stable mechanism under **JEP 512**. Do not use `--enable-preview` for this feature on JDK 25–27. For real deployments, prefer a JDK version still supported by the vendor, and verify `java --version`/`javac --version` and the project's release policy.

Sources: [Oracle Java 23 — Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html), [Oracle Java 25 — Compact Source Files](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html), [Oracle Java 27 — Compact Source Files](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html).

## 2. Timeline: Previews and Current API

| Version | JEP | Topic Name in That Release | Status | Correct Understanding Today |
| --- | --- | --- | --- | --- |
| **JDK 21** | **JEP 445** | Unnamed Classes and Instance Main Methods | First preview | Initial idea, **not syntax to pin for new code** |
| **JDK 22** | **JEP 463** | Implicitly Declared Classes and Instance Main Methods | Second preview | Continued refining syntax and behavior |
| **JDK 23** | **JEP 477** | Implicitly Declared Classes and Instance Main Methods | **Third preview** | Historical milestone examined in this lesson |
| **JDK 24** | **JEP 495** | Simple Source Files and Instance Main Methods | **Fourth preview** | Renamed the concept to *simple source files*; still preview |
| **JDK 25** | **JEP 512** | Compact Source Files and Instance Main Methods | **Official (final)** | Use `void main()` syntax and compact source files without preview |
| **JDK 26–27** | Continues under JEP 512 | Compact Source Files and Instance Main Methods | **Official** | Use the documentation/behavior of the actual JDK being run |

**Distinguishing the names:** “unnamed class” (JDK 21), “implicitly declared class” (JDK 22/23), “simple source file” (JDK 24), and “compact source file” (JDK 25+) reflect an **evolving design process**. These names are **not four independent production mechanisms**. When writing new documentation, use the **compact source file** name from JEP 512 and explain that it creates an **implicitly declared class**.

Related milestones:

- **JEP 445**: [OpenJDK](https://openjdk.org/jeps/445).
- **JEP 463**: [OpenJDK](https://openjdk.org/jeps/463).
- **JEP 477**: [OpenJDK](https://openjdk.org/jeps/477).
- **JEP 495**: [OpenJDK](https://openjdk.org/jeps/495).
- **JEP 512**: [OpenJDK](https://openjdk.org/jeps/512).

### 2.1. A Preview Is Not a Stable Feature

In JDK 23, `void main()` placed outside a class declaration used a **preview** language mechanism:

```bash
# Only to reproduce historical JDK 23 behavior:
# Must run JDK 23 itself, do not arbitrarily swap to JDK 27.
java --version
javac --enable-preview --release 23 Hello23.java
java --enable-preview Hello23
```

Or run the source directly on **JDK 23**:

```bash
java --enable-preview --source 23 Hello23.java
```

**Do not use these commands as Java 25+ instructions**. `--enable-preview` is tied to the previews of the **current compiler release**; it does not re-enable or guarantee compatibility with every preview syntax from older releases. Once Java 25 finalized the feature, the sustainable path is using **JDK 25+ with final syntax**, without carrying `--enable-preview` out of habit.

## 3. How Does Java Actually Interpret Four Lines of `void main()`?

A compact source file:

```java
void main() {
    System.out.println("Hello!");
}
```

must still be interpreted under Java's object-oriented model: the compiler generates **an implicit top-level class** that has the `main` method as a member. The class name that the compiler uses in bytecode is an **implementation detail**, usually tied to the filename, **not a Java source name that can be referenced directly**.

### 3.1. Properties of the Implicitly Declared Class

According to the Oracle Java 25/27 Language Guide, the implicit class of a compact source file:

| Property | Behavior |
| --- | --- |
| Location | A **top-level** class, in the **unnamed package** and **unnamed module** |
| `final` | **Yes**, cannot serve as a superclass for another class |
| Direct superclass | `java.lang.Object` |
| Interfaces | Does not implement any interface at the implicit class level |
| Constructor | One default **no-argument** constructor; cannot declare custom constructors for the implicit class |
| Members | Fields, methods, and nested types written at the top level of the compact file become members of the implicit class |
| `main` | Must have **at least one launchable main method** |
| Class name | Chosen by the host/compiler; **cannot refer to the implicit class name directly in Java source** |
| Instantiation | The launcher creates an instance before calling **instance main**; cannot write `new <ImplicitClassName>()` in source |

**Important:** An implicit class is not a “non-existent class”. It exists in the **runtime/bytecode model**; only the **class name declaration is omitted in source**. Therefore, fields, instance methods, `this`, and certain nested classes can be used as normal members of that class.

### 3.2. `void main()` Is an **Instance Method** by Default

Java 25+ example:

```java
String greeting = "Xin chào!";

String message() {
    return greeting + " Từ compact source file.";
}

void main() {
    System.out.println(message());
}
```

`static` is not needed for `greeting` or `message()`, because `main()` is also an instance method. When the launcher instantiates the implicit class object, **instance fields** are initialized and then `main()` is invoked.

This does not allow placing **an arbitrary statement** at file level:

```java
// INVALID if placed directly outside a method body:
System.out.println("Cannot place a statement directly at top level");

void main() { }
```

The constructs supported outside a class declaration are **member declarations** per the compact compilation unit grammar, not free-floating statements like in a shell script.

### 3.3. Why Does the Implicit Class Have No Public API Reusable by Name?

A compact source file is only useful when acting as the **entry point** of a small program. Other code cannot do:

```java
// INVALID under the Java source contract:
// HelloCompact program = new HelloCompact();
```

because `HelloCompact` (even if the compiler uses such a name for the classfile) **is not the name of a declared class referenced by source code**. To share APIs across modules/packages, extract those components into ordinary **named classes/interfaces/records** with appropriate packages and accessibility.

## 4. `main` Can Be Instance or Static, With or Without `String[] args`

Java 25+ expands the **launch protocol** and applies it to ordinary classes as well where appropriate. Common forms:

```java
// 1) Instance method, no parameters — simple compact pattern.
void main() {
    IO.println("Hello");
}
```

```java
// 2) Instance method, accepts command-line arguments.
void main(String[] args) {
    IO.println("args=" + args.length);
}
```

```java
// 3) Static method, no need for public or parameters, still launchable.
static void main() {
    IO.println("Hello from static");
}
```

```java
// 4) Traditional form remains completely valid.
public static void main(String[] args) {
    System.out.println("Hello");
}
```

**Reading the examples in context:** Each code block above is the **content of a separate compact source file** (running on **JDK 25+**). In an **ordinary class**, appropriate forms of `main` can also be placed; replacing `public static void main(String[] args)` with an instance `main` **does not mean you must remove the class declaration as well**.

| Attribute | Rule |
| --- | --- |
| Name | Must be `main` |
| Return type | `void` |
| Parameters | No parameters **or one `String[]` / `String...`** |
| `static` | **Optional** |
| Access | `public`, `protected`, or package access; **`private` is not a launchable main** |
| Priority | If a `main(String[] args)` candidate exists, it **is selected before** a `main()` candidate |
| Instance `main` | Launcher creates an instance via a suitable no-argument constructor and then calls the method |
| No candidate | Compile/launch error depending on the case; no valid entry point |

To see the priority rule, put the following in **`WhichMain.java`**:

```java
void main() {
    IO.println("no args main");
}

void main(String[] args) {
    IO.println("array main: " + args.length);
}
```

Run `java WhichMain.java a b` on **JDK 25+**: the launcher selects **`main(String[] args)`** and prints `array main: 2`. Do not assume declaration order in the source decides which method is chosen.

## 5. Two Ways to Run on JDK 25+: Direct Source or Precompiled

### 5.1. Source-File Mode — Simplest Workflow

Create `HelloCompact.java`:

```java
void main() {
    IO.println("Chạy trực tiếp từ Java source.");
}
```

Commands:

```bash
java --version
java HelloCompact.java
```

On **JDK 25+**, the launcher recognizes the `.java` filename, compiles the required source, and runs the entry point **without a manual `javac` step**.

This is **source-file mode**, a capability that existed prior to compact source files. **Source-file mode and compact syntax are two distinct concepts**:

- Source-file mode: **a way to launch** a program from a source file via `java File.java`.
- Compact source file: **a source declaration form** allowing the class name declaration to be omitted.

You can use source-file mode to run an **ordinary class**:

```java
public class RegularHello {
    public static void main(String[] args) {
        System.out.println("ordinary class cũng chạy từ source");
    }
}
```

with `java RegularHello.java`. Conversely, a **compact source file can still be compiled with `javac`**.

### 5.2. Compiling and Running the Classfile

With `HelloCompact.java` above:

```bash
# Final syntax is only supported when the running javac belongs to JDK 25+.
javac --release 25 HelloCompact.java
java HelloCompact
```

The Oracle Java 25 Language Guide directly shows `javac HelloWorld.java` followed by `java HelloWorld`. The compiler typically derives the classfile name from the filename. **However, in Java source, you must not rely on that name as a declared public Java class**; do not turn an implementation detail into a shared API.

If the current compiler does not accept `--release 25` or the runtime does not support the corresponding bytecode, verify `javac --version`/`java --version` and the versions supported by the toolchain. **`--release 25` does not turn JDK 23 into JDK 25**.

### 5.3. Command-Line Arguments Only Reach `main(String[] args)`

```java
void main(String[] args) {
    IO.println("Số tham số: " + args.length);
    for (String arg : args) {
        IO.println("arg=" + arg);
    }
}
```

Save as `Arguments.java` and run:

```bash
java Arguments.java one two
```

Output:

```text
Số tham số: 2
arg=one
arg=two
```

With `void main()` having no parameters, command-line arguments **do not automatically appear in an undeclared `args` variable**. If the application needs CLI arguments, use `void main(String[] args)`.

## 6. `java.lang.IO` Starting in Java 25: The Most Important Migration Change

Some examples from the **JDK 23/24 preview** wrote:

```java
void main() {
    println("Hello");
}
```

Because in the **JDK 23/24 preview**, simple/implicit-class compilation units automatically imported the **static methods** of `java.io.IO`. This is a **historical mechanism**, not stable syntax to copy into JDK 25–27.

Starting in **JDK 25**, under **JEP 512**, the `IO` class moved to **`java.lang.IO`** and **no longer automatically static-imports its methods** into compact source files. The current pattern is:

```java
void main() {
    IO.println("Hello");
}
```

Or use the traditional API, always explicit:

```java
void main() {
    System.out.println("Hello");
}
```

| Task | JDK 23–24 Preview | Official JDK 25–27 Usage |
| --- | --- | --- |
| IO Class | `java.io.IO` | **`java.lang.IO`** |
| Calling basic print in compact source | Could write `println("hi")` via implicit static import | **`IO.println("hi")`**, no auto-import of static methods |
| Calling string input | Could use `readln("prompt")` in simple file preview | **`IO.readln("prompt")`** |
| Using `System.out.println` | Valid | **Continues to be valid**, independent of preview IO |
| Requires `--enable-preview`? | **Yes**, when using the preview feature | **No**, JEP 512 is final |

**Why does this matter?** Unqualified `println(...)` code that compiled in a JDK 23–24 compact/simple file **may fail to compile on JDK 25+**, even though the feature is now “final”. This is an intentional syntax change made as the preview stabilized, not Java losing console printing capabilities.

### 6.1. `IO.readln` and Input Validation

```java
void main() {
    String raw = IO.readln("Nhập tuổi: ");
    if (raw == null) {
        IO.println("Không có dữ liệu đầu vào (EOF).");
        return;
    }
    try {
        int age = Integer.parseInt(raw.trim());
        if (age < 0 || age > 130) {
            IO.println("Tuổi ngoài phạm vi kiểm tra.");
        } else {
            IO.println("Tuổi hợp lệ: " + age);
        }
    } catch (NumberFormatException e) {
        IO.println("Vui lòng nhập một số nguyên.");
    }
}
```

This is an example **for practicing syntax** on JDK 25+, not a safe input mechanism for every environment: you must account for **EOF, null, excessively long lines, encoding, non-terminal interaction**, and real input-handling policies. A service/server typically has its own input/output protocol; console I/O should not be used as an application API.

### 6.2. Do Not Confuse with `java.io.Console`

`java.lang.IO` is a simple API for **line-oriented console I/O**, not a requirement for every program to replace `System.out` or `java.io.Console`. The current `IO` API is built around `System.in`/`System.out` as of Java 25, unlike the console-based preview approach. Choose the I/O mechanism based on application needs (CLI, file, HTTP, structured logs), rather than forcing `IO` just because a compact source file is used.

## 7. Automatic `import`s: Many Utilities from `java.base`, Not Every Library

A compact source file in Java 25 automatically imports in **module-import-on-demand** fashion all public top-level classes and interfaces from **the packages exported by module `java.base`**. In terms of type-name lookup, this is equivalent to:

```java
// Only to illustrate the import already in effect in a compact source file.
import module java.base;
```

Java 25+ example:

```java
void main() {
    List<String> names = List.of("Hà", "Linh", "An");
    Map<String, Integer> positions = new LinkedHashMap<>();
    for (int i = 0; i < names.size(); i++) {
        positions.put(names.get(i), i);
    }
    IO.println(positions);
}
```

**With no explicit imports** for `List`, `Map`, or `LinkedHashMap`, the code still compiles in a **compact source file** because those types belong to `java.util`, a package of `java.base`.

### 7.1. Scope of Automatic Module Imports

| Question | Answer |
| --- | --- |
| Does it auto-import `java.util.List`? | **Yes**, public type from a package exported by `java.base` |
| Does it auto-import `java.util.stream.Collectors`? | **Yes**, from `java.base` |
| Does it auto-import methods like `List.of` as static imports? | **No**; `List` is imported as a **type**, `of` must still be called as `List.of` |
| Does it auto-import static `IO.println`? | **No** starting in Java 25; call `IO.println(...)` |
| Does it auto-import `java.net.http.HttpClient`? | **No**, the type is in the **`java.net.http` module**, not in `java.base` |
| Does it auto-import classes from a Maven dependency? | **No**; requires classpath/module path and appropriate imports |
| Does the exact same apply to an ordinary source file? | **No**; an ordinary file only has standard imports unless `import module java.base;` is written |
| Does it create a global namespace for other code? | **No**; the implicit class resides in the unnamed package/module and is not referenced by name from source |

**Distinction from independent JEPs:** `import module java.base;` is the **Module Import Declarations** syntax finalized separately in **Java 25 (JEP 511)**. In **compact source files**, the import equivalent to `java.base` is **implicit**. Do not conclude that every ordinary class automatically imports all packages of `java.base` just because compact source files are supported.

### 7.2. Controlling Name Collisions

If code needs two classes with the same name, Java still has name resolution rules, explicit imports, and qualified names. For example:

```java
import java.awt.List; // Java AWT, module java.desktop: the name List is very easy to confuse.

// Syntax example: can reference java.util.List by qualified name if needed.
void main() {
    java.util.List<String> names = java.util.List.of("a", "b");
    IO.println(names);
}
```

**This is a namespace example, not a recommendation to pull `java.awt` into a CLI to avoid imports.** In practical examples, `java.util.List` from `java.base` is sufficient. Having implicit module imports **does not eliminate ambiguity-resolution rules**.

### 7.3. When Additional Modules or Dependencies Are Needed

```java
import java.net.http.HttpClient;
import java.net.URI;

void main() {
    HttpClient client = HttpClient.newHttpClient();
    URI endpoint = URI.create("https://example.org");
    IO.println("HTTP client available; endpoint=" + endpoint);
    // No network request sent in this example.
    client.close();
}
```

`HttpClient` belongs to **`java.net.http`**, not `java.base`, so it **must be imported explicitly**. `URI` belongs to `java.base`; importing it explicitly here only illustrates that writing imports in a compact file **is still valid**. For other modules, whether a type is accessible also depends on module resolution, runtime image, and flags; do not infer from an `import` that the module is guaranteed to exist in a custom `jlink` image.

## 8. Complete Lab 1: Word-Count CLI, Running on JDK 25–27 Without Preview

Create **`WordCountCompact.java`**. This is a runnable program **without a class declaration or explicit imports**, using `List`, `Arrays`, `Locale`, `Map`, `LinkedHashMap`, and `Collectors` brought into name scope via `java.base`. The operations are **stable Java APIs**.

```java
void main(String[] args) {
    List<String> words = args.length == 0
            ? List.of("Java", "compact", "Java", "modern")
            : Arrays.asList(args);

    Map<String, Long> counts = words.stream()
            .map(word -> word.toLowerCase(Locale.ROOT))
            .collect(Collectors.groupingBy(
                    word -> word,
                    LinkedHashMap::new,
                    Collectors.counting()));

    IO.println("tokens=" + words.size());
    IO.println("counts=" + counts);

    long total = counts.values().stream().mapToLong(Long::longValue).sum();
    if (total != words.size()) {
        throw new AssertionError("Word counts do not match input size");
    }
}
```

### 8.1. Running the Source Directly

```bash
java --version
java WordCountCompact.java
java WordCountCompact.java apple BANANA apple
```

**Expected with default no args:**

```text
tokens=4
counts={java=2, compact=1, modern=1}
```

**Expected with three args:**

```text
tokens=3
counts={apple=2, banana=1}
```

Order in the example `Map` is preserved by `LinkedHashMap` — intentionally, to make the output easy to verify. If changed to `HashMap`, do not treat the key order in `toString()` as a stable contract.

**Key takeaways:**

1. The `main(String[] args)` method is an **instance main** despite having no modifier.
2. Code at the **top level of a compact file** actually becomes a method of the **implicit class**.
3. `List`, `Arrays`, `Locale`, `LinkedHashMap`, and `Collectors` belong to `java.base`, so no explicit import is needed.
4. `IO.println` calls the **`java.lang.IO` class of Java 25+**, not bare `println` from the old preview.
5. The `Stream` pipeline and `Collectors` here are **not preview**.
6. Arguments are verified via counting and assertion; the code does not send network traffic, write files, or use global mutable state.

### 8.2. Compiling Explicitly With the Same Target

```bash
javac --release 25 WordCountCompact.java
java WordCountCompact apple BANANA apple
```

Passing condition: source mode and class mode produce the same **logical result**. When using a different JDK tool, replace `--release 25` with a release actually supported by the current compiler, **not lower than 25** if using the final feature.

### 8.3. Practical Limitations of the Example

This is a CLI lab, not a full-featured text tokenizer library:

- Words are split by **each command-line argument**, not a full-text Unicode tokenizer.
- `Locale.ROOT` provides more stable lowercasing across user locales, but does not cover all NLP normalization rules.
- `Collectors.groupingBy` materializes a `Map` in memory; for very large datasets, consider streaming/file pipelines, memory, and incremental processing.
- `args` comes from the user; do not use the contents of `args` to build shell commands/SQL or sensitive paths without validation.

## 9. Complete Lab 2: Instance Fields, Helper Methods, and `this`

A compact source file lets you organize several methods/fields at file level while the problem is still small. Create **`CounterCompact.java`**:

```java
int count = 0;

void increment() {
    count++;
}

String formatResult() {
    return "Đã tăng " + this.count + " lần";
}

void main() {
    for (int i = 0; i < 5; i++) {
        increment();
    }
    IO.println(formatResult());
}
```

Run:

```bash
java CounterCompact.java
```

Output:

```text
Đã tăng 5 lần
```

**Analysis:** `count` is an **instance field** of the compiler's implicitly declared class, and `increment` and `formatResult` are instance methods. `this.count` works because `main` is also an instance method, **without needing `new CounterCompact()` in Java source**. Do not interpret `count` as a global variable outside any class.

### 9.1. Nested Types Can Be Written in a Compact Source File

```java
record Point(int x, int y) { }

int distanceSquared(Point p) {
    return p.x() * p.x() + p.y() * p.y();
}

void main() {
    Point p = new Point(3, 4);
    IO.println(distanceSquared(p)); // 25
}
```

In a compact source file, `record Point` is a **member type** of the implicit class; it does not automatically become a top-level public API for other packages/modules to use. The example is suitable for small exercises; when `Point` becomes a shared domain type, move it into a **named type** in an explicit package.

### 9.2. Disallowed Declarations

Do not write:

```java
// Invalid: statement at top level, not inside a method.
System.out.println("outside method");

// Invalid: trying to define a constructor with the implicit class name,
// but that name is not an identifier usable in Java source.
// HelloCompact() { }

void main() { }
```

Furthermore, you cannot put `package ...;` before the declarations of a compact compilation unit and expect the implicit class to reside in a **named package**: by nature, it lives in the **unnamed package**. For code requiring package/module boundaries, use appropriate ordinary classes.

## 10. Compact Source Files **Differ from** Instance `main` in an Explicit Class

Once you understand the entry-point mechanism, you can write **an explicit class that uses an instance main**:

```java
package example;

public class Entry {
    private final String greeting = "Xin chào từ class bình thường";

    public void main() {
        System.out.println(greeting);
    }
}
```

With **JDK 25+**, the compiler allows such an entry method; `java example.Entry` can launch it, since the class has a suitable no-argument constructor under access rules. **This is not a compact source file**, because it has a `class Entry` declaration and named package `example`.

Conversely:

```java
void main() {
    IO.println("Không có tên class trong source");
}
```

only fits a **compact source file**, with the implicit class belonging to the **unnamed package**.

| Feature | Compact File (JDK 25+) | Ordinary Class with Instance `main` | Traditional Ordinary Class |
| --- | --- | --- | --- |
| `class` declaration | Not needed | Yes | Yes |
| `package` declaration | Not allowed for implicit class | Allowed | Allowed |
| `main` | Instance or static | Instance | Typically `public static void main(String[] args)` |
| Running object | Launcher instantiates implicit class if instance main | Launcher instantiates explicit class if instance main | Calls static main |
| Class name usable in source | No | Yes | Yes |
| Reusable API across packages | Not suitable | Possible | Possible |
| Initial learning overhead | Very little boilerplate | Must understand classes | Must understand class/static |

**Key point:** The two enhancements **complement each other but are not identical**. **Instance main** is an entry-point selection rule; **compact source file** is a kind of compilation unit. Do not infer that every instance `main` lives inside an implicit class.

## 11. How Does a Compact Source File Differ from JShell and Source-File Mode?

| Tool / Mechanism | Characteristics | Goal |
| --- | --- | --- |
| **Compact source file** | Java source form with an implicit class, requiring a launchable `main` | Write concise programs while remaining normal Java source |
| **Source-file mode** (`java File.java`) | Launcher compiles source and runs entry point; supports both ordinary and compact files | Run source quickly without explicit `javac` |
| **JShell** | REPL supporting snippets, state/expressions in a session | Explore APIs, quick trials, no source file with `main` needed |
| **Ordinary source file** | Has class/package name, main, and normal APIs | Libraries, services, modules, multi-component code |
| **JAR/module packaging** | Packages and manages classpath/module path, dependencies, artifacts | Controlled build/release/deployment |

**Choosing the right tool:** If you want to quickly test a `String.strip()` expression in a REPL, JShell may be a better fit than creating a file. If you want to save a **re-runnable CLI exercise**, a compact source file is usually easier to read. If you need exports, dependency injection, public library APIs, package-structured tests, or multiple maintainers, choose ordinary classes and a build system.

**Do not confuse “source-file mode” with “single file, cannot use dependencies”**: Java source-file mode has evolved to support multiple source files (JEP 458 since JDK 22), classpaths, and modules depending on launch flags. However, that **does not make the implicit class name in a compact file a public API**. Keep the scope of the **launcher** distinct from **source grammar**.

## 12. From Compact File to Ordinary Class as the Program Grows

The transition is straightforward: keep `import`s at the top of the file, and place member declarations inside a **named class**. Initial example:

```java
// GreetingCompact.java — compact source file, JDK 25+
String greeting(String name) {
    return "Xin chào, " + name;
}

void main(String[] args) {
    String name = args.length > 0 ? args[0] : "bạn";
    IO.println(greeting(name));
}
```

When explicit API encapsulation is needed:

```java
// File: src/main/java/example/GreetingApp.java
package example;

public final class GreetingApp {
    private GreetingApp() { }

    public static String greeting(String name) {
        return "Xin chào, " + name;
    }

    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "bạn";
        System.out.println(greeting(name));
    }
}
```

In the ordinary class version, the code **deliberately chooses** a `static` design for the helper and entry point instead of keeping an instance main. This is an architectural choice convenient for build frameworks and tests, **not a mandatory requirement** of Java 25.

Example commands:

```bash
javac --release 25 -d out src/main/java/example/GreetingApp.java
java -cp out example.GreetingApp "An"
```

**Differences to review:**

1. **Package** `example` and **named class** `GreetingApp` can be referenced by other Java code.
2. `public static String greeting` is a published API **by design decision**, whereas a compact file helper is not a shared public contract.
3. `System.out.println` remains standard; keeping `IO.println` in libraries/services is not mandatory.
4. If the original had **instance state**, do not convert everything to static for convenience; consider creating a dedicated domain class and injecting dependencies.
5. Ordinary classes do not automatically import all public types from `java.base`. When converting code that uses `List`/`Map`/`Collectors`, add **explicit imports** or use **`import module java.base;`** on JDK 25+ when project policy allows. Do not rely on implicit imports outside compact files.

### 12.1. When Should You “Upgrade the Structure”?

- There are multiple files/modules and some components need to **be referenced by name**.
- A stable API surface, public interfaces, testing/mocking, and package encapsulation are needed.
- Structured management of **dependencies, lifecycle, concurrency, transactions, and I/O resources** is required.
- Writing a library for another team or a published artifact.
- Multiple maintainers needing clear conventions/build automation.

**Compact source files are not wrong**, but they optimize for small programs geared toward learning/prototyping. “Fewer lines” is not the sole architectural criterion as operational requirements grow.

## 13. Migration Workflow from JDK 23/24 Preview to Java 25+

Suppose a project has small exercises written in 2024 on Java 23:

```java
// File Hello23.java — style used in JDK 23 preview
void main() {
    println("Xin chào từ preview");
}
```

In **concept**, `void main()` remains; however, the bare `println` call is no longer auto-imported from `java.io.IO`. To use the **final form** on Java 25+:

```java
// File Hello25.java — stable style, JDK 25+
void main() {
    IO.println("Xin chào từ Java hiện đại");
}
```

Run:

```bash
java Hello25.java
```

Migration steps:

| Step | Check | Action |
| --- | --- | --- |
| **1. Lock target JDK** | `java --version`/`javac --version`, vendor support, CI image | Use JDK ≥ 25 when wanting the final feature |
| **2. Inventory preview code** | Are there `void main`s without a class wrapper? Bare `println(...)`, `readln(...)`? | Isolate preview APIs that changed |
| **3. Update IO** | Are there implicit static imports from JDK 23/24 `java.io.IO`? | Switch to `IO.println`/`IO.readln` (Java 25+) or `System.out.println` |
| **4. Check implicit module imports** | Are types used from `java.base` or external modules? | Use automatic imports within scope, add imports/dependencies as needed |
| **5. Remove old preview flags** | Do scripts have `--enable-preview` solely for compact files? | Remove in Java 25+ targets if **no other preview features** remain |
| **6. Audit entry points** | Multiple `main`s, invalid signatures, or `private` `main`? | Use launchable methods, verify `String[]`-before-no-args rule |
| **7. Run regression checks** | Inputs, outputs, error handling, stdout/exit codes | Compare behavior between target build and reference baseline |
| **8. Decide packaging** | Is the file a script/exercise or shared code? | Keep compact file for small scripts; convert to ordinary class if public APIs are needed |

### 13.1. Do Not Keep `--enable-preview` as “Insurance”

`--enable-preview` on JDK 25/27 enables **other previews of that exact JDK**, not a way to “keep Java 23 preview code running” or a prerequisite for JEP 512. If a program only uses **compact source files + instance main + `java.lang.IO`**, **this flag is unnecessary**.

When a migration involves multiple preview features simultaneously, check **each JEP individually**; do not infer from compact source files becoming final that Structured Concurrency or primitive patterns are also final.

### 13.2. Do Not Try to Maintain Preview `java.io.IO`

In JDK 25, the convenience API for printing/reading is **`java.lang.IO`**. Do not rely on the implicit static-import mechanism of `java.io.IO` from older preview versions. If the same source must run on both JDK 17 and 27, consider a **traditional Java class with `public static void main(String[] args)`**, and `System.out`/`System.in` with compatible APIs rather than using JEP 512 on lower Java targets.

## 14. Common Errors and Diagnostic Guidance

| Symptom | Cause | Current Fix |
| --- | --- | --- |
| `void main()` outside a class fails to compile on JDK 21/22/23/24 | Feature was preview at the time, not final | Use matching release/flags for historical reproduction, or upgrade to JDK 25+ |
| Running on JDK 25+ and `println("hi")` reports cannot find symbol | Static import from `java.io.IO` is no longer implicit | Use `IO.println("hi")` or `System.out.println("hi")` |
| IDE reports `java.io.IO` does not exist on JDK 25 | Preview API changed | Use `java.lang.IO` and final APIs |
| `IO.println` gives “cannot find symbol” | Toolchain is not JDK 25+ or compiler target is older | Check `java --version`, `javac --version`, `--release` |
| Java 23 preview only runs with flags | Expected JEP 477 status | `javac --enable-preview --release 23` and `java --enable-preview` **only** when reproducing |
| `--enable-preview --release 23` does not work with JDK 27 `javac` | Compiler preview only supports previews of its own release | Update code to Java 25+ final; do not treat JDK 27 as JDK 23 |
| `java HelloCompact.java` cannot find file | Wrong working directory or source filename | Use exact `.java` path and source-file mode |
| `java HelloCompact` reports class not found | Not compiled to a classfile on classpath | Run `javac HelloCompact.java` first or use `java HelloCompact.java` |
| Implicit class name cannot be used in `new ...()` | Cannot be referenced by name in Java source | Switch to a named class when needing to instantiate/reuse instances |
| `void main` declared `private` and launcher does not pick it | Private main is not launchable | Use appropriate package/protected/public access |
| `void main` has a parameter other than `String[]` | Not a valid main signature | Change to `void main(String[] args)` or `void main()` |
| File has both `main(String[] args)` and `main()` but picks an “unexpected” method | Launcher prioritizes the `String[]` variant | Re-read entry-point selection; avoid unnecessary overloads |
| Automatic import does not recognize `HttpClient` | Module `java.net.http` is not in `java.base` | Write `import java.net.http.HttpClient;` / configure modules appropriately |
| `List` is ambiguous | Simple name collision across imports/contexts | Use explicit import or fully qualified names |
| Source contains standalone statements outside methods | Compact file is not a script with free-floating statements | Move statements into `main`/helper methods |
| Adding `package example;` to a compact source file | Implicit class belongs to the unnamed package | Create a real named class if a package is needed |
| Assuming `java File.java` automatically grants a sandbox | Source mode is not a sandbox | Use permissions/OS isolation and only run trusted sources |
| Building a release for JDK 17 while using final compact source | `--release 17` does not support Java 25 syntax | Write an ordinary class or raise minimum runtime/toolchain |

**Do not judge results from just a filename or a snippet:** run the exact executable from your intended JDK, read the **full compiler message**, and distinguish **language**, **dependency/module resolution**, **launch protocol**, and **invalid input** errors.

## 15. Performance, Packaging, Security, and Correctness

### 15.1. Less Boilerplate Does Not Mean the JVM Executes Code Faster

A compact source file is ultimately still compiled into a **classfile** and executed by the JVM. There is no basis for claiming a `void main()` program is automatically faster than an ordinary class simply because it has fewer characters.

For comparison:

- **`java App.java` (source mode)** also incurs **compilation overhead at launch time**, suited for quick development/testing.
- **`javac App.java` then `java App`** separates build cost from launch, suited when startup latency matters.
- **Packaged JAR/module applications** have their own classpath, CDS/AOT, configuration, and memory profile.

When measuring startup, separate **source compilation time**, JVM startup, class loading, and time until work is actually ready. **Do not** compare one source-mode run of a compact file against a pre-built JAR and conclude “compact syntax slows down the runtime”.

### 15.2. Source-File Mode Is Not a Security Sandbox

Running `java Untrusted.java` is **executing Java code**, even without manually invoking `javac`. It can read/write files, open network sockets, or perform operations permitted by the JVM/OS and current environment.

For exercises downloaded from the Internet, CI accepting untrusted contributions, or systems letting users submit Java source:

- Do not automatically run source without verifying its origin and dependencies.
- Use container/VM isolation, permissions, network policy, filesystem mounts, and resource quotas if external code must be executed.
- Control secrets in environment variables and command-line arguments.
- Attach timeouts/CPU/memory limits and retain logs according to data policy.
- Do not treat compact source files or Java source mode as a **permission-control mechanism**.

### 15.3. Error Handling Is Still Normal Java

In a compact file, `main` and helper methods should still have proper validation, exceptions, and exit codes like any application:

```java
void main(String[] args) {
    if (args.length != 1) {
        System.err.println("Usage: java RequireNumber.java <integer>");
        System.exit(2);
    }

    try {
        int number = Integer.parseInt(args[0]);
        IO.println("number+1=" + Math.addExact(number, 1));
    } catch (NumberFormatException e) {
        System.err.println("Input must be an integer");
        System.exit(2);
    } catch (ArithmeticException e) {
        System.err.println("Overflow while adding one");
        System.exit(2);
    }
}
```

The example demonstrates **input validation, overflow handling**, and **non-zero exit codes** in a CLI; the filename is `RequireNumber.java`. `System.exit` is suitable for some standalone CLIs but is usually **unsuitable** for reusable library code or where a framework manages the lifecycle.

**Angle brackets `<integer>` in usage are plain text**, not Java generic syntax. When run from Bash, the shell only processes actual arguments; the printed usage string does not cause shell redirection.

## 16. Checking API, Package, and Javadoc Limitations

| Requirement | Supported by Compact File? | Right Approach |
| --- | --- | --- |
| Multiple helper methods | **Yes** | Write methods outside class declaration; they belong to the implicit class |
| Instance fields | **Yes** | `void main` can use fields and `this` |
| Nested class/record | **Yes** | Nested member declarations inside the implicit class |
| Command-line arguments | **Yes** | `void main(String[] args)` |
| Auto-import public classes of `java.base` | **Yes** | Do not infer auto-import of every library/module |
| Public class name for others to `new` | **No** with implicit class | Switch to an ordinary named class |
| Implements an interface at implicit class level | **No** | Declare an explicit class |
| Extends a custom superclass | **No** | Implicit class extends `Object` |
| Custom constructor for implicit class | **No** | Use fields and appropriate initialization or an ordinary class |
| Named package for implicit class | **No** | Switch to `package example; class App { ... }` |
| Javadoc API page for implicit class | **Not a normal public API class** | Oracle notes `javadoc` does not generate API docs for implicit classes; member docs have separate capabilities |
| JAR/CI source build | **Can be precompiled** | Consider build tool integration and packaging targets |

**Regarding Javadoc:** The Oracle Java 25 Language Guide notes that `javadoc` **does not generate API documentation for an implicit class the way it does for a declared class accessible from other classes**, though documenting its fields/methods has specific capabilities. Do not use a compact source file to define a **public library contract** expecting the doclet to generate a standard API namespace.

## 17. Practice Exercises and Answers

### Exercise A — Identifying Release and Preview

**Question:** What is the minimum JDK on which an example writing `void main() { IO.println("Hello"); }` should run **without** needing `--enable-preview`?

**Answer:** **JDK 25**. `void main()` in a compact source file is final under **JEP 512**, and `IO` as `java.lang.IO` officially appears in JDK 25. JDK 23 had preview JEP 477, which is not that exact final API; JDK 24 was still preview JEP 495.

### Exercise B — Fixing an Old Preview Program

Historical source:

```java
void main() {
    println("Java!");
}
```

**Task:** Rewrite to run on **JDK 25+ without preview**.

**Answer:**

```java
void main() {
    IO.println("Java!");
}
```

Or `System.out.println("Java!");` inside the method. No need to import `java.io.IO` or pass `--enable-preview`.

### Exercise C — `main` Selection Order

```java
void main() {
    IO.println("A");
}

void main(String[] args) {
    IO.println("B:" + args.length);
}
```

**Question:** What does running `java Choice.java a b` print?

**Answer:** `B:2`. When both signatures exist, the launcher prioritizes **`main(String[] args)`**, even though `main()` appears first.

### Exercise D — Imported Types in `java.base`

```java
void main() {
    List<Integer> values = List.of(2, 4, 6);
    IO.println(values.stream().mapToInt(Integer::intValue).sum());
}
```

**Task:** Is it necessary to write `import java.util.List;`? What is the output?

**Answer:** In a **compact source file** on JDK 25+, importing `List` is **not required** due to implicit module import from `java.base`. Output is `12`.

### Exercise E — Placing a Statement Directly at File Level

```java
IO.println("Ngoài method");

void main() { }
```

**Question:** Why is this invalid?

**Answer:** A compact compilation unit allows **members of the implicit class** at file level, not **free-floating top-level statements**. Fix by moving `IO.println` inside `main()`.

### Exercise F — Building a Validated CLI

Write a compact source file `Square.java` on JDK 25+ accepting exactly one integer, computing its square, and printing the output. Handle missing/invalid input and overflow.

**Sample answer:**

```java
void main(String[] args) {
    if (args.length != 1) {
        System.err.println("Usage: java Square.java <integer>");
        System.exit(2);
    }

    try {
        int value = Integer.parseInt(args[0]);
        int square = Math.multiplyExact(value, value);
        IO.println("square=" + square);
    } catch (NumberFormatException | ArithmeticException e) {
        System.err.println("Invalid number or overflow: " + e.getMessage());
        System.exit(2);
    }
}
```

Trying `java Square.java 12` prints `square=144`; trying `java Square.java abc` must terminate with a non-zero exit code, without printing a bogus squared result.

### Exercise G — Migrating the CLI to a Named Class

Convert `Square.java` into `package example; public final class SquareApp { ... }` with `public static void main(String[] args)` and extract the calculation logic into a separate unit-testable method. Compare **identical results/exit codes**, distinguishing responsibilities between **Java syntax** and **API design**.

**PASS condition for the exercise set:** JDK 25+ examples run **without preview**, output is accurate, invalid input is handled, and learners can explain why `IO.println` replaces bare `println` from the 23/24 preview.

## 18. Conceptual Questions to Be Able to Answer

### Question 1: Is a “compact source file” a new Java language?

**No.** JEP 512 extends how a Java compilation unit and entry point can be written. The compiler still creates **an implicit Java class**, and bytecode runs under the same Java model. When requiring packages, public APIs, or custom constructors, use ordinary classes as before.

### Question 2: Why is Java 23 called “third preview” while Java 25 is official?

Because the feature went through preview rounds **JEP 445 (21)**, **JEP 463 (22)**, **JEP 477 (23)**, and **JEP 495 (24)** before being standardized by **JEP 512 (25)**. Along the way, **I/O utility syntax and terminology** changed. The 2024 preview is **historical context**, not a permanent commitment to the final API.

### Question 3: Why is `public static void main(String[] args)` no longer required?

Because the launch protocol was expanded to accept certain **non-public and parameterless instance/main** forms, provided there is a valid `main` and a suitable constructor for the launcher to instantiate the class if needed. The traditional form **continues to be supported** and remains well suited for many existing systems.

### Question 4: If there is no class declaration, what is `this`?

It is a reference to **the instance of the implicitly declared class**. The implicit class is still a real class, with fields/methods and a default constructor; it just **has no class name usable directly by Java source code**.

### Question 5: Why does `List` work while `HttpClient` is not auto-imported?

Because a compact source file auto-imports public types from packages exported by **`java.base`**, whereas `HttpClient` lives in the separate **`java.net.http`** module. Automatic import **does not extend to all of Java SE or every dependency**.

### Question 6: Why does `println("hi")` compile in a Java 23 example but error on Java 25?

The 23/24 preview automatically static-imported methods from **`java.io.IO`**; the Java 25 final version moved IO to **`java.lang.IO`** and **removed automatic static imports**. On Java 25+, use **`IO.println("hi")`** or the standard `System.out.println("hi")` API.

### Question 7: Can `java HelloCompact.java` be used in production systems?

Technically yes, but it must be decided based on **startup, dependencies, packaging, build control, reproducibility, and operations**. Source-file mode compiles at launch time; a built, tested, signed, and controllably deployed artifact is usually better suited for large systems. Source mode itself **is not a sandbox**.

### Question 8: Is there a way to use Java 25 features on JVM 17 just by passing `--enable-preview`?

**No.** Preview flags do not backport a Java language feature released in a newer version into an older compiler/runtime. If the product must target Java 17, write an **ordinary class with `public static void main(String[] args)`** and compatible APIs, or upgrade the target JDK after evaluating compatibility.

## 19. Implementation and Review Checklist

1. **Accurate history:** Java 23 JEP 477 **third preview**; Java 24 JEP 495 **fourth preview**; Java 25 JEP 512 **final**.
2. **Current terminology:** refer to it as a **compact source file** with an **implicitly declared class**, not calling final code “unnamed classes preview”.
3. **Right toolchain:** verify `java --version` and `javac --version`; JDK 25+ is needed for final syntax.
4. **No unnecessary preview:** JDK 25+ compact source files do not need `--enable-preview`.
5. **Valid structure:** the top level of a compact file contains fields, methods, and nested declarations, not free-floating statements.
6. **Has a launchable main:** `void main()` or `void main(String[] args)`; may be static, but not private.
7. **Understand main selection rule:** `String[] args` takes precedence when both forms exist.
8. **Understand implicit class:** final, unnamed package/module, extends Object, default no-arg constructor, cannot be referenced by name from source.
9. **Do not rely on classfile name as public API:** it is a compiler/launcher implementation detail.
10. **Use release-appropriate IO:** Java 25+ uses `java.lang.IO`, calling `IO.println`/`IO.readln`; do not copy preview `java.io.IO` or bare `println`.
11. **Limits of implicit import:** only public types from packages of `java.base`; does not auto-import arbitrary modules/dependencies.
12. **Distinguish source mode:** `java File.java` is a launch method, whereas a compact file is a way of writing source.
13. **Can compile separately:** `javac --release 25 File.java`, then run the classfile when separating compilation from startup.
14. **Test arguments and errors:** check no-argument, invalid-argument, and overflow cases; define exit codes when building a CLI.
15. **Do not treat compact source as a sandbox:** it still executes Java code with the runtime/OS privileges.
16. **Move to named class for shared APIs:** when needing packages/modules, interfaces, inheritance, constructors, or public library documentation.
17. **Use proper source target:** JDK 17/21/23 cannot accept JDK 25 final syntax simply via preview flags.
18. **Do not conflate performance:** source-file mode includes compilation-at-launch; runtime performance must be benchmarked separately.
19. **Note version provenance:** JDK 23/24 preview documentation is only for reading historical code, not a JDK 27 production sample.
20. **Always re-verify on the target JDK:** with testable inputs and outputs, rather than just reading blog posts or JEP titles.

## 20. Standard Documentation and Still-Applicable References

1. [Oracle JDK 23 — Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html): **third preview** documentation covering `main` rules, implicit class, and `java.io.IO` auto-imports.
2. [Oracle JDK 23 — Java Language Changes](https://docs.oracle.com/en/java/javase/23/language/java-language-changes-release.html): verifies JEP 477 and Java 23 preview status.
3. [OpenJDK — JEP 445: Unnamed Classes and Instance Main Methods (Preview)](https://openjdk.org/jeps/445): initial Java 21 step.
4. [OpenJDK — JEP 463: Implicitly Declared Classes and Instance Main Methods (Second Preview)](https://openjdk.org/jeps/463): Java 22.
5. [OpenJDK — JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477): Java 23, the direct milestone of this lesson.
6. [Oracle JDK 24 — Simple Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/24/language/simple-source-files-and-instance-main-methods.html): **fourth preview** status, *simple source file* name.
7. [OpenJDK — JEP 495: Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495): Java 24.
8. [OpenJDK — JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): **official Java 25** feature, updating terminology and finalizing behavior.
9. [Oracle JDK 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): practical specification of **main**, implicit class, `java.lang.IO`, imports, and launch modes.
10. [Oracle JDK 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): compares `java.io.IO` → `java.lang.IO`, removal of static imports, and JEP 511/JEP 512.
11. [Oracle JDK 27 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html): confirms **stable usage continues to apply** in the latest JDK.
12. [Oracle JDK 25 — `java` launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): source-file mode, classpath/module resolution, and passing command-line arguments.
13. [Oracle JDK 25 — `javac` compiler](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release 25`, source/target compatibility, and compiler options.
14. [OpenJDK — JEP 511: Module Import Declarations](https://openjdk.org/jeps/511): module imports finalized in JDK 25, related to automatic `java.base` imports of compact files.
15. [OpenJDK — JEP 458: Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458): evolution of **source-file mode** since Java 22; separates launcher knowledge from compact syntax.
16. [Oracle JDK 25 — `java.lang.IO` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html): console I/O methods finalized in Java 25.

> **Conclusion:** **Java 23 third preview (JEP 477) was not the end point of the design**. Java 24 continued previewing, and then Java 25 standardized it as **compact source files and instance main methods (JEP 512)**; that mechanism remains applicable on JDK 27. When writing new code, use **`void main()`/`void main(String[] args)` with `IO.println` or `System.out.println` on JDK 25+ without enabling preview**. Remember that behind the concise source there is still **an implicit Java class**, and transition to named classes/packages/modules when the program needs reusability, scalability, or long-term operation.