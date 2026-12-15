# Caching Metadata by Class and Signature to Avoid Repeated Lookups on Hot Paths

> **Scope:** This lesson belongs to the **Reflection and Performance** chapter of module `JAVA_VERSION_JAVA18`. In Java 18, JEP 416 reimplemented core reflection on top of method handles while preserving the `Method`, `Field`, and `Constructor` APIs. On modern JDKs, when the same method, field, or constructor is used repeatedly, you can cache the resolved metadata to avoid calling `Class.getMethod(...)` or `getDeclaredMethod(...)` on every hot-path execution. This lesson focuses on designing exact keys by `Class` and signature, managing class loaders, thread safety, separating lookup cost from invocation cost, and verifying performance empirically. Do not use internal APIs or legacy techniques.

## 1. What is reflection metadata and why should you avoid looking it up on every call?

Reflection allows inspecting and retrieving member metadata of a class at runtime:

~~~java
Class<?> type = service.getClass();
Method method = type.getMethod("process", String.class);
Object result = method.invoke(service, "payload");
~~~

Two distinct operations happen here:

1. **Metadata lookup**: `type.getMethod("process", String.class)` searches for the method by name and parameter types and returns a `Method` object.
2. **Invocation**: `method.invoke(service, "payload")` executes the method on the instance, applying receiver/argument/access checks and exception-wrapping semantics per contract.

If this snippet runs inside an event-processing loop, the lookup repeats even though the class and signature never change:

~~~text
Event A -> getMethod("process", String) -> invoke
Event B -> getMethod("process", String) -> invoke
Event C -> getMethod("process", String) -> invoke
                 ^ repeats the exact same lookup
~~~

Caching metadata changes the path:

~~~text
First time -> Class + Signature -> getMethod -> store Method -> invoke
Subsequent -> Class + Signature -> read cache --------------> invoke
Subsequent -> Class + Signature -> read cache --------------> invoke
~~~

**Goal of caching:** eliminate repeated *member discovery and metadata retrieval*, not automatically turn `Method.invoke` into a direct Java call. Access checks, argument boxing, value conversions, target body execution, and JIT optimizations remain separate factors.

## 2. Why is a key containing only the method name wrong?

Java supports method overloading:

~~~java
public String convert(int value) {
    return Integer.toString(value);
}

public String convert(String value) {
    return value.trim();
}
~~~

Both methods share the name `convert` but have different signatures. If a cache keys solely on `"convert"`, one lookup overwrites the other overload. That can trigger `IllegalArgumentException` during `invoke` or call the wrong member.

A proper key for `Class.getMethod(String, Class<?>...)` has three components:

- **Target lookup class**: the actual `Class<?>`, not just the class name as a string.
- **Method name**: a `String` such as `convert`.
- **Ordered parameter type list**: `List<Class<?>>`, such as `[int.class]` or `[String.class]`.

| Lookup | Valid key |
|---|---|
| `Calculator.class.getMethod("add", int.class, int.class)` | (`Calculator.class`, `"add"`, `[int, int]`) |
| `Calculator.class.getMethod("convert", int.class)` | (`Calculator.class`, `"convert"`, `[int]`) |
| `Calculator.class.getMethod("convert", String.class)` | (`Calculator.class`, `"convert"`, `[String]`) |
| `OtherCalculator.class.getMethod("convert", int.class)` | (`OtherCalculator.class`, `"convert"`, `[int]`) |

**Do not use `clazz.getName()` as a unique identifier.** Two different class loaders can load two distinct `Class` objects with the same fully qualified name. `Class<?>` preserves the runtime identity of the type.

### Should the return type be in the key?

For `getMethod(name, parameterTypes)`, the caller supplies **the name and parameter types**, not the return type. Java bytecode can contain methods with the same name and parameter types but different return types (such as bridge methods). The Javadoc specifies how `getMethod` selects the appropriate method in those cases.

Therefore, a cache **dedicated strictly to `getMethod`** should use the same key components as the API: name + parameter type list (and class). If your system scans `getDeclaredMethods()` directly and selects by return type or bridge/synthetic flags, that is a **different lookup rule** requiring its own key and selection logic. Do not assume "name + parameters always uniquely identifies one bytecode method."

## 3. Pick the right reflection API before thinking about caching

| API | What does it find? | Implications for caching |
|---|---|---|
| `getMethod(name, parameterTypes)` | Public member methods, including inherited ones per `Class` contract. | Caches public lookups, as in the main example below. |
| `getDeclaredMethod(name, parameterTypes)` | Members declared directly by `Class`, possibly non-public; excludes inherited methods. | Needs a separate cache rule and access control. |
| `getMethods()` | Array of public methods, including inherited ones. | If scanning many methods, you can index them once, but never rely on array order. |
| `getDeclaredMethods()` | Array of methods declared in the class, excluding inherited ones. | Needs filtering and bridge/synthetic method handling where appropriate. |
| `getField/getDeclaredField` | Public/inherited fields or directly declared fields. | Key typically includes field name + lookup kind + class. |
| `getConstructor/getDeclaredConstructor` | Public or declared constructors with ordered parameter types. | Key typically includes class + ordered parameter types. |

Never share a single cache between `getMethod` and `getDeclaredMethod` keyed only by name and signature: even with identical names and parameters, **the lookup rules differ**.

For example:

~~~java
class Parent {
    public void ping() {
    }
}

class Child extends Parent {
}

Child.class.getMethod("ping");         // Finds inherited public method.
Child.class.getDeclaredMethod("ping"); // Throws NoSuchMethodException.
~~~

While caching speeds up lookups, it must never alter lookup or access contracts.

## 4. Two common caching strategies

### 4.1. `static final` field when type and signature are known beforehand

If an application invokes one fixed method, the simplest approach is storing `Method` in a `static final` field:

~~~java
private static final Method ADD_METHOD = findAddMethod();

private static Method findAddMethod() {
    try {
        return Calculator.class.getMethod("add", int.class, int.class);
    } catch (NoSuchMethodException e) {
        throw new ExceptionInInitializerError(e);
    }
}
~~~

At the call site:

~~~java
int sum = (int) ADD_METHOD.invoke(calculator, 3, 4);
~~~

This fits when the call site and signature are fixed. It avoids map lookups and key allocations on the hot path. In the context of JEP 416, metadata stored where the JIT can recognize it as constant (such as `static final`) can facilitate optimization. Still, **there is no fixed speed guarantee** across workloads/JDKs, so benchmark when performance is critical.

### 4.2. `ClassValue` + per-signature cache when types are dynamic

When a framework handles arbitrary runtime `Class<?>` types (serializers, routers, mappers, plugin dispatchers), it needs to cache multiple signatures per class.

A global `ConcurrentHashMap<Class<?>, Map<Signature, Method>>` is easy to write, yet can **hold strong references** to plugin `Class` objects and class loaders even after a plugin is shut down.

`ClassValue<T>` is a public API designed to **lazily associate a value with each `Class`**. Use `ClassValue<ConcurrentHashMap<Signature, Method>>` to scope caches per class:

~~~text
ClassValue
   │
   ├── Class A
   │     ├── ("add", [int, int]) -> Method
   │     └── ("convert", [String]) -> Method
   │
   └── Class B
         └── ("add", [int, int]) -> Method
~~~

This design avoids a global map holding strong `Class<?>` keys directly. It suits dynamic class-loader systems better, **though it does not automatically prevent all resource leaks**: if other code retains `Class`, `Method`, plugin instances, or keys referencing another loader's `Class`, the class loader can still be kept alive.

## 5. Java 18+ example: caching public `Method`s with `ClassValue` and `record`

The complete example below:

- Uses a `record Signature` as an immutable key combining name + ordered parameter types.
- Uses `ClassValue<ConcurrentMap<Signature, Method>>` to isolate caches per `Class`.
- Uses `ConcurrentHashMap` for concurrent lookups.
- Caches **successful lookups only**; does not cache `NoSuchMethodException`.
- Uses `get` + `putIfAbsent` to preserve the checked `NoSuchMethodException` without wrapping it into an unchecked exception inside `computeIfAbsent`.
- Counts actual reflection lookups to **verify caching functionally**, not as a speed benchmark.

Save everything into `ReflectionCacheDemo.java`:

~~~java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicInteger;

public final class ReflectionCacheDemo {
    public static final class Calculator {
        public int add(int a, int b) {
            return a + b;
        }

        public String convert(int value) {
            return "number=" + value;
        }

        public String convert(String value) {
            return "text=" + value;
        }
    }

    // Record (Java 16+) provides equals/hashCode across all components.
    private record Signature(String name, List<Class<?>> parameters) {
        private Signature {
            Objects.requireNonNull(name, "name");
            parameters = List.copyOf(parameters);
        }
    }

    // Cached per actual Class; never uses class name as key.
    private static final ClassValue<ConcurrentMap<Signature, Method>> CACHE =
            new ClassValue<>() {
                @Override
                protected ConcurrentMap<Signature, Method> computeValue(
                        Class<?> type) {
                    return new ConcurrentHashMap<>();
                }
            };

    private static final AtomicInteger REAL_LOOKUPS =
            new AtomicInteger();

    public static Method publicMethod(
            Class<?> owner, String name, Class<?>... parameterTypes)
            throws NoSuchMethodException {
        Objects.requireNonNull(owner, "owner");
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(parameterTypes, "parameterTypes");

        // Defensive copy of varargs so the caller cannot mutate the key later.
        Class<?>[] types = parameterTypes.clone();
        for (Class<?> type : types) {
            Objects.requireNonNull(type, "parameter type");
        }

        Signature signature = new Signature(name, List.of(types));
        ConcurrentMap<Signature, Method> methods = CACHE.get(owner);

        Method hit = methods.get(signature);
        if (hit != null) {
            return hit;
        }

        // Miss path: preserves NoSuchMethodException as a checked exception.
        REAL_LOOKUPS.incrementAndGet();
        Method found = owner.getMethod(name, types);

        // If another thread inserted the same key concurrently, keep the existing value.
        Method previous = methods.putIfAbsent(signature, found);
        return previous != null ? previous : found;
    }

    // Helper illustrating method caching for dynamically typed targets.
    public static Object invokePublic(
            Object target, String name, Class<?>[] parameterTypes,
            Object... args)
            throws NoSuchMethodException,
                   IllegalAccessException,
                   InvocationTargetException {
        Objects.requireNonNull(target, "target");
        Method method = publicMethod(
                target.getClass(), name, parameterTypes);
        return method.invoke(target, args);
    }

    public static void invalidate(Class<?> owner) {
        Objects.requireNonNull(owner, "owner");
        CACHE.remove(owner);
    }

    public static void main(String[] args) throws Exception {
        Calculator calculator = new Calculator();

        // Two lookups of the same class + signature perform only one real lookup
        // in a single-threaded run.
        Method first = publicMethod(
                Calculator.class, "add", int.class, int.class);
        Method again = publicMethod(
                Calculator.class, "add", int.class, int.class);

        if (first != again) {
            throw new AssertionError("Cache did not reuse Method");
        }
        if (REAL_LOOKUPS.get() != 1) {
            throw new AssertionError("Expected exactly one lookup");
        }

        int sum = (int) again.invoke(calculator, 3, 4);
        System.out.println("ADD=" + sum);

        // Two overloads produce distinct keys.
        String fromInt = (String) invokePublic(
                calculator, "convert",
                new Class<?>[]{int.class}, 12);

        String fromString = (String) invokePublic(
                calculator, "convert",
                new Class<?>[]{String.class}, "hello");

        System.out.println("INT=" + fromInt);
        System.out.println("STRING=" + fromString);
        System.out.println("LOOKUPS=" + REAL_LOOKUPS.get());

        // Invalidate and re-access: lookup runs again.
        invalidate(Calculator.class);
        publicMethod(Calculator.class, "add", int.class, int.class);
        System.out.println("AFTER_INVALIDATE=" + REAL_LOOKUPS.get());
    }
}
~~~

Compile and run on JDK 18 or later:

~~~shell
javac ReflectionCacheDemo.java
java ReflectionCacheDemo
~~~

Expected output when run sequentially:

~~~text
ADD=7
INT=number=12
STRING=text=hello
LOOKUPS=3
AFTER_INVALIDATE=4
~~~

Explanation:

- The first lookup for `add(int, int)` resolves the method; the second lookup with the same key returns it from the cache.
- The two overloads `convert(int)` and `convert(String)` create two additional entries because their parameter types differ.
- `invalidate(Calculator.class)` calls `ClassValue.remove`, so the next access creates a fresh cache map for the class and looks up `add` again.
- This **verifies cache correctness**, not runtime speedup on a specific JDK.

## 6. Concurrency details to understand

The example uses `ConcurrentHashMap` so multiple threads can safely read and insert entries without corrupting the map. However, in:

~~~java
Method hit = methods.get(key);
if (hit == null) {
    Method found = owner.getMethod(name, types);
    Method existing = methods.putIfAbsent(key, found);
    return existing != null ? existing : found;
}
~~~

two threads arriving **for the first time** simultaneously can both invoke `getMethod(...)`, after which only one `Method` is retained in the map. This behavior is **functionally correct**, though it does not guarantee "strictly once-per-key lookup" under concurrency.

If computing strictly once per key on a cold cache is mandatory, add explicit synchronization or `computeIfAbsent` with checked-exception handling. Keep in mind that coarse locking around reflection can introduce contention and reentrancy hazards: add that complexity only when measurements show it is needed.

`ClassValue.computeValue(Class<?>)` can also **be invoked multiple times when threads race**; the Javadoc guarantees only that one computed association is installed and returned consistently. Keep `computeValue` fast, free of significant side effects, and free of network connections or closeable external resources.

### Invalidation boundaries

`CACHE.remove(owner)` clears the association for `Class`, yet:

- Threads that already retrieved a `Method` can continue using it.
- Threads already holding a reference to the old map can continue reading from that map.
- Invalidation does not destroy `Method`/`Class` references already held by callers.
- `ClassValue` manages per-class values, not an application-wide versioning/configuration manager.

For standard Java metadata, invalidation is rarely needed because a `Class`'s member structure stays fixed within a class loader. Use invalidation when cached entries depend on external configuration or lifecycle state.

## 7. Do not let caching alter access contracts

Caching a `Method` reuses metadata objects; it **does not grant extra privileges** to callers.

- `Class.getMethod` finds inherited public members, yet invocation must still satisfy access checks of the declaring class/member from the caller's context.
- For private members, `getDeclaredMethod` can retrieve metadata while `invoke` still throws `IllegalAccessException`.
- `trySetAccessible()` succeeds only when Java/JPMS rules permit; `setAccessible(true)` can throw `InaccessibleObjectException` on unopened packages.
- Accessibility override state is mutable state on `AccessibleObject`. Sharing a `Method` with suppressed access checks across components with different trust policies blurs security boundaries.

For this reason, the example above uses **only** `getMethod` and never calls `setAccessible(true)`. If a framework must cache private members, explicitly define caller scope, modules, packages, and permissions. Never use caching to circumvent JDK encapsulation.

If using `MethodHandles.Lookup` or `privateLookupIn` to create method handles, their access rules must likewise be respected. `MethodHandle` is an API choice for call sites needing optimization, not a shortcut around permission checks.

## 8. Avoid retaining class loaders longer than intended

A common bug in hot-reload/plugin systems:

~~~java
// Caution: this static map retains Class keys via strong references.
static final ConcurrentMap<Class<?>, Method> CACHE =
        new ConcurrentHashMap<>();
~~~

A `Class<?>` references its class loader. If a JVM-lifetime static map holds `Class<?>` keys, a plugin class loader may never be garbage-collected even after the plugin is unloaded.

Options:

| Caching approach | When appropriate | Notes |
|---|---|---|
| `static final Method` | One fixed class and signature for the entire application lifetime. | Intentionally retains the member as long as the holder class lives. |
| `ClassValue<Map<Signature, Method>>` | Many dynamic classes, with metadata scoped to each `Class`. | Fits per-class lifecycle management; avoids global map strong `Class` keys. |
| Plugin/component-scoped map | Explicit plugin manager with well-defined unload phase. | Explicitly `clear` on plugin stop; ensure all references are dropped. |
| Caching purely by class name | Discouraged when multiple class loaders exist. | Equal names do not guarantee identical `Class` objects. |

`ClassValue` does not make every cache "automatically memory-safe." For instance, if keys contain `Class<?>` parameter types from another class loader, values store metadata referencing other classes, or an outside cache holds references, retention can still occur. In plugin systems, monitor class unloading and memory usage under real workloads.

## 9. Which costs are reduced and which remain?

| Cost | How does metadata caching help? |
|---|---|
| Member lookup by name/signature | Reduced or eliminated on cache hits. |
| Key creation and hash-map lookup | **Still present** when using a dynamic signature cache. |
| `Method.invoke` access checks | Not automatically eliminated. |
| Preparing `Object[]` varargs | May still allocate depending on call site and JIT optimizations. |
| Primitive boxing/unboxing | May still occur; verify with profiler/benchmarks. |
| Executing target code | Still executes in full. |
| First-time class initialization | Not eliminated by caching method metadata. |
| Target exception handling | Still obeys the `InvocationTargetException` contract. |

**Do not claim "caching reflection gives an Xx speedup"** without reliable benchmarks for the specific workload. If an application looks up once before running millions of invocations, lookup caching contributes little compared to target invocation speed. Conversely, if every event calls `getMethod`, lookup cost can be substantial.

In some scenarios, a direct Java method call or standard interface is simpler, easier to test, and better optimized by the JIT. Do not introduce reflection just to cache it.

## 10. Java 18 / JEP 416: why does `Method` storage location matter?

JEP 416, delivered in Java 18, reimplemented core reflection on top of method handles. `Method.invoke`, `Constructor.newInstance`, and field access retain their public Java contracts.

The new design allows the JIT to optimize better when reflective metadata is stored as a **constant-like reference**, such as a `static final` field. Consequently:

- When class/member are known ahead of time, prefer storing `Method` in `static final` and reusing it.
- When members are known only at runtime, `ClassValue`/maps help eliminate repeated lookups, though a `Method` retrieved from a map is not automatically a JIT constant.
- Performance across these patterns can vary by JDK, compilation profile, and call-site polymorphism.
- Do not rely on pre-JEP 416 internal reflection classes like `MagicAccessorImpl` or assumptions about private fields of `Method`.

JEP 416 is an implementation change; it does **not** imply replacing every `Method.invoke` with method handles. Measure lookup overhead, invocation overhead, and cache maintenance cost before deciding.

## 11. Measuring performance properly: use JMH, not a `nanoTime` loop

A hasty measurement:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    // lookup + invoke or cache + invoke
}
System.out.println(System.nanoTime() - start);
~~~

is insufficient to draw stable conclusions because:

- The JVM needs warmup and JIT compilation; timings may include startup initialization.
- Escape analysis, inlining, constant folding, and dead-code elimination can distort the test.
- GC, CPU frequency scaling, thermal throttling, contention, and background load add noise.
- Cold lookups vs. warm cache hits have very different ratios than real applications.
- Dynamic caches allocate `Signature` keys, compute hashes, and probe maps; those costs must be measured too.
- If results are unconsumed, the JVM may eliminate part of the work.

OpenJDK provides **JMH (Java Microbenchmark Harness)** to manage warmup, forks, measurement, and result consumption. Compare at least three cases:

1. **Uncached**: `Class.getMethod` on every invocation followed by `invoke`.
2. **Dynamic cached**: `ClassValue` + `Signature` + `ConcurrentHashMap` + `invoke`.
3. **Known `static final`**: `static final Method` + `invoke`.

Where appropriate, add a **direct call** baseline. Keep the same target method, inputs, and access policies, and consume outputs via `Blackhole` or return values to prevent dead-code elimination.

The following is an **illustrative JMH skeleton**; it requires a properly configured JMH project with `jmh-core` and the `jmh-generator-annprocess` annotation processor per OpenJDK instructions. Do not copy a single class and run plain `javac` without adding the dependencies:

~~~java
@State(Scope.Thread)
public class LookupBench {
    private ReflectionCacheDemo.Calculator calculator;
    private static final Method KNOWN_ADD = findKnownAdd();

    private static Method findKnownAdd() {
        try {
            return ReflectionCacheDemo.Calculator.class
                    .getMethod("add", int.class, int.class);
        } catch (NoSuchMethodException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @Setup(Level.Trial)
    public void setup() {
        calculator = new ReflectionCacheDemo.Calculator();
    }

    @Benchmark
    public void repeatedLookup(Blackhole blackhole) throws Exception {
        Method method = calculator.getClass()
                .getMethod("add", int.class, int.class);
        blackhole.consume(method.invoke(calculator, 3, 4));
    }

    @Benchmark
    public void cachedLookup(Blackhole blackhole) throws Exception {
        Method method = ReflectionCacheDemo.publicMethod(
                calculator.getClass(), "add", int.class, int.class);
        blackhole.consume(method.invoke(calculator, 3, 4));
    }

    @Benchmark
    public void preResolved(Blackhole blackhole) throws Exception {
        blackhole.consume(KNOWN_ADD.invoke(calculator, 3, 4));
    }

    @Benchmark
    public void direct(Blackhole blackhole) {
        blackhole.consume(calculator.add(3, 4));
    }
}
~~~

In an actual benchmark, place the class in an appropriate package, add imports for `org.openjdk.jmh.annotations.*`, `org.openjdk.jmh.infra.Blackhole`, and `java.lang.reflect.Method`, and configure annotation processing using a JMH archetype/project. This skeleton must not be treated as an executed benchmark or empirical data.

When reporting results, record JDK/vendor/version, OS, CPU, JVM flags, fork/warmup counts, cache hit/miss ratios, number of types and signatures, throughput or time/op, and dispersion—rather than an isolated absolute number without context.

## 12. Production checklist for metadata caching

| Check | What to ensure |
|---|---|
| Scope | Cache only members genuinely looked up repeatedly on hot paths. |
| Correctness | Key accurately on `Class<?>`, method name, and ordered parameter types. |
| Public/declared | Never mix `getMethod` and `getDeclaredMethod` unless lookup mode is in the key. |
| Null & overloads | Test keys with overloads, arrays, primitives, and null arguments. |
| Thread safety | Use thread-safe structures; do not confuse atomic cache updates with exactly-once lookup. |
| Class loaders | Never use class name strings as class identity, and avoid static maps retaining `Class` keys forever. |
| Access | Caching metadata grants no permissions; respect JPMS and access checks. |
| Failures | Preserve `NoSuchMethodException` per contract; be deliberate if caching misses. |
| Invalidation | Have a clear/remove strategy if data lifecycles genuinely require it. |
| Testing | Verify invocation results, overloads, and that cache hits avoid repeated lookups. |
| Benchmarking | Use JMH or representative workload tests with warmup, forks, GC, and noise control. |
| Trade-offs | If signatures are fixed, consider `static final Method`; if reflection is unneeded, prefer direct calls. |

## 13. Self-assessment questions

1. Why is a key using only the method name `"convert"` wrong when overloads exist?
2. Why is `Class<?>` better than a fully qualified class name when an application uses multiple class loaders?
3. Why must parameter types be stored **in order** and never hold the caller's mutable array directly?
4. How do `getMethod` and `getDeclaredMethod` differ for inherited methods?
5. Does `ClassValue.computeValue` guarantee running at most once under concurrency?
6. Why can `get` + `putIfAbsent` perform redundant lookups on first concurrent access while still returning correct results?
7. Why should plugin `Class<?>` objects not be stored in a global static map without a cleanup strategy?
8. Does caching a `Method` eliminate `IllegalAccessException` or `InvocationTargetException`?
9. When is `static final Method` preferable to a signature-keyed map cache?
10. Why is JMH needed instead of a simple `System.nanoTime()` loop?
11. When calling `CACHE.remove(clazz)`, does that invalidate a `Method` reference another caller already holds?
12. How does JEP 416 relate to the observation that "metadata in `static final` can be more favorable to the JIT"?

**Key takeaway:** Caching reflection metadata by **exact `Class<?>` and signature** avoids repeated `getMethod` lookups on hot paths. For fixed methods, use `static final Method`; for dynamic types, `ClassValue<ConcurrentMap<Signature, Method>>` manages concurrency and lifecycles better than a static map holding `Class` keys. Caching does not alter access checks, does not guarantee faster invocation, and does not replace benchmarks on real workloads.

## Official references

- [OpenJDK JEP 416 – Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416).
- [Java SE 26: `Class` – `getMethod`, `getDeclaredMethod`, signatures, and inherited methods](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html).
- [Java SE 26: `ClassValue` – per-`Class` value association and `remove`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ClassValue.html).
- [Java SE 26: `Method` – `invoke` and access contract](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Method.html).
- [Java SE 26: `AccessibleObject` – `trySetAccessible` and JPMS boundaries](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/AccessibleObject.html).
- [OpenJDK JMH – Java Microbenchmark Harness and usage guide](https://github.com/openjdk/jmh).
