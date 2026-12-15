# Try-with-resources and the AutoCloseable Contract

In Java 27, an object may manage resources that must be released when no longer used: file read/write streams, sockets, database connections, directory readers, or an application resource with a bounded lifecycle. **The garbage collector does not replace a timely resource-closing contract**. Object memory may be reclaimed later, but open files, connections, or external resources usually must be released deliberately.

**Try-with-resources** is Java's syntax for automatically calling **close()** on resources declared in the header of a **try** statement, even when the body exits with an exception. This mechanism builds on the **java.lang.AutoCloseable** interface and secondary exception (*suppressed exception*) rules so the primary exception is not lost during cleanup.

This lesson explains usage, closing order, error handling when multiple resources fail, designing `AutoCloseable` classes, and practical considerations in Java 27. Examples use only currently valid syntax and APIs, without relying on finalizers or deprecated cleanup mechanisms.

## 1. Resource Lifecycle and Ownership

A resource typically passes through three phases:

1. **Open or acquire ownership:** create a connection, open a file, or receive an object with an obligation to close it.
2. **Use:** read, write, or perform work with the active resource.
3. **Close:** end the usage lifecycle and release the resources managed by the object.

Conceptual illustration:

~~~text
Open resource
      |
      v
Use resource
      |
      +---- Success ---------+
      |                      |
      +---- Exception thrown +
                             |
                             v
                       Close resource
~~~

Distinguish between **an object reference** and **permission to use the resource**. After calling **close()**, the reference variable may still exist, but the object may no longer allow operations as when it was open.

Not every object needs closing. A **String**, an ordinary **List**, or a pure data object does not necessarily hold external resources. Do not add **AutoCloseable** to a class solely because you want to expose a method named **close()**.

### Ownership Determines Who Closes

In API design, clearly identify which party owns the resource:

- **Create and own:** a method or block opens the resource, uses it, and closes it.
- **Receive a borrowed resource:** a method merely uses a resource owned by the caller; it must not close it unilaterally unless the contract transfers ownership.
- **Transfer ownership:** a component receives a resource and commits to closing it at a defined point.

For instance, a method receiving a caller-supplied **InputStream** should not automatically close that stream unless the API documentation states that ownership is transferred. Closing **System.in** inside a small reading utility can prevent the rest of the program from reading input.

Try-with-resources fits best where **resource ownership and lifetime scope are clear**.

## 2. Basic try-with-resources Syntax

Common syntax:

~~~java
try (ResourceType resource = openResource()) {
    // Use resource.
}
~~~

The main requirement is that the resource type must implement **AutoCloseable** (directly or via a sub-interface such as **Closeable**). When the **try** scope ends, Java calls **close()** on each resource that was successfully initialized.

Example using the NIO API to read a file with a specified encoding:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReadFirstLine {
    public static void main(String[] args) {
        Path path = Path.of("notes.txt");

        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            String firstLine = reader.readLine();
            System.out.println(firstLine);
        } catch (IOException exception) {
            System.err.println("Cannot read file: " + exception.getMessage());
        }
    }
}
~~~

Sequence of events:

1. **Files.newBufferedReader(...)** opens a file reader; if opening fails, the exception is transferred to the appropriate handler.
2. If opening succeeds, **reader** becomes a resource belonging to the try-with-resources scope.
3. **reader.readLine()** reads data and may throw **IOException**.
4. Upon exiting the **try** body, Java attempts to call **reader.close()** whether reading succeeded or threw an exception.
5. The **catch** block handles **IOException** that may arise while opening, reading, or closing the resource.

The example assumes **notes.txt** may exist in the working directory. When the file is missing or unreadable, the program prints error details instead of silently succeeding.

### catch or finally Is Not Required

Try-with-resources **does not require** an explicit **catch** or **finally** clause:

~~~java
static String readLine(Path path) throws IOException {
    try (var reader = Files.newBufferedReader(path)) {
        return reader.readLine();
    }
}
~~~

Even when **return** executes inside the try block, the resource is closed before the method finishes returning its result. If **close()** throws an exception, completion behavior follows the corresponding exception rules.

## 3. The java.lang.AutoCloseable Contract

The **AutoCloseable** interface defines one method:

~~~java
public interface AutoCloseable {
    void close() throws Exception;
}
~~~

A class implementing **AutoCloseable** declares that it can be closed and used as a resource in try-with-resources.

~~~java
class Session implements AutoCloseable {
    private boolean open = true;

    public void execute() {
        if (!open) {
            throw new IllegalStateException("Session already closed");
        }
        System.out.println("Executing");
    }

    @Override
    public void close() {
        open = false;
        System.out.println("Session closed");
    }
}
~~~

Usage:

~~~java
try (Session session = new Session()) {
    session.execute();
}
~~~

Output:

~~~text
Executing
Session closed
~~~

**Session.close()** declares no checked exception, so callers do not have to handle an extra checked exception just for closing. This is permitted: an implementing class may **narrow the exception list** compared to **AutoCloseable.close() throws Exception**.

### AutoCloseable Does Not Close Resources by Itself

Merely implementing **AutoCloseable** does not cause a resource to close automatically in all situations. **close()** is called when:

- Code calls **close()** explicitly; or
- The resource is placed in try-with-resources and exits its usage scope under language rules; or
- Another component performs closing under its own contract.

If you create an `AutoCloseable` outside try-with-resources without closing it, the interface cannot guarantee the resource is released.

### Exceptions in the close() Contract

The **AutoCloseable.close()** method allows declaring **throws Exception**. That means a try-with-resources statement using a variable of the general `AutoCloseable` type can force the caller to catch or declare **Exception**, even if the concrete implementation throws no checked exceptions.

Example:

~~~java
static void run(AutoCloseable resource) throws Exception {
    try (resource) {
        System.out.println("Using resource");
    }
}
~~~

The static type of **resource** is **AutoCloseable**, so the compiler sees that **close()** might throw **Exception**. Choose the most specific suitable resource type and close contract rather than always exposing broad **Exception** in an API.

## 4. How AutoCloseable Differs from java.io.Closeable

**java.io.Closeable** extends **AutoCloseable** and is typically used by I/O objects.

| Characteristic | AutoCloseable | Closeable |
|---|---|---|
| Package | **java.lang** | **java.io** |
| Inheritance | Root interface for closeable resources | **extends AutoCloseable** |
| close signature | **void close() throws Exception** | **void close() throws IOException** |
| Common usage scope | Many kinds of resources: sessions, lock guards, transaction scopes... | I/O resources: streams, readers, writers... |
| Calling close multiple times | Not guaranteed idempotent by default | **Closeable** contract specifies calling it again when already closed has no effect |

For I/O resources, implementing **Closeable** can be suitable when you want the narrower **IOException** checked-exception contract. For non-I/O resources, **AutoCloseable** is usually sufficient.

Example:

~~~java
import java.io.Closeable;
import java.io.IOException;

final class InputHandle implements Closeable {
    private boolean closed;

    public void read() throws IOException {
        if (closed) {
            throw new IOException("Handle closed");
        }
        System.out.println("Reading");
    }

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        closed = true;
        System.out.println("Closing input handle");
    }
}
~~~

This is a custom `Closeable` implementation for illustration. For actual file reading, prefer built-in purpose-made classes such as **BufferedReader** or **InputStream**.

### Must close() Be Idempotent?

**AutoCloseable.close()** does not require every implementation to be idempotent. Some resources may react differently when closed a second time. Still, for resource-owning APIs, making `close` safe when called repeatedly generally reduces bugs.

Do not equate idempotency with thread safety: an object that permits repeated **close()** calls may still be **unsafe when used concurrently by multiple threads**.

## 5. Why Is try-with-resources Better Than Manual Closing?

If you close resources manually without covering every exit path, it is very easy to miss closing when an exception occurs:

~~~java
// Example illustrating a design flaw only: do not use.
BufferedReader reader = Files.newBufferedReader(path);

String line = reader.readLine(); // If this line throws...
reader.close();                  // ...the close call may be skipped.
~~~

You can use **finally** for cleanup, but implementing those rules manually is more verbose and error-prone when **close()** itself can throw an exception.

~~~java
// Preferred approach:
try (BufferedReader reader = Files.newBufferedReader(path)) {
    String line = reader.readLine();
    System.out.println(line);
}
~~~

Java handles the closing and the primary/secondary exception selection rules. Application code stays focused on its task while making the resource's lifetime scope explicit.

Try-with-resources does **not** guarantee that cleanup errors disappear. Exceptions from **close()** may still be thrown or recorded as **suppressed exceptions**; the program needs an appropriate policy for observing and handling errors.

## 6. Multiple Resources: Opened Left-to-Right, Closed in Reverse Order

A try-with-resources header can declare multiple resources separated by semicolons.

~~~java
try (Resource first = openFirst();
     Resource second = openSecond();
     Resource third = openThird()) {
    work(first, second, third);
}
~~~

Conceptual execution order:

~~~text
Open first
   |
Open second
   |
Open third
   |
Run try body
   |
Close third
   |
Close second
   |
Close first
~~~

Java closes resources in reverse order of initialization. This is useful when a resource opened later depends on a resource opened earlier.

Runnable example to observe:

~~~java
class TrackedResource implements AutoCloseable {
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

class ResourceOrderDemo {
    public static void main(String[] args) {
        try (TrackedResource first = new TrackedResource("A");
             TrackedResource second = new TrackedResource("B")) {
            System.out.println("work");
        }
    }
}
~~~

Output:

~~~text
open A
open B
work
close B
close A
~~~

### One Failing close Does Not Stop Java from Trying to Close Other Resources

When one resource throws an exception in **close()**, try-with-resources still attempts to close the previously opened resources. Additional exceptions are managed under suppression rules instead of immediately skipping the remaining closes.

However, **calling close()** is not a guarantee that the underlying external resource was definitely released if closing failed. That depends on the implementation and the nature of the failure.

## 7. What If Initializing a Resource in the Middle Fails?

Suppose resource **A** opens successfully, but creating resource **B** throws an exception.

~~~java
class OpenDemo {
    static TrackedResource openA() {
        return new TrackedResource("A");
    }

    static TrackedResource openB() {
        throw new IllegalStateException("Cannot open B");
    }

    public static void main(String[] args) {
        try (TrackedResource a = openA();
             TrackedResource b = openB()) {
            System.out.println("Never executed");
        } catch (IllegalStateException exception) {
            System.out.println(exception.getMessage());
        }
    }
}
~~~

Output:

~~~text
open A
close A
Cannot open B
~~~

Key points:

- **A** was already initialized successfully, so Java automatically closes it when initializing **B** fails.
- **B** was never successfully created, so there is no **B** resource to close.
- The **try** body is not executed.
- If **A.close()** also throws an exception, the closing exception is recorded as a **suppressed exception** of **B**'s initialization exception, according to the applicable rules.

This is a major benefit of try-with-resources when initializing multiple resources step by step: resources **already opened successfully** are still cleaned up.

## 8. Primary Exception and Suppressed Exceptions

A tricky situation: the `try` body throws an exception, and then **close()** also throws another exception.

Java prioritizes keeping the body's exception as the **primary exception**. Exceptions raised while closing resources are attached to the primary exception as **suppressed exceptions**, accessed via **Throwable.getSuppressed()**.

Complete example:

~~~java
class FailingResource implements AutoCloseable {
    @Override
    public void close() {
        throw new IllegalStateException("close failed");
    }
}

class SuppressedDemo {
    public static void main(String[] args) {
        try (FailingResource resource = new FailingResource()) {
            throw new IllegalArgumentException("body failed");
        } catch (Exception exception) {
            System.out.println("primary: " + exception.getMessage());

            for (Throwable suppressed : exception.getSuppressed()) {
                System.out.println("suppressed: "
                        + suppressed.getMessage());
            }
        }
    }
}
~~~

Output:

~~~text
primary: body failed
suppressed: close failed
~~~

If **close()** throws an exception while the body completes normally, the exception from **close()** becomes the primary thrown exception.

### Do Not Confuse suppressed with cause

- **getCause()** represents a causal chain set on an exception, commonly used when an API layer wraps an exception from a lower layer.
- **getSuppressed()** holds secondary exceptions attached to a primary exception, typically when closing resources in try-with-resources.

The two mechanisms serve different goals. An exception can have both a **cause** and multiple **suppressed exceptions**.

### Why Not Log Only the Primary Exception?

If a system displays only the primary exception's message, information about resource-closing failures can be missed. In error handling, ensure logs or observability tools preserve stack traces and meaningful suppressed exceptions.

For example, calling **exception.printStackTrace()** in a demo program shows both the primary exception and any suppressed exceptions. In a real application, use a proper logging framework; you do not necessarily have to loop over suppressed exceptions manually if your logging tool already renders them.

## 9. Exception Ordering When Multiple close() Calls Fail

When the body **does not** throw an exception but multiple closes fail, the exception from the resource **closed first** becomes primary; subsequent close failures are suppressed.

Because resources close in reverse order, for:

~~~java
try (Resource a = openA();
     Resource b = openB()) {
    doWork();
}
~~~

if **doWork()** completes normally, **b.close()** fails, and then **a.close()** also fails, the error from **b.close()** is primary and the error from **a.close()** is suppressed.

Conversely, if **doWork()** already threw an exception, the errors from both **b.close()** and **a.close()** become suppressed on the body's exception.

| Situation | Primary exception | Suppressed exception |
|---|---|---|
| Body normal, all closes succeed | None | None |
| Body throws error, all closes succeed | Body error | None |
| Body normal, one close throws error | Close error | None |
| Body throws error, close also throws error | Body error | Error from close |
| Body normal, multiple closes throw errors | First close error in reverse order | Subsequent close errors |
| Later resource initialization throws, earlier resource close also fails | Initialization error | Close error of initialized resource |

This table describes normal exception scenarios. It does not replace handling severe execution-environment failures such as abrupt JVM termination.

## 10. When Do catch and finally Run?

Try-with-resources can also include **catch** and **finally**:

~~~java
try (TrackedResource resource = new TrackedResource("A")) {
    System.out.println("using A");
} catch (RuntimeException exception) {
    System.out.println("caught: " + exception.getMessage());
} finally {
    System.out.println("outer finally");
}
~~~

Output:

~~~text
open A
using A
close A
outer finally
~~~

Resources are closed in the **implicit finally** of try-with-resources **before** any programmer-written **catch** or **finally** clauses attached to that statement execute.

If the body or the closing process throws a matching exception, **catch** sees the exception after all required close attempts have been made.

### return Does Not Skip close()

~~~java
static int calculate() {
    try (TrackedResource resource = new TrackedResource("A")) {
        return 27;
    }
}
~~~

When **calculate()** is called, Java closes the resource before returning **27**. If closing throws an exception, the method can complete with that exception instead of returning the expected value.

Likewise, **break** and **continue** exiting a try-with-resources scope still trigger closing as control leaves the scope. Never assume that only natural fall-through closes resources.

## 11. Header Resource Variables and Scope

Resource declaration form:

~~~java
try (var reader = Files.newBufferedReader(Path.of("notes.txt"))) {
    System.out.println(reader.readLine());
}

// Cannot use the variable name reader here.
~~~

A variable declared in the resource specification is scoped strictly to the try-with-resources statement, not available for free use after the block ends.

### Resources Can Be Declared with var

Java supports **var** for local variables when the compiler has enough information to infer the type. Because a resource is initialized right at declaration, **var** often avoids repeating long class names:

~~~java
try (var reader = Files.newBufferedReader(Path.of("notes.txt"))) {
    System.out.println(reader.readLine());
}
~~~

The **var** keyword does not turn Java into a dynamically typed language. The compiler still determines a concrete static type for the resource variable, including its corresponding **close()** contract.

In code where highlighting the resource type improves clarity, writing **BufferedReader** explicitly is completely appropriate.

## 12. Reusing a Resource Declared Before try (Java 9 and Later)

In current Java, try-with-resources can accept an already-declared resource variable, provided that variable is **final** or **effectively final** and the expression satisfies resource-specification rules.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void printFirstLine(Path path) throws IOException {
    BufferedReader reader = Files.newBufferedReader(path);

    try (reader) {
        System.out.println(reader.readLine());
    }
}
~~~

With the **try (reader)** syntax, Java still closes the object held in **reader** when leaving scope. Afterward, the variable **reader** remains in the method's lexical scope, but the object is already closed and should not be used for further reading.

### What Is Effectively Final?

An **effectively final** variable is one that is never reassigned after receiving its initial value, even without the **final** keyword.

~~~java
BufferedReader reader = Files.newBufferedReader(path);

try (reader) {
    System.out.println(reader.readLine());
}

// reader = Files.newBufferedReader(otherPath);
// If reader is reassigned in the same scope, try (reader)
// will no longer satisfy the effectively final requirement.
~~~

If you genuinely need a new resource for another scope, declare a new variable instead of trying to reassign one already used in a resource specification.

### Cannot Declare an Arbitrary Resource Expression

An arbitrary method-call expression creating a resource cannot be used directly in this form:

~~~java
// try (Files.newBufferedReader(path)) { ... }
// Invalid: resource specification does not accept
// a bare method invocation like this.
~~~

Assign the result to a resource variable:

~~~java
try (var reader = Files.newBufferedReader(path)) {
    System.out.println(reader.readLine());
}
~~~

This makes clear which resource is owned and will be closed when the scope ends.

## 13. What Happens If the Resource Is null?

Syntactically, a resource variable can hold **null**. In that case, try-with-resources **does not call close()** on the null reference.

~~~java
static void nullResourceDemo() throws Exception {
    AutoCloseable resource = null;

    try (resource) {
        System.out.println("No actual resource");
    }
}
~~~

This example is valid; there is no object to close. The method declares **throws Exception** because the static type **AutoCloseable** allows **close()** to throw a checked exception, even though the reference happens to be null at runtime. However, that does **not** mean using null as a resource is good design. If the body invokes an instance method on the null reference, the code will still throw **NullPointerException**.

If a resource is required to be present, validate it as soon as it is created or received:

~~~java
import java.util.Objects;

static void use(AutoCloseable resource) throws Exception {
    Objects.requireNonNull(resource, "resource");

    try (resource) {
        System.out.println("Resource accepted");
    }
}
~~~

Here, **Objects.requireNonNull()** provides a clear contract rejecting null; errors related to **close()** are still handled according to the **AutoCloseable** contract.

## 14. Designing a Custom AutoCloseable

When building your own class that holds a closeable resource, clarify:

- When is the resource opened, and in what state can it be used?
- Does **close()** release exactly what the class owns?
- After closing, which methods are no longer valid?
- Is repeated calling of **close()** allowed?
- When closing fails, how are the state of the object and underlying resource defined?
- Is the class safe for concurrent access by multiple threads?
- If part of opening fails, where are previously opened resources cleaned up?

Example of a simple application resource:

~~~java
import java.util.Objects;

public final class WorkScope implements AutoCloseable {
    private boolean closed;

    public void submit(String task) {
        Objects.requireNonNull(task, "task");

        if (closed) {
            throw new IllegalStateException("Scope is closed");
        }

        System.out.println("Submit: " + task);
    }

    @Override
    public void close() {
        if (closed) {
            return;
        }

        closed = true;
        System.out.println("Scope closed");
    }
}
~~~

Usage:

~~~java
try (WorkScope scope = new WorkScope()) {
    scope.submit("Import data");
    scope.submit("Generate report");
}
~~~

Output:

~~~text
Submit: Import data
Submit: Generate report
Scope closed
~~~

This is a lifecycle-illustration class and does not wrap an actual OS resource. It explicitly sets **closed** to prevent use-after-close and makes **close()** safe under repeated calls. Using a plain boolean **provides no thread-safety guarantee**; the example is designed for sequential use.

### Do Not Use close() to Hide Errors

If cleanup can fail, do not silently ignore every exception merely so **close()** always finishes cleanly. The contract should specify error severity and how cleanup errors are propagated or recorded.

Conversely, avoid throwing **InterruptedException** from **close()** whenever possible, because exception handling and thread interrupt status interact in ways that easily cause confusion. This is also a cautious best practice for classes implementing `AutoCloseable`.

## 15. Nested Resources and Wrappers Closing Underlying Resources

Many APIs create wrapper classes around an underlying resource. When the wrapper is closed, it usually closes the underlying resource as well according to that wrapper's contract.

For example, a **BufferedReader** can wrap another `Reader`. If you already use **Files.newBufferedReader(...)**, there is no need to separately open an `InputStream` and manually manage multiple layers just for basic text reading:

~~~java
try (var reader = Files.newBufferedReader(
        Path.of("notes.txt"), StandardCharsets.UTF_8)) {
    System.out.println(reader.readLine());
}
~~~

### If You Construct Multiple Wrapper Layers Yourself

When you must open multiple layers manually, define **who owns and closes** the underlying resource. Closing both the wrapper and the underlying resource in separate resource declarations can trigger duplicate `close` calls. That may be harmless for some `Closeable` implementations, but is not universally safe for every `AutoCloseable`.

Therefore:

- Prefer a single clear owner for the managed resource.
- If a wrapper is contracted to close its delegate, closing the wrapper at the appropriate scope is usually enough.
- If resources are independent, declare them separately in try-with-resources so each is closed.
- Do not arbitrarily close a resource borrowed from another component when the contract does not allow it.

### Try-with-resources Does Not Guarantee Atomicity

If an operation needs multiple resources and mutates external state, closing everything properly does not mean the overall changes are **atomic** or **transactional**.

For instance, closing a JDBC connection does not automatically mean committing or rolling back as intended by the transaction. Transaction management depends on auto-commit mode, driver contract, pooling, and the abstraction used. Commit/rollback must be designed separately using the appropriate transaction API.

## 16. Modern Java APIs That Require Deliberate Closing

Try-with-resources is especially useful with **java.nio.file.Files** I/O APIs and `Stream` instances holding external resources.

### BufferedReader and BufferedWriter

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static void copyFirstLine(Path source, Path target) throws IOException {
    try (BufferedReader reader =
                 Files.newBufferedReader(source, StandardCharsets.UTF_8);
         BufferedWriter writer =
                 Files.newBufferedWriter(target, StandardCharsets.UTF_8)) {
        String line = reader.readLine();

        if (line != null) {
            writer.write(line);
            writer.newLine();
        }
    }
}
~~~

This example demonstrates two resources where **writer** closes first and **reader** closes second. When opening **writer**, the default options of **Files.newBufferedWriter** may create the file or truncate existing content; real code should establish a clear overwrite policy before calling it.

### Files.lines(): A Stream Bound to a File

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonBlankLines(Path path) throws IOException {
    try (Stream<String> lines =
                 Files.lines(path, StandardCharsets.UTF_8)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
~~~

**Files.lines(...)** returns a `Stream` whose traversal can depend on an open file. When finished, **you must close the Stream** per the API contract. Running a terminal operation such as **count()** does not automatically guarantee that the stream is closed.

In some cases, an I/O error occurring while consuming the `Stream` may be wrapped as **UncheckedIOException**. Thus, the exception types thrown when opening the `Stream` and when traversing it are not necessarily identical.

### Files.list() and Files.walk()

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countEntries(Path directory) throws IOException {
    try (Stream<Path> entries = Files.list(directory)) {
        return entries.count();
    }
}
~~~

Similarly, **Files.walk(...)** can return a `Stream` tied to directories being traversed. These streams must be closed after use.

**Do not conclude that every Stream requires manual closing.** A `Stream` created from an in-memory collection such as **List.of(...).stream()** normally holds no operating-system resources; calling **close()** has no necessary effect in that case. Rely on the contract of the stream source.

### Other APIs

Other resource types well suited for try-with-resources include:

- **InputStream**, **OutputStream**, **Reader**, **Writer**.
- **Socket** or certain channels in **java.nio.channels**.
- JDBC **Connection**, **Statement**, and **ResultSet**, depending on management and ownership by a framework or connection pool.
- Application-defined resource scopes or handles implementing **AutoCloseable**.

Do not close an object managed by a framework if the framework still needs to use it; the specific API's documentation and ownership contract always take precedence.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Closing resources only at the end of the normal path | Exceptions can bypass close | Use try-with-resources at the resource-owning scope |
| Assuming implementing AutoCloseable auto-closes everywhere | Resources outside a closing scope can still be leaked | Actively use try-with-resources or explicit lifecycle management |
| Assuming a close error always replaces a body error | Misunderstanding primary vs. suppressed exceptions | Use **getSuppressed()** when full analysis is needed |
| Closing a resource borrowed from the caller | Breaks lifecycle elsewhere | Document ownership and close responsibility clearly in the API |
| Creating multiple resources and closing only the last one | Earlier resources can leak on failure | Declare owned resources in try-with-resources |
| Returning a resource that was already closed in the method | Caller receives an expired resource | Let the caller manage it if the API truly transfers ownership |
| Using an object after the try block ends | Many APIs throw an exception because the resource is closed | Confine resource usage to its valid lifetime |
| Assuming close() is always idempotent and thread-safe | Bugs or race conditions can occur | Design and document these two properties separately |
| Forgetting to close **Files.lines()**, **Files.list()**, **Files.walk()** | Stream may keep descriptors or I/O resources open | Wrap the Stream in try-with-resources |
| Assuming a terminal operation auto-closes an I/O Stream | Resources may stay open | Trigger close via try-with-resources |
| Closing wrapper and delegate twice without checking contract | May cause errors or unexpected side effects | Assign one clear owner |
| Using try-with-resources as a substitute for data transactions | Resource release is not equivalent to transaction commit | Design commit/rollback separately per API |
| Catching and ignoring all exceptions from close | Masks resource failures | Log or propagate exceptions per contract; inspect suppressed |
| Relying on GC to close files/connections | Release timing is non-deterministic | Close deliberately; do not use finalization for resource management |

## 18. Comprehensive Example: Close Order and Suppressed Exceptions

The following program is self-contained and requires no external files. It opens two resources, raises an error in the body, and intentionally causes both `close` calls to fail to demonstrate the suppression mechanism accurately.

Save as **ResourceLifecycleDemo.java**:

~~~java
public class ResourceLifecycleDemo {
    private static final class TraceResource implements AutoCloseable {
        private final String name;
        private final boolean failOnClose;

        TraceResource(String name, boolean failOnClose) {
            this.name = name;
            this.failOnClose = failOnClose;
            System.out.println("open " + name);
        }

        void work() {
            System.out.println("work " + name);
        }

        @Override
        public void close() {
            System.out.println("close " + name);

            if (failOnClose) {
                throw new IllegalStateException(
                        "failed to close " + name);
            }
        }
    }

    public static void main(String[] args) {
        try (TraceResource first = new TraceResource("A", true);
             TraceResource second = new TraceResource("B", true)) {
            first.work();
            second.work();

            throw new IllegalArgumentException("body failure");
        } catch (Exception exception) {
            System.out.println("primary: " + exception.getMessage());

            for (Throwable suppressed : exception.getSuppressed()) {
                System.out.println(
                        "suppressed: " + suppressed.getMessage());
            }
        } finally {
            System.out.println("finished");
        }
    }
}
~~~

Output:

~~~text
open A
open B
work A
work B
close B
close A
primary: body failure
suppressed: failed to close B
suppressed: failed to close A
finished
~~~

Analysis:

1. **A** is opened first; **B** is opened second.
2. The body performs work on both resources.
3. **IllegalArgumentException("body failure")** becomes the primary exception.
4. Java calls **B.close()** first; the exception from B is attached as suppressed.
5. Java proceeds to call **A.close()**; the exception from A is also attached as suppressed.
6. **catch** receives the primary exception and reads the two suppressed exceptions in the order they occurred.
7. **finally** executes after closing and `catch` handling finish.

To observe another case, remove the **throw** statement from the body. With both closes still failing, the exception from **B.close()** becomes primary, while the error from **A.close()** is suppressed.

This example intentionally simulates `close` failures; in a real resource, the **close()** implementation must have a clear contract regarding errors and post-failure resource state.

## 19. Resource Lifecycle Design Checklist

Before finalizing code that uses resources in Java 27, verify:

- Does this object actually need resource release, or is it just an ordinary data object?
- Which party **owns** the resource and is responsible for closing it?
- Does the resource implement **AutoCloseable** or **Closeable**?
- Does the try-with-resources scope cover the entire valid usage window without staying open longer than needed?
- If opening multiple resources, do initialization and closing orders match dependencies?
- If initializing a later resource fails, are earlier resources closed automatically?
- If both the body and `close` throw exceptions, can the system observe **getSuppressed()** when needed?
- Are `catch`/`finally` placed properly to handle exceptions after resources are closed?
- Is an externally declared resource **final/effectively final** if using **try (resource)**?
- Is there any risk of continuing to use the resource after it has been closed?
- Are you closing a borrowed resource that the caller/framework still needs?
- For **Closeable** and **AutoCloseable**, are the idempotency and exception contracts of the concrete type understood?
- Are I/O-backed streams such as **Files.lines()**, **Files.list()**, and **Files.walk()** closed?
- If transactions are needed, are commit/rollback handled independently of closing the connection?
- Does the API clearly document ownership, close behavior, and concurrency capabilities?

## Conclusion

**Try-with-resources** is the right default choice whenever a Java 27 code scope owns a closeable resource. It provides **automatic closing in reverse order**, handles both normal and exceptional paths, and retains cleanup errors as **suppressed exceptions** so the primary cause is not obscured.

**AutoCloseable** defines closeability; **Closeable** adds a contract tailored to I/O. Both require deliberate lifecycle design: establishing ownership, avoiding use after close, knowing how to handle close errors, and never equating resource release with data transactions or thread safety.

When reading or writing resource-handling code, answer three questions: **who opens, who uses, and who closes?** When those three responsibilities are clear and expressed through try-with-resources and appropriate `AutoCloseable` contracts, most resource lifecycle bugs can be prevented structurally in the code.
