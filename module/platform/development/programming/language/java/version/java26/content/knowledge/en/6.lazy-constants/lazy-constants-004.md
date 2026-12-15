# Creating with LazyConstant.of and Accessing with get

## Objectives

After this lesson, you will be able to:

- Explain why a value used only in certain execution paths should be lazily initialized.
- Create a `LazyConstant<T>` using `LazyConstant.of(Supplier)` and retrieve its content using `get()`.
- Distinguish the time of holder creation from the time of content computation.
- Understand `LazyConstant`'s guarantees for single initialization, thread safety, and data publication.
- Use `isInitialized()` and `orElse()` without accidentally triggering initialization.
- Recognize JDK 26 preview limitations and choose stable alternatives for production when needed.

## 1. The Problem: Wanting Both Lazy Initialization and an Immutable Value

An application often has objects needed only in certain cases: regular expression parsers, large metadata, configurations computed from multiple sources, routers, or components supporting an optional feature.

If all objects are created when the application starts, startup pays the cost even for components that may never be used. Yet if a field mutates from `null` to a real object, the code must check state on every access and ensure multiple threads do not concurrently create multiple copies.

Manual lazy initialization example:

~~~java
private Logger logger;

synchronized Logger logger() {
    if (logger == null) {
        logger = Logger.getLogger(MyService.class.getName());
    }
    return logger;
}
~~~

This approach works, but the field is no longer `final`; every access must go through the getter; synchronization can cause contention; and removing `synchronized` without another synchronization mechanism allows multiple threads to initialize concurrently. For values that do not need to change after creation, we want to keep the benefits of an immutable value while still deferring the initialization cost.

JDK 26 introduces the `java.lang.LazyConstant<T>` API in JEP 526. It is a holder whose content is computed on first access and cannot be replaced once initialized. The JVM can treat the initialized content as a constant to apply optimizations similar to a `final` field.

## 2. Creating a LazyConstant with LazyConstant.of

`LazyConstant.of` accepts a `Supplier<? extends T>` describing how to create the value:

~~~java
private static final LazyConstant<Pattern> EMAIL_PATTERN =
    LazyConstant.of(() -> Pattern.compile("[^@]+@[^@]+\\.[^@]+"));
~~~

When the declaration line above runs, the JVM creates the holder and stores the computing function. The expression `Pattern.compile(...)` is not called at that moment. The value is created only when the application requests it via `get()`.

A complete example:

~~~java
import java.lang.LazyConstant;
import java.util.regex.Pattern;

public final class EmailValidator {
    private static final LazyConstant<Pattern> EMAIL_PATTERN =
        LazyConstant.of(() -> Pattern.compile("[^@]+@[^@]+\\.[^@]+"));

    private EmailValidator() {}

    public static boolean isValid(String value) {
        return value != null
            && EMAIL_PATTERN.get().matcher(value).matches();
    }

    public static void main(String[] args) {
        System.out.println(EMAIL_PATTERN.isInitialized()); // false

        System.out.println(isValid("dev@example.com"));

        System.out.println(EMAIL_PATTERN.isInitialized()); // true
    }
}
~~~

The first call to `isValid` needs the regular expression, so `EMAIL_PATTERN.get()` triggers pattern compilation. Subsequent calls retrieve the same `Pattern` object. If the application never calls `isValid`, the cost of creating the pattern is never incurred.

In this example, `EMAIL_PATTERN` is a `static final` field. That structure also matches the conditions allowing the JVM to apply constant folding to `LazyConstant` once it has been initialized.

## 3. get() Initializes on First Access

`get()` both requests the content and ensures the holder has been successfully initialized before returning:

~~~java
LazyConstant<String> greeting =
    LazyConstant.of(() -> {
        System.out.println("Creating value");
        return "Hello";
    });

System.out.println("Holder created");
System.out.println(greeting.get());
System.out.println(greeting.get());
~~~

Output:

~~~text
Holder created
Creating value
Hello
Hello
~~~

The message "Creating value" appears only once. The first `get()` runs the computing function and stores the result. Subsequent calls return the same stored content without calling the function again.

Distinguish clearly:

| Operation | Creates Holder? | Computes Content? |
|---|---:|---:|
| Calling `LazyConstant.of(supplier)` | Yes | No |
| Calling `get()` when uninitialized | Holder already exists | Yes |
| Calling `get()` after initialization | Holder already exists | No, returns existing content |
| Calling `isInitialized()` | Creates nothing new | No |
| Calling `orElse(other)` | Creates nothing new | No |

Do not call `get()` inside a static initializer or constructor if the goal is to defer cost until actually needed. Calling it immediately during class or object initialization causes the computation to run at that time as well.

## 4. Checking State with isInitialized and orElse

`isInitialized()` indicates whether the content has been successfully created. This method does not trigger initialization:

~~~java
if (!EMAIL_PATTERN.isInitialized()) {
    System.out.println("Pattern has not been created yet");
}
~~~

`orElse(other)` returns the content if it is ready; otherwise, it returns the fallback value. This method also does not invoke the computing function:

~~~java
Pattern current = EMAIL_PATTERN.orElse(null);

if (current == null) {
    System.out.println("No pattern yet; do not initialize just to check");
}
~~~

The `other` argument may be `null`, but `LazyConstant` itself cannot hold `null` content. If the computing function returns `null`, `get()` throws `NullPointerException` and the holder remains uninitialized. If business logic needs to represent "no value", wrap the result in `Optional`:

~~~java
private static final LazyConstant<Optional<FeatureConfig>> CONFIG =
    LazyConstant.of(() -> loadConfig());
~~~

Where `loadConfig()` always returns a non-null `Optional`, which may be `Optional.empty()`.

Do not use the pattern `if (!isInitialized()) get()` to try to enforce single initialization. Between the two calls, another thread might already have initialized the holder. When you need the content, simply call `get()`; the API handles contention between threads automatically.

## 5. Safe Initialization Under Concurrent get Calls

`LazyConstant` guarantees atomic, at-most-once successful initialization. If multiple threads call `get()` concurrently on the same holder while it is uninitialized:

1. One thread is selected to run the computing function. The function runs on that same thread calling `get()`.
2. The remaining threads wait until initialization completes.
3. Once a result is produced, all threads receive the same initialized content.
4. The computing function is never called concurrently multiple times for the same successful initialization.

Example:

~~~java
private static final AtomicInteger CREATED = new AtomicInteger();

private static final LazyConstant<ServiceConfig> CONFIG =
    LazyConstant.of(() -> {
        CREATED.incrementAndGet();
        return ServiceConfig.load();
    });
~~~

Even if many requests call `CONFIG.get()` concurrently, the counter increments only once if initialization succeeds. `ServiceConfig` is an illustrative application-defined type.

Calling the computing function and initializing the content has a happens-before relationship with subsequent reads of the content. `final` fields inside the newly created object are safely published to other threads. Therefore, there is no need to add `volatile` or `synchronized` just to guard the same `LazyConstant`.

However, the thread-safety guarantee applies only to initialization and reference publication. If the held object has mutable state, `LazyConstant` does not automatically make operations mutating that object's state thread-safe.

## 6. Composing Dependent LazyConstants

A value can be constructed from one or more other lazy constants. This forms a dependency graph and initializes only the components needed for the active execution path.

~~~java
final class ApplicationComponents {
    private static final LazyConstant<DatabaseSettings> SETTINGS =
        LazyConstant.of(DatabaseSettings::load);

    private static final LazyConstant<DataSource> DATA_SOURCE =
        LazyConstant.of(() -> createDataSource(SETTINGS.get()));

    static DataSource dataSource() {
        return DATA_SOURCE.get();
    }

    private static DataSource createDataSource(DatabaseSettings settings) {
        return DataSourceFactory.create(settings);
    }
}
~~~

`DatabaseSettings`, `DataSource`, and `DataSourceFactory` are illustrative components. When `dataSource()` is called, the `LazyConstant` `DATA_SOURCE` begins initialization; during this process, `SETTINGS.get()` is called first to create the configuration if needed. If `SETTINGS` already has content, it is reused.

Avoid circular dependencies. If A's computing function calls B, and creating B in turn calls `A.get()`, `LazyConstant` detects the recursive call and throws `IllegalStateException`. The holder fails to initialize. Design the dependency graph unidirectionally or extract shared configuration into an independent component.

## 7. Errors in the Computing Function and Retry Capability

If the computing function throws an exception or error, `get()` propagates that failure to the caller and the `LazyConstant` remains uninitialized. A subsequent call to `get()` can run the computing function again:

~~~java
private static final AtomicInteger ATTEMPTS = new AtomicInteger();

private static final LazyConstant<ClientConfig> CLIENT_CONFIG =
    LazyConstant.of(() -> {
        if (ATTEMPTS.incrementAndGet() == 1) {
            throw new IllegalStateException("Configuration source temporarily unavailable");
        }
        return ClientConfig.load();
    });
~~~

In this example, the first call fails; the subsequent call can retry and succeed. Once successful, the value is retained for future accesses.

This has implications when the computing function has side effects. Do not assume the function runs strictly once in the entire lifecycle if it can fail. Design value creation to be safe for retries: verify and close temporary resources, avoid duplicate transactions, avoid irreversible business writes, or use an appropriate idempotency key.

`Supplier.get()` does not declare checked exceptions. If the initialization step calls an API that throws checked exceptions, convert the error according to application conventions, such as wrapping `IOException` into `UncheckedIOException`:

~~~java
private static final LazyConstant<byte[]> TEMPLATE =
    LazyConstant.of(() -> {
        try {
            return Files.readAllBytes(Path.of("template.bin"));
        } catch (IOException error) {
            throw new UncheckedIOException(error);
        }
    });
~~~

Do not catch and swallow exceptions while returning a dummy value just to let the holder initialize. When data is invalid or cannot be loaded, let the error be handled explicitly.

## 8. How LazyConstant Helps the JVM Optimize

Once initialized, the content of a `LazyConstant` cannot be replaced. Thus, the JVM can apply constant folding: eliminating some holder reads and using the observed value in optimized machine code.

An important condition in JDK 26 is having a reference path from a `static final` field to the `LazyConstant`, directly or through trusted fields permitted by the specification (such as record fields or final instance fields in hidden classes). Therefore, if you want the JVM to have the opportunity to optimize this way, place the holder in an explicit `static final` field:

~~~java
private static final LazyConstant<Pattern> ROUTE_PATTERN =
    LazyConstant.of(() -> Pattern.compile("/orders/[0-9]+"));
~~~

This is a JVM optimization capability, not a guarantee that every `get()` call will always be replaced with a constant on every JVM or execution path. The level of optimization depends on the implementation, initialization state, and JIT-compiled code.

`LazyConstant` also does not automatically make the held object deeply immutable. For example, if the holder contains an `ArrayList`, the reference to the list does not change, but the elements of the list can still change. Prefer truly immutable values or avoid exposing mutability if you want to leverage the constant model.

Lazy initialization can reduce startup time if the component is unused during that run. If the component is used immediately on the first request, the initialization cost moves into that request's execution path. Measure startup, first-access latency, and post-initialization performance; do not assume using `LazyConstant` makes every scenario faster.

## 9. Limitations to Keep in Mind

- **Cannot reset or clear content:** once initialized, `LazyConstant` holds the value until the holder is no longer reachable.
- **Holds a strong reference:** the holder retains its content; a long-lived static field can keep a large object in memory for the entire lifetime of the class loader.
- **Does not support null:** a supplier returning null causes `get()` to throw `NullPointerException`; use `Optional` to represent missing data.
- **No timeout or cancellation:** if the computing function blocks indefinitely, other threads calling `get()` may also wait indefinitely. Interrupting a thread does not cancel initialization.
- **Can fail and retry:** if the supplier throws an error, the holder remains uninitialized; a later call may rerun the supplier.
- **Does not automatically protect mutable state:** the holder's content reference does not change, but the held object itself may still be mutable.
- **Not Serializable:** do not use `LazyConstant` as part of data that needs direct serialization.
- **Caution with locking and class initialization:** implementations are permitted to synchronize on the `LazyConstant` itself; avoid synchronizing directly or indirectly on the holder. Dependency cycles in static initializers can cause class initialization errors.
- **Do not use for values needing refresh:** dynamic configurations, expiring data, caches needing invalidation, or results varying per user/request do not fit a constant initialized once.

## 10. Enabling Preview and Running on JDK 26

`LazyConstant` is a **preview API** in JDK 26 under JEP 526 (Second Preview). It resides in `java.lang` inside module `java.base`, yet preview still must be enabled at both compile time and runtime. No incubator module needs to be added.

For `EmailValidator.java`, use JDK 26 itself:

~~~bash
javac --release 26 --enable-preview -d out EmailValidator.java
java --enable-preview -cp out EmailValidator
~~~

If running via an IDE or build tool, configure both the compiler and test/run JVMs with `--enable-preview`, and set source/release to 26. Enabling preview only in the compiler while forgetting runtime prevents the program from loading preview-dependent classes. Class files using Java SE 26 preview features are also tied to that release and cannot be moved to another JDK by default.

Preview features may change or be removed in a future release. Therefore, do not expose `LazyConstant` in public APIs, shared libraries targeting multiple JDK versions, or production systems requiring long-term compatibility unless you accept the preview dependency risk.

## 11. Stable Alternatives When Preview Cannot Be Used

If you only need a static lazy singleton, Java already has the initialization-on-demand holder idiom:

~~~java
final class SharedConfig {
    private SharedConfig() {}

    private static class Holder {
        static final Config INSTANCE = Config.load();
    }

    static Config get() {
        return Holder.INSTANCE;
    }
}
~~~

The nested class `Holder` is initialized only when `get()` first references `Holder.INSTANCE`. Java's class initialization mechanism guarantees thread safety. This is a stable pattern for a static singleton when class initialization semantics are acceptable.

For a per-instance lazy field, you can use a synchronized getter or a properly implemented `volatile` double-checked locking pattern. Choose the approach based on object lifecycle and concurrency needs; do not write a custom cache using a `null` sentinel unless thread safety and initialization errors are properly handled.

A plain `Supplier<T>` is also not equivalent to `LazyConstant`: each call to `supplier.get()` may re-run the computation. If you want to memoize a supplier, use a tested, stable memoization abstraction with clear semantics for concurrency, errors, and null.

## 12. When Should You Use LazyConstant?

| Scenario | Suitability | Reason |
|---|---|---|
| Expensive patterns, parsers, or metadata used in only some flows | Suitable | Defers cost until first use and reuses the result. |
| Immutable configuration computed once | Suitable if long-term lifecycle fits | Content is stable once created. |
| Components with clear, acyclic dependencies | Suitable | Can build the dependency graph on demand. |
| Configurations needing reload or caches needing expiration | Unsuitable | Content cannot be replaced or removed after init. |
| Connections/sockets/file handles needing closing | Usually unsuitable | `LazyConstant` does not manage resource closing lifecycles. |
| Initialization that may wait on network for a long time | Needs consideration | The first thread performs creation; other threads may have to wait. |
| Public APIs running across multiple JDKs | Should not depend on preview | Preview features do not guarantee cross-release compatibility. |

Before choosing `LazyConstant`, determine whether the value is truly immutable, used frequently enough to justify keeping in memory, safely initializable once, and able to tolerate first-access latency.

## Conclusion

`LazyConstant.of(Supplier)` creates an unpopulated holder; `get()` computes the value on first access and returns the same value on subsequent calls. JDK 26 guarantees at-most-once successful initialization and safe publication across threads. `isInitialized()` and `orElse()` allow observing state without triggering value creation. However, `LazyConstant` in JDK 26 remains a preview feature under JEP 526; use it to experiment on JDK 26 and consider stable lazy initialization patterns when long-term production compatibility is required.

## References

- [JEP 526: Lazy Constants (Second Preview)](https://openjdk.org/jeps/526)
- [Java 26 API – LazyConstant](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html)
- [Java 26 Core Libraries Guide – Lazy Constants](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html)
- [Java 26 Preview API List](https://docs.oracle.com/en/java/javase/26/docs/api/preview-list.html)
- [Java 26 javac Command – --enable-preview](https://docs.oracle.com/en/java/javase/26/docs/specs/man/javac.html)
- [Java 26 JVM Specification – Preview Features](https://docs.oracle.com/en/java/javase/26/docs/specs/jvms/jvms-1.html)
