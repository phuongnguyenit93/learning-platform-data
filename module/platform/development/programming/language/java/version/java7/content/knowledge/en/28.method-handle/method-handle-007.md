# MethodHandle in Java: Signature Adaptation with asType

## 1. The Problem: One Function, Multiple Call Signatures

Suppose a dynamic processor in Java holds a typed reference to a method:

```java
public static int add(int a, int b) {
    return Math.addExact(a, b);
}
```

This method takes **two `int` values** and returns **`int`**. If dynamic calling code uses `MethodHandle`, its signature is:

```text
(int, int) -> int
or in MethodType.toString() form:
(int,int)int
```

However, a system receiving data from another API might want to invoke it under signatures such as:

- `(short, byte) -> long`, because both inputs are smaller than `int` and the result should be used as `long`.
- `(Integer, Integer) -> Object`, because the caller holds wrapper objects and returns a generic value.
- `(Object, Object) -> Object`, because a plugin dispatcher passes data as `Object` and relies on runtime type checks.

Do you need to write three versions of `add` or use reflection on every call? **Not necessarily.** `java.lang.invoke.MethodHandle.asType(MethodType newType)` produces **an adapter MethodHandle** with the new signature, performing permitted type conversions before and after calling the original handle.

**Core focus of this lesson:**

> `asType` does not modify the target method, does not mutate the original handle's signature, and does not turn arbitrary types into arbitrary types. It builds a **new handle whose `type()` equals `newType`**, converting each parameter and the return value according to Java's supported conversion rules.

The `MethodHandle`, `MethodType`, and `asType` APIs were introduced in **Java 7** and **remain current**. The material below follows the **Java SE 17** Javadoc to describe exact conversions, paired with Java 17+ examples compiled and run with `javac --release 17 -Xlint:all -Werror`. No private reflection tricks, internal JVM APIs, or deprecated features are used.

### Learning objectives

After this lesson, you will be able to:

1. Read a `MethodHandle`'s signature via `type()` and build new signatures with `MethodType.methodType`.
2. Understand the conversion directions for parameters and return values in `asType`.
3. Apply primitive widening, boxing/unboxing, and valid reference casts.
4. Understand conversions involving `void`, including discarding results and producing default values.
5. Distinguish `WrongMethodTypeException`, `ClassCastException`, and `NullPointerException`.
6. Distinguish `invokeExact` from `invoke` with and without adapters.
7. Explain why Java does not implicitly convert `String` to numbers or permit primitive narrowing in `asType`.
8. Contrast `asType` with `explicitCastArguments`, `asCollector`, `asSpreader`, `filterArguments`, and `permuteArguments`.
9. Design and test dynamic adapters in Java 17.
10. Avoid pitfalls involving call-site return types, performance, and access privileges when using method handles.

## 2. What is MethodHandle?

`MethodHandle` is a **typed executable reference** to a method, constructor, field, or computation composed from method-handle combinators.

Example creating a handle to the static method shown earlier:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

MethodHandle addHandle = MethodHandles.lookup().findStatic(
        MyMath.class,
        "add",
        MethodType.methodType(int.class, int.class, int.class));
```

This is an illustrative snippet inside a method declaring `throws NoSuchMethodException, IllegalAccessException`; the application-defined class `MyMath` contains `public static int add(int,int)`.

Components:

- `MethodHandles.lookup()`: the `Lookup` object responsible for finding handles according to the caller's access privileges.
- `findStatic`: resolves the exact static method matching the requested name and descriptor.
- `MethodType.methodType`: the **first argument is the return type**, and subsequent arguments are **parameter types**.
- `int.class`: primitive `int`, distinct from `Integer.class`.
- `addHandle.type()`: describes the handle's exact signature.

When `findStatic` succeeds:

```text
addHandle.type() = (int,int)int
```

**MethodHandle is immutable.** The `asType` adapter does not alter the original handle. However, the target method that the handle points to **can still cause side effects**, mutate state, or throw exceptions: an immutable handle does not imply a pure target function.

### 2.1. MethodType is the execution signature identity

`java.lang.invoke.MethodType` represents:

- A return type: `void.class` or a primitive/reference type.
- An **ordered list** of parameter types.
- Specific `Class` objects representing those types, including class-loader identity where applicable.

For example:

```java
MethodType original = MethodType.methodType(
        int.class, int.class, int.class);
MethodType desired = MethodType.methodType(
        long.class, short.class, byte.class);
```

`original.toString()` is `(int,int)int`; `desired.toString()` is `(short,byte)long`.

**Do not swap return type and parameter types**. A common mistake is thinking the first `int.class` argument of `methodType` is the first parameter, creating the wrong handle signature right away.

### 2.2. Type is part of the invocation contract

A `MethodHandle` does not merely hold a "function address"; it carries a descriptor. Two methods with the same name but different signatures are clearly distinguished. `invokeExact` and `invoke` are **signature-polymorphic methods**: the compiler records **static argument types and return type at the call site** in bytecode.

```java
int result = (int) addHandle.invokeExact(3, 4);
```

This illustrative snippet uses `addHandle` of type `(int,int)int` in a method declaring `throws Throwable`. The `(int)` cast makes the call site expect return type `int`; `invokeExact` requires the call-site descriptor to **match `addHandle.type()` strictly**.

Do not treat `invokeExact` as "reflection passing an `Object` array that Java converts automatically": the execution mechanism is fundamentally different.

## 3. asType(MethodType): Formal Contract

API signature:

```java
public MethodHandle asType(MethodType newType)
```

Mechanism when the original handle has type `T_old` and the adapter has type `T_new`:

```text
Caller supplies arguments per T_new
             |
             v
Convert parameters from T_new.param[i] -> T_old.param[i]
             |
             v
Invoke original target handle per T_old
             |
             v
Convert result from T_old.return -> T_new.return
             |
             v
Caller receives result per T_new.return
```

This is a **diagram**, not a Java method you reimplement manually.

Note the **two opposite directions**:

- **Parameters:** from the **new** call-site type to the **old** type required by the target.
- **Return value:** from the **old** type returned by the target to the **new** type expected by the caller.

A common error is applying the return type's conversion direction to parameters, leading to false conclusions about valid conversions.

### 3.1. Adapter does not modify the original handle

```java
MethodHandle widened = addHandle.asType(
        MethodType.methodType(long.class, short.class, byte.class));
```

After this call:

```text
addHandle.type(): (int,int)int
widened.type():   (short,byte)long
```

`widened` carries the new descriptor; `addHandle` keeps the original descriptor. You can hold both and use them at different call sites.

### 3.2. When the requested signature is already identical

Per Javadoc, if `newType.equals(originalHandle.type())`, then `asType(newType)` **returns `this`**. Do not expect a new adapter allocation in the identity case.

```java
boolean sameObject =
        addHandle.asType(addHandle.type()) == addHandle;
```

In this case, `sameObject` is `true`. However, do not assume that repeated calls requesting the same **non-original** type always return the same adapter instance: the JVM may cache or recreate it depending on the implementation.

### 3.3. The result must have the exact requested MethodType

A successful `asType` call **guarantees**:

```java
adapted.type().equals(newType)
```

is `true`.

If the conversion cannot be constructed, `asType` throws `WrongMethodTypeException` rather than returning a partial adapter.

### 3.4. Target is not invoked when building the adapter

`asType` only constructs **an adaptation handle to be invoked later**. It does not execute `add` at creation time. If a target has side effects, those side effects occur only when the adapter or handle is invoked, not when calling `asType`.

## 4. Primitive Conversions: Only Widening via Method Invocation Conversion

This is the most frequently misunderstood area. For primitive-to-primitive pairs, `asType` applies **widening primitive conversions** permitted by Java method invocation conversion (JLS §5.3), and **rejects narrowing primitive conversions**.

Examples:

- `byte -> short -> int -> long -> float -> double` along valid widening edges.
- `char -> int/long/float/double` (not `char -> short`).
- `int -> long` is valid.
- `long -> int` is **not** directly valid.
- `double -> float` is **not** directly valid.
- `boolean` stays `boolean`; `asType` does not convert it to `0`/`1`.

Do not think the chain of arrows above only allows stepping to adjacent types; `byte -> double` or `char -> long` are also direct widening conversions in Java.

### 4.1. Complete widening example

Original handle:

```text
(int,int)int
```

Desired adapter:

```text
(short,byte)long
```

Analysis:

1. First parameter: `short -> int`, valid.
2. Second parameter: `byte -> int`, valid.
3. Return value: `int -> long`, valid.
4. Parameter count remains `2`.

```java
MethodHandle widened = addHandle.asType(
        MethodType.methodType(long.class, short.class, byte.class));

long result = (long) widened.invokeExact((short) 12, (byte) 4);
```

In this snippet, `addHandle` was created validly as above and the enclosing method declares `throws Throwable`. `result == 16L`.

**Casts right at the call site matter:** the compiler must observe static types `short`, `byte` for the arguments and `long` for the return type so `invokeExact` matches the adapter.

### 4.2. Attempting narrowing fails during asType

Suppose you try to build:

```java
MethodType illegal = MethodType.methodType(
        int.class, long.class, int.class);
addHandle.asType(illegal);
```

The adapter proposes taking `long` as its first parameter while the target expects `int`. `long -> int` is narrowing, so `asType` throws `WrongMethodTypeException`.

**Do not "fix" this by catching the exception and silently truncating numbers** when business logic requires exact integers. If narrowing is genuinely intended, perform an explicit cast after range validation, or inspect `MethodHandles.explicitCastArguments` with an explicit data-loss policy.

### 4.3. Widening can lose precision in floating point

Even though `int -> float` and `long -> double` are permitted by Java typing, large integer values may **not be represented exactly** in floating-point types. "Widening is allowed" does not guarantee every numeric bit is preserved identically.

For exact financial amounts or large IDs, never convert casually to `float`/`double` just because `asType` permits it. Choose data types and validation matching business requirements.

## 5. Boxing and Unboxing: Primitive ↔ Wrapper/Reference

A common pattern involves a caller holding `Integer` or `Object` while the underlying method takes `int`.

Example target:

```text
(int,int)int
```

Adapter:

```text
(Integer,Integer)Object
```

Conversion chain:

```text
Integer param 1 --unbox--> int
Integer param 2 --unbox--> int
target add(int,int) returns int
int --box--> Integer --reference widen--> Object
```

Code:

```java
MethodHandle boxed = addHandle.asType(
        MethodType.methodType(
                Object.class, Integer.class, Integer.class));

Object value = (Object) boxed.invokeExact(
        Integer.valueOf(5), Integer.valueOf(7));
```

Without errors, `value` is an `Integer` with value `12`, viewed under static type `Object`.

### 5.1. Boxing does not mean converting a primitive to any class

Converting `int -> Object` is valid because `int` is boxed into `Integer` and then reference-widened to `Object`.

However, `int -> String` is disallowed: `String` is not a superclass of `Integer`, and `asType` has no implicit `String.valueOf(int)` logic.

Similarly, `int -> Long` via `asType` does not mean "widen `int` to `long` and then box to `Long`" in arbitrary combinations. Under the primitive-to-reference contract, boxing produces the **exact wrapper of the input primitive**, followed by reference widening. To feed a number into `Long`, design an adapter targeting `long` and handle boxing appropriately, or use an explicit filter.

### 5.2. Unboxing from Object

`asType` can create an adapter taking `Object` parameters for an `int` target:

```java
MethodHandle generic = addHandle.asType(
        MethodType.methodType(
                Object.class, Object.class, Object.class));

Object answer = (Object) generic.invokeExact(
        (Object) Integer.valueOf(9),
        (Object) Integer.valueOf(2));
```

`answer` is `Integer(11)`. For `Object -> int`, the adapter checks at runtime whether the object is a compatible wrapper to unbox (and widen if permitted by the contract).

This is **not** arbitrary parsing: `"9"` is a `String`, not a numeric wrapper that can be unboxed into `int`.

### 5.3. Why does unboxing null throw NullPointerException?

`null` carries no primitive value. If an adapter must unbox an `Object` or `Integer` to `int` and the runtime argument is `null`, it throws `NullPointerException` **at runtime**.

For example:

```java
Object left = null;
Object right = Integer.valueOf(2);
Object x = (Object) generic.invokeExact(left, right);
```

This is **illustrative code that intentionally throws**, because the `(Object,Object)Object` adapter attempts to unbox `left` to call `add(int,int)`. `asType` succeeds in creating the adapter, yet the failure surfaces when invoked with that concrete value.

### 5.4. Wrong wrapper type throws ClassCastException

An adapter taking `Object` does not know the runtime value ahead of time. If the caller passes:

```java
Object left = "not-an-int";
Object right = Integer.valueOf(2);
Object x = (Object) generic.invokeExact(left, right);
```

The adapter cannot unbox `String` to `int`, so it throws `ClassCastException`. This is not `WrongMethodTypeException`, because **the signature `(Object,Object)Object` is fully adaptable**; only the **concrete runtime value** fails to conform.

### 5.5. Which wrappers are accepted?

When the target expects `int` and the source is `Object`, the runtime can unbox wrappers whose primitive types widen to `int`, such as `Byte`, `Short`, `Character`, and `Integer`. Do not assume `Long` or `Double` is silently rounded or truncated to `int`, because that would be a narrowing primitive conversion.

**Distinguish static source type from runtime wrapper:** `Object -> int` is a constructible conversion because valid wrappers exist, yet individual runtime values may still fail.

## 6. Reference Conversions: Reference Casts and Runtime Type Checks

When both source and target types are references, `asType` can establish a **reference cast**. Per Javadoc, the two classes need not share a strict static superclass/subclass relationship: `null` converts to any reference type, while non-null values must pass a runtime check.

Example obtaining a handle to instance method `String.concat(String)`:

```java
MethodHandle concat = MethodHandles.lookup().findVirtual(
        String.class, "concat",
        MethodType.methodType(String.class, String.class));
```

Because this is a virtual method, the handle has **the receiver as its first parameter**:

```text
(String,String)String
 receiver  arg    return
```

Adapt it to:

```java
MethodHandle adapted = concat.asType(
        MethodType.methodType(
                Object.class, Object.class, Object.class));
```

The adapter accepts two `Object` values and casts them to `String` before invoking; the `String` result is widened to `Object`.

```java
Object joined = (Object) adapted.invokeExact(
        (Object) "Hello", (Object) " Java");
```

`joined.equals("Hello Java")` is `true`.

### 6.1. Reference cast is not String conversion

If the actual receiver argument is `Integer.valueOf(42)`, the adapter still has type `(Object,Object)Object` and is still created successfully, yet invoking it throws `ClassCastException` because `Integer` is not a `String`.

Do not confuse reference casting with automatically calling `toString()` or `String.valueOf()`. To convert arbitrary `Object` values to strings, use an adapter with a filter calling the appropriate conversion API, such as `MethodHandles.filterArguments`/`filterReturnValue` or an external wrapper.

### 6.2. Instance methods include the receiver in MethodType

With `findVirtual`, the `MethodType.methodType` passed to lookup describes **the method's parameters and return type**, omitting the receiver from the `findVirtual` call. However, the resulting `MethodHandle.type()` places the **receiver first**.

This is a frequent cause of arity mistakes when adapting with `asType`:

- The Java method `String.concat(String)` has one explicit parameter.
- The method handle invoking it expects **two arguments**: the `String` receiver and the second string.
- The new adapter must preserve the corresponding argument count under fixed-arity `asType`.

Never try invoking a virtual method handle with only one parameter assuming the receiver is inferred from `Lookup`.

## 7. Void Return Value: Discarding Results or Supplying Default Values

`asType` has special rules for the `void` return type.

| Original return | New return | Behavior |
| --- | --- | --- |
| `int` or reference | `void` | Executes target and **discards the return value** |
| `void` | Reference, e.g. `Object` | Supplies **`null`** as the result |
| `void` | Primitive, e.g. `int` | Supplies the primitive's **zero value** |
| `void` | `void` | Return handling unchanged |

Zero values include `0` for integer types, `0.0` for floating point, `false` for `boolean`, and `'\u0000'` for `char`. This is an adaptation rule, **not** something the original target computed.

### 7.1. Example static method with no return

```java
public static void record(String event) {
    System.out.println("event=" + event);
}
```

Create a `(String)void` handle and adapt it to `(String)int`:

```java
MethodHandle recorder = MethodHandles.lookup().findStatic(
        EventLog.class, "record",
        MethodType.methodType(void.class, String.class));

MethodHandle withZero = recorder.asType(
        MethodType.methodType(int.class, String.class));

int result = (int) withZero.invokeExact("created");
```

This is an **illustrative example** where `EventLog` is defined by the application. After `record` completes, `result == 0`.

### 7.2. Turning an int return into void

Conversely:

```java
MethodHandle discard = addHandle.asType(
        MethodType.methodType(void.class, int.class, int.class));

discard.invokeExact(1, 2);
```

Because the call site is a **statement** call, the compiler uses return type `void`. The target still computes the sum, yet the `int` value is discarded. Do not treat this as a way to eliminate side effects or make the compiler skip calling the target.

### 7.3. Do not use void adaptation to hide business errors

If the target throws an exception, the adapter still propagates it. Adapting the return type to `void` **only discards successful results**; it does not turn errors into `0` or `null`. Handling exceptions requires a dedicated policy, such as exception handlers around the invocation or `MethodHandles.catchException` where appropriate.

## 8. asType and invokeExact: Signatures Must Match Strictly

`invokeExact` **does not apply `asType` automatically**. It requires the call site's own descriptor to equal `handle.type()`, including:

- Parameter count.
- Static type of each parameter.
- Return type inferred by the compiler from the cast, assignment, or statement context.

Given an adapter with `type()==(Integer,Integer)Object`:

```java
Object value = (Object) boxed.invokeExact(
        Integer.valueOf(5), Integer.valueOf(7));
```

Valid.

However:

```java
int value = (int) boxed.invokeExact(5, 7);
```

**Invalid at runtime**: the caller uses `(int,int)int`, whereas `boxed` is `(Integer,Integer)Object`. The JVM throws `WrongMethodTypeException` immediately on descriptor mismatch.

This is easy to misunderstand: **an adapter capable of boxing does not mean `invokeExact` accepts arbitrary signatures**. For `invokeExact` to succeed, pass the exact types of the **adapter**, not those of the original target.

### 8.1. Call-site return type is part of the signature

`(int,int)int` and `(int,int)long` **differ** even though both parameters are identical.

For example:

```java
MethodHandle mh = addHandle; // (int,int)int

int ok = (int) mh.invokeExact(3, 4);

// Wrong: call site asks for long, while mh returns int.
long wrong = (long) mh.invokeExact(3, 4);
```

This illustrative snippet has a **second call that deliberately throws WrongMethodTypeException**. A `(long)` cast on the call expression does not tell the compiler to emit an `int`-returning invocation and then widen it normally; for signature-polymorphic invocations, the cast determines the call-site descriptor.

Correct:

```java
MethodHandle longResult = mh.asType(
        MethodType.methodType(long.class, int.class, int.class));
long okLong = (long) longResult.invokeExact(3, 4);
```

### 8.2. Statement calls have return type void

Writing `mh.invokeExact(3,4);` as a statement normally emits return type `void`. If `mh` returns `int`, `invokeExact` fails with a mismatch.

To invoke purely for side effects, use an `asType` adapter returning `void`, or capture the `int` return and discard the variable in Java code.

### 8.3. invoke does not require an exact match

`invoke` has more flexible semantics: if the call site differs from the handle's type, the runtime can **adapt as if calling `asType`** to the call-site descriptor and execute.

```java
Object answer = (Object) addHandle.invoke(
        Integer.valueOf(3), Integer.valueOf(8));
```

The call site is `(Integer,Integer)Object`. The target `addHandle` is `(int,int)int`, yet `invoke` adapts by unboxing the two `Integer`s and boxing the `int` result into `Object`. The result is `Integer(11)`.

### 8.4. Why still use explicit asType?

`invoke` is convenient, yet `asType` offers concrete benefits:

- Defines the contract signature **once** at an API boundary.
- Verifies that conversions are constructible **when building the adapter** instead of waiting for a later call site.
- Enables `invokeExact` against an adapter with the matching type.
- Simplifies debugging/logging `adapter.type()` and unit-testing individual conversions.
- Allows reusing the adapter across multiple invocations sharing the descriptor.
- Reduces accidental differing conversions across separate call sites.

There is no guarantee `asType` is always faster than `invoke` on every workload; the JIT applies different optimizations. Choose based on clarity, safety, and real workload benchmarks when performance matters.

### 8.5. invokeWithArguments is different again

`invokeWithArguments(Object...)` accepts an `Object` argument list and applies conversions similar to inexact invocation (along with varargs rules where relevant). It is handy in dynamic tooling, though it performs more boxing and runtime checks and should not be the default on hot paths when `MethodType` is known.

Do not treat `invokeWithArguments` as immune to `WrongMethodTypeException`: wrong argument counts or impossible conversions still fail.

## 9. Errors Across the Three Phases

| Phase | Condition | Typical error |
| --- | --- | --- |
| Finding handle | Method missing or access denied | `NoSuchMethodException` / `IllegalAccessException` |
| Building adapter `asType(newType)` | `newType == null` | `NullPointerException` |
| Building adapter | Arity mismatch (fixed-arity) or impossible conversion | `WrongMethodTypeException` |
| Calling `invokeExact` | Call-site descriptor mismatches `adapter.type()` | `WrongMethodTypeException` |
| Calling adapter | Actual reference object cannot be cast to target reference | `ClassCastException` |
| Calling adapter | Actual wrapper cannot be unboxed/widened to required primitive | `ClassCastException` |
| Calling adapter | `null` unboxed into a primitive | `NullPointerException` |
| Calling target | Target method throws business/overflow/IO error | Target exception propagates per handle contract |

**Do not lump all errors into one bucket.** Adapter creation succeeding means **type-level conversion is possible**, not that every runtime object has a valid value.

### 9.1. WrongMethodTypeException on arity mismatch

For a fixed-arity target `(int,int)int`:

```java
MethodType oneArg = MethodType.methodType(
        int.class, int.class);
addHandle.asType(oneArg);
```

You cannot drop a parameter using `asType`. It throws `WrongMethodTypeException`.

To add, drop, or reorder parameters, use the dedicated combinator (`dropArguments`, `insertArguments`, `permuteArguments`, etc.) where appropriate and semantically clear.

### 9.2. WrongMethodTypeException on primitive narrowing

`long -> int` for an `int` target parameter is forbidden in `asType`. The error occurs when building the adapter, regardless of whether a specific `long` value fits in `int`.

Thus even `1L` (within `int` range) does not make that type-level conversion valid.

### 9.3. ClassCastException on reference conversion

`Object -> String` can build an adapter because an `Object` value **can actually be a `String`**. Yet if the runtime object is an `Integer`, the cast fails.

### 9.4. NullPointerException on unboxing

`Object -> int` is constructible because the runtime object might be a valid wrapper. Yet if the runtime `Object` is `null`, unboxing fails. Validate non-null upfront or define a clear wrapper contract.

## 10. Comparing asType with Related Combinators

| API | Primary change | When to use |
| --- | --- | --- |
| `MethodHandle.asType(newType)` | Converts each parameter and return per `asType` rules | Same argument-list shape, needing allowed coercions |
| `MethodHandles.explicitCastArguments(target,newType)` | Allows broader Java cast conversions, including primitive narrowing and special conversions | Intentional casts with explicit data-loss policy |
| `MethodHandle.asSpreader(arrayType,n)` | Replaces trailing `n` parameters with one array and spreads elements on invocation | Caller holds an array, target expects positional parameters |
| `MethodHandle.asCollector(arrayType,n)` | Collects trailing `n` positional arguments into an array for target | Caller passes positional args, target expects an array |
| `MethodHandles.filterArguments(target,pos,filters...)` | Inserts input transformations via filter handles | Arbitrary parsing, validation, or normalization |
| `MethodHandles.filterReturnValue(target,filter)` | Transforms target's result through a second handle | Arbitrary output mapping |
| `MethodHandles.permuteArguments(target,newType,reorder...)` | Reorders or duplicates arguments per mapping | Changing parameter order, not just types |
| `MethodHandles.dropArguments(target,pos,types...)` | Adapter accepts extra arguments that are ignored | Caller carries extra context not needed by target |
| `MethodHandles.insertArguments(target,pos,values...)` | Binds fixed values to specific parameters | Partial application |
| `MethodHandle.bindTo(receiver)` | Binds leading receiver/reference argument | Creating a handle with a pre-selected receiver |

**`asType` does not automatically parse `String` to `int`.** If needed, add a filter handle calling `Integer.parseInt` (which may throw `NumberFormatException`) before forwarding to the target.

**`asType` does not alter parameter count** on a fixed-arity handle. To accept a single `Object[]` instead of two separate `Object` arguments, `asSpreader` or a purpose-built adapter is the right tool.

### 10.1. explicitCastArguments allows narrowing, but is not "automatically safe"

`MethodHandles.explicitCastArguments` performs Java casting conversions including primitive narrowing, unlike `asType` which only widens primitive pairs.

Conceptual example:

```java
MethodHandle narrowed = MethodHandles.explicitCastArguments(
        addHandle,
        MethodType.methodType(
                int.class, long.class, int.class));
```

This illustrative snippet belongs inside an appropriate method. If invoked with a large `long` argument, casting to `int` can **truncate bits/alter values** per cast semantics.

Do not use it merely to "get past `WrongMethodTypeException`" when business data forbids narrowing. For account IDs, monetary amounts, or large counts, check ranges and throw explicit errors.

### 10.2. When string parsing is needed, use a filter

A dynamic pipeline might require `String -> int`, which is **not a valid `asType` conversion**. One design:

```text
String argument
      |
      v
Integer.parseInt(String)   -- may throw NumberFormatException
      |
      v
int argument
      |
      v
target add(int,int)
```

Create a handle to `Integer.parseInt` and compose via `filterArguments`, keeping the conversion explicit and testing parse failures. This differs from built-in boxing/unboxing.

### 10.3. Varargs collectors are an advanced exception

The `asType` Javadoc defines **special rules for variable-arity method handles**: when a varargs collector's adapter changes arity or trailing argument types, array collection can occur under varargs collector semantics before conversions are applied.

Do not generalize this exception to mean `asType` on **any fixed-arity handle** can change argument count. In our examples, the handle to `add(int,int)` is **fixed arity**, so differing arities are rejected.

To control variable-arity status on modern adapters, Java also offers `withVarargs(boolean)` (Java 9+); use it only if genuinely implementing varargs handles and understanding their contract. All of these APIs remain current, though unneeded for the fixed `add` case.

## 11. Compiled and Verified Java 17 Program

Create **`MethodHandleAsTypeDemo.java`**. The test covers:

1. Looking up the original `(int,int)int` handle and verifying `asType` with the same type returns the handle itself.
2. Creating a `(short,byte)long` adapter, passing 12 and 4, receiving 16.
3. Creating an `(Integer,Integer)Object` adapter, unboxing both arguments and boxing the result 12.
4. Creating an `(Object,Object)Object` adapter, invoking with two `Integer`s, receiving 11.
5. Using `invoke` on the original to show implicit `asType`.
6. Calling `invokeExact` with a mismatched descriptor and catching `WrongMethodTypeException`.
7. Trying `asType` with differing arity and primitive narrowing, both rejected.
8. Calling the `Object` adapter with `null` (unboxing NPE) and a mismatched `String` (CCE).
9. Creating a handle for `String.concat`, adapting reference casts, and catching CCE on wrong receiver type.
10. Testing `void -> int` returning zero and `void -> Object` returning `null`; verifying the target ran twice.
11. Testing `int -> void` to discard the result.
12. Confirming the original handle remains unchanged.

Most of the demo's output is **scheduler-independent**. Each assertion verifies a distinct contract; creating an adapter **must not be assumed** to execute the target until invoked.

### 11.1. Complete source code: MethodHandleAsTypeDemo.java

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.util.Objects;

public final class MethodHandleAsTypeDemo {
    private static int events;

    public static int add(int a, int b) {
        return Math.addExact(a, b);
    }

    public static void record(String event) {
        if (!event.isEmpty()) events++;
    }

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        MethodHandle original = lookup.findStatic(
                MethodHandleAsTypeDemo.class, "add",
                MethodType.methodType(int.class, int.class, int.class));
        check("(int,int)int".equals(original.type().toString()),
                "Original descriptor");
        check(original.asType(original.type()) == original,
                "Same type must return original handle");
        System.out.println("original type = " + original.type());

        MethodHandle widened = original.asType(
                MethodType.methodType(long.class, short.class, byte.class));
        long widenedResult = (long) widened.invokeExact(
                (short) 12, (byte) 4);
        check(widenedResult == 16L, "primitive widening");
        System.out.println("widened type = " + widened.type());
        System.out.println("widened result = " + widenedResult);

        MethodHandle boxed = original.asType(
                MethodType.methodType(Object.class,
                        Integer.class, Integer.class));
        Object boxedResult = (Object) boxed.invokeExact(
                Integer.valueOf(5), Integer.valueOf(7));
        check(Objects.equals(boxedResult, Integer.valueOf(12)),
                "unbox args and box return");
        System.out.println("boxed type = " + boxed.type());
        System.out.println("boxed result = " + boxedResult);

        MethodHandle generic = original.asType(
                MethodType.methodType(Object.class,
                        Object.class, Object.class));
        Object genericResult = (Object) generic.invokeExact(
                (Object) Integer.valueOf(9),
                (Object) Integer.valueOf(2));
        check(Objects.equals(genericResult, Integer.valueOf(11)),
                "generic reference adapter");
        System.out.println("generic result = " + genericResult);

        Object invoked = (Object) original.invoke(
                Integer.valueOf(3), Integer.valueOf(8));
        check(Objects.equals(invoked, Integer.valueOf(11)),
                "invoke implicit asType");
        System.out.println("inexact invoke result = " + invoked);

        boolean exactRejected = false;
        try {
            int unused = (int) boxed.invokeExact(1, 2);
            check(unused == -1, "unreachable");
        } catch (WrongMethodTypeException expected) {
            exactRejected = true;
        }
        check(exactRejected, "invokeExact descriptor mismatch");
        System.out.println("invokeExact mismatch rejected = true");

        boolean arityRejected = false;
        try {
            original.asType(MethodType.methodType(int.class, int.class));
        } catch (WrongMethodTypeException expected) {
            arityRejected = true;
        }
        check(arityRejected, "wrong arity must be rejected");
        System.out.println("different arity rejected = true");

        boolean narrowingRejected = false;
        try {
            original.asType(MethodType.methodType(
                    int.class, long.class, int.class));
        } catch (WrongMethodTypeException expected) {
            narrowingRejected = true;
        }
        check(narrowingRejected, "long to int narrowing forbidden");
        System.out.println("primitive narrowing rejected = true");

        boolean nullRejected = false;
        try {
            Object bad = null;
            Object good = Integer.valueOf(2);
            Object unused = (Object) generic.invokeExact(bad, good);
            check(unused == null, "unreachable");
        } catch (NullPointerException expected) {
            nullRejected = true;
        }
        check(nullRejected, "null unboxing must fail");
        System.out.println("null unboxing rejected = true");

        boolean castRejected = false;
        try {
            Object bad = "not-an-int";
            Object good = Integer.valueOf(2);
            Object unused = (Object) generic.invokeExact(bad, good);
            check(unused == null, "unreachable");
        } catch (ClassCastException expected) {
            castRejected = true;
        }
        check(castRejected, "bad wrapper must fail");
        System.out.println("wrong wrapper rejected = true");

        MethodHandle concat = lookup.findVirtual(
                String.class, "concat",
                MethodType.methodType(String.class, String.class));
        MethodHandle refAdapted = concat.asType(
                MethodType.methodType(Object.class,
                        Object.class, Object.class));
        Object joined = (Object) refAdapted.invokeExact(
                (Object) "Hello", (Object) " Java");
        check("Hello Java".equals(joined), "reference casting success");
        boolean referenceRejected = false;
        try {
            Object invalidReceiver = Integer.valueOf(42);
            Object other = " Java";
            Object unused = (Object) refAdapted.invokeExact(
                    invalidReceiver, other);
            check(unused == null, "unreachable");
        } catch (ClassCastException expected) {
            referenceRejected = true;
        }
        check(referenceRejected, "invalid reference cast");
        System.out.println(
                "reference cast = Hello Java; bad cast rejected = true");

        MethodHandle recorder = lookup.findStatic(
                MethodHandleAsTypeDemo.class, "record",
                MethodType.methodType(void.class, String.class));
        MethodHandle returnsZero = recorder.asType(
                MethodType.methodType(int.class, String.class));
        int zero = (int) returnsZero.invokeExact("first");
        MethodHandle returnsNull = recorder.asType(
                MethodType.methodType(Object.class, String.class));
        Object missing = (Object) returnsNull.invokeExact("second");
        check(zero == 0 && missing == null && events == 2,
                "void adapts to zero/null");
        System.out.println("void to int = " + zero
                + "; void to Object null = " + (missing == null));

        MethodHandle discardReturn = original.asType(
                MethodType.methodType(void.class, int.class, int.class));
        discardReturn.invokeExact(1, 2);
        System.out.println(
                "discard return type = " + discardReturn.type());

        check("(int,int)int".equals(original.type().toString()),
                "original handle must be preserved");
        System.out.println("original unchanged = true");
        System.out.println("checks = PASS");
    }
}
```

### 11.2. Compile and run

Save with the exact filename and run with **JDK 17+**:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 MethodHandleAsTypeDemo.java
java MethodHandleAsTypeDemo
```

The program **compiled with strict warnings-as-errors and ran on JDK 17**. Exact **17-line stdout**:

```text
original type = (int,int)int
widened type = (short,byte)long
widened result = 16
boxed type = (Integer,Integer)Object
boxed result = 12
generic result = 11
inexact invoke result = 11
invokeExact mismatch rejected = true
different arity rejected = true
primitive narrowing rejected = true
null unboxing rejected = true
wrong wrapper rejected = true
reference cast = Hello Java; bad cast rejected = true
void to int = 0; void to Object null = true
discard return type = (int,int)void
original unchanged = true
checks = PASS
```

The line `original unchanged = true` is the final assertion: all prior `asType` calls left the original descriptor untouched.

### 11.3. Why does main declare throws Throwable?

`MethodHandle.invokeExact` and `invoke` are declared to throw `Throwable`, not restricted to checked exceptions declared by the target method. The demo declares `main(String[]) throws Throwable` to focus on adaptation rather than building an exception-handling hierarchy.

In production, **isolate** MethodHandle invocations and handle/propagate exceptions per the service's contract, avoiding catching all `Throwable` and swallowing critical errors.

### 11.4. Why call MethodHandles.lookup inside the class?

`Lookup` is tied to the caller context and access privileges. In the demo, `MethodHandleAsTypeDemo` has access to its own static methods. The code needs neither `setAccessible(true)` nor any internal APIs.

When building a plugin system, grant only handles with appropriate capabilities; an already-created handle can carry permission to call the target method, and `asType` does not strip those access rights.

### 11.5. Why does exactRejected pass int when the adapter returns Object?

That is the exact error to reproduce: the caller requests `(int,int)int` while the adapter is `(Integer,Integer)Object`, so `invokeExact` throws `WrongMethodTypeException`. `check(unused == -1, "unreachable")` serves as a guard in case an unexpected non-conforming JVM completed a branch that should not succeed.

The test avoids asserting specific exception message strings, which can vary across JDKs and vendors.

### 11.6. Why test null and wrong wrapper with the generic adapter?

The `(Object,Object)Object` adapter is validly built on top of `(int,int)int`. Consequently:

- `null` cannot be unboxed to `int` → `NullPointerException`.
- `String` cannot be unboxed to `int` → `ClassCastException`.

Both errors occur **at execution time**, not when `asType` is called. This sharply illustrates the boundary between type-level and value-level checks.

### 11.7. Why does void return produce 0/null?

`record(String)` returns `void`, while the adapters have `int` and `Object` return types. Java does not invoke the target extra times to obtain default values: after each target execution, the adapter supplies `0` or `null` per `asType` rules. `events==2` proves each invocation actually ran the target.

### 11.8. When target overflow needs checking

The demo's `add` uses `Math.addExact`: if integer addition overflows, the target throws `ArithmeticException`. `asType` does not prevent this. The `(short,byte)long` adapter only widens the result **after `add(int,int)` has computed in `int`**; choosing a `long` return type does not turn the underlying addition into `long` addition.

If the problem requires safely adding large numbers, change **the target algorithm/signature** to use `long` or an appropriate type; `asType` does not rewrite the target's implementation.

## 12. Applying in Projects

### 12.1. Dynamic API dispatcher

A dispatcher may expect all handlers to share a common signature:

```text
(Object,Object)Object
```

While an actual handler has:

```text
(int,int)int
```

After looking up the handle with appropriate access rights:

```java
MethodHandle bridge = handler.asType(
        MethodType.methodType(
                Object.class, Object.class, Object.class));
```

This illustrative snippet assumes `handler` was created beforehand with matching arity. The dispatcher must supply valid runtime objects (e.g., `Integer`), validate inputs, and report contextual errors when given invalid `String` or `null` values.

**Do not label bad inputs as "MethodHandle is broken"**: the adapter can be valid while the caller's data violates the contract.

### 12.2. Reusing adapters instead of converting every time

If the same handle is invoked millions of times with the same descriptor, it usually makes sense to create the adapter once:

```java
MethodHandle typedHandler = original.asType(expectedMethodType);

// Hot path loop:
// Call typedHandler using the established expectedMethodType.
```

This is a conceptual sketch, not standalone code. Because `MethodHandle` is immutable, it can be reused across invocations provided the target, inputs, and shared application state observe proper thread safety.

Avoid calling `asType` inside every loop iteration out of convenience assuming the JVM always optimizes adapter creation away. Before micro-optimizing, measure with JMH or a representative workload benchmark.

### 12.3. API boundaries and schema validation

If an external schema is parsed dynamically from JSON or user records, an `Object -> int` adapter throws `ClassCastException` or `NullPointerException` on invalid objects. At public APIs, it is often better to:

1. Validate schemas/values at the input boundary.
2. Convert data with clear error messages (e.g., integers within range).
3. Invoke an adapter with an exact descriptor.
4. Expose only appropriate exception details without leaking internal class names or access rights.

For `String` values such as `"42"`, parse explicitly instead of expecting `asType` to read digits.

### 12.4. Adapters do not enforce arbitrary generic collection variance

`MethodType` stores runtime `Class<?>`, not full generic type arguments such as `List<String>` vs `List<Integer>`. `asType` cannot enforce at runtime element types lost to type erasure.

If business interfaces require lists of specific DTOs, perform validation, serialization, and schema checks separately. Never treat a successful reference cast `List -> List` as proof that every element has the right type.

### 12.5. Access control safety

`MethodHandles.Lookup` checks accessibility at handle creation time. A `MethodHandle` passed to another module or plugin can retain permission to call a method not normally public to that plugin.

`asType` only changes how the handle is invoked; it **does not** revoke capability. Never pass handles to private or sensitive methods to untrusted code if those methods have unwanted effects. Enforce authorization at the boundary where handles are created and shared.

### 12.6. Exception contracts in plugin dispatch

A target can throw `IOException`, `SQLException`, or runtime exceptions. `invokeExact` declares `throws Throwable`; the `asType` adapter does not unify them into one exception type.

Establish separate handling policies:

- Adapter configuration error → report invalid descriptor at build time.
- Runtime value error → validate inputs and report conversion failures.
- Target failure → propagate or wrap per application API while preserving cause.
- Lookup access error → configuration/authorization error.
- Serious JVM `Error` → do not swallow in a broad catch.

## 13. Common Mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Assuming `asType` modifies the original handle | `MethodHandle` is immutable | Keep a separate variable for the adapter |
| Assuming `asType` invokes the target | Only constructs a new handle | Invoke the adapter when needed |
| Assuming any type converts to any other | Only conversions in the contract are allowed | Verify each type pair |
| Trying `long -> int` via `asType` | Primitive narrowing is disallowed | Use a `long` target, range check, or intentional explicit cast |
| Expecting `int -> String` to format a string | No implicit parse/`toString` | Use an explicit filter/converter |
| Expecting `String "42" -> int` to work | No automatic parsing | Use `Integer.parseInt` in a separate step |
| Confusing `int -> Long` boxing | Boxing uses the primitive's exact wrapper | Convert via `long` properly |
| Failing to test `null` when unboxing | `null` cannot become a primitive | Validate non-null |
| Confusing `ClassCastException` with `WrongMethodTypeException` | Value-level vs type-level failure | Classify by stage |
| Calling `invokeExact` with primitives on a wrapper adapter | Exact calls do not box automatically | Match the adapter's descriptor |
| Forgetting to cast the return of `invokeExact` | Call site gets a different return type | Cast/assign with the exact type |
| Checking only parameters, ignoring return type | Return type is part of `MethodType` | Match the full descriptor |
| Calling an instance handle without receiver | Receiver is the first handle parameter | Inspect `handle.type()` |
| Trying to add an argument via fixed `asType` | Does not change arity | Use `dropArguments`/`insertArguments` |
| Trying to reorder parameters via `asType` | `asType` converts pairwise | Use `permuteArguments` |
| Using `invokeWithArguments` everywhere | Dynamic varargs/boxing, suboptimal for typed paths | Reuse typed adapters and `invokeExact` |
| Treating `invoke` and `invokeExact` as identical | `invoke` performs implicit adaptation | Choose per call-site contract |
| Assuming primitive widening preserves all values exactly | `float`/`double` have precision limits | Choose appropriate numeric types |
| Thinking a `long` return adapter makes `int` addition run in `long` | Target still computes in `int` | Change algorithm/target when needed |
| Using `explicitCastArguments` ignoring overflow | Narrowing can lose data | Range-check and test boundary values |
| Testing one valid value and assuming all `Object`s work | Reference casts/unboxing check at runtime | Test `null`, wrong type, and valid type |
| Comparing adapter identity for same `newType` | No guarantee to cache non-original adapters | Assert `type().equals` only |
| Mixing lookup errors with `asType` errors | `NoSuchMethod`/access differ from `WrongMethodType` | Classify errors by phase |
| Abusing private reflection to create handles | Violates module/access contracts | Look up with authorized privileges |
| Passing sensitive handles to untrusted plugins | Handles carry capabilities | Enforce authorization |
| Running one micro-test and claiming `asType` is always fast | JIT/profile effects matter | Use proper benchmarks |
| Ignoring side effects when adapting return to `void` | Target still executes | Test side effects and exceptions |
| Using generic `Object` adapters for known typed data | Reduces static clarity, adds runtime failures | Choose concrete `MethodType` |

## 14. Exercises with Answers

### Exercise 1 — Identifying MethodType

What `MethodType` does a `MethodHandle` for `static int sum(int a,int b)` have?

**Answer:** `(int,int)int`.

### Exercise 2 — Conversion direction

When calling `asType` from original handle `(int,int)int` to `(short,byte)long`, in what direction do inputs convert?

**Answer:** `short->int`, `byte->int`, and return `int->long`.

### Exercise 3 — Does it modify the original handle?

Does `MethodHandle b = a.asType(newType)` change `a.type()`?

**Answer:** No. `a` is immutable; `b.type()` equals `newType` if adaptation succeeds.

### Exercise 4 — Same type

Is `a.asType(a.type()) == a` true?

**Answer:** Yes, per Javadoc: if the type is identical, it returns `this`.

### Exercise 5 — Primitive widening

A `(int)void` target takes `int`; can an adapter accept `short` for that parameter?

**Answer:** Yes, via `short->int` widening. Parameter count must still match.

### Exercise 6 — Narrowing

Target `(int)int` takes `int`; will an adapter wanting `long` succeed via `asType`?

**Answer:** No. `long->int` is narrowing, throwing `WrongMethodTypeException` when building the adapter.

### Exercise 7 — Boxed return

Target returns `int`, adapter wants `Object`. What runtime class will the value `12` have?

**Answer:** `Integer` boxed from `int`, viewed under static type `Object`.

### Exercise 8 — Unboxed arguments

Can an `(Integer,Integer)Object` adapter over `(int,int)int` be invoked with two valid `Integer` instances?

**Answer:** Yes; it unboxes both arguments and boxes the result.

### Exercise 9 — Null wrapper

Adapter `(Object,Object)Object` over `(int,int)int` receives `null` as its first argument. What error occurs?

**Answer:** `NullPointerException` when unboxing `null` into `int`.

### Exercise 10 — String wrapper

Adapter `(Object,Object)Object` receives `"123"` and `Integer(2)`. Does it parse the string automatically?

**Answer:** No. `String` cannot be unboxed to `int`; `ClassCastException` occurs at runtime.

### Exercise 11 — Reference cast

An adapter for `String.concat` accepts an `Object` receiver that actually holds a `String`. Does it work?

**Answer:** Yes; the reference cast to `String` succeeds.

### Exercise 12 — Wrong receiver

If the `Object` receiver is actually an `Integer` when calling the `String.concat` adapter, what error occurs?

**Answer:** `ClassCastException` because the receiver is not a `String`.

### Exercise 13 — Void to int

Target returns `void`, adapter returns `int`. When the target finishes normally, what does the adapter return?

**Answer:** The zero value `0` of `int`.

### Exercise 14 — Void to Object

Target returns `void`, adapter returns `Object`. Result?

**Answer:** `null`.

### Exercise 15 — Int to void

Target returns `int`, adapter returns `void`. Does the target still run?

**Answer:** Yes; only the return value is discarded, while side effects and exceptions remain.

### Exercise 16 — Arity

Can fixed-arity handle `(int,int)int` be adapted to `(int)int` with `asType` alone?

**Answer:** No. Parameter count mismatches, throwing `WrongMethodTypeException`.

### Exercise 17 — invokeExact

Adapter has type `(Integer,Integer)Object`. Is `(int)adapter.invokeExact(1,2)` valid?

**Answer:** No; the `(int,int)int` call site mismatches, throwing `WrongMethodTypeException`.

### Exercise 18 — invoke

Can `(Object)addHandle.invoke(Integer.valueOf(3),Integer.valueOf(8))` succeed?

**Answer:** Yes; `invoke` adapts like `asType` when conversions are valid, yielding `Integer(11)` typed as `Object`.

### Exercise 19 — Call-site result

Is `(long)addHandle.invokeExact(1,2)` valid when the original type is `(int,int)int`?

**Answer:** No. The `(long)` cast makes the call-site return descriptor `long`, causing a mismatch. Build an `(int,int)long` adapter and invoke `invokeExact` on it.

### Exercise 20 — Float precision

`int -> float` is widening, yet can it lose exact numeric precision?

**Answer:** Yes. Type-level widening does not guarantee large integers are represented exactly in floating point.

### Exercise 21 — Parsing String

To accept `String "12"` for a target expecting `int`, should you choose `asType` or a filter calling `Integer.parseInt`?

**Answer:** An explicit filter/conversion; `asType` does not parse strings.

### Exercise 22 — explicitCastArguments

When should you use `MethodHandles.explicitCastArguments` instead of `asType`?

**Answer:** When you **intentionally** need broader Java cast conversions, such as primitive narrowing, after evaluating data-loss risks and checking ranges.

### Exercise 23 — Changing argument count

To convert two separate arguments into one `Object[]`, does fixed-arity `asType` adapt that automatically?

**Answer:** No. Use `asSpreader` or an appropriate wrapper/combinator.

### Exercise 24 — Side effects

Does creating an adapter with `asType` run the target static method once?

**Answer:** No. Only when an invocation occurs.

### Exercise 25 — Exception timing

How does `WrongMethodTypeException` during adapter creation differ from `ClassCastException` during invocation?

**Answer:** `WrongMethodTypeException` means no valid descriptor conversion exists; `ClassCastException` means the descriptor is adaptable, yet a specific runtime reference fails the cast.

### Exercise 26 — Access rights

A plugin receives a handle to a private method and calls `asType`. Does `asType` strip permission to invoke the private method?

**Answer:** No. The privilege/capability already resides in the handle created by an authorized Lookup; control handle distribution carefully.

### Exercise 27 — Performance

Can you conclude `asType + invokeExact` is faster than `invoke` under all conditions without measuring?

**Answer:** No. JIT, call-site profiles, warm-up, and workload matter; choose adapters for clear contracts and benchmark when needed.

## 15. Practice Checklist

- [ ] Verify the exact original handle type via `handle.type()`.
- [ ] Pass arguments to `MethodType.methodType(returnType, parameterTypes...)` in the right order.
- [ ] Trace parameter conversions **new parameter -> old parameter**.
- [ ] Trace return conversions **old return -> new return**.
- [ ] For primitives, use only valid widening in `asType`.
- [ ] Do not attempt implicit narrowing `long -> int` or `double -> float`.
- [ ] Understand boxing: `primitive -> matching wrapper -> reference widening`.
- [ ] Understand unboxing: `wrapper/reference -> primitive` with runtime checks.
- [ ] Test `null` and wrong wrapper types when an adapter accepts reference types.
- [ ] Do not expect `String` to parse into numbers or `Object` to call `toString`.
- [ ] When adapting `void` to primitive/reference, verify zero/null results.
- [ ] When adapting a return type to `void`, remember the target still executes.
- [ ] Verify `adapter.type().equals(expectedType)`.
- [ ] Do not overwrite/discard the original handle if the original signature is still needed.
- [ ] With `invokeExact`, ensure argument and return descriptors match the adapter.
- [ ] Check the return type in the call-site cast/context.
- [ ] With `invoke`, understand that implicit `asType` runs when descriptors differ.
- [ ] On fixed-arity handles, do not use `asType` to alter argument counts.
- [ ] On virtual handles, remember the leading receiver parameter.
- [ ] Use `explicitCastArguments` only when narrowing is deliberately accepted.
- [ ] Use filters/combinators for parsing, arity changes, or permutations.
- [ ] Distinguish `WrongMethodTypeException`/CCE/NPE/target exceptions in tests.
- [ ] Cache/reuse adapters by contract without relying on JVM internals.
- [ ] Never pass handles granting access to sensitive code to untrusted plugins.
- [ ] Never use `asType` as full business-schema validation.
- [ ] Test examples with `javac --release 17 -Xlint:all -Werror` and verify exact output.
- [ ] Consult official Oracle Javadoc and keep to current APIs.

## 16. Official Documentation

- [Oracle Java SE 17 — MethodHandle](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandle.html): `asType`, `invokeExact`, `invoke`, pairwise conversions, void return, and possible exceptions.
- [Oracle Java SE 17 — MethodType](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodType.html): `MethodType` semantics and descriptor creation.
- [Oracle Java SE 17 — MethodHandles](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/MethodHandles.html): `Lookup`, `explicitCastArguments`, `filterArguments`, `permuteArguments`, and `dropArguments`.
- [Oracle Java SE 17 — WrongMethodTypeException](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): descriptor mismatch error.
- [Java Language Specification SE 17 §5.3](https://docs.oracle.com/javase/specs/jls/se17/html/jls-5.html#jls-5.3): method invocation conversions and primitive widening.
- [Java Language Specification SE 17 §5.5](https://docs.oracle.com/javase/specs/jls/se17/html/jls-5.html#jls-5.5): casting conversions.
- [Java Virtual Machine Specification SE 17](https://docs.oracle.com/javase/specs/jvms/se17/html/index.html): bytecode descriptors and underlying method invocation.

## 17. Summary

`MethodHandle.asType(newType)` creates **an adapter with a new `MethodType`**, converts each parameter **from the new signature to the target's signature**, invokes the original target, and converts the result **from the target to the new return type**. The original handle remains immutable and keeps its descriptor.

Common conversions include **primitive widening**, **boxing/unboxing**, **reference casting**, and **`void` rules**. `asType` **does not** perform primitive narrowing or implicitly parse strings into numbers. If conversion cannot be established, it throws `WrongMethodTypeException`; if adaptation is valid at the type level yet a runtime object is incompatible, invocation can throw `ClassCastException` or `NullPointerException`.

`invokeExact` demands **an exact call-site signature match** with the adapter, covering both parameters and return type; `invoke` can adapt equivalently to `asType`. Design clear `MethodType` boundaries, choose conversions and combinators purposefully, test both success and error cases, and protect handle access privileges in dynamic systems.

**This is a core mechanism of modern Java, introduced in Java 7 and still actively used in newer JDKs**, especially when combining dynamic dispatch, runtime-generated call sites, or framework layers requiring flexible typed invocation.
