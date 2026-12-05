# Testing WebSessionStore with a Real Configured ReactiveSessionRepository

In a WebFlux application, Spring Session integrates with WebFlux through `WebSession` and `WebSessionStore`. The reactive repository `ReactiveSessionRepository` stores session state in the data store, while `WebSessionStore` is the abstraction WebFlux uses to create, load, and remove `WebSession` instances. Testing only with mocked controllers or mocked repositories does not prove that cookies, the `WebSession` manager, the adapter, and the real data store are working together properly.

The goal of this lesson is to build multi-layered tests, from the `ReactiveSessionRepository` contract and the `WebSessionStore` adapter to real HTTP requests via `WebTestClient`. It also shows how to verify that a session created in an initial request is restored in a subsequent request, updates attributes, expires, gets deleted, and behaves correctly when the repository raises errors.

## 1. Session Flow in WebFlux

WebFlux does not use Servlet's `HttpSession`. It works with `WebSession` through `WebSessionManager` and `WebSessionStore`. Spring Session provides an adapter that bridges `ReactiveSessionRepository` to the `WebSessionStore` abstraction.

```mermaid
flowchart TD
    A[Browser sends session ID cookie] --> B[WebFlux WebSessionManager]
    B --> C[WebSessionIdResolver reads cookie]
    C --> D[WebSessionStore.retrieveSession]
    D --> E[Spring Session adapter]
    E --> F[ReactiveSessionRepository.findById]
    F --> G[(Redis or reactive session store)]
    G --> H[WebSession is restored]
    H --> I[Handler / Spring Security]
    I --> J[Modify WebSession attributes]
    J --> K[WebSessionStore / repository save]
    K --> L[Response and Set-Cookie if needed]
```

Each component has distinct responsibilities:

| Component | Responsibility |
| --- | --- |
| **ReactiveSessionRepository\<S\>** | Creates, saves, finds, and deletes sessions reactively |
| **WebSessionStore** | Provides `WebSession` storage operations for WebFlux |
| **SpringSessionWebSessionStore** | Spring Session adapter bridging `ReactiveSessionRepository` to `WebSessionStore` |
| **WebSessionManager** | Manages the `WebSession` lifecycle within a `ServerWebExchange` |
| **WebSessionIdResolver** | Reads, issues, and expires the session ID on an HTTP exchange |
| **WebTestClient** | Sends requests and inspects responses/cookies like an HTTP client |

Class names and auto-configuration mechanisms can vary across Spring Framework, Spring Session, and Spring Boot versions. When writing tests, obtain the actual beans from the project's application context; do not assume a configuration class from another version is in use.

## 2. Distinguishing Unit Tests, Repository Contract Tests, and Integration Tests

A solid test suite does not rely on a single kind of test to prove everything.

| Test type | Real components | What is verified |
| --- | --- | --- |
| Handler/service unit test | Real handler, repository may be mocked | Business logic, mapping, and error handling |
| Repository contract test | Real `ReactiveSessionRepository` | `createSession`, `save`, `findById`, `deleteById`, TTL, and attributes |
| Adapter test | Real `WebSessionStore` adapter with real repository | Conversion between `Session` and `WebSession`, saving/restoring attributes |
| WebFlux integration test | Real WebFlux context, manager, resolver, store, and repository | Cookies, request lifecycle, and persistence across multiple requests |
| Multi-instance test | Two application contexts/processes sharing one store | Session created on node A is read/deleted on node B |
| Fault test | Real repository and controlled injected errors | Timeouts, connection failures, serialization failures, and recovery |

You cannot conclude that `WebSessionStore` works properly solely from a unit test that mocks `ReactiveSessionRepository`. Mocks are useful for forcing errors or verifying that a handler invokes the right methods; they do not test serialization, TTL, connections, transactions, or the cookie resolver.

## 3. Starting a Real Application Context

For integration testing, use a full application context to preserve the WebFlux and Spring Session configuration running in the application:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class WebSessionIntegrationTests {

    @Autowired
    WebTestClient client;
}
```

This example targets a reactive application configured by Spring Boot. If the project does not use Spring Boot, initialize the appropriate reactive web application context or use `WebTestClient.bindToApplicationContext(...)` with a real context.

`@WebFluxTest` is a test slice. It typically loads only part of the configuration and may not initialize the repository, `WebSession` manager, or storage integration as in production. Use slice tests for controllers/handlers; use `@SpringBootTest` or an equivalent context integration test to prove the session store is actually configured.

Do not replace the real repository with a mock in tests aimed at verifying `WebSessionStore` alongside a real configured `ReactiveSessionRepository`. If test isolation is needed, spin up a dedicated Redis or reactive repository for tests rather than substituting a mock returning fixed results.

## 4. Configuring a Dedicated Data Store for Tests

For Redis, you can use Testcontainers so each test suite gets a real Redis instance, avoiding reliance on a Redis installation on the developer's machine:

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class RedisWebSessionIntegrationTests {

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry properties) {
        properties.add("spring.data.redis.host", redis::getHost);
        properties.add(
                "spring.data.redis.port",
                () -> redis.getMappedPort(6379));
        properties.add(
                "spring.session.redis.namespace",
                () -> "test:webflux:sessions");
    }

    @Autowired
    WebTestClient client;
}
```

This is a pattern for Spring Boot lines using `spring.data.redis.*` properties. Exact property names and how reactive Spring Session is enabled depend on the application's version and configuration. The critical point is that the test application context must initialize the exact reactive repository/adapter the application uses, pointing to the Redis container rather than a mock.

If using a custom `ReactiveSessionRepository`, instantiate the real implementation against dedicated test storage. If the project has a JDBC repository that only implements the synchronous Servlet API, you cannot drop it into WebFlux and treat it as a `ReactiveSessionRepository`; you need a reactive implementation conforming to the contract or an explicitly designed adapter architecture.

Do not share namespaces between tests and running environments. You can use a per-test-run random namespace to prevent parallel tests from reading or deleting each other's sessions.

## 5. Confirming the Real ReactiveSessionRepository Is Loaded

In an integration test, you can inject the abstraction to confirm the bean exists:

```java
@Autowired
ReactiveSessionRepository<? extends Session> sessionRepository;
```

If the application has multiple repositories or profiles, verify that the injected bean is the intended implementation. You can check the runtime class or qualifiers according to the application's configuration. Do not merely check that the bean exists and assume it connects to the right Redis/database.

Conditions to verify:

- The application context starts with the actual session configuration.
- The reactive repository is the real implementation, not a mock or an unintended in-memory fallback.
- The test's storage endpoint is the test endpoint.
- The test namespace/key prefix or schema is isolated.
- `WebSessionManager` and the resolver use that store/repository.
- No other test configuration silently overrides the repository bean.

If the application context has a `WebSessionManager`, you can inject it to inspect the manager configuration. `WebSessionStore` is often held inside the manager and is not necessarily exposed as a standalone bean for direct injection. In that case, end-to-end HTTP testing through the manager is a more reliable way to verify wiring than constructing a new adapter yourself and testing only that adapter.

## 6. Contract Tests for ReactiveSessionRepository

Before testing HTTP, verify that the real repository implements the basic contract correctly. `ReactiveSessionRepository` provides reactive operations to create, save, find, and delete sessions.

```java
@Autowired
ReactiveSessionRepository<? extends Session> repository;

@Test
void shouldCreateSaveAndFindSession() {
    Mono<String> savedId = repository.createSession()
            .flatMap(session -> {
                session.setAttribute("probe", "persisted");
                return repository.save(session)
                        .thenReturn(session.getId());
            });

    StepVerifier.create(savedId.flatMap(repository::findById))
            .assertNext(session ->
                    assertThat(session.getAttribute("probe"))
                            .isEqualTo("persisted"))
            .verifyComplete();
}
```

This snippet illustrates the generic repository; depending on wildcard types and the API version, you may need to declare a concrete `Session` type or helper method so the compiler can infer types properly. Do not call `block()` inside a test's reactive flow just to grab the ID.

Points verified:

- `createSession()` emits a new session.
- `save()` completes without error.
- `findById()` reads the session back after saving.
- Attributes are serialized and deserialized properly.
- The repository is not returning an object that only lives in the caller's memory.

### 6.1. Testing delete

```java
Mono<String> saveOneSession() {
    return repository.createSession()
            .flatMap(session -> {
                session.setAttribute("probe", "to-delete");
                return repository.save(session)
                        .thenReturn(session.getId());
            });
}

@Test
void shouldDeleteSession() {
    StepVerifier.create(
            saveOneSession().flatMap(id ->
                    repository.deleteById(id)
                            .then(repository.findById(id))))
            .expectNextCount(0)
            .verifyComplete();
}
```

Because `findById` emits no value when the session has been deleted, `verifyComplete` confirms the sequence completes empty. If the repository emits an error, `StepVerifier` fails instead of turning an error into a session miss.

## 7. Testing the WebSessionStore Adapter

Spring Session provides the `SpringSessionWebSessionStore` adapter to use an underlying `ReactiveSessionRepository` as a `WebSessionStore`. Adapter tests should use the real repository to verify bidirectional conversion between `WebSession` and `Session`.

Example of instantiating the adapter in a focused test:

```java
WebSessionStore store =
        new SpringSessionWebSessionStore<>(repository);

Mono<String> createAndSaveWebSession() {
    return store.createWebSession()
            .flatMap(webSession -> {
                webSession.getAttributes().put("probe", "web-session");
                return webSession.save()
                        .thenReturn(webSession.getId());
            });
}
```

Once you have the ID, call `retrieveSession(id)` and confirm the saved attribute is still present. Call `removeSession(id)` and confirm retrieval no longer emits a session.

Note: testing a directly instantiated adapter proves the adapter works with the real repository, but does not by itself prove the application context is using that adapter. Therefore, add HTTP tests through the `WebSessionManager` configured in the application.

## 8. Testing WebSessionStore via WebTestClient

End-to-end tests should provide a small test-only endpoint to read, increment, and return an attribute in `WebSession`. This endpoint allows verifying sessions across requests without depending on other business logic.

```java
@RestController
class WebSessionProbeController {

    @GetMapping("/test/session/counter")
    Mono<Map<String, Integer>> increment(ServerWebExchange exchange) {
        return exchange.getSession().map(session -> {
            Integer current = session.getAttribute("counter");
            int next = current == null ? 1 : current + 1;
            session.getAttributes().put("counter", next);
            return Map.of("counter", next);
        });
    }
}
```

Place this controller in test sources or enable it only under a test profile; do not ship this test endpoint to production. WebFlux manages the exchange's `WebSession` lifecycle and saves changes according to the manager/store configuration.

First request test:

```java
EntityExchangeResult<Map<String, Integer>> first =
        client.get()
                .uri("/test/session/counter")
                .exchange()
                .expectStatus().isOk()
                .expectBody(new ParameterizedTypeReference<
                        Map<String, Integer>>() {})
                .returnResult();
```

After the first response, extract the session ID cookie from `first.getResponseCookies()` using the resolver's actual cookie name. Send that cookie on the second request:

```java
String sessionId = first.getResponseCookies()
        .getFirst("TESTSESSION")
        .getValue();

client.get()
        .uri("/test/session/counter")
        .cookie("TESTSESSION", sessionId)
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.counter").isEqualTo(2);
```

In this example, `TESTSESSION` is the cookie name configured for the test. Do not assume this cookie name is the default in every version. `WebTestClient` should not be assumed to maintain a cookie jar automatically like a browser; explicitly passing the cookie between requests keeps tests clear and accurately verifiable.

Expected outcome: the first request creates a session and `counter` equals 1; the second request carries the same session ID, the repository restores the attribute, and `counter` increments to 2. This is concrete evidence that the cookie resolver, `WebSession` manager, store adapter, and repository work together.

## 9. Verifying Cookies and the Session ID Resolver

Cookies are part of the contract between browser and server. Verify:

- The session-creating response includes `Set-Cookie`.
- The cookie name matches the configuration.
- The cookie value is non-empty.
- `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Domain` attributes are appropriate.
- A subsequent request carrying a valid cookie restores the right session.
- On invalidation, the response expires the cookie according to the resolver.

Do not log session ID values in test output or CI logs. You can check cookie existence, length, or in-memory equality without printing the value.

When you need to check full attributes, read `ResponseCookie` from the response result and assert each field. Specific matcher APIs may vary by Spring Test version.

Do not check `Set-Cookie` only on the first request. Some configurations only emit a cookie when a new session is saved or the ID changes; subsequent requests may not emit a new cookie. What must be proven is that the issued cookie is still read by the resolver and points to the right session.

## 10. Testing Updates, Invalidation, and Deletion

Beyond reading an attribute back, verify the lifecycle:

1. The first request creates the session.
2. The next request reads the same attribute.
3. A test-only endpoint modifies the attribute.
4. The following request reads the updated value.
5. An invalidate endpoint calls `WebSession.invalidate()`.
6. The response expires the cookie if the resolver behaves that way.
7. A subsequent request with the old cookie does not restore the old session.

Example invalidate endpoint:

```java
@PostMapping("/test/session/invalidate")
Mono<Void> invalidate(ServerWebExchange exchange) {
    return exchange.getSession()
            .flatMap(WebSession::invalidate);
}
```

This endpoint is for testing only. If the application enables Spring Security and CSRF, the test must send a CSRF token as configured or use a test route with an explicit policy. Do not disable all security filters in tests used to confirm logout/security integration.

After invalidation, verify both layers:

- HTTP behavior: the cookie is expired or the old request is no longer accepted.
- Repository behavior: `findById(id)` no longer returns the session, or its state is marked expired per the contract.

Do not merely clear the cookie in the test client and conclude server-side deletion succeeded.

## 11. Testing Expiration and TTL

TTL tests must distinguish between when a session stops being valid and when storage physically cleans it up.

Assertions:

- The session can still be read before the deadline.
- The session is no longer returned after the deadline.
- TTL is extended when a valid request updates last access per policy.
- An expired session is not restored just because physical cleanup has not run yet.
- Cleanup/events occur according to the repository's guarantees.

In unit tests, you can inject `Clock` or use the repository's time abstraction to control time. `StepVerifier.withVirtualTime` only controls Reactor schedulers; it does not advance the clock of a Redis server, a JDBC database, or native storage TTLs.

With real Redis, test expiration using bounded real time and polling with a timeout. Use a TTL long enough to avoid flaky tests in CI, then verify the session expired via the repository or request path. With JDBC, drive `EXPIRY_TIME` through the repository/test fixture or clock injection and run real cleanup.

Do not use long `Thread.sleep` calls to wait for TTL. If you must wait for storage expiration, use polling/backoff with a clear deadline and helpful failure messages.

## 12. Testing Lifecycle Events

Some repositories or adapters can publish session created, deleted, or expired events. Not every custom `ReactiveSessionRepository` automatically has the same level of event support.

Tests should be based on the implementation's guarantees:

- If the repository commits to publishing `SessionCreatedEvent`, confirm the event appears at the documented time.
- If deletion supports events, confirm successful deletion publishes an event and failed deletion is not reported as a success.
- If expiration events rely on Redis notifications or a cleanup task, verify the configuration and real-world latency.
- If the event is only a Spring application event, confirm listeners within the same `ApplicationContext` receive it.
- If the application commits to distributed events, test the broker/outbox and consumer nodes separately.

`ApplicationEventPublisher` within one JVM does not automatically send events to another application context. Testing a listener in the current context does not prove another node receives the event.

For asynchronous events, use a latch or `StepVerifier`/Awaitility matching the actual mechanism with bounded waits. Event consumers should be idempotent because retries or brokers may redeliver messages.

## 13. Testing SecurityContext in WebSession

In WebFlux, Spring Security stores the context reactively and can integrate with `WebSession`. If the goal is to verify authentication is restored across requests:

- Use the application's real security configuration.
- Send a login request or create an `Authentication` through a supported test flow.
- Capture the session cookie from the response.
- Send a protected request with that same cookie.
- Confirm the principal and authorities are correct.
- Delete the session and confirm subsequent requests are no longer authenticated.

`@WithMockUser` or `mockUser()` is useful for handler authorization tests, but does not prove `SecurityContext` was serialized into the repository and restored via cookie on the next request.

Do not save real principals or tokens in test logs. Use fixture accounts and mock data.

## 14. Testing Reactive Code Properly

Repository and store APIs return `Mono`/`Flux`. Tests should verify reactive signals rather than arbitrarily blocking threads:

- Use `StepVerifier` to check values, completion, and errors.
- Do not call `block()` in production code or inside the chain under test.
- Do not create secondary subscriptions inside `assertNext`.
- Test cancellation if an operation can be canceled mid-flight.
- Verify errors propagate to subscribers instead of being swallowed into empty completions.
- Use timeouts so tests do not hang indefinitely.

Example verifying that a repository emits an error:

```java
StepVerifier.create(repository.findById("known-id"))
        .expectError()
        .verify(Duration.ofSeconds(3));
```

Use this test only when the real fixture is configured to produce a deterministic error, such as stopping the Redis test container or using a fault proxy. Do not disrupt shared storage outside the test to induce errors.

When testing cancellation, identify the semantics of the operation. A client canceling a request does not necessarily roll back an already-sent Redis command or a committed database transaction. Do not infer that cancellation means the session was not written.

## 15. Multi-Instance Testing

A WebFlux app may run across multiple instances while sharing one reactive repository. Multi-instance tests help catch local store misconfigurations or mismatched namespaces.

Scenario:

1. Start application contexts A and B with the same Redis namespace.
2. A request through A creates a `WebSession` and receives a cookie.
3. A request through B sends that cookie.
4. B reads the same attributes/session state.
5. B updates an attribute.
6. A subsequent request through A observes the change.
7. B invalidates the session.
8. A subsequent request through A with the old cookie fails to restore the session.

Ensure A and B are two separate contexts/processes, not two clients pointing to the same singleton bean in one context. When using an embedded server, each instance needs its own port or application context.

Even if the application uses sticky sessions in production, cross-node testing is still needed because failovers, deployments, or node restarts can route requests to another instance. Sticky routing does not replace a shared repository.

## 16. Test Isolation and Leftover Data

Session tests easily interfere with one another if they share a Redis namespace, cookie name, or principal.

Principles:

- Separate namespace per test suite or test run.
- Fresh session ID for each test.
- Do not hard-code session IDs.
- Clean up created sessions during teardown when appropriate.
- Use a dedicated test database/schema for JDBC.
- Do not flush an entire Redis database if it is shared with other tests.
- Avoid running two tests in parallel that mutate the same session ID.
- Set short timeouts suited to fixtures, yet wide enough not to flake in CI.

For parallel tests, namespaces can include a random run ID. If storage does not support separate namespaces, use separate containers or separate schemas instead of scanning/deleting keys owned by other tests.

## 17. Testing Repository Failures and Recovery

Do not test only the happy path. Verify that infrastructure failures are not silently turned into session misses or anonymous access.

| Scenario | Outcome to verify |
| --- | --- |
| Redis/JDBC unreachable on read | Reactive chain emits an error; protected routes do not grant access |
| Timeout on save | Request does not report persistence success when the write was unconfirmed |
| Delete fails | Does not claim logout/revocation completed |
| Serialization error | Error is classified; does not restore a malformed `SecurityContext` |
| Storage recovers | New requests can read/save according to real state |
| Request canceled | Does not assume storage rolled back |
| One node loses connectivity | Other nodes continue processing using the same repository and policy |

In reactive code, avoid `onErrorResume(error -> Mono.empty())` across the whole repository chain. That can turn an outage into a non-existent session. Only fall back for well-defined errors that match business semantics.

If using a circuit breaker, test open/half-open/closed states and ensure protected routes fail closed when the session store cannot verify state.

## 18. Distinguishing WebSessionStore and ReactiveSessionRepository in Tests

These two related abstractions are not interchangeable:

| Check | ReactiveSessionRepository | WebSessionStore |
| --- | --- | --- |
| Create session | `createSession()` | `createWebSession()` |
| Read session | `findById(id)` | `retrieveSession(id)` |
| Save changes | `save(session)` | `WebSession.save()` through store |
| Delete | `deleteById(id)` | `removeSession(id)` |
| Data type | Spring Session's `Session` | WebFlux's `WebSession` |
| Purpose | Persistence contract | WebFlux session lifecycle adapter |

Repository tests verify storage semantics. Store tests verify the adapter converts properly. HTTP integration tests verify the resolver, manager, cookies, and lifecycle are wired correctly in the application context.

A complete test suite should cover all three levels. Testing only the repository can miss broken cookies; testing only HTTP with an in-memory store can leave Redis/JDBC serialization and TTLs untested.

## 19. Common Testing Pitfalls

- **Using `@WebFluxTest` and concluding the real repository ran:** the test slice may not load session infrastructure.
- **Mocking `ReactiveSessionRepository` in integration tests:** fails to test real storage.
- **Testing only `createSession()` and `save()`:** does not prove cookies and `WebSession` manager use that repository.
- **Not sending the cookie back on the second request:** every request may create a new session.
- **Assuming `WebTestClient` retains cookies automatically:** check the client API and pass cookies explicitly if no cookie jar is present.
- **Only deleting the cookie in the test:** does not prove the session was deleted in the repository.
- **Using virtual time to fast-forward Redis TTL:** the virtual scheduler does not control external storage clocks.
- **Calling `block()` inside reactive chains:** can cause deadlocks or mask subscription errors.
- **Catching errors into `Mono.empty()`:** turns repository outages into session misses.
- **Sharing namespaces:** parallel tests can read or delete each other's sessions.
- **Running only one instance:** does not prove sessions are shared across nodes.
- **Disabling security filters in all tests:** leaves `SecurityContext` persistence and restoration untested.

## 20. Recommended Test Matrix

| Group | Minimum test cases | Evidence |
| --- | --- | --- |
| Repository | create/save/find/delete | Session exists and is deleted properly |
| Attributes | write then read attribute | Serialization/deserialization works |
| WebSessionStore | create/retrieve/remove | Adapter maps properly |
| Cookie | `Set-Cookie` and subsequent request | Resolver restores the same session |
| Lifecycle | update, invalidate, expire | Session state transitions properly |
| Security | login then call protected route | `SecurityContext` is restored |
| TTL | before/after deadline, refresh | Expiration matches semantics |
| Events | created/deleted/expired | Only committed events are emitted |
| Failure | read/write/delete errors | Errors are not turned into fake anonymous sessions |
| Isolation | dedicated namespace, parallel tests | No data leakage across tests |
| Multi-instance | A creates, B reads, A deletes | Shared repository works across nodes |

Not every unit test needs to spin up a Redis container. Choose the appropriate test tier: fast unit tests for logic, contract tests for the repository, integration tests with real storage for TTL/serialization, and a few end-to-end tests for cookies/security/multi-instance behavior.

## 21. Pre-Merge Checklist

- [ ] Tests use a full WebFlux application context when verifying real wiring.
- [ ] `ReactiveSessionRepository` is injected as the real implementation, not a mock.
- [ ] The `WebSessionStore` adapter is tested against a real repository.
- [ ] The application context's `WebSessionManager` and `WebSessionIdResolver` are exercised in HTTP tests.
- [ ] Storage tests use a dedicated Redis/JDBC/reactive store and an isolated namespace.
- [ ] Tests cover create, save, retrieve, update, invalidate, and delete.
- [ ] Cookie name and cookie scope are verified.
- [ ] Cookies from the initial request are explicitly sent again on subsequent requests.
- [ ] TTL, refresh, and expiration boundaries are tested.
- [ ] Read/write/delete errors and recovery are tested.
- [ ] Reactive tests use `StepVerifier` and timeouts; no arbitrary blocking.
- [ ] `SecurityContext` is tested if the application uses sessions for authentication.
- [ ] Two application contexts/nodes are tested when deploying distributed instances.
- [ ] Event tests assert only guarantees the repository actually publishes.
- [ ] Session IDs, cookie values, tokens, and `SecurityContext` are never logged.

## 22. Self-Check Questions

You have mastered this lesson if you can answer:

- How does `ReactiveSessionRepository` differ from `WebSessionStore` in its role?
- Why does testing the repository directly not prove the cookie resolver works?
- When should you use `@SpringBootTest` instead of `@WebFluxTest`?
- How do you verify a session is created on the first request and restored on the second?
- Why must real Redis/JDBC/reactive storage be used for TTL and serialization integration tests?
- How does `StepVerifier` help verify reactive signals?
- Why does `withVirtualTime` not advance Redis TTL?
- How do you distinguish a missing session from a repository connection error?
- Why is testing two application contexts needed when an application runs multiple instances?
- How do you ensure tests do not share sessions or delete another test's data?

Testing WebFlux sessions requires verifying the entire path from cookies to `WebSessionManager`, the `WebSessionStore` adapter, and the real `ReactiveSessionRepository`. Combine contract tests, adapter tests, and HTTP integration tests; use `StepVerifier` for reactive signals, `WebTestClient` for cookie round-trips, and isolated storage for TTL, serialization, deletion, and failure scenarios. Only when requests through a real application context can create, restore, update, and delete the same session do you have evidence that WebFlux and Spring Session are wired properly together.
