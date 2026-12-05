# Running in Parallel Without Sharing Sessions, Ports, or Mutable Data

A security test that passes when run alone yet fails when CI runs multiple tests concurrently usually does not prove that Spring Security is broken. The culprit may be test A reusing test B's `MockHttpSession`, two mock Identity Providers fighting over port `9090`, one test wiping an entire table while another queries it, or one user's `SecurityContext` lingering in a `static` field for another user to read. This is not merely a "flaky test" annoyance: tests that lose independence mask authorization bugs and mislead us into thinking a user can or cannot access resources.

In the **Test Suites and CI** chapter of the **SPRING_SECURITY_TESTING** module, this lesson shows how to structure and run a Spring Security test suite in parallel **without sharing sessions, fixed ports, or mutable data across concurrent executions**. The module aims to verify authentication, authorization, and real HTTP protection across both **Servlet** with `MockMvc` and **Reactive** with `WebTestClient`. We use `spring-security-test`, `@WithMockUser`, `SecurityContext`, simulated JWT/OAuth2/OIDC principals, and allow/deny cases, while keeping a crisp boundary between mock-principal tests and real login/token tests.

## 1. What must be isolated when enabling parallelism?

Running two JUnit tests concurrently does not mean they may share data. Each case needs an **explicit ownership scope** for mutable state. Spring beans are normally singletons and Spring TestContext can cache application contexts, so you cannot assume each method gets a brand-new application.

| Resource | Risk when running in parallel | Preferred strategy |
|---|---|---|
| `MockHttpSession` / Servlet session | User A sees user B's cart or login | Fresh session per case; share a session only inside an intentional scenario |
| WebFlux `WebSession`/cookie | OAuth2 callback uses wrong session/state | Independent cookie jar or session fixture; never hold cookies in static fields |
| `SecurityContextHolder` | ThreadLocal retains user from manual test setup | Let Spring Security Test manage context; if set manually, clear with `clearContext()` |
| Reactor Context | Cached publisher or subscription outside request | Bind authentication per subscription; never cache shared identity data |
| `MockWebServer` / WireMock / mock IdP | Fixed port collisions; queued responses popped by another test | Bind port `0` and read actual port; scoped server; routing dispatcher |
| Application HTTP server | Two JVMs both try to bind `8080` | `RANDOM_PORT` or runtime-assigned port; never guess a "free port" |
| Database / repository | Test A deletes test B's data | Separate database/schema or namespaced records with scoped cleanup |
| Cache, token store, clock | Stale authorities/expired tokens/values from earlier test | Isolated cache fixtures, injected clock, controlled resets |
| Test data builders / `Map`/`List` | Shared mutation breaks assertions | Factories producing fresh objects, immutable copies |
| Spring application context | One test mutates a singleton bean another test reads | Keep singletons immutable; separate contexts when configs differ |
| Temp files, logs, and artifacts | Two jobs overwrite the same filename | `@TempDir` or workspace/job-specific directories |

Two essential questions for every fixture are: **Who owns the resource?** and **when is it cleaned up?** If the answer is simply "all tests share it to be faster", that fixture is likely unsafe in parallel.

```mermaid
flowchart TB
    CI["CI job"] --> F1["Fork / JVM A"]
    CI --> F2["Fork / JVM B"]
    F1 --> T1["Test: alice / tenant-a"]
    F1 --> T2["Test: bob / tenant-b"]
    F2 --> T3["Test: OIDC callback"]
    T1 --> S1["Session A + data A"]
    T2 --> S2["Session B + data B"]
    T3 --> S3["Session C + mock IdP C"]
    T1 -.->|"No shared mutation"| T2
    T2 -.->|"No fixed port contention"| T3
```

Parallelism can occur at **multiple layers simultaneously**: JUnit Jupiter running methods/classes concurrently in one JVM, Gradle/Maven spawning multiple JVM forks, and CI running multiple jobs/agents. Locks or `ThreadLocal`s in one JVM do **not** protect resources shared across other JVMs/agents.

## 2. What does "independent" mean in security tests?

Two independent tests must yield the exact same outcome whether:

1. Run alone.
2. Run in the suite in a different order.
3. Run concurrently with tests having different principals/roles/tenants.
4. Run repeatedly on the same machine/CI worker.
5. Run while mock IdPs and databases from other tests are also active.

For example, an authorization test with `jwt()`/`mockJwt()` must verify **the principal and authorities granted to that specific request**, rather than reading a principal from a global variable set by an earlier test.

| Test case | Principal / session | Data fixture | Expected outcome |
|---|---|---|---|
| Alice reads tenant A invoice | Alice, `SCOPE_invoices.read`, dedicated session or Bearer identity | Invoice A | Allowed |
| Bob reads tenant A invoice | Bob, tenant B, valid read authority | Same invoice type, isolated fixture | Denied per tenant policy |
| Anonymous reads invoice | No Authentication | Independent fixture | 401 or redirect per entry point |
| Alice lacks scope | Alice, write scope but no read scope | Invoice A | 403 |
| Alice's OIDC callback | Alice flow's state/cookie | Alice's code/token fixture | Only Alice's flow succeeds |
| Bob's OIDC callback | Bob flow's state/cookie | Bob's code/token fixture | Cannot use Alice's state/cookie |

Do not check only that every case returns the right HTTP code. For allow cases, assert the response carries **that case's exact user or tenant**; for deny cases, assert zero sensitive data leaks. If every request returns 403 because a database was wiped mid-flight, a "missing permission blocked" test might turn green for the wrong reason.

## 3. Enabling JUnit Jupiter parallelism deliberately

JUnit Jupiter can configure parallelism via `junit-platform.properties` in test resources:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
```

This is an **example configuration**, not advice to always run 4 threads. Parallelism must fit CPU, database pools, mock server capacity, and CI resources. To run **classes in parallel** while keeping **methods within a class sequential**, configure:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = same_thread
junit.jupiter.execution.parallel.mode.classes.default = concurrent
```

The second mode can serve as a safer stepping stone for integration tests sharing a mock server with queued responses **inside the same class**. It does not automatically isolate global resources: two classes still run concurrently.

### Overriding per class

```java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.CONCURRENT)
class StatelessAuthorizationTests {
    // Uses only fresh fixtures per method.
}

@Execution(ExecutionMode.SAME_THREAD)
class IdpFlowWithSharedQueueTests {
    // Temporarily serializes methods because queue fixture has ordered state.
}
```

`@Execution(SAME_THREAD)` is a **scope-control workaround**, not a substitute for removing shared mutable state. If other classes access the same queue, file, or database, annotating one class is insufficient.

### `@TestInstance` and test-object state

JUnit Jupiter normally creates a test class instance per method under the default `PER_METHOD` lifecycle. If using `@TestInstance(PER_CLASS)`, methods can share instance fields; exercise extreme care before running concurrently.

```java
// RISKY if methods run concurrently:
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@Execution(ExecutionMode.CONCURRENT)
class SharedStateExample {
    private String currentUser; // Shared mutable state.
}
```

Never store the "current test's" principal, session, or request body in a field of a test class with concurrent execution. Use local variables inside each test or fresh fixture objects per method. `@BeforeEach` **does not automatically make static fields or shared singletons independent**.

## 4. Servlet: every request and every test gets its own session

A `MockHttpSession` simulates an HTTP session and holds mutable state. Never place it in a `static final` field for convenience:

```java
// WRONG: two tests can accidentally share a session and SecurityContext.
static final MockHttpSession SHARED_SESSION = new MockHttpSession();
```

When testing a controller that only needs a simulated principal, attach the identity **directly on the request**:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;

mockMvc.perform(get("/api/me")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("ROLE_MEMBER"))))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.name").value("alice"));
```

In another request, use `user("bob")`. What matters is not the helper name, but that **each request defines its own Authentication** instead of reading a user from a global mutable holder.

### When real session persistence must be verified

If the requirement is "log in once, a second request on the same session stays authenticated", let Spring Security perform real login in the test and keep the session **within that scenario**. The `user()` post-processor and `@WithMockUser` annotation primarily build simulated Authentication for requests; they do not prove username/password login or session persistence.

Model of a session-based test:

```java
// Each method creates or receives a fresh session in its own fixture.
MockHttpSession aliceSession = new MockHttpSession();
MockHttpSession bobSession = new MockHttpSession();

assertThat(aliceSession).isNotSameAs(bobSession);
// Real login test for Alice using aliceSession and matching cookie/state.
// Real login test for Bob using bobSession and matching cookie/state.
// Never store either in a static variable shared by callbacks.
```

**Do not** conclude login persistence works just because calling `mockMvc.perform(...with(user("alice")).session(aliceSession))` twice succeeds: each request was still injected with simulated authentication. To verify real sessions, submit the login form/OIDC callback through the real filter chain and then hit a protected endpoint **without attaching `user()`** on the second request.

## 5. `@WithMockUser`, `SecurityContextHolder`, and state cleanup

Spring Security Test uses test execution listeners to populate and clear the security context around supported tests. `@WithMockUser` is convenient for tests with a fixed principal:

```java
@Test
@WithMockUser(username = "alice", authorities = "ROLE_MEMBER")
void aliceCanReadProfile() throws Exception {
    mockMvc.perform(get("/api/me"))
            .andExpect(status().isOk());
}
```

When using `@WithMockUser`, do not add custom logic turning `SecurityContextHolder` into a static field to "save setup". In Servlet, context storage defaults to `ThreadLocal`; each test thread must be managed and cleared cleanly after use.

For **unit tests that set context manually**, clean up even if assertions fail:

```java
import org.junit.jupiter.api.AfterEach;
import org.springframework.security.core.context.SecurityContextHolder;

@AfterEach
void clearSecurityContextCreatedManually() {
    SecurityContextHolder.clearContext();
}
```

`clearContext()` here is for tests that manually call `setContext(...)` or change the strategy. It does not replace session repository management, invalidate a user's real session, or clear Reactor Context in a reactive publisher.

### New threads do not inherit `@WithMockUser` by default

If a test calls `CompletableFuture.supplyAsync(...)` to run `MockMvc.perform(...)` from a worker thread, do not assume the test thread's `@WithMockUser` propagates to the worker. Use `.with(user(...))`/`.with(jwt(...))` on **each request** when testing identity concurrency, or an explicitly controlled test propagation mechanism.

Never switch all tests to `SecurityContextHolder.MODE_INHERITABLETHREADLOCAL` as a "quick fix" for missing principals; that strategy can accidentally leak context across thread pools. For controller/authorization tests, passing principals at the request level is far clearer.

## 6. MockMvc concurrency test: Alice and Bob never see each other

Suppose `GET /api/me` returns JSON containing `Authentication.getName()` and `SecurityFilterChain` requires an authenticated user. Example using two concurrent tasks to catch tests relying on a global identity variable:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MockMvc;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

class ConcurrentIdentityMvcTest {

    @Autowired MockMvc mvc; // Inside a suitable @SpringBootTest/@AutoConfigureMockMvc.

    @Test
    void concurrentRequestsKeepTheirOwnPrincipal() throws Exception {
        var executor = Executors.newFixedThreadPool(2);
        var start = new CountDownLatch(1);

        try {
            Future<String> aliceResult = executor.submit(() -> {
                start.await();
                return mvc.perform(get("/api/me")
                        .with(user("alice").roles("MEMBER")))
                    .andExpect(status().isOk())
                    .andReturn().getResponse().getContentAsString();
            });

            Future<String> bobResult = executor.submit(() -> {
                start.await();
                return mvc.perform(get("/api/me")
                        .with(user("bob").roles("MEMBER")))
                    .andExpect(status().isOk())
                    .andReturn().getResponse().getContentAsString();
            });

            start.countDown();

            assertThat(aliceResult.get(5, TimeUnit.SECONDS))
                    .contains("alice")
                    .doesNotContain("bob");
            assertThat(bobResult.get(5, TimeUnit.SECONDS))
                    .contains("bob")
                    .doesNotContain("alice");
        } finally {
            executor.shutdownNow();
        }
    }
}
```

This is an **illustrative method inside a test context that already has `MockMvc`, endpoint `/api/me`, and security filters**. It proves request-level principals are not swapped between two concurrent requests; it does **not** prove session persistence or real password/JWT handling. For JSON, you can replace `contains(...)` with `ObjectMapper` reading the `name` field for stricter checks.

The test uses `CountDownLatch` so both tasks start near-simultaneously; never use `Thread.sleep(...)` and assume overlap. Timeouts in `Future.get(...)` help catch deadlocks, though on very slow CI runners adjust reasonably rather than raising infinitely. Never leave executor threads alive after the test ends.

**Note:** The application under test itself must be thread-safe. If a singleton controller stores `currentUser` in a field and returns it, two requests can mix users even with proper test fixtures. Concurrency tests catch this exact shared-state bug.

## 7. Reactive: `WebTestClient` and per-subscription Reactor Context

In WebFlux, the security context travels in **Reactor Context**; never use a global `SecurityContextHolder` ThreadLocal to represent a request. When testing HTTP, use Reactive configurers per request/test client:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockJwt;

WebTestClient aliceClient = baseClient.mutateWith(
    mockJwt()
        .jwt(jwt -> jwt.subject("alice")
                .claim("tenant_id", "tenant-a"))
        .authorities(new SimpleGrantedAuthority(
                "SCOPE_profile.read")));

WebTestClient bobClient = baseClient.mutateWith(
    mockJwt()
        .jwt(jwt -> jwt.subject("bob")
                .claim("tenant_id", "tenant-b"))
        .authorities(new SimpleGrantedAuthority(
                "SCOPE_profile.read")));

aliceClient.get().uri("/api/me").exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.name").isEqualTo("alice");

bobClient.get().uri("/api/me").exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.name").isEqualTo("bob");
```

This snippet assumes `baseClient` attaches `SecurityWebFilterChain`, the endpoint returns name/tenant from authentication, and matching policies exist. `mutateWith(...)` creates a client configured for that scenario; never mutate a singleton holding a principal for another test to read.

`mockJwt()` simulates `Authentication`, **never calling `ReactiveJwtDecoder`** or checking JWT signatures/JWKS. When verifying real tokens, send Bearer JWTs over a live HTTP server with dedicated test decoder/JWKS.

### Two Reactor subscriptions never share identity

For a service reading `ReactiveSecurityContextHolder`, use `StepVerifier` to check per-subscription context:

```java
import java.util.List;
import org.springframework.security.authentication
        .UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

Mono<String> currentName = ReactiveSecurityContextHolder
        .getContext()
        .map(context -> context.getAuthentication().getName());

Authentication alice = new UsernamePasswordAuthenticationToken(
        "alice", "unused",
        List.of(new SimpleGrantedAuthority("ROLE_MEMBER")));
Authentication bob = new UsernamePasswordAuthenticationToken(
        "bob", "unused",
        List.of(new SimpleGrantedAuthority("ROLE_MEMBER")));

Mono<String> a = currentName
        .subscribeOn(Schedulers.parallel())
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(alice));
Mono<String> b = currentName
        .subscribeOn(Schedulers.parallel())
        .contextWrite(
            ReactiveSecurityContextHolder.withAuthentication(bob));

StepVerifier.create(Mono.zip(a, b))
        .assertNext(pair -> {
            assertThat(pair.getT1()).isEqualTo("alice");
            assertThat(pair.getT2()).isEqualTo("bob");
        })
        .verifyComplete();
```

`Mono.zip` subscribes to both publishers with independent contexts; `subscribeOn` schedules work onto Reactor schedulers. This test verifies **context isolation across two subscriptions**, not cookies/HTTP sessions. Using `publishOn`/`subscribeOn` within the same reactive chain does not by itself erase Reactor Context.

An anti-pattern to avoid:

```java
// WRONG if a user-dependent Mono is stored and reused globally.
static final Mono<String> CACHED_USER =
        ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication().getName())
            .cache();
```

The first subscriber causes `cache()` to retain the result for its identity and return that value to later subscribers. The cause is **caching a user-scoped value globally**, not Reactor Context "leaking" spontaneously. If caching is needed, partition by identity/tenant and evaluate security implications; never cache username results in a shared singleton.

## 8. Cookies and WebSession: isolating each browser flow

In WebFlux, the default `WebSession` cookie name is usually `SESSION`, though it can be customized. In Servlet, it may be `JSESSIONID` or a custom name. For OIDC login, the initiation request creates an authorization request with `state`, and the callback must send **that exact flow's cookie**.

```text
Alice flow:
  GET /oauth2/authorization/corporate
  cookie jar A, state-A, code-A
  GET /login/oauth2/code/corporate?code=code-A&state=state-A

Bob flow:
  GET /oauth2/authorization/corporate
  cookie jar B, state-B, code-B
  GET /login/oauth2/code/corporate?code=code-B&state=state-B
```

**Never** store a cookie jar, `MockHttpSession`, `WebSession`, or `state` value in a static field shared by both flows. If Alice's callback carries Bob's session, Spring Security must reject it because the authorization request/state mismatches; tests should include negative cases verifying this.

A proper browser-flow test keeps a session **within that same test**, while two separate tests get separate cookie stores. Do not misinterpret "never share sessions" as never reusing a session across *two requests in the same scenario*: login-persistence tests specifically need two requests on one session. The rule is **never share sessions across independent executions**.

## 9. Dynamic ports: never hardcode 8080, 9090, or "probe for a free port"

Suppose two CI forks both try to start a mock IdP on `http://localhost:9090`. They can hit `BindException: Address already in use`; worse, if one server is already up, a test in the other fork may accidentally call **the other test's server** and receive wrong data.

Avoid doing this:

```java
// RISKY when CI runs in parallel:
mockIdp.start(9090);
// Or configuring the Spring Boot test server on fixed port 8080.
```

In Spring Boot web integration tests, let the runtime assign the port:

```java
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class LiveHttpSecurityTest {

    @LocalServerPort
    int localPort;

    // HTTP client calls localhost:localPort,
    // never guessing a port before the app starts.
}
```

`RANDOM_PORT` typically sets `server.port=0` so the OS picks an available port at bind time. `@LocalServerPort` receives the port **after the server starts**. That prevents port conflicts across independent server instances.

**Important exception:** Spring TestContext can cache and **reuse the same `ApplicationContext`**, so multiple test classes share one HTTP server and the same live port when sharing a context. Calling **an already-started server** does not cause bind errors; what matters is whether data/sessions/beans across tests are shared. If your suite requires **each case to own its own server and port**, design independent contexts/servers; `RANDOM_PORT` alone **does not guarantee a fresh port per method**.

### Why is "find a free port then close the socket" unsafe?

```text
Test A: opens ServerSocket(0) to discover port 51234
Test A: closes socket
Test B: binds port 51234
Test A: tries to start mock IdP on 51234 -> FAIL
```

That is a **time-of-check vs. time-of-use** race. The right approach is having the actual server bind port `0` and **keep that socket open**. Never maintain a list of "free ports" in a file or static variable across JVMs.

## 10. `MockWebServer` for OAuth2/OIDC: separating server and response state

With OkHttp `MockWebServer`, let the OS allocate the port:

```java
import java.io.IOException;
import okhttp3.mockwebserver.MockWebServer;

try (MockWebServer idp = new MockWebServer()) {
    idp.start(); // Binds an OS-chosen random port.

    String tokenEndpoint = idp.url("/token").toString();
    String userInfoEndpoint = idp.url("/userinfo").toString();

    // Build ClientRegistration exclusively for this scenario.
    // Perform code exchange or invoke the configured client.
}
```

`MockWebServer` here uses package `okhttp3.mockwebserver`; the `try-with-resources` pattern applies to versions implementing `AutoCloseable`. On versions without it, call `shutdown()` explicitly in `finally`. Never hardcode a mock IdP URL and reuse it across multiple CI workers.

### In `@SpringBootTest` with `@DynamicPropertySource`

When the application context needs the token URL **during bean creation**, register dynamic properties from a pre-started mock server:

```java
import java.io.IOException;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterAll;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

class OAuth2TestWithClassScopedIdp {

    private static final MockWebServer IDP = startIdp();

    private static MockWebServer startIdp() {
        try {
            MockWebServer server = new MockWebServer();
            server.start();
            return server;
        } catch (IOException ex) {
            throw new ExceptionInInitializerError(ex);
        }
    }

    @DynamicPropertySource
    static void registerIdp(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.security.oauth2.client.provider.test.authorization-uri",
            () -> IDP.url("/authorize").toString());
        properties.add(
            "spring.security.oauth2.client.provider.test.token-uri",
            () -> IDP.url("/token").toString());
        properties.add(
            "spring.security.oauth2.client.provider.test.user-info-uri",
            () -> IDP.url("/userinfo").toString());
    }

    @AfterAll
    static void stopIdp() throws IOException {
        IDP.shutdown();
    }
}
```

This is a **test configuration fragment**, meant to live inside a test class with Spring TestContext, a client registration pointing to provider `test`, and a complete OAuth2/OIDC fixture. Depending on OIDC setup, also configure valid test JWKS/issuer/ID tokens; never enable issuer discovery against production URLs in unit tests.

The advantage of a **test-class-scoped** server is that independent classes get **their own ports and queues**. However, methods **within that same class still share the server**: if they run concurrently and both call `IDP.enqueue(...)`, responses are popped in arbitrary arrival order.

### FIFO queues are unsafe for parallel requests

```java
// RISKY when Alice/Bob run concurrently against the same mock server:
idp.enqueue(responseForAlice);
idp.enqueue(responseForBob);
// Alice's test cannot assume its POST /token arrives before Bob's.
```

There are three options:

1. **A separate server per concurrently running test** (e.g., constructing fixtures/clients inside each method or independent context).
2. **Request-routing `Dispatcher`**: the server is shared, yet responses are selected by path, code, client ID, or a controlled request key rather than FIFO order.
3. **Serialize queue-using methods** with `@Execution(SAME_THREAD)` in that class, while other independent classes still run concurrently.

Example `Dispatcher` for a mock token endpoint (OAuth2, not OIDC):

```java
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;

idp.setDispatcher(new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if (!"/token".equals(request.getPath())) {
            return new MockResponse().setResponseCode(404);
        }

        String form = request.getBody().readUtf8();
        if (form.contains("code=alice-code")) {
            return tokenResponse("alice-access-token");
        }
        if (form.contains("code=bob-code")) {
            return tokenResponse("bob-access-token");
        }
        return new MockResponse().setResponseCode(400)
            .setHeader("Content-Type", "application/json")
            .setBody("{\"error\":\"invalid_grant\"}");
    }

    private MockResponse tokenResponse(String accessToken) {
        return new MockResponse().setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody("{\"access_token\":\"" + accessToken
                + "\",\"token_type\":\"Bearer\",\"expires_in\":300}");
    }
});
```

The snippet fits **dummy authorization codes containing safe characters like `alice-code`** against a test-only fake server. In a rigorous fixture, parse the form as `application/x-www-form-urlencoded`, check `grant_type`, `redirect_uri`, `client authentication`, PKCE if used, and **single-use code values**. Never use loose substring checks to decide real token permissions. For OAuth2 Login, also stub UserInfo if required by the client; OIDC needs valid test ID tokens/JWKS.

### Mock server lifecycle and the Spring TestContext cache

A subtle pitfall: a test class finishes and `@AfterAll` shuts down the mock IdP, yet **the `ApplicationContext` stays cached**. If another class reuses that context while provider URLs still point at the closed server, tests fail intermittently.

To avoid this:

- Keep the mock server and context at **the same ownership scope** if the context can be reused.
- When dynamic properties differ across classes, ensure the context cache key distinguishes configs properly or deliberately isolate contexts.
- If multiple classes extend a base test inheriting `@DynamicPropertySource` yet need different mock server addresses, consider class-level `@DirtiesContext` where appropriate to prevent stale context reuse.
- Never shut down a mock server while another test is still using it; if ownership cannot be guaranteed, do not run those cases concurrently.

`@DirtiesContext` carries overhead and can conflict if another test concurrently uses the same cached context. It is **not a locking mechanism**; prefer scoping test contexts/fixtures cleanly over marking every class dirty.

## 11. Domain data: never wipe the database while other tests are reading

Consider a multi-tenant app with an `invoice` table. If every test runs:

```sql
DELETE FROM invoice;
```

then under parallel runs, test A can delete a record test B just inserted. A tenant-authorization test may fail with 404 (record missing) instead of 403 (record exists but denied); a negative test asserting only "not 200" may **turn green for the wrong reason**.

Prefer **per-test dedicated data**:

```java
record Invoice(
        String id, String tenantId, String ownerId, long amountCents) {}

Invoice aliceInvoice = new Invoice(
        "inv-test-alice-001", "tenant-test-a", "alice", 120_000);
Invoice bobInvoice = new Invoice(
        "inv-test-bob-001", "tenant-test-b", "bob", 200_000);
```

In unit tests, each method can build its own immutable `Map` containing only its records. In integration tests with a shared database, use non-colliding ID/tenant namespaces across concurrent cases. A valid random suffix can also work, provided you **log the generated ID in test failure messages** for reproduction and cleanup.

### Ownership-scoped cleanup

```java
String invoiceId = "inv-" + UUID.randomUUID();
try {
    invoiceRepository.save(
        new Invoice(invoiceId, "tenant-test-a", "alice", 120_000));
    // Call HTTP endpoint and assert permissions/data.
} finally {
    invoiceRepository.deleteById(invoiceId);
}
```

This template illustrates a synchronous repository with matching methods. With a reactive repository, `save`/`deleteById` return publishers that must be subscribed to by the test harness; never invoke them and discard the `Mono` as it will have no effect. In an integration suite, cleanup can live in `@AfterEach` or a fixture manager tracking all created IDs; the key is **deleting only your own test's data**, never calling `deleteAll()` among concurrent cases.

With real repositories, you can opt for **a dedicated database/schema/container per class or fork** for stronger isolation. That costs more resources yet is cleaner than sharing one database and trying to guard every collision manually.

### Transaction rollback is not a silver bullet

`@Transactional` on a test rolls back transactions managed by **the test thread**. With `@SpringBootTest(webEnvironment=RANDOM_PORT)`, HTTP requests run on server threads with separate transactions; rolling back the test method does not roll back what the server committed. With Reactive, transactions follow subscriber/reactive flow semantics of their own.

Therefore:

- For repository unit/integration tests running inside the test's own transaction: rollback can help.
- For live HTTP tests: use explicit cleanup or isolated databases.
- For WebFlux/R2DBC: test under real reactive transaction semantics rather than assuming imperative `ThreadLocal` transactions.
- For shared database fixtures: avoid `TRUNCATE` or global sequence resets while other tests run.

## 12. Caches, authorized client stores, and singleton beans

Not all shared data lives in a database. Spring apps commonly hold singleton caches, `OAuth2AuthorizedClientService`, `ReactiveOAuth2AuthorizedClientService`, user-details caches, rate limiters, or stateful test doubles.

| Component | Typical parallel failure | Isolation approach |
|---|---|---|
| In-memory cache | User A reads cache entry keyed without tenant | Include user/tenant in key or use per-test cache |
| OAuth2 authorized-client service | Two tests share registration/principal ID and overwrite tokens | Distinct principal/registration IDs, separate store, or separate context |
| JWT decoder/JWKS cache | JWKS-failure test reads key cached by earlier passing test | Separate decoder/cache fixture per scenario |
| `@MockBean`/`@MockitoBean` in shared context | Test A resets mock while B is stubbing/verifying | Never mutate the same mock in parallel; split context or serialize |
| Shared mutable `Clock` | Test A shifts time causing test B's token to expire | Per-fixture `Clock.fixed(...)` or immutable bean |
| In-memory fake repository | Shared `ConcurrentHashMap` while every test calls `clear()` | Create per-test fake repositories or namespace records |
| Global rate limiter | Test A exhausts quota causing B to get 429 | Separate key/quota fixtures, scoped resets |

**Note:** Using `ConcurrentHashMap` only makes individual operations thread-safe; it **does not isolate business data**. Two tests writing key `alice` still overwrite each other. Likewise, a Mockito mock may be thread-safe for certain calls, yet **concurrent stubbing/resetting across tests is not a stable design**.

In Servlet, `SecurityContextHolder` normally stores identity per thread during a request. In Reactive, `ReactiveSecurityContextHolder` uses Reactor Context per subscription. Neither protects a singleton field like:

```java
// WRONG: singleton service storing the current request's identity.
class UnsafeProfileService {
    private String currentUsername;

    String read(Authentication auth) {
        currentUsername = auth.getName();
        return currentUsername; // May already be overwritten by another request.
    }
}
```

Replace with local variables, explicit parameters, or reading identity from the request's context. Use **a parallel test with two distinct users** to catch this bug.

## 13. Spring TestContext caching: benefits and limits

The Spring TestContext Framework caches `ApplicationContext` instances so tests with compatible configurations avoid rebuilding the entire bean graph. This is a valid speedup, particularly for Spring Security integration tests. However:

- **A cached context does not mean independent test fixtures.** Singleton beans, in-memory repositories, mocks, and caches in the context can be reused.
- Two test classes with equivalent configurations can share **the same `ApplicationContext`**, including any embedded server.
- `@BeforeEach` only cleans objects it explicitly resets; it does not reset arbitrary sessions, databases, or external caches.
- Calling `System.setProperty(...)` while other app contexts are creating beans makes configuration reading unstable; system properties are JVM-wide state.
- Shutting down a mock IdP/JWKS server while another cached context still points to its URI causes hard-to-reproduce network errors.

### When should you create a separate context?

When two scenarios genuinely differ in parameters governing authentication/authorization (for example, two `JwtDecoder`s using different JWKS, different session repositories, or different client registrations), consider separate contexts with clear property/config differences.

When only **user/tenant data** differs, rebuilding the whole context is rarely needed: supply distinct principals and records per test. Splitting contexts to run in parallel **cannot substitute** for avoiding shared databases and static mutable data outside the context.

`@DirtiesContext` can force TestContext to evict a cached context after/between tests, yet:

1. Rebuilding the context can be expensive.
2. Tests concurrently using the same cached context can be disrupted by context closure.
3. It does not isolate external databases, fixed ports, process-wide properties, or shared containers.
4. Hence it is a tool for **state truly belonging to the context**, not a "fix every flaky test" magic annotation.

A helpful rule: **keep the application context immutable during parallel test execution**. Behavior changes needed for a single request should pass through the request/fixture; bean-configuration changes belong in test contexts with clear ownership.

## 14. `ResourceLock`, `SAME_THREAD`, and `@Isolated`: using the right scope

Not every legacy library or system is trivial to isolate immediately. JUnit Jupiter provides `@ResourceLock` to prevent tests within **the same JUnit process** from concurrently accessing a named shared resource.

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
    value = "legacy-shared-test-database",
    mode = ResourceAccessMode.READ_WRITE)
class LegacyDatabaseSecurityTests {
    // These tests do not run concurrently with tests
    // holding the same resource lock in the JUnit process.
}
```

For a class using a FIFO mock IdP, `@Execution(SAME_THREAD)` prevents methods of that class from running concurrently with each other per the execution mode. For classes requiring exclusive access to the whole JUnit process, JUnit Jupiter's `@Isolated` can fit, though check your JUnit version.

**Important limitations:**

- `@ResourceLock` and `@Isolated` coordinate tests only within the supported JUnit engine/JVM; **they do not lock resources across Gradle forks, Maven forks, or CI agents**.
- Putting a lock on one class while another class hits the same database without declaring the lock still leaves a race.
- Locks do not clean stale data; they only serialize access timing.
- Avoid acquiring multiple locks in ways that deadlock or needlessly throttle the suite.

Prefer **eliminating shared mutable state**; lock only with genuine reason and a plan to improve fixtures. A suite that passes sequentially is not automatically ready for parallel execution.

## 15. `@TempDir` and resources outside the database

Security tests may also write JWT key/keystore files, truststores, exported reports, audit logs, or HTTP error dumps. Never have tests all write to `build/test-output/token.pem` or a fixed filename.

```java
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class IsolatedTestFiles {

    @Test
    void createsPrivateFixtureFile(@TempDir Path tempDir)
            throws Exception {
        Path keyFixture = tempDir.resolve("test-key-description.txt");
        Files.writeString(keyFixture, "test-only");
        assertThat(Files.readString(keyFixture))
                .isEqualTo("test-only");
    }
}
```

`@TempDir` scopes a temporary directory managed by JUnit; exact cleanup depends on framework configuration. For **JWT signing keys used to test real validation**, generate/provision valid test keys via safe fixtures and never reuse production secrets. Never let multiple tests concurrently modify one keystore or credential file on disk.

When running multiple CI jobs on shared workspaces (or build caches/artifact stores), scope output paths by job ID/fork/test case; never let job B delete a directory job A is actively using.

## 16. Gradle: combining JUnit threads and process forks

Example Gradle Kotlin DSL configuration:

```kotlin
tasks.test {
    useJUnitPlatform()

    systemProperty(
        "junit.jupiter.execution.parallel.enabled", "true")
    systemProperty(
        "junit.jupiter.execution.parallel.mode.default", "concurrent")
    systemProperty(
        "junit.jupiter.execution.parallel.mode.classes.default", "concurrent")
    systemProperty(
        "junit.jupiter.execution.parallel.config.strategy", "fixed")
    systemProperty(
        "junit.jupiter.execution.parallel.config.fixed.parallelism", "4")

    // Number of Gradle JVMs allowed to run concurrently for the test task.
    maxParallelForks = 2
}
```

`maxParallelForks = 2` means **two test JVMs can run concurrently**, not "only two test threads". If each fork runs up to four JUnit threads, total concurrent executions exceed two; and CI may run multiple jobs as well. Resource budgets must account for **all three tiers**.

Example resource capacity estimate:

```text
JUnit threads per fork : 4
Gradle forks per job   : 2
CI jobs on same runner : 3
Theoretical concurrency up to: 4 x 2 x 3 = 24
```

This illustrates concurrency scale, **not a guarantee that 24 tests always run simultaneously**. Scheduling, test durations, and runner limits may lower the actual number. Still, if each test opens a database container or 10 connections, the runner can exhaust RAM/connections before CPU is effectively utilized.

Categorize the suite:

- **Unit/authorization tests with independent mocks:** high concurrency.
- **MockMvc/WebTestClient integration with stable context cache:** moderate concurrency, isolated data/sessions.
- **Multi-step OIDC callback/JWKS/mock IdP:** dedicated fixtures or controlled queues/dispatchers; do not blindly increase workers.
- **Live proxy/browser E2E:** cap concurrency by browser instances, test IdP accounts, external services, and real hardware resources.

You do not have to force the entire project into one parallelism setting. Split Gradle test tasks/suites so unit tests run fast while integration/E2E tests carry separate caps.

## 17. Maven and JUnit: distinguishing framework parallelism from forks

With Maven Surefire, JUnit 5 parallelism is typically set via `junit-platform.properties` or JUnit configuration parameters. Maven Surefire also has plugin-level `forkCount`/`reuseForks`, independent of Jupiter thread count.

Conceptual configuration example:

```xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <configuration>
    <forkCount>2</forkCount>
    <reuseForks>true</reuseForks>
  </configuration>
</plugin>
```

This belongs inside the POM's `build/plugins` section and requires a Surefire version compatible with your project's JUnit Jupiter. Enabling forks **does not automatically enable intra-fork parallel execution**; set the matching Jupiter properties if needed. Maven Failsafe can handle integration tests using real ports/containers per project conventions.

In both Gradle and Maven, **never** treat a process lock or `@ResourceLock` as cross-fork resource synchronization. If forks share a database schema or fixed port, isolate via external namespaces/OS-assigned ports, or restrict forks on that suite.

## 18. Multi-tier test suites in CI

A reliable pipeline typically has multiple tiers with crisp scopes:

```mermaid
flowchart TB
    A["Build/compile tests"] --> B["Unit: domain policy + mock principal"]
    B --> C["MockMvc / WebTestClient: HTTP 401/403/200"]
    C --> D["Integration: dynamic DB / mock IdP / JWKS"]
    D --> E["Live HTTPS proxy + browser E2E"]
    E --> F["Publish test report (secrets scrubbed)"]
    B -.->|"Parallel when fixtures independent"| C
    C -.->|"Bounded parallel + stable context"| D
    D -.->|"Cap resource-heavy tests"| E
```

| Tier | Suggested parallel policy | Minimum checks required |
|---|---|---|
| Unit permission/domain | Method concurrency when fixtures are independent | User/role/tenant/scope controls |
| Spring MVC MockMvc | Class/method concurrency matching context design | No shared sessions/cached mutable fixtures |
| Spring WebFlux WebTestClient | Concurrency with dedicated Reactor Context | Never cache another user's principal/authorization |
| Mock IdP integration | Dynamic servers/dispatchers/ports | Flow A's state/code/token never consumed by flow B |
| DB/Testcontainers integration | Per-job container/schema or namespace + cleanup | Zero cross-test record deletions |
| Browser/proxy E2E | Capped by browser/IdP account capacity | Cookies/sessions/TLS/redirects and negative cases |

For stable authorization testing, include:

```text
Anonymous                      -> 401 or matching redirect
Authenticated wrong role/scope -> 403
Authenticated right scope      -> 200
Right scope, wrong tenant      -> 403/404 per domain policy
Same principal, fresh session  -> zero state leakage
Two principals concurrently    -> each response matches its own user
```

Negative cases must confirm **the cause of denial** at the right layer, not merely "not 200": a 404 caused by test B deleting the record does not prove Spring Security blocked cross-tenant access.

### When should a flaky test be rerun?

Rerunning can help **gather evidence of intermittent bugs**, yet must never turn a failing test into a green pipeline without investigating root cause. Record seed, test IDs, actual ports, fixture names, and exception messages; never log real tokens/cookies/credentials. If failures appear only when parallelism is enabled, inspect shared state, caches, response queues, DB cleanup, and ports before blaming "slow CI".

## 19. Debugging guide for CI-only failures

| Symptom | First hypothesis | Verification |
|---|---|---|
| `BindException: Address already in use` | Fixed mock server/app port | Switch to binding port 0, read actual port |
| Intermittent OIDC callback `invalid_state` | Shared session/cookie, mixed IdP queue, different replica | Log correlation ID and state presence (not value), check cookie jar |
| `invalid_grant` only in parallel | Mock IdP returned wrong code's response or code reused | Dispatch by code, per-flow one-time code fixtures |
| Bob receives Alice's response | Shared mutable principal/cache/session, key missing tenant | Concurrent two-user test, inspect exact response |
| 404 instead of 403 on cross-tenant test | Another test deleted the data | Namespace records, eliminate `deleteAll()` |
| JWT test passes alone, fails in suite | JWKS/decoder cache or mock server already shut down | Isolate decoder/idp/context lifetimes |
| `@WithMockUser` missing in worker thread | ThreadLocal not automatically propagated | Attach `user()`/`jwt()` per request |
| WebFlux unit test sees stale user | `cache()` on identity-dependent `Mono` | Never cache per-user values globally |
| Passes with 1 fork, fails with 2 forks | `ResourceLock` only works within one JVM; shared external DB/port | Isolate external resources per fork |
| Token expiration test intermittently fails | Uncontrolled `Instant.now()` | Clock fixtures and expiry margins |
| Intermittent mock verification failures | Two tests share Mockito mock/reset behavior | Dedicated mocks/contexts, never reset concurrently |
| Excessive timeouts | Saturated CPU, thread pool, DB pool, or Testcontainers | Reduce parallelism, measure resource limits |

**Investigation order:** first prove resources are isolated; next inspect concurrent execution conditions; only then check authentication/authorization logic bugs. Never paper over failures with `Thread.sleep(500)` or huge timeouts: those usually just hide races.

### Useful logs without leaking secrets

Log safe metadata:

```text
testCase=alice-can-read
testRun=ci-1285
serverPort=dynamic-port-returned-by-server
fixtureTenant=tenant-test-a
fixtureRecord=inv-test-alice-001
expectedStatus=200
actualStatus=200
identityType=JwtAuthenticationToken
```

Never log `Authorization` headers, bearer tokens, session IDs, authorization codes, client secrets, or private signing keys in CI logs. If a test must compare token values, compare in memory against the fixture value and report only pass/fail.

## 20. Migrating a legacy test suite to parallel execution

Do not flip on every concurrency setting at once and try fixing hundreds of failures. Follow a controlled process:

**Phase A — Resource audit**

List all uses of `static`/singleton mutable state, `MockHttpSession`, cookie jars, `System.setProperty`, fixed ports, `deleteAll()`/`TRUNCATE`, mock server response queues, reset mock beans, caches, and identically named temp files. For security tests specifically, locate every manual `Authentication` assignment or principal cast from a shared variable.

**Phase B — Input isolation**

Ensure user/JWT/OIDC/domain test factories emit fresh data; give each test its own tenant/record namespace, request-scoped principals, and dedicated session/cookie scopes. Use port 0, `RANDOM_PORT`, and test-owned server lifecycles. Replace hardcoded clocks with a test `Clock` whenever business logic checks expiration.

**Phase C — Enable concurrency on low-state groups first**

Enable concurrency for unit tests and authorization tests with immutable fixtures. Re-run repeatedly in varied orders to uncover ordering dependencies. Only then turn on concurrency for MockMvc/WebTestClient integration and mock IdPs. Scenarios truly needing a shared queue must switch to a `Dispatcher` or temporarily stay single-threaded.

**Phase D — Scale to CI forks and jobs**

If the suite is stable inside one JVM yet fails when raising `maxParallelForks` or `forkCount`, check external state: database schemas, ports, files, caches, test IdP user accounts, and job artifacts. JUnit resource locks do not coordinate across forks or CI machines.

**Phase E — Re-verify assertion security value**

Keep both allow and deny cases. If a test expects 403 yet gets 404, never relax the assertion to "not 200" before finding why. After eliminating races, retain regression tests that detect future user or tenant mix-ups.

```mermaid
flowchart TD
    A["Audit shared state"] --> B["Dedicated factories + sessions + ports"]
    B --> C["JUnit concurrency in 1 JVM"]
    C --> D{"Stable across orders?"}
    D -->|"No"| E["Analyze races and resource ownership"]
    E --> B
    D -->|"Yes"| F["Gradle/Maven forks"]
    F --> G["CI jobs + DB/IdP/browser isolation"]
    G --> H["Retain negative security cases + safe artifacts"]
```

## 21. Checklist before marking a suite "parallel-safe"

Treat this checklist as acceptance criteria, not a cosmetic list:

- [ ] No `static MockHttpSession`, cookie jar, `SecurityContext`, or mutable test principal shared across concurrent cases.
- [ ] Every HTTP test carries an explicit per-request principal, or tests real login keeping the session **only within that scenario**.
- [ ] Never rely on test-thread `@WithMockUser` as an implicit assumption that worker threads hold authentication.
- [ ] Reactive tests never `subscribe()` manually to carry identity outside publishers; never cache a `Mono` holding usernames/authorities in a singleton.
- [ ] Mock IdPs and embedded HTTP servers never contend on fixed ports; ports are read after server bind.
- [ ] Mock server responses never depend on FIFO ordering across two concurrent flows, or queue-using methods are deliberately serialized.
- [ ] Never shut down a mock IdP/JWKS server while another cached `ApplicationContext` still points to its URL.
- [ ] Database records use isolated namespaces or stores; cleanup deletes only test-owned rows.
- [ ] Never run global mock/cache/clock resets while another test is reading them.
- [ ] `@DirtiesContext` and `@ResourceLock` are applied strictly within their real scope; never mistaken for cross-fork/JVM protection.
- [ ] Output/temp file paths are separated; CI jobs never overwrite or delete each other's data.
- [ ] JUnit thread counts, build forks, and CI jobs fit available CPU, RAM, DB pools, and browser resources.
- [ ] Concurrent-user tests exist to prove principals/tenants never mix.
- [ ] 401/403/200 or redirect cases assert **the cause**, not merely "status != 200".
- [ ] Production tokens/cookies/secrets never appear in fixtures or CI logs.
- [ ] The suite runs reliably standalone, full-suite, reordered, and under higher supported concurrency.

## 22. Practice exercise: speeding up a suite without breaking security isolation

An application has three test groups:

- **Group A:** 100 MockMvc tests verifying `ROLE_READER` and JWT scope `SCOPE_invoices.read`.
- **Group B:** 20 WebFlux tests verifying `mockJwt()`, `ReactiveSecurityContextHolder`, and business tenant rules.
- **Group C:** 10 OAuth2/OIDC Login integration tests currently using a fixed `MockWebServer` on `localhost:9090` and one shared test database.

Implement step by step:

1. Write `junit-platform.properties` enabling class-level parallelism while keeping methods within each class sequential. Document why you start in this mode before enabling method concurrency.
2. Locate and eliminate `static` fields holding `MockHttpSession`, principals, token response queues, or mutable test domain objects.
3. Build fixtures for Alice/tenant-a and Bob/tenant-b. Write a MockMvc test sending two concurrent requests via `ExecutorService`, assigning separate per-request principals and asserting each response matches its user.
4. Create two Reactor publishers reading `ReactiveSecurityContextHolder`, attach different authentications via `contextWrite(...)`, and verify via `StepVerifier.create(Mono.zip(...))` that identities never mix.
5. Switch `MockWebServer` to bind port `0`; read `server.url("/token")` as the live URL. Remove all hardcoded default port configs.
6. Use a `Dispatcher` routing by test authorization code or give each flow its own mock IdP; eliminate the assumption that Alice's callback always calls `/token` before Bob's.
7. Namespace records by fixture ID/tenant; run a "delete data" test concurrently with a "read invoice" test and replace `deleteAll()` with ID-scoped cleanup.
8. Write one OAuth2 callback test with Alice's session and one with Bob's session. Confirm swapping `state` or cookies between the two flows **creates no Authentication**.
9. Run the suite via Gradle with 2 forks and bounded JUnit parallelism; then raise each parameter within CI resource limits. Record failure counts, error types, execution times, and resource usage.
10. If a legacy group is forced onto a single unpartitionable database, use `@ResourceLock` within **one JVM** or configure a separate single fork for it; explain why the lock is insufficient when two CI jobs hit the DB together.
11. Add negative cases with a wrong-scope JWT and a wrong-tenant user. Never assert merely "status is not 200"; verify exact 401/403/404 per contract with zero leaked data.
12. Define "parallel-safe" criteria for each group and document ownership of sessions, ports, DBs, mock IdPs, caches, and filesystem paths.

### Self-check questions

**Question 1.** Two tests both use `@SpringBootTest(RANDOM_PORT)` yet share a cached `ApplicationContext`. Are they guaranteed to own two different ports?

**Answer:** No. A cached context can share the same HTTP server/port. What must also be checked is whether data/sessions/beans are independent; if separate ports are required, separate servers/contexts must be created.

**Question 2.** Does `@ResourceLock("db")` stop a second Gradle fork from querying the same DB concurrently?

**Answer:** No. JUnit's `ResourceLock` only coordinates executions within that engine/JVM scope; cross-fork/job coordination requires DB/namespace isolation or higher-level orchestration.

**Question 3.** Why does `MockWebServer.enqueue(...)` make OAuth2 tests flaky when two callbacks run concurrently?

**Answer:** A FIFO queue pops responses in the order requests **arrive at the server**, not the order tests called `enqueue`. Use a `Dispatcher` keyed by code/registration or independent servers so responses never go to the wrong caller.

**Question 4.** Why does a `@WithMockUser` test pass on the test thread while an HTTP request executed on a worker thread becomes anonymous?

**Answer:** Authentication placed by the test listener/`ThreadLocal` is not automatically propagated to arbitrary executor threads. Attach identity per request via a Spring Security Test post-processor or set up explicit propagation rather than using static variables.

**Question 5.** A cross-tenant test expects 403 yet gets 404 because another test just deleted the record. Should we accept 404 to turn the suite green?

**Answer:** Only when 404 is an **intentional security contract** and the record still exists in the fixture. If the record vanished due to a race, the test lost its precondition and no longer verifies tenant policy. Fix isolation instead.

**Completion criteria:** Tests own **separate sessions/cookies and principals**, mock IdPs/apps use **runtime-allocated ports and properly scoped state**, and fixtures/DB/caches/files are never overwritten across concurrent cases; control tests prove **zero identity or tenant leakage**. The suite runs reliably at the chosen JUnit thread, build fork, and CI job levels while preserving the full meaning of allow/deny cases instead of merely masking flaky failures.
