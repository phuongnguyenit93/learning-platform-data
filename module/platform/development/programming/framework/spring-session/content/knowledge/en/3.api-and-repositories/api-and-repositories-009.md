# Repositories, the Web Integration Layer, and Session ID Generation

Spring Session separates session management into three components with distinct responsibilities: **the repository that creates and persists session objects**, **the Servlet integration layer that exposes those sessions through the application's `HttpSession` API**, and **the session ID resolver that exchanges the session ID between browser and server**. Understanding this boundary properly lets you configure Redis or JDBC without rewriting controller code, while avoiding confusion between where sessions are stored and how session identifiers are transmitted.

## 1. The Big Picture

In a Servlet-based Spring MVC application, controllers typically call `request.getSession()` or receive `HttpSession` as a parameter. Spring Session preserves this programming model by placing a filter ahead of the rest of the request-processing chain. The filter extracts the session ID from the request, loads the session from the repository, and supplies an `HttpSession`-compatible object to application code.

```mermaid
flowchart TD
    C[Browser or API client] -->|Cookie or header containing session ID| F[SessionRepositoryFilter]
    F --> R[HttpSessionIdResolver<br/>reads ID from request]
    R -->|session ID| S[SessionRepository]
    S -->|Session or not found| F
    F --> H[HttpServletRequest / HttpSession wrapper]
    H --> SEC[Spring Security filter chain]
    SEC --> CTRL[Controllers and services]
    CTRL --> H
    H --> F
    F -->|save session on request completion| S
    F -->|set or expire cookie/header| R
    R --> C
```

Three questions must be answered separately:

1. **Where are sessions created and stored?** `SessionRepository` is responsible for creating, finding, saving, and deleting `Session` objects.
2. **How does the Servlet API obtain the session?** `SessionRepositoryFilter` bridges the repository with `HttpServletRequest`, `HttpServletResponse`, and `HttpSession`.
3. **How does the server know which ID belongs to the current request?** `HttpSessionIdResolver` reads the ID from a cookie or header and writes the ID back to the response when needed.

The repository does not decide whether the browser sends the ID via a cookie or a header. Nor does the resolver store session data. The filter coordinates those two components and lets the Servlet application use sessions through the familiar API.

## 2. The `Session` and `SessionRepository` Abstractions

Spring Session defines a store-independent API. The two foundational abstractions are `Session` and `SessionRepository` in the `org.springframework.session` package.

### `Session`

`Session` describes a session's state independently of Redis, JDBC, or local memory. A session object provides these core fields and operations:

- The session identifier via `getId()`.
- Creation timestamp and last accessed timestamp.
- Maximum inactive interval and ability to determine whether the session has expired.
- Reading, writing, listing, and removing attributes by name.

Attributes are application data bound to the session, such as a draft ID or the current step of a workflow. The repository persists the session's metadata along with these attributes according to its implementation. Applications should keep attributes small and easy to serialize, and avoid putting large entities or unnecessary secrets into sessions.

### `SessionRepository<S extends Session>`

`SessionRepository` is the generic storage contract. Its core operations are:

| Method | Role |
|---|---|
| `createSession()` | Creates a new session object with a fresh identifier and the repository's default expiration settings |
| `save(session)` | Persists session state to the data store |
| `findById(id)` | Looks up a session by ID; returns `null` when no valid session matches |
| `deleteById(id)` | Deletes a session by ID |

The type parameter `S` allows each repository to use an appropriate `Session` implementation class. Servlet-integrated application code usually does not call these methods directly because `SessionRepositoryFilter` handles loading and saving sessions. The direct API is useful when building custom infrastructure, administrative tools, or repository tests.

The example below illustrates the lifecycle through the repository API. The type `S` is determined by the injected repository; the example does not assume every store uses the same concrete session class.

```java
import org.springframework.session.Session;
import org.springframework.session.SessionRepository;

public class TemporaryFlowStore {
    public <S extends Session> String createFlow(
            SessionRepository<S> repository) {
        S session = repository.createSession();
        session.setAttribute("flow.step", "ADDRESS");
        session.setAttribute("flow.reference", "draft-4821");

        // When calling the repository API directly, the application explicitly saves changes.
        repository.save(session);
        return session.getId();
    }

    public <S extends Session> S loadFlow(
            SessionRepository<S> repository, String sessionId) {
        return repository.findById(sessionId);
    }

    public <S extends Session> void removeFlow(
            SessionRepository<S> repository, String sessionId) {
        repository.deleteById(sessionId);
    }
}
```

In a web application, do not manually call `save` after every `setAttribute` when working through a filter-managed `HttpSession`. The filter tracks the session during the request and saves changes via Spring Session's integration mechanism. The rule to call `save` in the example above applies when using `SessionRepository` directly.

## 3. Common Repository Types

### In-Memory Repository

`MapSessionRepository` stores sessions in an in-process memory map. It is useful for testing, small examples, or development environments where shared data is not needed. Each application instance has its own map; restarting the process loses stored sessions. Therefore, a map repository does not satisfy multi-instance session sharing in production.

### Redis Repository

Spring Session provides Redis-backed repositories. Sessions are stored in Redis so multiple application instances can read the same state when sharing compatible connection settings and namespaces. Depending on version and configuration, repository variants support indexing to look up sessions by attributes such as principal name.

Redis is a good fit when fast access is needed and Redis infrastructure is operated cleanly. You must plan TTLs, capacity, eviction policies, connection security, redundancy, and monitoring. Redis is the session store; the client's cookie or header still carries only the session ID.

### JDBC Repository

Spring Session provides a JDBC-backed repository to store sessions in a relational database. This can fit when an organization wants to leverage existing database infrastructure or operate sessions inside the same data governance ecosystem. In return, you must manage the schema, indexes, expired-session cleanup queries, read/write load, and database impact.

### Indexed Repositories

Some repositories implement `FindByIndexNameSessionRepository`, extending the basic contract to look up sessions by index name and value. A common case is finding sessions associated with an authenticated user via the principal name index. This capability is helpful for login session management, such as displaying or limiting concurrent sessions for the same account.

Not every repository supports every kind of index. Check the implementation in use and how it extracts the principal name. Indexed lookups require index data to be built and maintained properly; do not assume you can search arbitrary attributes for free.

| Repository | Storage Location | Best Used When | Things to Watch |
|---|---|---|---|
| `MapSessionRepository` | Process memory | Development and testing | Not shared across instances; data lost on process stop |
| Redis-backed repository | Shared Redis | Multiple instances needing fast session access | TTL, eviction, memory capacity, connections, and failover |
| JDBC-backed repository | Relational database | Preferring existing SQL infrastructure | Schema, indexes, cleanup jobs, and read/write load |

Choose a repository based on operational requirements and data lifecycle needs. Switching repositories does not require controllers to adopt Redis- or JDBC-specific APIs; the goal of the abstraction is to keep most application code independent of the storage implementation.

## 4. `SessionRepositoryFilter`: The Servlet Integration Layer

`SessionRepositoryFilter` bridges Spring Session and the Servlet API. In Spring Session Servlet configuration, this filter is registered under the standard bean name `springSessionRepositoryFilter`.

At the beginning of a request, the filter uses the resolver to extract session IDs from the request. For a discovered ID, the filter calls the repository to load the session. It then wraps the request and response so Servlet calls like `getSession()`, `getSession(false)`, `setAttribute()`, or `invalidate()` operate on the Spring Session-managed session.

During request processing, controllers and services continue using `HttpSession` as usual:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class WizardController {
    @PostMapping("/wizard/next")
    String next(HttpSession session) {
        Integer current = (Integer) session.getAttribute("wizard.step");
        int next = current == null ? 1 : current + 1;
        session.setAttribute("wizard.step", next);
        return "Moved to step " + next;
    }
}
```

When the request ends and the response is finalized, the filter persists session changes according to the repository's mechanism. If a new session was created, the resolver writes its identifier to the response. When a session is invalidated, the resolver is asked to expire the client-side identifier. Consequently, controllers never need to parse cookies, query Redis, or write JDBC session rows themselves.

The filter must run before filters that read the session. In particular, `SessionRepositoryFilter` needs to run ahead of the Spring Security filter chain so `SecurityContext` is loaded and saved through the Spring Session properly. Configuration annotations such as `@EnableRedisHttpSession` or `@EnableJdbcHttpSession` normally set up the necessary filter/repository infrastructure; avoid registering a duplicate filter manually if configuration already creates one.

The Servlet package name depends on the platform version. Spring Session 3.x uses Jakarta Servlet (`jakarta.servlet`); older generations belong to `javax.servlet`. Keep your Spring Session version aligned with Spring Boot, Spring Framework, and the application's Servlet container.

## 5. `HttpSessionIdResolver`: Exchanging Session IDs

`HttpSessionIdResolver` defines how Spring Session reads and writes the session ID at the HTTP boundary. The resolver contract has three operations:

- `resolveSessionIds(request)`: reads the list of session IDs from the current request.
- `setSessionId(request, response, sessionId)`: sends the session ID back to the client when creating or rotating an identifier.
- `expireSession(request, response)`: instructs the client to clear or expire the held session identifier.

The resolver handles only identifier transport. It does not create `Session` objects, determine repository TTLs, or store attributes. Those belong to the repository and the filter.

### Cookie Resolver

`CookieHttpSessionIdResolver` is the common choice for browsers. It reads the session ID from a cookie and writes the cookie to the response. A cookie is a reference value pointing to a server-side session; never place arbitrary business data or authentication secrets inside the session cookie.

Cookies are serialized by `CookieSerializer`. `DefaultCookieSerializer` lets you configure cookie name, path, domain, `HttpOnly`, `Secure`, `SameSite`, and browser-side cookie lifetime. Example configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieHttpSessionIdResolver;
import org.springframework.session.web.http.DefaultCookieSerializer;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Configuration
class SessionCookieConfiguration {
    @Bean
    HttpSessionIdResolver httpSessionIdResolver() {
        CookieHttpSessionIdResolver resolver =
                new CookieHttpSessionIdResolver();

        DefaultCookieSerializer serializer = new DefaultCookieSerializer();
        serializer.setCookieName("APPSESSION");
        serializer.setCookiePath("/");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");

        resolver.setCookieSerializer(serializer);
        return resolver;
    }
}
```

In production code, you can declare the bean variable directly as `DefaultCookieSerializer` if appropriate to avoid extra wiring. `Secure=true` instructs browsers to send the cookie only over HTTPS; HTTP development environments must be configured according to how they actually run. If the application sits behind a reverse proxy, configure trusted HTTPS proxy detection so cookies are not issued with wrong attributes.

`HttpOnly` prevents JavaScript from reading cookies via standard browser APIs, `Secure` restricts cookies to encrypted connections, and `SameSite` helps control cookie transmission in cross-site contexts. These attributes complement TLS, CSRF protection, domain/path policies, and access control; they do not replace the remaining security controls.

### Header Resolver

For clients that do not rely on automatic browser cookies, you can use `HeaderHttpSessionIdResolver` to exchange IDs over HTTP headers. Example built-in resolver for the `x-auth-token` header:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.session.web.http.HeaderHttpSessionIdResolver;
import org.springframework.session.web.http.HttpSessionIdResolver;

@Bean
HttpSessionIdResolver httpSessionIdResolver() {
    return HeaderHttpSessionIdResolver.xAuthToken();
}
```

Clients must read the ID from the response header and send it back in the matching header on subsequent requests. This approach generally fits native apps or API clients that manage headers explicitly. Browsers do not automatically attach a custom header the way they attach cookies, so frontends must manage the ID lifecycle explicitly.

Using a header resolver does not turn a session ID into a publicly sharable token. The session ID remains an authority-bearing credential: transmit it over TLS, keep it out of logs, analytics, and URLs, and clear it on the client upon logout. Using a header also does not automatically solve authentication, authorization, CORS, or CSRF; evaluate the full application security model.

### Custom Resolvers

An application can implement `HttpSessionIdResolver` when a custom cookie or header format is required. In that case, handle all three operations consistently: reading IDs, issuing IDs, and expiring IDs. A resolver that reads IDs without clearing stale cookies/headers can leave clients repeatedly sending invalid identifiers. Avoid writing a custom resolver if built-in cookie or header resolvers meet your needs.

## 6. Session ID Generation and Identifier Lifecycle

Session IDs are generated when the repository creates a new session. Specifically, `createSession()` returns a new `Session` object with an ID managed by the session/repository implementation. For example, `MapSession` uses a random identifier by default. The repository stores the session under that ID, and the filter uses the ID to retrieve the session on subsequent requests.

Here is the flow of responsibilities:

1. The application or Servlet API requests session creation.
2. `SessionRepositoryFilter` asks the repository to create a new session.
3. The repository returns a `Session` with a new ID.
4. The resolver writes the ID into a cookie or header in the response.
5. The client sends the ID back on the next request.
6. The resolver extracts the ID, and the filter calls `findById(id)` to load the session.

**The resolver is not the source of IDs.** `CookieHttpSessionIdResolver` and `HeaderHttpSessionIdResolver` merely transport the ID over HTTP. `CookieSerializer` formats cookies; it does not generate IDs. Generating a predictable string in a controller or deriving an ID from a username breaks unpredictability and enables session hijacking.

Session IDs must be unique and unpredictable so attackers cannot guess or enumerate another user's ID. Treat the ID as a bearer secret: anyone holding the ID may be able to resume that session unless other protections block it. Never send IDs in query strings, put them in links, log them in full, or share IDs across users.

### Rotating the ID After Authentication

After a user logs in or changes privilege levels, the application must defend against session fixation. Spring Security provides session fixation protection strategies; depending on the strategy, the current ID may be rotated or a new session created with valid attributes migrated over. Spring Session integrates with the Servlet API so ID-rotation operations propagate to both the repository and the resolver.

Do not store the session ID in a user profile or treat it as a stable business identifier. The ID can change during authentication and vanishes when the session expires or logs out. To identify users, use the principal/user ID from the authentication and business layers.

### Expiration and Logout

When a session expires or is deleted, `findById` may not find a session. Applications should treat that as a normal state: prompt for re-authentication or restore workflows from saved business data. On logout, invalidate/delete the session via the integration mechanism and let the resolver expire the cookie or clear the client-side identifier. Clearing the browser cookie without deleting the repository session leaves data behind until TTL cleanup; conversely, deleting the repository session while keeping an old cookie causes the next request to send an invalid ID.

Repository TTL and cookie lifetime are two related but separate settings. TTL determines how long the server retains the session; cookie lifetime determines how long the browser keeps the identifier. An expired cookie does not immediately delete server-side session data, and expired server-side session data turns any remaining cookie into an invalid reference.

## 7. Configuring Repository Integration

With Redis, Servlet configuration typically enables the repository via `@EnableRedisHttpSession`. A `RedisConnectionFactory` must be supplied by Spring or Spring Boot configuration. The example below shows how session timeout and a cookie resolver can be combined:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.session.data.redis.config.annotation.web.http.EnableRedisHttpSession;

@Configuration
@EnableRedisHttpSession(maxInactiveIntervalInSeconds = 1800)
class RedisSessionConfiguration {
    // RedisConnectionFactory is provided by application configuration.
    // HttpSessionIdResolver can be declared separately as in the cookie example above.
}
```

With JDBC, you can use `@EnableJdbcHttpSession` and supply a `DataSource` along with the matching Spring Session schema. Both configuration styles build the infrastructure so the filter connects the Servlet API to the repository. Annotation names and configuration attributes must match the Spring Session version in use.

In Spring Boot, starters and auto-configuration may configure part of this infrastructure automatically. Make it explicit who owns registering the repository, filter, and resolver. Avoid enabling auto-configuration while also manually registering duplicate filter or resolver beans with conflicting names or orders, as that can cause the filter to run twice or the wrong resolver to be picked.

## 8. Common Integration Mistakes

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Every request creates a new session | Client fails to send back the cookie/header, domain/path mismatch, or resolver reads the wrong name | Inspect request/response headers in a test environment and verify resolver configuration |
| Controller does not see the session created on the previous request | Filter not registered, wrong filter order, or instances using different repositories | Check `SessionRepositoryFilter`, filter order, cookies, and shared store config |
| Spring Security does not retain login state | Session filter runs after the Security filter chain or session is lost | Ensure the repository filter runs before Security and check repository/ID resolver |
| Browser does not send cookie with requests | Misconfigured `Secure`, `SameSite`, domain, path, or HTTPS proxy settings | Inspect actual cookie attributes and request scheme |
| Client keeps sending old ID after logout | Resolver fails to expire cookie/header or frontend did not clear stored header | Check `expireSession` and logout response |
| Some IDs fail to load after deployment | Sessions hit TTL, repository was cleared, or data is incompatible | Check TTLs, repository logs, and session data version changes |

When investigating, log cookie/header names and processing statuses while masking session ID values. The ID is a session access secret, not harmless diagnostic data.

## 9. Testing the Boundary Between Filter, Resolver, and Repository

An integration test should verify both ID transport and session data:

1. Send the first request without a session ID and call `getSession()`; confirm the response issues a cookie or header per the configured resolver.
2. Send a subsequent request with that cookie/header; confirm the filter reloads the same session and the controller reads the stored attribute.
3. Update the attribute; send another request and confirm the change persisted in the repository.
4. Invalidate the session or log out; confirm the resolver expires the client-side identifier and the repository stops returning the old session.
5. Use the same ID across two instances configured with the same repository; confirm the second instance reads the session created on the first.
6. Try an invalid or expired ID; confirm the application handles it as a missing session and leaks no internal details.

In unit tests, you can test resolvers separately with mock requests/responses and repositories with appropriate implementations. In integration tests, include the real `SessionRepositoryFilter` in the Servlet chain to catch filter-order, cookie, header, and persistence bugs. For Redis or JDBC, the test environment needs a matching store or a clearly configured test container; `MapSessionRepository` cannot prove multi-instance sharing behavior.

## 10. Design Principles

- Use `SessionRepository` as the storage abstraction; choose Redis, JDBC, or map based on operational requirements.
- Let `SessionRepositoryFilter` integrate the repository with the Servlet API and keep controller code using `HttpSession`.
- Choose `HttpSessionIdResolver` according to how clients exchange IDs: cookies for standard browsers, headers when clients actively manage headers.
- Let the repository/implementation generate IDs; never invent predictable IDs or treat IDs as user identifiers.
- Place the filter ahead of Spring Security, configure secure cookies, and align server-side TTLs with client experience.
- Thoroughly test creation, loading, saving, ID rotation, expiration, and logout; when running multiple instances, confirm they share the same repository and ID resolution rules.

When these layers are configured cleanly, the Servlet application only needs to work with `HttpSession`, the repository owns session data, the filter connects both sides, and the resolver manages session ID exchange. Separating these four roles cleanly makes a Spring Session application easy to switch storage backends for, easy to test, and reliable when running across multiple instances.
