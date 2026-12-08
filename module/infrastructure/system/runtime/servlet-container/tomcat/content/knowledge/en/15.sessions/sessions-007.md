# Concurrent Access to the Same Session Across Multiple Requests

In Java web applications running on Apache Tomcat, `HttpSession` retains state across multiple HTTP requests within a single session: shopping carts, UI preferences, wizard progress, or login-related details. A common source of confusion is that **a session is neither a sequential queue nor an automatic lock**. Two requests carrying the same session ID can be processed by Tomcat on two separate worker threads, reading or modifying session attributes simultaneously.

Consequently, an application may pass single-tab testing yet suffer lost data, miscounted quantities, or elusive bugs when users open multiple tabs, browsers issue parallel `fetch()` calls, HTTP/2 multiplexes requests, or background jobs touch session data. This lesson explains what the Servlet container guarantees, common race conditions, safe design patterns on a single Tomcat instance, and the limits of those patterns across multiple nodes.

## 1. Who Owns a Session and How Can It Be Accessed Concurrently?

An `HttpSession` represents a client's working session scoped to a single web application (`Context`). Tomcat typically associates subsequent requests with a session via the `JSESSIONID` cookie; when URL rewriting is enabled, the session ID may also pass via URL per container rules. **One session does not mean one tab, one HTTP connection, or one worker thread.**

Suppose a browser holds a valid cookie:

```http
Cookie: JSESSIONID=example-session-id
```

The user opens two tabs and concurrently triggers:

```text
Tab A: POST /shop/cart/add        -> Cookie: JSESSIONID=...
Tab B: POST /shop/cart/add        -> Cookie: JSESSIONID=...
XHR  : GET  /shop/cart/summary    -> Cookie: JSESSIONID=...
```

Tomcat can assign those three requests to three separate workers accessing the exact same set of session attributes:

```mermaid
flowchart TD
    B[Browser with JSESSIONID] --> A[Request A - worker 17]
    B --> C[Request B - worker 23]
    B --> D[Request C - worker 41]
    A --> S[HttpSession of Context /shop]
    C --> S
    D --> S
    S --> ATTR[Attributes: cart, preferences, wizardState]
```

Common concurrency triggers include:

- Users interacting across multiple tabs or windows in the same browser profile.
- JavaScript firing parallel `fetch()`/XHR requests; images or auxiliary APIs sharing the same cookie.
- Browser canceling a request in the UI while server-side processing is still running.
- HTTP/2 running multiple concurrent streams over a single TCP connection.
- Reverse proxies distributing requests for the same session to different threads or Tomcat instances.
- Async Servlets completing work in a callback while a new request for the same session has already begun.

HTTP keep-alive and HTTP/2 govern only network connection reuse; they impose no session-level locking. Connector/Executor `maxThreads` bounds worker capacity, **not concurrency per session**.

## 2. What Do Tomcat and the Servlet API Guarantee?

The Servlet container is responsible for keeping the internal data structures of `HttpSession` thread-safe across concurrent requests. Thus individual operations like `getAttribute()`, `setAttribute()`, and `removeAttribute()` will not corrupt the container's internal attribute storage merely because multiple threads invoke them concurrently.

However, the container does **not** automatically guarantee that:

- A `getAttribute()` → compute → `setAttribute()` sequence is an atomic transaction.
- Mutable objects stored in the session—such as `HashMap`, `ArrayList`, or custom cart objects—are safe from concurrent modification.
- Two requests on the same session execute sequentially or in client-send order.
- A session update on node A is instantaneously synchronized to node B in a cluster.
- Calling `invalidate()` immediately aborts in-flight requests or rolls back database side effects.

**Distinguish safety of the "attribute map" from safety of the "attribute value."** The container protects attribute name/reference management; developers are responsible for thread safety of the objects stored inside. A `HashMap` placed as an attribute remains an un-synchronized `HashMap`, even when retrieved from a valid `HttpSession`.

| Operation | What Does the Container Guarantee? | Application Responsibility |
|---|---|---|
| `session.getAttribute("cart")` | Safe lookup of attribute binding in session storage | Ensure returned object is used thread-safely |
| `session.setAttribute("cart", cart)` | Safe update of attribute binding in session | Prevent lost updates between read and write |
| `session.removeAttribute("cart")` | Safe removal of attribute binding | Coordinate with concurrent requests holding old references |
| `cart.add(item)` on `ArrayList` | Not protected by the container | Synchronize, use immutable snapshots, or concurrent collections |
| `session.invalidate()` | Marks session invalid per container lifecycle | Handle in-flight requests, logout, and security races in business layer |

## 3. Race Condition: Lost Updates Even When Every Session Call Is Valid

Suppose the session tracks item count as an `Integer`:

```java
HttpSession session = request.getSession();

Integer current = (Integer) session.getAttribute("cartCount");
int next = (current == null ? 0 : current) + 1;

session.setAttribute("cartCount", next);
```

This snippet looks clean, yet is **unsafe** when two requests for the same session execute concurrently. Starting from `7`, execution can interleave like this:

```mermaid
sequenceDiagram
    participant A as Worker A
    participant S as HttpSession
    participant B as Worker B
    Note over S: cartCount = 7
    A->>S: getAttribute(cartCount)
    S-->>A: 7
    B->>S: getAttribute(cartCount)
    S-->>B: 7
    A->>A: next = 8
    B->>B: next = 8
    A->>S: setAttribute(cartCount, 8)
    B->>S: setAttribute(cartCount, 8)
    Note over S: Result = 8, should be = 9
```

Both `setAttribute()` calls are valid and do not corrupt Tomcat's internals. The flaw is a **non-atomic read-modify-write**: both A and B read the same stale state, compute the same result, and overwrite each other. This is a *lost update*.

In real systems, this exact failure pattern surfaces when:

- Two tabs add items simultaneously to a `List<CartItem>`.
- Two requests update different steps of the same multi-step wizard.
- One request alters `selectedAddress` while another creates an order using the old value.
- One request logs out or invalidates the session while another continues executing actions under stale login state.
- Two requests replace an entire `Cart` object from stale snapshots, silently dropping changes.

Even if request A finishes before request B server-side, B's response can still arrive at the client first due to scheduling or network timing. **Response arrival order is never proof of server-side state update order.**

## 4. Why Is `synchronized(session)` Not a Universal Fix?

A commonly suggested fix is:

```java
synchronized (session) {
    Integer current = (Integer) session.getAttribute("cartCount");
    session.setAttribute("cartCount", (current == null ? 0 : current) + 1);
}
```

This protects a critical section only when all threads genuinely synchronize on **the exact same lock object within the same JVM**. It is not a Servlet API distributed locking contract. Containers can wrap or return distinct facade instances; requests hitting two separate Tomcat instances certainly do not share Java monitors. Code paths omitting the same lock can still mutate the object unsafely.

Additional drawbacks:

- Holding the lock across database or external HTTP calls lets one slow request stall every other request for that session.
- Locking on a `String`, a per-request object, or a Servlet instance fails to represent session scope properly.
- Wrapping session objects in `synchronized` does not make session replication atomic across cluster nodes.
- Acquiring multiple locks in inconsistent orders risks deadlocks.

Per-session synchronization can be designed for single-JVM deployments when lock identity, access scope, and cleanup are strictly controlled. However, for workloads needing scaling, failover, or durability, **transactions or atomic operations in the underlying data store** are typically much stronger.

## 5. Safe Counter Pattern: Session-Scoped AtomicInteger

For a simple counter on a single Tomcat instance, `AtomicInteger` supports atomic increments:

```java
AtomicInteger counter = ...;
int newValue = counter.incrementAndGet();
```

Crucially, every request must obtain **the exact same `AtomicInteger` initialized once per session**. Checking for `null` and creating one per request reintroduces an initialization race. Initialize the attribute on session creation via `HttpSessionListener`:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;
import java.util.concurrent.atomic.AtomicInteger;

@WebListener
public class CounterSessionListener implements HttpSessionListener {
    @Override
    public void sessionCreated(HttpSessionEvent event) {
        event.getSession().setAttribute("demo.counter", new AtomicInteger());
    }
}
```

Illustrative Servlet:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;

@WebServlet("/demo/counter")
public class CounterServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);
        AtomicInteger counter =
                (AtomicInteger) session.getAttribute("demo.counter");
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().println("count=" + counter.get());
    }

    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);
        if (session == null) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        AtomicInteger counter =
                (AtomicInteger) session.getAttribute("demo.counter");
        int next = counter.incrementAndGet();
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().println("count=" + next);
    }
}
```

This example uses the **Jakarta Servlet** namespace for Tomcat 10+; Tomcat 9 applications must use `javax.servlet`. The Servlet assumes the listener is registered and the attribute initialized; production code must handle restored sessions, missing/replaced attributes, concurrent logout, and proper POST protections (authentication/authorization/CSRF).

Within **one JVM sharing one `AtomicInteger` instance**, `incrementAndGet()` calls are atomic so no increments are lost. Even so:

- You cannot assume which value reaches the browser first; responses can return out of order.
- `AtomicInteger` does not make an entire shopping cart transactional.
- In a cluster, separate replicas of a session can hold distinct `AtomicInteger` copies.
- **In-place mutation** (`incrementAndGet`) may not trigger dirty-attribute tracking for session replication to transmit updates. Tomcat Manager implementations differ in change tracking; verify behavior and never assume automatic synchronization.

For business-critical counters like inventory, balances, or payment counts, **never** use an in-session `AtomicInteger` as the source of truth. Use database transactions or atomic operations in a shared store.

## 6. Using Thread-Safe Collections Properly

Suppose a session stores a cart as a `HashMap<String, Integer>`:

```java
Map<String, Integer> cart =
        (Map<String, Integer>) session.getAttribute("cart");

cart.put(sku, cart.getOrDefault(sku, 0) + 1);
```

`HashMap` is not thread-safe, and read-then-write still suffers lost updates. If the cart only increments independent counts by SKU within one JVM, pre-initialize a `ConcurrentHashMap` and use `merge()`:

```java
// cart is initialized exactly once per session.
ConcurrentHashMap<String, Integer> cart =
        (ConcurrentHashMap<String, Integer>) session.getAttribute("demo.cart");

cart.merge(sku, 1, Integer::sum);
```

`merge()` provides per-key atomic updates, not a whole-cart transaction. For example, enforcing "total item count across all SKUs never exceeds 20" is a multi-key invariant; independent `merge()` calls cannot uphold that invariant without additional synchronization or transactions.

Key principles:

- Initialize the collection once with the session lifecycle; prevent two concurrent requests from creating and overwriting two separate collections.
- Use atomic methods (`compute`, `merge`, `putIfAbsent`) for per-key updates; never pair `get()` with `put()` assuming atomicity.
- Do not expose mutable collection references to callers that might mutate them outside your defined update protocol.
- When multiple fields must update together, use an immutable state object with compare-and-set, properly managed locks, or transactions in an external store.
- With session persistence/replication, verify serialization compatibility and how the Manager detects **interior** collection mutations.

A `ConcurrentHashMap` stored in a session does not become a distributed map. Two JVMs hold two distinct objects; concurrent collections solve concurrency only **within one JVM**.

## 7. Immutable State, Versioning, and Optimistic Concurrency

For complex data, one way to reduce risk is modeling the session attribute as an **immutable snapshot** instead of letting requests mutate one shared object. For example, `CartSnapshot` holds an unmodifiable list of items, and updates produce a new snapshot.

However, the following remains **unsafe**:

```java
CartSnapshot oldCart =
        (CartSnapshot) session.getAttribute("cart");
CartSnapshot newCart = oldCart.withAddedItem(sku);
session.setAttribute("cart", newCart);
```

Two requests can still read the same snapshot, causing the later `setAttribute` to overwrite the earlier result. Immutability prevents torn reads/partial mutations mid-flight, yet does not automatically guarantee atomic replacement.

For single-JVM state, you can store a single initialized `AtomicReference<CartSnapshot>` and use `updateAndGet()` with a side-effect-free transformation function:

```java
AtomicReference<CartSnapshot> cartRef =
        (AtomicReference<CartSnapshot>) session.getAttribute("cartRef");

CartSnapshot updated = cartRef.updateAndGet(
        old -> old.withAddedItem(sku));
```

`withAddedItem()` must return a fresh snapshot wrapping copied/unmodifiable collections. Because `updateAndGet` retries the lambda under CAS contention, the transform function **must never** call databases, send emails, charge payments, or perform non-idempotent side effects.

When multi-node synchronization, distribution, or durability is needed, consider optimistic concurrency in the database:

```sql
UPDATE carts
SET payload = :new_payload,
    version = version + 1
WHERE cart_id = :cart_id
  AND version = :expected_version;
```

If affected rows equal `0`, another request updated first; reload fresh state, recompute with bounded retries, or return `409 Conflict` for client handling. Enforce appropriate transactional boundaries and cart authorization. This handles contention across multiple Tomcat instances far better than local Java monitors.

## 8. Sessions and Business Transactions Are Not the Same

`HttpSession` is useful for UI state, yet **is not a transactional store**. Carts, payments, orders, and inventory often carry invariants outliving the session and updated by multiple actors.

For instance, two concurrent `POST /checkout` requests sharing a session both read `cart.ready=true`. Even if code locks on the session attribute, duplicate orders can still arise when:

- The user retries after a client timeout while the initial request is still running.
- The load balancer sends two requests to two different Tomcat nodes.
- An async callback finishes after the HTTP request already returned an error response.

To protect business integrity, combine:

- Dedicated idempotency keys for order creation/payment actions.
- Database transactions and unique constraints on transaction identifiers.
- Optimistic or pessimistic locking matching business rules.
- Explicit state machines validating allowed transitions.
- Bounded retries and transparent conflict handling.

Locking on `HttpSession` can never guarantee database correctness. A session can expire, be invalidated, disappear on failover, or be absent during background tasks.

## 9. One Session Across Multiple Tomcat Instances

When deployed behind a load balancer, requests sharing a `JSESSIONID` can route to multiple nodes. Distinguish three session models:

| Model | Where Does Session State Live? | Key Considerations |
|---|---|---|
| Single Tomcat instance | In node RAM | JVM locks/atomics apply only within that node |
| Sticky session | Client normally routed back to the same node | Failover, draining, or route shifts can still drop or delay session updates |
| Replicated/distributed session | State copied or held in shared store | Must address consistency, serialization, conflicts, and replication latency |

```mermaid
flowchart TD
    C[Browser JSESSIONID] --> LB[Load balancer]
    LB --> A[Tomcat A: session copy A]
    LB --> B[Tomcat B: session copy B]
    A --> R[Replication / shared session storage]
    B --> R
    R --> DB[(Shared data source)]
```

This diagram illustrates applicable architectures—it does **not** imply Tomcat automatically enables replication or shared storage in every cluster. You must explicitly configure `Manager`/Cluster or an external session solution.

### 9.1. Sticky Sessions Are Not Distributed Locks

Sticky routing lowers the chance two nodes process the same session simultaneously, yet does not serialize requests for one session. Two requests can still hit the same node on two concurrent threads. Moreover, failover, long-lived connections, routing changes, or new client connections can send requests to another node.

Some Tomcat configurations use `jvmRoute` and route-suffixed session IDs, yet exact behavior depends on load balancer and Manager settings. Never treat route suffixes as an authentication or synchronization mechanism.

### 9.2. Replication and Mutable Session Attributes

Tomcat supports multiple session management modes: in-memory, persistence, or cluster replication. Whenever state crosses JVM boundaries, attributes must meet the Manager's serialization requirements; objects holding file descriptors, threads, connection pools, Servlet requests/responses, or live resources are unsuitable for sessions.

Some Managers detect dirty attributes only on `setAttribute()`/`removeAttribute()` or specific lifecycle hooks. If the app mutates a stored object via `AtomicInteger.incrementAndGet()` or `ConcurrentHashMap.merge()`, peer replicas **may never receive the change**, even if the object is serializable. Re-calling `setAttribute` may be required by a specific replication config, yet **does not make two nodes execute an atomic transaction** and does not prevent lost updates on concurrent writes.

When consistent multi-node state is mandatory, store it in a database or data store providing proper atomic operations/transactions, keeping only identifiers or non-critical snapshots in the session. With framework-managed shared session stores, inspect their consistency model and concurrent-write semantics; a shared store does not automatically prevent lost updates.

## 10. Session Lifecycle Races

### 10.1. Two Initial Requests Without a Cookie Yet

If a browser fires two parallel initial requests **before receiving** `JSESSIONID`, each request calling `getSession()` can cause the container to create a separate session. The browser receives two `Set-Cookie` headers and keeps whichever arrives/wins last. Thus, results from two initial cookie-less requests do not test shared-session concurrency.

When testing concurrency, establish the session with an initial request, save the cookie, and then dispatch parallel requests **sharing that cookie**.

### 10.2. Invalidate/Logout While Another Request Is Running

For example, Request A starts creating an order while Request B triggers logout:

```text
Request A: reads session and starts checkout logic
Request B: session.invalidate() and returns logout page
Request A: may still be executing business logic
```

`invalidate()` renders the session invalid for subsequent lookups, yet **does not abort or roll back requests already in flight**. An active request holding an `HttpSession` reference can throw `IllegalStateException` if it calls methods on the invalidated session. Values already copied out of the session earlier remain in memory for the running request/task.

For sensitive actions, verify authorization at the business layer at commit time, use token/session revocation or checkable authorization state, and rely on transactions/idempotency rather than treating logout as a mutex. Handle `IllegalStateException` intentionally when racing with invalidation; never catch it and silently create a new session to finish the transaction.

### 10.3. Rotating Session ID at Login

To mitigate session fixation, applications call `request.changeSessionId()` per the Servlet API. Rotation preserves the underlying session while changing the identifier clients must send on subsequent requests. Parallel requests sent with the old cookie right before rotation can be affected by timing and container rules.

Never use old session IDs as long-term business keys. During login/logout, test single-tab and multi-tab traffic alongside CSRF protection and cookie policies; avoid depending on browser response/cookie update ordering.

### 10.4. Timeouts Do Not Enforce Serialization

`session.setMaxInactiveInterval(seconds)` sets the inactivity window before a session may expire. It **does not** execute requests inside serialized transactions, nor is calling `getAttribute()` a way to arbitrarily extend session life line-by-line in code. Access timestamps are updated by the container per request lifecycle.

Once a session expires, new requests can create different sessions. For long-running/async requests, align session, auth, and application timeouts; never assume a session remains valid until every callback completes.

## 11. Async Servlets and Session Concurrency

Servlet asynchronous processing decouples HTTP request duration from worker thread occupancy. It **does not** detach requests from sessions or lock sessions.

Example:

```text
Request A: /report/start -> startAsync() -> awaits external service
Request B: /preferences -> setAttribute("locale", "vi")
Callback A: reuses earlier locale or calls session.getAttribute()
```

Between those three instants, session state may change or even be invalidated. To avoid undefined behavior:

- Capture required business inputs into immutable objects before starting async work, or explicitly re-read state at decision points.
- Never treat `HttpSession` as uncontrolled shared mutable state across async callbacks.
- Explicitly decide whether an operation needs state as of start time or latest state.
- Never write responses from multiple threads concurrently; coordinate timeouts, cancellations, and callbacks so exactly one branch completes the response.
- When side effects occur, enforce authorization and idempotency in the business layer.

Request MDC/ThreadLocals do not automatically propagate to async callback threads. If logging or security context needs request/session metadata, capture and transfer approved values via framework mechanisms, then clean up context afterward.

## 12. Testing Two Requests Against the Same Session

You can run a simple experiment using `CounterSessionListener` and `CounterServlet` from Section 5. Suppose the app is deployed at Context `/demoapp` on local Tomcat:

```bash
# 1. Establish the session first and save its cookie.
curl -sS -c cookies.txt http://localhost:8080/demoapp/demo/counter

# 2. Send 100 concurrent POSTs (up to 20 curl processes at once).
seq 1 100 | xargs -P 20 -I {} \
  curl -sS -b cookies.txt -X POST \
  -o /dev/null http://localhost:8080/demoapp/demo/counter

# 3. Read final count after step 2 finishes.
curl -sS -b cookies.txt http://localhost:8080/demoapp/demo/counter
```

If all 100 POSTs succeed without expiry/invalidation and hit **one JVM sharing one `AtomicInteger`**, the expected final count is `100`. Replacing atomic increment with unsafe get/set can yield less than 100 due to lost updates. With `xargs -P`, request and response ordering is unguaranteed.

For rigorous testing, also include:

1. Checking HTTP status codes for every request rather than assuming `curl` exits cleanly.
2. Logging/tracing a separate request ID; never log raw `JSESSIONID` in access logs.
3. Ramping concurrency, running multiple rounds, and injecting random delays to expose races.
4. Testing fresh sessions, sessions undergoing logout, and sessions near expiration.
5. Testing behind a load balancer with and without sticky routing, plus node failover in clusters.
6. Testing session persistence/restoration and comparing state across restarts per Manager config.
7. Monitoring resources (CPU, memory, threads, session counts, DB pools) and client/proxy timeouts.

This is a controlled-environment test, not a production-ready POST endpoint. Production endpoints require authentication, authorization, CSRF protection when using cookies, and business input validation.

## 13. Observability and Diagnostics on Tomcat

Tomcat exposes session Manager MBeans via JMX depending on version and config, reporting active sessions, creation/expiration counts, and lifetimes. These metrics reveal session scale and lifecycle, **not per-session request concurrency**.

To diagnose concurrency problems, combine:

| Data | Question It Helps Answer |
|---|---|
| `currentThreadsBusy` of Tomcat ThreadPool | How many workers are busy? Distinct from active sessions |
| Application in-flight request metric | How many HTTP requests are currently incomplete? |
| Session Manager JMX | How many sessions are active/expired/created? |
| Application conflict/lost-update metric | How many optimistic-lock retries or failed updates occurred? |
| Database transaction/lock metrics | Is the real source-of-truth store experiencing contention? |
| Distributed session store metrics | What are latency, error rates, conflicts, and store connectivity? |
| Request-ID traces | When did two requests mutate the same state simultaneously? |

Never use raw `JSESSIONID` as a metric tag or log correlation ID: it is a session credential and causes high cardinality. Use independent request IDs; when session correlation is truly needed, use a derived/redacted monitoring identifier with strict retention and access controls.

Common misdiagnosed symptoms:

- **Item missing after adding to cart:** lost update on mutable object or snapshot overwrite.
- **Duplicate order created:** missing idempotency/transactions, not simply unsynchronized sessions.
- **Fails only after failover:** attribute omitted from replication, non-serializable object, or in-place mutation skipped propagation.
- **Logout issued yet transaction still completes:** Request A started before invalidation; enforce authorization at business commit.
- **Sessions vanish randomly when opening multiple tabs:** parallel cookie-less requests created competing sessions, or load balancer misrouted requests.
- **Low CPU yet high request latency:** overly coarse app-level session locking or waiting on DB/HTTP pools.

## 14. Design Strategies by Data Type

| Data or Operation | Where to Manage It | Safe Strategy |
|---|---|---|
| Locale, theme, low-conflict UI preferences | Simple session attribute | Immutable values, explicit updates; accept last-writer-wins if acceptable |
| Single-node counters unimportant across failover | Pre-initialized session attribute | `AtomicInteger` or single-JVM atomic updates; document replication limits |
| High-concurrency shopping cart | Cart service/DB/shared store, or coordinated state object | Atomic per-item/optimistic versioning; transactions for cross-item invariants |
| Checkout, payments, inventory | Database/business service | Transactions, idempotency keys, unique constraints, authorization |
| Multi-step wizard needing overwrite protection | DB or versioned state | Compare-and-set/version checks; return explicit conflict errors |
| Session auth and logout | Container + auth system | Session ID rotation, cookie hardening, revocation/authorization at critical points |
| Data needed across restart/failover | Tested persistent/replicated store | Suitable serialization format, consistency model, and recovery tests |

A useful design principle: **keep sessions small, store sensitive and transactional data in storage with explicit correctness guarantees, and keep only references/identifiers in the session when appropriate**. This cuts both race risks and heap, replication, and failover costs.

## 15. Security and Resource Limits

Session concurrency is not solely about data races. An attacker holding a valid session can fire parallel bursts to exhaust memory, DB pools, or replay sensitive actions. Apply these practices:

- Enable appropriate cookie flags (`Secure` over HTTPS, `HttpOnly`, `SameSite` matching architecture and CSRF needs).
- Mitigate session fixation by rotating session IDs on successful authentication.
- Never store raw credentials, connection objects, threads, or large payloads in sessions.
- Set sensible session timeouts and listener/resource cleanup; never rely on timeouts to fix races.
- Rate-limit and cap concurrent requests/tasks on expensive endpoints.
- Enforce authorization and idempotency on side-effecting operations; never trust a session flag alone as proof an action completed safely.
- With multiple replicas, assess consistency and data exposure during state copying or serialization.
- Never use session IDs as business keys or log raw cookies/tokens.

When storing large objects in sessions, total heap scales with active session count times average state size—not worker thread count. Keeping full product DTOs, images, or caches inside carts inflates sessions and degrades serialization and GC under cluster replication.

## 16. Pre-Completion Checklist for Session-Backed Features

- [ ] Identified which requests can hit **the same session** concurrently.
- [ ] Distinguished container-safe attribute bindings from mutable attribute values.
- [ ] No unprotected `getAttribute` → compute → `setAttribute` sequences needing atomicity.
- [ ] Mutable objects made thread-safe or replaced by immutable snapshots with atomic updates.
- [ ] `synchronized(session)` never used as a distributed lock or assumed to serialize all requests.
- [ ] Business correctness backed by DB transactions, optimistic locking, or atomic shared-store operations.
- [ ] Checkout/payment flows enforce idempotency keys and authorization checks.
- [ ] Tested with multiple tabs, parallel XHRs, HTTP/2, logout, timeouts, and async callbacks.
- [ ] Established session prior to concurrency tests so all requests share one cookie.
- [ ] In clusters, tested sticky routing, replication/persistence, failover, and in-place mutations.
- [ ] Excluded non-serializable resources and oversized objects if sessions are replicated.
- [ ] Metrics/logs never expose `JSESSIONID`, cookies, or sensitive user data.

## Conclusion

In Tomcat, multiple requests carrying the same session ID can execute concurrently. The Servlet container protects `HttpSession`'s internal attribute map, yet **does not synchronize read–modify–write sequences or mutable objects stored inside sessions**. For simple single-JVM state, atomic updates like `AtomicInteger.incrementAndGet()` or `ConcurrentHashMap.merge()` work when objects are initialized once properly. For data requiring cross-instance consistency or business integrity, rely on transactions, versioning, and idempotency in shared storage. Test using parallel requests sharing one cookie, audit races across logout/failover/async boundaries, and scope synchronization to **where state is actually shared**—never assuming "one session means one request at a time."
