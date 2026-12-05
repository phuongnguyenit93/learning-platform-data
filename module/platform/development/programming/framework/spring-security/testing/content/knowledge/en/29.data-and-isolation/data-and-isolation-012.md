# Avoiding Execution-Order Dependencies and Leftover State from Previous Cases

In security testing, a test can **pass when run alone** yet **fail when run as part of the full suite**, or vice versa: a test checking an anonymous user passes because it accidentally inherited an admin identity from the previous case. This bug does more than destabilize CI; it can mask real authorization flaws. A proper test must establish its own preconditions and verify its own outcome without relying on another test having logged in, saved a token, seeded data, or cleaned up beforehand.

This lesson belongs to the **Data and Isolation** chapter of the **SPRING_SECURITY_TESTING** module. The module aims to verify authentication, authorization, and real HTTP protection using `spring-security-test` across Servlet and Reactive stacks, using MockMvc, WebTestClient, `@WithMockUser`, `SecurityContext`, mock JWT/OAuth2/OIDC, and allow/deny cases. This content focuses on **preventing tests from depending on execution order and leftover state**, spanning `SecurityContextHolder`, HTTP sessions, mocks, databases, Reactor Context, and OAuth2 authorized clients.

## 1. What Must an Independent Test Guarantee?

Suppose an API exposes `GET /api/me` and `POST /api/notes`:

- Authenticated Alice calling `/api/me` receives **alice**.
- Bob calling the same endpoint receives **bob**, never Alice.
- Anonymous requests must be rejected regardless of whichever test ran previously.
- A `ROLE_EDITOR` user with a valid CSRF token can create a note.
- A `ROLE_VIEWER` user cannot create a note, even if an EDITOR test just ran.
- Database, cache, or token-store state created by test A must never alter test B's outcome.

**Principle:** the same test case, given the same inputs and declared environment, must yield the same outcome **whether run first, last, alone, or alongside many other tests**.

```mermaid
flowchart TD
    A[A test starts] --> B[Set up test's own identity and data]
    B --> C[Execute request or subscribe to publisher]
    C --> D[Assert HTTP / Reactive signals / business interactions]
    D --> E[Clean up resources outliving the test]
    E --> F[Next test can start in an independent state]
```

There is no guarantee that finishing a test automatically clears *every* kind of state. Spring Test offers convenient reset/rollback mechanisms, yet you must know each mechanism's exact boundary.

| State Source | Where It Usually Lives | Cross-Test Risk | Isolation Approach |
| --- | --- | --- | --- |
| `SecurityContextHolder` | `ThreadLocal` on current Servlet/thread | Retains old `Authentication` if set manually without cleanup | Per-test `@WithMockUser` or `clearContext()` in `finally` |
| `MockHttpSession` | Session/cookie referenced by test | Bob's test reuses Alice's session | Create separate sessions; share only in intentional session tests |
| Mocks / stubbing | Mockito mocks managed by Spring Test | Stale stubs or interactions break assertions | `@MockitoBean` reset per config; fresh mocks per test |
| Database | H2/PostgreSQL/MySQL/Testcontainers | Prior case's rows alter subsequent test results | Transaction rollback or controlled fixtures/cleanup |
| Caches, singletons | `ApplicationContext` cached across tests | Mutable bean fields/data outlive a single test | Avoid mutable singletons; clear exact store; partition keys |
| OAuth2 authorized clients | Service/repository/session/database | Alice's token accidentally read by Bob | Isolate by registration/principal/session, delete fixtures |
| Reactor Context | Per-subscription context | Attaches wrong identity to another pipeline | `contextWrite(...)` on each subscribed publisher |
| Downstream HTTP | Mock server, message queue, fake API | Stale requests/events linger | Reset mock server/queue and use distinct IDs |

## 2. Anti-Patterns That Create Order Dependencies

### Test B Assumes Test A Created Data

```java
// Never write two tests like this:
static String noteId;

@Test
void testA_createsNote() {
    noteId = "note-100"; // In practice might come from DB/API.
}

@Test
void testB_readsNoteCreatedByA() {
    assertNotNull(noteId);
}
```

JUnit does not guarantee `testA` runs before `testB` without explicit ordering config. And even with `@Order(1)`, `@Order(2)` forcing the order, `testB` is still **not independent**: running it alone, in parallel, or deleting `testA` breaks it.

The right way is for `testB` to **prepare the note it needs to read** via a fixture, `@BeforeEach` setup, or an explicit data-creation helper inside the test itself. One test can execute both "create then read" when testing a **multi-step workflow**; what to avoid is splitting one scenario's workflow across mutually dependent tests.

### Putting a Default User on the Entire Test Class

```java
// Unsuitable if this class also tests anonymous requests.
@WithMockUser(username = "admin", roles = "ADMIN")
class AccountSecurityTests {
    // ...
}
```

Placing `@WithMockUser` at the class level gives every method an admin identity by default unless overridden. A test asserting "anonymous must receive 401" that forgets to remove/override the annotation is no longer testing anonymous access.

Prefer `@WithMockUser` **on each individual method** that needs login. When intentionally overriding a class-level setup for anonymous access, Spring Security Test provides `@WithAnonymousUser`.

### Sharing a Static HTTP Session

```java
// Broken from an isolation standpoint:
static final MockHttpSession SHARED_SESSION = new MockHttpSession();
```

This session can persist across multiple tests. Alice's test using the session followed by Bob's test reusing it unintentionally shares simulated browser state.

## 3. What Does Spring Test Clean Up and What Does It Not?

Common mechanisms:

| Tool | What It Typically Helps With | What It Does Not Automatically Guarantee |
| --- | --- | --- |
| JUnit 5, default `@TestInstance(PER_METHOD)` | Creates a new test class instance per method | Does not create a new Spring `ApplicationContext` per method |
| `@BeforeEach` | Prepares inputs/fixtures at the start of each test | Does not automatically delete external DB/cache/session data |
| `@AfterEach` | Cleans resources opened by the test | Does not guarantee cleanup on process crash |
| `@WithMockUser` + Spring Security Test listeners | Sets `SecurityContext` for one test and clears per TestContext lifecycle | Does not reset caches/sessions, stored tokens, or mutable singletons |
| `@MockitoBean` | Registers mocks in Spring context, reset after tests by default | Does not revert DB writes or non-mock side effects |
| `@Transactional` on test | Rolls back changes inside the test-managed transaction | Does not roll back HTTP requests running in another transaction/thread, `REQUIRES_NEW`, or non-DB side effects |
| `@DirtiesContext` | Marks `ApplicationContext` for eviction from the context cache | Does not wipe external databases/queues outside context; very expensive |

Spring Test maintains an **ApplicationContext cache**: tests sharing configuration share one context for speed. Singleton beans holding mutable state written by a test can outlive one method. Never assume "JUnit creates a new test instance, so every Spring bean is new too".

**Good strategy:** favor small fixtures and cleanup at the exact layer owning the data; use `@DirtiesContext` only when a test genuinely mutates context configuration/state that cannot be cleanly reverted.

## 4. Sample Spring MVC App for Isolation Testing

To illustrate, build a controller that returns the principal name or creates a note. Every request passes through `SecurityFilterChain`.

```java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record CreateNoteRequest(String title) {}
record NoteReceipt(String id) {}

interface NoteService {
    NoteReceipt create(String title, String owner);
}

@RestController
@RequestMapping("/api")
class IsolationController {

    private final NoteService notes;

    IsolationController(NoteService notes) {
        this.notes = notes;
    }

    @GetMapping("/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("name", authentication.getName());
    }

    @PostMapping("/notes")
    ResponseEntity<NoteReceipt> create(
            @RequestBody CreateNoteRequest request,
            Authentication authentication) {
        NoteReceipt receipt = notes.create(
            request.title(), authentication.getName());
        return ResponseEntity.status(HttpStatus.CREATED).body(receipt);
    }
}
```

Security config for the example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class IsolationSecurityConfig {

    @Bean
    SecurityFilterChain isolationSecurity(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/api/notes")
                    .hasRole("EDITOR")
                .requestMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(AbstractHttpConfigurer::disable)
            // Keep default CSRF to allow dedicated CSRF tests.
            .build();
    }
}
```

In this example:

- Anonymous calls to `GET /api/me` get `401` because the HTTP Basic entry point is enabled and form login is disabled.
- Authenticated USER/VIEWER callers can invoke `/api/me`.
- Only `ROLE_EDITOR` can `POST /api/notes`; with CSRF enabled, `POST` also requires a valid CSRF token.
- Denied cases must verify `NoteService` **was never invoked**.

In real apps, status codes depend on configured entry points/handlers and CSRF policy; never blindly copy sample statuses into an app with login redirects or a different bearer resource server.

## 5. Using `@WithMockUser` per Method Instead of Sharing Identities

Place the test cases inside a `@WebMvcTest` class. Import the security config under test and mock the right business collaborator:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.security.test.context.support.WithAnonymousUser;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(IsolationController.class)
@Import(IsolationSecurityConfig.class)
class IsolationControllerTest {

    @Autowired MockMvc mvc;
    @MockitoBean NoteService notes;

    @Test
    @WithMockUser(username = "alice", roles = "EDITOR")
    void aliceHasHerOwnIdentity() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("alice"));
    }

    @Test
    @WithMockUser(username = "bob", roles = "VIEWER")
    void bobHasHisOwnIdentity() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.name").value("bob"));
    }

    @Test
    @WithAnonymousUser
    void anonymousDoesNotInheritAliceOrBob() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isUnauthorized());
    }
}
```

This approach does not require Alice to run before Bob, or Bob before anonymous. Each test declares its own security identity. Spring Security Test uses `TestExecutionListener`s to manage `SecurityContext` in the test lifecycle rather than manually setting a shared variable.

**Note:** `@WithMockUser` builds a mock user of type `UsernamePasswordAuthenticationToken` / `UserDetails`. It does not create `OAuth2User`, `OidcUser`, or `Jwt`. If the controller expects those types, use `oauth2Login()`, `oidcLogin()`, `jwt()`, or their Reactive equivalents to build the exact authentication.

## 6. Multiple Users in One Test: Configure per Request

To prove Alice and Bob do not mix data within one method, use `SecurityMockMvcRequestPostProcessors.user(...)` and `anonymous()` per request instead of mutating a global `SecurityContext`:

```java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.anonymous;

@Test
void aliceBobAndAnonymousAreIndependentWithinOneTest()
        throws Exception {

    mvc.perform(get("/api/me").with(user("alice").roles("EDITOR")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.name").value("alice"));

    mvc.perform(get("/api/me").with(user("bob").roles("VIEWER")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.name").value("bob"));

    // Repeat Alice after Bob to catch identity leakage bugs.
    mvc.perform(get("/api/me").with(user("alice").roles("EDITOR")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.name").value("alice"));

    mvc.perform(get("/api/me").with(anonymous()))
        .andExpect(status().isUnauthorized());
}
```

When using Spring Security Test request post-processors, ensure `MockMvc` has Spring Security filters and the context repository wired. `@WebMvcTest` / `@AutoConfigureMockMvc` normally wire them via context; when building with `MockMvcBuilders` manually, call `.apply(springSecurity())` or register security filters intentionally.

Asserting `isOk()` alone is insufficient to prove the right principal. Checking `$.name` proves the request actually executed under the exact identity.

## 7. Separating Missing-Role 403s from Missing-CSRF 403s

A common mistake is using the same `403` outcome to draw two different conclusions. On a CSRF-enabled `POST`:

1. VIEWER lacks permission even with valid CSRF → 403 due to authorization.
2. EDITOR has permission yet lacks CSRF → 403 due to CSRF.
3. EDITOR has permission **and** valid CSRF → 201, service is called.

```java
import org.springframework.http.MediaType;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@Test
void viewerCannotCreateEvenWithCsrf() throws Exception {
    mvc.perform(post("/api/notes")
            .with(user("viewer").roles("VIEWER"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"A\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(notes);
}

@Test
void editorCannotCreateWithoutCsrf() throws Exception {
    mvc.perform(post("/api/notes")
            .with(user("editor").roles("EDITOR"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"B\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(notes);
}

@Test
void editorCanCreateWhenCsrfIsPresent() throws Exception {
    when(notes.create("C", "editor"))
        .thenReturn(new NoteReceipt("note-123"));

    mvc.perform(post("/api/notes")
            .with(user("editor").roles("EDITOR"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"title\":\"C\"}"))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.id").value("note-123"));

    verify(notes, times(1)).create("C", "editor");
    verifyNoMoreInteractions(notes);
}
```

In `@WebMvcTest`, the `NoteService` mock is managed by Spring Test with `@MockitoBean`'s default reset lifecycle. Each test stubs the methods it needs; never assume an earlier test called `when(...)` for the next test.

When a test fails with stale interaction data, check whether a `static` mock is used or reset was disabled. Never call `reset(notes)` arbitrarily between assertions, as that can hide real interactions inside the request being tested.

## 8. Manually Set `SecurityContextHolder`: Always Clear in `finally`

Some unit tests bypass `MockMvc` and construct `Authentication` directly. Set and clear the context along the right lifecycle:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.*;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void manualSecurityContextMustBeCleared() {
    Authentication alice =
        UsernamePasswordAuthenticationToken.authenticated(
            "alice", null,
            List.of(new SimpleGrantedAuthority("ROLE_USER")));

    SecurityContext context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(alice);

    try {
        SecurityContextHolder.setContext(context);
        assertEquals("alice",
            SecurityContextHolder.getContext()
                .getAuthentication().getName());
    } finally {
        SecurityContextHolder.clearContext();
    }
}
```

If you use `TestSecurityContextHolder` in unit tests, read its lifecycle docs and call `TestSecurityContextHolder.clearContext()` when setting context manually. Clearing both the test security context and standard context avoids "a user from the previous case" lingering on the active thread.

**Never replace cleanup with test ordering.** An `@Order(2)` test tasked with clearing `@Order(1)`'s context still breaks when test 1 throws or runs alone.

In WebFlux, do not use this `ThreadLocal` approach as a strategy for carrying identity across pipelines; Reactive is covered separately in section 12.

## 9. HTTP Sessions: When to Share and When to Separate?

`MockMvc` is not a browser automatically retaining sessions/cookies the way you might guess. To simulate two requests in **the same session**, pass `MockHttpSession` explicitly; otherwise keep requests independent.

Example separating two sessions:

```java
import org.springframework.mock.web.MockHttpSession;

@Test
void aliceAndBobUseDifferentExplicitSessions() throws Exception {
    MockHttpSession aliceSession = new MockHttpSession();
    MockHttpSession bobSession = new MockHttpSession();

    mvc.perform(get("/api/me")
            .session(aliceSession)
            .with(user("alice")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.name").value("alice"));

    mvc.perform(get("/api/me")
            .session(bobSession)
            .with(user("bob")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.name").value("bob"));
}
```

**Limitation of this example:** `.with(user(...))` mocks identity **on that specific request**; it does not prove form login saved authentication to the session and a subsequent request restores login automatically. To test **session persistence**, run a real login flow inside the test with matching session and credential fixtures, keep the session/cookie from the response, and send the next request **without `user(...)`**.

Questions real session tests should answer:

- Can Bob read Alice's session?
- After logout/invalidation, can the old session still reach private endpoints?
- When switching users in the same browser, does the app clear or replace the associated session?
- With session fixation protection, does the session ID change per policy?
- Does any data cache or OAuth2 authorized client stay attached to the old session?

Never share a static `MockHttpSession` across multiple tests. For tests intentionally evaluating account switching within **the same session**, keep that sharing **inside one method** and assert behavior at each step.

## 10. Mockito: Stubs, Interactions, and Resets Are Distinct States

In a security suite, mocks can introduce order dependencies in three ways:

- Test A stubs `notes.create(...)` to return data; Test B omits stubbing yet accidentally benefits from it.
- Test A calls `notes.create(...)`; Test B runs `verifyNoInteractions(notes)` and hits the stale interaction.
- The same static mock is reused across contexts or threads, making test state unpredictable.

Anti-pattern example:

```java
static NoteService notes = mock(NoteService.class);

// Test B expects Test A already called when(...).
```

Pick one of two strategies:

1. In Spring Test: use `@MockitoBean`, letting the framework manage mocks and default reset lifecycles; stub inside each method.
2. In pure unit tests: use `@Mock` with `@ExtendWith(MockitoExtension.class)`, or create fresh mocks in `@BeforeEach`; never keep shared static mocks without good reason.

When testing denials, pair:

```java
mvc.perform(/* unauthorized request */)
    .andExpect(status().isForbidden());

verifyNoInteractions(notes);
```

When testing allowed calls, use `verify(notes, times(1)).create(...)`. Both assertion groups prevent false denials and false "successes".

## 11. Database Data: `@Transactional` Is Not an All-Powerful Eraser

`@Transactional` on a Spring integration test normally opens a test-managed transaction and rolls back when the test ends. This helps when code operates within the same transaction Spring Test manages. Yet it **does not guarantee isolating every side effect**.

Example:

```java
import org.springframework.transaction.annotation.Transactional;

@Test
@Transactional
void repositoryExampleRollsBackTestTransaction() {
    // If DB operations join the test-managed transaction,
    // changes usually roll back after the method.
}
```

Exceptions to watch for:

- HTTP requests to a server listening on a real port on another thread/process can use separate transactions; rolling back the test transaction does **not** roll back server-committed changes.
- Code using `@Transactional(propagation = REQUIRES_NEW)` commits in a different transaction; never assume the test transaction covers everything.
- Message brokers, files, caches, SMTP, downstream HTTP, and asynchronous jobs sit outside the test DB transaction.
- Data seeded in `@BeforeAll` or scripts outside the test transaction persists across multiple tests.
- Tests inserting rows with fixed keys (e.g., `id=1`) easily fail in parallel runs or when prior data wasn't cleaned.

For real integration tests, choose among:

| Approach | When Suitable | Must Ensure |
| --- | --- | --- |
| Test transaction rollback | Synchronous repository/unit-of-work in the same transaction | No out-of-transaction commits |
| `@Sql` before/after each test | Deterministic SQL seeding and cleanup needed | Script respects foreign-key order; deletes only fixture data |
| Unique per-test fixture IDs | Parallel runs sharing one DB | Queries and cleanup always scope by test ID |
| Dedicated test database/schema | High isolation, migration testing | Never share data with other tests |
| Testcontainers | Real DB spun up for test environment | If container is shared, keep data partitioned inside |

Never write cleanup wiping all shared tables when tests run concurrently. Cleanup must target test-owned resources or use dedicated schemas/databases.

## 12. Reactive: Attach Identity per Subscription

Reactive `SecurityContext` travels not through a stable `ThreadLocal` but through **Reactor Context**. When directly testing services returning `Mono` or `Flux`, combine `ReactiveSecurityContextHolder.withAuthentication(...)` with `contextWrite(...)` on the subscribed publisher.

```java
import java.util.List;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

static Authentication reader(String name) {
    return UsernamePasswordAuthenticationToken.authenticated(
        name, null,
        List.of(new SimpleGrantedAuthority("SCOPE_notes.read")));
}

static Mono<String> currentName() {
    return ReactiveSecurityContextHolder.getContext()
        .map(context -> context.getAuthentication().getName());
}

@Test
void eachSubscriptionHasItsOwnIdentity() {
    StepVerifier.create(currentName()
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    reader("alice"))))
        .expectNext("alice")
        .verifyComplete();

    StepVerifier.create(currentName()
            .contextWrite(
                ReactiveSecurityContextHolder.withAuthentication(
                    reader("bob"))))
        .expectNext("bob")
        .verifyComplete();

    StepVerifier.create(currentName())
        .verifyComplete(); // Empty Mono when no context is present.
}
```

Two contexts are attached to **two distinct subscriptions**, with no "globally log in Alice then swap to Bob" step. To verify `@PreAuthorize` on a Reactive service, enable `@EnableReactiveMethodSecurity`, invoke the Spring-proxied bean, and use `StepVerifier` to assert `onNext` or `AccessDeniedException`.

**Watch out for `Mono.cache()` / `Flux.cache()`:** caching a publisher returning identity-dependent data without keying per user lets later subscribers receive the first subscriber's result. Reactor Context carries identity per subscription; **it does not automatically flush cached results**.

## 13. WebTestClient: Base Client Must Never Carry the Previous Test's Identity

For WebFlux HTTP tests, keep a base `WebTestClient` bound to the application context with `springSecurity()`. Derive local per-request clients using `mutateWith(mockUser(...))` or `mutateWith(mockJwt())`.

```java
import org.springframework.test.web.reactive.server.WebTestClient;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

// baseClient created via bindToApplicationContext(context)
// and apply(springSecurity()) in @BeforeEach.
WebTestClient aliceClient =
    baseClient.mutateWith(mockUser("alice").roles("USER"));

WebTestClient bobClient =
    baseClient.mutateWith(mockUser("bob").roles("USER"));

aliceClient.get().uri("/api/me")
    .exchange()
    .expectStatus().isOk();

bobClient.get().uri("/api/me")
    .exchange()
    .expectStatus().isOk();

// With HTTP Basic entry point, baseClient stays anonymous:
baseClient.get().uri("/api/me")
    .exchange()
    .expectStatus().isUnauthorized();
```

This illustrates **scoping mutated clients**. When verifying Alice vs. Bob precisely, the endpoint should return the principal name or non-sensitive identifying data so assertions prove identity, not just status 200.

Never write:

```java
// Never assign back into the shared base field.
baseClient = baseClient.mutateWith(mockUser("admin").roles("ADMIN"));
```

Nor call `baseClient.mutateWith(...)` and **ignore the returned object**: requests sent from the original `baseClient` will not carry the new authentication.

`mockJwt()`, `mockOAuth2Login()`, and `mockOidcLogin()` simulate the security context without verifying JWT signatures or running real OAuth2/OIDC flows. When testing real tokens, send Bearer requests against a suitable test decoder/provider.

## 14. OAuth2 Authorized Clients Are Also State Requiring Isolation

An OAuth2 Client application can store `OAuth2AuthorizedClient` instances in:

- `OAuth2AuthorizedClientService`: typically keyed by `(registrationId, principalName)`.
- `HttpSessionOAuth2AuthorizedClientRepository`: stored in `HttpSession`, requiring attention to session boundaries and account switches.
- Custom database/cache implementations: outliving a single request and potentially persisting after a test.

These hold **access/refresh token data**, not just `SecurityContext` authentication. Removing `@WithMockUser` after a test does not automatically delete stored authorized clients.

Tests should proactively seed fixtures:

```text
(registrationId = "reports", principalName = "alice") -> alice-token
(registrationId = "reports", principalName = "bob")   -> bob-token
(registrationId = "drive",   principalName = "alice") -> alice-drive
```

Then verify Bob cannot read Alice's token and querying `drive` never returns `reports`. Clean up by the exact composite key; avoid shared client caches keyed only by registration ID. Fixture tokens are dummy strings—never use real credentials or log production tokens.

**User-switching within one session:** a purely session-backed repository may not automatically verify `principalName` on the authorized client when reading. If the app permits switching accounts, enforce session invalidation/clearing or explicit owner checks, and test that stale authorized clients are never exposed.

## 15. Spring `ApplicationContext` Caching and `@DirtiesContext`

Spring Test reuses `ApplicationContext` to accelerate the suite. This is generally **a good thing**: if beans hold no per-test mutable state, reuse causes no errors. Yet a test mutating a singleton cache, toggling a dynamic feature flag, or altering a global bean without reverting can affect other tests.

When necessary, you can use:

```java
import org.springframework.test.annotation.DirtiesContext;

@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class ContextMutatingIntegrationTest {
    // Test intentionally alters ApplicationContext state
    // and cannot safely revert it.
}
```

However, **do not overuse** `@DirtiesContext` across every test: rebuilding contexts slows the suite drastically and still cannot erase committed DB rows, message-broker messages, files, or external state.

Prefer stateless bean designs, test-owned cache keys, clean mock resets, and explicit teardown. Mark the context dirty only when the context itself is unfit for reuse.

## 16. Running in Parallel and Re-Running in Random Order

Order-dependent tests easily hide when the IDE always runs tests in the same order. Test your suite by:

- Running a suspected test **alone**, then the entire class, then the entire module.
- Re-running the suite multiple times when async work, caches, or concurrency are involved.
- Shuffling test method order or enabling JUnit random method ordering to **expose** order dependencies, not as a fix.
- When enabling JUnit parallel execution, ensuring fixture data, mocks, and external environments share no unintended mutable state.
- For genuinely un-isolatable resources, applying synchronization/allocation locks like `@ResourceLock` or isolated test suites; treat this as a last resort rather than a substitute for clean data boundaries.

```java
// Optional example to proactively detect order dependencies:
import org.junit.jupiter.api.MethodOrderer;
import org.junit.jupiter.api.TestMethodOrder;

@TestMethodOrder(MethodOrderer.Random.class)
class OrderIndependenceChecks {
    // Every test must still create and clean up its own fixtures.
}
```

Never "fix" tests by adding `@TestMethodOrder(OrderAnnotation.class)` so Alice runs before Bob. That merely cements an existing dependency.

## 17. Test Matrix for Catching Leftover-State Bugs

| Scenario | State Prepared by Test | What to Verify |
| --- | --- | --- |
| Alice calls `/api/me` | `@WithMockUser("alice")` or `user("alice")` | 200 and principal **alice** |
| Bob calls `/api/me` | Independent Bob identity | 200 and principal **bob** |
| Anonymous after Alice | No identity attached, or `anonymous()` | 401/redirect per entry point, never inherits Alice |
| VIEWER POST with CSRF | `ROLE_VIEWER` and valid CSRF | 403 due to permissions, service never called |
| EDITOR POST missing CSRF | `ROLE_EDITOR`, no CSRF | 403 due to CSRF, service never called |
| EDITOR POST with CSRF | `ROLE_EDITOR`, valid CSRF, dedicated stub | 201, service called once |
| Two HTTP sessions | Two independent `MockHttpSession`s | Neither inherits the other's session state |
| DB data creation | Per-test unique fixture ID | Absent after cleanup or verified rollback |
| Mock JWT Alice/Bob | Two separate requests/clients | Claims/authorities never mix |
| Reactive subscribers Alice/Bob | Two independent `contextWrite` calls | Each subscription sees its exact identity |
| OAuth2 authorized clients | Store keyed by registration + principal | Tokens never leak across users or providers |
| Reordered suite runs | No reliance on prior test seeding data | Results stay identical regardless of order |

Note: some requests are rejected by filters before reaching controllers. Therefore denied tests should assert **both the HTTP response and zero service interactions**. A test asserting only 403 might pass due to missing CSRF even if the role check was deleted.

## 18. Practice Exercise: Detecting and Eliminating Order Dependencies

Suppose `POST /api/transfers` requires `ROLE_TRANSFER` and records a transfer entry. Build a suite covering:

1. **Alice allowed:** create Alice authentication with the role, supply valid CSRF, stub service to return a dedicated receipt; assert success and that the service was called exactly once.
2. **Bob lacks role:** Bob's request returns 403 even right after Alice's test; service is never called.
3. **Anonymous:** request without `Authentication` is denied per entry point; never mask this with class-level `@WithMockUser`.
4. **CSRF:** one case with role yet missing CSRF, one case missing role yet with CSRF; distinguish the exact cause of 403.
5. **Independent sessions:** create Alice and Bob sessions in one test; verify data/identity per session; when testing real login, never attach `user(...)` to the follow-up request to "fake" session persistence.
6. **Database:** insert a fixture record with a test-owned ID; verify rollback/cleanup and re-run without stale record conflicts.
7. **Reactive:** write a helper reading the principal from `ReactiveSecurityContextHolder`; subscribe Alice → Bob → Alice with three independent contexts, asserting each value.
8. **OAuth2:** save `OAuth2AuthorizedClient` fixtures for two users under the same registration; verify cross-lookup returns null and clean up by exact key.
9. **Reordered runs:** change test order or run each test individually; all assertions must hold. Whenever one fails, locate the shared state instead of adding `@Order`.

**Acceptance criteria:** every test has independent setup and expected results; never let credentials, roles, mock interactions, DB/session/cache data, or authorized clients from an earlier test affect the next; understand the boundaries of `@WithMockUser`, `@Transactional`, `@MockitoBean`, and `@DirtiesContext`; and verify isolation across both Servlet/MockMvc and Reactive/WebTestClient.

### References

- [Spring Security — Servlet Test Support](https://docs.spring.io/spring-security/reference/servlet/test/index.html): security test lifecycle, MockMvc, `@WithMockUser`, and mock authentication.
- [Spring Security — Testing Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html): `@WithMockUser`, `@WithAnonymousUser`, and Spring Security Test listeners.
- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html): WebFlux, `WebTestClient`, and Reactive security contexts.
- [Spring Framework — TestContext Transaction Management](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/tx.html): transaction rollback, limits, and lifecycle.
- [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): `ApplicationContext` reuse mechanics and `@DirtiesContext`.
- [JUnit 5 — Test Instance Lifecycle](https://docs.junit.org/current/user-guide/#writing-tests-test-instance-lifecycle): `PER_METHOD`, `PER_CLASS`, and shared-state impacts.
