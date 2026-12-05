# MockHttpSession and Why It Is Not Enough to Prove Out-of-JVM Session Persistence

`MockHttpSession` is a simulated `HttpSession` implementation provided by Spring Test. It is very useful when testing controllers, filters, or services that read or write session attributes. However, when a test creates a `MockHttpSession` and passes that same object to multiple MockMvc requests, the data stays in the test's memory. Such a test proves the application code uses the Servlet API properly, but it does not prove that Spring Session wrote data to Redis/JDBC, that another JVM can read the session, or that the session survives an application restart.

To verify Spring Session persistence, you must put the real `SessionRepositoryFilter` and a real repository in the request path, so the session is identified by a cookie/session ID and read/written through an external store. Then you must verify that a subsequent request, another instance, or a new process can restore the same session. The level of evidence must match the claim being made: MockMvc can verify wiring and repository integration; Redis/JDBC Testcontainers verify real storage; and two independent processes or an application restart prove the session does not depend on the old JVM's memory.

## 1. Distinguishing session testing layers

Not every test involving `HttpSession` is a persistence test. You can divide them into layers:

| Layer | Common tools | What is proven |
|---|---|---|
| Unit test | Mock `HttpSession` or service | Logic for reading/writing session attributes |
| Servlet interaction test | `MockHttpSession` + MockMvc | Controller/filter interacts correctly with the Servlet API |
| Spring Session filter test | MockMvc + `SessionRepositoryFilter` + repository | Cookie, filter, and repository coordinate inside simulated requests |
| Repository integration test | Real Redis/JDBC or Testcontainers | Repository saves and restores sessions from an external store |
| Application restart test | External store + restarting context/process | Session survives after the old application instance stops |
| Multi-instance/process test | Two application processes or containers sharing a store | Independent instances can read the same session |

A test at a lower layer is still valuable, but its result must not be used to make claims about a higher layer. For instance, a passing `MockHttpSession` test does not prove Redis is configured.

## 2. What is MockHttpSession?

`MockHttpSession` is Spring Test's mock implementation of `HttpSession`. It stores attributes in an in-memory data structure inside the test, providing operations such as:
- `getAttribute` and `setAttribute`.
- `removeAttribute`.
- `invalidate`.
- `getId` and simulated creation/last-accessed times.
- Behaviors needed for controllers or filters to interact with the Servlet API.

It is not a Redis session, a JDBC session, or a session managed by a real container. It does not serialize objects on its own, send data to a datastore, or provide replication, Redis TTL, JDBC cleanup tasks, or datastore failover.

The purpose of this class is to provide a controllable `HttpSession` object in tests without running a real Servlet container.

## 3. Why passing the same MockHttpSession can produce misleading results

Example:

```java
MockHttpSession session = new MockHttpSession();

mockMvc.perform(post("/cart/items")
        .session(session)
        .param("sku", "SKU-10"))
    .andExpect(status().isOk());

mockMvc.perform(get("/cart")
        .session(session))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.items[0]").value("SKU-10"));
```

This test proves the controller can store and read attributes via `HttpSession`. The second request receives the exact same `MockHttpSession` object used by the first request. Because the data remains in that object, the assertion can pass even when:
- Spring Session Redis/JDBC is not enabled.
- `SessionRepositoryFilter` is not registered.
- Redis or the database is not running.
- The serializer cannot write the principal or DTO.
- The session cookie is not issued or not read.
- Another application instance cannot find the session.

This is the main reason this test is insufficient to prove out-of-JVM session persistence. The test does not establish an independent storage boundary; it keeps the session object in the same test memory.

## 4. What kinds of checks are MockMvc and MockHttpSession suited for?

Use `MockHttpSession` when the goal is to test Servlet behavior:
- A controller adds or removes a session attribute.
- A service updates a shopping cart or wizard state in the session.
- Logout calls `invalidate` according to the expected flow.
- A filter reads a session attribute to apply a rule.
- Application code handles a missing session or missing attribute.

Example logout check:

```java
MockHttpSession session = new MockHttpSession();
session.setAttribute("userId", "user-42");

mockMvc.perform(post("/logout").session(session))
        .andExpect(status().is3xxRedirection());

assertThat(session.isInvalid()).isTrue();
```

This tests interaction with a simulated session. It does not prove that the Redis/JDBC record was deleted or that the old session ID cannot be restored by another node. For logout persistence, you must send a request with the old cookie through the Spring Session filter and confirm the repository no longer returns a valid session.

## 5. Distinguishing MockHttpSession from SessionRepository

Spring Session uses `SessionRepository` to store and look up sessions. Examples:
- `RedisSessionRepository` or `RedisIndexedSessionRepository` for Redis.
- `JdbcIndexedSessionRepository` for JDBC.
- `MapSessionRepository` for certain tests or in-memory configurations.

`SessionRepositoryFilter` wraps the Servlet request/response to replace container session access with the Spring Session repository. When a request carries a session ID cookie, the filter resolves the session from the repository, exposes a compatible `HttpSession` API, and saves changes as configured.

`MockHttpSession` is not a `SessionRepository`. It does not test that the filter calls `findById` or `save` on a repository. If the goal is to prove persistence, the test must go through the filter and a real repository.

## 6. Testing the filter and repository with MockMvc

MockMvc can still test Spring Session integration at the filter level if the test context registers the proper `SessionRepositoryFilter` and repository. Ensure that:
- Spring Session auto-configuration or explicit Servlet configuration is loaded.
- The filter is actually in the MockMvc filter chain.
- The filter order is correct, especially before Spring Security filters that need `HttpSession`.
- The test repository is the implementation you intend to test.
- The subsequent request uses the cookie from the previous response rather than passing `MockHttpSession`.

Illustrative example:

```java
MvcResult first = mockMvc.perform(post("/test/session")
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"value\":\"stored\"}"))
    .andExpect(status().isOk())
    .andReturn();

Cookie sessionCookie = first.getResponse().getCookie("SESSION");
assertThat(sessionCookie).isNotNull();

mockMvc.perform(get("/test/session")
        .cookie(sessionCookie))
    .andExpect(status().isOk())
    .andExpect(content().string("stored"));
```

The cookie name `SESSION` is only a common default; if the application customizes `CookieSerializer` or `HttpSessionIdResolver`, the test must extract the configured cookie. Do not fabricate a session ID or assume the cookie value equals the raw repository ID, because the serializer may encode or transform the value.

This test can prove that the second request resolves the session via the cookie and filter within the test context. However, if the repository is an in-memory map, or both requests still share the same JVM/context, it does not yet prove real Redis/JDBC or a process boundary.

## 7. Avoiding accidentally bypassing the Spring Session filter

Several test patterns attach a `MockHttpSession` directly to the request:
- `.session(mockHttpSession)` in MockMvc.
- `.sessionAttr(...)` to set attributes.
- `@WithMockUser` or `SecurityMockMvcRequestPostProcessors.user` to create an `Authentication` for the request.
- Manually attaching a `SecurityContext` to the mock request/session.

These approaches are useful for testing authorization or controllers, but they do not by themselves prove that login creates a session in the repository. `@WithMockUser` is especially helpful for per-request permission checks; it does not run the full credential authentication flow and does not verify that `SecurityContext` was serialized into Redis/JDBC.

When testing persistence, initialize state through the real endpoint or authentication filter, capture the cookie from the response, and send that cookie in the next request. Avoid passing a mock session object across multiple requests.

## 8. Designing a minimal session test endpoint

In integration tests, you can create an endpoint active only under the test profile to write and read a deterministic value:

```java
@RestController
@RequestMapping("/test/session")
class SessionProbeController {

    @PostMapping
    String write(HttpSession session) {
        session.setAttribute("probe", "stored-value");
        return "written";
    }

    @GetMapping
    String read(HttpSession session) {
        Object value = session.getAttribute("probe");
        return value == null ? "missing" : value.toString();
    }
}
```

This endpoint must be enabled only in the test profile or test module. Never ship an endpoint that arbitrarily reads/writes the session to production.

The test should invoke POST without passing `MockHttpSession`, extract `Set-Cookie` from the response, and then call GET with that cookie. If GET returns `stored-value`, you have proven the request path through the filter/repository preserves the attribute across two requests. To prove external persistence, the repository must be real Redis/JDBC and the test must also check across another instance/process or after a restart.

## 9. Integration testing with Redis Testcontainers

Testcontainers can start real Redis in the test environment. The Spring Boot application connects to the Redis container and uses the Spring Session Redis repository just like in production.

Example JUnit 5 skeleton:

```java
@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RedisSessionPersistenceIT {

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
    }

    // Test calls the real endpoint over HTTP and keeps the cookie across requests.
}
```

Property names depend on the Spring Boot version: older versions may use a different Redis prefix. Verify the actual dependencies and let Spring Boot configure the appropriate connection factory.

Use `RANDOM_PORT` so requests go through a real embedded Servlet container and filter chain. The Redis container runs outside the application process, so sessions are stored in an independent service. Still, a single test should verify both the cookie round-trip and the repository to prove data is genuinely written.

## 10. Preserving cookies across real HTTP requests

A straightforward approach is using `java.net.http.HttpClient` with `CookieManager` so the client automatically captures `Set-Cookie` and sends the cookie on the next request.

Example skeleton:

```java
CookieManager cookieManager = new CookieManager();
cookieManager.setCookiePolicy(CookiePolicy.ACCEPT_ALL);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookieManager)
        .build();

HttpRequest writeRequest = HttpRequest.newBuilder()
        .uri(URI.create(baseUrl + "/test/session"))
        .POST(HttpRequest.BodyPublishers.noBody())
        .build();

HttpResponse<String> writeResponse = client.send(
        writeRequest, HttpResponse.BodyHandlers.ofString());

assertEquals(200, writeResponse.statusCode());

HttpRequest readRequest = HttpRequest.newBuilder()
        .uri(URI.create(baseUrl + "/test/session"))
        .GET()
        .build();

HttpResponse<String> readResponse = client.send(
        readRequest, HttpResponse.BodyHandlers.ofString());

assertEquals("stored-value", readResponse.body());
```

`CookieManager` retains the cookie received from the first response and sends the matching cookie on the second request. This tests real HTTP cookie behavior better than passing `MockHttpSession` directly.

In a real test, `baseUrl` comes from `@LocalServerPort` or a test server URI. The POST/GET endpoints in the example above must be enabled in the test profile. If the response does not issue a cookie, check filter registration, the resolver, the cookie serializer, and whether the endpoint actually creates a session.

## 11. Inspecting the repository directly

In addition to the HTTP round-trip, you can query the Spring-configured `SessionRepository` to confirm the session exists in the store.

High-level example:

```java
Session session = sessionRepository.findById(sessionId);

assertThat(session).isNotNull();
assertThat(session.getAttribute("probe"))
        .isEqualTo("stored-value");
```

How you obtain `sessionId` must respect `HttpSessionIdResolver` or the cookie serializer. Do not assume the cookie value is always the raw repository ID. You can obtain the session ID from a test-only endpoint or decode the cookie using the same configured resolver/serializer.

Reading from the same repository bean in the same context proves the repository holds data, but if the repository is an in-memory implementation, it still does not prove external storage. Verify that the bean implementation is the expected Redis/JDBC repository and inspect data in Redis/the database when needed.

Do not use internal APIs or construct keys according to the Redis implementation's structure when the test can verify through the public repository API. Key structure is an implementation detail that can change across versions.

## 12. Proving a session survives an application context restart

To prove a session does not reside only in the old context's heap:
1. Start the application with external Redis/JDBC.
2. Send a request that creates a session and save the cookie and session ID in the test harness.
3. Confirm the repository finds the session.
4. Stop the application context or process.
5. Start a new instance with the same repository namespace/schema and serializer.
6. Send a new request with the old cookie.
7. Confirm the new application restores the session attribute.

A critical condition is that the external store must remain running while the application stops. If the test also wipes the Redis container or creates a fresh database/schema, it is not testing persistence across restarts.

Restarting the Spring context in the same JVM proves the session does not depend on the old beans/context, but it is not yet proof across two independent JVMs. To claim "out of JVM", use a new application process/container or two independent Java processes connected to the same Redis/JDBC store.

## 13. Testing two application instances sharing a repository

A multi-instance test can run two Spring Boot application contexts or two separate containers:
- Instances A and B have separate ports, beans, and Servlet containers.
- Both connect to the same Redis/JDBC test store.
- Both use the same cookie name, namespace/schema, and serializer.
- POST creates a session via A.
- GET uses the cookie received from A via B.
- B must read the attribute that was written.

Diagram:

```mermaid
sequenceDiagram
    participant T as Test client
    participant A as App instance A
    participant R as Redis/JDBC
    participant B as App instance B
    T->>A: POST /test/session
    A->>R: Save session + attribute
    R-->>A: Save completed
    A-->>T: 200 + Set-Cookie
    T->>B: GET /test/session + cookie
    B->>R: Find session by ID
    R-->>B: Session attributes
    B-->>T: stored-value
```

This test proves two instances with independent application contexts can share a repository. If both instances still live in the same JVM, accurately describe the result as multi-context/shared-store. To prove the JVM boundary, run them in separate processes or containers.

## 14. What should Redis persistence tests check?

With Redis, beyond reading/writing attributes, you should check:
- Sessions are written under the expected namespace.
- The serializer handles the session attribute types in use.
- Session IDs are resolved via the cookie as configured.
- Subsequent requests read updated data from the repository.
- Logout/invalidation prevents the session from being restored.
- TTL or `maxInactiveInterval` has the expected value.
- Expired sessions are handled according to repository semantics.
- Two instances can read the same session.
- Redis restart/failover is tested for desired durability if that is an operational requirement.

Do not merely use `MapSessionRepository` in a test and call it Redis integration. Verify that the Spring context actually uses the Redis repository and connects to the Redis container.

If using Redis Cluster/Sentinel in production, a single Redis instance in Testcontainers only proves basic serializer and repository integration. You need a test environment closer to production topology to verify failover, replication lag, and event delivery.

## 15. What should JDBC persistence tests check?

With Spring Session JDBC:
- Use a real test database, such as PostgreSQL or MySQL Testcontainers.
- Run the Spring Session schema matching the exact version.
- Confirm `JdbcIndexedSessionRepository` or the expected JDBC repository is configured.
- Write a session via an HTTP request and verify the next request reads it.
- Verify session attribute serialization/conversion.
- Verify updates, invalidation, and cleanup.
- Verify the right transaction manager and `DataSource`.
- If using a custom table name/schema, confirm queries target the right table.

Do not replace the JDBC repository with in-memory H2 and conclude you have tested external database persistence when production uses PostgreSQL/MySQL with different column types, SQL, and transaction semantics. H2 is still useful for fast tests, but integration tests on the real DBMS are needed before claiming production compatibility.

## 16. Testing Spring Security SecurityContext persistence

A session commonly contains the `SPRING_SECURITY_CONTEXT` attribute. To prove login is preserved through the repository:
1. Submit credentials through form login or a real authentication flow.
2. Capture the session cookie from the response.
3. Send a request to a protected endpoint using that cookie.
4. Confirm the endpoint sees the expected principal and authorities.
5. Verify the repository holds the saved `SecurityContext`.
6. Log out and resend the old cookie.
7. Confirm the next request is no longer authenticated.

`@WithMockUser` is insufficient for this test because it can place an `Authentication` into the test security context without running the real login flow and session persistence.

For fast authorization tests, `@WithMockUser` remains appropriate. Keep test names and assertion scopes distinct so readers do not confuse an authorization unit test with a login/session integration test.

## 17. Testing serialization and session attribute types

A session may hold DTOs, collections, principals, or a `SecurityContext`. The real repository must serialize and deserialize those types.

Tests should cover:
- Standard types like `String`, numbers, and `Boolean`.
- Custom DTOs.
- Nested collections within design bounds.
- Real `Principal` and `Authentication` objects.
- Payloads written by an earlier application version.
- Non-allowlisted types or invalid payloads.
- Serialization errors on write and deserialization errors on read.

If tests only store plain strings, they do not check compatibility issues with principals or `SecurityContext`. Conversely, do not put JPA entities, sockets, request objects, or large object graphs into the session just to increase coverage.

When the serializer changes, run tests against session fixture data produced by the older version. This catches rolling-deployment issues before logged-in users are forced to re-authenticate or requests throw errors.

## 18. Testing TTL and expiration

`MockHttpSession` does not enforce Redis TTL or JDBC cleanup semantics. To test expiration:
- Configure a short timeout in the integration test profile.
- Create a session via an HTTP request.
- Wait or advance time in a way supported by the repository.
- Send a request with the old cookie.
- Confirm the session is no longer restored.
- Check session destruction events or cleanup if the application relies on them.

Avoid arbitrary long `Thread.sleep` calls in tests because they slow down CI and introduce flakiness. You can use a clock abstraction for application-owned logic; for Redis/database TTL, use integration tests with short timeouts, deadline-bounded polling, or appropriate test tools. Do not replace real TTL with a mock clock and claim Redis expiration has been tested.

## 19. Testing logout and session revocation

For logout, distinguish:
- The cookie is cleared in the browser.
- The session is invalidated in the Servlet API.
- The session record is deleted/marked expired in the repository.
- `SecurityContext` is cleared.
- WebSockets or dependent sessions are closed via events if the application integrates them.

A stronger test:
1. Log in and capture the cookie.
2. Send a protected request and verify success.
3. Send a logout request with that cookie and the appropriate CSRF token.
4. Resend the old cookie to the protected endpoint.
5. Confirm the request is redirected or rejected as unauthenticated.
6. Confirm the repository no longer holds a valid session.

Do not only assert that the logout response includes a `Set-Cookie` clearing the cookie. If the server-side session still exists, a client retaining the old cookie can keep using it.

## 20. Testing concurrency and multiple requests on the same session

Two concurrent requests may read and then write the same session. A shared `MockHttpSession` in a test may not reflect real repository, transaction, or serialization behavior.

Integration tests should:
- Send two parallel requests with the same cookie.
- Update different attributes and the same attribute.
- Check for lost updates depending on `SaveMode`/`FlushMode`.
- Confirm the repository does not end up with corrupted data.
- Exercise logout concurrently with a protected request.
- Exercise session ID rotation while another request is in flight if the system requires it.

Do not assume Spring Session turns a session into a synchronized transaction across all requests. If the application needs atomic updates to business data, use transactions/locking in the domain store rather than relying on session attributes.

## 21. Tool selection table by testing goal

| Goal | Appropriate testing approach | Insufficient if using only |
|---|---|---|
| Controller stores attribute | MockMvc + `MockHttpSession` | Cannot conclude anything about Redis/JDBC |
| Filter chain and cookie resolver | MockMvc + `SessionRepositoryFilter` + cookie round-trip | Passing the same mock session object |
| Redis repository serialization | Redis Testcontainers + real repository | `MapSessionRepository` |
| JDBC schema and conversion | DBMS Testcontainers + `JdbcIndexedSessionRepository` | H2 only if production DB differs |
| Session across restart | External store + restart context/process | Two requests in the same MockMvc test |
| Session between two instances | Two contexts/containers + shared store | Two requests to the same context |
| Session across JVM boundary | Two independent processes/containers | Two repository beans in the same JVM |
| `SecurityContext` persistence | Real login flow + cookie + protected request | `@WithMockUser` alone |
| TTL/expiration | Real repository/store and timeout test | `MockHttpSession` |
| Server-side logout | Old cookie after invalidation + repository check | Checking only the response cookie |

## 22. Common test pitfalls and how to diagnose them

| Symptom | Possible cause | How to check |
|---|---|---|
| Test passes even with Redis stopped | Using `MockHttpSession` or an in-memory repository | Inspect the repository bean and test profile |
| Second request still sees the attribute without a cookie | Same mock session object was passed again | Rewrite the test using a cookie round-trip |
| MockMvc does not issue a session cookie | Session filter is not registered, endpoint does not create a session, or resolver differs | Check the filter chain, response headers, and cookie serializer |
| Redis has the session but the app cannot read it | Mismatched namespace, cookie, serializer, or session ID resolver | Compare instance configurations |
| Login test passes but next request is anonymous | `SecurityContext` is not saved or repository/filter is inactive | Check the login flow and `SecurityContextRepository` |
| H2 test passes but PostgreSQL fails | Different schema, SQL, or column types | Use Testcontainers with the production DBMS |
| Session remains after logout | Only cleared the cookie without invalidating the repository | Resend the old cookie and inspect the store |
| Expiration test is flaky | Fixed sleep; TTL/event cleanup has latency | Poll with a deadline and separate timeout logic from cleanup |

## 23. Process for building a reliable test suite

A balanced test suite may include:

1. Unit tests for services manipulating session attributes.
2. MockMvc tests with `MockHttpSession` for controller/filter semantics.
3. MockMvc + Spring Session filter + cookie round-trip to verify wiring.
4. Redis Testcontainers integration tests.
5. JDBC Testcontainers integration tests if the application supports JDBC.
6. Security login/logout integration tests.
7. Serialization compatibility tests with old session fixtures.
8. TTL/expiration tests.
9. Two-instance/shared-store tests.
10. Restart or process-boundary tests for out-of-JVM persistence requirements.
11. Concurrency tests for simultaneous session updates and logout.

You do not need to run every topology test in every unit test loop. Run fast tests on every commit and place Redis/JDBC, multi-instance, and restart tests in the appropriate integration pipeline. Before releasing, however, you must have evidence from a real repository for the features production depends on.

## 24. Checklist to claim out-of-JVM session persistence

Before concluding that Spring Session persistence works:

- The test context uses the real Redis/JDBC repository, not `MapSessionRepository`.
- `SessionRepositoryFilter` is registered in the Servlet filter chain.
- The session-creating request passes through the filter and repository.
- The response issues a session cookie per the configured resolver.
- The next request resends the cookie without passing `MockHttpSession`.
- The repository finds the session and stored attributes.
- The serializer reads back all required data types.
- Logout/invalidation prevents the old cookie from restoring the session.
- TTL/expiration is verified against a real store.
- For multi-instance requirements, another context/instance reads the same session.
- For cross-JVM requirements, a new process reads the session after the old process stops.
- The test report accurately states the level of evidence executed.

A MockMvc test with a cookie round-trip and Redis Testcontainers is solid evidence for repository integration. A test with two application contexts proves sharing across contexts. Only a test with two independent application processes or containers directly proves out-of-JVM session recovery.

## 25. Conclusion

`MockHttpSession` is the right tool for unit tests and Servlet interaction tests. It lets you create a controllable simulated `HttpSession` without needing a real container. However, when a test passes the same mock object across multiple requests, data remains in test memory; the test does not prove that sessions are serialized, written to Redis/JDBC, shared across instances, or preserved after the JVM stops.

To verify Spring Session, place `SessionRepositoryFilter` and a real repository in the request path, create a session over HTTP, capture the cookie from the response, and send it on the next request. Use Testcontainers for Redis/JDBC, verify the repository, logout, and TTL; and use independent instances or processes when you need to prove sharing outside the JVM. State clearly whether a test proves controller behavior, repository integration, application restart, or a process boundary to avoid claiming more than the evidence supports.
