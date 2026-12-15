# Comparing Direct Calls, Method.invoke(), and MethodHandle by Types, Access Checks, and Exceptions

> **Chapter:** Reflection and Performance  
> **Module:** `JAVA_VERSION_JAVA18` — exploring API contracts that remain valid on modern JDKs. The lesson emphasizes invocation via reflection and `java.lang.invoke`, in the context of Java 18 adopting JEP 416 to implement Core Reflection on top of Method Handles.

## Learning Objectives

After this lesson, you will be able to:

1. Compare direct Java invocation, `Method.invoke()`, and `MethodHandle.invokeExact()` across **signatures**, **primitives/boxing**, **access-check timing**, and **exception propagation**.
2. Obtain a `MethodHandle` via `MethodHandles.Lookup` and explain the role of `MethodType`.
3. Distinguish `InvocationTargetException`, `IllegalAccessException`, `WrongMethodTypeException`, and exceptions thrown directly by the target method.
4. Understand factors affecting real-world performance: JIT optimization, reflection object stability, type adaptation, lookup, and target workload.
5. Design a meaningful JMH benchmark without assuming one mechanism is always faster than another across all applications.

## 1. Three paths to invoke the same method

Suppose class `Calculator` defines an instance method:

```java
public int twice(int value) {
    return value * 2;
}
```

All three approaches can produce `42` for input `21`, yet member lookup, type representation, and error handling differ.

| Aspect | Direct call | `Method.invoke()` | `MethodHandle.invokeExact()` |
| --- | --- | --- | --- |
| Call syntax | `target.twice(21)` | `method.invoke(target, 21)` | `(int) handle.invokeExact(target, 21)` |
| Call-site signature | Compiler knows the method's types from Java source | Reflection API accepts `Object...` and returns `Object` | Call-site signature must match the handle's `MethodType` **exactly** |
| Primitives | `int` passed/returned per declaration | Primitives pass through `Object`, requiring boxing/unboxing; primitive returns are boxed | `invokeExact` preserves primitive types when the handle has a matching signature |
| Member lookup | Resolved and checked by Java compiler/linkage | `Class.getMethod` or `getDeclaredMethod` yields a `Method` | `Lookup.findVirtual`, `findStatic`, etc. yields a handle |
| Access checks | Java access rules at compile time and linkage/execution | Access checked at `invoke` (unless access checks are validly suppressed) | `Lookup` checks access when **creating** the handle; a valid handle can be invoked afterward |
| Target-thrown exceptions | Propagate directly | Wrapped in `InvocationTargetException` | Propagate directly |
| Other failure modes | Follows Java invocation contract | `IllegalAccessException`, `IllegalArgumentException`, and wrapped target errors | `IllegalAccessException` at lookup; `WrongMethodTypeException` on call-site mismatch; target errors unwrapped |
| Performance optimization | Often easy for JIT to inline when appropriate | Depends on how `Method` is stored, type adaptation, and JDK optimizations | Can optimize well when handle is stable and call-site types are clear |

There is **no fixed performance ranking** valid for all workloads. Java 18 implements Core Reflection APIs on top of method handles via JEP 416; that changes how the JVM can optimize `Method.invoke()` compared to older JDKs, without unifying the two APIs on signatures or exceptions.

## 2. Standalone runnable experiment on JDK 18+

The example places the target class and caller class in separate packages to distinguish public operations from `private` access clearly.

```text
invocation-demo/
└── src/
    └── demo/
        ├── api/
        │   └── Calculator.java
        └── app/
            └── InvocationComparison.java
```

**`src/demo/api/Calculator.java`**

```java
package demo.api;

public final class Calculator {
    public int twice(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("negative input");
        }
        return value * 2;
    }

    private int triple(int value) {
        return value * 3;
    }
}
```

**`src/demo/app/InvocationComparison.java`**

```java
package demo.app;

import demo.api.Calculator;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public final class InvocationComparison {
    public static void main(String[] args) throws Throwable {
        Calculator target = new Calculator();
        int input = 21;

        // Reflection path: lookup signature uses name and parameter types.
        Method reflected = Calculator.class.getMethod("twice", int.class);

        // MethodHandle path: type includes receiver, parameters, and return type.
        MethodHandle handle = MethodHandles.publicLookup().findVirtual(
                Calculator.class,
                "twice",
                MethodType.methodType(int.class, int.class));

        int direct = target.twice(input);
        Object boxedResult = reflected.invoke(target, input);
        int viaReflection = (Integer) boxedResult;
        int viaHandle = (int) handle.invokeExact(target, input);

        System.out.println("direct=" + direct);
        System.out.println("reflection=" + viaReflection);
        System.out.println("methodHandle=" + viaHandle);
        System.out.println("handle.type=" + handle.type());

        // Distinguish exceptions thrown by the target method's own code.
        try {
            target.twice(-1);
        } catch (IllegalArgumentException e) {
            System.out.println("direct.target=" + e.getClass().getSimpleName());
        }

        try {
            reflected.invoke(target, -1);
        } catch (InvocationTargetException e) {
            System.out.println(
                    "reflection.target=" + e.getCause().getClass().getSimpleName());
        }

        try {
            int ignored = (int) handle.invokeExact(target, -1);
        } catch (IllegalArgumentException e) {
            System.out.println("handle.target=" + e.getClass().getSimpleName());
        }

        // Reflection: wrong argument type at invoke time.
        try {
            reflected.invoke(target, "21");
        } catch (IllegalArgumentException e) {
            System.out.println("reflection.argument=" + e.getClass().getSimpleName());
        }

        // invokeExact: call site passes Integer instead of primitive int.
        try {
            int ignored = (int) handle.invokeExact(target, Integer.valueOf(21));
        } catch (WrongMethodTypeException e) {
            System.out.println("handle.signature=" + e.getClass().getSimpleName());
        }

        // Finding a private Method does not grant permission to invoke it.
        Method hidden = Calculator.class.getDeclaredMethod("triple", int.class);
        System.out.println("private.canAccess=" + hidden.canAccess(target));
        try {
            hidden.invoke(target, input);
        } catch (IllegalAccessException e) {
            System.out.println("reflection.private=" + e.getClass().getSimpleName());
        }

        // Lookup without private access is rejected when creating the handle.
        try {
            MethodHandles.publicLookup().findVirtual(
                    Calculator.class,
                    "triple",
                    MethodType.methodType(int.class, int.class));
        } catch (IllegalAccessException e) {
            System.out.println("handle.private=" + e.getClass().getSimpleName());
        }
    }
}
```

Compile and run from the `invocation-demo` directory:

```sh
javac -encoding UTF-8 -d out src/demo/api/Calculator.java src/demo/app/InvocationComparison.java
java -cp out demo.app.InvocationComparison
```

Expected output:

```text
direct=42
reflection=42
methodHandle=42
handle.type=(Calculator,int)int
direct.target=IllegalArgumentException
reflection.target=IllegalArgumentException
handle.target=IllegalArgumentException
reflection.argument=IllegalArgumentException
handle.signature=WrongMethodTypeException
private.canAccess=false
reflection.private=IllegalAccessException
handle.private=IllegalAccessException
```

The `reflection.target` value comes from **`InvocationTargetException.getCause()`**. In practice, the outer exception in the reflection branch is still `InvocationTargetException`, whereas direct invocation and method handles let the target code's `IllegalArgumentException` propagate without that wrapper.

`handle.type()` prints `(Calculator,int)int` because an instance method handle places the **receiver** as the first parameter of `MethodType`. In a normal Java call `target.twice(input)`, the receiver is written before the dot and is not listed among the declared parameters of `twice(int)`.

## 3. Types: exactness, conversions, and boxing

### 3.1. Direct calls

When the compiler sees:

```java
int result = target.twice(21);
```

it knows `Calculator`, the `int` parameter, and the `int` return type. Allowed invocation conversions in Java (such as applicable widening or boxing) are resolved by language rules; the caller does not convert primitives into `Object` just to pass through a reflective API.

### 3.2. Method.invoke(): Object[] and primitives

`Method.invoke(Object obj, Object... args)` takes a receiver and an `Object` argument list, and returns `Object`. For methods returning primitives, the return value is boxed into its wrapper type; `void` returns `null`.

```java
Method method = Calculator.class.getMethod("twice", int.class);
Object result = method.invoke(target, 21); // int 21 is boxed to Integer
int answer = (Integer) result;              // unboxing the return value
```

Keep two steps distinct:

- **Lookup:** `getMethod("twice", int.class)` must match the declared parameter types. `getMethod("twice", Integer.class)` will not find `twice(int)`.
- **Execution:** `Method.invoke` can unbox wrappers and perform primitive widening per the reflection API rules, but does not perform arbitrary conversions. `"21"` is a `String`, so `invoke(target, "21")` throws `IllegalArgumentException`.

For instance, a method declared `accept(long value)` can be invoked via `invoke` with `Integer.valueOf(3)` through unboxing `int` and widening to `long`; yet `getMethod("accept", int.class)` still will not find `accept(long)`.

Because `invoke` is varargs taking `Object...`, when a target method itself takes a single array parameter, be careful how the argument is passed to avoid accidental varargs unpacking:

```java
// If method is declared void take(String[] values):
Method take = SomeType.class.getMethod("take", String[].class);
take.invoke(instance, (Object) new String[] {"a", "b"});
```

The `(Object)` cast passes **a single array argument**, instead of letting Java treat the array elements as elements of the `Object...` varargs array at the call site.

### 3.3. MethodType and invokeExact()

A `MethodHandle` carries a runtime signature `MethodType` describing its **return type** and **parameter types**. For the handle created by `findVirtual` for `Calculator.twice(int)`:

```text
(Calculator, int) -> int
 receiver  arg    return
```

`invokeExact()` requires the call-site signature to match the handle's signature exactly. Even the **return type expected by the caller expression** is part of the call-site signature:

```java
int ok = (int) handle.invokeExact(target, 21);

// Call-site type mismatch: Integer instead of int.
int wrongArgument = (int) handle.invokeExact(target, Integer.valueOf(21));

// Return-type mismatch: Object instead of int.
Object wrongReturn = handle.invokeExact(target, 21);
```

Both `wrongArgument` and `wrongReturn` compile because `invokeExact` is a **signature-polymorphic** method, yet when executed on a handle of type `(Calculator,int)int`, they throw `WrongMethodTypeException`.

In practice, use `invokeExact` when you firmly control the `MethodType` and want to preserve primitives under an exact signature. `MethodHandle.invoke()` applies a set of type conversions according to Method Handle `asType` rules (such as appropriate boxing/unboxing or widening). It is more flexible than `invokeExact`, though it can still throw `WrongMethodTypeException` or conversion errors when the adaptation is invalid.

`MethodHandle.invokeWithArguments()` is an option for highly dynamic argument lists, at the cost of the API's corresponding conversion and packing steps. Choose according to data characteristics and how statically known the signature is, rather than assuming all invocation modes are equivalent.

## 4. When access checks happen

The three mechanisms do not enforce access control at the same point.

```mermaid
flowchart TD
    A["Need to invoke a method"] --> B{"Invocation path"}
    B --> C["Direct Java"]
    B --> D["Reflection Method"]
    B --> E["MethodHandle"]
    C --> F["Compiler and JVM enforce Java access rules"]
    D --> G["getDeclaredMethod can find private methods too"]
    G --> H["invoke checks access unless suppression was validly enabled"]
    E --> I["Lookup.findVirtual / findStatic checks access when creating handle"]
    I --> J["With valid handle: invokeExact checks signature and runs target code"]
```

### Direct calls

The compiler checks syntax, overload resolution, and access permissions in the source context. The JVM also performs corresponding linkage/access checks at execution time. For example, code in `demo.app` cannot directly call `target.triple(21)` because `triple` is `private` to `Calculator`.

### Method.invoke()

`Calculator.class.getDeclaredMethod("triple", int.class)` **does find** the private method metadata. However, from `InvocationComparison` in another package, `hidden.invoke(target, 21)` is rejected with `IllegalAccessException` at invocation time unless the caller is permitted to suppress access checks via `AccessibleObject`.

`Method.trySetAccessible()` can enable access-check suppression when the module containing the member **opens** the appropriate package (or another API-permitted condition holds). `setAccessible(true)` can throw `InaccessibleObjectException` when the module disallows it. This applies to the **`Method` object**, without making the class method itself `public`.

### MethodHandles.Lookup

`MethodHandles.Lookup` carries the caller's privilege scope. `findVirtual`, `findStatic`, and similar methods perform lookup **and access checking simultaneously** to produce a valid handle.

In the sample program, `publicLookup()` lacks permission to obtain a handle for `Calculator.triple(int)`, so `findVirtual` throws `IllegalAccessException` before any handle exists to invoke. For `private` members that a caller is legitimately permitted to access, `MethodHandles.privateLookupIn(targetClass, lookup)` can create a deep-access lookup; across named modules, this requires the target module to `opens` the package to the caller module per API contract.

**A successfully created handle acts as a capability with permission to invoke the corresponding member.** You cannot infer new access rights merely from obtaining a `Method` object, whereas `Lookup` must hold access rights at handle creation time. Invoking the handle still requires a valid receiver, matching signature, and any other runtime preconditions.

| Situation | Reflection | Method Handle |
| --- | --- | --- |
| Private method exists, but caller lacks permission | `getDeclaredMethod` returns `Method`; `invoke` can throw `IllegalAccessException` | `Lookup.findVirtual` without permission throws `IllegalAccessException` at lookup time |
| Module does not open package for deep access | `trySetAccessible()` can return `false` | `privateLookupIn` can fail with `IllegalAccessException` |
| Valid access and matching signature | `invoke` runs target code | `invokeExact` runs target code |
| Public member in non-exported package of a named module | Not automatically callable from another module just because the member is `public` | Public lookup likewise respects module accessibility rules |

## 5. Exceptions: who throws them, at which step, and are they wrapped?

| Cause | Direct Java | Method.invoke() | MethodHandle |
| --- | --- | --- | --- |
| No method matches signature at lookup | Detected by Java compiler/linkage depending on scenario | `Class.getMethod()` throws `NoSuchMethodException` | `Lookup.findVirtual()` throws `NoSuchMethodException` |
| Lacking permission for private method | Typically compile-time error outside permitted scope | `IllegalAccessException` at `invoke` if access checks were not validly suppressed | `IllegalAccessException` when creating handle via unprivileged lookup |
| Wrong argument/receiver type | Checked at compile time/runtime | `IllegalArgumentException` on invalid arguments | `invokeExact` can throw `WrongMethodTypeException`; `invoke` can fail type adaptation |
| Target method throws `IllegalStateException` | Propagates `IllegalStateException` directly | Throws `InvocationTargetException`, `getCause()` is `IllegalStateException` | Propagates `IllegalStateException` directly |
| Target method declares a checked exception | Compiler requires caller to catch or declare per signature | Target exception wrapped in `InvocationTargetException` | Signature-polymorphic invocation declares `throws Throwable`; caller must handle/declare accordingly |

Reflection error-handling example:

```java
try {
    Object result = reflected.invoke(target, 21);
} catch (IllegalAccessException accessError) {
    // Caller lacks access permission at invoke time.
} catch (InvocationTargetException targetError) {
    // Method ran and its own body threw an error.
    Throwable cause = targetError.getCause();
    System.err.println(cause);
} catch (IllegalArgumentException argumentError) {
    // Invalid receiver or argument for the reflective operation.
}
```

With a handle:

```java
try {
    int result = (int) handle.invokeExact(target, 21);
} catch (WrongMethodTypeException signatureError) {
    // Call-site signature does not match the handle's MethodType.
} catch (Throwable targetOrRuntimeError) {
    // Could be an exception from target code or another runtime error.
    System.err.println(targetOrRuntimeError);
}
```

The `catch (Throwable)` clause illustrates the `throws Throwable` signature of `invokeExact`. In real applications, classify exceptions per the target method's contract and error-handling policy; do not swallow arbitrary `Throwable`s.

## 6. Performance on modern JDKs: what gets optimized?

### 6.1. Role of JEP 416 in Java 18

JEP 416 (*Reimplement Core Reflection with Method Handles*) changed the internal implementation of the main Core Reflection mechanisms in Java 18 to use method handles. Developers still write `Method.invoke()`, `Constructor.newInstance()`, or `Field.get()/set()` using the familiar API; **Core Reflection's type, access, and exception contracts remain unchanged**.

The JEP highlights an important performance factor: when a `Method`, `Constructor`, or `Field` is a stable object that the JVM can treat as a **constant** (especially when held in `static final`), the JIT has better opportunities to optimize the reflection path. Conversely, when the reflection object changes repeatedly or cannot be proved constant, actual costs can differ significantly.

**Do not interpret JEP 416 as "Method.invoke and MethodHandle.invokeExact are equally fast."** They have different contracts: `Method.invoke` uses an `Object...` argument list and returns `Object`, whereas `invokeExact` relies on an exact `MethodType`. The JIT, runtime profiles, and data types determine how much overhead is eliminated in a given scenario.

### 6.2. Measurement variables to control

| Factor | Why it affects results |
| --- | --- |
| Lookup cost | `getMethod` or `findVirtual` incurs object lookup/validation work; measure creation and invocation **separately** if the app caches members |
| Member stability | `static final Method` and `static final MethodHandle` can offer better optimization opportunities than mutable state |
| Primitives and boxing | Reflection returns `Object` for primitives and takes `Object...`; comparisons may include wrapper/array overhead |
| JIT warmup and inlining | Early iterations do not reflect optimized code; tiny workloads can trigger atypical optimizations |
| Polymorphism | Invoking across many receiver/target classes can be harder to inline than calling a single implementation |
| Is the result used? | If the result is discarded, the JIT may eliminate work and skew measurements |
| JVM, CPU, GC, and settings | Environmental conditions alter measurements |
| Application phase | Startup, lookup setup, batch processing, and hot loop calls have very different profiles |

On a trivial method like `twice(int)`, call path and type-conversion time can account for most of the total cost. When the target method performs I/O or heavy computation, differences between invocation mechanisms may become much less significant.

### 6.3. Sketching a benchmark with JMH

Java Microbenchmark Harness (JMH) is a Java benchmarking tool that handles warmup, multiple measurement iterations, and result consumption more reliably than wrapping `System.nanoTime()` around a simple loop. The example below illustrates benchmark structure; it **requires JMH in a benchmark project**, so it is not standalone code compilable with plain `javac` like section 2.

```java
package bench;

import demo.api.Calculator;
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.Method;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;

@State(Scope.Thread)
public class InvocationBench {
    private static final Method REFLECTED;
    private static final MethodHandle HANDLE;

    static {
        try {
            REFLECTED = Calculator.class.getMethod("twice", int.class);
            HANDLE = MethodHandles.publicLookup().findVirtual(
                    Calculator.class,
                    "twice",
                    MethodType.methodType(int.class, int.class));
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    private Calculator target;

    @Param({"21", "41"})
    public int input;

    @Setup
    public void setup() {
        target = new Calculator();
    }

    @Benchmark
    public int direct() {
        return target.twice(input);
    }

    @Benchmark
    public int reflection() throws ReflectiveOperationException {
        return (Integer) REFLECTED.invoke(target, input);
    }

    @Benchmark
    public int methodHandleExact() throws Throwable {
        return (int) HANDLE.invokeExact(target, input);
    }
}
```

This experiment measures **cached invocation paths** because `REFLECTED` and `HANDLE` are initialized in the `static` initializer. If the real application looks up members repeatedly, write a separate benchmark measuring lookup. If real target data spans multiple implementations, build a representative workload rather than a single fixed object. Do not publish a "N times faster" claim without measuring on the specific target environment and workload.

Note: `Method.invoke()` in this example includes passing arguments via `Object...`, boxing the input, and unboxing the result at the API level; the JIT may optimize part of this under favorable conditions. Benchmarks should share the same target logic, avoid I/O/logging inside measured methods, and consume results to prevent dead-code elimination.

## 7. Choosing the invocation mechanism that fits your needs

| Scenario | Option to consider | Rationale |
| --- | --- | --- |
| Types and signatures known when writing code | Direct invocation | Readable, statically type-checked, and easy for the JVM to optimize |
| Framework discovers methods at runtime and needs metadata/annotations | `Method` and `Method.invoke` | Integrates cleanly with reflection APIs; remember to cache and catch `InvocationTargetException` |
| Can construct a statically typed call site invoked many times | `MethodHandle` with `invokeExact` | Clear signature, handles primitives cleanly, good optimization potential when handle is stable |
| Signature varies with runtime data | Reflection or adapting Method Handle | Trades off type conversion and dynamic overhead; measure on real workloads |
| Accessing private members of another module | Public API design or appropriately granted `opens` | Both reflection and lookup respect module encapsulation; switching tools does not grant new permissions |

### Mistakes to avoid

- **Failing to cache** `Method` or `MethodHandle` on a hot path and looking it up repeatedly, then blaming all of that cost on `invoke`.
- **Confusing lookup and invocation:** `getMethod`/`findVirtual` finds the member, whereas `invoke`/`invokeExact` invokes it; comparisons must cover equivalent scopes of work.
- **Mismatched types in `invokeExact`:** receiver, parameter, and return types all form part of the call-site `MethodType`; `Integer` is not `int`.
- **Treating faster/slower on one machine as a universal rule:** account for warmup, profiling, inlining, boxing, member stability, and real class distributions.
- **Using deep reflection to cross modules without permission:** both `setAccessible` and `privateLookupIn` are constrained by the Java Platform Module System.

## 8. Self-check questions

**1. Why does `Method.invoke()` return `Object` when the target method returns `int`, whereas `invokeExact()` can return `int` directly?**

> `Method.invoke` has a fixed API signature returning `Object`, so primitives are boxed. `MethodHandle.invokeExact` is signature-polymorphic and uses the exact signature of the handle/call site, which can represent primitives.

**2. `getDeclaredMethod("hidden")` already returned a `Method`. Why can `Method.invoke()` still throw `IllegalAccessException`?**

> Lookup and usage permission are two distinct steps. `getDeclaredMethod` can locate `private` methods; `invoke` still requires appropriate access permission or validly enabled access-check suppression.

**3. A `Lookup` without `private` permission calls `findVirtual` with the right name and signature. Where does the failure occur?**

> `findVirtual` throws `IllegalAccessException` during handle creation, before `invokeExact` is ever called.

**4. When the target method throws `IllegalArgumentException`, how does exception propagation differ?**

> Direct calls and method handles propagate the target exception directly to the caller; `Method.invoke` wraps exceptions thrown by the target code in `InvocationTargetException`. You must inspect `getCause()`.

**5. `handle` has type `(Calculator,int)int`; does `(int) handle.invokeExact(target, Integer.valueOf(21))` match?**

> No. The call site passes `Integer` while the handle requires exact primitive `int`; `invokeExact` throws `WrongMethodTypeException`.

**6. Java 18 implements Core Reflection via Method Handles. Can we claim `Method.invoke()` is always as fast as `invokeExact()`?**

> No. They still differ in signatures, boxing, `Object...` arguments, `Method`/handle storage, and optimization opportunities. Only representative benchmarks on your target JDK and environment yield valid performance conclusions.

## References

- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Core Reflection implementation change in Java 18 and performance notes.
- [Java SE API — `Method.invoke()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html#invoke(java.lang.Object,java.lang.Object...)): boxing, conversion, access-check, and `InvocationTargetException` contract.
- [Java SE API — `MethodHandle`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact()`, `invoke()`, `invokeWithArguments()`, and call-site typing.
- [Java SE API — `MethodHandles.Lookup`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): lookup and access checking at handle creation.
- [Java SE API — `AccessibleObject`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/AccessibleObject.html): `canAccess()`, `trySetAccessible()`, and module boundaries.
- [OpenJDK JMH](https://github.com/openjdk/jmh): tool for running Java microbenchmarks with warmup and controlled measurement conditions.

**Key takeaway:** Direct invocation uses static typing; `Method.invoke()` enables dynamic calls via `Object` and wraps target-code errors; `MethodHandle.invokeExact()` enforces an exact runtime signature and propagates target errors directly. Performance comparisons must be measured on your specific JDK and workload, especially from Java 18 onward where Core Reflection is implemented on top of Method Handles.
