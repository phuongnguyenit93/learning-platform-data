# Preserving or Intentionally Translating Exceptions in AOP

## 1. Exceptions Are Part of the Contract

In **Aspect-Oriented Programming (AOP)**, *advice* can observe or wrap a **join point** selected by a **pointcut**. When a method succeeds, the caller receives a **return value**; when it fails, the caller receives an **exception** or another failure representation. Both belong to the **behavioral contract**.

An aspect may record an error, propagate it as-is, translate an infrastructure error into a domain error, retry, or return a fallback result. However, merely "catching an exception" **does not grant license to change the API's semantics arbitrarily**. If a method normally reports `IOException` and an advice turns it into `null` or an exception not accepted by the contract, the caller may mishandle data, permissions, or transaction state.

**Rule:** **Preserving the original exception** is the default choice when there is no specific reason to change it. **Translation** should occur only at an abstraction boundary with an explicit policy, preserving diagnostics, types, and what the caller is entitled to expect.

> This lesson presents **general basic and advanced AOP**, independent of any specific tool. "Around", "after-throwing", "proceed", and "method call/execution" are AOP concepts; APIs and permissions to alter outcomes vary by tool. Java 17+ is used to demonstrate verifiable exception type constraints.

## 2. Five Distinct Decisions for a Throwable

| Decision | Outcome to Caller | When Appropriate |
| --- | --- | --- |
| **Preserve** | The exact original exception is thrown | Error still fits contract; advice only observes |
| **Observe and rethrow** | Original error after logging/metrics/audit | Keeps failure semantics, adds observability |
| **Translate / map** | New exception with different semantics, holding original `cause` | Crossing storage -> domain or domain -> API boundary |
| **Recover** | Valid fallback value instead of exception | Contract allows recovery from a specific error type |
| **Retry** | Multiple `proceed` calls then final return/throw | Transient error, safe repeatable operation, bounded |

An advice can also **proactively throw a new error** to block an operation per policy, which is a different decision from the target having thrown an error that the advice is handling.

### Outcome Model

```text
                   proceed()
                       |
                +------+------+
                |             |
         Return(value)    Throw(original)
                |             |
          preserve/map    preserve/map
              value       recover/retry
                |             |
                +------+------+
                       |
             Final outcome to caller
```

Replacing `Throw(error)` with `Return(value)` is a major change to the **business contract**, even when `value` has the right Java type.

## 3. Read the Method's Contract Before Handling Exceptions

Consider:

```java
// Illustrative declaration, not a standalone program.
String readDocument(String id) throws java.io.IOException;
```

Callers may rely on conditions such as: returned data must be valid; I/O errors are propagated as `IOException` or a subtype; a nonexistent document may have a specific meaning; side effects must not pretend to have completed.

**`throws` describes only part of the contract.** Java checked exceptions perform compile-time checking for certain error types; they do not fully describe nullability, semantic fallbacks, idempotency, or runtime errors.

| Throwable Group | Examples | Notes |
| --- | --- | --- |
| Checked exception | `IOException`, `SQLException` | Must remain compatible with declared throws and callers |
| Unchecked exception | `IllegalArgumentException`, `IllegalStateException` | Need not be listed in `throws`, yet still part of behavioral contract |
| Error | `OutOfMemoryError`, `LinkageError` | Should not be recovered into success inside a broad catch |

Do not use `catch (Throwable)` to turn every `Error` into a fallback value. An around advice may catch `Throwable` to **clean up and rethrow the exact object**, but broad observation scope does not mean every error is safe to recover from.

## 4. Preserving via `throw original`

An advice that only observes failures can be written as:

```java
// Pseudocode for around advice; proceed is a hypothetical AOP engine API.
try {
    return proceed();
} catch (Throwable original) {
    recordFailure(original);
    throw original;
}
```

Provided `recordFailure` throws no other error, `throw original` preserves:

- Throwable type and object identity.
- Message and `cause`.
- Stack trace attached to `original`.
- List of suppressed exceptions.
- Custom metadata on the Throwable object.

Do not create a new exception merely to add a message prefix if callers need the exact original subtype or identity.

### Different Transformations

```java
// Illustration placed in an appropriate scope.
throw original; // Keeps the exact original object.

// The following expressions should ONLY be used under an explicit mapping decision:
// throw new IOException("mapped", original);
// throw new IllegalStateException("domain failure", original);
```

`new IOException("mapped", original)` retains the cause yet creates a **new exception object** with the stack trace of the mapping site. `new IllegalStateException(...)` also changes the checked/unchecked category seen by the caller.

**Do not confuse "has a cause" with "exception unchanged".**

## 5. Log Then Propagate: Distinguish Observability from Outcome

```text
Target throws IOException
          |
          v
Advice records event
          |
          v
Caller receives IOException
```

A properly observational logging advice **does not need to alter** the return/throw. Yet the logger or audit sink itself can throw an error. If it fails inside `catch` or `finally`, the caller may see the sink's error **instead of the target's exception**.

Define policies:

- For auxiliary metrics/logs, isolating sink errors may be appropriate per contract.
- For mandatory auditing, an audit failure may need to fail the operation.
- Do not silently swallow all `Throwable`s, especially critical errors.
- Do not unconditionally log arguments/returns containing passwords, tokens, or sensitive data.
- Record the **original error** and the **recording error** separately for diagnostics.

### `finally` Does Not Guarantee Preservation If Itself Throws

```text
Target throws OriginalError
    |
finally cleanup throws CleanupError
    |
Caller may receive CleanupError
```

**Even with `finally`, the outcome can still change.** Design cleanup carefully to avoid masking the primary failure with an unexpected secondary error.

## 6. Translation at the Right Abstraction Boundary

A reasonable translation:

```text
Storage method
  -> IOException("connection reset")
Domain boundary
  -> DocumentUnavailableException(cause=IOException)
Application caller
  -> handles "document currently unavailable"
```

A domain caller should perhaps not depend on filesystem or driver details. Still, conversion needs a clear policy:

1. Which original errors belong to this category?
2. What business meaning does the new exception express?
3. Does the caller know to catch the new type?
4. Is it necessary to keep subtypes distinguishing not-found, timeout, and access-denied?
5. Is the cause chain intact?
6. Are error codes/retryability preserved?
7. Does the public message leak infrastructure details?
8. Has an inner aspect already mapped the error earlier?

### Good Mapping Preserves `cause`

```java
// Java example inside a method permitted to throw IOException.
try {
    return storageRead();
} catch (java.io.IOException original) {
    throw new java.io.IOException(
            "Cannot load requested document",
            original);
}
```

`storageRead()` is a hypothetical business function; the snippet illustrates translation and is not a standalone program. `getCause()` on the new exception points back to `original`.

**Do not merely copy the string `original.getMessage()` and drop the Throwable object.** Messages vary by locale or version and cannot replace the cause.

## 7. Maintaining Subtypes and Error Classification

`FileNotFoundException` is a subtype of `IOException`. If you map all `IOException`s into a new `IOException` superclass:

- Callers can still catch `IOException`.
- However, callers catching `FileNotFoundException` specifically will no longer catch the type originated by the target.
- Retry policies and metrics keyed on subtype may change behavior.

Keeping the same superclass **does not necessarily preserve the detailed contract**. If the domain needs to distinguish not-found, forbidden, transient outage, and corrupt data, mapping should preserve those distinctions using an explicit taxonomy.

Do not classify via `getMessage().contains("timeout")` when reliable types or error codes exist; message strings are not stable protocols.

## 8. `cause` and Suppressed Exceptions

The **cause chain** describes "which underlying error caused this new exception to be created". **Suppressed exceptions** describe additional errors, commonly seen when closing resources in `try-with-resources`.

```java
// Conceptual example; Resource is an application-defined AutoCloseable.
try (Resource resource = open()) {
    work(resource);
} // If both work and close fail, close's error may be suppressed.
```

If mapping constructs `DomainError(message, original)`, suppressed exceptions attached to `original` can still be traced **through the cause chain**. Do not assume `mapped.getSuppressed()` automatically contains the same array as `original.getSuppressed()`.

A translation preserving cause **does not automatically preserve** object identity or direct suppressed errors. For diagnostics, inspect each Throwable layer properly; do not manually copy/truncate stack trace strings.

## 9. Error-Modification Capabilities of Each Advice Type

| Advice | Suitable For | What Not to Assume |
| --- | --- | --- |
| Before | Preconditions, pre-call blocking policies | That a target error already exists to observe |
| After-returning | Observing success | That it can replace a target error with an arbitrary return |
| After-throwing | Logging/metrics/classifying thrown errors | That it can suppress an error simply by returning from advice |
| After/finally | Cleaning context, measuring duration | That cleanup never alters the outcome |
| Around | Wrapping `proceed`, preserve/map/recover/retry if supported | That every engine allows unrestricted return/checked-exception replacement |

**After-throwing usually only gets observation rights on errors**, whereas **around** or outcome-controlling hooks are suited when turning a throw into a return. Some engines allow advice to throw a new exception; exact capabilities must be verified against the tool.

**Advice ordering** also matters: if an outer around skips `proceed`, inner advices may not execute and the target may never have thrown an error.

## 10. Runnable Java 17+ Example: Preserve, Map, Recover, and Checked Contract Violation

This example uses a **Java Dynamic Proxy** to simulate an AOP interceptor without external libraries. It demonstrates:

- **PRESERVE:** the caller receives the exact original `IOException` object.
- **MAP_IO:** creates a new `IOException`, preserving `cause`.
- **RECOVER_MISSING:** recovers only the missing-document error type with a fallback `String`.
- **BAD_CHECKED:** handler throws `SQLException`, which is outside declared throws; Java Dynamic Proxy wraps it in `UndeclaredThrowableException`.

`BAD_CHECKED` is an **intentional violation** for learning about contracts, not an implementation pattern to use.

### 10.1. File `AdviceExceptionContractDemo.java`

```java
import java.io.FileNotFoundException;
import java.io.IOException;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.lang.reflect.UndeclaredThrowableException;
import java.sql.SQLException;

public class AdviceExceptionContractDemo {
    private static final IOException SENTINEL = new IOException("known");

    interface DocumentPort {
        String load(String key) throws IOException;
        String parse(String input);
    }

    static final class Documents implements DocumentPort {
        @Override
        public String load(String key) throws IOException {
            System.out.println("target.load " + key);
            return switch (key) {
                case "missing" ->
                        throw new FileNotFoundException("missing: " + key);
                case "offline" -> throw new IOException("offline");
                case "same" -> throw SENTINEL;
                default -> "DOC:" + key;
            };
        }

        @Override
        public String parse(String input) {
            System.out.println("target.parse " + input);
            if ("bad".equals(input)) {
                throw new IllegalArgumentException("invalid input");
            }
            return input.trim();
        }
    }

    enum Policy { PRESERVE, MAP_IO, RECOVER_MISSING, BAD_CHECKED }

    static final class Advice implements InvocationHandler {
        private final DocumentPort target;
        private final Policy policy;

        Advice(DocumentPort target, Policy policy) {
            this.target = target;
            this.policy = policy;
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] args)
                throws Throwable {
            String name = method.getName();
            System.out.println("advice.before " + name);
            try {
                try {
                    Object value = method.invoke(target, args);
                    System.out.println("advice.return " + name);
                    return value;
                } catch (InvocationTargetException wrapped) {
                    Throwable original = wrapped.getCause();
                    System.out.println("advice.throw "
                            + original.getClass().getSimpleName());

                    if (policy == Policy.MAP_IO
                            && original instanceof IOException) {
                        throw new IOException(
                                "mapped storage failure", original);
                    }

                    if (policy == Policy.RECOVER_MISSING
                            && original instanceof FileNotFoundException
                            && "load".equals(name)) {
                        System.out.println("advice.recover missing");
                        return "DEFAULT";
                    }

                    if (policy == Policy.BAD_CHECKED
                            && original instanceof IOException) {
                        throw new SQLException(
                                "different checked", original);
                    }

                    throw original;
                }
            } finally {
                System.out.println("advice.finally " + name);
            }
        }
    }

    static DocumentPort wrap(DocumentPort target, Policy policy) {
        return (DocumentPort) Proxy.newProxyInstance(
                DocumentPort.class.getClassLoader(),
                new Class<?>[]{DocumentPort.class},
                new Advice(target, policy));
    }

    public static void main(String[] args) throws IOException {
        DocumentPort target = new Documents();

        System.out.println("== preserve ==");
        DocumentPort keep = wrap(target, Policy.PRESERVE);
        System.out.println("caller " + keep.load("ok"));

        try {
            keep.load("same");
        } catch (IOException error) {
            System.out.println(
                    "caller sameIdentity " + (error == SENTINEL));
        }

        try {
            keep.parse("bad");
        } catch (IllegalArgumentException error) {
            System.out.println("caller runtime " + error.getMessage());
        }

        System.out.println("== map ==");
        try {
            wrap(target, Policy.MAP_IO).load("offline");
        } catch (IOException error) {
            System.out.println(
                    "caller mapped " + error.getMessage());
            System.out.println(
                    "caller cause " + error.getCause().getMessage());
        }

        System.out.println("== recover ==");
        System.out.println("caller "
                + wrap(target, Policy.RECOVER_MISSING).load("missing"));

        System.out.println("== bad checked ==");
        try {
            wrap(target, Policy.BAD_CHECKED).load("offline");
        } catch (UndeclaredThrowableException error) {
            System.out.println("caller wrapper "
                    + error.getClass().getSimpleName());
            System.out.println("caller underlying "
                    + error.getUndeclaredThrowable()
                            .getClass().getSimpleName());
        }
    }
}
```

### 10.2. Compile and Run

```bash
javac --release 17 -encoding UTF-8 AdviceExceptionContractDemo.java
java AdviceExceptionContractDemo
```

**Standard output verified against the JDK:**

```text
== preserve ==
advice.before load
target.load ok
advice.return load
advice.finally load
caller DOC:ok
advice.before load
target.load same
advice.throw IOException
advice.finally load
caller sameIdentity true
advice.before parse
target.parse bad
advice.throw IllegalArgumentException
advice.finally parse
caller runtime invalid input
== map ==
advice.before load
target.load offline
advice.throw IOException
advice.finally load
caller mapped mapped storage failure
caller cause offline
== recover ==
advice.before load
target.load missing
advice.throw FileNotFoundException
advice.recover missing
advice.finally load
caller DEFAULT
== bad checked ==
advice.before load
target.load offline
advice.throw IOException
advice.finally load
caller wrapper UndeclaredThrowableException
caller underlying SQLException
```

### 10.3. Reading the Preserve Branch

`Documents.load("same")` throws **`SENTINEL`**. Reflection wraps the target error in `InvocationTargetException`; the handler retrieves `wrapped.getCause()` and executes `throw original`. Because the caller method declares `throws IOException`, the proxy passes the matching `IOException` Throwable through. The identity check `error == SENTINEL` returns `true`.

**`SENTINEL` is only for identity testing.** In production, do not reuse a shared Throwable instance across independent failures because stack traces, state, and diagnostics would become misleading.

### 10.4. Reading the Mapping Branch

Policy `MAP_IO` receives `IOException("offline")` and creates `IOException("mapped storage failure", original)`. The new `IOException` still satisfies declared throws, yet is a **different object from the original**. `getCause()` points to the initial error, helping callers/diagnostics identify the root cause.

### 10.5. Reading the Recover Branch

`FileNotFoundException` is a subtype of `IOException`. The advice recovers only when the error is that exact subtype and the method is named `load`, returning `"DEFAULT"`. This is a **hypothetical business decision**. If the contract treats "missing document" as a mandatory failure or a fallback could mislead callers, this policy **must not be used**, even though the Java type remains valid.

### 10.6. Reading the Bad Checked Exception Branch

Policy `BAD_CHECKED` attempts to throw `SQLException` from the handler for `DocumentPort.load`. The interface method only declares `throws IOException`, not `SQLException`. **Java Dynamic Proxy** wraps an undeclared, incompatible checked exception in `UndeclaredThrowableException`.

This is a **rule of Java Dynamic Proxy**, not a claim that every bytecode-weaving technique wraps in the exact same way. Test your actual engine/interceptor.

### 10.7. Why Does `finally` Appear on Every Path?

The handler's `finally` runs when the target returns, when propagating/mapping, and when recovering. It only logs for illustration. If `finally` throws another exception, the Throwable seen by the caller can be replaced—so production code must design cleanup and logging failure policies intentionally.

### 10.8. Demo Limitations

This is an interface proxy. **Direct calls to the target bypass the handler**. The example does not implement a pointcut DSL, weave target bytecode, retry, or handle async completion. It demonstrates the contract in one specific Java SE mechanism rather than representing every AOP engine.

## 11. Checked Exceptions and API Boundaries

`String load(String) throws IOException` allows callers to catch `IOException` and its subtypes. A handler declaring `throws Throwable` **does not automatically expand the list of checked exceptions** on the interface method.

In Java:

- `IOException` may be thrown from `load`.
- `FileNotFoundException` may be thrown because it extends `IOException`.
- `SQLException` is not in the `IOException` hierarchy.
- `RuntimeException`/`Error` are not declared checked exceptions.
- Overriding methods are subject to Java's own rules on declared checked exception lists.
- Callers may write `catch` blocks for meaningful subtypes.

If `FileNotFoundException` is mapped to a generic `IOException` superclass, callers catching the subtype may stop working as before. **Distinguish validity at the proxy boundary from preserving the entire documented contract.**

## 12. Wrapper Exceptions: Unwrap Selectively

| Wrapper | Where Commonly Seen | Caveats |
| --- | --- | --- |
| `InvocationTargetException` | `Method.invoke` or reflective constructor | `getCause()` is the Throwable actually thrown by the target |
| `UndeclaredThrowableException` | Java Dynamic Proxy with checked exception outside declared throws | `getUndeclaredThrowable()` retrieves the underlying error |
| `ExecutionException` | `Future.get()` | Task failure is inside `getCause()` |
| `CompletionException` | Completion stages or `join()` | May wrap async failures |
| Domain exception wrapper | An application-defined boundary | May itself be the public contract; do not blindly unwrap and lose domain semantics |

A reasonable Reflection helper:

```java
// Illustrative Java example, placed in an appropriate class.
static Object invokeTarget(
        java.lang.reflect.Method method,
        Object target, Object[] args) throws Throwable {
    try {
        return method.invoke(target, args);
    } catch (java.lang.reflect.InvocationTargetException wrapped) {
        throw wrapped.getCause();
    }
}
```

Do not write a blanket rule "loop `getCause()` to the very end and throw the root cause" across every boundary. Wrappers can carry **contract semantics**, and unwrapping all the way down can alter the taxonomy callers receive. Reflection errors from bad access or invalid arguments must also be distinguished from target errors.

## 13. Do Not Swallow Errors with Arbitrary Fallbacks

```java
// Pseudocode NOT recommended.
try {
    return proceed();
} catch (Exception ignored) {
    return null;
}
```

Possible issues:

- `null` violates non-null contracts.
- Primitive-returning methods can suffer unboxing failures.
- Permission errors or offline infrastructure are misinterpreted as "no data".
- Side effects may have run while the caller assumes success.
- Monitoring sees no error, and stack traces are lost.
- An exception from a logger/cleanup can still mask or create another error.

A sound fallback applies **only to specific error types and methods**, with validated fallback data. Returning `Optional.empty()` is right only if "not found" is a valid state, not as a way to hide every connectivity error.

## 14. Classifying Errors by Business Semantics

These error categories should be kept distinct:

1. **Validation:** invalid input or invariant; typically do not retry.
2. **Not-found:** resource does not exist; may map or recover per contract.
3. **Authorization/security:** denied; never recover into "allowed".
4. **Transient infrastructure:** may retry with backoff if the operation is idempotent.
5. **Permanent infrastructure:** misconfiguration/permission/format error; retrying is futile.
6. **Programming bug:** bad cast, illegal null state; do not disguise as a "transient" error.
7. **Cancellation/interruption:** task coordination signal; requires dedicated handling.
8. **VM/system failure:** `Error` or critical failure; usually needs propagation.

A generic advice catching all `Exception`s and turning them into an anonymous `DomainException` destroys classification. If a public boundary must hide infrastructure details, provide **stable error codes/taxonomy** instead of just copying messages.

## 15. Conditional Retry: Distinct from Mapping

An around advice can call `proceed` multiple times when an error is identified as transient:

```java
// Illustrative pseudocode; proceed and exceptions are custom-defined.
int attempt = 0;
while (true) {
    attempt++;
    try {
        return proceed();
    } catch (TransientFailure error) {
        if (attempt >= maxAttempts) {
            throw error;
        }
        waitBeforeRetry(attempt);
    }
}
```

Requirements:

- **Attempt count** belongs to the current invocation, not a shared field on a singleton aspect.
- Enforce a maximum attempt limit and deadline.
- Apply reasonable backoff.
- Do not retry validation/authorization errors.
- Understand whether the target **already produced side effects** before throwing.
- Use an idempotency key or deduplication mechanism for critical operations.
- Define a policy for cancellation/interruption.
- Whether the final exception is preserved or mapped must still match the caller contract.

A retry succeeding **does not mean earlier attempts had no side effects**. A payment operation may have debited an account and timed out before responding; blind retries risk double-charging.

### Advice Ordering Affects Retry

```text
OuterMapping
    |
    Retry
      |
      Target throws IOException
```

Retry inside the mapper can see raw `IOException`. Reversing the order may cause retry to see only the mapped domain exception. Retry selection criteria therefore depend on the **precedence** of the around advices.

## 16. Async: Failures After the Method Has Returned

`CompletableFuture<String> fetchAsync()` can return a **normal future object**; the background task completes exceptionally later. A **synchronous** after-throwing advice around `fetchAsync()` will not necessarily see completion failures.

```text
Method call -> Return(CompletableFuture<String>)
                    |
                    v
          Later completion:
           value | error | cancel
```

### `exceptionally` Is Recovery

```java
// Illustrative when original is CompletableFuture<String>.
java.util.concurrent.CompletableFuture<String> recovered =
        original.exceptionally(error -> "DEFAULT");
```

The new stage can complete as a success with `"DEFAULT"`, thereby **altering the outcome**. Use only when the async contract permits fallback.

### `whenComplete` Is for Observation, Yet Requires Care

```java
// Illustrative when original is CompletableFuture<String>.
java.util.concurrent.CompletableFuture<String> observed =
        original.whenComplete((value, error) -> {
            if (error != null) {
                recordFailure(error);
            }
        });
```

`whenComplete` returns a dependent stage. If `recordFailure` throws an error, completion semantics of the new stage can be affected. If only observation is needed, control sink errors and cancellation.

`join()` typically reports failure via `CompletionException`; `get()` typically via `ExecutionException`. Do not confuse async wrappers with exceptions thrown synchronously by the target before returning the future.

## 17. Interrupts and Cancellation Are Not Ordinary Retryable Errors

When encountering `InterruptedException` in a blocking operation:

- You can **propagate** it per the checked contract.
- If caught and not propagated because an API boundary requires conversion, generally **restore the interrupt flag** when appropriate: `Thread.currentThread().interrupt()`.
- Do not keep retrying indefinitely or convert it into fake success.
- Future/task cancellation has its own semantics and does not automatically mean "data does not exist".

```java
// Illustrative Java snippet inside an appropriate method.
try {
    performBlockingWork();
} catch (InterruptedException original) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Operation interrupted", original);
}
```

`performBlockingWork()` is a hypothetical function name for explanation, not a Java SE API. This is **a conversion decision**; do not apply it mechanically if the method can declare `throws InterruptedException` and the caller needs the original checked signal.

## 18. `Error` and Cleanup

An advice may catch `Throwable` to ensure resource cleanup or rethrow intact, yet should not routinely recover `OutOfMemoryError`, `LinkageError`, or `StackOverflowError` into normal values. The system may be in an unsafe state to continue running.

In severe situations:

- Avoid logging/serialization that allocates excessive new resources.
- Keep cleanup minimal as practically feasible.
- Do not lose a critical Throwable beneath an unnecessary new exception.
- Propagate according to appropriate runtime policy.
- Do not use blanket catches to hide errors in production.

## 19. Multiple Aspects See Different Errors

A chain:

```text
AuditAround
  |
  RetryAround
    |
    MappingAround
      |
      Target
```

One target failure does not mean every advice sees the same exception:

- Target throws `IOException`.
- Mapper turns it into `DocumentUnavailable`.
- Outer Retry sees `DocumentUnavailable`, not the original error.
- Outer Audit records the final error, or success if an outer layer recovers.
- If an outer around **skips proceed**, inner advices do not run.

Determine **who owns mapping, who owns retry, who logs raw failures, and who logs the final caller outcome**. If every aspect logs full stack traces or re-maps, duplicate logs and noisy cause chains result.

### Double Wrapping

```text
DomainUnavailable("outer")
  caused by DomainUnavailable("inner")
    caused by IOException("offline")
```

If two layers both map an error into the same domain taxonomy without adding semantics, the wrapper chain becomes redundant. Map at **deliberate boundaries**, rather than "wrapping at every method".

## 20. Target Errors, Advice Errors, and Infrastructure Errors

An exception can originate from:

- **Target:** actual business/dependency failure.
- **Before advice:** validation or authorization rejection.
- **Around advice:** retry policy, mapping, or bug.
- **After/finally advice:** broken logging, cleanup, or serialization.
- **Proxy/Reflection infrastructure:** wrong method invocation, access, cast/checked compatibility.
- **Bytecode weaving/module loading:** incompatible verification/linking/runtime helpers.
- **Async continuation:** executor/callback/stage failing later.

Do not map an `IllegalAccessException` caused by a misconfigured interceptor into "document not found". When debugging, determine **where the exception was created**, the number of `proceed` calls, advice order, cause chain, and final value observed by the caller.

## 21. Return Contracts During Recovery

An advice can return a fallback if the API allows, while preserving both **return type** and business semantics:

| Return Type | Potentially Suitable Fallback | Risk |
| --- | --- | --- |
| `String` | Contract-valid string | `null` or default text distorts meaning |
| `int` | Primitive in valid value range | `null` through proxy causes unboxing error; `0` might mean "out of stock" |
| `Optional<T>` | `Optional.empty()` when genuinely not-found | Do not substitute database outage with empty |
| `List<T>` | Validated list | Empty list may hide timeout |
| `CompletableFuture<T>` | Properly typed stage/future | Do not return a `T` object directly to caller |
| `void` | No value received by caller | Cannot indicate success via a return object |
| Generic `T` | Value compatible with caller's type | Type erasure may defer cast error |

A fallback that is **valid by Java type** can still violate authorization, integrity, or side effects. For security requirements, never recover an authorization denial into success.

## 22. Protecting Data When Translating and Logging Exceptions

Messages and causes can contain:

- File paths or internal host/ports.
- Queries/infrastructure configuration.
- Tokens, passwords, credentials.
- Customer identifiers or personal data.
- Internal implementation details.

At public API boundaries, safe messages and error codes may be needed; internal diagnostics may retain causes under **appropriate access control**. Keeping `cause` **does not authorize serializing the entire chain into public responses**.

A reliable error taxonomy should have **stable error codes**, retryability indicators, and correlation IDs; callers should not parse arbitrary exception messages to make business decisions.

## 23. Test Exception Contracts, Not Just Handler Logic

| Test Case | What Must Be Proven |
| --- | --- |
| Target returns normally | Advice introduces no new errors |
| Preserve | Caller receives exact Throwable type/object if required |
| Map within same checked family | Original cause remains, new type fits contract |
| Mapping loses subtype | Test detects affected subtype-catching callers |
| Undeclared checked in Java Dynamic Proxy | `UndeclaredThrowableException` per proxy semantics |
| Unchecked exception | Propagates/maps appropriately |
| Critical Error | Not swallowed into success |
| Throwable with suppressed exceptions | Fully traceable through cause |
| Not-found | Recovers cleanly when contract allows |
| Storage offline | Not disguised as "not found" data |
| Before advice throws | Did target run; which after advices were called? |
| Logging/cleanup throws | Does it mask the original error? |
| Around skips proceed | Final outcome and side effects correct |
| Multiple retries | Right attempt count/idempotency/deadline |
| Swapping mapping and retry order | Outermost error may differ |
| Future completes exceptionally | Distinguish sync errors from async errors |
| Interrupt/cancellation | Stop signal not lost |
| Raw target bypasses proxy | AOP policy applies only to intercepted path |
| Fallback for primitive/generic/future | No type/caller contract violations |
| Sensitive error | No secrets leaked in logs/public responses |

You need **taxonomy unit tests**, **integration tests through the real AOP engine**, and **caller-side contract tests**. A unit test on `Throwable map(Throwable)` may pass while crossing a Java proxy fails with checked-exception wrapping or type incompatibility.

## 24. Checklist for Preserve / Map / Recover Decisions

1. Is the join point call or execution, and does the invocation actually pass through AOP?
2. What return type and checked `throws` does the method declare?
3. Did the Throwable come from the target, another advice, or infrastructure?
4. What is the specific error type and cause?
5. Is this error expected domain, transient, or a bug/security/system failure?
6. If purely observing, can the exact object be preserved?
7. If mapping, at which abstraction boundary does mapping live?
8. Does the new Throwable carry the right cause and taxonomy/error code?
9. Which callers depend on the old checked exception subtype?
10. If recovering, does the fallback match both type and semantics?
11. Did the target execute any side effects before failing?
12. If retrying, are idempotency, backoff, limits, and cancellation handled?
13. In the advice chain, is mapping inside or outside retry/audit?
14. Could logger/cleanup mask the primary error?
15. For async, are you handling a synchronous throw or future completion?
16. Do tests verify **what the caller sees**, not just what the advice logs?

Only transform the target's outcome after answering the questions relevant to your system.

## 25. Common Mistakes

1. **Catching every `Exception` and returning null.** Masks failures and can break return contracts.
2. **Assuming logging preserves the error.** Without rethrowing—or if `finally` throws something else—the caller may miss the original error.
3. **Converting all errors to `RuntimeException`.** Breaks subtypes and checked semantics.
4. **Copying only the message.** Loses the cause chain.
5. **Thinking keeping cause preserves exception identity.** No: a wrapper is a new object.
6. **Assuming after-throwing can always recover.** Outcome replacement depends on the engine.
7. **Thinking a handler with `throws Throwable` allows proxies to throw any checked type.** The interface method contract still governs.
8. **Treating `UndeclaredThrowableException` as a business error.** It can be a technical wrapper from Java Dynamic Proxy.
9. **Assuming any `IOException` is retryable.** Some are permanent, and side effects may have occurred.
10. **Treating missing-document errors like offline storage.** Different semantics.
11. **Thinking `finally` cannot alter outcomes.** Cleanup exceptions can mask the original.
12. **Assuming suppressed exceptions always sit directly on the mapped Throwable.** Inspect both the object and cause chain.
13. **Unwrapping all Throwables to the root.** Can erase meaningful domain boundaries.
14. **Treating future return as task success.** The task can fail afterward.
15. **Thinking `exceptionally` only logs.** It can turn a failure into a fallback success.
16. **Retrying interrupts/cancellations immediately.** Coordination signals must be respected.
17. **Assuming a type-correct fallback is business-correct.** Integrity, permissions, and consistency must be checked.
18. **Unconditionally exposing raw causes in mapped exceptions.** Causes/messages can leak sensitive info.
19. **Assuming every aspect sees the same original error.** Precedence/mapping/recovery changes outcomes.
20. **Assuming mapper unit tests suffice for caller contracts.** Proxy boundaries, weaving, async, and type checks require integration tests.

## 26. Exercises

1. Run `AdviceExceptionContractDemo.java` and verify all stdout lines.
2. Why is `caller sameIdentity true`? If mapped into a new exception, would `==` still be true?
3. For `MAP_IO`, inspect the message, cause, and outermost stack trace of the mapped exception.
4. Change `FileNotFoundException` to a new `IOException`; how are subtype-catching callers affected?
5. Change `BAD_CHECKED` from `SQLException` to `IllegalStateException`; does the proxy wrapper behave the same?
6. Add an interface method without checked throws; try throwing `IOException` from the handler.
7. Add a policy that only logs audit and executes `throw original`; compare with a swallowing policy.
8. Make the audit sink throw an error in `finally` and explain which Throwable the caller sees.
9. Create a `try-with-resources` where both work and `close` fail; observe suppressed, then map with cause.
10. Create two around advices—retry and mapping—reverse their order, and compare the errors each layer receives.
11. Write a policy that retries only one transient error subtype, with attempt limits and deadlines.
12. Simulate a charge timing out after side effects; why does retry need an idempotency key?
13. Use `Optional.empty()` for not-found while propagating network errors; explain why.
14. Return `null` for a proxy method returning `int` and examine the unboxing failure.
15. Create a future that completes exceptionally; compare `get()` and `join()`.
16. Attach `exceptionally(error -> "DEFAULT")` and determine when the caller stops seeing the error.
17. Attach `whenComplete` with a callback that throws; inspect the resulting stage's semantics.
18. Build an error-code taxonomy for not-found, forbidden, and unavailable without parsing messages.
19. Write a test verifying the raw target skips proxy mapping while the wrapped target enforces the policy.
20. Design metrics separating failed attempts, failed caller invocations, and successful recoveries.

**Self-check:** How does preserving differ from mapping in object identity? When should subtypes be preserved? Why can Java Dynamic Proxy produce `UndeclaredThrowableException`? How can recovery violate non-null/primitive contracts? How do `cause` and `suppressed` differ? When a future returns normally yet completes exceptionally, which advice can observe it? Can retries duplicate side effects?

## Conclusion

**Exceptions are meaningful method outputs, not artifacts that advice may arbitrarily erase.** In AOP, default to **preserving the original Throwable** when merely observing. At clear abstraction boundaries, you may **translate intentionally**, preserving cause and valid taxonomy; when permitted by the business contract, you may **recover** with a meaningful fallback; retry only with idempotency and deadline/cancellation controls.

Distinguish target errors, advice errors, technical wrappers, cleanup errors, and asynchronous failures. Final decisions must be verified against **the values or exceptions the caller actually observes**—including through proxies/weaving—not merely by log lines inside an advice.
