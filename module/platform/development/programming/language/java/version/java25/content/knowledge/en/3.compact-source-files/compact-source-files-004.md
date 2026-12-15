# Implicit Imports and Recognizing Which Type Names Are Available

## 1. A program with no `import` can still use `List`?

Consider **`QuickSummary.java`** written for **Java 25**:

```java
// QuickSummary.java — compact source file, JDK 25
void main() {
    List<String> names = List.of("Lan", "Minh", "An");
    var sorted = names.stream()
            .sorted(Comparator.naturalOrder())
            .toList();

    IO.println("Today: " + LocalDate.now());
    IO.println("List: " + sorted);
}
```

Run command:

```bash
java --version
java QuickSummary.java
```

This file has no explicit `class` declaration, nor does it have `import java.util.List;`, `import java.util.Comparator;`, or `import java.time.LocalDate;`. Yet on **JDK 25**, those three type names work because it is a **compact source file**: Java automatically imports on demand the **public top-level types** in packages exported by the `java.base` module. `IO` is `java.lang.IO`, which is also available by its simple name.

The lesson **"Implicit Imports and Recognizing Which Type Names Are Available"** belongs to the **Compact Source Files** chapter in module `JAVA_VERSION_JAVA25`. Its aim is to teach accurate current Java 25 semantics, helping you read API docs, experiment with single-file utilities, and assess JDK upgrade impacts. We **do not treat behavior that changed from Java 21–24 preview releases as current rules**.

After this lesson, you should be able to explain:

1. **Which imports are always present** in Java code, and **which imports exist only in a Java 25 compact compilation unit**.
2. Why `List`, `Map`, `Path`, `Stream`, and `LocalDate` work without written imports in a compact file, whereas `HttpClient` or an external library class does not appear automatically.
3. Why you can call `IO.println(...)` yet **cannot arbitrarily call `println(...)`** without a static import.
4. The difference between a **public top-level type**, **member/nested type**, **static method**, and **module name**.
5. How to resolve simple-name collisions when importing additional modules, how to check packages/modules using Java SE 25 documentation, and a workflow for fixing `cannot find symbol`.

### 1.1. Conceptual name-resolution flow

```mermaid
flowchart TD
    A["Encounter simple type name in code: List"] --> B{"Is the source file a compact source file?"}
    B -->|"Yes"| C["Has implicit import equivalent to import module java.base"]
    B -->|"No"| D["Only implicit java.lang.* + explicit imports and in-scope declarations"]
    C --> E{"Does the name match an accessible, unambiguous type?"}
    D --> E
    E -->|"Yes"| F["Compiler resolves the type name"]
    E -->|"No"| G["Check package/module, imports, shadowing, or use fully qualified name"]
```

This is a diagnostic guide diagram, **not a replacement for the complete name-resolution order in the Java Language Specification**. A type name can be shadowed by another declaration in scope or become ambiguous; having a module import does not mean every simple name always resolves.

## 2. Official rules in Java 25

### 2.1. Two mechanisms to distinguish

**First mechanism: `java.lang` for every compilation unit.** Common public types such as `String`, `Object`, `System`, `Math`, `Integer`, and `IO` in `java.lang` can be used by simple name without writing `import java.lang.*;`. This applies to both ordinary classes and compact source files.

**Second mechanism: `java.base` specifically for compact source files.** In Java 25, every compact compilation unit is treated as having the declaration:

```java
import module java.base;
```

That declaration is a **module import declaration** under **JEP 511**, also official in Java 25. It enables using the simple names of **public top-level classes/interfaces** in **every package exported by the `java.base` module** (subject to language access rules), *on demand*. In a compact source file, you do not have to write this line yourself. This rule was standardized alongside **JEP 512 — Compact Source Files and Instance Main Methods**.

| Rule | Java 25 compact source file | Source with explicit `class` |
| --- | --- | --- |
| Implicit `java.lang` import | Yes | Yes |
| Implicit `java.base` module import | **Yes** | **No** |
| `List` (`java.util.List`) without manual import | Yes | Normally no |
| `Path` (`java.nio.file.Path`) without manual import | Yes | Normally no |
| `IO` (`java.lang.IO`) without manual import | Yes | Yes |
| `HttpClient` (`java.net.http.HttpClient`) without manual import | Not automatic | Not automatic |
| Auto-import of `IO` static methods | **No** | **No** |
| Supports explicitly writing `import module java.base;` | Yes, though redundant unless needed for clarity | Yes, when wanting module import |

**Only when a file is a compact source file** does the automatic `java.base` module import apply by default. Being in the *unnamed package* or having an instance `void main()` **does not automatically make a file a compact source file** if the file still declares an explicit class.

### 2.2. What do "import on demand", "public", "top-level", and "exported" mean?

- **Import on demand:** when the compiler needs to resolve a type name, it considers accessible types from packages exported by the module. Importing does not instantiate objects, load all classes into the JVM at startup, or add bytecode from every package into your program.
- **Public top-level type:** a `public` `class`/`interface`/`enum`/`record` declared at the top level of a package. Under Java's import rules, public enums/records are kinds of classes, and public annotation interfaces are kinds of interfaces.
- **Exported package:** a package exposed by a module to modules that have read access to it. Not every package in the JDK is exported. An unexported `internal` package does not become usable simply because it resides inside `java.base`.
- **Accessible:** even when a type name exists in an exported package, language access permissions and usage context must still be valid.
- **Simple name:** `List` is a simple name; `java.util.List` is a **fully qualified name**. Importing lets you use the simple name without changing where the type is defined.

What gets imported are **types**, not the entire contents of a module. For instance, `java.base` does not turn `List.of(...)` into `of(...)`: `of` is a static method on `List`, not an imported type.

### 2.3. Java 25 is finalized, no preview needed

Compact source files (JEP 512) and module import declarations (JEP 511) both became **permanent** features in **Java SE 25**. With a proper JDK 25, the examples in this lesson do not need `--enable-preview` just to use these two capabilities. If compiling with `--release 21` or an older Java toolchain, do not expect Java 25 language rules to apply retroactively.

Avoid using bare `println("...")` calls without imports or `java.io.IO` from older preview releases as current Java 25 examples. In Java 25, the console type is **`java.lang.IO`**, and static methods are not automatically imported.

## 3. Identifying types belonging to `java.base`

### 3.1. Common examples

| Simple name usable in compact files | Full type name | Package | Purpose |
| --- | --- | --- | --- |
| `List`, `Map`, `Set`, `Comparator` | `java.util.List`, `java.util.Map`, `java.util.Set`, `java.util.Comparator` | `java.util` | Collections and comparison |
| `Optional`, `UUID` | `java.util.Optional`, `java.util.UUID` | `java.util` | Optional values, identifiers |
| `Stream`, `Collectors` | `java.util.stream.Stream`, `java.util.stream.Collectors` | `java.util.stream` | Stream processing |
| `Function`, `Predicate` | `java.util.function.Function`, `java.util.function.Predicate` | `java.util.function` | Functional interfaces |
| `LocalDate`, `Instant`, `Duration` | `java.time.LocalDate`, `java.time.Instant`, `java.time.Duration` | `java.time` | Date and time |
| `Path`, `Files` | `java.nio.file.Path`, `java.nio.file.Files` | `java.nio.file` | Paths and files |
| `StandardCharsets` | `java.nio.charset.StandardCharsets` | `java.nio.charset` | Standard charsets |
| `BigDecimal`, `BigInteger` | `java.math.BigDecimal`, `java.math.BigInteger` | `java.math` | High-precision / large numbers |
| `Pattern`, `Matcher` | `java.util.regex.Pattern`, `java.util.regex.Matcher` | `java.util.regex` | Regular expressions |
| `AtomicInteger` | `java.util.concurrent.atomic.AtomicInteger` | `java.util.concurrent.atomic` | Atomic variables |
| `URI`, `URL` | `java.net.URI`, `java.net.URL` | `java.net` | Resource identifiers |
| `String`, `Math`, `System`, `IO` | `java.lang.String`, `java.lang.Math`, `java.lang.System`, `java.lang.IO` | `java.lang` | Core types and console |

This table is a **sample set**, not a complete catalog of the `java.base` module. Always check **the module containing the package** and **export status**, rather than guessing from a `java.***` prefix. For example, `java.net.http` belongs to a separate module `java.net.http`, not `java.base`, even though its package name starts with `java.net`.

### 3.2. Example using multiple packages without imports

```java
// CollectionReport.java
void main() {
    List<String> raw = List.of("lan", "an", "minh", "lan");

    Map<String, Long> counts = raw.stream()
            .collect(Collectors.groupingBy(
                    Function.identity(),
                    Collectors.counting()));

    var ordered = counts.entrySet().stream()
            .sorted(Map.Entry.comparingByKey())
            .toList();

    IO.println("Timestamp: " + Instant.now());
    IO.println("Distinct names: " + counts.size());
    for (var entry : ordered) {
        IO.println(entry.getKey() + ": " + entry.getValue());
    }
}
```

The types `List`, `Map`, `Collectors`, `Function`, and `Instant` come from different packages, all exported by `java.base`. `Map.Entry` is a **member type**, accessed via its enclosing type `Map`; it **does not** mean `Entry` is automatically imported as a top-level type.

Run with JDK 25:

```bash
java CollectionReport.java
```

The program still uses statically type-checked Java syntax; no separate JVM "script engine" is involved.

### 3.3. `Path` and `Files` are also available

```java
// CheckFile.java
void main(String[] args) {
    if (args.length != 1) {
        IO.println("Usage: java CheckFile.java <path>");
        return;
    }

    Path path = Path.of(args[0]);
    IO.println("Path: " + path.toAbsolutePath());
    IO.println("Exists: " + Files.exists(path));
    IO.println("Is regular file: " + Files.isRegularFile(path));
}
```

Here we write neither `import java.nio.file.Path;` nor `import java.nio.file.Files;`, yet the code is valid in Java 25. The example only queries file metadata and does not assume `Files.exists` guarantees the file continues to exist afterwards; for real read/write tasks, I/O errors and permissions still must be handled.

### 3.4. "Types are available" does not mean "every name is available"

Distinguish:

- `int`, `boolean`, and `void` are **language primitive types/keywords**; they need no import because they are not defined as classes in packages.
- `var` is a contextual keyword for **local variable type inference**, not the name of a `java.base` class.
- `record`, `sealed`, or `switch` are Java syntax constructs; their availability has nothing to do with imports.
- `List` is the **name of an interface** in `java.util`, which may need an import depending on the kind of compilation unit.
- `of` is not a type. To call `List.of`, you must reference `List`; importing a type alone does not bring its static methods into direct scope.
- `Map.Entry` does not automatically become the bare name `Entry`; nested types follow separate referencing/import rules.

This is the distinction between the **Java language**, the **Java API**, and the **name resolution mechanism**. Knowing these three concepts helps diagnose accurately when a name "seems available" yet the compiler reports an error.

## 4. Why `IO.println` is valid but `println` is not

### 4.1. Importing a type is not importing static members

Java 25 includes the console class `java.lang.IO`. Because `java.lang` is within the implicitly imported type scope, you can write:

```java
// OutputDemo.java
void main() {
    IO.println("Java 25");
    IO.println(42);
}
```

However, you **cannot** write:

```java
// Invalid without an explicit static import
void main() {
    println("Java 25"); // Cannot find symbol: println
}
```

The difference is that `IO` is a **type** name, while `println` is a **static** method on that type. Module imports and type imports do not bring static methods into scope by simple name. The same applies to `Math.max`, `List.of`, and `Collectors.toList`.

### 4.2. Two valid approaches in Java 25

Approach 1 — explicit class name, well suited for introductory lessons:

```java
void main() {
    IO.println("Common and readable approach.");
}
```

Approach 2 — explicit static import:

```java
import static java.lang.IO.println;

void main() {
    println("Shorter form, but with an explicit static import.");
}
```

Even a compact file can place import declarations at the top of the file, before method and field declarations. JEP 512 **does not** forbid explicit imports; it simply allows omitting those already provided implicitly.

### 4.3. Equivalent experiment with `Math`

```java
void main() {
    int maximum = Math.max(3, 7); // Math is a type in java.lang
    IO.println(maximum);
}
```

To call `max(3, 7)` without a prefix, you must declare:

```java
import static java.lang.Math.max;

void main() {
    IO.println(max(3, 7));
}
```

**A rule of thumb:** whenever you see `TypeName.staticMethod(...)`, only the type name can be implicitly imported; to omit `TypeName.`, a mechanism must bring the **method** into scope (such as `import static`), not implicit `java.base`.

## 5. What if the same snippet is placed inside an ordinary class?

### 5.1. Do not confuse "unnamed package" with "compact source file"

Both files below lack a `package` declaration, yet **only one is compact**:

```java
// CompactList.java — compact source file
void main() {
    List<String> values = List.of("A", "B");
    IO.println(values);
}
```

```java
// ExplicitList.java — source with an explicit class
class ExplicitList {
    void main() {
        List<String> values = List.of("A", "B"); // Error: missing import for List
        IO.println(values);
    }
}
```

In Java 25, an instance `main` on an explicit class can be an entry point; **that does not cause `java.base` to be implicitly imported under compact source file rules**. `IO` remains usable because it belongs to `java.lang`, which is available to every source file.

### 5.2. Fixing with a single-type import

```java
// ExplicitList.java
import java.util.List;

class ExplicitList {
    void main() {
        List<String> values = List.of("A", "B");
        IO.println(values);
    }
}
```

The `import java.util.List;` declaration sits before the class declaration. You can run the source above with:

```bash
java ExplicitList.java
```

This is common and clear when only a few specific types are needed.

### 5.3. Or explicitly importing an entire module in Java 25

```java
// ExplicitReport.java
import module java.base;

class ExplicitReport {
    void main() {
        List<String> names = List.of("An", "Binh");
        LocalDate today = LocalDate.now();
        IO.println(today + ": " + names);
    }
}
```

The `import module java.base;` declaration has a **real effect** here because the file contains an explicit class and lacks the compact source file's implicit module import. Module import is an **official feature of Java 25** (JEP 511), not a preview.

It is also valid in a compact source file, though repeating `java.base` is usually unnecessary. In codebases with many identically named types across different packages, explicitly importing individual types often aids code review and prevents ambiguity.

### 5.4. Comparing what does not change

Whether writing a compact file or an explicit class, the following remain true:

- External libraries outside the JDK must be present on the appropriate dependencies/classpath/module path.
- Non-`public` types in other packages do not become accessible just because of an import.
- Static methods and fields do not come into direct scope via type/module imports alone.
- `private`, generic types, overload resolution, and Java type checking still apply.
- Colliding names must still be resolved according to JLS rules.
- Importing is a **compile-time** rule, not a way to bypass module boundaries or security policies.

## 6. Types in other modules are not auto-imported

### 6.1. Do not use package prefixes to guess the module

The Java Platform Module System (JPMS) divides JDK APIs into multiple modules. A package with a `java.*` prefix may reside outside `java.base`.

| Type name | Fully qualified name | Owning module | Implicit in compact file? |
| --- | --- | --- | --- |
| `List` | `java.util.List` | `java.base` | Yes |
| `Path` | `java.nio.file.Path` | `java.base` | Yes |
| `LocalDate` | `java.time.LocalDate` | `java.base` | Yes |
| `HttpClient` | `java.net.http.HttpClient` | `java.net.http` | **No** |
| `Connection` | `java.sql.Connection` | `java.sql` | **No** |
| `Logger` (JUL) | `java.util.logging.Logger` | `java.logging` | **No** |
| `JFrame` | `javax.swing.JFrame` | `java.desktop` | **No** |
| `Document` (DOM) | `org.w3c.dom.Document` | `java.xml` | **No** |
| `ObjectMapper` (Jackson) | `com.fasterxml.jackson.databind.ObjectMapper` | External dependency | **No** |

This table illustrates the module split in **Java SE 25**; do not infer that every `java.*` package belongs to `java.base`. Some modules might not be **resolved/read** in a given module path configuration; an import does not automatically replace `requires` or build setup.

### 6.2. Proper way when `HttpClient` is needed

```java
// HttpClientInfo.java
import java.net.http.HttpClient;

void main() {
    HttpClient client = HttpClient.newHttpClient();
    IO.println("Default HTTP version: " + client.version());
}
```

The example only **creates an HTTP client object** and performs no HTTP requests. The line `import java.net.http.HttpClient;` is an explicit import because this type lies outside `java.base`. The Java file is still a **compact source file**: it has an import declaration at the top without an enclosing class.

With Java 25 and normal module resolution, the example runs via:

```bash
java HttpClientInfo.java
```

In a `module-info.java` application with named modules, the project must configure readability of `java.net.http` (e.g., `requires java.net.http;`), rather than assuming an import replaces JPMS rules. A compact source file itself belongs to the unnamed module; it does not become a named module just by writing an `import`.

### 6.3. What is another module import?

JEP 511 allows:

```java
import module java.net.http;
```

This declaration imports public top-level types from packages exported by the `java.net.http` module (and related exports under module import readability rules), rather than importing just one type. However:

- It differs from `import java.net.http.*;`, which targets only a single package.
- It does not bring static methods of `HttpClient` into simple-name scope.
- It does not replace `requires` or how the build resolves required modules.
- It does not turn an external library into an available dependency.
- It can cause name collisions if multiple imported modules contain types with identical simple names.

If you only use `HttpClient`, `import java.net.http.HttpClient;` is usually clearer. If you are writing a small program using many types from a module that is already readable, a module import reduces boilerplate.

### 6.4. Implicit imports do not pull external dependencies into the application

Example program using Jackson:

```java
// Illustrative snippet: requires adding the Jackson dependency separately
import com.fasterxml.jackson.databind.ObjectMapper;

void main() throws Exception {
    ObjectMapper mapper = new ObjectMapper();
    IO.println(mapper.writeValueAsString(Map.of("ready", true)));
}
```

`Map` belongs to `java.base` so its simple name works, but `ObjectMapper` comes from a library outside the JDK. To compile and run, the project must supply the proper dependency/classpath/module path. Writing `import` without declaring the library still causes `package ... does not exist` or `cannot find symbol`.

**Practical rule:** Implicit imports save typing for APIs **already accessible**; they do not download Maven artifacts, connect to the network, or provide missing APIs.

## 7. Name collisions and import precedence

### 7.1. When adding a module, a simple name can become ambiguous

In Java 25, `java.base` contains the interface `java.util.List`, while `java.desktop` contains the class `java.awt.List`. A compact file implicitly imports `java.base`; when you add `java.desktop`, both types can appear in the set of on-demand imported names.

Example **intentionally failing to compile**:

```java
// AmbiguousList.java — demonstrates an ambiguous error
import module java.desktop;

void main() {
    List<String> names = List.of("A", "B");
    IO.println(names);
}
```

`List<String>` becomes **ambiguous** between `java.util.List` and `java.awt.List`. The error is in name resolution, not because `java.util.List` was removed from Java 25.

### 7.2. Fixing with an explicit single-type import

```java
// ResolvedList.java
import module java.desktop;
import java.util.List;

void main() {
    List<String> names = List.of("An", "Binh");
    IO.println(names);
}
```

A `single-type-import declaration` like `import java.util.List;` takes precedence under shadowing rules over names imported *on demand* by a module import. This is a direct and readable fix for colliding names.

### 7.3. Or using a fully qualified name

```java
// QualifiedList.java
import module java.desktop;

void main() {
    java.util.List<String> names =
            java.util.List.of("An", "Binh");
    IO.println(names);
}
```

Writing `java.util.List` resolves ambiguity right at the call site, fitting cases with only one or two references. This distinguishes the type name without extra imports, though repeating many long names makes code more verbose.

### 7.4. Not all import forms have the same precedence

| Declaration/situation | Meaning for name resolution |
| --- | --- |
| `import java.util.List;` | Single-type import identifying `List` unambiguously |
| `import java.util.*;` | Type-import-on-demand for accessible types in **one package** |
| `import module java.base;` | Single-module import importing on demand public top-level types from exported packages |
| `import module java.desktop;` alongside implicit `java.base` | Can cause ambiguity if the same type name exists in multiple modules |
| `java.util.List` | Uses fully qualified name, avoiding reliance on simple name |
| `import static java.lang.Math.max;` | Imports a **static member**, not a module/type |
| Type declared in the current scope with the same name | Can shadow imported names per scope/shadowing rules; check JLS |

Oracle Java SE 25 documents both `single-type import` and `type-import-on-demand` for resolving ambiguities with module imports. Still, for learning materials and clear code reviews, **prefer an explicit single-type import or fully qualified name** when encountering colliding names.

### 7.5. Nested types are not public top-level types

`java.util.Map.Entry` is a member interface of `java.util.Map`, not a **top-level interface** automatically imported by module import under the simple name `Entry`. So the clear syntax is:

```java
void main() {
    Map.Entry<String, Integer> one = Map.entry("A", 1);
    IO.println(one.getKey() + " = " + one.getValue());
}
```

If you want to use the simple name `Entry`, explicitly import the member type:

```java
import java.util.Map.Entry;

void main() {
    Entry<String, Integer> one = Map.entry("A", 1);
    IO.println(one);
}
```

These examples show that "type belongs to `java.base`" is not enough to conclude that **all of its nested classes/interfaces** also appear as simple names in a compact file.

## 8. Process to determine whether a name is auto-imported

There is no need to guess dozens of imports. Follow this sequence using the **exact Java SE 25 documentation and JDK in use**.

### Step 1 — Identify what you are naming

Is this a **type name** (`List`), **static method** (`of`), **nested type** (`Map.Entry`), or **keyword** (`var`)? Module imports target **public top-level types**; answering this wrongly leads to searching endlessly for an import that does not exist.

For example, `Math.max(3, 5)` needs `Math`, whereas `max` is not automatically static-imported.

### Step 2 — Look up the full name in the Java SE 25 API documentation

Open the **Java SE 25 API** reference and search for the type. The API page clearly states the **Module** and **Package**. For example:

| Search term | Package in Javadoc | Module |
| --- | --- | --- |
| `List` | `java.util` | `java.base` |
| `Files` | `java.nio.file` | `java.base` |
| `LocalDate` | `java.time` | `java.base` |
| `IO` | `java.lang` | `java.base` |
| `HttpClient` | `java.net.http` | `java.net.http` |
| `Connection` | `java.sql` | `java.sql` |

If the result is a **third-party** type, the Java SE 25 API will not list it; check the dependency's API docs and verify that the dependency is resolved by your build.

### Step 3 — Check whether the module exports the package

In a terminal using JDK 25:

```bash
java --version
java --describe-module java.base
java --describe-module java.net.http
```

The `--describe-module` output lists the packages that the module `exports`, along with related module info. **It does not list every public top-level type** in each package; you still need Javadoc for exact type names, access modifiers, and declaration forms.

The command:

```bash
java --list-modules
```

lists the JDK modules available at runtime. However, "module exists" **does not** mean "all types of that module are imported into compact files."

### Step 4 — Ask: is this truly a compact compilation unit?

If the file has `void main()` at file level and no enclosing class declaration, the implicit `java.base` rule applies. If you wrapped the code in `class App { ... }`, that rule **no longer applies automatically**, even if the class remains in the unnamed package.

Note: the implicit class name of a compact source file is determined by the compiler, not a class referenceable by name in source code. For introductory work, it is enough to know it holds the file-level methods and fields.

### Step 5 — Test with a minimal example on JDK 25

```java
// Probe.java
void main() {
    List<Integer> values = List.of(1, 2, 3);
    IO.println(values);
}
```

```bash
java Probe.java
```

If it runs, `List` and `IO` were recognized by the compiler in this context. If it errors, check `java --version`, source syntax, package/module, and other import declarations in the file, rather than immediately assuming Java 25 removed `List`.

### Step 6 — On failure, try the fully qualified name and explicit imports

For instance, replace `List` with `java.util.List`. If the fully qualified name compiles while the simple name is ambiguous, you have a **name-resolution collision**. If even the fully qualified name fails, check the API version, dependencies, module visibility, and spelling.

For types that exist in multiple packages, keeping imports explicit is better for maintenance than relying on a reader's assumptions.

## 9. Diagnostic table for import errors in Java 25

| Symptom | Possible cause | Check and resolution |
| --- | --- | --- |
| `List` not recognized in an ordinary `class` | `java.base` is not implicitly module-imported in files with explicit classes | `import java.util.List;` or `import module java.base;` |
| `List` not recognized in a compact file | Compiler is not JDK 25, `--release` too low, file is no longer compact | `java --version`, `javac --version`, check class declarations |
| `HttpClient` not recognized in a compact file | Type is in module `java.net.http`, not `java.base` | `import java.net.http.HttpClient;`, check module config if applicable |
| `JFrame` unavailable | Type belongs to module `java.desktop` | Explicit import and ensure module is resolved/read |
| `ObjectMapper` missing despite import | Jackson is not on classpath/module path | Configure build dependency before changing Java source |
| `IO.println` reports `IO` not found | Running/compiling with older JDK or source target lacking `java.lang.IO` | Select proper JDK and Java 25 target |
| `println("...")` fails while `IO.println` works | Static methods are not implicitly static-imported in Java 25 | Use `IO.println` or `import static java.lang.IO.println;` |
| `List` is ambiguous after adding `import module java.desktop;` | Name collision between `java.util.List` and `java.awt.List` | `import java.util.List;` or `java.util.List` |
| `Entry` unavailable while `Map.Entry` works | `Entry` is a nested type, not a top-level type | Use `Map.Entry` or `import java.util.Map.Entry;` |
| `max(2,3)` not found while `Math.max(2,3)` works | Module/type imports do not bring static members into simple-name scope | Use `Math.max` or `import static` |
| `package ... does not exist` | Module/package unavailable or dependency/visibility mismatch | Check Javadoc, module path, `requires`, and dependencies |
| `import module java.base;` fails on older toolchain | JEP 511 only became permanent in Java 25 | Upgrade compiler/language level/`--release` accordingly |
| Online example uses `java.io.IO` | Example from an old preview, incompatible with Java 25 | Use `java.lang.IO` and finalized syntax |
| IDE shows errors while `java File.java` runs | IDE Project SDK, language level, or toolchain out of sync | Synchronize IDE settings, Gradle/Maven, and terminal JDK |
| Java 25 code fails to compile with `--release 17` | Target source level does not support Java 25 syntax | Verify JVM baseline and stick to the actual target syntax |

**One error can have multiple causes.** A `cannot find symbol` message can stem from a typo, missing import, missing dependency, scope collision, or wrong JDK. Use the *fully qualified name*, *owning module*, *compilation unit kind*, and *toolchain* to classify before fixing.

### 9.1. Note that `java.lang` is still present in ordinary code

```java
// WorksInBoth.java — explicit class
class WorksInBoth {
    void main() {
        String message = "Java 25";
        IO.println(message.toUpperCase());
        IO.println(Math.max(4, 9));
    }
}
```

In this example, `import java.lang.String;`, `import java.lang.IO;`, and `import java.lang.Math;` are not needed. However, if you add `LocalDate.now()` without an import, an **explicit class** must import `java.time.LocalDate` (or `import module java.base;`).

### 9.2. Name collisions caused by your own declarations

Not only module imports cause confusion; a program can declare a member type with the same name as an API type. When local scope shadows an imported name, using the JDK's fully qualified name clarifies intent:

```java
// LocalName.java
record List(int size) { }

void main() {
    List local = new List(2); // Member List declared by the file
    java.util.List<String> actual =
            java.util.List.of("A", "B"); // JDK List

    IO.println(local.size());
    IO.println(actual.size());
}
```

`record List` is declared as a **member type of the implicit class**; it does not modify or delete `java.util.List`. Using `java.util.List` where collections are needed avoids confusion.

In large projects, naming custom types the same as common APIs often harms readability; consider domain-specific names rather than relying heavily on FQNs.

## 10. Comprehensive practice: reading and classifying data without redundant imports

### 10.1. Problem

Write a tool named `TagReport.java` that takes a list of strings, normalizes whitespace, drops blank strings, deduplicates, and prints results alphabetically. Use a Java 25 compact source file; the goal is to leverage available types **knowledgeably**, not to delete every import at all costs.

```java
// TagReport.java — compact source file
void main(String[] args) {
    List<String> tags = args.length == 0
            ? List.of("java", "  jdk 25 ", "java", "", "modules")
            : List.of(args);

    var normalized = tags.stream()
            .map(String::trim)
            .filter(Predicate.not(String::isBlank))
            .distinct()
            .sorted()
            .toList();

    IO.println("Java runtime: " + Runtime.version());
    IO.println("Report date: " + LocalDate.now());
    IO.println("Valid tag count: " + normalized.size());

    for (String tag : normalized) {
        IO.println("- " + tag);
    }
}
```

To run:

```bash
java TagReport.java
java TagReport.java java modulith java observability
```

The program uses `List`, `Predicate`, and `LocalDate`, which belong to packages exported by `java.base`; no explicit imports are required in a compact source file. `String`, `Runtime`, and `IO` belong to `java.lang`. `Stream` is produced via `tags.stream()`, without needing to mention that type name directly.

**Why `Predicate.not(String::isBlank)`?** `Predicate` is the functional interface `java.util.function.Predicate` (in `java.base`). `not` is a static method invoked through the type name, not a `not(...)` auto-static-imported.

### 10.2. Reading a UTF-8 file by path

Extend with a standalone exercise `LineReport.java`. Required APIs include `Path`, `Files`, `StandardCharsets`, and `Stream`, all in `java.base`.

```java
// LineReport.java
void main(String[] args) {
    if (args.length != 1) {
        IO.println("Usage: java LineReport.java <file.txt>");
        return;
    }

    Path file = Path.of(args[0]);

    if (!Files.isRegularFile(file)) {
        IO.println("Not a regular file: " + file);
        return;
    }

    try (Stream<String> lines =
                 Files.lines(file, StandardCharsets.UTF_8)) {

        long nonBlankLines = lines
                .filter(Predicate.not(String::isBlank))
                .count();

        IO.println("Non-blank lines: " + nonBlankLines);

    } catch (IOException e) {
        IO.println("Cannot read file: " + e.getClass().getSimpleName());
    }
}
```

`IOException` belongs to `java.io` (module `java.base`), so its name is also implicitly module-imported. Checking `Files.isRegularFile` before `Files.lines` only improves the message; the file can still change or deny access after the check, so catching `IOException` is necessary.

**Do not feed untrusted paths/file data into production programs** without designing path validation, read permissions, and resource limits. This lesson focuses on JDK API name resolution.

### 10.3. Comparing with non-compact source

Wrap the body of `LineReport` into an explicit `class LineReport`. Notice the unimported types will trigger compiler errors. There are two clean fixes:

**Option A — import the specific types used:**

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Predicate;
import java.util.stream.Stream;

class LineReport {
    void main(String[] args) {
        Path file = Path.of(args[0]);
        try (Stream<String> lines =
                    Files.lines(file, StandardCharsets.UTF_8)) {
            IO.println(lines.filter(
                    Predicate.not(String::isBlank)).count());
        } catch (IOException e) {
            IO.println("Cannot read file.");
        }
    }
}
```

This is a shortened version for comparing imports, **without the full args validation** from the earlier `LineReport.java` example. `IO` needs no import because it is in `java.lang`.

**Option B — a single module import:**

```java
import module java.base;

class LineReportWithModuleImport {
    void main(String[] args) {
        Path path = Path.of(args[0]);
        IO.println(Files.exists(path));
    }
}
```

This explicit-class source uses JEP 511 finalized in Java 25. When APIs are varied and module names are clear, `import module java.base;` can be helpful; however, in code importing multiple modules where ambiguous names can arise, review which single-type imports are needed.

### 10.4. An experiment with a module outside `java.base`

Create `HttpClientInfo.java` from section 6, then delete `import java.net.http.HttpClient;`. The compiler will not find `HttpClient` in the compact source file through implicit `java.base` alone. Restore the import or use the full `java.net.http.HttpClient` to fix it.

**Expected takeaway:** understand that a compact source file does not "know the whole JDK," only types from **exported packages of `java.base`** under a clearly scoped rule.

## 11. Rules for code reviews and JDK upgrades

Even though this is a useful Java 25 capability, apply it in the right context:

1. **Lock down the toolchain.** Verify `java --version`, `javac --version`, IDE Java language level, and `--release` in the build. Do not put Java 25 source into a module committed to compiling for Java 17.
2. **Rely on implicit imports only when source is genuinely compact.** In source with explicit classes, declare imports clearly or use explicit module imports intentionally.
3. **Keep explicit imports to resolve ambiguity.** Single-type imports and fully qualified names make intent clear in multi-module projects.
4. **Do not equate compile-time imports with dependencies.** External library APIs still require dependency declarations; JPMS code must still satisfy readability/exports.
5. **Do not guess from package prefixes.** `java.util` is in `java.base`, but `java.net.http` is in its own module; consult Java SE API docs.
6. **Do not assume static imports.** `IO.println` is the clear idiom in Java 25; bare `println` works only after `import static`.
7. **Do not assume nested type imports.** `Map.Entry` is usable via `Map`; bare `Entry` needs an appropriate import/declaration.
8. **Do not treat old preview examples as standard.** Java 25 finalized JEP 511 and JEP 512; `java.lang.IO` replaced earlier preview locations and does not auto-static-import console methods.
9. **Do not convert large codebases to compact files just for fewer imports.** The main target is small programs, exercises, and standalone tools. Ordinary classes/packages/modules remain the foundation for long-term maintainable Java APIs.

### 11.1. Self-assessment questions

1. Why does `List` work without an import in a Java 25 compact file, yet typically fail without one in `class App`?
2. How does "public top-level types of packages exported by `java.base`" differ from "every class in the JDK"?
3. How do `List` and `List.of` differ in terms of type import vs. static method lookup?
4. Why does `IO.println` work while `println` does not work automatically?
5. What do `String` and `IO` have in common inside an explicit Java 25 class?
6. Can the simple name `HttpClient` be used in a compact file without an import merely because its package starts with `java.net`?
7. Is `java.util.Map.Entry` automatically imported as the simple name `Entry` by the implicit module import?
8. When importing `java.desktop` and encountering ambiguity on `List`, what are two simple fixes?
9. What is the difference between `import module java.base;` and `import java.util.*;`?
10. What does `java --describe-module java.base` prove, and what does it **not** prove?
11. If the IDE fails to recognize `void main()` in a compact file while the terminal JDK runs it, which settings need synchronization?
12. Why does adding an `import` line not replace declaring a Maven/Gradle dependency or a `requires` clause in a named module?

### 11.2. Self-verification checklist before submitting

- [ ] File uses official Java 25 syntax, without `--enable-preview` for JEP 511/512.
- [ ] Has a valid `main`, all executable statements sit inside methods, not scattered at file level.
- [ ] If compact, omits imports only for eligible types from `java.base`; does not assume every type is available.
- [ ] `IO.println` is called via the type name, or `println` has an explicit static import.
- [ ] Types outside `java.base` are properly imported and modules/dependencies are available.
- [ ] Any ambiguous names are resolved with single-type imports or fully qualified names.
- [ ] Code has been tested with the right JDK 25 and language level; for libraries/large projects, proper package/class organization is used.
- [ ] Old preview examples or relocated APIs are not included as current syntax.

## 12. Standard references

The following official sources help verify the statements in this lesson and avoid relying on outdated guides:

- [OpenJDK JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512): permanent status in Java 25, implicit `java.base` module import, and `java.lang.IO`.
- [OpenJDK JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511): semantics of `import module M;`, type names across exported packages, and name collisions.
- [Oracle Java SE 25 — Compact Source Files and Instance main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): compact source examples, implicit imports, and running them.
- [Oracle Java SE 25 — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): illustrates `java.base`, `java.desktop`, ambiguous `List`, and resolutions.
- [Java SE 25 API — java.base module](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/module-summary.html): exported packages and API types in each package.
- [Java SE 25 API — java.net.http module](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/module-summary.html): distinguishes `HttpClient` outside `java.base`.
- [Java Language Specification SE 25, `7.3 Compilation Units and `7.5 Import Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-7.html): defines compact compilation units and imports.
- [Java Language Specification SE 25, `6.4.1 Shadowing](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.4.1): shadowing rules.
- [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms transition from preview to permanent.

**Conclusion:** In a Java 25 compact source file, you can use the simple names of many JDK types thanks to the **implicit on-demand module import from `java.base`**, yet you must still distinguish owning modules, top-level vs. nested names, static members, access scope, name collisions, and real dependencies. Applying these rules deliberately helps keep small Java programs clear and concise without sacrificing accuracy when upgrading JDKs or moving to larger structured applications.
