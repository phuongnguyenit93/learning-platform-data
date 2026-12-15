# Declaring Resources in the `try` Header — Java 7 and Modern Java

## 1. Learning Objectives

`try-with-resources` is the resource lifecycle management syntax introduced in Java 7 and **remains the recommended approach** when working with files, I/O streams, JDBC connections, sockets, and closeable objects. Instead of remembering to call `close()` across multiple success and error branches, the program declares resources in the `try (...)` header; Java closes them when the `try-with-resources` statement finishes according to specified semantics.

This lesson focuses on **how to declare resources in the `try` header**. After studying it, you will be able to:

- Correctly write `try (ResourceType name = initializer) { ... }` and declare multiple resources separated by semicolons.
- Identify valid object types: they must implement `AutoCloseable`; distinguish them from variables, data, or paths that do not need closing.
- Explain **mandatory initializers**, implicitly `final` resource variables, variable scope, and why reassignment is disallowed.
- Distinguish **new declarations in the header** (Java 7+) from **referencing existing** `final`/effectively final variables (Java 9+), and using `var` (Java 10+).
- Predict **left → right initialization** and **right → left closing** order, even when an initializer fails; understand how exceptions arise during closing.
- Write and run standalone Java 17+ examples, distinguishing them from snippets that are **intentionally syntactically invalid / uncompilable**.

**Current scope:** Java 7 serves as the feature's introduction milestone. The actual contract is cross-referenced against [Java Language Specification (JLS) Java SE 26 §14.20.3](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20.3). Do not mechanically apply old syntax limitations to code running on Java 17/21/25/26.

## 2. Structure of the `try` Header

Single-resource pattern:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    // Use reader here.
}
~~~

This is an **illustrative snippet inside a method**, with `path` already declared and classes imported. The line inside the parentheses consists of:

1. **Resource type** `BufferedReader`: this class implements `Closeable`, and `Closeable` extends `AutoCloseable`.
2. **Variable name** `reader`: accessible in the remainder of the header and inside the `try` body.
3. The `=` sign and **initialization expression**: `Files.newBufferedReader(...)` creates/opens the resource before the `try` body runs.
4. **Parentheses** after `try`: denote the resource-management section; this differs from a regular `try { ... } catch (...)`.
5. **Body `{ ... }`**: where the resource is used. When exiting this body normally, via `return`, or via an exception, Java still runs the resource-closing step.

How to write multiple resources:

~~~java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target)) {
    in.transferTo(out);
}
~~~

This is code **inside a method** with `source`/`target` of type `Path`, `java.io.*` and `java.nio.file.*` imported, using Java 17+. The two resources are separated by a **`;`**, each having its own **type, name, and initializer**. A trailing `;` before `)` is optional:

~~~java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target);) {
    in.transferTo(out);
}
~~~

The two forms above are equivalent in resource declaration. Do not replace `;` with a comma between two declarators. `transferTo` is a method on `InputStream` available since Java 9, used here because the sample code targets Java 17+, **not Java 7 syntax**.

A `try-with-resources` statement requires **at least one resource** in the header. In its basic form, `catch` or `finally` may be omitted; any remaining checked exceptions that may still be thrown must be handled/declared according to standard Java rules.

## 3. Conditions for a Valid Resource Declaration

The current JLS §14.20.3 specifies the following key requirements for a resource declaration:

| Condition | Valid | Invalid and Reason |
| --- | --- | --- |
| Resource type is a subtype of `AutoCloseable` | `BufferedReader`, `InputStream`, `Connection`, custom class with `implements AutoCloseable` | `String`, `Path`, `List<String>`: these types themselves do not implement `AutoCloseable` |
| A resource declaration has an initializer | `BufferedReader r = Files.newBufferedReader(path)` | `BufferedReader r`: missing initializer in the header declaration |
| One resource per declarator | `Reader a = ...; Reader b = ...` | `Reader a = ..., b = ...`: violates the single-declarator-per-resource-declaration rule |
| Declared variable is implicitly `final` | `try (Reader r = ...) { r.read(); }` | `r = anotherReader;` in the `try` body: reassignment is disallowed |
| Names in declarations do not conflict | `Reader first = ...; Reader second = ...` | Declaring two resources with the same name in the same header |
| There is a resource whose lifecycle needs management | File stream/reader/connection needing closing | Using `try-with-resources` just to wrap strings or pure values that need no closing |

**Why is `AutoCloseable` required?** Because Java needs to invoke the `close()` method under a common contract. A class having a method named `close()` that **does not implement `AutoCloseable`** is still ineligible: the requirement is checked against the variable's static type. `Closeable` is a subinterface of `AutoCloseable`, commonly seen in I/O; it is not a separate requirement of the `try` statement itself.

If an initializer returns `null`, the resource can be assigned `null`, and Java **skips calling `close()`** on that value. That does not make `null` a useful resource; opening the resource successfully and checking values remain the responsibility of the API/application.

### 3.1. Resource Variables Are Implicitly `final`

The following declarations share the same no-reassignment rule:

~~~java
try (BufferedReader r = Files.newBufferedReader(path)) {
    System.out.println(r.readLine());
}
~~~

~~~java
try (final BufferedReader r = Files.newBufferedReader(path)) {
    System.out.println(r.readLine());
}
~~~

These are **two independent illustrative snippets** inside a method that can throw `IOException`, with `path` of type `Path`. Writing `final` explicitly is optional, because the compiler already treats a resource declared in the header as `final`.

Invalid pattern:

~~~java
try (BufferedReader r = Files.newBufferedReader(path)) {
    r = Files.newBufferedReader(otherPath); // COMPILE ERROR
}
~~~

The reassignment line is rejected. If you want to use two resources, **declare two variables** with different names, or open a new `try-with-resources` block for the new resource. Do not mistake `final` for “immutable object”: the reader itself still has mutable read state; `final` only prevents the variable from referencing a different object.

### 3.2. Variable Scope in the Header and `try` Body

A resource **declared** in the header is in scope from its declaration, through subsequent declarations in the header, to the end of the **`try` body**. It is not directly in scope inside the `catch`/`finally` blocks at the same level, nor is it accessible after the entire statement.

~~~java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    System.out.println(reader.readLine()); // Valid
} catch (IOException ex) {
    System.out.println(ex.getMessage());   // Valid
    // reader.readLine();                   // ERROR: reader out of scope
}
// reader.readLine();                       // ERROR: out of scope
~~~

This is an illustrative snippet with `path` and imports already in place. If you need error metadata in `catch`, pass the relevant data out or use the exception; **do not try to reuse an already-closed resource**.

A resource declared earlier in the header can be used when initializing a resource to its right, provided the API allows it. Conceptual example (this is a snippet inside a method):

~~~java
try (InputStream source = Files.newInputStream(path);
     BufferedInputStream buffer = new BufferedInputStream(source)) {
    System.out.println(buffer.read());
}
~~~

Here `source` can be referenced from `buffer`'s initializer. When closing, Java closes `buffer` first and then `source`; duplicate closing calls at the wrapper layer may occur, since `BufferedInputStream.close()` normally already closes the underlying stream. In practice, when **the wrapper owns the underlying stream**, it is usually sufficient to declare only the wrapper as the primary managed resource to avoid unnecessary redundant closes:

~~~java
try (BufferedInputStream buffer =
         new BufferedInputStream(Files.newInputStream(path))) {
    System.out.println(buffer.read());
}
~~~

Ownership and closing of the underlying stream still need to be confirmed according to the specific wrapper's contract. Do not assume every wrapper or custom library takes ownership of the passed-in resource.

## 4. Java 17+ Example: Initialization Order and Closing Multiple Resources

Create the file `ResourceHeaderDemo.java`:

~~~java
public class ResourceHeaderDemo {
    static final class Trace implements AutoCloseable {
        private final String name;

        Trace(String name) {
            this.name = name;
            System.out.println("open:" + name);
        }

        void use() {
            System.out.println("use:" + name);
        }

        @Override
        public void close() {
            System.out.println("close:" + name);
        }
    }

    public static void main(String[] args) {
        try (Trace left = new Trace("A");
             Trace right = new Trace("B");) {
            left.use();
            right.use();
        }
        System.out.println("after");
    }
}
~~~

Compile and run:

~~~bash
javac --release 17 ResourceHeaderDemo.java
java ResourceHeaderDemo
~~~

Stdout:

~~~text
open:A
open:B
use:A
use:B
close:B
close:A
after
~~~

Exact explanation:

- The two initializers are evaluated **from left to right**: `left` opens before `right`.
- The `try` body begins only after both have initialized successfully; it uses `left` then `right` in the order written in code.
- Java closes the managed resources **in reverse order**: `right.close()` first, `left.close()` second.
- The `after` line executes only **after the closing operations finish**. The trailing `;` at the end of the header does not affect the order.
- `Trace implements AutoCloseable` has a `close()` method that does not declare any checked exception, so the example does not need to catch or declare `Exception`.

The reverse-closing rule is very useful when the second resource **depends on** the first resource: the dependent object is closed before the underlying object is closed.

## 5. If a Mid-Header Initializer Fails

Initializing the second resource may throw an exception. In that case **the `try` body does not run**, yet Java still closes the resources that were successfully initialized earlier. A resource that failed to initialize is not closed via a reference it never received.

Create the file `InitFailureDemo.java`:

~~~java
import java.io.IOException;

public class InitFailureDemo {
    static final class Resource implements AutoCloseable {
        final String name;

        Resource(String name) {
            this.name = name;
        }

        @Override
        public void close() {
            System.out.println("close:" + name);
        }
    }

    static Resource open(String name, boolean fail) throws IOException {
        System.out.println("init:" + name);
        if (fail) {
            throw new IOException("init failed:" + name);
        }
        return new Resource(name);
    }

    public static void main(String[] args) {
        try (Resource first = open("one", false);
             Resource second = open("two", true)) {
            System.out.println("body");
        } catch (IOException ex) {
            System.out.println("caught:" + ex.getMessage());
        }
    }
}
~~~

~~~bash
javac --release 17 InitFailureDemo.java
java InitFailureDemo
~~~

Stdout:

~~~text
init:one
init:two
close:one
caught:init failed:two
~~~

- `first` was initialized first.
- `open("two", true)` throws `IOException`, so `System.out.println("body")` does not run.
- Before transferring to `catch`, Java automatically calls `first.close()`. There is no second resource to close because the second initializer never returned an object.
- `catch (IOException)` receives the error from the **initializer**, showing that exceptions in the `try` header are within the handling scope of the attached `catch` blocks.

If a resource-opening step can **open an internal resource and then throw before returning a reference**, the opening function itself must have a cleanup policy for the partial opening. `try-with-resources` only auto-closes resources that have successfully initialized and been registered under header semantics; it cannot fix resource-management bugs **inside a custom initializer**.

## 6. Resources Declared Before `try`: Java 9 Extension

The **original syntax in Java 7** required *declaring the resource variable directly inside the header*:

~~~java
try (BufferedReader reader = Files.newBufferedReader(path)) {
    System.out.println(reader.readLine());
}
~~~

Since **Java 9**, an already-existing outside variable can also appear directly in the header if it has already been assigned and is **`final` or effectively final**:

~~~java
BufferedReader reader = Files.newBufferedReader(path);
try (reader) {
    System.out.println(reader.readLine());
}
~~~

Both are **code snippets inside a method**, not standalone runnable classes. The second form remains valid in Java 17+; remember:

- `reader` in `try (reader)` must be a variable permitted to be referenced under current rules, with a subtype of `AutoCloseable`, and **definitely assigned** before entering `try`.
- *Effectively final* means the variable is never reassigned after initialization, even without writing the `final` keyword.
- The variable exists in the outer scope, so it still **has a name in scope** after the `try` statement, yet the object has been closed. **Do not reuse an already-closed reader/stream** just because the variable is still in scope.
- If the variable can be reassigned, the compiler rejects using it with the `try (reader)` syntax. If you want a fresh resource each time, declare it in the header or restructure the lifecycle.
- `try (reader)` does not re-invoke any initializer; it uses the **existing reference** to manage closing.

### Java 17+ Example with an Effectively Final Variable

Save the file `ExistingResourceDemo.java`:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;

public class ExistingResourceDemo {
    static String firstLine() throws IOException {
        BufferedReader reader =
                new BufferedReader(new StringReader("hello\nworld"));
        try (reader) {
            return reader.readLine();
        }
    }

    public static void main(String[] args) throws IOException {
        System.out.println(firstLine());
    }
}
~~~

~~~bash
javac --release 17 ExistingResourceDemo.java
java ExistingResourceDemo
~~~

Stdout:

~~~text
hello
~~~

The line `return reader.readLine()` does not skip the closing step: Java automatically closes the resource **before the method returns the result** to the caller. The `reader` variable is not reassigned, so it is valid to reference directly in the header.

### `var` in the Header Is Only Available Since Java 10

Since Java 10, the compiler can infer the type of a **newly declared resource variable** using `var`:

~~~java
try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    System.out.println(reader.readLine());
}
~~~

This is a **Java 10+** illustrative snippet inside a method that has `path`. It still creates a **new resource variable**, unlike `try (reader)` which references an existing variable. `var` only shortens type notation; it does not waive the `AutoCloseable`, initializer, and implicit `final` requirements.

When supporting source code at the Java 7/8 level, do not write `try (reader)` and do not use `var`. On Java 17+, all three forms—**typed declaration**, **referencing an effectively final variable**, and **declaring with `var`**—are valid; pick the form that communicates resource ownership most clearly to the reader.

## 7. Near-Real-World Example: Reading a File with a Header-Declared Resource

Create the file `FileReadDemo.java`:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileReadDemo {
    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("twr-demo-", ".txt");
        try {
            Files.writeString(file, "alpha\nbeta\n", StandardCharsets.UTF_8);
            try (BufferedReader reader = Files.newBufferedReader(
                    file, StandardCharsets.UTF_8)) {
                System.out.println("first:" + reader.readLine());
                System.out.println("second:" + reader.readLine());
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac --release 17 FileReadDemo.java
java FileReadDemo
~~~

Stdout in an environment with temporary directory access:

~~~text
first:alpha
second:beta
~~~

**Resource boundary explanation:**

- `Files.createTempFile` returns a **`Path`**, not an `AutoCloseable` object. Therefore `file` is stored in a regular variable and **not declared as a resource in the header**.
- `Files.writeString` opens, writes, and closes its internal resource per its API contract; this is an API available since Java 11, used in a Java 17+ example.
- `Files.newBufferedReader` returns a `BufferedReader` that must be closed; therefore declaring it in the `try (...)` header is appropriate.
- `reader` is only used inside the `try-with-resources` body; Java closes the reader automatically after the two reads. The outer `finally` block deletes the **temporary file**, which is a separate responsibility from closing the reader.
- Using `UTF_8` explicitly gives the code a concrete decoding contract; do not assume an environment-dependent default encoding.
- If opening or reading the file throws `IOException`, any successfully opened resource is still closed per the rules; `main` here declares `throws IOException` to keep the sample program concise.

For large files, a reader enables streaming reads without forcing the entire file into memory. You still need to design line-length limits, I/O error handling, and file permissions depending on the application.

## 8. Closing Errors and Suppressed Exceptions

`try-with-resources` guarantees an **attempt to call `close()`** according to the rules. It does not guarantee that `close()` itself will always succeed.

- If the `try` body runs normally but `close()` throws an exception, the close exception can propagate to `catch`/the caller.
- If the `try` body **already threw an exception** and `close()` also throws an exception, the exception from the `try` body typically remains **primary**, while the close error becomes a **suppressed exception** so no information is lost. It can be read via `getSuppressed()`.
- With multiple resources, an error closing a resource on the right **does not stop** Java from attempting to close the remaining resources to the left.
- Associated `catch` and `finally` blocks execute according to semantics that already include resource initialization and closing; upon entering `finally`, Java has completed its closing attempts as specified.

Program `SuppressionDemo.java`:

~~~java
public class SuppressionDemo {
    static final class Resource implements AutoCloseable {
        @Override
        public void close() {
            throw new IllegalStateException("close-failed");
        }
    }

    public static void main(String[] args) {
        try (Resource resource = new Resource()) {
            throw new IllegalArgumentException("body-failed");
        } catch (RuntimeException ex) {
            System.out.println("primary:" + ex.getMessage());
            System.out.println("suppressed:" + ex.getSuppressed()[0].getMessage());
        }
    }
}
~~~

~~~bash
javac --release 17 SuppressionDemo.java
java SuppressionDemo
~~~

Stdout:

~~~text
primary:body-failed
suppressed:close-failed
~~~

The `close()` method throws an error **intentionally for demonstration**, not as a pattern for implementing real resources in an application. Log or propagate errors according to business policy, preserving suppressed exceptions for incident analysis. Do not manually call `close()` in `finally` instead of using this syntax if the resource already conforms to `AutoCloseable`.

### Note on `close()` Signatures and Checked Exceptions

`AutoCloseable.close()` is declared to potentially throw `Exception`. A subtype like `BufferedReader` can declare a **narrower** checked exception scope. Therefore, how you declare the resource type in the header also affects checked-exception checking:

~~~java
try (AutoCloseable item = obtainResource()) {
    use(item);
}
~~~

This is an illustrative snippet with custom-defined `obtainResource()`/`use(...)` methods. If uncaught, the enclosing method may have to declare `throws Exception` because of the **static type `AutoCloseable`** having `close() throws Exception`, even if the concrete implementation rarely throws. Prefer a concrete type with an appropriate contract or handle exceptions deliberately, rather than catching broadly just to silence warnings.

## 9. Common Compile Errors in the Header

### 9.1. Type Does Not Implement `AutoCloseable`

File `NonClosableResource.java` — **intentionally does not compile**:

~~~java
public class NonClosableResource {
    public static void main(String[] args) {
        try (String text = "hello") {
            System.out.println(text);
        }
    }
}
~~~

~~~bash
javac --release 17 NonClosableResource.java
~~~

The compiler rejects this because `String` cannot be used as an `AutoCloseable`. **Fix:** only put objects that truly need closing (reader/stream/connection) into the header. `String` data is a result used inside the `try` body, not a resource.

### 9.2. Separating Resources with Commas

File `CommaResources.java` — **intentionally does not compile**:

~~~java
import java.io.StringReader;

public class CommaResources {
    public static void main(String[] args) {
        try (StringReader first = new StringReader("A"),
             second = new StringReader("B")) {
            System.out.println(first.read());
        }
    }
}
~~~

~~~bash
javac --release 17 CommaResources.java
~~~

The compiler reports a syntax error; in the header, **you must write a separate resource declaration for each item and separate them with `;`**. Although ordinary local declarations allow `int a = 1, b = 2;`, do not carry that comma rule into a resource specification.

### 9.3. Reassigning a Resource Variable

File `ReassignResource.java` — **intentionally does not compile**:

~~~java
import java.io.StringReader;

public class ReassignResource {
    public static void main(String[] args) {
        try (StringReader reader = new StringReader("A")) {
            reader = new StringReader("B");
        }
    }
}
~~~

~~~bash
javac --release 17 ReassignResource.java
~~~

The `reader` variable in the header is implicitly `final`. **Fix:** manage an additional resource with another declaration or a separate `try-with-resources` block; do not reassign the variable.

### 9.4. Missing Initializer, Failing the Effectively Final Condition

The lines below **only illustrate errors**, not standalone programs:

~~~java
// Invalid: header declaration missing an initializer.
try (BufferedReader reader) {
    // ...
}

// Invalid from Java 9+: reader is a variable that may have been reassigned.
BufferedReader reader = Files.newBufferedReader(firstPath);
reader = Files.newBufferedReader(secondPath);
try (reader) {
    // ...
}
~~~

In the second example, you need to manage the lifecycle of the old reader to avoid leaking it right at reassignment, rather than just fixing the syntax. If you already have a valid effectively final variable, `try (reader)` works; if opening a new resource, place the initialization expression directly in the header.

## 10. Code Review Checklist for Choosing Resource Declarations

1. **Right object?** Does the resource actually need closing and implement `AutoCloseable`? A `Path` or `String` does not belong in the header.
2. **Right lifecycle?** Create as close to the point of use as possible; objects managed by the header will be closed upon exiting the statement. Do not reuse references after closing.
3. **Right initializer?** Each header declaration must initialize exactly one resource, with its own name and a valid expression. Use `;` as separator, optionally ending with `;`.
4. **Right exception types?** Check `close()` based on the resource's **static type** along with exceptions from constructors/initializers/body, and catch or declare appropriately.
5. **Right ownership?** If a wrapper object already manages the underlying object, avoid unnecessary duplicate closing; verify each library's contract.
6. **Right order?** If resources depend on each other, declare the underlying resource first and dependent resources afterward so they close in reverse order.
7. **Right version?** Java 7+ uses header declarations; Java 9+ can reference existing `final`/effectively final variables; Java 10+ allows `var`. Compile targeting the release the project actually supports.
8. **Right failure cases?** Remember a failing second initializer still closes the first resource; `close()` errors can propagate or be suppressed; do not lose diagnostic details.
9. **Right scope?** Variables declared in the header are only usable in the rest of the header and the `try` body; `catch`/`finally` cannot reference those variable names directly.
10. **Right library behavior?** `AutoCloseable` guarantees a `close()` method exists, but what closing actually releases, whether it can be called again, and which exceptions can be thrown depend on the concrete class contract.

## 11. Self-Check

**Question 1.** Can you write `try (String name = "a")` if you only want to limit variable scope?  
**Answer:** No. `String` does not implement `AutoCloseable`. Use variables inside an ordinary block instead.

**Question 2.** Is `try (Reader a = createA(), b = createB())` valid since both have the same type?  
**Answer:** No. Each resource declaration allows only **one declarator**. Write `try (Reader a = createA(); Reader b = createB())`.

**Question 3.** In what order are resources in the header initialized and closed?  
**Answer:** Initialized **left to right**, closed **right to left**.

**Question 4.** If the second initializer throws an exception, is the first resource closed?  
**Answer:** Yes, if the first resource initialized successfully. The `try` body does not run.

**Question 5.** Can you reassign `reader` inside `try (BufferedReader reader = ...)`?  
**Answer:** No. Resource declaration variables are implicitly `final`.

**Question 6.** Was `BufferedReader reader = ...; try (reader)` valid syntax in Java 7?  
**Answer:** No. Referencing an existing variable was added in **Java 9**; the variable must be `final`/effectively final and already assigned.

**Question 7.** After `try (reader) { ... }`, the name `reader` may still be in scope; does that mean the reader is still open?  
**Answer:** No. The variable name staying in scope does not mean the resource is still open; `close()` has already been called under `try-with-resources` semantics.

**Question 8.** Why might a `try-with-resources` block require a `catch` even when the `try` body throws no checked exceptions?  
**Answer:** Resource initializers and `close()` can also throw checked exceptions; the compiler analyzes the entire construct.

**Question 9.** Was `try (var reader = ...)` available in Java 7?  
**Answer:** No. `var` was introduced in Java 10. With a minimum of Java 17+, the syntax is valid.

## Official Sources

- [JLS Java SE 26 — §14.20.3, try-with-resources](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-14.html#jls-14.20.3): resource specification syntax, single-declarator declaration with initializer, `AutoCloseable`, `final`, existing variables, init/close order, and suppressed exceptions.
- [JLS Java SE 26 — §6.3, Scope of a Declaration](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-6.html#jls-6.3): scope of resources declared in the header.
- [JLS Java SE 7 — §14.20.3](https://docs.oracle.com/javase/specs/jls/se7/html/jls-14.html#jls-14.20.3): historical evidence of resource declarations requiring an initializer directly in the header when Java 7 was released.
- [Dev.java — Catching and Handling Exceptions](https://dev.java/learn/catching-and-handling-exceptions/): current guide on `AutoCloseable` and exception management.
- [Java SE 26 API — AutoCloseable](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/AutoCloseable.html): `close()` method contract and notes for resource implementers.
- [Java SE 26 API — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): methods for opening readers and streams; read each API's specific contract before use.
- [JEP 213 — Milling Project Coin](https://openjdk.org/jeps/213): documents the enhancement allowing existing `final`/effectively final variables in `try-with-resources` since Java 9.
- [JEP 286 — Local-Variable Type Inference](https://openjdk.org/jeps/286): source for `var` since Java 10, usable in modern resource declarations.

**Remember:** The `try (...)` header describes **which resources belong to the `try`'s lifecycle**. A new declaration must have **a closeable type + name + initializer**, with multiple resources separated by `;` and closed automatically in reverse order. Using the right syntax for your target Java version keeps code safe and easy to verify, even when the `try` body fails or exits early.