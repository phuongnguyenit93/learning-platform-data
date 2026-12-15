# Returning Results with `Carrier.call` and `ScopedValue.CallableOp`

## 1. Objectives and Version Scope

In the **Scoped Values** chapter of the `JAVA_VERSION_JAVA24` module, we explore how to pass **read-only context along the execution scope** to methods deep in the call stack without forwarding parameters through every layer. This lesson focuses on the case where **an operation must return a result**, using two components in `java.lang`:

- `ScopedValue.Carrier.call(...)`: executes an operation **within the specified bindings**, receives the operation's result, and restores the bindings upon completion.
- `ScopedValue.CallableOp<R, X>`: a functional interface for an operation that **returns `R`** and may declare **throwing an exception of type `X`**.

You will learn how to create, use, and nest multiple bindings, receive values from `call`, propagate checked exceptions without wrapping them in `RuntimeException`, verify `Carrier` immutability, and handle errors when a binding ends.

### Feature Status to Remember

| JDK | Scoped Values Status | How to Run Examples |
| --- | --- | --- |
| **Java 24** | **JEP 487 — Scoped Values (Fourth Preview)** | Requires `--enable-preview` with source level 24 |
| **Java 25** | **JEP 506 — Scoped Values (Standardized)** | No preview flag needed for this API |
| **Java 26 and later** | Standard API remains present and `Carrier.call` rules still apply | Compile/run like a regular API |

**Note on enduring knowledge:** `Carrier` and `CallableOp` are not legacy APIs. Both continue to be used after Scoped Values became standard in Java 25. This lesson explains Java 24 behavior while **preferring examples that run directly on JDK 25+**, rather than depending on a preview of a non-LTS JDK. Do not confuse the standardized status of Scoped Values with **Structured Concurrency**, which remains preview in recent JDKs. Other features in the Java 24 module such as Stream Gatherers, Class-File API, virtual thread improvements, AOT, and post-quantum cryptography have their own lifecycles; do not infer shared preview flags solely from the JDK version number.

## 2. Problem: Deep Stack Methods Need Context and Must Return Data

Suppose a request carries a tracking code `requestId`. The controller calls a service, and the service calls a report builder. Only the report builder needs to read that code; passing `requestId` through every method signature can make the API verbose:

```text
controller(requestId)
    └── service(requestId)
            └── reportBuilder(requestId) → String
```

With `ScopedValue`, the controller binds a key to data in a **dynamic scope**. Methods called directly or indirectly in the same call flow that have access to the key can read the value:

```text
ScopedValue.where(REQUEST_ID, "req-42").call(...)
    └── service()
            └── reportBuilder() → reads REQUEST_ID.get()

call(...) → receives String and ends binding
```

Unlike performing only side effects, the goal here is to **return a result directly** to the caller. That is why `Carrier.call` is used instead of `Carrier.run`.

**Important:** `call` executes the operation **synchronously on the current thread**; it does not spawn a virtual thread, use an executor, or run asynchronously. Scoped Values help organize context; if concurrent execution is needed, combine them with appropriate concurrency tools.

## 3. Understanding the Standard API Signatures Starting in Java 25

### 3.1. `ScopedValue` and `Carrier`

Relevant methods:

```java
// Creates a new key; initially unbound on any thread.
static <T> ScopedValue<T> ScopedValue.newInstance()

// Creates a Carrier containing one key → value mapping.
static <T> ScopedValue.Carrier ScopedValue.where(
    ScopedValue<T> key, T value
)

// Adds or replaces a mapping in a new Carrier; does not mutate the old Carrier.
<T> ScopedValue.Carrier Carrier.where(ScopedValue<T> key, T value)

// Executes a value-returning operation within the corresponding dynamic scope.
<R, X extends Throwable> R Carrier.call(
    ScopedValue.CallableOp<? extends R, X> op
) throws X

// Executes an operation that returns no result.
void Carrier.run(Runnable op)
```

These are **simplified presentation signatures** to illustrate type meaning; the actual declarations live on the corresponding types in the Java standard library.

A `Carrier` is an **immutable, thread-safe collection of mappings**. Creating a `Carrier` **does not bind the keys in the thread yet**; only when `run` or `call` is invoked do the bindings take effect for the duration of the operation.

### 3.2. `ScopedValue.CallableOp<R, X>`

The functional interface is conceptually defined as follows (below, **the enclosing `ScopedValue` class is omitted**; the full name in usage is `ScopedValue.CallableOp`):

```java
@FunctionalInterface
public interface CallableOp<R, X extends Throwable> {
    R call() throws X;
}
```

Where:

| Component | Role |
| --- | --- |
| `R` | Return type of the operation: `String`, boxed `int`, `record`, `List`… |
| `X extends Throwable` | Exception type the operation is permitted to declare |
| `call() throws X` | Single abstract method, usable with lambdas or method references |
| `Carrier.call(op)` | Returns `R` directly; propagates exceptions thrown by the operation |

This is **not** `java.util.concurrent.Callable<V>`: `Callable` in the concurrent package declares `call() throws Exception`, whereas `ScopedValue.CallableOp<R, X>` preserves the **exception type parameter `X`** for more precise compiler inference. You also do not need to create a `Future` or call `get()` as with an executor.

### 3.3. How Does `run` Differ from `call`?

| Aspect | `Carrier.run(Runnable)` | `Carrier.call(CallableOp<R,X>)` |
| --- | --- | --- |
| Return value | `void` | `R` |
| Functional interface | `Runnable`, method `run()` | `ScopedValue.CallableOp<R,X>`, method `call()` |
| Checked exceptions | `Runnable.run()` does not declare checked exceptions | `CallableOp.call()` can declare `throws X` |
| Auto-restored binding | Yes | Yes |
| Runs on current thread | Yes | Yes |
| Used for | Logging, calling `void` methods | Computing, reading data, aggregating, and **returning results** |

Choose based on output requirements, not on an assumption that `call` "runs concurrently" while `run` "runs sequentially": **neither spawns threads on its own**.

## 4. First Example: Returning a `String` Without Passing Context Through Every Function

Create the file `RequestMessage.java`:

```java
public class RequestMessage {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    private static String buildMessage() {
        // Only code with access to the REQUEST_ID key can read the binding.
        return "Report for " + REQUEST_ID.get();
    }

    private static String generateReport() {
        // Does not need to accept requestId as a parameter.
        return buildMessage();
    }

    static String handle(String requestId) {
        return ScopedValue.where(REQUEST_ID, requestId)
            .call(RequestMessage::generateReport);
    }

    public static void main(String[] args) {
        System.out.println(handle("req-42"));
        System.out.println("Outside scope: " + REQUEST_ID.isBound());
    }
}
```

With **JDK 25 and later**:

```bash
java --version
java RequestMessage.java
```

Output:

```text
Report for req-42
Outside scope: false
```

Step-by-step analysis:

1. `ScopedValue.newInstance()` creates a **key**, providing no default value.
2. `ScopedValue.where(REQUEST_ID, requestId)` creates a `Carrier` holding the mapping.
3. `Carrier.call(RequestMessage::generateReport)` binds the key **on the call flow** and invokes the method reference.
4. `generateReport()` calls `buildMessage()`; the deeper method reads `REQUEST_ID.get()` from the active binding.
5. `generateReport()` returns a string; `call()` returns **that exact string** to `handle()`.
6. When `call()` exits the scope, the binding is restored; `REQUEST_ID.isBound()` returns `false` outside.

**No `REQUEST_ID.set(...)` assignment mechanism exists:** Scoped Values do not let you directly overwrite the current binding like `ThreadLocal.set`. When you want a different value, you open a **nested scope** with a new binding and let scope exit restore the previous one automatically.

## 5. Handling Checked Exceptions with `CallableOp<R, X>`

Preserving exception types is a core feature of `Carrier.call`. Suppose a data-processing operation may throw `IOException`.

Create `CheckedResult.java`:

```java
import java.io.IOException;

public class CheckedResult {
    private static final ScopedValue<String> SOURCE =
        ScopedValue.newInstance();

    static String readRecord() throws IOException {
        String source = SOURCE.get();
        if (source.isBlank()) {
            throw new IOException("Data source is blank");
        }
        return "Read: " + source;
    }

    static String process(String source) throws IOException {
        // This interface declares R=String and X=IOException.
        ScopedValue.CallableOp<String, IOException> action =
            CheckedResult::readRecord;

        return ScopedValue.where(SOURCE, source).call(action);
    }

    public static void main(String[] args) {
        try {
            System.out.println(process("inbox"));
            System.out.println(process(""));
        } catch (IOException e) {
            System.out.println("I/O error: " + e.getMessage());
        }
        System.out.println("Restored: " + !SOURCE.isBound());
    }
}
```

Output:

```text
Read: inbox
I/O error: Data source is blank
Restored: true
```

**Key points:**

- `CallableOp<String, IOException>` describes an operation that **returns `String` or throws `IOException`**. It does not convert exceptions into a `String` value.
- `Carrier.call(action)` declares `throws X`, so `process(...)` can declare `throws IOException` and the caller catches the exact type. **No need for `ExecutionException`, `Future.get()`, or wrapping in `RuntimeException`**.
- Even when `readRecord()` throws `IOException`, the `SOURCE` binding is still restored before the exception leaves `call()`.
- The example uses a simulated exception to verify the contract; in real applications, `readRecord()` might call `Files.readString(...)` or other I/O APIs with checked exceptions.

You can also pass a lambda directly if the compiler has enough context:

```java
static String processInline(String source) throws java.io.IOException {
    return ScopedValue.where(SOURCE, source)
        .call(() -> readRecord());
}
```

This is an **additional method for the `CheckedResult` class** above, not a standalone program. When behavior needs reuse or you want `X` clearly visible in a public API, declaring an explicit `CallableOp<R,X>` variable as in the main example is more readable.

### Can `CallableOp` Return `null`?

**Yes.** The API specification permits the operation to return `null`. However, in business code, consider returning `Optional<R>`, a status record, or a meaningful exception if `null` is likely to cause confusion. Returning `null` does not affect the binding restoration mechanism.

## 6. Attaching Multiple Values to the Same `Carrier`

A real request often needs both a **request ID** and a **locale**. `Carrier.where(...)` can build a new carrier containing multiple mappings.

Create the file `ReportContext.java`:

```java
import java.util.Locale;

public class ReportContext {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
    private static final ScopedValue<Locale> LOCALE =
        ScopedValue.newInstance();

    static String render() {
        return REQUEST_ID.get() + "@" + LOCALE.get().toLanguageTag();
    }

    static String handle(String id, Locale locale) {
        return ScopedValue.where(REQUEST_ID, id)
            .where(LOCALE, locale)
            .call(ReportContext::render);
    }

    public static void main(String[] args) {
        System.out.println(
            handle("req-101", Locale.forLanguageTag("vi-VN"))
        );
        System.out.println(REQUEST_ID.isBound());
        System.out.println(LOCALE.isBound());
    }
}
```

Output:

```text
req-101@vi-VN
false
false
```

A `Carrier` does not have to contain values of the same type: one key can be `ScopedValue<String>`, another `ScopedValue<Locale>` or `ScopedValue<RequestContext>`. All are bound **simultaneously and consistently** during the operation passed to `call`.

**Recommendation:** if multiple fields always travel together and share the same lifecycle, you can use a `record RequestContext(String id, Locale locale)` and bind it to a single `ScopedValue<RequestContext>`. This reduces the number of individual keys while maintaining an immutable context structure.

## 7. `Carrier` Is Immutable; Creating a Carrier Does Not Create a Binding

Create `CarrierImmutability.java`:

```java
public class CarrierImmutability {
    private static final ScopedValue<String> MODE =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.Carrier original =
            ScopedValue.where(MODE, "read");

        ScopedValue.Carrier modified =
            original.where(MODE, "write");

        System.out.println(original.get(MODE));
        System.out.println(modified.get(MODE));
        System.out.println(MODE.isBound());

        String result = modified.call(() -> MODE.get());
        System.out.println(result);
        System.out.println(MODE.isBound());
    }
}
```

Output:

```text
read
write
false
write
false
```

It is especially important to distinguish the **two `get` methods**:

| Call | Where does it read from? | Condition |
| --- | --- | --- |
| `carrier.get(KEY)` | Value **stored in the Carrier's mapping** | Carrier must contain KEY; otherwise throws `NoSuchElementException` |
| `KEY.get()` | Value **currently bound on the current thread** | Thread must be inside a scope where KEY is bound; otherwise throws `NoSuchElementException` |
| `KEY.orElse(fallback)` | Binding on the current thread; if none, uses fallback | Does not require KEY to be bound |
| `KEY.isBound()` | Reports whether the current thread has a binding | Returns `boolean` |

In the example above, even though `original.get(MODE)` returns `"read"`, `MODE.isBound()` is still `false` before `call` is invoked. This prevents the common misconception that `Carrier.where(...)` behaves like `ThreadLocal.set(...)`.

**Note on `null`:** a mapped value may be `null`. A key bound to `null` is still considered **bound**; checking `isBound()` differs from checking `get() != null`. For an unbound key, `get()` throws `NoSuchElementException`. Do not arbitrarily use `null` to represent both "no binding" and "bound with no data."

## 8. Nested Scopes: Rebinding and Automatic Restoration

Bindings in Scoped Values are **dynamic and can be temporarily shadowed (rebound)**. When the inner scope ends, the previous value reappears.

Create `NestedCalls.java`:

```java
public class NestedCalls {
    private static final ScopedValue<String> ENV =
        ScopedValue.newInstance();

    static String inspect() {
        return ENV.get();
    }

    public static void main(String[] args) {
        String result = ScopedValue.where(ENV, "outer").call(() -> {
            String before = inspect();

            String inner = ScopedValue.where(ENV, "inner")
                .call(NestedCalls::inspect);

            String after = inspect();
            return before + " | " + inner + " | " + after;
        });

        System.out.println(result);
        System.out.println("Outside scope: " + ENV.isBound());
    }
}
```

Output:

```text
outer | inner | outer
Outside scope: false
```

Explanation:

1. The outer `call` binds `ENV = "outer"`.
2. The inner `call` temporarily binds `ENV = "inner"` and returns the corresponding string.
3. After the inner `call` finishes, the previous binding `"outer"` is restored.
4. When the outer `call` finishes, the key returns to the **unbound** state.

**Do not use rebinding to update global state.** The new binding lives only inside the inner scope and does not mutate the old carrier or the bindings of other threads.

### Visualizing the Binding Stack

```text
Before call:           ENV unbound
    │
    ├─ call(outer):    ENV → "outer"
    │      │
    │      ├─ call(inner): ENV → "inner"
    │      └─ exits:       ENV → "outer"
    │
    └─ exits:          ENV unbound
```

## 9. Exceptions and Binding Restoration: Leak-Free Testing

`Carrier.call` restores bindings whether the operation finishes normally **or throws an exception**. This is a key design difference from `ThreadLocal`, where developers must manually call `remove()` or restore values inside `finally`.

Create `ScopeCleanup.java`:

```java
public class ScopeCleanup {
    private static final ScopedValue<String> CONTEXT =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.CallableOp<String, IllegalStateException> failing =
            () -> {
                if (!"active".equals(CONTEXT.get())) {
                    throw new AssertionError("Incorrect binding");
                }
                throw new IllegalStateException("demo");
            };

        try {
            ScopedValue.where(CONTEXT, "active").call(failing);
        } catch (IllegalStateException e) {
            System.out.println("Caught error: " + e.getMessage());
        }

        System.out.println("Cleaned up: " + !CONTEXT.isBound());
    }
}
```

Output:

```text
Caught error: demo
Cleaned up: true
```

**Boundary of the guarantee:** this mechanism cleans up the **binding**; it **does not** automatically undo other side effects (database writes, HTTP requests sent, object mutations). If the operation alters external data, you still need transactions, resource management, timeouts, and appropriate error-handling policies.

### The `StructureViolationException` Issue

If an operation opens a `StructuredTaskScope` (the Structured Concurrency API, still preview in current JDKs) and **fails to close that scope properly**, the Javadoc notes that a structure violation may be detected and `StructureViolationException` thrown when `call` finishes. This rule **does not require using Structured Concurrency** to invoke `Carrier.call`; all standalone examples in this lesson use only standard Scoped Values and do not require enabling preview on JDK 25+.

## 10. Using `CallableOp` with Method References and Layered Architecture

A strength of `CallableOp` is enabling multi-layer processing while preserving result and exception types:

```text
HTTP handler
  └─ ScopedValue.where(REQUEST, context).call(service::execute)
         └─ service.execute()
              └─ repository.load()
                   └─ REQUEST.get()
         ← returns Result, or propagates IOException
  ← binding is restored
```

A short application pattern (`service` and `Result` classes belong to the application):

```java
// Sketch snippet, not a standalone program.
Result handle(RequestContext context) throws java.io.IOException {
    ScopedValue.CallableOp<Result, java.io.IOException> task =
        service::execute;
    return ScopedValue.where(REQUEST_CONTEXT, context).call(task);
}
```

In real code, declare keys with **narrow** visibility (such as `private static final ScopedValue<RequestContext>`) and expose controlled method APIs instead of making every key public. Any code holding a reference to a key can call `get()` when bound; **Scoped Values alone are not an absolute security boundary**.

Use a `record` or immutable object for request metadata; `ScopedValue` does not turn mutable objects into immutable ones. If you bind an `ArrayList` and multiple child tasks modify it concurrently, you must still resolve data races and synchronization as usual.

## 11. Relationship with Virtual Threads and Structured Concurrency

Scoped Values **bind to the executing thread**. Functions in the same call stack (called directly or indirectly) within the scope can read them via `get()`.

**Not every new thread automatically inherits bindings.** For instance, calling `Thread.ofVirtual().start(...)` or submitting work to an executor does not automatically establish scoped-binding inheritance like a `StructuredTaskScope`. If you need the data on an independent task, bind a separate scope inside that task or design explicit context passing.

In **Structured Concurrency**, subtasks forked from a valid scope can **inherit scoped bindings**, following the rules of capturing bindings when the scope is opened. This extends the dynamic scope model across a task tree. However, the `StructuredTaskScope` API remains **preview and differs across Java 24/25/26/27**; do not mix an older `StructuredTaskScope` example with standard `ScopedValue` without checking the target JDK.

Distinguish these tools:

| Tool | Primary Value | Status |
| --- | --- | --- |
| `ScopedValue.where(...).call(...)` | Short-lived context propagation, typed return value, automatic restoration | **Standard from JDK 25** |
| Virtual threads | Many I/O-bound tasks with lightweight thread cost | **Standard from JDK 21** |
| `Gatherers.mapConcurrent(...)` | Concurrent stream mapping, bounded mapper, preserves order for ordered sources | **Standard from JDK 24** |
| `StructuredTaskScope` | Managing the lifecycle of a parent–child task group, join/cancel | **Still preview** in recent JDKs |

If the requirement is simply computing a report on a single thread, using `Carrier.call` **does not require** Structured Concurrency or virtual threads. Do not add concurrency merely because the lesson mentions newer technologies.

## 12. Common Errors and How to Fix Them

### `NoSuchElementException` When Calling `KEY.get()`

**Cause:** the key is not bound in the current thread, or execution has left the dynamic scope. **Fix:** ensure the read occurs inside `where(KEY,value).call(...)` or `run(...)`; if the value is optional, use `isBound()`/`orElse(...)` per the application contract.

### Confusing `Carrier.get(KEY)` with `KEY.get()`

**Cause:** `Carrier.get` only reads the carrier's configuration data and **does not require being inside a scope**. `KEY.get` reads the current thread's dynamic binding. **Fix:** use `carrier.get` to inspect a mapping before running; use `KEY.get` inside handler logic within the scope.

### Using `run` When Wanting to Return a Result

**Cause:** `Runnable.run()` returns `void`. **Fix:** use `call(() -> compute())` to return a typed result instead of extracting data by writing into a mutable variable from a lambda just to "pass a result out."

### Thinking `call` Automatically Switches to a Virtual Thread

**Cause:** the API does not spawn threads on its own. **Fix:** if parallel execution is needed, design a separate task/executor or Structured Concurrency strategy and decide how to carry context across thread boundaries.

### Reading a Key After `call` Has Finished

**Cause:** confusing data held in a `Carrier` with an active binding. **Fix:** the value returned from `call` is normal data and can be retained; **the binding itself is restored**. If context data is needed after the scope, return it as part of the result value.

### Preview Errors on JDK 24

**Cause:** Scoped Values are still preview in JDK 24. **Fix:** enable preview when compiling/running on **JDK 24 itself**. **Do not keep these flags solely for Scoped Values on JDK 25+**.

### Exceptions Incorrectly Wrapped or Swallowed

**Cause:** trying to use `Runnable` for an operation that throws a checked exception, or wrapping everything in `RuntimeException` due to misunderstanding the signature. **Fix:** declare `CallableOp<R, IOException>` and let `Carrier.call` propagate the exception of type `X`; the caller remains responsible for error handling.

## 13. Testing and Exercises

Minimal tests to have before using in a multi-request environment:

1. **Result:** `call` returns the right type and value; does not rely on mutable global variables.
2. **Success cleanup:** after `call`, no binding remains if the key was initially unbound.
3. **Failure cleanup:** the operation throws a checked exception; the caller catches the exact type and the binding is still restored.
4. **Rebinding:** outer scope `"outer"`, inner scope `"inner"`; after the inner scope, `"outer"` must be read again.
5. **Immutable Carrier:** `carrier.where(KEY,newValue)` returns a new carrier without altering mappings in the old carrier.
6. **Context in other threads:** confirm bindings are not inherited by default across arbitrary thread creation, including virtual threads.
7. **Compatibility:** examples run without preview on JDK 25+, while JDK 24 requires the proper preview flags.

### Exercise 1 — Returning a Record

Create `record Report(String requestId, int itemCount)`. Use `ScopedValue<String> REQUEST_ID` and `Carrier.call` to invoke a method that constructs `Report`; inside that method, retrieve the request ID from `REQUEST_ID.get()` and take `itemCount` from a parameter or business logic. Print the report and verify `REQUEST_ID.isBound() == false`.

### Exercise 2 — Two Values, One Result

Create `ScopedValue<String> USER` and `ScopedValue<java.util.Locale> LOCALE`; use `ScopedValue.where(USER, "An").where(LOCALE, Locale.forLanguageTag("vi-VN")).call(...)` to return the string `"An/vi-VN"`. Ensure both bindings are restored upon return.

### Exercise 3 — Checked Exceptions

Create `ScopedValue.CallableOp<Integer, java.io.IOException>`. If the bound data is invalid, throw `IOException`; if valid, return an `Integer` result. Verify that the calling method must declare `throws IOException` or handle it with `catch`.

### Exercise 4 — Comparison with `ThreadLocal`

Rewrite a utility currently using `ThreadLocal<String>` to carry a request ID across three function layers. Evaluate: who is allowed to assign a new value, the restoration point, behavior on exceptions, risk of context leakage when using a thread pool, and choosing a stable API by JDK version.

**Guiding answers:** `call` returns the operation's result directly; `CallableOp<R, X>` preserves checked exception types; `Carrier` is not mutated when calling `where`; rebinding creates a new dynamic scope and automatically rolls back to the previous binding; `call` does not create threads on its own.

## 14. Running by Version and Official References

### JDK 24 (Preview Version for Reference)

With the file `RequestMessage.java`:

```bash
# Only when using JDK 24.
java --version
java --enable-preview --source 24 RequestMessage.java

# Or compile first then run with JDK 24.
javac --enable-preview --release 24 RequestMessage.java
java --enable-preview RequestMessage
```

### JDK 25 and Later (Standard API)

```bash
java --version
java RequestMessage.java

# Or:
javac RequestMessage.java
java RequestMessage
```

**Note:** `--enable-preview --release 24` is only valid when the compiler is JDK 24, because Java only supports enabling preview for **the current compiler version**. On JDK 25+, `ScopedValue`/`Carrier`/`CallableOp` are standard, so these flags are unnecessary.

References:

- [OpenJDK — JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): feature status on JDK 24.
- [Oracle JDK 24 — `ScopedValue`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) and [`ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html): API signatures and rollback rules in the preview release.
- [Oracle JDK 24 — `ScopedValue.CallableOp`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.CallableOp.html): result and exception type parameters in preview.
- [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506): JDK 25 standardization of the API.
- [Oracle JDK 25 — `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html), [`Carrier`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html), [`CallableOp`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.CallableOp.html): official rules for binding, result types, exceptions, and execution.
- [Oracle JDK 26 — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.Carrier.html): confirms `call` and `where` remain present in newer JDKs.
- [Oracle JDK 25 — Scoped Values in the Core Libraries Guide](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): usage patterns for methods and structured child tasks.

**Key takeaway:** `ScopedValue.where(KEY,value)` creates an **immutable Carrier**; `Carrier.call(CallableOp<R,X>)` binds context for **synchronous** execution, **directly returns `R` or propagates exception `X`**, and then automatically restores bindings on both success and error. This is a **standard mechanism starting in Java 25**, well-suited for read-only context data with a well-defined lifecycle.
