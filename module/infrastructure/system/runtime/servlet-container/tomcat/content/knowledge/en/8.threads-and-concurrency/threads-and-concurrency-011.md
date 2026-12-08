# Shared State, Thread Safety, and Race Conditions

Tomcat can process multiple requests concurrently using a pool of worker threads. A servlet is typically instantiated once per declaration in a web application, and multiple threads may invoke that same servlet simultaneously to serve different requests. Consequently, an instance variable or static variable can be accessed by multiple requests at the same time.

If an application stores mutable data in shared variables without proper coordination mechanisms, outcomes can depend on thread execution order. Bugs such as lost updates, reading inconsistent data, overwritten state, or non-deterministic behavior that cannot be reliably reproduced often stem from **race conditions**.

In a Tomcat environment, thread safety is the application's responsibility. The container manages threads and Servlet lifecycles, yet it does not automatically make business objects, collections, session attributes, or application libraries safe for concurrent access.

## 1. Why Does a Tomcat Application Need Thread Safety?

### 1.1. One Servlet Can Serve Multiple Requests Simultaneously

In the standard Servlet model, the container creates a servlet instance per declaration and invokes request-handling methods on that instance. Multiple requests can enter the same instance from different worker threads.

For example, two users concurrently call:

~~~http
GET /shop/orders/1001
GET /shop/orders/1002
~~~

Tomcat may process the two requests on two separate threads, yet both pass through the same `OrderServlet` instance.

~~~mermaid
flowchart TB
    R1["Request A<br/>GET /orders/1001"] --> T1["Worker Thread 1"]
    R2["Request B<br/>GET /orders/1002"] --> T2["Worker Thread 2"]
    T1 --> S["Single OrderServlet instance"]
    T2 --> S
    S --> Service["OrderService"]
    Service --> DB["Database"]
~~~

This implies:

- Local variables residing on each method invocation's stack normally belong solely to that request/thread.
- Servlet instance fields can be accessed concurrently by multiple requests.
- Static variables can be accessed by all instances within the same classloader.
- Objects shared via application context, singleton services, caches, or sessions can be accessed by multiple threads.
- Data in the database can be updated concurrently by multiple requests, multiple Tomcat instances, or other processes.

Never assume each request gets its own separate servlet instance.

### 1.2. Servlets and Filters Do Not Automatically Serialize Requests

Tomcat does not lock a servlet by default so that only one request runs at a time. When a servlet receives concurrent requests, calls into its handler methods can interleave.

Filters can also be used by multiple requests concurrently. Therefore, mutable variables stored in Filter fields require the same scrutiny as Servlet fields.

Lifecycle callbacks like `init` and `destroy` follow specific invocation rules, yet that does not make the entire object thread-safe while serving requests.

### 1.3. Thread Pools Make Bugs Harder to Spot

Tomcat's worker threads are reused. One thread might process User A's request and then immediately process User B's request. If an application stores request data in a field or `ThreadLocal` without clearing it on time, data can leak into the subsequent request.

Concurrency bugs are also hard to reproduce because they depend on:

- OS thread scheduler execution order.
- Concurrent request volume.
- Response times of databases or external services.
- CPU and I/O load.
- Timing of GC, context switches, or timeouts.
- How clients retry requests.

An application may work fine locally with one user yet fail in production under hundreds of concurrent requests.

## 2. Identifying the Scope of State

Before choosing `synchronized`, locks, or concurrent collections, determine which object owns the data and who can access it.

| State Scope | Example | Sharing Potential |
|---|---|---|
| Local variable | Variable declared inside `doGet` or service method | Usually belongs to a single method invocation |
| Request | Request attributes, parsed data for one request | Bound to one request; take care with async or dispatch |
| Session | Shopping cart, user preferences, login state | Can be accessed concurrently by multiple requests of the same session |
| ServletContext/application | Caches, registries, runtime configuration | Can be accessed by multiple threads and requests simultaneously |
| Servlet/Filter instance | Servlet or filter fields | Can be accessed concurrently by multiple requests |
| Static | Static mutable map or counter | Shared across instances in the same classloader |
| Database | Balances, order statuses, inventory | Can be updated concurrently by multiple threads, instances, or services |

### 2.1. Local Variables Are Usually Safer

Example:

~~~java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response
) throws IOException {
    String orderId = request.getParameter("id");
    Order order = orderService.findById(orderId);

    response.setContentType("application/json");
    response.getWriter().write(toJson(order));
}
~~~

`orderId` and `order` are declared inside `doGet`. Provided they are not published into a shared object, each invocation gets its own local variable copies.

However, a local variable does not guarantee the referenced object itself is thread-safe. If `orderService` returns a shared cached mutable object, multiple threads can still mutate that object simultaneously.

### 2.2. Mutable Fields in Servlets Require Caution

Unsafe example:

~~~java
public class OrderServlet extends HttpServlet {
    private String currentUser;
    private int requestCount;

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        currentUser = request.getUserPrincipal().getName(); // Assume request is authenticated.
        requestCount++;

        response.getWriter().write(currentUser);
    }
}
~~~

Two requests can interleave writes to `currentUser`. Request A may read the value just overwritten by Request B. `requestCount` can also suffer lost updates.

Immutable fields safely initialized and read-only afterward are generally suitable for storing dependencies or configuration. Mutable fields require clear ownership and synchronization mechanisms.

## 3. Race Conditions and Lost Updates

### 3.1. What Is a Race Condition?

A race condition occurs when a program's outcome depends on the relative ordering or timing of threads accessing shared state without proper coordination.

A classic example is incrementing a counter:

~~~java
private int count = 0;

public void increment() {
    count++;
}
~~~

Many people assume `count++` is an atomic operation. In reality, the increment can be broken down into three steps:

1. Read current value.
2. Add one.
3. Write new value.

Two threads can read the same value and both write the same result.

### 3.2. Illustrating Lost Update

Suppose `count` starts at 10:

~~~mermaid
sequenceDiagram
    participant A as Thread A
    participant M as Shared count
    participant B as Thread B

    A->>M: Read count = 10
    B->>M: Read count = 10
    A->>A: Compute 10 + 1 = 11
    B->>B: Compute 10 + 1 = 11
    A->>M: Write count = 11
    B->>M: Write count = 11
    Note over M: Result = 11, expected = 12
~~~

One increment was lost. As request volume grows, discrepancies appear erratically and are difficult to catch with sequential testing.

### 3.3. Fixing with `AtomicLong`

For an independent counter, `AtomicLong` can be used:

~~~java
public class RequestMetrics {
    private final AtomicLong requestCount = new AtomicLong();

    public long recordRequest() {
        return requestCount.incrementAndGet();
    }

    public long getRequestCount() {
        return requestCount.get();
    }
}
~~~

`incrementAndGet` performs an atomic update. Multiple threads can invoke it concurrently without lost updates on single increments.

If the counter is solely for high-frequency metrics updates, `LongAdder` can reduce contention:

~~~java
private final LongAdder requestCount = new LongAdder();

public void recordRequest() {
    requestCount.increment();
}

public long getRequestCount() {
    return requestCount.sum();
}
~~~

`LongAdder` fits aggregate statistics with frequent updates. Calling `sum` during concurrent updates is not a strictly atomic point-in-time snapshot; do not use it as a transaction sequence generator or business decision source requiring point-in-time exactness.

## 4. Core Concepts of the Java Memory Model

To handle concurrency correctly, distinguish three properties.

### 4.1. Atomicity

An atomic operation is observed as an indivisible unit not interleaved by other operations per the mechanism's guarantees.

Examples:

- Reading/writing a single `int` variable is atomic at the variable-access level.
- `count++` is not atomic.
- `AtomicInteger.incrementAndGet()` is an atomic operation.
- A sequence of reading, checking, and writing across multiple variables does not automatically become atomic.

### 4.2. Visibility

One thread writing data does not guarantee another thread sees the new value without a proper synchronization relationship.

Example:

~~~java
private boolean running = true;

public void stop() {
    running = false;
}

public void runLoop() {
    while (running) {
        doWork();
    }
}
~~~

If two threads access `running` without synchronization, the looping thread has no visibility guarantee to observe the change as the application expects.

`volatile` can be used for a simple state flag:

~~~java
private volatile boolean running = true;
~~~

`volatile` guarantees visibility and ordering rules for reads/writes of that variable under the Java Memory Model. However, `volatile` does not make compound operations like check-then-increment atomic.

### 4.3. Ordering

Compilers and CPUs can optimize or reorder certain operations provided they obey the Java Memory Model. When threads coordinate via `synchronized`, `volatile`, `Lock`, or standard concurrency utilities, they establish the necessary *happens-before* relationships.

For example, unlocking a monitor happens-before the next lock acquisition on that same monitor. Writing to a `volatile` field happens-before a subsequent read of that `volatile` field observing that write.

Without synchronization relationships, never rely on incidental execution orders observed in a single test run.

## 5. Choosing the Right Synchronization Mechanism

| Mechanism | Use When | Notes |
|---|---|---|
| Immutable object | Data does not change after creation | Often the simplest choice for configuration and shared data |
| Local variable / confinement | Each request owns its own copy of data | Avoids sharing mutable state |
| `synchronized` | Need to guard a critical section or invariant | Locks monitor; keep critical sections short |
| `volatile` | Need visibility for a single simple state | Does not protect compound operations |
| `AtomicInteger`/`AtomicLong` | Atomic updates to a single value | Does not automatically guard multi-field invariants |
| `ConcurrentHashMap` | Multiple threads access a map concurrently | Multi-step sequences require atomic map APIs or extra locking |
| `ReentrantLock` | Need features like `tryLock` or interruptible locking | Must unlock in `finally` |
| `ReadWriteLock` | Many reads, few writes, and proven beneficial by measurement | Lock overhead can outweigh gains |
| Database transaction | Business state updated by multiple requests/instances | Requires appropriate isolation, constraints, or optimistic locking |

### 5.1. `synchronized` Protecting a Critical Section

Counter example:

~~~java
public class SafeCounter {
    private int count;

    public synchronized int incrementAndGet() {
        return ++count;
    }

    public synchronized int get() {
        return count;
    }
}
~~~

Both methods lock on the instance's monitor. As long as all reads and writes to `count` follow the same locking protocol, state is protected.

Synchronizing only writes while reading unsynchronized without `volatile` can still fail to guarantee proper visibility.

### 5.2. Locking on a Private Object

Avoid `synchronized(this)` if external code can access the object and acquire its monitor unexpectedly.

Use a private lock object:

~~~java
public class InventoryCache {
    private final Object lock = new Object();
    private int available = 100;

    public boolean reserveOne() {
        synchronized (lock) {
            if (available <= 0) {
                return false;
            }
            available--;
            return true;
        }
    }
}
~~~

The critical section contains only the state check and update. Never hold locks while calling databases, HTTP services, or performing slow I/O, as other threads will be blocked waiting.

### 5.3. `ReentrantLock`

When `tryLock` or interruptible lock acquisition is needed, use `ReentrantLock`:

~~~java
public class ProtectedState {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    public int increment() {
        lock.lock();
        try {
            return ++value;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Always place `unlock` in `finally`. Forgetting to unlock on an exception path can block other threads indefinitely.

### 5.4. Do Not Lock Too Broadly

The following snippet holds a lock while calling an external service:

~~~java
synchronized (lock) {
    RemoteResult result = remoteClient.fetch();
    cache.put(result.id(), result);
}
~~~

If `remoteClient.fetch()` takes several seconds, every thread needing that lock must wait. This drives up request latency and holds worker threads longer.

A better design separates I/O from the critical section, then uses atomic updates or re-checks state when inserting results into the cache. Exact strategy depends on the invariant being protected; moving I/O outside is not always possible while preserving identical semantics.

## 6. Concurrent Collections and Multi-Step Operations

### 6.1. `ConcurrentHashMap`

When multiple threads read and write a map, `ConcurrentHashMap` is usually preferable to a standard `HashMap`.

Example:

~~~java
private final ConcurrentMap<String, OrderStatus> statusByOrder =
        new ConcurrentHashMap<>();

public void updateStatus(String orderId, OrderStatus status) {
    statusByOrder.put(orderId, status);
}
~~~

`ConcurrentHashMap` protects individual map operations per its contract. However, chaining multiple calls sequentially does not automatically form a transaction.

Unsafe check-then-act example:

~~~java
if (!statusByOrder.containsKey(orderId)) {
    statusByOrder.put(orderId, OrderStatus.NEW);
}
~~~

Two threads can both see the key missing and both execute the write branch.

Use `putIfAbsent`:

~~~java
statusByOrder.putIfAbsent(orderId, OrderStatus.NEW);
~~~

Or `computeIfAbsent` when a value needs to be created once per key within the map's synchronization scope:

~~~java
OrderCache cache = caches.computeIfAbsent(
        customerId,
        id -> new OrderCache(id)
);
~~~

Keep the mapping function short; avoid calling remote services or doing slow I/O inside map callbacks.

### 6.2. Synchronized Collections

`Collections.synchronizedMap` or `synchronizedList` wraps a collection with synchronization for each individual method call. When iterating over the collection, however, lock according to the API's instructions to guard the entire iteration.

Example:

~~~java
Map<String, String> values =
        Collections.synchronizedMap(new HashMap<>());

synchronized (values) {
    for (Map.Entry<String, String> entry : values.entrySet()) {
        process(entry);
    }
}
~~~

Do not assume a synchronized collection automatically protects broader business invariants outside that collection.

### 6.3. Immutable Snapshots

If many threads read configuration while it updates occasionally, create an immutable object and swap the reference safely.

~~~java
public final class AppSettings {
    private final int pageSize;
    private final boolean featureEnabled;

    public AppSettings(int pageSize, boolean featureEnabled) {
        this.pageSize = pageSize;
        this.featureEnabled = featureEnabled;
    }

    public int getPageSize() {
        return pageSize;
    }

    public boolean isFeatureEnabled() {
        return featureEnabled;
    }
}

public class SettingsHolder {
    private final AtomicReference<AppSettings> current =
            new AtomicReference<>(new AppSettings(50, false));

    public AppSettings get() {
        return current.get();
    }

    public void update(AppSettings next) {
        current.set(next);
    }
}
~~~

Each request reads a consistent snapshot. There is no need to lock individual fields while reading because the published object is immutable.

## 7. Thread Safety of `HttpSession`

### 7.1. One Session Can Have Multiple Concurrent Requests

A session belongs to a user, which does not mean only one request runs at a time. Browsers can fire multiple AJAX requests, load resources in parallel, or the user may open multiple tabs.

Example:

~~~text
Session S-100
  Request A: update shopping cart
  Request B: change item quantity
  Request C: view total amount
~~~

All three requests may access session attributes simultaneously. The container manages the session structure and its API operations per the Servlet contract, yet objects placed inside the session by the application are not automatically thread-safe.

### 7.2. Mutable Objects in Session Can Race

Example:

~~~java
Cart cart = (Cart) session.getAttribute("cart");
cart.add(product);
~~~

If `Cart` uses a regular `ArrayList` and two requests invoke `add` simultaneously, data can be corrupted or the collection can enter an inconsistent state.

Even if `session.setAttribute` and `getAttribute` are protected by the container at the attribute-map level, that does not protect operations performed on the `Cart` object after retrieval.

### 7.3. Protecting State Inside `Cart`

One approach is encapsulating state and synchronizing related operations:

~~~java
public class Cart {
    private final List<CartItem> items = new ArrayList<>();

    public synchronized void add(CartItem item) {
        items.add(item);
    }

    public synchronized List<CartItem> snapshot() {
        return Collections.unmodifiableList(new ArrayList<>(items));
    }

    public synchronized int itemCount() {
        return items.size();
    }
}
~~~

If business logic needs to update multiple fields together, guard the entire invariant in a single critical section or use immutable objects instead.

Do not return the internal mutable collection directly to callers because callers could bypass synchronization.

The snapshot above is a shallow copy: if `CartItem` is also mutable, make `CartItem` immutable or create safe copies of each element before returning.

### 7.4. Avoid Locking the Session Too Long

You can use `synchronized(session)` to protect a brief operation spanning multiple session attributes, yet do not hold the lock while calling a database, sending emails, or calling HTTP services.

If Request A holds the session lock waiting on an external service, Request B from the same user can be blocked. Keep critical sections short and consider moving long-running work to services with their own concurrency controls.

### 7.5. Session Replication Does Not Replace Thread Safety

In a cluster, Tomcat can use session persistence or replication depending on configuration. Those mechanisms deal with saving/transferring state across instances. They do not resolve race conditions between two requests concurrently accessing a session on a single instance.

If the application requires serializable sessions, objects stored in the session must also satisfy the serialization requirements of the configured setup. Important business state should be stored in a database or shared store with proper transactions and concurrency control rather than relying solely on the session.

## 8. Request Scope and Application Scope

### 8.1. Request Attributes

Request attributes suit data that only needs to live for a single request:

~~~java
request.setAttribute("orderSummary", summary);
request.getRequestDispatcher("/WEB-INF/views/order.jsp")
        .forward(request, response);
~~~

Request attributes are not shared state across all requests. However, if the application uses async or passes a request across multiple threads, follow Servlet API rules and avoid multiple threads concurrently mutating the same attribute object.

### 8.2. `ServletContext` Attributes

`ServletContext` attributes are often used for application-wide caches or registries:

~~~java
servletContext.setAttribute("catalogCache", catalogCache);
~~~

Objects placed here can be accessed by multiple servlets, filters, and requests. If `catalogCache` is mutable, the object itself must enforce thread safety.

Calling `setAttribute` does not automatically turn an object into an immutable or concurrent collection. Decide ownership, update mechanics, and safe publication of new objects.

### 8.3. Static Fields and Classloaders

Static fields are shared among instances of a class within the same classloader. A web application typically has its own classloader, so static fields in application classes are normally shared within that application's classloader scope.

However, libraries loaded by a shared classloader can hold static state accessed by multiple applications. Avoid using mutable static state to share data across Tomcat applications unless lifecycle, synchronization, and isolation are explicitly designed.

Static caches must also be cleared properly when the Context stops to avoid retaining references to the old classloader after redeploy.

## 9. `ThreadLocal` and Tomcat's Thread Pool

### 9.1. What Is `ThreadLocal` Used For?

`ThreadLocal` provides a separate value per thread. It can be helpful for attaching information along a synchronous call stack, such as a correlation ID or logging context.

Example:

~~~java
public final class RequestContext {
    private static final ThreadLocal<String> REQUEST_ID =
            new ThreadLocal<>();

    public static void setRequestId(String id) {
        REQUEST_ID.set(id);
    }

    public static String getRequestId() {
        return REQUEST_ID.get();
    }

    public static void clear() {
        REQUEST_ID.remove();
    }
}
~~~

### 9.2. Why Must You Call `remove`?

Tomcat reuses worker threads. If Request A sets a request ID in `ThreadLocal` without removing it, Request B running on the same thread may mistakenly read stale data.

A Filter can set and clear the context inside `finally`:

~~~java
public class RequestContextFilter implements Filter {
    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {
        String requestId = readOrCreateRequestId(request);
        RequestContext.setRequestId(requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            RequestContext.clear();
        }
    }
}
~~~

Despite `ThreadLocal`'s special reference handling, failing to call `remove` can still cause logical data leaks and retain objects longer than intended in the thread pool.

### 9.3. `ThreadLocal` Is Not a Universal Request Context

Async Servlets can resume processing on another thread. `ThreadLocal` does not automatically propagate to new threads or async callbacks. If context needs to cross executors, explicitly capture the required data and pass it along, or use framework-supported context propagation.

Do not store request/response objects or sensitive data in `ThreadLocal` long-term. Always clarify who sets, who reads, and who clears the value.

## 10. Race Conditions at the Business and Database Layers

Java synchronization only guards state within a single JVM and the locked object. It does not protect data across multiple Tomcat instances.

### 10.1. Inventory Example

Suppose 1 item remains in inventory. Two requests both read `quantity = 1` and both decide to allow placing the order. If each updates independently, the system can oversell inventory.

~~~text
Request A reads stock = 1
Request B reads stock = 1
Request A checks enough stock
Request B checks enough stock
Request A subtracts 1
Request B subtracts 1
~~~

If the two requests run on two different Tomcat instances, `synchronized` in Java cannot coordinate between them.

### 10.2. Using Transactions and Conditional Updates

An atomic SQL update can be used:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = ?
  AND quantity > 0;
~~~

Then inspect the updated row count:

- One row: reservation succeeded.
- Zero rows: out of stock or product does not exist.

Database transactions and constraints are the appropriate place to enforce inventory invariants across multiple instances.

### 10.3. Optimistic Locking

For data updated via an ORM, a version field can be used:

~~~java
@Entity
public class Inventory {
    @Id
    private Long productId;

    private int quantity;

    @Version
    private long version;
}
~~~

The ORM uses `version` to detect competing updates. If another transaction updated first, the current transaction throws an optimistic locking exception and must retry or return an appropriate business error.

### 10.4. Idempotency and Retries

Clients or proxies may retry on timeouts even when the server has already completed part of the work. Order creation or payment requests need idempotency keys or duplicate-processing protection.

Thread safety does not solve duplicate requests at the business layer. Combine:

- Transactions.
- Unique constraints.
- Idempotency keys.
- Appropriate optimistic or pessimistic locking.
- Bounded retries with backoff.
- Recording processing state for recovery.

## 11. Singleton Services and Dependency Injection

In many Java applications, service beans are configured as singletons, such as Spring singleton scope. A single service instance can be invoked concurrently by many requests.

Singleton does not mean thread-safe.

Stateless service example:

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;

    public OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    public Order findOrder(String id) {
        return repository.findById(id)
                .orElseThrow(() -> new NoSuchElementException("Order not found"));
    }
}
~~~

This service holds only stable dependencies and uses local variables per call. This structure is generally much easier to keep thread-safe.

Conversely, a service holding a mutable field for request data:

~~~java
@Service
public class UnsafeOrderService {
    private String currentOrderId;

    public Order load(String orderId) {
        currentOrderId = orderId;
        return find(currentOrderId);
    }
}
~~~

Two requests can overwrite each other's `currentOrderId`.

Design principles:

- Prefer stateless services.
- Use `final` for unchanging dependencies.
- Never store users, requests, entities being processed, or temporary data in singleton fields.
- If a shared cache is needed, pick concurrent data structures or cache libraries with explicit concurrency contracts.
- Transaction boundaries must be defined at the proper business layer.

## 12. Async Servlets and Shared Data

When a Servlet calls `startAsync()`, the request can stay alive after the initial thread returns to the pool. Callbacks or background tasks can execute on different threads.

This adds requirements:

- Do not assume `ThreadLocal` from the request thread is present on the async thread.
- Do not share mutable objects between callbacks and request threads without synchronization.
- Do not write to the response concurrently from multiple threads.
- Follow the `AsyncContext` lifecycle and `complete`/`dispatch` rules.
- Ensure required data is captured before the request thread finishes.

For instance, if an async callback and a worker both update a `result` object, that object must be immutable or coordinated. Belonging to the same request does not imply sequential execution.

## 13. Deadlocks and Contention

### 13.1. Deadlocks

Deadlocks occur when threads acquire locks in conflicting orders.

Example:

~~~text
Thread A:
  holds Lock 1
  waits for Lock 2

Thread B:
  holds Lock 2
  waits for Lock 1
~~~

Neither thread can proceed.

Ways to reduce risk:

- Establish a consistent global lock acquisition order and follow it everywhere.
- Keep critical sections short.
- Avoid invoking external code while holding locks.
- Use `tryLock` with a timeout where appropriate.
- Never lock on objects accessible to uncontrolled code.

### 13.2. Lock Contention

Even without deadlocks, a shared lock can force many worker threads to queue up. CPU may stay low while request latency climbs as threads wait for the lock.

Inspect thread dumps to identify `BLOCKED` or `WAITING` threads, pinpoint the contended monitor/lock, and locate the bottlenecking critical section.

### 13.3. Do Not Fix Races by Locking an Entire Servlet

Locking an entire `doGet` or `service` method serializes requests on that servlet. This may hide race conditions, yet it destroys concurrent throughput and creates thread queues.

Lock only the smallest scope necessary to protect invariants. If state belongs to individual requests, move it to local/request scope instead of locking the entire servlet.

## 14. Concurrency Testing

Sequential testing cannot reliably uncover race conditions. You need multiple threads operating concurrently on shared state.

Example testing a counter with `CountDownLatch`:

~~~java
@Test
void atomicCounterKeepsAllIncrements() throws Exception {
    int workers = 20;
    int incrementsPerWorker = 5_000;

    AtomicLong counter = new AtomicLong();
    ExecutorService pool = Executors.newFixedThreadPool(workers);
    CountDownLatch ready = new CountDownLatch(workers);
    CountDownLatch start = new CountDownLatch(1);
    CountDownLatch done = new CountDownLatch(workers);

    for (int i = 0; i < workers; i++) {
        pool.submit(() -> {
            ready.countDown();
            try {
                start.await();
                for (int j = 0; j < incrementsPerWorker; j++) {
                    counter.incrementAndGet();
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            } finally {
                done.countDown();
            }
        });
    }

    ready.await();
    start.countDown();
    done.await();
    pool.shutdown();

    assertEquals(
        (long) workers * incrementsPerWorker,
        counter.get()
    );
}
~~~

Latches help workers start at nearly the same instant to heighten contention. In real tests, include timeouts on `await`, handle exceptions from `Future`, and shut down the executor in `finally` to prevent hanging tests.

### 14.1. Types of Tests Needed

- Unit tests for state-managing classes.
- Stress tests with many concurrent requests.
- Integration tests via embedded Tomcat or an equivalent test environment.
- Tests sending multiple parallel requests on the same session.
- Tests with multiple instances updating the same database records.
- Tests for retries and idempotency.
- Tests for async callbacks and lifecycle.
- Specialized tools like `jcstress` for subtle Java Memory Model cases.

One passing stress test does not prove code is completely thread-safe. Combine invariant reviews, concurrency API checks, and ownership design.

## 15. Observing Concurrency in Production Tomcat

When bugs appear only under high load, gather evidence across multiple layers:

| Tool / Data | What to Observe |
|---|---|
| Thread dumps | `BLOCKED`, `WAITING`, deadlocks, lock holders, and stack traces |
| JMX Connector/Executor | Busy threads, current threads, queues, and pool limits |
| JFR | Lock contention, thread parking, CPU hot paths, and allocations |
| Application metrics | Request latency, error rate, retries, concurrent operation counts |
| Database metrics | Lock waits, deadlocks, transaction durations, connection pools |
| Distributed tracing | Time spent per dependency and duplicate requests |
| Correlation ID | Stitch logs of the same request across Filters, services, and downstream |

Common signs:

- High CPU and low throughput: possibly contention, spinning, or repeated computation.
- Low CPU yet high latency: possibly lock waits, database, network, or thread pool queuing.
- Full thread pool: requests wait even though the app has not exhausted CPU.
- Database deadlocks: check row update ordering and transactions.
- Duplicate business outcomes or lost updates: check race conditions, retries, and transaction boundaries.

Never log full session objects or sensitive data solely to investigate concurrency. Record request IDs, authorized entity keys, timestamps, states, and necessary metrics.

## 16. Thread-Safe Design Checklist for Tomcat Applications

Before deploying a component to production, answer:

1. Is this object created once or created per request?
2. Who can access it: one thread, multiple requests, multiple sessions, or multiple instances?
3. Is state mutable? If so, who owns it and who may update it?
4. Can state be made immutable or moved to local/request scope?
5. If sharing is necessary, which invariants must be protected?
6. Which `synchronized`, atomic, concurrent collection, or database transaction mechanism is used?
7. Are multi-step operations protected as an atomic unit?
8. Are network, database, or I/O calls made while holding locks?
9. Are `ThreadLocal`s removed in `finally`?
10. Do async callbacks run on different threads and share mutable state?
11. Could retries produce duplicate operations?
12. Are there concurrency tests, metrics, and a way to capture thread dumps during incidents?

## 17. Key Takeaways

In Tomcat, multiple requests can pass through the same servlet or Filter instance simultaneously. Therefore, all mutable state shared across requests must have an explicit thread-safety strategy.

- Prefer local state, request scope, and immutable objects.
- Never place request-specific data in mutable fields of Servlets or singleton services.
- Use Atomic classes for single-value operations; use locks/transactions for multi-step invariants.
- `ConcurrentHashMap` protects map operations but does not automatically make broader business logic atomic.
- `HttpSession` can be accessed by multiple concurrent requests; objects stored in the session must protect themselves.
- `ThreadLocal` must be cleaned up because Tomcat reuses worker threads.
- `synchronized` in one JVM does not protect data across multiple Tomcat instances; use transactions and concurrency controls at the database or shared store.
- Async processing can shift work to other threads; manage data sharing and context propagation explicitly.

Thread safety starts with identifying who owns state, who can mutate it, and which invariants must always hold. Once these are cleanly designed, choosing synchronization mechanisms becomes straightforward and the Tomcat application can serve concurrent requests while keeping results consistent.
