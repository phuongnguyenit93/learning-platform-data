# Impact of Where Method, Constructor, or Field Is Stored on JIT Optimization

## 1. Goal and Java 18 context

Starting in **JDK 18**, JEP 416 changed how Core Reflection is implemented inside the JDK: `Method.invoke` and `Constructor.newInstance` rely on method handles, while `Field` operations use a field-access foundation related to method handles/variable handles. The `java.lang.reflect` APIs remain used as before; type-checking, access-control, and exception contracts continue to anchor application code.

An important performance consequence is: **where and how a reflection object is stored can affect what the JIT can prove at the call site.** The same Java method invoked via:

- a fixed `static final Method`;
- a mutable instance `Method` field;
- an element of a `Method[]`;
- a `Map` lookup by dynamic key;

can produce different optimization opportunities.

This lesson focuses on three kinds of reflection metadata:

- `java.lang.reflect.Method` — describes a method.
- `java.lang.reflect.Constructor` — describes a constructor.
- `java.lang.reflect.Field` — describes a field.

**Learning goal:** understand why a stable reference, particularly via `static final`, generally favors the JIT; distinguish caching to avoid repeated lookups from constant-folding optimizations; and know how to measure rather than guess from the `final` keyword.

> **Version note:** JEP 416 was introduced in JDK 18 and remains relevant to modern JDKs. The legacy Core Reflection implementation was removed in JDK 22. Therefore, do not use flags reverting to the old reflection implementation as an optimization solution or current compatibility guidance.

## 2. Three layers to distinguish: lookup, invoke, and business work

Suppose an application wants to invoke the method:

```java
public int calculate(int delta) {
    return base + delta;
}
```

There are three separate portions of work:

1. **Metadata lookup:** finding the `Method` via `getMethod` or `getDeclaredMethod`.
2. **Reflective invocation:** calling `Method.invoke` with a receiver and arguments; the JDK verifies permissions, types, argument count, and valid conversions.
3. **Target work:** executing the body of `calculate`.

Uncached example:

```java
int calculateReflectively(Subject receiver, int delta)
        throws ReflectiveOperationException {
    Method m = Subject.class.getMethod("calculate", int.class);
    return (Integer) m.invoke(receiver, delta);
}
```

If this method is called repeatedly, `getMethod` also runs repeatedly. Caching metadata avoids lookup cost, yet **does not automatically guarantee** that the JIT treats `m` as a constant at the call site.

Metadata-cached example:

```java
private static final Method CALCULATE_METHOD = findCalculateMethod();

private static Method findCalculateMethod() {
    try {
        return Subject.class.getMethod("calculate", int.class);
    } catch (NoSuchMethodException e) {
        throw new ExceptionInInitializerError(e);
    }
}
```

Here:

- Lookup runs once when the holder class initializes.
- The `Method` reference cannot be reassigned through `CALCULATE_METHOD`.
- If the JIT can prove the target is stable, it has a better chance of collapsing the invocation path or inlining intermediate layers.

**Do not confuse:** a `static final Method` is not a compile-time constant under the Java Language Specification. It is an object reference assigned during class initialization, not a primitive or `String` constant written by `javac` as a `ConstantValue`. Seeing it as constant at runtime is a **JIT optimization decision**, not a runtime guarantee in the Java specification.

## 3. Why does the JIT care if a reflection target is stable?

The JIT (Just-In-Time compiler) compiles frequently executed code into machine code and can perform:

- Inlining: embedding small callee bodies into the caller.
- Constant propagation/constant folding: simplifying expressions using values the compiler proves constant.
- Devirtualization and reducing dynamic dispatch when enough is known about the target.
- Escape analysis: determining whether an object truly needs heap allocation or escapes its scope.
- Eliminating redundant checks or intermediaries once validity conditions are proved.

At a dynamic reflection call:

```java
Object result = method.invoke(receiver, delta);
```

the JIT needs to know which member `method` corresponds to. If `method` can point to a different member each time, turning the call into a direct path to a single fixed target is hard.

By contrast:

```java
Object result = FIXED_METHOD.invoke(receiver, delta);
```

when `FIXED_METHOD` is held in `static final` and the JIT infers the concrete object, the call path is easier to specialize.

Conceptual diagram:

```text
                           Reflection call site
                                    |
                     Does the JIT know the target member?
                              /                 \
                             /                   \
                    Likely known             Not yet proved
                           |                       |
                           v                       v
                Specialize call path       Lookup target / dispatch
                + inline if possible       + dynamic checks
                           |                       |
                           +-----------+-----------+
                                       |
                                       v
                            Execute method/field
```

This diagram describes a compiler **opportunity**, not a mandatory path across every JVM or every run. The JIT also depends on hotness, profiles, code size, inlining thresholds, escape analysis, configuration, and actual runtime load.

## 4. JEP 416: a major change that still applies today

JEP 416 brought Core Reflection closer to the `java.lang.invoke` infrastructure:

- Method and constructor invocations use method handles underneath.
- Field access uses a field-access mechanism based on variable handles.
- Goals included reducing specialized reflection-only paths and leveraging existing JIT optimizations for method-handle invocation.

In initial measurements conducted during JEP 416's design, reflective objects held in `static final` fields often performed better when the target was constant-folded. When metadata lived in places unfavorable for constant folding—especially `Field` in varying scenarios—some benchmarks recorded regressions compared to the legacy design.

**Reading historical results accurately:**

- These were observations on specific JDK benchmark configurations during JEP 416 development, not a law that "reflection after Java 18 is always faster."
- Do not treat a historical percentage as an optimization factor for an application running on JDK 27.
- On modern JDKs, benchmarking by toggling back to the pre-JDK 18 implementation makes no practical sense: JDK 22 removed the old implementation path, and the legacy compatibility flag no longer selects it.

What remains valuable for design today is **measuring according to where metadata is stored, call-site shape, and workload characteristics**.

## 5. `static final`: the most favorable case when the target is fixed

Example with `Method`:

```java
import java.lang.reflect.Method;

public class CachedMethodExample {
    public static final class Service {
        public int addOne(int value) {
            return value + 1;
        }
    }

    private static final Method ADD_ONE = findAddOne();

    private static Method findAddOne() {
        try {
            return Service.class.getMethod("addOne", int.class);
        } catch (NoSuchMethodException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static int invoke(Service receiver, int value)
            throws ReflectiveOperationException {
        return (Integer) ADD_ONE.invoke(receiver, value);
    }

    public static void main(String[] args) throws Exception {
        System.out.println(invoke(new Service(), 7)); // 8
    }
}
```

Advantages:

1. Lookup happens once when the class initializes.
2. Every invocation uses the same reference.
3. The JIT can recognize a stable target at the call site and optimize the invocation path.
4. Code preserves the reflection signature and uses public APIs.

**However:** `final` only prevents reassigning the field reference. It does not make internal state inside `Method` immutable and does not bypass access/argument checks required by the API contract.

If the target member is public on a public class, the example runs without `setAccessible(true)` or touching JDK internals.

## 6. `Method` in instance fields, non-final fields, and method parameters

### 6.1. Non-final instance field

```java
final class MethodRunner {
    private Method selected;

    MethodRunner(Method selected) {
        this.selected = selected;
    }

    Object execute(Object receiver, Object arg)
            throws ReflectiveOperationException {
        return selected.invoke(receiver, arg);
    }

    void selectAnother(Method next) {
        this.selected = next;
    }
}
```

On each call to `execute`, `selected` could be a different method. If multiple distinct members are used at the same call site, the JIT struggles to deduce a single target.

Do not conclude "instance fields are always slow": if the application creates only one runner, never mutates `selected`, and the JIT inlines the caller, the compiler **may** still prove a stable target from context.

### 6.2. Final instance field

```java
final class FixedRunner {
    private final Method method;

    FixedRunner(Method method) {
        this.method = method;
    }

    Object execute(Object receiver, Object arg)
            throws ReflectiveOperationException {
        return method.invoke(receiver, arg);
    }
}
```

The reference does not change after construction. This is a good design when each runner binds to a specific method, yet it is still not the same as a single class-wide `static final Method`.

If the same call site executes across hundreds of runners holding different targets, per-instance `final` does not turn all values into one shared constant.

### 6.3. Method passed as a parameter

```java
static Object execute(Method method, Object receiver, Object value)
        throws ReflectiveOperationException {
    return method.invoke(receiver, value);
}
```

Looking at `execute` in isolation, the target may vary on every call. However, if a caller passes a fixed `static final` field and the JIT inlines `execute`, the compiler can still constant-propagate the value at that call site.

Thus, declaration location is only one factor; **data flow and call-site polymorphism** also matter.

## 7. Metadata in arrays, Lists, and Maps

### 7.1. A `static final` array does not make its elements constant

```java
private static final Method[] METHODS = {ADD_ONE};

// ADD_ONE is a previously resolved Method.
Object result = METHODS[0].invoke(receiver, 7);
```

Here `final` fixes the **reference to the array**, not the contents of its elements:

```java
METHODS[0] = anotherMethod; // Valid wherever the code can access the field.
```

The JIT must account for the possibility that array elements change. You cannot infer that `METHODS[0]` is as easy to constant-fold as `static final Method ADD_ONE` simply because the array is held in a `static final` field.

### 7.2. An immutable List is still a lookup operation

```java
private static final java.util.List<Method> METHODS =
    java.util.List.of(ADD_ONE);

Object result = METHODS.get(0).invoke(receiver, 7);
```

`List.of` creates a collection that disallows mutation through the list API. This is useful for data safety, yet does not promise that the JIT will constant-fold `get(0)` at every call site.

The JIT may inline and simplify a specific list access when it has enough information. Still, that remains optimization-dependent, not an intrinsic property of `final` or `List.of`.

### 7.3. Map fits dynamic dispatch

```java
private final java.util.Map<String, Method> routes;

Object dispatch(String operation, Object receiver, Object arg)
        throws ReflectiveOperationException {
    Method target = routes.get(operation);
    if (target == null) {
        throw new IllegalArgumentException("Unknown operation");
    }
    return target.invoke(receiver, arg);
}
```

Here requests can select among many methods based on `operation`. This is a legitimate design for interpreters, plugins, and frameworks where flexibility is essential.

When an application needs dynamic dispatch, do not replace it with dozens of `static final` fields merely to chase clean microbenchmark scores. You can separate fixed hot paths from dynamic dispatch branches if measurements justify doing so.

## 8. Constructor: storage location also affects object creation paths

Example:

```java
public static final class Point {
    public final int x;

    public Point(int x) {
        this.x = x;
    }
}
```

Creating `Constructor<Point>` once:

```java
private static final Constructor<Point> POINT_CTOR = findPointCtor();

private static Constructor<Point> findPointCtor() {
    try {
        return Point.class.getConstructor(int.class);
    } catch (NoSuchMethodException e) {
        throw new ExceptionInInitializerError(e);
    }
}

static Point create(int x) throws ReflectiveOperationException {
    return POINT_CTOR.newInstance(x);
}
```

When the constructor target is fixed and the JIT has sufficient profile data, it has better opportunities to inline steps around `newInstance` and optimize object allocation if escape analysis proves the object does not escape.

Compare with:

```java
Constructor<?> constructor = constructors[index];
Object instance = constructor.newInstance(argument);
```

The constructor target can vary by `index`; the JVM must preserve exact class instantiation behavior and apply appropriate access/argument checks.

**Do not equate:** the ability to optimize constructor reflection with eliminating object allocation altogether. An object returned to callers or retained elsewhere usually must still exist per program semantics.

## 9. Field: pay special attention to accessors and boxing

Example:

```java
public static final class Counter {
    public int value = 10;
}
```

Caching a fixed `Field`:

```java
private static final Field VALUE_FIELD = findValueField();

private static Field findValueField() {
    try {
        return Counter.class.getField("value");
    } catch (NoSuchFieldException e) {
        throw new ExceptionInInitializerError(e);
    }
}
```

Reading via a typed accessor:

```java
static int read(Counter receiver)
        throws IllegalAccessException {
    return VALUE_FIELD.getInt(receiver);
}
```

Other options:

```java
private Field chosenField = VALUE_FIELD;
private Field[] fieldOptions = {VALUE_FIELD};

// Reading from a mutable holder:
int current = chosenField.getInt(receiver);

// Reading via an array:
int selected = fieldOptions[0].getInt(receiver);
```

With field access, the concrete target determines type, offset/access path, and read/write semantics. If the JIT cannot recognize `Field` as a stable target, it has fewer opportunities to collapse or inline a specific access path.

When reading a primitive field, `getInt` avoids returning `Object` and unboxing as `(Integer) field.get(receiver)` does. Both forms still obey access/type rules, yet have different boxing costs; measure with matching semantics instead of skewed comparisons.

### 9.1. `final` on `Field` metadata differs from `final` on the target field

Do not confuse:

- `static final Field VALUE_FIELD`: the reference to the reflection metadata is immutable.
- `public final int value` in `Counter`: the business field itself cannot be reassigned under normal Java semantics.

Storing metadata in `static final` **does not** alter the target field's modifiers, grant permission to write a `final` field, or bypass Java Memory Model rules.

## 10. Comparison table of metadata storage locations

| Metadata storage | Avoids per-call lookup? | JIT opportunity to see fixed target | Notes |
| --- | --- | --- | --- |
| `static final Method` / `Constructor` / `Field` | Yes. | Usually favorable when the call site is fixed. | Does not guarantee inlining or fastest execution. |
| Non-final `static Method` | Yes. | Depends on ability to prove non-mutation. | Reference can be reassigned. |
| `final` instance field | Yes. | Can be good when object and call site are stable. | Different instances may point to different members. |
| Non-final instance field | Yes. | Typically harder if the target varies. | Not automatically slow in every workload. |
| Local variable loaded from fixed field | Yes if the field is cached. | Can propagate under inlining. | Local `final` alone is not decisive. |
| Element of `static final Method[]` | Yes. | Does not fix elements automatically; depends on profile/JIT. | Array remains mutable. |
| `List.of(...).get(index)` | Yes. | Depends on index and call path. | Immutable list does not guarantee `get` result is a JIT constant. |
| `Map.get(key)` | Yes. | Harder when keys/targets vary widely. | Appropriate for dynamic dispatch. |
| `getMethod` on every invocation | No. | Adds lookup cost; JIT may still optimize partially. | Avoid on hot paths unless required. |

Choose your design based on the **actual number of members invoked**. Do not try to force a plugin system with thousands of dynamic targets into assumptions designed for monomorphic call sites.

## 11. Complete example: same member, multiple storage locations

Save as `ReflectionPlacementDemo.java`:

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;

public class ReflectionPlacementDemo {
    public static final class Subject {
        public int base;

        public Subject(int base) {
            this.base = base;
        }

        public int plus(int delta) {
            return base + delta;
        }
    }

    // Metadata with class-wide fixed targets.
    private static final Method CONST_METHOD = method();
    private static final Constructor<Subject> CONST_CTOR = ctor();
    private static final Field CONST_FIELD = field();

    // Only the array reference is final; elements are not final.
    private static final Method[] METHOD_ARRAY = {CONST_METHOD};
    private static final Constructor<?>[] CTOR_ARRAY = {CONST_CTOR};
    private static final Field[] FIELD_ARRAY = {CONST_FIELD};

    // Can be replaced at runtime.
    private Method instanceMethod = CONST_METHOD;
    private Constructor<Subject> instanceCtor = CONST_CTOR;
    private Field instanceField = CONST_FIELD;

    private static Method method() {
        try {
            return Subject.class.getMethod("plus", int.class);
        } catch (NoSuchMethodException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    private static Constructor<Subject> ctor() {
        try {
            return Subject.class.getConstructor(int.class);
        } catch (NoSuchMethodException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    private static Field field() {
        try {
            return Subject.class.getField("base");
        } catch (NoSuchFieldException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public int methodConstant(Subject target, int delta)
            throws ReflectiveOperationException {
        return (Integer) CONST_METHOD.invoke(target, delta);
    }

    public int methodInstance(Subject target, int delta)
            throws ReflectiveOperationException {
        return (Integer) instanceMethod.invoke(target, delta);
    }

    public int methodArray(Subject target, int delta)
            throws ReflectiveOperationException {
        return (Integer) METHOD_ARRAY[0].invoke(target, delta);
    }

    public Subject constructorConstant(int value)
            throws ReflectiveOperationException {
        return CONST_CTOR.newInstance(value);
    }

    public Subject constructorInstance(int value)
            throws ReflectiveOperationException {
        return instanceCtor.newInstance(value);
    }

    public Subject constructorArray(int value)
            throws ReflectiveOperationException {
        return (Subject) CTOR_ARRAY[0].newInstance(value);
    }

    public int fieldConstant(Subject target)
            throws IllegalAccessException {
        return CONST_FIELD.getInt(target);
    }

    public int fieldInstance(Subject target)
            throws IllegalAccessException {
        return instanceField.getInt(target);
    }

    public int fieldArray(Subject target)
            throws IllegalAccessException {
        return FIELD_ARRAY[0].getInt(target);
    }

    public static void main(String[] args) throws Exception {
        var demo = new ReflectionPlacementDemo();
        var target = new Subject(10);

        System.out.println(demo.methodConstant(target, 2)); // 12
        System.out.println(demo.methodInstance(target, 2)); // 12
        System.out.println(demo.methodArray(target, 2));    // 12

        System.out.println(demo.constructorConstant(7).base); // 7
        System.out.println(demo.constructorInstance(7).base); // 7
        System.out.println(demo.constructorArray(7).base);    // 7

        System.out.println(demo.fieldConstant(target)); // 10
        System.out.println(demo.fieldInstance(target)); // 10
        System.out.println(demo.fieldArray(target));    // 10
    }
}
```

Compile and run:

```sh
javac ReflectionPlacementDemo.java
java ReflectionPlacementDemo
```

Functional correctness does not prove which approach is faster. The example merely demonstrates **the same member** and **the same output** when metadata references are stored in different places.

Across all variants, Core Reflection's access rules, boxing/unboxing, widening, and exceptions behave identically.

## 12. Anti-pattern: looking up again inside a loop

Avoid writing:

```java
for (int i = 0; i < requests.size(); i++) {
    Method m = Service.class.getMethod("handle", Request.class);
    m.invoke(service, requests.get(i));
}
```

If the same method is invoked for every element, look it up beforehand:

```java
Method m = Service.class.getMethod("handle", Request.class);

for (Request request : requests) {
    m.invoke(service, request);
}
```

For fixed hot paths, you can cache it in a `static final` field when class lifecycle and target scope permit.

However, do not mechanically turn every local `Method` into a static field. If a method belongs to a plugin with its own unloadable class loader, a global static cache can keep that class loader alive indefinitely; in that case consider lifecycle-scoped caching or `ClassValue`.

## 13. Proper benchmarking: use JMH, not just `nanoTime`

For very short code paths, naive timing easily produces false conclusions because:

- The JIT has not warmed up sufficiently.
- Class loading and cache initialization occur in one measurement but not another.
- The compiler eliminates computations whose results are unobserved.
- Escape analysis eliminates certain constructor allocations.
- GC, CPU frequency scaling, contention, or background tasks add noise.
- Nanosecond measurements are highly sensitive to method size, boxing, and how return values are consumed.
- A call site is tested with one target in the benchmark while production has hundreds of targets.

**JMH (Java Microbenchmark Harness)**, provided by OpenJDK Code Tools, is the appropriate tool for JVM microbenchmarks with warmup, measurement, forks, and result consumption.

Use the same JDK vendor/version, machine, and JVM flags, and analyze result distributions rather than a single number.

### 13.1. What to compare

At minimum include:

1. Direct call: `target.plus(delta)`.
2. `Method` in `static final`.
3. `Method` in an instance field.
4. `Method` retrieved from an array element.
5. `Constructor` in `static final` vs. instance field.
6. `Field` in `static final` vs. instance field/array.

To investigate optimization behavior further, add a case where multiple targets rotate at the same call site. A benchmark using only one `Method` even inside an array does not necessarily simulate a polymorphic plugin system.

### 13.2. JMH template to study storage placement

The example below uses JMH inside **a project with JMH dependencies and annotation processor configured**. This is not a standalone Java file runnable via plain `javac` without JMH on the classpath.

```java
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(3)
public class MemberPlacementBenchmark {
    public static final class Subject {
        public int base;

        public Subject(int base) {
            this.base = base;
        }

        public int plus(int delta) {
            return base + delta;
        }
    }

    private static final Method METHOD = getMethod();
    private static final Constructor<Subject> CONSTRUCTOR = getConstructor();
    private static final Field FIELD = getField();

    private Method instanceMethod = METHOD;
    private Method[] methodArray = {METHOD};
    private Constructor<Subject> instanceConstructor = CONSTRUCTOR;
    private Field instanceField = FIELD;
    private Field[] fieldArray = {FIELD};

    private Subject receiver = new Subject(10);

    @Param({"1", "17"})
    public int delta;

    private static Method getMethod() {
        try {
            return Subject.class.getMethod("plus", int.class);
        } catch (NoSuchMethodException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    private static Constructor<Subject> getConstructor() {
        try {
            return Subject.class.getConstructor(int.class);
        } catch (NoSuchMethodException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    private static Field getField() {
        try {
            return Subject.class.getField("base");
        } catch (NoSuchFieldException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    @Benchmark
    public int direct() {
        return receiver.plus(delta);
    }

    @Benchmark
    public int methodStaticFinal() throws ReflectiveOperationException {
        return (Integer) METHOD.invoke(receiver, delta);
    }

    @Benchmark
    public int methodInstance() throws ReflectiveOperationException {
        return (Integer) instanceMethod.invoke(receiver, delta);
    }

    @Benchmark
    public int methodArray() throws ReflectiveOperationException {
        return (Integer) methodArray[0].invoke(receiver, delta);
    }

    @Benchmark
    public int constructorStaticFinal()
            throws ReflectiveOperationException {
        return CONSTRUCTOR.newInstance(delta).base;
    }

    @Benchmark
    public int constructorInstance()
            throws ReflectiveOperationException {
        return instanceConstructor.newInstance(delta).base;
    }

    @Benchmark
    public int fieldStaticFinal() throws IllegalAccessException {
        return FIELD.getInt(receiver);
    }

    @Benchmark
    public int fieldInstance() throws IllegalAccessException {
        return instanceField.getInt(receiver);
    }

    @Benchmark
    public int fieldArray() throws IllegalAccessException {
        return fieldArray[0].getInt(receiver);
    }
}
```

This benchmark is valuable for **designing comparable test cases**. It does not by itself prove the causal mechanism inside the JIT. To confirm specific optimizations, inspect profiles, compilation logs, or assembly/JIT diagnostics with tools suited to your JVM.

### 13.3. Pitfalls specific to this benchmark

- `constructorStaticFinal()` returns a field from the newly created object; the JIT may eliminate the allocation if it proves the object does not escape. That is a real optimization effect, yet it means the number does not measure constructor reflection overhead in isolation.
- `METHOD.invoke(receiver, delta)` still obeys boxing/return adaptation, fundamentally differing from a direct call; do not claim the entire gap comes from reference storage location.
- A `Field` in an instance field may still be optimized by the JIT via benchmark profiling; do not assume it is slow merely because `final` is absent.
- This benchmark has no true polymorphic dispatch because all variants select the same single target. For dynamic routing applications, add multiple targets with realistic distributions.
- Check throughput, allocation rate (if relevant), and tail latency in application-level tests, not just `AverageTime` of a tiny invocation.

### 13.4. Do not rely on a single run

JMH results are affected by hardware, OS, JDK build, GC, heap, CPU, and scheduling. You should:

- Run multiple forks.
- Use sufficient warmup.
- Keep inputs and receivers structurally equivalent.
- Consume every benchmark's result (JMH handles return values).
- Inspect error bars and stability; do not exaggerate tiny differences.
- Validate on the real application before changing architecture.

## 14. When should you use MethodHandle or VarHandle directly?

If a hot path uses a fixed member and profiling proves reflective dispatch is a bottleneck, consider using `java.lang.invoke` directly:

- `MethodHandle` for methods and constructors.
- `VarHandle` for fields and supported access modes.

Typed method handle example:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public final class MethodHandleExample {
    public static final class Service {
        public int plus(int delta) {
            return 10 + delta;
        }
    }

    private static final MethodHandle PLUS = findPlus();

    private static MethodHandle findPlus() {
        try {
            return MethodHandles.lookup().findVirtual(
                Service.class,
                "plus",
                MethodType.methodType(int.class, int.class)
            );
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    public static int run(Service receiver, int delta) throws Throwable {
        return (int) PLUS.invokeExact(receiver, delta);
    }
}
```

`invokeExact` requires an exact call-site descriptor: `(Service, int)int` in the example above. A mismatch throws `WrongMethodTypeException`, not the same exception group as `Method.invoke`.

Method handles check access when creating the handle via `Lookup`, whereas Core Reflection enforces access checks under reflective invocation rules. Do not swap the two APIs without preserving access-control semantics.

For fields, you can use:

```java
VarHandle handle = MethodHandles.lookup().findVarHandle(
    Counter.class, "value", int.class
);
int current = (int) handle.get(counter);
```

This example assumes `Counter` and field `value` are accessible to the lookup class.

**Choose APIs by contract, not just by one microbenchmark.** `VarHandle` exposes distinct memory-ordering access modes; `MethodHandle` has its own adaptation and exception rules. When dynamic metadata discovery is required, Core Reflection remains the appropriate public API.

## 15. Caching can increase memory cost or retain class loaders

Caching metadata pays off on reuse, yet brings lifecycle responsibilities.

Plugin runtime example:

```text
PluginLoader A -- Class A -- Method A
PluginLoader B -- Class B -- Method B
                       |
                       v
             Global static Map cache
```

If a global static map retains a `Method` of a class from a plugin loader that has already been logically unloaded, that reference can keep those objects alive in the heap. This impacts memory usage and prevents class-loader unloading.

Application-appropriate solutions:

- Scope caches to plugin lifecycle and remove entries when a plugin is unloaded.
- Use `ClassValue` for caching per-`Class` metadata where suitable.
- Avoid unbounded caching of every member discovered during scans.
- Measure lookup cost before introducing complex caching layers.

A dynamic cache storing members in a `Map` still avoids repeated lookups, even if it does not enable constant folding like a single `static final` field. It is the sensible choice when functional requirements are inherently dynamic.

## 16. Real-world scenarios and design decisions

### 16.1. Adapter invoking a single fixed API

If an adapter always invokes the same public method:

1. Look it up once.
2. Store metadata in `static final` or a structure with a stable lifecycle.
3. Use a direct call if feasible and type/access contracts permit.
4. Switch to MethodHandle only when measurements show clear benefit and exception semantics have been verified.

### 16.2. Serialization framework reading fields by schema

When a schema has many fields, a metadata array/list may be the most natural structure. Rather than treating it as "wrong" because the JIT cannot constant-fold it easily:

- Keep schema metadata cached stably per class.
- Generate specialized accessors for hot fields if profiling proves it worthwhile.
- Keep a general path for rare fields and dynamic schemas.
- Avoid retaining class loaders past plugin/module lifecycles.

### 16.3. Router dispatching methods by name

When requests select methods by name:

```java
Method selected = registry.get(request.operation());
selected.invoke(handler, request);
```

the target genuinely varies per request. Making the **registry object** `static final` does not make each lookup result a JIT constant. In this case, measure dispatch, parsing, validation, and target work together.

### 16.4. Millions of calls to a tiny method

This is where reflection overhead shows up most clearly:

- Compare direct, cached reflection, and MethodHandle.
- Control boxing and return value handling.
- Measure with dynamic inputs and JMH.
- Analyze end-to-end cost: the more work the target method does, the less significant reflection overhead typically becomes.

## 17. Checklist when reviewing Core Reflection performance

- [ ] Confirmed exact JDK runtime, vendor, and version.
- [ ] Avoided assumptions based on pre-JDK 18 reflection implementations.
- [ ] Avoided legacy fallback flags removed in JDK 22.
- [ ] Separated metadata lookup cost from invoke/get/set cost.
- [ ] Checked where `Method`/`Constructor`/`Field` instances are stored.
- [ ] Checked whether `static final` fields actually hold fixed metadata.
- [ ] Did not confuse `static final Method[]` with immutable array elements.
- [ ] Considered whether the call site has one target or multiple targets.
- [ ] Considered boxing, access checks, allocations, and target method work.
- [ ] Benchmark includes warmup, forks, and consumed outputs.
- [ ] Tested on application workloads, not just microbenchmarks.
- [ ] Cache does not retain class loaders or metadata beyond needed lifecycles.
- [ ] If using MethodHandle/VarHandle, re-verified type contracts and access checks.
- [ ] Did not replace readable code over a small, unstable difference.

## 18. Self-check exercises

1. Explain why `static final Method` is generally more favorable than a mutable field when the JIT wants to identify the target of `invoke`.
2. Distinguish a JLS compile-time constant from the JIT constant-folding an object reference.
3. For `static final Method[] methods`, demonstrate that `methods[0]` can still be reassigned.
4. Create a class with a `static final Constructor`, an instance `Constructor`, and a `Constructor[]` array; invoke the same constructor through each and verify results.
5. Do the same with `Field.getInt`; explain why you should keep return types identical when measuring.
6. Build a `Map<String, Method>` registry holding two methods and distinguish lookup caching from target constancy.
7. Compile and run `ReflectionPlacementDemo` and confirm all branches return identical functional results.
8. Design a JMH benchmark comparing direct call, `static final Method`, instance `Method`, and `Method[]`; list the variables held constant.
9. Alternate two targets at a single call site; compare against a single-target case and explain the effect of polymorphism.
10. Benchmark `Constructor.newInstance` in JMH and explain why escape analysis can make results tricky to interpret.
11. Write a `static final MethodHandle` for a public method and invoke it via `invokeExact`. Contrast its exception types with reflection.
12. Explain why a global `Method` cache can retain a plugin's class loader.
13. Read the Oracle JDK 27 Migration Guide and explain why flags reverting to the old core reflection implementation should not be used.
14. Run JMH on two JDK versions currently supported in your project, record measurement conditions, and interpret error bounds instead of claiming a fixed speedup ratio.

**Completion criteria:** you can explain the relationship **reflection metadata storage location → JIT ability to recognize target → optimization opportunity**, distinguish lookup caching from JIT constant folding, identify the limits of `static final`/arrays/maps, and design reproducible JMH benchmarks on your target JDK.

## 19. References

- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): motivation, implementation design from JDK 18, and microbenchmark results by constant-foldability of `Method`, `Constructor`, and `Field`.
- [Oracle Java SE 27 — Package java.lang.reflect](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/package-summary.html): public Core Reflection API and member model.
- [Oracle Java SE 27 — Method API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Method.html): `Method.invoke`, type/argument/exception contracts.
- [Oracle Java SE 27 — Constructor API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Constructor.html): `Constructor.newInstance` and object instantiation contract.
- [Oracle Java SE 27 — Field API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/reflect/Field.html): `Field.get`, `getInt`, and accessors.
- [Oracle Java SE 27 — MethodHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html): typed handles, `invokeExact`, adaptation, and access semantics.
- [Oracle Java SE 27 — VarHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html): typed accessors and variable access modes.
- [Oracle Java SE 27 — Removed Tools and Components](https://docs.oracle.com/en/java/javase/27/migrate/removed-tools-components.html): confirms the legacy Core Reflection implementation was removed in JDK 22.
- [OpenJDK Code Tools — Java Microbenchmark Harness (JMH)](https://openjdk.org/projects/code-tools/jmh/): benchmarking tool with warmup, measurement, and forks.
- [Oracle Java Magazine — Reflection and MethodHandles on modern Java](https://blogs.oracle.com/javamagazine/java-reflection-method-handles/): JEP 416 context and cautions against extrapolating microbenchmarks to real applications.
