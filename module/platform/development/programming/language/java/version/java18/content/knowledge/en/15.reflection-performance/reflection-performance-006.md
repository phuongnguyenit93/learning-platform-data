# Members Stored in `static final` and Limits of Generalizing Optimization Results to Every Application

> **Chapter:** Reflection and Performance  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Understand why JEP 416 recommends keeping `Method`, `Constructor`, and `Field` objects stable in `static final` fields to support JIT optimization; distinguish potential advantages from performance guarantees; build examples and measure with JMH; and know when caching fits versus when dynamic mechanisms or direct access APIs are preferable.
>
> **Modern scope:** Focuses on public reflection contracts and measurable optimization behavior on the deployed JDK. Do not recommend legacy reflection implementations, disabled options, or internal APIs for new applications.

## 1. Context: how did reflection performance change from Java 18?

Reflection provides three object types representing class members:

- `java.lang.reflect.Method`: invokes a method via `invoke`.
- `java.lang.reflect.Constructor`: instantiates an object via `newInstance`.
- `java.lang.reflect.Field`: reads/writes a field via `get`, `getInt`, `set`, and other accessors.

These APIs existed before Java 18. **JEP 416** did not add `Method.invoke()` or a new `Method` type. It **reimplemented core reflection** on top of method handles and related mechanisms, rather than maintaining separate reflective invocation backends.

A notable point in JEP 416's performance section is that the JIT can optimize more aggressively when it knows the `Method`, `Constructor`, or `Field` object at a call site is a stable value. Consequently, the JEP recommends storing these objects in `static final` fields *when the target member is known ahead of time and can be stably cached*.

This does **not** mean:

1. Every `Method.invoke()` automatically runs as fast as a direct Java call.
2. Every `Method` held in `static final` is always constant-folded by the compiler.
3. All reflection libraries must move everything to `static final` even when members are determined only at runtime.
4. Every JDK, CPU, call-site shape, and workload sees the same speedup ratio.
5. Reflection bypasses access control, module boundaries, or boxing costs simply by caching the member.

This lesson separates **recommendations that enable optimization** from **conditional empirical measurements**.

## 2. What is `static final` actually holding?

Consider:

~~~java
private static final Method UPDATE =
        Profile.class.getMethod("update", int.class);
~~~

Here `static final` applies to the **reference variable of type `Method`**. It does not mean the method `Profile.update` is `static` or `final`.

At least three concepts are easily conflated:

| Concept | Example | Meaning |
|---|---|---|
| Fixed reflective object holder | `private static final Method M = ...` | Reference to cached method metadata |
| Target method modifiers | `public final int update(...)` | A property of the reflected Java method |
| Target field modifiers | `private static final int LIMIT = 10` | Field on the target class; may be a compile-time constant |

A `static final Method` can reflect a **non-final instance method**. A `static final Field` can represent a **mutable instance field**. These two levels of modifiers are unrelated.

Example:

~~~java
public class Account {
    public int balance;

    public int add(int delta) {
        balance += delta;
        return balance;
    }
}
~~~

Another class can cache:

~~~java
private static final Field BALANCE_FIELD = /* lookup Account.balance */;
private static final Method ADD_METHOD = /* lookup Account.add */;
~~~

`BALANCE_FIELD` and `ADD_METHOD` are fixed metadata references. They **do not** make `Account.balance` `final` or `Account.add` `static`.

### 2.1. Not a constant variable under the Java language

Under the JLS, a *constant variable* is only a `final` variable of primitive type or `String` initialized with a qualifying constant expression. `Method`, `Field`, and `Constructor` are object references, not Java compile-time constant variables.

Thus, saying "the JIT can constant-fold a `static final Method`" describes a **runtime optimization capability**, not a claim that `javac` emitted the `Method` object into the constant pool as a constant expression.

Key distinctions:

- `final` forbids reassigning the reference field under Java language rules.
- `static` associates the field with the class, not an instance.
- The JIT can recognize the stable reference value at suitable call sites.
- Whether the JIT sees through the access path and inlines code still depends on profiles, compilation tiers, and implementation.

### 2.2. `final` does not make the reflective object completely immutable

`final` protects the **reference in the holder**, not all internal state of the reflective object. For example, `AccessibleObject.trySetAccessible()` can update the accessible flag if module permissions allow.

Therefore, do not rely on `static final` to assume the object is immune to state mutation or that any thread can freely toggle access flags without design issues. The clean practice is caching legitimately accessible public members without repeatedly mutating accessible flags.

## 3. What did JEP 416 recommend?

In its performance discussion, JEP 416 emphasizes that storing `Method`, `Constructor`, and `Field` in `static final` fields gives the HotSpot JIT an opportunity to **constant-fold** the reference. With a resolved constant reference, the compiler can optimize deeper through the method-handle/var-handle invocation path, specializing and inlining related steps.

### 3.1. Placing numbers in historical context

JEP 416 presented a set of **microbenchmarks** from the time of its proposal:

| Case compared in JEP 416 | Observation in JEP microbenchmarks | What must not be extrapolated |
|---|---|---|
| Reflective objects held in `static final` | New implementation measured roughly **43–57% faster** than the legacy implementation in this benchmark set | Every application will be 43–57% faster |
| Non-constant-foldable `Field` object | Some cases measured **51–77% slower** than the legacy implementation | On all newer JDKs, every field access is 51–77% slower |
| Members read from non-constant fields or arrays | Results varied by access pattern and polymorphism | Every array or instance field is always slow |

These numbers are **evidence of sensitivity to how reflective objects are stored and accessed**, not a performance forecast table for current JDKs. Percentages from JEP 416 microbenchmarks must not be treated as SLAs or API guarantees.

Starting in JDK 22, the legacy core reflection implementation was removed. The flag formerly used to test the old branch, `-Djdk.reflect.useDirectMethodHandle=false`, became a **no-op**. On modern JDKs, you cannot use this flag to reproduce the old-vs-new comparison from Java 18.

### 3.2. "Can be JIT-optimized" differs from "always faster"

The JIT only optimizes call paths it compiles with sufficient information. Outcomes can differ when:

- Code executes too infrequently to be JIT-compiled.
- Members are swapped continuously or chosen dynamically per request.
- A call site touches many member kinds or many distinct receiver types.
- The compiler cannot prove that an access path yields a single stable object.
- Most time is spent inside the target method body, I/O, or locks rather than reflection dispatch.
- GC, allocations, access checks, class initialization, or cache misses dominate.
- JVM flags, JDK builds, CPUs, and workloads differ from the original benchmark.

Hence `static final` is a **sound design option** for fixed members, not a guaranteed "turbo flag."

## 4. How does the JIT view a stable member vs. a dynamic member?

Consider two models:

~~~text
A. Fixed target member

  static final Method M = lookupOnce()
            |
            v
      same object M
            |
       M.invoke(target, args)
            |
     JIT can specialize the call site

B. Target member changes at runtime

  Map/array/mutable field/request metadata
            |
            v
       select Method M1/M2/...
            |
       M.invoke(target, args)
            |
     JIT must handle a broader invocation path
~~~

In model A, the compiler can recognize a stable target. In model B, runtime execution may have to route across multiple reflective members or target types.

**However:** a value in an instance field, array, or map can still be JIT-optimized if profiles and access paths permit. Conversely, `static final` does not guarantee inlining. Never treat "arrays are always slow" or "`static final` is always fastest" as Java laws.

### 4.1. Difference between caching lookups and optimizing `invoke`

Measure two costs separately:

1. **Finding the member:** calling `Class.getMethod`, `getDeclaredMethod`, `getField`, `getDeclaredConstructor`.
2. **Using the member:** calling `Method.invoke`, `Field.getInt`, `Constructor.newInstance`.

Metadata caching avoids repeating member discovery. `static final` can further enable JIT specialization of the **invocation** step.

A benchmark repeating `getDeclaredMethod(...)` on every invocation measures both lookup and invoke; its results cannot be used to isolate the constant-folding effect of `static final Method`.

## 5. Complete Java example: caching `Constructor`, `Method`, and `Field`

Create `MemberCacheDemo.java`:

~~~java
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public final class MemberCacheDemo {
    public static final class Profile {
        public int points;

        public Profile(int initialPoints) {
            this.points = initialPoints;
        }

        public int add(int delta) {
            points += delta;
            return points;
        }
    }

    // Reflective objects looked up once when the class initializes.
    private static final Constructor<Profile> CTOR;
    private static final Method ADD;
    private static final Field POINTS;

    static {
        try {
            CTOR = Profile.class.getConstructor(int.class);
            ADD = Profile.class.getMethod("add", int.class);
            POINTS = Profile.class.getField("points");
        } catch (ReflectiveOperationException failure) {
            throw new ExceptionInInitializerError(failure);
        }
    }

    // Two other storage styles for illustration, not a speed test.
    private final Method instanceFinalMethod = ADD;
    private Method mutableMethod = ADD;

    public int viaInstanceField(Profile target, int delta)
            throws ReflectiveOperationException {
        return (Integer) instanceFinalMethod.invoke(target, delta);
    }

    public int viaMutableField(Profile target, int delta)
            throws ReflectiveOperationException {
        return (Integer) mutableMethod.invoke(target, delta);
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {

        Profile profile = CTOR.newInstance(10);
        System.out.println("before=" + POINTS.getInt(profile));

        int after = (Integer) ADD.invoke(profile, 5);
        System.out.println("afterInvoke=" + after);
        System.out.println("afterField=" + POINTS.getInt(profile));

        MemberCacheDemo demo = new MemberCacheDemo();
        System.out.println("instanceFinal="
                + demo.viaInstanceField(profile, 1));
        System.out.println("mutable="
                + demo.viaMutableField(profile, 1));
    }
}
~~~

Compile on a modern JDK supporting `--release 18`:

~~~shell
javac -encoding UTF-8 --release 18 -d out MemberCacheDemo.java
java -cp out MemberCacheDemo
~~~

Output:

~~~text
before=10
afterInvoke=15
afterField=15
instanceFinal=16
mutable=17
~~~

This example shows all three reflective object types stored in `static final` fields. `ADD` is a `Method` object describing an **instance method**; calling `ADD.invoke(profile, 5)` still requires passing the receiver `profile`.

**Do not extrapolate a benchmark:** The output above only verifies functional behavior. You cannot look at the console output or wrap a few calls in `nanoTime` to declare which caching pattern is faster.

### 5.1. Why use public members in the example?

`Profile` is a public nested class; its constructor, method, and field are all public. Thus the demo needs no `setAccessible(true)`, `--add-opens`, or deep-reflection privileges.

When the target belongs to another named module, `exports` and `opens` still apply per the reflection contract. Caching does not alter access rights.

### 5.2. Lookup failures happen at class initialization

In the code above, changing `"add"` to a non-existent method name causes the static initializer to throw `ExceptionInInitializerError` as soon as the holder class initializes.

This is a trade-off:

- **Advantage:** catches incorrect fixed metadata early without repeated lookups.
- **Disadvantage:** class initialization can fail, impacting startup or first use; ensure failures are logged clearly.

Never catch `ReflectiveOperationException` and continue with `ADD = null` just so the class loads. That turns a clear configuration error into a delayed, harder-to-diagnose `NullPointerException`.

## 6. `static final` pattern for a fixed method

When a method is known at coding time, you can extract the lookup helper:

~~~java
private static final Method HANDLER = findHandler();

private static Method findHandler() {
    try {
        return Handler.class.getMethod("handle", String.class);
    } catch (NoSuchMethodException failure) {
        throw new ExceptionInInitializerError(failure);
    }
}
~~~

Prefer `getMethod` for accessible public methods. If you genuinely need a non-public member, review the `getDeclaredMethod` and JPMS contracts first; do not enable accessibility suppression automatically as a performance trick.

Another consideration: if source code already knows the exact class and method, a direct call:

~~~java
handler.handle(payload);
~~~

is usually simpler, type-safe, and gives the optimizer better opportunities than reflection. Keep reflection for genuine dynamic dispatch, adapters, annotation-driven frameworks, or runtime metadata inspection.

### 6.1. Lazy-initialization holder

If a member is only needed along a specific feature branch, a holder class initializes on first access:

~~~java
public final class LazyHandler {
    private static final class Holder {
        static final Method HANDLE = findMethod();

        private static Method findMethod() {
            try {
                return Handler.class.getMethod("handle", String.class);
            } catch (NoSuchMethodException failure) {
                throw new ExceptionInInitializerError(failure);
            }
        }
    }

    public static Object invoke(Handler handler, String text)
            throws ReflectiveOperationException {
        return Holder.HANDLE.invoke(handler, text);
    }
}
~~~

Class `Handler` represents a project class with a public `handle(String)` method. The snippet illustrates the initialization idiom, not a self-contained `Handler` definition.

A holder defers lookup until first use, yet does not make reflective invocation zero-cost. Account for cold-start latency on that first request.

## 7. Storing in instance `final`, mutable fields, arrays, or maps

Other storage shapes have distinct characteristics:

~~~java
private static final Method FIXED = findMethod();

private final Method perInstance = FIXED;
private Method mutable = FIXED;
private final Method[] methods = { FIXED };
private static final Map<String, Method> REGISTRY = createRegistry();
~~~

| Storage shape | What Java guarantees | What must be measured |
|---|---|---|
| `static final Method` | One class-level reference variable, assigned only during initialization | Whether the JIT performs specialization/inlining |
| Instance `final Method` | Reference on an instance cannot be reassigned after valid construction | Call-site stability across multiple instances |
| Mutable `Method` | Reference can be changed | Cost when target varies or stays constant |
| `Method[]` | Elements remain mutable even if the array reference is `final` | Array access cost and element profile |
| `static final Map<String, Method>` | Only the **map reference** cannot be reassigned | `map.get`, key lookup, target count, mutation, and cache behavior |

In particular, a `static final Map` **does not** turn values inside the map into compile-time or JIT constants. Likewise, `final Method[]` fixes only the array reference, not individual slots.

If a framework truly selects members from runtime schemas, plugins, or user input, a registry is the right model. Do not distort API architecture merely to force every member into `static final`.

### 7.1. Caching per class or per schema

A serializer/mapper framework often handles arbitrary classes. You cannot declare a `static final` field for every class encountered at runtime.

You can design a per-class cache:

~~~java
private static final ClassValue<Method> ACCESSORS =
        new ClassValue<>() {
            @Override
            protected Method computeValue(Class<?> type) {
                try {
                    return type.getMethod("value");
                } catch (NoSuchMethodException failure) {
                    throw new IllegalArgumentException(
                            "Missing public value() on " + type, failure);
                }
            }
        };
~~~

`ClassValue` associates data with each `Class` and suits multi-classloader environments. This is a **dynamic lookup cache**, not proof that the JIT always treats `ACCESSORS.get(type)` as a constant `Method`.

Review `ClassValue` and real requirements before adopting it: this example only supports types with a public no-arg `value()` method. Many frameworks need caches holding multiple properties or operations rather than a single method.

## 8. Do not confuse caching with classloader lifetimes

Static fields live as long as the loaded class holding them. A long-lived framework static cache can hold references to reflective objects belonging to classes loaded by short-lived classloaders.

Common reference chain:

~~~text
Framework class (long-lived loader)
     |
     v
static cache / registry
     |
     v
Method / Field / Constructor
     |
     v
Declaring Class
     |
     v
Plugin ClassLoader
~~~

If a cache holds strong references and never evicts entries, plugin classloaders may fail to be garbage-collected as expected.

This does not mean every `static final Method` causes a leak. A holder and declaring class loaded/unloaded together have a different lifecycle from a global framework registry holding classes from child loaders.

Consider `ClassValue`, caches scoped to plugin/schema lifecycles, weak references, or explicit eviction policies. **Hot-path performance** should not come at the cost of unbounded retention leaks in long-running applications.

## 9. What costs remain in reflective `invoke`?

Even when `Method` resides in `static final`, reflective invocation can still involve:

- Runtime validation of receiver and argument types.
- Boxing/unboxing primitives when calling `Method.invoke`.
- Allocating or handling the `Object...` varargs array.
- Access-control checks when accessible flags do not suppress checks.
- Wrapping exceptions thrown by the target method into `InvocationTargetException`.
- Dispatching through method-handle/reflection layers at certain call sites.
- First-time class initialization, cache misses, or JIT warmup.

Not every cost remains identical after optimization, and you should not claim the JVM always allocates on every `invoke`. Escape analysis can eliminate some allocations in suitable cases.

### 9.1. `Field.getInt` vs. `Field.get`

For an `int` field:

~~~java
int a = field.getInt(target);
Object b = field.get(target);
~~~

`getInt` returns a primitive `int`, whereas `get` returns `Object` and can require boxing the primitive value. Even if the reflective object is cached identically, benchmarks of these two APIs have different shapes and allocation profiles.

`Field.setInt`/`Field.getInt` or `VarHandle` can suit frequent primitive accesses, while access rights, memory semantics, and atomicity requirements must still match the API contract.

### 9.2. `MethodHandle` does not automatically beat reflection

`MethodHandle` dates from Java 7; `VarHandle` from Java 9. JEP 416 uses these mechanisms inside core reflection's implementation, which does not mean application code should replace every reflection call with `MethodHandle`.

With `MethodHandle.invokeExact`, the call site is strictly typed. When the handle is stable and signatures match, the JIT has strong optimization opportunities. Yet handle preparation, `MethodType` management, lookup privileges, and exception semantics bring their own trade-offs.

Choose APIs by functional fit; measure real hot-path performance before undertaking large-scale migrations.

## 10. A functional comparison with `MethodHandle`

Example invoking the same instance method via reflection and method handle:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;

public final class HandleComparison {
    public static final class Counter {
        private int value;

        public int add(int delta) {
            return value += delta;
        }
    }

    private static final Method REFLECTED;
    private static final MethodHandle HANDLE;

    static {
        try {
            REFLECTED = Counter.class.getMethod("add", int.class);
            HANDLE = MethodHandles.publicLookup().findVirtual(
                    Counter.class,
                    "add",
                    MethodType.methodType(int.class, int.class));
        } catch (ReflectiveOperationException failure) {
            throw new ExceptionInInitializerError(failure);
        }
    }

    public static void main(String[] args) throws Throwable {
        Counter first = new Counter();
        Counter second = new Counter();

        int viaReflection = (Integer) REFLECTED.invoke(first, 2);
        int viaHandle = (int) HANDLE.invokeExact(second, 2);

        System.out.println(viaReflection);
        System.out.println(viaHandle);
    }
}
~~~

Output:

~~~text
2
2
~~~

In `HANDLE.invokeExact(second, 2)`, receiver and return types must match the expected method type. `Method.invoke` takes `Object...` and applies different conversion rules. Both calls increment the counter, yet **do not prove equal speed**.

When benchmarking, include lookup/handle initialization if that reflects the real use case, or exclude lookup from the timed region for both paths if the application caches ahead of request handling.

## 11. Why a microbenchmark is not an end-to-end metric

Suppose a serializer performs one million property reads, accounting for only 5% of total request latency. Even if a technique doubles reflection speed, most of the request still spends time parsing, validating, compressing, doing I/O, and writing to the network.

Quantitative illustration:

| Request component | Before optimization |
|---|---:|
| Reflection/property access | 5 ms |
| Parse/validate/business logic | 45 ms |
| I/O and other serialization | 50 ms |
| **Total** | **100 ms** |

If reflection drops from 5 ms to 2.5 ms, the new hypothetical total is 97.5 ms—a **2.5%** improvement on this request, not 50%.

This is a **hypothetical example illustrating Amdahl's law**, not empirical benchmark data. Reflection's share may be larger or smaller depending on the workload.

In other systems, costs like cold start, memory footprint, cache contention, JIT code cache, GC pressure, or classloader retention can outweigh throughput of a single `Method.invoke`.

## 12. Proper benchmark design to compare member storage patterns

To isolate performance differences across caching patterns, keep all other variables aligned:

1. Use the same target method/field and identical inner work.
2. Separate metadata lookup time from invocation time.
3. Avoid building large test datasets or logging inside timed regions.
4. Keep target/object lifetimes comparable.
5. Warm up the JIT and run fresh forks to isolate JVM state.
6. Run enough iterations and inspect confidence/error bounds, not just the score.
7. Prevent constant folding of **business results** so the benchmark measures real work.
8. Measure allocation rate and GC when boxing/`Object[]` may matter.
9. Measure cold start, tail latency, and throughput where relevant.
10. Record JDK vendor/version, VM flags, CPU, OS, container limits, and JMH version.

A manual loop:

~~~java
long begin = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    method.invoke(target, 1);
}
System.out.println(System.nanoTime() - begin);
~~~

is **not** a reliable measurement to conclude how much JEP 416 speeds things up. Results are skewed by JIT warmup, compiler optimizations, allocations, exceptions, GC, method shape, and whether return values are consumed. `System.nanoTime()` measures elapsed time, yet **cannot replace** a microbenchmarking harness.

## 13. JMH example: same method, different storage locations

The following example uses JMH to structure measurements across three reflection storage patterns and a direct call. JMH is a separate benchmarking library; add `jmh-core` and annotation processor `jmh-generator-annprocess` per JMH documentation before compiling. You cannot compile and run these annotations with plain `javac` alone without configuring dependencies.

File `MemberPlacementBenchmark.java`:

~~~java
import java.lang.reflect.Method;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class MemberPlacementBenchmark {
    public static final class Counter {
        private int value;

        public int add(int delta) {
            value += delta;
            return value;
        }
    }

    private static final Method CONSTANT = findAdd();

    private Method ordinary;
    private Method[] methods;
    private Counter target;

    private static Method findAdd() {
        try {
            return Counter.class.getMethod("add", int.class);
        } catch (NoSuchMethodException failure) {
            throw new ExceptionInInitializerError(failure);
        }
    }

    @Setup(Level.Trial)
    public void setup() {
        ordinary = findAdd();
        methods = new Method[] { findAdd() };
        target = new Counter();
    }

    @Benchmark
    public int direct() {
        return target.add(1);
    }

    @Benchmark
    public int reflectedStaticFinal() throws ReflectiveOperationException {
        return (Integer) CONSTANT.invoke(target, 1);
    }

    @Benchmark
    public int reflectedMutableField() throws ReflectiveOperationException {
        return (Integer) ordinary.invoke(target, 1);
    }

    @Benchmark
    public int reflectedArrayElement() throws ReflectiveOperationException {
        return (Integer) methods[0].invoke(target, 1);
    }
}
~~~

Here `Counter.add` updates state so the benchmark does not simply add independent constants. `@State(Scope.Thread)` avoids cross-thread contention on a shared counter. Warmup/fork/measurement annotations establish an organized experiment.

### 13.1. Reading results properly

There is no fixed "correct" set of numbers for these four methods. Possible outcomes include:

- `reflectedStaticFinal` runs faster on some JVMs/configurations.
- `reflectedMutableField` or `reflectedArrayElement` approaches it when JIT profiling sees the same stable target.
- `direct` benefits from explicit static dispatch and avoiding reflection layers.
- Differences shrink or vanish when the target method performs substantial real work.

`@Fork(2)` does not mean zero error; inspect error bars, variation across forks, and stability. If numbers look anomalous, inspect logs, generated benchmark code, and profiler data before concluding.

### 13.2. Limitations of the JMH fixture itself

Both `ordinary` and `methods[0]` hold the exact same target `Method` throughout each trial. The JIT can still detect a stable profile for both. That ensures fairness when comparing identical operations, yet **does not represent a registry selecting a different member on every request**.

If the real system is polymorphic, add benchmarks with multiple target methods/types matching production distributions. When comparing against `static final`, note that dynamic target selection is a functional requirement, not merely a missing modifier.

Do not use this loop alone to deduce internal JIT behavior across all JDKs; confirming inlining requires profilers and VM diagnostics on the running JVM.

## 14. Variables that can flip results

| Variable | Possible impact |
|---|---|
| Cold start / insufficient warmup | Call path never gets specialized |
| Receiver has one runtime type | Easier to profile stably than multiple types |
| Multiple target methods at one call site | Can hinder inlining/specialization |
| Primitive vs. object fields | Different boxing, accessors, and memory profiles |
| Static vs. instance target methods | Different receiver handling |
| Public members vs. deep reflection | Different access setup and JPMS constraints |
| Reflection lookup inside timed region | Measures metadata discovery too, skewing the target metric |
| Target performs I/O or heavy computation | Reflection dispatch becomes a tiny fraction |
| Per-classloader/plugin caching | Memory retention may matter more than throughput |
| JDK build / VM flags / hardware | Compiler heuristics and runtime behavior differ |

Do not equate correlation in a microbenchmark with an exact causal explanation. When proving why one path is faster/slower, use JFR, profilers, or controlled assembly/inlining diagnostics rather than guessing from `ns/op` alone.

## 15. When is `static final` a reasonable choice?

`static final Method`/`Field`/`Constructor` makes sense when:

- The member is known when writing code and rarely changes.
- The holder runs frequently on a hot path.
- There is no need to resolve different members per request.
- Classloader/module lifecycles align with the holder's lifetime.
- Access suppression is not performed gratuitously or unsafely.
- Profiling has shown lookup/dispatch is worth optimizing.

Examples: an adapter for a fixed API, a bridge to a specific dependency's public method, or an internal component always calling the same constructor.

**Priority:** keep source code simple and type-safe; do not introduce reflection abstractions solely hoping for speed. If direct calls work, you do not need a cached `Method`.

## 16. When should you avoid forcing `static final`?

Avoid this pattern when:

- Members are chosen from configuration, schemas, or runtime plugins.
- Classes load/unload independently per plugin or tenant.
- Many targets have varying signatures requiring a dynamic registry.
- Lookup depends on per-context permissions or module boundaries.
- The method is called only a few times and is not a bottleneck.
- Long-lived static caches risk retaining unneeded classloaders or metadata.
- Generic framework code requires reflection: splitting into thousands of `static final` fields hurts maintainability.

In these cases, suitable caches include `ClassValue`, per-schema metadata, eviction-enabled registries, or plugin-scoped caches. Matching member storage to the domain matters more than microbenchmark margins.

## 17. JEP 416 and comparison limits on modern JDKs

JEP 416 shipped in Java 18. Some details presented in the JEP reflect the historical context of transitioning implementations.

**What still applies:**

- `Method`, `Constructor`, and `Field` preserve reflection contracts.
- Core reflection operations use method-handle/var-handle foundations in modern JDKs.
- The JIT can optimize better when target reflection objects are stable.
- Real benchmarks remain the basis for performance decisions.
- Reflective access still obeys language and module access rules.

**What should no longer be recommended:**

- Running the legacy reflection branch with `-Djdk.reflect.useDirectMethodHandle=false`; this option has been a no-op since JDK 22.
- Comparing a modern JDK against the legacy implementation as if both coexisted on current JDKs.
- Relying on `sun.reflect`, `jdk.internal.reflect` hooks, or bytecode hacks to steer invocation paths.
- Treating a JEP 416 table as a universal performance guarantee for future JDK releases.

When writing benchmark reports, label those percentages **"historical figures from JEP 416 microbenchmarks"** if cited, rather than calling them Java 27 benchmarks.

## 18. Checklist before optimizing reflection

- [ ] Known whether target members are fixed or dynamic.
- [ ] Distinguished `static final` holder modifiers from target member modifiers.
- [ ] Eliminated unnecessary repeated metadata lookups.
- [ ] Avoided treating `static final Method` as a JLS compile-time constant.
- [ ] Understood JIT may specialize/inline without guaranteeing it.
- [ ] Used direct Java calls whenever reflection is unnecessary.
- [ ] Avoided using `setAccessible(true)` as a speed trick.
- [ ] Checked `exports`/`opens` and access checks.
- [ ] Avoided mutating target `final` fields reflectively as an "optimization."
- [ ] Avoided legacy reflection flags that are no-ops on newer JDKs.
- [ ] Used JMH with warmup/forks/iterations and representative workloads.
- [ ] Separated lookup cost, invocation cost, and target work.
- [ ] Included direct-call baselines when appropriate.
- [ ] Measured allocation/GC/throughput/tail latency where relevant.
- [ ] Recorded JDK build, VM flags, CPU, OS, and benchmark dependencies.
- [ ] Checked classloader lifetimes and retention risks.
- [ ] Avoided extrapolating a single `ns/op` figure to whole-application % speedup.
- [ ] Measured on the exact JDK and workload running in production.

## 19. Practice exercises

### Exercise 1 — Distinguish `static final Method` from a `static` method

Using `MemberCacheDemo`, explain why `ADD` resides in a `static final` field while `Profile.add` still requires a receiver instance.

**Pass criteria:** Accurately identify which modifiers belong to the holder versus the target.

### Exercise 2 — Cache metadata once

Write two versions: one calling `getMethod` per operation, and one caching `Method` in an appropriate field.

**Pass criteria:** Recognize you are eliminating lookup cost; avoid claiming a % speedup without benchmarking.

### Exercise 3 — Distinguish `static final`, instance fields, and arrays

Using the JMH template, measure all four cases on a project-supported JDK. Record fork variation and error bars.

**Pass criteria:** Report actual measured results from your environment without copying JEP 416 ratios as your own.

### Exercise 4 — Controlled polymorphism

Extend the fixture to two or three target methods sharing a signature, selected according to a defined request distribution. Measure specialization behavior when a call site has multiple targets.

**Pass criteria:** Draw conditional conclusions and explicitly account for dynamic target selection cost.

### Exercise 5 — Assess end-to-end impact

Suppose reflection accounts for 5% of request latency and reflection itself becomes 2x faster. Estimate the new total latency.

**Hint:** Following the earlier example, 100 ms drops to 97.5 ms.

**Pass criteria:** Do not report a 50% speedup for the whole request.

### Exercise 6 — Classloader retention

Design a registry for unloadable plugin classes. Compare a global strong-reference cache against a plugin-lifecycle cache or `ClassValue`.

**Pass criteria:** Include an explicit metadata eviction/lifecycle policy rather than optimizing dispatch throughput alone.

## 20. Official references

1. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): rationale for reimplementation, `static final` guidance, and historical microbenchmarks.
2. [Oracle JDK 22 Release Notes — Old Core Reflection Implementation Removed](https://www.oracle.com/java/technologies/javase/22-relnote-issues.html): confirms removal of the legacy branch and that `jdk.reflect.useDirectMethodHandle=false` is a no-op.
3. [Method — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html): `invoke` and parameter/exception rules.
4. [Field — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Field.html): primitive/object accessors, access controls, and final fields.
5. [Constructor — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Constructor.html): `newInstance` and constructor reflection.
6. [AccessibleObject — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/AccessibleObject.html): accessible flag, `canAccess`, `trySetAccessible`, and module boundaries.
7. [MethodHandle — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html): Method Handle invocation, `invokeExact`, and call-site typing.
8. [ClassValue — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ClassValue.html): caching values associated with a class.
9. [JLS §4.12.4 — final Variables](https://docs.oracle.com/javase/specs/jls/se27/html/jls-4.html#jls-4.12.4): definition of constant variables, distinct from `static final Method`.
10. [JMH — Java Microbenchmark Harness](https://github.com/openjdk/jmh): benchmarking framework with warmup, forks, and measurement statistics.

**Target outcome:** You can explain why `Method`, `Field`, and `Constructor` cached in `static final` fields can facilitate JIT optimizations after JEP 416, without claiming that result holds for every code path or application. Choose a caching model based on how static or dynamic your metadata is, preserve access and module semantics, and rely on JMH plus real-workload profiling when making performance decisions.
