# Null Arguments with Explicit Static Type and Null Receivers

## 1. Objectives and Scope

This lesson belongs to the **MethodHandle** chapter of the **JAVA_VERSION_JAVA18** module. The module explores features from Java 18 that remain useful on modern JDKs—alongside default UTF-8, the Simple Web Server, and Javadoc snippets—while practicing how to verify API contracts for name resolution, reflection, and `MethodHandle`. The focus here is two easily confused scenarios: passing a **`null` value with an explicit static type** and passing **`null` in the receiver position** of an instance method handle.

A `MethodHandle` in `java.lang.invoke` is an object with a `MethodType` specifying the exact list of parameter types and return type. Unlike ordinary Java method calls where the compiler selects an overload, a resolved and stored handle has one concrete type. It is the type **at the call site** that determines whether an `invokeExact` call is valid; the `null` value itself is only evaluated once execution reaches argument passing or method invocation.

After studying this lesson, you will be able to:

- Identify the parameters and return type of `MethodHandle.type()`, especially the receiver parameter for instance methods.
- Use explicit casts such as `(String) null` to fix the static type at an `invokeExact` call site.
- Distinguish `WrongMethodTypeException`, `ClassCastException`, `NullPointerException`, and exceptions thrown by the target method itself.
- Verify the differences among `invokeExact`, `invoke`, and a handle adapted via `asType`.
- Explain why `null` can be a valid argument for a reference parameter, whereas a `null` receiver on an instance method handle leads to failure.
- Avoid inferring behavior from legacy APIs or JVM implementation details not guaranteed by public contracts.

## 2. `MethodType` and Static Types at the Call Site

Suppose we have a static method:

```java
static String describe(String text) {
    return text == null ? "<null>" : "[" + text + "]";
}
```

We can obtain a handle using:

```java
MethodHandles.Lookup lookup = MethodHandles.lookup();

MethodHandle describe = lookup.findStatic(
        Example.class,
        "describe",
        MethodType.methodType(String.class, String.class));
```

The handle's type is **`(String)String`**: takes exactly one `String`, returns `String`. `MethodType` does not store a separate type for `null`. Because `String` is a reference type, an argument whose value is `null` can be passed into the method; the target method decides how to handle it.

In an `invokeExact` call, the JVM requires the **call-site** type to match the handle's `MethodType` exactly, including **all parameter types and the result type**. Even though both have runtime value `null`, the following two expressions produce different static types:

```java
String a = (String) describe.invokeExact((String) null);

// Call-site signature is (Object)String, mismatching (String)String.
String b = (String) describe.invokeExact((Object) null);
```

The first statement is valid and returns `"<null>"`. The second compiles, yet at runtime throws `WrongMethodTypeException` because the call-site argument type is `Object` instead of `String`. **The actual runtime value in both cases is `null`**; what separates them is the static type determined at compile time.

Do not rely on uncast `invokeExact(null)` in examples requiring exact verification: how an uncast `null` expression is typed at the call site may not match the expected descriptor. Write `(String) null` explicitly (or a typed variable `String value = null`) so both the reader and compiler see the target type clearly.

### The result type must match too

```java
// Right: call site expects String.
String value = (String) describe.invokeExact((String) null);

// Wrong result type: call site expects Object, handle returns String.
Object wider = describe.invokeExact((String) null);
```

The second statement throws `WrongMethodTypeException`: for `invokeExact`, `String` being a subtype of `Object` is **not enough** to automatically adjust the return type. An explicit `(String)` cast on the result sets the return type of the signature-polymorphic call. If you want to receive the result as `Object` with adaptation, use `invoke` or build an appropriately typed adapter.

In particular, an `invokeExact` call written as a statement discarding its return value has a call site expecting `void`. When the handle actually returns `String` or `int`, discarding the value this way is not equivalent to a normal Java call; it triggers a method type error. Therefore the examples store results into properly typed variables.

## 3. Three "null" Cases to Distinguish

| Scenario | Example | What Determines the Outcome |
| --- | --- | --- |
| `null` as argument to a **static method** taking a reference type | `describe.invokeExact((String) null)` | Call-site type matches; `describe`'s logic can accept null |
| `null` as the **receiver** of an instance method | `length.invokeExact((String) null)` | Matches handle type, yet no real instance exists to invoke on; throws `NullPointerException` |
| The **`MethodHandle` variable itself is null** | `MethodHandle absent = null; absent.invokeExact(...)` | No handle object to invoke on, so throws `NullPointerException` |
| `null` entering a primitive parameter via conversion | `twice.invoke((Integer) null)` with `int` target | Unboxing `null` `Integer` to `int` fails with `NullPointerException` |
| `null` with wrong static type in `invokeExact` | `describe.invokeExact((Object) null)` | Call-site type mismatch `WrongMethodTypeException`, even though value is null |

Key takeaway: **null is a value; static type, receiver position, and call-site conversion are three separate concepts**. Merely seeing `null` in code is insufficient to predict the exception type.

## 4. How Do `invokeExact` and `invoke` Handle null Differently?

Both `MethodHandle.invokeExact` and `MethodHandle.invoke` are *signature-polymorphic* methods; the compiler lets them express argument/return shapes matching each call site. Main differences:

- `invokeExact` requires the call-site descriptor to **match the handle's `MethodType` exactly**. It never inserts type conversions just to make a call match.
- `invoke` permits adaptations supported by `MethodHandle.asType` between the call-site type and the handle type. Reference conversions may involve casts; primitive conversions may involve boxing, unboxing, or valid widening.
- `asType(MethodType)` returns a handle adapted to a new type (when possible). You can still call **`invokeExact`** on the new handle once your call site matches the new type.

With a `(String)String` handle:

```java
// Exact match: (String)String.
String exact = (String) describe.invokeExact((String) null);

// invoke can adapt from (Object)String to (String)String.
// Casting a null Object to String still yields null.
String generic = (String) describe.invoke((Object) null);

// Adapt the handle to (Object)String before calling exact.
MethodHandle adapted = describe.asType(
        MethodType.methodType(String.class, Object.class));

String adjusted = (String) adapted.invokeExact((Object) null);
```

In all three succeeding lines, `describe` receives `null` and returns `"<null>"`. Yet adaptation capability **is not arbitrary coercion**:

```java
// Object argument holds Integer, which cannot cast to String.
String bad = (String) describe.invoke((Object) Integer.valueOf(7));
```

This case throws `ClassCastException` when the adapter attempts to cast the `Object` argument to `String`, before the body of `describe` executes.

`WrongMethodTypeException` is a subtype of `RuntimeException` indicating that a call or handle type is incompatible with the requested descriptor. `ClassCastException` and `NullPointerException` can occur **during adaptation or target execution**. Record the exact failure stage instead of lumping them together as "MethodHandle rejects null."

### Contrasting Example with a Primitive Parameter

Suppose we have:

```java
static int twice(int x) {
    return x * 2;
}
```

The resolved handle has type `(int)int`:

```java
MethodHandle twiceHandle = lookup.findStatic(
        Example.class, "twice",
        MethodType.methodType(int.class, int.class));

int ok = (int) twiceHandle.invokeExact(4); // 8

// invoke adapts (Integer)int -> (int)int via unboxing;
// unboxing a null Integer throws NullPointerException.
int bad = (int) twiceHandle.invoke((Integer) null);
```

Here `null` is in an **ordinary argument**, not a receiver. `int` is primitive and has no valid null value. Before entering `twice`, the adapter must unbox an `Integer` and cannot unbox `null`.

If you replace `invoke` with `invokeExact((Integer) null)`, the call-site type no longer matches `(int)int`; the call fails in the `WrongMethodTypeException` branch instead of reaching unboxing.

## 5. Null Receiver: Type Matches, Yet No Object Exists to Invoke On

For instance method `String.length()`, the lookup:

```java
MethodHandle length = lookup.findVirtual(
        String.class,
        "length",
        MethodType.methodType(int.class));
```

returns a handle of type **`(String)int`**. The first `String` parameter **is the receiver**. This contrasts with `findStatic`, which has no implicit receiver.

```java
int n = (int) length.invokeExact("Java"); // 4

// Call site has matching type (String)int, yet receiver is null.
int missing = (int) length.invokeExact((String) null);
```

The second line has a completely valid static type; it fails at runtime because an instance method call lacks a receiver object, throwing `NullPointerException`. **Do not conclude that every `null` passed to a `MethodHandle` causes `WrongMethodTypeException`.** Here the bug is not in the type; the `null` receiver is the cause.

If you write:

```java
int wrong = (int) length.invokeExact((Object) null);
```

the call site now has type `(Object)int`. Then `invokeExact` fails during type matching with `WrongMethodTypeException`. The fact that the runtime receiver value is still `null` does not erase the difference between the two cases.

Also distinguish:

```java
MethodHandle absent = null;
int value = (int) absent.invokeExact("Java");
```

`absent` is the **`MethodHandle` object itself** and is `null`; this is a handle dereference failure, distinct from passing a `null` receiver to a valid handle. Having a non-null handle is the first prerequisite before considering argument types and values.

### Relationship with Reflection

In reflection, `Method.invoke(receiver, arguments)` supplies the receiver as a separate API parameter. With a `MethodHandle` returned by `findVirtual`, the receiver appears as the **first parameter in `MethodType`**. Thus when reading handle type logs, identify which parameter is the receiver to interpret null failures correctly.

When a target method throws an exception, `MethodHandle.invokeExact` or `invoke` generally propagates the target's exception directly to the caller; it does not wrap errors in `InvocationTargetException` like `Method.invoke`. Consequently, a `NullPointerException` during a method handle call should not be diagnosed as a reflection wrapper error.

## 6. Self-Contained Java Example Verifying Four Branches

The following program uses APIs supported on JDK 18 and later; it requires no external libraries, DNS, or private member access. It obtains valid handles and intentionally exercises each case: exact match with normal null, wrong static type in `invokeExact`, null receiver, `invoke` adapting from `Object`, and null passing through unboxing.

Save as `NullMethodHandleDemo.java`:

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.invoke.WrongMethodTypeException;

public class NullMethodHandleDemo {
    public static String describe(String value) {
        return value == null ? "<null>" : "[" + value + "]";
    }

    public static int twice(int number) {
        return number * 2;
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Throwable {
        MethodHandles.Lookup lookup = MethodHandles.lookup();

        MethodHandle describe = lookup.findStatic(
                NullMethodHandleDemo.class,
                "describe",
                MethodType.methodType(String.class, String.class));

        MethodHandle length = lookup.findVirtual(
                String.class,
                "length",
                MethodType.methodType(int.class));

        MethodHandle twice = lookup.findStatic(
                NullMethodHandleDemo.class,
                "twice",
                MethodType.methodType(int.class, int.class));

        require(describe.type().equals(
                    MethodType.methodType(String.class, String.class)),
                "Unexpected type of describe");
        require(length.type().equals(
                    MethodType.methodType(int.class, String.class)),
                "Virtual handle must have receiver parameter");

        // 1. null in reference parameter, static type String:
        String direct = (String) describe.invokeExact((String) null);
        require("<null>".equals(direct), "Null argument was not accepted");
        System.out.println("reference-null=OK:" + direct);

        // 2. Also null, yet call-site type is Object:
        try {
            String ignored = (String) describe.invokeExact((Object) null);
            throw new AssertionError("Expected WrongMethodTypeException");
        } catch (WrongMethodTypeException expected) {
            System.out.println("exact-object-null=WrongMethodTypeException");
        }

        // 3. invoke can adapt Object -> String, null remains valid:
        String generic = (String) describe.invoke((Object) null);
        require("<null>".equals(generic), "invoke adaptation failed");
        System.out.println("invoke-object-null=OK:" + generic);

        // 4. asType creates a new handle with exact signature (Object)String:
        MethodHandle adapted = describe.asType(
                MethodType.methodType(String.class, Object.class));
        String adjusted = (String) adapted.invokeExact((Object) null);
        require("<null>".equals(adjusted), "asType adaptation failed");
        System.out.println("adapted-exact-null=OK:" + adjusted);

        // 5. Instance method: first parameter is String receiver.
        int validLength = (int) length.invokeExact("Java");
        require(validLength == 4, "Unexpected length");
        try {
            int ignored = (int) length.invokeExact((String) null);
            throw new AssertionError("Expected null receiver failure");
        } catch (NullPointerException expected) {
            System.out.println("null-receiver=NullPointerException");
        }

        // 6. Primitive parameter: null Integer must unbox to int.
        try {
            int ignored = (int) twice.invoke((Integer) null);
            throw new AssertionError("Expected null unboxing failure");
        } catch (NullPointerException expected) {
            System.out.println("null-unboxing=NullPointerException");
        }

        // 7. Null MethodHandle object, distinct from null receiver.
        MethodHandle absent = null;
        try {
            String ignored = (String) absent.invokeExact((String) null);
            throw new AssertionError("Expected null MethodHandle failure");
        } catch (NullPointerException expected) {
            System.out.println("null-handle=NullPointerException");
        }

        System.out.println("PASS");
    }
}
```

Compile and run with JDK 18 or later:

```bash
javac NullMethodHandleDemo.java
java NullMethodHandleDemo
```

Expected output, excluding stack trace details:

```text
reference-null=OK:<null>
exact-object-null=WrongMethodTypeException
invoke-object-null=OK:<null>
adapted-exact-null=OK:<null>
null-receiver=NullPointerException
null-unboxing=NullPointerException
null-handle=NullPointerException
PASS
```

This exercise uses `require` checks so it does not depend on enabling Java `assert`. Failure branches catch specific exception types and use purely local data.

### Why are timings not measured in this example?

This lesson verifies **type and null contracts**. Exception-throwing latency does not explain why a type, receiver, or adapter failed; a single run is skewed by class initialization, JIT warmup, and machine load. Verify handle types, invocation styles, and exception classes before designing any separate benchmark.

## 7. Quick Diagnostic Table

| Expression (assuming handles created above) | Call-Site Type | Expected Outcome |
| --- | --- | --- |
| `(String) describe.invokeExact((String) null)` | `(String)String` | Succeeds, target receives null |
| `(String) describe.invokeExact((Object) null)` | `(Object)String` | `WrongMethodTypeException` |
| `(String) describe.invoke((Object) null)` | `(Object)String`, with adaptation | Succeeds, casts null Object to null String |
| `(String) describe.invoke((Object) 7)` | `(Object)String`, with adaptation | `ClassCastException` casting Integer to String |
| `(String) adapted.invokeExact((Object) null)` | `(Object)String`, matches new handle | Succeeds |
| `(int) length.invokeExact((String) null)` | `(String)int` | `NullPointerException` due to null receiver |
| `(int) length.invokeExact((Object) null)` | `(Object)int` | `WrongMethodTypeException` |
| `(int) twice.invoke((Integer) null)` | `(Integer)int`, needs unboxing | `NullPointerException` unboxing null |
| `(String) absent.invokeExact((String) null)` when `absent == null` | Call site matches example | `NullPointerException` from null handle variable |

The table assumes the initial state matches the provided program, handles were not reassigned, and no other exceptions come from user code. A handle created via `asType` has its own type; check `adapted.type()` rather than continuing to reason from the original handle's type.

## 8. Common Traps When Testing Nulls

### 8.1. Comparing by value while forgetting static types

Two different casts produce two different call-site descriptors even when the runtime value is identical. Checking `value == null` cannot substitute for verifying `MethodHandle.type()`.

### 8.2. Assuming every `NullPointerException` comes from a receiver

If `invoke` must unbox a null `Integer` to `int`, it throws `NullPointerException` before the target runs. If a static target accepts a null `String` and calls `value.length()`, the NPE comes from the **target body**, despite having no receiver on the handle. Inspect the stack trace and call configuration to identify the source.

### 8.3. Forgetting the return type in `invokeExact`

A `MethodHandle` of type `(String)String` does not match call site `(String)Object` even though `String` is assignable to `Object` in ordinary Java. With `invokeExact`, cast or receive into the handle's exact return type.

### 8.4. Confusing target receiver with the handle itself

With `findVirtual`, `length.type()` includes the `String` receiver parameter. The variable `length` must itself be non-null to invoke. A null receiver and a null handle variable both throw `NullPointerException`, yet they are **two errors at two different layers**.

### 8.5. Relying on `invokeWithArguments` to conclude about `invokeExact`

`invokeWithArguments` is an API with its own argument-passing and adaptation policy. Its outcome does not prove descriptor validity at an `invokeExact` call site. To test static typing, call `invokeExact` directly with explicit casts and compare against `type()`.

### 8.6. Overlooking lookup access failures

If `findVirtual` or `findStatic` fails during lookup because a method is missing or inaccessible, that is separate from passing null into a valid handle. In the examples, handles point to accessible public methods so null behavior is cleanly isolated.

## 9. Practice Exercises

**Exercise 1 — Determine the failure before running.** Given a `MethodHandle` of type `(String)int` representing `String.length`, predict and explain:

```java
int a = (int) length.invokeExact((String) null);
int b = (int) length.invokeExact((Object) null);
int c = (int) length.invoke((Object) null);
```

*Hint:* `a` has matching descriptor yet null receiver so NPE; `b` mismatches `Object` vs. `String` so `WrongMethodTypeException`; `c` adapts null `Object` to null `String` and then fails at instance dispatch with NPE.

**Exercise 2 — Is a reference null always an error?** Write a static method `static String fallback(String text)` returning `"unknown"` when `text` is null. Obtain its `(String)String` handle; test `(String) handle.invokeExact((String) null)` and `(String) handle.invoke((Object) null)`. Both succeed because the target accepts null.

**Exercise 3 — Null unboxing.** Write a static method `static int square(int x)` and obtain its `(int)int` handle. Compare `(int) handle.invoke((Integer) null)` with `(int) handle.invokeExact((Integer) null)`. The first requires unboxing null; the second mismatches the descriptor. Record the two exceptions.

**Exercise 4 — Explicit adaptation.** From an original `(String)String` handle, call `asType(MethodType.methodType(String.class, Object.class))` to produce a `(Object)String` handle. Test `invokeExact((Object) null)` and `invokeExact((Object) Integer.valueOf(1))`. Contrast the succeeding null cast with the failing `Integer`-to-`String` cast.

**Exercise 5 — Reading logs.** A program logs both `WrongMethodTypeException` and `NullPointerException`. Make the log print `handle.type()`, describe each call site's static types in code, mark the receiver position, and note whether `invoke`, `invokeExact`, or `asType` was used. Only then conclude whether the failure stems from type mismatch, unboxing, null receiver, null handle, or target body.

## 10. Contract Takeaways

1. `MethodHandle.type()` describes both parameter types and return type; for instance method handles, the receiver is the **first parameter**.
2. `invokeExact` requires call-site static types to **match the handle's type completely**; `(String) null` and `(Object) null` produce different outcomes.
3. `null` is a valid value for reference types. If the target allows null, invocation can succeed cleanly.
4. A null receiver on an instance method call triggers `NullPointerException` when the call actually needs a target object; this differs from `WrongMethodTypeException` caused by descriptor mismatch.
5. `invoke` and `asType` can adapt types when conversions are supported, yet conversion can still throw `ClassCastException` or `NullPointerException`.
6. Null in the **`MethodHandle` variable**, null in the **receiver**, and null **unboxed to a primitive** are distinct causes and should be observed separately.
7. When verifying on modern JDKs, record handle type, call-site type, invocation method, where null appears, and exception class; do not rely on internals or outdated assumptions.

Understanding static types and where `null` resides helps you write reproducible `MethodHandle` tests, separate type errors from receiver errors, and read API contracts that remain valid on supported JDKs.
