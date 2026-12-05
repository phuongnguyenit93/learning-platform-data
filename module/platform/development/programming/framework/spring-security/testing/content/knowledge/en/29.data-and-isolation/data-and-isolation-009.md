# Test Thread Transactions Differ from Real HTTP Request Transactions

In Spring Boot, placing `@Transactional` on a test method usually causes data created during the test to **roll back when the test finishes**. Yet a test running with `@SpringBootTest(webEnvironment = RANDOM_PORT)` and sending a `POST` over HTTP can create data that **still remains in the database after the test method has rolled back**.

This is not necessarily a Spring bug: **the transaction on the JUnit runner thread does not automatically propagate to the HTTP handling thread on the server**. When a controller calls a `@Transactional` service during a real HTTP request, the service's transaction opens and commits independently of the transaction managed by Spring TestContext on the test side.

This lesson belongs to the **Data and Isolation** chapter of the **SPRING_SECURITY_TESTING** module. The goal is to design security tests with consistent data, clearly separating **MockMvc on the same test thread**, **WebTestClient/TestRestTemplate calling a real HTTP server**, `@WithMockUser`/SecurityContext, and JWT/OAuth2/OIDC mechanisms. We will write tests demonstrating commit/rollback, placing fixtures properly, and cleaning the database according to real transaction lifecycles.

## 1. Two Threads, Two Transaction Boundaries

The diagram below assumes the application uses Spring MVC and a shared database:

```mermaid
sequenceDiagram
    participant J as JUnit test thread
    participant W as HTTP server thread
    participant DB as Database

    J->>J: TestContext opens transaction T1
    J->>DB: INSERT A inside T1 (uncommitted)
    J->>W: HTTP GET/POST over real port
    W->>DB: Service @Transactional opens transaction T2
    Note over W,DB: T2 uses its own connection and lifecycle
    DB-->>W: Query result per isolation level
    W->>DB: COMMIT T2 if service succeeds
    W-->>J: HTTP response
    J->>DB: ROLLBACK T1 when test ends
    Note over DB: Data committed by T2 is not rolled back with T1
```

Compare this with synchronous `MockMvc`:

```text
JUnit test thread
    |
    +-- Spring TestContext opens T1 (@Transactional on test)
    |
    +-- mockMvc.perform(POST ...)
           |
           +-- SecurityFilterChain
           +-- Controller
           +-- Service @Transactional(REQUIRED)
                  |
                  +-- usually joins T1 on the same thread
    |
    +-- Test ends: rolls back T1
```

**Core point:** `@Transactional` relies on transaction context bound to the execution path, typically via thread-local in the Servlet/JPA model. HTTP headers, session cookies, and JSON bodies do not carry JUnit's transaction object. Being in the same JVM does not change this fact.

| Call Type | How It Runs | Does Test `@Transactional` Automatically Wrap DB Work in the Request? |
| --- | --- | --- |
| Test directly calls a `@Transactional(REQUIRED)` service on the same thread | Java call inside test | Usually **yes**, service joins test transaction |
| Synchronous `MockMvc.perform(...)`, filter/controller/service on test thread | Mock Servlet request | Usually **yes**, if same transaction manager and default propagation |
| `MockMvc` triggering `Callable`, `@Async`, or another executor thread | Asynchronous execution | **Not guaranteed**; test transaction does not propagate to workers |
| `WebTestClient.bindToServer()` targeting `RANDOM_PORT` | Real HTTP to server thread | **No** |
| `TestRestTemplate` calling `RANDOM_PORT` | Real HTTP to server thread | **No** |
| Browser / Postman / server in another container | Out-of-process HTTP | **No** |
| WebFlux `WebTestClient.bindToApplicationContext(...)` | Mock exchange in context | Do not infer from Servlet/JPA rules; see Reactive section |

This remains true even when tests use an in-memory H2 database in **the same application context**: the server and test may connect to the same logical database yet hold **two separate transactions/connections**.

## 2. What Does `@Transactional` on a Test Actually Do?

With Spring TestContext, `TransactionalTestExecutionListener` can start a **test-managed transaction** before running a `@Transactional` test method, and roll it back afterward by default. This is helpful for integration tests touching repositories/services.

```java
@SpringBootTest
class NoteRepositoryTests {

    @Autowired NoteRepository notes;

    @Test
    @Transactional
    void insertIsRolledBackAfterTest() {
        notes.save(new NoteRecord("alice", "temporary"));
        assertThat(notes.countByOwner("alice")).isEqualTo(1L);
        // After the test method, Spring TestContext rolls back T1.
    }
}
```

Keep three things in mind:

1. A test's transaction is not `@Transactional` for **every operation** occurring across the system; it is scoped to its thread and matching transaction manager.
2. A `@Transactional(propagation = REQUIRES_NEW)` method can open its own transaction and **commit independently**, even when called synchronously inside MockMvc.
3. `@Commit`, `@Rollback(false)`, `TestTransaction.flagForCommit()`, or `TestTransaction.end()` can alter the test transaction lifecycle; do not assume rollback is invariant under every annotation.

`@BeforeEach` and `@AfterEach` methods on a transaction-managed test typically execute **inside the test transaction**, so a `repository.deleteAll()` placed there may also **be rolled back**. When you need actions outside the transaction boundary, Spring Test provides `@BeforeTransaction` and `@AfterTransaction`.

## 3. Minimal Servlet/JPA Project to Reproduce

This example uses Java 17+, Spring Boot 3.x, Spring Security 6.x, Spring MVC, Spring Data JPA, and an isolated test database. It exposes two endpoints:

- `POST /api/notes`: creates a note belonging to the authenticated user.
- `GET /api/notes/count`: counts notes belonging to the authenticated user.

Illustrative dependency configuration:

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.springframework.boot:spring-boot-starter-security")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
    testRuntimeOnly("com.h2database:h2")

    // Use WebTestClient as an HTTP client against a real Servlet server.
    testImplementation("org.springframework.boot:spring-boot-starter-webflux")
}
```

When both Web MVC and WebFlux starters are present in this training app, keep `spring.main.web-application-type=servlet` or configure Spring Boot explicitly to run Web MVC as the server; `WebTestClient` here is **only an HTTP client**, not turning the server into WebFlux. Use an isolated test database—never point write tests at a production database.

### Entity and Repository

```java
import jakarta.persistence.*;

@Entity
@Table(name = "note_records")
class NoteRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String owner;

    @Column(nullable = false)
    private String text;

    protected NoteRecord() {}

    NoteRecord(String owner, String text) {
        this.owner = owner;
        this.text = text;
    }

    Long getId() {
        return id;
    }

    String getOwner() {
        return owner;
    }
}
```

```java
import org.springframework.data.jpa.repository.JpaRepository;

interface NoteRepository extends JpaRepository<NoteRecord, Long> {
    long countByOwner(String owner);
}
```

### Service with Business Transactions

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class NoteService {

    private final NoteRepository notes;

    NoteService(NoteRepository notes) {
        this.notes = notes;
    }

    @Transactional
    long create(String owner, String text) {
        return notes.save(new NoteRecord(owner, text)).getId();
    }

    @Transactional(readOnly = true)
    long count(String owner) {
        return notes.countByOwner(owner);
    }
}
```

`@Transactional` on `NoteService.create()` is the **application's data policy**, not an annotation added solely for testing. When a real HTTP request hits a server thread, the service creates an independent transaction via Spring's transaction manager.

### Controller Using the Request Principal

```java
import java.security.Principal;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

record CreateNote(String text) {}
record CreatedNote(long id) {}
record NoteCount(long count) {}

@RestController
@RequestMapping("/api/notes")
class NoteController {

    private final NoteService service;

    NoteController(NoteService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<CreatedNote> create(
            Principal principal, @RequestBody CreateNote request) {
        long id = service.create(principal.getName(), request.text());
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new CreatedNote(id));
    }

    @GetMapping("/count")
    NoteCount count(Principal principal) {
        return new NoteCount(service.count(principal.getName()));
    }
}
```

The service takes `owner` from the principal **authenticated by Spring Security**, not from a caller-supplied query parameter. In a multi-tenant system, this design must also enforce tenant, role, and ownership checks before accessing resources.

### Preserving SecurityFilterChain and CSRF

The example uses HTTP Basic so real HTTP requests can be tested with a test account. Training users use `{noop}` passwords, **not a password configuration template for production**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class NotesSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/csrf").permitAll()
                .requestMatchers("/api/notes", "/api/notes/**")
                    .authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            // Keep default CSRF: POST requires a valid token.
            .build();
    }

    @Bean
    UserDetailsService trainingUsers() {
        return new InMemoryUserDetailsManager(
            User.withUsername("alice")
                .password("{noop}correct-pass")
                .roles("USER")
                .build(),
            User.withUsername("bob")
                .password("{noop}bob-pass")
                .roles("USER")
                .build());
    }
}
```

So the HTTP client can fetch a session-bound CSRF token rather than disabling CSRF just because POST tests feel inconvenient, the training app exposes a public endpoint returning CSRF details. Such an endpoint must be evaluated against CORS, session policy, and your threat model before shipping to production.

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record CsrfView(String headerName, String token) {}

@RestController
class CsrfController {

    @GetMapping("/csrf")
    CsrfView csrf(HttpServletRequest request) {
        CsrfToken csrf = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (csrf == null) {
            throw new IllegalStateException("CSRF filter not configured");
        }

        // Reading the token triggers deferred CSRF token creation when needed.
        return new CsrfView(csrf.getHeaderName(), csrf.getToken());
    }
}
```

For this example, let the default `HttpSessionCsrfTokenRepository` manage tokens per session. Remote tests must keep the `JSESSIONID` obtained from `GET /csrf` and send the matching CSRF header on `POST`. Never invent a token or call MockMvc's `csrf()` on a `WebTestClient` hitting a real server.

## 4. MockMvc: Synchronous Requests Typically Join the Test Transaction

The example below intentionally puts `@Transactional` on the test; `MockMvc` executes the request synchronously through the filter chain/controller/service of the same `ApplicationContext`.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.transaction.AfterTransaction;
import org.springframework.test.context.transaction.BeforeTransaction;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class MockMvcRollbackTests {

    @Autowired MockMvc mvc;
    @Autowired NoteRepository notes;

    @BeforeTransaction
    void initialState() {
        // Only use an isolated test database, not parallel runs.
        notes.deleteAll();
    }

    @Test
    @Transactional
    void mockMvcWriteJoinsTestTransaction() throws Exception {
        mvc.perform(post("/api/notes")
                .with(user("alice"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"text":"created inside test transaction"}
                    """))
            .andExpect(status().isCreated());

        assertThat(notes.countByOwner("alice")).isEqualTo(1L);
        // No commit called: test transaction rolls back after the test.
    }

    @AfterTransaction
    void rowIsGoneAfterRollback() {
        assertThat(notes.countByOwner("alice")).isZero();
    }
}
```

In this test, `user("alice")` is a `spring-security-test` request post-processor creating a mock `Authentication` for MockMvc; `csrf()` supplies a valid CSRF token for the mock request. Those helpers are not evidence for real HTTP Basic passwords, though **`SecurityFilterChain` still executes**.

Because the MockMvc request is **synchronous**, a service with default `@Transactional` propagation `REQUIRED` normally joins the transaction bound to the test thread. During the test, `countByOwner` sees the uncommitted record in T1; once the test rolls back, `@AfterTransaction` sees the data is gone.

**Do not generalize this rule to every MockMvc test:** if the controller returns a `Callable`, invokes `@Async`, uses another executor, or calls a `REQUIRES_NEW` service, the database write can execute in an independent transaction. Tests must verify the actual path.

## 5. Real HTTP: Test Transaction Rollback Does Not Undo Server Commits

Now with the exact same controller/service/security configuration, `WebTestClient.bindToServer()` calls the app on a **real port**. An HTTP request lands on a Tomcat/Servlet server thread, and the service opens its own transaction T2 and commits on success.

We intentionally put `@Transactional` on the **test method** to demonstrate the difference, not as a cleanup strategy.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseCookie;
import org.springframework.test.context.transaction.AfterTransaction;
import org.springframework.test.context.transaction.BeforeTransaction;
import org.springframework.test.web.reactive.server.EntityExchangeResult;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.transaction.annotation.Transactional;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RealHttpTransactionBoundaryTests {

    @LocalServerPort
    int port;

    @Autowired
    NoteRepository notes;

    @BeforeTransaction
    void cleanDatabaseBeforeStartingTestTransaction() {
        notes.deleteAll();
    }

    @Test
    @Transactional
    void rollbackOfTestDoesNotUndoCommittedHttpPost() {
        WebTestClient http = WebTestClient.bindToServer()
            .baseUrl("http://127.0.0.1:" + port)
            .build();

        // Fetch CSRF token over HTTP from the server along with session cookie.
        EntityExchangeResult<CsrfView> csrfResult = http.get()
            .uri("/csrf")
            .exchange()
            .expectStatus().isOk()
            .expectBody(CsrfView.class)
            .returnResult();

        CsrfView csrf = csrfResult.getResponseBody();
        assertThat(csrf).isNotNull();

        ResponseCookie session = csrfResult.getResponseCookies()
            .getFirst("JSESSIONID");
        assertThat(session).isNotNull();

        // Send real HTTP request: Basic credentials + cookie + CSRF.
        http.post()
            .uri("/api/notes")
            .cookie("JSESSIONID", session.getValue())
            .headers(headers -> {
                headers.setBasicAuth("alice", "correct-pass");
                headers.set(csrf.headerName(), csrf.token());
            })
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(new CreateNote("committed by HTTP server"))
            .exchange()
            .expectStatus().isCreated();

        // T1 is not committed in the test: Spring TestContext will roll back T1.
        // Yet the HTTP request ran T2 on the server thread.
    }

    @AfterTransaction
    void verifyServerCommitAndCleanIndependently() {
        try {
            // T1 rolled back, T2 stayed committed: the record still exists.
            assertThat(notes.countByOwner("alice")).isEqualTo(1L);
        } finally {
            // Runs AFTER the test transaction; repository commits cleanup itself.
            notes.deleteAll();
        }
    }
}
```

**Specific assumptions:** the example uses an isolated test database with an initialized schema, and no concurrent tests writing to `note_records`. `JSESSIONID` is the Servlet container's cookie used in this example. If the app uses a different session cookie name or CSRF repository, adjust token/cookie retrieval to match the real protocol; never disable CSRF to "fix" tests.

Why does `@AfterTransaction` check whether the record remains? Because it runs **after the test transaction has rolled back**. Checking inside T1 could be affected by T1's isolation level/snapshot and would not clearly prove post-rollback state.

### Never Use `@AfterEach` for Cleanup While the Test Is `@Transactional`

An approach that looks right yet easily backfires:

```java
@AfterEach
void cleanup() {
    notes.deleteAll();
}
```

If the test method is `@Transactional`, `@AfterEach` typically runs **inside T1**. The delete statement can be rolled back with T1 while the record created by the HTTP request persists.

Two clearer options:

- On `@Transactional` tests, use `@AfterTransaction` or an intentionally independent cleanup transaction.
- On remote tests **without `@Transactional` on the test class/method**, use `@AfterEach` calling a repository/service to delete and commit, verifying the database is clean.

Do not use `@DirtiesContext` as a substitute for data cleanup: shutting down and restarting `ApplicationContext` does not erase data from an external database.

## 6. Uncommitted Test Data Can Be Invisible to HTTP Requests

The reverse direction matters too. If a `@Transactional` test creates a record and then makes a real HTTP `GET`, the request on the server thread may **not see** that record even though `save()` succeeded in the test.

```java
@Test
@Transactional
void uncommittedFixtureMayBeInvisibleToRealHttp() {
    notes.save(new NoteRecord("alice", "not committed by test"));

    WebTestClient http = WebTestClient.bindToServer()
        .baseUrl("http://127.0.0.1:" + port)
        .build();

    http.get().uri("/api/notes/count")
        .headers(h -> h.setBasicAuth("alice", "correct-pass"))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.count").isEqualTo(0);
}
```

Place this example in a `@SpringBootTest(RANDOM_PORT)` class with `notes` and `port` as in section 5, but **do not reuse the `@AfterTransaction` counting a record from the earlier POST test**. Use independent fixtures/cleanup per case.

The `count = 0` expectation applies to a transactional database with default isolation like **READ_COMMITTED** and only the test's uncommitted row. If your database, isolation level, or connection policy differs, the exact symptom can vary. What matters is observing that **the server's separate transaction does not automatically see the test's uncommitted writes**.

Never call `flush()` trying to make data "appear" to HTTP requests. `flush` pushes SQL to the database without **committing the transaction**; other connections still obey the isolation level.

### Preparing Committed Data for HTTP Integration Tests

Common approaches:

1. Create fixtures **outside the test-managed transaction**, e.g., in `@BeforeTransaction`, and clean up in `@AfterTransaction`.
2. Omit `@Transactional` on remote HTTP tests; call repository/service setup in `@BeforeEach`, then delete in `@AfterEach` after the request finishes.
3. Use `TransactionTemplate` with a separate transaction that commits before the HTTP call. Ensure you do not accidentally open an enclosing test transaction that masks behavior.
4. Use `@Sql` with `ISOLATED` transaction mode and explicit setup/cleanup phases when the project manages compatible schemas/constraints and scripts.
5. For multi-tenant data or parallel tests, use unique fixture keys per test, separate schemas/databases, or safe resets so tests never delete another test's data.

Example **isolated** `@Sql` cleanup in a test database containing `note_records`:

```java
@Sql(
    statements = "DELETE FROM note_records",
    executionPhase = Sql.ExecutionPhase.AFTER_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED))
```

Import `org.springframework.test.context.jdbc.Sql` and `SqlConfig`; run `DELETE` only on an isolated test database. If foreign keys or shared seed data exist, design cleanup around those relationships rather than wiping an entire table. Faulty cleanup is another source of unrelated test failures.

## 7. Roles of `@WithMockUser`, `SecurityContext`, JWT, and OAuth2/OIDC

Transaction boundaries **are not** authentication boundaries, though the two are often confused in security tests.

| Test Mechanism | Primary Effect | Transferred to a Real HTTP Server by Annotation/Helper Alone? |
| --- | --- | --- |
| `@WithMockUser("alice")` | Creates mock `Authentication` in test-managed `SecurityContext` | **No** |
| `MockMvc.with(user("alice"))` | Attaches user to mock Servlet request | **No** |
| `MockMvc.with(jwt())` | Simulates already-accepted JWT authentication | **No**; does not send a real signed JWT |
| `MockMvc.with(opaqueToken())` | Simulates already-introspected opaque principal | **No** |
| `WebTestClient.mutateWith(mockJwt())` on mock WebFlux server | Attaches authentication in mock exchange | **No** when calling a server via `bindToServer()` |
| HTTP `Authorization: Basic ...` or valid `Bearer ...` | Server verifies credentials on real request | **Yes**, via the server's authentication mechanism |
| Valid session cookie after real OAuth2/OIDC Login | Server looks up authentication from its own session | **Yes**, when session/cookie and security config align |

Section 4 uses `user("alice")` for MockMvc; section 5 uses `headers.setBasicAuth("alice", "correct-pass")` for real HTTP. Both can return 201, yet **the authentication evidence differs**.

For JWT-based apps, remote tests must send a Bearer token with a valid signature, unexpired timestamp, and trusted issuer/audience/scope; `jwt()` fits only fast authorization checks inside MockMvc. For opaque tokens, let the server hit a test introspection endpoint or valid source. OAuth2/OIDC Login requires real redirects, callbacks, token exchange, and session cookies when verifying end-to-end login.

**Never alter production config to `permitAll()` or disable CSRF just because tests hit 401/403.** Supply real credentials and CSRF tokens at the HTTP layer when testing real security, while setting up data so transactions commit at the right time.

## 8. Typical Failure Matrix

| Symptom | Common Cause | Investigation Step |
| --- | --- | --- |
| MockMvc test passes yet `RANDOM_PORT` test cannot find note | Fixture lives only inside uncommitted test transaction | Check thread/connection/isolation; commit fixture before HTTP |
| HTTP POST returns 201 yet data remains after test rollback | Server committed independent transaction T2 | Put cleanup outside T1; check `@AfterTransaction` |
| `@AfterEach deleteAll()` appears not to clean up | `@AfterEach` ran inside T1 and rolled back | Use `@AfterTransaction` or non-`@Transactional` tests |
| `@WithMockUser` works in MockMvc yet HTTP GET returns 401 | Mock `SecurityContext` does not cross the network | Send valid Basic/Bearer/cookies |
| Real HTTP POST returns 403 despite valid Basic credentials | Missing CSRF token/session or missing permissions | Distinguish `AccessDenied` from CSRF; fetch real CSRF and cookie |
| Test sees its own row yet HTTP server does not | Row uncommitted; `flush()` is insufficient | Commit fixture in a separate transaction |
| `@Transactional` MockMvc test still leaves records behind | `REQUIRES_NEW`, `@Async`, another event listener/executor, or non-transactional path | Trace propagation, threads, and transaction managers |
| Test passes alone, fails in full suite | Test data not isolated between tests | Per-test schema/database, unique keys, committed cleanup |
| Test data vanishes after request while test reports success | Test used transactional fixture wrongly or setup rolled back | Inspect commit timing and query from an independent connection |
| Data still remains even with `@DirtiesContext` | Database persists outside the Spring context | Clean database explicitly; do not mistake context reset for DB reset |

### READ_COMMITTED Does Not Mean Every Query Sees Changes Immediately

Under `READ_COMMITTED` isolation, a transaction normally sees only committed changes from other transactions. However, JPA caches, transaction snapshots, replica lag, `REPEATABLE_READ`, and datasource settings can alter observed behavior. When a test fails because data is missing, check **whether the transaction committed**, which transaction manager owns it, which connection ran the query, and whether the test reads from a replica/cache.

Do not "fix" it by switching the entire database to `READ_UNCOMMITTED`; that lets tests read dirty data and masks bugs in production flows.

## 9. When Services Use `REQUIRES_NEW` or Async Calls

Even inside synchronous MockMvc, business code can start a new transaction:

```java
@Service
class AuditService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeAudit(String actor) {
        // Writes audit record in an independent transaction.
    }
}
```

This is valid design if audits **must commit independently**. However, if a test invokes it inside T1 and rolls back, the audit row in T2 can remain. Test and clean up per business contract rather than changing `REQUIRES_NEW` to `REQUIRED` just to make tests easier.

Likewise, `@Async`, `CompletableFuture.supplyAsync()`, message listeners, and scheduled tasks can run on different threads. Propagating `SecurityContext` via `DelegatingSecurityContextExecutor` **does not mean** the test's database transaction propagates along with it. Security contexts and transactions have separate lifecycles.

If a service publishes post-commit events (`@TransactionalEventListener(phase = AFTER_COMMIT)`), rolling back a test-managed transaction can keep the event **from firing**, even though real HTTP commits and triggers it. To verify post-commit events, use a setup that actually commits and test event behavior separately rather than measuring it in a rollback test.

## 10. Reactive / WebFlux and R2DBC Need Their Own Strategy

For WebFlux paired with R2DBC, Spring can manage reactive transactions through **Reactor Context**, rather than thread-local storage like `JpaTransactionManager`. `TransactionalOperator` or reactive `@Transactional` is designed to travel with the matching publisher/subscription.

Conceptual example:

```java
Mono<NoteRow> create = noteRepository.save(
    new NoteRow(null, "alice", "reactive"));

return transactionalOperator.transactional(create);
```

A `Mono` does not execute until subscribed; data writes and commit/rollback depend on the reactive subscription chain, not merely the thread that constructed the `Mono`. When `WebTestClient` uses `bindToServer()`, server requests still travel over HTTP with their own database lifecycle. Never assume `@Transactional` on a JUnit test method rolls back all R2DBC writes from an HTTP request.

With `WebTestClient`, distinguish the two modes:

- `bindToApplicationContext(...)`: mocks the handler chain, suitable for testing `SecurityWebFilterChain` with `mockUser()`, `mockJwt()`, and `mockOAuth2Login()`. Inspect reactive transactions on real subscriptions—**never assume** behavior just because everything shares one JVM.
- `bindToServer()`: sends real HTTP over the network; requires valid tokens or cookies, committed fixtures, and independent cleanup.

When verifying a reactive database, use `StepVerifier` to await publisher completion, then read state from an independent subscription/transaction. To avoid leaking across tests, use per-test databases/schemas or reactive cleanup that is actually subscribed to and verified complete. Never call `repository.deleteAll()` producing a `Mono<Void>` and forget to subscribe.

## 11. Designing a Stable and Safe Test Suite

A test suite involving data and security should separate each objective clearly:

| Objective | Suitable Test Type | Isolation Approach |
| --- | --- | --- |
| Repository queries, entity mapping, synchronous service | `@DataJpaTest` or `@SpringBootTest` + `@Transactional` | Test-managed rollback usually fits |
| Controller authorization without a real DB | MockMvc + `@WithMockUser`/`user()` and mocked service | Mock behavior; do not claim DB is verified |
| Filter chain and JPA in one mock Servlet request | `@AutoConfigureMockMvc` + `@Transactional` | Verify real propagation; watch for async/`REQUIRES_NEW` |
| HTTP authentication + real persistence | `RANDOM_PORT` + `WebTestClient`/`TestRestTemplate` | Commit fixtures before HTTP, commit cleanup after HTTP |
| Real verified JWT or opaque token | HTTP or MockMvc through real decoder/introspector | Dedicated token/IdP fixtures, isolated data |
| OAuth2/OIDC Login and sessions | Mock Authorization Server/test IdP + HTTP/browser | Real cleanup for cookies/sessions and database |
| R2DBC/reactive transactions | Dedicated reactive integration tests | `TransactionalOperator`, `StepVerifier`, subscribed cleanup |

A reliable workflow for HTTP integration tests:

1. Prepare an **isolated test database**, schema, and test users.
2. Seed data in a **committed** transaction before the request; if no seed is needed, assert an empty baseline.
3. Send HTTP with real authentication plus valid CSRF/session if the endpoint requires it.
4. Assert the response (401/403/200/201) **and** the database state after the server finishes processing.
5. Run cleanup in a separate transaction or isolated schema/database, ensuring cleanup commits.
6. Run unauthenticated and unauthorized cases to verify security; they must never create records.
7. In parallel suites, avoid full-table `DELETE FROM` inside a test if tests share a database; use run-scoped IDs (`runId`) or isolated resources.

**Avoid false-green results:** a test asserting only HTTP 201 without inspecting database state after the transaction—or inspecting only inside an open T1—does not prove data commits properly as in production.

## 12. Practice Exercises

1. Run `MockMvcRollbackTests`; confirm `@AfterTransaction` sees `count=0`. Explain why the `@Transactional(REQUIRED)` service joined T1.
2. Run `RealHttpTransactionBoundaryTests`; confirm `@AfterTransaction` sees `count=1` before cleanup. Explain how T2 committed independently.
3. In the remote test, try replacing the HTTP request with `MockMvc.perform()` while keeping `@Transactional`. Predict the post-rollback outcome and verify it.
4. Insert a row via `repository.save()` inside an uncommitted T1, then call `GET /api/notes/count` over HTTP. Explain why the server normally misses the row under `READ_COMMITTED` isolation.
5. Add `@AfterEach deleteAll()` to the `@Transactional` remote test; observe why the delete can roll back. Switch to `@AfterTransaction` or an independent cleanup transaction.
6. Use `@WithMockUser("alice")` with MockMvc, then hit the real HTTP server with the same annotation without Basic/Bearer credentials. Analyze the 401 response and `SecurityContext` boundary.
7. Send `POST /api/notes` with HTTP Basic **without CSRF** and verify 403; then call `GET /csrf`, keep the session cookie, and send the valid token to receive 201.
8. Add Bob with isolated data. Assert Alice never sees Bob's count; add an unauthenticated test proving it cannot create notes or view data.
9. Try writing an audit record via a `REQUIRES_NEW` service inside a `@Transactional` MockMvc test; observe the audit row surviving rollback and design dedicated cleanup.
10. Convert a write flow to R2DBC. Use `TransactionalOperator` and `StepVerifier` to verify commit/rollback inside reactive subscriptions rather than assuming JPA test transactions apply to WebFlux.

## 13. Key Takeaways

- **Test `@Transactional` manages the transaction on the test execution path**, not wrapping every real HTTP request or asynchronous worker.
- **Synchronous MockMvc and HTTP on a real port have different transaction boundaries** even when sharing the same `ApplicationContext` and database.
- **Rolling back T1 cannot roll back T2's commit.** A successful HTTP POST can leave data behind after the test ends.
- **Uncommitted test data can be invisible to server threads.** `flush()` does not replace `commit()`.
- **Cleanup must run properly outside the rolled-back transaction.** Use `@BeforeTransaction`/`@AfterTransaction`, independently committed fixtures, or non-`@Transactional` remote tests.
- **Mock `SecurityContext`s do not cross the network.** When testing real HTTP, send Basic/Bearer/cookies accepted by the server and honor CSRF/sessions.
- **`REQUIRES_NEW`, `@Async`, and Reactive transactions introduce additional boundaries.** Analyze each execution path rather than mechanically applying one rollback rule across every stack.
- **Isolation is a property of both the data and the test suite.** Fixtures, users/tenants, tokens, sessions, and databases must be prepared, verified, and cleaned under the same contract.

In **SPRING_SECURITY_TESTING**, what needs proving is not merely "the test rolled back", but **"after every request and after the test finishes, what data remains in the database, whose permissions created it, and did cleanup genuinely commit?"**.
