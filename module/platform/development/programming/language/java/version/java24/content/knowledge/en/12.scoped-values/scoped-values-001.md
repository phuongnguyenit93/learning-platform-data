# JEP 487: Scoped Values, Fourth Preview

> **Chapter:** Scoped Values — **JAVA_VERSION_JAVA24**. This lesson introduces how to pass context along the execution scope using `ScopedValue`, analyzes **JEP 487 (Fourth Preview in JDK 24)**, and compares it with the **standardized usage starting in JDK 25 under JEP 506**. This knowledge supports designing multi-task applications, especially when leveraging virtual threads and structured concurrency during JDK upgrades.

**Status as of November 2026:** `ScopedValue` **is not yet a standard API in Java 24**: programs referencing the API require `--enable-preview`. Starting in **Java 25**, `ScopedValue` is standardized and continues to appear in the Java 26–27 Javadoc, so **no preview flag is needed solely to use Scoped Values** on those JDKs. Conversely, `StructuredTaskScope` in the examples that propagate context to child tasks is **a separate preview API** whose version and syntax change; do not confuse the two statuses.

## 1. What Will You Learn After This Lesson?

After this lesson, you will be able to:

1. Explain why applications need **implicit context** and why `ScopedValue` fits data passed **one-way from caller to callees**.
2. Create a key with `ScopedValue.newInstance()`; bind with `ScopedValue.where(...).run(...)` or `.call(...)`; and read with `get()`, `isBound()`, `orElse()`, and `orElseThrow()`.
3. Distinguish the **dynamic scope of a call** from local variable scope or thread lifetime.
4. Understand **rebinding** in nested scopes, automatic binding restoration even when exceptions occur, and how to combine multiple keys with `ScopedValue.Carrier`.
5. Distinguish per-thread independent bindings from cases where child tasks **inherit bindings in structured concurrency**.
6. Identify API changes from JDK 23 to JDK 24 and the standardized status in Java 25.
7. Make the right choice between explicit parameters, `ScopedValue`, and `ThreadLocal`, especially when using virtual threads.

**Prerequisites:** Basic familiarity with Java records/lambdas, JDK 24 or newer installed, a terminal, and a UTF-8 editor. The main examples require only the JDK; the extension section on `StructuredTaskScope` uses another preview API.

## 2. Why Do We Need Scoped Values?

Suppose you are handling an HTTP request. You need to carry `requestId` and `locale` across multiple layers:

~~~text
HTTP handler(requestId, locale)
    └── OrderService.process(...)
          └── OrderRepository.find(...)
                └── DiagnosticLog.write(...)
~~~

If explicit parameters are used, every intermediate method must declare and forward the data, even when it does not directly use it. This sometimes clutters APIs or makes it hard to integrate callbacks invoked by frameworks.

A `ScopedValue<T>` acts as a **key** for the context. The caller creates a temporary **binding** between the key and a value, then runs code within that scope. Deeper methods, **if they have access to the same key**, can read the value without receiving a new parameter. The binding exists only within the **dynamic scope** of the operation.

~~~mermaid
flowchart TD
    A["Handler creates context<br/>requestId = req-42"] --> B["ScopedValue.where(KEY, ctx)<br/>.run(...)"]
    B --> C["Service handles request"]
    C --> D["Repository / Logger<br/>KEY.get()"]
    D --> E["run finishes"]
    E --> F["Restore previous binding<br/>or return to unbound"]
~~~

### Distinguishing Key, Binding, and Value

| Concept | Meaning |
|---|---|
| `ScopedValue<RequestContext> CONTEXT` | A **key** with data type `RequestContext`; typically declared `private static final`. |
| `ScopedValue.newInstance()` | Creates a **new key**, initially unbound in any thread. |
| `ScopedValue.where(CONTEXT, ctx)` | Creates a `Carrier` describing the key → value mapping. Does not yet activate the binding for the thread. |
| `.run(() -> ...)` / `.call(() -> ...)` | **Activates the binding during execution** of the task on the current thread and restores it upon completion. |
| `CONTEXT.get()` | Reads the current binding of the key in the current thread; may fail if not bound. |
| **Dynamic scope** | The scope of all calls executed inside `run`/`call`, not just the code written directly inside the lambda. |

**A misconception to avoid:** `private static final ScopedValue<...> CONTEXT` has a key that lives for the lifetime of the class, but **the bound value does not live for the lifetime of the class**. It is only active while the thread is executing inside the appropriate `run` or `call`.

## 3. Basic Example: Request Context Passing Through Multiple Methods

Create the file **`ScopedRequestDemo.java`**:

~~~java
public final class ScopedRequestDemo {

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    record RequestContext(String requestId, String locale) {}

    private static void handleRequest() {
        validate();
        saveOrder();
    }

    private static void validate() {
        System.out.println("Validate: " + CONTEXT.get().requestId());
    }

    private static void saveOrder() {
        log("Saved order");
    }

    private static void log(String message) {
        RequestContext ctx = CONTEXT.get();
        System.out.println(ctx.requestId() + " [" + ctx.locale()
                + "] " + message);
    }

    public static void main(String[] args) {
        RequestContext context =
                new RequestContext("req-42", "vi-VN");

        ScopedValue.where(CONTEXT, context).run(() -> {
            handleRequest();
        });

        System.out.println("Outside scope: " + CONTEXT.isBound());
    }
}
~~~

Output:

~~~text
Validate: req-42
req-42 [vi-VN] Saved order
Outside scope: false
~~~

**Key points:**

- `validate()` and `log()` do not have a `RequestContext` parameter, yet they can read the binding because they run on the **same dynamic call flow**.
- `RequestContext` is a `record` containing only `String`, illustrating an **immutable** value. In real systems, prefer an immutable context containing only necessary data.
- After `run` completes, the new binding is **removed from scope**; `CONTEXT.isBound()` returns `false` if there was no outer binding beforehand.
- `ScopedValue` does not automatically copy data into databases, logs, or other threads.

### Compile and Run Commands by Version

First:

~~~shell
java --version
javac --version
~~~

**Correct on JDK 24 (JEP 487 preview):**

~~~shell
javac --enable-preview --release 24 ScopedRequestDemo.java
java --enable-preview ScopedRequestDemo
~~~

Or run in source-file mode:

~~~shell
java --enable-preview --source 24 ScopedRequestDemo.java
~~~

**On JDK 25 and later (JEP 506 standardized):**

~~~shell
javac ScopedRequestDemo.java
java ScopedRequestDemo
~~~

You do not need `--enable-preview` when the program only uses `ScopedValue` and other standard APIs on Java 25+. If the project uses **`StructuredTaskScope`**, you must still follow the preview flag and API shape of that specific JDK version.

## 4. How Do `run()` and `call()` Differ?

`ScopedValue.where(KEY, value)` returns a `ScopedValue.Carrier`. This carrier can run two kinds of operations:

| Method | Operation type | Result |
|---|---|---|
| `Carrier.run(Runnable)` | Does not return a value | Returns `void`, restores binding when done. |
| `Carrier.call(ScopedValue.CallableOp<R, X>)` | Returns a value, may throw an exception | Returns `R`, propagates the thrown exception, and restores binding. |

Example of `call`:

~~~java
public class ScopedCallDemo {
    private static final ScopedValue<String> USER =
            ScopedValue.newInstance();

    private static String greet() {
        return "Hello " + USER.get();
    }

    public static void main(String[] args) {
        String greeting = ScopedValue.where(USER, "Linh")
                .call(ScopedCallDemo::greet);

        System.out.println(greeting);
        System.out.println(USER.orElse("<unbound>"));
    }
}
~~~

Output:

~~~text
Hello Linh
<unbound>
~~~

Some pre-JDK 24 resources use `ScopedValue.runWhere(...)` and `ScopedValue.callWhere(...)`. This is syntax from older preview rounds (e.g., Java 23) and **is not used in Java 24/25+ code**. Since JEP 487, the appropriate idiom is **`ScopedValue.where(key, value).run(...)`** or **`.call(...)`**, and this syntax continues in the standard Java 25 API.

## 5. Reading a Binding and Handling the Unbound Case

Current reading API:

~~~java
T value = KEY.get();
boolean bound = KEY.isBound();
T fallback = KEY.orElse(otherValue);
T strict = KEY.orElseThrow(
        () -> new IllegalStateException("Missing request context"));
~~~

Standalone example:

~~~java
import java.util.NoSuchElementException;

public class ScopedLookupDemo {
    private static final ScopedValue<String> TRACE_ID =
            ScopedValue.newInstance();

    private static void show() {
        System.out.println("isBound = " + TRACE_ID.isBound());
        System.out.println("orElse = " + TRACE_ID.orElse("none"));

        try {
            System.out.println("get = " + TRACE_ID.get());
        } catch (NoSuchElementException ex) {
            System.out.println("get: not bound yet");
        }
    }

    public static void main(String[] args) {
        show();
        ScopedValue.where(TRACE_ID, "trace-1").run(
                ScopedLookupDemo::show);
        show();
    }
}
~~~

Output:

~~~text
isBound = false
orElse = none
get: not bound yet
isBound = true
orElse = trace-1
get = trace-1
isBound = false
orElse = none
get: not bound yet
~~~

**Note on `null`:** `ScopedValue.where(KEY, null)` is a **valid** binding according to the Javadoc. When bound to `null`, `isBound()` still returns `true` and `get()` can return `null`. Therefore, do not use `KEY.get() != null` to conclude "there is a binding"; use `isBound()`. In real applications, avoid binding `null` when possible to reduce ambiguity.

## 6. Rebinding: Temporarily Replacing Context in a Nested Scope

A key can be rebound for a **child scope**. Within that scope, `KEY.get()` reads the **nearest binding in dynamic scope**; upon exit, the value in the enclosing scope is restored.

Create **`ScopedRebindingDemo.java`**:

~~~java
public class ScopedRebindingDemo {
    private static final ScopedValue<String> ROLE =
            ScopedValue.newInstance();

    private static void printRole(String point) {
        System.out.println(point + ": " + ROLE.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(ROLE, "reader").run(() -> {
            printRole("Outer");

            ScopedValue.where(ROLE, "admin").run(() -> {
                printRole("Inner");
            });

            printRole("Back");
        });

        System.out.println("After all: " + ROLE.isBound());
    }
}
~~~

Output:

~~~text
Outer: reader
Inner: admin
Back: reader
After all: false
~~~

Diagram:

~~~text
Unbound
└── where(ROLE, "reader").run(...)
    ├── ROLE.get() → "reader"
    └── where(ROLE, "admin").run(...)
        └── ROLE.get() → "admin"
    └── ROLE.get() → "reader"
Unbound
~~~

**Rebinding is different from mutation:** There is no `ROLE.set("admin")` statement. Code in the child scope **does not modify** the binding in the parent scope; it only creates a **temporary new binding**, then automatically reverts to the old value. However, if **the value is a mutable object**, the object itself can still be mutated. Therefore, the safe practice is usually to bind a record, string, or immutable object.

### What Is Rebinding Used For?

Rebinding is useful when you need to:

- Switch the locale for just one report-export step.
- Set a different correlation ID for a sub-operation while automatically restoring the parent correlation ID.
- Test a specific configuration in tests without modifying global data.

**Do not** treat rebinding a key holding a user role as a privilege-escalation mechanism. Authorization decisions must rely on proper authentication/authorization mechanisms; avoid giving untrusted code access to the key or letting it set privileged context on its own.

## 7. Combining Multiple Values with `ScopedValue.Carrier`

`ScopedValue.Carrier` is an immutable object holding one or more key/value mappings. `where(...)` returns a new carrier and can be chained:

~~~java
import java.util.Locale;

public class ScopedCarrierDemo {
    private static final ScopedValue<String> TRACE_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<Locale> LOCALE =
            ScopedValue.newInstance();

    private static String message() {
        return TRACE_ID.get() + " / " + LOCALE.get().toLanguageTag();
    }

    public static void main(String[] args) {
        String result = ScopedValue
                .where(TRACE_ID, "trace-24")
                .where(LOCALE, Locale.forLanguageTag("vi-VN"))
                .call(ScopedCarrierDemo::message);

        System.out.println(result);
        System.out.println(TRACE_ID.isBound()); // false
        System.out.println(LOCALE.isBound());   // false
    }
}
~~~

Output:

~~~text
trace-24 / vi-VN
false
false
~~~

With `Carrier.where`, if the same key appears again, the later mapping replaces the earlier one **in the new carrier**. A Carrier that has not invoked `run`/`call` **does not change any active binding**.

| API | Effect |
|---|---|
| `ScopedValue.where(A, a)` | Creates a Carrier containing the mapping `A → a`. |
| `carrier.where(B, b)` | Creates a new Carrier adding `B → b`. |
| `carrier.run(...)` | Applies all mappings while executing the task, returning no result. |
| `carrier.call(...)` | Applies all mappings and returns the result from the task. |
| `carrier.get(A)` | Reads the value stored in the Carrier, **different** from reading the dynamic binding via `A.get()`. |

In systems with many context attributes, consider bundling them into **an immutable record** and binding it through a single `ScopedValue<RequestContext>`; the number of keys should generally be kept moderate. The API is designed for efficient reads, but there is no rule that "the more scoped values, the faster it gets."

## 8. Bindings Are Automatically Restored Even When Exceptions Occur

`run` and `call` guarantee that the scope is exited **both when the operation completes normally and when it throws an exception**. Example:

~~~java
public class ScopedExceptionDemo {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TRACE, "outer").run(() -> {
            try {
                ScopedValue.where(TRACE, "inner").run(() -> {
                    System.out.println("Inner: " + TRACE.get());
                    throw new IllegalStateException("Test error");
                });
            } catch (IllegalStateException ex) {
                System.out.println("Catch: " + ex.getMessage());
            }

            System.out.println("After catch: " + TRACE.get());
        });

        System.out.println("End of program: " + TRACE.isBound());
    }
}
~~~

Output:

~~~text
Inner: inner
Catch: Test error
After catch: outer
End of program: false
~~~

Here, the exception from the child scope is thrown outward; the `inner` binding disappears right when that scope exits. After `catch`, the `outer` binding remains active for the code inside the parent scope. After the parent scope finishes, the key becomes unbound again.

This is a key advantage over manually managing a `ThreadLocal` with `set` and `remove`: you do not have to remember to write manual binding cleanup logic in `finally` for every call. However, `ScopedValue` does not replace closing connections, rolling back transactions, or managing resources with `try-with-resources`.

## 9. Virtual Threads and Request Isolation

A `static final` key can be shared across multiple threads, but **a binding is local to the executing thread**. Two independent virtual threads can bind the same key to two different values:

~~~java
public class ScopedVirtualThreadsDemo {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    private static Runnable task(String id) {
        return () -> ScopedValue.where(TRACE, id).run(() -> {
            System.out.println(Thread.currentThread().isVirtual()
                    + " / " + TRACE.get());
        });
    }

    public static void main(String[] args)
            throws InterruptedException {
        Thread a = Thread.ofVirtual().start(task("A"));
        Thread b = Thread.ofVirtual().start(task("B"));

        a.join();
        b.join();

        System.out.println("Main bound: " + TRACE.isBound());
    }
}
~~~

You may see:

~~~text
true / A
true / B
Main bound: false
~~~

The first two lines may **appear in reverse order**, but virtual thread `A` will never mistakenly read `B`'s binding. This is very useful for request context, telemetry, and trace IDs in servers handling many concurrent requests.

**An important limitation:** A new thread started freely with `Thread.ofVirtual().start(...)` or `new Thread(...)` **does not automatically inherit scoped-value bindings** from the thread that created it. The example above works because **each thread binds its own value** inside `task`. Propagating bindings to **structured child tasks** is a separate mechanism covered in the next section.

## 10. Inheriting Context in Child Tasks with StructuredTaskScope

Scoped Values allow propagating context to child threads in **structured concurrency**: when opening a task scope, the runtime captures the current thread's bindings; subtasks forked via `fork` inside the scope can inherit them. The parent does not leave the task scope before subtasks are properly resolved/closed.

~~~mermaid
flowchart TD
    A["Parent thread<br/>binds TRACE = trace-123"] --> B["Open StructuredTaskScope<br/>capture bindings"]
    B --> C["fork subtask 1<br/>TRACE.get() = trace-123"]
    B --> D["fork subtask 2<br/>TRACE.get() = trace-123"]
    C --> E["join / close"]
    D --> E
    E --> F["Parent exits binding scope<br/>TRACE returns to previous state"]
~~~

### Example for JDK 24: Both APIs Are Preview

Create **`ScopedChildren24.java`**:

~~~java
import java.util.concurrent.StructuredTaskScope;

public class ScopedChildren24 {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    private static String child() {
        return TRACE.get();
    }

    public static void main(String[] args) throws Exception {
        String result = ScopedValue.where(TRACE, "trace-24").call(() -> {
            try (var scope =
                    new StructuredTaskScope.ShutdownOnFailure()) {

                var first = scope.fork(ScopedChildren24::child);
                var second = scope.fork(ScopedChildren24::child);

                scope.join().throwIfFailed();
                return first.get() + " | " + second.get();
            }
        });

        System.out.println(result);
    }
}
~~~

Run **specifically on JDK 24**:

~~~shell
javac --enable-preview --release 24 ScopedChildren24.java
java --enable-preview ScopedChildren24
~~~

Output:

~~~text
trace-24 | trace-24
~~~

This code uses both **JEP 487 (Scoped Values, Fourth Preview)** and **JEP 499 (Structured Concurrency, Fourth Preview)**. The two APIs have separate lifecycles: when moving to Java 25, Scoped Values are standard, but **Structured Concurrency remains preview (JEP 505)** and **the scope creation API has changed**.

### Example Suitable for Java 25: `StructuredTaskScope.open()`

In **JDK 25**, update how the scope is created and joined for that version, for example in **`ScopedChildren25.java`**:

~~~java
import java.util.concurrent.StructuredTaskScope;

public class ScopedChildren25 {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    private static String child() {
        return TRACE.get();
    }

    public static void main(String[] args) throws Exception {
        String result = ScopedValue.where(TRACE, "trace-25").call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var first = scope.fork(ScopedChildren25::child);
                var second = scope.fork(ScopedChildren25::child);
                scope.join();
                return first.get() + " | " + second.get();
            }
        });
        System.out.println(result);
    }
}
~~~

Run with JDK 25:

~~~shell
javac --enable-preview --release 25 ScopedChildren25.java
java --enable-preview ScopedChildren25
~~~

Although `ScopedValue` is **no longer preview** in Java 25, this example still requires `--enable-preview` because **`StructuredTaskScope` is still preview**.

**Constraints to keep in mind:**

- Open the task scope while the binding is active, then `fork` subtasks inside that exact scope. Calling `fork` can verify that the bindings at fork time match the bindings when the scope was opened.
- A subtask can create a **new nested binding** for itself; doing so does not alter the binding in the parent or other subtasks.
- If you spawn a thread outside `StructuredTaskScope`, do not assume it inherits the context.
- Inherited data should be **immutable**, or any operations on mutable objects must be properly synchronized.
- Do not leave an unclosed task scope when the binding scope exits; the API has a mechanism to detect a **structure violation** in certain cases.

> **Update note:** The `new StructuredTaskScope.ShutdownOnFailure()` syntax of JDK 24 is part of an **older preview design of Structured Concurrency**, not the default pattern used on Java 25+. When upgrading, consult the `StructuredTaskScope` Javadoc for the **exact JDK you run**.

## 11. Comparing ScopedValue, ThreadLocal, and Explicit Parameters

| Criterion | Method parameter | `ScopedValue` | `ThreadLocal` |
|---|---|---|---|
| Who receives the data? | Whichever method declares the parameter | Calls within the dynamic scope that have access to the key | Code that knows the `ThreadLocal` object on the thread |
| How is it updated? | Pass a different value through calls | **Rebind** in a nested scope | `set(...)` mutates the value attached to the thread |
| Lifetime | Follows object/variable and call lifetime | **Automatically ends with `run`/`call`** | Typically persists until `remove()` or thread lifetime ends |
| Risk of stale data in thread pools | Low if passed explicitly | Low when scoped properly | Present if `remove()` is forgotten on a reused thread |
| Child threads | Must pass via parameters/capture | Structured inheritance via `StructuredTaskScope` | `InheritableThreadLocal` has its own mechanism and limits |
| One-way state | Caller provides binding; callee reads | **Well-suited** | Can be overwritten by callee via `set` |
| Minimum JDK in this lesson | Core Java | **JDK 24 preview / JDK 25+ standard** | Long-standing API |

**Use explicit parameters** when the data is an essential part of the function contract or only passes through a few layers.

**Use `ScopedValue`** when the data is task/request context: request ID, locale, logging correlation, tracing metadata; one caller establishes the context and many deeper methods only **read** it.

**Use `ThreadLocal`** when you genuinely need mutable per-thread state or must integrate an existing library designed around `ThreadLocal`. Not every `ThreadLocal` should be converted automatically; inspect updates, cleanup, thread lifetime, and task structure before replacing it.

### Are Scoped Values a Security Store?

**No.** A `ScopedValue` key can act as a *capability* in API design if access to the key is kept narrow, but by itself it **does not perform authentication, authorization, or data encryption**. Sensitive data requires its own access and storage policies.

`ScopedValue<T>` does not enforce `T` to be immutable at the language level. Sharing mutable objects across threads remains the application's synchronization responsibility. Do not use `ScopedValue` as a way to bypass concurrency data issues.

## 12. Common Pitfalls and How to Handle Them

| Symptom or false assumption | Cause | Solution |
|---|---|---|
| `NoSuchElementException` when calling `KEY.get()` | No binding in the current thread | Only call inside `run`/`call`, or use `isBound`, `orElse`, `orElseThrow`. |
| Parent has a binding, but child thread does not see it | Manually created `Thread`/`Executor` outside structured inheritance | Pass context explicitly or use version-appropriate `StructuredTaskScope`. |
| Cannot read the value after `run` | Binding automatically expires when dynamic scope ends | Read inside the scope; use `call` to return needed results outside. |
| `runWhere`/`callWhere` reported as missing | Using API from JDK 23 or old preview guides | Switch to `ScopedValue.where(...).run(...)` or `.call(...)`. |
| JDK 24 reports preview disabled | Missing compile/run preview flags for `ScopedValue` | `javac --enable-preview --release 24` and `java --enable-preview`. |
| JDK 25 fails to run `StructuredTaskScope` example | Structured Concurrency is still preview and API changed from JDK 24 | Use `StructuredTaskScope.open()` and JDK 25 preview flags. |
| `KEY.get()` is `null` even though `isBound()` returns `true` | Binding can point to `null` | Avoid using null as a sentinel; check `isBound()` when needed. |
| "Rebinding does not mutate value" yet data still changes | Value is a mutable object whose contents were modified | Prefer immutable records/values; synchronize if mutable objects must be shared. |
| Static `ScopedValue` mistaken for a "global request context" | The key is static, but bindings are still tied to thread/scope | Bind separately per request; do not use a key to hold a global mutable object. |
| Measured slowdown with very many keys | Per-thread cache is bounded; accessing many keys can be less efficient | Group related attributes into a context record; benchmark before runtime tuning. |
| Running Java 24 examples on JDK 23 | Preview version and API signatures differ | Use the intended target JDK; do not assume preview binary compatibility across releases. |
| Exception occurs, suspecting leaked binding | Lifecycle misunderstanding | Bindings restore upon leaving `run`/`call`; inspect other resources (connections, file handles) if leaks persist. |

## 13. Testing a Scoped Values Design

A minimal test suite should cover:

1. **Unbound:** `KEY.isBound() == false` before calling `where(...).run`; `KEY.get()` when unbound must throw `NoSuchElementException`.
2. **Bound:** Inside `run`, the key returns the expected value; after `run`, the key returns to its prior state.
3. **Rebinding:** Outer is `A`, inner is `B`; after inner ends, `A` must be read again.
4. **Exception:** Inner throws an exception, outer still reads the parent binding after `catch`; after outer finishes, it becomes unbound again.
5. **Isolation:** Two virtual threads each bind `A` and `B`; no data cross-talk, no dependence on scheduler ordering.
6. **Child inheritance:** Subtasks forked by `StructuredTaskScope` inside a binding can read the context; close the scope properly before exiting the binding.
7. **Value mutability:** For mutable contexts, test thread safety; prefer immutability.
8. **Versions:** Compile on JDK 24 with preview, and on JDK 25+ without preview for examples using only `ScopedValue`; for `StructuredTaskScope` code, use the compiler and flags for each specific version.

### Exercise 1: Correlation ID

Declare `ScopedValue<String> TRACE_ID`; bind `"trace-007"` in a handler, calling through `service()` and `repository()`. Verify that the logger in the repository reads the same ID, while code running outside the handler has no binding.

### Exercise 2: Context with Multiple Attributes

Create:

~~~java
record RequestContext(String requestId, String locale, String tenant) {}
~~~

Wrap it in a `ScopedValue<RequestContext>`. Use `call(...)` to return a message from a deeper method. Try changing the locale by rebinding a new `RequestContext` and verify the original binding is restored.

### Exercise 3: Errors and Cleanup

Inside an outer scope, create an inner scope and throw `IllegalArgumentException`. Write a `catch` block and assert that `KEY.get()` in the outer scope still holds the old value.

### Exercise 4: Virtual Threads and Structured Concurrency

Use the `ScopedVirtualThreadsDemo` example to prove that self-binding threads do not interfere with each other. If you have JDK 24 with preview enabled, use `ScopedChildren24` to demonstrate structured inheritance. If you have JDK 25, use `ScopedChildren25` with the corresponding flags. Explain why you should not replace `StructuredTaskScope` with an independent thread and assume the binding propagates automatically.

### Exercise 5: Choosing a Mechanism

For 3 different data flows — a calculation parameter, a request ID, and a per-thread mutable cache — explain when to use parameters, `ScopedValue`, or `ThreadLocal`. State the consequences of choosing the wrong one and outline a test plan after upgrading the JDK.

**Completion criteria:** You can explain key/binding/dynamic scope, run `run`/`call` examples properly, predict the outcome of rebinding and exceptions, distinguish thread isolation from structured inheritance, and accurately state why Scoped Values are **preview in JDK 24 but standard starting in JDK 25**.

## 14. Takeaways for Practical Adoption

- **JEP 487** is **Scoped Values — Fourth Preview in Java 24**, not the first appearance of `ScopedValue`; earlier previews may have different APIs.
- The syntax that remains valid is **`ScopedValue.where(KEY, value).run(...)`** or **`.call(...)`**; avoid copying `runWhere/callWhere` from JDK 23 docs.
- `ScopedValue` fits **one-way immutable context**, cleans up its scope automatically even on exceptions, and prevents callees from arbitrarily calling `set` on the binding.
- Bindings are **per-thread** and are inherited automatically only in supported **structured** mechanisms. Do not attribute this inheritance behavior to arbitrary threads or executors.
- Starting in **Java 25 (JEP 506)**, `ScopedValue` is **standardized**. `StructuredTaskScope` in child-task examples still has its own per-JDK status/syntax; check the exact Javadoc when upgrading.
- For long-lived production environments, choose a **still-supported JDK line**, compiling and testing on the exact target JDK. Do not treat Java 24 preview bytecode/APIs as a long-term compatibility contract.

## 15. Official References

1. OpenJDK, [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — goals and preview status in JDK 24.
2. Oracle, [`ScopedValue` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) — key creation, binding, reading, rebinding, dynamic scope, and inheritance in the fourth preview.
3. Oracle, [`ScopedValue.Carrier` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — `where` chaining, `run`, `call`, and immutable mappings.
4. Oracle, [Scoped Values — JDK 24 Core Libraries](https://docs.oracle.com/en/java/javase/24/core/scoped-values.html) — preview feature guide.
5. Oracle, [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — confirms JEP 487 is Fourth Preview.
6. OpenJDK, [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — standardization from JDK 25.
7. Oracle, [`ScopedValue` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — confirms standard API, `where/run/call` syntax, and inheritance.
8. Oracle, [`ScopedValue` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — verifies the API remains in use on current JDKs.
9. Oracle, [`StructuredTaskScope` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) and [Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — differences in the preview API when propagating context to subtasks.
10. Oracle, [`ScopedValue` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/ScopedValue.html) — historical reference to recognize `runWhere`/`callWhere` in old examples, **do not use as a new API pattern**.
