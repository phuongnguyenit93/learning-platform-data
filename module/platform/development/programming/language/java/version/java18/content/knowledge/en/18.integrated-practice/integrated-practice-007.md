# Comparing an Operation via Direct Call, `Method.invoke()`, and `MethodHandle` Using Identical Data

## 1. Objective of the Integrated Practice Exercise

This lesson belongs to the **Integrated Practice** chapter of module **JAVA_VERSION_JAVA18**. The module examines Java 18 changes that remain useful on modern JDKs, including UTF-8 by default, Simple Web Server, Javadoc snippets, and API contract verification across name resolution, reflection, and `MethodHandle`. Here, we place **the exact same operation** behind three invocation mechanisms and compare observable evidence.

The three invocation paths:

1. **Direct:** invoke the method using standard Java syntax, e.g. `formatter.shorten(input, maxLength)`.
2. **Reflection:** look up `java.lang.reflect.Method` and call `method.invoke(formatter, input, maxLength)`.
3. **MethodHandle:** look up `java.lang.invoke.MethodHandle` via `MethodHandles.Lookup` and call `handle.invokeExact(formatter, input, maxLength)` with the exact call-site type.

The goal is not to prove which mechanism is always faster. A short timing test is skewed by class initialization, JIT, warm-up, and runtime environment; this lesson **compares contracts** regarding types, inputs, outputs, and exceptions.

After this lesson, you will be able to:

- Design a shared dataset and standardize observations to compare all three invocation paths.
- Explain receiver placement and parameter/return types in each API.
- Verify that all three calls yield identical outputs when executing the same method with the same valid arguments.
- Distinguish exceptions thrown by the target method body from member-lookup, access-check, invalid-argument, or call-site-type errors.
- Interpret `InvocationTargetException` in reflection versus direct exception propagation in `MethodHandle`.
- Avoid relying on deprecated APIs, needlessly opening private access, or generalizing from a single run.

## 2. Defining the Operation to Compare

We use a `Formatter` class with **one** public method that does not depend on network, current time, or shared mutable state:

```java
public static final class Formatter {
    public String shorten(String raw, int maxLength) {
        if (raw == null) {
            throw new IllegalArgumentException("raw must not be null");
        }
        if (maxLength < 0) {
            throw new IllegalArgumentException("maxLength must be >= 0");
        }

        String normalized = raw.strip().toUpperCase(Locale.ROOT);
        return normalized.length() <= maxLength
                ? normalized
                : normalized.substring(0, maxLength);
    }
}
```

Characteristics of this operation:

- `raw` is `String`; `maxLength` is primitive `int`; return type is `String`.
- `strip()` removes leading and trailing whitespace according to Java's whitespace rules. `Locale.ROOT` keeps uppercasing independent of the machine's default locale.
- Given `"  java  "` and `3`, the result is `"JAV"`.
- Given `raw == null`, **the target method itself** throws `IllegalArgumentException("raw must not be null")`.
- Given `maxLength < 0`, the method throws `IllegalArgumentException("maxLength must be >= 0")`.
- `substring(0, maxLength)` indexes UTF-16 code units of `String`. The test uses ASCII data so results are transparent; if slicing by code point or grapheme cluster is required, a different algorithm is needed.

For a fair comparison, keep the exact same `Formatter` instance, `raw`, and `maxLength` values across all three invocations. For stateful operations, three sequential calls would mutate state; you would need independent fixtures or resets. The sample class here is deterministic, avoiding that issue.

## 3. Three Invocation Models and Signature Declarations

### 3.1. Direct Call

```java
Formatter formatter = new Formatter();
String input = "  java  ";
int maxLength = 3;

String direct = formatter.shorten(input, maxLength);
```

The compiler knows the `Formatter` type, the `shorten(String, int)` signature, and the `String` return type. It checks argument types and selects the method according to Java rules at compile time.

### 3.2. Reflection via `Method.invoke`

```java
Method method = Formatter.class.getMethod(
        "shorten", String.class, int.class);

String reflected = (String) method.invoke(
        formatter, input, maxLength);
```

`getMethod` searches for a **public** method matching the name and **exact parameter types**. Here it matches `shorten(String, int)`; do not substitute `Integer.class` for `int.class` during lookup. `Method.invoke` takes the receiver as the first argument to the reflection API itself, followed by the arguments intended for the target.

`Method.invoke` returns `Object`, so caller code must cast to `String`. The primitive `maxLength` is boxed by Java when passed into `Object...`; reflection validly unboxes it to pass the `int` parameter to the target.

If `shorten`'s body throws an exception, reflection reports `InvocationTargetException` and exposes the original exception via `getCause()`.

### 3.3. `MethodHandle` via `findVirtual` and `invokeExact`

```java
MethodHandle handle = MethodHandles.lookup().findVirtual(
        Formatter.class,
        "shorten",
        MethodType.methodType(
                String.class, String.class, int.class));

String viaHandle = (String) handle.invokeExact(
        formatter, input, maxLength);
```

In `findVirtual`, `MethodType.methodType(String.class, String.class, int.class)` describes **the target's return type and declared parameters**, **excluding the receiver** from the type passed to `findVirtual`.

Once created, `handle.type()` **includes the receiver as the first parameter**:

```text
Method in Formatter:     String shorten(String raw, int maxLength)

findVirtual query:       (String, int)String
Created MethodHandle:    (Formatter, String, int)String
invokeExact call site:   (Formatter, String, int)String
```

The `(String) handle.invokeExact(...)` cast establishes the static return type at the call site as `String`. With `invokeExact`, **every** part of the call-site descriptor must match the handle's type, including receiver, parameters, and return type. Even when subtyping or boxing would work in ordinary Java, `invokeExact` does not perform implicit conversions.

When `shorten`'s body throws `IllegalArgumentException`, invoking through the handle propagates that exception directly to the caller, **without wrapping it in `InvocationTargetException` by default**.

## 4. Contract Comparison Table

| Aspect | Direct Call | `Method.invoke` | `MethodHandle.invokeExact` |
| --- | --- | --- | --- |
| How target is resolved | Compiled from source call site | `Method` lookup by name + parameter types | Handle lookup via `Lookup` + `MethodType` |
| Receiver placement | `formatter.shorten(...)` | First argument to `Method.invoke` | First parameter in handle type returned by `findVirtual` |
| API return type | `String` | `Object`, caller casts | Call-site descriptor must exactly match `String` |
| `int` parameter | Passed as `int` per Java signature | Passed via `Object...`, boxing/unboxing applied | `invokeExact` call site requires exact `int` |
| Wrong argument type | Usually caught at compile time | Can throw `IllegalArgumentException` directly from reflection | Can throw `WrongMethodTypeException` at `invokeExact` |
| Exception from target body | Propagated directly | Wrapped in `InvocationTargetException` | Propagated directly |
| Access checks | Java compile/runtime access rules | Reflective access checks at call time | Lookup privileges checked when creating handle, then invoked via handle |
| Best suited for | Code with compile-time known types | Tools inspecting/calling metadata at runtime | Dynamic pipelines with explicit `MethodType` and adapters as needed |

**Table scope:** This describes `invokeExact` on a handle obtained via `findVirtual`. `MethodHandle.invoke` has broader type-adaptation rules; `MethodHandle.asType` produces an adapted handle. Never use results from `invoke` to claim an `invokeExact` descriptor is valid.

## 5. Complete Program: Comparing Both Outputs and Exceptions

The following program uses only standard Java APIs still supported on JDK 18 and later. It tests **the same dataset** across all three paths and intentionally distinguishes target exceptions from invocation-mechanism errors.

Save as `CompareInvocationPaths.java`:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.Locale;

public class CompareInvocationPaths {
    public static final class Formatter {
        public String shorten(String raw, int maxLength) {
            if (raw == null) {
                throw new IllegalArgumentException("raw must not be null");
            }
            if (maxLength < 0) {
                throw new IllegalArgumentException("maxLength must be >= 0");
            }
            String normalized = raw.strip().toUpperCase(Locale.ROOT);
            return normalized.length() <= maxLength
                    ? normalized
                    : normalized.substring(0, maxLength);
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Throwable {
        Formatter formatter = new Formatter();
        String input = "  java  ";
        int maxLength = 3;

        Method method = Formatter.class.getMethod(
                "shorten", String.class, int.class);

        MethodHandle handle = MethodHandles.lookup().findVirtual(
                Formatter.class,
                "shorten",
                MethodType.methodType(
                        String.class, String.class, int.class));

        require(handle.type().equals(
                MethodType.methodType(
                        String.class, Formatter.class,
                        String.class, int.class)),
                "Unexpected virtual MethodHandle type");

        // Same receiver, same valid data, same target.
        String direct = formatter.shorten(input, maxLength);
        String reflected =
                (String) method.invoke(formatter, input, maxLength);
        String viaHandle =
                (String) handle.invokeExact(formatter, input, maxLength);

        require("JAV".equals(direct), "Unexpected reference result");
        require(direct.equals(reflected), "Reflection result mismatch");
        require(direct.equals(viaHandle), "MethodHandle result mismatch");

        System.out.println("direct=" + direct);
        System.out.println("reflection=" + reflected);
        System.out.println("handle=" + viaHandle);
        System.out.println("success=PASS");

        // Same invalid data: null statically typed as String.
        String invalidInput = null;

        try {
            formatter.shorten(invalidInput, maxLength);
            throw new AssertionError("Direct call should fail");
        } catch (IllegalArgumentException expected) {
            require("raw must not be null".equals(expected.getMessage()),
                    "Unexpected direct cause");
            System.out.println("direct-failure=IllegalArgumentException");
        }

        try {
            method.invoke(formatter, invalidInput, maxLength);
            throw new AssertionError("Reflection call should fail");
        } catch (InvocationTargetException wrapped) {
            Throwable original = wrapped.getCause();
            require(original instanceof IllegalArgumentException,
                    "Unexpected reflection cause type");
            require("raw must not be null".equals(original.getMessage()),
                    "Unexpected reflection cause message");
            System.out.println(
                    "reflection-failure=InvocationTargetException"
                    + " -> IllegalArgumentException");
        }

        try {
            String ignored =
                    (String) handle.invokeExact(
                            formatter, invalidInput, maxLength);
            throw new AssertionError("MethodHandle call should fail");
        } catch (IllegalArgumentException expected) {
            require("raw must not be null".equals(expected.getMessage()),
                    "Unexpected MethodHandle cause");
            System.out.println("handle-failure=IllegalArgumentException");
        }

        // This tests CALL-SITE TYPE mismatch, not a target bug.
        // Second argument has static type Object, while handle requires String.
        try {
            String ignored =
                    (String) handle.invokeExact(
                            formatter, (Object) input, maxLength);
            throw new AssertionError("Expected WrongMethodTypeException");
        } catch (WrongMethodTypeException expected) {
            System.out.println(
                    "handle-wrong-type=WrongMethodTypeException");
        }

        // Reflection argument type mismatch surfaces directly, because
        // target expects String while caller supplies Integer.
        try {
            method.invoke(formatter, Integer.valueOf(17), maxLength);
            throw new AssertionError("Expected argument type mismatch");
        } catch (IllegalArgumentException expected) {
            System.out.println(
                    "reflection-wrong-type=IllegalArgumentException");
        }

        System.out.println("PASS");
    }
}
```

Compile and run:

```bash
javac CompareInvocationPaths.java
java CompareInvocationPaths
```

Expected output:

```text
direct=JAV
reflection=JAV
handle=JAV
success=PASS
direct-failure=IllegalArgumentException
reflection-failure=InvocationTargetException -> IllegalArgumentException
handle-failure=IllegalArgumentException
handle-wrong-type=WrongMethodTypeException
reflection-wrong-type=IllegalArgumentException
PASS
```

The `require` checks catch mismatches without enabling the `assert` keyword at runtime. The program uses local data and needs no network, DNS, default locale, or private member access.

### Reading the Two Type-Mismatch Tests

The call:

```java
(String) handle.invokeExact(formatter, (Object) input, maxLength);
```

passes a value whose runtime class **is `String`**, yet the expression's static type is `Object`. `invokeExact` checks the call-site descriptor: `(Formatter, Object, int)String` does not equal `(Formatter, String, int)String`, so it throws `WrongMethodTypeException`. This is **not a data error inside `shorten`**.

Meanwhile:

```java
method.invoke(formatter, Integer.valueOf(17), maxLength);
```

passes an `Integer` in the `String` position. Reflection sees it cannot convert that argument to invoke `shorten`, so `IllegalArgumentException` is thrown **directly** by `Method.invoke`; no `InvocationTargetException` occurs because the method body never ran.

Both tests are placed after the "same data" comparison so invocation-path errors are never confused with target errors.

## 6. Same Target Exception, Three Propagation Paths

The error dataset `invalidInput = null` and `maxLength = 3` does not change between calls. Because the target checks `raw == null` first, all three paths reach the exact same branch:

```text
Same Formatter instance, input = null, maxLength = 3
                       |
       +---------------+----------------+
       |               |                |
  direct call      Method.invoke     MethodHandle.invokeExact
       |               |                |
  shorten()        shorten()          shorten()
       |               |                |
  throw IllegalArgumentException("raw must not be null")
       |               |                |
  IllegalArgumentException           IllegalArgumentException
                  |
            InvocationTargetException
            cause = IllegalArgumentException
```

The diagram highlights **exception wrapping** at the caller boundary:

- **Direct call:** `shorten`'s `IllegalArgumentException` propagates directly.
- **`Method.invoke`:** `shorten`'s body throws `IllegalArgumentException`; reflection wraps it in `InvocationTargetException`. Inspect `getCause()` to verify the original error type and message.
- **`MethodHandle.invokeExact`:** the target exception propagates directly, matching direct calls in exception wrapping.

Do not conclude that every failure from `Method.invoke` is wrapped. Invalid arguments throw `IllegalArgumentException` directly, missing access throws `IllegalAccessException`, and `getMethod` throws `NoSuchMethodException` **before invocation**. Likewise, `findVirtual` can throw `NoSuchMethodException` or `IllegalAccessException` during handle creation, and `invokeExact` can throw `WrongMethodTypeException` on descriptor mismatches.

### Inspect `getCause()` Only When Wrapping Applies

Do not write a generic `catch (Exception)` that prints `getCause()` for all three paths. For `InvocationTargetException`, `getCause()` is the standard way to retrieve the target-thrown cause. For direct exceptions, the caught exception itself is the error to inspect. A `NullPointerException` from a null receiver must also be distinguished from a `NullPointerException` thrown inside the target body by examining context and stack traces.

## 7. Type and Access Distinctions to Preserve When Extending Tests

### 7.1. Signature Lookup Does Not Apply Arbitrary Boxing

```java
// Correct: second parameter is declared as int.
Formatter.class.getMethod("shorten", String.class, int.class);

// Wrong unless an overload with Integer also exists.
Formatter.class.getMethod("shorten", String.class, Integer.class);
```

In `findVirtual`, the corresponding `MethodType` must likewise specify `int.class`. The fact that `Method.invoke` accepts an `Integer` and unboxes it to `int` belongs to **invocation time** and does not alter exact signature matching during `Method`/`MethodHandle` lookup.

### 7.2. Receiver Sits in Different Positions

For an instance method:

```text
Direct:          formatter.shorten(input, maxLength)
Reflection:      method.invoke(formatter, input, maxLength)
MethodHandle:    handle.invokeExact(formatter, input, maxLength)
                               ^
                      first argument is receiver
```

`Method.getParameterTypes()` returns `[String.class, int.class]`, because the receiver **is excluded from the declared parameter list**. `handle.type().parameterArray()` for a handle from `findVirtual` is `[Formatter.class, String.class, int.class]`, because the receiver is the leading parameter in the handle's type.

If `formatter == null`, all three paths can throw `NullPointerException` via their respective mechanics, yet that must never be misattributed as "`raw` argument is null". A null receiver and a null target argument are independent test scenarios; change only **one condition at a time**.

### 7.3. Access Control Differs by Mechanism

The sample class and `shorten` are `public` so the test focuses on results and exceptions. If you switch the target to `private`, additional checks apply:

- **Direct call:** the compiler enforces Java access rules against the calling class.
- **Reflection:** locating metadata via `getDeclaredMethod` does not guarantee `Method.invoke` is permitted. `canAccess` and `trySetAccessible` are governed by Java access and JPMS rules.
- **MethodHandle:** the `MethodHandles.Lookup` passed to `findVirtual` carries privileges from the lookup class and module configuration. An already-created handle shared elsewhere can be invoked using the handle's own capability; external callers do not automatically inherit the same lookup rights.

Using `setAccessible(true)` to force a comparison when access rules are unclear alters the experimental question. To compare invocation mechanisms cleanly, start with a contractually accessible public method.

### 7.4. `invoke` and Adapters Differ from `invokeExact`

`MethodHandle.invoke` performs type adaptations supported by `asType`. For example, if a variable has static type `Object` while holding a `String`, `invoke` can cast as needed to call the target. `invokeExact` requires the call-site type to match the handle's type exactly, including the return type.

If you also want to compare `invoke`, add it as a **separate test column**, recording the descriptor and conversions applied; never silently replace `invokeExact` with `invoke` and claim identical type behavior.

### 7.5. Beware of Stateful Methods and Side Effects

In this example, `shorten` is deterministic for identical arguments. If a target writes to a database, increments a counter, mutates an object, reads changing configuration, or makes network calls, three sequential calls produce **three side effects** and no longer share initial state. For an accurate comparison, use independent fixtures, controlled transactions, or appropriate fakes, and document what each invocation path verifies.

## 8. Designing an Evidence Table for Real Projects

Do not merely compare three result strings and conclude all contracts are identical. Record **lookup method, types, exceptions, and data**:

| Recorded Field | Example for This Lesson | Purpose |
| --- | --- | --- |
| JDK version | `Runtime.version()` at runtime | Fixes the observed environment |
| Target class and method | `Formatter.shorten(String, int)` | Confirms the same operation |
| Receiver | Same `formatter` instance | Avoids comparing across different objects |
| Valid input | `"  java  "`, `3` | Verifies `"JAV"` output |
| Target-error input | `null` typed as `String`, `3` | Verifies identical root cause |
| Reflection signature | `getMethod("shorten", String.class, int.class)` | Isolates lookup errors |
| Handle type | `(Formatter, String, int)String` | Verifies `invokeExact` descriptor |
| Normalized outcome | `String` or exception class/cause | Compares meaning across all three paths |
| Access conditions | `public`, run on classpath | Keeps JPMS rules out of the baseline test |

Test path selection diagram:

```mermaid
flowchart TD
    A[Pick same target and same data] --> B{Valid data?}
    B -->|Yes| C[Call direct, reflection, handle]
    C --> D[Compare return values and types]
    B -->|No| E[Call each path with same invalid data]
    E --> F[Normalize exception type and cause]
    D --> G[Verify contract conclusions]
    F --> G
    G --> H[Test lookup, access, and call-site type errors separately]
```

"Normalizing" here only compares **the semantic error from the target**; it must not erase the fact that reflection wrapped the exception. Reports should preserve both the caller-visible exception and the root cause.

## 9. Guided Extension Exercises

**Exercise 1 — Two valid datasets.** Run `shorten("  hello  ", 4)` and `shorten("java", 10)` across all three paths. Outputs are `"HELL"` and `"JAVA"`, respectively. Ensure every path uses the same instance and arguments before comparing.

**Exercise 2 — Negative-bound exception.** With `raw = "java"` and `maxLength = -1`, the body throws `IllegalArgumentException("maxLength must be >= 0")`. Compare direct call, `Method.invoke` (receiving `InvocationTargetException`), and `invokeExact`. Goal: prove **the same target cause**, even though caller-facing wrappers differ.

**Exercise 3 — Boxing in reflection.** Why does `Formatter.class.getMethod("shorten", String.class, Integer.class)` fail even though `method.invoke(formatter, "java", Integer.valueOf(3))` runs? Distinguish exact signature lookup from runtime argument conversion.

**Exercise 4 — `invokeExact` type mismatch.** Replace `String input` with `Object input = "  java  "` and write `(String) handle.invokeExact(formatter, input, maxLength)`. Predict `WrongMethodTypeException` and explain why the runtime value is still `String` while the call-site descriptor fails to match `(Formatter, String, int)String`.

**Exercise 5 — Comparing access errors.** Change the target method to `private` in a module layout you control. From another class, test a compile-time direct call, `getDeclaredMethod` + `canAccess`/`invoke`, and `findVirtual` with the caller's lookup. Record lookup/access errors separately rather than grouping them with "exceptions from method body".

**Exercise 6 — Never use a single run to rank speed.** To study performance, state a separate hypothesis, keep target and inputs constant, include warm-up, and collect sufficient samples on a fixed JDK and environment; a benchmarking harness like JMH is better suited than a single `System.nanoTime()`. This lesson draws conclusions strictly about **outputs and exception behavior**.

## 10. Takeaways

1. An operation can be called directly, via `Method.invoke`, or via `MethodHandle`; a fair comparison requires **the same target, same receiver, same data, and same initial state**.
2. Direct calls check signatures at compile time; reflection looks up `Method` by name and parameter types; `findVirtual` produces a handle with **the receiver first** in `MethodHandle.type()`.
3. `Method.invoke` returns `Object` and typically requires a cast; `invokeExact` requires **the static call-site types to match** for every parameter and the return type.
4. When the target throws an exception, direct calls and `MethodHandle` propagate the original exception; reflection wraps target-body exceptions in `InvocationTargetException`.
5. Wrong arguments to `Method.invoke` can throw `IllegalArgumentException` directly; wrong descriptors at `invokeExact` can throw `WrongMethodTypeException`. These are **not** two wrappers for the same target error.
6. Access control and type adapters are separate test dimensions. Start with a public method to verify the baseline before expanding carefully.
7. These contracts still apply on modern JDKs; verify them through observation and never assume every invocation path applies identical conversions or exception wrapping.

This exercise links reflection and `MethodHandle` through **a single operation** so learners clearly see what stays invariant in the target and what changes at the **invocation boundary**. This forms a foundation for verifying dynamic APIs, reading stack traces accurately, and designing resilient Java libraries.
