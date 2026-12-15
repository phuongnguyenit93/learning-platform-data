# Implicit Imports and Using the java.lang.IO Class on JDKs Supporting the Official Feature

## Feature Status on Current JDKs

In module `JAVA_VERSION_JAVA22`, this topic focuses on writing compact Java programs that remain appropriate for modern JDKs. Compact Source Files and Instance Main Methods were finalized under JEP 512 and became an official language feature starting in JDK 25. Currently, JDK 27 is the latest feature release and JDK 25 is the latest LTS; the syntax in this article uses the stable version from JDK 25 and later, without needing to enable `--enable-preview`.

JEP 512 does more than allow omitting the enclosing class declaration around the members of a small program. The feature also adds automatic importing of types in the `java.base` module for compact source files and introduces the `java.lang.IO` class for line-oriented console reading and writing.

## 1. What Is a Compact Source File?

A compact source file is a Java file that has member declarations such as fields, methods, classes, or interfaces at the top level of the file, not placed inside an explicit `class` declaration. The compiler implicitly declares a top-level class to contain those members.

Traditional Java program example:

```java
public class Hello {
    public static void main(String[] args) {
        System.out.println("Hello, Java!");
    }
}
```

With a compact source file, you can write:

```java
void main() {
    IO.println("Hello, Java!");
}
```

The implicitly declared class is a `final` class belonging to the unnamed package, extending `Object`, having a default no-argument constructor, and containing the fields and methods written directly in the file. This class must have a launchable `main` method. In the example, `main` is an instance method; the Java launcher creates an instance of the implicit class and then calls that method.

You can run the source file directly with JDK 25 or later:

```bash
java Hello.java
```

Compact source files are suitable for lessons, small scripts, illustrative examples, and simple utilities. When a program needs a public API, clear packages, multiple reusable classes, or modular architecture, transition to explicit class and package declarations.

## 2. Two Implicit Import Mechanisms to Distinguish

Java has two different mechanisms:

1. **Implicit import of the `java.lang` package:** ordinary source files have types in `java.lang` available by their simple names. Therefore, types such as `String`, `Math`, `System`, `Object`, and `IO` do not need explicit imports.
2. **Implicit import of the `java.base` module:** compact source files automatically import on demand all public top-level classes and interfaces in the packages exported by `java.base`, as if `import module java.base;` were present. This mechanism also makes the types in `java.lang` usable by simple name in compact source files.

For example, the following compact source file does not need imports for `List`, `Map`, `Stream`, `Collectors`, or `Function`:

```java
List<String> languages = List.of("Java", "Kotlin", "Scala");

void main() {
    Map<String, Integer> lengths = languages.stream()
        .collect(Collectors.toMap(
            Function.identity(),
            String::length
        ));

    IO.println(lengths);
}
```

The types `List`, `Map`, `Collectors`, and `Function` reside in packages exported by `java.base`. `String` and `IO` belong to `java.lang`. These are on-demand imports: the compiler allows using the simple names of matching types without inserting a separate import declaration for each class.

### Which Packages Are Automatically Imported?

`java.base` is the foundational module used by every Java program. It exports many common packages such as:

| Package | Some types usable directly in a compact source file |
| --- | --- |
| `java.lang` | `String`, `Math`, `System`, `IO`, `Object`, `RuntimeException` |
| `java.util` | `List`, `Map`, `Set`, `Optional`, `UUID`, `Scanner` |
| `java.util.function` | `Function`, `Predicate`, `Consumer`, `Supplier` |
| `java.util.stream` | `Stream`, `Collectors`, `IntStream`, `LongStream` |
| `java.nio.file` | `Path`, `Files`, `FileSystem`, `StandardWatchEventKinds` |
| `java.time` | `LocalDate`, `LocalDateTime`, `Instant`, `Duration` |
| `java.math` | `BigDecimal`, `BigInteger`, `RoundingMode` |

The list above is only illustrative, not all of `java.base`. The condition is that the type must be a public top-level class or interface located in a package exported by the module.

### Which Packages Are Not Automatically Imported?

A compact source file does not automatically import every module of the JDK. Packages belonging to other modules such as `java.sql`, `java.desktop`, or external library modules still require explicit imports and the corresponding module must be readable by the program.

For example, if you need `Connection` from JDBC, you can import the specific types:

```java
import java.sql.Connection;
import java.sql.DriverManager;

void main() throws Exception {
    try (Connection connection = DriverManager.getConnection(
            "jdbc:your-driver:your-database")) {
        IO.println(connection.getMetaData().getDatabaseProductName());
    }
}
```

Or on JDK 25 and later, you can use a module import declaration if you want to import the packages exported by a module:

```java
import module java.sql;

void main() {
    // Can use simple names of public types exported by module java.sql
    // and the modules it reads transitively.
}
```

Module import declarations are a separate feature under JEP 511, stable since JDK 25. In a compact source file, `java.base` is already imported automatically, so there is no need to write `import module java.base;`.

## 3. The `java.lang.IO` Class

`java.lang.IO` is a `public final` class providing simple static methods for line-oriented console reading and writing. This class was added in JDK 25 under JEP 512 and belongs to the `java.base` module.

Because `IO` belongs to the `java.lang` package, the class name `IO` is available by its simple name in every source file: ordinary source files have an implicit import of `java.lang`, while compact source files automatically import the `java.base` module. There is no need to write:

```java
import java.lang.IO; // Unnecessary
```

Point to remember: **the `IO` class is implicitly imported, but its static methods are not implicitly imported.** Therefore, the current syntax is `IO.println(...)`, `IO.print(...)`, or `IO.readln(...)`.

### Main Methods

| Method | Functionality |
| --- | --- |
| `IO.print(Object)` | Writes the string representation of the object to standard output without appending a newline character. |
| `IO.println(Object)` | Writes the string representation of the object and appends a line separator. |
| `IO.println()` | Writes only a line separator. |
| `IO.readln()` | Reads a line from standard input. |
| `IO.readln(String prompt)` | Writes a prompt, then reads a line from standard input. |

The read methods return `String`. If the end of the stream has been reached before any characters are read, `readln()` returns `null`. When an I/O error occurs, the methods may throw `IOError`.

### Example Reading the User's Name

File `Greeting.java`:

```java
void main() {
    String name = IO.readln("Your name: ");

    if (name == null) {
        IO.println("No input remaining.");
        return;
    }

    name = name.strip();
    if (name.isEmpty()) {
        IO.println("You did not enter a name.");
        return;
    }

    IO.println("Hello, " + name + "!");
}
```

Run:

```bash
java Greeting.java
```

`IO.readln("Your name: ")` displays the prompt and waits for a line. After reading, the program checks for EOF and an empty string before constructing the greeting.

### Example Reading Multiple Values

```java
void main() {
    String first = IO.readln("First number: ");
    String second = IO.readln("Second number: ");

    if (first == null || second == null) {
        IO.println("Missing input data.");
        return;
    }

    try {
        int a = Integer.parseInt(first.strip());
        int b = Integer.parseInt(second.strip());
        IO.println("Sum = " + (a + b));
    } catch (NumberFormatException e) {
        IO.println("Please enter valid integers.");
    }
}
```

`Integer` belongs to `java.lang`, so no import is needed. The example also uses `IO.println` to display both the result and the error message.

## 4. Using IO in Ordinary Source Files

`IO` is not a feature restricted to compact source files. Because `java.lang.*` is implicitly imported in every source file, an ordinary class can also call `IO.println` without importing `java.lang.IO`.

```java
import java.util.List;

public class Main {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh", "Chi");
        IO.println(names);
    }
}
```

In this example, `List` still needs an import because ordinary source files do not automatically import all of `java.base`. `IO` can be used directly because it belongs to `java.lang`.

If using JDK 25 or later, an ordinary source file can declare a module import explicitly:

```java
import module java.base;

public class Main {
    public static void main(String[] args) {
        IO.println(List.of("An", "Binh", "Chi"));
    }
}
```

This is an import written explicitly in an ordinary source file. Compact source files already have the equivalent effect for `java.base` without this declaration.

## 5. Can `IO` Methods Be Statically Imported?

Yes. Although static methods are not automatically imported, Java still allows explicit static imports:

```java
import static java.lang.IO.println;

void main() {
    println("Hello from static import");
}
```

Or import all static members:

```java
import static java.lang.IO.*;

void main() {
    println("Hello");
    print("Enter name: ");
    String name = readln();
    println("Hello " + name);
}
```

Static import is an explicit choice written by the programmer. In tutorials and programs with multiple APIs, calling `IO.println(...)` is often easier to read because the reader immediately recognizes the origin of the method.

## 6. Notes on Encoding and Reading `System.in`

The `IO.readln` methods read bytes from `System.in` and decode them into characters. The charset is selected according to the system property `stdin.encoding`; if the property does not exist or the specified charset cannot be loaded, UTF-8 is used as the default.

Setting up the decoder takes place on the first call to `readln`. Reading may buffer additional bytes beyond what was converted into the returned string. Therefore, after calling `IO.readln`, continuing to read `System.in` through another mechanism has unspecified behavior.

For example, avoid mixing the following two reading approaches on the same input stream:

```java
void main() {
    String name = IO.readln("Name: ");
    Scanner scanner = new Scanner(System.in); // Should not mix this way of reading
}
```

Choose a single reading mechanism for standard input. `IO.readln` is suitable for small programs that need line-by-line reading; for complex parsers, reading tokens, reading binary data, or fine-grained encoding management, use an appropriate I/O API such as `BufferedReader`, `Scanner`, or `InputStream` from the start of the program.

## 7. Important Changes Compared to Preview Releases

Compact Source Files and Instance Main Methods were previewed several times before being finalized. Some syntax seen in older preview examples is no longer the default way of writing code on current JDKs.

| Version | Status |
| --- | --- |
| JDK 21 | First preview: JEP 445. |
| JDK 22 | Next preview: JEP 463. |
| JDK 23 | Next preview: JEP 477. |
| JDK 24 | Next preview: JEP 495. |
| JDK 25 | Stable: JEP 512; `IO` moved to the `java.lang` package, static methods are no longer implicitly imported. |
| JDK 26 and 27 | Continue using the stable feature of JDK 25. |

In preview releases prior to JDK 25, the I/O class resided in the `java.io` package and its static methods were implicitly imported in compact source files. Starting in JDK 25, the official class is `java.lang.IO`, the implementation is based on `System.in` and `System.out`, and method calls must explicitly include the class name or have an explicit static import.

Old preview code of the form:

```java
void main() {
    println("Hello");
}
```

should be updated to the current form:

```java
void main() {
    IO.println("Hello");
}
```

Do not use `java.io.IO` or rely on the implicit static import of old previews in new code.

## 8. Handling Type Name Collisions When Importing Multiple Modules

Implicitly importing `java.base` reduces import lines, but if a compact source file also imports another module, the two modules may export types with the same simple name.

For example, `java.util.List` in `java.base` and `java.awt.List` in `java.desktop` share the simple name `List`. If you write:

```java
import module java.desktop;

void main() {
    List<String> names = List.of("Java"); // May be ambiguous with java.awt.List
}
```

the compiler may report that the name `List` is ambiguous. Explicitly import the required type to resolve this:

```java
import module java.desktop;
import java.util.List;

void main() {
    List<String> names = List.of("Java");
    IO.println(names);
}
```

A single-type import can shadow a type name brought in by a module import. When multiple modules are involved, avoid importing an entire module if only a few classes are needed; explicit imports keep code readable and prevent name conflicts.

## 9. When Should You Use `java.lang.IO`?

| Need | Choice |
| --- | --- |
| Print a single line of output or a simple message | `IO.println(...)` |
| Print a prompt without a newline | `IO.print(...)` or `IO.readln(prompt)` |
| Read a line from the keyboard in a small example | `IO.readln()` or `IO.readln(prompt)` |
| Read structured data, tokens, or customize encoding | `BufferedReader`, `Scanner`, or specialized I/O APIs |
| Use `List`, `Map`, `Stream` in a compact source file | No separate import needed because compact source files automatically import `java.base` |
| Use packages from another module | Explicit import or an appropriate module import declaration |

`java.lang.IO` is aimed at basic line-oriented console I/O. It keeps learning examples concise, but it does not replace full I/O APIs when a program needs control over buffering, encoding, tokenization, files, or binary streams.

## Conclusion

On JDK 25 and later, Compact Source Files and Instance Main Methods have been a stable feature under JEP 512. Compact source files automatically import public top-level types in packages exported by `java.base`; every source file has `java.lang.*` implicitly. Because `IO` resides in `java.lang`, you can call `IO.println`, `IO.print`, and `IO.readln` without importing the class. Static methods of `IO` are not implicitly imported, so you must write `IO.` or use an explicit static import. Distinguish this mechanism from the JDK 21–24 previews to avoid carrying outdated syntax into current applications.

## References

- [JEP 512: Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512)
- [Java SE 27 — Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/27/language/compact-source-files-instance-main-methods.html)
- [Java SE 27 — Module Import Declarations](https://docs.oracle.com/en/java/javase/27/language/module-import-declarations.html)
- [Java SE 27 — java.lang.IO API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/IO.html)
- [Java SE 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [JEP 511: Module Import Declarations](https://openjdk.org/jeps/511)
