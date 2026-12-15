# Creating `ScopedValue` and Binding with `where(...).run(...)`

## 1. What Problem Do Scoped Values Solve?

In Java applications, information such as **request ID**, **tenant ID**, observability context, or per-request configuration is often passed across multiple layers:

```text
HTTP handler → service → repository → logger function
       |           |           |
    requestId   requestId   requestId
```

If every method passes `requestId` as a parameter, signatures can become long and intermediate layers are forced to know about data they do not actually use. `ScopedValue<T>` lets you **bind a key to a value within a dynamic call scope**, so methods called directly or indirectly within that scope can read the value using `get()`.

**Mental model:** Instead of passing `requestId` through each layer, the handler opens a scope with `ScopedValue.where(REQUEST_ID, "req-42").run(...)`. The service and repository can read the same value while handling the request. When `run` finishes, the binding is **automatically removed**, even if an exception occurs.

This is a way to **pass data one-way from caller to callee**, suited for read-only context. It is not an arbitrarily mutable global variable, not a synchronization lock, and does not replace explicit parameter passing in every API.

### Feature Status and Current JDK Choice

In the **`JAVA_VERSION_JAVA24`** module, Scoped Values are a capability whose version status must be clearly distinguished, just like distinguishing standardized Java 24 features (Stream Gatherers, Class-File API, virtual thread improvements) from experimental or version-dependent mechanisms.

| Version | Scoped Values Status | How to Use for This Lesson |
| --- | --- | --- |
| **Java 24** | **JEP 487 – Fourth Preview** | Use `ScopedValue.newInstance()` and `ScopedValue.where(...).run(...)`, enabling `--enable-preview` when compiling/running. |
| **Java 25** | **JEP 506 – Officially Standardized** | Keep the `where(...).run(...)` syntax; no preview flag needed for Scoped Values. |
| **Java 26 and newer JDKs with this API** | `java.lang.ScopedValue` API maintained | Use the official API; consult the Javadoc of the deployed version. |

> **Note as of November 2026:** JDK 24 is an older **non-LTS** release past Oracle's regular update cycle; for new projects needing long-term support, prefer a supported JDK such as **Java 25 LTS**. Knowledge of binding via `where(...).run(...)` remains valid. Avoid reusing experimental API examples from earlier preview rounds such as `runWhere(...)` or `callWhere(...)`: those convenience methods are no longer the current calling pattern in Java 24/25.

## 2. Three Core Operations: Creating a Key, Binding, Reading the Value

`ScopedValue` resides in `java.lang`, so no explicit import is needed.

```java
// 1. Create a key, initially not bound to any value.
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

// 2. Bind the key to a value for the duration of the Runnable.
ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
    // 3. Read the value inside the bound scope.
    System.out.println(REQUEST_ID.get()); // req-42
});
```

This is an **illustrative snippet**; the field declaration belongs inside a class, while `where(...).run(...)` goes inside a method. The standalone program in section 3 has the complete structure needed to compile.

The components have distinct roles:

| Component | Practical Meaning |
| --- | --- |
| `ScopedValue.newInstance()` | Creates a `ScopedValue<T>` **key**. This statement alone **does not attach a value** to any thread. |
| `ScopedValue.where(KEY, value)` | Creates a **`ScopedValue.Carrier`** describing the key → value mapping; this call alone **does not open a binding scope**. |
| `Carrier.run(Runnable)` | Executes the `Runnable` **on the current thread** with the carrier's bindings active. |
| `KEY.get()` | Reads the current binding's value on the executing thread; throws `NoSuchElementException` if unbound. |
| `KEY.isBound()` | Checks whether the key has a binding on the current thread. |
| `KEY.orElse(fallback)` | Returns the current value when bound; if unbound, returns `fallback`. |

**The order matters greatly:**

```text
Create key:            REQUEST_ID.isBound() = false
Create Carrier:        does not make KEY.isBound() true
Carrier.run starts:    KEY.isBound() = true
Inside helper:         KEY.get() reads the bound value
Carrier.run finishes:  KEY.isBound() returns to false
```

*Dynamic scope* is the **call chain that occurs while `run` is executing**. Not every statement written in the same file, same class, or same package automatically sees the value.

## 3. Complete Example: Request ID Passing Across Multiple Call Layers

Create the file **`ScopedValueRunDemo.java`**:

```java
public class ScopedValueRunDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static void log(String message) {
        System.out.printf("[%s] %s%n",
                REQUEST_ID.orElse("NO-REQUEST"), message);
    }

    private static void repository() {
        log("repository reading data");
    }

    private static void service() {
        log("service processing");
        repository();
    }

    private static void handler() {
        log("handler starting");
        service();
    }

    public static void main(String[] args) {
        System.out.println("Before run: " + REQUEST_ID.isBound());

        ScopedValue.where(REQUEST_ID, "req-42")
                .run(ScopedValueRunDemo::handler);

        System.out.println("After run: " + REQUEST_ID.isBound());
        log("request finished");
    }
}
```

### Running with **JDK 24** (Scoped Values Are Still Preview)

```bash
java -version
javac -version
javac --enable-preview --release 24 ScopedValueRunDemo.java
java --enable-preview ScopedValueRunDemo
```

Both `java -version` and `javac -version` must confirm the **24 line** if you want to test Java 24 preview accurately. Expected output:

```text
Before run: false
[req-42] handler starting
[req-42] service processing
[req-42] repository reading data
After run: false
[NO-REQUEST] request finished
```

Neither `service` nor `repository` accepts `requestId` as a parameter; they read it through the **same `REQUEST_ID` key** within the call scope.

### Running on **JDK 25 LTS** or Newer Supported Versions

This example uses the exact same API. When running with JDK 25 itself:

```bash
javac --release 25 ScopedValueRunDemo.java
java ScopedValueRunDemo
```

**Do not enable `--enable-preview` solely to use Scoped Values** on JDK 25 and above. Other features (for example, a still-preview version of `StructuredTaskScope`) still have their own flag requirements. Using `--release 24 --enable-preview` with a JDK 25 compiler is **not** a way to recompile Java 24 preview features: preview applies only to the version of the running compiler.

## 4. `where(...).run(...)` Is Temporal Binding, Not Assignment

Consider this example:

```java
var carrier = ScopedValue.where(REQUEST_ID, "req-99");

// No binding opened on the current thread yet.
System.out.println(REQUEST_ID.isBound()); // false

carrier.run(() -> {
    System.out.println(REQUEST_ID.get()); // req-99
});

System.out.println(REQUEST_ID.isBound()); // false
```

`ScopedValue.where(...)` creates an **immutable Carrier**. Only `run(...)` creates the dynamic binding scope. A carrier can be used to run multiple operations; each call to `run` has its own binding lifecycle.

### Where Is the Binding Visible?

| Operation | Can it read the bound `REQUEST_ID`? |
| --- | --- |
| Read directly inside the lambda passed to `run` | **Yes** |
| Functions called by the lambda, and deeper callees | **Yes**, if on the same thread within the dynamic scope |
| Statements executing **after** `run` returns | **No**, unless there is an outer binding |
| Another thread manually started with `new Thread(...)` or `Thread.startVirtualThread(...)` | **Not automatically inherited** merely by being created inside `run` |
| Child thread created and managed by a valid `StructuredTaskScope.fork(...)` | **Can inherit** the scope's bindings under structured concurrency rules; scope API depends on version |

**Avoid confusing `ScopedValue` with a regular static variable:** the `REQUEST_ID` field can be `static final`, but **the bound value is scoped per thread and per call**, rather than becoming a program-wide shared value.

## 5. Safe Reading: `get`, `isBound`, `orElse`, and `orElseThrow`

`get()` is a convenient way to read **when you are certain** a binding exists. Outside `run`, `get()` throws `java.util.NoSuchElementException`:

```java
if (REQUEST_ID.isBound()) {
    System.out.println(REQUEST_ID.get());
} else {
    System.out.println("No active request");
}
```

When a reasonable default exists, use:

```java
String label = REQUEST_ID.orElse("NO-REQUEST");
```

If a missing binding is a **business error**, fail explicitly:

```java
String required = REQUEST_ID.orElseThrow(
        () -> new IllegalStateException("Missing request context"));
```

| API | When bound | When unbound |
| --- | --- | --- |
| `get()` | Returns the value | `NoSuchElementException` |
| `isBound()` | `true` | `false` |
| `orElse("unknown")` | Returns the value | `"unknown"` |
| `orElseThrow(...)` | Returns the value | Throws the exception provided by the supplier |

**Binding `null` has its own meaning:** `ScopedValue.where(KEY, null).run(...)` is permitted syntax in the Java 24/25 Javadoc. Inside this scope, `KEY.isBound()` is **`true`**, while `KEY.get()` returns **`null`**. Therefore, do not use `KEY.get() == null` to infer "unbound."

To write clear, upgrade-friendly code, **use non-null context values** (records, strings, or immutable objects). Avoid relying on Java 24 preview's `orElse(null)`: a `null` argument was previously allowed, but the parameter rule for `orElse` changed when the API became final in Java 25; use a non-null fallback or `isBound()` to express intent.

## 6. Nested Binding: A New `where` Temporarily Shadows the Old Binding

Scoped Values allow **rebinding**: inside an already-bound `run`, calling `where(KEY, newValue).run(...)` creates a new binding whose lifetime **matches only the inner nested call**.

```java
private static final ScopedValue<String> ROLE =
        ScopedValue.newInstance();

static void nestedExample() {
    System.out.println(ROLE.isBound()); // false

    ScopedValue.where(ROLE, "viewer").run(() -> {
        System.out.println(ROLE.get()); // viewer

        ScopedValue.where(ROLE, "admin").run(() -> {
            System.out.println(ROLE.get()); // admin
        });

        System.out.println(ROLE.get()); // viewer
    });

    System.out.println(ROLE.isBound()); // false
}
```

This is an **illustrative snippet inside a class**, not a standalone runnable file. Observed structure:

```text
Outside scope:   ROLE unbound
  outer scope:   ROLE = viewer
    inner scope: ROLE = admin
  back to outer: ROLE = viewer
Outside scope:   ROLE unbound
```

**Rebinding is not mutation** of the `ScopedValue` variable or the outer binding's value. It is a **new scope** that restores the previous binding when it ends. Thus `static final ScopedValue<T>` remains appropriate.

### When an Operation Throws an Exception

`run` **restores the binding on both normal and abnormal completion**, so there is no need for `finally` to call `remove()` as with `ThreadLocal`:

```java
try {
    ScopedValue.where(ROLE, "editor").run(() -> {
        System.out.println(ROLE.get()); // editor
        throw new IllegalStateException("Processing error");
    });
} catch (IllegalStateException e) {
    System.out.println(e.getMessage()); // Processing error
}

System.out.println(ROLE.isBound()); // false
```

The exception still propagates out of `run`; the API **does not swallow errors**. What it guarantees is that the binding within `run`'s scope ends at the right time. If there is an outer binding, the outer binding is restored rather than becoming unbound.

## 7. Binding Multiple Keys with `Carrier.where(...)`

A request may need both a request ID and a tenant ID. `ScopedValue.Carrier` lets you build multiple mappings before running an operation:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
private static final ScopedValue<String> TENANT_ID =
        ScopedValue.newInstance();

static void multiBinding() {
    ScopedValue.where(REQUEST_ID, "req-202")
            .where(TENANT_ID, "tenant-blue")
            .run(() -> {
                System.out.println(REQUEST_ID.get()); // req-202
                System.out.println(TENANT_ID.get());  // tenant-blue
            });
}
```

Notes:

- `ScopedValue.where(KEY, value)` returns a **`ScopedValue.Carrier`**.
- `carrier.where(OTHER_KEY, otherValue)` returns a **new Carrier**, without modifying the old Carrier.
- `run(...)` activates **all mappings of the carrier** for the same call.
- If **the same key is set multiple times in the same Carrier chain**, the last mapping is used in the resulting carrier.

Example proving Carrier immutability:

```java
var first = ScopedValue.where(REQUEST_ID, "req-old");
var second = first.where(REQUEST_ID, "req-new");

first.run(() -> System.out.println(REQUEST_ID.get()));
// req-old

second.run(() -> System.out.println(REQUEST_ID.get()));
// req-new
```

**There is no need to create a new `ScopedValue` per request.** The typical pattern is to create **one reusable `private static final` key** and bind **a new value for each request**.

## 8. Practical Example: Grouping Request Context into an Immutable Record

When there are multiple related pieces of information, instead of creating dozens of `ScopedValue` keys, you can use **an immutable context record**. This makes code clearer and reduces the number of keys to look up.

Create the file **`RequestContextDemo.java`**:

```java
public class RequestContextDemo {
    // A record has final components, preventing reassignment after construction.
    record RequestContext(String requestId, String tenantId) {}

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private static void repository() {
        var ctx = CONTEXT.get();
        System.out.printf("Repository: request=%s tenant=%s%n",
                ctx.requestId(), ctx.tenantId());
    }

    private static void service() {
        repository(); // No need to pass request context explicitly.
    }

    private static void handleRequest(String id, String tenant) {
        var context = new RequestContext(id, tenant);
        ScopedValue.where(CONTEXT, context).run(() -> service());
    }

    public static void main(String[] args) {
        handleRequest("req-A", "tenant-one");
        handleRequest("req-B", "tenant-two");
        System.out.println("Context still bound? " + CONTEXT.isBound());
    }
}
```

Output:

```text
Repository: request=req-A tenant=tenant-one
Repository: request=req-B tenant=tenant-two
Context still bound? false
```

**Why use a record?** The `String` fields in the example are immutable and the record prevents mutating components. When putting a `List`, array, or mutable object into a record, the record **does not automatically make those inner objects immutable**. If the context may be read by multiple child threads, use deeply immutable data or apply appropriate synchronization.

### Where to Set Binding Boundaries?

Place `where(CONTEXT, request).run(handler)` at the **start of a unit of work with a clear entry and exit point** (such as an entrypoint handler). Do not wrap the entire process lifetime or reuse one shared context across unrelated requests. The context should hold stable, downward-propagating information such as a correlation ID; data that mutates during processing should generally be managed with dedicated state or explicit parameters.

## 9. Current Thread, Virtual Threads, and Structured Concurrency

One easy misconception is that "`ScopedValue` is automatically inherited by all child threads." In reality, **bindings are per-thread**. When using `run(...)`, only calls on that thread see the binding; creating an independent thread **does not implicitly copy** the binding.

Java 24 example:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void independentVirtualThreadExample()
        throws InterruptedException {
    ScopedValue.where(REQUEST_ID, "req-parent").run(() -> {
        System.out.println("parent bound: " + REQUEST_ID.isBound());

        Thread child = Thread.startVirtualThread(() -> {
            System.out.println("child bound: " + REQUEST_ID.isBound());
        });

        try {
            child.join();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new RuntimeException("Interrupted while waiting for child thread", e);
        }
    });
}
```

Typical output:

```text
parent bound: true
child bound: false
```

This snippet demonstrates an **independent thread** created with `Thread.startVirtualThread(...)`. If you want to intentionally pass context to it, you can **explicitly bind inside the child task**:

```java
String requestId = REQUEST_ID.get(); // read inside parent's scope

Thread child = Thread.startVirtualThread(() ->
        ScopedValue.where(REQUEST_ID, requestId).run(() -> {
            System.out.println(REQUEST_ID.get());
        }));
```

When business logic needs **shared context and lifecycle management for structured child tasks**, **`StructuredTaskScope`** can be used: tasks created via `fork` inside an appropriate task scope inherit active bindings. However, **Structured Concurrency is a separate preview API** that changed between Java 24 and Java 25 (such as how task scopes are created). Do not copy Java 24 code using `new StructuredTaskScope<>()` directly to Java 25 while ignoring the target version's JEP; preview must be enabled and Structured Concurrency tested separately.

**For the current `where(...).run(...)` lesson:** all standalone examples in sections 3 and 8 **do not require StructuredTaskScope**, allowing them to upgrade directly from Java 24 preview to the official Scoped Values API in Java 25.

## 10. Comparing `ScopedValue` and `ThreadLocal` to Choose the Right Mechanism

| Criterion | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Common purpose | Passing context **by call scope**, primarily one-way from caller to callee | State **attached to a thread**, mutable across many places |
| Lifetime | Bounded to `run/call` and nested dynamic scopes | Can persist until `remove()` is called or the thread is reclaimed |
| How values are set | `ScopedValue.where(KEY, value).run(...)` | `THREAD_LOCAL.set(value)` |
| How values are read | `KEY.get()` when bound | `THREAD_LOCAL.get()` |
| Changing value from callee | Callee cannot mutate the existing binding; can open a **nested scope** via rebinding if it has access to the key | `set(...)` can mutate thread-local state directly |
| Cleanup | Performed **automatically** when the scope exits | Developer must ensure `remove()`/`finally` when threads are reused |
| Propagation to child threads | Supported within **structured concurrency constructs**; not auto-propagated to arbitrary threads | `ThreadLocal` does not normally inherit; `InheritableThreadLocal` has its own copying mechanism |
| When to use | Trace IDs, tenant IDs, short-lived read-only context | State genuinely requiring per-thread mutation or APIs tied to ThreadLocal |

Scoped Values **do not obsolete `ThreadLocal`**. Both mechanisms have their place. If code truly needs to update a value across multiple steps, evaluate explicit state passing or an appropriate storage mechanism; do not turn `ScopedValue` into a holder for a mutable `AtomicReference`/`Map` just to emulate `ThreadLocal`.

### Performance Perspective

`ScopedValue` is designed to support short-lived context with many virtual threads and structured concurrency, often offering favorable overhead when the number of keys is **small**. Do not claim "ScopedValue is always faster than ThreadLocal" for every workload: results depend on the number of keys, data types, lookup frequency, JDK, OS, and application architecture.

The Java 24/25 Javadoc also mentions a **small per-thread key lookup cache**, so avoid generating thousands of dynamic keys and cycling through them. For a context with multiple related fields, consider **a single `ScopedValue<RequestContext>`** as in section 8 and measure with a proper benchmark tool before optimizing.

## 11. Common Errors and How to Resolve Them

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `ScopedValue is a preview API and is disabled by default` (JDK 24) | Preview not enabled at compile time or runtime | Compile with `javac --enable-preview --release 24 ...` and run with `java --enable-preview ...` using JDK 24. |
| `cannot find symbol: ScopedValue` | JDK compiler is too old, `--release` is set too low, or running a JDK with a different API | Check `java -version`, `javac -version`, and toolchain configuration. |
| `NoSuchElementException` at `KEY.get()` | Read before `run` starts, after it ends, or on a non-inheriting thread | Use `isBound()`/`orElse(...)` or move the read inside the right scope. |
| `KEY.isBound()` is still false after `ScopedValue.where(KEY, value)` | Only created the Carrier; did not run an operation | Call `.run(...)` or `.call(...)` on the Carrier. |
| Old value reappears when nested scope ends | This is intentional **rebinding** | Remember the inner scope shadows the outer scope, and restoring happens upon exit. |
| `REQUEST_ID.get()` in a child virtual thread does not see context | Manually created threads do not automatically inherit ScopedValue | Bind explicitly in the child task or use version-appropriate `StructuredTaskScope`. |
| `NoSuchMethodError` with `runWhere/callWhere` | Using code from an older preview API round, incompatible with Java 24/25 | Switch to `ScopedValue.where(...).run(...)` or `.call(...)`. |
| Context value changes unexpectedly | `ScopedValue` holds a **reference**, not locking an object's mutable state | Use records/immutable objects or proper synchronization. |
| Passes in IDE, fails preview in CI | IDE uses JDK 24 with preview; CI uses a different release/toolchain | Align JDK compiler/runtime, build flags, and tests; consider upgrading to official JDK 25. |
| `null` argument causes error with `orElse(null)` on newer JDK | API parameter rule changed upon standardization | Use a **non-null** fallback, or `isBound()` with explicit handling of the unbound state. |

## 12. Hands-On Exercises and Self-Verification

**Exercise 1 – Lifecycle check:** Create a `ScopedValue<String> TRACE`, print `isBound()` before, inside, and after `run`. Predict **false → true → false**. Try throwing `IllegalStateException` from the lambda, catch the exception, and verify the state outside.

**Exercise 2 – Rebinding:** Bind `ROLE` = `"viewer"`, and inside it rebind `ROLE` = `"admin"`. Predict `viewer → admin → viewer` in order, then unbound outside.

**Exercise 3 – Two keys:** Use `ScopedValue.where(TRACE, "trace-1").where(TENANT, "tenant-a").run(...)`. Write two helpers reading each key. Prove both helpers share the same context within one scope.

**Exercise 4 – Carrier:** Create `first = ScopedValue.where(ROLE, "viewer")`, then `second = first.where(ROLE, "admin")`; run each carrier and observe that `first` still prints `viewer`.

**Exercise 5 – Two versions:** Compile the demo with JDK 24 using preview; recompile with JDK 25 **without** preview. Compare the outputs and verify in each run that `java.version` matches the expected JDK.

### Checklist Before Adopting in a Project

- [ ] Choose a **currently supported JDK** for production; use JDK 24 to explore preview only if truly needed.
- [ ] `ScopedValue<T>` keys are created via `newInstance()`, typically declared `private static final`.
- [ ] Bindings are opened **at the boundary of a unit of work** using `where(...).run(...)`; a `Carrier` alone does not bind.
- [ ] Child methods call `get()` when a binding is guaranteed, or handle the unbound case explicitly.
- [ ] Do not depend on legacy `runWhere/callWhere`; use APIs present in Java 24/25.
- [ ] Do not assume values automatically reach every virtual thread; verify concurrency structure and version.
- [ ] Context data should be immutable; avoid misusing context for secrets or mutable state.
- [ ] Test nested binding, exceptions, scope exit, and concurrent execution paths.

## Official Documentation

- [OpenJDK — JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): preview status in Java 24 and usage of `where(...).run(...)`.
- [Oracle Java SE 24 — `ScopedValue<T>` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html): `newInstance`, `where`, `get`, `isBound`, `orElse`, per-thread binding, rebinding, and structured inheritance.
- [Oracle Java SE 24 — `ScopedValue.Carrier` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `run`, `call`, chaining `where` with additional keys, and Carrier immutability.
- [Oracle Java SE 24 — Scoped Values](https://docs.oracle.com/en/java/javase/24/core/scoped-values.html): overview guide and preview enablement requirement on Java 24.
- [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506) and [Oracle Java SE 25 — `ScopedValue` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): the API becomes official starting in Java 25.
- [Oracle Java SE 26 — `ScopedValue` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html): reference for the maintained API in newer versions.
