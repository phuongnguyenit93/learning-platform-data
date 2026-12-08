# `ThreadLocal` and the Risk of Leaking Data Across Requests

`ThreadLocal` stores a separate value per thread. It does not automatically scope data by HTTP request, session, or user. In Tomcat, worker threads are commonly reused to process many different requests; therefore, a value stored in a `ThreadLocal` during a previous request can still remain when the same worker processes the next request if the application fails to call `remove()`.

This is the root cause of many subtle bugs: user or tenant details from a prior request appearing in a subsequent request, request data being retained longer than intended, or an application's classloader failing to be collected after undeploy. Safe usage requires binding `ThreadLocal` setup and cleanup to execution boundaries, while propagating context explicitly whenever work moves to another thread.

## 1. How Does `ThreadLocal` Work?

`ThreadLocal<T>` provides a variable where each thread sees its own separate value. When thread A calls `set(valueA)`, thread B cannot read `valueA` through the same `ThreadLocal` object; B has its own storage slot.

```java
private static final ThreadLocal<String> CURRENT_USER = new ThreadLocal<>();

// Thread A
CURRENT_USER.set("alice");
System.out.println(CURRENT_USER.get()); // alice

// Thread B, when it has not set its own value
System.out.println(CURRENT_USER.get()); // null
```

Implementation-wise, each thread maintains an internal map storing `ThreadLocal` values. The `ThreadLocal` object acts as the key to look up the current thread's value. `set()` writes the value for the current thread, `get()` reads the value for the current thread, and `remove()` deletes the corresponding entry from that table.

If a `ThreadLocal` has no value yet, `get()` may invoke `initialValue()` or a supplier supplied via `withInitial(...)` to create an initial value for that thread. That initialized value also persists for the lifetime of the thread's map entry; it does not automatically vanish when an HTTP request finishes.

## 2. `ThreadLocal` Is Not Synonymous with Request Scope

In Java web applications running on Tomcat, the Connector hands requests to worker threads. The thread pool retains threads for reuse rather than spawning a fresh thread per request.

For example, a single worker may sequentially handle:

```text
Worker thread http-nio-8080-exec-7
    Request A: user=alice, tenant=tenant-a
    Request A finishes
    (thread returns to pool)
    Request B: user=bob, tenant=tenant-b
    Request B starts on the same worker
```

If Request A calls `ThreadLocal.set(contextA)` without calling `remove()` when finished, Request B may accidentally read `contextA` before overwriting it. If Request B skips setting a new value along some execution branch, A's data may be mistakenly used.

This does not mean every subsequent request always runs on the same thread. Tomcat can pick any free worker thread. The risk arises whenever a specific thread is reused and its `ThreadLocal` value has not been cleared.

| Concept | Lifecycle |
|---|---|
| `ThreadLocal` | Bound to the current thread until the value is replaced, `remove()` is called, or the thread terminates |
| HTTP request | From when the container receives the request until the request completes or enters async processing |
| HTTP session | Can span multiple requests and is normally tied to a session identifier |
| Servlet application context | Lifecycle of the web application deployed in Tomcat |

Therefore, do not treat `ThreadLocal` as though it were automatically a request context. If an application needs temporary per-request storage, explicitly design who sets it, who reads it, and who cleans it up.

## 3. Example of Context Leakage Between Two Requests

Suppose an application has a holder storing the current user:

```java
public final class CurrentUser {
    private static final ThreadLocal<String> USER = new ThreadLocal<>();

    private CurrentUser() {
    }

    public static void set(String username) {
        USER.set(username);
    }

    public static String get() {
        return USER.get();
    }
}
```

A filter sets the user on incoming requests but forgets to clean up:

```java
public void doFilter(ServletRequest request,
                     ServletResponse response,
                     FilterChain chain)
        throws IOException, ServletException {

    HttpServletRequest httpRequest = (HttpServletRequest) request;
    CurrentUser.set(httpRequest.getUserPrincipal().getName());
    chain.doFilter(request, response);
}
```

Whether `chain.doFilter()` returns normally, throws an exception, or rejects the request on another branch, the value stays in `ThreadLocal` because there is no cleanup step. When the worker thread is reused, downstream code may observe the previous user.

A similar bug occurs if code only calls `set()` when a user is present without clearing the stale value when a request has no principal. Never rely on every request overwriting the prior value.

## 4. Setting and Cleaning Up with `try/finally`

The fundamental rule is that every `set()` within a processing scope must have a guaranteed cleanup path calling `remove()` inside `finally`.

```java
public final class RequestContextHolder {
    private static final ThreadLocal<RequestContext> CURRENT =
            new ThreadLocal<>();

    private RequestContextHolder() {
    }

    public static void set(RequestContext context) {
        CURRENT.set(context);
    }

    public static RequestContext get() {
        return CURRENT.get();
    }

    public static void clear() {
        CURRENT.remove();
    }
}
```

A Filter can initialize the context and always clear it after the processing chain ends:

```java
public class RequestContextFilter implements Filter {

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {

        HttpServletRequest httpRequest = (HttpServletRequest) request;

        // Defensive clear in case the thread still holds context from a faulty flow.
        RequestContextHolder.clear();

        try {
            RequestContext context = new RequestContext(
                    httpRequest.getUserPrincipal() == null
                            ? null
                            : httpRequest.getUserPrincipal().getName(),
                    httpRequest.getHeader("X-Correlation-Id"));

            RequestContextHolder.set(context);
            chain.doFilter(request, response);
        } finally {
            RequestContextHolder.clear();
        }
    }
}
```

`RequestContext` in the example is an application-defined object; keep it immutable and store only necessary fields. Never place an entire `HttpServletRequest`, response, session, or large object graph inside `ThreadLocal`, as those objects carry their own lifecycles and references.

Calling `clear()` before setup is an added defensive layer. The critical part remains `finally`: it executes whether the filter chain finishes normally or throws an exception. Do not place `remove()` after `chain.doFilter()` without `finally`, because exceptions will bypass cleanup.

## 5. Why Prefer `remove()` Over Simply `set(null)`?

These two calls are not completely identical:

- `set(null)` keeps the `ThreadLocal` entry in the thread's map while replacing its value with `null`.
- `remove()` deletes the corresponding entry from the thread's map.

To end a temporary context, `remove()` expresses the right intent and avoids retaining unnecessary entries. If the `ThreadLocal` defines `initialValue()` or a supplier, calling `get()` after `remove()` can re-initialize a fresh value; thus, even calling `get()` to verify after cleanup can recreate the entry.

Do not use `ThreadLocal.set(null)` as the default cleanup convention. Using `remove()` inside `finally` keeps code clear and aligns with thread pool lifecycles.

## 6. Security Risk: Exposing Users, Tenants, and Permissions

A `ThreadLocal` leak can become a severe security vulnerability if it stores:

- User IDs or principals.
- Tenant IDs in multi-tenant systems.
- Computed roles or permissions.
- Access tokens or credentials.
- Locale, timezone, or sensitive identifying attributes.

For example, a request for `tenant-a` sets the tenant in `ThreadLocal`. After the request finishes, the worker is reused for `tenant-b`. If a code path skips setting the new tenant yet reads the old `ThreadLocal`, database queries may execute under the wrong tenant. This can lead to cross-tenant data reads or writes.

Protective principles:

1. Always authenticate and authorize from trusted sources at request boundaries; never treat leftover `ThreadLocal` values as proof of identity.
2. Populate context from verified principals/credentials, never trusting arbitrary headers as verified identity.
3. Use `try/finally` to clear context across every execution path.
4. Do not store tokens or secrets if processing code can receive needed data via safer explicit parameters.
5. Test multiple requests from different users/tenants on the same worker to detect leaks.
6. Never use `ThreadLocal` as a substitute for authorization checks at the service or repository layer.

`ThreadLocal` only isolates values between threads. It does not guarantee authorization correctness, encrypt data, or protect data from other code running on the same thread.

## 7. `InheritableThreadLocal` Does Not Safely Propagate Context Into Thread Pools

`InheritableThreadLocal` allows a child thread to inherit values from its parent thread at the moment the child thread is created. This mechanism is often confused with automatically propagating context for every task submitted to an Executor.

Thread pools reuse threads. A worker might be created during an initial request, inherit that request's context, and later run tasks for completely different requests. Submitting a new task does not automatically create a new worker thread and does not refresh inherited values to match the submitting task's current context.

Example illustrating the risk:

```java
private static final InheritableThreadLocal<String> USER =
        new InheritableThreadLocal<>();

ExecutorService pool = Executors.newFixedThreadPool(1);

USER.set("alice");
pool.submit(() -> System.out.println(USER.get()));

USER.set("bob");
pool.submit(() -> System.out.println(USER.get()));
```

If the worker is created while `alice`'s context is active, the worker can retain that inherited value for both tasks. The second task does not automatically receive `bob` merely because the submitting thread changed its context. Actual behavior also depends on worker creation timing, which is precisely why `InheritableThreadLocal` must not be used for context propagation in thread pools.

Furthermore, the inherited value by default may be the exact same object reference; if the object is mutable, parent and child threads can observe and mutate the same object. Do not assume inheritance makes a safe deep copy.

## 8. Propagating Context Explicitly Across Executors

When a task needs part of the current request's context, capture a small, immutable snapshot, then set and clean it up on the worker thread.

Example wrapper for `Runnable`:

```java
public final class ContextTasks {
    private ContextTasks() {
    }

    public static Runnable withContext(Runnable task) {
        RequestContext captured = RequestContextHolder.get();

        return () -> {
            RequestContext previous = RequestContextHolder.get();
            try {
                if (captured == null) {
                    RequestContextHolder.clear();
                } else {
                    RequestContextHolder.set(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    RequestContextHolder.clear();
                } else {
                    RequestContextHolder.set(previous);
                }
            }
        };
    }
}
```

Usage:

```java
executor.submit(ContextTasks.withContext(() -> {
    RequestContext context = RequestContextHolder.get();
    generateReport(context);
}));
```

The example illustrates controlled context propagation. In a normal thread pool, a worker should have no context prior to a task; restoring `previous` helps the wrapper behave properly even under nesting or callers-runs execution on the submitting thread. Ensure `RequestContext` is immutable or safely copied, holding no requests/responses or servlet-lifecycle objects.

If a task does not need context, do not propagate it. Passing minimal data avoids extending the lifetime of principals, sessions, or web application object graphs.

## 9. Servlet Asynchronous Processing and Other Threads

When a servlet calls `request.startAsync()`, processing may continue after the initial thread leaves the filter/servlet. Callbacks, `AsyncContext.start(...)`, or an Executor may run on a different thread. `ThreadLocal` from the initial worker does not automatically appear on the continuing thread.

Conceptual example:

```java
AsyncContext asyncContext = request.startAsync();
RequestContext captured = RequestContextHolder.get();

asyncContext.start(() -> {
    try {
        if (captured != null) {
            RequestContextHolder.set(captured);
        }

        // Perform async work needing context.
        processAsyncWork();
        asyncContext.complete();
    } catch (RuntimeException ex) {
        // Record error and complete per application policy.
        asyncContext.complete();
        throw ex;
    } finally {
        RequestContextHolder.clear();
    }
});
```

This is a conceptual example; production code must handle exceptions, responses, timeouts, and race conditions so `complete()` is never called twice or responses written after completion. If `captured` can be null, clear any existing context before running the task so stale values on the worker are not used.

`asyncSupported=true` on filters/servlets only enables async processing; it does not propagate `ThreadLocal` automatically. If a filter needs to run again on async dispatch, configure the `ASYNC` dispatcher type appropriately. However, asynchronous callbacks are not necessarily dispatches through filters; context must be propagated at the actual thread boundary.

## 10. `ThreadLocal` and Logging MDC

Many logging frameworks provide MDC (Mapped Diagnostic Context) to attach metadata such as correlation ID, trace ID, or user ID to logs on the current thread. MDC is commonly backed by `ThreadLocal`, so it faces the same risk of stale data surviving thread reuse.

Example:

```java
try {
    MDC.put("correlationId", correlationId);
    MDC.put("requestPath", request.getRequestURI());

    chain.doFilter(request, response);
} finally {
    MDC.clear();
}
```

If an application only sets specific keys and other MDC context might already exist, save and restore prior state properly or remove only keys owned by the filter. Use `MDC.clear()` when the filter owns the entire request MDC and no outer component needs values preserved within that scope.

When calling Executors or handling async, MDC must also be propagated via snapshot and cleared on the executing thread. Some frameworks offer task decorators or context propagation integrations for this; still understand the mechanism and verify cleanup.

## 11. Memory and Classloader Leaks on Undeploy

Tomcat uses thread pools whose threads outlive a single web application. If a container worker thread retains a reference to an object created by an application's classloader, that classloader may fail to be garbage-collected after undeploy.

A scenario that can cause a leak:

1. The web application declares a `static ThreadLocal` whose value is an object loaded by the application's classloader.
2. A long-lived Tomcat thread puts that value into its `ThreadLocalMap`.
3. The application is undeployed; the classloader ought to be reclaimable.
4. The entry in `ThreadLocalMap` or a related reference still retains the application's object.
5. That object holds a reference to its classloader, preventing the classloader from being freed.

In Java's implementation, keys in a `ThreadLocalMap` entry are held via weak references, whereas values are held via strong references. Even if the key is collected, if the value has not been cleared from the map, the stale entry can still retain the value until the map is expunged. This is one of the mechanisms by which uncleaned `ThreadLocal`s contribute to classloader leaks.

Related causes include:

- Applications spawning custom threads without stopping them when the context undeploys.
- Long-lived threads or executors retaining `Runnable`, `Callable`, callbacks, or the application's context classloader.
- Timers, JDBC drivers, logging handlers, or libraries keeping references to the classloader.
- `ThreadLocal`s storing large objects, requests/sessions, or caches that are never cleared.

Tomcat includes detection mechanisms and in some cases attempts to clean up leak-causing references when a web application stops. Logs may warn about `ThreadLocal`s or app-created threads. Never rely on Tomcat's safety net instead of managing thread lifecycles and calling `remove()` properly.

## 12. Do Not Store Long-Lived Objects in `ThreadLocal`

Certain types of data should not be kept in Tomcat worker `ThreadLocal`s:

| Data | Risk | Better Alternative |
|---|---|---|
| `HttpServletRequest` / `HttpServletResponse` | Retains request objects after response finishes; misused on other requests | Pass as parameters along the call chain or use request attributes |
| `HttpSession` | Keeps sessions alive longer than expected; creates reference and concurrency bugs | Use session API during requests; keep only required data |
| Principal or security context | Identity/role leakage across requests | Use security framework and cleanup filters; pass explicit snapshots for async |
| Large entities or object graphs | Retains heap and classloader | Pass IDs or small primitives, reload when needed |
| Database connections | Connections held outside transaction and pool lifecycles | Use connection/transaction managers per scope |
| Request bodies or payloads | Holds large memory and sensitive data | Stream-process or store with an explicit lifecycle |

`ThreadLocal` is best suited for small, transient data tied to an operation on one thread, such as a correlation ID or short-lived immutable context. Even such data must be cleaned up.

## 13. Replacing `ThreadLocal` with More Suitable Mechanisms

Before choosing `ThreadLocal`, consider these alternatives:

- **Explicit parameter passing:** best when clear dependencies and data flow between methods are desired.
- **Servlet request attributes:** appropriate for data living only for one HTTP request and shared across filters, servlets, or components in that request.
- **Session attributes:** use only for data that truly needs to persist across multiple requests in the same session; verify security and concurrency.
- **Request-scoped beans:** Spring or CDI provide request scoping, delegating lifecycle management to the framework rather than maintaining manual `ThreadLocal`s.
- **Context propagation libraries:** suitable when trace/security contexts must cross Executors, provided cleanup is configured and verified.
- **`ScopedValue` or modern Java scope constructs:** can fit flows with clear lexical/dynamic scope on supported Java versions; does not automatically solve all Servlet async or legacy library integrations.

If data must outlive one request, `ThreadLocal` is the wrong scope. If data must cross multiple threads, use explicit context propagation rather than expecting `ThreadLocal` to share automatically.

## 14. Testing for `ThreadLocal` Leaks

A useful test forces two sequential requests onto the same worker thread, then verifies the second request cannot see the first request's context.

You can unit-test using a single-threaded Executor:

```java
ExecutorService singleWorker = Executors.newSingleThreadExecutor();
try {
    singleWorker.submit(() -> {
        RequestContextHolder.set(contextFor("alice"));
        // Simulate request completion.
        RequestContextHolder.clear();
    }).get();

    RequestContext next = singleWorker.submit(
            RequestContextHolder::get).get();

    if (next != null) {
        throw new AssertionError("ThreadLocal context leaked");
    }
} finally {
    singleWorker.shutdownNow();
}
```

In Tomcat integration tests, build a test endpoint that returns the current thread name and context, then dispatch controlled requests to force worker reuse. Do not rely on two arbitrary requests happening to hit the same thread; constrain the test pool or use synchronization to route requests through the same worker.

Scenarios to test:

1. Successful request: context is cleared after response.
2. Request throwing an exception: context is still cleared.
3. Rejected request or null principal: stale context is not read.
4. Async request: context is explicitly passed to the continuing thread and cleared after the task.
5. Executor tasks: workers do not retain context after task completion or failure.
6. Undeploy/redeploy: no leftover app threads or `ThreadLocal` values holding old classloaders.
7. Multi-tenant: requests from different tenants never see users, tenants, or permissions from previous requests.

In production-like environments, use thread dumps, heap dumps, Tomcat logs, and classloader inspection tools to investigate. Never expose debug endpoints revealing real principals/tokens to end users.

## 15. Common Issues and Investigation Steps

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Request B sees Request A's user | `ThreadLocal` not removed on reused worker | Locate every `set()` and verify `remove()` in `finally` |
| Leaks only when prior request throws an exception | Cleanup placed after calls that may throw | Move cleanup into `finally` and test exception paths |
| Async callbacks lack trace/user context | `ThreadLocal` does not auto-propagate across threads | Capture context and pass explicitly to callbacks/tasks |
| Executor tasks use stale context | Worker pool keeps values from earlier tasks or `InheritableThreadLocal` misused | Clean up at end of tasks, remove improper inheritance, use task wrappers |
| Heap grows after repeated redeploys | Long-lived threads retain app objects/classloaders | Check `ThreadLocal`s, app-created threads, executors, timers, and heap dumps |
| Request logs show wrong correlation ID | MDC not cleared or context not propagated properly | Check MDC put/clear and async propagation |
| Cross-tenant data access | Stale tenant context reused or untrusted tenant source | Audit authentication boundaries, filter setup/cleanup, and service authorization |

## 16. Checklist for Safe `ThreadLocal` Usage in Tomcat

- Identify which data truly needs to be thread-bound; prefer explicit parameters or request scope when suitable.
- Do not confuse `ThreadLocal` scope with HTTP request/session scope.
- Set values at clear processing boundaries and call `remove()` in `finally`.
- Clean up even on errors, rejections, timeouts, or asynchronous processing.
- Do not rely on `InheritableThreadLocal` to propagate per-task context in thread pools.
- When crossing to an Executor or async callback, pass a small immutable snapshot and clean up on the worker.
- Do not store requests, responses, sessions, connections, or large object graphs in `ThreadLocal`.
- Clean up MDC and security contexts per framework lifecycles.
- Stop application-created executors, timers, and threads when the Context undeploys.
- Test consecutive requests on the same worker, exception paths, async paths, and redeploys.
- Watch logs for thread leak, classloader leak, and heap growth warnings.

## 17. Knowledge Self-Check

1. Why is `ThreadLocal` not request scope even though each request typically runs on a worker thread?
2. What can happen if a filter calls `set()` without calling `remove()` in `finally`?
3. Distinguish `set(null)` and `remove()`.
4. Why does `InheritableThreadLocal` fail to propagate per-task context properly when using thread pools?
5. What must be done when a Servlet switches to asynchronous processing or submits tasks to an Executor?
6. Through what mechanism can `ThreadLocal` contribute to classloader leaks after undeploy?
7. Why is storing `HttpServletRequest`, `HttpSession`, or database connections in `ThreadLocal` risky?
8. Design a test proving that a request from tenant B cannot see tenant A's context when the same worker thread is reused.

## 18. Conclusion

`ThreadLocal` isolates values per thread, whereas Tomcat reuses worker threads across many requests. Consequently, uncleaned data can leak from a prior request to a subsequent one, corrupting context, breaking tenant isolation, holding memory, or blocking classloader reclamation on undeploy. Set context at clear processing boundaries, clear it with `remove()` in `finally`, and pass explicit snapshots when work transfers to Executors or async threads. When data belongs to request, session, or security scopes, prefer their dedicated lifecycle mechanisms rather than using `ThreadLocal` as long-term storage.
