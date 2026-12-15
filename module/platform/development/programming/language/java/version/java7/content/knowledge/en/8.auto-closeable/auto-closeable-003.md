# Distinguishing `AutoCloseable` from `Closeable` in Java

## 1. Objectives

In Java, objects holding resources such as I/O streams, connections, sessions, or a task scope typically need to be **closed** after use. The two most common interfaces are:

- `java.lang.AutoCloseable`: a general contract for an object that can be closed, as well as the foundation of `try-with-resources`.
- `java.io.Closeable`: a contract for closing a **source or destination of data**, extending `AutoCloseable` and narrowing the checked exception type of `close()` to `IOException`.

The two interfaces share an inheritance relationship, yet are **not completely identical**. Their differences affect API design, `throws` declarations, behavior on repeated closes, and reference type selection in `try-with-resources`.

After this lesson, you will:

1. See the type relationship accurately: **`Closeable extends AutoCloseable`**, not the other way around.
2. Explain why a `try` using `Closeable` often only needs to declare `IOException`, whereas the same object via an `AutoCloseable` variable may require `Exception`.
3. Distinguish the **repeated-close contract** (`idempotence`), and the fact that an interface may or may not throw a checked exception on close.
4. Use `try-with-resources` properly for both and preserve *suppressed* error information.
5. Choose the right interface for real resource types instead of using an overly broad type just to write less code.

**Current versions:** `Closeable` dates from Java 5 and `AutoCloseable` was introduced in Java 7 alongside `try-with-resources`. Both **remain standard APIs used in modern Java**; the exercises are tested on **Java 21** without depending on old JDKs or legacy APIs.

## 2. Core comparison table

| Criterion | `AutoCloseable` | `Closeable` |
| --- | --- | --- |
| Package | `java.lang` (imported by default) | `java.io` (must be imported when needed) |
| Purpose | Contract for closing **general resources** | Closable data source/destination, typically I/O |
| Inheritance relationship | Root interface | `extends AutoCloseable` |
| Declared signature | `void close() throws Exception` | `void close() throws IOException` |
| Declared checked exception type | Broad: `Exception` | Narrower: `IOException` |
| Calling `close()` multiple times | **Not required** to be idempotent; encouraged to be idempotent | If already closed, calling again **has no effect** by contract |
| Usable in `try-with-resources` | Yes | Yes, because it is a subtype of `AutoCloseable` |
| Typical examples | Task scopes, custom resources, non-I/O resource management APIs | `InputStream`, `OutputStream`, `Reader`, `Writer` |
| Must `close()` actually throw an exception? | No | No |

**Note:** `throws Exception` is a **permitted declaration capability**, not a rule that every close throws `Exception`. A class implementing `AutoCloseable` can have a `close()` **declaring no checked exception**, or declare a narrower type such as `IOException`. Likewise, a class implementing `Closeable` can have a `close()` that throws no checked exception if closing cannot fail.

### Two key signatures

~~~java
// In java.lang.AutoCloseable:
void close() throws Exception;

// In java.io.Closeable:
void close() throws IOException;
~~~

These are **illustrative API signatures**, not a standalone file containing two independent methods. `IOException` extends `Exception`, so `Closeable` narrowing the checked exception set is valid when overriding/forming a subtype.

## 3. Type relationship: a `Closeable` is an `AutoCloseable`

In modern Java code:

~~~java
import java.io.Closeable;
import java.io.IOException;

class Sample {
    static void consume(AutoCloseable resource) throws Exception {
        resource.close();
    }

    static void example() throws Exception {
        Closeable input = () -> System.out.println("closed");
        AutoCloseable general = input; // Valid: upcast
        consume(general);
    }
}
~~~

This is a compilable illustrative class (calling `example()` needs to be invoked from an appropriate method). `Closeable` is a *functional interface*: the lambda expression `() -> ...` provides the `close()` implementation in the example.

The reverse direction is **not automatically valid**:

~~~java
AutoCloseable general = () -> System.out.println("closed");
// Closeable specific = general; // COMPILE ERROR: cannot assign broad type to subtype
~~~

An arbitrary `AutoCloseable` is **not necessarily** a `Closeable`. Casting can raise `ClassCastException` if the object does not implement `Closeable`; do not cast merely to try to shorten a `throws` signature.

### Interface type affects the API contract

An API that merely needs to close a resource can accept `AutoCloseable`, but when calling `close()` through that reference, the compiler must account for `Exception`. For an API handling only data sources/destinations with a `Closeable` contract, accepting `Closeable` expresses the I/O nature and narrowed exception more clearly.

However, **choose the interface by business capability**, not merely by checked exception type. An object managing a transaction or task scope should not pretend to be a data stream just to get `throws IOException`.

## 4. Differences in checked exceptions and **variable static type**

Example:

~~~java
static void useIo() throws IOException {
    try (Closeable resource = openIoResource()) {
        process(resource);
    }
}

static void useGeneral() throws Exception {
    try (AutoCloseable resource = openIoResource()) {
        processGeneral(resource);
    }
}
~~~

This is **structural illustrative code**; `openIoResource`, `process`, and `processGeneral` need to be defined with compatible types and exceptions. Assuming neither `process` function throws other checked exceptions:

- `try (Closeable resource = ...)` sees the `close()` signature as `throws IOException`, so `throws IOException` can suffice.
- `try (AutoCloseable resource = ...)` sees the `close()` signature as `throws Exception`, so `throws IOException` is **insufficient** without catching or handling `Exception`.
- Even though `openIoResource()` returns the exact same `Closeable`-implementing object, the **static type declared in the header** still affects checked-exception analysis when the compiler inserts the automatic `close()` call.

This is not a difference in the runtime object: `close()` is still dynamically dispatched to the real implementation. The difference lies in the **contract visible to the compiler**.

### Specifically: a custom class whose `close()` throws no checked exception

~~~java
final class TaskScope implements AutoCloseable {
    @Override
    public void close() {
        System.out.println("scope closed");
    }
}

static void work() {
    try (TaskScope scope = new TaskScope()) {
        System.out.println("working with " + scope.getClass().getSimpleName());
    }
}
~~~

This is **illustrative code that must be placed inside an appropriate outer class**, not a standalone program. Because the header declares the resource with the concrete type `TaskScope` and `TaskScope.close()` **declares no checked exception**, the `work()` method does not have to add `throws Exception` just because `TaskScope implements AutoCloseable`.

Do not infer that **every** `try-with-resources` using an `AutoCloseable` object must declare `throws Exception`. That depends on the **static type and `close()` signature** used by the compiler.

## 5. Difference in calling `close()` multiple times

The Javadoc specifies:

- For `Closeable.close()`, if the object is already closed, **calling it again has no effect**. This is a contract implementations must fulfill.
- For `AutoCloseable.close()`, calling it again is **not required** to have the same effect as the first call. Some implementations may have noticeable side effects when closed multiple times, even though the documentation **encourages** writing `close()` idempotently.

The word *idempotent* in this context means: closing an already closed resource again produces no new meaningful state-changing operation. Do not confuse this with different resources having the same state or the first `close()` call being guaranteed to succeed.

A simple `Closeable` implementation example:

~~~java
final class IoResource implements Closeable {
    private boolean closed;

    @Override
    public void close() throws IOException {
        if (closed) {
            return;
        }
        closed = true;
        // Release owned resources.
    }
}
~~~

This snippet illustrates a **class member**; it requires importing `java.io.Closeable` and `java.io.IOException`, and is not yet a standalone program. Using a `closed` flag is a design choice; with real resources, consider whether closing is synchronized, thread-safe, and ensures proper handle release.

**Specifically:** `AutoCloseable` permitting non-idempotence does not mean you should intentionally call `close()` repeatedly. In real programs, managing resource **ownership** clearly and letting a single scope take responsibility for closing is less error-prone.

## 6. Both work with `try-with-resources`

The language requirement for resources in a `try-with-resources` header is that the variable's type is `AutoCloseable` or a subtype of it. Thus:

~~~java
try (Closeable io = openIoResource();
     AutoCloseable scope = openTaskScope()) {
    // Use both resources.
}
~~~

This is an **illustrative snippet**; initializer functions need to be defined and checked exceptions handled properly. `Closeable` needs no new methods to work with `try-with-resources` because it already **extends AutoCloseable**.

The `try-with-resources` rules are identical for both:

1. Header resources are initialized **from left to right**.
2. Upon completion, Java closes initialized resources **in reverse order**, here closing `scope` before `io`.
3. If an initializer fails, previously successfully initialized resources are still attempted to be closed.
4. If the `try` body throws and `close()` also throws, the `try` body error remains the primary exception, and the close error is attached to `getSuppressed()`.
5. If closing one resource fails, Java still attempts to close the other resources remaining in managed scope.
6. A resource evaluating to `null` does not have `close()` called on it, though using `null` inside the `try` body without checking can still cause a `NullPointerException`.

`try-with-resources` does not decide for you whether to use `AutoCloseable` or `Closeable`; it uses the **static type's `close()` contract**, and the runtime calls the actual method on the object. It does not automatically roll back transactions, recover I/O, or turn a failed operation into a success.

### Suppressed exceptions are not causes

~~~java
catch (Exception ex) {
    System.err.println("primary=" + ex.getMessage());
    for (Throwable extra : ex.getSuppressed()) {
        System.err.println("suppressed=" + extra.getMessage());
    }
}
~~~

This is a **snippet inside an error-handling block**, not a standalone program. `getSuppressed()` and `getCause()` are two different APIs. When a work error already exists, an error from `close()` is usually **suppressed** so it does not mask the original cause.

## 7. Complete Java program: both interfaces, static types, repeated close, suppressed errors

Create the file `src/main/java/demo/CloseableComparison.java`:

~~~java
package demo;

import java.io.Closeable;
import java.io.IOException;

public final class CloseableComparison {
    private CloseableComparison() {}

    static final class IoResource implements Closeable {
        private final String name;
        private boolean closed;

        IoResource(String name) {
            this.name = name;
        }

        @Override
        public void close() throws IOException {
            if (!closed) {
                closed = true;
                System.out.println("close:io:" + name);
            }
        }
    }

    static final class TaskScope implements AutoCloseable {
        private boolean closed;

        @Override
        public void close() {
            if (!closed) {
                closed = true;
                System.out.println("close:task");
            }
        }

        boolean isClosed() {
            return closed;
        }
    }

    static final class FailingCleanup implements AutoCloseable {
        @Override
        public void close() throws IOException {
            System.out.println("close:fail");
            throw new IOException("cleanup failed");
        }
    }

    static void useCloseable() throws IOException {
        try (Closeable resource = new IoResource("typed")) {
            System.out.println("body:io:" + resource.getClass().getSimpleName());
        }
    }

    static void useSpecificAutoCloseable() {
        try (TaskScope scope = new TaskScope()) {
            System.out.println("body:task:closed=" + scope.isClosed());
        }
    }

    static void useBroadAutoCloseable() throws Exception {
        try (AutoCloseable resource = new IoResource("widened")) {
            System.out.println("body:auto:" + resource.getClass().getSimpleName());
        }
    }

    static void showSuppressed() {
        try (FailingCleanup cleanup = new FailingCleanup()) {
            System.out.println("body:failure:" + cleanup.getClass().getSimpleName());
            throw new IllegalStateException("work failed");
        } catch (Exception ex) {
            System.out.println("primary:" + ex.getMessage());
            for (Throwable suppressed : ex.getSuppressed()) {
                System.out.println("suppressed:" + suppressed.getMessage());
            }
        }
    }

    public static void main(String[] args) throws Exception {
        useCloseable();
        useSpecificAutoCloseable();
        useBroadAutoCloseable();

        IoResource reusable = new IoResource("again");
        reusable.close();
        reusable.close();

        showSuppressed();
    }
}
~~~

From the directory containing `src/`, using a JDK supporting `--release 21`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/CloseableComparison.java
java -cp out demo.CloseableComparison
~~~

Exact stdout output:

~~~text
body:io:IoResource
close:io:typed
body:task:closed=false
close:task
body:auto:IoResource
close:io:widened
close:io:again
body:failure:FailingCleanup
close:fail
primary:work failed
suppressed:cleanup failed
~~~

### Explanation of each part

**`useCloseable()`:** `Closeable resource` has signature `close() throws IOException`, so the method only needs to declare `throws IOException` (since the `try` body has no other checked exceptions). It prints the actual class name `IoResource`, then automatically closes and prints `close:io:typed`.

**`useSpecificAutoCloseable()`:** `TaskScope` implements `AutoCloseable`, but `close()` **throws no checked exception**. `useSpecificAutoCloseable()` therefore needs no `throws`. The line `closed=false` shows the body ran before closing; upon leaving `try`, `close()` prints `close:task`.

**`useBroadAutoCloseable()`:** At runtime this is still an `IoResource`, but the variable is declared with type **`AutoCloseable`**. Because the visible signature is `close() throws Exception`, the method declares `throws Exception`. The actual object being a `Closeable` **does not automatically make the compiler narrow** the static-type contract.

**`reusable.close()` twice:** `IoResource` has a `closed` flag and prints `close:io:again` exactly **once**. That is how the example implements `Closeable`'s contract that calling close again has no effect.

**`showSuppressed()`:** the work throws `IllegalStateException("work failed")`; when Java attempts to close `FailingCleanup`, `close()` throws `IOException("cleanup failed")`. The output receives `primary:work failed` and `suppressed:cleanup failed`, without losing the work error. `FailingCleanup` is still an `AutoCloseable` even though its `close()` declares the narrow type `IOException`.

The program uses simulated resources so results are deterministic, requiring no network, files, external libraries, or system configuration.

## 8. Compile-error test: same object, different static type

Create a **separate file** `src/main/java/demo/InvalidNarrowThrows.java`, in the same package and alongside `CloseableComparison.java`:

~~~java
package demo;

import java.io.Closeable;
import java.io.IOException;

final class InvalidNarrowThrows {
    static void correctlyNarrow() throws IOException {
        try (Closeable resource = new CloseableComparison.IoResource("fine")) {
            resource.toString();
        }
    }

    static void incorrectlyNarrow() throws IOException {
        try (AutoCloseable resource = new CloseableComparison.IoResource("wide")) {
            resource.toString();
        }
    }
}
~~~

This is a **negative compile test**; `incorrectlyNarrow` intentionally fails to compile. Compile the valid program first, then compile the illustrative error file separately:

~~~sh
javac --release 21 -encoding UTF-8 -d out src/main/java/demo/CloseableComparison.java
javac --release 21 -encoding UTF-8 -cp out -d out src/main/java/demo/InvalidNarrowThrows.java
~~~

The expected result is that the second `javac` command returns a non-zero exit code; the core error message:

~~~text
error: unreported exception Exception; must be caught or declared to be thrown
~~~

The error is at the **implicit `close()` call** on the `AutoCloseable`-typed resource, not at `resource.toString()` or the `IoResource` constructor. File paths, line numbers, and the `^` caret position in diagnostics may vary.

**Valid fix:** if this is genuinely an I/O resource, change the declaration back to `Closeable resource` (and use the I/O contract); or have the method handle/declare `Exception` if it truly needs to accept a general `AutoCloseable`. Do not use unchecked casts merely to dodge declaring exceptions.

### Distinguishing compile errors from runtime errors

In this example, no `InvalidNarrowThrows` program is run: the compiler rejects it before generating bytecode because the checked-exception contract is incomplete. This differs from a `close()` actually throwing `IOException` while the program is running. Real runtime errors still need to be handled, logged, and/or intentionally rethrown.

## 9. Which interface should you choose in a project?

### 9.1. Prefer `Closeable` when the interface describes a data source/destination

For streams, readers, writers, or data source/destination abstractions needing release, `Closeable` has advantages:

- Clearly expresses **I/O semantics**.
- Restricts `close()`'s declared checked exception to `IOException`.
- Mandates that calling close again has no effect, reducing risk in calling code during duplicate cleanup.

Commonly used API examples: `InputStream`, `OutputStream`, `Reader`, and `Writer` implement `Closeable`. Use the appropriate API type directly instead of always widening variables to `AutoCloseable`.

### 9.2. Use `AutoCloseable` for resources that are not necessarily I/O streams

A session, a scoped lock-management object, or a transaction-bound resource may require an action upon exiting scope without being a "data source/destination". `AutoCloseable` expresses this general contract.

However, implementing `AutoCloseable` **does not automatically define** whether closing means commit, rollback, release lock, or cancel. Each API must publish the exact effect of `close()`. Some infrastructure APIs like JDBC have `AutoCloseable` resources because their lifecycle matters even though they are not identical to a simple stream.

### 9.3. For custom classes, narrow `close()`'s checked exception

If the close operation cannot raise a checked exception:

~~~java
final class Scope implements AutoCloseable {
    @Override
    public void close() {
        // Cleanup produces no checked exception.
    }
}
~~~

If a specific close error can occur, declare the exact type:

~~~java
final class FileLikeResource implements AutoCloseable {
    @Override
    public void close() throws IOException {
        // Closing may throw IOException.
    }
}
~~~

The two examples above are separate illustrative classes (requiring `import java.io.IOException` in the second example). The `AutoCloseable` Javadoc **recommends** that implementations declare specific exceptions or none if unnecessary, instead of keeping `throws Exception` needlessly.

If the resource is a genuine data source/destination, consider implementing `Closeable` instead of `AutoCloseable` to leverage the I/O and idempotence contract.

### 9.4. Do not misuse `InterruptedException` in `close()`

The `AutoCloseable` Javadoc strongly recommends **against** having `close()` throw `InterruptedException`: a close error can be suppressed when the `try` body already had a prior error, whereas `InterruptedException` has a special relationship with the thread's interrupt status. If a resource must cancel interruptible work, design an explicit contract and interrupt-preservation strategy rather than simply declaring `throws InterruptedException` on every `close()`.

## 10. Common mistakes and how to avoid them

| Misconception or mistake | Consequence | Correct practice |
| --- | --- | --- |
| "`Closeable` and `AutoCloseable` are unrelated interfaces" | Overlooking compatibility with `try-with-resources` | Remember `Closeable extends AutoCloseable` |
| "Every `AutoCloseable.close()` must have `throws Exception`" | API becomes overly broad and hard to use | Override `close()` with a specific checked type or throw no checked exception |
| "`AutoCloseable` guarantees closing twice is safe like `Closeable`" | Can repeat unintended side effects | Do not close redundantly; implementations should be idempotent if feasible |
| "`Closeable.close()` is allowed to throw any checked exception" | Violates the Java contract | Only declare `IOException` or a compatible checked subtype |
| "Only the runtime type determines which `throws` must be declared" | Compile error when the header variable has type `AutoCloseable` | Check the static type and `close()` signature at the usage site |
| "`try-with-resources` only accepts `Closeable`" | Overlooking custom non-I/O resources | It accepts any subtype of `AutoCloseable` |
| "A `close()` failure masks the `try` body error" | Easy to miss source and cleanup errors | Inspect the primary exception and `getSuppressed()` |
| "With `try-with-resources`, you can forget ownership" | Can close a resource another place still needs | Define clearly who opens, who uses, and who closes |
| "`close()` automatically rolls back or guarantees infallible cleanup" | Wrong assumptions about transactions/recoverability | Read the resource contract and handle exceptions explicitly |

## 11. Self-practice and answers

**Question 1.** A class `WriterResource implements Closeable` is passed to an `AutoCloseable` parameter. Why is passing it valid, and when calling `close()` via that parameter, which checked type must be considered?

**Answer:** Because `Closeable` is a subtype of `AutoCloseable`. With a parameter declared as `AutoCloseable`, the visible signature is `close() throws Exception`, so the caller must handle/declare `Exception` (unless another appropriate handling structure is used).

**Question 2.** `try (TaskScope s = new TaskScope())` uses a class whose `TaskScope.close()` declares no checked exception. Must the enclosing method declare `throws Exception`?

**Answer:** Not just because the resource implements `AutoCloseable`. The compiler uses the `TaskScope.close()` signature on static type `TaskScope`; if the `try` body and initializer also throw no other checked exceptions, `throws Exception` is not needed.

**Question 3.** An `AutoCloseable` implementation has side effects when `close()` is called twice; does that violate the interface contract?

**Answer:** Not necessarily; `AutoCloseable` does not require `close()` to be idempotent. However, Javadoc encourages implementers to make it idempotent and calling code should avoid unintended multiple closes.

**Question 4.** What does a `Closeable` implementation do if it is already closed and `close()` is called again?

**Answer:** By the `Closeable.close()` contract, calling it again when already closed **has no effect**. This is an important difference from `AutoCloseable`'s minimum requirement.

**Question 5.** The `try` body throws `IllegalStateException("work failed")`, and `close()` throws `IOException("cleanup failed")`. Which exception is thrown as primary?

**Answer:** The error from the `try` body is primary; the close error is attached to `getSuppressed()` on the primary exception, as demonstrated by the stdout of the runnable program.

**Question 6.** Does writing an API that accepts `Closeable` improve managing a JDBC connection or a general task scope in all cases?

**Answer:** No. The interface must reflect the resource's true nature and responsibility. `Closeable` is an I/O data source/destination contract; other resources may better fit `AutoCloseable` or a more specialized subtype.

## 12. End-of-lesson checklist

- [ ] Correctly distinguish packages, the `Closeable extends AutoCloseable` relationship, and `close()` signatures.
- [ ] Choose interfaces by **resource semantics**, not to evade checked exceptions.
- [ ] For concretely typed resources, check exactly which exception `close()` declares; do not assume every `AutoCloseable` must `throws Exception`.
- [ ] Do not confuse `Closeable`'s **idempotence contract** with `AutoCloseable`'s (non-mandatory) recommendation.
- [ ] Use `try-with-resources` for automatic closing and inspect `getSuppressed()` when cleanup also fails.
- [ ] Assign resource ownership clearly; avoid returning already closed resources or closing twice unintentionally.
- [ ] Test normal paths, work errors, and close errors.
- [ ] Compile Java 21 with `javac --release 21 -Xlint:all` and verify stdout, keeping intentional compile-error files separate from valid programs.

**Official sources, still applicable:**

- [AutoCloseable — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/AutoCloseable.html): `close() throws Exception`, recommendation to declare specific exceptions, and idempotence difference.
- [Closeable — Java SE 21 API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Closeable.html): `extends AutoCloseable`, `close() throws IOException`, closing again has no effect.
- [Java Language Specification SE 21 §14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se21/html/jls-14.html#jls-14.20.3): `AutoCloseable` subtype requirement, close order, and suppressed exceptions.

The examples use Java APIs and rules still supported today; do not treat legacy knowledge as the recommended implementation approach.
