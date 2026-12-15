# Automatic Import of Public Types Exported by `java.base`

In ordinary Java, the compiler automatically imports public types in `java.lang`, while programmers must declare `import` statements for other packages. Small programs therefore still require several lines of declarations before expressing the main logic.

Compact source files eliminate this repetitive work. A compact source file can declare fields and methods directly at the top level, without writing an enclosing class. The compiler creates an implicitly declared top-level class for those members. This implicit class automatically imports on demand all `public` top-level classes and interfaces in every package exported by the `java.base` module.

This rule is especially useful for single-file programs, API examples, exercises, and small command-line utilities. Writers can focus on data processing without listing a long list of foundational packages.

## 1. Scope of the Automatic Import Mechanism

`java.base` is the foundational module that every Java module depends on directly or implicitly. This module exports core packages such as `java.lang`, `java.io`, `java.math`, `java.net`, `java.nio.file`, `java.time`, `java.util`, `java.util.function`, and `java.util.stream`.

In a compact source file, top-level public types belonging to those exported packages can be referenced by simple name. For example:

| Package Exported by `java.base` | Examples of Directly Usable Types |
| --- | --- |
| `java.lang` | `String`, `System`, `Math`, `Integer` |
| `java.util` | `List`, `Map`, `Set`, `Optional` |
| `java.util.stream` | `Stream`, `Collectors` |
| `java.time` | `LocalDate`, `Instant`, `Duration` |
| `java.nio.file` | `Path`, `Files` |
| `java.math` | `BigDecimal`, `BigInteger` |
| `java.io` | `File`, `IOException`, `BufferedReader` |

In language terms, this is a form of *on-demand import*. You can think of the compiler processing a compact source file as if the following declaration appeared at the top of the file:

```java
import module java.base;
```

This equivalent declaration helps explain the feature's scope; authors of compact source files do not need to add it because the import is performed implicitly.

## 2. Example Usage Without Declaring `import`

The following code uses types from several different packages within `java.base`:

```java
void main() {
    List<String> products = List.of("keyboard", "mouse", "monitor");

    Map<Integer, List<String>> grouped = products.stream()
            .collect(Collectors.groupingBy(String::length));

    Path report = Path.of("products.txt");
    LocalDate generatedOn = LocalDate.now();
    BigDecimal unitPrice = new BigDecimal("125.50");

    System.out.println("Ngày tạo: " + generatedOn);
    System.out.println("Tệp báo cáo: " + report);
    System.out.println("Đơn giá: " + unitPrice);

    grouped.forEach((length, items) ->
            System.out.println(length + " ký tự: " + items));
}
```

The file declares no `import`, yet still uses:

- `List` and `Map` from `java.util`;
- `Collectors` from `java.util.stream`;
- `Path` from `java.nio.file`;
- `LocalDate` from `java.time`;
- `BigDecimal` from `java.math`;
- `String` and `System` from `java.lang`.

These types are all top-level public types in packages exported by `java.base`. Automatic import only shortens type names in source code; method invocations, type checking, exception handling, and all other Java rules remain unchanged.

## 3. Limitations to Understand Correctly

This feature does not mean every API in the JDK is automatically imported. Scope depends on which packages `java.base` exports.

- **Applies only to compact source files.** A class declared in the ordinary way does not automatically receive types from `java.util`, `java.time`, or other packages outside `java.lang`.
- **Imports only top-level public types.** Non-public types and unexported packages do not become accessible through this mechanism.
- **Does not include other modules.** APIs such as `java.sql` or `java.awt` belong to other modules, so appropriate import declarations are still required. Third-party libraries also need normal imports and dependency configuration.
- **Not a static import.** Type importing does not bring static methods or static fields into simple-name scope. To call static members without writing the class name, an appropriate `import static` declaration is needed.
- **Colliding type names still require disambiguation.** If multiple types sharing the same simple name appear in import scope, use a fully qualified name or explicit import declaration to clarify which type is referenced.

The key criterion is which packages `java.base` exports, not whether a package name starts with `java.`. Do not view this feature as a recursive wildcard for the entire standard library.

## 4. Distinguishing Compact Source Files, Ordinary Classes, and Module Imports

There are two related mechanisms with different usage scopes:

| Style | Automatically Imported Types | How to Use Additional `java.base` APIs |
| --- | --- | --- |
| Compact source file | Top-level public types in all packages exported by `java.base`, beyond the general `java.lang` import rule | No extra declaration needed |
| Ordinary class | Public types in `java.lang` | Declare per-package `import` or use `import module java.base;` on JDKs with official support |

Starting in Java 25, `import module java.base;` is official syntax under JEP 511. This syntax can be used in an ordinary compilation unit to import on demand top-level public types from packages exported by the specified module:

```java
import module java.base;

class ProductReport {
    public static void main(String[] args) {
        List<String> products = List.of("keyboard", "mouse");
        Path output = Path.of("products.txt");

        System.out.println(products);
        System.out.println(output);
    }
}
```

In this example, the class is still declared explicitly. The `import module java.base;` line is a programmer-written declaration, differing from a compact source file automatically having the same import scope. Module imports also do not auto-import static members.

## 5. Version History and Current Status

The automatic import rule for `java.base` types was added during the evolution of implicitly declared classes and instance `main` methods:

| Version | JEP | Related Status |
| --- | --- | --- |
| Java 23 | JEP 477 | Third preview of implicitly declared classes and instance main methods; added automatic import of public types from packages exported by `java.base` |
| Java 24 | JEP 495 | Fourth preview of simple source files and instance main methods |
| Java 25 | JEP 512 | Compact source files and instance main methods became an official feature |

Thus, when using Java 23, this was still a preview feature. It could be compiled and tested on JDK 23 with the preview flag enabled:

```shell
javac --enable-preview --release 23 Main.java
java --enable-preview Main
```

Starting in Java 25, compact source files and the `java.base` automatic import rule are stable; no preview flag is needed:

```shell
javac Main.java
java Main
```

Module Import Declarations is a separate JEP. That feature appeared in preview in Java 23 under JEP 476, was re-previewed in Java 24, and became official in Java 25 under JEP 511. Do not confuse the stabilization milestone of module imports with that of compact source files: the two features are related yet have separate JEP lifecycles.

### Note on Console I/O API in Java 23 Preview

In the Java 23 preview, an implicitly declared class also automatically imported static methods of `java.io.IO`, allowing direct calls to `println(...)`, `print(...)`, or `readln(...)`. This detail changed before the feature was finalized in Java 25: the `IO` class moved to the `java.lang` package, and its static methods are no longer automatically imported. With current JDKs, call `IO.println(...)` or `System.out.println(...)`; if wanting to call methods without a class name, declare an explicit static import.

This note is important when reading older Java 23 examples: an unqualified `println(...)` call may depend on preview behavior that has changed. The rule automatically importing types from packages exported by `java.base` was retained in the official release.

## 6. When Should It Be Used?

Compact source files suit small programs, tutorial examples, API experiments, or single-file utilities. Automatic `java.base` import keeps examples using `List`, `Map`, `Path`, `LocalDate`, or `Stream` concise and cuts declarations unrelated to the lesson's objective.

As a program grows into multiple classes, packages, or modules, explicitly declared classes with explicit imports typically help readers recognize dependencies right at the top of the file. If wanting shorter imports in an ordinary class, `import module java.base;` can be considered on JDK 25 and later. For APIs in other modules, import the matching module or package and ensure that module is configured in the compile and run environment.

Before relying on automatic import, check three points: whether the file is truly a compact source file; whether the needed type belongs to a package exported by `java.base`; and whether the JDK in use supports the feature as official or still requires preview.

## References

- [JEP 477: Implicitly Declared Classes and Instance Main Methods (Third Preview)](https://openjdk.org/jeps/477) — describes preview status in Java 23.
- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) — specification of the feature finalized in Java 25.
- [JEP 476: Module Import Declarations (Preview)](https://openjdk.org/jeps/476) and [JEP 511: Module Import Declarations](https://openjdk.org/jeps/511) — separate lifecycle of the `import module` syntax.
- [Java 23: Implicitly Declared Classes and Instance Main Methods](https://docs.oracle.com/en/java/javase/23/language/implicitly-declared-classes-and-instance-main-methods.html) — describes behavior in the Java 23 preview release.
- [Java 25: Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — describes `java.base` automatic import rules in the official release.
- [Java 26: Module Import Declarations](https://docs.oracle.com/en/java/javase/26/language/module-import-declarations.html) — describes module import syntax in the stable release.
