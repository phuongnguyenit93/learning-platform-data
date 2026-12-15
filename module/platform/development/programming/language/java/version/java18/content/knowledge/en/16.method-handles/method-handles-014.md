# asType(): Creating Explicit Adapters for Reference Conversion, Boxing, Unboxing, and Primitive Widening

> **Chapter:** MethodHandle  
> **Module:** `JAVA_VERSION_JAVA18`  
> **Goal:** Understand how `MethodHandle.asType(MethodType)` creates an adapter with a new invocation type, converting each argument and return value under the JDK contract; practice reference casts, boxing, unboxing, primitive widening, and handling `void`; distinguish adapter-creation failures from invocation-time failures.
>
> **Modern scope:** `MethodHandle` and `asType` date from Java 7, not Java 18. JEP 416 (Java 18) reimplemented core reflection on top of method handles; this lesson teaches **public APIs still used on modern JDKs**, without relying on internal or legacy techniques.

## 1. Scenario: A MethodHandle Has a Different Type Than the Caller's API

Suppose a system has a Java method:

~~~java
static long twice(long value) {
    return value * 2;
}
~~~

A `MethodHandle` pointing to it has type:

~~~text
(long)long
~~~

Yet application calling code may only hold an `int`, or a framework passes a boxed `Integer` and expects `Object` back.

We must distinguish three approaches:

1. **Convert values before calling:** external code performs conversions itself.
2. **Call `invoke`:** the JVM can adapt the call-site type under `asType` rules.
3. **Create an adapter with `asType(newType)`:** explicitly expose a new `MethodHandle` with the desired type, then invoke it with `invokeExact`.

Conceptual flow:

~~~text
Target handle:     (long)long
       |
       | asType((int)long)
       v
Adapter handle:    (int)long
       |
       | caller passes int = 21
       v
Adapter widens int -> long, invokes target, returns long = 42
~~~

`asType` does not alter the original Java method. It produces **an adapted handle** so the caller sees a different type, while conversions remain subject to limits.

## 2. Master MethodType Before Learning asType

`java.lang.invoke.MethodType` describes the exact type of a method handle: its return type and ordered list of parameter types.

~~~java
import java.lang.invoke.MethodType;

MethodType original = MethodType.methodType(long.class, long.class);
MethodType desired = MethodType.methodType(long.class, int.class);

System.out.println(original); // (long)long
System.out.println(desired);  // (int)long
~~~

The syntax `methodType(returnType, parameterTypes...)` always puts the **return type first** in the factory call, even though `toString()` displays `(parameters)return`.

Examples:

| Call | MethodType String | Meaning |
|---|---|---|
| `methodType(int.class, int.class)` | `(int)int` | Takes `int`, returns `int` |
| `methodType(long.class, int.class)` | `(int)long` | Takes `int`, returns `long` |
| `methodType(Object.class, Integer.class)` | `(Integer)Object` | Takes `Integer`, returns `Object` |
| `methodType(void.class, String.class)` | `(String)void` | Takes `String`, returns nothing |
| `methodType(String.class)` | `()String` | No parameters, returns `String` |

`MethodType` is immutable. `MethodHandle.type()` returns the handle's current type. Observe both the **before** and **after** types around adaptation, not just the target method's name.

### 2.1. MethodHandle is a typed reference, not a reflection Method

`MethodHandle` is a callable object with a defined type. It differs from `java.lang.reflect.Method`:

- `Method.invoke` accepts a receiver and `Object...`; arguments and return values are handled under reflection rules.
- `MethodHandle.invokeExact` links strictly against the **exact call-site type**.
- `MethodHandle.invoke` accepts certain type differences via `asType`-style conversion.
- `MethodHandle.asType` lets you create an explicit adapter and inspect `adapter.type()`.

`asType` has been defined since Java 7; do not confuse it with Java 18's JEP 416 reflection reimplementation work.

## 3. Contract of asType(newType)

Method:

~~~java
public final MethodHandle asType(MethodType newType)
~~~

When successful, it returns a `MethodHandle` satisfying:

~~~java
adapter.type().equals(newType) // true
~~~

When `newType.equals(original.type())`, the API specification states it returns `original` itself rather than allocating a new adapter.

For a **fixed-arity** handle, the parameter counts of both types must match. The adapter executes the logical pipeline:

1. Accept arguments of types `newType.parameterType(i)`.
2. Convert each argument to `original.type().parameterType(i)`.
3. Invoke the original handle with the converted arguments.
4. Convert the return value from `original.type().returnType()` to `newType.returnType()`.
5. Return the result to the caller.

This is a *pairwise* conversion pipeline: one new parameter maps to one old parameter, without reordering, inserting parameters, or packing arrays. Variable-arity collectors have special rules covered later.

### 3.1. Conversion direction matters greatly

| Position | Conversion Direction |
|---|---|
| Incoming arguments | `newType parameter` → `original parameter` |
| Outgoing return value | `original return` → `newType return` |

Thus a target handle accepting `long` can easily be adapted to **accept `int`**: the caller passes `int`, and the adapter widens `int -> long` before invoking the target.

Conversely, a target handle accepting `int` generally **cannot** be adapted to accept `long` with `asType`: passing `long` to an `int` target requires narrowing `long -> int`, which is not primitive widening.

## 4. The asType Conversion Rules Table

Main conversions per the `MethodHandle.asType` Javadoc:

| From | To | Rule | Example |
|---|---|---|---|
| Same type | Same type | No change | `int -> int` |
| Reference | Reference | Reference cast; checked at runtime if needed | `Object -> String`, `String -> Object` |
| Primitive | Primitive | Primitive widening per Java method invocation rules | `byte -> int`, `int -> long`, `float -> double` |
| Primitive | Reference | Boxing followed by optional reference widening | `int -> Integer`, `int -> Number`, `long -> Object` |
| Reference | Primitive | Unboxing followed by optional primitive widening | `Integer -> int`, `Integer -> long`, `Object holding Integer -> long` |
| Any return value | `void` | Discard return value | `int -> void` |
| `void` return | Reference | Supply `null` | `void -> String` |
| `void` return | Primitive | Supply corresponding zero value | `void -> int` yields `0`, `void -> boolean` yields `false` |

Read the table in the **actual data-flow direction**. For arguments, the direction is adapter parameter to target parameter. For return values, the direction is target result to adapter result.

`boolean` never widens to numeric primitives or vice versa. Conversions like `long -> int`, `double -> float`, and `int -> short` are **primitive narrowing** and are not permitted by `asType` as ordinary primitive-to-primitive conversions.

### 4.1. Not every reference conversion is verified upfront

Two reference types can be bridged by a cast even when there is no direct subtype relationship. Because a runtime value might be `null` or a matching subtype in some cases, the adapter can be constructed and only fail at invocation time if the cast is invalid.

For instance, an adapter taking `Object` for a `String` target builds cleanly. Passing `"Java"` succeeds; passing `Integer.valueOf(7)` throws `ClassCastException` upon invocation.

### 4.2. Reference-to-primitive must be unboxable

Not every reference type can convert to a primitive in `asType`.

- `Integer -> int`: yes.
- `Integer -> long`: unbox `int` then widen to `long`.
- `Object -> int`: adapter can be created; runtime object must hold a compatible wrapper.
- `String -> int`: no valid unboxing exists; `asType` does not parse `"123"` into a number.

Whenever a required conversion cannot be established, `asType` throws `WrongMethodTypeException`.

## 5. Primitive Widening Example: int to long

Create `PrimitiveWidening.java`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class PrimitiveWidening {
    public static long twice(long x) {
        return x * 2;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle target = MethodHandles.lookup().findStatic(
                PrimitiveWidening.class,
                "twice",
                MethodType.methodType(long.class, long.class));

        MethodHandle adapter = target.asType(
                MethodType.methodType(long.class, int.class));

        System.out.println("target=" + target.type());
        System.out.println("adapter=" + adapter.type());

        long result = (long) adapter.invokeExact(21);
        System.out.println("result=" + result);
    }
}
~~~

Output:

~~~text
target=(long)long
adapter=(int)long
result=42
~~~

At `invokeExact(21)`, literal `21` is `int`, and the `(long)` cast sets the expected call-site return type to `long`. Since `adapter.type()` is `(int)long`, the signature matches completely.

The target remains `(long)long`. The adapter widens `int` to `long`, calls `twice`, and returns `long`. No primitive narrowing occurs.

### 5.1. Widening is one-way, never reversible automatically

Suppose the target is:

~~~java
static int triple(int x) {
    return x * 3;
}
~~~

If `target.type()` is `(int)int`, requesting:

~~~java
MethodType wrong = MethodType.methodType(int.class, long.class);
target.asType(wrong); // WrongMethodTypeException
~~~

Reason: the new parameter is `long`, yet the target requires `int`. The adapter would have to perform `long -> int` narrowing, so the request is invalid.

Conversely, a new type `(byte)long` must be evaluated in **both directions**: input `long -> int` is disallowed, while output `int -> byte` is also disallowed. You cannot look at one valid conversion and assume the whole method type is accepted.

## 6. Testing Primitive Widening Across Types

Standard Java primitive widening conversions:

| Source | Can Widen To |
|---|---|
| `byte` | `short`, `int`, `long`, `float`, `double` |
| `short` | `int`, `long`, `float`, `double` |
| `char` | `int`, `long`, `float`, `double` |
| `int` | `long`, `float`, `double` |
| `long` | `float`, `double` |
| `float` | `double` |
| `double` | No wider primitive |
| `boolean` | No widening to numeric types |

Widening does not mean every value keeps absolute mathematical precision. For instance, `long -> float` is a widening conversion per JLS yet can lose precision because `float` cannot represent every `long` value exactly.

### 6.1. Example from int to double

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class WidenToDouble {
    public static double square(double value) {
        return value * value;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle target = MethodHandles.lookup().findStatic(
                WidenToDouble.class,
                "square",
                MethodType.methodType(double.class, double.class));

        MethodHandle adapter = target.asType(
                MethodType.methodType(double.class, int.class));

        double result = (double) adapter.invokeExact(3);
        System.out.println(result);
    }
}
~~~

Output:

~~~text
9.0
~~~

Here argument `int -> double` is valid widening. The target's return value remains `double`.

## 7. Reference Conversion: Upcasts and Runtime-Checked Downcasts

Original target:

~~~java
static String uppercase(String text) {
    return text.toUpperCase(java.util.Locale.ROOT);
}
~~~

The target type is `(String)String`. We can create a general `(Object)Object` adapter:

~~~java
MethodHandle general = target.asType(
        MethodType.methodType(Object.class, Object.class));
~~~

Argument direction: `Object -> String`, so the adapter casts to `String` upon invocation. Return direction: `String -> Object`, which is reference widening.

### 7.1. Valid runtime object

~~~java
Object input = "java";
Object result = (Object) general.invokeExact(input);
System.out.println(result); // JAVA
~~~

Here `input` is declared `Object`, matching `general`'s parameter. The actual runtime value is `String`, so the cast succeeds.

### 7.2. Wrong runtime object

~~~java
Object input = Integer.valueOf(123);
Object result = (Object) general.invokeExact(input);
// ClassCastException when adapter tries to cast Integer to String.
~~~

Creating `general` succeeds; failure occurs only when an incompatible value is passed. `asType` cannot foresee every runtime value passed later.

### 7.3. Narrower reference return type

A target returning `Object` can be adapted to return `String`. Yet if the target actually returns `Integer`, casting the result `Object -> String` fails after the target executes.

Note: reference casting is not parsing or formatting logic. `asType` cannot turn an `Integer` into `"123"` by calling `toString()`; transforming content requires a dedicated adapter such as `filterReturnValue`.

## 8. Boxing: Primitive Becomes Wrapper/Reference

**Boxing** turns a primitive into its corresponding wrapper object:

- `int -> Integer`.
- `long -> Long`.
- `boolean -> Boolean`.
- After boxing, the object can undergo reference widening, such as `Integer -> Number` or `Long -> Object`.

Suppose the target has type `(long)long`. Create adapter:

~~~java
MethodHandle boxed = target.asType(
        MethodType.methodType(Object.class, Integer.class));
~~~

The new type is `(Integer)Object`. When the caller passes an `Integer`:

1. `Integer` is unboxed to `int`.
2. `int` widens to `long` for the target.
3. Target returns `long`.
4. `long` boxes to `Long`, then widens reference to `Object`.

### 8.1. Complete example

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class BoxingAdapter {
    public static long doubleIt(long n) {
        return n * 2;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle target = MethodHandles.lookup().findStatic(
                BoxingAdapter.class,
                "doubleIt",
                MethodType.methodType(long.class, long.class));

        MethodHandle adapter = target.asType(
                MethodType.methodType(Object.class, Integer.class));

        Object result = (Object) adapter.invokeExact(Integer.valueOf(9));

        System.out.println(adapter.type());
        System.out.println(result.getClass().getSimpleName());
        System.out.println(result);
    }
}
~~~

Output:

~~~text
(Integer)Object
Long
18
~~~

**Easy-to-miss point:** the input wrapper is `Integer`, yet the output wrapper is `Long` because the **target's primitive return type is `long`**. `asType` does not preserve the original wrapper kind across sides with different primitive types.

## 9. Unboxing: Reference to Primitive

Unboxing converts a wrapper to a primitive:

~~~text
Integer(7) -> int 7
Long(7)    -> long 7
Boolean.TRUE -> boolean true
~~~

After unboxing, `asType` can perform primitive widening. An adapter of type `(Object)int` can accept a runtime `Integer` to invoke a target taking `int`.

Example:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

public class UnboxingAdapter {
    public static int addOne(int value) {
        return value + 1;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle target = MethodHandles.lookup().findStatic(
                UnboxingAdapter.class,
                "addOne",
                MethodType.methodType(int.class, int.class));

        MethodHandle adapter = target.asType(
                MethodType.methodType(Integer.class, Object.class));

        Object boxed = Integer.valueOf(7);
        Integer result = (Integer) adapter.invokeExact(boxed);

        System.out.println(adapter.type());
        System.out.println(result);
    }
}
~~~

Output:

~~~text
(Object)Integer
8
~~~

Input direction: runtime `Object` holding `Integer` → unbox `int` → target. Output direction: target returns `int` → box `Integer`.

### 9.1. Null unboxing causes NullPointerException

~~~java
Object missing = null;
Integer result = (Integer) adapter.invokeExact(missing);
// NullPointerException when attempting to unbox null.
~~~

The `(Object)Integer` adapter was created validly. This is a **runtime value** error, not a `WrongMethodTypeException` during adapter creation.

### 9.2. Incompatible wrapper causes ClassCastException

~~~java
Object wrong = "7";
Integer result = (Integer) adapter.invokeExact(wrong);
// ClassCastException: String is not a wrapper unboxable to int.
~~~

Do not confuse unboxing with number parsing. If you want to accept `"7"` and convert it to `int`, use logic like `Integer.parseInt` or an appropriate `MethodHandle` filter.

## 10. Unboxing Then Widening: Look at Both Static and Runtime Types

Suppose the target expects `long`. An adapter accepting `Number` can be created because `Number` is the supertype of numeric wrappers; at runtime it may hold an unboxable wrapper that widens to `long`.

| Runtime Value Inside Number | Fits Target `long`? | Reason |
|---|---|---|
| `Byte.valueOf((byte) 2)` | Yes | unbox `byte`, widen `long` |
| `Short.valueOf((short) 2)` | Yes | unbox `short`, widen `long` |
| `Integer.valueOf(2)` | Yes | unbox `int`, widen `long` |
| `Long.valueOf(2L)` | Yes | unbox `long` |
| `Float.valueOf(2F)` | No | unbox `float` then requires narrowing `float -> long` |
| `Double.valueOf(2D)` | No | unbox `double` then requires narrowing `double -> long` |

Example:

~~~java
MethodHandle longTarget = /* MethodHandle of type (long)long */;
MethodHandle numberAdapter = longTarget.asType(
        MethodType.methodType(long.class, Number.class));

Number valid = Integer.valueOf(5);
long first = (long) numberAdapter.invokeExact(valid); // Succeeds.

Number invalid = Double.valueOf(5.5);
long second = (long) numberAdapter.invokeExact(invalid);
// ClassCastException at runtime.
~~~

This is an **illustrative snippet**, not a standalone class since `longTarget` is assumed. The `Number` case demonstrates that building an adapter successfully does **not** mean every `Number` subtype is valid during unboxing.

Nor is there any mechanism that calls `Number.longValue()` on arbitrary subtypes just because an object extends `Number`. The rule is wrapper unboxing plus primitive widening, not custom domain conversion.

## 11. Return Value Conversion: Opposite Direction to Parameters

Recall:

~~~text
Incoming argument:    adapter type -> target type
Outgoing return:      target type  -> adapter type
~~~

For example, an original method taking and returning `int`:

~~~java
static int plusOne(int value) {
    return value + 1;
}
~~~

We can build an adapter of type `(byte)long`:

~~~java
MethodHandle widened = target.asType(
        MethodType.methodType(long.class, byte.class));
~~~

Because:

- Adapter parameter `byte` → target `int`: valid widening.
- Target result `int` → adapter `long`: valid widening.

When invoked:

~~~java
byte input = 5;
long result = (long) widened.invokeExact(input);
System.out.println(result); // 6
~~~

**Note:** Giving the adapter return type `long` does not mean the target method actually returns `long`. The `int` value is widened after the target returns.

### 11.1. Invalid direction

If the target returns `long` and the adapter requests `int`:

~~~java
MethodHandle longTarget = /* MethodHandle of type (long)long */;
longTarget.asType(MethodType.methodType(int.class, long.class));
// WrongMethodTypeException: requires long -> int on return.
~~~

A `long` return value is not automatically truncated to `int` by `asType`.

### 11.2. Reference narrowing on return

Target returns `Object`, adapter returns `String`:

~~~java
MethodHandle adapted = objectTarget.asType(
        MethodType.methodType(String.class, Object.class));
~~~

If the runtime object returned by the target is a `String`, this succeeds. If it returns an `Integer`, the adapter throws `ClassCastException` when converting the return value `Object -> String`.

## 12. Special Rules for void Returns

`void` represents no value, so return conversions follow special rules:

| Target Return | Adapter Return | Behavior |
|---|---|---|
| `int` | `void` | Discard `int` value |
| `String` | `void` | Discard reference value |
| `void` | `String` | Return `null` |
| `void` | `Object` | Return `null` |
| `void` | `int` | Return `0` |
| `void` | `boolean` | Return `false` |
| `void` | `double` | Return `0.0` |

Example where target returns nothing:

~~~java
public static void announce(String message) {
    System.out.println("announcement=" + message);
}
~~~

Create an adapter returning `int`:

~~~java
MethodHandle target = MethodHandles.lookup().findStatic(
        Example.class,
        "announce",
        MethodType.methodType(void.class, String.class));

MethodHandle adapter = target.asType(
        MethodType.methodType(int.class, String.class));

int result = (int) adapter.invokeExact("ok");
System.out.println("returned=" + result);
~~~

This snippet assumes `Example` declares `announce(String)` and the surrounding code has appropriate lookup access. Output:

~~~text
announcement=ok
returned=0
~~~

**Do not infer** that the target itself returned `0`. The adapter supplies the default value to satisfy the requested return type.

### 12.1. When you want to discard the return value

A target returning `int` can adapt to `void`:

~~~java
MethodHandle discard = intTarget.asType(
        MethodType.methodType(void.class, int.class));

discard.invokeExact(3); // Statement call has void call-site return.
~~~

Because `invokeExact` is signature-polymorphic, this standalone statement has return type `void`, matching the adapter.

Do not pass `void.class` as a **parameter type** in `MethodType`: `void` is valid only in the return position.

## 13. Three Error Categories to Distinguish

### 13.1. WrongMethodTypeException when creating the adapter

Typically occurs when a type pair has no legal conversion or the parameter count of a fixed-arity handle mismatches.

~~~java
MethodHandle target = /* Type (int)int */;
target.asType(MethodType.methodType(int.class, long.class));
// No primitive widening long -> int: WrongMethodTypeException.
~~~

Another example:

~~~java
target.asType(MethodType.methodType(int.class, int.class, int.class));
// Adds a parameter compared to fixed-arity target: WrongMethodTypeException.
~~~

Calling `asType(null)` throws `NullPointerException` because `newType` is null, not a `MethodType` mismatch.

### 13.2. ClassCastException upon invoke

The adapter is created validly, yet the runtime reference cannot cast or unbox to the target type.

~~~java
MethodHandle adapter = stringTarget.asType(
        MethodType.methodType(Object.class, Object.class));

Object wrong = Integer.valueOf(7);
Object result = (Object) adapter.invokeExact(wrong);
// ClassCastException if stringTarget expects a String argument.
~~~

### 13.3. NullPointerException upon invoke

Adapter accepts a wrapper or reference, target expects a primitive:

~~~java
Object missing = null;
int result = (int) unboxingAdapter.invokeExact(missing);
// NullPointerException while unboxing.
~~~

A target method can also throw `NullPointerException` in its own body. When diagnosing, read the stack trace to distinguish adapter unboxing failures from target business errors.

### 13.4. WrongMethodTypeException at invokeExact

Even after creating a valid adapter, `invokeExact` still demands an **exact call-site type match** with `adapter.type()`.

Suppose the adapter has type `(int)long`:

~~~java
// Right:
long ok = (long) adapter.invokeExact(21);

// Wrong: Java cast on result makes call site return int:
int wrong = (int) adapter.invokeExact(21);
// WrongMethodTypeException — not automatic narrowing.
~~~

`invokeExact` never inserts `asType`. To get an `int` return from a `long` target, a separate valid conversion is required; `asType` never narrows primitives.

### 13.5. Exceptions inside the target

If the target method throws an exception, the method-handle invocation propagates that exception per contract. Do not confuse every invocation exception with a conversion failure.

Unlike `Method.invoke`, which wraps exceptions thrown by the target method in `InvocationTargetException`, `MethodHandle.invokeExact`/`invoke` can propagate `Throwable` from the target directly. Write handle-calling code with a clear exception handling strategy.

## 14. Comparing asType, invoke, and invokeExact

| API | Main Rule | When to Use |
|---|---|---|
| `handle.asType(newType)` | Creates an explicit adapter per allowed conversions | Want to publish a new stable type |
| `handle.invokeExact(...)` | Call-site type must match strictly | Types are known, optimizing predictable call paths |
| `handle.invoke(...)` | JVM adapts types like `asType` when needed | Caller has a different yet legally convertible call-site type |
| `handle.invokeWithArguments(...)` | Generic invocation from `Object`/`List` | Bridging dynamic data, trading off runtime checks |

### 14.1. Inexact invoke example

Target has type `(long)long`:

~~~java
MethodHandle target = /* (long)long */;

long a = (long) target.invoke(5);
// Call site is (int)long: can convert int -> long.

long b = (long) target.invokeExact(5);
// WrongMethodTypeException: target expects long argument.
~~~

`invoke` behaves *as if* the JVM creates a temporary `asType` adapter. The implementation is not required to allocate an observable adapter object. Therefore, do not assume every `invoke` allocates a new adapter.

### 14.2. Benefits of an explicit adapter

Instead of scattering implicit conversions across many call sites:

~~~java
long result = (long) target.invoke(5);
~~~

You can make the contract explicit once:

~~~java
MethodHandle intToLong = target.asType(
        MethodType.methodType(long.class, int.class));

long result = (long) intToLong.invokeExact(5);
~~~

This works well when a boundary between two modules or frameworks needs a stable signature and you want to unit-test the conversion before broad use.

### 14.3. Do not forget the call-site return type

With `invokeExact`, the cast on the expression sets the return type. For example, given a `(int)int` target:

~~~java
int answer = (int) target.invokeExact(7);
~~~

If you write:

~~~java
Object answer = target.invokeExact(7);
~~~

the call-site return is `Object`, mismatching `int` and throwing `WrongMethodTypeException`. To box to `Object` explicitly, use an adapter:

~~~java
MethodHandle boxedReturn = target.asType(
        MethodType.methodType(Object.class, int.class));

Object answer = (Object) boxedReturn.invokeExact(7);
~~~

## 15. asType Does Not Change Parameter Count or Order

For a fixed-arity handle of type `(int, int)int`, requesting `asType((int)int)` is invalid because the parameter counts differ.

`asType` also cannot:

- Reorder parameters.
- Fix a parameter and drop it from the signature.
- Insert default values into the argument list.
- Spread an `Object[]` into multiple arguments arbitrarily unless the target is a variable-arity collector.
- Parse `String` to numbers, normalize JSON, or map one domain object to another.

Those operations belong to other adapters/combinators:

| Need | Suitable API |
|---|---|
| Pre-bind parameters | `MethodHandles.insertArguments` or `MethodHandle.bindTo` |
| Ignore extra parameters from caller | `MethodHandles.dropArguments` |
| Reorder arguments | `MethodHandles.permuteArguments` |
| Spread array into arguments | `MethodHandle.asSpreader` |
| Collect arguments into array | `MethodHandle.asCollector` |
| Transform an argument's value | `MethodHandles.filterArguments` |
| Transform the result | `MethodHandles.filterReturnValue` |
| Explicit primitive narrowing/casts beyond `asType` | `MethodHandles.explicitCastArguments` |

### 15.1. Exception: variable-arity collector

A variable-arity handle has a trailing array parameter and is marked to collect arguments. For such handles, `asType` cooperates with the collector mechanism to adapt argument count or trailing argument types under special Javadoc rules.

Do not conclude from this that **every** method handle allows changing arity. For fixed-arity handles, parameter counts must still match. When fixed-arity behavior is needed, call `asFixedArity()` before constructing adapters if appropriate for your API.

## 16. How Do asType and explicitCastArguments Differ?

`MethodHandles.explicitCastArguments(target, newType)` provides a conversion ruleset modeling stronger explicit cast semantics than `asType`, including primitive narrowing.

Example with a target returning `long`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

MethodHandle target = /* handle of type (long)long */;

MethodType desired = MethodType.methodType(int.class, long.class);

// Disallowed: requires long -> int on return.
target.asType(desired); // WrongMethodTypeException.

// Adapter uses explicit cast semantics; can narrow long -> int.
MethodHandle narrowing =
        MethodHandles.explicitCastArguments(target, desired);
~~~

In the snippet above, `desired` keeps the `long` argument; only the result needs `long -> int` casting. This code is an excerpt and needs a matching target declared in a class to test.

**Do not blindly replace all `asType` calls with `explicitCastArguments`.** Narrowing can lose data or alter semantics. Use it only when you genuinely want Java explicit cast semantics and have validated acceptable numeric ranges.

For content conversions like `String "42" -> int 42`, even explicit primitive casts are not parsers. Use `Integer.parseInt` or a proper filter and define parsing error policies.

## 17. Instance Methods, Receivers, and Access Control

So far examples mostly used static methods. For instance methods, the receiver appears as the first parameter of the method handle obtained via `findVirtual`.

Example:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

MethodHandle length = MethodHandles.publicLookup().findVirtual(
        String.class,
        "length",
        MethodType.methodType(int.class));
~~~

`length.type()` is:

~~~text
(String)int
~~~

Receiver `String` is the first parameter; unlike reflection's `Method.invoke(receiver)`, the method handle incorporates the receiver into its method type.

Create a generic adapter:

~~~java
MethodHandle generic = length.asType(
        MethodType.methodType(Integer.class, Object.class));

Object input = "abc";
Integer size = (Integer) generic.invokeExact(input);

System.out.println(size); // 3
~~~

Conversion directions:

- Receiver `Object -> String`: cast at call time.
- Result `int -> Integer`: boxing.

If `input` is an `Integer` instead of `String`, the adapter throws `ClassCastException`. If `input` is `null`, reference casting `null` to `String` is allowed, yet invoking the instance method on null throws `NullPointerException`.

### 17.1. asType does not grant extra access privileges

Permissions to obtain handles via `MethodHandles.Lookup.findStatic`, `findVirtual`, `findConstructor`, or `unreflect` are checked per lookup APIs, visibility, and JPMS.

Once you have a valid handle, `asType` only adapts its signature. It does not make a private method of another module public or bypass `opens`/`exports`. Never treat `asType` as a tool to bypass access control.

## 18. A Complete Runnable Synthesis Program

The file `AsTypeWorkshop.java` below uses small methods to demonstrate widening, reference casts, boxing/unboxing, `void`, and three common error types. It needs no libraries outside the JDK.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.util.Locale;

public class AsTypeWorkshop {

    private static long twice(long value) {
        return value * 2;
    }

    private static int plusOne(int value) {
        return value + 1;
    }

    private static String upper(String value) {
        return value.toUpperCase(Locale.ROOT);
    }

    private static void announce(String message) {
        System.out.println("announce=" + message);
    }

    private static MethodHandle find(String name, MethodType type)
            throws ReflectiveOperationException {
        return MethodHandles.lookup().findStatic(
                AsTypeWorkshop.class, name, type);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandle twice = find(
                "twice", MethodType.methodType(long.class, long.class));

        // 1. Widening argument int -> long.
        MethodHandle widening = twice.asType(
                MethodType.methodType(long.class, int.class));
        long a = (long) widening.invokeExact(21);
        System.out.println("widen=" + a);

        // 2. Unbox Integer -> int -> long; box long -> Long -> Object.
        MethodHandle boxed = twice.asType(
                MethodType.methodType(Object.class, Integer.class));
        Object b = (Object) boxed.invokeExact(Integer.valueOf(9));
        System.out.println("box=" + b.getClass().getSimpleName() + ":" + b);

        // 3. Object -> String cast; String -> Object reference widening.
        MethodHandle upper = find(
                "upper", MethodType.methodType(String.class, String.class));
        MethodHandle generic = upper.asType(
                MethodType.methodType(Object.class, Object.class));

        Object input = "java";
        Object c = (Object) generic.invokeExact(input);
        System.out.println("reference=" + c);

        try {
            Object invalid = Integer.valueOf(7);
            Object ignored = (Object) generic.invokeExact(invalid);
            System.out.println(ignored);
        } catch (ClassCastException expected) {
            System.out.println("referenceError=ClassCastException");
        }

        // 4. Object -> int unboxing; int -> Integer boxing.
        MethodHandle plusOne = find(
                "plusOne", MethodType.methodType(int.class, int.class));
        MethodHandle unbox = plusOne.asType(
                MethodType.methodType(Integer.class, Object.class));

        Object seven = Integer.valueOf(7);
        Integer d = (Integer) unbox.invokeExact(seven);
        System.out.println("unbox=" + d);

        try {
            Object missing = null;
            Integer ignored = (Integer) unbox.invokeExact(missing);
            System.out.println(ignored);
        } catch (NullPointerException expected) {
            System.out.println("unboxError=NullPointerException");
        }

        // 5. Invalid narrowing at adaptation time: long -> int argument.
        try {
            plusOne.asType(MethodType.methodType(int.class, long.class));
        } catch (WrongMethodTypeException expected) {
            System.out.println("shapeError=WrongMethodTypeException");
        }

        // 6. Target void; adapter int gets zero as a return value.
        MethodHandle announce = find(
                "announce", MethodType.methodType(void.class, String.class));
        MethodHandle addResult = announce.asType(
                MethodType.methodType(int.class, String.class));

        int zero = (int) addResult.invokeExact("ok");
        System.out.println("voidResult=" + zero);
    }
}
~~~

Compile with a modern JDK capable of targeting Java 18 bytecode:

~~~shell
javac -encoding UTF-8 --release 18 -d out AsTypeWorkshop.java
java -cp out AsTypeWorkshop
~~~

Expected output:

~~~text
widen=42
box=Long:18
reference=JAVA
referenceError=ClassCastException
unbox=8
unboxError=NullPointerException
shapeError=WrongMethodTypeException
announce=ok
voidResult=0
~~~

If a standalone snippet behaves differently, first check `adapter.type()` and the static types of arguments and return values at `invokeExact`. That is a far more common cause than JDK version differences.

### 18.1. Why does main declare throws Throwable?

The signature-polymorphic calls `MethodHandle.invoke` and `invokeExact` declare the capability to throw `Throwable` from the target or adapter. To keep the demo concise, `main` uses `throws Throwable`.

In real applications, classify and handle errors at appropriate boundaries instead of letting arbitrary `Throwable`s propagate unchecked.

## 19. Testing Adapters with a Case Matrix

After creating an adapter, do not test only "happy" inputs. A test matrix may include:

| Case | Adapter Type | Supplied Value | Expected Outcome |
|---|---|---|---|
| Widening | `(int)long` from `(long)long` | `21` | `42L` |
| Primitive narrowing | Request `(long)int` from `(int)int` | No invoke needed | `WrongMethodTypeException` during `asType` |
| Valid reference cast | `(Object)Object` from `(String)String` | Object holding String | Succeeds |
| Failing reference cast | Same | Object holding Integer | `ClassCastException` |
| Successful unbox | `(Object)Integer` from `(int)int` | Object holding Integer | Succeeds |
| Unbox null | Same | `null` | `NullPointerException` |
| Unbox wrong wrapper | Same | Object holding String | `ClassCastException` |
| Box and widen reference | `(Integer)Object` from `(long)long` | Integer | Runtime result is Long |
| Void to int | `(String)int` from `(String)void` | String | `0` after target runs |
| Fixed arity mismatch | Target has one parameter, new type has two | No invoke needed | `WrongMethodTypeException` |
| invokeExact mismatch | Adapter type `(int)long`, caller expects `int` | `int` | `WrongMethodTypeException` |

In unit tests, compare `MethodType` strictly with `equals`. For exceptions, assert **when they occur**: at adapter creation or at invocation time. Never catch `Throwable` broadly and lump every failure into "cast failed."

### 19.1. Verifying adapter does not mutate original target

~~~java
MethodHandle adapted = target.asType(newType);

System.out.println(target.type());  // Keeps original type.
System.out.println(adapted.type()); // Equals newType.
~~~

`MethodHandle` is immutable by contract; adaptation does not rewrite the target method's implementation or metadata.

### 19.2. Same MethodType returns the same handle

~~~java
MethodHandle same = target.asType(target.type());

System.out.println(same == target); // true per API contract.
~~~

This case cannot be used to argue that every adaptation either allocates or avoids allocation. When types differ, the implementation may reuse or cache adapters in ways opaque to callers.

## 20. Performance Considerations: Create Adapters Once When Possible

`asType` represents a conversion pipeline. When an API boundary has a stable type, you can build the adapter once and reuse it:

~~~java
private static final MethodHandle ADAPTED = createAdaptedHandle();
~~~

Design benefits:

- Centralizes type-conversion logic in one testable place.
- Avoids repeating `MethodType` construction on every request.
- Keeps the handle type stable at `invokeExact` call sites.
- Cleanly separates adaptation setup cost from hot-path invocation cost.

Even so, there is **no guarantee** that `static final` speeds up every adapter, or that `invoke` allocates a new adapter each time. The JIT optimizes and inlines based on workload, profiling, and JVM version. JEP 416 notes optimization opportunities with stable reflective objects, not specific benchmark numbers for all `asType` cases.

When optimizing real systems, use JMH and profilers, separating one-time setup from the timed region. Also account for boxing, runtime casts, polymorphism, and the target's own work.

Do not wrap `System.nanoTime()` around a handful of calls to claim a percentage speedup between `asType` and `invoke`.

## 21. Access, Null, and Class-Loading Contracts

When using `MethodHandles.Lookup.findStatic` or `findVirtual`, Java verifies access privileges when creating the handle. `asType` grants no extra permissions.

Points to observe:

- Non-public target methods require a lookup with sufficient privileges; named modules can restrict access.
- Method handles can be passed to other code; holding a handle is holding the capability to invoke an operation authorized by lookup.
- Reference casts perform runtime type checks; across different class loaders, two classes with the same name are not necessarily the same `Class`.
- `null` passes reference casts, yet cannot unbox to a primitive.
- An adapter can be validly constructed even if certain runtime values are guaranteed to throw `ClassCastException`.
- Adapters do not validate business data content; if parsing, range checking, or normalization is required, use a dedicated converter or filter.
- For primitive widening to `float`/`double`, Java permits conversion, yet arithmetic precision may be lost.

Avoid internal `java.lang.invoke` APIs to manipulate call sites directly or bypass access checks. Public `MethodHandle`, `MethodType`, and `MethodHandles` APIs suffice for all cases in this lesson.

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`asType` was introduced with JEP 416" | "`asType` dates from Java 7; JEP 416 in Java 18 reimplemented core reflection" |
| "`newType` changes the original Java method's signature" | "The adapter gets a new type; the target remains unchanged" |
| "`methodType(int.class, long.class)` is `(int)long`" | "The factory puts return first: this is `(long)int`" |
| "Arguments and return convert in the same direction" | "Arguments: new → old; return: old → new" |
| "Failing reference casts are rejected at adapter creation" | "Many casts are checked only upon invocation" |
| "`Object -> int` means parse String" | "Only unboxes compatible wrappers, never parses text" |
| "Primitive widening always preserves every number" | "`long -> float` can lose precision" |
| "`long -> int` is widening" | "That is narrowing, generally rejected by `asType`" |
| "`Boolean -> int` works like numeric wrappers" | "`boolean` does not convert to numeric primitives via `asType`" |
| "`null` unboxes to 0" | "Unboxing null throws `NullPointerException`" |
| "`asType` always changes argument count" | "Fixed-arity keeps arity unchanged; varargs collectors have special rules" |
| "`invokeExact` adapts automatically like `asType`" | "It requires an exact call-site descriptor match" |
| "`invoke` always allocates a new adapter" | "Implementations may optimize without observable adapter allocation" |
| "`asType` lets you call unauthorized private methods" | "Lookup privileges are checked separately; adapters do not open access" |
| "If target returns `void`, adapter cannot return a value" | "Return can be adapted to null or a zero value" |
| "`long` target automatically narrows to `int`" | "Requires explicit cast semantics or custom conversion logic" |

## 23. Practice Exercises

### Exercise 1 — Determine conversion directions

The target has type `(long)double`. You want callers to pass `int` and receive `Object`.

**Task:** Write the adapter's `MethodType` and explain input conversion and output boxing. Do not call `invokeExact` before confirming the call-site type matches the adapter.

**Hint:** Input `int -> long`; output `double -> Double -> Object`.

### Exercise 2 — Identify rejected primitive narrowing

The target has type `(int)int`. Try `asType` to `(long)long`.

**Task:** Explain why it fails even though `int -> long` on the return is valid. Identify the invalid argument pair.

### Exercise 3 — Reference cast at runtime

Target `(String)String`, adapter `(Object)Object`.

**Task:** Invoke with an `Object` holding `String`, an `Object` holding `Integer`, and `null`. Distinguish adapter failures from target-method failures when receiving `null`.

### Exercise 4 — Two-way boxing/unboxing

Target `(long)long`, adapter `(Integer)Object`.

**Task:** Predict the input and output wrapper types, print `result.getClass()`, and explain why the output is `Long`.

### Exercise 5 — void return conversion

Create a `(String)void` target, and use `asType` requesting `(String)int`, `(String)boolean`, and `(String)Object`.

**Task:** Record the default value returned by each adapter, while verifying the target body still executes.

### Exercise 6 — Error matrix with failure timing

Write a small test separating these groups:

- `WrongMethodTypeException` when creating an adapter due to narrowing.
- `ClassCastException` on an invalid runtime reference cast.
- `NullPointerException` when unboxing null.
- `WrongMethodTypeException` when `invokeExact` call site mismatches.

**Pass criterion:** Do not catch them together and collapse them into one error category.

### Exercise 7 — Pick the right API instead of forcing asType

You need to convert `"42"` into `int` and invoke a `(int)int` target.

**Task:** Explain why `asType` does not parse automatically, propose `Integer.parseInt` or `filterArguments`, and define the failure behavior for invalid strings.

## 24. Pre-Use Checklist for asType in Projects

- [ ] Know `original.type()` and `newType` precisely.
- [ ] Count parameters accurately for fixed-arity handles.
- [ ] Verify conversion direction separately for arguments and return values.
- [ ] Rely only on primitive widening when using `asType`.
- [ ] Do not confuse boxing with parsing or formatting.
- [ ] Check for null wherever unboxing occurs.
- [ ] Test runtime reference casts with mismatched object types.
- [ ] Do not infer that a valid adapter means all runtime inputs are valid.
- [ ] `invokeExact` call-site parameter and return types match the adapter.
- [ ] Use `invoke` when intentional `asType`-compatible implicit conversion is desired.
- [ ] Choose another combinator when changing arity, order, or values.
- [ ] Understand `void` returns can discard values or supply defaults.
- [ ] Never use `asType` to bypass module/access control.
- [ ] Cache adapters when types are stable and benchmark if optimizing performance.
- [ ] Consult Javadoc for the target deployment JDK.
- [ ] Distinguish `asType`'s Java 7 origin from Java 18's JEP 416.

## 25. Official References

1. [MethodHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandle.html): contract for `asType`, `invokeExact`, `invoke`, conversions, and exceptions.
2. [MethodType — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodType.html): method descriptor definition, `methodType` factory, and immutability.
3. [MethodHandles — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.html): lookup, `explicitCastArguments`, and argument/result combinators.
4. [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): access privileges when creating handles.
5. [WrongMethodTypeException — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): exception for incompatible signatures.
6. [Java Language Specification — §5.3 Method Invocation Conversion](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html#jls-5.3): primitive widening and method invocation conversions.
7. [Java Language Specification — §5.5 Casting Contexts](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html#jls-5.5): casting conversion and boxing/reference casts.
8. [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): context on reflection implementation changes in Java 18, without replacing the public MethodHandle API.

**Expected outcome:** You can read `MethodType` accurately, use `asType` to create adapters with desired invocation types, explain reference casts, boxing, unboxing, primitive widening, and `void`, and know when `WrongMethodTypeException`, `ClassCastException`, and `NullPointerException` arise. This skill remains applicable on modern JDKs without depending on legacy reflection implementations.
