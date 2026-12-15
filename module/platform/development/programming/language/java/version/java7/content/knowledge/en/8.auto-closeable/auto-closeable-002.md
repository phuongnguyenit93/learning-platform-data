# Java 7 — AutoCloseable: The close Contract and Choosing Declared Exceptions

## 1. Key takeaways to master

**`AutoCloseable`** is an interface in `java.lang` with a single method:

```java
public interface AutoCloseable {
    void close() throws Exception;
}
```

This is a **shortened signature** for learning the API contract, not a request to redeclare the JDK's built-in interface. This interface appeared alongside **try-with-resources** in Java 7 and continues to be used in Java 17+ and newer versions. An object implementing `AutoCloseable` can be placed in the parentheses of `try (...)`; upon leaving the block, Java will automatically attempt to call `close()`.

The decisive point in this lesson is: **`throws Exception` on the root interface does not force every implementation to declare `Exception`.** When overriding the method, a subclass or subinterface can **narrow** the checked exception type, or **declare no checked exception at all**.

Three typical contract styles:

```java
// 1) Can declare general Exception: valid but less specific.
final class BroadResource implements AutoCloseable {
    @Override
    public void close() throws Exception {
        // Cleanup may report a checked exception.
    }
}

// 2) Narrowed to IOException: valid and more specific.
final class IoResource implements AutoCloseable {
    @Override
    public void close() throws java.io.IOException {
        // I/O-related cleanup.
    }
}

// 3) No checked exception: valid.
final class QuietResource implements AutoCloseable {
    @Override
    public void close() {
        // Cleanup needs no checked exception declaration.
    }
}
```

The three standalone class declarations above are **valid illustrative code** when placed in an appropriate Java file; there is no `main` method. How you declare `throws` directly affects the **caller API**, **compile-time checked exception checking**, and **how try-with-resources is used**. Do not choose an exception type merely for the class author's convenience; base it on actual failure modes and the meaning of the close operation.

## 2. What does the `AutoCloseable.close()` contract actually promise?

An `AutoCloseable` implementation must clearly define:

1. **Which responsibility does it close or release?** For example, releasing a file handle, socket, database connection, lock scope, buffer, or an owned session.
2. **What state is the object in after closing?** Are business methods still allowed to be called? May `close()` be called again?
3. **When closing fails, which errors may arise?** Does a checked error need to be reported for the caller to handle/log, or is that state managed under another policy?
4. **What if the try body also fails?** Java keeps the primary exception and typically attaches the exception from `close()` as *suppressed*; the implementation should avoid destroying additional diagnostic information.
5. **Who owns the lifecycle?** If a method borrows a caller's resource, it does not automatically have permission to close it. Placing it in TWR means that block **takes responsibility for closing** the object upon exit.

One thing **not guaranteed merely by implementing `AutoCloseable`**: that `close()` automatically succeeds, that close is called exactly once over the entire lifecycle, or that closing is safe when accessed concurrently by multiple threads. Those details depend on the implementation's contract.

**`AutoCloseable.close() throws Exception` is the interface's broadest allowance** for checked exceptions. It does not mean the runtime will automatically create an `Exception`, nor does it mean an implementation must throw an error.

## 3. Comparing `AutoCloseable` and `java.io.Closeable`

`Closeable` is an interface in `java.io` that extends `AutoCloseable` and **narrows** the close signature to:

```java
public interface Closeable extends AutoCloseable {
    @Override
    void close() throws IOException;
}
```

This is also a **conceptual signature** of the standard API; in real code, use `java.io.Closeable` and `java.io.IOException` instead of redefining them.

| Criterion | `AutoCloseable` | `Closeable` |
| --- | --- | --- |
| Package | `java.lang` | `java.io` |
| Type relationship | Base interface for TWR | **Extends AutoCloseable** |
| `close` signature | `void close() throws Exception` | `void close() throws IOException` |
| Domain of use | Resources with a general lifecycle, not necessarily I/O | Resources following an I/O-style close contract |
| Allowed checked exceptions when overriding | May keep `Exception`, narrow, or omit | May keep `IOException`, narrow, or omit; cannot widen to `Exception` |
| Multiple closes | Interface does not require `close()` to be idempotent | `Closeable.close()` contract requires calling on an already closed resource to have no effect |
| Usable in `try (...)`? | Yes | Yes, as a subtype of `AutoCloseable` |

**Two distinct points to avoid confusing:**

- A class implementing `Closeable` **is automatically also** an `AutoCloseable`. Not every `AutoCloseable` is a `Closeable`.
- `throws IOException` is a more specific error type than `throws Exception`. Choosing `Closeable` just to satisfy the compiler easily is unjustified if close errors do not actually belong to the I/O domain. In that case, keep `AutoCloseable` and use a domain-appropriate checked exception, or declare no checked exception if cleanup does not need one.

Current examples: `InputStream`, `Reader`, and many I/O classes implement `Closeable`; non-I/O resource types like certain handles or transaction scopes may only implement `AutoCloseable`. Read the specific class's contract to know what `close()` can throw.

## 4. Java overriding rules: checked exceptions can only be narrowed

Java checks method signatures when overriding. If the parent method declares the checked exception `Exception`, the child method can declare the same type, a subtype, multiple compatible subtypes, or no checked exception. Conversely, **you cannot add a checked exception broader than the inherited contract**.

### 4.1. Valid examples

```java
class FileLease implements AutoCloseable {
    @Override
    public void close() throws java.io.IOException {
        // ...
    }
}

class NoThrowLease implements AutoCloseable {
    @Override
    public void close() {
        // ...
    }
}

class DatabaseLease implements AutoCloseable {
    @Override
    public void close() throws java.sql.SQLException {
        // ...
    }
}

class StrictReader implements java.io.Closeable {
    @Override
    public void close() throws java.io.IOException {
        // ...
    }
}
```

The classes in this code block are **illustrative**, without `main`. `IOException` and `SQLException` are both subtypes of `Exception`, so they are valid when overriding `AutoCloseable.close()`. `StrictReader.close()` fits within the `IOException` limit declared by `Closeable`.

### 4.2. Compile-time invalid examples

```java
class WrongReader implements java.io.Closeable {
    @Override
    public void close() throws Exception {
        // Wrong: Exception is broader than Closeable.close()'s IOException.
    }
}
```

The block above **intentionally does not compile**: a class implementing `Closeable` cannot widen its checked exception to `Exception`. Similarly, `close() throws SQLException` is invalid when overriding `Closeable.close()` because `SQLException` is not a subtype of `IOException`.

```java
class WrongSignature implements AutoCloseable {
    // Wrong: close(int) is an overload, not an override of close().
    public void close(int reason) { }
}
```

The block above is also intentionally wrong: it is missing the zero-argument `public void close()` method. In addition, a method implementing an interface must have **`public`** access; you cannot arbitrarily reduce it to package-private or `private`.

**Unchecked exceptions** (like `RuntimeException`) do not follow checked-throws constraints in the same way. An implementation can still throw unchecked errors during close; that does not mean you should turn every cleanup error into an unchecked exception to evade the contract. Choose errors based on meaning, recoverability, and handling boundaries.

## 5. The declared type of the resource variable determines which exceptions must be handled

This is a frequent surprise: the compiler looks at the **static type of the resource variable** inside `try (...)`, not just the constructor of the created object.

### 5.1. Using a concrete type whose `close()` declares no checked exception

```java
static void useQuietResource() {
    try (QuietResource resource = new QuietResource()) {
        System.out.println("work");
    }
}
```

This is an **illustrative method** placed inside a class containing `QuietResource` as in Section 1. Because the static type `QuietResource` has a `close()` declaring no checked exceptions, the caller **does not have to add `throws Exception` just to call close**. If other calls inside the try body throw no checked exceptions, no catch is required.

### 5.2. Using the `AutoCloseable` type activates the broad contract

```java
static void useBroadReference() throws Exception {
    try (AutoCloseable resource = new QuietResource()) {
        System.out.println("work");
    }
}
```

Although the actual object is `QuietResource` whose close declares no checked error, **the static type here is `AutoCloseable`**. Because `AutoCloseable.close()`'s signature allows `throws Exception`, the compiler must account for the possibility of close throwing checked `Exception`. Hence the method declares `throws Exception` or must catch appropriately.

The following example **intentionally does not compile**:

```java
static void missingThrows() {
    try (AutoCloseable resource = new QuietResource()) {
        System.out.println("work");
    }
    // Wrong: did not catch/declare Exception possibly from AutoCloseable.close().
}
```

**Choose a declared type that fits the contract** whenever possible: `QuietResource` if the caller needs the concrete resource type, or a specialized interface whose `close()` declares an appropriately narrow throws clause. However, do not leak an implementation class just to avoid `throws Exception`; designing an abstraction with a clear contract is usually better.

### 5.3. `var` and existing variables

With JDK 17+, you can use:

```java
try (var resource = new QuietResource()) {
    System.out.println("work");
}
```

Because `var` in local variable declaration is inferred as `QuietResource`, the compiler uses the specific `close()` contract of that type. `var` was introduced in Java 10; **it was not available in Java 7**.

Since Java 9, TWR also allows referencing a resource variable **already declared outside and final/effectively final**:

```java
QuietResource existing = new QuietResource();

try (existing) {
    System.out.println("work");
}
```

This illustrative block uses Java 9+ syntax; the variable existing outside does not change the rule that TWR will close the resource after use. Do not add a manual `close()` in a `finally` block for the same resource.

## 6. Choosing a sensible checked exception for `close()`

### 6.1. When should `IOException` be declared?

For resources that truly perform I/O (such as streams, file writers, or connections whose close/flush operation can fail), `IOException` can be a sensible contract. Implementations of `Closeable` come with that exception type. Callers can catch `IOException` or declare `throws IOException`.

**Note:** closing a writer may perform a flush and report an error. Therefore, do not treat close errors as an "unimportant detail" in every case; if work returned successfully yet closing failed, data may not have been written as intended.

### 6.2. When should a domain-specific checked exception be used?

A non-I/O resource, such as a transaction handle or business-resource manager, may have cleanup failures suited to a different checked exception. In that case, `AutoCloseable.close() throws SQLException` or a domain-specific exception may be appropriate.

```java
interface DatabaseSession extends AutoCloseable {
    void execute() throws java.sql.SQLException;

    @Override
    void close() throws java.sql.SQLException;
}
```

This is a **valid illustrative interface** demonstrating the contract, not an implementation. Callers using TWR on `DatabaseSession` know they need to handle `SQLException`, rather than an overly broad `Exception`. Whether `close()` means rollback, return-to-pool, disconnect, or commit **must be specified separately**: `AutoCloseable` does not define transactional behavior itself.

### 6.3. When should no checked exception be declared?

If cleanup contractually has no checked errors that the caller needs to handle, declaring `close()` without `throws` keeps the API simpler. For example, a scope guard restoring local state or an object merely emitting a release signal with no I/O operations can be implemented this way.

**This does not mean "close will never throw an error".** Unchecked errors can still occur, and serious bugs cannot be solved by catching broadly and ignoring them. Design reliable cleanup, test multiple exit paths, and document failure behavior appropriately.

### 6.4. Why shouldn't implementation classes default to `throws Exception`?

`throws Exception` is valid because it matches the `AutoCloseable` interface, but it can force callers to:

- declare an overly broad `throws Exception`;
- write `catch (Exception ex)` lumping unrelated error types together;
- struggle to distinguish cleanup errors from business errors during reviews and tests;
- widen the abstraction's error surface without adding meaningful information.

Therefore, in APIs you control, **narrow throws when the error model allows**. Do not force an exception into an inaccurate checked type merely for a shorter signature.

## 7. Complete Java 17+ program: three close contract styles

The example below simultaneously illustrates:

1. `close()` declaring no checked exception;
2. `Closeable.close() throws IOException`;
3. `AutoCloseable.close() throws Exception`;
4. the behavior when **both body and close fail**: the close exception is stored as *suppressed* on the primary error.

For stable stdout, the example intentionally creates errors in code instead of depending on files, databases, or networks.

Create the file **`CloseContractDemo.java`**:

```java
import java.io.Closeable;
import java.io.IOException;

public class CloseContractDemo {
    static final class QuietResource implements AutoCloseable {
        String read() {
            return "ready";
        }

        @Override
        public void close() {
            System.out.println("quiet close");
        }
    }

    static final class IoResource implements Closeable {
        @Override
        public void close() throws IOException {
            System.out.println("io close");
            throw new IOException("flush failed");
        }
    }

    static final class GenericResource implements AutoCloseable {
        @Override
        public void close() throws Exception {
            System.out.println("generic close");
            throw new Exception("generic failure");
        }
    }

    static String quiet() {
        try (QuietResource resource = new QuietResource()) {
            System.out.println("quiet work");
            return resource.read();
        }
    }

    static String io() {
        try (IoResource resource = new IoResource()) {
            System.out.println("io work");
            return "pending";
        } catch (IOException ex) {
            return "io caught: " + ex.getMessage();
        }
    }

    static String generic() {
        try (GenericResource resource = new GenericResource()) {
            System.out.println("generic work");
            return "pending";
        } catch (Exception ex) {
            return "generic caught: " + ex.getMessage();
        }
    }

    static void suppressed() {
        try (IoResource resource = new IoResource()) {
            System.out.println("throw body");
            throw new IllegalStateException("body error");
        } catch (IllegalStateException ex) {
            System.out.println("primary: " + ex.getMessage());
            for (Throwable extra : ex.getSuppressed()) {
                System.out.println("suppressed: " + extra.getMessage());
            }
        } catch (IOException ex) {
            System.out.println("unexpected: " + ex.getMessage());
        }
    }

    public static void main(String[] args) {
        System.out.println("quiet result: " + quiet());
        System.out.println(io());
        System.out.println(generic());
        suppressed();
    }
}
```

Compile/run on JDK 17 or newer:

```bash
javac --release 17 CloseContractDemo.java
java CloseContractDemo
```

**Exact stdout:**

```text
quiet work
quiet close
quiet result: ready
io work
io close
io caught: flush failed
generic work
generic close
generic caught: generic failure
throw body
io close
primary: body error
suppressed: flush failed
```

### Explaining the output by each resource's contract

**`QuietResource`:** `quiet()` invokes TWR on the concrete type `QuietResource`; the try body prints `quiet work` and prepares to return `"ready"`. Before the return completes, TWR calls `close()`, printing `quiet close`. Since close throws no error, the return succeeds and `main` prints `quiet result: ready`. The signature of `quiet()` needs no `throws Exception`.

**`IoResource`:** `io()` encounters `return "pending"` inside the try body. TWR still calls `close()`, prints `io close`, and throws `IOException("flush failed")`. The close error **cancels the pending return** and is caught by `catch (IOException)`. Hence the returned result is `"io caught: flush failed"`, not `"pending"`. The `io()` method does not need to declare `throws IOException` because it handled the error.

**`GenericResource`:** the implementation's `close()` declares `throws Exception`. `generic()` is forced to catch `Exception` or declare `throws Exception`; the example intentionally catches it and returns an illustrative string. This is why real APIs should consider more specific exceptions.

**`suppressed()`:** the try body explicitly throws `IllegalStateException("body error")`. TWR still calls `IoResource.close()`, which throws `IOException("flush failed")`. Java keeps `IllegalStateException` as the **primary** exception, attaches `IOException` to `ex.getSuppressed()`, and catches the primary exception; it does not turn the close failure into the primary exception in this case.

In real projects, do not arbitrarily turn I/O errors into strings and return them as in this demo. Here the methods return strings to help learners trace the exception path. Business code should have proper retry, error response, logging, and rollback policies.

## 8. How does `close()` in TWR relate to `catch`, `finally`, and `return`?

Conceptually, a TWR statement follows this order:

```text
resource initializer(s)
         |
         v
body of try
         |
         v
auto-close acquired resources
         |
         +-- if exception -> matching catch (if any)
         |
         v
finally (if present)
         |
         v
normal exit / return / exception propagation
```

Opened resources are closed in **reverse order of initialization**. If initializing the second resource fails, Java still attempts to close the first resource that succeeded.

**A `return` in the try body does not skip close.** The return value is evaluated, but only completes after the closing process. If close throws a checked exception, a pending `return` can be aborted and the exception is caught or propagated outward. This applies whether `close()` declares `IOException` or `Exception`.

**`catch` receives exceptions from initialization, the try body, or close.** If you `catch (IOException)` in a TWR, do not assume the `IOException` definitely came from a read/write inside the body. An open error or close error can also lead to the catch block.

**`finally` runs after attempting to close resources** and after `catch` if a matching catch executed. There is no need to call `resource.close()` again in `finally`. A `return` inside `finally` is a dangerous design flaw because it can overwrite a pending return or exception, losing diagnostics.

## 9. Primary exceptions, `suppressed`, and the responsibility of `close()`

A key benefit of TWR is **preserving the more important error** if both using and closing a resource fail.

- **No body error, close fails:** the close exception becomes the primary error and may propagate to the caller.
- **Body throws error E, close throws F:** E remains primary; F is normally added to `E.getSuppressed()`.
- **Multiple resources fail on close:** Java attempts to close in reverse order; once a primary exists, close errors are suppressed in corresponding order. If there was no body error, the first close error can become primary and later close errors become suppressed.
- **Outer `catch` on the same TWR:** catch runs **after** the auto-close phase. If E is currently primary, catch matches against E; it does not switch to matching F just because F is suppressed.

Illustrative code requiring `openResource()` and appropriate helper methods inside a method:

```java
try (AutoCloseable resource = openResource()) {
    performWork();
} catch (Exception ex) {
    System.err.println("Primary: " + ex);
    for (Throwable closeFailure : ex.getSuppressed()) {
        System.err.println("Suppressed: " + closeFailure);
    }
}
```

Notice that `catch (Exception)` in this example is **broad** because the resource variable has type `AutoCloseable`. In real business code, declare concrete resource/exception types to avoid a broad catch masking errors without a clear handling policy. At the same time, do not log only `ex.getMessage()` and drop stack traces/causes/suppressed exceptions; prefer logging APIs that accept the full `Throwable` at responsible handling boundaries.

### 9.1. Why shouldn't `close()` throw `InterruptedException`?

The Javadoc of `AutoCloseable` **strongly advises against declaring or throwing `InterruptedException` from `close()`**. The reason is that `InterruptedException` usually carries thread interruption semantics; when TWR already has a primary error, the close error can be suppressed, making interrupt handling hard to get right or causing unpredictable states.

If cleanup involves interruptible operations, design interruption/cleanup policies carefully according to the application's concurrency contract rather than treating `InterruptedException` as a default close error. Do not swallow interruption just to "keep close free of throws"; if actually handling interrupted state, consider the current layer's role, the interrupt flag, and recovery options.

### 9.2. When should `getSuppressed()` be inspected?

In failures where both the body and close throw exceptions, looking only at `getCause()` or the primary's message may not reveal the close failure. Logging the full `Throwable` typically preserves this information. In tests, you can check specifically:

```java
try (IoResource resource = new IoResource()) {
    throw new IllegalStateException("body");
} catch (IllegalStateException ex) {
    assert ex.getSuppressed().length == 1;
    assert ex.getSuppressed()[0] instanceof java.io.IOException;
}
```

This is an **illustrative snippet inside the same class containing `IoResource`**; when using `assert`, you must enable `-ea` to verify at runtime. Projects can use testing tools like JUnit instead of `assert`; the assertions above reflect the exact purpose of suppression.

## 10. Idempotence, lifecycle management, and cleanup errors

**Idempotent close** means calling close again after a resource is already closed produces no further effect. However, do not deduce that every `AutoCloseable` implementation guarantees this.

- The `AutoCloseable` contract encourages implementations to make repeated close safe, but **does not require `close()` to be idempotent**.
- The `Closeable.close()` contract has a stronger requirement: if the stream/resource is already closed, calling close again has no effect.
- For resources you design, **document clearly** whether repeated closes are permitted, the state after a close failure, and who is responsible for closing. If using non-idempotent "scope guard" types, avoid inadvertently closing twice.
- Do not take TWR usage as proof that a resource is safe when accessed or closed concurrently by multiple threads. Thread safety is a separate contract.

**Do not write `finally { resource.close(); }` for the same resource already in TWR.** Doing so can make close run twice, causing errors or unintended side effects. Resource cleanup should have one primary owner.

### 10.1. Choosing the level of guarantee for close

A good close method typically:

1. minimizes unrelated side effects;
2. attempts to release the resources it truly owns;
3. describes postconditions upon success/failure;
4. uses a meaningful exception when postconditions cannot be guaranteed;
5. does not accidentally alter the stack trace/cause of an existing error;
6. considers how to test both successful and failed close paths.

**Not every cleanup is an "infallible" operation.** For example, flushing when closing a writer, design-specific commit/rollback tied to close, or returning a connection to a pool can all have their own errors. Before committing to a `close()` without checked exceptions, make sure it is a sound API promise.

## 11. Choosing `AutoCloseable`, `Closeable`, or a specialized interface

### 11.1. I/O resource with `IOException`-style close errors

```java
interface DocumentSource extends java.io.Closeable {
    String nextLine() throws java.io.IOException;

    @Override
    void close() throws java.io.IOException;
}
```

This illustrative interface fits when closing belongs to the I/O domain. In practice, if merely reading lines, standard classes like `BufferedReader` can be used instead of creating a new abstraction. The goal is to show that every client knows `IOException` is the checked exception group to handle.

### 11.2. Non-I/O domain resource

```java
interface JobLease extends AutoCloseable {
    void execute() throws JobException;

    @Override
    void close() throws JobException;
}

final class JobException extends Exception {
    JobException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

These declarations are **illustrative**; concrete implementations and error policies belong to the project. Because `JobException extends Exception`, the signature `close() throws JobException` is a valid override of `AutoCloseable.close()`. If callers only use `JobLease`, the compiler lets them declare `throws JobException` instead of an undifferentiated `Exception`.

Only create custom checked exceptions when meaningful: the caller needs to recover or make decisions based on that error type. If the abstraction needs no checked failure, you can declare `void close()`. Avoid designing an entire exception hierarchy just to embellish an example.

### 11.3. Resource with no checked close failure

```java
interface ScopeHandle extends AutoCloseable {
    @Override
    void close();
}
```

Only make this commitment if the cleanup behavior is contractually reliable enough. It allows using try-with-resources **without catching/declaring Exception just for close**, even when the variable is declared as `ScopeHandle`. Using `AutoCloseable` directly in the caller's signature loses the compile-time narrow-throws benefit.

### 11.4. When to keep `Exception`?

If an API accepts an external `AutoCloseable` without knowing the close failure type, declaring or handling `Exception` may be unavoidable:

```java
static void withResource(AutoCloseable resource) throws Exception {
    try (resource) {
        System.out.println("using externally provided resource");
    }
}
```

This is a **Java 9+ illustrative method**. `resource` is a parameter reused inside the TWR parentheses (resource variable syntax). The method must handle/declare `Exception` because the accepted `AutoCloseable` type is very broad. You must also specify **ownership**: this call will close the caller's resource. Do not write such a utility if the caller still needs to use the resource after the function returns, unless the ownership-transfer contract is crystal clear.

## 12. Testing close contracts instead of just checking the happy path

For a custom-designed resource, test at least:

| Scenario | What to verify |
| --- | --- |
| Created and used successfully, close succeeds | Resource is closed and postconditions hold. |
| Body has `return` | Close is still called before the caller receives the result. |
| Body throws error, close succeeds | Body error is preserved. |
| Body succeeds, close throws checked error | Caller receives or catches the type published in the close signature. |
| Body throws E and close throws F | E is primary; F is in `getSuppressed()` if TWR handles it normally. |
| Two resources | Closed in reverse creation order; still attempts to close remaining resource when one close fails. |
| Second resource initialization fails | First resource is closed before the exception propagates out. |
| Calling close again | Matches the published idempotency contract. |
| State after failed close | Does not leave resource in a dangerous state while caller thinks it is released; reports/logs error appropriately. |
| Different static types | Using method's `throws` signature accurately reflects the declared resource type. |

Test exception types and cause/suppressed, not just message matching. For code run in CI, compile at the target JDK's `--release` level to catch unintended dependencies on newer APIs/syntax.

## 13. Common design and reasoning mistakes

**Mistake 1 — "Implementing AutoCloseable means close must throw Exception."** False. Implementations are permitted to narrow or declare no checked exception.

**Mistake 2 — "To use try-with-resources you must implement Closeable."** False. The resource only needs to be a subtype of `AutoCloseable`; `Closeable` is a specialized subtype.

**Mistake 3 — "Closeable can throw SQLException because SQLException is an Exception."** False. `Closeable.close` only allows `IOException` or a compatible checked subtype; `SQLException` is not a subtype of `IOException`.

**Mistake 4 — "If the runtime object's close throws nothing, an AutoCloseable variable needs no Exception handling."** False. The compiler relies on the static type of the resource, not just the instantiated class.

**Mistake 5 — "A return in try prevents close from throwing an exception."** False. Auto-close occurs before the return completes; a close error can abort the return.

**Mistake 6 — "A close error while the body fails overwrites the body error."** Normal TWR preserves the body error as primary and attaches the close error as suppressed; this is a major improvement.

**Mistake 7 — "Adding close() in finally is safer."** No. For the same resource managed by TWR, that is a duplicate close and can cause unnecessary errors.

**Mistake 8 — "AutoCloseable.close() is always idempotent."** False. That is not a general guarantee of the interface; read the specific resource type's contract.

**Mistake 9 — "Making every close throw Exception keeps the API flexible."** It can force callers to catch/declare overly broad errors and obscure root causes. Design exceptions based on the real error domain.

**Mistake 10 — "InterruptedException in close can just be ignored for simplicity."** Not recommended. Javadoc advises avoiding `InterruptedException` as a close error type; if cleanup can be interrupted, design interrupt handling per your concurrency policy.

**Mistake 11 — "Closing a resource means committing successfully."** Not true for `AutoCloseable` in general; commit/rollback and business outcomes must be defined by the specific resource type.

**Mistake 12 — "Just catching Exception around every TWR is safe."** No. Broad catches can hide bugs or swallow non-recoverable errors. Prefer specific checked types, logging the full `Throwable`, and clear policies at handling boundaries.

## 14. Process for choosing exceptions for a new class

1. **List what close actually does:** flush, release, rollback, unlock, return-to-pool, dispose...
2. **Identify cleanup errors the caller must see:** is it I/O (`IOException`), SQL (`SQLException`), a structured domain error, or no checked exception?
3. **Choose interface and signature:** `Closeable` if conforming to the I/O contract; `AutoCloseable` if the lifecycle is broader; if the API needs it, create a specialized interface with `close() throws SpecificException`.
4. **Do not widen throws unjustifiably:** when overriding, only keep or narrow checked exceptions relative to the parent method.
5. **Check impact on callers:** what does `try (SpecificResource r = ...)` need to declare/catch? If only `AutoCloseable` is visible, does `Exception` have to be declared?
6. **Define ownership and postconditions:** who closes, can it be closed multiple times, what is the state after a close failure?
7. **Write tests for failed close:** covering body success, body failure, pending return, multiple resources, and suppressed exceptions.
8. **Use TWR consistently:** do not close again in `finally`; do not accidentally mask the primary error with a new exception that drops the cause.
9. **Ensure error types carry sufficient info:** preserve cause/suppressed when wrapping, log the full `Throwable` at responsible layers, avoid redundant duplicate logging.
10. **Compile on the target JDK:** Java 7 TWR/`AutoCloseable` knowledge still applies, but there is no need to use an outdated JDK 7 to test modern implementations.

## 15. Self-check questions

**1.** Which checked exception does the `AutoCloseable.close()` interface declare? — **`Exception`**. Implementations may declare a narrower checked exception or none.

**2.** How is `Closeable.close()` declared differently? — It narrows to **`IOException`** and has a stronger repeated-close contract.

**3.** Can a class `LocalScope implements AutoCloseable` override `public void close()` without `throws`? — **Yes**, and callers using the `LocalScope` type do not have to handle a checked close exception just for being `AutoCloseable`.

**4.** Is `java.io.Closeable.close() throws Exception` valid in an implementation? — **No**, because it widens checked throws beyond `IOException`.

**5.** Does `try (AutoCloseable r = new QuietResource())` require handling `Exception`? — **Yes under static type checking**, even though `QuietResource.close()` declares no checked exception.

**6.** Does `try (QuietResource r = new QuietResource())` automatically require `throws Exception`? — **No**, unless other operations inside `try` require handling a checked exception.

**7.** If both body and close throw errors, which error is primary? — In standard TWR, the body error is primary, and the close error is **suppressed**.

**8.** Does TWR automatically call close when encountering `return`? — **Yes**; the return only completes after closing, unless replaced by an error or other behavior.

**9.** Should a business class whose close throws `SQLException` implement `Closeable` or `AutoCloseable`? — **`AutoCloseable`** or a specialized abstraction extending it; `SQLException` is not allowed as a checked throws on `Closeable.close()`.

**10.** Why not choose `throws Exception` for every resource? — Because it forces API callers into broad error handling and reduces the ability to express domain failures accurately.

**11.** From implementing `AutoCloseable`, can we deduce that `close()` is thread-safe and idempotent? — **No**; you must read the implementation's specific contract.

**12.** Should you manually write `finally { resource.close(); }` when already using `try (resource)`? — **No** for the same lifecycle; TWR already handles closing.

## Official reference documentation

- [Java SE 17 API — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close() throws Exception` signature, idempotency, and `InterruptedException` note.
- [Java SE 17 API — Closeable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Closeable.html): inheritance relationship with `AutoCloseable`, `close() throws IOException`, and closing again.
- [Java Language Specification 17 §8.4.8.3 — Requirements in Overriding and Hiding](https://docs.oracle.com/javase/specs/jls/se17/html/jls-8.html#jls-8.4.8.3): checked exceptions when overriding methods.
- [Java Language Specification 17 §14.20.3 — try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): auto-close mechanism, suppressed exceptions, processing order.
- [Java SE 17 API — Throwable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Throwable.html): `getCause()` and `getSuppressed()`.

**Remember:** `AutoCloseable.close()` permits **`throws Exception`**, without forcing implementations to use that broad level. Choose a **specific checked exception** (or none when appropriate), understand that the **static type of the resource** determines `throws` handling requirements, and let **try-with-resources** manage closing and suppression consistently.
