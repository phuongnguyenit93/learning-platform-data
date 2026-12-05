# Relationship Between Session, Repository, HttpSession, and WebSession

HTTP does not automatically remember state between two requests. The browser sends an independent request for each access, so the application needs a mechanism to recognize subsequent requests belonging to the same working session. A **Session** is that working session: a time-bounded dataset identified by a session identifier (session ID). The browser usually keeps this ID in a cookie; the session data is stored on the server side.

Spring Session manages the lifecycle and storage location of session data. It decouples the part of the application using the session from how the session is stored, enabling multiple Spring instances to read and update the same session via Redis, JDBC, or another supported store. To understand how the components collaborate, it is necessary to distinguish four concepts: `Session`, repository, `HttpSession`, and `WebSession`.

## 1. Session Is the Data of a Working Session

In Spring Session, `org.springframework.session.Session` is the abstraction describing a session. A session typically has:

- **ID**: the session identifier; this is the value the client sends back in subsequent requests.
- **Creation time**: the timestamp when the session was created.
- **Last accessed time**: the timestamp when the session was most recently accessed.
- **Max inactive interval**: the maximum period of inactivity before the session expires.
- **Attributes**: name–value pairs that the application stores in the session, such as a cart ID or part of login state.

A session is logical application data, not synonymous with a cookie or a TCP connection. The cookie usually carries only the session ID. When receiving the ID, the server uses it to look up session data in the repository. If the client does not send a valid ID, or the session has expired or been deleted, the application can create a new session when needed.

A session should not be treated as the storage location for all user data. Profile data, orders, and long-lived business information still belong in an appropriate database. Sessions are suited for short-lived state tied to an interaction flow, and should be kept small enough to reduce the cost of reading, writing, serialization, and transferring data across instances.

## 2. Repository Manages Creating, Reading, Saving, and Deleting Sessions

The repository is the boundary between the session model and the storage mechanism. For Servlet applications, Spring Session provides the synchronous abstraction `SessionRepository<S extends Session>`. Its core operations include:

```java
public interface SessionRepository<S extends Session> {
    S createSession();
    void save(S session);
    S findById(String id);
    void deleteById(String id);
}
```

Applications typically do not call these methods directly in controllers. Spring Session's integration component invokes the repository when it needs to create a session, restore a session from an ID, save changes, or delete a session. The repository determines how a session is converted into stored data and how that data is retrieved.

One implementation may store sessions in Redis; another implementation may use JDBC. When instances connect to a shared repository, instance A can create or update a session and instance B can look up that same session using the same ID. This frees session state from depending on a single process's private memory.

For reactive applications, Spring Session provides `ReactiveSessionRepository<S extends Session>`. Operations return reactive types such as `Mono` so accessing the data store does not force WebFlux processing threads to block a thread:

```java
public interface ReactiveSessionRepository<S extends Session> {
    Mono<S> createSession();
    Mono<Void> save(S session);
    Mono<S> findById(String id);
    Mono<Void> deleteById(String id);
}
```

Therefore, the repository is neither the session itself nor Redis or the database. It is the abstraction providing operations on sessions; concrete implementations connect that abstraction to the storage backend.

## 3. HttpSession Is the Servlet Session API

`jakarta.servlet.http.HttpSession` (or `javax.servlet.http.HttpSession` in older Servlet generations) is the familiar API used by Servlet and Spring MVC applications. Controllers can call `getAttribute`, `setAttribute`, `removeAttribute`, `invalidate`, or `setMaxInactiveInterval` without needing to know whether the data lives in the servlet container's memory or in Redis.

Spring Session connects this API to the repository via `SessionRepositoryFilter`. The filter places a request wrapper around the Servlet request. When application code calls `request.getSession()` or receives `HttpSession` in a controller, the wrapper supplies an `HttpSession` object managed by Spring Session. Operations on `HttpSession` are translated into operations on the corresponding `Session` object in the repository.

Typical processing flow:

1. The browser sends a request accompanied by a cookie containing the session ID.
2. `SessionRepositoryFilter` uses `HttpSessionIdResolver` to extract the ID from the request, typically via a cookie.
3. The filter looks up the session in the repository. If no valid session is found, a new session is created when the application requests session creation.
4. The application continues using the familiar Servlet `HttpSession` API.
5. When attributes or metadata change, Spring Session tracks the changes and saves the session according to the configuration's flush mechanism, typically during response completion.
6. A subsequent request may hit a different instance. That instance uses the same repository to reload the session by ID.

```mermaid
flowchart TD
    B[Browser: cookie containing session ID] --> F[SessionRepositoryFilter]
    F --> H[HttpServletRequest / HttpSession]
    H --> A[Spring MVC Application]
    F <--> R[SessionRepository]
    R <--> S[(Shared Redis or JDBC)]
    A --> H
```

Example Redis configuration for a Servlet application:

```java
@Configuration
@EnableRedisHttpSession
class ServletSessionConfiguration {
    // The application needs a configured RedisConnectionFactory.
}
```

`@EnableRedisHttpSession` enables Spring Session integration with Redis and registers the filter managing `HttpSession`. In a Spring Boot application, `RedisConnectionFactory` is typically provided from the application's Redis connection configuration. If using JDBC, choose the corresponding Spring Session JDBC configuration and prepare the `DataSource` and schema required by the version in use.

Controllers still operate via `HttpSession`:

```java
@GetMapping("/cart")
public String cart(HttpSession session) {
    Integer count = (Integer) session.getAttribute("itemCount");
    session.setAttribute("itemCount", count == null ? 1 : count + 1);
    return "cart";
}
```

The controller does not need to know whether the `itemCount` attribute is stored in Redis or JDBC. An important requirement is that `SessionRepositoryFilter` must be applied before other filters or components that may access the session; if a component reads the session before the filter, it may inadvertently use the servlet container's session instead of the one managed by Spring Session.

## 4. WebSession Is the Spring WebFlux Session API

WebFlux applications do not use `HttpSession` as their primary session API. WebFlux provides `org.springframework.web.server.WebSession`, accessed from `ServerWebExchange`. Obtaining the session is a reactive operation: `ServerWebExchange.getSession()` returns `Mono<WebSession>`.

`WebSession` provides the ID, attributes, creation and last-accessed times, max idle time, as well as save, invalidate, and change-ID operations. A `WebSessionStore` is responsible for finding or creating a `WebSession` for the request. Spring Session integrates this layer with `ReactiveSessionRepository`, allowing `WebSession` data to reside in a shared store.

Example Redis configuration for WebFlux:

```java
@Configuration
@EnableRedisWebSession
class ReactiveSessionConfiguration {
    // The application needs a configured ReactiveRedisConnectionFactory.
}
```

Example of using a session in a WebFlux handler:

```java
@GetMapping("/cart")
public Mono<String> cart(ServerWebExchange exchange) {
    return exchange.getSession().flatMap(session -> {
        Map<String, Object> attributes = session.getAttributes();
        Integer count = (Integer) attributes.get("itemCount");
        attributes.put("itemCount", count == null ? 1 : count + 1);

        return session.save().thenReturn("Cart updated");
    });
}
```

The snippet operates on `WebSession` inside a reactive chain and returns a `Mono`. Do not call `block()` to wait for the session in a normal WebFlux request, as doing so can block the processing thread and defeat the benefits of the reactive model.

## 5. How Do the Four Concepts Connect?

| Concept | Layer | Role | Where Does It Usually Appear? |
|---|---|---|---|
| `Session` | Spring Session data model | Represents data and metadata of a session | Inside Spring Session and repository |
| `SessionRepository` | Synchronous storage abstraction | Creates, finds, saves, and deletes `Session` | Servlet integration |
| `HttpSession` | Servlet API | Interface for Servlet application code to manipulate sessions | Spring MVC and Servlet apps |
| `WebSession` | Spring WebFlux API | Reactive interface for WebFlux apps to manipulate sessions | WebFlux |

In a Servlet application, `HttpSession` is the interface seen by controllers; `SessionRepositoryFilter` connects that interface to `SessionRepository`; the repository reads and writes `Session` objects in the data store. In a WebFlux application, `WebSession` is the interface seen by handlers; `WebSessionStore` connects it to `ReactiveSessionRepository`; the reactive repository saves and restores session data.

```mermaid
flowchart LR
    subgraph Servlet[Servlet Application]
        H[HttpSession] --> F[SessionRepositoryFilter]
        F --> SR[SessionRepository]
    end
    subgraph Reactive[WebFlux Application]
        W[WebSession] --> WS[WebSessionStore]
        WS --> RR[ReactiveSessionRepository]
    end
    SR --> D[(Session data store)]
    RR --> D
```

The two branches above describe two distinct integration paths. `HttpSession` and `WebSession` are not interchangeable names for the same interface: they belong to two different request-processing models with different API styles and lifecycle management. Do not cast an object from one API to the other. If a system contains both Servlet and WebFlux applications, sharing sessions between the two parts must be explicitly designed around repository, data format, namespace, ID resolution, and cookies; do not assume that merely pointing both to the same Redis will make every detail compatible.

## 6. Operational Points to Watch

**The Session ID is sensitive information.** Anyone holding a valid ID may have the ability to use the corresponding session. When using cookies, enable HTTPS and configure appropriate attributes such as `Secure`, `HttpOnly`, and `SameSite`. Never write session IDs into public logs, URLs, or unprotected analytics data. `HttpSessionIdResolver` allows Spring Session to define how IDs are received and sent; cookies are the common choice for browsers, while a header resolver may suit some API clients.

**Cookie lifetime and session lifetime are two different things.** The cookie dictates how long the browser keeps and sends the ID; session inactivity timeout dictates how long the server continues accepting the session data. For Servlet, `HttpSession.setMaxInactiveInterval` takes seconds. For WebFlux, `WebSession.setMaxIdleTime` takes a `Duration`. The store's TTL configuration must match the session expiration policy.

**A shared store solves local state, but does not automatically solve all concurrency conflicts.** Two concurrent requests can read the same value and then write two different results. How saves, flushes, and updates are handled depends on the repository and configuration; do not assume every read–modify–write operation is atomic. Avoid storing large mutable objects or data requiring complex transactions in the session. With Redis or JDBC, also verify the serialization strategy, compatibility across application versions, and attribute sizes.

**Logout must invalidate the session.** In Servlet, applications typically call `HttpSession.invalidate()`. In WebFlux, call `WebSession.invalidate()` and continue the reactive chain returned by the method. Upon successful authentication, rotate the session ID according to the stack's appropriate mechanism to mitigate session fixation risks. Client-side cookie removal and repository-side data deletion must align properly with the active resolver and configuration.

When testing a multi-instance deployment, create a session via instance A, resend the same cookie or ID through instance B, and verify B can read the saved data. Continue testing session TTL expiration, logout on one instance followed by access on another instance, ID rotation after authentication, and concurrent requests updating the same attribute. These tests validate both the path from API to repository and the real-world behavior of the shared data store.

## 7. Choosing the Right API for Your Application

- For Spring MVC or Servlet applications, use `HttpSession` in application code and configure Spring Session to connect it to an appropriate `SessionRepository`.
- For Spring WebFlux, use `WebSession` and reactive types; configure `ReactiveSessionRepository` and the corresponding `WebSessionStore`.
- Choose Redis, JDBC, or another implementation based on latency requirements, durability, operations, and infrastructure. Changing the repository should not force controllers to know storage details.
- Put only short-lived data needed for subsequent requests into the session; treat timeout management, serialization, ID security, and concurrency behavior as part of the design.

Once these boundaries are clear, you can read Spring Session's architecture in a consistent way: the API (`HttpSession` or `WebSession`) is how the application interacts with the session; the repository manages saving and retrieval; `Session` is the session data handled by the repository; and a store like Redis or JDBC holds the data so instances can access it together.
