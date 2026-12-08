# Request, Session, and Application Scope

## 1. Why do Servlets have multiple data scopes?

A web application serves many requests from many users concurrently. Some data only needs to exist during a single request execution, some must persist across requests from the same user, and some is shared across the entire application. The Servlet API provides three common scopes to manage these lifetimes:

- **Request scope:** data attached to a `ServletRequest`/`HttpServletRequest` object, lasting for the lifecycle of handling that request.
- **Session scope:** data attached to an `HttpSession`, typically representing one user interaction session within a web application.
- **Application scope:** data attached to `ServletContext`, shared across all requests and sessions within the same web application.

These three scopes differ in lifetime, sharing boundaries, and concurrency behavior. Picking the wrong scope can leak data across users, lose state, retain memory too long, or introduce race conditions.

For example, intermediate search results passed when forwarding from a Servlet to a JSP fit request scope. A user's shopping cart may belong in session scope. Immutable configuration lists or shared caches may reside in application scope, provided proper synchronization and refresh policies exist.

## 2. Comparing the three scopes

| Criterion | Request | Session | Application |
|---|---|---|---|
| Primary API | `ServletRequest` / `HttpServletRequest` | `HttpSession` | `ServletContext` |
| Attribute access | `request.setAttribute()` / `getAttribute()` | `session.setAttribute()` / `getAttribute()` | `servletContext.setAttribute()` / `getAttribute()` |
| Sharing scope | Components handling the same request | Requests belonging to the same session in one Context | All requests/sessions within the same Context |
| Lifecycle | One request, potentially spanning async processing | From creation until invalidation or expiration | From Context initialization until Context destruction |
| Best suited for | Temporary data, processing results, data passed across forward/include | User state across multiple requests | Shared data, caches, internal application service registries |
| Primary risks | Using after request ends or creating thread-dependent state | Concurrent access, session fixation, memory consumption | Race conditions, accidental data sharing, resource leaks |

Scope diagram:

```text
Tomcat instance
└── Web application / Context: /shop
    ├── ServletContext (application scope)
    │   ├── shared configuration
    │   └── shared cache / service reference
    │
    ├── HttpSession: user A
    │   ├── request A1 -> request attributes
    │   └── request A2 -> request attributes
    │
    └── HttpSession: user B
        ├── request B1 -> request attributes
        └── request B2 -> request attributes
```

The diagram shows multiple requests sharing a single session, and multiple sessions accessing one `ServletContext`. Each request still has its own request object. Application scope does not mean data is shared across all applications in Tomcat: each web application Context owns its own `ServletContext`.

## 3. Request scope: data for a single execution

Request scope fits data meaningful only while processing one request. Examples:

- Authentication or request classification results set by a Filter.
- DTOs or query results passed from a Servlet to a JSP.
- Validation errors or input data for re-rendering a form.
- Correlation IDs, trace details, or internal request metadata.

The Servlet API stores request-scoped data via request attributes:

```java
request.setAttribute("order", order);
request.setAttribute("pageTitle", "Order details");

RequestDispatcher dispatcher =
        request.getRequestDispatcher("/WEB-INF/views/order.jsp");
dispatcher.forward(request, response);
```

Inside the JSP, attributes can be accessed via EL such as `${order}` or `${pageTitle}`. Because `forward` reuses the same request, attributes set earlier remain readable by the target resource.

Request attributes differ from request parameters:

| Concept | Source | API |
|---|---|---|
| Request parameter | Query string or form body parsed by container | `getParameter()`, `getParameterValues()` |
| Request attribute | Set by Filter, Servlet, or framework during processing | `setAttribute()`, `getAttribute()` |

Parameters are client-supplied input and must be validated. Attributes are typically internal data passed between server components, though provenance still matters if populated from client input.

## 4. Request scope across filter, forward, and include

One request can pass through multiple Filters and Servlets. Those components can use request attributes to exchange data without adding URL parameters or storing temporary data in sessions.

Example Filter attaching a correlation ID:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;
import java.util.UUID;

public class CorrelationIdFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        String correlationId = UUID.randomUUID().toString();
        request.setAttribute("correlationId", correlationId);
        chain.doFilter(request, response);
    }
}
```

Downstream Servlets or JSPs can read the same attribute. In practice, if a gateway or tracing framework already supplies a trace ID, validate and adopt it under a consistent policy rather than generating fresh IDs at every tier.

`RequestDispatcher.forward()` transfers internal handling to another server resource. `include()` embeds the target resource's output into the current response. Both share the same request object, so request attributes persist throughout the dispatch.

Redirects behave differently: the server returns a status and `Location` header, and the browser sends a brand-new request. Request attributes do not automatically survive redirects. If data must span a redirect, use a scope with an appropriate lifetime, such as short-lived session flash messages, or persist server-side and pass a safe reference key.

Do not use request attributes to hold data meant to outlive response completion. The request object and its attributes belong to the request lifecycle; holding references in static fields, application caches, or background threads retains unnecessary data and breaks once the request ends.

## 5. Request scope and asynchronous processing

With Servlet asynchronous processing, a request can outlive the execution of the initial thread. When a Servlet calls `request.startAsync()`, the container preserves the request/response until the async context completes or dispatches again. Request scope remains tied to that request for as long as the async cycle stays valid.

Minimal example:

```java
AsyncContext async = request.startAsync();
async.start(() -> {
    try {
        Object result = service.loadData();
        async.getRequest().setAttribute("result", result);
        async.dispatch("/WEB-INF/views/result.jsp");
    } catch (Exception exception) {
        async.getRequest().setAttribute("error", "Unable to load data");
        async.dispatch("/WEB-INF/views/error.jsp");
    }
});
```

This snippet illustrates the async flow, though real applications must handle timeouts, errors, task cancellation, and guarantee single dispatch/completion. Never access the request or response after the async lifecycle completes. When using custom executors, manage executor lifecycles and avoid holding requests open longer than necessary.

Do not assume the thread handling async work matches the original thread. Thread-locals do not automatically follow the request across thread handoffs. If trace context, security context, or transaction metadata must be carried across, use an explicit context propagation mechanism.

## 6. Session scope: state across multiple requests

`HttpSession` enables an application to preserve state across multiple requests belonging to the same session. Tomcat typically sends the session identifier in a `JSESSIONID` cookie; the browser returns the cookie on subsequent requests, allowing the server to look up the matching session in the Context.

Example storing a shopping cart:

```java
HttpSession session = request.getSession();
session.setAttribute("cart", cart);

ShoppingCart currentCart =
        (ShoppingCart) session.getAttribute("cart");
```

`request.getSession()` creates a session if none exists. When you only want to check for an existing session, use `request.getSession(false)` to avoid creating unnecessary sessions:

```java
HttpSession session = request.getSession(false);
if (session == null) {
    response.sendRedirect(request.getContextPath() + "/login");
    return;
}
```

Sessions typically fit:

- Authenticated user identifiers or principal references.
- Shopping carts or multi-step workflow state.
- Flash messages displayed on the next request.
- Temporary per-session preferences inappropriate for long-term profiles.

Do not store entire entity graphs, large uploaded files, database connections, request/response objects, or easily re-queried data in sessions. Sessions are long-lived and may be replicated/serialized in clusters; oversized objects inflate heap usage, serialization time, and replication overhead.

## 7. Session scope is tied to a web application

An `HttpSession` belongs to a single web application Context. If the same Tomcat instance hosts `/shop` and `/admin`, each Context maintains its own session manager and namespace. A single user can hold one session in `/shop` and a separate session in `/admin`; cookie paths, cookie names, and sharing settings can affect which identifier the browser sends, but they do not merge two sessions into one shared object.

Two Contexts also have separate `ServletContext` instances. Co-locating under one Host or inside one JVM does not automatically create a shared application scope. To share data across applications, use a service or data store with explicit contracts such as a database, cache, or internal API.

Do not use static fields to bypass Context boundaries. Static fields belong to the classloader that loaded the class: classes in `WEB-INF/classes` belong to the application classloader, whereas classes in shared libraries may be visible to multiple applications. Actual visibility depends on placement and classloaders; this is not a safe session-sharing mechanism.

## 8. HttpSession lifecycle

A session is created when the application calls `getSession()` or another mechanism triggers session creation. A session ends when the application calls `invalidate()`, the session hits its inactivity timeout, or the Context is destroyed. Containers may support session persistence depending on the configured `Manager`.

Common APIs:

| API | Meaning |
|---|---|
| `getId()` | Retrieves the session identifier. Never write this value to public logs. |
| `getCreationTime()` | Session creation timestamp in epoch milliseconds. |
| `getLastAccessedTime()` | Timestamp of the most recent request accessing this session. |
| `getMaxInactiveInterval()` | Maximum inactivity duration in seconds. |
| `setMaxInactiveInterval(seconds)` | Sets inactivity timeout for a specific session. |
| `isNew()` | Indicates whether the client has not yet confirmed the session per container state. |
| `invalidate()` | Destroys the session and its attributes. |
| `getAttributeNames()` | Enumerates attribute names in the session. |

Default timeout can be set in `WEB-INF/web.xml`:

```xml
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
```

The value in this example is 30 minutes. Per-session timeouts can be set in code:

```java
session.setMaxInactiveInterval(15 * 60);
```

Values of `0` or negative integers typically indicate the session does not expire due to inactivity per the Servlet contract; consider carefully before using them, as immortal sessions increase memory consumption and security exposure. Expiration does not necessarily fire at the exact second the timeout elapses; the container sweeps and cleans expired sessions periodically.

## 9. Protecting session identifiers

A session identifier is a bearer token: anyone possessing a valid ID can potentially use the corresponding session. Therefore, protect session cookies:

- Use HTTPS and the `Secure` attribute so browsers only send cookies over encrypted connections.
- Enable `HttpOnly` so standard JavaScript cannot read the session cookie.
- Pick `SameSite` appropriately for login, SSO, and callback flows; do not treat `SameSite` as your sole CSRF defense.
- Restrict `Domain` and `Path` to actual requirements.
- Never place session IDs in URLs, logs, analytics, emails, or error messages.
- Configure reasonable inactivity timeouts and invalidate sessions on logout.

After authenticating a user, rotate the session ID to mitigate session fixation:

```java
HttpSession session = request.getSession();
request.changeSessionId();
session.setAttribute("userId", authenticatedUserId);
```

`changeSessionId()` is available in supported Servlet versions. Check your target API and Tomcat version. If no session exists yet, obtain or create it within the authentication flow before rotating the ID.

Logout must destroy server-side state:

```java
HttpSession session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
```

If clearing the browser cookie as well, send an expired `Set-Cookie` matching the original name, `Domain`, and `Path`. Deleting only the client-side cookie without invalidating the session does not ensure the old session is destroyed on the server.

## 10. Concurrent session access

An easily overlooked fact is that multiple requests from the same user can execute concurrently. For example, a user opens two tabs and the browser fires two simultaneous requests carrying the same `JSESSIONID`. Tomcat may dispatch them on two different worker threads, both accessing the same `HttpSession`.

The Servlet container does not guarantee that objects stored inside a session are thread-safe. If two requests mutate a mutable shopping cart simultaneously, lost updates or inconsistent state can result. Calling `setAttribute()` and `getAttribute()` safely does not make the stored object itself safe under concurrent modification.

Unsafe operation example:

```java
ShoppingCart cart =
        (ShoppingCart) session.getAttribute("cart");
cart.add(product); // May be invoked concurrently by another request
```

Suitable remedies depending on data type:

- Use immutable objects and replace the attribute with a new version.
- Use thread-safe collections/data structures where semantics fit.
- Synchronize read-modify-write sequences with an appropriately scoped lock.
- Move critical updates into a database using transactions, version columns, or optimistic locking.
- Design operations idempotently so request retries do not duplicate state.

Example using `synchronized` on a cart object:

```java
ShoppingCart cart =
        (ShoppingCart) session.getAttribute("cart");

synchronized (cart) {
    cart.add(product);
}
```

This illustrates single-JVM handling only. If sessions are replicated across multiple Tomcat nodes, `synchronized` does not provide a distributed lock and will not protect concurrent mutations on other nodes. For critical business state, rely on storage-layer transactions and concurrency controls.

## 11. Application scope: shared data in ServletContext

`ServletContext` represents a web application deployed in Tomcat. Application-scoped attributes are accessed via `getAttribute()`, `setAttribute()`, and `removeAttribute()`:

```java
ServletContext context = getServletContext();
context.setAttribute("catalogVersion", catalogVersion);

CatalogVersion current =
        (CatalogVersion) context.getAttribute("catalogVersion");
```

Requests and sessions within the same Context can access that attribute. Appropriate use cases:

- Validated application configuration that rarely changes.
- In-JVM shared caches with bounded capacity and expiration policies.
- Application-internal service objects or registries.
- Startup data computed once when the Context initializes.

Never store user-specific data in `ServletContext`. Placing `currentUser`, `shoppingCart`, or request-specific state in application scope lets other users' requests read or overwrite it, causing severe data leaks.

Application scope is shared only within one web application Context inside a single JVM. It is not automatically shared across separate Tomcat instances or cluster nodes. When a Context redeploys, a fresh `ServletContext` is created; old attributes must not be treated as durable persistence.

## 12. Application scope and concurrency

Many request threads access the same `ServletContext` concurrently. Thus, objects placed in application scope must be designed for concurrency. An immutable configuration object fully initialized before publishing is far easier to manage than a mutable object freely edited by concurrent requests.

Example using `ConcurrentHashMap` for a simple cache:

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

@SuppressWarnings("unchecked")
ConcurrentMap<String, Product> cache =
        (ConcurrentMap<String, Product>) context.getAttribute("productCache");

Product product = cache.computeIfAbsent(
        productId, id -> productService.load(id));
```

This snippet assumes the cache was created and stored in `ServletContext` during initialization. `ConcurrentHashMap` protects map operations, yet does not automatically make mutable `Product` objects inside it thread-safe. You must also manage cache size, eviction, TTL, and error handling when loading entries.

Do not use `synchronized(context)` as a global lock across every request without a compelling reason. Coarse locking serializes concurrent requests and hurts throughput. Lock only the specific data region requiring protection, or select appropriate concurrent data structures.

## 13. Initializing and cleaning up application scope

`ServletContextListener` allows an application to initialize resources when the Context starts and release them when the Context is destroyed.

Example:

```java
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

@WebListener
public class ApplicationResourcesListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        ExecutorService executor = Executors.newFixedThreadPool(4);
        context.setAttribute("appExecutor", executor);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        ExecutorService executor =
                (ExecutorService) context.getAttribute("appExecutor");
        if (executor != null) {
            executor.shutdown();
        }
    }
}
```

This example shows placing an executor in application scope and shutting it down when the Context stops. In production, await termination with a bounded timeout, handle remaining tasks, avoid leaked non-daemon threads, and never shut down shared executors managed by the container or another platform layer.

Never create a new thread pool per request or per Servlet invocation. If using a custom executor, tie its lifecycle to the application and shut it down cleanly on Context undeploy/reload. If background tasks might outlive Context destruction, cancel them and prevent access to unloaded classes or closed resources.

`ServletContextListener` fits application-level resources. `HttpSessionListener` tracks session creation/destruction; `ServletRequestListener` tracks request lifecycles. Listeners do not replace lifecycle management for container/framework-managed DataSources or executors.

## 14. Listeners tied to each scope

The Servlet API provides listeners to observe lifecycle events:

| Listener | Events | Scope |
|---|---|---|
| `ServletRequestListener` | Request initialized and destroyed | Request |
| `ServletRequestAttributeListener` | Request attribute added, replaced, or removed | Request |
| `HttpSessionListener` | Session created or destroyed | Session |
| `HttpSessionAttributeListener` | Session attribute added, replaced, or removed | Session |
| `HttpSessionIdListener` | Session ID changed | Session |
| `ServletContextListener` | Context initialized or destroyed | Application |
| `ServletContextAttributeListener` | Application attribute added, replaced, or removed | Application |

Listeners are useful for logging, metrics, cleanup, or internal state synchronization. Avoid doing heavy work or synchronous external calls in every request/session event if doing so adds latency.

Example tracking active sessions:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;
import java.util.concurrent.atomic.AtomicInteger;

@WebListener
public class ActiveSessionListener implements HttpSessionListener {
    private static final AtomicInteger ACTIVE = new AtomicInteger();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        ACTIVE.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        ACTIVE.decrementAndGet();
    }

    public static int activeSessions() {
        return ACTIVE.get();
    }
}
```

This counter only tracks a single JVM and classloader. With multiple Tomcat instances, each node maintains its own counter; this is not a cluster-wide session count. When the application reloads, static counters reset. Production metrics should be tagged by node/context and aggregated via proper monitoring systems.

## 15. Distinguishing Servlet scopes from framework scopes

Frameworks like Spring define request scope, session scope, and application scope. These can map onto Servlet requests, `HttpSession`, and `ServletContext`, though bean lifecycles, proxies, and injection mechanics belong to the framework.

For example:

- A Spring request-scoped bean is typically resolved per active request.
- A Spring session-scoped bean typically binds to the active session.
- A Spring application-scoped bean typically binds to the web application's `ServletContext`.

Do not assume every Spring singleton bean is application-scoped in the sense of being shared across every application in Tomcat. A singleton usually means one instance per Spring `ApplicationContext`; a single Tomcat running multiple web applications can host multiple independent Spring `ApplicationContext` instances.

When using a framework, understand both Servlet scopes and framework scopes. A singleton bean holding mutable state can be accessed concurrently by many request threads. Injecting a request-scoped bean into a singleton typically requires a proxy or provider to resolve the right instance per active request.

## 16. Sessions in multi-node environments

When running multiple Tomcat instances behind a load balancer, session scope raises a key question: which node will receive the user's next request, and will that node find the session?

Common strategies:

1. **Sticky sessions / session affinity:** the load balancer pins a client/session to one node for a period. This reduces the need to replicate every session change, though a node crash loses sessions lacking persistence/replication.
2. **Session replication:** nodes synchronize session state across a cluster. Requires accounting for serialization, network overhead, latency, and class compatibility across nodes.
3. **External session store:** sessions reside in an external store like a distributed cache or database via integration. Any node can read shared state, though latency, availability, and concurrency must be managed.
4. **Stateless applications:** avoid keeping business state in sessions; each request carries valid authentication tokens and required data is fetched from shared stores. This lowers affinity coupling without eliminating all server-side state.

Tomcat provides different Session Managers and clustering mechanisms across versions. Configure `Manager`, `Cluster`, replication, and persistence strictly according to your exact version's documentation rather than copying legacy snippets blindly. When session attributes require serialization, stored objects must satisfy serialization rules and remain class-compatible across nodes.

Sticky sessions alone do not provide complete high availability. If a node fails abruptly while sessions live solely in its heap, users may need to log in again or lose session state. For critical data such as orders, payments, or access permissions, the database must remain the durable source of truth; sessions should only hold transient state or references.

## 17. Boundaries between session and application in a cluster

Application scope lives in the memory of one `ServletContext` inside one JVM. With three Tomcat nodes, each node holds its own `ServletContext` and application attributes; there is no automatic synchronization between them.

Session scope can be configured as sticky, replicated, or externalized. Regardless of strategy, never assume objects in application scope travel with sessions or synchronize across nodes. A cache inside `ServletContext` requires its own invalidation or refresh policy; do not expect session replication to synchronize caches.

When multiple nodes update shared data concurrently, use a data store or coordination system with clear semantics. Static fields, `synchronized`, and `ConcurrentHashMap` only resolve concurrency within a single JVM/classloader; they do not establish cluster-wide locks or shared state.

## 18. Common bugs from choosing the wrong scope

| Symptom | Possible cause | Resolution |
|---|---|---|
| User A sees User B's data | User-specific data stored in `ServletContext` or shared static mutable field | Move to session/request scope or user-keyed data store; audit cache keys |
| Data vanishes after redirect | Stored in request attribute, then redirect issued a new request | Use session flash attributes or persist server-side and pass a reference |
| Two tabs updating cart drop items | Concurrent requests mutating the same session object | Synchronize operations, use immutable updates, or use database transactions |
| Sessions vanish after deploy/restart | Sessions lived only in memory or Context reloaded | Determine persistence needs; use external session store/replication or stateless design |
| Users forced to re-login on node switch | Sticky sessions disabled or sessions not shared | Check affinity, replication/external store, and session cookies |
| Heap grows with user count | Sessions hold large objects or overly long timeouts | Trim session payloads, set timeouts, monitor session counts and heap |
| Thread count grows after reload | Executors/timers/background threads not stopped on Context destruction | Clean up in lifecycle listeners and bind executors to lifecycle |
| Caches diverge across nodes | Treated `ServletContext` attributes as cluster-shared state | Use a distributed cache or synchronized invalidation mechanism |
| Request attribute missing at destination | Used redirect instead of forward, or code issued a new request | Use forward/include to stay in the same request; use another mechanism across redirects |

## 19. Monitoring and inspecting scopes

In operations, observe each scope with appropriate metrics:

| Scope | Useful metrics/logs | Operational questions |
|---|---|---|
| Request | Request count, latency, error rate, async timeouts, correlation ID | Which requests are slow or failing? Is attribute/context propagation broken? |
| Session | Active session count, creation/destruction rates, timeouts, session size, replication failures | Are sessions growing unbounded? Are users losing sessions across nodes? |
| Application | Context startup/reload, cache size/hit rate, executor state, resource lifecycle | Is cache memory unbounded? Are resources released on undeploy? |

Tomcat can expose session manager metrics via JMX depending on the Manager and version. Metrics like active sessions, max active sessions, session creation/expiration counts, and processing time highlight trends. Cluster-wide totals require aggregating across nodes or querying external session management systems.

Never log session IDs, cookies, tokens, or personal data. When correlating logs by session, use a masked or hashed reference compliant with security policy, ensuring logged values cannot be used to hijack sessions.

## 20. Scope selection checklist

- Data needed only during a single execution and across forward/include: use request attributes.
- Data needed across multiple requests from the same user: consider session scope.
- Data shared across requests within one web application: consider `ServletContext`/application scope.
- Data needing to survive restarts or deployments: store in durable persistence rather than request/session/application memory alone.
- Data needing to be shared across Contexts or Tomcat nodes: use a shared service/data store with explicit contracts.
- Every mutable object in session/application scope must have a concurrency strategy.
- Never retain request/response objects or thread-locals across lifecycle boundaries.
- Protect session IDs, rotate IDs after authentication, and invalidate on logout.
- Clean up executors, timers, listeners, and resources when the Context stops.
- Monitor session count, session size, cache size, request latency, and lifecycle events.

Request, session, and application scopes define three distinct data lifetimes in a Servlet web application. Request scope carries data through a single execution; session scope preserves per-user session state; application scope shares data within one Context. By choosing the right scope, managing concurrency, and respecting Context/JVM/node boundaries, Tomcat applications avoid data leaks, state corruption, and resource issues in production.
