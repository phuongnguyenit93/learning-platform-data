# `asVarargsCollector()` and `asFixedArity()`: Controlling Varargs Behavior Explicitly Instead of Guessing From Normal Java Calls

## 1. Problem: Same Handle Type, Two Different Invocation Behaviors

In Java, `...` in a method declaration is *varargs* syntax. For instance, `void log(String... messages)` compiles with a trailing `String[]` array parameter; the Java compiler can pack individual arguments into an array at the call site.

With `java.lang.invoke.MethodHandle`, another concept enters: a **variable-arity method handle** (or *varargs collector*). Supported public APIs on modern JDKs let you control this mode directly:

- `asVarargsCollector(arrayType)`: produces a handle capable of collecting trailing arguments into an array when invoked via paths supporting arity conversion.
- `asFixedArity()`: obtains a fixed-arity version of the handle; the trailing parameter remains an array, yet no longer collects individual arguments automatically.
- `isVarargsCollector()`: checks whether the handle is currently in varargs-collector mode.
- `type()`: inspects the handle's `MethodType`, including the trailing array parameter.

This is **Lookup and Adapters** material in module `JAVA_VERSION_JAVA18`, where learners verify the `MethodHandle` contract instead of extrapolating from ordinary Java call syntax. Java 18 changed Core Reflection's internal implementation via JEP 416, yet the `MethodHandle` typing and adaptation rules in this lesson remain applicable on modern JDKs.

**First thing to remember:** two handles can share the exact same `type()` while differing in `isVarargsCollector()`, leading to different `invoke(...)` behavior. You must check **handle type**, **variable-arity mode**, and **invocation kind** together.

## 2. Separating Three Concepts: Trailing Array, Varargs Collector, and Invocation Kind

Consider the Java method:

```java
static String render(String prefix, String[] items) {
    return prefix + ":" + java.util.Arrays.toString(items);
}
```

This method **does not declare `String...`**. Its JVM signature still has a trailing `String[]` parameter:

```text
render(String, String[]) -> String
```

After obtaining a handle via `findStatic(...)`, the handle type is:

```text
(String, String[])String
```

In fixed-arity state, invoking the handle requires one `String` and one **`String[]` array**. We can turn that handle into a varargs collector without changing `render`'s source code:

```java
MethodHandle variable = fixed.asVarargsCollector(String[].class);
```

For this handle, an appropriate call using `invoke(...)` can pass:

```java
(String) variable.invoke("P", "a", "b"); // collects "a", "b" into String[]
```

Key distinctions:

| Concept | Question Answered | Value in Example |
|---|---|---|
| Trailing parameter is an array | What type does the target handle accept? | `String[]` |
| `isVarargsCollector()` | Does the handle accept expanding argument counts via an array collector? | `true` after `asVarargsCollector(...)` |
| `invoke(...)` | Can types and argument count be adapted per handle contract? | Can pack trailing arguments into an array on a variable-arity handle |
| `invokeExact(...)` | Does the call-site signature match `type()` **exactly**? | Must pass an actual `String[]`; never packs two `String`s automatically |
| `asFixedArity()` | Does it remove varargs collection capability? | Yes; type still ends with `String[]` |

Thus, **having a trailing array parameter does not mean a handle automatically accepts loose arguments**. And **a varargs-capable handle does not make `invokeExact()` collect arguments automatically**.

## 3. Complete Example: Explicitly Enabling and Disabling Varargs Mode

Save the following example as `VarargsHandleDemo.java`. The code uses `java.lang.invoke` and `java.util.Arrays` APIs available on modern JDKs.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.util.Arrays;

public final class VarargsHandleDemo {
    // Deliberately declare String[], not String...
    public static String render(String prefix, String[] items) {
        return prefix + ":" + Arrays.toString(items);
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodType signature = MethodType.methodType(
                String.class, String.class, String[].class);

        MethodHandle fixed = lookup.findStatic(
                VarargsHandleDemo.class, "render", signature);

        // Create a version supporting trailing-argument collection.
        MethodHandle variable = fixed.asVarargsCollector(String[].class);

        // Switch back to fixed-arity mode.
        MethodHandle fixedAgain = variable.asFixedArity();

        System.out.println(fixed.type());               // (String,String[])String
        System.out.println(variable.type());            // (String,String[])String
        System.out.println(fixedAgain.type());          // (String,String[])String

        System.out.println(fixed.isVarargsCollector());        // false
        System.out.println(variable.isVarargsCollector());     // true
        System.out.println(fixedAgain.isVarargsCollector());   // false

        System.out.println(fixed.type().equals(variable.type())); // true

        String[] values = {"x", "y"};

        // Fixed arity: pass an exact String[] array.
        String a = (String) fixed.invokeExact("P", values);
        System.out.println(a); // P:[x, y]

        // Variable arity + invoke: collects two individual Strings.
        String b = (String) variable.invoke("P", "a", "b");
        System.out.println(b); // P:[a, b]

        // No arguments after prefix: collects into an empty String[].
        String c = (String) variable.invoke("P");
        System.out.println(c); // P:[]

        // When call site passes matching String[], uses existing array.
        String d = (String) variable.invokeExact("P", values);
        System.out.println(d); // P:[x, y]

        // After asFixedArity(), passing a String[] array still works.
        String e = (String) fixedAgain.invokeExact("P", values);
        System.out.println(e); // P:[x, y]
    }
}
```

Expected values demonstrate two independent properties:

- `fixed.type()`, `variable.type()`, and `fixedAgain.type()` are all `(String,String[])String`.
- Only `variable.isVarargsCollector()` returns `true`, enabling `invoke(...)` paths to adapt `(String,String,String)String` or `(String)String` into the trailing array parameter.

`asVarargsCollector(...)` creates an **adapted handle** without altering the original Java method definition. Likewise, `asFixedArity()` does not turn the `String[]` parameter into multiple `String` parameters; it simply removes dynamic collection capability from a variable-arity handle.

## 4. Why Does `invokeExact()` Not Collect Arguments Automatically?

`MethodHandle.invokeExact(...)` is a *signature-polymorphic* method. The compiler emits a call-site signature from the **static types** of arguments and the **return type required by the expression**. At runtime, that signature must match `MethodHandle.type()` identically.

For the example's `variable` handle, `type()` is still:

```text
(String, String[])String
```

The following line is valid because it passes an actual `String[]`:

```java
String[] values = {"a", "b"};
String ok = (String) variable.invokeExact("P", values);
```

The following line **fails at runtime**, even though `isVarargsCollector() == true`:

```java
// Call site requires (String,String,String)String,
// which does not match (String,String[])String.
String bad = (String) variable.invokeExact("P", "a", "b");
```

The outcome is `WrongMethodTypeException`. `invokeExact` performs no trailing-argument collection into an array. The variable-arity flag applies to invocation paths supporting adaptation, characteristically `invoke(...)`.

### A Failing Example You Can Verify in Code

Place the following snippet inside `main` after `variable` is created:

```java
try {
    String unused = (String) variable.invokeExact("P", "a", "b");
    System.out.println(unused);
} catch (java.lang.invoke.WrongMethodTypeException expected) {
    System.out.println("invokeExact: wrong method type");
}
```

The `invokeExact(...)` call fails **before running `render(...)`** because the call-site signature is incompatible. To pass two separate elements, use:

```java
String result = (String) variable.invoke("P", "a", "b");
```

Or construct the array explicitly and keep `invokeExact(...)`:

```java
String result = (String) variable.invokeExact(
        "P", new String[] {"a", "b"});
```

When building frameworks, this is why you should never assume a call looking like `render("P", "a", "b")` in regular Java will automatically work with `invokeExact`. Behavior is governed by **`MethodType` and the invocation mechanism**.

## 5. What Does `asFixedArity()` Remove, and What Does It Keep?

`asFixedArity()` returns a corresponding handle without variable-arity collection capability. It preserves the target's execution semantics and keeps the trailing array parameter in our example. Use it when a framework wants to guarantee **fixed arity at the call site**, because the caller already constructs all arguments (including the trailing array).

```java
MethodHandle fixedAgain = variable.asFixedArity();

String[] items = {"one", "two"};

String ok = (String) fixedAgain.invokeExact("P", items);
// P:[one, two]
```

Yet invoking the fixed handle with three separate `String`s will not pack them into `String[]`:

```java
try {
    String invalid = (String) fixedAgain.invoke("P", "one", "two");
    System.out.println(invalid);
} catch (java.lang.invoke.WrongMethodTypeException expected) {
    System.out.println("fixed arity: no collection");
}
```

**Comparison of outcomes:**

| Invocation | `variable` | `fixedAgain` |
|---|---|---|
| `invokeExact("P", String[])` with `String` cast | Succeeds | Succeeds |
| `invoke("P", "a", "b")` | Packs into `String[]` then calls | Does not pack; signature mismatch |
| `invoke("P")` | Packs into empty array | Missing array argument |
| `type()` | `(String,String[])String` | `(String,String[])String` |
| `isVarargsCollector()` | `true` | `false` |

An ordinary `invoke(...)` call still permits `asType(...)` type conversions; `asFixedArity()` does not mean all conversions are forbidden. It solely disables **automatic arity changes via varargs collection**. When strict exact types are needed, use `invokeExact(...)` and verify `type()`.

## 6. When the Trailing Argument Is Already an Array: Do Not Guess Packing Behavior

The most error-prone scenario is when the caller **already holds a `String[]`**, yet assumes a variable-arity handle will either definitely treat the whole array as **one element** or definitely unpack it into multiple elements.

More accurately, examine **the call-site signature** and the required trailing array type.

```java
String[] values = {"x", "y"};

// Call site (String,String[])String: array is passed directly.
String directArray =
        (String) variable.invokeExact("P", values);
```

With `invoke(...)`, when the call site has a type matching the trailing array parameter, you can pass the array directly instead of collecting elements:

```java
String directArray =
        (String) variable.invoke("P", values);
```

In this situation, `render(...)` receives a `String[]` with two elements `x` and `y`. Conversely:

```java
String collected =
        (String) variable.invoke("P", "x", "y");
```

requires the collector to allocate a trailing array from two separate strings.

### Note on Using `invokeWithArguments(...)`

`invokeWithArguments(...)` accepts values via a list or `Object...` varargs and uses a more general adaptation mechanism than `invokeExact(...)`. Java syntax at a `invokeWithArguments(Object...)` call site can process arrays under **that method's own varargs rules**, making code hard to read if an array reference is passed directly.

When data is already in a dynamic array or list, clarify whether it represents **the handle's argument list** or **a single array-typed argument**. Use properly typed intermediate variables or the `List<?>` overload where appropriate, verify results on your target JDK, and avoid guessing from `...` syntax. In particular, `invokeWithArguments` is not a drop-in substitute for every `invokeExact` path in hot code: conversions, object allocations, and performance can differ.

## 7. Difference From `asCollector(arrayType, arrayLength)`

`asVarargsCollector(...)` supports **varying argument counts** on adaptive invocations. By contrast, `asCollector(arrayType, arrayLength)` creates a handle with a **fixed parameter count determined at adapter creation**.

Example from the same `fixed` handle:

```java
MethodHandle exactlyTwo = fixed.asCollector(String[].class, 2);

System.out.println(exactlyTwo.type());
// (String,String,String)String

System.out.println(exactlyTwo.isVarargsCollector());
// false

String result = (String) exactlyTwo.invokeExact("P", "a", "b");
System.out.println(result);
// P:[a, b]
```

How it works:

```text
fixed:        (String, String[])String
                   |
                   | asCollector(String[].class, 2)
                   v
exactlyTwo:   (String, String, String)String
                   |
                   | invokeExact("P", "a", "b")
                   v
             render("P", new String[] {"a", "b"})
```

Comparison:

| API | When Is Element Count Fixed? | Resulting Handle Type | Accepts Varying Argument Counts on `invoke`? |
|---|---|---|---|
| `asVarargsCollector(String[].class)` | At each adaptive call site | In our example remains `(String,String[])String` | Yes |
| `asCollector(String[].class, 2)` | At adapter creation: `2` elements | `(String,String,String)String` | No; fixed arity |
| `asFixedArity()` | Creates no element collector | Keeps current handle's type | No |

You can use `asSpreader(...)` to create an adapter in the reverse direction: taking an array and spreading it into a predetermined number of arguments for the target handle. With `exactlyTwo`:

```java
MethodHandle acceptsArray =
        exactlyTwo.asSpreader(String[].class, 2);

System.out.println(acceptsArray.type());
// (String,String[])String

String[] values = {"x", "y"};
String text = (String) acceptsArray.invokeExact("P", values);
System.out.println(text); // P:[x, y]
```

`asCollector` and `asSpreader` are useful adapters for frameworks with fixed signatures. They **differ semantically** from varargs-collector mode, even when sharing the end goal of converting between arrays and individual elements.

## 8. Java Methods Declared With `String...` and Handles Returned by `Lookup`

So far, the example deliberately declared `String[]` to start with a fixed-arity handle. What if the target method declares varargs in **the original Java source**?

```java
public static String declaredVarargs(String prefix, String... items) {
    return prefix + ":" + java.util.Arrays.toString(items);
}
```

At the bytecode and `MethodType` level, the trailing parameter is still `String[]`. However, the method metadata carries the varargs flag. When looking up a handle with `Lookup.findStatic(...)` for a method declared as varargs, the returned handle can directly support variable-arity mode under the `Lookup` contract:

```java
MethodHandle fromVarargsDeclaration =
        MethodHandles.lookup().findStatic(
                VarargsHandleDemo.class,
                "declaredVarargs",
                MethodType.methodType(
                        String.class, String.class, String[].class));

System.out.println(fromVarargsDeclaration.type());
// (String,String[])String

System.out.println(fromVarargsDeclaration.isVarargsCollector());
// true
```

This snippet assumes `declaredVarargs` was added to `VarargsHandleDemo`. APIs that look up or convert from reflection metadata, such as `unreflect(...)`, should also have their variable-arity flag verified per the target member's contract. Therefore:

- Do not infer varargs state merely from seeing a trailing `String[]` parameter.
- Inspect `isVarargsCollector()` on the **actual handle**.
- When a framework interface demands fixed arity, call `asFixedArity()` explicitly.
- When you want to accept separate elements and the handle is not yet a varargs collector, call `asVarargsCollector(...)` with a valid trailing array type.

### Do Not Confuse With Java Overload Resolution

When writing `declaredVarargs("P", "a", "b")` in regular Java code, **the compiler** sees all overloads and can apply Java language varargs rules to pick the call.

When using `MethodHandle`, the handle has already locked onto **one target method** during lookup. `asVarargsCollector(...)` changes only how call-site arguments are packed into the trailing array parameter; it **does not re-resolve a different overload** based on the new argument count or types. If you need a different target, you must hold a handle pointing to that target.

## 9. Applicability Conditions and Error Categories

`asVarargsCollector(arrayType)` applies only when the handle's type structure permits the specified array type at the trailing parameter. In our example, the handle ends with `String[]` and uses `String[].class`, satisfying the condition.

Do not assume every handle can arbitrarily become a varargs collector:

```java
MethodHandle twice = MethodHandles.lookup().findStatic(
        MathOps.class,
        "twice",
        MethodType.methodType(int.class, int.class));

// Invalid if wanting int[] collection when target lacks
// a suitable trailing parameter to accept the array.
// twice.asVarargsCollector(int[].class);
```

This snippet merely illustrates the type condition; `MathOps` is assumed to hold a matching static method. In real programs, when a request fails `asVarargsCollector` requirements, creating the adapter throws `IllegalArgumentException`.

### Classifying Errors by Phase

| Phase | Issue | Typical Symptom |
|---|---|---|
| Handle lookup | Wrong name, wrong parameter types, or insufficient privileges | `NoSuchMethodException`, `IllegalAccessException` |
| Creating varargs collector | Requested array type invalid or incompatible with trailing parameter | `IllegalArgumentException` |
| Creating fixed-count collector | Invalid `arrayLength` or incompatible type | `IllegalArgumentException` |
| Calling `invokeExact` | Argument count/types or return type at call site mismatches `type()` | `WrongMethodTypeException` |
| Calling `invoke` on fixed handle | Attempting to pack multiple arguments into an array on a non-collector handle | Typically `WrongMethodTypeException` |
| Conversion during invoke/adapt | Value cannot convert to required element type | Potentially `ClassCastException` or related conversion exception |
| Executing target method | `render` / target logic throws an error itself | Target exception propagates directly to caller |

With `MethodHandle`, `invokeExact(...)` and `invoke(...)` generally propagate exceptions thrown by the target method **directly**, without wrapping them the way `Method.invoke(...)` wraps in `InvocationTargetException`. Separate adapter errors from target business logic errors.

**Do not use `asFixedArity()` to skip permission checks:** member lookup privileges are determined when creating the handle via `Lookup`, while these adapters adjust only invocation behavior. Nor do they alter the target class, object state, or thread-safety of the invoked logic.

## 10. Application Scenario: Framework Invoking Plugins With Argument Arrays

Suppose a framework exposes an API:

```java
interface TaskInvoker {
    String execute(String category, String[] arguments) throws Throwable;
}
```

The framework receives a `MethodHandle` pointing to `(String,String[])String`. If the calling layer already builds an array from JSON payloads or RPC protocols, keep **fixed arity**:

```java
MethodHandle stable = incomingHandle.asFixedArity();

String[] arguments = {"--verbose", "--dry-run"};
String value = (String) stable.invokeExact("build", arguments);
```

This makes the "category + single arguments array" contract easy to verify, immune to callers accidentally passing individual elements or confusing a single value with a list of values. If the system also needs a convenience API for callers with loose arguments, expose a separate varargs collector:

```java
MethodHandle flexible =
        stable.asVarargsCollector(String[].class);

String value = (String) flexible.invoke(
        "build", "--verbose", "--dry-run");
```

Both approaches can invoke **the exact same target logic**, while presenting different call-site parameter contracts. Choose the mode based on data shape at the API boundary, not on expectations that varargs is always faster or always simpler. For frequently invoked paths, cache appropriate handles/adapters and measure on the deployment JDK rather than guessing performance numbers from method names.

## 11. Contract Verification Suite on Current JDKs

You can write verification checks for `VarargsHandleDemo` from section 3 using these observable conditions:

| Test Case | Operation | Expected Result |
|---|---|---|
| Initial handle type | `fixed.type()` | `(String,String[])String` |
| Initial mode | `fixed.isVarargsCollector()` | `false` because `render` declared `String[]` |
| Enable varargs collector | `fixed.asVarargsCollector(String[].class)` | `isVarargsCollector() == true` |
| Type after enabling | Compare `fixed.type()` and `variable.type()` | Equal in this example |
| Call with 0 items after prefix | `(String) variable.invoke("P")` | `P:[]` |
| Call with 2 loose items | `(String) variable.invoke("P","a","b")` | `P:[a, b]` |
| Call with array | `(String) variable.invokeExact("P", values)` | Reads array elements accurately |
| Invalid `invokeExact` | `(String) variable.invokeExact("P","a","b")` | `WrongMethodTypeException` |
| Disable varargs collection | `variable.asFixedArity()` | `isVarargsCollector() == false` |
| Fixed receives loose items | `(String) fixedAgain.invoke("P","a","b")` | Does not pack; throws type error |
| Fixed-count collector | `fixed.asCollector(String[].class, 2)` | `type() == (String,String,String)String` |
| Java method declaring `String...` | Lookup `declaredVarargs` | Verify `isVarargsCollector() == true` |

A few direct assertions assuming `fixed`, `variable`, and `fixedAgain` exist:

```java
if (fixed.isVarargsCollector()) {
    throw new AssertionError("fixed must not be varargs");
}
if (!variable.isVarargsCollector()) {
    throw new AssertionError("variable must collect varargs");
}
if (fixedAgain.isVarargsCollector()) {
    throw new AssertionError("asFixedArity must disable collection");
}
if (!variable.type().equals(fixed.type())) {
    throw new AssertionError("Unexpected method type");
}

String text = (String) variable.invoke("P", "a", "b");
if (!"P:[a, b]".equals(text)) {
    throw new AssertionError(text);
}
```

When running tests, handle `Throwable` appropriately for the test context. If a target passes through multiple adapters (`asType`, `bindTo`, `asCollector`), print `handle.type()` and `isVarargsCollector()` **after every step**. That is much more reliable than inspecting Java target source and guessing the handle's state.

## 12. Self-Check Questions

1. Two handles both have type `(String,String[])String`. Why does one accept `invoke("P","a","b")` while the other does not?
2. Why can `variable.invokeExact("P","a","b")` still throw `WrongMethodTypeException` even though `variable.isVarargsCollector()` is `true`?
3. Does `asFixedArity()` turn the trailing `String[]` parameter into `String`? What capability does it actually remove?
4. How does `asCollector(String[].class, 2)` differ from `asVarargsCollector(String[].class)` regarding when the element count to collect is decided?
5. When a Java method declares `String...`, which property of the handle returned by `findStatic` should you check instead of guessing from the array signature?
6. When a system already holds an argument array parsed from JSON, why does a fixed-arity handle usually provide an easier-to-verify input contract?

**Key Takeaways:** `asVarargsCollector()` enables **collecting trailing arguments on adaptive invocations**; `asFixedArity()` restores **fixed arity**. Both must be understood alongside `handle.type()`, `isVarargsCollector()`, and choosing `invoke` vs. `invokeExact`. Java source varargs and variable-arity `MethodHandle`s are related yet **must not be conflated**.
