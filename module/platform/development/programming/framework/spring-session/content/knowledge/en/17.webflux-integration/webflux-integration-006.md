# Session Creation, the Started State, and Identifier Issuance Timing

In Spring WebFlux, a session is represented by `WebSession` and accessed reactively. When a request calls `exchange.getSession()`, WebFlux supplies an existing `WebSession` or creates a new session object. Having a `WebSession` object during the request does not mean data has already been persisted to the repository or that a session ID has been sent to the browser.

The key distinction is the `started` state. A newly created session is normally in a non-started state. When the application calls `start()` or adds an attribute to the session, the session transitions into a state that needs to be persisted. `WebSessionManager` saves the session during response completion and uses `WebSessionIdResolver` to issue the identifier via a cookie or header. Consequently, when the ID is issued to the client is tied to the response commit phase, not simply the moment `getSession()` is called.

This lesson explains the `WebSession` creation lifecycle, the meaning of `isStarted()`, how attributes are modified, when sessions are saved and IDs are issued, how IDs are rotated or revoked, and how to test this behavior in a multi-instance reactive application.

## 1. How does WebSession in WebFlux differ from HttpSession?

Spring MVC applications on Servlet use `HttpSession` and typically integrate Spring Session via `SessionRepositoryFilter`. WebFlux applications use `WebSession` and `WebSessionManager`. Both abstractions serve a similar goal, but belong to two different request models.

| Component | Servlet / Spring MVC | WebFlux |
|---|---|---|
| Session abstraction | `HttpSession` | `WebSession` |
| Request | `HttpServletRequest` | `ServerWebExchange` |
| Repository | `SessionRepository` | `ReactiveSessionRepository` |
| Request-level session management | `SessionRepositoryFilter` | `WebSessionManager` |
| Client identifier | `HttpSessionIdResolver` | `WebSessionIdResolver` |
| Accessing the session | `request.getSession()` | `exchange.getSession()` returning `Mono<WebSession>` |
| Processing model | Traditional Servlet thread-per-request | Reactive, non-blocking event loop |

`WebSession` provides operations such as:

- `getId()`: get the session's current identifier.
- `getAttributes()`: access the session attribute map.
- `isStarted()`: check whether the session has been started for persistence.
- `start()`: mark the session as needing persistence.
- `isExpired()`: check whether the session has expired.
- `save()`: save the session when needed.
- `invalidate()`: invalidate the session.
- `changeSessionId()`: change the session identifier.
- `getCreationTime()`, `getLastAccessTime()`, and `getMaxIdleTime()`: read lifecycle metadata.
- `setMaxIdleTime(Duration)`: set the maximum idle time.

Repository operations and several lifecycle operations return `Mono` or execute within a reactive pipeline. Do not call `block()` on the event loop to wait for the session, Redis, or repository to finish. Chain operations using `map`, `flatMap`, `then`, and appropriate Reactor operators.

## 2. Components involved in creating and saving WebSession

A WebFlux flow has the following main components:

| Component | Responsibility |
|---|---|
| `ServerWebExchange` | Represents the current request and response; provides `getSession()` |
| `WebSessionManager` | Finds a session by request identifier or creates a new session |
| `WebSessionIdResolver` | Reads the ID from the request and writes/clears the ID in the response |
| `WebSessionStore` | Creates, loads, and removes `WebSession` |
| `ReactiveSessionRepository` | Persists sessions via a reactive API |
| Session implementation | Holds ID, metadata, attributes, and `started` state |

Spring Session provides reactive integration connecting `WebSession` to `ReactiveSessionRepository`. For example, with Redis, WebFlux configuration uses `@EnableRedisWebSession` and the corresponding reactive repository. The application does not need to manually parse cookies and write Redis commands in controllers.

Lifecycle diagram:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant M as WebSessionManager
    participant R as WebSessionIdResolver
    participant S as WebSessionStore
    participant P as ReactiveSessionRepository
    C->>M: Request carrying cookie/header if present
    M->>R: Read session ID
    R-->>M: ID or no ID
    M->>S: Find session or create new session
    S->>P: findById / createSession
    P-->>S: Session or new session
    S-->>M: WebSession
    M-->>C: Pass WebSession into request pipeline
    Note over M,P: Before response commit
    M->>P: Save session if started
    P-->>M: Save completes
    M->>R: Issue session ID
    R-->>C: Set-Cookie or response header
~~~

The diagram depicts the conceptual sequence. Implementation details may vary by version and repository, but the rule to remember is that the ID is sent to the client when the session is saved and the resolver writes the identifier into the response.

## 3. How does getSession() create or retrieve a session?

In WebFlux, `ServerWebExchange.getSession()` returns `Mono<WebSession>`. When the pipeline is subscribed to, `WebSessionManager` reads the ID from the request via the resolver. If the ID is valid and the repository finds the session, the request uses that session. If no ID is present or the session no longer exists, the manager can create a new `WebSession` for the request.

Example:

~~~java
@GetMapping("/session/status")
public Mono<Map<String, Object>> status(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(session -> Map.of(
                    "started", session.isStarted(),
                    "hasLocale",
                    session.getAttributes().containsKey("app.locale")
            ));
}
~~~

This snippet obtains a `WebSession` to check its state. If the request does not yet have a session, the manager can create a new object. However, merely calling `getSession()` does not mean the application has requested persisting a new session. If the new session remains non-started and has no attributes, the manager can skip saving it and refrain from issuing a session ID.

For an existing session, the session is loaded from the repository in an active state. When a request uses an existing session, metadata such as the last accessed time can be updated according to the repository's lifecycle.

If an endpoint does not need a session, do not call `getSession()` just to obtain an ID or log it. Unnecessary session creation and loading can cause I/O and increase repository load.

## 4. What does the started state mean?

A newly created `WebSession` is normally created in an unstarted state. This state lets the framework create a temporary in-request session object without yet having to persist data and emit an identifier to the client.

The session transitions to `started` when the application explicitly calls `start()` or adds an attribute to the session map. Adding an attribute indicates the application wants to retain state across requests.

Example:

~~~java
@GetMapping("/session/start")
public Mono<Map<String, Object>> start(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(session -> {
                session.start();

                return Map.of(
                        "started", session.isStarted(),
                        "hasPreference",
                        session.getAttributes().containsKey("app.preference")
                );
            });
}
~~~

After `start()`, the session is marked as needing persistence. When the response completes, `WebSessionManager` saves the session and emits the ID via the resolver if the response has not yet committed.

You can also start a session by adding an attribute:

~~~java
@GetMapping("/session/preference")
public Mono<String> savePreference(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(session -> {
                session.getAttributes().put("app.locale", "vi-VN");
                return "Preference saved";
            });
}
~~~

`WebSession`'s attribute map is managed so that attribute mutations can transition the session to `started`. Therefore, adding an attribute is usually the natural way to start a session. If you only need to create an empty session for an explicit requirement, call `start()` explicitly.

### Not started does not mean there is no object

Distinguish three concepts:

- **A session object exists in the pipeline:** `exchange.getSession()` has returned a `WebSession`.
- **Session is started:** the application has requested persisting the session, for instance via `start()` or adding an attribute.
- **Session is saved and ID is issued:** the repository finishes saving and the resolver writes the ID into the response.

A new session can exist in memory for the request without yet being saved. The `started` state signals the intent to persist, while saving and issuing the ID take place later in the response lifecycle.

## 5. When is the session ID actually issued to the client?

This is the easiest point to misunderstand when working with WebFlux.

`WebSessionManager` typically registers a session save operation before the response is committed. When the response begins committing, the manager checks the session state:

- If the session is `started` and still valid, the manager saves the session via `WebSessionStore`/repository, then calls `WebSessionIdResolver` to write the ID to the response.
- If a new session has not been `started`, the manager does not need to save that session and does not issue a new ID.
- If the session has expired or been invalidated, the manager handles deleting the session and the resolver can emit an expired cookie so the client stops sending the old ID.

With `CookieWebSessionIdResolver`, the ID is emitted in the `Set-Cookie` header. With `HeaderWebSessionIdResolver`, the ID is emitted via the configured HTTP header. Issuing the ID is a response operation, so it must occur before the response commits.

This can be described over time:

| Time | What happens | Has the client received the ID? |
|---|---|---|
| T0 | Request arrives; resolver reads cookie/header | No |
| T1 | `getSession()` loads or creates `WebSession` | No |
| T2 | Application calls `start()` or adds an attribute | No |
| T3 | Handler finishes and response prepares to commit | No |
| T4 | Manager saves the session to the repository | No |
| T5 | Resolver writes `Set-Cookie` or response header | ID is attached to the response |
| T6 | Response is sent to the client | Client receives the ID if the response arrives |

`getId()` can return `WebSession`'s internal identifier before the response is sent. That does not mean the client has received the ID or that the session has been durably saved. Do not return the session ID in JSON, do not write it to logs, and do not manually construct cookies from the value of `getId()`.

If the repository fails to save before the response commits, the resolver should not emit an ID pointing to a session that was not successfully saved. Save errors must be handled as infrastructure/repository failures and observed through appropriate logs and metrics.

## 6. Complete example: starting a session when the user selects a language

An endpoint can store a language preference in `WebSession`:

~~~java
@RestController
public class PreferenceController {

    @PostMapping("/preferences/locale")
    public Mono<Map<String, Object>> setLocale(
            @RequestBody LocaleRequest request,
            ServerWebExchange exchange) {

        return exchange.getSession()
                .map(session -> {
                    session.getAttributes().put(
                            "app.locale",
                            request.locale()
                    );

                    return Map.of(
                            "saved", true,
                            "started", session.isStarted()
                    );
                });
    }

    public record LocaleRequest(String locale) {
    }
}
~~~

When the client sends its first request without a session ID:

1. `WebSessionManager` creates a new `WebSession`.
2. The controller adds `app.locale`.
3. The session transitions to `started`.
4. When the response commits, the manager saves the session.
5. The resolver adds `Set-Cookie` to the response.
6. The client stores the cookie and sends it back on subsequent requests.

The next request can be routed to a different instance. That instance reads the cookie, looks up the same session in the shared repository, and retrieves `app.locale`.

There is no need to call `session.save()` directly in a typical controller. `WebSessionManager` manages saving before response commit. Calling `save()` manually should only be done when there is a specific requirement and you understand its interaction with the response lifecycle; do not use it as a substitute for designing a proper reactive pipeline.

## 7. If we only read the session, is a new ID issued?

The behavior depends on whether the session is existing or new and on its `started` state.

| Situation | Typical outcome |
|---|---|
| Request has no ID; `getSession()` creates a new session without calling `start` or adding attributes | The new session may not be saved; no new ID is issued |
| Request has no ID; calls `start()` | Session is marked for persistence; saved and ID is issued before commit |
| Request has no ID; adds an attribute | Session is `started`, saved, and ID is issued |
| Request has a valid ID; loads existing session | Uses existing session; manager saves per repository policy and resolver maintains identifier |
| Request has a stale ID with no remaining session | May create a new session; issues an ID only if the new session is `started` |
| Session is invalidated | Session is deleted and response may expire the cookie/header ID |

For a new, non-started session, merely calling `getSession()` does not necessarily generate a new cookie. This prevents issuing sessions for every public request just because a controller or filter calls `getSession()` to check something.

For an existing session, accessing it can refresh its last accessed timestamp or TTL. This is part of idle timeout tracking. If you want an endpoint to avoid touching sessions altogether, avoid calling `exchange.getSession()` and check whether any filters or security repositories access `WebSession` before the handler runs.

## 8. Session identifiers are stored and resolved by a resolver

`WebSessionIdResolver` separates session ID transport from the repository. Two common resolvers are:

- `CookieWebSessionIdResolver`: reads the ID from a cookie and emits a cookie in the response.
- `HeaderWebSessionIdResolver`: reads the ID from an HTTP header and emits the ID via a response header.

With cookies, the browser automatically sends the cookie according to `Domain`, `Path`, `Secure`, and `SameSite`. Configure `HttpOnly` and `Secure` for session cookies when running over HTTPS. Never put the ID in a URL, as URLs can appear in browser history, proxy logs, referrers, and analytics.

With a header resolver, the client must store and resend the header itself. This fits API clients or environments without a cookie jar. However, an ID header remains a bearer credential; protect it over TLS and never log its value.

The resolver does not store session data. It only extracts the ID from requests and writes/clears the ID on responses. The repository is what stores session state.

### Example Redis WebFlux configuration

For a reactive application using Redis, configuration can enable Spring Session WebFlux:

~~~java
@Configuration
@EnableRedisWebSession(maxInactiveIntervalInSeconds = 1800)
public class ReactiveSessionConfiguration {
}
~~~

The application needs a `ReactiveRedisConnectionFactory` and compatible Spring Session Data Redis dependencies. Exact configuration depends on the Spring Session and Spring Boot versions.

In a Spring Boot application, auto-configuration can create the necessary components from the starter and Redis configuration. Use one consistent session configuration mechanism, and do not simultaneously manually register a `WebSessionManager`/repository that collides with auto-configuration.

## 9. Changing the session ID and issuing a new ID

After a user logs in or changes privilege levels, the application may need to rotate the session ID to reduce the risk of session fixation. `WebSession` provides `changeSessionId()`, returning `Mono<Void>`.

Example:

~~~java
public Mono<Void> rotateSessionId(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::changeSessionId);
}
~~~

After the ID changes, the manager/resolver emits the new ID in the response when the response commits according to the session lifecycle. The client must use the new ID for subsequent requests.

If Spring Security is already configured with session fixation protection in the reactive security chain, let that mechanism manage ID rotation. Do not rotate the ID a second time without a clear requirement; test to verify that the old ID is no longer accepted per repository policy.

Do not send the new ID in the response body for the client to build cookies manually. Let `WebSessionIdResolver` manage the issuance channel.

## 10. Invalidating a session and expiring the identifier

Logging out or revoking a session requires deleting state on the repository side and causing the client to stop sending the old ID. `WebSession.invalidate()` returns `Mono<Void>`.

Example:

~~~java
public Mono<Void> invalidateSession(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::invalidate);
}
~~~

In a Spring Security flow, configure the logout handler and security context repository properly so `Authentication` is cleared and `WebSession` is invalidated according to policy. Do not only delete the cookie on the client; if the repository still holds the session, a copy of the old cookie can still be used.

When a session has expired or been invalidated, the resolver can emit a cookie expiration directive or remove the ID header on the response. With cookies, the expiration directive must match the `Name`, `Domain`, and `Path` of the original cookie. If using a header resolver, the response must clear the identifier according to the resolver's convention.

If no current session exists, do not create a new session just to invalidate it. Handle the sessionless request state and let the security/logout flow conclude consistently.

## 11. Response commit and streaming applications

WebFlux can return a `Flux` or streaming responses such as Server-Sent Events. Once the response begins committing or the body begins sending, headers can usually no longer be modified.

This has direct implications for session IDs:

- If a session needs to start, call `start()` or add an attribute before the response commits.
- Do not wait for a background callback running after the handler has returned the response before creating the session.
- Do not add session attributes after a streaming response has flushed its headers.
- If state must be saved for a long-lived stream, ensure the session is started before the stream is subscribed/committed.
- Do not assume a new cookie can be sent midway through a response stream that has already committed.

For example, if an SSE endpoint needs to retain a subscription ID in the session, write the attribute before constructing the `Flux` stream:

~~~java
@GetMapping(value = "/events", produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public Mono<ResponseEntity<Flux<ServerSentEvent<String>>>> events(
        ServerWebExchange exchange) {

    return exchange.getSession()
            .map(session -> {
                session.getAttributes().put(
                        "app.subscription",
                        "subscription-42"
                );

                Flux<ServerSentEvent<String>> stream =
                        eventService.stream()
                                .map(value -> ServerSentEvent.builder(value).build());

                return ResponseEntity.ok(stream);
            });
}
~~~

This example illustrates starting the session before the response stream is sent. In real applications, do not use a hardcoded subscription value; generate a secure reference token and verify access permissions. If a stream is long-lived, the session cookie is only emitted on the initial response and cannot be updated arbitrarily once headers have committed.

## 12. Do not block the event loop during session operations

WebFlux is designed to handle many requests with a small number of threads and non-blocking I/O. Therefore, do not use blocking JDBC or call `block()` in a controller to wait for a session.

Avoid:

~~~java
WebSession session = exchange.getSession().block();
~~~

This blocks the thread processing the reactive request and can stall the event loop or cause deadlocks in certain flows.

Keep the pipeline reactive:

~~~java
public Mono<String> currentLocale(ServerWebExchange exchange) {
    return exchange.getSession()
            .map(session -> (String) session.getAttributes()
                    .getOrDefault("app.locale", "vi-VN"));
}
~~~

Spring Session WebFlux requires a `ReactiveSessionRepository`. With Redis, use the reactive Redis integration. A JDBC repository is a blocking API intended for the Servlet model; do not drop `JdbcIndexedSessionRepository` directly onto the reactive event loop as if it were a full non-blocking repository. If a system must call a blocking service, isolate that work on an appropriate scheduler and evaluate latency; switching schedulers does not automatically turn a JDBC session repository into a full reactive integration.

## 13. Security when creating and issuing session IDs

A session ID is a bearer credential. Anyone holding a valid ID can use the corresponding session. Therefore:

- Only start a session when a feature genuinely needs to persist state.
- Use HTTPS and enable `Secure` on cookies in production.
- Enable `HttpOnly` so JavaScript cannot read the session cookie.
- Choose `SameSite` based on navigation and SSO flows; still maintain appropriate CSRF protection.
- Never write the ID into logs, traces, URLs, or metric labels.
- Never return the ID in JSON merely for debugging.
- Rotate the ID after authentication or privilege changes per session fixation policy.
- Invalidate the session in the repository on logout or revocation.
- Do not use a client-supplied session attribute directly to identify the principal.
- Limit the data stored in the session and avoid storing unnecessary secrets.

Do not generate session IDs manually with UUIDs in controllers. The repository or `WebSessionStore` is responsible for generating appropriate IDs, and the resolver is responsible for issuing them. Managing IDs yourself increases the risk of predictability, collisions, issuing before saving, or failing to revoke properly.

## 14. Testing the started state and ID issuance timing

Tests must verify not only the value of `isStarted()`, but also response headers and the ability to reuse the session on subsequent requests.

### Test cases to include

| Test case | Action | Result to verify |
|---|---|---|
| No cookie, calling `getSession()` only | Neither call `start` nor add attributes | No new ID cookie is issued if the new session remains unstarted |
| No cookie, calling `start()` | Start an empty session | Session is saved and response issues an ID |
| No cookie, adding an attribute | Set `app.locale` | Session is `started`, saved, and ID is issued |
| Sending a valid cookie | Call `getSession()` | Previously saved session is reloaded |
| Next request to another node | Use the same cookie and shared repository | Stored attribute is read |
| Rotate ID | Call `changeSessionId()` | Response issues new ID; old ID is no longer usable per policy |
| Invalidate | Call `invalidate()` | Session is deleted and resolver expires the identifier |
| Streaming response | Start session before commit | Cookie appears in the initial response |
| Creating session after commit | Attempt to modify session after headers commit | Do not rely on this to emit cookies; design must avoid it |
| Repository error | Disconnect Redis in test | Save failure is clearly reported; no ID pointing to an unsaved session is issued |

### WebTestClient example checking the cookie

~~~java
webTestClient.post()
        .uri("/preferences/locale")
        .bodyValue(new LocaleRequest("vi-VN"))
        .exchange()
        .expectStatus().isOk()
        .expectHeader().exists(HttpHeaders.SET_COOKIE);
~~~

This is an example for an endpoint that creates a session attribute and uses `CookieWebSessionIdResolver`. If the application uses `HeaderWebSessionIdResolver`, check the corresponding response header instead of `Set-Cookie`.

Next, extract the cookie from the response in the test and send it back on a second request. Verify the endpoint reads `app.locale`. Do not print cookie values to the console or test reports.

### Testing the non-started case

Create a test endpoint that only calls `exchange.getSession()` and returns `isStarted()` without calling `start()` or adding attributes. Send a request with no cookie and verify the response does not emit a new session cookie. Then call an endpoint that sets an attribute and verify the response contains the cookie.

This test helps detect when a filter or controller accidentally starts a session for every public request.

## 15. Testing multiple instances and a real repository

A test using a mock `WebSession` object does not prove data is shared across instances. Use a test Redis instance or a production-equivalent environment:

1. Start two WebFlux application contexts sharing the same `ReactiveSessionRepository`, namespace, and resolver.
2. Send a session-creating request to instance A.
3. Capture the cookie from A's response.
4. Send a follow-up request carrying that cookie to instance B.
5. Verify B reads the session attribute.
6. Rotate the ID or invalidate on A.
7. Resend the old cookie to B and verify the session is no longer valid per policy.
8. Disconnect the repository in a test and verify infrastructure errors are distinguished from non-existent sessions.

Verify both cookie configuration and repository configuration across instances. If namespaces differ, instance B will not find the session even when the cookie is sent properly. If resolvers use different cookie or header names, requests may not carry the identifier B expects.

## 16. Common errors when creating sessions and issuing IDs

| Symptom | Possible cause | Resolution |
|---|---|---|
| `getSession()` returns a `WebSession` but client receives no cookie | New session is not yet `started` | Call `start()` or add an attribute if persistence is genuinely needed |
| Controller sees `isStarted()` as `false` | `start` was not called and no attributes were added | Inspect state initialization flow |
| Cookie is present but next request cannot read session | Mismatched repository, namespace, or resolver | Compare configuration across instances |
| Cookie does not appear on streaming response | Response committed before session started | Start the session before the stream commits |
| Session ID changes but client keeps using old ID | ID-rotation response did not reach client or cookie scope mismatched | Check `Set-Cookie`, `Domain`, `Path`, and TLS |
| Public requests create many sessions | Filter/controller calls `getSession` and adds unnecessary attributes | Remove unnecessary session access |
| WebFlux stalls when accessing sessions | Using blocking APIs or calling `block()` | Use `ReactiveSessionRepository` and a non-blocking pipeline |
| Unavailable repository treated as anonymous | Exception swallowed and turned into an empty session | Distinguish infrastructure errors from missing sessions |

When investigating, check in order: whether the request carried an ID, whether the resolver read the ID properly, whether the repository found the session, whether the session was `started`, whether the save operation completed, and whether the response emitted the header before commit.

## 17. Implementation checklist

Before deploying WebFlux sessions to production, verify:

- The application uses `WebSession` and `WebSessionManager`, not Servlet `HttpSession` filters in WebFlux flows.
- The repository is a `ReactiveSessionRepository` matching the data store.
- `block()` is never called in the reactive request pipeline.
- `getSession()` is not confused with saving the session or issuing an ID.
- Sessions are started only when state genuinely needs to be persisted.
- It is understood that `start()` and adding attributes transition the session to `started`.
- Sessions are saved before the response commits.
- The resolver issues IDs via the configured cookie or header.
- Cookies have appropriate `Domain`, `Path`, `Secure`, `HttpOnly`, and `SameSite` attributes.
- ID rotation, logout, expiration, and streaming responses have been tested.
- All instances share the same repository, namespace, and resolver.
- Logs, traces, and metrics contain no session IDs or cookies.
- Tests exist against a real repository and multiple instances.

In WebFlux, creating a `WebSession` and issuing a session ID occur at two distinct points. `getSession()` supplies the session object to the reactive pipeline; `start()` or adding attributes signals that the application wants to persist the session. Before the response commits, `WebSessionManager` saves the started session and `WebSessionIdResolver` emits the ID into the response. Understanding this boundary avoids creating unnecessary sessions, prevents missing cookies in streaming responses, and keeps the session lifecycle consistent across instances.

## References

- [Spring Session — WebFlux Integration](https://docs.spring.io/spring-session/reference/web-session.html)
- [Spring Session — ReactiveSessionRepository API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/ReactiveSessionRepository.html)
- [Spring Framework — WebSession API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/WebSession.html)
- [Spring Framework — WebSessionManager API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/WebSessionManager.html)
- [Spring Framework — WebSessionIdResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/server/session/WebSessionIdResolver.html)
