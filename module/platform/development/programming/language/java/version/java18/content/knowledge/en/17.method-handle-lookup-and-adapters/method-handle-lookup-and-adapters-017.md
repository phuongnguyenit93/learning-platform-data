# Checking `handle.type()` After Each Adapter Step to Pinpoint Signature Composition Errors

> **Chapter:** Lookup and Adapters  
> **Module:** JAVA_VERSION_JAVA18 — exploring Java 18 API contracts that still apply on modern JDKs, especially verifying reflection and `MethodHandle` behavior on the target JDK.  
> **Objective:** Read the exact `MethodType` of each `MethodHandle` after `Lookup` and after every adapter; predict changes to parameter lists and return types; distinguish adapter-creation errors, `invokeExact` errors, and errors thrown by target code.

## 1. Problem: Syntactically Valid Adapter Chains With Broken Signatures

A `MethodHandle` can pass through many adapters:

~~~text
Lookup.findVirtual(...)
    |
    v
bindTo(receiver)
    |
    v
insertArguments(...)
    |
    v
dropArguments(...)
    |
    v
permuteArguments(...)
    |
    v
filterArguments(...)
    |
    v
filterReturnValue(...)
    |
    v
asType(...)
    |
    v
invokeExact(...)
~~~

Each adapter creates a new handle with a `MethodType` that may differ from its input handle. If you check only at the end of the chain, a parameter-order or data-type mistake is very hard to trace back to the step where it began.

For example, a target method has Java signature:

~~~java
int combine(int x, int y);
~~~

When obtained via `findVirtual`, the handle takes not just two `int`s, but also the **receiver**:

~~~text
Java method signature: (int,int)int
MethodHandle.type():   (Calculator,int,int)int
~~~

After binding the receiver with `bindTo`, the new type is `(int,int)int`. If you then bind a fixed value for the second parameter with `insertArguments`, the type shrinks to `(int)int`. Calling `invokeExact` as though the handle still took two `int`s will fail, even though the original target method is completely valid.

**Central principle of this lesson:** After every transformation, verify `handle.type()` **before** writing an invocation against the new handle.

## 2. What Does `MethodType` Record?

`MethodType` is an immutable descriptor consisting of a return type and an ordered list of parameter types. You can construct and compare them with:

~~~java
MethodType expected = MethodType.methodType(
        int.class, Calculator.class, int.class, int.class);

MethodType actual = handle.type();
if (!actual.equals(expected)) {
    throw new AssertionError("Expected " + expected + ", got " + actual);
}
~~~

`MethodType.methodType(R.class, P1.class, P2.class)` means `(P1,P2)R`—that is, **the return type comes first** when constructing a `MethodType`.

Useful debugging APIs:

| API | Question Answered |
| --- | --- |
| `handle.type()` | What type does the current handle require? |
| `type.returnType()` | What is the exact return type, including `void.class`? |
| `type.parameterCount()` | How many parameters does the current handle accept? |
| `type.parameterType(i)` | What is the type of the `i`-th parameter? |
| `type.parameterList()` | What is the full parameter type list in order? |
| `type.equals(expected)` | Does the signature match the expected one identically? |

`MethodType` does not store parameter **names**, only **types** and order. Thus two `int` parameters can accidentally be swapped while the type still matches. You must verify **both types and output values**.

## 3. Distinguishing Target Method Type, Lookup Type, and Handle Type

Consider the class:

~~~java
public static final class Calculator {
    private final int base;

    public Calculator(int base) {
        this.base = base;
    }

    public int combine(int x, int y) {
        return base + x * 10 + y;
    }
}
~~~

When looking up the virtual method:

~~~java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle raw = lookup.findVirtual(
        Calculator.class,
        "combine",
        MethodType.methodType(int.class, int.class, int.class));
~~~

The `MethodType` passed to `findVirtual` is `(int,int)int` because the receiver is not among the Java method's formal parameters. Yet `raw.type()` is `(Calculator,int,int)int` because the handle places the receiver first.

~~~java
assertType(raw, MethodType.methodType(
        int.class, Calculator.class, int.class, int.class));
~~~

For static methods, `findStatic` adds no receiver. For constructors, `findConstructor` takes return type `void` during lookup, while the returned handle has the constructed class as its return type. Always inspect `type()` on **the returned handle object**; never deduce post-adapter signatures solely from the original source signature.

## 4. Type-Transformation Rules of Major Adapters

| Adapter | Effect on Signature | Common Pitfall Notes |
| --- | --- | --- |
| `bindTo(value)` | Binds **first reference parameter** and removes it from parameter list | Used for receivers or leading reference parameters; cannot bind a primitive parameter directly. |
| `insertArguments(target, pos, values...)` | Pre-binds one or more values at `pos`, removing corresponding parameters | Positions are relative to **current `target` type**, not pre-adapter types. |
| `dropArguments(target, pos, types...)` | **Adds** dummy parameters at `pos`; target ignores their values | Misleading name: this makes the signature *longer*, not shorter. |
| `permuteArguments(target, newType, reorder...)` | Creates a new signature, reordering/duplicating/dropping argument sources by index | Performs no type conversions. Mapped positions must match types identically. |
| `filterArguments(target, pos, filters...)` | Replaces target input types at positions with input types of matching filters | Each filter's return type must equal the exact parameter type the target expects. |
| `filterReturnValue(target, filter)` | Keeps parameter list, changes return type to filter's return type | Filter must take target's exact return type; if target returns `void`, filter must take zero arguments. |
| `asType(newType)` | Converts signature to `newType` if types are adaptable | Does not change parameter count; casts/unboxing may throw at *invocation* time. |
| `asCollector(arrayType, n)` | Replaces one trailing array parameter with `n` element parameters | At invocation, packs those arguments into an array before passing to target. |
| `asSpreader(arrayType, n)` | Replaces `n` trailing parameters with one array parameter | At invocation, spreads array elements into target arguments. |

These adapters have existed since earlier JDKs and remain applicable on JDK 18/26. This lesson uses the simpler trailing-array variants of collector/spreader; positional overloads are also supported on modern JDKs.

## 5. Step-by-Step Pipeline: From Receiver to Dynamic Signature

Suppose `Calculator` is initialized with `base = 100` and we want to invoke `combine(4, 7)`. Expected value is `100 + 4 * 10 + 7 = 147`.

### Step 0 — Lookup: Adds Receiver

~~~java
MethodHandle raw = lookup.findVirtual(
        Calculator.class, "combine",
        MethodType.methodType(int.class, int.class, int.class));

// (Calculator,int,int)int
~~~

### Step 1 — `bindTo`: Fixes Receiver

~~~java
Calculator calculator = new Calculator(100);
MethodHandle bound = raw.bindTo(calculator);

// (int,int)int
int result = (int) bound.invokeExact(4, 7); // 147
~~~

`bindTo` does not invoke the target method right away. It returns a new handle holding the bound receiver. Because `Calculator` is a reference type, binding the receiver succeeds; to bind an `int` value, use `insertArguments`.

### Step 2 — `insertArguments`: Fixes `y = 7`

~~~java
MethodHandle oneArg = MethodHandles.insertArguments(bound, 1, 7);

// (int)int
int result = (int) oneArg.invokeExact(4); // 147
~~~

Position `1` refers to parameter `y` on **the `bound` handle**. Parameter `x` remains at position `0`. Do not pass `y` again when invoking `oneArg`.

### Step 3 — `dropArguments`: Inserts an Ignored Parameter

~~~java
MethodHandle withTag = MethodHandles.dropArguments(
        oneArg, 0, String.class);

// (String,int)int
int result = (int) withTag.invokeExact("audit", 4); // 147
~~~

`"audit"` is a dummy parameter to satisfy a calling interface requiring an extra tag. `combine` does not receive the tag; the adapter discards it. `dropArguments` **inserts** a `String` parameter rather than removing an existing parameter.

### Step 4 — `permuteArguments`: Reorders External Arguments

~~~java
MethodHandle reordered = MethodHandles.permuteArguments(
        withTag,
        MethodType.methodType(int.class, int.class, String.class),
        1, 0);

// (int,String)int
int result = (int) reordered.invokeExact(4, "audit"); // 147
~~~

The new input order is `(int,String)` whereas target `withTag` expects `(String,int)`. Index sequence `1, 0` means:

~~~text
Adapter inputs:   [ int 4, String "audit" ]
                      0          1
                           |
                       reorder [1,0]
                           |
Args to target:   [ String "audit", int 4 ]
~~~

Do not read `reorder` backwards as mapping inputs to outputs. Each `reorder[j]` specifies **which input argument** supplies **the `j`-th parameter of the target**. `permuteArguments` never inserts casts or unboxing to rescue an ill-typed index swap.

### Step 5 — `filterArguments`: Input `String` to `int`

Suppose an external API supplies `x` as the string `"4"`. We need to convert it before calling `reordered`:

~~~java
MethodHandle parse = lookup.findStatic(
        Integer.class, "parseInt",
        MethodType.methodType(int.class, String.class));

// parse.type() = (String)int
MethodHandle parsed = MethodHandles.filterArguments(
        reordered, 0, parse);

// (String,String)int
int result = (int) parsed.invokeExact("4", "audit"); // 147
~~~

Because parameter 0 of `reordered` is `int`, the filter must **return `int`**. The filter accepts `String`, so parameter 0 in the new signature becomes `String`. Parameter 1 stays the `String` tag.

If you pass a filter returning `String`, adapter assembly fails right at `filterArguments`; you do not have to wait until `invokeExact`.

### Step 6 — `filterReturnValue`: Result `int` to `String`

Write a method:

~~~java
public static String decorate(int number) {
    return "value=" + number;
}
~~~

Look up its handle and compose:

~~~java
MethodHandle decorate = lookup.findStatic(
        AdapterTypeTraceDemo.class, "decorate",
        MethodType.methodType(String.class, int.class));

// decorate.type() = (int)String
MethodHandle formatted = MethodHandles.filterReturnValue(
        parsed, decorate);

// (String,String)String
String result = (String) formatted.invokeExact("4", "audit");
// "value=147"
~~~

`filterReturnValue` preserves the parameter list. It requires the output filter to accept the exact type returned by `parsed`, namely `int`. If the filter accepts `long` while the target returns `int`, this composition does not widen automatically; apply `asType` explicitly at the right step if needed.

### Step 7 — `asType`: `(Object,Object)Object` Invocation Interface

Sometimes a framework passes all values as `Object`. You can adapt the handle to a generic type:

~~~java
MethodHandle generic = formatted.asType(
        MethodType.methodType(
                Object.class, Object.class, Object.class));

// (Object,Object)Object
Object result = (Object) generic.invokeExact(
        (Object) "4", (Object) "audit");
// "value=147"
~~~

Here `asType` adapts `Object -> String` on both arguments and `String -> Object` on the result. **The new handle's signature is `(Object,Object)Object`**, no longer `(String,String)String`.

If you pass `Integer.valueOf(4)` in the first position, the adapter compiles and builds cleanly, yet at invocation time it tries to cast that value to `String` and throws `ClassCastException`. That is a **runtime value error**, distinct from a signature-composition error.

### Step-by-Step Summary Table

| Step | Handle Variable | `handle.type()` | Valid Call and Result |
| --- | --- | --- | --- |
| 0 | `raw` | `(Calculator,int,int)int` | `raw.invokeExact(calculator,4,7)` → 147 |
| 1 | `bound` | `(int,int)int` | `bound.invokeExact(4,7)` → 147 |
| 2 | `oneArg` | `(int)int` | `oneArg.invokeExact(4)` → 147 |
| 3 | `withTag` | `(String,int)int` | `withTag.invokeExact("audit",4)` → 147 |
| 4 | `reordered` | `(int,String)int` | `reordered.invokeExact(4,"audit")` → 147 |
| 5 | `parsed` | `(String,String)int` | `parsed.invokeExact("4","audit")` → 147 |
| 6 | `formatted` | `(String,String)String` | `formatted.invokeExact("4","audit")` → "value=147" |
| 7 | `generic` | `(Object,Object)Object` | `generic.invokeExact((Object)"4",(Object)"audit")` → "value=147" |

The key is not memorizing the table by hand, but **printing or asserting `type()` immediately after every adapter** in code, and only then writing calls against the verified signature.

## 6. Complete Java Code: Self-Checking Types and Results

Save as `AdapterTypeTraceDemo.java`. The program uses only `java.base`, compatible with Java 18 and modern JDKs.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.util.Objects;

public class AdapterTypeTraceDemo {
    public static final class Calculator {
        private final int base;

        public Calculator(int base) {
            this.base = base;
        }

        public int combine(int x, int y) {
            return base + x * 10 + y;
        }
    }

    public static String decorate(int number) {
        return "value=" + number;
    }

    public static int sum3(int a, int b, int c) {
        return a + b + c;
    }

    public static int sumArray(int[] values) {
        int total = 0;
        for (int value : values) {
            total += value;
        }
        return total;
    }

    private static void checkType(
            String stage, MethodHandle handle, MethodType expected) {
        MethodType actual = handle.type();
        if (!actual.equals(expected)) {
            throw new AssertionError(stage + ": expected "
                    + expected + ", got " + actual);
        }
        System.out.println(stage + " type = " + actual);
    }

    private static void checkValue(
            String stage, Object expected, Object actual) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(stage + ": expected "
                    + expected + ", got " + actual);
        }
        System.out.println(stage + " result = " + actual);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();
        Calculator calculator = new Calculator(100);

        MethodHandle raw = lookup.findVirtual(
                Calculator.class,
                "combine",
                MethodType.methodType(
                        int.class, int.class, int.class));
        checkType("0.lookup", raw, MethodType.methodType(
                int.class, Calculator.class, int.class, int.class));
        checkValue("0.lookup", 147,
                (int) raw.invokeExact(calculator, 4, 7));

        MethodHandle bound = raw.bindTo(calculator);
        checkType("1.bindTo", bound, MethodType.methodType(
                int.class, int.class, int.class));
        checkValue("1.bindTo", 147,
                (int) bound.invokeExact(4, 7));

        MethodHandle oneArg = MethodHandles.insertArguments(
                bound, 1, 7);
        checkType("2.insertArguments", oneArg,
                MethodType.methodType(int.class, int.class));
        checkValue("2.insertArguments", 147,
                (int) oneArg.invokeExact(4));

        MethodHandle withTag = MethodHandles.dropArguments(
                oneArg, 0, String.class);
        checkType("3.dropArguments", withTag, MethodType.methodType(
                int.class, String.class, int.class));
        checkValue("3.dropArguments", 147,
                (int) withTag.invokeExact("audit", 4));

        MethodHandle reordered = MethodHandles.permuteArguments(
                withTag,
                MethodType.methodType(
                        int.class, int.class, String.class),
                1, 0);
        checkType("4.permuteArguments", reordered, MethodType.methodType(
                int.class, int.class, String.class));
        checkValue("4.permuteArguments", 147,
                (int) reordered.invokeExact(4, "audit"));

        MethodHandle parse = lookup.findStatic(
                Integer.class, "parseInt",
                MethodType.methodType(int.class, String.class));
        checkType("filter.parseInt", parse,
                MethodType.methodType(int.class, String.class));

        MethodHandle parsed = MethodHandles.filterArguments(
                reordered, 0, parse);
        checkType("5.filterArguments", parsed, MethodType.methodType(
                int.class, String.class, String.class));
        checkValue("5.filterArguments", 147,
                (int) parsed.invokeExact("4", "audit"));

        MethodHandle decorate = lookup.findStatic(
                AdapterTypeTraceDemo.class,
                "decorate",
                MethodType.methodType(String.class, int.class));
        checkType("filter.decorate", decorate,
                MethodType.methodType(String.class, int.class));

        MethodHandle formatted = MethodHandles.filterReturnValue(
                parsed, decorate);
        checkType("6.filterReturnValue", formatted,
                MethodType.methodType(
                        String.class, String.class, String.class));
        checkValue("6.filterReturnValue", "value=147",
                (String) formatted.invokeExact("4", "audit"));

        MethodHandle generic = formatted.asType(
                MethodType.methodType(
                        Object.class, Object.class, Object.class));
        checkType("7.asType", generic, MethodType.methodType(
                Object.class, Object.class, Object.class));
        checkValue("7.asType", "value=147",
                (Object) generic.invokeExact(
                        (Object) "4", (Object) "audit"));

        // Adapter assembly error: permutation creates incompatible types.
        try {
            MethodHandles.permuteArguments(
                    withTag,
                    MethodType.methodType(
                            int.class, String.class, int.class),
                    1, 0);
            throw new AssertionError("Expected IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            System.out.println("bad permutation: IllegalArgumentException");
        }

        // Adapter assembly error: filter returns String yet target needs int.
        try {
            MethodHandles.filterArguments(reordered, 0, decorate);
            throw new AssertionError("Expected IllegalArgumentException");
        } catch (IllegalArgumentException expected) {
            System.out.println("bad argument filter: IllegalArgumentException");
        }

        // Adapter creation error: asType cannot change parameter count.
        try {
            parsed.asType(
                    MethodType.methodType(int.class, String.class));
            throw new AssertionError("Expected WrongMethodTypeException");
        } catch (WrongMethodTypeException expected) {
            System.out.println("bad asType arity: WrongMethodTypeException");
        }

        // invokeExact error: call site passes int, handle expects String.
        try {
            int unexpected = (int) parsed.invokeExact(4, "audit");
            throw new AssertionError(
                    "Expected WrongMethodTypeException: " + unexpected);
        } catch (WrongMethodTypeException expected) {
            System.out.println("bad invokeExact type: WrongMethodTypeException");
        }

        // Adapter built validly, yet Object -> String cast fails at runtime.
        try {
            Object unexpected = (Object) generic.invokeExact(
                    (Object) Integer.valueOf(4), (Object) "audit");
            throw new AssertionError(
                    "Expected ClassCastException: " + unexpected);
        } catch (ClassCastException expected) {
            System.out.println("bad runtime cast: ClassCastException");
        }

        // Exception from filter code propagates directly.
        try {
            int unexpected = (int) parsed.invokeExact("NaN", "audit");
            throw new AssertionError(
                    "Expected NumberFormatException: " + unexpected);
        } catch (NumberFormatException expected) {
            System.out.println("bad parsed value: NumberFormatException");
        }

        // Standalone example: collector/spreader with int array.
        MethodHandle sumArray = lookup.findStatic(
                AdapterTypeTraceDemo.class, "sumArray",
                MethodType.methodType(int.class, int[].class));
        MethodHandle collector = sumArray.asCollector(int[].class, 3);
        checkType("8.asCollector", collector, MethodType.methodType(
                int.class, int.class, int.class, int.class));
        checkValue("8.asCollector", 6,
                (int) collector.invokeExact(1, 2, 3));

        MethodHandle sum3 = lookup.findStatic(
                AdapterTypeTraceDemo.class, "sum3",
                MethodType.methodType(
                        int.class, int.class, int.class, int.class));
        MethodHandle spreader = sum3.asSpreader(int[].class, 3);
        checkType("9.asSpreader", spreader,
                MethodType.methodType(int.class, int[].class));
        checkValue("9.asSpreader", 6,
                (int) spreader.invokeExact(new int[]{1, 2, 3}));

        try {
            int unexpected = (int) spreader.invokeExact(
                    new int[]{1, 2});
            throw new AssertionError(
                    "Expected IllegalArgumentException: " + unexpected);
        } catch (IllegalArgumentException expected) {
            System.out.println("wrong array length: IllegalArgumentException");
        }

        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Run with JDK 18 or later:

~~~bash
javac AdapterTypeTraceDemo.java
java AdapterTypeTraceDemo
~~~

Expected main output:

~~~text
0.lookup type = (Calculator,int,int)int
0.lookup result = 147
1.bindTo type = (int,int)int
1.bindTo result = 147
2.insertArguments type = (int)int
2.insertArguments result = 147
3.dropArguments type = (String,int)int
3.dropArguments result = 147
4.permuteArguments type = (int,String)int
4.permuteArguments result = 147
filter.parseInt type = (String)int
5.filterArguments type = (String,String)int
5.filterArguments result = 147
filter.decorate type = (int)String
6.filterReturnValue type = (String,String)String
6.filterReturnValue result = value=147
7.asType type = (Object,Object)Object
7.asType result = value=147
bad permutation: IllegalArgumentException
bad argument filter: IllegalArgumentException
bad asType arity: WrongMethodTypeException
bad invokeExact type: WrongMethodTypeException
bad runtime cast: ClassCastException
bad parsed value: NumberFormatException
8.asCollector type = (int,int,int)int
8.asCollector result = 6
9.asSpreader type = (int[])int
9.asSpreader result = 6
wrong array length: IllegalArgumentException
ALL CHECKS PASSED
~~~

`MethodType.toString()` may display class types using short names. **The decisive verification criterion is `equals(expected)` on `MethodType`, not string comparison on logs.**

This example is a self-verifying program: if any step has a wrong type, any calculation differs from expected, or any intentional error case fails to throw, the program throws `AssertionError` rather than merely printing output. It is a learning illustration, not a substitute for automated tests in your project build.

## 7. `asCollector` and `asSpreader`: Two Array-Transformation Directions

These two adapters are separated from the main pipeline so their transformation directions are never confused.

### `asCollector`: From Multiple Elements to One Array Parameter

Target method:

~~~java
public static int sumArray(int[] values) {
    int sum = 0;
    for (int value : values) sum += value;
    return sum;
}
~~~

Lookup returns handle `(int[])int`. When called:

~~~java
MethodHandle collector = sumArrayHandle.asCollector(int[].class, 3);

// From (int[])int to (int,int,int)int.
int sum = (int) collector.invokeExact(1, 2, 3); // 6
~~~

The adapter accepts three `int`s, allocates a three-element array, and passes that array to the target method. `arrayLength = 3` is the number of elements the adapter collects, not the number of arrays.

### `asSpreader`: From One Array to Multiple Arguments

Target method:

~~~java
public static int sum3(int a, int b, int c) {
    return a + b + c;
}
~~~

Lookup returns handle `(int,int,int)int`. When called:

~~~java
MethodHandle spreader = sum3Handle.asSpreader(int[].class, 3);

// From (int,int,int)int to (int[])int.
int sum = (int) spreader.invokeExact(new int[]{1, 2, 3}); // 6
~~~

The array passed to `spreader` must have exactly three elements. An array of any other length causes `IllegalArgumentException` when **invoking the adapter**, even though creating the adapter with `3` was completely valid.

Comparison:

| Adapter | Target Before | Adapter After | Passed Input |
| --- | --- | --- | --- |
| `asCollector(int[].class, 3)` | `(int[])int` | `(int,int,int)int` | Three separate `int`s |
| `asSpreader(int[].class, 3)` | `(int,int,int)int` | `(int[])int` | One `int[]` with three elements |

This is not `Method.invoke`'s `Object...` mechanism. With `MethodHandle.invokeExact`, **the array type at the call site is also part of the exact `MethodType`**.

## 8. Classifying Errors: Adapter Creation, `invokeExact`, or Inner Execution?

Different exceptions typically point to different **locations** in the pipeline:

| Stage | Example Error | Typical Exception | How to Isolate |
| --- | --- | --- | --- |
| Lookup | Method name missing or wrong descriptor | `NoSuchMethodException` | Check name and `MethodType` passed to `findStatic`/`findVirtual`. |
| Lookup | Insufficient privileges for member | `IllegalAccessException` | Check `Lookup`, visibility, and appropriate `exports`/`opens`. |
| Assembling `insertArguments` | `pos` out of bounds or incompatible bound value | `IllegalArgumentException` or conversion error | Print `target.type()`, check `pos` and each value's type. |
| Assembling `permuteArguments` | Invalid index map or source-target type mismatch | `IllegalArgumentException` | Rewrite the `reorder[j]` index table in target order. |
| Assembling `filterArguments` | Filter returns wrong type for target parameter | `IllegalArgumentException` | Compare `filter.type().returnType()` with `target.type().parameterType(pos)`. |
| Assembling `filterReturnValue` | Filter expects type differing from target return type | `IllegalArgumentException` | Compare `filter.type().parameterType(0)` with `target.type().returnType()`. |
| Assembling `asType` | Differing arity or impossible conversion | `WrongMethodTypeException` | Compare entire `oldType` and `newType`. |
| Invoking `invokeExact` | Call site has parameters **or return type** differing from `handle.type()` | `WrongMethodTypeException` | Compare static call-site types, not just runtime value types. |
| Invoking `asType` adapter | Runtime `Object` cannot cast to `String` | `ClassCastException` | Inspect runtime type of input value. |
| Invoking `asSpreader` | Array length does not equal `arrayLength` | `IllegalArgumentException` | Check runtime array length. |
| Executing filter/target | `Integer.parseInt("NaN")` | `NumberFormatException` | Error from invoked code; do not assume a signature error. |

Some conversions can throw other exceptions such as `NullPointerException` when unboxing `null`, or `ClassCastException` for reference casts. Exception messages can vary across JDKs, yet the adapter step being built and `handle.type()` remain reliable diagnostic evidence.

### 8.1. `invokeExact` Also Checks the Return Type

Example:

~~~java
MethodHandle h = lookup.findStatic(
        Integer.class, "parseInt",
        MethodType.methodType(int.class, String.class));

int ok = (int) h.invokeExact("42"); // Valid.
long wrong = (long) h.invokeExact("42"); // WrongMethodTypeException.
~~~

The second `invokeExact` demands call-site descriptor `(String)long`, whereas `h.type()` is `(String)int`. The fact that `int` widens to `long` in Java **does not** help `invokeExact`: use `invoke` or create `h.asType(MethodType.methodType(long.class, String.class))` for explicit conversion.

### 8.2. Adapters Do Not Mutate the Original Target Handle

`asType`, `bindTo`, `filterArguments`, and other combinators return **a new handle**; they do not alter the source handle's `MethodType`:

~~~java
MethodHandle before = raw;
MethodHandle after = raw.bindTo(calculator);

// before.type(): (Calculator,int,int)int
// after.type():  (int,int)int
~~~

This lets you keep multiple distinct adapters over one original handle. When managing pipelines, give each stage its own variable name for easier debugging rather than reassigning one `handle` variable and losing track of transformation steps.

## 9. Step-by-Step Error Localization Workflow

When hitting `WrongMethodTypeException` or `IllegalArgumentException` after an adapter chain, follow this workflow:

1. **Capture the base type:** print `lookupHandle.type()` as soon as lookup succeeds.
2. **Predict the next stage:** write down the expected `MethodType` per the adapter's rules.
3. **Compose one adapter at a time:** never chain three adapters at once before checking.
4. **Match actual type:** assert `handle.type().equals(expected)`. If wrong, fix it at the current step immediately.
5. **Check values:** invoke with simple test inputs and verify return values or side effects. This is especially crucial with `permuteArguments` when parameters share the same type.
6. **Separate creation errors from invocation errors:** if an exception happens while assembling an adapter, do not debug inside the target; if assembly succeeded yet `invokeExact` fails, re-check call-site static types.
7. **Separate runtime conversions:** if `asType` is valid yet a runtime value fails to cast/unbox, that is a runtime input error.
8. **Inspect application exceptions:** filters/targets can throw their own exceptions; `MethodHandle` propagates that throwable directly without wrapping like `java.lang.reflect.Method.invoke`.
9. **Consult Javadoc for your exact JDK version:** confirm access permissions and adapter constraints on the deployment runtime.

### Reusable Validation Helper

~~~java
static MethodHandle requireType(
        String stage, MethodHandle h, MethodType expected) {
    if (!h.type().equals(expected)) {
        throw new IllegalStateException(stage
                + ": expected " + expected
                + ", actual " + h.type());
    }
    return h;
}
~~~

It can be used directly after each adapter:

~~~java
MethodHandle bound = requireType(
        "bindTo",
        raw.bindTo(calculator),
        MethodType.methodType(int.class, int.class, int.class));
~~~

This helper attaches failures directly to the **stage name**, preventing errors from piling up until the final pipeline call.

## 10. Notable Design Considerations

### 10.1. Do Not Blindly Apply `asType` to Fix Every Error

If `permuteArguments` maps indices wrongly yet produces a signature with compatible types, `asType` has no way to know the right business order to fix it. For instance, swapping two `int` parameters yields wrong results **with no exception**. Always verify mappings and test output values.

If an adapter truly needs to convert `String -> int`, use `filterArguments` with a parser (or normalize upfront), rather than expecting `asType` to turn `"42"` into `int`: `asType` never parses numbers from text.

### 10.2. Pick Adapters Based on Need, Not "More Is Better"

Adapters enable flexible runtime wiring, yet also carry handle-creation cost, allocations, and differing optimization characteristics. If an application invokes a stable pipeline repeatedly, building the adapter **once** and caching it generally makes more sense than reassembling on every request.

JEP 416 in Java 18 changed Core Reflection's implementation to build on Method Handles; that **does not alter** `MethodHandle.type()`, `invokeExact`, or the adapter compositions in this lesson. To compare performance between reflection and `MethodHandle`, benchmark under your real workload rather than assuming adapters are always faster.

### 10.3. Do Not Use Private Access Hacks or Internal APIs in Examples

The example uses public methods and `MethodHandles.lookup()` within the same class. On modern JDKs, lookup-time access checks remain crucial: inaccessible methods cause `IllegalAccessException`. When accessing members across modules, use `exports`/`opens` and `privateLookupIn` per the contract; never rely on `setAccessible` hacks or legacy JDK-internal access.

## 11. Self-Check Questions

1. What components does `MethodType` hold? Why is checking only the method name insufficient?
2. Why does `findVirtual` on `combine(int,int)` return a `(Calculator,int,int)int` handle?
3. How does `bindTo(calculator)` change the parameter list?
4. What is the difference between `bindTo` and `insertArguments`?
5. Why does `dropArguments` make the signature longer despite containing the word "drop"?
6. In which direction does `reorder = {1,0}` map arguments?
7. Which part of the target must a filter's return type match in `filterArguments`?
8. Does `filterReturnValue` change the parameter list or the return type?
9. If `asType` builds an `(Object,Object)Object` handle, why does passing an `Integer` where a `String` is expected still fail?
10. In what transformation direction does `asCollector` differ from `asSpreader`?
11. Why can `invokeExact` fail merely from changing the receiving variable's type from `int` to `long`?
12. Can a `permuteArguments` call compose cleanly yet produce wrong business results?
13. How do you tell whether an error came from adapter assembly, call-site types, or parser code?
14. Why should you check `type()` and output values after each stage rather than only at the end?

## 12. Practice Exercises

**Exercise 1 — Reading the matrix:** Before running the code, predict the `MethodType` of all eight stages from `raw` to `generic` and the two array adapters. Compare with program output.

**Exercise 2 — Breaking order:** Replace `permuteArguments(..., 1, 0)` with an ill-typed mapping and observe the exception at **adapter creation**. Then test a target with two `int` parameters, swap order with a still-valid mapping, and observe the wrong result to appreciate behavioral assertions.

**Exercise 3 — Swapping filters:** Try a filter returning `String` when the target expects `int`. Use `filter.type()` to explain the `IllegalArgumentException`. Restore the parser and pass `"NaN"` to observe `NumberFormatException` at execution time.

**Exercise 4 — Return type conversion:** Use `asType` to convert `(int)int` to `(int)long`; call `invokeExact` and verify the `long` type. Try changing parameter count to observe the adapter-creation error.

**Exercise 5 — Arrays:** Change `asCollector(int[].class,3)` to `asCollector(int[].class,2)` and predict the new type. Test `asSpreader` with an array of wrong length; compare handle-creation errors with invocation errors.

**Exercise 6 — Application code:** Pick a real project pipeline using `Lookup`, `bindTo`, `filterArguments`, or `asType`. Add `requireType` helpers after every step, document expected `MethodType`s, and write a test verifying the output. Do not add adapters where the existing pipeline needs none.

## Official Reference Materials

- [Oracle JDK 18 — MethodHandle](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/invoke/MethodHandle.html): `type`, `invokeExact`, `asType`, `bindTo`, `asCollector`, `asSpreader`.
- [Oracle JDK 18 — MethodHandles](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/invoke/MethodHandles.html): `insertArguments`, `dropArguments`, `permuteArguments`, `filterArguments`, `filterReturnValue`.
- [Oracle JDK 18 — MethodType](https://docs.oracle.com/en/java/javase/18/docs/api/java.base/java/lang/invoke/MethodType.html): immutable signature structure and equality.
- [Oracle JDK 26 — MethodHandle](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandle.html): adapter contracts still applying on modern JDKs.
- [Oracle JDK 26 — MethodHandles](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/invoke/MethodHandles.html): type constraints and exceptions of combinators.
- [OpenJDK JEP 416 — Reimplement Core Reflection with Method Handles](https://openjdk.org/jeps/416): Java 18 context and limits on inferring performance from implementation changes.
