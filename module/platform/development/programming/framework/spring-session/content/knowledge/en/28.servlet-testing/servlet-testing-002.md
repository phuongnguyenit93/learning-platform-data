# MockMvc with the Full Spring Session Filter Chain to Verify

MockMvc lets you test a Spring MVC application without starting a real web server. However, testing only the controller is not enough to prove Spring Session works properly. Session integration happens through `SessionRepositoryFilter`, the filter that wraps the request/response and delegates the `HttpSession` API to the Spring Session repository.

To verify that sessions are saved and reloaded, MockMvc must run with the application's actual application context and filter chain. The test should send a first request to create the session, extract the session cookie from the response, and send that cookie on the next request. When the repository is a real Redis or JDBC store, this verification proves the path from the HTTP request through the filter to the shared datastore.

## Objectives

After this lesson, you will be able to:

- Explain why MockMvc needs to run through `SessionRepositoryFilter`.
- Choose `@SpringBootTest` combined with `@AutoConfigureMockMvc` when the full filter chain is needed.
- Distinguish `webAppContextSetup` from `standaloneSetup`.
- Verify session creation, cookie issuance, attribute reloading, and invalidation.
- Understand the limitations of `MockHttpSession` when testing Spring Session persistence.
- Combine the Spring Security filter chain and CSRF test support.
- Verify filter order, the real repository, and the limitations of MockMvc compared to browser tests.

## 1. Why test through the filter?

In a Servlet application, `SessionRepositoryFilter` is the primary integration point between the Servlet container and Spring Session. The filter wraps `HttpServletRequest` and `HttpServletResponse` so calls to `getSession()`, `setAttribute()`, or `invalidate()` use the session repository instead of the container's local session.

High-level processing flow:

~~~mermaid
sequenceDiagram
    participant T as MockMvc test
    participant F as SessionRepositoryFilter
    participant C as Spring MVC controller
    participant R as SessionRepository
    participant D as Redis/JDBC
    T->>F: HTTP request + cookie if present
    F->>R: Load session by ID
    R->>D: Read session
    D-->>R: Session data
    R-->>F: Managed session
    F->>C: Dispatch wrapped request
    C->>C: Read or update HttpSession
    C-->>F: Response
    F->>R: Save or delete session
    R->>D: Write data
    D-->>R: Complete
    F-->>T: Response and Set-Cookie if needed
~~~

If a test bypasses the filter, the controller can still work with the `HttpSession` provided by the Mock Servlet API. The test can pass even if the Spring Session repository is never invoked. Therefore, what needs to be proven is not only that the controller reads back an attribute in a mock request context, but that the next request carrying the session cookie can load the data through Spring Session.

## 2. Components required in the test context

| Component | Role in testing |
|---|---|
| Spring MVC application context | Creates controllers, handler mappings, converters, and real web configuration |
| `SessionRepositoryFilter` | Delegates the `HttpSession` API to Spring Session |
| `SessionRepository` | Saves/loads sessions via Redis, JDBC, or the configured repository |
| `CookieSerializer` | Reads the session ID from cookies and issues cookies on the response |
| Spring Security filter chain | Enforces authentication, authorization, and CSRF if the application uses Spring Security |
| MockMvc | Constructs requests and asserts responses without needing a real HTTP port |

With Spring Boot, a common way to wire the filters from the application context into MockMvc is:

~~~java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class SessionMvcIntegrationTest {

    @Autowired
    MockMvc mockMvc;
}
~~~

`addFilters` defaults to `true` in Spring Boot's `@AutoConfigureMockMvc` configuration, but stating it explicitly makes the test's intent clear when reading the code. This configuration registers the filter beans in the application context with MockMvc. Check that test configuration does not override it with `addFilters = false`.

If you are not using Spring Boot, you can build MockMvc from `WebApplicationContext` and add the real filters:

~~~java
import jakarta.servlet.Filter;

MockMvc mockMvc = MockMvcBuilders
        .webAppContextSetup(webApplicationContext)
        .addFilters(sessionRepositoryFilter, springSecurityFilterChain)
        .build();
~~~

The code snippet illustrates adding filters; `sessionRepositoryFilter` and `springSecurityFilterChain` must be objects implementing Servlet `Filter` retrieved from the application configuration. A `SecurityFilterChain` bean only describes the security chain configuration and is not passed directly to `addFilters`; in a Spring Security application, the actual filter is usually `FilterChainProxy` registered under the name `springSecurityFilterChain`. Ensure the filters are added in the exact order the Servlet application uses. Do not instantiate a second `SessionRepositoryFilter` if the context already has the real filter.

## 3. Choosing webAppContextSetup or standaloneSetup?

| How MockMvc is built | Components loaded | Suitable for |
|---|---|---|
| `webAppContextSetup(context)` | Based on Spring `WebApplicationContext`; can include the application's filters | Integration testing of MVC, session configuration, and security |
| `standaloneSetup(controller)` | The controller and minimal MVC configuration supplied by the test | Fast unit tests for controllers, mappings, or responses |

`standaloneSetup` does not automatically load the application's full Servlet, Spring Session, and filter chain configuration. If you use it without adding the proper filters, the test does not prove Spring Session is persisting sessions.

When your goal is to verify the full Spring Session filter chain, prefer `@SpringBootTest` + `@AutoConfigureMockMvc` or `webAppContextSetup` with the real filters. You can keep `standaloneSetup` for other unit tests, but do not use its results to conclude that Spring Session persistence has been verified.

## 4. Using a real repository in tests

MockMvc only simulates the HTTP and Servlet layer. To test Spring Session, you need to configure an appropriate repository:

- JDBC: use `spring-session-jdbc`, a test datasource, and the corresponding Spring Session schema.
- Redis: use `spring-session-data-redis` and a test Redis instance.
- In-memory repository: useful for quickly verifying filter wiring, but does not prove data survives restarts or is shared across processes.

Example test profile configuration with JDBC:

~~~yaml
spring:
  datasource:
    url: jdbc:h2:mem:sessiontest;DB_CLOSE_DELAY=-1
    username: sa
    password:
  session:
    store-type: jdbc
    jdbc:
      initialize-schema: always
~~~

This is an example for a Spring Boot version supporting these properties and H2 in tests. You need the H2 JDBC driver, `spring-session-jdbc`, and the JDBC starter. For production databases, key integration tests should run on the same database type or an equivalent environment to catch SQL dialect, schema, transaction, and serialization differences.

If using Redis, tests should connect to a dedicated Redis container or a test Redis service managed by the test lifecycle. Never point tests at production Redis. When a test needs to verify shared data across instances, use the same repository backend for the corresponding application contexts.

Do not merely mock `SessionRepository` if the goal is to verify the filter-to-store path. Mocks can be useful for error tests or adapter unit tests, but they do not verify the cookie serializer, session ID mapping, schema, or actual TTL.

In Servlet examples, imports may use `jakarta.servlet.http` with Spring Boot 3/Spring Framework 6; older projects use `javax.servlet.http`. Use the namespace matching your application's Spring Framework generation.

## 5. Creating a session probe endpoint

A small controller can provide three operations: write an attribute, read an attribute, and invalidate the session. In a real project, place a similar endpoint in a test fixture or use an existing business endpoint; you do not necessarily need to add debug endpoints to production.

~~~java
@RestController
@RequestMapping("/test/session")
class SessionProbeController {

    @PostMapping("/value")
    String write(
            HttpServletRequest request,
            @RequestParam String value) {
        request.getSession(true).setAttribute("probe", value);
        return "saved";
    }

    @GetMapping("/value")
    ResponseEntity<String> read(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return ResponseEntity.notFound().build();
        }

        Object value = session.getAttribute("probe");
        if (value == null) {
            return ResponseEntity.notFound().build();
        }

        return ResponseEntity.ok(value.toString());
    }

    @PostMapping("/invalidate")
    ResponseEntity<Void> invalidate(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        return ResponseEntity.noContent().build();
    }
}
~~~

The controller uses `getSession(false)` when reading so it does not accidentally create a new session while checking for a non-existent one. Reading with the default `getSession()` could create a new session on the check request and mislead the test into thinking the old session still exists.

## 6. Testing session creation and round-trip via cookie

This is the core test: the first request writes an attribute; the response returns a session cookie; the second request sends that cookie and reads back the value.

~~~java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class SessionMvcIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void sessionAttributeIsAvailableOnNextRequest() throws Exception {
        MvcResult writeResult = mockMvc.perform(post("/test/session/value")
                        .param("value", "alpha"))
                .andExpect(status().isOk())
                .andReturn();

        Cookie sessionCookie =
                writeResult.getResponse().getCookie("SESSION");

        assertThat(sessionCookie).isNotNull();

        mockMvc.perform(get("/test/session/value")
                        .cookie(sessionCookie))
                .andExpect(status().isOk())
                .andExpect(content().string("alpha"));
    }
}
~~~

The example uses the common default cookie name of Spring Session Servlet, `SESSION`. If the application changes the cookie name via `CookieSerializer`, the test must use the configured name. When Spring Security has CSRF enabled, the POST needs a valid token; the next section shows how to add it.

The key point is that the second request only carries the session ID cookie. The test does not pass `MockHttpSession` or Java attributes from the previous request. As a result, the session must be loaded from the repository by the filter.

## 7. Why not just use MockHttpSession?

MockMvc supports `.session(new MockHttpSession())` to attach a mock session directly to a request. This is convenient for controller tests when you need to pre-populate an attribute or simulate Servlet state.

However, if the goal is to verify the Spring Session repository, passing `MockHttpSession` can make the test rely on the session provided by the mock Servlet request. It does not prove that the cookie issued by Spring Session can be used to load data from Redis/JDBC.

Distinction:

| Testing approach | What is verified |
|---|---|
| `.session(mockHttpSession)` | Controller handling of attributes in a mock session attached to the request |
| Request 1 creates session, extracts `Set-Cookie`, Request 2 sends `.cookie(cookie)` | Session ID path through the filter and repository |
| Using a real test repository | Both the filter path and the backend's persistence capability are verified |

`MockHttpSession` remains useful for controller tests focused on simple session logic. Just do not treat it as a substitute proof for a Spring Session round-trip.

## 8. Verifying the filter is actually applied

A successful round-trip test is stronger behavioral proof than merely checking that a bean exists. You can add several configuration checks:

- The application context contains a `SessionRepositoryFilter` bean of the expected type.
- MockMvc is configured with `addFilters = true` or filters are explicitly added.
- The filter chain places `SessionRepositoryFilter` before filters that use `HttpSession`, especially Spring Security.
- The response when creating a session includes `Set-Cookie` with the right name and attributes.
- The subsequent request sends the cookie and reads the data.

Do not only assert that a filter bean exists. The filter might exist without being registered in MockMvc, or the filter order might be wrong. Only an end-to-end check via request cookies verifies integration behavior.

### 8.1. Filter order

`SessionRepositoryFilter` must run before other filters that access `HttpSession`, so those filters see the session managed by Spring Session. Spring Security typically needs the session to store `SecurityContext`, apply session fixation protection, or perform logout.

In a Boot application, Spring Session auto-configuration sets the appropriate filter order. When manually constructing MockMvc or adding filters by hand, maintain the equivalent order. If a security filter is added before the session filter, part of the request may use the container session instead of the repository.

Do not add the same filter twice. A filter that is auto-registered in the context and also manually added to MockMvc can execute twice, producing unpredictable behavior.

## 9. Testing when Spring Security has CSRF enabled

When the application uses Spring Security, POST requests can be rejected if a CSRF token is missing. Tests should keep the security filter chain to verify the real configuration while supplying a valid token for requests intended to succeed.

Example with Spring Security Test:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;

mockMvc.perform(post("/test/session/value")
        .with(csrf())
        .param("value", "alpha"))
    .andExpect(status().isOk());
~~~

To verify the CSRF filter is active, send a POST without a token:

~~~java
mockMvc.perform(post("/test/session/value")
        .param("value", "alpha"))
    .andExpect(status().isForbidden());
~~~

Both examples assume the endpoint has appropriate access rules configured and the `spring-security-test` dependency is in test scope. If the endpoint requires authentication, add a test user, such as `.with(user("tester"))` or the appropriate annotation.

Do not disable CSRF just to make session tests pass easily. If the application authenticates with cookies, CSRF is part of the security configuration that must be verified.

## 10. Testing invalidation and expired cookies

When logging out or calling `session.invalidate()`, Spring Session must delete the session in the repository. The response also typically issues an expired cookie so the browser stops sending the old session ID.

A test can perform:

1. Create a session and extract the cookie.
2. Send a POST invalidate request with the cookie and CSRF token if Spring Security is enabled.
3. Verify the response status and `Set-Cookie` header according to the cookie serializer.
4. Send a read request with the old cookie.
5. Verify the session no longer has the old attribute; the endpoint returns 404 or creates a new session only when code explicitly requests one.

Do not only assert that the cookie has expired. Cookies are browser-side state; the repository must delete or invalidate the session on the server side. A client can still replay an old cookie using a custom HTTP client.

## 11. Testing multiple requests and session updates

MockMvc can send multiple consecutive requests with the same cookie to verify state is preserved across requests:

- Request A writes `theme=dark`.
- Request B reads `theme`.
- Request C changes it to `theme=light`.
- Request D confirms the new value.

For concurrency tests, issue multiple parallel requests with the same cookie and verify invariants. MockMvc is a synchronous API, but it can be invoked from multiple threads in a test. Even so, testing production behavior across multiple instances should still use a real server/container and shared store.

Do not assume `HttpSession` itself provides atomic read-modify-write. A test can prove data is saved and reloaded, yet fail to prove a counter or check-then-update sequence is atomic. For business rules, tests must verify synchronization mechanisms at the database or Redis layer.

## 12. Cookie flags and MockMvc limitations

MockMvc can inspect the `Set-Cookie` header emitted by the application:

~~~java
mockMvc.perform(post("/test/session/value")
        .with(csrf())
        .param("value", "alpha"))
    .andExpect(status().isOk())
    .andExpect(header().string(
            "Set-Cookie",
            org.hamcrest.Matchers.containsString("HttpOnly")));
~~~

You can also check `Secure`, `SameSite`, `Path`, and the cookie name per configuration. However, MockMvc does not enforce browser cookie policies. It does not decide whether a browser will send a cookie in an iframe, a cross-site POST, or a top-level navigation.

Therefore:

- MockMvc verifies that the server emits the right cookie headers.
- Browser automation verifies that the browser stores and sends cookies according to `SameSite`, `Secure`, `Domain`, and `Path`.
- Run tests over real HTTPS or a proxy environment close to production to verify `Secure` and forwarded headers.

Do not use MockMvc to conclude that a `SameSite=Lax` cookie blocks a CSRF request in a browser. That is browser behavior and requires browser testing.

## 13. Checking the session repository and backend data

When testing with JDBC, you can query the repository or test database to confirm session records are created and deleted. However, prefer testing via HTTP round-trips; direct SQL is a supplementary check for schema or persistence errors.

When testing with Redis, you can use the repository API or inspect keys in the test Redis instance. Avoid coupling tests to internal key structures unless necessary, because namespaces and serialization can change across versions/configurations.

What to verify:

- A session ID is issued and can be reloaded.
- Attributes are serialized and deserialized properly.
- Timeout/inactivity is applied according to configuration.
- Invalidation deletes or invalidates the session.
- Backend errors surface clearly instead of being misinterpreted as a missing session.
- Two application contexts sharing the same backend can read the same session.

## 14. Common mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Controller test passes but session does not exist in Redis/JDBC | MockMvc skipped filters or used a mock session | Enable filters and test with a cookie round-trip |
| POST unexpectedly returns 403 | Spring Security CSRF filter is active but the test lacks a token | Use `.with(csrf())` for valid requests; keep missing-token tests separate |
| Response has no session cookie | Controller never created a session, cookie serializer renamed it, or filter did not run | Check the endpoint, filter chain, and cookie name |
| Next request cannot read the attribute | Cookie was not sent, session was not saved, or repositories differ | Use the cookie from the response and verify the backend |
| `standaloneSetup` does not use Spring Session | Test does not load the full application context/filters | Use `webAppContextSetup` or Spring Boot MockMvc integration |
| Passed `.session(MockHttpSession)` and concluded repository works | Test relied on the mock Servlet session | Verify with a cookie round-trip through a real repository |
| Session filter runs twice | Filter was both auto-registered and manually added | Register it only once in the right order |
| Security filter sees a different session | Filter order does not match production | Place `SessionRepositoryFilter` before filters that need `HttpSession` |
| SameSite cookie test passes but browsers still behave differently | MockMvc does not enforce browser cookie policies | Run browser automation on target browsers |

## 15. Checklist for MockMvc with Spring Session

- [ ] Use `@SpringBootTest` and `@AutoConfigureMockMvc(addFilters = true)` when the full filter chain is needed.
- [ ] If using `webAppContextSetup`, add the real filters in the right order.
- [ ] Do not use `standaloneSetup` as proof of session persistence without attaching the real filters.
- [ ] Use an appropriate test repository: JDBC, Redis, or in-memory depending on the goal.
- [ ] Have the first request create the session and return the cookie.
- [ ] Have the next request send that cookie without passing `MockHttpSession`.
- [ ] Verify attributes are saved and reloaded.
- [ ] Verify invalidation and expired cookies.
- [ ] Keep the Spring Security filter chain and test CSRF tokens.
- [ ] Verify `SessionRepositoryFilter` runs before filters that use `HttpSession`.
- [ ] Check `Set-Cookie` flags, but use browser tests for real browser behavior.
- [ ] Avoid coupling tests to internal Redis key structures unless needed.
- [ ] Include integration tests with a real backend and multiple instances for critical flows.

MockMvc verifies Spring Session only when requests pass through `SessionRepositoryFilter` and the repository configured in the application context. Create the session on the first request, extract the cookie from the response, send the cookie on the next request, and verify the attribute is reloaded from the repository. Combine the real filter chain, Spring Security/CSRF, and an appropriate test backend; supplement with browser tests for cookie policies that MockMvc does not simulate.
