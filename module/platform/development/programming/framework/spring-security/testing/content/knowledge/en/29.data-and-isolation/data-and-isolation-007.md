# Never Share Mutable Authentication or Principal Instances Across Tests

In a Spring Security test suite, having every test use the name `alice` is harmless on its own. What is dangerous is letting tests **share the exact same mutable `Authentication`, `SecurityContext`, or principal instance**. One test grants Alice a permission, another reads the same object and accidentally sees the new permission; if tests run in parallel, mutation can even occur mid-authorization check. The result is tests passing for the wrong reason, failing depending on execution order, or masking a privilege escalation flaw.

In the **Data and Isolation** chapter of **SPRING_SECURITY_TESTING**, this lesson explains how to construct independent identity data for testing authentication, authorization, and HTTP protection using `spring-security-test`. We will work with `SecurityContextHolder`, `@WithMockUser`, `MockMvc`, `WebTestClient`, `mockJwt()`, and OAuth2/OIDC principals, testing both allowed and denied paths across Servlet and Reactive stacks.

The goal is not to force every principal in production apps to be immutable. The testing goal is that **each test owns the security state it creates, independent of what another test modified or whether another test ran first**.

## 1. Identifying Objects That Can Be Shared

Spring Security distinguishes several concepts:

| Component | Meaning | Why Is There a State-Leak Risk? |
| --- | --- | --- |
| `Authentication` | Principal, credentials, authorities, and authentication status for an execution | An implementation may be mutable; it also references a potentially mutable principal or details |
| `Authentication.getPrincipal()` | Object representing identity: `UserDetails`, JWT, OIDC user, or custom principal | A custom principal may hold mutable `List`, `Set`, `Map` fields or setters mutating attributes |
| `SecurityContext` | Holds the current `Authentication` | `setAuthentication(...)` can swap the held object; multiple contexts may point to the same `Authentication` |
| `SecurityContextHolder` | Stores context by strategy, typically `ThreadLocal` in Servlet | A test leaving a context on the thread affects subsequent work running on that same thread |
| `static` fixtures, singleton beans, or caches | Data reused across multiple test methods | Creates a "shared channel" even when each test has its own method |
| Reactor Context | How Reactive passes security context per subscription | A publisher/context referencing a mutable authentication still risks external mutation |

**Not all objects have the same mutability.** For example, some Spring Security implementations disallow mutating authorities after construction. That does **not guarantee** custom principals, details, nested attributes, or shared objects are immutable. In particular, creating two authentication tokens referencing one principal does not create two copies of the principal.

Example:

~~~java
MutableAccountPrincipal shared = new MutableAccountPrincipal(
    "alice", new HashSet<>(Set.of("team-a")));

Authentication first = UsernamePasswordAuthenticationToken.authenticated(
    shared, "N/A",
    List.of(new SimpleGrantedAuthority("ROLE_USER")));

Authentication second = UsernamePasswordAuthenticationToken.authenticated(
    shared, "N/A",
    List.of(new SimpleGrantedAuthority("ROLE_USER")));

assertThat(first).isNotSameAs(second);
assertThat(first.getPrincipal()).isSameAs(second.getPrincipal());
~~~

The two `Authentication` instances are distinct objects, yet their **principals are identical by reference**. If test A adds `team-b` to the principal's team set, test B observes that change. In this example, the created `GrantedAuthority` list **does not automatically change** just because `teams` changed; the risk arises when application policies directly read mutable groups/attributes on the principal.

## 2. Anti-Pattern Example: One Static Principal for the Whole Suite

A custom principal makes the root cause obvious:

~~~java
import java.security.Principal;
import java.util.HashSet;
import java.util.Set;

final class MutableAccountPrincipal implements Principal {
    private final String username;
    private final Set<String> teams;

    MutableAccountPrincipal(String username, Set<String> teams) {
        this.username = username;
        this.teams = teams;
    }

    @Override
    public String getName() {
        return username;
    }

    Set<String> teams() {
        return teams; // Exposes mutable collection directly.
    }
}
~~~

And a **poorly designed** test class intentionally sharing the object:

~~~java
class SharedPrincipalAntiPatternTest {
    static final MutableAccountPrincipal ALICE =
        new MutableAccountPrincipal(
            "alice", new HashSet<>(Set.of("team-a")));

    @Test
    void temporarilyGrantTeamB() {
        // Mistakenly assumes this only changes data for this test.
        ALICE.teams().add("team-b");
        assertThat(ALICE.teams()).contains("team-b");
    }

    @Test
    void aliceMustNotSeeTeamBByDefault() {
        // Can fail if the other test runs first.
        assertThat(ALICE.teams()).doesNotContain("team-b");
    }
}
~~~

This bug is not specific to Spring Security; any shared mutable state suffices to cause contamination. When that object is the principal inside `Authentication`, however, the consequences are directly security-relevant. For example, a custom policy like `principal.teams().contains(document.teamId())` can mistakenly grant access in the next test.

Common variations:

- Reusing `static final Authentication TEST_AUTHENTICATION = ...`; `final` only prevents reassigning the *reference*, it does not make the inner principal immutable.
- `@TestInstance(PER_CLASS)` holding a mutable principal field across all test methods.
- `@BeforeAll` building one `SecurityContext` for the whole class, with each test calling `setAuthentication(...)`.
- A singleton `@TestConfiguration` bean holding `currentAuthentication`, `currentUser`, or an updatable role set.
- A factory returning a cached object instead of creating a new principal per call.
- A test using Mockito `when(authentication.getPrincipal())` with a shared principal whose properties are mutated by another test.

Do not "fix" these bugs with `@TestMethodOrder`. Reordering merely hides or reproduces the bug; an isolated test suite must pass regardless of order or parallelism.

## 3. Designing Fresh Fixtures and Immutable Principals per Case

The simplest approach is a **factory creating fresh objects**. For read-only data, Java `record`s and defensive copies prevent post-setup mutation:

~~~java
import java.security.Principal;
import java.util.Set;

record TestAccount(String id, Set<String> teams) implements Principal {
    TestAccount {
        // Copy right at the object construction boundary.
        teams = Set.copyOf(teams);
    }

    @Override
    public String getName() {
        return id;
    }
}
~~~

`Set.copyOf` ensures neither caller nor test can add/edit/remove teams via `teams()`. If a principal contains nested structures, such as `Map<String, List<Permission>>` with mutable `Permission`, copy each nested level or make elements immutable; **copying only the outer `Map` is not a deep copy**.

A factory creating a completely fresh `Authentication` and `SecurityContext`:

~~~java
import java.util.Arrays;
import java.util.Set;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;

final class SecurityFixtures {
    private SecurityFixtures() {}

    static Authentication authentication(
            String userId, Set<String> teams, String... authorities) {
        TestAccount principal = new TestAccount(userId, teams);
        var granted = Arrays.stream(authorities)
            .map(SimpleGrantedAuthority::new)
            .toList();
        return UsernamePasswordAuthenticationToken.authenticated(
            principal, "N/A", granted);
    }

    static SecurityContext context(
            String userId, Set<String> teams, String... authorities) {
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(
            authentication(userId, teams, authorities));
        return context;
    }
}
~~~

Test verifying true independence, not just matching names:

~~~java
@Test
void twoFixturesWithSameUsernameHaveDifferentObjects() {
    SecurityContext first = SecurityFixtures.context(
        "alice", Set.of("team-a"), "ROLE_USER");
    SecurityContext second = SecurityFixtures.context(
        "alice", Set.of("team-a"), "ROLE_USER");

    assertThat(first).isNotSameAs(second);
    assertThat(first.getAuthentication())
        .isNotSameAs(second.getAuthentication());
    assertThat(first.getAuthentication().getPrincipal())
        .isNotSameAs(second.getAuthentication().getPrincipal());

    TestAccount account =
        (TestAccount) first.getAuthentication().getPrincipal();
    assertThat(account.teams()).containsExactly("team-a");
    assertThatThrownBy(() -> account.teams().add("team-b"))
        .isInstanceOf(UnsupportedOperationException.class);
}
~~~

This tests fixture isolation capability, **not** login or JWT signatures. Reusing the same principal name is completely valid; the key is no shared references and no shared mutable state. If the test scenario does not need a custom principal, `@WithMockUser`/`mockUser()` is usually more concise than building objects manually.

## 4. Do Not Share a `SecurityContext` Just Because You Created a New `Authentication`

Even when two authentications are independent, a shared `SecurityContext` can still be mutated by another test:

~~~java
SecurityContext shared = SecurityContextHolder.createEmptyContext();
shared.setAuthentication(SecurityFixtures.authentication(
    "alice", Set.of("team-a"), "ROLE_USER"));

// Another test swaps the authentication on the same context object:
shared.setAuthentication(SecurityFixtures.authentication(
    "bob", Set.of("team-b"), "ROLE_ADMIN"));
~~~

`SecurityContextHolder.createEmptyContext()` creates a brand-new context rather than reusing and mutating an old one. Avoid patterns like `static final SecurityContext SHARED_CONTEXT` or keeping a `SecurityContextImpl` inside a mutable singleton test fixture.

An imperative test-scope helper can temporarily install a context and **restore the previous context**:

~~~java
static <T> T withContext(SecurityContext selected, Supplier<T> work) {
    SecurityContext previous = SecurityContextHolder.getContext();
    try {
        SecurityContextHolder.setContext(selected);
        return work.get();
    } finally {
        SecurityContextHolder.setContext(previous);
    }
}

@Test
void aliceContextDoesNotReplaceOuterContextForever() {
    SecurityContext outer = SecurityFixtures.context(
        "bob", Set.of("team-b"), "ROLE_USER");
    SecurityContextHolder.setContext(outer);
    try {
        String name = withContext(
            SecurityFixtures.context(
                "alice", Set.of("team-a"), "ROLE_USER"),
            () -> SecurityContextHolder.getContext()
                .getAuthentication().getName());
        assertThat(name).isEqualTo("alice");
        assertThat(SecurityContextHolder.getContext()).isSameAs(outer);
    } finally {
        SecurityContextHolder.clearContext();
    }
}
~~~

This helper demonstrates scoping on **a single thread**. `setContext(previous)` preserves the caller's context when scopes need nesting; at independent test boundaries, `clearContext()` in `finally` ensures no authentication remains on the test thread. It does not replace propagation solutions when handing work to another executor.

### `@BeforeEach` and `@AfterEach` Must Coordinate with Spring Security Test

When manually setting context via `SecurityContextHolder.setContext(...)`, use `try/finally` or `@AfterEach` to prevent leakage:

~~~java
@AfterEach
void clearManuallySetContext() {
    SecurityContextHolder.clearContext();
}
~~~

With `@WithMockUser`, Spring Security Test's `WithSecurityContextTestExecutionListener` creates and clears the test security context according to its framework-managed lifecycle. Do not accidentally call `clearContext()` in `@BeforeEach` and wipe out the identity just installed by the test listener; setup timing depends on `setupBefore`. When using custom callbacks or spawning separate threads, check clearly who owns setup/cleanup and never assume the test listener clears contexts on arbitrary app-created thread pools.

## 5. Isolating Identity in Servlet Tests with MockMvc

In Spring MVC HTTP tests, Spring Security Test's `@WithMockUser` or `user(...)` supplies an isolated principal per request. There is no need to create a `static Authentication` and pass it across tests:

~~~java
@RestController
@RequestMapping("/api")
class IdentityController {

    @GetMapping("/me")
    Map<String, String> me(Authentication authentication) {
        return Map.of("user", authentication.getName());
    }

    @GetMapping("/admin")
    @PreAuthorize("hasRole('ADMIN')")
    Map<String, String> admin(Authentication authentication) {
        return Map.of("user", authentication.getName());
    }
}
~~~

The sample controller requires `@EnableMethodSecurity` and a Spring Security filter chain requiring authentication for `/api/**`. A minimal Servlet configuration can be written as:

~~~java
@Configuration
@EnableWebSecurity
@EnableMethodSecurity
class IdentitySecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

Imports include `@Configuration`, `@EnableWebSecurity`, `@EnableMethodSecurity`, `@Bean`, `HttpSecurity`, `SecurityFilterChain`, and `Customizer`. In a Spring Boot app loading the controller and configuration above, an illustrative test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class IdentityMvcTest {
    @Autowired MockMvc mvc;

    @Test
    @WithMockUser(username = "alice", roles = "USER")
    void aliceSeesOnlyHerOwnTestIdentity() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.user").value("alice"));
    }

    @Test
    @WithMockUser(username = "bob", roles = "USER")
    void bobCannotInheritAliceOrAdminRoles() throws Exception {
        mvc.perform(get("/api/me"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.user").value("bob"));
        mvc.perform(get("/api/admin"))
            .andExpect(status().isForbidden());
    }

    @Test
    void requestPostProcessorCreatesTheIntendedIdentity()
            throws Exception {
        mvc.perform(get("/api/admin").with(user("admin").roles("ADMIN")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.user").value("admin"));

        mvc.perform(get("/api/admin").with(user("guest").roles("USER")))
            .andExpect(status().isForbidden());
    }
}
~~~

Controller imports include `@RestController`, `@RequestMapping`, `@GetMapping`, `@PreAuthorize`, `Authentication`, and `Map`. These tests **verify authorization with mocked identities**, not real passwords, session login, or `UserDetailsService` invocation.

The two `with(user(...))` requests in the same test create separate identities; the test does not mutate a shared principal to turn Alice into Bob. If the app uses sessions or a singleton auth cache, add corresponding readback and session-isolation checks, because a request post-processor does not automatically reset all other app state.

## 6. WebFlux: Every WebTestClient Request Has Its Own Authentication

WebFlux does not rely on traditional Servlet `ThreadLocal` to pass `SecurityContext` down reactive chains; Spring Security uses **Reactor Context**. However, replacing `ThreadLocal` with Reactor Context **does not make a shared mutable principal immutable**. If two subscriptions reference the same object and one mutates a property, both can still see the change.

Example Reactive controller reading from the authenticated principal:

~~~java
@RestController
class ReactiveIdentityController {

    @GetMapping("/api/reactive/me")
    Mono<Map<String, String>> current(Mono<Principal> principal) {
        return principal.map(p -> Map.of("user", p.getName()));
    }
}
~~~

In a WebFlux test context with a `SecurityWebFilterChain` requiring authentication on `/api/reactive/me`, such as:

~~~java
@Configuration
@EnableWebFluxSecurity
class ReactiveIdentitySecurityConfiguration {

    @Bean
    SecurityWebFilterChain chain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/api/reactive/**").authenticated()
                .anyExchange().permitAll())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

The Reactive configuration uses `@Configuration`, `@Bean`, `@EnableWebFluxSecurity`, `ServerHttpSecurity`, `SecurityWebFilterChain`, and `Customizer`. In an app loading these beans, supply a fresh request identity each time:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.MOCK,
    properties = "spring.main.web-application-type=reactive"
)
@AutoConfigureWebTestClient
class ReactiveIdentityIsolationTest {
    @Autowired WebTestClient client;

    @Test
    void aliceDoesNotBecomeBobAcrossRequests() {
        client.mutateWith(mockUser("alice").roles("USER"))
            .get().uri("/api/reactive/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.user").isEqualTo("alice");

        client.mutateWith(mockUser("bob").roles("USER"))
            .get().uri("/api/reactive/me")
            .exchange()
            .expectStatus().isOk()
            .expectBody()
            .jsonPath("$.user").isEqualTo("bob");
    }
}
~~~

The controller needs imports for `java.security.Principal`, `java.util.Map`, `reactor.core.publisher.Mono`, and WebFlux annotations. Each `mockUser(...)` is created for its specific request. This test verifies two separate identities in a mock HTTP flow, **not user passwords**.

When writing code independent of HTTP, you can attach authentication per Reactor subscription:

~~~java
Mono<String> currentName = ReactiveSecurityContextHolder.getContext()
    .map(SecurityContext::getAuthentication)
    .map(Authentication::getName);

Authentication alice = SecurityFixtures.authentication(
    "alice", Set.of("team-a"), "ROLE_USER");
Authentication bob = SecurityFixtures.authentication(
    "bob", Set.of("team-b"), "ROLE_USER");

StepVerifier.create(currentName.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(alice)))
    .expectNext("alice")
    .verifyComplete();

StepVerifier.create(currentName.contextWrite(
        ReactiveSecurityContextHolder.withAuthentication(bob)))
    .expectNext("bob")
    .verifyComplete();
~~~

Here the test explicitly provides **two distinct `Authentication` objects**. `contextWrite(...)` sets the Reactor Context for its subscription; it must never implicitly read/write a `static currentAuthentication` shared across other tests. When securing a Reactive method with `@PreAuthorize`, use `StepVerifier` to subscribe to the **Spring-managed bean**, rather than instantiating it directly and bypassing the method-security interceptor.

### Testing Two Concurrent Subscriptions

In Reactive code, a stronger test can run Alice and Bob across two independent subscriptions:

~~~java
Mono<String> aliceName = currentName.contextWrite(
    ReactiveSecurityContextHolder.withAuthentication(
        SecurityFixtures.authentication(
            "alice", Set.of("team-a"), "ROLE_USER")));

Mono<String> bobName = currentName.contextWrite(
    ReactiveSecurityContextHolder.withAuthentication(
        SecurityFixtures.authentication(
            "bob", Set.of("team-b"), "ROLE_USER")));

StepVerifier.create(Mono.zip(aliceName, bobName))
    .assertNext(tuple -> {
        assertThat(tuple.getT1()).isEqualTo("alice");
        assertThat(tuple.getT2()).isEqualTo("bob");
    })
    .verifyComplete();
~~~

`Mono.zip(...)` proves the two contexts are not overwritten by a global identity field, though it is **not sufficient to expose every race condition**: you need synchronization latches or real parallel execution if trying to hit a specific contention window. For mutable principal data, eliminate shared state before trying to randomize execution schedules.

## 7. JWT, OAuth2, and OIDC: Claims/Attributes Must Also Be Independent

`spring-security-test` supports mocking multiple authentication types:

| Mechanism | Servlet Test | Reactive Test | Verification Scope |
| --- | --- | --- | --- |
| Simple user | `@WithMockUser`, `user(...)` | `@WithMockUser` on test method, `mockUser()` with WebTestClient | Mocked identity and authorities |
| JWT Resource Server | `jwt()` | `mockJwt()` | Mocked principal/claims/authorities, no signature verification |
| OAuth2 Login | `oauth2Login()` | `mockOAuth2Login()` | Mocked login, no OAuth2 redirect/code exchange |
| OIDC Login | `oidcLogin()` | `mockOidcLogin()` | Mocked OIDC principal, no real ID token verification |
| Opaque token | `opaqueToken()` | `mockOpaqueToken()` | Mocked introspection principal, no authorization server call |

Sharing problems do not happen only with `UserDetails`. A test might use a shared `Map<String, Object>` of claims or user attributes as a fixture, then change `sub`, `groups`, or `tenant` for the next test. Mock builders may copy certain fields internally, but **never rely on implicit builder copying as a substitute for independent fixture design**.

Servlet example:

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;

@Test
void jwtForAliceUsesFreshClaims() throws Exception {
    mvc.perform(get("/api/me")
            .with(jwt().jwt(builder -> builder
                .subject("alice")
                .claim("tenant_id", "tenant-a"))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.user").value("alice"));
}

@Test
void jwtForBobDoesNotReuseAliceClaims() throws Exception {
    mvc.perform(get("/api/me")
            .with(jwt().jwt(builder -> builder
                .subject("bob")
                .claim("tenant_id", "tenant-b"))
                .authorities(
                    new SimpleGrantedAuthority("SCOPE_profile.read"))))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.user").value("bob"));
}
~~~

These tests apply to contexts configured with Spring Security Test JWT support and a controller accepting `Authentication` as in section 5. These requests **do not pass a signed JWT to `JwtDecoder`**; they test downstream logic when identity and claims are set per request. To test bad JWT signatures, mismatched issuers, or expired tokens, build a separate suite sending real Bearer tokens through the decoder.

Similarly in Reactive:

~~~java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;

client.mutateWith(mockJwt()
        .jwt(builder -> builder.subject("alice")
            .claim("tenant_id", "tenant-a"))
        .authorities(new SimpleGrantedAuthority("SCOPE_profile.read")))
    .get().uri("/api/reactive/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.user").isEqualTo("alice");
~~~

Each `mockJwt()` call constructs a per-request fixture instead of sharing a single `JwtAuthenticationToken` whose claim details another test could mutate. Although JWTs in many APIs are modeled with few or no setters, **references to mutable data structures inside fixtures** still need scrutiny, especially when combined with custom authentication converters or attribute-derived authorities.

### Custom OIDC Principals and Nested Attributes

Suppose an OIDC test builds a user profile containing:

~~~java
Map<String, Object> sharedClaims = new HashMap<>();
sharedClaims.put("sub", "alice");
sharedClaims.put("teams", new ArrayList<>(List.of("team-a")));
~~~

If test B modifies `teams` to add `team-b` and reuses `sharedClaims`, tests A and B are no longer independent. `Map.copyOf(sharedClaims)` only copies the outer structure: if a value is still an `ArrayList`, that list remains mutable. Build fresh maps/lists per test, prefer `List.of(...)` and immutable values, or perform a full deep copy where appropriate.

For tests using `oidcLogin()`, `mockOidcLogin()`, or a custom `OidcUser` principal, check the claims/attributes map, principal name, authorities, and mock tokens. A test upgrading an OIDC user's authority from viewer to admin must build a fresh fixture rather than mutating an object used by another test.

**Never** embed real access/refresh tokens in fixtures or logs for these tests. Illustrative values are test-only, freshly constructed, and clearly scoped.

## 8. With Custom `@WithSecurityContext`: Factories Must Create Fresh Contexts

When default `@WithMockUser` lacks domain identity fields, projects often build a custom annotation using `@WithSecurityContext`. This is an easy place to introduce shared mutable state if the factory caches a static `SecurityContext` and only swaps the principal.

Example simple annotation:

~~~java
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.lang.annotation.ElementType;
import org.springframework.security.test.context.support.WithSecurityContext;

@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.TYPE, ElementType.METHOD})
@WithSecurityContext(factory = WithTeamUserFactory.class)
public @interface WithTeamUser {
    String username() default "alice";
    String team() default "team-a";
}
~~~

A proper factory **never caches `SecurityContext`**:

~~~java
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.test.context.support.WithSecurityContextFactory;

public final class WithTeamUserFactory
        implements WithSecurityContextFactory<WithTeamUser> {

    @Override
    public SecurityContext createSecurityContext(WithTeamUser annotation) {
        return SecurityFixtures.context(
            annotation.username(),
            Set.of(annotation.team()),
            "ROLE_USER");
    }
}
~~~

Spring Security Test calls the factory to create a security context for each annotated execution; this factory builds a **fresh principal, `Authentication`, and `SecurityContext`**. A test method can look like:

~~~java
@Test
@WithTeamUser(username = "alice", team = "team-a")
void aliceFromCustomAnnotationHasIndependentIdentity() {
    Authentication auth =
        SecurityContextHolder.getContext().getAuthentication();
    TestAccount principal = (TestAccount) auth.getPrincipal();

    assertThat(principal.getName()).isEqualTo("alice");
    assertThat(principal.teams()).containsExactly("team-a");
}
~~~

Never write this:

~~~java
// WRONG: the same SecurityContext reused across every factory call.
static final SecurityContext SHARED = SecurityContextHolder.createEmptyContext();
// createSecurityContext(...) { SHARED.setAuthentication(...); return SHARED; }
~~~

Under parallel tests, every `SHARED.setAuthentication(...)` call can overwrite the `Authentication` another test is currently using **mid-request**. That failure is worse than order dependency: it is a race condition on identity.

## 9. Test Containers and Test Contexts Do Not Imply Independent Data

Spring Test normally caches `ApplicationContext` to cut startup time. Thus, even when JUnit instantiates a new test class per test method, **singleton Spring beans inside the context can still be the exact same object**.

| State Source | Automatically Recreated per Test? | What to Do |
| --- | --- | --- |
| Local variable inside test method | Yes | Build fixtures inside the method or factory |
| Instance field with JUnit default `PER_METHOD` lifecycle | Fresh instance per method | Avoid sharing via `static` or referenced singletons |
| Instance field with `@TestInstance(PER_CLASS)` | No | Reset data or avoid mutable principal fields |
| `static` field | No | Never store mutable `Authentication`/principals here |
| Singleton `@Bean` in cached Spring context | Not necessarily | Avoid storing mutable `currentUser` in beans; reset test state cleanly |
| HTTP session / `WebSession` | Depends on session/cookie | Separate sessions/cookies per test |
| Database or Redis | No | Use matching transactions/resets/schemas/containers/namespaces |
| Thread pool | May reuse worker threads | Use propagation wrappers, cleanup, and leak-detection tests |
| Reactor Context | Per subscription when attached cleanly | Never pass shared mutable `Authentication` objects |

`@DirtiesContext` can force Spring to create a fresh context when needed, but does not automatically clear `static` fields, process-wide globals, external caches, database/Redis data, or improperly shut-down app worker threads. `@Transactional` on a test also does not guarantee rolling back changes committed by HTTP requests running in another transaction.

Therefore, **the primary fix is independent fixture design**; use `@DirtiesContext` or environment resets only when genuinely testing a stateful bean/integration. Running a global reset or wiping entire storage during parallel tests can destroy another test's data.

## 10. Detecting Sharing Bugs with Intentional Verification Tests

A test suite can contain many `200 OK` cases without catching Alice's data leaking to Bob. When testing isolation, check **before and after state** rather than only checking endpoint status codes.

### Test A: Mutating the Input Does Not Mutate the Fixture

~~~java
@Test
void changingCallerOwnedSetDoesNotChangePrincipal() {
    Set<String> source = new HashSet<>(Set.of("team-a"));
    TestAccount account = new TestAccount("alice", source);

    source.add("team-admin");

    assertThat(account.teams())
        .containsExactly("team-a")
        .doesNotContain("team-admin");
}
~~~

This test proves the factory made a defensive copy even when the caller keeps mutating `source`. If the constructor merely assigned `this.teams = source`, the test fails and warns of shared-state risks in both tests and production.

### Test B: Same Name Across Different Data Sessions Does Not Share Permissions

~~~java
@Test
void sameUsernameDoesNotImplySameFixtureInstance() {
    Authentication first = SecurityFixtures.authentication(
        "alice", Set.of("team-a"), "ROLE_USER");
    Authentication second = SecurityFixtures.authentication(
        "alice", Set.of("team-b"), "ROLE_USER");

    assertThat(first).isNotSameAs(second);
    assertThat(first.getPrincipal()).isNotSameAs(second.getPrincipal());

    TestAccount a = (TestAccount) first.getPrincipal();
    TestAccount b = (TestAccount) second.getPrincipal();

    assertThat(a.teams()).containsExactly("team-a");
    assertThat(b.teams()).containsExactly("team-b");
}
~~~

Do not rely solely on `equals(...)` because two security objects may compare equal by name or business attributes. To assert **no object sharing**, `isNotSameAs(...)` directly expresses reference inequality.

### Test C: Running Across Threads Does Not Share Contexts

In Servlet apps, `SecurityContextHolder` defaults to `ThreadLocal`. When handing a task to an executor, wrap it with `DelegatingSecurityContextRunnable`, `DelegatingSecurityContextCallable`, or `DelegatingSecurityContextExecutor`. These wrappers propagate the **chosen `SecurityContext`**, without necessarily deep-copying the principal.

~~~java
@Test
void twoTasksUseIndependentlyCreatedContexts()
        throws Exception {
    ExecutorService raw = Executors.newSingleThreadExecutor();
    try {
        SecurityContext aliceContext = SecurityFixtures.context(
            "alice", Set.of("team-a"), "ROLE_USER");
        SecurityContext bobContext = SecurityFixtures.context(
            "bob", Set.of("team-b"), "ROLE_USER");

        Callable<String> aliceTask = () ->
            SecurityContextHolder.getContext()
                .getAuthentication().getName();
        Callable<String> bobTask = () ->
            SecurityContextHolder.getContext()
                .getAuthentication().getName();

        Future<String> first = raw.submit(
            new DelegatingSecurityContextCallable<>(
                aliceTask, aliceContext));
        Future<String> second = raw.submit(
            new DelegatingSecurityContextCallable<>(
                bobTask, bobContext));

        assertThat(first.get(3, TimeUnit.SECONDS)).isEqualTo("alice");
        assertThat(second.get(3, TimeUnit.SECONDS)).isEqualTo("bob");

        Future<Authentication> after = raw.submit(() ->
            SecurityContextHolder.getContext().getAuthentication());
        assertThat(after.get(3, TimeUnit.SECONDS)).isNull();
    } finally {
        raw.shutdownNow();
        SecurityContextHolder.clearContext();
    }
}
~~~

This test uses **a single worker thread** to verify both that Alice/Bob receive their exact contexts and that the worker retains no authentication after both tasks. Additional imports include `java.util.concurrent.*`, `org.springframework.security.concurrent.DelegatingSecurityContextCallable`, and JUnit/AssertJ. If code uses a single `SecurityContext` to hold two identities, failures become much more likely, especially when tasks can run concurrently.

Note: wrappers may restore the worker's previous context, so in an executor already polluted by other code, `after` may not be `null`. This test uses a **fresh executor with no initial `Authentication`**, making `null` a valid expectation. In real environments, eliminate the source polluting the worker instead of relying on wrappers to mask it.

### Test D: Do Not Reuse a Principal After Erasing Credentials

Some `Authentication` types support `eraseCredentials()`, and some principal/credential objects implementing `CredentialsContainer` can have sensitive fields cleared. If one test shares the same object with another, erasing credentials in test A can unexpectedly alter test B's fixture.

Even when done for security, any state-mutating operation needs **clear ownership**. In tests, create a fresh authentication when verifying `eraseCredentials()`, never calling it on a singleton fixture used by other tests.

## 11. Authorization Cases Must Prove No Excess Permissions Exist

When principals carry business data, tests should ask direct permission questions:

| Scenario | Correct Fixture | Expected |
| --- | --- | --- |
| Alice has read-only access | Fresh `Authentication` with `SCOPE_documents.read` | `GET` succeeds, `PUT` gets `403` |
| Bob has edit role but does not own Alice's document | Fresh Bob principal, matching role/scope | Denied access to Alice's document by owner policy |
| Alice temporarily gets admin role in one test | Only that test's fixture has `ROLE_ADMIN` | Other normal Alice tests do not automatically get `ADMIN` |
| Alice JWT and Bob JWT in two requests | Fresh `jwt()`/`mockJwt()` per request | Principal, tenant, and scope never mix |
| OIDC users in two tenants | Fresh claims/attributes per principal | Never carry one user's tenant claim to another |
| Positive test runs before negative test | No shared `Authentication`/principal | Negative test still gets `403` per policy |
| Two tests run concurrently | No principals in `static`/mutable singleton fields | Neither observes the other's identity or authorities |

Example meaningful permission test needing a **control pair**:

~~~java
@Test
void guestCannotInheritAdminAuthority() throws Exception {
    mvc.perform(get("/api/admin")
            .with(user("admin").roles("ADMIN")))
        .andExpect(status().isOk());

    mvc.perform(get("/api/admin")
            .with(user("guest").roles("USER")))
        .andExpect(status().isForbidden());
}
~~~

In the test above, the two requests use **two `Authentication` instances built by the request post-processor**, rather than mutating the principal on one object to "impersonate" guest. If the system caches authorization decisions by principal ID or resource ID, still verify cache correctness with dedicated tests; changing the request principal alone may not reset caches.

A single negative case returning `403` is not enough to prove permissions do not leak. It could be rejected by CSRF, missing a matching filter chain, or missing test data. Always pair with a `200` positive control for the right owner/role on the same endpoint, and verify the exact cause of `403` responses.

## 12. Principles When Running Tests in Parallel

Parallel execution helps uncover race conditions but also exposes fixture anti-patterns:

1. **Never use `static Authentication` or `static MutablePrincipal`** if any test mutates any part of the object graph.
2. **Never attach one shared `SecurityContext` to all Reactor subscriptions or requests** and mutate authentication for the current user.
3. **Avoid `@TestInstance(PER_CLASS)` with principal fields having setters or mutable collections**, unless each test re-initializes cleanly with proper concurrency guards.
4. **Never use global `SecurityContextHolder.setStrategyName(...)` as a convenient reset between tests**: changing the strategy affects the entire JVM and concurrent tests.
5. **Clean up context in `finally` or the right lifecycle callback** whenever a test sets it manually; never clean up only on assertion success.
6. **Isolate external storage** if policies read user, role, tenant, session, or consent data from a database/Redis.
7. **Never use test ordering to manage state**; a trustworthy suite runs independently, repeatedly, and under shuffled orders.

Example JUnit 5 configuration enabling parallel execution:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
~~~

This is only a configuration example, **not an immediate requirement for every project**. Integration tests sharing a database, server port, or non-thread-safe singletons must first be designed for isolation or intentionally manage parallel resource access. Turning on parallelism before fixing shared state makes CI unstable without improving test quality.

When you need to deterministically reproduce a race condition, use `CountDownLatch`/barriers to coordinate two tasks at the contention point rather than `Thread.sleep(...)` "hoping" for the right schedule. Once reproduced, fix the design with isolated fixtures or immutable structures and re-test.

## 13. Diagnostic Checklist When Tests Change Outcomes by Order

| Symptom | Cause to Investigate | Remedy |
| --- | --- | --- |
| Bob's test sees Alice's roles | Shared `Authentication`/principal or mutable authorities source | Create fresh fixtures, keep authorities/attributes immutable |
| Test passes alone, fails in full suite | Shared `static` field, singleton bean, session, or database | Find state outliving the test; reset or isolate scope |
| Test passes sequentially, fails in parallel | Race condition on principal, context, or cache | Stop sharing mutable objects, synchronize/control external state |
| Previous test's context remains | Manual `setContext(...)` not cleared in callback/`finally` | Call `clearContext()` at the right boundary |
| `@WithMockUser` test misses expected user | Custom `@BeforeEach` cleared context or listener setup timing differed | Check `WithSecurityContextTestExecutionListener` and `setupBefore` |
| WebFlux subscription sees wrong principal | Shared mutable principal, misplaced `contextWrite`, or unattached subscription | Attach context per subscription and avoid shared objects |
| JWT/OIDC test sees unexpected claims | Mutable claims map/list or shared builder fixture | Build fresh maps/lists, copy nested values |
| Async worker inherits previous request's principal | Manual `setContext` not cleared or executor wrapper bound to fixed context | Propagate per submission and verify cleanup |
| `@DirtiesContext` still does not fix it | State lives in `static`, database, Redis, or unmanaged thread pool | Clean the real state source, not just recreate the Spring context |
| Negative test returns `403` yet misses role check | CSRF or authentication failed before reaching policy | Add positive controls and inspect each security layer |

An effective debugging habit is logging the **test name, generated mock identity, expected authorities, and check being executed** without logging sensitive credentials or access tokens. Use only mock identifiers like `alice-test`, `bob-test`, and `tenant-test-a`; never print real JWTs or refresh tokens to CI logs.

## 14. Practice Exercises

1. Create a `MutableAccountPrincipal` with `Set<String> teams` and share one instance across two tests. Observe order dependency; replace it with an immutable `TestAccount` and a fresh-creating factory to fix the bug.
2. Create two distinct `UsernamePasswordAuthenticationToken` instances passing the same principal. Write an `isSameAs(...)` assertion exposing the shared reference; update the fixture so principals are independent too.
3. Create two new `SecurityContext` instances for Alice and Bob using `SecurityContextHolder.createEmptyContext()`. Write a test verifying they hold two distinct `Authentication` and principal instances.
4. Use `@WithMockUser` in two MockMvc tests: Alice `USER` and Bob `ADMIN`. Add a negative test ensuring Alice never inherits Bob's `ADMIN` role; do not use static authentication.
5. Use `jwt()` or `mockJwt()` to construct two requests with different `sub`, `tenant_id`, and authorities. Test that responses/policies reflect each request's exact principal.
6. Build a `@WithSecurityContext` factory reusing a static `SecurityContext` and observe the problem under concurrent runs; then fix the factory to return a fresh context per invocation.
7. In WebFlux, use `Mono.zip(...)` with two Alice/Bob subscribers and two separate authentications. Verify neither reads from a global variable.
8. Create a single-worker executor and two independent `DelegatingSecurityContextCallable` tasks. Verify Alice → Bob → contextless task, including a branch where the delegate throws an exception.
9. Use `@TestInstance(PER_CLASS)` with a mutable principal field and pinpoint what causes test-order dependency. Refactor to method-scoped or factory-created fixtures and re-run in arbitrary order.
10. Add a singleton test bean holding a `Map<String, UserRecord>` of permission state. Verify test A does not alter test B's data; if the bean is reused across a cached `ApplicationContext`, redesign the data source by test namespace or reset safely.
11. Test a locked user or a user with revoked permissions. Ensure tests granting new permissions never reuse the old-state user object; distinguish fixture data from real authentication events.
12. Inventory every security fixture in the project: creation source, lifecycle, mutability, whether `static`/singleton/cache is involved, and cleanup mechanism between tests.

### Expected Outcomes

Learners complete this lesson when they distinguish **equal identity values** from **shared object references**, understand why `final`, `@WithMockUser`, Spring context caching, or Reactor Context do not automatically eliminate all shared mutable state, and know how to create **fresh `Authentication`, principal, and `SecurityContext` objects for every independent test**. A strong suite verifies both allowed and denied behavior, runs reliably under reordered execution, and never leaks permissions across users, requests, test methods, or worker threads.

### References

- [Spring Security — Testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html)
- [Spring Security — Test Method Security](https://docs.spring.io/spring-security/reference/servlet/test/method.html)
- [Spring Security — SecurityContextHolder](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [Spring Security — Reactive WebTestClient Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html)
- [JUnit 5 — Test Instance Lifecycle and Parallel Execution](https://junit.org/junit5/docs/current/user-guide/)
