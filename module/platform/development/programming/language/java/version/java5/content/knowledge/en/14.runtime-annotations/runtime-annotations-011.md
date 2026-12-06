# Lookup Overhead and Caching Annotation Metadata

## 1. Why care about annotation lookup overhead?

In many Java applications, annotations are the way to declare metadata for a class, method, or field. For instance, a library might scan for methods marked `@Handler` to build a routing table, or look up `@Retry` to read retry settings.

The annotation mechanism has existed since Java 5 and remains widely used in modern Java. When an annotation type is declared `@Retention(RetentionPolicy.RUNTIME)`, a program can read its metadata using the Java Reflection API, for example:

```java
MyPolicy policy = MyService.class.getAnnotation(MyPolicy.class);
```

A single lookup is usually not a major issue. However, reading annotations repeatedly along high-throughput request paths can generate unnecessary work, especially when the application also has to locate methods, iterate over annotation sets, read elements, and construct corresponding configurations.

**The goal of this lesson** in the **Runtime Annotations** chapter of module `JAVA_VERSION_JAVA5` is to understand exactly which costs matter, when caching is worthwhile, how to manage caches safely, and the limits of caching. The examples use standard APIs that remain useful in modern Java, avoiding reliance on obsolete techniques or libraries.

**Important principle:** do not assume `getAnnotation()` is always slow. The JVM and core Java libraries may perform optimizations or reuse internal metadata. Application-level caching is only valuable when it eliminates real work without introducing memory, correctness, or concurrency issues.

## 2. How does annotation lookup work at runtime?

Example annotation definition:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ServicePolicy {
    String owner();
    int timeoutSeconds() default 30;
}
```

Applied to a class:

```java
@ServicePolicy(owner = "orders-team", timeoutSeconds = 15)
final class OrderService {
}
```

Reading metadata:

```java
ServicePolicy policy = OrderService.class.getAnnotation(ServicePolicy.class);

if (policy == null) {
    throw new IllegalStateException("Thiếu @ServicePolicy");
}

String owner = policy.owner();
int timeout = policy.timeoutSeconds();
```

`policy` itself is an object implementing the annotation type's interface; the program reads elements by calling `owner()` and `timeoutSeconds()`. Annotations do not create timeouts, enforce permissions, or drive behavior on their own: that is the responsibility of code reading and using the metadata.

### 2.1. Levels of work to distinguish

| Work | Example | What may occur |
| --- | --- | --- |
| Identifying the target element | `SomeClass.class`, `Class.getDeclaredMethod(...)` | Searching or creating the matching reflective object |
| Looking up the annotation | `type.getAnnotation(ServicePolicy.class)` | Inspecting metadata, using internal JDK structures |
| Accessing annotation elements | `policy.owner()` | Returning values, handling proxies or annotation arrays depending on element |
| Interpreting metadata into app configuration | `new HandlerConfig(owner, timeout)` | Allocating objects, validating rules, merging configuration |
| Executing configured behavior | Running handler, retrying, logging | Business logic's own cost, typically larger than the lookup |

You must distinguish **reflection API cost** from **the cost of work the application itself performs after reflective reads**. For example, scanning all methods of a class and parsing many annotations can be costlier than looking up one known annotation on a `Class<?>`.

There is no general guarantee in the Java Language Specification that `getAnnotation()` has constant time complexity or a fixed duration. Actual cost depends on JDK version, class-loading state, element types, annotation count, extracted data, and how the code uses the API.

### 2.2. Common APIs

`java.lang.reflect.AnnotatedElement` is the common interface for many elements capable of reading annotations, including `Class`, `Method`, `Field`, `Constructor`, and `Package`.

| API | Meaning | Notes |
| --- | --- | --- |
| `getAnnotation(A.class)` | Gets annotation by type or `null` | For classes, may consider `@Inherited` per API contract |
| `getDeclaredAnnotation(A.class)` | Gets **directly declared** annotation or `null` | Suitable when class inheritance should not be considered |
| `isAnnotationPresent(A.class)` | Checks presence | Not guaranteed to be cheaper than `getAnnotation()` |
| `getAnnotations()` | Gets array of present annotations | Avoid calling if only one known type is needed |
| `getDeclaredAnnotations()` | Gets array of directly declared annotations | Caller must still filter by type if needed |
| `getAnnotationsByType(A.class)` | Gets annotations by type, including repeatable rules | May return an array; use when all repeated annotations are needed |

**Choose the API by semantics before optimizing.** `getDeclaredAnnotation` is not completely equivalent to `getAnnotation` on classes involving `@Inherited`. For methods, an annotation placed on a superclass method is not automatically propagated to an overriding method merely because the annotation type has `@Inherited`.

If you only need to ask whether a class has `@ServicePolicy`, `isAnnotationPresent(ServicePolicy.class)` expresses intent clearly. Do not assume calling this method is definitely faster than retrieving the annotation: you still must measure in the real environment.

## 3. Why can repeated lookups be wasteful?

A common pattern is checking metadata on every request:

```java
static int timeoutFor(Class<?> serviceType) {
    ServicePolicy policy = serviceType.getAnnotation(ServicePolicy.class);
    return policy != null ? policy.timeoutSeconds() : 30;
}
```

Suppose a fixed endpoint is called many times per second. The class's signature and annotations do not change during normal requests, yet the code above still goes through reflection APIs to find the exact same information.

There are three common approaches:

1. **Read once at initialization:** if the set of classes to process is known, build configurations and routing tables at application startup, then use the constructed configuration objects.
2. **Look up on demand and cache:** when classes or methods are discovered incrementally, use a cache with an appropriate lifecycle and key.
3. **Look up directly:** for rarely executed admin code, small element counts, or APIs off hot paths, the simplest approach may be no cache at all.

Adding a cache does not automatically make all code paths faster. The cache itself has key-lookup, memory-retention, synchronization, and refresh costs. A lookup that is already cheap may not justify this overhead.

### 3.1. Which data should be cached?

It is usually better to cache the **business interpretation result** rather than caching the annotation object alone:

```text
Class/Method
   |
   v
Tra cứu annotation + xác thực giá trị
   |
   v
Tạo cấu hình bất biến (Policy, HandlerMetadata, ...)
   |
   v
Cache cấu hình đã xử lý
   |
   v
Yêu cầu tiếp theo dùng cấu hình trực tiếp
```

For example, if the program always needs `owner` and `timeoutSeconds`, keeping a configuration object with those two fields avoids repeating both the lookup and data-interpretation steps.

Some annotations have array elements, such as `String[] roles()`. The annotation API returns arrays under immutability-preserving contracts. When placing those values into a shared cached configuration, copy them or convert them to an immutable structure so callers cannot accidentally mutate shared data.

## 4. Designing a cache: keys, values, and lifecycle

Before picking `Map` or `ClassValue`, clearly define the **key** and **value** the application needs to hold.

| Question | Example choices | Why it matters |
| --- | --- | --- |
| Where is metadata attached? | `Class<?>`, `Method`, `Field` | Each element kind has different identification and semantics |
| Which annotation needs to be read? | `ServicePolicy.class`, `Retry.class` | With multiple annotation types, the cache must distinguish them |
| Which lookup API is used? | Declared, inherited, repeatable | Results can vary depending on query rules |
| What is the cached value? | Immutable DTO, `Optional<T>`, sentinel | Avoids reprocessing or confusing absent data |
| How long does the cache live? | Per request, per component, application-wide | Affects memory and correctness |
| Is there dynamic class loading? | Plugins, containers, multiple classloaders | Holding `Class`/`Method` too long can prevent class unloading |

A `Class<?> → Metadata` cache fits if reading only **one fixed annotation type** per class. To cache all annotation types and multiple query modes, you cannot use `Class<?>` alone as the key while ignoring annotation type or lookup mode.

This can be expressed clearly as:

```text
CacheKey = (phần tử phản chiếu, kiểu annotation, quy tắc tra cứu)
CacheValue = metadata đã chuẩn hóa hoặc trạng thái "không có"
```

When a cache is designed specifically for a single annotation and a single element kind, some parts of the key are already fixed inside the cache manager and can be omitted from the actual key.

## 5. Class-scoped caching with ClassValue: a useful choice in modern Java

`java.lang.ClassValue<T>` was added in **Java 7**. It allows associating a computed value with a `Class<?>` object without the application having to manually maintain a long-lived `HashMap<Class<?>, T>`. This is worth considering when metadata needs to be cached **per class**, especially if the program has multiple classloaders.

The following example uses `ClassValue` to cache configuration read from `@ServicePolicy`. Data is transferred into an immutable object before storage.

### 5.1. Runnable example: RuntimeAnnotationCacheDemo.java

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.concurrent.atomic.AtomicInteger;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface ServicePolicy {
    String owner();
    int timeoutSeconds() default 30;
}

public class RuntimeAnnotationCacheDemo {
    @ServicePolicy(owner = "orders-team", timeoutSeconds = 15)
    static final class OrdersService {
    }

    static final class PlainService {
    }

    // Đối tượng bất biến, không giữ tham chiếu tới annotation proxy.
    static final class PolicyInfo {
        final boolean present;
        final String owner;
        final int timeoutSeconds;

        PolicyInfo(boolean present, String owner, int timeoutSeconds) {
            this.present = present;
            this.owner = owner;
            this.timeoutSeconds = timeoutSeconds;
        }
    }

    // Chỉ dùng để quan sát số lần tính trong ví dụ đơn luồng.
    static final AtomicInteger calculations = new AtomicInteger();

    static final ClassValue<PolicyInfo> POLICIES =
            new ClassValue<PolicyInfo>() {
        @Override
        protected PolicyInfo computeValue(Class<?> type) {
            calculations.incrementAndGet();

            ServicePolicy annotation =
                    type.getAnnotation(ServicePolicy.class);

            if (annotation == null) {
                // Cache cả trường hợp annotation không xuất hiện.
                return new PolicyInfo(false, "", 30);
            }

            if (annotation.timeoutSeconds() <= 0) {
                throw new IllegalArgumentException(
                    "timeoutSeconds phải > 0 trên " + type.getName()
                );
            }

            return new PolicyInfo(
                true,
                annotation.owner(),
                annotation.timeoutSeconds()
            );
        }
    };

    public static void main(String[] args) {
        PolicyInfo first = POLICIES.get(OrdersService.class);
        PolicyInfo second = POLICIES.get(OrdersService.class);
        PolicyInfo missing = POLICIES.get(PlainService.class);

        System.out.println("sameInfo=" + (first == second));
        System.out.println("owner=" + first.owner);
        System.out.println("timeout=" + first.timeoutSeconds);
        System.out.println("plainHasPolicy=" + missing.present);
        System.out.println("computations=" + calculations.get());
    }
}
```

Compile and run with JDK 7 or later:

```bash
javac RuntimeAnnotationCacheDemo.java
java RuntimeAnnotationCacheDemo
```

Expected single-threaded output:

```text
sameInfo=true
owner=orders-team
timeout=15
plainHasPolicy=false
computations=2
```

Analysis:

1. `POLICIES.get(OrdersService.class)` looks up the value associated with the `OrdersService` class.
2. When data is not yet present, `computeValue` reads the annotation, validates `timeoutSeconds`, and builds a `PolicyInfo`.
3. Subsequent calls for the same `Class<?>` return the associated value. In the single-threaded example, `first == second` is `true`.
4. `PlainService` lacks `@ServicePolicy`, yet is still cached using a `PolicyInfo` with `present == false`. This is **negative caching**, avoiding repeated lookups for absence.
5. After two distinct classes, the `calculations` counter equals `2` in this single-threaded run.

**Concurrency note:** `ClassValue.computeValue` **may be invoked multiple times for the same class when threads race**, even though subsequent `get` calls settle on the associated value. Therefore, never put side effects that are unsafe to repeat (like sending emails, writing transactions, or incrementing business sequences) inside `computeValue`. The counter in the example only observes calculations in a single-threaded scenario and cannot be used to assert "exactly once" under all loads.

### 5.2. Why does ClassValue help lifecycle management?

If you use a static `ConcurrentHashMap<Class<?>, PolicyInfo>` that lives for the entire lifetime of the JVM, every `Class<?>` key is held by a strong reference. In plugin environments or applications that swap classloaders, old keys can keep classes and classloaders in memory longer than desired.

`ClassValue` associates values with classes and manages lifecycle alongside `Class` objects, avoiding the need for the application to maintain a global `Class<?>`-keyed table itself. It also provides `remove(Class<?>)` when an existing association must be discarded.

Even so, `ClassValue` is not a solution for every cache type:

- It suits **keys of `Class<?>`**, not individual `Method`/`Field` instances.
- A cached value published elsewhere can still extend the lifetime of objects it references.
- If another component continues holding direct references to the class or classloader, `ClassValue` cannot clear those references for the application.
- Changing policy in external data does not automatically change annotations or cached results; an appropriate configuration and invalidation strategy is required.

## 6. Method-scoped caching with ConcurrentHashMap

When metadata is attached to individual methods, a simple `ClassValue<Metadata>` like the previous example is no longer granular enough. A direct solution is `ConcurrentHashMap<Method, Metadata>` within a **managed lifecycle scope**, such as an application registry.

### 6.1. Caching both present and absent results

Suppose we have the following annotation:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.METHOD)
@interface RetryBudget {
    int attempts();
}
```

One way to cache metadata:

```java
import java.lang.reflect.Method;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

final class RetryMetadataCache {
    private final ConcurrentMap<Method, Optional<Integer>> attemptsByMethod =
            new ConcurrentHashMap<>();

    Optional<Integer> attemptsFor(Method method) {
        return attemptsByMethod.computeIfAbsent(method, m -> {
            RetryBudget annotation =
                    m.getDeclaredAnnotation(RetryBudget.class);
            return annotation == null
                    ? Optional.empty()
                    : Optional.of(annotation.attempts());
        });
    }

    void clear() {
        attemptsByMethod.clear();
    }
}
```

Explanation:

- `Method` serves as the key because the annotation is placed on each **method declaration**.
- `getDeclaredAnnotation` inspects only annotations directly declared on that method; this avoids misunderstandings about annotation inheritance on overriding methods.
- `Optional<Integer>` represents both cases: `@RetryBudget` present and absent. `ConcurrentHashMap` does not accept `null` values, so `null` cannot be used to cache absence.
- `computeIfAbsent` populates the value when the key is missing, supporting concurrent access per the `ConcurrentHashMap` contract.
- `clear()` allows releasing the table when the registry reaches the end of its lifecycle or when the system decides to rebuild metadata.

**Important limitation:** if `RetryMetadataCache` is a static field living as long as the JVM and receives `Method` objects from plugins repeatedly loaded and unloaded, `Method` keys can hold references to declaring classes and classloaders. In that case, manage cache lifecycle or switch to a per-class cache with an appropriate sub-structure instead of letting the table grow unboundedly.

### 6.2. Why use computeIfAbsent carefully?

The function supplied to `computeIfAbsent` should compute metadata **quickly, deterministically, and without unexpected side effects**. Avoid calling back into the same cache recursively, avoid slow operations or unnecessary I/O, and do not assume exceptions are cached.

If the computation function throws an exception, no mapping is typically established; later calls may recompute and throw again. Validate and report configuration errors at startup if possible.

When a cached value depends on multiple conditions (e.g., class and method annotations, configuration precedence), combine that interpretation into a single function and cache the **final result**, rather than arbitrarily caching intermediate results with different semantics.

## 7. Choosing the right lookup semantics to avoid caching wrong data

A fast cache that returns wrong metadata will cause errors on every subsequent request.

### 7.1. Inherited annotations on classes

An annotation may be declared `@Inherited`. In that case, for queries permitted by Java, `Class.getAnnotation(A.class)` on a subclass can return an annotation inherited from a superclass; `getDeclaredAnnotation(A.class)` searches only on the subclass itself.

```java
import java.lang.annotation.Inherited;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;

@Inherited
@Retention(RetentionPolicy.RUNTIME)
@interface Region {
    String value();
}

@Region("ap-southeast")
class ParentService {
}

class ChildService extends ParentService {
}

// ChildService.class.getAnnotation(Region.class) != null
// ChildService.class.getDeclaredAnnotation(Region.class) == null
```

If caching both lookup styles, distinguish **declared mode** from **inherited mode**. `@Inherited` only has inheritance semantics on classes; it does not automatically make annotations on methods, interfaces, or packages inherited in the same way.

### 7.2. Repeatable annotations and multiple results

Since Java 8, `@Repeatable` allows the same annotation type to appear multiple times on a single declaration. The `getAnnotationsByType(...)` API is designed to return annotations per repeatable rules, unlike retrieving only a single annotation with `getAnnotation(...)`.

If business logic needs **all** permissions, routes, or labels, caching only a single annotation loses data. Use the right API and store an **immutable list** of all normalized values.

### 7.3. Metadata can come from multiple levels

A framework might construct policy by precedence:

```text
Annotation trên method
        |
        v
Nếu vắng, xem annotation trên class
        |
        v
Nếu vắng, sử dụng cấu hình mặc định
```

This is an **application-specific rule**, not the default behavior of all Reflection APIs. Once effective policy is computed across multiple levels, cache the final result keyed by the exact method and class involved. Do not take a "does it have a direct annotation?" result and treat it as "what is the effective policy?"

## 8. Memory, classloaders, and cache invalidation

### 8.1. Risks of retaining memory too long

A global strong cache like:

```java
static final ConcurrentMap<Class<?>, Object> cache =
        new ConcurrentHashMap<>();
```

has no key limit and never expires. In applications with dynamic class loading, it can retain many `Class` objects, preventing classloader garbage collection. `Method` or `Field` keys can also pin related classes.

Memory consumed by a cache is not just its entries: values may contain arrays, lists, metadata objects, references to Java types, or plugin callbacks. Even with weak-key caches, examine **whether values hold back-references to keys**, because strong references from values can defeat memory reclamation.

### 8.2. Lifecycle-appropriate strategies

| Context | Commonly suitable approach |
| --- | --- |
| Fixed set of classes, long-running application | Initialize metadata registry once and reuse |
| Metadata lookup by `Class<?>`, dynamic classloaders | Consider `ClassValue` |
| Lookup by `Method` in a short-lived component | `ConcurrentHashMap<Method, Metadata>` scoped to component lifecycle |
| Plugins loaded/unloaded repeatedly | Keep cache inside plugin/registry and close/clear on unload; audit long-lived references |
| Data read from runtime-changing configuration | Separate static annotation metadata cache from dynamic configuration cache; refresh explicitly |

### 8.3. When must a cache be refreshed?

Normally, annotations on a loaded class are fixed metadata per compiled code. However, an application can **reload classes with a new classloader**, swap modules/plugins, or modify data used to interpret annotations.

For example, `@ServicePolicy(timeoutSeconds = 15)` does not change on its own simply because a configuration database now sets timeout to `20`. If an effective policy is built from both annotations and runtime configuration, the cache for that policy needs an invalidation/versioning mechanism when configuration sources change.

There are two distinct layers of data:

- **Bytecode metadata:** typically stable over the lifetime of a loaded `Class<?>`.
- **Effective policy from multiple sources:** may change without reloading classes.

Therefore, do not equate annotation caching with caching the entire application configuration.

## 9. Measure performance properly before optimizing

**Do not assign a fixed number** such as "reflection is N times slower" to every system. Every situation has different element counts, libraries, JVMs, and frequencies.

To evaluate whether to cache, follow this sequence:

1. **Identify hot paths:** take a real request and inspect whether code repeatedly calls `getAnnotation`, `getAnnotations`, scans `getDeclaredMethods`, or constructs metadata.
2. **Profile:** separate time spent finding methods, reading annotations, converting metadata into configuration, and running business logic.
3. **Establish a baseline:** measure the current version without added caching.
4. **Compare against cache designs:** read once at startup, `ClassValue`, or per-`Method` cache.
5. **Measure memory too:** entry counts, retained data volume, class/classloader unloadability, and startup cost.
6. **Test realistic scenarios:** multithreading, multiple classloaders, plugin churn rate, and cases where annotations are absent.

When microbenchmarking a specific operation, use **JMH** (Java Microbenchmark Harness) with a carefully designed workload. A raw `for` loop timed with `System.nanoTime()` is easily distorted by JIT compilation, dead-code elimination, warm-up, GC activity, and internal cache state. Results from a naive measurement are insufficient to draw conclusions.

In particular, if the JDK already caches part of reflection metadata, adding an outer cache may primarily save **the step converting metadata into configuration** rather than all assumed bytecode-reading costs.

## 10. Optimizing for correctness: common errors

### 10.1. Forgetting runtime retention

```java
@interface NoRuntimeTag {
}

// Khi không có @Retention(RUNTIME), mặc định retention là CLASS:
// SomeType.class.getAnnotation(NoRuntimeTag.class) trả null.
```

A cache cannot fix an annotation that is absent at runtime. If reflection is needed, declare `@Retention(RetentionPolicy.RUNTIME)` properly and include the metadata in the build artifact.

### 10.2. Using null directly as a ConcurrentHashMap value

```java
// Không hợp lệ với ConcurrentHashMap: map không chấp nhận null value.
// cache.put(method, null);
```

Use `Optional.empty()`, a sentinel object, or a result type with an explicit `present` flag to cache "annotation absent."

### 10.3. Using the wrong cache key

```java
// Ví dụ rủi ro:
// Map<String, PolicyInfo> byName = ...;
// byName.put(serviceClass.getName(), info);
```

Two classloaders can load classes with the **same name yet different actual types**. A global cache keyed solely by `Class.getName()` can expose one classloader's metadata to another classloader.

Prefer `Class<?>` or `Method` keys when metadata belongs to that exact reflective object, paired with an appropriate lifecycle strategy.

### 10.4. Caching mutable data and returning it directly

```java
@interface Permissions {
    String[] value();
}
```

If `Permissions.value()` is parsed into an `ArrayList<String>` and that list is cached, returning the exact same mutable list to all callers allows one caller to corrupt data seen by others.

Create an immutable configuration or return defensive copies as needed. For example, use `List.copyOf(...)` (Java 10+) when elements are non-`null`, or equivalent immutable alternatives supported by the project's Java version.

### 10.5. Forgetting lifecycle management with plugins

A `static Map<Method, ...>` living for the JVM's lifetime and accumulating metadata across multiple plugin loads can prevent old classloaders from being garbage collected. Design explicit plugin/registry teardown events, or use a class-scoped caching mechanism.

### 10.6. Recomputing because missing-annotation results were not cached

If a method carries no annotation, calling `getAnnotation(...)` and getting `null` repeatedly is still work. When absence rates are high, cache **absent results** using a sentinel or `Optional.empty()`, while keeping proper cache lifecycle management.

### 10.7. Reading the same annotation with the wrong inheritance rule

`getAnnotation`, `getDeclaredAnnotation`, and `getAnnotationsByType` have different rules, especially for classes using `@Inherited` and repeatable annotations. Define clearly **which operation's result** the cache stores and do not arbitrarily substitute a single cached value across different lookup modes.

## 11. Self-check exercise

Consider the annotation and two classes:

```java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
@interface Endpoint {
    String value();
}

@Endpoint("/orders")
class OrderEndpoint {
}

class HealthEndpoint {
}
```

Suppose there is a cache:

```java
static final ClassValue<String> ROUTE = new ClassValue<String>() {
    @Override
    protected String computeValue(Class<?> type) {
        Endpoint route = type.getAnnotation(Endpoint.class);
        return route == null ? "<none>" : route.value();
    }
};
```

**Questions:**

1. What do `ROUTE.get(OrderEndpoint.class)` and `ROUTE.get(HealthEndpoint.class)` return?
2. Why store `"<none>"` or an absence marker when the annotation does not exist?
3. When two threads concurrently call `ROUTE.get(OrderEndpoint.class)` before the cache is populated, can you assert that `computeValue` runs exactly once?
4. If a static `ConcurrentHashMap<Class<?>, String>` continually receives classes from unloaded plugins, what risk can arise?
5. If you want to read `@Endpoint` on individual methods rather than classes, can a class-keyed `ClassValue<String>` like the example distinguish every method?
6. When runtime URL configuration is updated in the database, does caching the string read from `@Endpoint` automatically reflect the new configuration?

**Suggested answers:**

1. The results are `"/orders"` and `"<none>"` respectively.
2. Recording the absent case avoids repeating reflective lookups when a class lacks the annotation.
3. **No.** `ClassValue.computeValue` can run more than once under contention; do not put side effects requiring exactly-once execution in this method.
4. A cache with strong-referenced keys can retain `Class`/classloaders in memory, leading to increased memory usage and blocking class unloading.
5. **Insufficient.** You need keys or structures capable of distinguishing each `Method`, such as designing a per-class cache holding a method map or a `Method` cache with explicitly managed lifecycle.
6. **No.** Annotations are metadata compiled into classes; runtime configuration data requires a separate merging and refresh mechanism.

## 12. References

- [Java SE API — AnnotatedElement](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AnnotatedElement.html): contracts for annotation, declared, inherited, and repeatable lookup methods.
- [Java SE API — ClassValue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ClassValue.html): associating values with `Class<?>`, computing on miss, and lifecycle management.
- [Java SE API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent map and `computeIfAbsent`.
- [Java SE API — RetentionPolicy](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/annotation/RetentionPolicy.html): metadata retention policies.
- [OpenJDK — JMH](https://openjdk.org/projects/code-tools/jmh/): microbenchmarking tool for the JVM environment.

**Key takeaway:** runtime annotations are metadata read via reflection; the cost worth optimizing is usually **repeated lookup and interpretation on hot paths**. When caching is needed, prefer normalized configurations, choose semantically accurate keys, cache absent results too, and manage lifecycle by class or component. `ClassValue` suits `Class<?>`-keyed caches; `Method`-keyed caches require managing concurrency and classloader retention risks. Add optimizations only with real need and solid benchmark evidence.
