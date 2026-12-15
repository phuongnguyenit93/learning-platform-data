# Package, Code Organization, and Reusability Limits of Compact Source Files

## 1. Goals and Java 25 Scope

In **JAVA_VERSION_JAVA25**, Java 25 provides capabilities that remain relevant for modern Java development: compact source files, module imports, flexible constructor bodies, `ScopedValue`, key derivation APIs, AOT cache, and JFR observability. This lesson focuses on one of the most approachable improvements: **compact source files** and their limitations regarding **packages**, **code organization**, and **reusability**.

Under **JEP 512 — Compact Source Files and Instance Main Methods**, this feature was **finalized in Java 25**; `--enable-preview` is not required when using the finalized syntax. Preview examples and older conventions from Java 21–24 hold only historical value, not recommended guidance for new Java 25 projects.

Lesson objectives:

- Know when a `.java` file qualifies as a **compact source file** and distinguish it from an ordinary Java file.
- Explain why compact files **cannot declare a `package`** and why the implicitly declared class **cannot be referenced by name** in Java source.
- Understand the scope of fields, methods, and nested types in a compact file; avoid mistaking them for package-level APIs.
- Know how to extract reusable helpers, promote a program to an **explicit class in a named package**, and organize builds/tests as scale grows.
- Choose compact files in the right contexts: learning, small examples, one-off utilities, experimental entry points; do not make them the default structure for libraries or multi-module applications.

## 2. What is a compact source file really?

A **compact source file** is a Java compilation unit containing method/field/member-type declarations directly after any `import` statements **without writing an enclosing `class` declaration**. The compiler still generates an **implicitly declared top-level class** containing those members.

Example saved as `Hello.java`:

```java
String greeting() {
    return "Hello Java 25";
}

void main() {
    IO.println(greeting());
}
```

Run directly with **JDK 25**:

```bash
java Hello.java
```

Output:

```text
Hello Java 25
```

Even without the word `class`, `greeting()` and `main()` are **instance methods of the same implicitly declared class**, not global functions. Java remains a language where behavior is defined inside classes.

The implicitly declared class has the following characteristics per **JLS Java 25, section 8.1.8**:

| Property | Practical meaning |
|---|---|
| Top-level class, `final` | Cannot subclass the implicitly declared class |
| Belongs to the **unnamed package** | Has no package name to identify and import as a project API |
| Package-level class accessibility | Not a `public class` usable by external packages |
| Directly extends `Object` | Cannot specify `extends OtherBase` |
| Declares no `implements` | Cannot make the implicit class a public implementation of an interface |
| Has a no-argument default constructor | Cannot write custom constructors |
| Class name chosen by host/compiler | Cannot reference the implicit class **by name in source code** |
| Must have a launchable `main` | Compact files target runnable programs, not entry-point-less helper libraries |
| Can contain fields, methods, and member types | Has class structure within file scope, but does not automatically create a reusable public API |

The `javac` compiler typically strips `.java` from the filename to name the class file, such as `Hello.class`. This is an **implementation detail** for compiling and launching; it **does not** make `new Hello()` valid in Java source code.

Canonical references: [JLS Java 25 — Compilation Units `7.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3), [JLS — Implicitly Declared Classes `8.1.8](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8).

## 3. Package limits: no `package com.example`

### 3.1. Compact files are always in the unnamed package

A compact compilation unit **has no `package` declaration**. JLS Java 25 defines it as a distinct kind of compilation unit:

```text
CompilationUnit
  ├─ OrdinaryCompilationUnit
  ├─ CompactCompilationUnit
  └─ ModularCompilationUnit
```

While an ordinary compilation unit allows an optional `package` declaration, a compact compilation unit consists solely of **import declarations** and **class member declarations**, among which there must be at least one method declaration and the implicit class must have a `main` candidate.

**Invalid** example:

```java
// Error: package declaration is not part of compact source file syntax.
package com.example.scripts;

void main() {
    IO.println("Cannot place compact source in a named package");
}
```

To place the file in `com.example.scripts`, you must write an **explicit class**:

```java
package com.example.scripts;

public final class App {
    void main() {
        IO.println("This is a named class in a named package");
    }
}
```

Java 25 also allows **instance `main` inside a named class**, so switching to an ordinary class **does not require reverting to `public static void main(String[] args)`** when targeting Java 25. Simply wrapping members in `class App { ... }` clarifies the entry point's identity.

### 3.2. The unnamed package is not an empty named package

The **unnamed package** is a long-standing Java concept that lets small programs run without declaring a namespace. Ordinary Java files can also reside in the unnamed package:

```java
// Helper.java — ordinary compilation unit in the unnamed package.
final class Helper {
    static String format(String input) {
        return input.strip().toUpperCase();
    }
}
```

Key differences:

- `Helper.java` is **not** a compact source file, because it contains an explicit class declaration `Helper`.
- Another file without a `package` can use `Helper` within the same unnamed package as resolved by the compiler/source path.
- Conversely, code in a **named package** cannot normally import or reference classes in the unnamed package.

Do not treat placing files side by side in a folder as a serious Java library packaging strategy. For projects needing a durable namespace, put APIs in named packages as soon as code sharing arises.

### 3.3. Unnamed modules and JPMS do not give the implicit class a name

Classes not belonging to a named module normally belong to the **unnamed module**. A compact source file resides in the unnamed package of the unnamed module; this **does not create** an exportable package for another JPMS application to invoke the implicit class's members.

Distinguish clearly:

- `import module java.base;` is Java 25's **module import declaration** syntax for importing public types exported by `java.base`.
- A compact source file **implicitly has on-demand imports equivalent to `import module java.base;`**.
- Module imports only shorten **type names** (`List`, `Map`, `Path`...); they **do not** change the implicit class's package and **do not** turn that class into a public API.

This distinction is vital when bringing small examples into projects using `module-info.java`: adjusting imports alone cannot replace designing named packages and exported APIs.

## 4. Class name, constructor, and interface limitations

Consider `CounterDemo.java`:

```java
int value = 0;

void increment() {
    value++;
}

void main() {
    increment();
    IO.println("value=" + value);
}
```

Inside `main()`, you can call `increment()` and access `value` because they are members of **the current implicit class object**. You can use `this.increment()` or method references like `this::increment` in an appropriate instance context.

However, the following **are invalid** for building an API:

```java
// Error: the implicit class is not in scope to be referenced by name.
void main() {
    CounterDemo another = new CounterDemo();  // compile error
    another.increment();
}
```

You also cannot write a `CounterDemo() { ... }` constructor in a compact source file, nor declare `extends`, `implements`, or annotations on the implicit class declaration itself. When you need constructor dependency injection, interface implementation, inheritance, or exposing a type to a framework, **use an explicit class**.

### Note: instance `main` is independent of compact source files

In Java 25, you can write:

```java
package com.example.cli;

public class Main {
    void main(String[] args) {
        IO.println("Hello " + (args.length == 0 ? "friend" : args[0]));
    }
}
```

This is an **ordinary compilation unit** because it has `package` and `public class Main`, even though the entry point is an **instance `main`**. Do not equate "has `void main()`" with "must be a compact source file." They are two capabilities standardized together in JEP 512 that can be used independently depending on context.

## 5. Limits on code organization and file members

### 5.1. Declarations directly inside the implicit class

In a compact source file, after imports you can write:

- **Fields:** e.g., `int total = 0;`.
- **Methods:** e.g., `int calculate(int n)`, `void main()`, `static String label()`.
- **Member classes/interfaces/records/enums** at member declaration positions, e.g., `record Item(...) {}`.
- Method and field access modifiers following class member rules.

You cannot declare a **constructor**, **instance initializer**, or **static initializer block** directly for the implicit class. This is a strict grammar rule, not merely a style recommendation.

Valid example, `Basket.java`:

```java
// List is auto-imported from java.base in compact source files.
record Item(String sku, int quantity) {}

List<Item> sampleItems() {
    return List.of(new Item("BOOK", 2), new Item("PEN", 3));
}

int totalQuantity(List<Item> items) {
    return items.stream().mapToInt(Item::quantity).sum();
}

void main() {
    IO.println("Total quantity: " + totalQuantity(sampleItems()));
}
```

`Item` in this example is a **nested record of the implicit class**, not a public top-level record importable from other packages. If `Item` becomes a shared data transfer object, extract it into a **`public record Item` in a named package**.

### 5.2. A file cannot "export global methods"

Suppose you have `Pricing.java`:

```java
int doublePrice(int price) {
    return price * 2;
}

void main() {
    IO.println(doublePrice(10));
}
```

You **cannot** treat `doublePrice` as a "global Java function" and call `Pricing.doublePrice(...)` from every file, because `Pricing` is only the name used for the class file, not a type name referenceable from Java source.

Stuffing dozens of utility methods into a compact file hoping other files will reuse them leads to unmanageable coupling, missing API boundaries, and no public instantiation point. The right approach is to **extract utilities/services** into named classes.

### 5.3. You cannot omit `main` to make a compact library file

The following example is **invalid as a compact source file**:

```java
// Error: implicit class has no main candidate.
int square(int n) {
    return n * n;
}
```

An implicit class must declare a `main` candidate per the JLS. If you want a pure helper, use an ordinary class:

```java
package com.example.math;

public final class Squares {
    private Squares() {}

    public static int square(int n) {
        return Math.multiplyExact(n, n);
    }
}
```

`Math.multiplyExact` also detects overflow instead of silently returning an incorrect wrapped value in integer arithmetic examples. This is an ordinary helper with a name and package so other components can import, test, and reuse it.

## 6. Java 25 imports: convenient for entry points, not a substitute for architecture

In Java 25, every compact source file **auto-imports** public top-level types in packages exported by the `java.base` module. Thus you can write:

```java
void main() {
    List<String> names = List.of("An", "Binh", "Chi");
    var normalized = names.stream()
            .map(String::strip)
            .toList();

    IO.println(normalized);
}
```

No `import java.util.List;` is needed here. In an ordinary source file, using `List` without its fully qualified name requires `import java.util.List;` or `import module java.base;` (Java 25).

**Important limitations:**

1. Auto-import applies only to **public top-level types in packages exported by `java.base`**; it does not auto-import other standard library modules like `java.sql`, `java.net.http`, or `java.desktop`.
2. External libraries such as Jackson or HTTP clients still require normal dependencies and imports.
3. Java 25 places `IO` in `java.lang.IO`. Its static methods are **not** implicitly imported: write `IO.println(...)` or explicitly `import static java.lang.IO.println;`. Do not use old preview examples that call bare `println(...)` without a static import.
4. Auto-importing many simple type names can introduce **name collisions/ambiguities** when adding other modules/imports; resolve them with single-type imports or fully qualified names.
5. Imports shorten code, but do not give an implicit class a package name, public API, or named-module structure.

Example needing `java.net.http`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;

void main() {
    try (var client = HttpClient.newHttpClient()) {
        var request = HttpRequest.newBuilder(
                URI.create("https://example.com"))
                .GET()
                .build();
        IO.println(request.uri());
    }
}
```

This example uses types from module `java.net.http` in Java 25. It **sends no network request**, merely building a request to illustrate imports and the API. Do not assume `java.net.http.HttpClient` is auto-imported from `java.base`; the `import` lines at the top are required unless `import module java.net.http;` is chosen with appropriate module readability.

## 7. Reusability inside and outside a compact source file

Evaluate three levels of reuse:

| Level | Feasible? | Recommendation |
|---|---|---|
| Calling methods/fields in **the same compact file** | Yes, like ordinary class members | Good for demos, scripts, and small entry points |
| Using a **named helper class** from a compact file | Yes, if the helper is accessible via classpath/module and valid imports | Extract reusable business logic into named classes |
| Another Java file calling members of an **implicit class** | Not as a normal named API, since the implicit class cannot be referenced by name in Java source | Switch to an explicit class with a clear package |
| Using an implicit class as a public service/interface implementation | No, since there is no `implements` clause and the class is neither public nor named | Switch to an ordinary class |
| Building a library JAR whose public API consists of top-level methods in a compact file | Not a valid API model | Define separate public classes/interfaces/records |
| Writing a thin entry point calling a named library | Yes, and a recommended usage pattern | Keep the compact file solely as orchestration |

### 7.1. Extracting a named helper while keeping the entry point compact

Example with two files in the same unnamed package in a practice directory.

`MoneyFormatter.java` (ordinary class):

```java
final class MoneyFormatter {
    private MoneyFormatter() {}

    static String formatVnd(long amount) {
        return String.format("%,d VND", amount);
    }
}
```

`InvoiceDemo.java` (compact source):

```java
void main() {
    IO.println(MoneyFormatter.formatVnd(125_000));
}
```

Both can be compiled and run with JDK 25:

```bash
javac MoneyFormatter.java InvoiceDemo.java
java InvoiceDemo
```

This illustrates a **compact file consuming a named helper**. It **does not** turn `InvoiceDemo` into a helper importable back from another project. When `MoneyFormatter` needs to be reused from named packages, move the helper itself into a named package and adjust access visibility for the published API.

### 7.2. Move to a named package as soon as sharing across modules

Example converting the formatter to:

```java
// src/main/java/com/example/pricing/MoneyFormatter.java
package com.example.pricing;

import java.text.NumberFormat;
import java.util.Locale;

public final class MoneyFormatter {
    private MoneyFormatter() {}

    public static String formatVnd(long amount) {
        var formatter = NumberFormat.getNumberInstance(Locale.forLanguageTag("vi-VN"));
        return formatter.format(amount) + " VND";
    }
}
```

A compact entry point can consume that API if the dependency is placed on the appropriate classpath/module path:

```java
// InvoiceDemo.java, compact source file
import com.example.pricing.MoneyFormatter;

void main() {
    IO.println(MoneyFormatter.formatVnd(125_000));
}
```

This is a better organization path for a growing application:

- `MoneyFormatter` has a **clear name and package**, so it can be imported and tested independently.
- The entry point stays short, only calling the public API.
- Later, `InvoiceDemo` can become a named class without changing the formatter logic.
- If using named JPMS modules, `MoneyFormatter` must reside in an exported package and the consumer module must declare `requires` accordingly; that is a matter of module boundaries, not a shortcut of compact files.

## 8. Evolution path from a compact script to a structured program

Suppose `Report.java` starts as a compact source file:

```java
List<Integer> durations = List.of(120, 80, 100);

double average() {
    return durations.stream()
            .mapToInt(Integer::intValue)
            .average()
            .orElse(0.0);
}

void main() {
    IO.println("Average time: " + average() + " ms");
}
```

When unit tests, dependency injection, or module splitting become necessary, evolve step by step.

**Step A — move into a named class while keeping behavior identical:**

```java
package com.example.reporting;

import java.util.List;

public final class Report {
    private final List<Integer> durations = List.of(120, 80, 100);

    double average() {
        return durations.stream()
                .mapToInt(Integer::intValue)
                .average()
                .orElse(0.0);
    }

    void main() {
        IO.println("Average time: " + average() + " ms");
    }
}
```

This is an ordinary class runnable on Java 25 via the **instance-main protocol**, though logic and data remain coupled to the entry point.

**Step B — extract testable logic:**

```java
// src/main/java/com/example/reporting/Statistics.java
package com.example.reporting;

import java.util.List;

public final class Statistics {
    private Statistics() {}

    public static double average(List<Integer> values) {
        return values.stream()
                .mapToInt(Integer::intValue)
                .average()
                .orElse(0.0);
    }
}
```

```java
// src/main/java/com/example/reporting/Report.java
package com.example.reporting;

import java.util.List;

public final class Report {
    void main() {
        var durations = List.of(120, 80, 100);
        var average = Statistics.average(durations);
        IO.println("Average time: " + average + " ms");
    }
}
```

**Step C — add tests for the stable API:**

```java
// src/test/java/com/example/reporting/StatisticsTest.java
package com.example.reporting;

import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.junit.jupiter.api.Test;

class StatisticsTest {
    @Test
    void computesAverage() {
        assertEquals(100.0, Statistics.average(List.of(80, 100, 120)));
    }
}
```

The JUnit example above requires a compatible JUnit dependency/test runner; JUnit is not bundled in the JDK. Use a build tool to verify `Statistics` and keep the entry point focused on launching/orchestration.

**Evolution diagram:**

```mermaid
flowchart LR
    A["Compact file\nmain + helper methods"] --> B["Named class\nin named package"]
    B --> C["Extract logic into\npublic API / services"]
    C --> D["Tests + library/module boundaries"]
    D --> E["CI, deployment,\nobservability"]
```

You do not have to convert just because a compact file crosses an arbitrary line count. The deciding factors are **needing to call it from elsewhere, separating responsibilities, and establishing a stable contract**.

## 9. Comparing compact, ordinary unnamed, and ordinary named files

| Property | Compact file | Ordinary file in unnamed package | Ordinary file in named package |
|---|---|---|---|
| Enclosing `class` declaration around `main`? | Not required; implicit class generated | Explicit class | Explicit class |
| Has `package com.example;`? | **No** | No | **Yes** |
| Class name usable in Java source? | **No** for the implicit class | Yes | Yes |
| Can instantiate and write custom constructors? | **No** for the implicit class | Yes | Yes |
| Can `extends` / `implements` on the main class? | **No** for the implicit class | Yes | Yes |
| Easily imported for reuse from named packages? | No | No | Yes if `public` and module permits |
| Can use instance `void main()` in Java 25? | Yes | Yes | Yes |
| Has implicit `import module java.base`? | Yes | No (only `java.lang` is implicitly imported as in normal Java) | No |
| Fits quick demos / learning | Very suitable | Possible, though extra boilerplate | Possible, though more structure |
| Fits public API, library, DI framework | Not intended for this purpose | Limited namespace | More suitable |

**Do not conflate** two distinct differences:

- **Unnamed package** concerns namespace and package-level importing.
- **Implicitly declared class** concerns class identity, construction, inheritance, and having a referenceable name.

An ordinary class in the unnamed package still has a name and constructors; a compact file lacks those for its implicit class. Thus the reusability limitations of compact source files go deeper than merely lacking a `package`.

## 10. Running, compiling, debugging, and building

### 10.1. Launching a compact file directly

With `Hello.java`:

```bash
java --version
java Hello.java
java --source 25 Hello.java
```

When using Java 25 for both compile and run, **`--enable-preview` is not needed** for finalized compact source files or instance main methods. `java Hello.java` uses **source-file mode**: the launcher compiles the source and runs the program. `--source 25` makes the source level explicit to the launcher.

### 10.2. Compiling to a class file then running

```bash
javac --release 25 Hello.java
java Hello
```

`javac` may emit `Hello.class` based on the source filename. Running `java Hello` to launch the class file is different from writing `new Hello()` in Java source: the chosen name can be used by the launcher, yet the implicit declaration **is not in scope** in source code to be referenced explicitly.

For projects with standard layout like `src/main/java/...`, when organizing code into named packages, building APIs, and running via Gradle/Maven, **convert the entry point to an ordinary class** and use standard build/toolchain configuration like typical Java applications. Do not assume every plugin/scanner/framework recognizes a compact entry point as a class with an explicit public API; verify actual tooling if keeping one in a production artifact.

### 10.3. Source-file mode is not a library packaging tool

The Java launcher supports running source files and resolving source dependencies under current launcher rules, yet its primary purpose is **launching programs**. It does not turn methods of an implicit class into an exported API or reusable JAR library.

When an application requires versioning, dependency management, reflection frameworks, AOT setup, packaging, and CI-managed test coverage, design named classes/modules properly; keep compact source files as experimentation tools or optional thin entry points where genuinely simple.

## 11. Invalid cases and fixes

| Situation | Why invalid or misleading | Fix |
|---|---|---|
| `package com.example; void main() {...}` | Compact syntax forbids `package` declarations | Write an explicit class inside a named package |
| `new FileName()` from a compact file | Implicit class is not in scope to reference by name | Switch to a named class |
| File with only helper methods and no `main` | Implicit class must have a `main` candidate | Use an ordinary utility/service class |
| Writing a constructor directly in a compact file | No constructor declarations for implicit classes | Use an explicit class when constructors are needed |
| Writing `implements Runnable` on the implicit class | No class header declaration and no direct superinterfaces | Define a named class and `implements` |
| Using `IO.println(...)` on an older JDK | `java.lang.IO` was introduced for Java 25; older runtimes lack it | Use the right JDK/toolchain or target-compatible APIs |
| Calling `println(...)` without a static import | Java 25 does not auto-import `IO` static methods | Use `IO.println(...)` or `import static` |
| Expecting `List` automatically in an ordinary named class | Auto module import `java.base` applies only to compact files | Add `import java.util.List;` or `import module java.base;` |
| Treating nested `record Item` as a top-level API | `Item` is a member type of the implicit class | Extract `public record Item` into a named package |
| Putting all business logic inside `main()` | Hard to test/reuse, bloated entry point | Extract named services/helpers with packages and tests |
| Keeping an "empty" package for a shared library | Named packages cannot import unnamed packages as standard APIs | Move the library into a named package with a stable namespace |

### Common pitfall: old previews

Some Java 21–24 tutorials introduced `Unnamed Classes and Instance Main Methods` in preview mode or used older I/O shortcuts. With Java 25, use **finalized JEP 512**:

- `void main()` and compact source files no longer require preview mode.
- `IO` is now `java.lang.IO`; use `IO.println(...)` under finalized syntax.
- Static methods of `IO` are **no longer** implicitly imported in compact source files.
- Module import declarations (JEP 511) are also final in Java 25, so there is no need to rely on older preview examples for importing types from `java.base`.

If maintaining code written during preview stages, compile with Java 25 and update the I/O and syntax differences rather than copying old tutorials verbatim.

## 12. When to use and when to convert?

**Consider compact source files when:**

- Teaching Java fundamentals, algorithm examples, short scripts, and Java 25 feature demos.
- Writing single-file programs to inspect sample data, prototype processing, or try new APIs without needing namespaces/public APIs.
- Writing a very thin entry point for a named helper/library once execution and packaging are verified.
- Reducing boilerplate during prototyping before finalizing module boundaries.

**Transition to ordinary classes in named packages when:**

- Multiple files or modules need to reuse logic.
- You need to export APIs, generate clear Javadoc, publish a library, or ensure non-colliding namespaces.
- Frameworks need to configure/annotate classes, instantiate them, perform DI, reflection, or proxying on a named type.
- Deploying with Java modules/JPMS, controlling package exports, and managing dependencies via `module-info.java`.
- Maintaining long-term with unit/integration test suites and multiple team members editing code.

**Architectural choice:** keep Java 25 compact source as a **low-friction entry path**, not a replacement for packages, classes, interfaces, and module boundaries. Java 25 supports both styles side by side; being able to evolve between them is a key strength of JEP 512.

## 13. Verification exercises

### Exercise 1 — Running a compact file

Create `Hello.java` with `void main()`, a helper method, and `IO.println(...)`. Run it with Java 25 and check the output; then add `int counter` and observe how members access each other as in an instance class.

**Question:** Does this file declare a global Java function? Why not?

### Exercise 2 — Testing package and identity limits

Test each change in a copy of the file:

1. Add `package com.example;` at the top of the compact file.
2. Reference `new Hello()` in Java source.
3. Delete `main()`, leaving only a helper.
4. Write a `static { ... }` block directly in the compact file.

Predict the errors before compiling, then explain them based on **JLS `7.3 and `8.1.8**, rather than merely memorizing one compiler's error text.

### Exercise 3 — Distinguishing member types from public APIs

In a compact file, declare `record Item(String id, int amount) {}` and use it in `main()`. Then move `Item` to `com.example.model.Item` as a `public record`, add the import to the entry point, and use it from another class in a named package.

**Completion criteria:** understand why a nested record of an implicit class is not equivalent to a public top-level record.

### Exercise 4 — Extracting a reusable helper

Start with `MoneyFormatter.java` + `InvoiceDemo.java` from the example above. Move `MoneyFormatter` into `com.example.pricing`, add unit tests, and keep business logic out of `main()`.

**Completion criteria:** have a named reusable API in an explicit package, while the compact entry point merely invokes that API.

### Exercise 5 — Using version-accurate Java 25 APIs

Create a compact program using `List`, `Path`, and `IO` without importing individual `java.base` types, then try an API outside `java.base` such as `java.net.http.HttpRequest` with an explicit import. Run on Java 25 and compare with an ordinary class to observe auto-import differences.

### Results table to record

| Check | Expected result | Evidence |
|---|---|---|
| `java Hello.java` on JDK 25 | Runs successfully without preview | JDK version and stdout |
| Compact file containing `package` | Compile error | Compiler error |
| Compact file lacking `main` candidate | Compile error | Compiler error |
| Referencing implicit class by name in source | Compile error | Compiler error |
| Compact file calling named helper | Compiles/runs when classpath and source are valid | Stdout + file layout |
| Named package using `public` helper | Import and unit tests pass | Tests |
| Calling `IO.println` in Java 25 | Valid | Compiles and runs |
| Calling `println` without `import static` | Invalid | Compiler error |

## 14. Code review checklist

- [ ] Verify source/target is Java 25; do not use old preview syntax or unnecessary `--enable-preview`.
- [ ] Compact file has no `package` declaration or assumed `class` header.
- [ ] Recognize that file-level fields/methods/types belong to an implicit class, not top-level functions.
- [ ] File has an eligible `main` candidate.
- [ ] Does not attempt to reference the implicit class by name, write constructors, `extends`, or `implements` on it.
- [ ] Does not confuse unnamed package with named package or unnamed module with an exportable API.
- [ ] Does not mistake nested records/classes in a compact file for public reusable top-level types.
- [ ] Uses `IO.println`/`java.lang.IO` properly in Java 25; does not rely on old preview static imports.
- [ ] Uses `java.base` auto-import within its scope; adds explicit imports or `import module` for other modules when needed.
- [ ] Truly reusable functions or data types have been extracted to named helper APIs.
- [ ] When code moves to packages/modules, build, imports, visibility, and tests are updated accordingly.
- [ ] A clear path exists to refactor into ordinary classes when namespaces, DI, Javadoc, or library packaging become necessary.

### Official References

1. [JEP 512 — Compact Source Files and Instance Main Methods (Final, Java 25)](https://openjdk.org/jeps/512)
2. [Oracle Java 25 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html)
3. [Java Language Specification Java SE 25 — section 7.3 Compilation Units](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html#jls-7.3)
4. [Java Language Specification Java SE 25 — section 8.1.8 Implicitly Declared Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.1.8)
5. [Java Language Specification Java SE 25 — section 6.3 Scope of a Declaration](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.3)
6. [Oracle Java 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html)
7. [Oracle Java 25 — The java Command, Source-File Mode](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
8. [JEP 511 — Module Import Declarations (Final, Java 25)](https://openjdk.org/jeps/511)
