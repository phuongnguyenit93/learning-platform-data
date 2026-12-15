# Binding Values in Scope with where, run, and call

**ScopedValue** enables a piece of code to supply data to methods invoked inside it without passing that data through every intermediate parameter. A value is bound only for a well-defined execution scope; when the scope ends, the binding is restored to its prior state.

Scoped Values were in preview in Java 21–24 and were standardized in Java 25 under JEP 506. Consequently, modern Java projects should use the stable API in package **java.lang** with **ScopedValue.where(...).run(...)** or **ScopedValue.where(...).call(...)**. Preview flags are not needed on Java 25 or later.

## 1. What problem does ScopedValue solve?

In a standard call chain, data is passed through parameters:

    handleRequest(requestId, tenant, user, locale);
        -> service(requestId, tenant, user, locale);
            -> repository(requestId, tenant, user, locale);
                -> audit(requestId, tenant, user, locale);

If multiple layers only forward shared information such as a request ID, tenant ID, or security context, many method signatures bloat even though intermediate methods do not actually process that data.

Some applications use **ThreadLocal** to hold request context. This avoids parameter passing, but its lifetime is tied to the thread. When threads are reused in a thread pool, values can persist after a request ends if code fails to call remove properly. Code at any layer holding a reference to the ThreadLocal can also mutate the value.

ScopedValue fits data established at the start of a task and read by methods invoked deeper inside. It establishes a read-only binding following dynamic scope:

    Caller
      |
      | ScopedValue.where(KEY, value).run(...)
      v
    Method A
      |
      v
    Method B
      |
      v
    Method C -- KEY.get()
      |
      v
    run() finishes -> binding is restored

Methods A and B do not need to declare parameters solely to forward context. Method C can read the value as long as it has access to the ScopedValue object used as the key.

## 2. Creating keys with ScopedValue.newInstance()

ScopedValue is a typed key. Create a key once and reuse it across binding scopes:

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static final ScopedValue<String> TENANT_ID =
            ScopedValue.newInstance();

**newInstance()** creates a ScopedValue initially unbound for any thread. The key itself does not contain a request ID or tenant ID; values are attached to the key when creating a scope with where(...).

ScopedValue is a generic class:

    ScopedValue<T>

| Component | Meaning |
|---|---|
| T | Type of the bound value |
| ScopedValue<T> | Key used to access the binding |
| Carrier | Collection of key/value pairs prepared for an execution |
| where(key, value) | Creates a Carrier containing the binding |
| run(operation) | Runs an operation without a return value within the binding scope |
| call(operation) | Runs an operation with a return value within the binding scope |

ScopedValue resides in **java.lang**, so no separate import is needed. Keys are usually declared **private static final** in the class owning the context. The key object acts as a capability: only code with access to the key can read the corresponding binding.

Do not create a new key per request. Create keys at the class level and bind different values for each execution.

The examples are standalone snippets illustrating individual usages. When combining examples using records and collections into a complete class, add the corresponding imports, such as **java.util.List**, **java.util.ArrayList**, and **java.util.Locale**.

## 3. Binding values with where(...).run(...)

**where(key, value)** creates a Carrier with one mapping. Call **run(...)** on the Carrier to execute a Runnable while that mapping is bound in the current thread.

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void handleRequest(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId)
                .run(() -> processRequest());
    }

    static void processRequest() {
        System.out.println("Processing " + REQUEST_ID.get());
        loadData();
    }

    static void loadData() {
        System.out.println("Loading data for " + REQUEST_ID.get());
    }

When calling **handleRequest("req-2026-001")**, both processRequest() and loadData() read that value. They do not receive the request ID as a parameter because the key REQUEST_ID is bound within the call scope.

When the Runnable finishes, the binding automatically returns to its previous state. If the key was unbound before calling run, it returns to the unbound state. If there was an outer binding, the outer binding is restored.

### run fits when no return result is needed

Run accepts a Runnable, so use it when the goal is to execute a block of work:

    ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
        authorize();
        executeBusinessLogic();
        writeAuditLog();
    });

The value can be read in any method in the synchronous call chain, provided that method has access to the key.

## 4. Using call(...) when a return value is needed

If an operation needs to return a value, use **Carrier.call(...)**. This method accepts a ScopedValue.CallableOp and returns the operation's result:

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static long calculateForRequest(String requestId) throws Exception {
        return ScopedValue.where(REQUEST_ID, requestId)
                .call(() -> calculateTotal());
    }

    static long calculateTotal() throws Exception {
        System.out.println("Request: " + REQUEST_ID.get());
        return queryDatabase();
    }

    static long queryDatabase() throws Exception {
        return 125_000L;
    }

**call(...)** is useful when a method needs to perform work inside a binding scope and return a result to the caller. Exceptions thrown by the operation propagate back out through call; bindings are still restored when the operation exits via an exception.

| Method | Input | Result |
|---|---|---|
| Carrier.run(Runnable) | Operation returning no result | void |
| Carrier.call(CallableOp) | Operation returning a result, may throw an exception | Return value of the operation |

Note: **run** and **call** are methods on **ScopedValue.Carrier**, not instance methods on ScopedValue. Calls normally begin with the **ScopedValue.where(...)** factory, which returns a Carrier.

## 5. Binding multiple values in the same scope

A request often carries several pieces of context information. Multiple **where(...)** calls can be chained to build a Carrier with multiple mappings:

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<String> TENANT_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<String> USER_ID =
            ScopedValue.newInstance();

    static void handle(String requestId, String tenantId, String userId) {
        ScopedValue.where(REQUEST_ID, requestId)
                .where(TENANT_ID, tenantId)
                .where(USER_ID, userId)
                .run(() -> service());
    }

    static void service() {
        System.out.println("request=" + REQUEST_ID.get());
        System.out.println("tenant=" + TENANT_ID.get());
        System.out.println("user=" + USER_ID.get());
    }

Each **where(...)** call returns a new Carrier. The original Carrier is not modified; it is immutable and thread-safe. Therefore, a Carrier can be saved and reused to run multiple operations with the same mappings:

    var bindings = ScopedValue.where(REQUEST_ID, "req-42")
            .where(TENANT_ID, "tenant-a");

    bindings.run(() -> firstOperation());
    bindings.run(() -> secondOperation());

Each run creates a binding scope for the executing thread. A Carrier can be shared safely; bound values are still established independently for each run.

### Grouping context into a record

Scoped Values are designed for a relatively small number of keys. If an application needs to pass many related fields, you can group them into a record and bind a single key:

    record RequestContext(
            String requestId,
            String tenantId,
            String userId,
            Locale locale
    ) {}

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    static void handle(RequestContext context) {
        ScopedValue.where(CONTEXT, context).run(() -> service());
    }

    static void service() {
        RequestContext context = CONTEXT.get();
        audit(context.requestId(), context.userId());
    }

Grouping reduces the number of keys to bind and makes it clear that the fields belong to the same context. A record keeps the data structure immutable at the field-reference level, though any object placed inside must still have appropriate thread-safety properties if shared across threads.

## 6. Dynamic scope and nested binding

ScopedValue uses **dynamic scope**: a binding is effective during the execution of the operation and direct or indirect calls made from that operation.

A nested scope can rebind the same key. The inner binding shadows the outer binding while the inner operation runs. When the inner operation finishes, the outer value is restored.

    private static final ScopedValue<String> USER =
            ScopedValue.newInstance();

    static void demonstrateRebinding() {
        ScopedValue.where(USER, "alice").run(() -> {
            System.out.println(USER.get()); // alice

            ScopedValue.where(USER, "support-agent").run(() -> {
                System.out.println(USER.get()); // support-agent
            });

            System.out.println(USER.get()); // alice
        });
    }

Observed sequence:

| Point in time | USER.get() |
|---|---|
| Inside outer scope | alice |
| Inside inner scope | support-agent |
| After inner scope finishes | alice |
| After outer scope finishes | Unbound |

Rebinding does not mutate the outer binding. This is useful when a sub-scope needs to use a different identity, tenant, or correlation context for a narrow portion of processing.

## 7. Bindings are restored on exceptions

Bindings do not need to be cleared with a manual remove call. When an operation finishes normally or throws an exception, the API automatically restores the prior binding state.

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void runWithFailure() {
        try {
            ScopedValue.where(REQUEST_ID, "req-fail").run(() -> {
                System.out.println(REQUEST_ID.get());
                throw new IllegalStateException("Processing failed");
            });
        } catch (IllegalStateException ex) {
            System.out.println(ex.getMessage());
        }

        System.out.println(REQUEST_ID.isBound()); // false
    }

This avoids bugs caused by forgetting to clean up context when a request fails midway. With nested bindings, an exception exiting the inner scope also restores the outer binding if the exception is handled within the outer scope.

## 8. Reading values: get, isBound, orElse, and orElseThrow

ScopedValue provides methods for reading bindings:

| Method | Behavior |
|---|---|
| get() | Returns the value if the key is bound in the current thread; throws NoSuchElementException if unbound |
| isBound() | Reports whether the key has a binding in the current thread |
| orElse(other) | Returns the value if bound, otherwise returns other |
| orElseThrow(supplier) | Returns the value if bound, otherwise throws the exception created by supplier |

Example:

    static String currentRequestId() {
        return REQUEST_ID.orElse("no-request");
    }

    static String requireRequestId() {
        return REQUEST_ID.orElseThrow(
                () -> new IllegalStateException("Request context is missing"));
    }

If the binding is required, **get()** or **orElseThrow(...)** helps detect errors early. If the context is optional, **orElse(...)** can supply a default value.

### Distinguishing unbound from a binding with value null

The API allows binding null. Therefore, **get() returning null** does not mean the key is unbound. Use **isBound()** to distinguish:

    ScopedValue<String> OPTIONAL_NAME = ScopedValue.newInstance();

    ScopedValue.where(OPTIONAL_NAME, null).run(() -> {
        System.out.println(OPTIONAL_NAME.isBound()); // true
        System.out.println(OPTIONAL_NAME.get());     // null
    });

    System.out.println(OPTIONAL_NAME.isBound());     // false

When a key is bound to null, **orElse("guest")** still returns null because a binding exists. The default value is used only when the key is unbound.

## 9. ScopedValue and ThreadLocal

Both ScopedValue and ThreadLocal can propagate context without adding parameters to every intermediate method. However, their usage models differ:

| Criterion | ScopedValue | ThreadLocal |
|---|---|---|
| Primary goal | One-way data passing within an execution scope | Storing state tied to a thread |
| Setting the value | Bound via where(...).run/call(...) | set(...) |
| Mutation from reading code | No set on ScopedValue | Can call set if holding the ThreadLocal reference |
| End of scope | Binding automatically restored when run/call ends | Must remove or overwrite if cleanup is needed |
| Nested scopes | Rebinding automatically restores previous binding | Must manually manage old values and restoration |
| Passing to child tasks | Supported in StructuredTaskScope | InheritableThreadLocal has its own mechanism, cost, and different lifecycle |
| Suitable cases | Read-only request ID, principal, tenant, tracing context | Caches or mutable state genuinely tied to a thread |

ScopedValue fits when the caller sets a value, callees only read it, and the binding should automatically end with the operation. ThreadLocal can still fit mutable thread-bound state, such as certain internal caches or specialized resources.

Do not migrate every ThreadLocal to ScopedValue mechanically. If data must be mutated across multiple call layers, or needs to outlive an operation scope, re-evaluate the data model before migrating.

## 10. Bindings and thread creation

A ScopedValue binding belongs to the **current thread**. It is visible to methods running on that same thread while the binding remains active.

ScopedValue does not automatically propagate bindings to every new thread:

- Creating a new Thread does not automatically inherit bindings.
- Creating a virtual thread directly via the Thread API also does not automatically inherit bindings.
- Submitting a task to an Executor or thread pool does not automatically pass the caller's bindings to the worker thread.

This differs from expectations one might have from InheritableThreadLocal. When migrating code, check every place the application spawns threads, submits tasks, or hands off work through an executor. If data is needed on another thread, pass it explicitly via parameters or use a concurrency mechanism with appropriate propagation support.

### StructuredTaskScope and preview boundaries

ScopedValue supports binding inheritance into subtasks forked inside **StructuredTaskScope**. Bindings are captured when the scope is opened; subtasks inside the scope can read those bindings. Subtasks must finish within the scope's lifetime so the parent's bindings are not restored too early.

However, in JDK 27, **StructuredTaskScope remains a preview API**. ScopedValue has been stable since Java 25, but that does not make StructuredTaskScope a stable API. If a project does not accept preview features, do not put StructuredTaskScope into production code solely for context propagation. Use stable concurrency APIs or pass data explicitly.

When a project intentionally uses preview StructuredTaskScope, verify the JEP and documentation for the exact target JDK because the API may still evolve. Do not copy preview examples from Java 23 or Java 24 verbatim into another JDK without checking.

## 11. Is a bound value truly immutable?

ScopedValue prevents callees from changing the **binding**. The API provides no set method to swap the bound value. However, that does not automatically make the bound object immutable.

For example, if you bind an ArrayList, reading code can still add or remove elements once it obtains the reference:

    ScopedValue<List<String>> ITEMS = ScopedValue.newInstance();

    List<String> values = new ArrayList<>();
    ScopedValue.where(ITEMS, values).run(() -> {
        ITEMS.get().add("changed");
    });

The binding still holds the same List reference, yet the List's contents have changed. Therefore, when data is shared across multiple threads, use immutable objects or synchronize all mutable accesses properly.

For request context, use a record containing immutable fields such as String, enums, IDs, or immutable value objects. Do not place mutable request state inside ScopedValue expecting the API to automatically protect the object's internals.

## 12. Performance notes and usage guidelines

ScopedValue is designed for a relatively small number of keys. The runtime optimizes binding lookup and scope restoration, yet it should not be treated as an arbitrary cache or used to create thousands of distinct keys per request.

If there are multiple related context values, group them into a record and bind a single key. Do not create a new key on every execution. Also avoid setting internal system properties to tune the cache without benchmark measurements and documentation for the exact target JDK.

ScopedValue is particularly well suited for:

- Request IDs and correlation IDs in logging/tracing.
- Read-only security principals or identities within a request.
- Tenant IDs, locales, or processing environment metadata.
- Immutable configuration context shared within a call tree.

It is not suitable when:

- Values need to be updated continuously by invoked methods.
- Data must outlive the operation creating the binding.
- Automatic propagation to arbitrary threads or executors is required.
- Data is mutable and accessed by multiple threads without synchronization.

## 13. Version history and compatibility

| Version | JEP | Status |
|---|---|---|
| Java 20 | JEP 429 | Incubator in module jdk.incubator.concurrent |
| Java 21 | JEP 446 | First preview |
| Java 22 | JEP 464 | Second preview |
| Java 23 | JEP 481 | Third preview |
| Java 24 | JEP 487 | Fourth preview |
| Java 25 | JEP 506 | Official API, no longer preview |
| Java 26–27 | JEP 506 | Continues as a stable API in java.lang |

The examples in this article use the final API from Java 25 onward. New code should not use the incubator package **jdk.incubator.concurrent**, old preview methods like runWhere/callWhere, or the **--enable-preview** option solely to use ScopedValue.

For applications that must run on Java 23 or 24, ScopedValue is still in preview in those versions. Consider upgrading the JDK or using ThreadLocal/parameter passing based on compatibility requirements rather than putting a preview API into a long-lived library.

## 14. Adoption workflow in applications

1. Identify context that genuinely needs to cross multiple call layers, such as request ID or tenant ID.
2. Create a ScopedValue key at the class level, typically private static final.
3. At the task entry boundary, use **ScopedValue.where(key, value).run(...)** or **call(...)**.
4. In methods needing the context, read via **get()** or an appropriate unbound-checking method.
5. Use nested bindings when a sub-scope needs a different value, and let the API automatically restore the outer binding.
6. Audit paths across threads and executors. Do not assume bindings automatically transfer to new threads.
7. If sharing objects across multiple threads, use immutable data or synchronize properly.
8. Only migrate ThreadLocal when data is one-way context with a lifecycle tied to an operation.

## 15. References

1. [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — feature standardized in Java 25.
2. [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — preview status in Java 24.
3. [JEP 481: Scoped Values (Third Preview)](https://openjdk.org/jeps/481) — preview status in Java 23.
4. [JEP 464: Scoped Values (Second Preview)](https://openjdk.org/jeps/464) — preview status in Java 22.
5. [JEP 446: Scoped Values (Preview)](https://openjdk.org/jeps/446) — first preview in Java 21.
6. [JEP 429: Scoped Values (Incubator)](https://openjdk.org/jeps/429) — initial incubator phase in Java 20.
7. [Oracle Java SE 27 — ScopedValue API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — binding, get, rebinding, per-thread semantics, and StructuredTaskScope integration.
8. [Oracle Java SE 27 — ScopedValue.Carrier API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — where, run, call, and immutable mappings.
9. [Oracle Java SE 27 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — preview status and inheriting scoped-value bindings into subtasks.
10. [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — Scoped Values becoming a stable feature in JDK 25.
