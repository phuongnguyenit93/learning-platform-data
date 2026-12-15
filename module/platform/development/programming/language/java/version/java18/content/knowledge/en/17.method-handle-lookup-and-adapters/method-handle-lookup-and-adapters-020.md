# Comparing the Same Boundary Case Across Reflection, Exact Handle, and Adapted Handle

## 1. Goal and Context

In the **Lookup and Adapters** chapter of the Java 18 module, we use **the exact same target method, receiver, and input data** to compare three invocation paths:

1. **Core reflection:** `java.lang.reflect.Method.invoke(...)`.
2. **Exact method handle:** `MethodHandle.invokeExact(...)` on a direct handle obtained via `MethodHandles.Lookup`.
3. **Adapted method handle:** creating a new handle via `asType(...)`, then calling `invokeExact(...)` on the adapted handle.

This lesson verifies API contracts still valid on modern JDKs. Java 18's JEP 416 moved core reflection's implementation onto method handles, yet **did not collapse these three invocation forms into a single contract**. Differences in call-site types, receivers, argument conversions, return types, and exception handling must still be clearly understood.

After this lesson, you will be able to:

- Determine the exact `MethodType` of a handle before and after building an adapter.
- Explain why `Method.invoke` accepts `Integer` for a `long` target parameter while direct `invokeExact` requires `long` at the call site.
- Build a `(Counter,Integer)Long` adapter from a `(Counter,long)long` handle to process the same `Integer` value.
- Predict exceptions at the exact layer: member lookup, signature check, argument conversion, and target method execution.
- Show cases where all three invocation paths yield the same **business result** while differing in **interface and execution path**.

> **Scope Limit:** Use only `java.lang.reflect` and `java.lang.invoke` supported on JDK 18 and later. The behavioral outcomes below follow API contracts. Do not draw performance conclusions from printout counts in the demonstration program.

## 2. Picking a Concrete Boundary Case

Suppose `Counter` has an instance method:

~~~java
public long add(long delta) {
    return Math.addExact(base, delta);
}
~~~

The method **takes a primitive `long`**, yet a dynamic data source (such as a framework reading parameters from a registry) returns **`Integer.valueOf(2)`**.

Let us fix:

~~~text
Receiver:      Counter(base = 40)
Input data:    Integer.valueOf(2)
Target param:  long delta
Right result:  42 (primitive long in target method)
~~~

This is an instructive boundary case because `Integer` differs from `long`:

- Reflection can **unbox `Integer` to `int`, then widen `int` to `long`** under conversions allowed by `Method.invoke`.
- The direct handle has type `(Counter,long)long`. Calling `invokeExact` with `Integer` **mismatches**, even though the numeric value is `2`.
- An adapter validly created with `asType` can accept `Integer`, apply permitted conversions, and box the returned `long` into `Long`.

We also test two branches on **this same method**: passing `null` for the primitive parameter and overflowing `Math.addExact`. By sharing the target, we can separate errors of the **conversion layer** from errors thrown by **the method body**.

## 3. Three Invocation Shapes

| Property | Reflection | Exact Handle | Adapted Handle |
| --- | --- | --- | --- |
| Object used to invoke | `Method` | `MethodHandle` via `findVirtual` | New `MethodHandle` from `direct.asType(...)` |
| Receiver argument | Separate `obj` parameter of `Method.invoke` | First parameter in `MethodType` | Still first parameter in this example |
| Operation signature taking `delta` | `Method.invoke(Object,Object...)`; member declares `add(long)` | `(Counter,long)long` | `(Counter,Integer)Long` |
| Input `Integer.valueOf(2)` | Valid via unboxing + widening | Invalid if calling `invokeExact` with `Integer` | Valid via `asType` conversion |
| Return value at caller | `Object` holding `Long` | `long` | `Long` |
| Exception thrown by `add` body | Wrapped in `InvocationTargetException` | Propagated per method-handle rules | Propagated per method-handle rules |
| Lookup / permission checks | Obtain `Method` and check per reflection contract | `Lookup.findVirtual` checks permissions at handle creation | Uses already-authorized handle; `asType` grants no extra rights |

Do not confuse **the target method's declared type** with **the call-site type**. All three ultimately reach `Counter.add(long)`. The difference lies in the invocation interface wrapping it.

### Flow of the Same Value

~~~text
Counter(40) + Integer(2)
            |
            +--> Method.invoke(counter, Integer(2))
            |      Integer -> int -> long
            |      Counter.add(2L) -> long 42 -> Long -> Object
            |
            +--> direct.invokeExact(counter, 2L)
            |      Signature must match: (Counter,long)long
            |      Counter.add(2L) -> long 42
            |
            +--> adapted.invokeExact(counter, Integer(2))
                   Adapter signature: (Counter,Integer)Long
                   Integer -> int -> long
                   Counter.add(2L) -> long 42 -> Long
~~~

This diagram models observable conversions under the contract; it **does not** assert that the JVM necessarily allocates intermediate objects or executes each step as a distinct machine instruction. The JIT may optimize steps whenever semantics permit.

## 4. Complete Java Example Using the Same Target Method

Create file `SameBoundaryDemo.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public final class SameBoundaryDemo {

    public static final class Counter {
        private final long base;

        public Counter(long base) {
            this.base = base;
        }

        public long add(long delta) {
            return Math.addExact(base, delta);
        }
    }

    private static final Method REFLECTION;
    private static final MethodHandle DIRECT;
    private static final MethodHandle ADAPTED;

    static {
        try {
            // Target method signature: long add(long).
            REFLECTION = Counter.class.getMethod("add", long.class);

            MethodHandles.Lookup lookup = MethodHandles.lookup();

            // Instance handle: receiver is the first parameter.
            DIRECT = lookup.findVirtual(
                    Counter.class,
                    "add",
                    MethodType.methodType(long.class, long.class));

            // Adapter for Integer input and Long output.
            ADAPTED = DIRECT.asType(
                    MethodType.methodType(
                            Long.class, Counter.class, Integer.class));

        } catch (ReflectiveOperationException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    public static void main(String[] args) throws Throwable {
        Counter counter = new Counter(40L);
        Integer delta = Integer.valueOf(2);

        System.out.println("direct type=" + DIRECT.type());
        System.out.println("adapted type=" + ADAPTED.type());

        // 1. Reflection: Integer -> int -> long; Object/Long result.
        Object reflected = REFLECTION.invoke(counter, delta);
        System.out.println("reflection=" + reflected
                + " (" + reflected.getClass().getSimpleName() + ")");

        // 2. invokeExact: requires exact long at call site.
        long exact = (long) DIRECT.invokeExact(counter, 2L);
        System.out.println("exact=" + exact);

        // 3. invokeExact on adapter: takes Integer, returns Long.
        Long adapted = (Long) ADAPTED.invokeExact(counter, delta);
        System.out.println("adapted=" + adapted);

        // 4. Wrong signature at DIRECT call site: Integer and Long.
        try {
            Long impossible = (Long) DIRECT.invokeExact(counter, delta);
            System.out.println(impossible);
        } catch (WrongMethodTypeException expected) {
            System.out.println("direct mismatch=WrongMethodTypeException");
        }

        // 5. Null for primitive parameter via reflection.
        try {
            REFLECTION.invoke(counter, (Object) null);
        } catch (IllegalArgumentException expected) {
            System.out.println("reflection null=IllegalArgumentException");
        }

        // 6. Null for adapter: fails unboxing Integer to primitive.
        try {
            Long impossible = (Long) ADAPTED.invokeExact(
                    counter, (Integer) null);
            System.out.println(impossible);
        } catch (NullPointerException expected) {
            System.out.println("adapter null=NullPointerException");
        }

        // 7. All three paths reach the overflowing body.
        Counter overflow = new Counter(Long.MAX_VALUE);

        try {
            REFLECTION.invoke(overflow, Integer.valueOf(1));
        } catch (InvocationTargetException expected) {
            System.out.println("reflection target="
                    + expected.getCause().getClass().getSimpleName());
        }

        try {
            long impossible = (long) DIRECT.invokeExact(overflow, 1L);
            System.out.println(impossible);
        } catch (ArithmeticException expected) {
            System.out.println("exact target=ArithmeticException");
        }

        try {
            Long impossible = (Long) ADAPTED.invokeExact(
                    overflow, Integer.valueOf(1));
            System.out.println(impossible);
        } catch (ArithmeticException expected) {
            System.out.println("adapter target=ArithmeticException");
        }
    }
}
~~~

The program uses standard APIs only. Run on a modern JDK supporting Java 18:

~~~sh
javac SameBoundaryDemo.java
java SameBoundaryDemo
~~~

Expected output:

~~~text
direct type=(Counter,long)long
adapted type=(Counter,Integer)Long
reflection=42 (Long)
exact=42
adapted=42
direct mismatch=WrongMethodTypeException
reflection null=IllegalArgumentException
adapter null=NullPointerException
reflection target=ArithmeticException
exact target=ArithmeticException
adapter target=ArithmeticException
~~~

The `direct type`/`adapted type` output is produced by `MethodType.toString()`. Actual signatures can be verified more reliably via type equality checks in the next section; you should not parse strings to drive program control flow.

### Why Do All Three Yield `42`?

The inputs take different expression shapes on each path, yet all deliver `long 2` when the target method starts running. `Counter.add(2L)` computes `40 + 2`.

The reflection call returns an `Object` containing `Long` because the target method has primitive return type `long`. The exact handle preserves the primitive `long` result. The adapter requested return type `Long`, so the result is boxed by the adaptation mechanism.

### Why Does `DIRECT.invokeExact(counter, delta)` Fail?

`DIRECT.type()` is `(Counter,long)long`. Yet in the expression:

~~~java
Long impossible = (Long) DIRECT.invokeExact(counter, delta);
~~~

`delta` has static type `Integer` and the call site expects result `Long`. The call-site signature fails to match both **the parameter** and **the return type** of the handle. `invokeExact` performs no conversions to fix that and throws `WrongMethodTypeException`.

**Important:** if you replace `delta` with `2L` while still requesting `Long` as the result:

~~~java
// Still a type mismatch: (Counter,long)Long differs from (Counter,long)long.
// Long boxed = (Long) DIRECT.invokeExact(counter, 2L);
~~~

Exact invocation still fails because of **the return type**. The right form is:

~~~java
long value = (long) DIRECT.invokeExact(counter, 2L);
~~~

## 5. Reading `type()` Before Calling and After Building Adapters

We do not have to guess signatures. `MethodHandle.type()` returns an immutable `MethodType` holding the parameter type list and return type.

For the example above:

~~~java
MethodType expectedDirect = MethodType.methodType(
        long.class, Counter.class, long.class);

MethodType expectedAdapted = MethodType.methodType(
        Long.class, Counter.class, Integer.class);

if (!DIRECT.type().equals(expectedDirect)) {
    throw new IllegalStateException("Direct handle has wrong signature");
}

if (!ADAPTED.type().equals(expectedAdapted)) {
    throw new IllegalStateException("Adapter has wrong signature");
}
~~~

`MethodType.methodType(returnType, parameterTypes...)` always places the **return type first**, followed by parameter types. For instance methods, the receiver is the direct handle's first parameter (`Counter.class`); for static methods, the handle has no receiver parameter.

### What Does the `asType` Adapter Change?

The adapter-creation line:

~~~java
MethodHandle adapted = DIRECT.asType(
        MethodType.methodType(Long.class, Counter.class, Integer.class));
~~~

can be understood under the contract as follows:

| Stage | Type | Behavior |
| --- | --- | --- |
| Adapter call site | `(Counter,Integer)Long` | Callers must match the **new** signature when using `invokeExact` |
| Incoming argument | `Integer` | Unboxed to `int`, then widened to `long` for target |
| Target method | `(Counter,long)long` | Runs `Counter.add(long)` |
| Target method result | `long` | Boxed to `Long` for caller |
| Original `DIRECT` object | `(Counter,long)long` | **Unchanged** because `asType` returns a different handle |

If `asType` cannot establish conversions under API rules, it throws `WrongMethodTypeException` right at **adapter creation**. If the adapter builds cleanly yet a **runtime value** fails to convert, the error surfaces only **when invoking the adapter**.

Not every Java conversion is supported by `asType`. Check the `MethodHandle.asType` contract on your target JDK, especially when combining reference types, boxing/unboxing, and numeric widening or narrowing.

## 6. Same `null`, Error Surfaces at Different Layers

On target `Counter.add(long)`, there is no `long` value corresponding to `null`. Yet how the three APIs represent parameters makes the error manifest differently.

### Reflection

~~~java
REFLECTION.invoke(counter, (Object) null);
~~~

This line tries to pass **one null argument** to the primitive `long` parameter. `Method.invoke` cannot unbox `null` for a primitive type, so it throws `IllegalArgumentException` before the target method begins executing.

Here the `(Object) null` cast is deliberate: `Method.invoke` is itself a varargs method taking `Object...`. Passing `(Object[]) null` as the final argument would instead mean **a null argument array**, not a single null argument element.

### Exact Handle

`DIRECT` requires its second parameter to have type **`long`**. An exact call site using an `Integer` variable or ill-typed `null` is rejected by the call-site signature; there is no `long null` value.

~~~java
// Wrong exact signature: Integer differs from long.
// long invalid = (long) DIRECT.invokeExact(counter, (Integer) null);
~~~

This mismatch belongs to the **`WrongMethodTypeException`** layer, not a business logic error inside `Counter.add`.

### Adapted Handle

`ADAPTED` expects `Integer`, so an exact call site accepts an expression of **static type `Integer`**, even when its runtime value is `null`:

~~~java
Long invalid = (Long) ADAPTED.invokeExact(
        counter, (Integer) null);
~~~

The call-site signature **matches the adapter**; however, unboxing `null` `Integer` to a primitive before invoking the target triggers `NullPointerException`.

This clearly illustrates the difference among:

- **Call-site type matching:** `handle.type()` compared to the signature emitted by the compiler.
- **Runtime value conversion:** whether data converts cleanly through the adapter.
- **Target method execution:** whether the method runs and throws its own error.

### Error Table for `null` Input

| Invocation Path | Type Accepted at Call Site | Layer Causing Failure |
| --- | --- | --- |
| `REFLECTION.invoke(counter, (Object) null)` | Reflection interface accepts `Object` | `IllegalArgumentException` because `null` cannot convert to `long` |
| `DIRECT.invokeExact(counter, (Integer) null)` with `long` result | Mismatches `(Counter,long)long` | `WrongMethodTypeException` |
| `ADAPTED.invokeExact(counter, (Integer) null)` with `Long` result | Matches `(Counter,Integer)Long` | `NullPointerException` in adapter's unboxing step |

None of the three paths reach `Counter.add` with a valid `long`.

## 7. Same Business Exception, Different Propagation

`Math.addExact(base, delta)` was chosen to produce an easily verifiable overflow exception:

~~~java
Counter overflow = new Counter(Long.MAX_VALUE);
~~~

With `delta = 1`, addition overflows `long` and `Math.addExact` throws `ArithmeticException`.

All three invocation paths convert the input into `long 1` before executing the target method, so the underlying business error is identical.

**Reflection:**

~~~java
try {
    REFLECTION.invoke(overflow, Integer.valueOf(1));
} catch (InvocationTargetException ex) {
    Throwable cause = ex.getCause();
    // cause is the ArithmeticException thrown by Math.addExact.
}
~~~

Under the `Method.invoke` contract, exceptions thrown by **the target method body** are wrapped in `InvocationTargetException`. The caller must call `getCause()` to see the underlying cause.

**Exact handle:**

~~~java
try {
    long value = (long) DIRECT.invokeExact(overflow, 1L);
} catch (ArithmeticException ex) {
    // Error from Math.addExact propagates directly.
}
~~~

**Adapted handle:**

~~~java
try {
    Long value = (Long) ADAPTED.invokeExact(
            overflow, Integer.valueOf(1));
} catch (ArithmeticException ex) {
    // Still the target method's error, not wrapped in InvocationTargetException.
}
~~~

Having `asType` convert arguments and results **does not turn the adapter into `Method.invoke`**. `java.lang.invoke` adapters do not perform Core Reflection's `InvocationTargetException` wrapping.

### Do Not Conflate Error Sources

| Error Source | Example | Analysis |
| --- | --- | --- |
| Wrong member lookup | `getMethod("add", Integer.class)` for member declared `long` | `NoSuchMethodException` on wrong parameter type; reflection does not resolve overloads from runtime data |
| Unauthorized handle lookup | `Lookup.findVirtual` on disallowed private member | `IllegalAccessException` at handle creation; adapters do not widen access |
| Wrong exact signature | `DIRECT.invokeExact(counter, delta)` with `Integer` `delta` | `WrongMethodTypeException` before target runs |
| Unconvertible runtime data | `ADAPTED.invokeExact(counter, (Integer) null)` | `NullPointerException` unboxing before target |
| Target method throws | `Math.addExact(Long.MAX_VALUE, 1L)` | Reflection wraps in `InvocationTargetException`; method handle propagates target error directly |
| Invalid receiver | Passing wrong-type receiver for instance member | Check each API contract: `Method.invoke` differs from handle typing |

From these three scenarios—**valid input, `null`, and overflow**—learners can observe each error layer without changing the target method.

## 8. `invokeExact`, `invoke`, and `asType`: Distinguishing Them Clearly

In the example, we deliberately built an adapter with `asType` and called `invokeExact`. Another option is calling `invoke(...)` directly on the original handle.

`MethodHandle.invoke(...)` can adapt the call-site signature using supported conversions, in principle like `asType`. Thus on `DIRECT` of type `(Counter,long)long`:

~~~java
Counter c = new Counter(40L);
Integer input = Integer.valueOf(2);

// Can adapt Integer -> long and long -> Object.
Object result = DIRECT.invoke(c, input);
System.out.println(result); // 42
~~~

Meanwhile:

~~~java
// Invalid if keeping Integer and expecting Object on invokeExact.
// Object result = DIRECT.invokeExact(c, input);
~~~

Key differences:

| Approach | Characteristics | When to Consider |
| --- | --- | --- |
| `DIRECT.invokeExact(c, 2L)` | Call-site types match original handle identically | Caller knows exact signature and wants a strict typed interface |
| `DIRECT.invoke(c, input)` | Can adapt right at call site per supported rules | Caller understands conversion rules and wants `invoke` |
| `ADAPTED.invokeExact(c, input)` | Adapter created upfront with new fixed type | Framework normalizes handles to a common contract and reuses the adapter |
| `REFLECTION.invoke(c, input)` | Uses `Method` metadata and reflection interface | Need reflective discovery or manipulation |

In both `invoke` and adapter usage, **never assume every value converts safely**. A statically valid call site can still fail when an actual runtime value cannot unbox or cast.

A helpful rule: **if you created an adapter, inspect `adapter.type()` and call using the new signature**. If you did not create an adapter, inspect `direct.type()` to confirm `invokeExact`'s expectations.

## 9. Access Rights and Receivers Are Not Altered by Adapters

We used a public `Counter` and public `add` to isolate the type-conversion question. In real applications, finding members must also obey Java access rules and module boundaries.

### Reflection

~~~java
Method method = Counter.class.getMethod("add", long.class);
~~~

`getMethod` locates matching public methods. For non-public members, `getDeclaredMethod` can return metadata yet `invoke` still obeys access checks; `trySetAccessible()` can suppress checks only under JPMS-permitted conditions.

### Method Handle

~~~java
MethodHandle direct = MethodHandles.lookup().findVirtual(
        Counter.class,
        "add",
        MethodType.methodType(long.class, long.class));
~~~

`Lookup.findVirtual` checks the name/signature and `Lookup` access capabilities **when creating the handle**. `MethodHandle.asType` transforms only the invocation interface of an **existing handle**; it never grants access to a private member the original lookup was denied.

### The Receiver Remains a Receiver

Because `add` is an instance method, the direct handle has `Counter` as its first parameter; our adapter likewise keeps `Counter` as its first parameter:

~~~text
DIRECT:  (Counter,long)long
ADAPTED: (Counter,Integer)Long
~~~

`asType` here alters only `delta` and the return type. It **does not bind the receiver**. To fix an existing receiver, call `bindTo(counter)` on an eligible handle; the resulting handle has one fewer parameter and must be re-checked via `type()`.

Reflection takes the receiver as a separate parameter to `Method.invoke`. When porting code from reflection to Method Handles, this is a common source of argument-count and argument-order bugs.

## 10. Disciplined Verification on Your Target JDK

This lesson does not require benchmarking, yet you must verify **behavior** rather than guessing from API names.

A practical workflow:

1. Fix **one** target method and **one** receiver to avoid changing domain behavior during comparison.
2. Record `REFLECTION.getParameterTypes()` alongside `DIRECT.type()` and `ADAPTED.type()`; confirm `long.class` differs from `Integer.class`.
3. Verify valid input `Integer.valueOf(2)` to see all three paths produce the same numeric result.
4. Verify wrong `invokeExact` signature; distinguish **method-type** mismatches from value-conversion errors.
5. Verify `null` to observe reflection throwing `IllegalArgumentException` while the adapter throws `NullPointerException` when unboxing.
6. Verify overflow to compare `InvocationTargetException.getCause()` against directly propagated `ArithmeticException`.
7. If running inside named modules or accessing non-public members, add separate lookup/`opens` permission tests instead of mixing them with conversion checks.
8. Record the exact JDK runtime (e.g., `java -version`) when reporting verification results.

### If Performance Comparison Is Needed

Java 18's JEP 416 explains that core reflection uses method handles in the JDK's internal implementation. That **does not** mean `Method.invoke` and `MethodHandle.invokeExact` share the same contract, nor does it guarantee one API is always faster than the other.

To measure speed, use a proper microbenchmark (typically JMH), isolating **member lookup**, **adapter creation**, **invocation**, **boxing/unboxing**, and **method body** costs. Include warmup, forks, and representative data. `SameBoundaryDemo` above is designed strictly to compare **semantics and error layers**.

## 11. Easily Mistaken Conclusions

| Claim | What Is True Under the Contract |
| --- | --- |
| "If `Integer` can be passed to reflection, it can be passed as-is to `invokeExact`." | False. `invokeExact` requires the call-site signature to match `handle.type()`. |
| "`asType` mutates the original handle's signature." | False. It returns a new handle; `DIRECT.type()` is unchanged. |
| "Once `asType` builds, passing any value succeeds." | False. Runtime values can still fail during unboxing/casting, such as `null`. |
| "Reflection wraps every error in `InvocationTargetException`." | False. Exceptions thrown by **the target method body** are wrapped; receiver/argument errors can occur directly on `invoke`. |
| "`invokeExact` should auto-unbox `Integer` because the target takes `long`." | False. You must invoke with exact `long` or deliberately create/invoke an adapted path. |
| "Using `asType` bypasses private access." | False. Handle-creation rights were checked by `Lookup`; adapters grant no new privileges. |
| "All three calls return `42`, so their cost and execution mechanics are identical." | False. Identical business results say nothing about adapter overhead, boxing, JIT optimization, or implementation paths. |

## 12. Self-Check Questions

**Question 1.** `DIRECT.type()` is `(Counter,long)long`. Why does `Long x = (Long) DIRECT.invokeExact(counter, Integer.valueOf(2))` fail?

**Answer:** The call-site signature is `(Counter,Integer)Long`, which does not match `(Counter,long)long`. `invokeExact` throws `WrongMethodTypeException` without automatically unboxing, widening, or boxing.

**Question 2.** Why can `REFLECTION.invoke(counter, Integer.valueOf(2))` return `42`?

**Answer:** `Method.invoke` permits converting `Integer` by unboxing to `int` and widening to `long` for the target parameter, then boxes the `long` result into `Long` inside the returned `Object`.

**Question 3.** Does the `(Counter,Integer)Long` adapter guarantee `ADAPTED.invokeExact(counter, (Integer) null)` will succeed?

**Answer:** No. The call site matches **static types**, yet `null` cannot unbox to a primitive, so the adapter's conversion raises `NullPointerException`.

**Question 4.** Why does the overflow exception share the same name in the program output even though the reflection path uses `InvocationTargetException`?

**Answer:** The program extracts `getCause()` from `InvocationTargetException` to print the underlying exception name. Method Handles propagate the `ArithmeticException` thrown by the target method directly to the caller; the underlying exception name is `ArithmeticException` in all cases.

**Question 5.** If you call `bindTo(counter)` on `DIRECT`, can you call `invokeExact(counter, 2L)` on the new handle?

**Answer:** No. After binding the receiver, the new handle has type `(long)long`; the receiver is already fixed and is no longer a call-site parameter.

**Question 6.** Can `asType` be used to invoke a private method that `Lookup.findVirtual` denied?

**Answer:** No. There is no valid handle to adapt, and `asType` grants no additional privileges. You must fix the access-control design or use a public API.

## Key Takeaways

- **The same `Counter.add(long)` method can yield the same business result through three distinct invocation contracts.**
- Reflection automatically applies certain invocation conversions and returns `Object`; errors from the target method are wrapped in `InvocationTargetException`.
- `invokeExact` requires the call-site signature to match **every parameter type and the return type** in `MethodHandle.type()`.
- `asType` creates a **new handle** with a different signature when conversions are supported; runtime values must still be compatible when invoking the adapter.
- Clearly distinguish **lookup/permission errors**, **call-site type errors**, **data-conversion errors**, and **exceptions inside the target method**.
- Java 18's JEP 416 changed core reflection's implementation; it did not erase the observable API differences between reflection and Method Handles on modern JDKs.

**Reference Materials:** [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416); Javadoc for `java.lang.reflect.Method.invoke`, `java.lang.reflect.InvocationTargetException`; `java.lang.invoke.MethodHandle` (`invokeExact`, `invoke`, `asType`, `type`), `MethodType`, and `MethodHandles.Lookup` on your exact deployment JDK version.
