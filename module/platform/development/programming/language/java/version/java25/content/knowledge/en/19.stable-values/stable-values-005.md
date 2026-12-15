# Handling Initialization Failures, Circular Dependencies, and Side Effects

Lazy initialization enables an application to create a value only when truly needed. This approach can reduce startup time and avoid creating components that are never used. However, it also shifts some failures from startup time to first-access time. If the initialization function fails, has a circular dependency, or performs side effects, the holder's behavior directly affects application reliability.

Java 25 introduced **Stable Values** via **JEP 502** as the preview API `StableValue<T>`. Subsequently, the design was renamed **Lazy Constants**: JDK 26 had JEP 526 (second preview), and the current JDK 27 has JEP 531 (third preview), with the `LazyConstant<T>` API. Therefore, it is necessary to distinguish between the two API generations and pay special attention to the fact that **error-handling rules changed between JDK 26 and JDK 27**.

This lesson belongs to the **Stable Values** chapter of the **JAVA_VERSION_JAVA25** module, covering **handling initialization failures, circular dependencies, and side effects**. It explains Stable Values in the proper Java 25 context while using JDK 27's `LazyConstant` as the current baseline for evaluating application design. Java 25's `StableValue` is a version-specific preview API; do not use that name or those examples as the current API on JDK 26/27.

> **Key Takeaway:** Java 25's `StableValue` leaves the value unset if the supplier fails, allowing subsequent accesses to retry. JDK 27's `LazyConstant` transitions to a permanent error state after a failed initialization. For suppliers with side effects, this difference can determine whether a request creates a resource once or repeats side effects.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain a Stable Value / Lazy Constant as a holder whose contents are set at most once.
2. Distinguish between uninitialized, initialized, and error states.
3. Accurately explain the behavior when a supplier throws an unchecked exception in Java 25, 26, and 27.
4. Recognize why retrying after a failed initialization can repeat side effects.
5. Understand how JDK 27 records the error state and why subsequent `get()` calls do not retry.
6. Identify direct recursion, circular dependencies between constants, and class initialization cycles.
7. Design dependency graphs without cycles.
8. Know why `null` is not a valid result for `LazyConstant` and when to use `Optional`.
9. Understand thread safety, safe publication, blocking, interruption, and timeout limitations.
10. Decide which kinds of work are suitable for lazy initialization.
11. Distinguish Java 25's `StableValue` API from JDK 27's `LazyConstant` API.
12. Write tests for initialization errors, retries, recursion, side effects, and concurrent access.

## 2. What Are Stable Value and Lazy Constant?

A stable value is a holder whose contents are set at most once. Once the contents are set, that reference cannot be changed to another content value. This property allows the JVM to treat the initialized contents as a stable value, potentially applying optimizations similar to `final`.

A lazy constant is the lazily initialized variant: the application supplies a computing function when creating the holder; the function runs only when someone requests the contents for the first time. If the computation succeeds, the result is retained and subsequent accesses return the same contents.

~~~mermaid
stateDiagram-v2
    [*] --> Uninitialized
    Uninitialized --> Computing: first access
    Computing --> Initialized: computation succeeds
    Computing --> Failed: computation fails (JDK 27)
    Initialized --> Initialized: subsequent accesses return contents
    Failed --> Failed: subsequent accesses report error, do not recompute
~~~

The diagram above illustrates the states of `LazyConstant` in JDK 27. With Java 25's `StableValue`, a failing supplier does not set the contents; the holder remains uninitialized and subsequent calls can run the supplier again.

### 2.1. Shallow Immutability

The content of a Lazy Constant is **shallowly immutable**: the reference held in the holder does not change after initialization, but the referenced object can still be mutable.

Example:

~~~java
import java.lang.LazyConstant;
import java.util.ArrayList;
import java.util.List;

static final LazyConstant<List<String>> NAMES =
        LazyConstant.of(ArrayList::new);
~~~

After initialization, the `NAMES` reference always points to the same `ArrayList`, yet elements can still be added to or removed from the list. A stable holder does not automatically make the inner object immutable and does not replace synchronization for mutable operations.

If you want genuinely stable values, prefer immutable objects, defensive copies, or read-only APIs.

## 3. How the API Changed Across JDKs

Names and semantics changed across preview rounds. This is crucial when reading examples on the Internet or upgrading JDKs.

| Release | JEP / API Name | Rule When Supplier Fails |
|---|---|---|
| Java 25 | JEP 502 — Stable Values, `StableValue<T>` | Exception is propagated to caller; contents remain unset; subsequent access can retry |
| Java 26 | JEP 526 — Lazy Constants, `LazyConstant<T>` | If supplier fails, holder remains uninitialized; subsequent `get()` can retry |
| Java 27 | JEP 531 — Lazy Constants, `LazyConstant<T>` | Holder transitions to error state; subsequent `get()` calls do not run the supplier again |

JDK 27 reached GA on September 15, 2026. Lazy Constants remain a preview API in JDK 27; preview must be enabled when compiling and running.

### 3.1. API Differences to Remember

- Java 25 uses `StableValue.of()`, `orElseSet()`, `trySet()`, `setOrThrow()`, and the stable supplier/function/collection factories.
- JDK 26 renamed the API to `LazyConstant.of(Supplier)` and uses `get()` to initialize or read contents.
- JDK 27 continues using `LazyConstant.of(Supplier)` and `get()`. Some observation/access methods present in the JDK 26 preview, such as `isInitialized()` and `orElse()`, are no longer in the JDK 27 API.

Do not copy Java 25 or JDK 26 examples and assume they will compile on JDK 27. Check the Javadoc for your exact target JDK.

## 4. Initialization Failures in Java 25 `StableValue`

In Java 25, `StableValue.orElseSet(Supplier)` attempts to compute and set the contents if the holder does not yet have a value. If the supplier completes successfully, the contents are set and cannot be changed. If the supplier throws an unchecked exception, the exception is propagated to the caller and no contents are set.

This means the next access can retry.

~~~java
import java.lang.StableValue;
import java.util.concurrent.atomic.AtomicInteger;

class StableValueRetryExample {

    private static final AtomicInteger ATTEMPTS = new AtomicInteger();

    private static final StableValue<String> CONFIG =
            StableValue.of();

    static String loadConfig() {
        int attempt = ATTEMPTS.incrementAndGet();

        if (attempt == 1) {
            throw new IllegalStateException("Temporary config error");
        }

        return "config-loaded";
    }

    static String config() {
        return CONFIG.orElseSet(StableValueRetryExample::loadConfig);
    }

    public static void main(String[] args) {
        try {
            config();
        } catch (IllegalStateException ex) {
            System.out.println("first attempt failed");
        }

        System.out.println(config());
        System.out.println("attempts=" + ATTEMPTS.get());
    }
}
~~~

Expected output:

~~~text
first attempt failed
config-loaded
attempts=2
~~~

On the first attempt, the supplier throws an exception, so `CONFIG` still has no contents. On the second attempt, the supplier runs again and succeeds. Once the value is set, subsequent calls return the stored contents.

**Note:** The Javadoc guarantees that `orElseSet`'s supplier is invoked successfully at most once; if the supplier throws an exception, the contents are not set. Do not misinterpret this as “the supplier is invoked at most once under all circumstances”.

### 4.1. Side Effects Can Be Repeated

Suppose a supplier performs the following steps:

1. Create a data directory.
2. Register a resource with a management service.
3. Read a configuration file.
4. Build an object.
5. Return the object to `StableValue`.

If step 4 fails, the holder is not set. A subsequent call can execute everything again from the start. The directory or resource registration from the first attempt may still remain.

That is why a Java 25 `StableValue` supplier should have minimal side effects, or its side effects must be idempotent with explicit cleanup.

## 5. Initialization Failures in JDK 27 `LazyConstant`

JDK 27 changed the semantics: if the computing function throws an unchecked exception, the Lazy Constant transitions to an error state.

- The first `get()` throws `NoSuchElementException`, with the original exception as its cause.
- Subsequent `get()` calls continue to throw `NoSuchElementException`.
- The supplier is not invoked again.
- Subsequent errors do not retain the original cause; the message indicates the kind of exception that occurred during the initial computation.

This makes Lazy Constant suitable for values whose computation is stable, deterministic, and should not be retried within the same holder lifetime.

~~~java
import java.lang.LazyConstant;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;

class LazyConstantFailureExample {

    private static final AtomicInteger ATTEMPTS = new AtomicInteger();

    private static final LazyConstant<String> CONFIG =
            LazyConstant.of(() -> {
                ATTEMPTS.incrementAndGet();
                throw new IllegalStateException("Invalid bundled config");
            });

    public static void main(String[] args) {
        for (int i = 1; i <= 3; i++) {
            try {
                CONFIG.get();
            } catch (NoSuchElementException ex) {
                System.out.println(
                        "get #" + i
                        + ", cause=" + ex.getCause()
                        + ", attempts=" + ATTEMPTS.get());
            }
        }
    }
}
~~~

The first `get()` establishes the error state. Subsequent calls do not invoke the supplier again; `ATTEMPTS` stays at 1. The cause of the initial error is only present on the first exception, so you must log or emit an alert when the first initialization fails.

### 5.1. `null` Is Also an Initialization Error

`LazyConstant` does not allow `null` contents. If the computing function returns `null`, the holder transitions to the error state and the first `get()` throws `NoSuchElementException` with a `NullPointerException` cause.

If a valid value may be “absent”, represent the result with `Optional<T>`:

~~~java
static final LazyConstant<Optional<FeatureConfig>> FEATURE =
        LazyConstant.of(() -> findFeatureConfig());
~~~

The supplier always returns a non-null `Optional`, where `Optional.empty()` represents the case of no configuration. Do not use `null` to represent an uninitialized state or an error state.

### 5.2. No Reset Operation

`LazyConstant` provides no operation to clear contents or recover from an error state. After successful initialization, contents cannot change; after failure on JDK 27, the holder retains the error state.

If configuration needs reloading, credentials can rotate, or a dependency can recover from network errors, use a replaceable/reloadable state-management mechanism. Do not put a value that needs to change during the process lifetime into a `LazyConstant` merely because it is lazily initialized.

## 6. Comparing Error Semantics Between Java 25 and JDK 27

| Scenario | Java 25 `StableValue` | JDK 27 `LazyConstant` |
|---|---|---|
| Supplier succeeds | Sets contents; reused thereafter | Sets contents; reused thereafter |
| Supplier throws unchecked exception | Propagates exception; holder stays unset | Transitions to error state |
| Subsequent access | Can run supplier again | Does not run supplier again |
| Concurrent access by multiple threads | Computations are coordinated; at most one succeeds | One thread runs computing function; others wait for result or error state |
| Supplier returns `null` | Should not use `null` as a business state | Invalid; transitions to error state |
| Direct recursion | `IllegalStateException` | `NoSuchElementException`, cause is `IllegalStateException` |
| Dependency cycle | May detect and throw `IllegalStateException` | Recursive initialization produces error state; static class init cycles are also governed by JLS rules |

The biggest difference is **retry**. Java 25 lets the caller decide to retry by invoking the supplier again through the unset holder. JDK 27 treats a failed computation as the terminal result of the holder.

## 7. Circular Dependencies: Why Must the Dependency Graph Have a Clear Direction?

Lazy initialization allows objects to be created only when needed, but it does not automatically solve dependency cycles. Imagine:

- `A` needs `B` to initialize.
- `B` in turn needs `A` to initialize.

When `A` begins creating `B`, `B`'s constructor accesses `A` while `A` is still unfinished. This is a cycle in the dependency graph.

~~~mermaid
flowchart TD
    A["A needs B"] --> B["B needs C"]
    B --> C["C needs A"]
    C --> A
    D["Cycle A → B → C → A"] -.-> E["Recursive initialization / error"]
~~~

A dependency graph can be safely initialized in order when it is a **directed acyclic graph (DAG)**: no path leads back to the starting node. If the graph has a cycle, accessing values in the cycle can trigger recursive initialization.

### 7.1. Example of an `A → B → A` Cycle on JDK 27

~~~java
import java.lang.LazyConstant;

class CircularLazyConstants {

    static final LazyConstant<A> A_VALUE =
            LazyConstant.of(A::new);

    static final LazyConstant<B> B_VALUE =
            LazyConstant.of(B::new);

    static final class A {
        A() {
            B_VALUE.get();
        }
    }

    static final class B {
        B() {
            A_VALUE.get();
        }
    }

    public static void main(String[] args) {
        A_VALUE.get();
    }
}
~~~

Sequence of events:

1. `A_VALUE.get()` starts creating `A`.
2. `A`'s constructor calls `B_VALUE.get()`.
3. `B_VALUE.get()` starts creating `B`.
4. `B`'s constructor calls back into `A_VALUE.get()`.
5. `A_VALUE` is already being computed on the same call path, so recursive initialization is detected.
6. JDK 27 reports `NoSuchElementException` with cause `IllegalStateException`; the `LazyConstant`s involved in the failing chain may transition to the error state.

Do not catch `NoSuchElementException` and continue using a partial object. Fix the dependency graph.

### 7.2. Breaking a Cycle with a Third Abstraction

If `A` and `B` need information from each other, identify the shared data and move it into an independent component:

~~~mermaid
flowchart TD
    C["Shared contract / configuration"] --> A["A"]
    C --> B["B"]
    A --> S["Application service"]
    B --> S
~~~

For example, instead of having `A` call `B` in its constructor and `B` call back into `A`, you can:

- Create an independent `SharedConfiguration`.
- Pass the required interfaces into the constructors.
- Move coordination into an orchestrating service.
- Access the `LazyConstant` only after required dependencies are ready.

Constructors should receive already-created dependencies rather than triggering an entire reverse initialization chain through global singletons.

### 7.3. Lazy Cycles and Class Initialization Cycles Are Related but Distinct

Java has class/interface initialization rules in JLS `12.4`. Using lazy holders in `static` fields does not eliminate those rules.

A `LazyConstant` access cycle can lead to recursive initialization and the holder's error state. A cycle between class static initializers can cause class initialization errors such as `ExceptionInInitializerError`; subsequent accesses may encounter `NoClassDefFoundError`.

Therefore:

- Do not call `LazyConstant.get()` inside a static initializer if the dependency graph is unclear.
- Do not let a component's constructor trigger back into another static singleton.
- Avoid performing I/O, calling framework containers, or accessing global services inside static initializers.
- Test initialization order in a fresh process/JVM; an already-initialized class or failed holder cannot be reset in the same classloader through normal means.

## 8. Side Effects in Computing Functions

A computing function may create files, open connections, register listeners, read secrets, make HTTP calls, or write to a database. These actions can occur right on first access, on the thread calling `get()`.

`LazyConstant` only manages the result and initialization state. It does not provide transactions, rollback, retry policies, or cleanup for side effects.

### 8.1. Partially Failing Side Effects

Suppose a supplier executes:

1. Create a cache directory.
2. Write a temporary file.
3. Register a resource with an external system.
4. Parse the file and build an object.
5. Return the object.

If step 4 throws an exception:

- With Java 25 `StableValue`, the next call can re-run the supplier, risking repeating steps 1–3.
- With JDK 27 `LazyConstant`, the holder transitions to the error state and does not retry, yet the side effects from steps 1–3 may have already occurred.

Neither version automatically deletes files, cancels registrations, or rolls back databases.

### 8.2. Designing Suppliers with Minimal Side Effects

Prefer computing functions with these properties:

- Stable and deterministic inputs.
- Result built from local/immutable data.
- Do not send emails, process payments, create orders, or publish messages.
- Do not write to a database merely to construct a shared object.
- Able to clean up temporary resources if initialization fails.
- Do not hold an open transaction while waiting on other threads accessing the holder.

Suitable examples are compiling a regular expression, parsing a schema bundled in an artifact, or building a lookup table from constants.

~~~java
import java.lang.LazyConstant;
import java.util.regex.Pattern;

final class EmailPatterns {

    private static final LazyConstant<Pattern> EMAIL =
            LazyConstant.of(() ->
                    Pattern.compile(
                            "^[A-Za-z0-9+_.-]+@[A-Za-z0-9.-]+$"));

    static Pattern email() {
        return EMAIL.get();
    }
}
~~~

This is a deterministic computation with no external system calls and no business side effects. If the pattern is invalid, the holder enters the error state; this error should be caught in tests or startup validation if the application cannot function without the pattern.

### 8.3. When the Supplier Must Open a Resource

If you genuinely need to create a resource such as a client or pool:

1. Open the resource only when first needed.
2. If a subsequent initialization step fails, close the already-opened resource.
3. Return the resource only after it is in a usable state.
4. Establish who owns and closes the resource on application shutdown.
5. Do not let `LazyConstant` hold a resource whose lifecycle requires reloading or rotation.
6. Ensure safe cleanup when exceptions occur.

`LazyConstant` retains a strong reference to its contents upon success. A large connection pool or client can live for the lifetime of the classloader. Consider memory retention and explicit lifecycles before storing long-lived resources.

## 9. Side Effects and Idempotency

An idempotent operation can be executed multiple times while leaving the business outcome equivalent to executing it once. This is a useful property when a supplier may be retried.

Examples:

- Creating a directory with an operation that accepts an already-existing directory.
- Writing a configuration file under a deterministic name/version and replacing atomically.
- Registering a resource with a unique key whose state can be checked beforehand.
- Using an idempotency key when calling an external API.

However, idempotency does not replace cleanup. An operation may be idempotent with respect to final state while still generating extra logs, metrics, audit records, or request costs.

### 9.1. Do Not Use a Lazy Holder to Guarantee Business Exactly-Once Semantics

Suppose a supplier calls a payment API and then creates a receipt object. If the API already accepted the payment but the connection drops before the client receives the response, the supplier can fail even though the side effect already completed.

- Java 25 `StableValue` could retry, leading to duplicate charges if the API is not idempotent.
- JDK 27 `LazyConstant` does not retry, yet can still stay in an error state even though the payment succeeded.

To ensure correctness, you need idempotency keys, durably persisted transaction state, result checks via business APIs, and reconciliation. A lazy holder does not replace transactions or distributed workflows.

## 10. Transient Computation Failures: Should You Use `LazyConstant`?

You should not place a dependency prone to transient failures inside a `LazyConstant` if the application needs to retry later.

Unsuitable example:

~~~java
static final LazyConstant<RemoteConfig> CONFIG =
        LazyConstant.of(() -> httpClient.fetchConfig());
~~~

If the first call times out or the service is not yet ready, `LazyConstant` on JDK 27 transitions to the error state. Subsequent requests do not automatically re-issue the HTTP call.

Cases that typically require retries:

- Database temporarily unavailable.
- Secret manager not yet responding.
- Remote configuration service starting up.
- DNS/network glitches.
- Credentials or certificates being rotated.
- Resources depending on external system state.

Use a service method or cache with appropriate retry, backoff, timeout, circuit breaker, and refresh policies. If you still use `LazyConstant`, you can put a bounded retry policy inside the computing function; if all attempts fail, the holder still transitions to the error state on JDK 27.

### 10.1. Do Not Try to Reset by Calling `get()` Again

On JDK 27, a subsequent `get()` does not run the computing function again. Catching `NoSuchElementException` and calling `get()` again only yields the error state.

If you need to replace a value after a failure, use a lifecycle-managed component capable of swapping generations/holders, such as an updatable reference or a framework reload mechanism. In that case, you must design synchronization, cleanup, and handling of requests still using the old value.

## 11. Concurrent Access and Thread Safety

Lazy Constant is designed to initialize safely when multiple threads access it concurrently for the first time:

- One thread is selected to run the computing function.
- Other threads wait for the initialization result or error state.
- Upon success, threads observe the same contents.
- Successful initialization happens-before successful content reads, enabling safe publication of the object.

This removes the need to hand-write double-checked locking for suitable cases.

### 11.1. The Supplier Runs on the Caller's Thread

The computing function runs on the first thread calling `get()`, rather than being automatically dispatched to a background executor. Thus, if the supplier reads a large file or calls a remote service, the first request may have to wait.

Other threads accessing the same holder in the meantime may also block. If the computing function blocks indefinitely, other callers may block indefinitely.

### 11.2. Interruption Does Not Cancel Initialization

Interruption is not used by `LazyConstant` as a cancellation mechanism for the computing function. If the computing thread is interrupted, `get()` does not automatically clear the interrupt status and does not throw `InterruptedException` solely due to that interruption.

If the supplier calls blocking APIs, interruption behavior depends on the APIs inside the supplier. Do not design request cancellation expecting `LazyConstant` to abort initialization on its own.

### 11.3. No Built-In Timeout

`LazyConstant` has no timeout or cancellation API for initialization. If work can block, enforce timeouts on the APIs doing the work, or do not put that work inside a `LazyConstant`.

### 11.4. Do Not Synchronize Directly on the Holder

The implementation is allowed to synchronize on the `LazyConstant` itself. Avoid using the holder as a monitor:

~~~java
synchronized (CONFIG) {
    // Do not use LazyConstant as a monitor
}
~~~

If other code also locks resources in a different order, locking directly or indirectly on the holder can cause deadlocks. Use a dedicated lock with clear ownership and ordering when synchronization is truly needed.

## 12. Is a Lazy Constant an Immutable Object?

No. Lazy Constant guarantees that **the holder's contents do not change after initialization**; it does not guarantee that the stored object is immutable.

| Contents | Holder Stable? | Can Inner Object Be Mutable? |
|---|---|---|
| `String` | Yes | No |
| `Pattern` | Yes | No |
| `List.copyOf(...)` | Yes | Unmodifiable list; elements depend on type |
| `ArrayList` | Yes | Yes |
| `HashMap` | Yes | Yes |
| Connection pool | Yes | Yes, has its own lifecycle |
| Mutable configuration bean | Yes | Yes |

If you store a mutable object, all threads can read the same instance. Content-mutating operations need their own thread-safety mechanism. Do not rely on `LazyConstant`'s safe publication to assume all subsequent operations on the object are safe.

### 12.1. Risk of Long-Lived Resource Retention

`LazyConstant` holds a strong reference to its contents. If the holder sits in a `static final` field, its contents can live for the lifetime of the classloader.

Do not use it for:

- Per-user/request caches that can grow unboundedly.
- Sessions or authentication contexts.
- Mutable tenant data.
- Credentials that need rotation.
- Connections that must be closed/reopened by lifecycle.
- Objects holding file handles or native memory without cleanup.
- Configuration requiring hot refresh.

## 13. Applying in Spring Boot Applications

In Spring Boot applications, the dependency graph is usually already managed by the IoC container. Use constructor injection to express dependencies explicitly and let Spring manage bean lifecycles.

Do not use `LazyConstant` to hide a circular dependency between two Spring beans. Deferring access can cause errors to surface only on the first request, far from when the application context was initialized and validated.

Some cases may be suitable:

- Parsing an immutable schema packaged in the application artifact.
- Compiling a shared regular expression.
- Building a deterministic lookup table from constants.
- Creating a pure computation object that does not depend on requests or changing environments.

Cases requiring careful consideration:

- Creating a `DataSource`, HTTP client, or connection pool with a lifecycle.
- Loading secrets/configuration from an external system.
- Making API calls from a bean constructor or on first access.
- Creating a mutable cache with eviction/refresh.
- Calling a database or emitting messages inside a computing function.

If a bean must be managed by Spring, prefer Spring's lifecycle mechanisms (`@Lazy`, bean scopes, lifecycle callbacks, configuration properties) rather than creating a parallel singleton outside the container.

### 13.1. Fail Fast at Startup When the Application Needs a Required Value

If a configuration is required for a service to operate, lazy initialization can push the error from startup to the first request. Proactively call `get()` during startup validation or use eager initialization. This surfaces errors close to deployment time and avoids having the first request pay the initialization cost.

## 14. Observing and Logging Initialization Errors

With JDK 27, the first `LazyConstant` exception carries the original cause; subsequent `get()` calls do not retain that cause. Therefore, you must record the error on the first access.

You should log:

- The name of the problematic component or constant.
- The operation triggering initialization.
- The exception/cause on the first attempt.
- The JDK version and build.
- Correlation ID if initialization occurred inside a request.
- Initialization duration and dependency type.
- Cleanup status if resources were opened before failure.

Do not log tokens, passwords, private keys, or raw configuration secrets. Do not use sensitive content as the name of a Lazy Constant.

### 14.1. Distinguishing Supplier Failures from Post-Initialization Business Errors

If `get()` succeeds and returns an object, but a method on that object fails later, `LazyConstant` remains in the initialized state. It does not observe or remember failures of methods invoked on the object.

For example, `CONFIG.get()` successfully creates a client; a later request calls `client.fetch()` and times out. This is an operational error of the client, not a `LazyConstant` initialization error. Handle it with the client's timeout/retry/circuit breaker.

## 15. Testing Failures, Cycles, and Side Effects

Do not test only the case where the supplier succeeds. Write tests for states and failure paths.

| Test | Question to Verify |
|---|---|
| Supplier succeeds | Does the first access create contents; do subsequent accesses return the same contents? |
| Two threads access concurrently | Does the computing function run only once? |
| Supplier throws exception | Does the holder transition to the error state per the target JDK? |
| Calling again after failure | Does JDK 27 avoid running the supplier again? |
| Supplier returns `null` | Does it report the error properly and not store `null`? |
| Supplier calls back into the same holder | Is recursion detected? |
| Two holders form a cycle | Is the cycle in the dependency graph detected? |
| Supplier creates resource then fails | Are partial resources cleaned up? |
| Supplier blocks for a long time | How do other waiting callers behave? |
| Thread interrupted while waiting | How are interrupt status and outcome handled? |
| Mutable object | Are post-initialization operations thread-safe? |
| Static holder | Are values retained longer than expected? |

### 15.1. Testing Supplier Invocation Count on JDK 27

~~~java
import java.lang.LazyConstant;
import java.util.concurrent.atomic.AtomicInteger;

class LazyConstantCallsTest {

    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();

        LazyConstant<String> value = LazyConstant.of(() -> {
            calls.incrementAndGet();
            return "ready";
        });

        String first = value.get();
        String second = value.get();

        if (!first.equals(second) || calls.get() != 1) {
            throw new AssertionError("Unexpected initialization count");
        }
    }
}
~~~

This test verifies that a succeeding supplier runs only once under sequential access. Add concurrent tests to verify multiple threads accessing for the first time simultaneously.

### 15.2. Testing Non-Retried Failures on JDK 27

~~~java
import java.lang.LazyConstant;
import java.util.NoSuchElementException;
import java.util.concurrent.atomic.AtomicInteger;

class LazyConstantNoRetryTest {

    public static void main(String[] args) {
        AtomicInteger calls = new AtomicInteger();

        LazyConstant<String> value = LazyConstant.of(() -> {
            calls.incrementAndGet();
            throw new IllegalStateException("broken");
        });

        for (int i = 0; i < 2; i++) {
            try {
                value.get();
                throw new AssertionError("Expected failure");
            } catch (NoSuchElementException expected) {
                // First call has the original cause.
                // Later calls report the already failed constant.
            }
        }

        if (calls.get() != 1) {
            throw new AssertionError("Supplier must not be retried");
        }
    }
}
~~~

Do not assert solely on the exception message because messages can change. Check the exception type, the cause on the first call, and the supplier invocation count.

## 16. Deciding Whether to Use `LazyConstant`

| Value Kind | Suitable? | Reason |
|---|---|---|
| Regex or parser built from constants | Suitable | Pure, stable computation |
| Schema packaged inside artifact | Possibly suitable | Immutable input, need early error detection |
| Lookup table computed from immutable data | Suitable | Result is stable once created |
| Remote config that may be temporarily unreachable | Not suitable | JDK 27 records a permanent error |
| Token or credential that can rotate | Not suitable | Contents need replacement |
| Cache needing eviction/refresh | Not suitable | Holder contents cannot be reset |
| Creating orders or payments | Not suitable | Side effects lack automatic rollback/idempotency |
| Connection pool with complex lifecycle | Needs consideration | Cleanup, shutdown, and reload must be explicit |
| Request-scoped data | Not suitable | Data is not a shared constant |
| Container-managed Spring component | Usually unnecessary | Spring already handles lifecycle and dependency graph |

A helpful question before choosing `LazyConstant`: **if the computation fails on the first attempt, can the application accept this holder remaining failed for the rest of its lifetime?** If the answer is no, choose a different mechanism.

## 17. Compiling and Running on the Exact JDK

### 17.1. Java 25 — Stable Values (JEP 502)

`StableValue` is a preview API in Java 25. Compile and run with JDK 25, enabling preview in both steps:

~~~bash
javac --release 25 --enable-preview -d out StableValueExample.java
java --enable-preview -cp out StableValueExample
~~~

Examples using `StableValue`, `orElseSet`, `trySet`, or `setOrThrow` are strictly for the Java 25 API. Do not assume those names still exist in JDK 26/27.

### 17.2. JDK 27 — Lazy Constants (JEP 531)

For the current API in JDK 27:

~~~bash
javac --release 27 --enable-preview -d out LazyConstantExample.java
java --enable-preview -cp out LazyConstantExample
~~~

JDK 27 is a GA release, but Lazy Constants remain a preview API. Therefore, `--enable-preview` must still be passed to the compiler and JVM. Preview APIs may change or be removed in future releases.

## 18. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `StableValue` not found on JDK 27 | Java 25 API name was changed | Use `LazyConstant` per JDK 27 |
| `LazyConstant` does not compile | Missing preview flag or wrong JDK | Use JDK 27 and enable preview at compile/run |
| First `get()` throws `NoSuchElementException` | Computing function failed or returned `null` | Inspect the cause of the first exception |
| Subsequent `get()` fails without cause | Holder is already in error state | Investigate logs from the first initialization attempt |
| Supplier does not re-run | JDK 27 records error state | Do not rely on `get()` for retries |
| Side effects appear despite failed initialization | Supplier performed partial operations | Add cleanup, idempotency, and transactions at the business layer |
| `IllegalStateException`/`NoSuchElementException` due to recursion | Supplier accesses the same holder again | Break the dependency cycle |
| `ExceptionInInitializerError` | Cycle or error in static initializer | Inspect class initialization order and remove side effects from static initializers |
| First request hangs | Supplier blocks on the thread calling `get()` | Enforce timeouts on internal APIs or drop lazy initialization |
| Other threads wait a long time | One thread is computing the holder | Measure supplier duration and avoid unbounded I/O |
| Cannot reload value | `LazyConstant` has no reset | Use a replaceable holder or refresh mechanism |
| Heap retains objects too long | Holder keeps strong reference to contents | Avoid storing short-lived request/session/resource objects |
| Code relying on `isInitialized()` fails on JDK 27 | API changed across previews | Check Javadoc of the exact release |

## 19. Hands-on Exercises

**Exercise 1 — Java 25 Retry:** use `StableValue.orElseSet` with a supplier that throws an exception on the first call and succeeds on the next. Record how many times the supplier is called and explain why the holder remains unset after failure.

**Exercise 2 — JDK 27 Terminal Failure:** use `LazyConstant` with a supplier that always throws `IllegalStateException`. Call `get()` three times; record exception types, causes, and how many times the supplier runs.

**Exercise 3 — `null` Result:** return `null` from a computing function. Observe `NoSuchElementException` and its cause; replace with `Optional.empty()` to represent missing data.

**Exercise 4 — Recursion:** create a `LazyConstant` whose supplier calls `get()` again on the same holder. Observe the error state and cause.

**Exercise 5 — Dependency Cycle:** create two classes `A`/`B` with mutually dependent `LazyConstant`s. Identify the cycle and refactor into a unidirectional dependency graph.

**Exercise 6 — Side Effects:** write a supplier that creates a temporary file and then throws an exception. Run under Java 25 and JDK 27 semantics; observe how many times the file is created and design cleanup/idempotency.

**Exercise 7 — Concurrency:** have many virtual threads call `get()` simultaneously. Use an `AtomicInteger` to verify the successful computing function runs only once.

**Exercise 8 — Blocking:** create a computing function waiting on a latch. Observe the first thread running the computation and remaining callers waiting. Assess the impact when a request calls `get()` for the first time.

**Exercise 9 — Interruption:** interrupt a thread waiting for a `LazyConstant` to initialize. Check the interrupt status and explain why the holder does not provide cancellation.

**Exercise 10 — Spring Boot:** create a component with an explicit dependency graph. Compare a Spring lazy bean with `LazyConstant` and decide which mechanism fits the component's lifecycle.

**Exercise 11 — Failure Logging:** design how to log the cause of the first initialization failure and warn on subsequent requests when the holder is already in the error state.

**Exercise 12 — JDK Upgrade:** run the same failure exercise on Java 25, JDK 26, and JDK 27. Document the differences between retry and terminal error state.

## 20. Completion Checklist

- [ ] Understand that `StableValue` is a Java 25 preview API, not the current JDK 27 API.
- [ ] Know that `LazyConstant` is the API name introduced starting in JDK 26.
- [ ] Know that JDK 27 uses JEP 531 — Lazy Constants (Third Preview).
- [ ] Distinguish unset, set, and error states.
- [ ] Understand that Java 25 can retry after a supplier failure.
- [ ] Understand that JDK 27 transitions `LazyConstant` to an error state after a failed computation.
- [ ] Know that the first exception carries the cause, while subsequent accesses do not retain the original cause.
- [ ] Know that `null` is not valid content for `LazyConstant`.
- [ ] Recognize recursion and dependency cycles.
- [ ] Distinguish `LazyConstant` cycles from static class initialization errors.
- [ ] Avoid placing non-idempotent side effects inside suppliers.
- [ ] Know how to clean up resources when a computing function fails.
- [ ] Do not use `LazyConstant` for dependencies with transient errors requiring retries.
- [ ] Understand that `get()` runs the computing function on the caller's thread.
- [ ] Understand that interruption does not cancel initialization and there is no built-in timeout.
- [ ] Understand safe publication and shallow immutability limits.
- [ ] Avoid holding short-lived request/session/resource objects in long-lived holders.
- [ ] Use the exact preview flags for JDK 25 or JDK 27.
- [ ] Have tests for failures, retries, cycles, side effects, and concurrent access.

## Official References

- [JEP 502 — Stable Values (Preview)](https://openjdk.org/jeps/502): `StableValue` API introduced in JDK 25.
- [Java SE 25 — StableValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StableValue.html): semantics of `orElseSet`, supplier failure, dependency cycles, thread safety, and stable collections.
- [JEP 526 — Lazy Constants (Second Preview)](https://openjdk.org/jeps/526): renaming and API adjustments in JDK 26.
- [Java SE 26 — LazyConstant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html): retry semantics when computation fails in JDK 26.
- [JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531): status and changes of Lazy Constants in JDK 27.
- [Java SE 27 — LazyConstant](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html): `of`, `get`, terminal error state, recursion, and thread safety.
- [Oracle JDK 27 — Lazy Constants](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html): guide to lazy initialization, composition, and circular dependencies.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): confirms Lazy Constants as a preview API in JDK 27.
- [Java Language Specification — Initialization of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html#jls-12.4): class initialization rules and failure scenarios from initialization order.

## Conclusion

**Handling initialization failures must be based on the semantics of the exact JDK, because retrying versus recording an error state can alter the application's side effects.** Java 25 `StableValue` leaves the holder unset when a supplier fails, so subsequent accesses can retry. JDK 27 `LazyConstant` transitions to an error state after a failed computation; subsequent `get()` calls do not invoke the supplier again.

Circular dependencies must be eliminated with a clearly directed dependency graph. Suppliers should avoid business side effects, must clean up resources on failure, and must not assume the holder will roll back or retry on the application's behalf. `LazyConstant` fits stable, deterministic computations that can be retained for the holder's lifetime; dependencies needing timeouts, retries, reloads, or transactions should use dedicated lifecycle management mechanisms. **Test both success and failure paths on the exact JDK before enabling preview APIs in production.**
