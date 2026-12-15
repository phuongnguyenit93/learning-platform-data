# Binding Receiver or Parameter with `MethodHandle.bindTo` in Java

## 1. Goal: An Invocation with One Pre-Bound Argument

`java.lang.invoke.MethodHandle` represents a strictly typed, invocable reference to a method, constructor, field, or transformed operation. A handle carries a runtime signature as a `MethodType`, though it is not the same thing as `java.lang.reflect.Method`.

**`MethodHandle.bindTo(Object x)` creates a new handle by fixing the FIRST reference argument of the original handle.** When invoking the new handle, the bound value `x` is automatically inserted at the first position, and remaining arguments are supplied by the caller as usual. Consequently, the new handle has **exactly one fewer parameter** in its signature.

This is the focus of **"Binding Receiver or Parameter with bindTo"** under **"MethodHandle"**.

For an instance method:

~~~text
Original MethodHandle for String.substring(int,int):
  (String receiver, int begin, int end) -> String
  MethodType: (String,int,int)String

bindTo("abcdef"):
  ("abcdef" fixed, int begin, int end) -> String
  MethodType: (int,int)String

invokeExact(1,4) -> "bcd"
~~~

A handle to an **instance method** exposes its receiver as the **first argument** of `MethodType`, making `bindTo(receiver)` especially convenient: callers do not have to pass the receiver every time. However, `bindTo` is not limited to receivers — a **static method** whose first parameter is a reference type can also have that parameter bound.

**Core requirement:** only **a leading parameter of reference type** can be bound. If the first parameter is `int`, `long`, `double`, or another primitive, `bindTo` does not support it, even if the caller passes a boxed `Integer`. To bind primitive parameters or arguments at other positions, use `MethodHandles.insertArguments`.

**Special Note (fully applied):** this lesson presents only knowledge **still supported and applicable in current Java**, avoiding obsolete or legacy guidance. `MethodHandle` and `bindTo` originated in Java 7 and **remain supported APIs in Java 17, Java 21, and newer JDKs**. Main examples target JDK 21 without relying on JDK-internal fields, `Unsafe`, or reflection hacks.

### What you should master after this lesson

1. `MethodType` of instance vs static handles, and why instance receivers come first.
2. Using `findVirtual`, `findStatic`, and `bindTo` with exact types.
3. Each `bindTo` drops only **one** leading reference parameter; it does not invoke the target immediately.
4. The original handle's signature never changes because method handles are immutable.
5. Chaining `bindTo` when consecutive leading parameters are references.
6. When to switch to `MethodHandles.insertArguments(target, pos, values...)`.
7. `IllegalArgumentException` and `ClassCastException` at bind time.
8. Difference between binding `null` to a reference parameter vs a `null` receiver at invocation time.
9. Calling `invokeExact` matching both parameters and return type, avoiding `WrongMethodTypeException`.
10. Binding **retains the same object reference**, without cloning or freezing mutable state.
11. Thread-safety, capability-security, and object-retention considerations.
12. Running a Java 21 program with deterministic stdout proving all key points.

## 2. Recap: `MethodHandle`, `MethodType`, and `Lookup`

### 2.1. Creating a handle for an instance method

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();
MethodHandle substring = lookup.findVirtual(
        String.class,
        "substring",
        MethodType.methodType(String.class, int.class, int.class));
~~~

This is an **illustrative code snippet** (requiring imports `java.lang.invoke.MethodHandle`, `MethodHandles`, and `MethodType`). `String.substring(int,int)` returns `String` and takes two `int` parameters, so the `methodType` passed to lookup lists **only the method's declared arguments**, excluding the receiver.

After `findVirtual`, the handle's type is:

~~~text
(String,int,int)String
~~~

Because an instance-method handle expects a `String` receiver at **position 0**, followed by `beginIndex` and `endIndex`.

Before binding, you can invoke it as:

~~~java
String result = (String) substring.invokeExact("abcdef", 2, 5);
~~~

This illustrative snippet assumes `substring` in scope and a method declaring `throws Throwable`: the result is `"cde"`. With `invokeExact`, you must pass **exact static types** (here `String`, `int`, `int`) and use the exact return type at the call site.

### 2.2. Creating a handle for a static method

If a class declares:

~~~java
private static String label(String prefix, int number) {
    return prefix + number;
}
~~~

A handle looked up via `findStatic` has signature:

~~~text
(String,int)String
~~~

There is no hidden receiver to add to `MethodType`; `String prefix` is already the static method's first parameter.

**Key conclusion:** `bindTo` does not care whether the first parameter is a *receiver* or a *business parameter*. It inspects **the current handle's signature**, verifies parameter 0 is a reference type, and fixes that value.

### 2.3. `Lookup` enforces access control

`MethodHandles.lookup()` returns a `Lookup` with privileges corresponding to the calling class. `findVirtual`/`findStatic` do not bypass Java access control. The complete example in Section 10 uses `lookup` inside `BindToExample` itself to access that class's `private` static methods.

When accessing private members in another class, obey module/access boundaries properly, such as `privateLookupIn` when authorized and the module is appropriately opened. **Never use unconditional `setAccessible(true)` or JDK internal APIs as a way to "make `bindTo` work."**

A created handle is a capability that can be passed to other code; access checks occur primarily when the handle is created, not by re-checking `private` on every invocation. Therefore, **do not distribute handles exposing sensitive operations**.

## 3. Binding a Receiver: `String.substring` Example

Suppose you need to invoke `substring` repeatedly on **one fixed string**:

~~~java
MethodHandle substring = lookup.findVirtual(
        String.class,
        "substring",
        MethodType.methodType(String.class, int.class, int.class));

MethodHandle bound = substring.bindTo("abcdef");
String part = (String) bound.invokeExact(1, 4);
~~~

This is illustrative code with `lookup` already declared; `part` equals `"bcd"`. `bindTo("abcdef")` does not invoke `substring` right away; it creates an adapter binding `"abcdef"` as the receiver and reducing the remaining parameter count.

| Step | `type()` | Caller passes on invoke |
| --- | --- | --- |
| Original `substring` | `(String,int,int)String` | receiver, begin, end |
| `substring.bindTo("abcdef")` | `(int,int)String` | begin, end |
| `bound.invokeExact(1,4)` | Returns `String` | Only two integers |

### 3.1. The original handle remains callable

~~~java
MethodHandle bound = substring.bindTo("abcdef");
String a = (String) bound.invokeExact(1, 4); // "bcd"
String b = (String) substring.invokeExact("abcdef", 2, 5); // "cde"
~~~

`bindTo` **does not mutate** the old `substring` handle. A `MethodHandle` is immutable with respect to its operation, signature, and target logic, so `substring.type()` remains `(String,int,int)String` while `bound.type()` is `(int,int)String`.

An immutable adapter **does not protect the receiver from mutation** if the receiver is a mutable object (such as `StringBuilder`). Only the binding itself is fixed, not the internal data of the bound object.

### 3.2. Binding the receiver of an interface/virtual method

`findVirtual` follows virtual dispatch semantics: an overridden method on the actual receiver is still invoked. `bindTo` fixes the **instance reference**, not necessarily locking in the declaring class's implementation method. If binding requires `invokespecial` semantics, obtain a different handle via `findSpecial` with appropriate access privileges; `bindTo` does not convert a virtual lookup into a special lookup.

### 3.3. Bind is not "curry any argument"

`bindTo` **only handles one leading reference argument**. For `substring` after binding the receiver, the next leading argument is `int begin`. You **cannot call**:

~~~java
MethodHandle invalid = bound.bindTo(Integer.valueOf(1));
~~~

to bind `beginIndex`. Even though the value is boxed as `Integer`, the handle's signature is still `(int,int)String`, so `bindTo` throws `IllegalArgumentException`. To fix an integer, use `insertArguments`.

## 4. Binding the First Parameter of a Static Method

`bindTo` is not restricted to receivers. A static method with a leading reference parameter is ideal for creating reusable adapters:

~~~java
private static String label(String prefix, int number) {
    return prefix + number;
}

MethodHandle base = lookup.findStatic(
        BindToExample.class,
        "label",
        MethodType.methodType(String.class, String.class, int.class));

MethodHandle withPrefix = base.bindTo("ORD-");
String value = (String) withPrefix.invokeExact(7);
~~~

This is an illustrative snippet inside `BindToExample` with `lookup` available; `value` is `"ORD-7"`.

| Handle | Signature |
| --- | --- |
| `base` | `(String,int)String` |
| `withPrefix` | `(int)String` |

`withPrefix` acts like a function pre-configured with `prefix`. You do not have to pass `"ORD-"` on every call. When building general adapters, design APIs to accept the bound `MethodHandle` properly and understand the lifetime of the bound object.

### 4.1. Chaining multiple leading reference arguments

Given the method:

~~~java
private static String triple(String left, String middle, String right) {
    return left + "|" + middle + "|" + right;
}
~~~

The handle has `(String,String,String)String`. Because **each leading parameter after binding remains a reference**, you can write:

~~~java
MethodHandle twice = allReferences.bindTo("left").bindTo("middle");
String result = (String) twice.invokeExact("right");
~~~

Result: `"left|middle|right"`.

Step-by-step signature transformation:

~~~text
(String,String,String)String
  .bindTo("left")    -> (String,String)String
  .bindTo("middle")  -> (String)String
  invokeExact("right") -> "left|middle|right"
~~~

Note that if the leading parameters contain `int` or `double`, chaining stops as soon as the leading parameter is a primitive. `bindTo` cannot "skip over" a parameter to bind a subsequent one.

### 4.2. Binding a receiver while leaving method parameters

For example, `StringBuilder.append(String)` has handle type `(StringBuilder,String)StringBuilder`. Binding the `StringBuilder` receiver yields `(String)StringBuilder`. Callers supply only the suffix. Every invocation through the adapter mutates **the same `StringBuilder`**.

This creates a convenient API, yet differs sharply from binding an immutable `String`: side effects and thread-safety belong to the `StringBuilder` object and are not managed by `bindTo`.

## 5. `bindTo` vs `MethodHandles.insertArguments`

When you need to fix a **primitive parameter** or **a parameter not at index 0**, the right method is:

~~~java
MethodHandles.insertArguments(target, pos, values...);
~~~

The `pos` parameter is the **starting index** in `target`'s parameter list (0-based). `values` are bound to consecutive parameters starting at that index. This method handles both primitive and reference parameters, including middle or trailing positions, following the API's value conversion rules.

| Need | `bindTo(x)` | `insertArguments(handle,pos,...)` |
| --- | --- | --- |
| Bind instance-method receiver | Good when receiver is first and reference-typed | Works, typically `pos=0` |
| Bind leading `String`/`Object` param of static method | Works | Works |
| Bind leading `int`/`long` | **No** | Works |
| Bind parameter at index 1, 2… | **Not directly** | Works |
| Bind multiple consecutive args at once | Only one by one, if all leading types are references | Yes |
| Bind nonleading reference | No, unless signature was transformed first | Works |
| Result | New adapter, target unchanged | New adapter, target unchanged |

### 5.1. Binding a leading primitive `int`

After `withPrefix = base.bindTo("ORD-")`, the type is `(int)String`. To also fix the number `7`:

~~~java
MethodHandle noArgs = MethodHandles.insertArguments(withPrefix, 0, 7);
String result = (String) noArgs.invokeExact();
~~~

Result `"ORD-7"`; `noArgs`'s signature is now `()String`. Calling `withPrefix.bindTo(Integer.valueOf(7))` would throw `IllegalArgumentException` because the first parameter is primitive.

### 5.2. Binding a primitive at index 1

Static handle `base` has type `(String,int)String`. To fix **number 7** while still letting the caller supply the prefix:

~~~java
MethodHandle fixedNumber = MethodHandles.insertArguments(base, 1, 7);
String result = (String) fixedNumber.invokeExact("X-");
~~~

Result `"X-7"`. The signature changes from `(String,int)String` to `(String)String`. `bindTo` cannot directly bind `int` at index 1.

### 5.3. Binding a nonleading reference

Given a static handle `(int,String)String` (e.g., `withSuffix`), to fix the suffix at index 1:

~~~java
MethodHandle fixedSuffix =
        MethodHandles.insertArguments(suffixHandle, 1, "!");
String value = (String) fixedSuffix.invokeExact(9);
~~~

Result `"9!"`. The leading argument of `suffixHandle` is `int`, so `suffixHandle.bindTo("!")` cannot be used, even though the argument you want to fix is a reference.

### 5.4. `insertArguments` does not mutate the original target

Like `bindTo`, `insertArguments` returns **a new handle** without mutating the original. After binding, print `handle.type()` to verify arity and parameter types before calling `invokeExact`; it is an effective debugging habit.

### 5.5. Do not confuse with `dropArguments`

`MethodHandles.dropArguments` does the **opposite with parameter counts**: it adds dummy parameters that are ignored before invoking the target; it does not bind values. `permuteArguments` reorders/maps parameters; `filterArguments` transforms values. When you simply need to attach a leading reference object, `bindTo` is simpler than those complex combinators.

## 6. Exceptions That Can Occur Immediately During `bindTo`

Per the Java SE 21 Javadoc, two key failure cases occur at **adapter creation time**:

1. **`IllegalArgumentException`:** the target lacks a leading **reference-typed** parameter. Either the handle takes zero parameters or parameter 0 is a primitive.
2. **`ClassCastException`:** the value `x` cannot be converted/cast to the target's leading reference parameter type.

### 6.1. Leading primitive

~~~java
// withPrefix.type() == (int)String
withPrefix.bindTo(Integer.valueOf(7));
~~~

This **throws `IllegalArgumentException`**; it does not unbox `Integer` into a bound `int`. The fact that `bindTo(Object)` accepts `Object` at the Java source level does not mean it can bind any `MethodType`.

### 6.2. No leading parameter

~~~java
MethodHandle constant = MethodHandles.constant(String.class, "fixed");
// constant.type() == ()String
constant.bindTo("any");
~~~

`constant` takes zero parameters, so `bindTo` throws `IllegalArgumentException`. The issue is not the value `"any"`, but that the handle has no parameter 0.

### 6.3. Wrong reference type

~~~java
// base.type() == (String,int)String
base.bindTo(new Object());
~~~

The leading parameter requires `String`, yet `new Object()` cannot be cast to `String`. Calling `bindTo` throws **`ClassCastException`** during adapter creation.

If your handle expects `CharSequence`, a `StringBuilder` satisfies `CharSequence`; yet if the target strictly expects `String`, `StringBuilder` is not automatically converted to `String`. `bindTo` does not call `toString()`.

### 6.4. Null can be bound — yet invocation is another story

`null` is a valid value to bind to a reference-typed parameter:

~~~java
MethodHandle nullable = lookup.findStatic(
        BindToExample.class, "nullable",
        MethodType.methodType(String.class, String.class));
MethodHandle fixedNull = nullable.bindTo(null);
String answer = (String) fixedNull.invokeExact();
~~~

If `nullable(String)` returns `"(null)"` when given `null` as in the full example, `answer` is `"(null)"`. Binding `null` **does not throw NPE by itself** merely because the reference is null.

It is completely different when binding the receiver of an instance method:

~~~java
MethodHandle upper = lookup.findVirtual(
        String.class, "toUpperCase",
        MethodType.methodType(String.class));
MethodHandle nullReceiver = upper.bindTo(null);
String s = (String) nullReceiver.invokeExact(); // NPE at invocation.
~~~

`bindTo(null)` on a handle expecting a `String` receiver creates the adapter, yet executing `String.toUpperCase()` on a `null` receiver fails dereferencing and throws `NullPointerException`. **Do not conflate bind-time exceptions with target exceptions at invocation time.**

### 6.5. Other invocation-time errors

Even when binding succeeds, the target may throw business exceptions, `NullPointerException` when accessing object state, or `WrongMethodTypeException` if the caller uses `invokeExact` with a mismatched signature. `bindTo` does not swallow errors, substitute defaults, or "guarantee" target execution succeeds.

## 7. `invokeExact` Must Match the Current Post-Bind Signature

`invokeExact` is a **signature-polymorphic method**. At the call site, Java uses **the actual static types of the arguments and the return expression** to construct the expected method type. The handle must match that type strictly, including return type.

After:

~~~java
MethodHandle withPrefix = base.bindTo("ORD-");
// withPrefix.type() == (int)String
~~~

Correct invocation:

~~~java
String output = (String) withPrefix.invokeExact(7);
~~~

Argument `7` has type `int`, and the return is consumed as `String`, so the call site matches `(int)String`.

**Wrong:**

~~~java
Object output = (Object) withPrefix.invokeExact(7);
~~~

This is a **counterexample**: the call site expects return type `Object`, while the handle actually returns `String`. `invokeExact` does not adapt like normal assignment; it throws `WrongMethodTypeException`.

A similar mistake is writing:

~~~java
String output = (String) withPrefix.invokeExact(Integer.valueOf(7));
~~~

The caller passes `Integer` instead of `int` into `(int)String`, so types do not match exactly. If an API requires controlled conversions, consider `invoke` or `asType`, understanding their conversions and exceptions. In educational examples for `bindTo`, `invokeExact` makes signature changes clearly visible.

### 7.1. Read `type()` instead of guessing

~~~java
System.out.println(base.type());       // (String,int)String
System.out.println(withPrefix.type()); // (int)String
~~~

In JDK 21, `MethodType.toString()` displays the type signatures above. Calling `type()` is very helpful when debugging `bindTo`, `insertArguments`, `filterArguments`, or `asType`.

### 7.2. `invoke` and `invokeWithArguments`

- `invokeExact`: requires the caller's method type to **match completely**.
- `invoke`: allows certain `asType`-equivalent conversions during invocation.
- `invokeWithArguments`: a more general varargs mechanism with extra conversions/boxing and overhead; do not use it just to avoid understanding `MethodType`.

**Warning:** `bindTo` itself does not make a handle "dynamically typed." A bound handle still has a fixed `MethodType`, so know its exact parameter and return types.

### 7.3. Return type of void methods

If the target returns `void`, the bound handle also returns `void` — `bindTo` never alters the return type. Invoking `invokeExact` on a `()void` handle must appear in a context that does not request `String`/`Object`. You cannot simply cast the output of a void handle.

## 8. Bound Object: Retains Reference, Does Not Copy a Snapshot

This is crucial when using `bindTo` with a mutable receiver:

~~~java
StringBuilder builder = new StringBuilder("A");
MethodHandle append = lookup.findVirtual(
        StringBuilder.class, "append",
        MethodType.methodType(StringBuilder.class, String.class));
MethodHandle boundAppend = append.bindTo(builder);

StringBuilder returned = (StringBuilder) boundAppend.invokeExact("-B");
StringBuilder again = (StringBuilder) boundAppend.invokeExact("-C");
~~~

After two invocations, **the same** `builder` object contains `"A-B-C"`. `boundAppend` retains a reference to the bound `builder`; each call operates on the builder's **current state**, rather than resetting to `"A"`.

### 8.1. Handle is immutable, target data can be mutable

- The bound `MethodHandle` is an immutable adapter: its method type, binding, and target never change after creation.
- The bound object can be a `StringBuilder`, `List`, session, connection, or service with internal mutable state.
- Mutations made after binding remain observable across subsequent invocations.
- `bindTo` does not deep-copy, clone, roll back, or synchronize the object.

### 8.2. A bound receiver can stay alive longer

If a handle is stored long-term in a static map, cache, or callback registry, the bound value `x` stays reachable for just as long via the object graph. **Do not bind a massive request/session into a singleton and forget to evict the handle from caches.** This is a lifetime and memory-retention concern, not a "memory leak" in `bindTo` itself.

### 8.3. Thread safety is not improved by binding

`StringBuilder` is not a thread-safe mutable object. If multiple threads concurrently invoke `boundAppend` pointing to the same builder, the `append` calls can race. The `MethodHandle` itself can be shared across calls, yet **the target object and target operation** must satisfy concurrency contracts.

Likewise, binding a database `Connection` or stateful service into a handle does not make it thread-safe; do not share a bound connection across threads when driver or ownership rules forbid it.

### 8.4. A bound value can be a secret/capability

If you bind a token, privileged service, file handle, or object authorized for sensitive operations, the new handle **holds that reference**. Any code holding the handle can execute the target operation within the interface exposed by the handle. Never publish sensitive handles to untrusted code. When debugging, avoid logging `toString()` of bound objects containing secrets.

## 9. Practical Cases Where `bindTo` Is Useful

### 9.1. Creating a callable with a pre-bound receiver

An adapter can bind an instance target and let callers supply only the remaining arguments, e.g., turning `service.process(Input)` into `(Input)Result`. This resembles **partial application** and closures/lambdas:

~~~java
MethodHandle process = lookup.findVirtual(
        Service.class, "process",
        MethodType.methodType(Result.class, Input.class));
MethodHandle forService = process.bindTo(service);
~~~

This is an **illustrative code pattern**, where `Service`, `Result`, `Input`, and `service` are application-defined. `forService.type()` will be `(Input)Result` if the lookup succeeds. Do not use it to bypass service lifetime, security, or ownership constraints.

### 9.2. Creating handlers with static configuration

With `static String format(String prefix, int code)`, `formatHandle.bindTo("ERR-")` produces a callable accepting just `int`. To also fix a specific `int`, use `insertArguments` as shown in Section 5.

This is a useful pattern in dynamic dispatch, generated adapters, method-handle pipelines, or libraries storing typed method references.

### 9.3. Composing with other adapters

`MethodHandles` provides combinators such as `filterArguments`, `filterReturnValue`, `asType`, `permuteArguments`, `dropArguments`, and `insertArguments`. You can assemble clearly typed pipelines with them:

~~~text
Original MethodHandle
   |
   +-- bindTo(receiver) ----> removes leading reference param
   |
   +-- insertArguments(...) -> removes param at chosen position
   |
   +-- asType(...) ---------> changes signature via allowed conversions
   |
   +-- invokeExact(...) ----> caller type matches current handle type
~~~

This is a **conceptual diagram**, not advice to apply unnecessary transformations everywhere. Each step enforces rules on types, counts, returns, and exceptions. Print `handle.type()` after each adapter to prevent hard-to-debug chains.

### 9.4. When lambdas or method references are more readable

To bind a simple receiver in application code, often:

~~~java
java.util.function.IntFunction<String> operation = n -> label("ORD-", n);
~~~

is clearer than looking up a `MethodHandle`, especially when the target and method name are known at compile time. `bindTo` is most useful when an API genuinely manipulates **`MethodHandle` values and dynamic composition**. Do not force every callback into a method handle assuming it is automatically faster than a lambda.

## 10. Complete Java 21 Program: Verifying Receiver and Parameter Binding

The following program has no dependencies outside the JDK, accesses no network or external files, and prints **deterministic** output. It demonstrates:

1. `findVirtual(String.substring)` with a leading receiver; binding `"abcdef"` and verifying the signature change.
2. Original handle retains its type/behavior after `bindTo`.
3. `findStatic(label)` and binding the `prefix` parameter.
4. Chaining two `bindTo` calls for two consecutive reference parameters.
5. `insertArguments` fixing a leading primitive, a nonleading primitive, and a trailing `String` parameter.
6. Verifying `IllegalArgumentException` on leading primitive or zero-parameter handle.
7. Verifying `ClassCastException` when the value cannot be cast to the leading reference type.
8. Binding `null` for a static reference argument; binding `null` for a receiver throws `NullPointerException` only upon invocation.
9. Binding a mutable `StringBuilder` and invoking multiple times to observe mutations on the same object.
10. Verifying `WrongMethodTypeException` when an `invokeExact` call site expects `Object` instead of `String`.

### 10.1. Compilable and runnable Java file

Create `src/main/java/demo/BindToExample.java`:

~~~java
package demo;

import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class BindToExample {
    private BindToExample() {}

    private static String label(String prefix, int number) {
        return prefix + number;
    }

    private static String triple(String left, String middle, String right) {
        return left + "|" + middle + "|" + right;
    }

    private static String withSuffix(int number, String suffix) {
        return number + suffix;
    }

    private static String nullable(String text) {
        return text == null ? "(null)" : text;
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle substring = lookup.findVirtual(
                String.class, "substring",
                MethodType.methodType(String.class, int.class, int.class));
        MethodHandle boundSubstring = substring.bindTo("abcdef");
        System.out.println("lookup-substring-type=" + substring.type());
        System.out.println("bound-substring-type=" + boundSubstring.type());
        System.out.println("substring=" +
                (String) boundSubstring.invokeExact(1, 4));
        System.out.println("original-still-works=" +
                (String) substring.invokeExact("abcdef", 2, 5));

        MethodHandle staticLabel = lookup.findStatic(
                BindToExample.class, "label",
                MethodType.methodType(String.class, String.class, int.class));
        MethodHandle boundPrefix = staticLabel.bindTo("ORD-");
        System.out.println("static-original-type=" + staticLabel.type());
        System.out.println("static-bound-type=" + boundPrefix.type());
        System.out.println("static-label=" +
                (String) boundPrefix.invokeExact(7));

        MethodHandle allReferences = lookup.findStatic(
                BindToExample.class, "triple",
                MethodType.methodType(String.class,
                        String.class, String.class, String.class));
        MethodHandle twiceBound = allReferences.bindTo("left").bindTo("middle");
        System.out.println("chain-type=" + twiceBound.type());
        System.out.println("chain=" +
                (String) twiceBound.invokeExact("right"));

        MethodHandle primitiveFirst =
                MethodHandles.insertArguments(boundPrefix, 0, 7);
        System.out.println("insert-leading-primitive=" +
                (String) primitiveFirst.invokeExact());

        MethodHandle primitiveAtOne =
                MethodHandles.insertArguments(staticLabel, 1, 7);
        System.out.println("insert-nonleading-primitive=" +
                (String) primitiveAtOne.invokeExact("X-"));

        MethodHandle suffixHandle = lookup.findStatic(
                BindToExample.class, "withSuffix",
                MethodType.methodType(String.class, int.class, String.class));
        MethodHandle fixedSuffix =
                MethodHandles.insertArguments(suffixHandle, 1, "!");
        System.out.println("insert-last-reference=" +
                (String) fixedSuffix.invokeExact(9));

        boolean primitiveRejected = false;
        try {
            boundPrefix.bindTo(Integer.valueOf(7));
        } catch (IllegalArgumentException expected) {
            primitiveRejected = true;
        }
        System.out.println("bad-primitive-iae=" + primitiveRejected);

        boolean wrongClassRejected = false;
        try {
            staticLabel.bindTo(new Object());
        } catch (ClassCastException expected) {
            wrongClassRejected = true;
        }
        System.out.println("bad-reference-cce=" + wrongClassRejected);

        boolean noLeadingParameterRejected = false;
        try {
            MethodHandles.constant(String.class, "fixed").bindTo("not-used");
        } catch (IllegalArgumentException expected) {
            noLeadingParameterRejected = true;
        }
        System.out.println("zero-arity-iae=" + noLeadingParameterRejected);

        MethodHandle nullableHandle = lookup.findStatic(
                BindToExample.class, "nullable",
                MethodType.methodType(String.class, String.class));
        MethodHandle nullFixed = nullableHandle.bindTo(null);
        System.out.println("nullable-bound=" +
                (String) nullFixed.invokeExact());

        MethodHandle toUpper = lookup.findVirtual(
                String.class, "toUpperCase",
                MethodType.methodType(String.class));
        MethodHandle nullReceiver = toUpper.bindTo(null);
        boolean nullReceiverNpe = false;
        try {
            String ignored = (String) nullReceiver.invokeExact();
        } catch (NullPointerException expected) {
            nullReceiverNpe = true;
        }
        System.out.println("null-receiver-npe=" + nullReceiverNpe);

        StringBuilder builder = new StringBuilder("A");
        MethodHandle append = lookup.findVirtual(
                StringBuilder.class, "append",
                MethodType.methodType(StringBuilder.class, String.class));
        MethodHandle boundAppend = append.bindTo(builder);
        System.out.println("builder-before=" + builder);
        System.out.println("builder-bound-type=" + boundAppend.type());
        StringBuilder returned = (StringBuilder) boundAppend.invokeExact("-B");
        StringBuilder ignored = (StringBuilder) boundAppend.invokeExact("-C");
        System.out.println("builder-after=" + builder);
        System.out.println("builder-same=" + (returned == builder));

        boolean wrongExactType = false;
        try {
            Object value = (Object) boundPrefix.invokeExact(7);
        } catch (WrongMethodTypeException expected) {
            wrongExactType = true;
        }
        System.out.println("invokeExact-wmt=" + wrongExactType);
    }
}
~~~

### 10.2. Compile and run commands

From the directory containing `src`, using JDK 21:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/BindToExample.java
java -cp out demo.BindToExample
~~~

The example uses Java 21, requiring only `java.base`. Expected exceptions are caught into booleans so stdout stays stable without nondeterministic stack traces. `main` declares `throws Throwable` because `MethodHandle.invokeExact` permits targets to throw any `Throwable`; in real applications, catch and handle errors per concrete contracts rather than swallowing all exceptions.

### 10.3. Exact verified stdout

~~~text
lookup-substring-type=(String,int,int)String
bound-substring-type=(int,int)String
substring=bcd
original-still-works=cde
static-original-type=(String,int)String
static-bound-type=(int)String
static-label=ORD-7
chain-type=(String)String
chain=left|middle|right
insert-leading-primitive=ORD-7
insert-nonleading-primitive=X-7
insert-last-reference=9!
bad-primitive-iae=true
bad-reference-cce=true
zero-arity-iae=true
nullable-bound=(null)
null-receiver-npe=true
builder-before=A
builder-bound-type=(String)StringBuilder
builder-after=A-B-C
builder-same=true
invokeExact-wmt=true
~~~

### 10.4. Meaning of each output group

| Output | What is verified |
| --- | --- |
| `lookup-substring-type=(String,int,int)String` | Instance receiver appears first in `findVirtual` handle signature |
| `bound-substring-type=(int,int)String` | `bindTo("abcdef")` removes exactly one leading reference param |
| `substring=bcd` | Bound handle prepends the receiver and executes substring |
| `original-still-works=cde` | Original handle remains unmodified |
| `static-original-type=(String,int)String` | Static handle has no hidden receiver |
| `static-bound-type=(int)String` | Static leading reference `prefix` can also be bound |
| `static-label=ORD-7` | Prefix value is bound accurately |
| `chain-type=(String)String` | Two consecutive `bindTo` calls drop two leading references |
| `chain=left\|middle\|right` | Remaining parameters preserve order |
| `insert-leading-primitive=ORD-7` | `insertArguments` binds `int` |
| `insert-nonleading-primitive=X-7` | `insertArguments` binds at position 1 |
| `insert-last-reference=9!` | `insertArguments` binds a nonleading `String` |
| `bad-primitive-iae=true` | `bindTo` rejects a leading primitive |
| `bad-reference-cce=true` | Binding a value of the wrong reference type throws cast error |
| `zero-arity-iae=true` | No parameter available to bind |
| `nullable-bound=(null)` | `null` can be bound as a static reference argument |
| `null-receiver-npe=true` | `null` receiver can be bound, yet method invocation fails |
| `builder-before=A` / `builder-after=A-B-C` | Same mutable receiver is reused across invocations |
| `builder-same=true` | `StringBuilder.append` returns the same receiver |
| `invokeExact-wmt=true` | Call-site return type mismatches the handle |

### 10.5. Why is this program reliable for testing?

- No randomness, network, database, clock, or concurrent scheduling.
- `MethodHandle.type()` is formatted deterministically by the JDK without depending on object identity.
- `String.substring`, static methods, and `StringBuilder.append` have deterministic output.
- Exceptions are caught by **exact type** per `bindTo` and `invokeExact` contracts.
- `invokeExact` compiles with matching static argument and return types in all success cases.
- Java code inside `~~~java` is a complete program; snippets in earlier sections are clearly marked as illustrative.

## 11. Common Design Scenarios

### 11.1. Should you bind a singleton service?

Only if the service is meant to be long-lived and thread-safe under its business contract. If a singleton handle holds a receiver with unsynchronized mutable state, multiple callers sharing that handle can race. Handle immutability **does not protect** the bound object.

### 11.2. Should you bind a request context?

Watch object lifetimes: if a bound handle is stored in a cache outliving the request, the request context remains retained in memory. If the request holds user secrets, never inadvertently pass the handle to untrusted code. Use clear scoping, cleanup/eviction, and ownership.

### 11.3. Should you use `bindTo` purely for performance?

Uncertain. `MethodHandle` can be well optimized by the JVM when call sites are stable, yet gains depend on JIT warm-up, type shapes, target inlining, and usage patterns. Compare against direct calls, lambdas, method references, and reflection using proper benchmarks; never assume `bindTo` is always faster.

### 11.4. Should you cache bound handles?

If the receiver/configuration is fixed and invoked frequently, caching can save adapter-construction overhead. However, cache keys, invalidation, and memory retention must be right. Never cache a fresh bound handle per request ID or per customer object unboundedly.

### 11.5. Does `bindTo` guarantee null safety?

No. `null` can be bound to a reference parameter, yet the target may subsequently dereference or validate it and throw `NullPointerException`/`IllegalArgumentException`. Account for the target API's nullability, not just adapter creation.

### 11.6. Should you check receiver type before binding?

If the receiver's runtime type is incompatible with the leading reference parameter, `bindTo` throws `ClassCastException`. For untrusted data or adapter generators, verifying `target.type().parameterCount()>0` and that `parameterType(0)` is a reference before binding improves error reporting. Still, pre-checks do not replace error handling because dynamic targets/types can vary across other adapter steps.

### 11.7. Binding a receiver and locking in multi-threaded programs

If a method requires locks or synchronization, it still requires them when invoked through a bound handle. `bindTo` **creates no critical section**. Never treat a `MethodHandle` as a lock or assume an immutable adapter makes all methods called through it thread-safe.

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `bindTo` binds any argument | False; only leading reference | Use `insertArguments` for other positions/primitives |
| Assuming `bindTo(Integer)` binds a leading `int` | `IllegalArgumentException` | `insertArguments(handle,0,7)` |
| Binding a reference of the wrong runtime type | `ClassCastException` | Check `type().parameterType(0)` and value |
| Binding a handle of type `()R` | `IllegalArgumentException` | No parameters left to bind |
| Assuming binding `null` always throws immediately | Null references can be bound | Distinguish bind-time from invoke-time |
| Binding `null` receiver and invoking virtual method | `NullPointerException` at invoke | Validate receiver before binding |
| Calling old handle with new signature | `WrongMethodTypeException` | Use matching original/bound handle and `type()` |
| Calling `invokeExact` and assigning return to `Object` | Can violate exact return type | Cast to exact `String` or adapt type |
| Assuming `bindTo` mutates original handle | Original keeps its type/behavior | Store the new bound handle in a variable |
| Assuming immutable handle means immutable receiver | Mutable receiver still changes | Enforce ownership/thread-safety separately |
| Storing bound request context in unbounded static cache | Retains objects too long | Implement clear cache lifecycle/eviction |
| Sharing bound `StringBuilder` across threads | Races on mutable object | Use thread confinement or synchronization |
| Binding privileged object and publishing handle | Leaks target capability | Keep capability private, restrict sharing |
| Using `findVirtual` for a static method | Wrong lookup kind | `findStatic` for static, `findVirtual` for instance |
| Ignoring `Lookup` Java access control | Invalid lookup / exception | Use a Lookup with valid privileges |
| Expecting `bindTo` to execute the method | No target side effects at bind time | Must invoke the new handle |
| Using `bindTo` to "snapshot" a mutable object | Does not clone the object | Copy state explicitly if a snapshot is needed |
| Optimizing without benchmarks | Harder-to-read code, uncertain gains | Benchmark on realistic workloads |

## 13. Exercises with Solutions

**Q1.** What handle type does `findVirtual(String.substring(int,int))` return?  
**Answer:** `(String,int,int)String`, with the `String` receiver first.

**Q2.** What type remains after `bindTo("abcdef")`?  
**Answer:** `(int,int)String`.

**Q3.** What does `bound.invokeExact(1,4)` return on `"abcdef"`?  
**Answer:** `"bcd"` when using the exact return type `String` at the call site.

**Q4.** Does `bindTo` invoke the target method immediately?  
**Answer:** No. It creates an adapter; the target is invoked only upon handle invocation.

**Q5.** Does binding alter the old handle?  
**Answer:** No. The original handle is immutable and keeps its type.

**Q6.** Is `bindTo` usable only for instance receivers?  
**Answer:** No. A static method with a leading reference parameter can also be bound.

**Q7.** Binding `"ORD-"` on `(String,int)String` produces what type?  
**Answer:** `(int)String`.

**Q8.** Can you chain `bindTo(Integer.valueOf(7))` on `(int)String`?  
**Answer:** No; `IllegalArgumentException` due to leading primitive.

**Q9.** To fix `int` 7, what should you use?  
**Answer:** `MethodHandles.insertArguments(handle,0,7)` if `int` is at index 0; if at index 1, use `pos=1`.

**Q10.** Static handle `(int,String)String` needs `String` bound at index 1?  
**Answer:** `insertArguments(handle,1,"!")`.

**Q11.** Can `bindTo` be chained?  
**Answer:** Yes, whenever the remaining leading parameter at each step is a reference.

**Q12.** Wrong reference type at bind time throws what?  
**Answer:** `ClassCastException`.

**Q13.** Calling `bindTo` on a zero-parameter handle?  
**Answer:** `IllegalArgumentException`.

**Q14.** Can `null` be bound to a static method taking `String`?  
**Answer:** Yes. The target handles `null` when invoked.

**Q15.** When does binding `null` as receiver of `String.toUpperCase` fail?  
**Answer:** NPE at invocation time due to the null receiver, not necessarily at bind time.

**Q16.** Why can `Object x = (Object) handle.invokeExact(7)` fail even when target returns `String`?  
**Answer:** The call site requests return type `Object`, while the handle type strictly returns `String`; throws `WrongMethodTypeException`.

**Q17.** Does `bindTo` copy a `StringBuilder` receiver?  
**Answer:** No, it retains a reference to the same builder.

**Q18.** Is a bound handle to a mutable receiver automatically thread-safe?  
**Answer:** No. Thread safety depends on the target/receiver, not `bindTo`.

**Q19.** Is there a memory risk when caching bound handles?  
**Answer:** Yes. Adapters can keep references to receiver/config objects alive longer than intended.

**Q20.** Does `bindTo` bypass access checks on private methods?  
**Answer:** No. `Lookup` must have sufficient privileges to create the handle; avoid leaking sensitive handles.

**Q21.** Does `bindTo` change the method's return type?  
**Answer:** No. It only drops the leading reference parameter, preserving the return type.

**Q22.** Does `insertArguments` mutate the original target?  
**Answer:** No. It returns a new adapter, just like `bindTo`.

**Q23.** Should you pick a lambda or a bound `MethodHandle` for simple callbacks?  
**Answer:** Prefer the clearer solution; `MethodHandle` fits when dynamic handles or typed combinators are needed, not because it is automatically faster.

**Q24.** Is parsing `MethodHandle.toString()` automatically to inspect types recommended?  
**Answer:** No. Use `type()`/`MethodType.parameterType` rather than parsing debug strings.

## 14. Checklist Before Using `bindTo`

- [ ] Confirm the correct `MethodHandle` was obtained from an appropriate `Lookup`.
- [ ] Know whether the original handle is static or instance; instance receivers appear in `MethodType`.
- [ ] Print/check `handle.type()` when building adapters dynamically.
- [ ] Use `bindTo` only when the leading parameter is a **reference**.
- [ ] The bound value must be convertible/castable to the reference parameter type.
- [ ] When needing to bind a primitive or non-zero-index param, use `insertArguments`.
- [ ] Do not assume `bindTo(Object)` unboxes a leading primitive.
- [ ] Do not call `bindTo` on a zero-arity handle.
- [ ] Distinguish bind-time `IllegalArgumentException`/`ClassCastException` from invoke-time failures.
- [ ] For nullable receivers/arguments, account for potential NPEs in the target.
- [ ] Know the exact type after each bind; the original target does not change.
- [ ] `invokeExact` must match static argument and return types.
- [ ] If using `invoke`/`asType`, understand conversions and limits.
- [ ] Do not catch `Throwable` broadly and swallow business errors in production.
- [ ] Chain `bindTo` across multiple references only while a leading reference remains after each step.
- [ ] For mutable objects, do not treat binding as copying or freezing.
- [ ] If sharing bound handles across threads, ensure target thread safety.
- [ ] Manage lifetimes/caches to avoid retaining references unintentionally.
- [ ] Never expose handles bound to privileged receivers or secrets to untrusted code.
- [ ] `Lookup` must obey Java visibility/module access; never use JDK-internal hacks.
- [ ] Avoid turning simple lambdas into method handles without a dynamic dispatch need.
- [ ] Verify stdout and exceptions on Java 17+/21 before integrating into pipelines.
- [ ] Rely only on supported public APIs, not legacy guidance.

## 15. Official Current Documentation

- [Oracle Java SE 21 — MethodHandle](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodHandle.html): `bindTo(Object)`, `invoke`, `invokeExact`, `type()`, exception rules, immutable adapters.
- [Oracle Java SE 21 — MethodHandles](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodHandles.html): `lookup()`, `insertArguments`, `filterArguments`, `permuteArguments`, `dropArguments`, and adapters.
- [Oracle Java SE 21 — MethodHandles.Lookup](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html): `findVirtual`, `findStatic`, access checks, and capabilities.
- [Oracle Java SE 21 — MethodType](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/MethodType.html): typed descriptors, parameter/return types, and `methodType` factory.
- [Oracle Java SE 21 — WrongMethodTypeException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/invoke/WrongMethodTypeException.html): mismatch errors at method-handle call sites.
- [Oracle Java SE 21 — String](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/String.html): `substring` and `toUpperCase` used in the demo.
- [Oracle Java SE 21 — StringBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/StringBuilder.html): mutable receiver and `append(String)`.

**Conclusion:** `MethodHandle.bindTo(Object)` is **partial application for a leading reference argument**, often an instance method's receiver, though equally applicable to a static method's first parameter. It creates an immutable adapter, drops one parameter, and preserves the target and return type. **Do not use `bindTo` for primitives or nonleading parameters**: use `MethodHandles.insertArguments` instead. Always check `MethodType` when calling `invokeExact`, separate bind-time errors from invoke-time errors, manage the lifetime and thread safety of bound objects, and stick to currently supported Java APIs.
