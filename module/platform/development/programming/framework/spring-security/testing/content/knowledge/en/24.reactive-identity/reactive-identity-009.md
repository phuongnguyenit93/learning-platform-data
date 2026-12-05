# Keeping Identity Independent Across Client-Generated Requests

In Spring Security Reactive, each HTTP request must be processed with **the identity of that request itself**. When using `WebTestClient` and `spring-security-test`, you can issue requests carrying `alice`, `bob`, or anonymous within the same test suite. If you accidentally attach one user's authentication to a shared client, mistakenly use ThreadLocal `SecurityContextHolder`, or cache identity-dependent results, tests can easily give wrong results: `bob`'s request might be recognized as `alice`.

This lesson belongs to the **SPRING_SECURITY_TESTING** module, focusing on verifying authentication, authorization, and HTTP protection with `WebTestClient`. The main topic is **keeping identity independent across client-generated requests**, first with `mockUser()`, then with `mockJwt()`, mocked Bearer tokens through a decoder, and `ReactiveSecurityContextHolder`. The goal is to build tests that prove both allowed and denied paths, while proving that a shared client carries no leftover authentication.

## 1. Identity Boundaries in a Reactive Application

In Servlet applications, developers commonly encounter `SecurityContextHolder` bound to the thread handling the request. In a WebFlux application, multiple steps of the same pipeline can execute on different threads. Spring Security Reactive provides `ReactiveSecurityContextHolder`, backed by **the Reactor Context bound to the subscription**, to retrieve the right `Authentication` at reactive steps.

Imagine three requests sent from a base `WebTestClient`:

```mermaid
sequenceDiagram
    participant Test
    participant Base as Base WebTestClient
    participant Alice as Client for alice
    participant Bob as Client for bob
    participant App as WebFlux Security
    Test->>Base: Create WebTestClient + springSecurity()
    Test->>Alice: base.mutateWith(mockUser("alice"))
    Test->>Bob: base.mutateWith(mockUser("bob"))
    Alice->>App: GET /api/me
    App-->>Alice: 200 {"username":"alice"}
    Bob->>App: GET /api/me
    App-->>Bob: 200 {"username":"bob"}
    Alice->>App: GET /api/me
    App-->>Alice: 200 {"username":"alice"}
    Base->>App: GET /api/me (anonymous)
    App-->>Base: 401 Unauthorized
```

Testing **alice → bob → alice → anonymous** is deliberate: a test calling only `alice` and asserting `200` cannot prove identity does not leak across requests.

| Component | Scope | Behavior to Preserve |
| --- | --- | --- |
| Base `WebTestClient` | HTTP, codecs, and security test config for multiple requests | Carries no specific user when meant for multiple identities |
| `client.mutateWith(mockUser(...))` | Test authentication config on a derived client | Derived client's identity does not mutate the base client |
| `SecurityWebFilterChain` | Reactive request processing pipeline | Authenticates and authorizes per request |
| `ReactiveSecurityContextHolder` | Subscription's Reactor Context | Returns the authentication belonging to the current subscription |
| `@WithMockUser` | Mocked authentication scoped to configured test method | Use only for the exact test case; avoid class-level setup when anonymous is needed |
| `Jwt/opaqueToken helpers` | Mocked authentication for JWT or opaque tokens | Does not verify real tokens cryptographically or via introspection |

**Principle:** when testing multiple identities, create **separate derived clients** or set credentials per request. Always include an anonymous/unauthorized case to check the boundary.

## 2. Building a Minimal WebFlux App to Read Identity

Examples use Java 17+, Spring Boot 3.x, Spring WebFlux, Spring Security, Reactor, and JUnit 5. Java snippets omit `package`/`import` to focus on mechanics. The test project requires Spring Security Test.

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-security'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

### 2.1. Controller Reading Identity from Reactor Context

We create `/api/me` to return the current user's name and `/api/reports` to illustrate authority-based authorization.

```java
record IdentityView(String username, List<String> authorities) {}

@RestController
@RequestMapping("/api")
class IdentityController {

    @GetMapping("/me")
    Mono<IdentityView> me() {
        return ReactiveSecurityContextHolder.getContext()
            .map(SecurityContext::getAuthentication)
            .map(auth -> new IdentityView(
                auth.getName(),
                auth.getAuthorities().stream()
                    .map(GrantedAuthority::getAuthority)
                    .sorted()
                    .toList()
            ));
    }

    @GetMapping("/reports")
    Mono<String> reports() {
        return Mono.just("reports-visible");
    }
}
```

`ReactiveSecurityContextHolder.getContext()` reads from the **Reactor Context** of the running request. Never create a `static Authentication currentUser` variable, a shared `AtomicReference<Authentication>`, or store identity in a singleton controller field. Those patterns let one user's request overwrite another's state.

If you want to handle anonymous directly in the controller, define behavior when the context has no authentication (e.g., `switchIfEmpty(...)`). In this example `/api/me` requires authentication, so anonymous is blocked by the security chain before reaching the controller.

### 2.2. SecurityWebFilterChain Applied per Request

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class IdentitySecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers(HttpMethod.GET, "/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .pathMatchers(HttpMethod.GET, "/api/me")
                    .authenticated()
                .anyExchange().denyAll()
            )
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
```

The example chooses `httpBasic()` so the HTTP entry point for anonymous requests is well-defined: `GET /api/me` without authentication returns `401 Unauthorized`. An authenticated user lacking `SCOPE_reports.read` receives `403 Forbidden` when calling `/api/reports`.

`mockUser()` simulates an already-present authentication, so in this test it **does not verify HTTP Basic passwords**. When testing real credential handling, send an Authorization header with a real `ReactiveAuthenticationManager`/user store in test scope.

## 3. Setting Up WebTestClient and Creating Derived Clients per User

With `@WebFluxTest`, bring the security config into the slice using `@Import`. If using Boot's auto-configured `@Autowired WebTestClient`, ensure test configuration integrates Spring Security. The example below **explicitly creates a base client** so scoping is easy to observe:

```java
@WebFluxTest(controllers = IdentityController.class)
@Import(IdentitySecurityConfig.class)
class IdentityIsolationTest {

    @Autowired
    ApplicationContext applicationContext;

    private WebTestClient baseClient;

    @BeforeEach
    void setUp() {
        baseClient = WebTestClient
            .bindToApplicationContext(applicationContext)
            .apply(springSecurity())
            .configureClient()
            .build();
    }

    private WebTestClient asReader(String username) {
        return baseClient.mutateWith(
            mockUser(username).authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")
            )
        );
    }

    @Test
    void aliceAndBobDoNotShareTheirIdentities() {
        WebTestClient aliceClient = asReader("alice");
        WebTestClient bobClient = asReader("bob");

        aliceClient.get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("alice");

        bobClient.get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("bob");

        // Call alice again after bob to detect overwritten identity.
        aliceClient.get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.username").isEqualTo("alice");

        // Base client must not accidentally inherit an identity.
        baseClient.get()
            .uri("/api/me")
            .exchange()
            .expectStatus().isUnauthorized();
    }
}
```

The helpers `springSecurity()` and `mockUser()` here reside in `org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers`. `.apply(springSecurity())` integrates testing with the WebFlux security configuration; `.mutateWith(mockUser(...))` creates a client variant with the corresponding authentication.

Key takeaways:

- `baseClient` is freshly built in `@BeforeEach`, serving as the foundation for cases in a test.
- `aliceClient` and `bobClient` are derived from **the same baseClient** through separate `mutateWith(...)` calls.
- After running `bob`'s request, `alice`'s request must still return `alice`.
- Requests from `baseClient` carry no mocked authentication, so they must be denied under the example policy.

There is no need to store `aliceClient` or `bobClient` in a `static` field to share across tests; creating them close to usage makes identity scope easy to read and control.

### 3.1. Verifying Identity and Authorities Simultaneously

When JSON returns the authority list, you can assert:

```java
aliceClient.get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.username").isEqualTo("alice")
    .jsonPath("$.authorities[0]").isEqualTo("SCOPE_reports.read");
```

This test confirms both name and authority are present in `SecurityContext`. It still uses only mocked authentication generated by the helper. To verify whether an OAuth2 Resource Server actually maps scopes from a JWT/opaque token, write separate tests for the converter/introspector/decoder.

## 4. Verifying Permissions of Two Requests Do Not Overlap

The test in section 3 verifies **identity**; the next step verifies **authority**. One user having permission to read reports must not cause another client to also have that permission.

Add to `IdentityIsolationTest`:

```java
@Test
void authorityFromReaderDoesNotLeakToViewer() {
    WebTestClient readerClient = baseClient.mutateWith(
        mockUser("alice").authorities(
            new SimpleGrantedAuthority("SCOPE_reports.read")
        )
    );

    WebTestClient viewerClient = baseClient.mutateWith(
        mockUser("bob").authorities(
            new SimpleGrantedAuthority("SCOPE_profile.read")
        )
    );

    readerClient.get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk()
        .expectBody(String.class)
        .isEqualTo("reports-visible");

    viewerClient.get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isForbidden();

    readerClient.get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isOk();

    baseClient.get()
        .uri("/api/reports")
        .exchange()
        .expectStatus().isUnauthorized();
}
```

Expected matrix:

| Request | Authentication | Authority | Result |
| --- | --- | --- | --- |
| Alice GET `/api/me` | `alice` | `SCOPE_reports.read` | `200`, body `alice` |
| Bob GET `/api/me` | `bob` | `SCOPE_profile.read` | `200`, body `bob` |
| Alice GET `/api/reports` | `alice` | `SCOPE_reports.read` | `200` |
| Bob GET `/api/reports` | `bob` | `SCOPE_profile.read` | `403` |
| Base client GET `/api/reports` | Anonymous | None | `401` |

If `bob`'s test returns `200`, the test client/security may be sharing authentication, the policy may be disabled, or the endpoint may not be passing through the expected chain. Verify the security configuration is `@Import`ed and the client has `.apply(springSecurity())`, and test a negative case before suspecting a Reactor Context bug.

## 5. How Can a Shared Client Cause Order-Dependent Tests?

An example prone to creating **misleading state**:

```java
class FragileTest {

    private WebTestClient client;

    void signInAsAlice() {
        // Shared field is overwritten with client carrying alice.
        client = client.mutateWith(mockUser("alice"));
    }

    void testBob() {
        // If reusing this field and forgetting to configure bob,
        // the request still carries alice's authentication.
        client.get()
            .uri("/api/me")
            .exchange();
    }
}
```

This is a risk in **test organization code**: reassigning a variable holding a derived client and reusing it for another user. Do not interpret this as `mutateWith(...)` itself globally modifying `SecurityContext` for all requests. What to avoid is **losing the base client or passing the wrong identity-bound client**.

A clearer design:

```java
WebTestClient alice = baseClient.mutateWith(mockUser("alice"));
WebTestClient bob   = baseClient.mutateWith(mockUser("bob"));

alice.get().uri("/api/me").exchange();
bob.get().uri("/api/me").exchange();
```

Or create the derived instance inline at the call site if each identity needs only one request:

```java
baseClient.mutateWith(mockUser("alice"))
    .get().uri("/api/me")
    .exchange()
    .expectStatus().isOk();
```

Do not place `@WithMockUser(username = "alice")` at the test class level if the same class has tests expecting anonymous access; class-level annotations can give every method Alice's authentication by default. When using `@WithMockUser` per method, let the test framework lifecycle manage it and remember it **does not replace** a real HTTP login check.

### 5.1. Default Authorization Headers Are Also Client-Scoped

Another source of confusion is configuring a default token:

```java
WebTestClient aliceClient = baseClient.mutate()
    .defaultHeader(HttpHeaders.AUTHORIZATION, "Bearer alice-token")
    .build();
```

Every request from `aliceClient` may carry this default header. If you later use `aliceClient` to test Bob's behavior and forget to swap the token, the test **is no longer credential-independent**.

For Bearer token tests, a clear approach is attaching the token per request:

```java
baseClient.get()
    .uri("/api/me")
    .headers(headers -> headers.setBearerAuth("alice-token"))
    .exchange();
```

However, when sending a real Bearer header, the WebFlux Resource Server needs a matching `ReactiveJwtDecoder` or `ReactiveOpaqueTokenIntrospector` to convert the token into authentication. With the test using only `httpBasic()` in section 2, sending an arbitrary Bearer header **does not cause the app to automatically authenticate JWTs**.

## 6. Mocked JWT: Keeping Claims and Scopes Separate per Client

For a JWT Resource Server, Spring Security Test's `mockJwt()` can create mocked `JwtAuthenticationToken`s with different claims and authorities per client.

This is a **separate configuration variant**, not stacked onto the HTTP Basic filter chain from section 2. Replace the chain with a JWT Resource Server:

```java
@Configuration(proxyBeanMethods = false)
@EnableWebFluxSecurity
class JwtSecurityConfig {

    @Bean
    SecurityWebFilterChain jwtChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .pathMatchers("/api/reports")
                    .hasAuthority("SCOPE_reports.read")
                .pathMatchers("/api/me")
                    .authenticated()
                .anyExchange().denyAll()
            )
            .oauth2ResourceServer(oauth2 ->
                oauth2.jwt(Customizer.withDefaults())
            )
            .build();
    }
}
```

In a separate test class using `@Import(JwtSecurityConfig.class)` and a `@MockitoBean ReactiveJwtDecoder decoder` so the context initializes, you can write:

```java
@Test
void jwtClaimsAreKeptPerDerivedClient() {
    WebTestClient alice = baseClient.mutateWith(
        mockJwt()
            .jwt(jwt -> jwt.claim("sub", "alice"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read")
            )
    );

    WebTestClient bob = baseClient.mutateWith(
        mockJwt()
            .jwt(jwt -> jwt.claim("sub", "bob"))
            .authorities(
                new SimpleGrantedAuthority("SCOPE_profile.read")
            )
    );

    alice.get().uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.username").isEqualTo("alice");

    bob.get().uri("/api/me")
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.username").isEqualTo("bob");

    alice.get().uri("/api/reports")
        .exchange()
        .expectStatus().isOk();

    bob.get().uri("/api/reports")
        .exchange()
        .expectStatus().isForbidden();

    verifyNoInteractions(decoder);
}
```

`mockJwt()` here **does not send a signed compact JWT for the decoder to verify**: it places a mocked authentication into the request context. The test confirms independent identity and scope during authorization checks. `verifyNoInteractions(decoder)` proves that signature verification code was not invoked.

Do not use `mockJwt()` and claim you tested JWT issuer, audience, expiration, or signature. To test those, send real Bearer tokens and use a real `ReactiveJwtDecoder` with properly configured validators.

### 6.1. Separating Two Bearer Tokens with a Mocked Decoder

If the goal is to verify that the Resource Server passes each request's exact raw token, use a mocked `ReactiveJwtDecoder` and send Bearer headers. Example helper producing decoded `Jwt`s:

```java
private static Jwt fakeDecodedJwt(String raw, String sub) {
    Instant now = Instant.now();
    return Jwt.withTokenValue(raw)
        .header("alg", "RS256")
        .claim("sub", sub)
        .claim("scope", "reports.read")
        .issuedAt(now)
        .expiresAt(now.plusSeconds(300))
        .build();
}
```

In the separate JWT configuration test:

```java
@Test
void bearerRequestsPassTheirOwnTokensToDecoder() {
    when(decoder.decode("alice-token"))
        .thenReturn(Mono.just(
            fakeDecodedJwt("alice-token", "alice")
        ));

    when(decoder.decode("bob-token"))
        .thenReturn(Mono.just(
            fakeDecodedJwt("bob-token", "bob")
        ));

    baseClient.get().uri("/api/me")
        .headers(h -> h.setBearerAuth("alice-token"))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.username").isEqualTo("alice");

    baseClient.get().uri("/api/me")
        .headers(h -> h.setBearerAuth("bob-token"))
        .exchange()
        .expectStatus().isOk()
        .expectBody()
        .jsonPath("$.username").isEqualTo("bob");

    verify(decoder).decode("alice-token");
    verify(decoder).decode("bob-token");
}
```

Condition: the HTTP chain must use `oauth2ResourceServer().jwt()` and the mock `ReactiveJwtDecoder` bean must be injected into the Resource Server's authentication manager. This test passes through the Bearer filter and decoder **interface**, but does not verify cryptography because the decoder was replaced with Mockito.

## 7. Reactor Context: Identity Is Bound to Subscription, Not Permanently to a Thread

In reactive flows, a single publisher can be **subscribed** multiple times with different Reactor Contexts. That is why requests do not share Authentication merely because they use the same controller bean or run on the same worker thread.

Consider a publisher reading the username:

```java
Mono<String> currentUsername =
    ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);
```

The expression creating `Mono` itself does not immediately read a username. The value is retrieved when a subscriber runs within an appropriate context.

You can verify independence **directly at the Reactor layer** without HTTP:

```java
@Test
void eachSubscriptionReadsItsOwnSecurityContext() {
    Authentication alice = UsernamePasswordAuthenticationToken.authenticated(
        "alice", "unused", List.of(
            new SimpleGrantedAuthority("ROLE_USER")
        )
    );

    Authentication bob = UsernamePasswordAuthenticationToken.authenticated(
        "bob", "unused", List.of(
            new SimpleGrantedAuthority("ROLE_USER")
        )
    );

    Mono<String> username = ReactiveSecurityContextHolder.getContext()
        .map(SecurityContext::getAuthentication)
        .map(Authentication::getName);

    Mono<String> forAlice = username.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)
    );

    Mono<String> forBob = username.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(bob)
    );

    StepVerifier.create(Mono.zip(forAlice, forBob))
        .assertNext(pair -> {
            assertThat(pair.getT1()).isEqualTo("alice");
            assertThat(pair.getT2()).isEqualTo("bob");
        })
        .verifyComplete();
}
```

`StepVerifier` belongs to `reactor-test` (typically included from `spring-boot-starter-test` in Boot WebFlux projects). `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` attaches authentication **for the corresponding subscription**, without setting a shared global variable. `Mono.zip` subscribes to both branches, each reading its own name from its own context.

This test confirms **the Reactor Context mechanism**; it does not replace HTTP-level `WebTestClient` tests. Using both helps pinpoint whether a bug lies in the test identity source, the security filter, or how business code reads context.

### What Happens When Switching Threads?

Reactor Context propagates through Reactor operators like `map`, `flatMap`, and `publishOn` per subscription, so requests do not need to be pinned to one thread. What is unsafe is storing `Authentication` in a `static`/mutable field of a singleton or arbitrarily using ThreadLocal and assuming every async callback executes on the original thread.

A pattern to avoid in WebFlux business code:

```java
// Do not rely on ThreadLocal SecurityContextHolder in a reactive chain.
return Mono.fromSupplier(() ->
    SecurityContextHolder.getContext().getAuthentication().getName()
);
```

The snippet above can receive `null` or an out-of-context authentication when scheduling switches threads, and does not follow Spring Security Reactive's contract.

Prefer:

```java
return ReactiveSecurityContextHolder.getContext()
    .map(SecurityContext::getAuthentication)
    .map(Authentication::getName);
```

If a service is designed to take an already-verified `Authentication`/userId at the boundary as a parameter, keeping that value immutable is also a clean way to preserve scope. However, never copy ThreadLocal into shared memory yourself.

## 8. Identity Leak Traps Outside WebTestClient

### 8.1. Caching User-Dependent Results Across Subscriptions

Each request's Reactor Context may be independent, yet business results can still leak if a cache is shared with the wrong key.

Unsafe example:

```java
@Service
class IdentityCacheService {
    private final Mono<String> cachedUsername =
        ReactiveSecurityContextHolder.getContext()
            .map(ctx -> ctx.getAuthentication().getName())
            .cache();

    Mono<String> currentUsername() {
        return cachedUsername;
    }
}
```

`cache()` in a singleton can **store the value produced by the first subscription**, then replay it to another user's request. This bug belongs to **shared caching**, not evidence that Spring Security mixes Reactor Contexts.

The fix is to read identity per subscription, or cache results keyed by verified **user ID/tenant ID** if business logic requires caching:

```java
Mono<String> currentUsername() {
    return ReactiveSecurityContextHolder.getContext()
        .map(ctx -> ctx.getAuthentication().getName());
}
```

Add an `alice → bob → alice` test to catch this kind of broken cache. When the same cached `Mono` is returned to two users, checking only status `200` will fail to catch the wrong name in the body.

### 8.2. Calling subscribe() Manually Inside a Service

Calling `subscribe()` manually inside a service can create **a second subscription** outside your expected lifecycle and context:

```java
void triggerAudit() {
    auditPublisher
        .doOnNext(event -> saveAudit(event))
        .subscribe(); // Detaches from the original HTTP subscription.
}
```

If the publisher depends on `ReactiveSecurityContextHolder`, creating a detached subscription can lose identity or force manual context management. In WebFlux apps, prefer **composing** the pipeline with `flatMap`, `then`, `doOn...`, and returning the publisher to the caller; if a background task is truly needed, pass the identity as verified business data with an appropriate queue/transaction mechanism.

### 8.3. Storing Authentication in a Service Field

Wrong:

```java
@Service
class BadIdentityService {
    private Authentication lastAuthentication;

    Mono<String> getName(Authentication auth) {
        this.lastAuthentication = auth;
        return Mono.fromSupplier(() ->
            lastAuthentication.getName()
        );
    }
}
```

When multiple requests interleave, the `lastAuthentication` field can be overwritten. Each request should keep authentication in local scope or Reactor Context:

```java
Mono<String> getName(Authentication auth) {
    String name = auth.getName();
    return Mono.just(name);
}
```

This is a major reason to test two requests with different identities interleaved.

### 8.4. @WithMockUser at an Inappropriate Scope

`@WithMockUser(username = "alice")` on a test method can be helpful when the entire test case uses Alice. Placed on the class, every test method may receive Alice's authentication by default. That affects anonymous tests unless the annotation is overridden/reconfigured at the right scope.

For a test checking **multiple requests with different identities in the same method**, `mockUser(...)` on derived clients expresses intent more clearly. Do not call `SecurityContextHolder.setContext(...)` repeatedly to simulate WebFlux requests, as that is a thread-based mechanism that does not reflect Reactor Context.

### 8.5. Reading Authentication Before Subscribe Time

In reactive code, avoid "capturing" authentication when configuring a publisher unless that value is passed from an already-authenticated boundary:

```java
// Do not read ThreadLocal once in a singleton and reuse forever:
Authentication captured =
    SecurityContextHolder.getContext().getAuthentication();

Mono<String> result = Mono.just(captured.getName());
```

In WebFlux, identity must be bound to the subscription or passed explicitly per request. `Mono.defer` can defer data-creation work until subscribe time, but you still need to read `ReactiveSecurityContextHolder` from Reactor Context instead of using a global ThreadLocal.

## 9. A "Green" Test May Not Yet Prove Isolation

| Existing Test | What It Proves | What Is Still Missing |
| --- | --- | --- |
| Only Alice gets `200` on `/api/me` | Authentication works for one request | Unknown whether Bob is mistaken for Alice |
| Alice gets `200`, Bob gets `200`, asserting only status | Both pass through chain | Does not prove body holds the right username |
| Alice `200`, Bob `403` by scope | Authorization by granted authority | Does not yet prove identity in body is right |
| Alice → Bob → Alice, asserting username each time | Identity not overwritten in this sequence | Does not yet prove behavior under truly concurrent requests |
| Call base client anonymously and get `401` | Base client holds no mock authentication | Has not checked real filters/token decoders |
| `mockJwt()` with Alice and Bob | Independent mocked JWT authentication | Does not verify signature or claims validator |
| Separate Bearer headers and mock decoder | Independent token input path to decoder interface | Has not verified real cryptographic decoder |
| `Mono.zip` with different contextWrites | Independent Reactor subscription contexts | Does not test HTTP/security chain |

You should have **multiple complementary test layers**, rather than one giant test trying to prove everything. Most importantly, place assertions in the right place: `/api/me` body for username, `403` for policy, `verify(decoder)` for Bearer flow, and integration tests for components outside test context.

### When You Need to Prove Concurrent Handling

A sequential Alice → Bob → Alice sequence only catches simple state-leak bugs. If the system uses `flatMap`, schedulers, caches, or async service calls, add tests with temporally overlapping subscriptions and verify responses match the right user. At the pure Reactor layer, `Mono.zip` in section 7 checks two context branches. At the HTTP level, you can run two async requests with separate credentials and a controlled barrier; keep test fixtures independent so they do not create random races.

**Do not use `Thread.sleep` to enforce ordering:** use `StepVerifier`, test schedulers, or controlled latches/fixtures when genuinely proving a race condition.

## 10. Distinguishing In-Process WebTestClient from a Real HTTP Server

`WebTestClient.bindToApplicationContext(ctx).apply(springSecurity())` runs requests through the context's WebFlux handlers/filters in-process. `mockUser()`/`mockJwt()` can synthesize mocked authentication because the test configurer is hooked directly into request processing.

Conversely, with:

```java
WebTestClient client = WebTestClient
    .bindToServer()
    .baseUrl("http://localhost:8080")
    .build();
```

this is an HTTP client calling **a real server**. Mock authentication in the test process does not automatically translate into a session/credential for another server. To test independent identity in network integration tests, send real test-environment credentials **per request**, such as Bearer headers with tokens A and B, or two separate cookie/session sets.

Example of two HTTP requests with different headers:

```java
client.get()
    .uri("/api/me")
    .headers(h -> h.setBearerAuth("token-A"))
    .exchange();

client.get()
    .uri("/api/me")
    .headers(h -> h.setBearerAuth("token-B"))
    .exchange();
```

The two tokens above are only placeholders. For tests to pass against a real server, they must be verifiable by the server or validly issued by the test environment. Never use fake tokens in an integration test and conclude the authentication mechanism works.

## 11. Checklist to Guarantee Independent Identity in Tests

Before marking identity isolation tests as complete, check:

1. **Identity source:** `mockUser()`, `mockJwt()`, or real credentials? Is the test proving mocked authentication or authentication through filters/decoders?
2. **Client scope:** is there a userless base client and separate derived clients for Alice/Bob?
3. **Security configuration:** is the right `SecurityWebFilterChain` included in `@WebFluxTest` or the full context?
4. **Body assertions:** are actual username/sub values checked in the response, rather than looking only at status?
5. **Negative authorization:** does a user lacking scope receive `403` and anonymous receive `401` per configuration?
6. **State leakage:** is there an Alice → Bob → Alice test and an anonymous base client test?
7. **Reactive Context:** does the service use `ReactiveSecurityContextHolder` or immutable request data, or does it use ThreadLocal/global fields?
8. **Caching/concurrency:** are there user-dependent caches not keyed by identity, or pipelines with detached subscriptions?
9. **Parallel tests:** are fixtures and mocks isolated per test so they do not affect another test's requests?
10. **Limits of conclusions:** is the verification scope accurately stated, especially when using mock helpers that bypass JWT validation or introspection?

## 12. Practice Exercise

Create `IdentityController` and `IdentitySecurityConfig` as in section 2, then practice in order:

1. Build `baseClient` using `bindToApplicationContext(...).apply(springSecurity())` in `@BeforeEach`.
2. Create `aliceClient` and `bobClient` using `baseClient.mutateWith(mockUser(...))`, both with authority `SCOPE_reports.read`.
3. Call `/api/me` in the order Alice → Bob → Alice, asserting the three responses return `alice`, `bob`, `alice` respectively.
4. Call `/api/me` with `baseClient`, asserting `401` to prove the base client remains anonymous.
5. Create Bob without `SCOPE_reports.read` and test `/api/reports`: Alice `200`, Bob `403`, Alice `200`.
6. Intentionally introduce a bug by reusing `aliceClient` for Bob's test; observe how the username assertion catches the bug even while HTTP remains `200`.
7. If using a JWT Resource Server, separate a JWT-configured test class, test `mockJwt()` for two subjects and check `verifyNoInteractions(decoder)`; then switch to Bearer headers + mock decoder to distinguish the two layers.
8. Write a `Mono.zip` test with `contextWrite(ReactiveSecurityContextHolder.withAuthentication(...))` to prove two independent subscriptions.

**Completion criteria:** the same WebFlux configuration can execute requests belonging to Alice, Bob, and anonymous without mixing up usernames or authorities. Independence is proven by **identity-accurate return values**, **accurate authorization results**, and **the base client retaining no authentication**. Each conclusion must match whether you used mock authentication or real credentials.

## References

- [Spring Security — WebTestClient Setup](https://docs.spring.io/spring-security/reference/reactive/test/web/setup.html): `bindToApplicationContext(...).apply(springSecurity())`.
- [Spring Security — WebTestClient Authentication](https://docs.spring.io/spring-security/reference/reactive/test/web/authentication.html): `mockUser()`, `@WithMockUser`, and authentication in reactive tests.
- [Spring Security — Testing OAuth 2.0 Reactive](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockJwt()` and `mockOpaqueToken()`.
- [Spring Security — Reactive Security Context](https://docs.spring.io/spring-security/reference/reactive/authorization/method.html): using Reactor Context in Reactive Method Security.
- [Project Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): subscription scope of `Context` and `contextWrite`.
