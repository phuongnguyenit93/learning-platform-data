# Preventing Sensitive Data Exposure via Context, Logs, and Background Tasks

Context helps carry essential information while processing a request, such as a correlation ID, an authenticated tenant, or an operation name. Yet context can also become a data leak vector if it holds access tokens, passwords, session secrets, or personal data and gets copied to other threads, background tasks, or logs.

In Java 21, `ThreadLocal` and `InheritableThreadLocal` remain current APIs, but data lifecycles and scopes must be managed explicitly. For tasks running on thread pools, set context before running and remove/restore it in `finally`. For virtual threads, pay attention to `InheritableThreadLocal`: new virtual threads can inherit values from their creating thread by default. The safe rule is to propagate only minimal, immutable, explicitly allowed context; re-verify access permissions where work executes; and log via an allowlist without recording secrets.

## 1. Distinguishing Business Context, Diagnostic Context, and Secrets

Not all information associated with a request should be propagated together. Separate them by purpose:

| Data Category | Examples | How to Handle |
|---|---|---|
| Diagnostic context | Trace ID, correlation ID, operation name | Safe to pass across tasks and log after format validation |
| Routing context | Tenant reference, locale, processing region | Pass only when needed by the task; re-verify permissions and tenant scope at execution site |
| Authenticated identity | Principal ID or role info | Use application/framework security mechanisms; never treat thread context as proof of authentication |
| Authentication secrets | Passwords, bearer tokens, API keys, cookies, session secrets | Never place in logs or shared context; retrieve from a credential provider when needed and keep scope minimal |
| Personal/sensitive data | Email, phone number, address, financial or health data | Pass only when strictly necessary and justified; avoid putting in thread names, trace tags, or logs |

Diagnostic context should contain values that grant no access rights. A trace ID links logs together, but it must never be used as a credential. Similarly, a `tenantId` in ThreadLocal does not prove the caller has permission to access that tenant; permissions must be checked at the business or data-access boundary.

Example defining a minimal, immutable context:

```java
record RequestContext(String traceId, String operation, String tenantRef) { }
```

Do not add access tokens, passwords, or entire HTTP headers to this record. A record's generated `toString()` includes every component in the string; therefore, even a secret-free context should be logged by allowlisted individual fields rather than logging the whole object.

## 2. ThreadLocal Does Not Automatically Propagate Context Across Executors

`ThreadLocal<T>` stores a separate value per thread. When thread A sets a context, thread B does not automatically see that value. When a task is submitted to an executor, the task may run on a pre-existing worker; the submitting thread's context does not automatically transfer to the worker.

```java
static final ThreadLocal<RequestContext> CURRENT_CONTEXT = new ThreadLocal<>();

static void handleRequest(RequestContext context, ExecutorService executor) {
    CURRENT_CONTEXT.set(context);

    executor.submit(() -> {
        // Never assume the worker sees the caller's CURRENT_CONTEXT.
        RequestContext current = CURRENT_CONTEXT.get();
        process(current);
    });
}
```

The snippet above has two problems: context is not intentionally propagated, and the request-handling thread fails to clear context after finishing. If that thread is reused, stale data can persist into the next request.

Do not rely on an executor happening to create a new worker for context to be inherited. Workers may have been created before the request, live long, and serve many unrelated tasks.

## 3. Removing or Restoring ThreadLocal in finally

With thread pools reusing workers, every task must end in a clean context state. If nested tasks can temporarily swap context, save the old value and restore it after the task completes:

```java
static final ThreadLocal<RequestContext> CURRENT_CONTEXT = new ThreadLocal<>();

static void runWithContext(RequestContext next, Runnable task) {
    RequestContext previous = CURRENT_CONTEXT.get();

    try {
        if (next == null) {
            CURRENT_CONTEXT.remove();
        } else {
            CURRENT_CONTEXT.set(next);
        }

        task.run();
    } finally {
        if (previous == null) {
            CURRENT_CONTEXT.remove();
        } else {
            CURRENT_CONTEXT.set(previous);
        }
    }
}
```

If nested context is not needed, a task can set context and always call `remove()` in `finally`:

```java
static void handle(RequestContext context) {
    CURRENT_CONTEXT.set(context);
    try {
        processRequest();
    } finally {
        CURRENT_CONTEXT.remove();
    }
}
```

Prefer `remove()` when ending a scope. `set(null)` only sets the value to null; it does not clearly express the intent to evict the entry from the ThreadLocal map as `remove()` does.

Do not clear context only on the success branch. `finally` must cover returns, exceptions, and cancellations that actually exit the processing block. If a task is interrupted and code catches and ignores the interrupt to keep running, `finally` has not executed yet because the task has not left that scope.

## 4. Passing Context Explicitly When Submitting Tasks

When a task needs part of the caller's context, capture a minimal snapshot at submission time and install that snapshot within the task's scope. Do not copy the entire ThreadLocal map or all data present in the request.

```java
static Runnable contextual(Runnable task) {
    RequestContext captured = CURRENT_CONTEXT.get();

    return () -> runWithContext(captured, task);
}

static void submitAudit(ExecutorService executor) {
    executor.submit(contextual(() -> {
        RequestContext context = CURRENT_CONTEXT.get();
        writeAuditRecord(context.traceId(), context.operation());
    }));
}
```

The wrapper ensures the task runs with the captured snapshot and then restores the worker's prior context. If the snapshot is null, `runWithContext` clears any existing context during task execution; this prevents the task from accidentally using leftover context from earlier work.

Another option is passing the context as a normal parameter:

```java
RequestContext context = CURRENT_CONTEXT.get();
executor.submit(() -> writeAuditRecord(context));
```

Explicit parameter passing is usually easier to inspect and test than ThreadLocal. Use ThreadLocal only when integrating with APIs/frameworks that implicitly pull context from the current thread. Either way, the snapshot must be immutable or safely copied; never pass a mutable `Map` and let multiple tasks mutate it concurrently.

## 5. InheritableThreadLocal and Data Inheritance Risks

`InheritableThreadLocal<T>` allows child threads to inherit a value from the thread that creates them. By default, `childValue()` returns the parent thread's exact object reference; it does not create a deep copy. If the value is a mutable object, parent and child threads can reference and mutate the same object.

Crucially, inheritance happens when a thread is created, not each time a task is submitted to an existing worker. With thread pools, this leads to two issues:

- A worker created while a request holds a context retains that inherited value and outlives the request.
- Subsequent tasks running on that worker can see the context from when the worker was created instead of the context of the request submitting the current task.

Example that should not be used to pass credentials:

```java
static final InheritableThreadLocal<String> AUTH_TOKEN =
        new InheritableThreadLocal<>();
```

Do not place bearer tokens, session secrets, or broad-privilege principals into `InheritableThreadLocal` expecting them to synchronize properly with task lifecycles. This mechanism is not a context-propagation framework and performs no authorization checks.

## 6. Virtual Threads Can Also Inherit InheritableThreadLocal

A virtual thread is its own thread and is not reused like a platform worker thread in a traditional pool. This reduces some context leakage risks caused by worker reuse, but it does not eliminate context being inherited or retained for the virtual thread's lifetime.

In Java 21, thread builders let you toggle `InheritableThreadLocal` inheritance. By default, a new thread inherits inheritable values from its creator thread. If tasks do not need this mechanism, disable it when building the thread factory:

```java
ThreadFactory factory = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .name("background-", 0)
        .factory();

try (ExecutorService executor = Executors.newThreadPerTaskExecutor(factory)) {
    executor.submit(this::runBackgroundJob);
}
```

`newThreadPerTaskExecutor(factory)` creates threads using the configured factory. With the builder above, new virtual threads do not inherit `InheritableThreadLocal` from the task-submitting thread. If the application needs to pass a trace ID or tenant reference, pass an allowlisted snapshot explicitly via parameters or a wrapper.

Disabling inheritance does not clear a `ThreadLocal` that the task sets itself, nor does it replace cleanup. If the task itself calls `CURRENT_CONTEXT.set(...)`, it must still call `remove()` or restore context in `finally`.

Virtual threads can be created in huge numbers. Placing large objects or sensitive data into ThreadLocal on each virtual thread can increase memory usage and prolong data retention. Store only small, essential values and bound their lifetimes.

## 7. Keep Secrets Out of Shared Context and Fetch Only When Needed

If a task needs credentials to call a service, do not capture tokens into diagnostic context and pass them across multiple layers. Fetch credentials from a secrets manager or credential provider right at the usage boundary, minimize the reference scope, and never log the value.

```java
static Result callPartner(RequestContext context,
                          CredentialProvider credentials) throws IOException {
    String token = credentials.currentAccessToken();

    return partnerClient.call(
            token,
            context.tenantRef(),
            context.traceId()
    );
}
```

This snippet illustrates fetching credentials right where needed without putting tokens into context or logs. `String` is immutable; dropping the reference or assigning null does not erase its contents from memory and is not zeroization. Use appropriate credential-management libraries; avoid rolling custom heap-wiping logic for secrets without specialized requirements and design.

For background tasks, credentials may expire or be revoked before the task runs. Avoid reusing a token captured from the original request when policy calls for re-authentication. Tasks should check current identity/permissions or use a scoped, time-bounded service identity.

## 8. Log Using an Allowlist; Do Not Serialize the Entire Context

Logs are a common leak vector because they are shipped to multiple systems, retained longer than business data, and accessible to many people. Record only fields approved for operational purposes:

- Format-validated correlation IDs or trace IDs.
- Operation names or event types containing no user data.
- High-level outcomes, internal error codes, or success/failure status.
- Pseudonymous tenant references if genuinely required for investigation.

Never log:

- Passwords, access tokens, refresh tokens, API keys, private keys, or cookies.
- Authorization headers, session secrets, or full request/response bodies.
- Payment details, personal data, or health data without explicit necessity and policy approval.
- Entire context objects, principals, or unvetted exception messages.

Example using `System.Logger` with selected fields:

```java
private static final System.Logger LOG =
        System.getLogger(OrderService.class.getName());

static void logOrderResult(RequestContext context, String outcome) {
    LOG.log(System.Logger.Level.INFO,
            "traceId={0} operation={1} outcome={2}",
            context.traceId(), context.operation(), outcome);
}
```

Never write `LOG.log(INFO, "context=" + context)` if the context could later be extended with sensitive fields. Maintain an allowlist at each logging site so model changes do not inadvertently alter what gets logged.

### Sanitizing Input Data Before Logging

When logging values supplied by users or external systems, sanitize newlines and control characters to prevent log injection. Also cap length so a massive input field cannot inflate storage costs.

```java
static String safeLogValue(String value) {
    if (value == null) {
        return "<none>";
    }

    String singleLine = value.replaceAll("[\\r\\n\\p{Cntrl}]", "_");
    return singleLine.length() <= 120
            ? singleLine
            : singleLine.substring(0, 120);
}
```

Sanitizing strings does not make sensitive data safe to log. First decide whether the field is permitted to be logged at all; only then normalize its format.

## 9. MDC and Logging Framework Contexts

Some logging frameworks provide a Mapped Diagnostic Context (MDC) to attach trace IDs, tenant references, or operations to logs without passing extra arguments to every logger call. MDC is usually backed by ThreadLocal or a framework-specific context mechanism.

Never assume MDC automatically propagates properly across all executors or virtual threads. Behavior depends on the framework and version. When using MDC:

1. Put only allowlisted fields into MDC.
2. Capture a snapshot when submitting tasks if the framework supports context propagation.
3. Install the snapshot at the start of the task and clear/restore in `finally`.
4. Check framework documentation for virtual threads, executors, and structured tasks.
5. Never put tokens or full principals into MDC.

When using a context-propagation library, explicitly configure which context accessors are allowed to propagate. Never enable propagation of all ThreadLocals by default in an application handling diverse data types.

## 10. Background Tasks Need Minimal Context and Re-Verified Permissions

Background tasks can start after the original request has ended. In the meantime, the user may have been locked, permissions changed, the tenant disabled, or tokens expired.

Therefore, background context should contain only job identification and minimal diagnostic data:

```java
record BackgroundJobContext(
        String jobId,
        String traceId,
        String tenantRef,
        String operation
) { }
```

When the worker executes, load the required data from the datastore and check current permissions against policy. Never treat a `tenantRef` or `userId` captured at submission time as proof that the caller still has access. For delegated work, record audit metadata about who requested it, when, and the approved scope; execute using a least-privilege service identity.

Never store raw tokens in queues, database job records, serialized contexts, or message brokers. When a workflow must resume after a long delay, store a secure reference to a credential/authorization policy or require re-authentication when running.

## 11. Cleanup on Task Failure, Timeout, or Cancellation

Context must be cleaned up just like streams and connections. A task should install context at entry, run work in a narrow scope, and delete/restore in `finally`:

```java
static Future<?> submitWithContext(
        ExecutorService executor,
        Runnable task) {

    RequestContext captured = CURRENT_CONTEXT.get();
    return executor.submit(() -> runWithContext(captured, task));
}
```

If the task throws an exception, `finally` still executes as the stack unwinds. If the task is interrupted and exits cleanly, context is also cleaned up. If the task catches and swallows the interrupt to keep running, or gets stuck in an API unresponsive to interruption, cleanup has not run because the task has not exited that execution scope.

`Future.cancel(true)` only sends an interrupt request; it does not guarantee the task has finished. When you must guarantee that no context or resource remains in use by a task, wait for the task to actually finish or use an explicit completion signal. Never remove a worker thread's ThreadLocal from a coordinator thread; `ThreadLocal.remove()` affects only the value bound to the calling thread.

## 12. Common Mistakes and How to Avoid Them

| Mistake | Risk | Prevention |
|---|---|---|
| Putting tokens/passwords in shared ThreadLocal | Secrets accessed or logged beyond intended scope | Keep secrets out of shared context; fetch credentials when needed |
| Not calling `remove()` on reused workers | Previous request's context leaks into later tasks | Clean up/restore in `finally` |
| Assuming ThreadLocal propagates across executors | Tasks lack context or use stale context | Pass parameters or capture an allowlisted snapshot |
| Using InheritableThreadLocal with thread pools | Workers keep context from creation time, not per task | Avoid for request context propagation; wrap explicitly |
| Not controlling inheritance on virtual threads | New virtual threads receive sensitive context from creator | Use `inheritInheritableThreadLocals(false)` when inheritance is unneeded |
| Logging full context/principal/exception messages | Tokens, PII, or internal data appear in logs | Log by allowlist and sanitize external data |
| Using trace IDs as credentials | Anyone knowing the ID could gain unintended access | Trace IDs are for correlation only; check authorization separately |
| Background tasks using permissions captured from old requests | Expired or revoked permissions remain usable | Check current authorization at execution time |
| Calling remove() from coordinator thread to clear worker context | Fails to remove value on the worker thread | Let the task clean itself up in `finally` |

## 13. Secure Context Design Process

1. List which fields are genuinely needed for processing, routing, auditing, and diagnostics.
2. Classify sensitive data; exclude unnecessary credentials and PII from shared context.
3. Create a small, immutable context with an allowlist of permitted fields.
4. Pass context via parameters or wrappers at async boundaries; never assume ThreadLocal propagates automatically.
5. With thread pools, install and restore/remove context in `finally` for each task.
6. With virtual threads, review `InheritableThreadLocal` inheritance; disable inheritance when unnecessary.
7. Re-check authorization and tenant scope when background tasks run; context never replaces security checks.
8. Log approved fields, sanitize external input, and never serialize the whole context.
9. Test task success, exceptions, timeouts, cancellation, and two consecutive requests on the same worker to catch context leaks.

## Official References

- [Java SE 21 API — ThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html)
- [Java SE 21 API — InheritableThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/InheritableThreadLocal.html)
- [Java SE 21 API — Thread.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.Builder.html)
- [Java SE 21 API — Executors](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Executors.html)
- [Java SE 21 API — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444)
