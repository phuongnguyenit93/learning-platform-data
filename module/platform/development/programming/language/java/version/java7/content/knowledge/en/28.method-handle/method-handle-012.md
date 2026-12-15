# MethodHandle: Call-Type Verification, Linkage Errors, and Warm-Up Cost

## 1. Why Verify Correctness Before Optimizing?

**MethodHandle** represents an invocable operation bound to a **MethodType** specifying its return type and ordered list of parameter types. When using it for dynamic dispatch, a small error in the **call-site signature** may surface only at runtime even though the Java source compiles cleanly. Beyond correctness, the initial execution of a call path can also incur costs from **lookup, linkage, class initialization, and JIT optimization**. These startup costs must not be confused with steady-state invocation speed.

This lesson focuses on three directly related concerns:

1. **Call-type verification**: knowing exact **handle.type()**, argument types, and especially the return type requested by the **call site**; distinguishing **invokeExact**, **invoke**, **asType**, and **invokeWithArguments**.
2. **Classifying errors by phase**: **Lookup** member-resolution errors, **WrongMethodTypeException** at invocation, conversion/target failures, and **LinkageError/BootstrapMethodError** in bytecode or **invokedynamic** linkage. They are not the same category.
3. **Understanding warm-up cost**: measuring warmed vs cold paths accurately and avoiding flawed benchmarks caused by JIT effects, dead-code elimination, allocations, type conversions, and non-representative data.

The APIs shown belong to current **java.lang.invoke** in JDK 17+; runnable examples use only the standard library without external dependencies. Professional microbenchmarking is demonstrated separately with **JMH**.

## 2. MethodType and Call Sites Form an Exact Contract

Consider a method:

~~~java
private static int add(int a, int b) {
    return a + b;
}
~~~

If you obtain a handle via:

~~~java
MethodType type = MethodType.methodType(
        int.class, int.class, int.class);
MethodHandle addHandle = MethodHandles.lookup().findStatic(
        Example.class, "add", type);
~~~

the resulting handle has type:

~~~text
(int,int)int
~~~

These are **illustrative snippets**, requiring an `Example` class declaring `add`, imports for `MethodHandle`/`MethodHandles`/`MethodType`, and a caller handling lookup exceptions. The first argument of **MethodType.methodType(...)** is the **return type**; subsequent arguments are the **parameter types**.

A simple verification check:

~~~java
MethodType expected = MethodType.methodType(
        int.class, int.class, int.class);
if (!addHandle.type().equals(expected)) {
    throw new IllegalStateException(
            "Unexpected handle type: " + addHandle.type());
}
~~~

**handle.type()** states the exact shape required by that handle. A **MethodHandle** may come from a static method, instance method, constructor, field getter/setter, or adapter; never guess its signature solely from the method name or original declaration.

| Handle kind | Example method/field | Typical actual handle type |
| --- | --- | --- |
| Static method | **int add(int,int)** | **(int,int)int** |
| Instance method | **String.substring(int,int)** via **findVirtual** | **(String,int,int)String**, with leading receiver |
| Instance getter | field **int count** on Counter | **(Counter)int** |
| Instance setter | field **int count** on Counter | **(Counter,int)void** |
| Static getter | field **static String mode** | **()String** |
| Constructor | **new StringBuilder(String)** | **(String)StringBuilder** |
| Handle after **bindTo(receiver)** | instance handle with bound receiver | Drops receiver from remaining parameters |
| Handle after **asType(...)** | boxing/unboxing adapter | Type requested in **asType** if conversion is allowed |

**MethodType** carries no method names, parameter names, annotations, or checked exceptions. It represents solely **return type + parameter types**. Classes with the same name loaded by different class loaders can be distinct **Class** objects, so signatures that look identical in text may still be incompatible in multi-classloader systems.

### invokeExact checks the return type too

These two calls carry different meanings despite identical arguments:

~~~java
int good = (int) addHandle.invokeExact(4, 5);

// The line below compiles, yet has the wrong signature:
// long wrong = (long) addHandle.invokeExact(4, 5);
~~~

This illustrative example sits inside a method declaring **throws Throwable**. With **invokeExact**, the JVM reads the **signature from the static types of the arguments and the return type at the call site**. **(int,int)int** matches the handle; **(int,int)long** mismatches and throws **WrongMethodTypeException**. The fact that Java widens **int** to **long** in ordinary assignments **does not** adapt an **invokeExact** call automatically.

Easy-to-miss detail: writing a bare statement **addHandle.invokeExact(4,5);** that discards the return value creates a call site expecting **void**, which also mismatches a handle returning `int`. In an uncast **invokeExact** expression consumed as `Object`, the call-site return type becomes `Object`. Place an explicit cast such as **(int) addHandle.invokeExact(...)** and verify **handle.type()**.

**Primitives differ from wrappers**: **int.class** is not **Integer.class**; **(int,int)int** is not **(Integer,Integer)Integer**. **invokeExact** performs no automatic boxing/unboxing, primitive widening, or subtype/supertype casting.

## 3. invoke, asType, and invokeWithArguments Serve Different Roles

| API | Constraint | Conversions | Appropriate use |
| --- | --- | --- | --- |
| **invokeExact(...)** | Call-site `MethodType` must equal **handle.type()** | No parameter or return conversions | Known-signature paths needing strict type verification |
| **invoke(...)** | Call site may differ if compatible with **asType(...)** | API-permitted adaptations | Controlled type flexibility for matching arity |
| **asType(newType)** | Creates an **adapter handle** with the desired type | Boxing, unboxing, widening/casting per rules | Normalizing a signature once and reusing the new handle |
| **invokeWithArguments(...)** | Accepts runtime Object list/array | Generic conversions and packaging | Dynamic API bridges with statically unknown arguments; mind overhead |

Example of **int → long** return adaptation:

~~~java
// addHandle.type() = (int,int)int
long wider = (long) addHandle.invoke(4, 5); // Valid: returns 9L.
~~~

**invoke** can adapt the return type from `int` to `long`. This **does not** imply any type converts arbitrarily: disallowed conversions fail adapter setup, and incompatible runtime values fail casts/unboxing.

Example of explicit boxing/unboxing:

~~~java
MethodType boxedType = MethodType.methodType(
        Integer.class, Integer.class, Integer.class);
MethodHandle boxed = addHandle.asType(boxedType);

// boxed.type(): (Integer,Integer)Integer
Integer result = (Integer) boxed.invokeExact(
        Integer.valueOf(3), Integer.valueOf(7));
~~~

**boxed** is a new adapter with the requested signature; the original **addHandle** stays **(int,int)int**. Passing **null** where unboxing to `int` is required throws **NullPointerException**. Passing an incompatible reference such as `String` for a numeric wrapper throws **ClassCastException**.

**invokeWithArguments** supports calling from an argument array or list without a fixed static signature:

~~~java
Object answer = addHandle.invokeWithArguments(4, 5);
System.out.println(answer); // 9 (boxed Integer).
~~~

It applies a generic view over arguments, performing boxing/unboxing, reference conversions, and array handling; do not assume it has minimal overhead on hot paths. Wrong argument counts or impossible adaptations cause **WrongMethodTypeException**, while incompatible runtime values throw **ClassCastException** or **NullPointerException** per conversion rules. When code knows the signature, prefer holding a pre-adapted handle and invoking with exact types.

## 4. Separating Lookup, Invocation, and Linkage Errors

"Linkage error" is sometimes used loosely for every MethodHandle failure. In Java, distinguish **lookup errors**, **invocation errors**, and **JVM linkage errors** so you fix the actual problem.

| Phase | Example error | Typical meaning |
| --- | --- | --- |
| **Lookup.findStatic/findVirtual/...** | **NoSuchMethodException**, **NoSuchFieldException** | Name, parameter types, return type, or field type mismatches any member |
| **Lookup / access rights** | **IllegalAccessException** | Member exists but lookup lacks permission; may involve package/module rules |
| **invokeExact** | **WrongMethodTypeException** | Call-site type differs from **handle.type()**, possibly return type |
| **invoke / asType** | **WrongMethodTypeException** | Cannot adapt call-site type to handle |
| **Runtime conversion during call** | **ClassCastException**, **NullPointerException** | Invalid runtime reference cast or unboxing `null` |
| **Target method execution** | Any target exception, e.g. **ArithmeticException** | Business or runtime failure propagated from target |
| **JVM bytecode linkage** | **NoSuchMethodError**, **IllegalAccessError**, **IncompatibleClassChangeError** | Typically binary/classpath/module ABI incompatibility or JVM linkage rules |
| **invokedynamic / dynamic constant** | **BootstrapMethodError** | Bootstrap failed to resolve, threw, or returned an invalid call site/constant |

**NoSuchMethodException** is a **checked exception** thrown when code *searches* for a method via `Lookup`. **NoSuchMethodError** is a **LinkageError** during bytecode linkage, e.g., compiled code references a method missing from the class version loaded at runtime. Despite similar names, they belong to different phases and require different fixes.

**WrongMethodTypeException** is a **RuntimeException**, not a subclass of **LinkageError**. For **MethodHandle.invokeExact**, the signature-polymorphic bytecode has its own linkage behavior: provided descriptor syntax is valid and classes resolve, **a handle mismatching the call-site type** surfaces as **WrongMethodTypeException at invocation time**. Never equate every `WrongMethodTypeException` with **BootstrapMethodError**.

### Incorrect Lookup.findStatic and insufficient access

~~~java
MethodType type = MethodType.methodType(
        int.class, int.class, int.class);

// No member named "notThere" with requested signature:
lookup.findStatic(Example.class, "notThere", type);
// NoSuchMethodException

// Private member exists, yet publicLookup is not permitted:
MethodHandles.publicLookup().findStatic(
        Example.class, "secret", MethodType.methodType(int.class, int.class));
// IllegalAccessException
~~~

This snippet illustrates an `Example` class lacking `notThere(int,int)` and declaring `private static int secret(int)`. Handle these checked exceptions around lookup. Passing the wrong **Class** or a method with the same name but a different return type also fails lookup.

### Call-site mismatch

~~~java
// addHandle.type() == (int,int)int
long wrong = (long) addHandle.invokeExact(4, 5);
// WrongMethodTypeException because call site expects (int,int)long.
~~~

These error snippets will not complete normally without a `catch` block. The complete program in Section 6 catches each error deliberately and prints the result.

### Target method failure

~~~java
MethodHandle division = lookup.findStatic(
        Example.class,
        "divide",
        MethodType.methodType(int.class, int.class, int.class));

int value = (int) division.invokeExact(6, 0);
// ArithmeticException if Example.divide(int,int) computes a / b.
~~~

This error happens **after** handle and call site match. **invokeExact/invoke** never turns `ArithmeticException` into `WrongMethodTypeException`; target exceptions propagate directly. Accurate classification points you to input data bugs rather than trying to alter `MethodType`.

## 5. invokedynamic, CallSite, and BootstrapMethodError

**MethodHandle** is a dynamic-invocation API; **invokedynamic** is a **bytecode instruction** using a bootstrap method to link a call site on first execution. The two concepts are closely related but distinct.

Simplified flow of **invokedynamic**:

~~~text
invokedynamic in bytecode
    ↓ linked on first execution
bootstrap method receives Lookup + name + MethodType + bootstrap args
    ↓ returns a valid CallSite
CallSite holds target MethodHandle matching exact descriptor
    ↓
subsequent executions invoke the linked target
~~~

If the bootstrap cannot be resolved, throws an exception, or returns a **CallSite whose target has the wrong MethodType**, the JVM reports **BootstrapMethodError**. For dynamic constants, bootstrap failures or wrong constant types can also raise this error. That differs from calling **lookup.findStatic(...)** and catching **NoSuchMethodException**, or calling **handle.invokeExact(...)** and catching **WrongMethodTypeException**.

JVM/compiler features such as lambda linkage and certain string concatenations use **invokedynamic**. Using **MethodHandles.Lookup** in application code does not automatically emit a new `invokedynamic` instruction at each call.

### MutableCallSite requires a target of the exact same type

**MutableCallSite** holds a target `MethodHandle`; **dynamicInvoker()** returns a handle that calls the current target. Any replacement target must have a **MethodType strictly equal to the CallSite's type**:

~~~java
MutableCallSite site = new MutableCallSite(addHandle);
MethodHandle invoker = site.dynamicInvoker();
int total = (int) invoker.invokeExact(2, 8); // 10

site.setTarget(MethodHandles.constant(String.class, "oops"));
// WrongMethodTypeException: handle ()String mismatches (int,int)int.
~~~

This snippet assumes **addHandle** has type **(int,int)int**. Import **MutableCallSite** and **MethodHandles** and handle exceptions. **This merely illustrates the `CallSite` API in Java**, not emitting `invokedynamic` bytecode or a failing bootstrap. Thus, passing a mismatched target to **setTarget** throws **WrongMethodTypeException**, not **BootstrapMethodError**.

When a mutable `CallSite`'s target changes across threads, understand the visibility model of **MutableCallSite.syncAll(...)**, or choose **VolatileCallSite** when appropriate memory semantics are required. Calling **setTarget(...)** alone does not guarantee all threads see the update instantaneously.

### Steps to diagnose real linkage errors

1. Determine whether failure occurred during **lookup**, **invocation**, **bytecode linkage**, or **bootstrap**.
2. For **NoSuchMethodException**, print **Class**, member name, **MethodType**, and modifiers; verify the real signature and class loader.
3. For **IllegalAccessException**, inspect the Lookup context, member visibility, and JPMS **exports/opens**.
4. For **WrongMethodTypeException**, compare **handle.type()** with the call-site descriptor, checking **return type**, primitives vs wrappers, and receiver.
5. For **NoSuchMethodError/IllegalAccessError**, verify JAR/class versions loaded at runtime, binary compatibility, and module path/classpath.
6. For **BootstrapMethodError**, inspect **cause**, stack trace, bootstrap signature, and the returned **CallSite** target type. Never catch and ignore it; fix linkage logic or dependencies.
7. If the target method throws, debug the method or its input data as with a normal call.

Production applications must never use **catch (LinkageError)** as a routine fallback to keep running on a broken classpath. Fix the underlying binary or bootstrap defect.

## 6. Runnable Java 17+ Program: Verification and Error Classification

The following program uses **pure JDK**, covering exact/inexact/adapted calls, lookup failures, access denial, conversion errors, target exceptions, and **MutableCallSite**. It also runs a loop to warm up a call path; that loop **must not be treated as a performance benchmark**.

Save as **MethodHandleCallSiteDemo.java**:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.MutableCallSite;
import java.lang.invoke.WrongMethodTypeException;

public class MethodHandleCallSiteDemo {
    private static int add(int a, int b) {
        return a + b;
    }

    private static int divide(int a, int b) {
        return a / b;
    }

    private static int secret(int x) {
        return x * 2;
    }

    private static long loop(MethodHandle handle, int count)
            throws Throwable {
        long checksum = 0;
        for (int i = 0; i < count; i++) {
            checksum += (int) handle.invokeExact(i & 7, 1);
        }
        return checksum;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodType signature = MethodType.methodType(
                int.class, int.class, int.class);
        MethodHandle add = lookup.findStatic(
                MethodHandleCallSiteDemo.class, "add", signature);

        System.out.println("type=" + add.type());
        System.out.println("exact=" + (int) add.invokeExact(4, 5));
        System.out.println("widened=" + (long) add.invoke(4, 5));

        MethodHandle boxed = add.asType(MethodType.methodType(
                Integer.class, Integer.class, Integer.class));
        System.out.println("adaptedType=" + boxed.type());
        Integer boxedValue = (Integer) boxed.invokeExact(
                Integer.valueOf(3), Integer.valueOf(7));
        System.out.println("boxed=" + boxedValue);

        try {
            long wrong = (long) add.invokeExact(4, 5);
            System.out.println(wrong);
        } catch (WrongMethodTypeException expected) {
            System.out.println(
                    "exactMismatch=WrongMethodTypeException");
        }

        try {
            lookup.findStatic(
                    MethodHandleCallSiteDemo.class,
                    "missing", signature);
        } catch (NoSuchMethodException expected) {
            System.out.println(
                    "missingMember=NoSuchMethodException");
        }

        try {
            MethodHandles.publicLookup().findStatic(
                    MethodHandleCallSiteDemo.class, "secret",
                    MethodType.methodType(int.class, int.class));
        } catch (IllegalAccessException expected) {
            System.out.println(
                    "accessDenied=IllegalAccessException");
        }

        try {
            Object ignored = add.invokeWithArguments("not an int", 5);
            System.out.println(ignored);
        } catch (ClassCastException expected) {
            System.out.println(
                    "badArgument=ClassCastException");
        }

        MethodHandle division = lookup.findStatic(
                MethodHandleCallSiteDemo.class, "divide", signature);
        try {
            int value = (int) division.invokeExact(6, 0);
            System.out.println(value);
        } catch (ArithmeticException expected) {
            System.out.println(
                    "targetFailure=ArithmeticException");
        }

        MutableCallSite callSite = new MutableCallSite(add);
        MethodHandle dynamic = callSite.dynamicInvoker();
        System.out.println("callSiteType=" + dynamic.type());
        System.out.println("callSiteResult="
                + (int) dynamic.invokeExact(2, 8));

        try {
            callSite.setTarget(
                    MethodHandles.constant(String.class, "bad"));
        } catch (WrongMethodTypeException expected) {
            System.out.println(
                    "targetTypeMismatch=WrongMethodTypeException");
        }

        long warmup = 0;
        for (int k = 0; k < 5; k++) {
            warmup = loop(add, 10_000);
        }
        System.out.println("warmupChecksum=" + warmup);
        System.out.println("runChecksum=" + loop(add, 100_000));
    }
}
~~~

Compile and run with **JDK 17+**:

~~~bash
javac MethodHandleCallSiteDemo.java
java MethodHandleCallSiteDemo
~~~

**Deterministic stdout of the example:**

~~~text
type=(int,int)int
exact=9
widened=9
adaptedType=(Integer,Integer)Integer
boxed=10
exactMismatch=WrongMethodTypeException
missingMember=NoSuchMethodException
accessDenied=IllegalAccessException
badArgument=ClassCastException
targetFailure=ArithmeticException
callSiteType=(int,int)int
callSiteResult=10
targetTypeMismatch=WrongMethodTypeException
warmupChecksum=45000
runChecksum=450000
~~~

These results were verified using **JShell on JDK 24** with the exact program body. All APIs used are available in JDK 17.

**Key explanations:**

- **exact=9** comes from `(int,int)int`, while **widened=9** shows **invoke** accepts widening the return **int → long**.
- **boxed=10** shows the **(Integer,Integer)Integer** adapter built once via **asType**.
- **exactMismatch** is a call-site type error, neither a lookup failure nor a `BootstrapMethodError`.
- **missingMember/accessDenied** occur during handle creation, before any target method executes.
- **badArgument** occurs because `String` cannot be converted to primitive `int`.
- **targetFailure** proves a validly linked handle still propagates exceptions from the target method.
- **targetTypeMismatch** occurs when assigning a target with a different `MethodType` to `MutableCallSite`.
- **warmupChecksum** and **runChecksum** are checksums proving the call path executed; **they do not measure speed**, do not prove JIT compilation occurred, and do not show whether handles are faster or slower.

## 7. Warm-Up Cost: What Happens Before Steady-State Execution?

"Warm-up" is the phase where a running JVM gathers execution profiles and may optimize frequently executed paths. **There is no fixed invocation count** guaranteeing a `MethodHandle` is fully optimized across all JDKs, JVM flags, CPU architectures, or workloads.

Costs can be broken down into several stages:

| Stage | Timing and impact |
| --- | --- |
| **Class loading/verification/initialization** | Can occur on first use of involved classes; does not repeat on every invocation |
| **Lookup and MethodHandle creation** | Member resolution, access checks, handle allocation; cache if signature and access rights are stable |
| **Adapter creation** | **asType**, **bindTo**, and combinators can produce new handle chains; avoid rebuilding in hot loops |
| **Call-site linkage** | Signature-polymorphic call sites perform corresponding resolution; **invokedynamic** runs its bootstrap when linked the first time |
| **Interpretation and profiling** | JVM observes runtime behavior; degree of optimization depends on workload/JVM |
| **JIT compilation / inlining** | JVM may compile and optimize the call path; extent depends on call-site stability and logic |
| **GC, allocation, CPU cache, contention** | Can introduce timing variance even after the `MethodHandle` is ready |

**Looking up once and reusing** is usually sensible when the method/field and access privileges remain constant. For example:

~~~java
private static final MethodHandle ADD = findAdd();

private static MethodHandle findAdd() {
    try {
        return MethodHandles.lookup().findStatic(
                Example.class, "add",
                MethodType.methodType(
                        int.class, int.class, int.class));
    } catch (NoSuchMethodException | IllegalAccessException e) {
        throw new ExceptionInInitializerError(e);
    }
}
~~~

This is an **illustrative design pattern**, assuming class `Example` has static `add(int,int)` and proper imports; it is not a standalone program. Never call **MethodHandles.lookup().findStatic(...)** on every iteration when measuring **invokeExact** cost. Conversely, if measuring *lookup cost*, isolate the lookup operation in its own benchmark and label results clearly.

### Why a slower first invocation does not prove MethodHandle is slow

The first call may perform work that steady-state invocations never repeat. Wrapping **System.nanoTime()** around a short invocation loop can also end up measuring mostly **clock overhead, OS scheduling, and JIT compilation**. Picking arbitrary thresholds like 1,000 or 10,000 iterations and claiming "warm-up is done" is unreliable.

What matters is stating **the exact measurement question**:

1. **Cold-start latency**: latency when code or a call site executes the first time (including class init, lookup, and bootstrap if applicable).
2. **Steady-state throughput/latency**: latency once the JVM has profiled and optimized a stable path.
3. **Adapter/boxing cost**: difference between exact signatures, adapted handles, and generic paths doing identical actual work.
4. **Dynamic linkage cost**: bootstrap and call-site initialization; exclude from steady invocation throughput measurements.

A measurement is meaningful only when interpreted alongside **the exact costs it includes**.

## 8. Microbenchmarking with JMH: Separating Setup, Warm-Up, and Measurement

**JMH (Java Microbenchmark Harness)** is the OpenJDK-maintained tool for JVM microbenchmarking. It manages **warm-up iterations, measurement iterations, forks**, units, and safeguards against JVM dead-code elimination. JMH is an external library outside the JDK; this section applies to a JMH project set up per official tooling and documentation.

Example **MethodHandleBench.java** inside a **JMH project** (cannot be run standalone with only **javac**):

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(3)
public class MethodHandleBench {
    private MethodHandle add;
    private int left = 17;
    private int right = 23;

    public static int sum(int a, int b) {
        return a + b;
    }

    @Setup(Level.Trial)
    public void setup() throws ReflectiveOperationException {
        add = MethodHandles.lookup().findStatic(
                MethodHandleBench.class, "sum",
                MethodType.methodType(
                        int.class, int.class, int.class));
    }

    @Benchmark
    public int direct() {
        return sum(left, right);
    }

    @Benchmark
    public int handleExact() throws Throwable {
        return (int) add.invokeExact(left, right);
    }
}
~~~

**Proper usage:** Create a project via the JMH archetype per **https://github.com/openjdk/jmh/**, add the class above to the benchmark sources, build, and run with the JMH runner. The runner handles warm-up, measurement, and forks per annotations or CLI options. There is **no fixed stdout or speedup ratio** for this example: results depend on JVM, CPU, optimizations, machine load, and benchmark settings.

- **@Setup(Level.Trial)** initializes the `MethodHandle` before measurements, isolating **invocation cost**. To measure lookup, write a separate benchmark with appropriate setup; never mix both goals.
- **@State(Scope.Thread)** holds per-worker inputs; each benchmark returns **int** so JMH consumes the result.
- **@Warmup**, **@Measurement**, and **@Fork** control phases and run independent JVM forks.
- Both benchmarks must perform identical computations; comparing semantically different paths yields invalid conclusions.
- Trivial bodies like **sum(left,right)** can be heavily optimized by the JVM. Test varying inputs and representative workloads before generalizing from a simple addition.
- When using **Blackhole** for complex results, stick strictly to JMH's API; never assume printing to stdout inside a loop is a valid anti-optimization technique.

### Common mistakes when benchmarking MethodHandle

| Flawed practice | Why it skews results | Fix |
| --- | --- | --- |
| Comparing the first cold call of a handle to a warmed direct method | Mixes lookup/class init/JIT differences | Separate cold start from steady state |
| Creating a `MethodHandle` inside each iteration when testing invocation | Measures lookup/allocation too | Create handles in `@Setup` |
| Calling **asType(...)** inside the measured invocation loop | Measures adapter creation plus invocation | Pre-build adapters before measuring |
| Measuring **invokeWithArguments** instead of **invokeExact** and concluding all handles are slow | Measures generic adaptation/boxing/array allocation | Compare API variants matching actual usage |
| Discarding computed results | JIT may eliminate dead code | Return results or pass to JMH `Blackhole` |
| Printing **System.out.println** inside the measured loop | I/O dwarfs invocation cost | Print logs only outside measurements |
| Running 1 JVM / 1 loop and locking in numbers | JIT, scheduling, and GC fluctuate | Use multiple warm-up/measurement iterations and forks |
| Assuming JIT always triggers after N calls | Compiler/JVM decides by profile and flags | Check stability and use proper profiling tools |
| Extrapolating nanosecond microbenchmarks straight to end-to-end requests | Ignores GC, I/O, concurrency, caches/DB | Measure end-to-end under realistic load |

**Performance results carry no guarantee in the Java specification.** `MethodHandle` can be heavily optimized by the JVM when handle and call site are stable, yet can also incur overhead under polymorphic call sites, generic adaptation, or repeated lookups. Never claim "X times faster than reflection" without reproducible measurements on a specific JVM and workload.

## 9. Verify Correctness Before Measuring Speed

A practical **test matrix** for dynamic invocation mechanisms:

| Test | Expected outcome |
| --- | --- |
| Lookup with exact name, exact `MethodType`, and sufficient access | Creates handle; **handle.type()** matches expected |
| `MethodHandle` for instance method | Leading receiver in signature; invokes right object |
| Lookup with wrong method name, parameter, or return type | **NoSuchMethodException** |
| Lookup lacking privileges or missing valid module `opens` | **IllegalAccessException** |
| **invokeExact** with wrong return type or wrapper/primitive mismatch | **WrongMethodTypeException** |
| **invoke** with permitted conversion | Produces exact result; do not assume all conversions work |
| Invalid reference conversion | **ClassCastException** depending on adapter |
| Unboxing `null` | **NullPointerException** |
| Target method throws exception | Target exception propagates to caller |
| **MutableCallSite.setTarget** with wrong type | **WrongMethodTypeException** |
| Failing `invokedynamic` bootstrap | **BootstrapMethodError**; inspect cause |
| Wrong class/JAR version loaded at runtime | **NoSuchMethodError** or another `LinkageError` |
| Warm-up + JMH measurement | Reports observed metrics, variance, forks, JVM version; no hard-coded target numbers |

A pragmatic testing sequence:

1. Test **member lookup** separately: right class, name, `MethodType`, visibility, and class loader.
2. Test **call-site signatures** including return type, primitive/wrapper types, receivers, and adaptation cases.
3. Test **target behavior** (inputs, exceptions, side effects) independently of the invocation mechanism.
4. For bootstraps or mutable `CallSite`s, test **type invariants**, new target behavior, and cross-thread visibility.
5. Only then profile or run JMH benchmarks with representative data and inspect variance across forks.

Never substitute throughput benchmarks for functional verification: a blazingly fast call can still invoke the wrong overload or return corrupt results.

## 10. Common Confusions in Modern Java Applications

### Confusing runtime typing with compile-time typing

**(long) handle.invokeExact(...)** compiles, yet **the call site requests return type `long`**. That differs from **(long) (int) handle.invokeExact(...)**: the latter forces the invocation to return `int` and then lets Java widen `int` to `long` **after invocation**. Parentheses and cast placement genuinely matter for signature-polymorphic calls.

### Confusing successful handle creation with guaranteed target execution

**Lookup.findStatic** can succeed while the target method throws at runtime, or an adapter fails conversion. A test asserting only that **findStatic does not throw** fails to test business logic.

### Confusing bootstrap errors with invokeExact errors

A **BootstrapMethodError** belongs to **invokedynamic/dynamic-constant** linkage, whereas **WrongMethodTypeException** in **invokeExact** is a call-site type error when invoking a `MethodHandle`. They require different remediation.

### Confusing member MethodType with transformed handle types

**findVirtual** prepends the receiver; **bindTo** removes a leading reference; **asType** alters the call-site-facing signature; other combinators add or drop parameters. **Inspecting `handle.type()` at the call site** is always more reliable than reconstructing the original method's `MethodType` from memory.

### Confusing steady-state speed with startup cost

For a cold request, a one-time lookup/link/init cost may dominate. In a hot loop, per-call invocation overhead and JIT inlining dominate. No single microbenchmark represents both goals. When optimizing, evaluate handle caching and keeping adapter creation out of hot loops.

## 11. Self-Check Questions

1. **A handle has type (int,int)int. Is reading the result as `long` directly after `invokeExact` valid?** No. The call site requests **(int,int)long** and throws `WrongMethodTypeException`. Cast the `int` result after the exact call or use `invoke`/an explicit adapter.
2. **If `findStatic` throws `NoSuchMethodException`, should you catch `BootstrapMethodError`?** No. That is a member-lookup error; verify the method name and `MethodType`.
3. **A target method called via `invokeExact` throws `ArithmeticException`. Does that mean the signature mismatched?** No. That is an exception from the target itself, occurring after call-site type validation succeeded.
4. **What error occurs when `MutableCallSite.setTarget` receives a target of the wrong type?** Typically **WrongMethodTypeException** per `CallSite`'s type contract; not an `invokedynamic` bootstrap failure.
5. **Does a slower first call than the 100th call prove `invokeExact` is slow?** No. Class loading, lookup, linkage, JIT compilation, caches, or environment effects can cause that difference.
6. **How should you compare direct calls vs `MethodHandle` in steady state?** Use JMH performing identical work, prepare handles outside the measured region, run warm-up/measurement/forks, and examine both averages and variance.
7. **Should you use `invokeWithArguments` everywhere just for convenience?** No. It suits dynamic arguments, yet adds generic conversion overhead that typed call sites avoid.
8. **Which `LinkageError`s can indicate an incompatible classpath?** For instance, **NoSuchMethodError** or **IllegalAccessError** when bytecode and runtime ABI mismatch. Inspect the actual classes/JARs loaded at runtime.

**Takeaway:** With `MethodHandle`, **verify `handle.type()` and call-site signatures first**, **classify errors accurately across lookup → invocation → linkage/bootstrap**, and only then measure performance. **Warm-up has no fixed threshold**; use JMH for microbenchmarks and always verify correctness on target JVMs and realistic workloads.

**Current references:**

- [Java SE 25 — MethodHandle](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `invokeExact`, `invoke`, `asType`, `WrongMethodTypeException`.
- [Java SE 26 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): member lookup, access rights, and checked exceptions.
- [Java SE 21 — java.lang.invoke package](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/package-summary.html): `CallSite`, bootstraps, `invokedynamic`, and dynamic constants.
- [Java SE 17 — BootstrapMethodError](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/BootstrapMethodError.html): bootstrap linkage errors.
- [OpenJDK JMH](https://github.com/openjdk/jmh): JVM benchmarking harness and guides.
