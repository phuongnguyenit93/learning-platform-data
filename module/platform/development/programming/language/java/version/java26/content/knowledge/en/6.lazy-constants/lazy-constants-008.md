# Error State, Null, and Recursion Under the Java 27 Specification

In Java 27, `java.lang.LazyConstant<T>` has four distinct states when calling `get()`: uninitialized, computing, initialized, and error state. If the computing function returns a non-`null` value, the constant is initialized and all subsequent `get()` calls return the same content. If the computing function throws an unchecked exception, returns `null`, or recursively calls the same lazy constant being initialized, the constant transitions to the error state. The error state is terminal: the computing function is not invoked again and subsequent `get()` calls throw `NoSuchElementException`.

This is the contract of **Lazy Constants (Third Preview)** in JDK 27, JEP 531. The API remains preview, not a stable Java SE feature. This lesson focuses on error, null, and recursion rules in Java 27; JDK 27 must be used with preview enabled at both compile time and runtime. [JEP 531](https://openjdk.org/jeps/531) · [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) · [Java 27 `LazyConstant` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html) · [Lazy Constants — Java 27 Core Libraries](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html).

## 1. Lifecycle and States of a Lazy Constant

`LazyConstant.of(Supplier<? extends T>)` creates a holder with no content yet. The `Supplier` function is invoked only upon the first `get()` call. Once computation succeeds, the content cannot change; the JVM may optimize subsequent reads as it would for a constant.

Immutability here applies to **the binding between the lazy constant and the held object**: the object cannot be swapped after initialization. That object itself may still be mutable, such as an `ArrayList`; modifying elements of the object does not revert the lazy constant back to the uninitialized state.

| State | What Happens | Behavior of `get()` |
|---|---|---|
| **Uninitialized** | Supplier has not been called; no content yet. | First call begins computation. |
| **Computing** | One thread is chosen to run the supplier. Competing threads wait for the result. | The computing thread executes the supplier; other threads wait until it succeeds or fails. |
| **Initialized** | Supplier returned a non-`null` value; content becomes immutable. | Returns the same initialized content without calling the supplier again. |
| **Error** | Supplier threw an unchecked exception, returned `null`, or a recursive call was detected. | The failing call throws `NoSuchElementException` with a cause; subsequent calls continue throwing `NoSuchElementException` without recomputing. |

The state transitions can be visualized as follows:

```text
             first get()
  Uninitialized ----------------> Computing
                                      |
                   +------------------+------------------+
                   |                                     |
             returns non-null                unchecked exception / null /
                   |                         recursive invocation
                   v                                     v
              Initialized                            Error state
                   |                                     |
             later get(): value              later get(): NoSuchElementException
```

A critical distinction is that the error state is not the same as the uninitialized state. A constant in the uninitialized state can still begin its first computation. A constant already in the error state will not retry the supplier, even if the original root cause of the failure may have gone away.

## 2. Supplier Throws an Unchecked Exception: Failure Is Remembered

The supplier has type `Supplier<? extends T>`, so its `get()` method does not declare checked exceptions. Failures handled by this contract are unchecked exceptions, including `RuntimeException` and `Error`.

When the supplier throws an unchecked exception:

1. The lazy constant is not initialized with content.
2. The lazy constant transitions to the error state.
3. The `LazyConstant.get()` call that caused the failure throws `NoSuchElementException`; the original unchecked exception is set as its `cause`.
4. All subsequent `get()` calls continue to throw `NoSuchElementException`, without invoking the supplier again. Exceptions on later calls have no cause; the message contains the class name of the original unchecked exception.

Example:

```java
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;
import java.lang.LazyConstant;

public class LazyFailureExample {
    public static void main(String[] args) {
        AtomicInteger attempts = new AtomicInteger();

        LazyConstant<String> config = LazyConstant.of(() -> {
            attempts.incrementAndGet();
            throw new IllegalStateException("configuration service unavailable");
        });

        for (int i = 1; i <= 2; i++) {
            try {
                config.get();
            } catch (NoSuchElementException ex) {
                System.out.println("Call " + i + ": " + ex.getClass().getSimpleName());
                System.out.println("Cause: " + ex.getCause());
            }
        }

        System.out.println("Supplier attempts: " + attempts.get());
    }
}
```

Key expected results:

- The first call throws `NoSuchElementException` whose cause is `IllegalStateException` with the original error message.
- The second call also throws `NoSuchElementException`, but with no cause, and the supplier does not run again.
- `attempts` is `1`, not `2`.

Do not catch `IllegalStateException` directly on the caller side expecting it to emerge directly from `config.get()`: Java 27 wraps computation failures into `NoSuchElementException` and preserves the original exception in `getCause()`. If you need to log the root cause, log both the outer exception and its cause.

```java
try {
    config.get();
} catch (NoSuchElementException failure) {
    Throwable cause = failure.getCause();
    if (cause != null) {
        System.err.println("Lazy initialization failed: " + cause);
    } else {
        System.err.println("Lazy constant is already in an error state: "
                + failure.getMessage());
    }
}
```

The cause is present only on the initial failure per the API behavior. Therefore, if you need to diagnose the root cause, record the exception on the very first failure; do not rely on an arbitrary later `get()` call to recover the original stack trace.

## 3. Supplier Returns `null`

A lazy constant cannot hold `null`. When the supplier returns `null`, that `get()` call throws `NoSuchElementException` with a `NullPointerException` as its cause. The lazy constant transitions to the error state; subsequent `get()` calls do not invoke the supplier again and continue throwing `NoSuchElementException`.

```java
import java.util.NoSuchElementException;
import java.lang.LazyConstant;

public class LazyNullExample {
    public static void main(String[] args) {
        LazyConstant<String> name = LazyConstant.of(() -> null);

        try {
            name.get();
        } catch (NoSuchElementException ex) {
            System.out.println(ex.getCause() instanceof NullPointerException);
        }

        try {
            name.get();
        } catch (NoSuchElementException ex) {
            System.out.println(ex.getCause()); // null: subsequent calls have no cause
        }
    }
}
```

Distinguish two null cases:

| Scenario | Outcome |
|---|---|
| Passing `null` instead of a supplier to `LazyConstant.of(...)` | The factory throws `NullPointerException` immediately upon creating the lazy constant. No lazy constant is created to transition state. |
| Valid supplier returns `null` when `get()` invokes it | The lazy constant transitions to the error state; the first `get()` throws `NoSuchElementException` with `NullPointerException` as cause. |

### When a Business Result May Be Absent

If `null` carries business meaning, wrap it in a non-null holder, typically `Optional<T>`. `Optional.empty()` is a valid object so the lazy constant can store it:

```java
import java.util.Optional;
import java.lang.LazyConstant;

LazyConstant<Optional<UserProfile>> profile = LazyConstant.of(
        () -> Optional.ofNullable(repository.findProfile(userId))
);

Optional<UserProfile> result = profile.get();
if (result.isPresent()) {
    System.out.println(result.orElseThrow().displayName());
} else {
    System.out.println("Profile does not exist");
}
```

Here, the supplier always returns a non-null `Optional`. An absent value is represented by `Optional.empty()`, without putting the lazy constant into the error state. This cleanly separates "computed successfully with no result" from "failed to compute".

## 4. Direct and Indirect Recursion

A supplier must not call `get()` on the same lazy constant currently executing that supplier. If this happens directly or through a dependency chain, the API detects the recursive call. The `get()` call causing recursion throws `NoSuchElementException` with `IllegalStateException` as its cause, and the lazy constant transitions to the error state.

### Direct Recursion

The following example shows a supplier requesting the content of its own lazy constant:

```java
import java.util.NoSuchElementException;
import java.lang.LazyConstant;

public class DirectRecursionExample {
    private static final LazyConstant<String> VALUE =
            LazyConstant.of(() -> DirectRecursionExample.VALUE.get());

    public static void main(String[] args) {
        try {
            VALUE.get();
        } catch (NoSuchElementException ex) {
            System.out.println(ex.getCause() instanceof IllegalStateException);
        }
    }
}
```

The first `VALUE.get()` begins executing the supplier. The supplier calls `VALUE.get()` again while the initial computation has not yet finished. This is a recursive invocation, not a read of initialized content. Java 27 detects this condition and reports failure per the `LazyConstant` contract.

### Indirect Recursion Through a Dependency Graph

Recursion can also occur when two or more lazy constants have a circular dependency:

```text
LazyConstant A
      |
      v
LazyConstant B
      |
      v
LazyConstant C
      |
      +----------> LazyConstant A
```

For example, `A`'s supplier calls `B.get()`, `B`'s supplier calls `C.get()`, and `C`'s supplier calls `A.get()`. Returning to `A` before the initial initialization completes causes the API to detect recursion. Outer lazy constants can also enter the error state when their suppliers exit via the unchecked exception thrown by the inner dependency.

A unidirectional dependency graph is valid:

```java
static final LazyConstant<DatabaseConfig> DATABASE =
        LazyConstant.of(DatabaseConfig::load);

static final LazyConstant<ServiceClient> CLIENT =
        LazyConstant.of(() -> new ServiceClient(DATABASE.get()));
```

`CLIENT` depends on `DATABASE`, while `DATABASE` does not call back into `CLIENT`. When `CLIENT.get()` is called for the first time, `DATABASE` is initialized first if needed. Design dependencies unidirectionally or break cycles by extracting shared data into an independent lazy constant.

## 5. Distinguishing LazyConstant Recursion from Class Initialization Cycles

Two types of cycles can appear in code using static lazy constants:

| Cycle Type | Cause | Interpretation |
|---|---|---|
| Recursive invocation of `LazyConstant` | The computing supplier directly or indirectly calls `get()` on that same lazy constant. | The API detects recursion and throws `NoSuchElementException` with `IllegalStateException` as cause; the lazy constant enters the error state. |
| Class/interface initialization cycle | Static field initializers or static initializers across multiple classes circularly depend on class initialization order. | Governed by class initialization rules in JLS §12.4; can cause class initialization errors independently of `LazyConstant`'s recursion detection. |

The Java 27 Javadoc warns that using lazy constants in static initializers can interact with class initialization order. Therefore, do not treat every error involving circular dependencies as the same exception. Check the stack trace to determine whether the failure occurred when `LazyConstant.get()` detected recursive invocation or during JVM class initialization.

## 6. Are Failures Retried?

No. In Java 27, a lazy constant is computed at most once. When the supplier fails, the lazy constant remembers the error state. There is no reset operation to return it to the uninitialized state; calling `get()` again does not rerun the supplier.

This directly affects supplier design:

- Do not use a lazy constant for an operation prone to transient failures that needs automatic retries on subsequent accesses.
- If creating content requires retries, implement a bounded retry policy right inside the supplier before it returns a result or throws a final exception.
- If retries still fail and the supplier throws an unchecked exception, the lazy constant permanently enters the error state.
- If you need to retry after an interval or after configuration changes, use a lifecycle management mechanism supporting retry/reset; `LazyConstant` is neither a timed cache nor a resettable future.
- Avoid letting the supplier depend on external data that may change after the first computation if the content must reflect those changes.

Example of bounded retry inside the supplier:

```java
static String loadWithBoundedRetry() {
    RuntimeException lastFailure = null;

    for (int attempt = 1; attempt <= 3; attempt++) {
        try {
            return remoteConfigService().load();
        } catch (TemporaryServiceException ex) { // extends RuntimeException
            lastFailure = ex;
        }
    }

    throw new IllegalStateException("Cannot load configuration after 3 attempts",
            lastFailure);
}

static final LazyConstant<String> CONFIG =
        LazyConstant.of(MyApplication::loadWithBoundedRetry);
```

In this example, the supplier handles up to three attempts itself. If it still fails at the end, the last exception becomes the cause of the lazy constant's error state. Do not put an unbounded retry loop inside the supplier because the first thread could keep all other threads waiting indefinitely.

## 7. Concurrency Under Failures

A lazy constant is initialized atomically and at most once. When multiple threads call `get()` simultaneously:

1. Only one thread is selected to run the supplier; this is the computing thread.
2. Remaining threads wait until computation succeeds or fails.
3. Upon success, threads receive the same initialized content.
4. Upon failure, threads observe the error state; no thread runs the supplier again.

Running the supplier and initializing the content has a happens-before relationship with reading the initialized content. This guarantees safe publication for the content, including `final` fields of newly created objects. When the supplier fails, there is no valid content to publish; waiting threads observe the error state per the API contract.

Thread interruption does not cancel initialization: `LazyConstant.get()` does not clear the interrupt status and does not throw `InterruptedException`. If the supplier blocks indefinitely, other threads waiting on the same lazy constant may also block indefinitely. The API provides no timeout or cancellation for initialization.

Therefore, the supplier should have finite execution time and explicitly configure timeouts on internal I/O operations. Do not use `LazyConstant` to hold an unbounded network task if multiple critical threads will wait on `get()`.

## 8. Key Changes from Java 26 to Java 27

The Java 26 and Java 27 specifications describe different failure behaviors. Java 26 is the second preview (JEP 526); Java 27 is the third preview (JEP 531). When coding for JDK 27, follow the Java 27 contract:

| Case | Java 26 — Second Preview | Java 27 — Third Preview |
|---|---|---|
| Supplier throws unchecked exception | Throwable is propagated directly to caller; lazy constant stays uninitialized and a later `get()` may retry. | Lazy constant transitions to error state; first call throws `NoSuchElementException` with original unchecked exception as cause; later calls do not rerun supplier. |
| Supplier returns `null` | Throws `NullPointerException`; lazy constant stays uninitialized. | Throws `NoSuchElementException` with `NullPointerException` as cause; lazy constant transitions to error state. |
| Supplier recursively calls `get()` | Throws `IllegalStateException`; lazy constant stays uninitialized. | Throws `NoSuchElementException` with `IllegalStateException` as cause; lazy constant transitions to error state. |
| Observing state | Preview API has `isInitialized()` and `orElse(...)`. | Both `isInitialized()` and `orElse(...)` were removed from the Java 27 preview API. |

Do not carry JDK 26 retry assumptions into JDK 27. Likewise, do not write new code relying on `isInitialized()` or `orElse(...)` from the Java 26 preview: both methods no longer exist in the Java 27 API. If you need to represent a potentially absent result, use `Optional` as the content; if you need to inspect state, design an API in the application layer rather than relying on removed preview methods.

## 9. How to Compile and Run on JDK 27

`LazyConstant` belongs to package `java.lang` and module `java.base`. No explicit import is required for `java.lang`, nor is `--add-modules` needed. However, because it is a preview API, both compiler and runtime must enable preview:

```bash
# Compile using JDK 27
javac --release 27 --enable-preview -d out src/LazyFailureExample.java

# Run with JDK 27 and preview enabled
java --enable-preview -cp out LazyFailureExample
```

Do not take class files compiled with Java 26 preview and run them on Java 27. Preview features are tied to a specific release; recompile using JDK 27. Before using in an application, verify preview status in the target JDK because the API may continue changing or be withdrawn.

## 10. LazyConstant Error-Handling Checklist

- [ ] Verified reading Javadoc for JDK 27 specifically, without mistakenly applying Java 26 preview semantics.
- [ ] Distinguished failures caused by supplier throwing an exception, supplier returning `null`, factory receiving a `null` supplier, and recursive invocation.
- [ ] Caught `NoSuchElementException` from `get()` and inspected `getCause()` to record the initial cause.
- [ ] Understood that `get()` calls after failure do not rerun the supplier and subsequent exceptions carry no cause.
- [ ] Used `Optional` or a non-null holder when business results can be absent.
- [ ] Checked the dependency graph to avoid direct or indirect circular dependencies.
- [ ] Distinguished recursive invocation from failures caused by class initialization order per JLS §12.4.
- [ ] Placed retries inside the supplier or used another mechanism if retry is needed after a lazy constant fails.
- [ ] Ensured suppliers do not block indefinitely and understood interrupts do not cancel initialization.
- [ ] Removed dependencies on `isInitialized()` and `orElse(...)` from the Java 26 preview.
- [ ] Enabled `--enable-preview` at both compile time and runtime with the same JDK 27.

## Official References

- [Java SE 27 — `LazyConstant`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html)
- [Java SE 27 — Lazy Constants, Core Libraries](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html)
- [JDK 27 Release Notes — Lazy Constants (Third Preview)](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [JDK 27 Significant Changes — Lazy Constants](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [Java SE 26 — `LazyConstant` (Second Preview)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
- [Java SE 26 — Preview API List](https://docs.oracle.com/en/java/javase/26/docs/api/preview-list.html)
- [JLS §12.4 — Initialization of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.4)
- [JLS §17.4.5 — Happens-before Order](https://docs.oracle.com/javase/specs/jls/se27/html/jls-17.html#jls-17.4.5)
- [The `javac` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html)

*Content updated: 2026-11-27. Lazy Constants remain in third preview in Java 27; exceptions, null, and recursion must be handled according to the Java 27 contract before upgrading to subsequent previews or releases.*
