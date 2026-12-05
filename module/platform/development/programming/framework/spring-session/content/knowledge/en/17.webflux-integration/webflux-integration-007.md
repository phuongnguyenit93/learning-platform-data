# Attributes, Access Time, Identifier Rotation, and Invalidation

In a Spring WebFlux application, a session is represented by `WebSession` and manipulated in a reactive model. Instead of calling a synchronous Servlet API like `HttpSession`, WebFlux code receives a `Mono<WebSession>` from `ServerWebExchange` and reads or updates state inside the reactive chain. Spring Session can persist `WebSession` to a shared store such as Redis so multiple instances can access the same session.

Common lifecycle operations include reading and writing attributes, inspecting the last accessed time, setting an idle timeout, changing the session ID, and invalidating the session. These operations affect authentication, security, and user state. Therefore, it is necessary to understand both the semantics of the `WebSession` API and how reactive operations are executed and persisted to the repository.

## 1. WebSession in WebFlux

`WebSession` is Spring WebFlux's session abstraction. A `WebSession` has:

- An ID used to identify the session.
- A creation time recording when it was created.
- A last access time recording the most recent access.
- A max idle time specifying the maximum period of inactivity.
- An attributes map holding application state.
- Reactive operations to rotate the ID, invalidate, and save the session.

In WebFlux, `ServerWebExchange` provides the session via `exchange.getSession()`, returning `Mono<WebSession>`. Application code must continue processing inside reactive operators such as `map`, `flatMap`, `doOnNext`, or `then`.

Basic flow:

~~~mermaid
flowchart TD
    A["HTTP request carrying session ID cookie"] --> B["WebSessionManager"]
    B --> C["WebSessionIdResolver reads ID"]
    C --> D["WebSessionStore / Spring Session repository"]
    D --> E["Mono<WebSession>"]
    E --> F["Controller or WebFilter"]
    F --> G["Read or update attributes"]
    F --> H["Rotate ID or invalidate"]
    G --> I["WebSessionManager saves when response completes"]
    H --> I
    I --> J["Response and session cookie"]
~~~

Spring Session WebFlux integrates with `WebSessionManager` and `WebSessionStore`. The concrete repository can be an in-memory store for experimentation or a reactive Redis repository to share data across multiple instances. The browser still sends the session ID via a cookie; the repository holds server-side session data.

Do not use Servlet-style `HttpSession` or `SessionRepositoryFilter` in pure WebFlux. The two stacks have different APIs and processing lifecycles. Applications must use `WebSession` and the corresponding reactive mechanisms.

## 2. Accessing the session without blocking the flow

Example reading several attributes and access timestamps:

~~~java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class SessionInfoController {

    @GetMapping("/api/session/info")
    Mono<Map<String, String>> sessionInfo(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> {
            String theme = session.getAttribute("theme");
            return Map.of(
                "theme", theme == null ? "system" : theme,
                "createdAt", session.getCreationTime().toString(),
                "lastAccessAt", session.getLastAccessTime().toString()
            );
        });
    }
}
~~~

Do not return the session ID to the frontend just to display session information. The ID is a sensitive credential and should be managed by the browser via an `HttpOnly` cookie.

`exchange.getSession()` returns a `Mono`, so accessing the session only runs when the reactive chain is subscribed to. In a WebFlux controller, the framework subscribes to the publisher returned from the handler. Do not call `block()` to obtain `WebSession` inside a controller or `WebFilter`; blocking can stall the event loop and reduce concurrency.

An endpoint that merely calls `exchange.getSession()` may ask WebFlux to find or create a `WebSession`. However, obtaining a session does not necessarily mean a new session has been saved or a new cookie has been issued. A session is typically saved once it is started or has changes needing persistence per `WebSessionManager`'s mechanism. If an endpoint needs no state, avoid creating or mutating sessions unnecessarily.

## 3. Reading and writing session attributes

`WebSession` exposes a `Map` via `getAttributes()`. You can read values by key and set new values with `put`:

~~~java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

record PreferenceRequest(String theme, String locale) {}

@PostMapping("/api/session/preferences")
Mono<Void> updatePreferences(
        @RequestBody Mono<PreferenceRequest> requestBody,
        ServerWebExchange exchange) {

    return requestBody.flatMap(request ->
        exchange.getSession().doOnNext(session -> {
            session.getAttributes().put("theme", request.theme());
            session.getAttributes().put("locale", request.locale());
        }).then()
    );
}
~~~

When you need to remove an attribute, use `remove`:

~~~java
return exchange.getSession()
    .doOnNext(session -> session.getAttributes().remove("temporaryState"))
    .then();
~~~

Session attributes are server-side state. Store only small, necessary data that can be serialized by the configured repository. With Redis, data types must be compatible with the serializer; if instances run multiple versions, data must remain readable across those versions.

Do not directly store `ServerWebExchange`, `ServerHttpRequest`, `ServerHttpResponse`, `DataBuffer`, `Flux`, `Mono`, Netty channels, connections, or objects tied to a single request. Such objects typically have short lifecycles, are unsuitable for persisting across requests, and may not be serializable.

For structured data, use small DTOs with stable field names and data types. Critical business data such as orders, account permissions, or balances must live in the business data store; the session should hold only references or appropriate temporary state.

## 4. Creation time and last access time

`WebSession` provides two timestamps:

- `getCreationTime()`: when the session was created.
- `getLastAccessTime()`: the most recent time the system recorded that the session was accessed.

Last access time is used to evaluate idle timeouts. When a request retrieves a session via `WebSessionManager`, the access timestamp is updated according to the session lifecycle. If the session is not accessed within the max idle time, it can expire and no longer be considered valid.

Do not update last access time manually by storing an application-defined attribute. `WebSessionManager` and the repository are responsible for tracking access time. Even a session-status endpoint may count as an access and refresh the idle timeout, depending on how the request obtains the session and how the repository is implemented.

Last access time is neither the most recent successful authentication timestamp nor an absolute lifetime. If business rules require re-authentication after an absolute period, the application must store a separate authentication timestamp and enforce that policy independently of the idle timeout.

Example recording the timestamp to return session information:

~~~java
Mono<String> lastAccessTime(ServerWebExchange exchange) {
    return exchange.getSession()
        .map(session -> session.getLastAccessTime().toString());
}
~~~

Avoid relying on last access time as the sole basis for security decisions requiring high precision. System clocks, request latency, how the repository updates timestamps, and when the response is saved can all affect actual observations.

## 5. Setting max idle time for a session

`WebSession` allows setting the maximum inactive interval with `setMaxIdleTime(Duration)`:

~~~java
import java.time.Duration;

Mono<Void> shortenSessionTimeout(ServerWebExchange exchange) {
    return exchange.getSession()
        .doOnNext(session ->
            session.setMaxIdleTime(Duration.ofMinutes(15))
        )
        .then();
}
~~~

In this example, the session is given a 15-minute idle timeout. If the session is not accessed during that interval, the repository can treat the session as expired. This value can be persisted with the session depending on the repository and integration.

You can read the value back via `getMaxIdleTime()`:

~~~java
Mono<Duration> currentIdleTimeout(ServerWebExchange exchange) {
    return exchange.getSession()
        .map(session -> session.getMaxIdleTime());
}
~~~

For global policy, configure the default timeout in Spring Boot/Spring Session configuration if supported by your version. Per-`WebSession` timeouts are suitable when a specific business flow needs a shorter or longer policy, such as a sensitive workflow.

When setting timeouts:

- Choose a duration aligned with data sensitivity and user experience.
- Do not set an infinite duration without a clear revocation and cleanup policy.
- Do not confuse idle timeout with the absolute lifetime of the session.
- Test that accessing a session refreshes `lastAccessTime` as expected.
- Verify the actual TTL in the reactive repository being used.

If a session uses a shorter duration than the default timeout, test across all instances to ensure the policy applies consistently. Do not let individual replicas set different timeouts for the same session type.

## 6. Rotating the session ID with changeSessionId

`WebSession` provides `changeSessionId()` to replace the current session's ID. This is an important operation after successful authentication or at a point where session fixation risk must be reduced.

Session fixation occurs when an attacker knows or controls the session ID before the victim logs in, and then attempts to keep using that ID after the user authenticates. Rotating the ID after authentication separates the pre-login session from the authenticated session.

Example:

~~~java
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

Mono<Void> rotateSessionId(ServerWebExchange exchange) {
    return exchange.getSession()
        .flatMap(WebSession::changeSessionId);
}
~~~

`changeSessionId()` returns `Mono<Void>`. This publisher must be included in the returned or composed reactive chain; merely calling the method without subscribing/composing may prevent the operation from running.

After the ID changes, `WebSessionManager` and `WebSessionIdResolver` update the cookie in the response per the integration mechanism. The frontend does not need to read the new ID from `Set-Cookie` itself. JavaScript should not be permitted to read `Set-Cookie` headers and should not store session IDs in `localStorage` or `sessionStorage`.

Rotating the ID does not mean changing the user, re-authenticating, or changing permissions. It only changes the session identifier. The application must still verify identity and check permissions on the backend.

### Combining with Spring Security

If using Spring Security WebFlux, the security stack's session fixation management mechanism may already perform session ID rotation during authentication. Check the configured session fixation and logout strategy before calling `changeSessionId` again manually.

Do not rotate the ID arbitrarily on every request. Rotate IDs at meaningful security boundaries, such as after login or privilege elevation, and test to avoid updating cookies or session state twice unexpectedly.

## 7. Invalidating a session

`invalidate()` makes the current session no longer valid. This operation should run when a user logs out or when the application revokes a session:

~~~java
Mono<Void> invalidateSession(ServerWebExchange exchange) {
    return exchange.getSession()
        .flatMap(WebSession::invalidate);
}
~~~

This is a reactive API, so `Mono<Void>` must be composed into the response pipeline. Do not call `invalidate()` and discard the publisher. Once invalidation completes, the session can no longer be used as a valid session.

`WebSessionManager` and `WebSessionIdResolver` collaborate to handle the session ID on the response. The browser-side cookie must be expired/deleted matching the scope of the issued cookie. If the application customizes the resolver, verify cookie name, `Path`, and `Domain` so logout clears the right cookie.

Invalidating the server-side session and deleting the browser-side cookie are two halves of logout:

1. The repository deletes or invalidates the session data.
2. The response expires the cookie containing the session ID.

Deleting only the cookie without invalidating the server-side session can leave a valid session alive if the ID was exposed. Conversely, if the server invalidates the session while the old cookie remains in the browser, subsequent requests may still send the old ID; the repository must reject that ID and the application may create a new session if the request flow asks for one.

### Logout with Spring Security WebFlux

In an application with Spring Security, configure a logout handler to clear `SecurityContext` and invalidate `WebSession` according to the security flow. Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(
            ServerHttpSecurity http) {
        return http
            .logout(logout -> logout
                .logoutUrl("/logout")
            )
            .authorizeExchange(exchanges -> exchanges
                .anyExchange().authenticated()
            )
            .build();
    }
}
~~~

This is an illustrative skeleton configuration; authentication, CSRF, CORS, and authorization rules must be configured for your application. Spring Security WebFlux has built-in logout handlers to clean up the session and security context. Do not build a manual logout endpoint if it bypasses existing security handlers.

## 8. Cookies and WebSessionIdResolver

`WebSessionIdResolver` determines how the session ID is extracted from the request and written/cleared on the response. For cookies, Spring Session WebFlux provides `CookieWebSessionIdResolver`.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.server.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
class WebSessionCookieConfiguration {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
            new CookieWebSessionIdResolver();
        resolver.setCookieName("SESSION");
        resolver.addCookieInitializer(builder -> builder
            .path("/")
            .httpOnly(true)
            .secure(true)
            .sameSite("Lax")
        );
        return resolver;
    }
}
~~~

This example uses a cookie named `SESSION`, `Path` `/`, `HttpOnly`, `Secure`, and `SameSite=Lax`. Only enable `Secure` when production requests travel over HTTPS; local HTTP environments need separate configuration. Choose `SameSite` according to the application's navigation and cross-site authentication flows.

Do not place session IDs in URLs or query parameters. Cookies should be protected with HTTPS, `HttpOnly`, and an appropriate `SameSite` policy. If a frontend makes cross-origin API calls with cookies, configure CORS credentials and cookies for the exact origin/site; CORS does not replace CSRF protection.

## 9. Saving the session and response lifecycle

`WebSession` operates in a reactive model. `WebSessionManager` typically coordinates loading the session before request handling and saving changes when the response completes. Applications normally only need to update attributes inside the reactive chain; there is no need to call `save()` manually after every `put`.

`WebSession` exposes a `save()` API returning `Mono<Void>` for cases where explicit saving is required per the version's contract. However, do not call `save()` arbitrarily in every controller since `WebSessionManager` already manages the standard save lifecycle. If explicit `save()` is needed, compose the publisher and understand its effects on the repository, response commit, and session state.

Several states to distinguish:

- `isStarted()`: indicates whether the session has started per `WebSession` state.
- `isExpired()`: indicates whether the session has expired based on idle time.
- `save()`: requests saving the session per the implementation.
- `invalidate()`: terminates the session.

Do not treat calling `getSession()` as proof that a new session has been written to the store. A new session may not yet be started if no attributes or operations have marked it for persistence. Test cookies and the repository rather than inferring persistence from `Mono<WebSession>` emitting a value.

## 10. Handling concurrent updates

A session can be read and updated by multiple requests at the same time. For example, a user opens two tabs, and both requests read a `cart` attribute, modify it, and write it back. If operations are not coordinated, the later update can overwrite the earlier update.

Reactivity does not automatically make a mutable session thread-safe. Avoid running multiple parallel branches mutating the same `WebSession` or the same mutable object inside attributes. When data needs strong update consistency, place that data in a business service/repository with transactions or an appropriate synchronization mechanism.

A few principles:

- Keep session reads/writes short and sequential within a single pipeline when possible.
- Do not share mutable session objects across parallel publishers.
- Do not use the session to store transactional counters requiring strict accuracy under concurrent requests.
- For critical data, use a business database and appropriate optimistic locking/transactions.
- Test two concurrent requests updating the same attribute to uncover lost updates.

## 11. Testing attributes, access time, and invalidation

Use `WebTestClient` to test reactive endpoints and verify that cookies are issued, resent, rotated, or deleted as needed.

Key scenarios:

| Scenario | Action | Expected result |
| --- | --- | --- |
| Read new session | Call an endpoint that only reads the session | No business attributes present unless previously set |
| Write attribute | Send a request updating theme or locale | Subsequent request reads back the value |
| Last access time | Send multiple requests with the same cookie | Access time updates according to repository policy |
| Idle timeout | Configure a short timeout and wait past expiration | Session is no longer valid |
| Rotate ID | Call rotate endpoint after authentication | Response issues a new session ID cookie |
| Invalidate | Call logout | Repository no longer holds a valid session and cookie is deleted |
| Multiple instances | Write on instance A, read on instance B | Shared repository returns the same state |
| Concurrent requests | Two requests update the same attribute | Behavior does not cause unexpected lost updates |

When testing cookies:

1. Read the cookie from the first response.
2. Send that cookie in the follow-up request.
3. After `changeSessionId`, confirm the response issues a new cookie and the old ID is no longer accepted.
4. After `invalidate`, confirm the response expires the cookie and the repository no longer finds the old session.

Do not log real cookie values or session IDs in shared test logs. Use synthetic data and an isolated test repository.

## 12. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Newly set attribute does not appear in the next request | Publisher was not composed, session was not saved, or serializer failed | Return the publisher properly and inspect the repository |
| WebFlux slows down or hangs | Calling `block()` on the event loop | Use `flatMap`/`map`/`then` and non-blocking APIs |
| Session ID does not change after login | `changeSessionId` not composed or security strategy unconfigured | Inspect the publisher and Spring Security session fixation settings |
| Cookie still remains after logout | Resolver did not clear cookie with matching `Path`/`Domain` or logout handler did not run | Check response `Set-Cookie` and resolver configuration |
| Session expires too early | Max idle time too short or inconsistent repository TTL | Check global timeout and per-session timeout |
| One instance sees data, another does not | Instances do not share the same repository or serializer | Check Redis endpoint, namespace, and serializer |
| Attribute lost during two concurrent requests | Lost update from mutating shared mutable state | Use sequential updates or a synchronized business store |

When investigating, inspect both the reactive chain and the repository. An operation returning `Mono` that is never composed may never run at all. Also inspect actual cookies in requests/responses, timeouts, and store configuration rather than looking only at state inside one instance.

## 13. Usage principles

- Use `WebSession` and `ServerWebExchange` in WebFlux instead of Servlet `HttpSession`.
- Obtain the session via `exchange.getSession()` and continue inside the `Mono`/WebFlux pipeline.
- Read, write, or remove attributes via `getAttributes()`.
- Use `getCreationTime` and `getLastAccessTime` to observe lifecycle; do not confuse idle timeout with absolute lifetime.
- Set timeout with `setMaxIdleTime(Duration)` when a custom policy is needed.
- Use `changeSessionId` after appropriate authentication boundaries and compose `Mono<Void>`.
- Use `invalidate` when ending a session; integrate Spring Security's logout handler if present.
- Let `WebSessionManager` and `WebSessionIdResolver` manage session saving and cookies.
- Never call `block()` or place session IDs in JavaScript storage.
- Test cookies, timeouts, ID rotation, invalidation, and concurrent updates against a real repository.

`WebSession` provides session lifecycle operations in a reactive model: attributes hold application state, last access time and max idle time manage inactivity, `changeSessionId` rotates identifiers to mitigate session fixation, and `invalidate` terminates the session. When publishers are properly composed and a reactive repository is shared across instances, Spring WebFlux can manage distributed sessions without blocking the event loop while maintaining consistent authentication behavior.
