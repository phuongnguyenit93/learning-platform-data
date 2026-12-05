# SessionRepositoryFilter and Replacing HttpSession via Request Wrapper

Servlet applications typically use `HttpSession` to hold login state, shopping carts, or working state across multiple requests. By default, the Servlet container manages sessions in memory or in a store private to each server. When deploying multiple instances, that data may not be shared. Spring Session solves this problem by storing sessions through a shared `SessionRepository` such as Redis or JDBC, while preserving most of the Servlet API that application code already uses.

The component that bridges these two worlds is `SessionRepositoryFilter`. The filter intercepts requests before they enter Spring Security, `DispatcherServlet`, and application components. It wraps the request and response so that calls to `HttpServletRequest.getSession()` work with the session managed by Spring Session instead of the container's local session.

## 1. Role of SessionRepositoryFilter

`SessionRepositoryFilter<S extends Session>` is a Servlet filter that uses `SessionRepository<S>` to load, create, save, and delete sessions. The filter creates a compatibility boundary between the Servlet API and the Spring Session data store.

When a request enters the application, the high-level processing flow is as follows:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as SessionRepositoryFilter
    participant R as SessionRepository
    participant C as Filter chain and application

    B->>F: Request with cookie/session ID
    F->>F: HttpSessionIdResolver reads session ID
    F->>R: findById(session ID)
    R-->>F: Session or not found
    F->>F: Wrap HttpServletRequest and HttpServletResponse
    F->>C: Forward wrapped request down the filter chain
    C->>C: getSession(), getAttribute(), setAttribute()
    C-->>F: Finish processing response
    F->>R: Save changes or delete session
    F-->>B: Response and session cookie if needed
```

The exact details of when flushing and committing occur depend on `FlushMode`, `SaveMode`, and the repository in use. The core point is that components downstream of the filter see an `HttpSession` controlled by Spring Session; the repository determines where the data is stored.

If the request carries a valid session ID, the filter uses `HttpSessionIdResolver` to extract the ID and asks the repository to find the session. If there is no valid session, the application can proceed without a session or create a new session when code calls `getSession()`/`getSession(true)`. When a new ID needs to be sent back to the browser, the resolver writes the appropriate cookie or header to the response.

## 2. How the Request Wrapper Replaces HttpSession

In the Servlet API, `HttpServletRequest` provides familiar methods such as `getSession()`, `getSession(boolean)`, `getRequestedSessionId()`, and `changeSessionId()`. `SessionRepositoryFilter` wraps the request with a wrapper based on `HttpServletRequestWrapper`. The wrapper provides a Servlet-compatible `HttpSession` object mapped to Spring Session's `Session` object.

When a downstream controller or filter calls `request.getSession()`, the wrapper performs the following main tasks:

1. Checks whether the session has already been loaded from the repository during the current request.
2. If a valid session exists, returns the `HttpSession` object representing that session.
3. If none exists and the call allows creating a new one, asks the repository to create a new session and returns the corresponding wrapper.
4. If `getSession(false)` is called and no session exists, returns `null` without creating a new session.
5. Delegates operations such as `getAttribute`, `setAttribute`, `removeAttribute`, `invalidate`, and `setMaxInactiveInterval` to the session managed by Spring Session.

As a result, application code usually does not have to depend directly on `RedisSession`, `JdbcSession`, or a specific session class. The following example still uses the normal Servlet API:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CartController {

    @PostMapping("/cart/start")
    ResponseEntity<String> startCart(HttpServletRequest request) {
        HttpSession session = request.getSession();
        session.setAttribute("cartStarted", Boolean.TRUE);
        session.setMaxInactiveInterval(30 * 60);
        return ResponseEntity.ok("Cart session started");
    }

    @PostMapping("/cart/check")
    ResponseEntity<Boolean> checkCart(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return ResponseEntity.ok(false);
        }
        return ResponseEntity.ok(
                Boolean.TRUE.equals(session.getAttribute("cartStarted")));
    }
}
```

The first request creates a session if one does not exist and writes an attribute. The subsequent request sends the session ID cookie; the filter reloads the same session from the repository, so the controller can read the saved attribute. The example assumes the request is sent with cookies managed by the browser.

### Difference Between getSession() and getSession(false)

| Call | Valid session exists | No session |
|---|---|---|
| `getSession()` | Returns the existing session | Creates a new session and returns it |
| `getSession(true)` | Returns the existing session | Creates a new session and returns it |
| `getSession(false)` | Returns the existing session | Returns `null` |

For endpoints that only check login status, `getSession(false)` is usually more appropriate because it avoids creating empty sessions for every request. For endpoints that start a workflow requiring state persistence, `getSession()` may be the right choice.

## 3. Response Wrapper and Session ID Lifecycle

The filter also wraps `HttpServletResponse` with a wrapper based on `HttpServletResponseWrapper`. The response wrapper coordinates with `HttpSessionIdResolver` to ensure the session ID is sent back to the client at the right time, before the response commits and headers can no longer be modified.

The resolver is responsible for reading the ID from the request and writing or removing the ID on the response. The most common approach is via a cookie through `CookieHttpSessionIdResolver`; Spring Session also provides a header-based resolver for certain API applications. With the common default cookie configuration, the cookie name is `SESSION`; applications can customize the cookie name and attributes.

Common scenarios:

- **Creating a new session:** the repository creates the session; when the response needs to issue the ID, the resolver writes a cookie or header containing the ID.
- **Using an existing session:** the browser sends the ID on the next request; the resolver reads the ID so the filter can load the session.
- **Logout or invalidation:** the session is marked invalid and the repository deletes the data; the resolver signals cookie expiration so the browser stops sending the old ID.
- **Changing the session ID:** when the application or Spring Security calls `changeSessionId()` according to session fixation protection policy, the wrapper coordinates with the repository and resolver so the new ID is used for subsequent requests.

A session ID is a bearer credential. Protect cookies with HTTPS and appropriate attributes such as `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain`. Do not place session IDs in URLs or logs. If the application uses a header instead of a cookie, protect that header just like a credential.

## 4. Registering the Filter in a Servlet Application

The filter must be registered and run before any component that needs to use `HttpSession`. In particular, Spring Security often reads or writes `SecurityContext` in the session; if the security filter runs before `SessionRepositoryFilter`, it may inadvertently use the container's local session.

### 4.1. Spring Boot Applications

When using the corresponding Spring Session starter for Redis or JDBC, Spring Boot can auto-configure the repository and register the filter based on dependencies and application configuration. Example of Java-style Redis configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class SessionConfiguration {
    // Requires a RedisConnectionFactory in the application context.
}
```

With JDBC, you can use `@EnableJdbcHttpSession` together with a `DataSource` and the appropriate Spring Session schema. In a Spring Boot application, check the documentation for the Spring Boot/Spring Session version in use to confirm which auto-configuration owns the repository and filter. Avoid enabling Boot's auto-registration while also manually registering another filter for the same repository.

### 4.2. Servlet Applications Without Boot Auto-Configuration

For traditional Servlet applications, Spring Session provides `AbstractHttpSessionApplicationInitializer` to register a filter named `springSessionRepositoryFilter` and map it to application requests. Example:

```java
import org.springframework.session.web.context.AbstractHttpSessionApplicationInitializer;

public class SessionInitializer
        extends AbstractHttpSessionApplicationInitializer {
}
```

The Spring configuration class containing `@EnableRedisHttpSession` or `@EnableJdbcHttpSession` must be loaded into the appropriate application context. The initializer is responsible for wiring Spring Session's filter into the Servlet container.

If registering manually with `DelegatingFilterProxy`, the target bean name must point to `springSessionRepositoryFilter`. The filter mapping must cover all URLs that need sessions and must come before Spring Security and any other filters that call `getSession()`. Duplicate registration or incorrect ordering is a common cause of an application having two different sessions within the same request.

## 5. Filter Order and Wrapper Scope

The Servlet container invokes filters in mapping/registration order. `SessionRepositoryFilter` needs to come before:

- The Spring Security filter chain if the security context is stored in `HttpSession`.
- Custom filters that read or write the session.
- `DispatcherServlet` and controllers that use `HttpSession`.
- Logging or tracing components if they need to read session metadata.

Conceptual order example:

```text
Servlet container
  └─ SessionRepositoryFilter
       └─ Spring Security filter chain
            └─ Application filters
                 └─ DispatcherServlet
                      └─ Controller / Service
```

The wrapper is only effective for components downstream of the filter in the same request processing chain. A filter running before it will see the session managed by the container. Similarly, a servlet or endpoint outside the filter's mapping may not use the Spring Session repository. Therefore, inspect the entire request path, not just the controller.

Do not create a container session by calling server-specific APIs and assume Spring Session will automatically synchronize it with the repository. Use the wrapped `HttpServletRequest` and standard Servlet APIs within the filter's scope.

## 6. Saving Sessions and When Changes Are Written to the Repository

The wrapper provides the same experience of using `HttpSession` as before, while the session is stored in the repository. When changes are written to the data store depends on the flush/save configuration and repository type.

### FlushMode

`FlushMode` controls when session changes are pushed to the repository:

| Mode | General meaning | When appropriate |
|---|---|---|
| `ON_SAVE` | Batches changes and saves when the session is committed/saved at the end of the request lifecycle | Usually suitable for normal request processing, reducing write operations |
| `IMMEDIATE` | Pushes changes to the repository immediately as updates happen | When changes must be written earlier during request processing, accepting more write operations |

### SaveMode

`SaveMode` controls how the repository detects and saves session attributes:

| Mode | Behavior |
|---|---|
| `ON_SET_ATTRIBUTE` | Saves attributes assigned via `setAttribute` or updated through the corresponding mechanism |
| `ON_GET_ATTRIBUTE` | Can also save accessed attributes, useful when mutable objects are modified after being read |
| `ALWAYS` | Saves all attributes according to the repository's policy |

If you store a mutable object in the session and modify that object directly without calling `setAttribute` again, the change-detection mode may affect whether the update is saved. For predictability, prefer immutable objects or call `setAttribute` after making changes. Only choose a broader save mode when you understand the serialization and write costs.

The response wrapper coordinates committing the session with the response. When the response is flushed or committed, the cookie header must be set before headers are sent. Therefore, do not write a downstream filter that commits the response and then tries to change the session ID or cookie.

## 7. How SessionRepositoryFilter Works with Spring Security

Spring Security can store `SecurityContext` in `HttpSession` through `SecurityContextRepository`. When `SessionRepositoryFilter` precedes the security filter chain, Spring Security's session read/write operations go through the wrapper and are stored in the Redis/JDBC repository.

This allows subsequent requests to hit a different instance and still load the security context from the same shared session store. However, this only works when all instances use the same repository, namespace/schema, compatible serializers, and consistent cookie configuration.

Spring Security's session fixation protection strategies may change the session ID after authentication. The wrapper needs to receive the ID change call so the resolver sends the new ID back to the client. Do not hold onto the old session ID in application variables or client-side caches after the authentication flow has changed the ID.

If using stateless authentication with bearer tokens and not storing `SecurityContext` in `HttpSession`, the application may not need to create a session for that request. Configure the security policy and `SessionCreationPolicy` appropriately to avoid unintended session creation.

## 8. Limitations to Understand When Replacing HttpSession

Spring Session maintains compatibility with the Servlet API, but that does not mean every feature tied to container sessions automatically behaves identically.

- **Container session listeners:** `HttpSessionListener` or server-specific session management mechanisms may not fully observe the lifecycle of sessions managed by Spring Session. For lifecycle logic, consider using Spring Session events such as `SessionCreatedEvent`, `SessionDeletedEvent`, and `SessionExpiredEvent`.
- **Session attributes:** stored attributes must be serializable according to the repository/backend in use. Non-serializable objects or objects depending on resources like sockets, streams, or requests can cause errors when saving.
- **Objects in session:** avoid storing large objects, short-lived objects, or data subject to concurrent modification. Prefer storing identifiers and small required data.
- **Async/background work:** do not retain request/session objects for arbitrary use after the request has completed. Pass the necessary business data to the background task and use a controlled service/repository if the session needs updating.
- **Concurrent requests:** multiple requests may read the same session and write changes nearly simultaneously. Do not treat the session as a transaction mechanism or synchronization lock for business data.
- **Components running before the filter:** filters running before `SessionRepositoryFilter` can access the container session. Reorder filters or move session reads after the filter.
- **Multiple applications sharing a store:** use separate Redis namespaces or table/schema configurations to prevent session collisions between applications that do not share the same security domain.

## 9. Testing HttpSession Replacement

A controller test using `MockHttpSession` can verify controller logic, but it is not enough to prove that `SessionRepositoryFilter` actually delegates sessions to Redis/JDBC. Integration tests through the filter and a real repository are needed.

Basic scenarios:

1. Start the application with `SessionRepositoryFilter` and a test repository.
2. Send a request that creates a session, writes an attribute, and captures the session ID cookie from the response.
3. Send a subsequent request with that cookie; verify the previous attribute is read back.
4. Verify `getSession(false)` returns `null` when no valid cookie is present and does not automatically create a session.
5. Call an invalidation endpoint; verify the session is no longer loaded on the next request and the cookie is cleared/expired.
6. Verify the session ID changes after the authentication flow if the application uses session fixation protection.
7. Run two instances sharing the same repository; create a session via instance A, send the cookie to instance B, and verify the data is read correctly.
8. Verify a committed response still includes the new session cookie when the request creates a session during processing.

For Servlet testing, you can use `MockMvc` with the filter in the test context or start an embedded Servlet container to verify actual filter ordering and cookies. For Redis/JDBC, use an appropriate test container or database to verify serialization, TTL, and cross-instance reading.

## 10. Common Errors and How to Diagnose Them

| Symptom | Common cause | How to check |
|---|---|---|
| Every request creates a new session | Cookie is not sent back, resolver fails to read the cookie/header, or filter mapping is missing the URL | Inspect request/response cookies, domain/path/SameSite, and filter mapping |
| Spring Security does not preserve login | Security filter runs before `SessionRepositoryFilter` or security context is not saved to session | Check filter order and `SecurityContextRepository` |
| Controller sees a session but repository has no data | Controller is using the container session because the request was not wrapped or the filter was misregistered | Inspect the filter chain, filter bean, and injected repository |
| New cookie does not appear | Response committed before session ID was set, or resolver/cookie policy misconfiguration | Check response flush timing and `HttpSessionIdResolver` configuration |
| Browser keeps sending old cookie after logout | Cookie was not expired due to mismatched path/domain or client still holds the cookie | Check cookie attributes when issuing and deleting |
| Serialization error when saving | Session contains an object incompatible with the serializer or an object with invalid references | Inspect stack trace, attribute types, and serializer configuration |
| Data lost under concurrent requests | Two requests write to the session nearly simultaneously or save mode misses mutable changes | Check how attributes are updated and concurrency handling design |
| Only some instances recognize the session | Instances use different repository/namespace/schema/cookie serializer configurations | Compare configurations across instances and test alternating requests |

When diagnosing, you can log the request correlation ID, instance name, repository type, and whether a session was present or absent. Avoid logging raw session IDs or authentication attribute values. If you need to correlate logs by session, use a hashed fingerprint with restricted log access.

## 11. Implementation Rules to Remember

- `SessionRepositoryFilter` is the bridge between the Servlet API and `SessionRepository`; the request wrapper makes `getSession()` use Spring Session's session.
- Register the filter for the right URLs and place it before Spring Security and every filter that accesses `HttpSession`.
- `getSession(false)` checks for an existing session without creating a new one; `getSession()` creates a session when needed.
- The response wrapper coordinates with `HttpSessionIdResolver` to issue, change, or remove the session ID via cookie/header.
- Understand `FlushMode` and `SaveMode` to predict when changes are saved and how mutable attributes are detected.
- Use Spring Session events when you need to observe the lifecycle of repository-managed sessions; do not rely solely on Servlet container listeners.
- Test through the filter and a real repository, including cookies, invalidation, ID rotation, concurrent requests, and two instances sharing data.
