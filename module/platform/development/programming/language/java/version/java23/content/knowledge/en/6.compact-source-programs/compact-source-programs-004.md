# Fields, Methods, and Implicitly Declared Classes

> **Chapter: Compact Source Programs — Java 23.** Java 23 introduced the third preview round of **Implicitly Declared Classes and Instance Main Methods (JEP 477)**: **fields, methods, and member types** can be placed directly in a Java file without writing a `class ... { ... }` wrapper. The compiler still creates a **real Java class** to hold these members. Starting in **Java 25**, the mechanism became **official under JEP 512**, titled **Compact Source Files and Instance Main Methods**. Because the module requires using only knowledge still applicable as of **29/11/2026**, this lesson prioritizes **finalized JDK 25+ semantics** and mentions Java 23 preview only to explain changes needed for migration.

## 1. Learning Objectives and Verification Outcomes

After this lesson, the reader will be able to:

1. Distinguish **compact source file**, **compact compilation unit**, and **implicitly declared class** — without confusing Java with scripting languages where methods truly exist outside classes.
2. Declare **instance fields, static fields, instance methods, static methods, and nested records/classes/interfaces** outside an explicit class declaration while still residing in the compiler's implicitly declared class.
3. Explain the **default zero-argument constructor**, the **field initialization → instance main** order, and how `this`/`this::helper` work.
4. Know that the implicit class **has a host-determined name that is not placed in source scope**; you cannot use the filename to write `new GeneratedClass()` in the compact source itself.
5. Identify what **cannot be declared** in a compact unit: constructors, static/instance initializer blocks, `package` declarations, explicit extends/implements on the implicit class, or missing a `main` candidate.
6. Distinguish `void main()`, `void main(String[] args)`, and `static void main()`; understand entry-point selection rules.
7. Use `IO.println(...)` and automatic imports from `java.base` **correctly for JDK 25+**, avoiding copying implicit `println(...)` calls from Java 23.
8. Run with `java File.java` or `javac --release 25 File.java` then `java File`, with expected results and negative tests.
9. Know when to transition to **explicit classes, named packages/modules, and reusable APIs** as the application grows.

### Practice Verification Checklist

| Verification | Expected |
| --- | --- |
| Hello on JDK 25 | `void main() { IO.println("..."); }` runs **without enabling preview** |
| Fields and helpers | `count` increments per valid element; helpers share the implicit object's state |
| Static members | `static final` constants and static helpers work validly |
| Member types | `record`/`interface` directly in compact source are **nested types** of the implicit class |
| Class visibility | Compiler generates a runnable class, but source **cannot reference the implicit class by name** |
| Errors | Code missing `main`, declaring a constructor, or using initializer blocks is rejected by the compiler |
| Migration | Legacy `java.io.IO` or `println(...)` usage is migrated to `java.lang.IO`/`IO.println(...)` |
| Compiler release | `--release 21` rejects Java 25 compact source syntax |

## 2. Timeline From Java 21 to Current JDKs

| JDK | JEP | Name and Status | Notable Changes |
| --- | --- | --- | --- |
| **21** | **JEP 445** | *Unnamed Classes and Instance Main Methods* — first preview | Allowed simplified entry point; no final contract yet |
| **22** | **JEP 463** | *Implicitly Declared Classes and Instance Main Methods* — second preview | Class name chosen by host |
| **23** | **JEP 477** | Same name — **third preview** | Auto-imported public types of `java.base` and static methods of `java.io.IO` |
| **24** | **JEP 495** | *Simple Source Files and Instance Main Methods* — fourth preview | Adjusted terminology; still not final |
| **25 LTS** | **JEP 512** | *Compact Source Files and Instance Main Methods* — **final** | `java.lang.IO`; **no longer auto static-imports IO methods** |
| **26–27** | Continues final mechanism | No longer preview | Use JLS/Javadoc of the target JDK |

**Distinguishing names:** Java 23 described a *simple compilation unit*, while Java 25 final calls it a *compact compilation unit*. Both refer to a source file containing members of an implicitly created class. **Not all semantics from the third preview were preserved**, especially how `IO` is used.

**Current guidance:** write new code with **JDK 25 LTS or another supported JDK with the final feature**; when still supporting Java 21, keep a compatible entry point/ordinary class or split sources by release. Do not carry Java 23 preview class files onto Java 25/27 JVMs without recompiling.

## 3. First Compact Program: There Is a Class Even Without Writing `class`

File **`Hello25.java`**:

```java
String greeting = "Xin chào từ Java 25!";

void main() {
    IO.println(greeting);
}
```

Run directly with JDK 25+:

```sh
java --version
java Hello25.java
```

Output:

```text
Xin chào từ Java 25!
```

There is no explicit class declaration line, yet the compiler interprets this file similarly to a class having:

- Field `greeting` as an **instance field**.
- Method `main()` as an **instance method**.
- A **default no-argument constructor** provided by the compiler.
- Normal properties of a Java class such as extending `java.lang.Object`.

To visualize, this is a **semantic illustration**, **not source written out by the compiler**:

```java
final class Hello25 {
    String greeting = "Xin chào từ Java 25!";

    void main() {
        IO.println(greeting);
    }
}
```

**Note:** in actual compact source, the implicit class name **is not in lexical scope**. That the launcher may generate/run `Hello25.class` does not make `new Hello25()` or `Hello25::main` valid syntax for referencing that class in source.

### Visualizing From Source to Program

```mermaid
flowchart TD
    A["Hello25.java: field and void main()"] --> B["JDK 25 javac / source launcher"]
    B --> C["Implicitly declared final top-level class"]
    C --> D["Implicit no-arg constructor"]
    D --> E["Create instance, run field initializers"]
    E --> F["Call instance main()"]
    F --> G["IO.println(greeting)"]
```

`java File.java` is the **source-file launcher**: internally it still compiles the source and then runs the program, rather than an interpreter bypassing Java class semantics.

## 4. Final JLS: Member Kinds and Restrictions

Per **Java SE 25 JLS §7.3 and §8.1.8**, a compact compilation unit consists of **class member declarations**, has **at least one method declaration**, and must declare **at least one `main` candidate**.

### 4.1. Valid Declarations

| Code at Compact File Level | Meaning |
| --- | --- |
| `int count = 0;` | Instance field; lives on an instance of the implicit class |
| `private final List<String> names = new ArrayList<>();` | Private final instance field |
| `static final int LIMIT = 10;` | Static field |
| `String normalized(String text) { ... }` | Instance method |
| `static boolean valid(String text) { ... }` | Static method |
| `private void helper() { ... }` | Private instance method |
| `record Result(int count) {}` | Nested record |
| `interface Formatter { ... }` | Nested interface |
| `class Helper { ... }` | **Nested member class**, not a second top-level class |
| `void main() { ... }` | Instance main candidate |

Members may carry modifiers such as `private`, `static`, `final` per normal Java rules. Do not confuse them with modifiers of the **implicit class** itself.

### 4.2. Characteristics of the Implicitly Declared Class

- Is a **top-level class, final, non-abstract, package-access**.
- Belongs to the **unnamed package** and **unnamed module**.
- Extends `Object`, **has no direct superinterfaces**.
- Contains the fields, methods, and nested types of the file.
- Has only a **compiler-supplied default no-arg constructor**, with no explicitly declared constructors.
- Has a valid name chosen by the host system; this name **is not in Java source scope**.
- Must declare at least one `main` candidate to be a valid compact source.

**Do not call this class a variable or an “implicitly declared instance”.** A class is a **type**; an instance is only created when the launcher needs to invoke an **instance main**. Static fields belong to the class; instance fields belong to the object.

### 4.3. Invalid Declarations at the Outer Level

| Example / Intent | Why Is It Invalid? |
| --- | --- |
| `package com.example;` with methods outside an explicit class | A compact compilation unit cannot have a package declaration |
| Constructor `Hello25() { ... }` | Cannot explicitly declare a constructor for the implicit class |
| Initializer block `{ ... }` | Instance initializer blocks are disallowed at compact file level |
| Static initializer block `static { ... }` | Static initializer blocks are disallowed at compact file level |
| Attempting to add `extends Base` or `implements X` to implicit class | There is no implicit class header to alter superclass/interfaces |
| Declaring only fields and nested types, no methods | Does not satisfy the compact compilation unit grammar |
| Having helpers but missing a `main` candidate | Compiler rejects an implicit class with no entry point |
| Calling `new Hello25()` inside compact source | Implicit class name is not in scope |
| Declaring only `private void main()` | Private main **is not** a candidate for the launcher to call |

**Field initializers remain valid**, such as `int count = initialValue();` or `static final int LIMIT = 10;`. Only **standalone initializer blocks** are prohibited at the implicit class level; do not misinterpret this as prohibiting all field initialization.

## 5. Fields and Methods: Real State of the Implicit Object

### 5.1. Complete Example: `Counter25.java`

This program keeps a **list in an instance field** and calls **instance helpers** multiple times. The file contains only field and method declarations; there is no class wrapper.

```java
// Counter25.java
final List<String> accepted = new ArrayList<>();
int count = 0;
static final int MAX_LENGTH = 12;

String normalize(String text) {
    return text.strip();
}

void add(String raw) {
    String name = normalize(raw);

    if (!name.isEmpty() && name.length() <= MAX_LENGTH) {
        count++;
        accepted.add(name);
    }
}

void main(String[] args) {
    List<String> inputs = args.length == 0
            ? List.of(" An ", "", " Binh ")
            : Arrays.asList(args);

    for (String input : inputs) {
        add(input);
    }

    IO.println("count=" + count);
    IO.println("names=" + accepted);
}
```

Commands with **JDK 25+**:

```sh
java Counter25.java

# Or compile explicitly and run the class found by the launcher:
javac --release 25 -d out Counter25.java
java -cp out Counter25
```

Default result:

```text
count=2
names=[An, Binh]
```

Command with arguments:

```sh
java Counter25.java "  A  " "" " B "
```

Result:

```text
count=2
names=[A, B]
```

**Member breakdown:**

- `accepted` and `count` are **instance fields**. When the launcher selects instance main, it instantiates the implicit class via the default constructor and initializes that object's fields.
- `MAX_LENGTH` is a **static final field**, belonging to the implicit class, not a local variable.
- `normalize` and `add` are **instance methods**; `main` calls them directly without `static`.
- `inputs`, `input`, and `name` are **local variables**. Their scope follows normal method/loop block rules.
- `List`, `ArrayList`, and `Arrays` can be used by simple name thanks to **automatic `java.base` import-on-demand** in a compact compilation unit.

**Variable distinction:** modifying `count` in `add` is visible in `main` because both methods operate on the **same instance**. Conversely, the local variable `String name` in `add` cannot be accessed directly by `main`.

### 5.2. Can `private` and `this` Be Used?

Yes. This is a real Java class, so instance identity and member access still exist.

```java
// ThisDemo25.java
private String prefix = "Xin chào, ";

private String decorate(String name) {
    return prefix + name.strip();
}

void main() {
    List<String> result = List.of(" An ", " Binh ")
            .stream()
            .map(this::decorate)
            .toList();

    IO.println(result);
}
```

Output:

```text
[Xin chào, An, Xin chào, Binh]
```

Here:

- `this` refers to the **instance** created by the launcher to run instance `main`.
- `this::decorate` is a **method reference to an instance method**.
- `private` restricts member access per Java rules.
- You cannot write `ThisDemo25::decorate` to reference the implicit class by filename in Java source.

**Do not misunderstand:** being able to use `this` **does not** mean you can use the implicit class's name. The JLS specifically states that **the scope of an implicitly declared class declaration is empty**.

### 5.3. How Do Static Members and Instance Members Differ?

```java
// StaticMembers25.java
static final String PREFIX = "N=";
int lastValue = 0;

static int twice(int x) {
    return x * 2;
}

void remember(int x) {
    lastValue = twice(x);
}

void main() {
    remember(5);
    IO.println(PREFIX + lastValue);
}
```

Output:

```text
N=10
```

- `PREFIX` and `twice` are static members; a **static method** cannot directly reference `lastValue` as an instance field without an object.
- `remember` and `main` are instance methods; they can use the `lastValue` field.
- To keep small programs easy to teach, starting with instance methods is usually preferable. However, **there is no rule prohibiting static members** in compact source.
- Do not use the implicit class name to call `StaticMembers25.twice(...)` in source; call `twice(...)` from methods in the same file.

### 5.4. Field Initializers Differ From Initializer Blocks

**Valid:**

```java
int start = 1;
final String message = "started";
static final int LIMIT = 100;

void main() {
    IO.println(message + ": " + (start + LIMIT));
}
```

**Invalid at the outer level of a compact file:**

```java
int value = 1;

// Error: instance initializer block of the implicit class is disallowed.
{
    value++;
}

void main() {
    IO.println(value);
}
```

Likewise, `static { ... }` cannot be placed as a standalone initializer block at the outer level. If setup logic is needed, use a **field initializer**, a **helper method called by main**, or switch to an explicit class to design a clear lifecycle.

### 5.5. Do Not Accidentally Turn Instance Fields Into App-Wide State

The implicit class **does not automatically provide dependency injection, request scoping, transaction context, or thread safety**. In a small console program, a single instance created when the launcher selects instance main suffices. In a long-running multi-session service, keeping mutable fields like `List` or `int count` on a shared object demands dedicated **concurrency and ownership design**.

**Practical rule:** use compact files to teach methods, data, control flow, and create a short entry point; when needing multiple objects, public APIs, packages, or complex lifecycles, move to explicit classes.

## 6. Nested Classes, Records, and Interfaces in Compact Source

A compact source file may contain **member type declarations**. They are **nested types of the implicit class**, not independent public top-level classes.

### 6.1. Record and Instance Helper Example

```java
// Scores25.java
record Score(String name, int points) { }

private int total(List<Score> scores) {
    return scores.stream()
            .mapToInt(Score::points)
            .sum();
}

void main() {
    List<Score> scores = List.of(
            new Score("An", 6),
            new Score("Binh", 9));

    IO.println("total=" + total(scores));
}
```

Output:

```text
total=15
```

- `Score` is a **nested record** (record classes are static member types per Java rules).
- `total` is a **private instance method** of the implicit class.
- `new Score(...)` is valid because **the name `Score` is explicitly declared**.
- `new Scores25()` remains invalid **even within the compact source** because `Scores25` is only a filename/host-class implementation detail, not the source name of the implicit class.

### 6.2. Nested Interface and Class

```java
// NestedTypes25.java
interface Formatter {
    String apply(String text);
}

class PrefixFormatter implements Formatter {
    public String apply(String text) {
        return "-> " + text;
    }
}

void main() {
    Formatter formatter = new PrefixFormatter();
    IO.println(formatter.apply("Hello"));
}
```

Output:

```text
-> Hello
```

`Formatter` and `PrefixFormatter` here are both **member types** of the implicit class. **They should not be used as public library APIs** because the enclosing implicit class cannot be named directly from external source.

If types must exist independently in a named package/module, move them into **top-level classes/interfaces/records in separate files**.

### 6.3. Do Not Mistake a Member Class for a Second Top-Level Class

Example:

```java
class Helper {
    int square(int x) { return x * x; }
}

void main() {
    IO.println(new Helper().square(5));
}
```

This is still **a compact compilation unit** because there is an outer-level method. `Helper` becomes a **member class** of the implicit class.

Conversely, if the file only contains:

```java
class Helper {
    int square(int x) { return x * x; }
}
```

it is an **ordinary compilation unit** with one explicit top-level class; **there is no implicit class**, and no entry point. **Simply omitting `public` does not make a compact program.**

## 7. `main` Selection Rules and Program Lifecycle

### 7.1. Supported `main` Candidate Forms

Starting in JDK 25, methods named `main` can be **static or instance**, have **public/protected/package** access (but not private), return `void`, and take **no parameters or one `String[]`**.

| Declaration | Selectable by Launcher? | Notes |
| --- | --- | --- |
| `void main()` | Yes | Instance, package access |
| `void main(String[] args)` | Yes | Instance, accepts command-line parameters |
| `static void main()` | Yes | Static, no object created to call main |
| `public static void main(String[] args)` | Yes | Traditional form |
| `protected void main(String... args)` | Yes | Varargs equivalent to array parameter |
| `private void main()` | **No** | Private is not a candidate |
| `int main()` | **No** | Return type must be `void` |
| `void main(int number)` | **No** | Parameter is not `String[]` |

**Pick one form of `main` per lesson whenever possible.** Declaring multiple different overloads can cause surprises in entry-point selection.

### 7.2. When Both `main(String[] args)` and `main()` Exist

```java
// WhichMain25.java
void main() {
    IO.println("no-args version");
}

void main(String[] args) {
    IO.println("args version, size=" + args.length);
}
```

Run:

```sh
java WhichMain25.java
java WhichMain25.java A B
```

Expected:

```text
args version, size=0
args version, size=2
```

Per the launcher protocol, **a `main` candidate accepting `String[]` takes priority** over a parameterless candidate, even when argv is empty. If the chosen candidate is an **instance method**, the launcher instantiates the object via the default constructor and calls the method. If the chosen candidate is **static**, no object needs to be created just to invoke main.

### 7.3. Execution Order When Instance `main` Is Selected

```mermaid
flowchart TD
    A["Launcher selects main candidate"] --> B{"Is selected main static?"}
    B -->|Yes| C["Invoke static main; initialize class as needed"]
    B -->|No| D["Use implicit default no-arg constructor"]
    D --> E["Create implicit instance"]
    E --> F["Execute instance field initializers"]
    F --> G["Invoke instance main on object"]
    C --> H["Program executes"]
    G --> H
```

**Static field initializers** still follow JVM class initialization rules. **Do not claim all fields must always initialize before any static main** — distinguish class initialization from object instantiation. If a static main does not instantiate an object, instance fields **are not initialized into an object** merely because field declarations exist.

### 7.4. Why No Explicit Constructor for the Implicit Class?

There is no **source-level type name** for the implicit class, nor a class header to define constructors. This is an **intentional design constraint**: programmers learn fields and methods before learning class/constructor structures. When needing dependency injection or creating multiple parameterized instances, move to an **ordinary class**.

### 7.5. Exceptions Can Occur Before Entering `main`

- A **static field initializer** can throw an exception during class initialization.
- An **instance field initializer** can throw an exception while running the implicit default constructor for instance main.
- Helpers called inside `main` can throw exceptions like normal Java methods.
- **Compact syntax does not bypass Java exceptions, type checking, or initialization order**.

When testing negative cases, save the stack trace and do not confuse application errors with JEP 512 syntax errors.

## 8. `java.lang.IO`: The Most Error-Prone Difference When Upgrading Java 23 → 25

### 8.1. Java 23 Preview Used to Allow Calling `println(...)` Directly

**Solely for understanding Java 23/JEP 477 history:**

```java
// Legacy23.java — HISTORICAL PREVIEW EXAMPLE, do not use as-is on JDK 25.
String greeting = "Xin chào";

void main() {
    println(greeting);
}
```

In Java 23, compact/simple compilation units auto-imported **static methods of `java.io.IO`**, so `println(greeting)` worked in preview with appropriate flags.

**Warning:** do not turn this preview snippet into a Java 25 coding guide. Java 25 changed both the **package of `IO`** and the **auto-import rule for static methods**.

### 8.2. Final Style Starting in Java 25

```java
// Modern25.java — JDK 25+, no preview.
String greeting = "Xin chào";

void main() {
    IO.println(greeting);
}
```

**Under JEP 512:**

- `IO` resides in **`java.lang.IO`**, no longer `java.io.IO` as in the Java 23 preview.
- Java implicitly imports public types of `java.lang` into **every** compilation unit, not only compact files.
- However, **static methods of `IO` are no longer implicitly imported** into compact source.
- Therefore write **`IO.println(value)`**, or choose the familiar `System.out.println(value)`.
- If a short name is truly wanted, you can **explicitly `import static java.lang.IO.println;`**, though that is unnecessary for introductory exercises.
- `IO.readln(String prompt)` is the console input method; tests must be designed to avoid blocking when interactive input is absent.

The exact same `println(...)` method call that was valid in JDK 23 preview **may fail to compile on Java 25 final** without adding an appropriate import. **This is a real migration difference**, not just a JEP rename.

### 8.3. What Should New Code Use?

| Need | Choice |
| --- | --- |
| JDK 25+ console exercise | `IO.println("hello")` |
| Program requiring Java 21 LTS compatibility | `System.out.println("hello")` |
| Reading line input for JDK 25+ lessons | `IO.readln("Tên: ")`, with input validation |
| Production library | Appropriate logging framework / structured logging; do not print secrets to console |
| Migrating JDK 23 preview | Change `java.io.IO` to `java.lang.IO`, replace `println(...)` with `IO.println(...)` as needed |
| Java 25 compact example | Do not add `--enable-preview` just to use `IO` or instance main |

**Do not treat `IO` as an I/O mechanism for arbitrary files or HTTP**. It is a line-oriented console I/O utility; real applications still require error handling, encoding, logging, and input validation.

## 9. Automatic Imports of `java.base` and Their Limits

A compact compilation unit on JDK 25 **automatically imports on demand public top-level classes and interfaces from packages exported by `java.base`**, as if it had:

```java
import module java.base;
```

That allows using types from many `java.base` packages—such as `java.util.List`, `java.util.Map`, `java.util.function.Function`, and `java.util.stream.Stream`—without writing per-type imports.

### 9.1. A Program Requiring Zero Imports

```java
// Frequency25.java — JDK 25+, compact source file.
void main() {
    Map<String, Long> counts = Stream.of("an", "binh", "an")
            .collect(Collectors.groupingBy(
                    Function.identity(),
                    TreeMap::new,
                    Collectors.counting()));

    IO.println(counts);
}
```

Expected:

```text
{an=2, binh=1}
```

`Map`, `Stream`, `Collectors`, `Function`, and `TreeMap` all belong to exported packages in the `java.base` module. There is no implicit import for **every** Java/JDK module.

### 9.2. Outside `java.base` Still Requires Imports

For instance, the HTTP client resides in **`java.net.http`**, not in `java.base`. A compact source file using `HttpClient` must import it:

```java
// HttpType25.java — exercise only checks the type, sends no network request.
import java.net.http.HttpClient;

void main() {
    IO.println(HttpClient.class.getName());
}
```

This can be replaced with **`import module java.net.http;`** under **JDK 25 final JEP 511** once module imports and module readability are understood. However, **compact source by default does not auto-import every module present in the runtime image**.

### 9.3. Automatic Import Can Cause Ambiguous Names

If a compact file also imports another module/package having a public type with the same simple name, the compiler applies Java 25 **shadowing and ambiguity rules**. For example, `java.util.List` in `java.base` and `java.awt.List` in `java.desktop`.

On error, **use fully qualified `java.util.List`** or **import the specific type**. Do not assume “automatic import” means there is always a single unambiguous type choice. Likewise, do not carelessly use `--add-exports` to fix naming errors.

## 10. Running, Compiling, and Inspecting Artifacts

### 10.1. Source-File Launcher, the Shortest Path

From the directory containing `Hello25.java`:

```sh
java --version
javac --version

# The source launcher temporarily compiles using the JDK's own compiler.
java Hello25.java
```

No classpath or complex IDE is needed for a single file using built-in Java SE APIs.

### 10.2. Explicit Compilation

```sh
javac --release 25 -d out Hello25.java
java -cp out Hello25

# View generated class metadata: filename is a host/compiler detail.
javap -p -classpath out Hello25
```

**Evidence to verify:**

- The class file is generated and has the declared fields/methods.
- No source-level class declaration exists in `Hello25.java`.
- `void main()` can be selected by the launcher on JDK 25.
- `--release 25` (or corresponding target JDK) is used, without enabling preview.
- `javap` is a bytecode/class metadata viewer; seeing the name `Hello25` **does not grant permission to use the implicit class name in source code**.

### 10.3. Newer JDKs, Source Targets, and Class-File Versions

On **JDK 27**, final code can be compiled targeting release 27 or (if the compiler still supports the target) 25:

```sh
javac --release 25 -d out Hello25.java
java -cp out Hello25
```

Classes compiled for Java 25 normally have **class-file major 69, minor 0**. Preview class files built by JDK 23 may use **major 67, minor 65535** and **cannot be loaded by a Java 25/27 JVM as compatible previews**. You must **recompile the source after migrating preview → final changes**.

### 10.4. What Happens With Target Java 21?

Try a **negative test** on the JDK 25 compiler:

```sh
javac --release 21 Hello25.java
```

**Expected: compiler error** because the source contains a field and method at compact file level, a grammar form that was not a stable Java 21 feature. **`--release` governs syntax, APIs, and class-file target**, not only the bytecode version.

Similarly, even though `void main()` is in Java 25 final, do not copy that code into a codebase requiring a Java 21 compiler without raising the minimum source level.

### 10.5. Old Preview Flags Are Only for Historical Reproduction

If intentionally studying JEP 477 with **JDK 23**:

```sh
# Only on JDK 23 and using source matching 23 preview.
javac --enable-preview --release 23 Legacy23.java
java --enable-preview Legacy23
```

This is a **historical experiment**. **Do not** run `javac --enable-preview --release 23` on JDK 25: previews can only be enabled for the compiler's current release. Do not keep maintaining Java 23 preview class files in long-term artifacts.

## 11. As the Program Grows: Moving to an Explicit Class

A compact file suits short programs, prototypes, and introductions. When needing **named API structures, packages, testable services, or dependency injection**, moving to an ordinary class is straightforward.

### 11.1. From Compact Source

```java
// Counter25.java
int count = 0;

void add() {
    count++;
}

void main() {
    add();
    IO.println(count);
}
```

### 11.2. To an Explicit Class

```java
// src/com/example/CounterApp.java
package com.example;

public final class CounterApp {
    private int count = 0;

    private void add() {
        count++;
    }

    private void run() {
        add();
        System.out.println(count);
    }

    public static void main(String[] args) {
        new CounterApp().run();
    }
}
```

Compile:

```sh
javac --release 25 -d out src/com/example/CounterApp.java
java -cp out com.example.CounterApp
```

**Why use the traditional form in the example?**

- The class has an **explicit name** `com.example.CounterApp`, referenceable in source.
- Can **add constructors**, constructor injection, interfaces, and declare public APIs.
- Can move logic into service classes and write standalone unit tests.
- `System.out.println` works on older JDKs as well, if the app needs a lower compatibility target.
- When moving to ordinary source, the automatic `java.base` module import of **compact units no longer applies**; if using `List`/`Stream`, standard imports or `import module java.base;` on JDK 25+ are required.

**Key takeaway:** do not cling reluctantly to the implicit class. Compact files are a learning step and utility for small programs, not a requirement to write entire large applications in that form.

### 11.3. When Should You Keep Compact Source?

| Situation | Choose Compact Source? |
| --- | --- |
| An example of loops, conditions, methods/fields | **Yes**, helps learners focus on logic |
| A short Java CLI script using Java 25+ | **Possible**, when runtime and dependencies are clearly managed |
| Prototyping tool needing only a single-file main | **Possible** |
| Backend framework with many public endpoints and DI | **Not suitable as primary structure** |
| Public library needing API docs and packages | **No**, use explicit classes |
| Code required to compile with JDK 21 | **No**, syntax not final at that target |
| JPMS module with specific exports/requires | **Do not use compact file as a substitute for module-info.java** |
| Organization needing long-term binary/API stability | Prefer explicit classes and contract tests |

## 12. Test Matrix for Source, Scope, and Lifecycle

To avoid false conclusions, separate **positive tests** (must compile/run) and **negative tests** (must be rejected by the compiler for the right reason). A negative test **PASSES when the compiler returns the expected error**, not when the process always exits 0.

| Test ID | Scenario | Expected | Verification Level |
| --- | --- | --- | --- |
| **SRC-01** | `Hello25.java`, JDK 25, `void main()` | Runs without preview | Final syntax |
| **SRC-02** | `Counter25.java` with instance fields/helpers | `count=2`, `names=[An, Binh]` | State |
| **SRC-03** | `static final` field + static method | `N=10` per example | Static members |
| **SRC-04** | `this::decorate` in instance main | Decorated name list matches | Instance method reference |
| **SRC-05** | Nested `record Score` | `total=15` | Member type |
| **SRC-06** | Nested `class Helper` + `void main()` | Can instantiate `new Helper()` | Member class |
| **SRC-07** | Only `class Helper {}`, no top-level method | Ordinary source, **not** compact source | Grammar |
| **SRC-08** | Compact source without a `main` candidate | Compiler rejects | Entry point |
| **SRC-09** | Only `private void main()` | Compiler rejects | Main visibility |
| **SRC-10** | Constructor named after file at compact level | Compiler rejects | No constructor |
| **SRC-11** | `static { ... }` at compact level | Compiler rejects | No initializer blocks |
| **SRC-12** | `{ ... }` at compact level | Compiler rejects | No initializer blocks |
| **SRC-13** | `package com.example;` + top-level compact main | Compiler rejects | Unnamed package |
| **SRC-14** | `new Hello25()` inside compact file | Compiler rejects type name | Implicit-class scope |
| **MAIN-01** | Only `void main()` | Launcher creates object and calls instance main | Launch protocol |
| **MAIN-02** | Only `static void main()` | Launcher calls static main | Launch protocol |
| **MAIN-03** | Both `main()` and `main(String[] args)` | **Selects `String[]` version** | Overload priority |
| **IMP-01** | Compact `Frequency25.java` using Map/Stream without imports | Compiles on JDK 25 | Automatic java.base import |
| **IMP-02** | Compact code using `HttpClient` without import | Compiler error | Outside java.base |
| **IMP-03** | Add `import java.net.http.HttpClient;` | Compiles | Explicit import |
| **IO-01** | `IO.println(...)` JDK 25 | Valid | java.lang.IO |
| **IO-02** | Unqualified `println(...)` on JDK 25 | Fails to resolve method | Preview → final delta |
| **IO-03** | `import java.io.IO;` on JDK 25 | Cannot be used as final `IO` API | Package migration |
| **MIG-01** | `javac --release 21 Hello25.java` | Compiler rejects compact syntax | Source compatibility |
| **MIG-02** | `javac --release 25 Hello25.java` | Compiler succeeds | Source compatibility |
| **MIG-03** | Migrate Java 23 preview code, recompile JDK 25 | No longer depends on preview class 67.65535 | Bytecode migration |
| **OPS-01** | Source launcher `java Hello25.java` | Runs without manual javac step | Tooling |
| **OPS-02** | Build `javac -d out` then `java -cp out Hello25` | Runs with identical behavior | Tooling |
| **OPS-03** | Refactor to `com.example.CounterApp` | Behavior preserved, clear type name | Design |

**Run tests in an organized way:** do not place intentionally broken snippets in the same production build directory/batch and treat every build failure as a pass. Run each case with expected exit codes and compiler diagnostics; only integrate **valid** code into application artifacts.

### 12.1. Negative Test Example: Missing Main Candidate

```java
// MissingMain25.java — INVALID.
int count = 0;

void increase() {
    count++;
}
```

**Expected:** the compiler rejects the compact class because there is no launcher-accepted `main` method. Having `increase()` satisfies the **at least one method** rule, but **fails the main candidate requirement**.

### 12.2. Negative Test Example: Attempting to Reference Implicit Class by Filename

```java
// NameIsNotInScope25.java — INVALID.
void main() {
    new NameIsNotInScope25();
}
```

**Expected:** the compiler reports that type `NameIsNotInScope25` cannot be found in source. Do not confuse this with `java -cp out NameIsNotInScope25` being able to use the name stored by the compiler in the class file for the launcher to locate the entry point.

### 12.3. Negative Test Example: Implicit Static IO Call

```java
// MissingIOImport25.java — INVALID without import static.
void main() {
    println("Không còn implicit static import từ JDK 25");
}
```

**Fix to:**

```java
void main() {
    IO.println("Đã sửa theo JDK 25 final");
}
```

**Do not fix with `--enable-preview`:** the issue here is that **static import rules changed**, not a missing preview flag.

## 13. Diagnosing Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `javac: class, interface, enum, or record expected` at first field/method | Old compiler/source target | Use JDK 25+ final compiler or write an ordinary class |
| `java` reports `main` not found | Missing candidate or `private`/wrong params/return type | Use valid `void main()` or `void main(String[] args)` |
| `println` fails to resolve after upgrading Java 23 to 25 | JDK 25 does not implicitly static-import IO | Use `IO.println(...)` or `System.out.println(...)` |
| `java.io.IO` missing unlike old preview code | `IO` moved to `java.lang` in JDK 25 | Update code and recompile against final API |
| `List` resolves without import | Compact unit auto-imports `java.base` | Do not assume this works in a Java 21 ordinary class |
| `HttpClient` fails to resolve by simple name | Not in `java.base` | Add `import java.net.http.HttpClient;` |
| Using `this` inside static main causes error | Static context has no implicit object reference | Switch to instance main or create an object of an **explicit type** |
| Helper method cannot see field | Helper is static while field is instance | Make helper instance or design state explicitly |
| Typing constructor `FileName() { ... }` fails to compile | Implicit class has no source-level name/explicit constructor | Use field initializer/helper, or convert to explicit class |
| File-level `static { ... }` / `{ ... }` blocks error | Compact unit forbids initializer blocks | Refactor into field initializer/helper |
| A file with only a nested class does not auto-run | It is an ordinary compilation unit, not compact | Add a compact-level `main` method or entry point in explicit class |
| Creating `new FileName()` inside compact file fails to resolve | Host-class name is not in Java source scope | Use `this` in instance methods, nested types, or explicit class |
| Java 23 preview class fails on JVM 25 | Preview binary version is tied to its release | Migrate source and recompile |
| `javac --release 21` rejects compact syntax | Java 21 language did not finalize this feature | Keep ordinary class targeting 21 or raise minimum source |
| JavaDoc does not produce expected public API docs | Implicit class is not a type with a public source name | Use an explicit class to build long-term documented APIs |
| Multi-package/module project becomes hard to manage | Compact unit lives in unnamed package | Split into named packages/JPMS modules with ordinary classes |
| IDE shows red errors while compiler 25 succeeds | Language level/plugin not updated | Select JDK 25+ and upgrade IDE syntax support |
| Output changed between Java 23 preview and 25 | IO import and console implementation changed | Use final IO API and test behavior, do not retain preview |

**Do not fix every error with JVM flags.** First distinguish **compiler syntax**, **JLS scope**, **entry-point selection**, **IO API migration**, and **runtime packaging**.

## 14. Review Questions With Answers

**1. Is a field in a compact source file truly a file-level variable?**

No. The compiler places the field as a **member of the implicit class**. A field without `static` is an **instance field**; a static field belongs to the class just like in regular Java.

**2. Why can `void main()` call `add()` directly?**

Because both are **instance methods of the same implicit class**, and the launcher creates an instance to call instance `main`. There is no need to temporarily turn all helpers into static methods.

**3. Can `static final` constants be declared in compact source?**

Yes. Class members follow normal Java rules; `static final int MAX = 10;` is valid.

**4. Is the implicit class nameless at runtime?**

No. The host chooses a name for representation and the compiled class; it is just that **the name is not in Java source scope**. You can use `this` but cannot use the filename to reference the implicit class as a type.

**5. Why is `new Score(...)` valid while `new Scores25()` is not?**

`Score` is **explicitly declared as a nested record**. `Scores25` is only the filename/host-chosen class, with no source-level declaration for the implicit class.

**6. Can constructors or initializer blocks be written for the implicit class?**

No. The JLS allows only the **implicit default constructor**. You can initialize fields via expressions and use helpers called by main, or convert to an explicit class.

**7. How are two overloads `main()` and `main(String[] args)` prioritized?**

The launcher prioritizes the **`main` candidate with a `String[]` parameter**. Only when no such candidate exists is the parameterless candidate chosen.

**8. Why might `println("hi")` in a Java 23 blog post fail on Java 25?**

Java 23 preview auto-imported static methods from `java.io.IO`; Java 25 final moved `IO` to `java.lang` and **no longer auto-imports static methods**. Use `IO.println("hi")`.

**9. Can compact source replace JPMS `module-info.java`?**

No. A compact class lives in the **unnamed package/module**, intended for single-file learning/prototyping. It does not provide an API module with `requires`/`exports` like a named module.

**10. Can `javac --release 21` compile Java 25 compact source?**

No. `--release` controls the **source language level and API/class-file target**, not only the bytecode version. You need an ordinary class compatible with Java 21 or a higher release target.

## 15. Checklist to Avoid Using Outdated Preview Knowledge

- [ ] Know Java 23 used **JEP 477 third preview**, not confusing it with Java 25 final.
- [ ] When writing new code, follow **JEP 512/JLS SE25+**.
- [ ] Do not enable `--enable-preview` just to use compact files on JDK 25.
- [ ] Use a still-supported JDK/vendor; do not treat non-LTS JDK 23 as a production baseline.
- [ ] Remember a compact file still creates an **implicitly declared Java class**.
- [ ] The implicit class is top-level, final, package-access, in the unnamed package/module.
- [ ] Do not put `package ...;` inside a compact compilation unit.
- [ ] Know the compiler generates a **default no-arg constructor**; do not write a constructor manually.
- [ ] Do not use static/instance initializer blocks at compact level.
- [ ] Have at least **one method declaration and one `main` candidate**.
- [ ] Distinguish instance and static fields/methods as in regular Java.
- [ ] `this`/`this::helper` can be used in instance methods.
- [ ] Do not use the host-chosen/generated class name in Java source.
- [ ] Nested `record`, `class`, `interface` are members of the implicit class.
- [ ] Do not mistake a nested class for a public top-level library class.
- [ ] Understand the priority order: `main(String[] args)` before `main()`.
- [ ] Know static main does not require instantiating an object to run.
- [ ] Field initializers are valid; standalone initializer blocks are prohibited.
- [ ] Use `IO.println(...)` from `java.lang.IO` on JDK 25+.
- [ ] Do not copy Java 23 implicit `println(...)` into final source.
- [ ] Know automatic imports cover only exported packages of `java.base`.
- [ ] For `java.net.http.HttpClient`, declare an appropriate import.
- [ ] Test `java File.java` and `javac --release 25` separately.
- [ ] Do not carry preview class files **67.65535** into newer JVMs.
- [ ] Do not use `--release 21` with final compact source syntax from 25.
- [ ] Negative tests report **intentional** compile errors and are verified.
- [ ] As the app grows, convert into explicit classes, packages, and API contracts.
- [ ] CI verifies compiler version, runtime, scope, main selection, and IO migration.

## 16. Conclusion

**The lasting evolution from Java 23 is not “Java has no classes anymore”, but “writers of small programs do not have to declare a class from the very start”.** Fields, methods, and nested types in compact source remain members of an **implicitly declared final class**, obeying Java's **field initialization, method invocation, modifiers, and type safety**. Java 25 made this mechanism standard under **JEP 512**, accompanied by **`java.lang.IO`**, automatic import-on-demand of `java.base`, and instance main invocation.

For current code, use **JDK 25+ final syntax**, **`IO.println(...)` or `System.out.println(...)`**, and write tests for state, entry points, and inputs. When needing public APIs, multiple objects, named packages/modules, or framework integration, **switch to an explicit class**. Java 23 preview examples are only useful as context to understand the changes; new projects should not be locked to legacy preview source/class files.

## Official References

- [JEP 445 — Unnamed Classes and Instance Main Methods (Preview)](https://openjdk.org/jeps/445) — first preview JDK 21.
- [JEP 463 — Implicitly Declared Classes and Instance Main Methods (Second Preview)](https://openjdk.org/jeps/463) — Java 22.
- [JEP 477 — Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) — Java 23.
- [JEP 495 — Simple Source Files and Instance Main Methods (Fourth Preview)](https://openjdk.org/jeps/495) — Java 24.
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — **final Java 25**.
- [Oracle Java 23 — Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html) — syntax, `java.io.IO`, and automatic imports of the preview release.
- [Oracle Java 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — implicit class model, `java.lang.IO`, launch protocol, and migrating to explicit classes.
- [Oracle Java 25 — Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — history from preview → final.
- [Oracle Java 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — IO differences between preview and final.
- [Java SE 25 JLS §7.3 — Compilation Units](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3) — compact compilation unit grammar.
- [Java SE 25 JLS §8.1.8 — Implicitly Declared Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8) — class properties, fields/methods/member types, and constructor restriction.
- [Java SE 25 JLS §12.1.4 — Invoke a main Method](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.1.4) — main candidates, selection, and instance invocation.
- [Oracle Java 25 — java.lang.IO](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/IO.html) — console print/println/readln.
- [Oracle Java 25 — javac Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — `--release` and source compatibility.
- [Oracle Java 25 — java Launcher](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — source-file mode and entry points.
- [Oracle Java 27 — Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — final status still applicable in current JDK.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — choosing a JDK line still receiving security updates.
