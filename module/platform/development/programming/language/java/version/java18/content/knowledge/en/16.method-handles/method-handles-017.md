# Exceptions Thrown by Target Methods via Handles and Differences from InvocationTargetException

## 1. Why Does the Same Method Have Two Ways of Receiving Exceptions?

Suppose a business method validates input data and throws a checked exception:

~~~java
public static String normalize(String input) throws InvalidInputException {
    if (input == null || input.isBlank()) {
        throw new InvalidInputException("input must not be blank");
    }
    return input.trim();
}
~~~

If called via `java.lang.reflect.Method.invoke(...)`, an exception thrown by the **target method body** will be wrapped in `java.lang.reflect.InvocationTargetException`. Calling code must call `getCause()` to obtain the original cause.

If the same method is called via `java.lang.invoke.MethodHandle.invokeExact(...)` or `MethodHandle.invoke(...)`, an exception thrown by the **target method** will be propagated directly, without being automatically wrapped in `InvocationTargetException` by these two handle invocation methods.

~~~text
Called via java.lang.reflect.Method.invoke(...)
       |
       v
    normalize(" ")
       |
       +--> throws InvalidInputException
                    |
                    v
          InvocationTargetException
                    |
                    +--> getCause() = InvalidInputException

Called via MethodHandle.invokeExact(...) / invoke(...)
       |
       v
    normalize(" ")
       |
       +--> throws InvalidInputException directly
~~~

**Key point:** The exception-wrapping rule is a contract of the **method-invocation** API, not a mandatory property of the target method. When migrating a library from reflection `Method.invoke` to `MethodHandle`, exception catching and propagation must change accordingly.

This lesson belongs to the **MethodHandle** chapter of the Java 18 module. `MethodHandle` and `InvocationTargetException` are APIs still used on modern JDKs. The content focuses on how to verify the current exception contract without relying on JDK internal access tricks.

## 2. Comparing the Contracts of Both Invocation Mechanisms

| Aspect | `Method.invoke(...)` | `MethodHandle.invokeExact(...)` / `invoke(...)` |
| --- | --- | --- |
| Invoking member | Invoked via a `Method` object obtained through reflection | Invoked via a `MethodHandle` object with a matching invocation type |
| Exception thrown by **target method code** | Wrapped in `InvocationTargetException` | Escapes directly, with the original `Throwable` type |
| Finding business cause | `InvocationTargetException.getCause()` or `getTargetException()` | Catch the appropriate exception directly |
| Wrong argument type or invocation form | May throw `IllegalArgumentException` from the reflection mechanism, before entering the target method | `invokeExact` usually throws `WrongMethodTypeException` if the call-site type does not match; `invoke` may encounter conversion errors |
| Missing access permissions | `IllegalAccessException` at invoke time | `IllegalAccessException` may occur **when creating the handle** via a lookup operation |
| Catching checked exceptions in source code | `Method.invoke` declares reflection's own checked exceptions, including `InvocationTargetException` | `invoke` and `invokeExact` declare `throws Throwable`, even if the target method declares only one specific checked exception |
| Return and parameter types | Runtime checks the argument list received by `Method.invoke` | `MethodType` and the call-site type determine matching or adaptation |

This table covers the direct invocation APIs above. A handle can be combined with an adapter such as `catchException` to **actively** catch or transform errors; that is explicitly programmed behavior, not a default wrapper of `invokeExact`.

An `InvocationTargetException` **can** still appear when invoking via a method handle if **the target method itself or an application-written adapter** explicitly throws that exception type. Do not interpret “MethodHandle does not wrap `InvocationTargetException`” as “there can never be an `InvocationTargetException` object on a MethodHandle call path”.

## 3. Complete Program Contrasting Both Invocation Paths

The following `ExceptionPropagationDemo.java` file has a single target method, invoked sequentially via reflection `Method.invoke` and via `MethodHandle.invokeExact`.

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public class ExceptionPropagationDemo {

    public static class InvalidInputException extends Exception {
        public InvalidInputException(String message) {
            super(message);
        }
    }

    public static String normalize(String input)
            throws InvalidInputException {
        if (input == null || input.isBlank()) {
            throw new InvalidInputException("input must not be blank");
        }
        return input.trim();
    }

    public static void main(String[] args) throws Throwable {
        String invalid = " ";

        // Approach 1: java.lang.reflect.Method
        Method method = ExceptionPropagationDemo.class.getMethod(
                "normalize", String.class);

        try {
            method.invoke(null, invalid); // null: static method
        } catch (InvocationTargetException wrapper) {
            Throwable cause = wrapper.getCause();
            System.out.println("reflection wrapper: "
                    + wrapper.getClass().getSimpleName());
            System.out.println("reflection cause: "
                    + cause.getClass().getSimpleName()
                    + ": " + cause.getMessage());
        }

        // Approach 2: java.lang.invoke.MethodHandle
        MethodType signature = MethodType.methodType(
                String.class, String.class);

        MethodHandle handle = MethodHandles.lookup().findStatic(
                ExceptionPropagationDemo.class,
                "normalize",
                signature);

        try {
            // The call-site type must be (String)String.
            String result = (String) handle.invokeExact(invalid);
            System.out.println("result: " + result);
        } catch (InvalidInputException original) {
            System.out.println("method handle direct: "
                    + original.getClass().getSimpleName()
                    + ": " + original.getMessage());
        }
    }
}
~~~

Can be compiled and run on a modern JDK:

~~~bash
javac ExceptionPropagationDemo.java
java ExceptionPropagationDemo
~~~

Expected output:

~~~text
reflection wrapper: InvocationTargetException
reflection cause: InvalidInputException: input must not be blank
method handle direct: InvalidInputException: input must not be blank
~~~

The call `method.invoke(null, invalid)` passes `null` to the receiver argument because `normalize` is a `static` method. Conversely, `findStatic(...)` returns a method handle with signature `(String)String`, **without a receiver** in the argument list.

At `handle.invokeExact(invalid)`, the `(String)` cast for the result is important: `invokeExact` must see both **the parameter types and return type at the call site** match `handle.type()`. If changed to a call that ignores the result, the call site has return type `void` and may throw `WrongMethodTypeException` before entering `normalize`.

With invalid input data, both invocation paths enter `normalize` and run the same business logic. The observed difference is solely the **form of the exception reaching the calling code**.

## 4. Why Does Method.invoke Have InvocationTargetException?

`Method.invoke(...)` is a reflection API whose contract wraps errors thrown from invoked code. When **execution of the target method** throws an exception or error, the `InvocationTargetException` wrapper indicates that the reflection call reached the method body and failed there.

Correct error-catching pattern:

~~~java
try {
    Object result = method.invoke(receiver, arguments);
    // Process result.
} catch (InvocationTargetException wrapped) {
    Throwable original = wrapped.getCause();
    // original is the Throwable that the target method threw.
}
~~~

`InvocationTargetException.getTargetException()` also provides the target exception, but `getCause()` is compatible with Java's general exception-cause model and is often more convenient when building a cause chain.

Do not confuse the two levels:

~~~text
InvocationTargetException       <- wrapper created by Method.invoke
  caused by InvalidInputException <- exception thrown by target method
~~~

**Not every exception thrown by `Method.invoke` is wrapped.** For example:

- `IllegalAccessException` may indicate that calling code is not permitted to access the method.
- `IllegalArgumentException` may indicate a wrong receiver or invalid argument list.
- `ExceptionInInitializerError` may arise from initialization of a related class, according to the API contract.
- `InvocationTargetException` is the signal for an error **thrown by the target method during execution**.

Therefore, handling code needs to distinguish *invocation failure due to reflection* from *method ran and threw a business error*. If the target method throws a `RuntimeException` or `Error`, when invoked via `Method.invoke` that exception from the target method still resides in `getCause()`.

## 5. Why Does MethodHandle Propagate the Original Exception Directly?

`MethodHandle` represents a typed invocation operation via `MethodType`. `invokeExact` requires the call-site type to match the handle type exactly; `invoke` supports some permitted type adaptations. Once the call has reached the **target method**, an exception thrown by the target method escapes as that exception.

~~~java
try {
    String result = (String) handle.invokeExact(" ");
} catch (InvalidInputException ex) {
    // Catch exception directly from normalize().
    System.err.println(ex.getMessage());
}
~~~

There is no mandatory `catch (InvocationTargetException e)` step here. A library should not automatically write code to “unwrap `InvocationTargetException`” for all method handles, because it could mask an `InvocationTargetException` thrown **intentionally** by the target method.

### What Happens with Throwable, RuntimeException, and Error?

The direct-propagation rule applies to checked exceptions, unchecked exceptions, and `Error` thrown from the target method. For example:

~~~java
static String failFast(String value) {
    throw new IllegalStateException("service unavailable");
}
~~~

If the handle calls `failFast`, the exception received from `invokeExact` is `IllegalStateException`. It does not automatically become `InvocationTargetException`.

You should not catch `Throwable` just to silently ignore errors. If an error-translation boundary is needed for a library API, explicitly define which checked exceptions need to be converted and let serious `Error`s continue to propagate.

## 6. Avoid Confusing Target Exceptions with Lookup or Call-Site Errors

When using MethodHandle, there are at least three independent stages:

~~~mermaid
flowchart TD
    A["Create MethodType"] --> B["Lookup: findStatic/findVirtual..."]
    B --> C{"Lookup succeeds?"}
    C -->|No| D["NoSuchMethodException / IllegalAccessException"]
    C -->|Yes| E["Obtain MethodHandle"]
    E --> F["invokeExact / invoke"]
    F --> G{"Call-site type valid?"}
    G -->|No| H["WrongMethodTypeException or adaptation error"]
    G -->|Yes| I["Execute target"]
    I --> J{"Target throws Throwable?"}
    J -->|Yes| K["Original Throwable propagates directly"]
    J -->|No| L["Return result"]
~~~

This is a conceptual diagram. Composite handles may execute additional adapters or filters before entering the target method, and they may also throw exceptions. What needs to be determined is **at which stage the exception occurs**.

| Stage | Example | Error Type | Is it a business exception from the target method? |
| --- | --- | --- | --- |
| Type creation | `MethodType.methodType(String.class, void.class)` | `IllegalArgumentException` | No, invalid parameter descriptor. |
| Lookup | `findStatic` with non-existent name or signature | `NoSuchMethodException` | No, target method has not been invoked yet. |
| Lookup | Member inaccessible from current lookup | `IllegalAccessException` | No, it is an access permission error. |
| Call site with `invokeExact` | Handle is `(String)String` but call site requests `(String)Object` | `WrongMethodTypeException` | No, invocation type mismatch. |
| Adaptation with `invoke` | Adapter must convert invalid argument to target type | May be `ClassCastException` or another conversion error | No, may occur before the target is invoked. |
| Target method | `normalize(" ")` throws `InvalidInputException` | `InvalidInputException` is propagated directly | Yes. |

A `WrongMethodTypeException` is not a statement that the target method ran and threw an error. Similarly, an `IllegalAccessException` during lookup occurs before the execution stage and should not be reported as a business error.

### Call-Site Error Example

Suppose `handle.type()` is `(String)String`:

~~~java
import java.lang.invoke.WrongMethodTypeException;

try {
    // The return type requested by the call site is Object, not String.
    Object result = (Object) handle.invokeExact("hello");
    System.out.println(result);
} catch (WrongMethodTypeException ex) {
    System.out.println("Call-site type mismatch");
}
~~~

Even though `String` is assignable to an `Object` variable in regular Java, `invokeExact` **does not automatically convert** the return type at the call site. If controlled adaptation is needed, consider `invoke(...)` or `asType(...)`, along with their corresponding conversion rules.

## 7. Checked Exceptions: Why Does invokeExact Declare throws Throwable?

`MethodHandle.invokeExact(...)` and `MethodHandle.invoke(...)` are signature-polymorphic methods. In their API declaration, they have `throws Throwable`, regardless of which checked exceptions the specific target method declares.

Key distinction: **`MethodType` only holds the return type and parameter types**; it does not contain a list of checked exceptions such as `throws IOException` or `throws InvalidInputException`. Therefore, the compiler cannot infer the target method's `throws` solely from a `MethodHandle` variable.

If a wrapper method has the form:

~~~java
static String call(MethodHandle handle, String input) throws Throwable {
    return (String) handle.invokeExact(input);
}
~~~

then every caller of `call` must handle or declare `Throwable` according to Java's checked-exception rules. This is the API signature of `invokeExact`; **it does not mean the target method automatically created a `Throwable`-typed wrapper**.

In a production library, a dedicated error-handling boundary can be placed to avoid exposing `throws Throwable` in a public API that only needs to declare specific exceptions.

### Adapter Pattern with an Explicit Error Contract

Suppose a library only accepts a handle of type `(String)String` and wants to propagate the exact checked exception type `InvalidInputException`:

~~~java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodType;

static String normalizeWithHandle(MethodHandle handle, String input)
        throws InvalidInputException {

    MethodType required = MethodType.methodType(
            String.class, String.class);

    if (!handle.type().equals(required)) {
        throw new IllegalArgumentException(
                "Expected " + required + ", got " + handle.type());
    }

    try {
        return (String) handle.invokeExact(input);
    } catch (InvalidInputException ex) {
        // Preserve business exception.
        throw ex;
    } catch (RuntimeException | Error ex) {
        // Preserve unchecked error / Error.
        throw ex;
    } catch (Throwable unexpected) {
        // Protect public API contract if the handle throws another checked Throwable.
        throw new IllegalStateException(
                "Unexpected checked exception from handle", unexpected);
    }
}
~~~

This is a policy-choice pattern for **a specific contract**; a library may choose a different error representation. Notable points:

1. Checking `handle.type()` before invoking separates signature errors from business errors.
2. `InvalidInputException` is rethrown **directly**.
3. `RuntimeException` and `Error` are not turned into configuration errors.
4. Another checked `Throwable` is preserved in the cause chain when converted into `IllegalStateException`.

Do not catch `Throwable` and ignore it, or wrap every kind of error into a single generic exception, as diagnostics will be lost. This code also cannot infer every checked exception an arbitrary handle might throw: it must rely on the contract committed by the handle provider.

## 8. When Using invoke Instead of invokeExact

`MethodHandle.invoke(...)` has the ability to adapt types at the call site when conversions are permitted. However, that **does not change the business-exception wrapping rule**.

~~~java
// handle.type() = (String)String
Object result = handle.invoke("valid");
~~~

This example can work because `String` is a reference type convertible to `Object`. In the same case using `invokeExact`, the call-site return type `Object` does not match exactly.

When calling `invoke(...)`, there are two sources of error to distinguish:

- **Type adaptation failure:** for instance, an argument has a reference type that cannot be cast to the required parameter type; the error may occur before the target.
- **Target throws an exception:** an exception from the target method still propagates directly just as with `invokeExact`.

`invokeWithArguments(...)` is also a handle invocation API with its own adaptation and argument-checking rules. One should not rely on a single test of `invokeExact` to infer all errors when using `invokeWithArguments`; however, this invocation mechanism itself also has no rule that forcibly wraps target exceptions into `InvocationTargetException`.

In codebases requiring strong type guarantees, `invokeExact` generally helps detect mismatches more clearly. Choosing among invocation methods depends on the use case; one should not treat an API as a tool to “bypass” the JDK's type-checking mechanism.

## 9. When a MethodHandle Is an Adapter Chain, Exceptions Can Come from Many Places

A MethodHandle does not necessarily point directly to a Java method. It may be a handle created by `asType`, `filterArguments`, `filterReturnValue`, `guardWithTest`, `catchException`, or other valid combinations.

This makes diagnosis require greater precision:

~~~text
invokeExact
   |
   v
argument type-conversion adapter
   |
   v
data validation / transformation filter
   |
   v
business target
   |
   v
result conversion filter
~~~

An exception may come from an adapter before the target, from the target itself, or from a filter after the target. All of them can escape through the method handle mechanism without needing an `InvocationTargetException` wrapper. Therefore, saying “the exception comes out directly” does not by itself prove that the **final target method** threw the error; one must know the handle structure and the stage where it originated.

### Actively Catching Exceptions with catchException

`MethodHandles.catchException(...)` is a combinator used to **design error-handling behavior** for a handle. For example, handling `InvalidInputException` specifically and returning a fallback value:

~~~java
// Add the following two methods to the ExceptionPropagationDemo class in section 3.
public static String recover(
        InvalidInputException error, String originalInput) {
    return "<invalid>";
}

static void runWithRecovery() throws Throwable {
    MethodHandles.Lookup lookup = MethodHandles.lookup();

    MethodHandle target = lookup.findStatic(
            ExceptionPropagationDemo.class,
            "normalize",
            MethodType.methodType(String.class, String.class));

    MethodHandle handler = lookup.findStatic(
            ExceptionPropagationDemo.class,
            "recover",
            MethodType.methodType(
                    String.class,
                    InvalidInputException.class,
                    String.class));

    MethodHandle recovered = MethodHandles.catchException(
            target, InvalidInputException.class, handler);

    String result = (String) recovered.invokeExact(" ");
    System.out.println(result); // <invalid>
}
~~~

This snippet adds the two methods `recover` and `runWithRecovery` to the `ExceptionPropagationDemo` class declared in section 3; the required imports are already in that example. Call `runWithRecovery();` from `main` to observe the output. The handler form for `catchException` receives the exception as its first argument, followed by the corresponding parameters passed to the handler by the combinator.

The handler above intentionally turns a specific exception into the result `"<invalid>"`. This is an application choice, quite different from `Method.invoke`, which by default wraps every target exception in `InvocationTargetException`.

## 10. Comparing Stack Traces and Cause Chains

When diagnosing, one should record the exception type, call location, and cause chain:

~~~java
static void printThrowable(Throwable error) {
    for (Throwable current = error;
            current != null;
            current = current.getCause()) {
        System.out.println(
                current.getClass().getName() + ": " + current.getMessage());
    }
}
~~~

With `Method.invoke(...)`, the outer exception is usually `InvocationTargetException` and `getCause()` leads to the target error. With `MethodHandle.invokeExact(...)`, the outer exception is directly the error escaping from the target or adapter, unless application code creates a wrapper itself.

Do not rely on **the number of stack trace frames** or the order of JVM internal frames to definitively determine the invocation path: that is not a stable contract across JDK versions, JIT configurations, and MethodHandle implementations. Rely on the exception type, cause chain, and operation context.

When an exception is intentionally rethrown across layers, it may still carry the cause chain from previous layers. The fact that “MethodHandle does not automatically wrap errors in `InvocationTargetException`” does not mean every returned exception must have `getCause() == null`.

## 11. Negative Verification: Errors Not Coming from the Target Method

A useful test needs to distinguish signature errors from target errors. Using a handle pointing to `normalize(String): String`:

~~~java
MethodHandle handle = MethodHandles.lookup().findStatic(
        ExceptionPropagationDemo.class,
        "normalize",
        MethodType.methodType(String.class, String.class));
~~~

**Verification A — Target throws a checked exception**

~~~java
try {
    String value = (String) handle.invokeExact(" ");
    System.out.println(value);
} catch (InvalidInputException expected) {
    System.out.println("target: " + expected.getClass().getSimpleName());
}
~~~

Expected: `InvalidInputException` escapes directly from the target.

**Verification B — Call site has wrong return type**

~~~java
try {
    Object value = (Object) handle.invokeExact("ok");
    System.out.println(value);
} catch (java.lang.invoke.WrongMethodTypeException expected) {
    System.out.println("call site mismatch");
}
~~~

Expected: `WrongMethodTypeException` occurs because the return type at the call site is `Object`, whereas the handle returns `String`. The target does not need to run for this error to occur.

**Verification C — Reflection to failing target**

~~~java
Method method = ExceptionPropagationDemo.class.getMethod(
        "normalize", String.class);

try {
    method.invoke(null, " ");
} catch (InvocationTargetException expected) {
    System.out.println("reflection wrapper");
    System.out.println(
            expected.getCause().getClass().getSimpleName());
}
~~~

Expected: `InvocationTargetException` wrapper, cause is `InvalidInputException`.

**Verification D — Reflection invocation error**

~~~java
try {
    method.invoke(null, 123); // normalize only accepts String.
} catch (IllegalArgumentException expected) {
    System.out.println("reflection argument mismatch");
}
~~~

Expected: argument error of `Method.invoke`, not `InvocationTargetException` thrown by the target.

Examples A–D are written to be placed in the same class or context with access to `InvalidInputException` and the imports from the program in section 3. Each scenario has its own diagnostic goal.

## 12. Error-Handling Table When Migrating from Method.invoke to MethodHandle

| Code using reflection | When migrating to MethodHandle | Reason |
| --- | --- | --- |
| `catch (InvocationTargetException ex) { throw ex.getCause(); }` | Catch the exception type to handle directly; may let the exception propagate if the API allows | Handle does not create this wrapper by default. |
| Catching `IllegalAccessException` around `Method.invoke` | Handle `IllegalAccessException` when `Lookup.findStatic/findVirtual` lacks permission | Access permissions are normally checked when creating the handle. |
| Encountering `IllegalArgumentException` due to passing wrong reflection arguments | Check `MethodType`, `handle.type()`, call-site type, and adaptation errors | Handle's type-checking mechanism differs from reflection. |
| Propagating `InvocationTargetException` as a business error | Preserve original exception and cause chain when designing new APIs | Callers should not have to unwrap a wrapper that no longer appears. |
| Logging all errors under the label “Invocation failed” | Classify lookup, adaptation, and target exceptions | Helps report the accurate cause and reduces diagnosis time. |
| Catching all `Throwable` and converting to `RuntimeException` | Catch exact business types, propagate runtime exceptions and `Error` | Avoids losing the meaning of checked exceptions and system errors. |

When writing an adapter for compatibility with an older public API, it is necessary to clearly decide which **exception contract** must be preserved. An older public API might still declare `InvocationTargetException` for binary or source compatibility; if so, actively creating the wrapper is **a decision of the adapter layer**, must be documented clearly, and should not be understood as inherent behavior of MethodHandle.

## 13. Common Misconceptions

### “The handle throws InvalidInputException because it was cast from InvocationTargetException”

False. For a direct call via `invokeExact`, the method handle does not perform a wrap step followed by automatically unwrapping `InvocationTargetException`. It propagates the exception being thrown from the method/adapter according to the contract of the invocation method.

### “Only checked exceptions are wrapped by Method.invoke”

False. When the **target method** throws an unchecked exception or `Error`, `Method.invoke` also wraps the target error in `InvocationTargetException` according to its contract. Distinguish exceptions generated by the reflection mechanism before entering the target.

### “MethodType knows the throws clauses of the target method”

False. `MethodType` only contains the return type and parameter types. The `throws` of `invokeExact` is declared at the `Throwable` level; it does not infer the list of checked exceptions from the business method.

### “WrongMethodTypeException is an error thrown by the target”

That cannot be concluded. This is usually a sign that the type at the call site does not match `MethodHandle.type()`. If the target itself intentionally throws an exception of the same type, stack trace/context must be used to distinguish.

### “Not seeing InvocationTargetException means the target definitely ran”

False. An error from an adapter or type check can also escape directly from the handle without the target having been invoked.

### “Catching Throwable is the best way to be safe”

Broad catching may be necessary at special adaptation boundaries, but `Error` must not be swallowed nor the original exception erased. A stable public API needs to describe meaningful error types and preserve the cause chain.

## 14. Practice Exercises and Self-Assessment Questions

1. Replace `InvalidInputException` with `IllegalStateException` in `normalize`. Observe `Method.invoke` creating `InvocationTargetException` while `invokeExact` returns `IllegalStateException` directly.
2. Add a method `static String failWithError(String input)` that throws `AssertionError`. Call it with both mechanisms and record the difference, while distinguishing `Error` from type adaptation errors.
3. Change the return type at the call site of `invokeExact` from `String` to `Object`, keeping the parameters unchanged. Explain why `WrongMethodTypeException` occurs.
4. Use `handle.invoke("ok")` assigned to an `Object` variable. Compare with `invokeExact` using the same call-site return type.
5. Write an adapter `normalizeWithHandle` with `throws InvalidInputException` that preserves the business exception while reporting specifically when `handle.type()` does not match expectations.
6. Write a test using `catchException` to replace the return value for a specific exception. State why this is **active** error handling and not a default wrapper.
7. When migrating code from `Method.invoke` to MethodHandle, why is removing the `catch (InvocationTargetException)` statement insufficient if lookup and conversion errors still need to be classified?

Questions to answer yourself:

- Where is `InvocationTargetException` created in the reflection call path?
- What purposes do `getCause()` and `getTargetException()` serve?
- When a method handle throws `IOException` directly, does a hidden exception wrapper that the application does not see necessarily occur?
- Why does `invokeExact` declare `throws Throwable` even though the handle's `MethodType` only specifies `(String)String`?
- When an adapter throws `ClassCastException` before the target runs, is logging “business method failed” accurate?
- If the target method itself throws `InvocationTargetException`, why can that exception still be seen on the MethodHandle call path?

## 15. Takeaways

- **`Method.invoke(...)`** wraps exceptions thrown by the target method in **`InvocationTargetException`**; obtain the cause via `getCause()`.
- **`MethodHandle.invokeExact(...)` and `MethodHandle.invoke(...)`** propagate exceptions from the target **directly**, without automatically creating an `InvocationTargetException` wrapper.
- **`MethodType` does not contain `throws` lists**; handle invocation methods declare `throws Throwable`, so the library API layer must design a clear error-catching/propagation policy.
- **Distinguish lookup errors, call-site/adapter errors, and errors thrown by the target** before emitting diagnostic messages.
- **Adapters and `catchException` can intentionally alter error flow**, but that is application-configured behavior and does not change the default contract of MethodHandle invocation.

When verifying on the JDK in use, perform comparative tests on the same target method via `Method.invoke` and `invokeExact`, record the exception type and cause chain, and then accurately assess at which stage the error was generated.
