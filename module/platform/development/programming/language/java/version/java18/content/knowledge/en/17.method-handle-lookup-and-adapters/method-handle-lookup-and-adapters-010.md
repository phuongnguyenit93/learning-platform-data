# `bindTo()` and `insertArguments()`: Fixing Receivers or Parameters by Exact Position and Type

## 1. Goal: Fixing Arguments Without Breaking MethodHandle Signatures

In module **JAVA_VERSION_JAVA18**, the **Lookup and Adapters** chapter teaches how to create, transform, and invoke `MethodHandle` instances on modern JDKs. This lesson focuses on two widely used adapters:

- `MethodHandle.bindTo(Object value)`: binds the **first reference parameter** of a method handle.
- `MethodHandles.insertArguments(MethodHandle target, int pos, Object... values)`: binds one or more **consecutive parameters starting at the specified position**, including primitive parameters when values are compatible.

A core mental model:

> An adapter creates a **new method handle** with certain arguments pre-stored. When invoking the new handle, the caller supplies only the **unbound** arguments.

This lesson belongs to the chapter on lookups and adapters, not optimization tricks tied to a single JDK implementation version. In Java 18 and modern JDKs, reading `MethodType` accurately before and after adaptation is a far more important contract than speculating about nanosecond costs.

After this lesson, you will be able to:

1. Read a handle's signature via `type()`, distinguishing an instance method's receiver from business parameters.
2. Use `bindTo` to bind a receiver, while understanding it can also bind a **non-receiver leading parameter** if it has a reference type.
3. Use `insertArguments` with the right `pos`, count, and types of bound values.
4. Recompute parameter indices after each binding step, avoiding binding the wrong parameter.
5. Call `invokeExact` with the exact signature; recognize type errors and constraints involving primitives, arrays, varargs, and `null`.
6. Design tests proving output values, `MethodType`, and independence between the original handle and adapted handles.

## 2. MethodType Is Every Handle's Contract

### 2.1. Instance Methods Have an Explicit Receiver in MethodHandle

Suppose:

```java
public final class Formatter {
    public String render(int times, String word) {
        return word.repeat(times);
    }
}
```

Using a lookup:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle render = lookup.findVirtual(
        Formatter.class,
        "render",
        MethodType.methodType(String.class, int.class, String.class));
```

The `MethodType` passed to `findVirtual` describes **the parameters declared on the Java method**, excluding the receiver. Yet the returned handle has type:

```text
(Formatter, int, String)String
    ^         ^      ^       ^
    |         |      |       |
 receiver   times   word   return type
```

In a `MethodHandle` obtained via `findVirtual`, the receiver is **the handle's first parameter**. When invoking an unbound handle, you must pass the receiver explicitly:

```java
Formatter f = new Formatter();
String result = (String) render.invokeExact(f, 2, "ab"); // "abab"
```

This differs from ordinary Java syntax `f.render(2, "ab")`, where the receiver sits before the dot and does not appear in the method's parameter list.

### 2.2. Static Methods Have No Receiver

Given:

```java
public static String label(String marker, int n, String value) {
    return marker + ":" + n + ":" + value;
}
```

The handle created by:

```java
MethodHandle label = lookup.findStatic(
        Example.class, "label",
        MethodType.methodType(
                String.class, String.class, int.class, String.class));
```

has type:

```text
(String, int, String)String
  pos0    pos1   pos2      return
```

Here position `0` is the business parameter `marker`, **not a receiver**. `bindTo("X")` can still fix position `0` of this handle because it has a reference type. Thus `bindTo` should not be described as "always binds the receiver"; more accurately, it "binds the **first** reference argument."

### 2.3. Inspect the Actual Signature Before Adapting

```java
MethodType before = render.type();
System.out.println(before);             // (Formatter,int,String)String
System.out.println(before.parameterCount());  // 3
System.out.println(before.parameterType(0));  // class Formatter
System.out.println(before.returnType());      // class java.lang.String
```

`MethodType` is immutable. An adapter creates a new handle with a new `MethodType`; the original handle's `render.type()` is not mutated.

Whenever logic depends on index `pos`, always verify `target.type().parameterType(pos)` against the expected type. Indices are **zero-based on the handle currently being adapted**, not the parameter order of the original Java method or the argument order you passed in a normal Java call.

## 3. bindTo(): Fixing the First Reference Parameter

### 3.1. Typical Example: Binding an Instance Method's Receiver

```java
Formatter receiver = new Formatter();

MethodHandle original = lookup.findVirtual(
        Formatter.class, "render",
        MethodType.methodType(String.class, int.class, String.class));

MethodHandle boundReceiver = original.bindTo(receiver);
```

Before and after types:

```text
original      : (Formatter, int, String)String
boundReceiver : (           int, String)String
```

The caller no longer passes the receiver:

```java
String text = (String) boundReceiver.invokeExact(3, "ha");
// "hahaha"
```

`boundReceiver` holds a **reference to the receiver object**. It does not copy the object; if the receiver has mutable state, later invocations can observe mutated state. When keeping bound receivers in long-lived caches, watch out for retaining objects and class loaders longer than needed.

### 3.2. No Overload Resolution or Changing the Target Method

`bindTo(receiver)` does not call `findVirtual` again. It does not inspect the receiver's runtime type to select a different overload. It simply wraps the already-selected handle and binds the first argument.

If the selected method is `render(int, String)`, binding the receiver keeps that exact method. Runtime override dispatch on virtual methods still obeys JVM virtual invocation semantics; binding does not turn it into a fresh static call to an arbitrary implementation.

### 3.3. First Parameter as Reference Type — Not Necessarily a Receiver

```java
MethodHandle label = lookup.findStatic(
        Example.class, "label",
        MethodType.methodType(
                String.class, String.class, int.class, String.class));

// MethodHandle label: (String,int,String)String
MethodHandle marked = label.bindTo("TAG");

// MethodHandle marked: (int,String)String
String output = (String) marked.invokeExact(7, "ok");
// "TAG:7:ok"
```

`bindTo` can bind the `String marker` parameter of a static method because the first parameter has a reference type. There is **no receiver** in this example.

### 3.4. Cannot Bind a Leading Primitive Parameter With bindTo

Suppose `add(int, int)` has handle type `(int,int)int`:

```java
MethodHandle add = lookup.findStatic(
        Example.class, "add",
        MethodType.methodType(int.class, int.class, int.class));

// Do not use:
add.bindTo(Integer.valueOf(5)); // IllegalArgumentException
```

`bindTo(Object)` is strictly for a **leading reference parameter**. It does not auto-unbox to bind a leading primitive parameter. The appropriate approach here is `MethodHandles.insertArguments(add, 0, Integer.valueOf(5))`.

### 3.5. bindTo(null): Valid Reference vs. Receiver Requirements

For a handle with a leading reference parameter, `null` can be bound to that parameter. That does **not** guarantee invocation will succeed:

- If the parameter represents nullable data and the method handles `null`, invocation can succeed.
- If the parameter is the receiver of an instance method, invoking the method with a `null` receiver normally throws `NullPointerException` at execution time.

Therefore, separate **binding a valid reference type** from **whether the bound method can execute successfully**. If an API forbids null receivers, calling `Objects.requireNonNull(receiver)` before binding surfaces errors right at handle creation.

## 4. insertArguments(): Binding by Position and Type

### 4.1. Adapter Signature

```java
MethodHandle partial = MethodHandles.insertArguments(
        target, pos, value0, value1 /*, ... */);
```

Where:

- `target` is the handle under consideration, **not necessarily the original handle**.
- `pos` is the **first parameter position to bind**, zero-based on `target.type()`.
- `values` are the values bound into **consecutive** positions `pos`, `pos + 1`, ...
- The new handle drops the bound positions from its parameter list. **The relative order of remaining parameters is preserved.**

Example:

```text
target: (Formatter, int, String)String
index:       0       1     2

insertArguments(target, 1, 3)
             binds times=3
result: (Formatter, String)String
index:        0       1
```

Here index `1` of the new handle is the `String` parameter, no longer `int` as on the old handle.

### 4.2. Binding a Primitive at Any Position

```java
MethodHandle repeatThree = MethodHandles.insertArguments(
        original, 1, Integer.valueOf(3));

// repeatThree: (Formatter,String)String
String text = (String) repeatThree.invokeExact(receiver, "ha");
// "hahaha"
```

`insertArguments` supports primitive binding via compatible boxed values, following the conversions accepted by the API. To keep code easy to verify, pass the wrapper **matching** the exact primitive type being bound—for example `Integer.valueOf(3)` for `int`, `Long.valueOf(3L)` for `long`—rather than relying on implicit conversion from another wrapper.

### 4.3. Binding Both the Receiver and the Next Parameter

```java
MethodHandle fixedTwo = MethodHandles.insertArguments(
        original, 0, receiver, Integer.valueOf(2));

// fixedTwo: (String)String
String result = (String) fixedTwo.invokeExact("ab");
// "abab"
```

`receiver` and `Integer.valueOf(2)` are bound to two **adjacent** parameters at indices `0` and `1`. When binding non-adjacent positions, chain multiple adapters while recalculating indices at each step.

### 4.4. Binding a Non-Leading Parameter

```java
MethodHandle fixedWord = MethodHandles.insertArguments(
        original, 2, "ha");

// fixedWord: (Formatter,int)String
String result = (String) fixedWord.invokeExact(receiver, 3);
// "hahaha"
```

`bindTo("ha")` cannot substitute here because `bindTo` always targets **the first parameter**. `insertArguments` is the natural choice when you know the parameter position to fix.

### 4.5. Position and Value-Count Bounds

For a target with `N` parameters and `K` values to bind, the valid range must satisfy:

```text
0 <= pos
pos + K <= N
```

For example, on a three-parameter handle, binding two values at `pos = 2` exceeds the parameter list; `insertArguments` throws `IllegalArgumentException`. When a value's type is incompatible with the formal parameter at that position, adapter creation likewise fails instead of silently selecting another overload.

In source code calling `MethodHandles.insertArguments`, the `Object...` parameter `values` is merely Java's mechanism for passing the list of bound values; it **does not alter** the target's `MethodType` or the definition of "consecutive parameters."

## 5. Complete Program: Binding Receiver, Primitives, Multiple Parameters, and Arrays

Save the following program as `BoundArgumentsLab.java` in UTF-8. This example runs on JDK 18 or newer using only standard `java.lang.invoke` APIs and no external libraries.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public final class BoundArgumentsLab {
    public static final class Formatter {
        private final String prefix;

        public Formatter(String prefix) {
            this.prefix = prefix;
        }

        public String render(int count, String word) {
            return prefix + word.repeat(count);
        }
    }

    public static String label(String marker, int n, String text) {
        return marker + ":" + n + ":" + text;
    }

    public static int add(int left, int right) {
        return left + right;
    }

    public static String nullable(String value) {
        return value == null ? "NULL" : "VALUE:" + value;
    }

    public static String join(String heading, String... parts) {
        return heading + ":" + String.join(",", parts);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        Formatter receiver = new Formatter(">");

        // 1. findVirtual returns a handle with receiver at position 0.
        MethodHandle render = lookup.findVirtual(
                Formatter.class,
                "render",
                MethodType.methodType(
                        String.class, int.class, String.class));

        requireType(render, MethodType.methodType(
                String.class, Formatter.class, int.class, String.class));

        // 2. bindTo fixes the receiver.
        MethodHandle boundReceiver = render.bindTo(receiver);
        requireType(boundReceiver, MethodType.methodType(
                String.class, int.class, String.class));
        require("BOUND_RECEIVER", ">hahaha",
                (String) boundReceiver.invokeExact(3, "ha"));

        // 3. insertArguments at pos=0 fixes the same receiver.
        MethodHandle viaInsert = MethodHandles.insertArguments(
                render, 0, receiver);
        requireType(viaInsert, MethodType.methodType(
                String.class, int.class, String.class));
        require("INSERT_RECEIVER", ">abab",
                (String) viaInsert.invokeExact(2, "ab"));

        // 4. Fix primitive parameter count at position 1 of render.
        MethodHandle fixedCount = MethodHandles.insertArguments(
                render, 1, Integer.valueOf(2));
        requireType(fixedCount, MethodType.methodType(
                String.class, Formatter.class, String.class));
        require("INSERT_PRIMITIVE", ">xyxy",
                (String) fixedCount.invokeExact(receiver, "xy"));

        // 5. Fix final parameter word at position 2.
        MethodHandle fixedWord = MethodHandles.insertArguments(
                render, 2, "z");
        requireType(fixedWord, MethodType.methodType(
                String.class, Formatter.class, int.class));
        require("INSERT_LAST", ">zzz",
                (String) fixedWord.invokeExact(receiver, 3));

        // 6. Fix two consecutive positions: receiver + count.
        MethodHandle fixedTwo = MethodHandles.insertArguments(
                render, 0, receiver, Integer.valueOf(2));
        requireType(fixedTwo, MethodType.methodType(
                String.class, String.class));
        require("INSERT_TWO", ">mm",
                (String) fixedTwo.invokeExact("m"));

        // 7. Fix all positions: new handle takes no parameters.
        MethodHandle fixedAll = MethodHandles.insertArguments(
                render, 0, receiver, Integer.valueOf(3), "q");
        requireType(fixedAll, MethodType.methodType(String.class));
        require("INSERT_ALL", ">qqq",
                (String) fixedAll.invokeExact());

        // 8. Step-by-step binding: indices of the new handle have shifted.
        MethodHandle firstStep = render.bindTo(receiver);
        // firstStep: (int,String)String, count is now pos 0.
        MethodHandle secondStep = MethodHandles.insertArguments(
                firstStep, 0, Integer.valueOf(2));
        requireType(secondStep, MethodType.methodType(
                String.class, String.class));
        require("CHAINED", ">hehe",
                (String) secondStep.invokeExact("he"));

        // 9. Static method: bindTo binds the first reference parameter,
        //    not a receiver.
        MethodHandle label = lookup.findStatic(
                BoundArgumentsLab.class,
                "label",
                MethodType.methodType(
                        String.class, String.class, int.class, String.class));

        MethodHandle marked = label.bindTo("TAG");
        requireType(marked, MethodType.methodType(
                String.class, int.class, String.class));
        require("STATIC_BIND", "TAG:7:ok",
                (String) marked.invokeExact(7, "ok"));

        MethodHandle fixedMiddle = MethodHandles.insertArguments(
                label, 1, Integer.valueOf(9));
        requireType(fixedMiddle, MethodType.methodType(
                String.class, String.class, String.class));
        require("STATIC_MIDDLE", "T:9:yes",
                (String) fixedMiddle.invokeExact("T", "yes"));

        // 10. With a leading primitive, bindTo is rejected.
        MethodHandle add = lookup.findStatic(
                BoundArgumentsLab.class,
                "add",
                MethodType.methodType(int.class, int.class, int.class));

        try {
            add.bindTo(Integer.valueOf(5));
            throw new AssertionError("bindTo must not accept primitive");
        } catch (IllegalArgumentException expected) {
            System.out.println("PRIMITIVE_BIND_TO=REJECTED_AS_EXPECTED");
        }

        MethodHandle addFive = MethodHandles.insertArguments(
                add, 0, Integer.valueOf(5));
        requireType(addFive, MethodType.methodType(int.class, int.class));
        int sum = (int) addFive.invokeExact(7);
        if (sum != 12) {
            throw new AssertionError("Expected 12 but got " + sum);
        }
        System.out.println("PRIMITIVE_INSERT=PASS");

        // 11. null can only be bound into a reference parameter.
        MethodHandle nullable = lookup.findStatic(
                BoundArgumentsLab.class,
                "nullable",
                MethodType.methodType(String.class, String.class));
        MethodHandle fixedNull = nullable.bindTo(null);
        requireType(fixedNull, MethodType.methodType(String.class));
        require("NULL_REFERENCE", "NULL",
                (String) fixedNull.invokeExact());

        // 12. Varargs on target method is still String[] in MethodType.
        MethodHandle join = lookup.findStatic(
                BoundArgumentsLab.class,
                "join",
                MethodType.methodType(
                        String.class, String.class, String[].class));

        // Fix the array as a single argument.
        MethodHandle joined = MethodHandles.insertArguments(
                join.asFixedArity(),
                1,
                (Object) new String[] {"a", "b"});
        requireType(joined, MethodType.methodType(
                String.class, String.class));
        require("ARRAY_ARGUMENT", "H:a,b",
                (String) joined.invokeExact("H"));

        // 13. Wrong invokeExact call-site type -> WrongMethodTypeException.
        Object genericWord = "ha";
        try {
            String result = (String) boundReceiver.invokeExact(
                    2, genericWord);
            throw new AssertionError("invokeExact must not auto-cast Object");
        } catch (WrongMethodTypeException expected) {
            System.out.println("INVOKE_EXACT_TYPE=REJECTED_AS_EXPECTED");
        }

        // 14. Out-of-range index -> IllegalArgumentException.
        try {
            MethodHandles.insertArguments(render, 3, "unused");
            throw new AssertionError("pos + K exceeds parameterCount");
        } catch (IllegalArgumentException expected) {
            System.out.println("BAD_POSITION=REJECTED_AS_EXPECTED");
        }

        // Original handle retains its signature and remains usable.
        requireType(render, MethodType.methodType(
                String.class, Formatter.class, int.class, String.class));
        require("ORIGINAL_UNCHANGED", ">aa",
                (String) render.invokeExact(receiver, 2, "a"));

        System.out.println("ALL_BOUND_ARGUMENT_CHECKS=PASS");
    }

    private static void requireType(
            MethodHandle handle, MethodType expected) {
        MethodType actual = handle.type();
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected type " + expected + ", got " + actual);
        }
    }

    private static void require(
            String label, String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    label + ": expected=" + expected + ", actual=" + actual);
        }
        System.out.println(label + "=PASS");
    }
}
```

### 5.1. Compile and Run

```bash
javac -encoding UTF-8 BoundArgumentsLab.java
java BoundArgumentsLab
```

This is pure Java requiring no preview flags or modules beyond `java.base`. `String.repeat` has existed since Java 11; `MethodHandle.bindTo`, `MethodHandles.insertArguments`, and `invokeExact` remain supported APIs on modern JDKs.

Expected main check output lines:

```text
BOUND_RECEIVER=PASS
INSERT_RECEIVER=PASS
INSERT_PRIMITIVE=PASS
INSERT_LAST=PASS
INSERT_TWO=PASS
INSERT_ALL=PASS
CHAINED=PASS
STATIC_BIND=PASS
STATIC_MIDDLE=PASS
PRIMITIVE_BIND_TO=REJECTED_AS_EXPECTED
PRIMITIVE_INSERT=PASS
NULL_REFERENCE=PASS
ARRAY_ARGUMENT=PASS
INVOKE_EXACT_TYPE=REJECTED_AS_EXPECTED
BAD_POSITION=REJECTED_AS_EXPECTED
ORIGINAL_UNCHANGED=PASS
ALL_BOUND_ARGUMENT_CHECKS=PASS
```

If the JVM reports an unexpected failure, inspect `MethodType` at each step first. Do not hastily replace `invokeExact` with `invoke` to mask a type error: the goal is to understand the adapter contract accurately, not coerce an ill-typed call at runtime.

### 5.2. Summary Table of the Program

| Source and Transformation | New Handle Type | Values Caller Must Pass |
| --- | --- | --- |
| Original `render` | `(Formatter,int,String)String` | `receiver, count, word` |
| `render.bindTo(receiver)` | `(int,String)String` | `count, word` |
| `insertArguments(render,0,receiver)` | `(int,String)String` | `count, word` |
| `insertArguments(render,1,2)` | `(Formatter,String)String` | `receiver, word` |
| `insertArguments(render,2,"z")` | `(Formatter,int)String` | `receiver, count` |
| `insertArguments(render,0,receiver,2)` | `(String)String` | `word` |
| `insertArguments(render,0,receiver,3,"q")` | `()String` | no arguments |
| `label.bindTo("TAG")` | `(int,String)String` | `n, text` |
| `insertArguments(add,0,5)` | `(int)int` | one `int` |

Read each row in the exact parameter order of the **source handle**. Two adapters can yield the same resulting type while holding different bound values, so `MethodType` describes only the signature; it does not display every value bound inside an adapter.

## 6. Getting Positions Right Across Chained Adapters

### 6.1. Indices Are Recomputed After Every Step

A common source of bugs is reading indices from the initial signature when working on an already-bound handle.

Start with:

```text
H0 = render
H0.type(): (Formatter, int, String)String
index          0       1     2
```

Bind receiver:

```text
H1 = H0.bindTo(receiver)
H1.type(): (int, String)String
index       0     1
```

Now, to fix `count=3`, you must use position `0`, not position `1` from `H0`:

```java
MethodHandle h1 = render.bindTo(receiver);
MethodHandle h2 = MethodHandles.insertArguments(h1, 0, 3);

// h2.type(): (String)String
String output = (String) h2.invokeExact("ab"); // ">ababab"
```

If you call `insertArguments(h1, 1, 3)`, the adapter attempts to assign `3` to the `String` parameter at position `1`. That is a **bound-value type error**, not an `invokeExact` error. Checking `h1.type()` before building `h2` catches index mistakes right during code review.

### 6.2. Need to Bind Two Non-Adjacent Parameters?

Suppose the initial handle is:

```text
(Formatter, int, String)String
  pos0       pos1  pos2
```

Suppose you want to bind `Formatter receiver` and `String word`, leaving `int count` free. Those two parameters are not adjacent in the original handle, so you cannot pass a single `pos` and two values to `insertArguments` to bind `pos0` + `pos2` while skipping `pos1`.

A clean approach:

```java
MethodHandle h1 = MethodHandles.insertArguments(
        render, 2, "ha");
// h1: (Formatter,int)String

MethodHandle h2 = MethodHandles.insertArguments(
        h1, 0, receiver);
// h2: (int)String

String result = (String) h2.invokeExact(2); // ">haha"
```

In this adapter chain, binding the trailing position first keeps earlier parameter indices unchanged. However, there is no mandatory rule to "always bind from right to left." The real rule is **always compute `pos` against the current handle's type**.

### 6.3. Never Use Negative or Out-of-Bounds Positions

For a handle of type `(Formatter,int,String)String`:

| Call | Valid? | Why |
| --- | --- | --- |
| `insertArguments(render,0,receiver)` | Yes | Binds pos0 |
| `insertArguments(render,1,3)` | Yes | Binds pos1 |
| `insertArguments(render,2,"x")` | Yes | Binds pos2 |
| `insertArguments(render,0,receiver,3)` | Yes | Binds pos0–pos1 |
| `insertArguments(render,2,"x","y")` | No | Binds two slots, yet only one slot remains from pos2 |
| `insertArguments(render,-1,receiver)` | No | Negative index |
| `insertArguments(render,3,"x")` | No | Pos3 does not exist to bind a value |

Do not rely on exceptions to guess positions by trial and error. In library code, derive adapters from known `MethodType` instances and write tests asserting types before and after.

## 7. invokeExact(), invoke(), and Call-Site Types

### 7.1. invokeExact Demands an Exact Static Signature

After binding the receiver:

```text
boundReceiver.type() = (int,String)String
```

Valid invocation:

```java
String answer = (String) boundReceiver.invokeExact(2, "ab");
```

The compiler emits a call site with parameters `(int,String)` and return type `String`. With `invokeExact`, the call-site types must match the handle's `MethodType` **exactly**.

The following call **is not equivalent**:

```java
Object word = "ab";

String answer = (String) boundReceiver.invokeExact(2, word);
// Call site is (int,Object)String, not (int,String)String.
```

Even though `word` holds a `String` at runtime, the variable's **static type** at the call site is `Object`. The call throws `WrongMethodTypeException`. Fix it by supplying the right static type or cast:

```java
String answer = (String) boundReceiver.invokeExact(2, (String) word);
```

Likewise, a handle with a primitive `int` parameter rejects an `Integer` call-site argument in `invokeExact` even though objects can unbox in normal Java code. To satisfy the contract, express `int` explicitly at the call site.

### 7.2. invoke Can Convert Types, Without Altering the Underlying MethodType

`MethodHandle.invoke` supports type adaptation following `MethodHandle` `asType` rules where appropriate. It can be helpful for dynamic adapters, yet should not be used to hide miscalculated positions or types.

If you want a stable converted signature, construct a new handle with `asType` and inspect its `type()`:

```java
MethodHandle target = boundReceiver;  // (int,String)String
MethodType newType = MethodType.methodType(
        Object.class, int.class, Object.class);

MethodHandle adapted = target.asType(newType);
// adapted.type(): (int,Object)Object
```

`asType` and `insertArguments` solve **two different problems**:

- `asType` changes the handle's boundary types via permitted conversions.
- `insertArguments` reduces the parameter count by pre-storing specific values.

Do not confuse them with `MethodHandle.asVarargsCollector` or `asCollector`, which handle array/varargs argument shapes.

### 7.3. bindTo and insertArguments Do Not Replace Lookup Access Checks

`findVirtual`, `findStatic`, and `findSpecial` use `MethodHandles.Lookup` to check access permissions when creating a handle. `bindTo` and `insertArguments` operate on an **already-obtained** handle; they do not "elevate privileges" to access a private method in an unopened module.

If lookup is denied, use a contractually proper public API or a suitably authorized `Lookup`. Never treat receiver binding as a way to bypass JPMS/module encapsulation.

## 8. Arrays, Varargs, and the `Object...` Parameter of `insertArguments`

### 8.1. Varargs in Target Declarations Is an Array Parameter

Given:

```java
public static String join(String heading, String... parts) {
    return heading + ":" + String.join(",", parts);
}
```

`String...` is represented in `MethodType` as `String[].class`:

```java
MethodHandle join = lookup.findStatic(
        Example.class, "join",
        MethodType.methodType(
                String.class, String.class, String[].class));
```

To bind the **entire array** at the second position:

```java
MethodHandle withParts = MethodHandles.insertArguments(
        join.asFixedArity(),
        1,
        (Object) new String[] { "a", "b" });

// withParts.type(): (String)String
String result = (String) withParts.invokeExact("H"); // "H:a,b"
```

There are **two distinct varargs mechanisms** here:

1. The target method `join(String, String...)` has a trailing array parameter; a handle created for a varargs method may be a variable-arity collector.
2. `MethodHandles.insertArguments(..., Object... values)` takes the **list of values to bind** using the adapter API's own varargs parameter.

`join.asFixedArity()` treats the `String[]` type as **a single array argument** of the target method. Casting `(Object) new String[] {...}` ensures `insertArguments` receives one bound value that is a `String` array, rather than letting Java unpack the `String[]` as multiple elements of `Object...`.

You can also pass an explicit `Object[]` array of bound values:

```java
String[] values = { "a", "b" };
MethodHandle withParts = MethodHandles.insertArguments(
        join.asFixedArity(), 1, new Object[] { values });
```

If you omit the cast and write `insertArguments(join, 1, new String[] {"a","b"})`, Java can emit a varargs warning and interpret the trailing array as a list of multiple values, binding the wrong count or wrong value types.

### 8.2. A Bound Array Still Has Mutable State

The adapter stores the bound **reference value** without deep-copying the object graph:

```java
String[] parts = { "a", "b" };
MethodHandle fixed = MethodHandles.insertArguments(
        join.asFixedArity(), 1, (Object) parts);

String before = (String) fixed.invokeExact("H"); // "H:a,b"
parts[0] = "changed";
String after = (String) fixed.invokeExact("H");  // "H:changed,b"
```

Because the mutable array is shared, it is **an input fixed by reference**, not immutable data. If the adapter must remain insulated from external mutations, copy the array when creating it and do not let callers retain a mutable reference to that copy.

### 8.3. Binding `String...` Does Not Append Default Elements

`insertArguments` neither creates a new overload nor lets callers later supply extra trailing varargs items once the array parameter has been fixed. After binding `parts`, the new handle is purely `(String)String`; if callers need to pass additional items, design another handle using appropriate collectors/adapters rather than misusing `insertArguments`.

## 9. Distinguishing Errors: Wrong Bind Type, Wrong Index, and Wrong Invoke Signature

| Situation | Error or Behavior to Expect | Fix |
| --- | --- | --- |
| `bindTo` on handle whose first parameter is `int` | `IllegalArgumentException` | Use `insertArguments(target, 0, Integer.valueOf(...))` |
| `bindTo` with object incompatible with leading reference type | Invalid binding, typically `ClassCastException` | Check `target.type().parameterType(0)` |
| `insertArguments` with `pos < 0` | `IllegalArgumentException` | Use a non-negative index of the current handle |
| `insertArguments` when `pos + values.length > parameterCount` | `IllegalArgumentException` | Reduce number of values or pick a valid `pos` |
| `insertArguments` with value unassignable to corresponding parameter | Type error at adapter creation | Supply matching wrapper/reference per `MethodType` |
| Calling `invokeExact` with `Object` when handle expects `String` | `WrongMethodTypeException` | Ensure call-site static types match `MethodType` |
| Binding `null` receiver and invoking instance method | Usually `NullPointerException` at invocation | Validate receiver before binding if API forbids null |
| Binding `String[]` via ambiguous `Object...` syntax | May bind individual elements instead of the array | Use `asFixedArity()` and `(Object) array` cast |
| Binding wrong position after an earlier adapter | Value checked against **new** formal type, causing type error or wrong result | Print/assert `handle.type()` after every step |
| Bound handle runs, yet target method throws exception | Target exception propagates per `MethodHandle` semantics | Debug target logic, not lookup |
| Looking up private member without permission | `IllegalAccessException` or related lookup/access error | Use a `Lookup` authorized by JPMS, never try bypassing via bind |

### 9.1. A Position Mistake Might Throw No Exception at All

This is the more dangerous failure mode. Given:

```java
public static String pair(String first, String second) {
    return first + "/" + second;
}
```

The handle has type `(String,String)String`. Both parameters are `String`, so:

```java
MethodHandle fixed = MethodHandles.insertArguments(pairHandle, 1, "X");
String result = (String) fixed.invokeExact("Y");
// "Y/X", not "X/Y".
```

If the author meant to fix `first = "X"` yet wrote `pos = 1`, the adapter still builds cleanly because position 1 is also a `String`. Only **testing the output values** catches the bug; checking `MethodType` alone cannot distinguish two same-typed parameters swapped in role.

Design tests using distinct, easily identifiable values such as `"FIRST"` and `"SECOND"`; avoid passing identical values for multiple parameters, which easily hides index bugs.

### 9.2. Errors Are Caught at Different Stages

```text
Lookup method
    |
    | insufficient privileges / missing signature
    v
Original MethodHandle obtained
    |
    | bindTo / insertArguments
    | wrong pos or bound value type?
    v
Adapted MethodHandle obtained
    |
    | invokeExact
    | call-site type mismatch?
    v
Invocation of target method
    |
    | valid data / method logic?
    v
Result
```

**Classifying by stage** speeds up debugging: `WrongMethodTypeException` at `invokeExact` differs from rejections during adapter creation; target logic errors differ from both.

## 10. Choosing Adapters in Applications

### 10.1. When to Use `bindTo`

Choose `bindTo` when:

- The handle has an obvious **leading reference parameter**.
- You need to fix a receiver reference, or a reference parameter at position 0.
- Downstream code needs a cleaner handle to invoke repeatedly.

Example creating a callback for a service instance:

```java
MethodHandle unbound = lookup.findVirtual(
        Greeter.class, "greet",
        MethodType.methodType(String.class, String.class));

MethodHandle callback = unbound.bindTo(greeterInstance);
// callback.type() == (String)String
```

`callback` works well when stored alongside `greeterInstance`'s lifetime. When adapter/reflection machinery is unnecessary, a direct statically typed lambda such as `greeterInstance::greet` can be easier to maintain; do not default to `MethodHandle` for every callback.

### 10.2. When to Use `insertArguments`

Choose `insertArguments` when:

- You need to bind a **non-leading** parameter.
- You need to bind a **primitive** parameter.
- You need to bind a **contiguous span** of parameters at once.
- You are composing multiple adapters and want explicit control over `pos`.

Example fixing a "mode" in the middle of a signature:

```java
MethodHandle encoder = lookup.findStatic(
        Codec.class, "encode",
        MethodType.methodType(
                byte[].class, String.class, int.class, boolean.class));

MethodHandle strictUtf8 = MethodHandles.insertArguments(
        encoder, 1, Integer.valueOf(65001), Boolean.TRUE);

// strictUtf8.type(): (String)byte[]
```

This is an adapter illustration only: `65001` is purely a hypothetical domain parameter of `Codec.encode`, **not a Java charset API**, and numeric code pages are not recommended for selecting charsets. In real code, use `StandardCharsets.UTF_8`/`Charset` when working with text encoding.

### 10.3. Both Can Be Combined

```java
MethodHandle receiverBound = original.bindTo(receiver);
MethodHandle fullyConfigured = MethodHandles.insertArguments(
        receiverBound, 0, Integer.valueOf(2), "ok");

// original       : (Formatter,int,String)String
// receiverBound  : (int,String)String
// fullyConfigured: ()String
```

In this pipeline, `insertArguments` receives `pos = 0` because the receiver is already bound. Do not use `pos = 1` from the original handle.

### 10.4. Watch Lifetime, Mutability, and Class Loaders

A bound handle retains references to the values it fixed. This can affect lifetimes:

- Caching handles bound to per-request receivers can retain entire request/session objects after the request ends.
- Binding a mutable array or map lets its contents change between invocations.
- Caching handles tied to classes from old plugin class loaders can prevent those loaders from being garbage collected.
- An adapter does not create threads or closeable resources by itself, yet a bound object may own resources (files/sockets/databases) requiring separate lifecycle management.

When caching broadly, check **who owns the receiver** and the cache expiration policy. Never use `bindTo` as a data-copying mechanism or to isolate state across threads.

### 10.5. Judge Performance Only After Proper Benchmarking

`bindTo` and `insertArguments` are valuable for expressing **partial application** and reducing passed arguments. Even so, there is no promise that every bound handle is faster than a lambda/direct call or `Method.invoke` on every JDK.

When optimizing for real, use JMH or a dedicated benchmark on the target deployment JDK. Separate the one-time cost of **creating the adapter** from the cost of **invoking the adapter repeatedly**; check warmup, call-site types, JIT inlining, datasets, and allocations. Do not construct a new adapter per benchmark iteration and compare it against a pre-cached alternative unless production actually rebuilds the adapter on every call.

## 11. Verification and Test Design Checklist

Before accepting a new adapter into code, you should be able to answer:

- [ ] What is the source handle's `MethodType`, including the receiver if it is an instance method?
- [ ] At which index on the **current handle** does the parameter to bind reside?
- [ ] Is `bindTo` used strictly for a leading **reference** parameter?
- [ ] Does `insertArguments` use a valid `pos` and values in the exact order and types?
- [ ] When binding a primitive, did you use the matching wrapper type rather than assuming `bindTo` unboxes?
- [ ] When binding `null`, does the target method have a contract to handle `null`?
- [ ] When binding an array, did you prevent unintended `Object...` spreading?
- [ ] Do tests verify `handle.type()` **before and after** each adapter step?
- [ ] Do tests verify outputs using position-distinguishing values (FIRST/SECOND)?
- [ ] Do `invokeExact` calls match static types for every argument and return type?
- [ ] Does the original handle still work with its original signature after creating the adapter?
- [ ] Are bound receivers/data appropriate in lifetime and mutability for caching/threading?
- [ ] Were `Lookup`/module access permissions established prior to binding?

If tests only check "prints a string that looks right," they are insufficient to catch wrong-position binds when multiple parameters share the same type.

## 12. Practice Exercises

**Exercise A — Binding receiver:** starting from `Formatter.render(int,String)`, use `bindTo` and print `type()` before and after. Invoke with `(int,String)` and confirm the receiver no longer appears in the new handle's parameter list.

**Exercise B — Binding primitive:** use `insertArguments(render,1,Integer.valueOf(4))`. Verify the new handle has type `(Formatter,String)String`. Try replacing with `render.bindTo(Integer.valueOf(4))` and explain why that does not bind `count` and fails with a type error.

**Exercise C — Binding non-leading parameter:** from `label(String,int,String)`, bind `n=7` at position `1`. Verify the new type `(String,String)String` and confirm the result contains the value `n`.

**Exercise D — Non-adjacent binding:** bind the receiver at `pos0` and `word` at `pos2` of the original handle, leaving `count` free. Perform it in two steps, print `type()` after each step, and show how the indices are computed.

**Exercise E — Wrong index, same type:** using `pair(String,String)`, bind `pos=0` then `pos=1` with the same value. Demonstrate that the resulting `MethodType` is identical yet the outputs differ; write assertions to catch the mistake.

**Exercise F — Arrays/varargs:** create `join(String,String...)` and bind the entire `String[]` array at position `1` using `asFixedArity()` and `(Object)` cast; mutate the array contents after binding to observe that the object reference is retained.

**Exercise G — Static vs. dynamic `invokeExact`:** attempt invoking a `(int,String)String` handle using an `Object` variable holding a `String`; catch `WrongMethodTypeException` and fix the call site with an explicit cast.

**Exercise H — Data and lifetime:** bind a receiver holding mutable state (such as a counter), invoke it multiple times, and observe state mutations. Explain why caching a bound handle too long can retain the receiver past its intended lifetime.

**Completion criteria:** you can always state the source type, bound positions, new type, and call-site type; pick `bindTo` for leading reference parameters and `insertArguments` for arbitrary positions, primitives, or multiple values; prove the original handle is unchanged; and write tests that catch wrong-position binds even when parameters have identical types.

### References

- [MethodHandle — Java SE API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandle.html): `bindTo`, `type`, `invoke`, `invokeExact`, `asFixedArity`.
- [MethodHandles — Java SE API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodHandles.html): `insertArguments`, `Lookup.findVirtual`, `Lookup.findStatic`.
- [MethodType — Java SE API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/invoke/MethodType.html): methods describing return type and parameter types.
- [Java Language Specification — Method Invocation Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12): call-site types and method invocation.
- [JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Java 18 context, distinguishing core reflection from the modern MethodHandle API.
