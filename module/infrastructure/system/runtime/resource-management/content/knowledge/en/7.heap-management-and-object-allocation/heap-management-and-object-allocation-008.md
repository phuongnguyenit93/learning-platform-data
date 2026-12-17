# Managing data lifecycles by request and session

## 1. Why choose the right data lifetime scope?

A web application handles many requests across a user's lifecycle. Each request creates temporary data such as input parameters, intermediate objects, query results, and responses. Some data must persist across multiple requests, such as display language, UI preferences, shopping carts, or multi-step workflow state. These two groups have different lifetimes and must be managed in different scopes.

Storing data needed for a single request inside a session can keep objects on the heap far longer than necessary. Putting data needed across a session into request scope forces the application to re-query or recompute it on every request. Choosing the wrong scope can cause heap growth, increased allocations, stale data, race conditions, and consistency bugs between requests.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, heap and object allocation management must align with business lifecycles. This lesson focuses on partitioning data across:

- **Request scope:** data needed only for processing a single request.
- **Session scope:** data that must persist across multiple requests within a user or business session.
- **Application scope:** data shared across many users for the application's entire lifetime, such as immutable configuration or bounded caches.

The primary focus is request and session scopes. Application scope is included to clarify boundaries: data needed repeatedly does not automatically belong in a session; it may belong in a shared cache or persistent data store.

## 2. Distinguishing request scope and session scope

### 2.1. Request scope

Request scope begins when the server receives a request and ends when request processing finishes. Data appropriate for this scope includes:

- Request parameters, headers, and metadata.
- DTOs parsed from the payload.
- Authorization check results for the current request.
- Intermediate objects for validation, mapping, and serialization.
- Query results used solely to build the current response.
- Correlation IDs, trace contexts, and request diagnostic details.

When a request ends, request-only objects should have no live references from long-lived components. They then become eligible for garbage collection; GC reclaims them at an appropriate time, not necessarily the instant the response is sent.

Request scope bounds object retention duration. It also reduces mutable state sharing across requests and makes code easier to test.

### 2.2. Session scope

Session scope persists across multiple requests associated with the same session. In web applications, sessions are typically identified via session cookies or tokens; the server uses that identifier to look up the corresponding session state.

Data suitable for a session includes:

- User-selected language or UI preferences.
- A small shopping cart not yet saved as an order.
- State of a multi-step flow spanning multiple pages.
- Temporary selections the user needs while the session stays active.

A session is not a store for all user data. Profiles, orders, permissions, and durable business data generally belong in a database or dedicated store. A session may hold IDs or a small snapshot to cut lookups, while source-of-truth data remains managed by the authoritative store.

### 2.3. Comparing lifecycles

| Criterion | Request scope | Session scope |
|---|---|---|
| Starts | When the server begins handling a request | When creating a session or initializing session state |
| Ends | When the request completes or is canceled | Upon expiration, logout, invalidation, or revocation |
| Access scope | One request execution | Multiple requests in the same session |
| Retention time | Usually short | Can span minutes or hours |
| Sharing | Should not share mutable state across requests | May be accessed concurrently by multiple requests |
| Main risks | Retaining objects post-request or async tasks extending lifetime | Session bloat, stale data, races, and memory retention |
| Suitable storage | Stack, request context, and temporary heap objects | Session store with TTL, size bounds, and synchronization |

A practical rule is to keep data in the shortest scope that satisfies business requirements. Move data to session scope only when there is a clear reason subsequent requests need it.

## 3. Request-scoped data lifecycle

A request typically moves through these stages:

    Receive request
        |
        v
    Create request context and parse input
        |
        v
    Validate / authorize
        |
        v
    Query and execute business logic
        |
        v
    Build response
        |
        v
    Complete request
        |
        v
    Drop references to temporary data

Throughout this flow, objects can be created on the heap. Some local variables live in stack frames, while the objects they reference are usually heap-allocated. When a stack frame exits, local references disappear; however, an object can be reclaimed only when no other reachable reference paths remain.

### 3.1. Creating temporary data within a request

Example of a product search endpoint:

    SearchResponse search(SearchRequest request) {
        SearchCriteria criteria = validateAndBuildCriteria(request);
        List<Product> products = repository.search(criteria);
        return mapper.toResponse(products);
    }

SearchCriteria and the result list are needed only for the current request if no component retains them. When the method finishes and the objects become unreachable, GC can reclaim them.

This is normal heap usage. Heavy allocation does not automatically mean a memory leak. Distinguish high allocation rate from high retained heap:

- High allocation rate: the application creates many objects per unit time; GC can reclaim them quickly if lifetimes are short.
- High retained heap: objects stay reachable and continue occupying memory after requests complete.

An application can have a high allocation rate with a stable post-GC heap. Conversely, just a few large objects held in a session or cache can push retained heap upward.

### 3.2. Request completion does not automatically free all objects

A request object can stay alive after the response is sent if references remain from:

- Static fields or singleton services.
- Shared caches or collections.
- Uncleaned ThreadLocals.
- Incomplete callbacks or Futures.
- Background tasks that captured the request object.
- Listeners, event buses, or schedulers holding closures.
- Log buffers or async queues storing payloads.

For example, a background task captures the entire request:

    executor.submit(() -> processLater(request));

If the request contains a large payload or complex object graph, those objects can live until the task finishes. If the queue builds a backlog, lifetimes can stretch substantially.

Usually, it is better to extract required data into a small immutable command and enqueue the command:

    ProcessCommand command = new ProcessCommand(
        request.orderId(),
        request.actorId()
    );

    executor.submit(() -> processLater(command));

The command holds only fields needed for background work. If the task requires large data, store the payload in object storage or a database and pass the ID instead of keeping the whole graph on the heap.

### 3.3. Async tasks and request context

In asynchronous processing, request scope can end before child tasks finish. Clarify which data is allowed to outlive the request.

Do not pass the entire request context into background tasks if it contains:

- Framework-managed request/response objects.
- Servlet streams or sockets closed when the request ends.
- Short-lived security contexts.
- ThreadLocals valid only on the original thread.
- Large DTOs unnecessary for the background work.

Create a dedicated task context containing correlation IDs, actor IDs, or deadlines converted per contract. If the task needs permissions or sensitive data, define how authorization and validity are re-checked.

### 3.4. Request timeouts and cancellation

When a request times out or a client disconnects, background tasks may keep running. The server stopping waiting for a response does not automatically cancel child work.

If business logic requires stopping, propagate cancellation signals to subtasks and close resources owned by the task. If work must continue after client disconnect, decouple it into a background job with its own ID and state rather than relying on an expired request object.

## 4. Session-scoped data lifecycle

A session starts when the server creates session state and ends when the session expires or is invalidated. Unlike request scope, session state may be accessed by multiple requests in the same session and live much longer.

### 4.1. Which data should live in a session?

A session should hold small data needed for continuity across requests. For example:

    session.setAttribute("locale", "vi");
    session.setAttribute("cartId", cartId);
    session.setAttribute("checkoutStep", "ADDRESS");

These values are small and describe current state. For large carts, store item details in a database or cart store and keep `cartId` in the session. For checkout flows, the session may store `processId` or the current step; transaction data and payment state belong in durable business systems with proper access control.

### 4.2. Avoid storing entire large object graphs

An object stored in a session can retain the entire object graph it references. For example:

    session.setAttribute("user", fullUserEntity);

If `fullUserEntity` holds order lists, permissions, profiles, images, lazy-loaded relationships, or internal caches, the entire graph can stay on the heap for the session's lifetime.

A leaner design:

    session.setAttribute("userId", userId);
    session.setAttribute("displayName", displayName);
    session.setAttribute("locale", locale);

Detailed data is queried when needed and can be cached at an appropriate layer. Sessions should hold small, infrequently changing values needed across requests.

### 4.3. Do not store runtime resources in sessions

Do not place resources with their own lifecycles into a session, such as:

- JDBC connections or transactions.
- FileInputStream, OutputStream, or sockets.
- Threads, ExecutorServices, or running Futures.
- Direct buffers or pooled buffers.
- Locks, monitors, or non-serializable objects.
- Framework request/response objects.

These resources must be closed or managed by dedicated owners. Placing them in a session can hold them across requests, prevent release during session replication or serialization, and break when a session moves to another node.

Sessions should store state-describing data, never handles to open OS or runtime resources.

## 5. Session memory budget: session count times state size

Session scope lasts longer, so total memory depends on active session count and per-session data size.

An estimation model:

    Session heap usage
      ≈ active sessions
        × average retained size per session
        + map, key, object, and reference overhead

For example, with 40,000 active sessions each retaining an average of 12 KB of data, logical payloads alone reach about 480 MB. Actual usage rises further due to object headers, collections, String representations, alignment, references, and session manager structures.

This is a budgeting estimate, not an exact heap measurement. Measure retained size using heap dumps or profilers.

### 5.1. Session counts can spike suddenly

Sessions typically grow with concurrent users, yet can also spike due to:

- Sessions being created even for unauthenticated requests.
- Bots or automated clients generating many sessions.
- Overly long TTLs.
- Sessions not invalidated on logout.
- Cleanup/eviction failing or falling behind.
- Sticky sessions keeping state longer on individual nodes.
- Session replication multiplying memory across nodes.

Not all sessions are the same size or continuously active. Track active, idle, and expired session counts, total retained size, and session creation/destruction rates.

### 5.2. Bounding session size

Limits can be enforced at multiple levels:

- Limit the number of attributes per session.
- Limit individual attribute or payload sizes.
- Limit total session size.
- Limit sessions per user or tenant.
- Limit concurrent sessions per node.
- Limit total lifetime and idle duration.

When a session exceeds limits, the application needs explicit behavior: reject new data, offload large data to a separate store, or drop regenerable data. Never silently truncate an object graph in a way that corrupts business state.

### 5.3. TTL and idle expiration

Sessions usually have an idle timeout: if no requests arrive within a period, the session is deemed expired. Some systems also have an absolute lifetime capping total continuous existence regardless of activity.

These two expirations serve different purposes:

- Idle timeout frees sessions no longer in use.
- Absolute lifetime limits how long a single session can exist continuously.

When a session expires, remove state from the store and drop references. With distributed session stores, TTLs must be enforced where data lives; marking expiration on one node alone may fail to reclaim data on other nodes.

## 6. Session expiration, logout, and cleanup

### 6.1. Automatic expiration

A session store or session manager needs expiration and eviction mechanisms. An expired session must not continue being returned as valid state.

Cleanup may run periodically or via lazy expiration on access. Lazy expiration saves periodic work, yet expired sessions can keep occupying memory until accessed or swept. Understand the semantics of the implementation in use.

### 6.2. Logout and invalidation

Logout should usually invalidate the session or clear related authentication state. With the Servlet API, for example:

    HttpSession session = request.getSession(false);

    if (session != null) {
        session.invalidate();
    }

`invalidate()` ends the session per the container contract. It does not replace closing resources mistakenly attached to the session. That is why connections, streams, or threads must never be stored in sessions.

If a session contains listeners or objects with cleanup callbacks, follow the framework's API so cleanup executes safely. Do not assume every object in a session has `close()` called automatically.

### 6.3. Logout does not mean deleting all business data

Shopping carts, draft orders, or workflow states may need to persist after logout. If data must exist independently of the session, save it in a business data store and delete only the session reference.

Separating session state from durable data prevents data loss when sessions expire or users sign in from another device.

### 6.4. Cleanup during application shutdown

When an application stops, the session manager or distributed store handles state according to platform mechanisms. Do not rely on process termination to guarantee all session data is saved or cleared properly.

If sessions reside in process heap, they vanish when the process stops unless replicated or persisted. If sessions live in an external store, TTL and cleanup belong to that store. Clarify requirements: should sessions drop on restart or be recoverable?

## 7. Thread safety: multiple requests may access the same session

A user may open multiple tabs or send parallel requests. Two requests sharing a session can read and write state simultaneously.

Example:

1. Request A reads a cart with 2 items.
2. Request B also reads the cart with 2 items.
3. A adds a third item and writes a 3-item cart.
4. B changes the quantity of the second item and writes the cart based on the stale snapshot.
5. A's update may be overwritten.

This is a lost update. A session persisting across requests does not make operations on session objects automatically thread-safe.

### 7.1. Mutable objects inside a session

If a session holds an ArrayList or HashMap and concurrent requests modify it, race conditions or corrupted data structures can occur.

Options include:

- Synchronizing reads/writes if critical sections are short.
- Using immutable values and replacing the whole snapshot atomically.
- Using ConcurrentHashMap where suitable, remembering multi-step operations can still be non-atomic.
- Using version numbers and optimistic locking in the store.
- Moving business state to a transactional database.

Do not lock the entire session for long durations, especially when I/O happens inside the lock. One slow request can block all other requests for that session.

### 7.2. Versioned session updates

An optimistic update pattern:

    SessionState current = sessionStore.load(sessionId);

    SessionState updated = current.withPreference(newPreference);

    boolean saved = sessionStore.compareAndSet(
        sessionId,
        current.version(),
        updated
    );

    if (!saved) {
        retryOrReturnConflict();
    }

This is pseudo-code. Real session store APIs may use versions, ETags, or transactions. The idea is writing only if the current version has not been altered by another request. On conflict, the application can reload, merge changes, or return a conflict error per business rules.

### 7.3. Session replication and multiple nodes

In multi-replica systems, a session may live on one node, replicate to others, or reside in an external store. Clarify:

- Are sticky sessions enabled?
- Is session replication synchronous or asynchronous?
- Can two nodes write to the same session simultaneously?
- Does serialization preserve data types and versions?
- Is TTL tracked per node or by the store?
- When a node dies, is the latest session recovered?

Sticky sessions reduce node hops but do not solve races between concurrent requests on the same node. External stores enable sharing state across replicas while requiring handling of store latency, consistency, and failures.

## 8. Request context, ThreadLocal, and session-bound data

Some frameworks place request or security contexts in ThreadLocals so code can access them without threading parameters through every function. This is convenient for synchronous processing, yet error-prone when threads are reused or work crosses to another executor.

### 8.1. ThreadLocal can retain data past the request

Thread pools typically reuse worker threads. If a ThreadLocal holds a request object and is not cleared at request end, the worker can retain that object across many requests.

Example:

    try {
        requestContext.set(context);
        processRequest();
    } finally {
        requestContext.remove();
    }

`remove()` must run on every branch, including exceptions and cancellation. Simply setting a new value on the next request is not enough to ensure old references are released promptly.

### 8.2. Async boundaries do not automatically carry context across threads

If code submits a task to an executor, the originating thread's ThreadLocals do not automatically appear on the worker thread. Frameworks may provide context propagation, so understand which data is copied, which is shared by reference, and when context is cleaned up.

Pass small immutable contexts or use explicitly scoped propagation mechanisms. Never pass a full HttpServletRequest or mutable session object to background threads.

### 8.3. Do not use ThreadLocal instead of a session store

ThreadLocal is bound to a thread, not to a user or session. A user's next request may run on a different thread; one thread serves requests from many users over time.

Data needed across multiple requests must reside in a session store or appropriate data store, never in a ThreadLocal.

## 9. Request scope, session scope, and application scope

Beyond request and session, application scope is also commonly used.

| Scope | Appropriate examples | Risks if misused |
|---|---|---|
| Request | DTOs, validation results, response builders | Retaining request objects in caches or background tasks |
| Session | Locale, cartId, workflow step | Session bloat, stale state, races across requests |
| Application | Immutable config, bounded caches, shared HTTP clients | Static mutable state, unbounded caches, reference leaks |

Configuration can be read at application scope instead of copying it into every session. A shared HTTP client belongs to application scope and closes at service shutdown. A connection pool likewise follows the application/service lifecycle, while each request borrows a connection lease briefly.

Do not pick a scope solely because a framework offers a convenient annotation or container. Choose based on lifetime requirements, ownership, sharing, and memory bounds.

## 10. Observing the heap and detecting data held in the wrong scope

### 10.1. Allocation rate and retained heap

Two metrics to distinguish:

- Allocation rate: speed of object creation, typically expressed in bytes/second.
- Retained heap: memory freed if an object or group of objects becomes unreachable.

If allocation rate is high while post-GC live set is stable, the application is likely creating many short-lived objects. Optimization can then focus on cutting allocations or improving GC throughput if genuinely needed.

If retained heap grows with session count or uptime, search for objects held in sessions, caches, static collections, or ThreadLocals.

### 10.2. Heap dumps and dominator trees

Heap dumps reveal object graphs and reference paths. Dominator trees locate objects or collections holding most of the retained heap.

When investigating session retention:

1. Capture a heap dump when session counts have climbed or after a load run.
2. Locate session manager or session store objects.
3. Inspect session counts and retained size by attribute type.
4. Trace reference paths from GC roots to large objects.
5. Identify request-scoped data retained in sessions or long-lived components.
6. Verify session TTL, logout invalidation, and eviction.
7. Re-measure after changes to confirm retained heap drops.

Heap dumps may contain personal data, tokens, or payloads. Protect dump files, restrict access permissions, and delete them per retention policy.

### 10.3. Tracking session counts and sizes

Useful metrics to collect:

- Total active sessions.
- Sessions created and invalidated per minute.
- Idle and expired session counts.
- Mean and high-percentile session sizes.
- Attribute count per session.
- Eviction count and expiration lag.
- Heap retained by session manager or session store.
- Concurrent requests per session, if measurable.

If session count grows while heap climbs faster than expected, check attribute graphs and indirectly retained objects. If session count is flat while retained heap rises, an attribute may be growing or an internal session cache may be accumulating.

### 10.4. Combining GC logs, JFR, and tracing

GC logs reveal allocation pressure, heap occupancy, and pauses. JFR can capture allocation samples, object allocations, thread activity, and other runtime events. Tracing links requests to session or user contexts using non-sensitive IDs.

Do not log raw session IDs or tokens into broad-access metrics logs. If correlation is required, use a protected or hashed identifier per system security policy.

## 11. Common design mistakes

1. **Storing request DTOs in sessions.** Payloads can be large and keep entire unnecessary object graphs alive.
2. **Storing full entities in sessions.** Entities can pull in relationships, collections, or lazy-loaded proxies.
3. **Not invalidating sessions on logout.** Auth state and objects stay alive until TTL expires.
4. **Overly long TTLs.** Idle sessions keep occupying heap or external stores.
5. **No size limits.** A single session can accumulate unbounded data.
6. **Storing connections, streams, or threads in sessions.** Resources have distinct lifecycles and cannot be safely cleaned up via session serialization.
7. **Holding request contexts in ThreadLocal.** Worker threads are reused and retain references across requests.
8. **Putting request objects into async queues.** Queue backlogs extend payload and object graph lifetimes.
9. **Assuming a session is accessed by only one request at a time.** Multiple tabs and retries create parallel requests.
10. **Using sessions like a database.** Sessions are lost on expiry, restart, or failover without persistence; business data needs durable storage.
11. **Using unbounded caches instead of sessions.** Application caches can retain data longer and affect all users.
12. **Looking only at heap used.** Distinguish allocation, retained heap, GC, and actual object graphs.

## 12. Process for designing and reviewing data lifecycles

When adding a field or object to a request context, session, or cache, perform these checks:

1. Determine whether data serves one request or multiple requests.
2. Identify the authoritative source: request payload, database, session store, or cache.
3. Document the owner and creation point.
4. Define termination conditions: request completion, session idle timeout, logout, absolute expiry, or application shutdown.
5. Estimate object size and concurrent copy count.
6. Check whether the object holds references to resources, request contexts, or large graphs.
7. Verify whether data can serialize/replicate if sessions are distributed.
8. Define how concurrent requests on the same session are handled.
9. Configure TTL, size bounds, and eviction policy.
10. Define metrics to detect session growth, rising retained heap, or slow expiration.
11. Test success paths, exceptions, timeouts, logouts, expiry, restarts, and concurrent updates.
12. Inspect heap dumps or profilers under load to verify actual lifetimes.

A review table you can use:

| Data | Recommended scope | Reason | When to drop |
|---|---|---|---|
| SearchCriteria | Request | Used for a single search only | Request completes |
| ValidationErrors | Request | Displayed only in current response | Response is built |
| Locale | Session or profile | Needs to persist across requests | Logout/expiry or user changes it |
| cartId | Session | Needs only current cart identifier | Checkout completes or session expires |
| Cart items | Cart store/database | Can be large and requires consistency | Per cart lifecycle |
| JDBC connection | Connection pool lease | Bounded resource, does not belong in user session | After transaction/query |
| HTTP client | Application | Shared and reused | Application shutdown |
| Request correlation ID | Request/trace context | Correlates logs and traces | Request/trace completes |

## 13. Operations checklist

- Request objects are not kept in static collections, sessions, or async queues unnecessarily.
- Sessions store only small data with business justification and size bounds.
- Large or durable data resides in databases/object stores; sessions hold only IDs when appropriate.
- Sessions have idle TTLs and absolute lifetimes per policy.
- Logout or invalidation terminates sessions properly.
- Session stores execute expiration/eviction on the proper nodes or external store.
- Concurrent requests sharing a session have lost-update protection.
- ThreadLocals are removed in `finally`.
- Async tasks receive small commands/contexts, not full request objects.
- JDBC connections, sockets, streams, threads, or borrowed buffers are never placed in sessions.
- Heap metrics distinguish allocation rate, live set, and retained heap.
- Metrics track session count, size, expiration, and eviction.
- Heap dumps and JFR recordings are protected since they may contain sensitive data.
- Tests cover session expiry, logout, concurrent requests, failover, and restarts.

Managing data lifecycles by request and session directly controls retained heap. Request data should end with the request; session data should exist only while the session still needs it; shared or durable data belongs in appropriate scopes and stores. When every object has a clear lifetime scope, owner, size limit, and reclamation condition, applications cut memory retention and prevent one user's state from impacting beyond its needed boundary.
