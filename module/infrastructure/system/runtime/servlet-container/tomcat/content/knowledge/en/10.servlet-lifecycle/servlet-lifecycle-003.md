# One Servlet Handling Multiple Concurrent Requests

In Apache Tomcat, a Servlet is typically initialized when the web application is deployed and then used by the container to handle many HTTP requests. When multiple clients send requests simultaneously, Tomcat may invoke the `service()` method of the same Servlet instance across multiple worker threads. Therefore, a Servlet must never be written assuming each request gets its own Servlet object.

This is a core principle of the Servlet concurrency model: **request and response objects belong to each invocation, whereas the Servlet instance and its fields are typically shared across multiple requests**. If one request writes to a field while another request reads or writes that same field, the application can suffer from race conditions, lost updates, mixed-up user data, or inconsistent state.

This lesson belongs to the **Servlet Lifecycle** chapter of the module covering Apache Tomcat architecture and operations as a servlet container for Java web applications. The goal is to understand how Tomcat dispatches concurrent requests, write thread-safe Servlets, manage sessions and shared resources, and diagnose concurrency issues in production.

## 1. One Servlet instance can serve multiple requests

For a standard servlet mapping, Tomcat creates and manages a Servlet instance inside a Wrapper. Once `init()` finishes, many requests can enter that same instance. Tomcat uses worker threads to execute `service()` calls; in `HttpServlet`, `service()` dispatches requests to `doGet()`, `doPost()`, and corresponding HTTP methods.

~~~mermaid
flowchart TD
    C1[Client A] --> R1[HTTP request A]
    C2[Client B] --> R2[HTTP request B]
    C3[Client C] --> R3[HTTP request C]
    R1 --> P[Tomcat Connector / Executor]
    R2 --> P
    R3 --> P
    P --> T1[Worker thread 1]
    P --> T2[Worker thread 2]
    P --> T3[Worker thread 3]
    T1 --> S[Shared Servlet instance]
    T2 --> S
    T3 --> S
    S --> A1[Response A]
    S --> A2[Response B]
    S --> A3[Response C]
~~~

The diagram illustrates the common model: multiple threads calling a single Servlet instance concurrently. The arrival order of requests, thread execution order, and response completion order are not necessarily identical. A request performing slow database work may finish after a request that arrived later.

Do not interpret this diagram as meaning every Servlet on Tomcat always has strictly one instance under all circumstances. The container manages instances according to declarations and configuration; special mechanisms or distributed applications may behave differently. However, when writing standard Servlets, you must assume `service()` calls can execute concurrently on the same instance and design state to be thread-safe.

## 2. Servlet lifecycle and where concurrency begins

The basic lifecycle of a Servlet consists of:

1. Tomcat loads the Servlet class and instantiates it.
2. The container creates `ServletConfig` and calls `init()`.
3. After initialization succeeds, the Servlet is ready to accept requests.
4. The container invokes `service()` for each request; multiple invocations may run concurrently.
5. When the application is undeployed or the server stops, the container calls `destroy()` so the Servlet can release resources.

~~~mermaid
flowchart TD
    A[Load servlet class] --> B[Create instance]
    B --> C[init]
    C --> D[Ready]
    D --> E1[service on thread 1]
    D --> E2[service on thread 2]
    D --> E3[service on thread 3]
    E1 --> D
    E2 --> D
    E3 --> D
    D --> F[destroy]
~~~

`init()` is typically called once per Servlet instance before the instance receives requests. It is the appropriate place to read immutable configuration or prepare resources tied to the Servlet lifecycle. `service()` is the region that can be called concurrently. `destroy()` is where resources owned by the Servlet—such as a scheduler or client pool created by the Servlet itself—are released.

Do not create request-specific data in `init()` or store it in shared fields. For example, do not store `HttpServletRequest`, `HttpServletResponse`, the current user, or form data in Servlet fields. Those objects are only meaningful within the lifecycle of their respective request.

## 3. How do local variables and instance fields differ?

The most important distinction when writing a Servlet:

| Data type | Scope | Shared across `service()` calls? |
|---|---|---|
| Local variable in `doGet()`/`doPost()` | Single method invocation | No; each invocation has its own stack frame |
| `request` and `response` parameters | Single request | Not shared with other requests |
| Servlet instance field | Servlet instance | Yes; multiple worker threads can access it concurrently |
| Static field | Class/classloader | May be shared across instances within the same classloader |
| Object stored in `ServletContext` | Web application | Can be accessed concurrently by multiple Servlets and requests |
| Object stored in `HttpSession` | User session | Can be accessed concurrently by multiple requests/tabs in the same session |

### 3.1. Local variables are generally safer

~~~java
import java.io.IOException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/greeting")
public class GreetingServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String name = request.getParameter("name");
        if (name == null || name.isBlank()) {
            name = "friend";
        }

        String message = "Hello, " + name;
        response.setContentType("text/plain; charset=UTF-8");
        response.getWriter().write(message);
    }
}
~~~

`name` and `message` are local variables of the current `doGet()` invocation. Request A and Request B have separate local variables, so their values do not overwrite one another. `request` and `response` are also bound to each invocation; do not store them in fields for later use.

Local variables can still point to shared objects. For example, if a local variable holds a `List` retrieved from a global cache, that `List` object still needs protection under concurrency rules. Local variable scope does not automatically make the referenced object thread-safe.

### 3.2. Instance fields risk race conditions

The following Servlet is unsafe:

~~~java
import java.io.IOException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/counter")
public class UnsafeCounterServlet extends HttpServlet {
    private int count;

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        count++;
        response.setContentType("text/plain");
        response.getWriter().write("count=" + count);
    }
}
~~~

`count++` is not an atomic operation. Conceptually, it equates to reading the value, adding one, and writing it back. Two threads can both read `count = 10`, both compute `11`, and both write back `11`. The final result increments by only one even though two requests were processed.

This is a **lost update**. Furthermore, if one thread writes to a field and another reads it without proper synchronization, the Java Memory Model does not guarantee the reading thread will observe the updated value as the application expects.

### 3.3. Fields holding request data cause cross-request leakage

~~~java
@WebServlet("/profile")
public class UnsafeProfileServlet extends HttpServlet {
    private String currentUser;

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        currentUser = request.getParameter("user");
        response.getWriter().write("Profile: " + currentUser);
    }
}
~~~

Suppose Request A sets `currentUser = "alice"` and is paused. Request B sets the field to `"bob"`. When Request A resumes, it may return Bob's data. This is a severe bug because it mixes data across users.

Keep request data in local variables. Never store the current user, tokens, request IDs, locales, tenants, or authorization data in shared Servlet fields.

## 4. Writing shared state in a thread-safe way

If a Servlet genuinely needs shared state, you must choose a synchronization mechanism suited to the operation and load level. Common options include immutable objects, atomic variables, concurrent collections, locks, or delegating state to a properly managed service.

### 4.1. Prefer immutable data

~~~java
import java.time.format.DateTimeFormatter;

public class ReportServlet extends HttpServlet {
    private final DateTimeFormatter formatter =
            DateTimeFormatter.ISO_OFFSET_DATE_TIME;
}
~~~

`DateTimeFormatter` is immutable and thread-safe. Conversely, `SimpleDateFormat` is mutable and not thread-safe; a single `SimpleDateFormat` instance must not be shared across multiple requests without proper protection.

`final` only ensures the reference is not reassigned after initialization. It does not automatically make a mutable object pointed to by that field thread-safe.

### 4.2. Use AtomicLong for simple counters

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicLong;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/counter")
public class SafeCounterServlet extends HttpServlet {
    private final AtomicLong count = new AtomicLong();

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        long current = count.incrementAndGet();
        response.setContentType("text/plain");
        response.getWriter().write("count=" + current);
    }
}
~~~

`incrementAndGet()` is atomic. Threads will not lose each other's increments. However, this counter is only meaningful within a single JVM and resets when Tomcat restarts or when running multiple instances behind a load balancer. For system-wide metrics, use a metrics backend or centralized data store.

### 4.3. Use ConcurrentHashMap for shared maps

~~~java
private final ConcurrentMap<String, AtomicLong> counts =
        new ConcurrentHashMap<>();

private long increment(String key) {
    AtomicLong counter = counts.computeIfAbsent(
            key, ignored -> new AtomicLong());
    return counter.incrementAndGet();
}
~~~

`ConcurrentHashMap` supports concurrent access, and `AtomicLong` guarantees atomic counter updates. Even so, you must bound the number of keys if keys come from user input; an unbounded map can cause memory leaks or continuous heap growth.

Concurrent collections only protect the individual operations they provide. If a business operation needs to check multiple conditions and update multiple objects as a single transaction, design an atomic operation, lock, or storage-layer transaction at the appropriate layer.

### 4.4. Use synchronized when compound operations are required

~~~java
public class Inventory {
    private int available;

    public synchronized boolean reserve(int quantity) {
        if (quantity <= 0 || quantity > available) {
            return false;
        }
        available -= quantity;
        return true;
    }
}
~~~

`synchronized` ensures only one thread at a time executes the synchronized region on the same monitor. Checking availability and deducting inventory occur within the same critical section, so two threads cannot reserve more than the available quantity.

In real-world applications, inventory usually lives in a database and must be updated using transactions or conditional statements to protect across multiple JVMs. `synchronized` only synchronizes within a single process; it does not protect data across multiple Tomcat instances.

Do not wrap the entire `doGet()` or `doPost()` in `synchronized` unnecessarily. Doing so turns a Servlet into a serialization bottleneck, forcing all requests to wait on each other and sharply degrading throughput.

## 5. Avoiding overly broad locks and deadlocks

Locks protect invariants but also create bottlenecks. When a thread holds a lock while calling a database or HTTP service, every other thread needing that lock must wait for the entire I/O duration.

Principles:

- Keep critical sections short, enclosing only the state operations that need protection.
- Do not perform network I/O, database queries, or sleeps while holding a lock.
- Avoid invoking callbacks or external code while holding a lock if you do not control their behavior.
- If multiple locks are needed, define a consistent lock acquisition order to reduce deadlock risk.
- Use timeouts or try-lock mechanisms when business logic allows.
- Do not synchronize the entire Servlet just to modify a single simple field; use atomics or suitable thread-safe objects instead.

Example of deadlock risk:

~~~java
// Thread 1
synchronized (accountA) {
    synchronized (accountB) {
        transfer();
    }
}

// Thread 2 might acquire locks in reverse order
synchronized (accountB) {
    synchronized (accountA) {
        transfer();
    }
}
~~~

If Thread 1 holds `accountA` and waits for `accountB`, while Thread 2 holds `accountB` and waits for `accountA`, both can wait indefinitely. If locking multiple objects is necessary, acquire them in a consistent global order or use storage-layer transactions.

## 6. HttpSession can also be accessed concurrently

A user may open multiple tabs, fire multiple AJAX requests, or load multiple resources in parallel. These requests often carry the same session cookie and access the same `HttpSession`.

For example, two requests updating a shopping cart concurrently:

~~~java
Cart cart = (Cart) request.getSession().getAttribute("cart");
cart.add(item);
~~~

The container manages the session structure and lifecycle, but the `Cart` object stored by the application in the session does not automatically become thread-safe. If `Cart` wraps an `ArrayList` or other mutable object, two requests can modify it simultaneously and cause race conditions.

### 6.1. How to protect objects in a session

For small state and compound operations requiring atomicity, you can synchronize on the object owning the state:

~~~java
Cart cart = (Cart) request.getSession().getAttribute("cart");

synchronized (cart) {
    cart.add(item);
    int itemCount = cart.size();
    response.getWriter().write("items=" + itemCount);
}
~~~

This example only illustrates synchronization. In real applications, do not hold a session/cart lock while running database queries or external service calls. If multiple cart operations must stay consistent, encapsulate the logic in a `CartService` with explicit concurrency handling.

Not every session operation needs `synchronized`. If each request only reads an immutable value with no concurrent mutations, a lock may be unnecessary. Protect actual invariants rather than mechanically synchronizing the entire session.

### 6.2. Do not use the session as a large data store

Sessions are typically stored in Tomcat's heap or replicated/persisted per configuration. Storing large objects, non-serializable objects in environments requiring replication, or unbounded caches in the session can increase heap usage, replication time, and failover costs.

Store only the data needed to maintain user session state. Critical business data belongs in a database or appropriate store; the session should keep necessary identifiers or references.

## 7. ServletContext and application-wide shared objects

`ServletContext` is shared across a web application. Multiple Servlets can read and write attributes on the same context. The fact that the container provides `getAttribute`/`setAttribute` APIs does not make the stored attribute objects thread-safe.

Unsafe example:

~~~java
List<String> recentUsers =
        (List<String>) getServletContext().getAttribute("recentUsers");
recentUsers.add(userName);
~~~

If multiple requests concurrently append elements to an `ArrayList`, its internal structure can be corrupted or updates can be lost. Use `ConcurrentLinkedQueue`, `CopyOnWriteArrayList`, or a state-managing service depending on workload. For read-only lists after initialization, build an immutable snapshot and publish it safely.

Do not use `ServletContext` attributes as a temporary database or unbounded cache. When running multiple Tomcat instances, each instance has its own `ServletContext`; data does not automatically sync across nodes.

## 8. Filters, Listeners, and frameworks are also subject to concurrency

Concurrency does not apply only to Servlets:

- A single `Filter` instance is typically used to handle multiple concurrent requests. Mutable fields in a `Filter` must also be thread-safe.
- Listeners can be invoked from different threads depending on the event type. For example, request/session listeners can run while multiple requests/sessions are active simultaneously.
- Frameworks like Spring commonly manage singleton beans. Singleton beans are shared across requests; a bean with mutable fields holding request data causes the same bugs as a Servlet.
- A service injected into multiple Servlets or Controllers must also adhere to thread-safety rules.

Example of an unsafe Filter:

~~~java
public class UnsafeAuditFilter implements Filter {
    private String currentRequestId;

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain) throws IOException, ServletException {
        currentRequestId = UUID.randomUUID().toString();
        chain.doFilter(request, response);
        log(currentRequestId);
    }
}
~~~

Two requests can overwrite each other's `currentRequestId`. Keep the request ID in a local variable and pass it via logging MDC with proper cleanup, or store it in a request attribute.

## 9. ThreadLocal and MDC: must be cleaned up after every request

`ThreadLocal` is sometimes used to attach request information to a worker thread, such as a correlation ID or tenant context. However, Tomcat reuses worker threads for other requests. If the value is not removed after a request, data from the previous request can leak into the next one.

Safe pattern example:

~~~java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

public void doFilter(
        ServletRequest request,
        ServletResponse response,
        FilterChain chain) throws IOException, ServletException {
    String requestId = UUID.randomUUID().toString();
    REQUEST_ID.set(requestId);
    try {
        chain.doFilter(request, response);
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

This snippet shows an illustrative method body; it must be placed inside a complete Filter implementation with corresponding imports. Always use `finally` to clean up even if downstream components throw exceptions.

If using SLF4J MDC, call `MDC.clear()` or remove the specific keys in `finally` according to how your application manages context. Do not call remove only when the response succeeds.

`ThreadLocal` is not for storing data meant to persist across requests or across async boundaries. With `AsyncContext`, callbacks can run on different threads; do not assume a `ThreadLocal` from the initial thread automatically appears in the callback. Pass context explicitly or use a framework's context propagation mechanism.

## 10. Async Servlets and concurrency

With `AsyncContext`, a request can continue processing after the initial Servlet method returns. Async tasks can execute on container-managed threads or an application executor. This means request state can be accessed from different threads at different times.

Key principles to remember:

- Only retain and use request/response while the async cycle remains valid.
- Do not call `complete()` and then continue writing to the response.
- Synchronize state if callbacks, timeouts, and background tasks could simultaneously finish the request.
- Do not assume callbacks run on the original worker thread.
- Clean up `ThreadLocal`/MDC on every thread where the application sets them.
- Stop producers and release resources on client disconnect, timeout, or Context undeploy.

For example, if a timeout callback and a background task both call `complete()`, the application needs an atomic completion state so only one branch wins:

~~~java
private final AtomicBoolean completed = new AtomicBoolean();

private void completeOnce(AsyncContext async) {
    if (completed.compareAndSet(false, true)) {
        async.complete();
    }
}
~~~

In practice, this state must belong to each individual async request, not a shared Servlet field. Create a per-request state object and attach it to the `AsyncContext` or a request attribute; making `completed` an instance field causes different requests to share the same flag and break.

## 11. Shared resources: JDBC, HTTP clients, and caches

### 11.1. JDBC DataSource and Connection

A `DataSource`/pool managed by Tomcat or a framework is designed for many requests to borrow connections up to pool limits. Each request should borrow a connection within its business scope and return it using try-with-resources:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "SELECT id, name FROM orders WHERE id = ?")) {
    statement.setLong(1, orderId);
    try (ResultSet resultSet = statement.executeQuery()) {
        // Read results within request scope.
    }
}
~~~

Do not store a `Connection`, `Statement`, or `ResultSet` in a Servlet field to share across requests. These objects hold mutable state and lifecycles tied to database operations. Return connections to the pool as soon as the transaction completes.

### 11.2. HTTP clients and connection pools

An HTTP client can be shared across requests if its implementation is thread-safe and configured with an appropriate pool. Do not create a new client/pool per request if initialization overhead is high. At the same time, do not share a mutable request builder across multiple threads.

Bound connection pools, timeouts, and concurrent downstream requests. If Tomcat has 200 worker threads but downstream only permits 20 connections, remaining requests will wait at the pool; monitor queues and timeouts instead of merely increasing `maxThreads`.

### 11.3. Caches

Shared caches must define:

- Concurrent read/write mechanisms.
- Expiration and eviction policies.
- Capacity limits.
- Invalidation strategies when data changes.
- Whether the cache is JVM-local or shared across nodes.

A mutable `HashMap` written to by multiple requests is not a thread-safe cache. Use an appropriate caching library or concurrent collection, while still designing for data consistency and memory bounds.

## 12. Tomcat thread pools and concurrency levels

The Tomcat Connector uses an Executor to run request tasks. With a dedicated pool configuration, attributes such as `maxThreads`, `minSpareThreads`, and `maxConnections` affect concurrency capacity. If the Connector uses a shared Executor, thread limits reside on the shared Executor.

These concepts are distinct:

| Concept | Meaning |
|---|---|
| TCP connections | Number of open or managed network connections |
| Concurrent requests | Number of requests actively being processed at the same time |
| Worker threads | Number of threads available to execute tasks |
| `maxThreads` | Thread limit of the pool associated with the Connector/Executor |
| `maxConnections` | Concurrent connection limit at the Endpoint |
| `acceptCount` | Queue of connections waiting to be accepted when the server reaches capacity or cannot accept fast enough |

An idle keep-alive connection does not continuously occupy a worker thread. However, when a Servlet processes a request synchronously, a worker thread is usually held until the method returns. If code performs blocking JDBC or HTTP calls, the thread stays occupied while waiting.

Increasing `maxThreads` is not a universal fix for bottlenecks. If the database or external service is already overloaded, increasing concurrency can increase waiting downstream requests and prolong latency.

## 13. Common concurrency errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Counter loses increments | Non-atomic `count++` on shared field | Use `AtomicLong` or synchronize the operation |
| Users see other users' data | User/request data stored in Servlet or Filter field | Move data to local variables or request attributes |
| Shopping cart drops items | Multiple requests mutate shared session object concurrently | Protect invariants in service or use thread-safe structures |
| Requests hang despite low CPU | Workers waiting on locks, JDBC pool, or HTTP client pool | Analyze thread dumps, locks, and pool metrics |
| Throughput drops sharply under load | Overly broad critical section or whole-Servlet `synchronized` | Narrow locks; use atomics or concurrent data structures |
| Deadlock | Multiple locks acquired in inconsistent order | Standardize lock ordering; reduce lock count |
| Request IDs get mixed up | `ThreadLocal`/MDC not cleaned up or shared field used | Use request-scoped context and `finally` cleanup |
| Heap grows after redeploy | Background threads, `ThreadLocal`, or static references pinning `WebappClassLoader` | Clean up threads/executors/listeners and references on undeploy |
| Bug only occurs with multiple Tomcat nodes | `synchronized`/Atomics used to protect cluster-wide shared data | Use database transactions, distributed locks, or an appropriate shared store |

## 14. Testing Servlets with concurrent requests

A Servlet may work correctly under sequential testing yet fail when multiple requests touch the same state concurrently. Both correctness and load behavior need testing.

### 14.1. Concurrency testing with ApacheBench

In a test environment, you can send 10,000 requests at concurrency 100:

~~~bash
ab -n 10000 -c 100 http://127.0.0.1:8080/counter
~~~

The command above generates concurrent load, though it does not verify counter accuracy by itself. If the endpoint has side effects, record the final state and compare it against the count of successful operations. Do not run heavy load benchmarks against production without proper planning and limits.

### 14.2. Testing race conditions

For a counter, send N concurrent requests and verify the final value increases by exactly N when no requests fail. For reservations, send more requests than available inventory and verify total reservations never exceed the allowed limit.

For sessions, send multiple concurrent requests sharing the same session cookie to test cart or state updates. For user data, send concurrent requests from multiple accounts and verify no response contains another account's data.

### 14.3. Using thread dumps when bugs only appear under load

When latency spikes or requests hang:

1. Capture multiple thread dumps a few seconds apart.
2. Look for worker threads in `BLOCKED`, `WAITING`, or prolonged `RUNNABLE` states.
3. Identify whether they are waiting on monitors, JDBC connections, HTTP pools, or I/O.
4. Correlate busy threads, queue size, connection pools, and downstream latency.
5. Check lock owners and JVM deadlock reports.

A single thread dump is only a point-in-time snapshot. Multiple dumps help distinguish normal waiting from stuck states.

## 15. Checklist for writing thread-safe Servlets

- Never store `HttpServletRequest`, `HttpServletResponse`, current user, or request data in instance or static fields.
- Use local variables for data belonging to a single method invocation.
- Prefer `final` fields and immutable objects for shared configuration.
- Use `AtomicLong`, concurrent collections, or properly scoped locks when mutable shared state is needed.
- Never rely on `volatile` to replace compound atomic operations like check-then-act or increments.
- Do not synchronize the entire `service()` method without a clear reason.
- Protect mutable objects in `HttpSession` and `ServletContext` according to actual invariants.
- Never share JDBC `Connection`/`Statement`/`ResultSet` objects across requests.
- Enforce pool limits and timeouts for database/HTTP clients.
- Clean up `ThreadLocal` and MDC inside `finally`.
- For `AsyncContext`, manage state per request and handle complete/timeout/error idempotently.
- Stop executors, schedulers, and background threads when the Servlet or Context is destroyed.
- Test concurrent requests and verify no cross-user data leakage.

## 16. Takeaways

Tomcat can use multiple worker threads to invoke `service()` concurrently on the same Servlet instance. Therefore, Servlets must follow the **one instance, many concurrent invocations** model: local variables and request/response objects belong to each call, while instance fields, static fields, `ServletContext` attributes, and objects in `HttpSession` may be shared.

Never place request state in shared fields. For state that must be shared, choose immutable objects, atomics, concurrent collections, locks, or storage-layer transactions depending on the invariant. At the same time, control database/HTTP pools, clean up `ThreadLocal` and background resources, and test concurrent requests. When issues only emerge under load, thread dumps alongside Connector and downstream metrics provide essential evidence to pinpoint the bottleneck.
