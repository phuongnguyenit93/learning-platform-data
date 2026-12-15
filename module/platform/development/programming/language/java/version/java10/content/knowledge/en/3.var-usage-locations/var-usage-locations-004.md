# `var` in Resource Declarations of `try-with-resources` (Java 10+)

## 1. Understanding the Purpose of This Lesson

Starting in Java 10, you can use `var` when **declaring a resource directly inside the parentheses of `try-with-resources`**. The compiler infers the static type of the resource variable from its initializer expression; the automatic closing mechanism remains Java's existing `try-with-resources` behavior.

This lesson helps you:
- Write the `try (var resource = ...)` syntax properly and know when `var` is accepted.
- Explain the resource type inferred at compile time and the `AutoCloseable` compatibility requirement.
- Understand when resources close, the closing order for multiple resources, and exception handling during close.
- Distinguish declaring `var` directly inside `try` from reusing an already declared external variable.
- Apply it to file reading and `Files.lines(...)` in ways suited to modern Java.

**Version scope:** `try-with-resources` dates back to Java 7; Java 9 allowed reusing an existing resource variable if it is `final` or *effectively final*; **Java 10** added `var` type inference for local variable declarations, including resource declarations in `try`. All standalone runnable examples here use syntax compatible with JDK 17+.

## 2. Syntax and Type Inference Rules

Explicit type declaration:

~~~java
try (java.io.BufferedReader reader = java.nio.file.Files.newBufferedReader(path)) {
    System.out.println(reader.readLine());
}
~~~

Equivalent written with `var`:

~~~java
try (var reader = java.nio.file.Files.newBufferedReader(path)) {
    System.out.println(reader.readLine());
}
~~~

*Both snippets above are examples inside a method that already has a `Path` variable `path`; section 3 provides a standalone runnable program.*

In the second snippet:
1. `Files.newBufferedReader(path)` is declared to return `BufferedReader`.
2. The compiler infers the type **`BufferedReader`** for `reader`.
3. `BufferedReader` implements `Closeable`, and `Closeable` extends `AutoCloseable`; hence this is a valid resource type.
4. Once the `try` block finishes via normal execution flow (including throwing an exception), Java automatically invokes `close()` on every successfully initialized resource.

`var` is a **static type inference** syntax, not dynamic typing; it does not bypass type checking and does not replace the `AutoCloseable` requirement.

For example, `try (var reader = ...)` corresponds to declaring `BufferedReader reader` in the resource scope. You can call `reader.readLine()` because that method belongs to the inferred static type.

**Rule to remember:** every `var` declaration requires a suitable initializer expression; the type is inferred from the **compile-time type of the expression**, not from the object's runtime class.

## 3. Complete Example: Reading a UTF-8 File with `var`

Create a file named **VarTryWithResourcesDemo.java**:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class VarTryWithResourcesDemo {
    public static void main(String[] args) throws IOException {
        Path path = Files.createTempFile("java-var-resource-", ".txt");

        try {
            Files.writeString(
                    path,
                    "Java 10\nJava 17\n",
                    StandardCharsets.UTF_8
            );

            try (var reader = Files.newBufferedReader(
                    path, StandardCharsets.UTF_8)) {

                String line;
                while ((line = reader.readLine()) != null) {
                    System.out.println(line);
                }
            }

            System.out.println("Reader closed automatically");
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac VarTryWithResourcesDemo.java
java VarTryWithResourcesDemo
~~~

**Output when reading/writing succeeds:**

~~~text
Java 10
Java 17
Reader closed automatically
~~~

Step-by-step explanation:
- `Files.createTempFile(...)` creates a temporary file so the example does not depend on any existing file on your machine. `Files.writeString(..., UTF_8)` writes two lines.
- `Files.newBufferedReader(path, UTF_8)` opens the read resource and returns `BufferedReader`; `var reader` is inferred with this exact type.
- The `while` loop reads until `readLine()` returns `null`; that indicates end of data, **not** that the reader has already closed.
- Immediately upon exiting the `try (var reader = ...)` block, Java closes `reader` automatically before printing the next message. No manual `reader.close()` inside the block is needed.
- The outer `finally` block deletes the **temporary file** created by the example; that is separate from closing `BufferedReader`.
- `throws IOException` on `main` keeps the example focused on `try-with-resources`; in real applications, consider `catch`, logging, or returning an appropriate error.

Opening, reading, and closing the reader can all throw `IOException`; **using `var` does not waive checked exception handling requirements**.

## 4. Which Resources Work and Which Do Not?

The requirement for a resource declaration in `try-with-resources`: **the declared or inferred static type must be a subtype of `AutoCloseable`**.

Common cases:

| Initializer Expression | Type Inferred by `var` | Valid in `try-with-resources`? | Reason |
| --- | --- | --- | --- |
| `Files.newBufferedReader(path)` | `BufferedReader` | Yes | Implements `Closeable` |
| `Files.newInputStream(path)` | `InputStream` | Yes | `InputStream` implements `Closeable` |
| `Files.lines(path)` | `Stream<String>` | Yes | `Stream` extends `BaseStream`, which has `close()` via `AutoCloseable` |
| `new StringBuilder()` | `StringBuilder` | No | Does not implement `AutoCloseable` |
| `"hello"` | `String` | No | `String` does not implement `AutoCloseable` |
| `null` | Cannot infer type | No | `var` cannot infer a type from `null` alone |

Example that **intentionally does not compile**:

~~~java
try (var text = "hello") {
    System.out.println(text);
}
// error: String is not a subtype of AutoCloseable
~~~

Another example (**intentionally does not compile**):

~~~java
try (var reader = null) {
    // ...
}
// error: cannot infer type for local variable reader
~~~

Because the `AutoCloseable` requirement is checked via the static type, the **declared return type** of a factory method matters greatly. For instance, if `open()` is declared to return `AutoCloseable`, then `var resource = open()` infers `AutoCloseable`, even if the runtime object is a `BufferedReader`. You would not be able to call `resource.readLine()` directly because `AutoCloseable` has no such method.

`AutoCloseable.close()` declares `throws Exception`; more specific types like `Closeable` narrow the exception to `IOException`. If the inferred variable has type `AutoCloseable`, checked exception handling on close can be broader than with `BufferedReader`.

## 5. Auto-Closing Mechanism and Closing Order for Multiple Resources

When there are multiple resources, separate **the declarations inside `try(...)` with semicolons**. Java initializes them from left to right and automatically closes them in **reverse order**.

Create a file named **VarCloseOrderDemo.java**:

~~~java
public class VarCloseOrderDemo {
    static final class TrackedResource implements AutoCloseable {
        private final String name;

        TrackedResource(String name) {
            this.name = name;
            System.out.println("open " + name);
        }

        @Override
        public void close() {
            System.out.println("close " + name);
        }
    }

    public static void main(String[] args) {
        try (var first = new TrackedResource("A");
             var second = new TrackedResource("B")) {
            System.out.println("body");
        }
    }
}
~~~

Run:

~~~bash
javac VarCloseOrderDemo.java
java VarCloseOrderDemo
~~~

Output:

~~~text
open A
open B
body
close B
close A
~~~

This also holds when:
- The `try` block exits via `return`, `break`, or `continue` (in their respective contexts).
- The `try` block throws an exception: already-opened resources are still closed in reverse order.
- The second resource fails to initialize: the first resource already opened is still closed; the second resource was not successfully initialized so there is no value to close.

If a resource initializer evaluates to `null`, the auto-closing mechanism skips the `null` value; however, accessing that resource inside the `try` body can still trigger a `NullPointerException`. Designing factories to return a valid resource or fail explicitly is generally easier to reason about.

**Scope note:** the variables `first` and `second` declared in the `try` parentheses exist only within the scope of the `try-with-resources` statement. They cannot be used after the `try` statement.

## 6. Exceptions While Closing Resources: Suppressed Exceptions

Suppose the `try` body throws an exception, and then `close()` also throws an exception. Java preserves the exception from the `try` body as the **primary exception**; the exception from `close()` is attached to the **suppressed** list. You retrieve it via `Throwable.getSuppressed()`.

Create a file named **VarSuppressedDemo.java**:

~~~java
public class VarSuppressedDemo {
    static final class BrokenResource implements AutoCloseable {
        @Override
        public void close() throws Exception {
            throw new Exception("close failed");
        }
    }

    public static void main(String[] args) {
        try (var resource = new BrokenResource()) {
            throw new IllegalStateException("body failed");
        } catch (Exception ex) {
            System.out.println("primary: " + ex.getMessage());
            for (Throwable suppressed : ex.getSuppressed()) {
                System.out.println("suppressed: " + suppressed.getMessage());
            }
        }
    }
}
~~~

Run:

~~~bash
javac VarSuppressedDemo.java
java VarSuppressedDemo
~~~

Output:

~~~text
primary: body failed
suppressed: close failed
~~~

In a scenario where **the `try` body does not throw an exception**, if `close()` throws an exception, that closing exception can become the propagated exception. If multiple `close()` calls fail together, how closing errors are recorded depends on the closing order and the primary exception at that moment; when investigating I/O failures, always inspect `getSuppressed()` as well.

This is the general `try-with-resources` mechanism; **`var` does not alter exception handling**. With `Files.newBufferedReader(...)`, handle `IOException` per the API contract; do not add an overly broad `catch` merely because you chose `var`.

## 7. Distinguishing Two Ways to Use `var` with Resources

### Approach A: Declare Directly in `try(...)` (Java 10's Main Point)

~~~java
try (var reader = Files.newBufferedReader(path)) {
    System.out.println(reader.readLine());
}
// reader above is no longer in scope.
~~~

This bundles **declaration, ownership, and closing** of the resource into a tight scope, making it clear when the resource is released.

### Approach B: Declare the Variable Before `try`, Then Pass It into `try`

~~~java
var reader = Files.newBufferedReader(path);
try (reader) {
    System.out.println(reader.readLine());
}
// The reader variable remains in scope, but the resource is already closed.
~~~

Both snippets above are **illustrative code inside a method with `Path path` and `Files` declared/imported**, not standalone files.

In Approach B, `var` appears in a regular local variable declaration; the `try (reader)` part uses an **existing variable**, a syntax supported since Java 9. That variable must be `final` or **effectively final**: after receiving its initial value, it must not be reassigned if you want to use it in `try (reader)`.

Both approaches close the resource automatically, yet Approach B leaves the variable in scope after `try`. Avoid reusing a reader after it has been closed; therefore, for resources created solely for use within a single block, Approach A is usually clearer.

**Note:** a resource declared inside `try(...)` (whether using `var` or an explicit type) cannot be reassigned. This supports resource-management rules, not because every `var` local variable is immutable. Normal `var` variables outside `try` can still be reassigned if type-compatible.

## 8. Practical Application: Closing a `Stream` from `Files.lines()`

`Files.lines(path)` opens a file and returns a `Stream<String>` backed by an underlying I/O resource. In this case, you should close the stream once finished traversing it:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class VarFilesLinesDemo {
    public static void main(String[] args) throws IOException {
        Path path = Files.createTempFile("java-lines-", ".txt");

        try {
            Files.writeString(
                    path,
                    "Java\n\nSpring\n",
                    StandardCharsets.UTF_8
            );

            try (var lines = Files.lines(path, StandardCharsets.UTF_8)) {
                lines.filter(line -> !line.isBlank())
                     .forEach(System.out::println);
            }
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Create **VarFilesLinesDemo.java**, then run:

~~~bash
javac VarFilesLinesDemo.java
java VarFilesLinesDemo
~~~

Output:

~~~text
Java
Spring
~~~

`lines` is inferred as `Stream<String>`. Data is read lazily as the pipeline executes, and `close()` releases the resource opened by `Files.lines(...)`. An important point: not every stream holds an I/O resource; purely in-memory streams like `List.of(...).stream()` do not need `try-with-resources` just for closing.

If you need to process an entire file without holding all of its contents in memory, `Files.lines(...)` or `BufferedReader` with `try-with-resources` are common reading patterns. Choose the one fitting your line-processing, error-handling, and data-volume requirements.

## 9. Common Errors and How to Fix Them

| Error | Why It Is Wrong or Error-Prone | Proper Approach |
| --- | --- | --- |
| `try (var resource)` with no existing variable | `var` requires a declaration with an initializer; it is not a type name or existing variable | `try (var resource = open())` when `open()` returns `AutoCloseable` |
| `try (var reader = null)` | Cannot infer a type from `null` | Initialize from a factory with a concrete resource type |
| `try (var text = "hello")` | Inferred type `String` does not implement `AutoCloseable` | Use only with resources that are genuinely closeable |
| Separating two resource declarations with a comma | Resource list syntax uses semicolons | `try (var a = openA(); var b = openB())` |
| Reassigning the resource variable in the `try` body | Resource variables declared in `try(...)` cannot be reassigned | Use another variable for processed data |
| Calling `reader.readLine()` after closing | Variable may stay in scope if declared outside, yet the resource is closed | Only read inside the `try` block |
| Forgetting checked exceptions on open/read/close | `var` does not exempt `IOException` | `catch (IOException e)` or declare `throws IOException` when appropriate |
| Catching errors while ignoring suppressed ones | Loses error details from closing if the `try` body also failed | Inspect `getSuppressed()` when investigating failures |
| Using `var` on a factory returning an overly broad type | Inferred type is too broad to call specific APIs of the runtime object | Design/choose an API returning a sufficiently specific type or use an appropriate explicit type |

`try-with-resources` is not a general tool for managing **every** kind of object; it is designed for resources with `close()` behavior. Do not try to turn `String`, `ArrayList`, or non-resource objects into `AutoCloseable` just to use this syntax.

**A separate ownership concern:** when `try-with-resources` finishes, the passed-in resource will be closed. Avoid placing a resource still used by another component into `try` if your code is not responsible for closing it; maintain clear ownership boundaries to avoid premature closing.

## 10. Self-Check Questions

**1. What type does `try (var r = Files.newBufferedReader(path))` infer?**  
`BufferedReader`, based on the declared return type of `Files.newBufferedReader`, not on file contents.

**2. Does `var` allow `String` to become a resource?**  
No. The resource must still have a static type compatible with `AutoCloseable`.

**3. If two resources A and B are declared in order A then B, in what order do they close?**  
B first, then A.

**4. When both the `try` body and `close()` throw exceptions, where do you check the close error?**  
In the suppressed exceptions of the primary exception, using `getSuppressed()`.

**5. How does `try (reader)` differ from `try (var reader = ...)`?**  
`try (reader)` uses a previously declared variable, which must be final or effectively final. `try (var reader = ...)` declares, infers the type of, and manages the resource variable directly inside `try(...)`.

**6. Is `try-with-resources` necessary for `List.of("A").stream()`?**  
Typically no: that stream holds no I/O resource that needs releasing. For `Files.lines(path)`, you should use it because the stream is backed by a file resource.

## 11. Key Takeaway

`try (var resource = expression)` is a concise way to write a resource declaration whose **static type can be inferred**. The `AutoCloseable` requirement, closing order, `IOException` handling, and suppressed exceptions **do not change** because of `var`. Choose `var` when the type is obvious from the factory and the resource scope is narrow enough for readers to clearly see who opens, uses, and closes the resource.
