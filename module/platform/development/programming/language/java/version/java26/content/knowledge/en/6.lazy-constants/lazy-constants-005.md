# Value-Providing Function and Initialization Execution Flow

*API status verified as of 2026-11-27.*

Java 26 introduces `java.lang.LazyConstant<T>` via **JEP 526 – Lazy Constants (Second Preview)**. This is a preview API that defers creating a value until the first time code calls `get()`, and thereafter preserves that value. The value-providing function is passed as a `Supplier<? extends T>`.

The key takeaway of this lesson is understanding exactly when the function runs and which thread executes it: creating a `LazyConstant` does not run the supplier; calling `get()` for the first time triggers computation. When multiple threads concurrently access an uninitialized lazy constant, only one thread is selected to execute the supplier; the remaining threads wait for the initialization result. Upon success, subsequent `get()` calls return the same stored content.

The feature remains in preview on Java 26 and continues into a third preview on Java 27 (JEP 531). Because Java 27 changed parts of the API and failure behavior, examples must be compiled, run, and explained according to the exact JDK version.

## 1. Supplier as a Value-Providing Function

`Supplier<T>` is a functional interface in `java.util.function`. It represents a function that takes no arguments and returns a value of type `T` via its `get()` method.

Simple supplier example:

```java
import java.util.function.Supplier;

Supplier<String> messageSupplier = () -> "Hello Java";
String message = messageSupplier.get();

System.out.println(message);
```

Declaring a supplier does not automatically run the lambda. The function executes only when the program calls `messageSupplier.get()`. You can pass a method reference instead of a lambda if a suitable method already exists:

```java
Supplier<Settings> settingsSupplier = SettingsLoader::load;
```

With `LazyConstant`, the supplier is the function that computes the content to be stored. `LazyConstant.of(supplier)` retains that function for later invocation; `lazy.get()` requests the content and triggers computation if a successful result is not yet available.

| Component | Role |
|---|---|
| `Supplier<T>` | Describes how to produce a value of type `T` when invoked |
| `LazyConstant.of(supplier)` | Creates an empty holder and retains the supplier for later initialization |
| `LazyConstant.get()` | Retrieves the content; runs the supplier if not yet initialized |
| Subsequent `get()` calls | Returns the initialized content without recomputing after success |

Do not confuse `Supplier.get()` with `LazyConstant.get()`: the latter is a request to retrieve the value from the holder; on the first call, the holder invokes the underlying supplier.

## 2. Creating a Lazy Constant Does Not Initialize Its Content

The example below shows a configuration that is loaded only when a component actually needs it:

```java
import java.lang.LazyConstant;
import java.util.concurrent.atomic.AtomicInteger;

record Settings(String endpoint, int timeoutSeconds) {}

class SettingsLoader {
    static Settings load() {
        System.out.println("Loading settings...");
        return new Settings("https://api.example.com", 10);
    }
}

public class SettingsExample {
    private static final AtomicInteger LOAD_COUNT = new AtomicInteger();

    private static final LazyConstant<Settings> SETTINGS =
            LazyConstant.of(() -> {
                LOAD_COUNT.incrementAndGet();
                return SettingsLoader.load();
            });

    static Settings settings() {
        return SETTINGS.get();
    }

    public static void main(String[] args) {
        System.out.println("Application started");

        Settings first = settings();
        Settings second = settings();

        System.out.println(first.endpoint());
        System.out.println("Same object: " + (first == second));
        System.out.println("Load count: " + LOAD_COUNT.get());
    }
}
```

Illustrative output:

```text
Application started
Loading settings...
https://api.example.com
Same object: true
Load count: 1
```

When class `SettingsExample` is initialized, the expression `LazyConstant.of(...)` creates the holder and stores the supplier. The line `"Loading settings..."` is not printed yet because the supplier has not executed. The first call to `settings()` enters `SETTINGS.get()`, the supplier is invoked, and the configuration is created and stored. The second call receives the exact same object.

This differs from standard eager initialization:

```java
private static final Settings SETTINGS = SettingsLoader.load();
```

In the eager approach, `SettingsLoader.load()` executes when the class is initialized. With a lazy constant, holder creation occurs early, while content computation happens only upon the first `get()` call.

## 3. Execution Flow When Calling get()

The initialization flow can be illustrated as follows:

```mermaid
flowchart TD
    A["Create LazyConstant via of(supplier)"] --> B["Holder has no content yet"]
    B --> C["A thread calls get()"]
    C --> D{"Already initialized successfully?"}
    D -- "Yes" --> E["Return stored content"]
    D -- "No" --> F["Select one thread to run supplier"]
    F --> G{"Supplier completes successfully?"}
    G -- "Yes, returns non-null value" --> H["Store content once"]
    H --> I["Return content to calling thread"]
    G -- "No" --> J["Handle failure per JDK version"]
    J --> K["No valid content to return"]
    H --> L["Subsequent get() calls use same content"]
```

Key steps to remember:

1. `of(supplier)` creates the lazy constant without calling the supplier.
2. The first thread to call `get()` while the holder is uninitialized is selected to run the supplier on that calling thread.
3. If the supplier returns a valid value, the holder stores the content and `get()` returns that value.
4. Waiting threads resume and observe the initialized content.
5. Subsequent `get()` calls return the stored content; the supplier does not run again after successful initialization.

Running the supplier synchronously on the thread calling `get()` is an important design consideration. A lazy constant does not dispatch the supplier to an executor, create background threads, or make a slow operation asynchronous. If the supplier fetches remote configuration or reads a large file, the first thread calling `get()` will wait for that work.

## 4. Multiple Threads Calling get() Concurrently

Java guarantees that a lazy constant is initialized atomically and at most once upon success. If multiple threads call `get()` concurrently on the same uninitialized holder:

- Only one thread is selected to execute the supplier.
- Remaining threads are blocked while waiting for the result.
- After successful initialization, threads resume and receive the same content.
- The supplier is never executed concurrently multiple times for the same successful initialization.

Example:

```java
import java.lang.LazyConstant;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentLazyExample {
    private static final AtomicInteger COMPUTE_COUNT = new AtomicInteger();

    private static final LazyConstant<String> VALUE =
            LazyConstant.of(() -> {
                COMPUTE_COUNT.incrementAndGet();
                System.out.println(
                        "Computing on " + Thread.currentThread().getName()
                );
                return "initialized";
            });

    public static void main(String[] args) throws InterruptedException {
        int threadCount = 8;
        var ready = new CountDownLatch(threadCount);
        var start = new CountDownLatch(1);
        var done = new CountDownLatch(threadCount);

        for (int i = 0; i < threadCount; i++) {
            Thread.ofPlatform().start(() -> {
                ready.countDown();
                try {
                    start.await();
                    System.out.println(VALUE.get());
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } finally {
                    done.countDown();
                }
            });
        }

        ready.await();
        start.countDown();
        done.await();

        System.out.println("Compute count: " + COMPUTE_COUNT.get());
    }
}
```

Once all threads are released together, only one thread runs the supplier. The line `Compute count: 1` is the expected result when the supplier completes successfully. The order of `initialized` lines and thread names depends on JVM scheduling, so do not rely on log order to determine which thread won.

Atomicity and the happens-before relationship guarantee that initialized content is safely published to other threads. If the supplier constructs an object with `final` fields, threads receiving the object after `get()` succeeds will observe its initialized state safely.

## 5. Supplier Runs on the Caller Thread and Waiting Limitations

The thread executing the supplier is the chosen thread among those calling `get()`. Competing threads wait for the holder to be initialized or fail.

This leads to several limitations:

- If the supplier takes a long time, the first `get()` call also takes a long time.
- If the supplier blocks indefinitely, other threads waiting on the same lazy constant may also block indefinitely.
- Interrupting the computing thread does not cancel initialization. `LazyConstant.get()` does not clear the interrupt status and does not throw `InterruptedException` solely because a thread was interrupted.
- The API provides no timeout or cancellation for the supplier.
- Do not call back into the same lazy constant from the supplier in a way that creates recursion.

Therefore, a supplier is suited for object creation or data loading with bounded cost that completes within a reasonable time. For tasks requiring timeouts, cancellation, business-policy retries, or asynchronous coordination, design that mechanism in the service layer before placing the result into the holder. Do not use a lazy constant as a substitute for an executor or async API.

## 6. Return Values, Null, and Initialization Failures

A lazy constant cannot hold `null`. If the supplier returns `null`, Java 26 throws `NullPointerException`. If the application needs to represent a potentially absent result, store an `Optional<T>` instead of letting the supplier return null:

```java
import java.lang.LazyConstant;
import java.util.Optional;

record User(String id, String name) {}

static Optional<User> loadOptionalUser() {
    return Optional.ofNullable(findUser());
}

static final LazyConstant<Optional<User>> USER =
        LazyConstant.of(MyService::loadOptionalUser);
```

In Java 26 (JEP 526), if the supplier throws an exception, the throwable is propagated back to the thread calling `get()` and the lazy constant remains uninitialized. A subsequent `get()` call can retry running the supplier. Consequently, suppliers with side effects must be designed carefully: the first run may have partially created resources before failing, and the next attempt may repeat those side effects.

If the supplier directly or indirectly calls `get()` on the same lazy constant currently being initialized, Java 26 throws `IllegalStateException` and the holder remains uninitialized. Avoid dependency cycles; if multiple lazy constants depend on each other, map the dependency graph clearly and ensure there are no cycles.

### Important Differences When Upgrading to Java 27

Java 27 continues this feature under **JEP 531 – Lazy Constants (Third Preview)**. The API remains preview and has changed compared to JDK 26:

| Behavior | Java 26 – JEP 526 | Java 27 – JEP 531 |
|---|---|---|
| Supplier returns a valid value | Stores value; later calls reuse it | Stores value; later calls reuse it |
| Supplier returns `null` | Throws `NullPointerException`; no content | Transitions to error state; `get()` throws `NoSuchElementException` with `NullPointerException` as cause |
| Supplier throws unchecked exception or Error | Throwable is propagated; holder stays uninitialized and a later `get()` may retry | Holder transitions to error state; first failing `get()` throws `NoSuchElementException` with cause; later calls continue throwing `NoSuchElementException` without rerunning supplier |
| Supplier recursively calls the same lazy constant | Throws `IllegalStateException`; holder stays uninitialized | Transitions to error state; `get()` throws `NoSuchElementException` with `IllegalStateException` as cause |
| State-inspection API | Has `isInitialized()` and `orElse(T)` | Both methods removed from the preview API |

Therefore, do not port Java 26 exception-handling or state-checking code to Java 27 without re-reading the API specification. To keep examples easy to upgrade, favor the core path of `of(Supplier)` and `get()`; avoid relying on `isInitialized()` and `orElse()` since they no longer exist in the Java 27 API.

## 7. Composing Lazy Constants by Dependency Relationship

One lazy constant can obtain data from another lazy constant. When a value is requested at a dependent node, foundational values are initialized first if they do not exist yet.

```java
import java.lang.LazyConstant;

record DatabaseConfig(String url) {}
record Repository(DatabaseConfig config) {}
record Service(Repository repository) {}

public class ComponentGraph {
    private static final LazyConstant<DatabaseConfig> DATABASE =
            LazyConstant.of(() ->
                    new DatabaseConfig("jdbc:example:inventory")
            );

    private static final LazyConstant<Repository> REPOSITORY =
            LazyConstant.of(() ->
                    new Repository(DATABASE.get())
            );

    private static final LazyConstant<Service> SERVICE =
            LazyConstant.of(() ->
                    new Service(REPOSITORY.get())
            );

    public static Service service() {
        return SERVICE.get();
    }
}
```

When `service()` is called for the first time, initialization proceeds in this order:

1. `SERVICE.get()` invokes the supplier that creates `Service`.
2. `Service`'s supplier calls `REPOSITORY.get()`.
3. `Repository`'s supplier calls `DATABASE.get()`.
4. `DatabaseConfig` is created first, followed by `Repository`, and finally `Service`.

Subsequent calls reuse the stored values. This structure initializes components on demand, provided the dependency graph is acyclic. Dependency cycles can trigger initialization errors or class initialization failures, especially when holders are declared in static initializers.

## 8. Immutability and JVM Optimizations

A lazy constant allows the JVM to treat initialized content as a constant. Because the value cannot change after successful initialization, the JVM can apply constant folding and optimizations similar to certain optimizations for `final` fields.

For the JVM to apply this optimization, the API documentation describes a trusted reference path: from a `static final` field directly to the lazy constant, or from a `static final` field through trusted fields (such as `static final` fields, record fields, or final instance fields in hidden classes) to the lazy constant. Using the API does not guarantee that every JVM or every program will be constant-folded; this is an implementation optimization capability.

Distinguish two concepts:

- **Holder with immutable content binding:** once initialized, the lazy constant cannot replace the held object with another object.
- **Held object may be mutable:** if the content is an `ArrayList`, `Map`, or an object with setters, internal object state can still change. The lazy constant does not make that object immutable.

To share values safely across threads and benefit from optimizations, store immutable objects, such as records containing only immutable values or unmodifiable collections. Do not use a lazy constant to conceal a mutable object being updated by multiple threads.

Do not claim that a lazy constant is always faster than a `final` field or always accelerates startup. Benefits depend on value creation cost, actual access frequency, reference path, and JVM optimization capability. Benchmark on your actual JDK, workload, and deployment architecture.

## 9. Memory Management and Design Limitations

A lazy constant holds a strong reference to its content after initialization. The content cannot be cleared or reset; as long as the holder remains reachable, the held object also remains reachable. This can retain large amounts of memory longer than expected.

In addition:

- The factory holds a reference to the supplier at least until initialization succeeds; if a lambda captures a large object, that object may also be retained while awaiting initialization.
- After successful initialization, the supplier is no longer strongly held per Java 26 implementation notes and may become eligible for garbage collection.
- `LazyConstant` does not implement `Serializable`.
- Do not use lazy constants for caches requiring eviction, values needing refresh, user/request-scoped data, or resources that must be opened and closed periodically.
- Usage in static initializers can interact with class initialization order. Dependency cycles can cause initialization failures.
- Implementations are permitted to synchronize on the lazy constant itself; avoid locking directly or indirectly on the holder object.

A lazy constant suits long-lived data created once and retained until the holder is no longer used, such as shared parsers, metadata, immutable configuration, or a shared service component.

## 10. Compiling and Running on the Right JDK Version

`LazyConstant` is a preview API in both Java 26 and Java 27. Preview must be enabled at both compile time and runtime. No incubator module needs to be added because the API resides in the standard `java.base` module.

With JDK 26:

```bash
javac --enable-preview --release 26 -d out26 LazyConfigDemo.java
java --enable-preview -cp out26 LazyConfigDemo
```

With JDK 27:

```bash
javac --enable-preview --release 27 -d out27 LazyConfigDemo.java
java --enable-preview -cp out27 LazyConfigDemo
```

Both compilations must use the matching JDK. Class files compiled with Java 26 preview cannot run as valid preview class files on Java 27, or vice versa. Do not pass `--release 26` expecting to enable Java 26 preview on JDK 27; preview features are tied to the exact release.

Before diagnosing errors, check the actual toolchain:

```bash
java -version
javac -version
```

If another library or module uses Lazy Constants preview, the entire build and runtime pipeline of the application must align on JDK version and preview flags. For production software, introduce preview APIs only if the organization accepts the risk of source/binary behavior changes between releases and has an upgrade plan.

## 11. When Should You Use LazyConstant?

Consider it when a value has significant construction cost, is unnecessary at startup, and once created can remain unchanged throughout the holder's lifetime. Examples include configuration parsers, file-loaded metadata, regex matchers, or shared immutable components.

Unsuitable when:

- The value must be refreshed over time or per request.
- The supplier requires timeout, cancellation, or asynchronous execution.
- The result can change after initialization.
- The object requires periodic resource cleanup or has its own lifecycle, such as connections, streams, or transactions.
- Retaining the object strongly for the holder's full lifetime could cause excessive memory retention.
- Preview APIs are not permitted under the product's compatibility policy.

When you only need single initialization without deferral, a regular `final` field is simpler. When deferral is needed alongside retry, timeout, or refresh support, design an abstraction tailored to those semantics rather than forcing those requirements onto `LazyConstant`.

## References

1. [JEP 526 – Lazy Constants (Second Preview, Java 26)](https://openjdk.org/jeps/526)
2. [Oracle Java SE 26 API – LazyConstant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
3. [Oracle Java SE 26 – Lazy Constants](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html)
4. [Oracle – Significant Changes in JDK 26](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
5. [JEP 531 – Lazy Constants (Third Preview, Java 27)](https://openjdk.org/jeps/531)
6. [Oracle Java SE 27 API – LazyConstant](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html)
7. [Oracle Java SE 27 – Lazy Constants](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html)
8. [Oracle – JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
