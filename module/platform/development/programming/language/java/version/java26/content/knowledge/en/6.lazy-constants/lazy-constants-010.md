# Relationship Between static final, Constant Folding, and Access Optimization

`static final` and *constant folding* are often mentioned together, yet they are not synonymous. A `static final` field can hold a stable reference to an object without being a compile-time constant. With **Lazy Constants** in Java 26, an application can defer creating content until first access and then inform the JVM that the content cannot change. When the reference structure satisfies the API's conditions, the JVM can optimize subsequent reads like reading a constant.

This topic belongs to the Lazy Constants chapter and connects to goals of optimizing startup, initializing objects on demand, while preserving access optimization potential after a value is created. Compile-time optimizations must be clearly distinguished from runtime JIT optimizations.

## 1. `static final` Is Not Always a Compile-Time Constant

In Java, a *constant variable* per the JLS is a `final` variable of primitive type or `String` initialized with a constant expression. A `static final` field is a common declaration form, yet the type and initializer expression requirements determine whether it is a constant variable.

```java
static final int MAX_RETRIES = 3;
static final String DEFAULT_SCHEME = "https";

static final Integer RETRIES = Integer.valueOf(3);
static final URI ENDPOINT = URI.create("https://api.example.com");
static final Logger LOGGER = Logger.getLogger("application");
```

| Declaration | Constant Variable per JLS? | Meaning |
| --- | --- | --- |
| `static final int MAX_RETRIES = 3` | Yes | Primitive `final`, initialized with a constant expression |
| `static final String DEFAULT_SCHEME = "https"` | Yes | `String final`, initialized with a constant expression |
| `static final Integer RETRIES = Integer.valueOf(3)` | No | Wrapper object, not primitive or `String` |
| `static final URI ENDPOINT = URI.create(...)` | No | Value computed via a method call during class initialization |
| `static final Logger LOGGER = ...` | No | Object reference assigned when the class initializes |

For constant variables, the compiler can inline the constant value directly at reference sites; the consumer's class file may contain the inlined value. Consequently, changing a `public static final` constant variable in a library and swapping only the JAR without recompiling consumers can leave consumers using the old value.

A `static final` field referencing an object has a different meaning: once the field is assigned, the reference cannot point to another object, yet the object it points to can still be mutable. That field does not become a constant expression merely by having the `final` keyword. The JIT may still optimize certain final field accesses when eligible, but that is a runtime optimization and differs from `javac` inlining constant variables.

## 2. Constant Folding Has Two Contexts

**Compile-time constant evaluation** occurs when the compiler can evaluate a constant expression per the JLS. Example:

```java
static final int BUFFER_SIZE = 1024 * 8;
static final String API_PREFIX = "https" + "://api.example.com";
```

These expressions can be evaluated at compile time because they use only valid constants. They do not need to wait for program execution.

**JIT constant folding** occurs when the JVM compiles hot code into machine code. If the JVM proves a value does not change, it can replace repeated reads with the known value, eliminating memory loads and enabling further optimizations. This is the context in which `LazyConstant` documentation uses the term *constant folding*.

With a Lazy Constant, the supplier is not executed upfront by `javac`. Content is computed for the first time when `get()` is called. Once the content is initialized, the JVM *may* optimize future reads if the reference to the Lazy Constant lies within a structure permitted by the API. Optimization depends on implementation, JIT, profiling, and compilation state; the API does not guarantee every `get()` is eliminated.

## 3. LazyConstant Combines Lazy Initialization with Stability

Starting in JDK 26, Java provides the preview API `java.lang.LazyConstant<T>`. It is a holder whose content is assigned at most once. `LazyConstant.of(Supplier)` creates the holder and stores how to compute the value; the first `get()` call performs the computation, stores the result, and returns it. Subsequent calls receive that same content.

```java
public class LazyConfigDemo {
    record Config(String endpoint) {
        static Config load() {
            System.out.println("Loading configuration...");
            return new Config("https://api.example.com");
        }
    }

    private static final LazyConstant<Config> CONFIG =
            LazyConstant.of(Config::load);

    static Config config() {
        return CONFIG.get();
    }

    public static void main(String[] args) {
        System.out.println("Application started");
        System.out.println(config().endpoint());
        System.out.println(config().endpoint());
    }
}
```

Illustrative output:

```text
Application started
Loading configuration...
https://api.example.com
https://api.example.com
```

In this example, when class `LazyConfigDemo` is initialized, the JVM creates the `LazyConstant` and stores supplier `Config::load`. `Config.load()` does not run at that moment. It runs only when the application calls `config()` for the first time. The next call receives the same `Config` already created.

The key point is that the **holder** and the **content** have different initialization times:

1. Class initialization: creates the `static final CONFIG` field and an unpopulated `LazyConstant`.
2. First access: `CONFIG.get()` runs the supplier and stores the content.
3. Subsequent accesses: returns the stored content; the supplier does not run again.
4. Once content is stable: the JVM may apply constant folding if the reference path satisfies optimization conditions.

`static final` here is part of a reference structure the JVM can trust. It does not mean `Config.load()` is evaluated at compile time.

## 4. Why Is static final the Anchor for Constant Folding?

The JVM is permitted to treat `LazyConstant` content as stable only when it can prove the reference path to the holder cannot change. Per the API Specification, constant folding may be applied when:

- There is a direct reference from a `static final` field to the `LazyConstant`; or
- There is a reference chain starting from a `static final` field, passing through one or more trusted fields to the `LazyConstant`.

Trusted fields explicitly noted by the API include:

- `static final` fields.
- `record` component fields.
- `final` instance fields in hidden classes.

Direct example:

```java
static final LazyConstant<Config> CONFIG = LazyConstant.of(Config::load);

static String endpoint() {
    return CONFIG.get().endpoint();
}
```

Example with a trusted chain through a record:

```java
record ConfigHolder(LazyConstant<Config> config) {}

static final ConfigHolder HOLDER =
        new ConfigHolder(LazyConstant.of(Config::load));

static String endpoint() {
    return HOLDER.config().get().endpoint();
}
```

The reference path in the second example is `static final HOLDER` → record component `config` → `LazyConstant`. A record component is a final field generated by the record, so this is a trusted chain described by the API documentation.

Do not overgeneralize that every `final` instance field is a trusted field. The API specifies `final` instance fields of hidden classes; a `final` instance field in an ordinary class does not automatically belong to the trusted fields list for this constant folding condition.

If the `LazyConstant` reference is stored in a mutable field, for example:

```java
static LazyConstant<Config> currentConfig = LazyConstant.of(Config::load);
```

then the reference path no longer has the required `static final` anchor. `LazyConstant` still preserves the property that content initializes at most once and `get()` still works, yet you cannot rely on the constant folding conditions described above.

## 5. How Do LazyConstant and static final Eager Initialization Differ?

| Value Storage Approach | When Content Is Computed | Can Content Change After Creation? | Optimization Opportunity |
| --- | --- | --- | --- |
| `static final` primitive/String constant variable | Compile time if it is a constant expression | No | Compiler can inline the value; JIT can optimize further |
| `static final` object reference | When the class initializes and initializer runs | Reference is immutable; object may be mutable | JIT can optimize final fields when eligible |
| `static final LazyConstant<T>` | On the first `get()` | Holder forbids replacing content after initialization | JVM can constant-fold content across a trusted reference path |
| Mutable field holding `LazyConstant` | On the first `get()` | `LazyConstant` content still initializes only once | Does not satisfy the `static final` anchor for the described optimization |

Eager initialization example:

```java
static final RoutingTable ROUTING_TABLE = RoutingTable.load();
```

`RoutingTable.load()` runs when the declaring class is initialized. If the application uses the routing table only in a rare execution path, this initialization time can increase startup or perform unnecessary work.

Lazy initialization example:

```java
static final LazyConstant<RoutingTable> ROUTING_TABLE =
        LazyConstant.of(RoutingTable::load);
```

The class only creates the holder initially; `RoutingTable.load()` waits until the first `get()` call. Once the content is created, the holder still retains a stable value and may qualify for JIT optimization on subsequent accesses.

## 6. Thread Safety and Safe Publication

`LazyConstant` guarantees atomic, at-most-once initialization. If multiple threads call `get()` concurrently while the holder is uninitialized:

- Only one thread is selected to run the computing function.
- Remaining threads wait until initialization completes or fails.
- After successful initialization, all threads receive the same content.
- Running the computing function and initializing the content has a *happens-before* relationship with reading the initialized content, so the object is safely published, including `final` fields of the newly created object.

The supplier runs on the thread selected to perform initialization, not on a background executor spawned by `LazyConstant`. If the supplier blocks indefinitely, other threads waiting on the same holder may also wait indefinitely. The API provides no timeout or cancellation for initialization. Interrupting the computing thread does not cancel initialization and `get()` does not throw `InterruptedException`.

Therefore, the supplier should have predictable execution time, avoid circular dependencies, and avoid tasks that could hang indefinitely. If the content requires I/O or network connections, weigh the impact when the first accessing thread must wait for that work.

## 7. Immutable Content Does Not Mean a Deeply Immutable Object

`LazyConstant` guarantees **the content held in the holder cannot be replaced with another content** once initialized. That does not automatically make the held object immutable.

Example:

```java
static final LazyConstant<List<String>> NAMES =
        LazyConstant.of(ArrayList::new);

static void addName(String name) {
    NAMES.get().add(name);
}
```

The reference to `ArrayList` never changes, yet the elements inside still change. Thus, a `LazyConstant<List<String>>` should not be regarded as an immutable collection simply because the holder is a lazy constant. `LazyConstant` also does not synchronize modifications to the object after publication; if multiple threads mutate the content concurrently, that object still needs its own thread-safety mechanism. If immutable data is needed, create an unmodifiable collection or use an appropriate immutable data type.

Putting an array in a `LazyConstant` also only stabilizes the reference to the array; it does not turn individual elements into constants and does not automatically speed up element reads. When per-element on-demand initialization is needed, evaluate lazy collections such as `List.ofLazy(...)` instead of expecting a `LazyConstant<T[]>` to optimize array elements.

Once content is initialized, `LazyConstant` holds a strong reference to it and has no reset or clear operation. If the holder lives for the lifetime of the class loader, the held object can live just as long. Placing large caches, request-bound objects, or resources needing closing into a static `LazyConstant` can cause unexpected memory retention.

A `LazyConstant` is not `Serializable`. Using it inside static initializers also requires attention to class initialization order; circular dependencies can cause initialization errors. For example, `A` lazily creating `B` while `B`'s constructor lazily calls `A` creates a recursive computation loop.

## 8. Error Behavior and API Changes Between JDK 26 and JDK 27

Lazy Constants remain preview in both JDK 26 and JDK 27, yet the API has changed. Do not copy JDK 26 examples and assume they compile verbatim on JDK 27.

| Item | JDK 26 — JEP 526, Second Preview | JDK 27 — JEP 531, Third Preview |
| --- | --- | --- |
| Initialization | `LazyConstant.of(Supplier)`; content computed in `get()` | Keeps the `of` and `get` model |
| State check | Has `isInitialized()` | Removed `isInitialized()` |
| Read if already populated | Has `orElse(other)` | Removed `orElse(other)` |
| Supplier throws unchecked exception | Exception propagated to caller; holder stays uninitialized and a later `get()` can retry | Holder transitions to error state; first call throws `NoSuchElementException` with cause, later calls keep throwing `NoSuchElementException` without rerunning supplier |
| Supplier returns `null` | Throws `NullPointerException`; holder has no content | Transitions to error state and throws `NoSuchElementException` with `NullPointerException` as cause |
| Factory receives a `LazyConstant` as `Supplier` | Implementation permitted to return that `LazyConstant` | `of` always creates a new `LazyConstant` |

In JDK 27, design computing functions so that errors are handled explicitly. Do not rely on calling `get()` again to retry after an initialization error. If retry is needed, place the retry policy in another layer and create a new attempt/holder per application design.

JDK 27 also adds `Set.ofLazy(...)` to the lazy collections group; `List.ofLazy(...)` and `Map.ofLazy(...)` have existed since JDK 26. These are related preview APIs, not replacements for a standalone `LazyConstant` in every scenario.

## 9. Enabling Preview on JDK 26 and JDK 27

`LazyConstant` is a preview API, not a permanent API. Preview must be enabled at both compile time and runtime, using the same JDK version for both steps.

With JDK 26:

```bash
javac --enable-preview --release 26 -d out src/LazyConfigDemo.java
java --enable-preview -cp out LazyConfigDemo
```

With JDK 27:

```bash
javac --enable-preview --release 27 -d out src/LazyConfigDemo.java
java --enable-preview -cp out LazyConfigDemo
```

Do not compile with JDK 26 and run those preview class files on JDK 27. Preview class files are tied to the release they were compiled with; when upgrading the JDK, read the target release's API Specification and recompile. Code using `isInitialized()` or `orElse()` in JDK 26 needs updating before moving to JDK 27.

## 10. When to Use It and When to Choose a Stable Approach?

Lazy Constants are suited for experimentation when an application has shared objects with significant creation cost needed by only a subset of execution flows and needing stable content after first creation. Examples include routing tables, shared parsers/configurations, environment-derived metadata, and service components used by only some endpoints.

However, `LazyConstant` remains preview in JDK 27. If production requires finalized APIs, you can use the initialization-on-demand holder idiom:

```java
public final class RoutingTables {
    private RoutingTables() {}

    private static class Holder {
        static final RoutingTable INSTANCE = RoutingTable.load();
    }

    public static RoutingTable get() {
        return Holder.INSTANCE;
    }
}
```

Class `Holder` is initialized only when `get()` is called for the first time. The JVM's class initialization mechanism guarantees thread safety and `INSTANCE` is `static final`. This is a current, standard Java technique requiring no preview flags; in return, it builds a singleton tied to class initialization and lacks the `LazyConstant` API model for composing holders in a dependency graph.

Do not replace every `static final` with `LazyConstant`. Keep constant variables for simple compile-time values, use eager `static final` when the object is always needed upon class initialization, and use `LazyConstant` only when deferring content brings clear benefits, preview APIs are acceptable, and its error/memory-retention semantics are understood.

## Key Points to Remember

- `static final` does not automatically mean a constant variable; the JLS treats only `final` primitives or `String` initialized with a constant expression as constant variables.
- A `static final` object reference is not a compile-time constant; the object can be mutable even though the reference cannot change.
- `LazyConstant` creates the holder upfront, computes content on the first `get()`, and initializes content at most once.
- JIT constant folding of `LazyConstant` is a runtime optimization, not `javac` executing the supplier at compile time.
- To qualify for folding, a reference path from `static final` directly or through trusted fields such as `static final`, record fields, or final instance fields in hidden classes is required.
- The JVM may optimize subsequent reads, yet there is no guarantee every `get()` is eliminated.
- `LazyConstant` provides thread safety and safe publication, though the supplier can make threads wait; there is no timeout/cancellation.
- JDK 26 uses JEP 526 Second Preview; JDK 27 uses JEP 531 Third Preview. The JDK 27 API removed `isInitialized()` and `orElse()` and changed error handling.
- When production requires stable APIs, the initialization-on-demand holder idiom remains a valid option without preview.

## References

- [JEP 526 — Lazy Constants (Second Preview)](https://openjdk.org/jeps/526) — goals and design in JDK 26.
- [JEP 531 — Lazy Constants (Third Preview)](https://openjdk.org/jeps/531) — preview changes in JDK 27.
- [LazyConstant, Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/LazyConstant.html) — `of`, `get`, thread safety, failure behavior, and constant folding conditions.
- [LazyConstant, Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/LazyConstant.html) — current API, trusted fields, and error state.
- [Lazy Constants, Java SE 26 Core Libraries](https://docs.oracle.com/en/java/javase/26/core/lazy-constants.html) — comparison of eager/lazy initialization, constant folding, and lazy collections.
- [Lazy Constants, Java SE 27 Core Libraries](https://docs.oracle.com/en/java/javase/27/core/lazy-constants.html) — current preview API and lazy collections.
- [JLS 26 §4.12.4 — final Variables](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.12.4) and [JLS 26 §15.29 — Constant Expressions](https://docs.oracle.com/javase/specs/jls/se26/html/jls-15.html#jls-15.29) — definitions of constant variable and constant expression.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) and [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — confirming preview status of Lazy Constants in each JDK release.
