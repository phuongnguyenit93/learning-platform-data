# Prioritizing Negative Cases Alongside Successful Access Cases

A test confirming that Alice calls `GET /api/documents/a-1` and receives `200 OK` is necessary, yet it **does not prove the API is protected**. The endpoint might still return 200 to unauthenticated users, let Bob read Alice's document, let a non-admin account invoke administrative commands, or accept state-changing requests missing a CSRF token.

In the **Test Suites and CI** chapter of the **`SPRING_SECURITY_TESTING`** module, the objective is to verify authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet/MockMvc and Reactive/WebTestClient. Helpers such as `@WithMockUser`, `SecurityContext`, `jwt()`, `opaqueToken()`, `oauth2Login()`, and `oidcLogin()` help prepare test identities. However, **a test suite containing only successful access cases will miss the exact boundaries that must deny access**. This lesson presents how to prioritize, design, prove, and integrate negative cases into CI alongside happy paths.

After this lesson, you will be able to:

- Turn permission policies into **pairs of allow and deny cases**, with at least one counterexample for every critical boundary.
- Distinguish `401 Unauthorized`, `403 Forbidden`, login redirects `302`, CSRF failures, and non-existent resources.
- Test missing Authentication, missing roles/scopes, wrong-owner access (IDOR/BOLA), wrong tenant, CSRF, and JWT/OAuth2/OIDC authentication paths at **the right layer**.
- Write `MockMvc` and `WebTestClient` tests that traverse the real security filter chain; avoid tests passing because `@WithMockUser` or `jwt()` bypassed the step under verification.
- Build tests with deterministic data, avoiding session/user/token leakage across cases and verifying **zero side effects when denied**.
- Prioritize P0 negative regressions in the CI pipeline while keeping positive controls so a "deny everything" system cannot leave the suite green.

## 1. Why does a green happy path not prove safety?

Suppose the business rule is:

> Logged-in users may view their own documents. Users with `DOCUMENT_AUDIT` may view other users' documents. Only `ROLE_ADMIN` may view administrative reports. Browser state-changing requests must pass appropriate CSRF protection.

A test "Alice reads Alice's document → 200" can stay green even when:

1. A developer removed `.authenticated()` and anonymous users can also view data.
2. The service fetches by ID but forgets to check document ownership; Bob can read Alice's data (**Broken Object Level Authorization**, commonly called IDOR).
3. `hasRole("ADMIN")` accidentally became `authenticated()`.
4. CSRF was disabled on a cookie/session endpoint that still accepts state-changing POSTs.
5. The test builds a simulated `Authentication` and therefore fails to catch that the token header is ignored or the decoder is not running.

Therefore, each security behavior should have both **allow invariants** and **deny invariants**:

```text
ALLOW:
  Authenticated Alice + Alice's document         -> 200 and accurate content
  Admin + ROLE_ADMIN                             -> 200 on admin route

DENY:
  Anonymous + private endpoint                   -> 401 / login redirect
  Bob + Alice's document                         -> 403 or 404 per policy
  Alice lacking ROLE_ADMIN + admin route         -> 403
  Alice + POST missing CSRF in CSRF flow         -> 403
  Valid Bearer lacking required scope            -> 403
  Invalid Bearer                                 -> 401
```

**A negative test is not merely a 4xx status check.** It must verify that the forbidden action **did not happen**. If DELETE returns 403 yet the record is still deleted, a status-only test misses a critical vulnerability.

### One positive case does not necessarily correspond to just one negative case

A route can cross multiple boundaries: authentication, role, tenant, object owner, CSRF, request validation, method security, and token expiry. Thus a single 200 case often requires **multiple negative cases**. Prioritize by risk and decision points rather than chasing a fixed positive-to-negative ratio.

```mermaid
flowchart TD
    A["One permission rule"] --> B["Right user + action + object: allow"]
    A --> C["Anonymous: deny"]
    A --> D["User lacking role/scope: deny"]
    A --> E["Wrong owner or tenant: deny"]
    A --> F["Missing/invalid CSRF or token: deny"]
    B --> G["CI regression gate"]
    C --> G
    D --> G
    E --> G
    F --> G
```

## 2. Interpreting 401, 403, 302, and failures across layers

HTTP statuses carry meaning **within the context of the current security configuration**, not according to a fixed table applicable to every system.

| Situation | Typical response | What to check |
| --- | --- | --- |
| Anonymous calls protected Basic/Bearer API | `401 Unauthorized` | Authentication entry point, possibly `WWW-Authenticate` |
| Anonymous calls page with form login | `302` to login page | Assert `Location`/redirect instead of forcing 401 |
| Authenticated but lacking role/authority | `403 Forbidden` | Authorization actually blocks |
| Browser POST missing/invalid CSRF token | `403 Forbidden` | CSRF filter may block **before** Authentication check |
| Object does not exist | `404 Not Found` | Distinct from insufficient permission, unless policy intentionally hides existence |
| Cross-user/tenant object | `403` or `404` | Consistent contract; verify fixture exists |
| Wrong/expired Bearer token | Usually `401` from Resource Server | Requires decoder/introspector test, not just mock principal |
| OAuth2 login callback failure | May be `302 /login?error` | Configured failure handler, not IdP's HTTP code |

**Filter-order note:** if you want to verify "anonymous is rejected because of no login" on a CSRF-enabled `POST`, include a **valid CSRF token** in the request. Otherwise, `CsrfFilter` may return 403 first, leaving you unaware of how the authentication entry point behaves.

With browser sessions, a `302` can be a redirect after successful login **or** a redirect back to the login screen on failure. Hence `status().is3xxRedirection()` alone is insufficient; assert `redirectedUrl(...)` and the allowed/denied state on the subsequent request.

## 3. Ranking negative cases by risk

A P0 group should run on every pull request, especially for changes affecting authentication, authorization, or resource protection:

| Tier | Example checks | Goal |
| --- | --- | --- |
| **P0 — mandatory** | Anonymous cannot view private data; regular user cannot enter admin; different owner/tenant cannot view records; CSRF on browser actions; invalid tokens are rejected | Block unauthorized-access regressions |
| **P1 — frequent** | Scope/role mapping, method security, logout/session replay, refresh/introspection errors, OAuth2 state mismatch | Prove boundaries operate correctly |
| **P2 — deep integration** | mTLS handshake, CRL/OCSP, IdP timeout, Redis session, race conditions, key rotation, proxy forwarding | Verify system and external dependencies |

This is a **suggested prioritization framework**, not a rigid severity classification. If a system uses mTLS as its primary boundary, rejected-handshake tests may be P0; if an organization stores multi-tenant financial data, IDOR/cross-tenant checks must be merge blockers.

Practical checklist for a new endpoint:

1. Write one **positive control** with the right principal and data.
2. Add a negative case for **anonymous** or missing credentials.
3. Add an **authenticated but insufficient authority** case; for personal data, add **wrong owner/tenant**.
4. If there are side effects, verify the data store/outbound call **remains unchanged** when denied.
5. For browser state-changing requests, test valid/missing/invalid CSRF according to the threat model.
6. For Bearer/OAuth2/OIDC, add negative tests at the real decoder/introspector/callback layer when verifying the actual mechanism.

## 4. Sample Servlet application with both allowed and blocked paths

The example uses Java 17+, Spring Boot 3.x, Spring Security 6.x with:

```text
Implementation:
  spring-boot-starter-web
  spring-boot-starter-security

Test:
  spring-boot-starter-test
  spring-security-test
```

To make responses straightforward to assert, the sample API uses HTTP Basic for Authentication; **CSRF remains enabled** to demonstrate state-changing endpoints.

### 4.1. Application and SecurityFilterChain

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class NegativeSecurityDemoApplication {
    public static void main(String[] args) {
        SpringApplication.run(
                NegativeSecurityDemoApplication.class, args);
    }
}
```

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration
        .EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders
        .HttpSecurity;
import org.springframework.security.config.annotation.web.configurers
        .AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
class NegativeSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/api/admin/**")
                            .hasRole("ADMIN")
                        .requestMatchers("/api/**").authenticated()
                        .anyRequest().permitAll())
                .httpBasic(Customizer.withDefaults())
                .formLogin(AbstractHttpConfigurer::disable)
                // Keep default CSRF for the POST example below.
                .build();
    }
}
```

`hasRole("ADMIN")` checks for authority `ROLE_ADMIN`; `authenticated()` only guarantees the request has an authenticated principal, **not who owns a record**. Therefore, ownership checks belong in the data/service layer.

Keeping CSRF enabled in this example does not imply every stateless Bearer API needs browser-style CSRF protection: real policy depends on how clients transmit credentials and whether browsers attach credentials automatically. Do not copy this configuration without evaluating your threat model.

### 4.2. DocumentView and method-level ownership

```java
public class DocumentView {
    private final String id;
    private final String owner;
    private final String content;

    public DocumentView(String id, String owner, String content) {
        this.id = id;
        this.owner = owner;
        this.content = content;
    }

    public String getId() {
        return id;
    }

    public String getOwner() {
        return owner;
    }

    public String getContent() {
        return content;
    }
}
```

```java
import java.util.Map;
import org.springframework.security.access.prepost.PostAuthorize;
import org.springframework.stereotype.Service;

@Service
class DocumentService {
    private final Map<String, DocumentView> documents = Map.of(
            "a-1", new DocumentView(
                    "a-1", "alice", "Alice private content"),
            "b-1", new DocumentView(
                    "b-1", "bob", "Bob private content"));

    @PostAuthorize(
            "returnObject == null or "
            + "returnObject.owner == authentication.name "
            + "or hasAuthority('DOCUMENT_AUDIT')")
    public DocumentView findById(String id) {
        return documents.get(id);
    }
}
```

`@PostAuthorize` is used **only for read queries**. For updates/deletes, checking after invocation can be too late because side effects have already occurred. Large systems should restrict data by owner/tenant right in the query, combined with method security where appropriate.

### 4.3. Controller

```java
import java.security.Principal;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class NegativeSecurityDemoController {
    private final DocumentService documents;

    NegativeSecurityDemoController(DocumentService documents) {
        this.documents = documents;
    }

    @GetMapping("/api/me")
    String me(Principal principal) {
        return principal.getName();
    }

    @GetMapping("/api/admin/report")
    String report() {
        return "admin-report";
    }

    @GetMapping("/api/docs/{id}")
    ResponseEntity<DocumentView> document(@PathVariable String id) {
        DocumentView found = documents.findById(id);
        return found == null
                ? ResponseEntity.notFound().build()
                : ResponseEntity.ok(found);
    }

    @PostMapping("/api/actions")
    String performAction() {
        return "created-for-test";
    }
}
```

The controller calls `DocumentService` via a Spring bean (AOP proxy) so `@PostAuthorize` actually takes effect. Do not instantiate `new DocumentService()` in a test and conclude method security ran.

## 5. MockMvc test suite: positive controls alongside negative cases

`@SpringBootTest` and `@AutoConfigureMockMvc` use the application's security filter chain. `SecurityMockMvcRequestPostProcessors.user(...)` builds a test `Authentication` for the request; `csrf()` simulates a valid CSRF token.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest(classes = NegativeSecurityDemoApplication.class)
@AutoConfigureMockMvc
class SecurityPolicyMvcTest {
    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotAccessProfile() throws Exception {
        mvc.perform(get("/api/me"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void aliceCanAccessHerProfile() throws Exception {
        mvc.perform(get("/api/me")
                    .with(user("alice").roles("USER")))
                .andExpect(status().isOk())
                .andExpect(content().string("alice"));
    }

    @Test
    void userCannotReadAdminReport() throws Exception {
        mvc.perform(get("/api/admin/report")
                    .with(user("alice").roles("USER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void adminCanReadReport() throws Exception {
        mvc.perform(get("/api/admin/report")
                    .with(user("root").roles("ADMIN")))
                .andExpect(status().isOk())
                .andExpect(content().string("admin-report"));
    }

    @Test
    void aliceCanReadHerDocument() throws Exception {
        mvc.perform(get("/api/docs/a-1")
                    .with(user("alice").roles("USER")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id").value("a-1"))
                .andExpect(jsonPath("$.owner").value("alice"));
    }

    @Test
    void bobCannotReadAlicesDocument() throws Exception {
        mvc.perform(get("/api/docs/a-1")
                    .with(user("bob").roles("USER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void auditorMayReadAcrossOwners() throws Exception {
        mvc.perform(get("/api/docs/a-1")
                    .with(user("auditor").authorities(
                            new SimpleGrantedAuthority(
                                    "DOCUMENT_AUDIT"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.owner").value("alice"));
    }

    @Test
    void authenticatedPostWithoutCsrfIsForbidden()
            throws Exception {
        mvc.perform(post("/api/actions")
                    .with(user("alice").roles("USER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void authenticatedPostWithInvalidCsrfIsForbidden()
            throws Exception {
        mvc.perform(post("/api/actions")
                    .with(user("alice").roles("USER"))
                    .with(csrf().useInvalidToken()))
                .andExpect(status().isForbidden());
    }

    @Test
    void authenticatedPostWithCsrfIsAllowed() throws Exception {
        mvc.perform(post("/api/actions")
                    .with(user("alice").roles("USER"))
                    .with(csrf()))
                .andExpect(status().isOk())
                .andExpect(content().string("created-for-test"));
    }

    @Test
    void anonymousPostWithValidCsrfStillNeedsLogin()
            throws Exception {
        mvc.perform(post("/api/actions").with(csrf()))
                .andExpect(status().isUnauthorized());
    }
}
```

Here, **the same URL** with different security inputs produces opposite outcomes:

- `Alice → /api/docs/a-1` returns 200, while `Bob → /api/docs/a-1` returns 403. This tests object-level authorization, not just route authorization.
- `Root + ROLE_ADMIN` gets 200; `Alice + ROLE_USER` gets 403. That shows `hasRole` is enforced.
- POST with valid CSRF is accepted; POST with missing/invalid CSRF returns 403.
- Anonymous with valid CSRF still returns 401 — because the test **separated** the CSRF condition from the Authentication condition.

**Limitation of `user("alice")`:** the post-processor does not check passwords, HTTP Basic headers, or form login. If a test must prove real user/password acceptance or rejection, send the request through the application's credential mechanism; this helper only checks authorization once `Authentication` exists.

### Positive controls prevent "false green" negative tests

If fixture `a-1` does not exist, a test expecting Bob to receive 404 might PASS even if the code **never checks ownership**. Therefore you must have a control test where Alice reads **the same record** successfully. Similarly, a "list contains no tenant B records" test could PASS if the API always returns an empty list; verify that tenant A's records remain present.

## 6. Matrix for role, authority, and scope

Spring Security distinguishes authority strings verbatim. `roles("ADMIN")` creates `ROLE_ADMIN`; `authorities("ADMIN")` keeps `ADMIN` without adding a prefix. JWT scopes are commonly mapped to `SCOPE_...` when a matching converter is present.

| Identity | Granted authorities | `hasRole("ADMIN")` rule | Outcome |
| --- | --- | --- | --- |
| Root | `ROLE_ADMIN` | Pass | 200 |
| Alice | `ROLE_USER` | Fail | 403 |
| Bob | `ADMIN` | Fail | 403 |
| Service | `SCOPE_admin` | Fail | 403 |
| Anonymous | No Authentication | Fail | 401 with HTTP Basic |

When there are several closely related authority shapes, use `@ParameterizedTest` with explicit data:

```java
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.junit.jupiter.params.provider.Arguments.arguments;

static Stream<Arguments> deniedAdminCases() {
    return Stream.of(
            arguments("alice", "ROLE_USER"),
            arguments("bob", "ADMIN"),
            arguments("service", "SCOPE_admin"));
}

@ParameterizedTest(name = "{0} with {1} is not admin")
@MethodSource("deniedAdminCases")
void nonAdminAuthoritiesAreDenied(
        String username, String authority) throws Exception {
    mvc.perform(get("/api/admin/report")
                .with(user(username).authorities(
                        new SimpleGrantedAuthority(authority))))
            .andExpect(status().isForbidden());
}
```

Place `deniedAdminCases()` and `nonAdminAuthoritiesAreDenied(...)` inside `SecurityPolicyMvcTest` from section 5. The positive test `ROLE_ADMIN → 200` must still exist: a completely locked-down endpoint would make all parameterized negative cases pass.

### "Only one condition wrong" is a core rule

When testing a permission check, make **all preceding preconditions valid**:

| Check under test | Inputs that must be valid | Single intentionally invalid condition |
| --- | --- | --- |
| Authentication | Matching route/method and CSRF | No principal |
| Admin role | Authenticated | Missing `ROLE_ADMIN` |
| Object ownership | Authenticated with route access, valid CSRF if needed | ID belongs to another user |
| CSRF | Principal with sufficient permission | Missing/invalid CSRF token |
| JWT decoder | Matching Bearer header and route | Invalid/expired token |
| OAuth2 callback | Real authorization request/session | Different state/replayed code/token exchange failure |

A `DELETE` test using Bob without CSRF that gets 403 **does not prove** the owner check ran; `CsrfFilter` may have blocked earlier. When testing ownership, supply a valid CSRF token.

## 7. Negative cases must also prove zero side effects

A `403` response is not safe if the server **already mutated state before rejecting**. For DELETE, permission updates, money transfers, email sending, or event publishing, observe business outcomes as well.

For instance, if the project has `DELETE /api/docs/{id}` and a real backing repository:

```java
@Test
void deniedDeleteLeavesDocumentUnchanged() throws Exception {
    DocumentView before = repository.findById("a-1")
            .orElseThrow();

    mvc.perform(delete("/api/docs/a-1")
                    .with(user("bob").roles("USER"))
                    .with(csrf()))
            .andExpect(status().isForbidden());

    DocumentView after = repository.findById("a-1")
            .orElseThrow();
    assertThat(after.getOwner()).isEqualTo(before.getOwner());
    assertThat(after.getContent()).isEqualTo(before.getContent());
}
```

This is an **extension exercise** that does not run verbatim against the `Map` sample app in section 4: you must add a DELETE endpoint, a repository with `findById(...)`, pre-delete authorization rules, and real fixtures. The test is only trustworthy when the controller and the assertion repository use **the same data store**.

For an outbound gateway that can be mocked in the Spring test context:

```java
mvc.perform(post("/api/payments")
                .with(user("bob").roles("USER"))
                .with(csrf())
                .contentType("application/json")
                .content("{\"accountId\":\"alice-account\","
                        + "\"amount\":1000}"))
        .andExpect(status().isForbidden());

// paymentGateway is a mock injected into the application context.
verifyNoInteractions(paymentGateway);
```

This snippet assumes the app has a payments POST endpoint, an ownership policy denying Bob, and a suitable mock gateway bean. It does not replace testing the real payment gateway, yet proves that the denied request **triggers no outbound call**.

A sensitive-command test suite should verify: no record mutations, no events/emails sent, no information leaks in error bodies, no new tokens/sessions issued, and no persisted state enabling subsequent requests to bypass policy.

**Warning:** never rely on `@PostAuthorize` as the sole authorization check for write operations. Once a method has caused side effects before deciding to "deny", a 403 response cannot undo the data mutation. Authorize before mutating, or enforce atomic owner/tenant predicates within the transaction.

## 8. Negating JWT, opaque tokens, and OAuth2/OIDC at the right layer

`spring-security-test` helpers build `Authentication` quickly. Still, a test is only meaningful if it traverses the **boundary under verification**.

### 8.1. JWT: accepted token lacking scope

Assume a Servlet Resource Server with `GET /api/reports` requiring `SCOPE_reports.read`, configured with `oauth2ResourceServer().jwt()`, and a controller returning 200 when permitted:

```java
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

// Positive control: has access permission.
mvc.perform(get("/api/reports")
            .with(jwt().authorities(
                    new SimpleGrantedAuthority(
                            "SCOPE_reports.read"))))
        .andExpect(status().isOk());

// Negative control: has Authentication, lacks permission.
mvc.perform(get("/api/reports")
            .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_other"))))
        .andExpect(status().isForbidden());
```

This is a **template for a Resource Server app**; it does not run directly with the HTTP Basic app from section 4. `jwt()` builds a test `JwtAuthenticationToken`, **never calls `JwtDecoder`**, and checks neither signature, issuer, nor expiration. It is suitable for checking **post-authentication** authorization.

### 8.2. Malformed JWT: sending a real Authorization header through the filter

To test the path receiving a bad bearer token, the request must hit the application's real filter and decoder. Example with a mocked `JwtDecoder` in the test context:

```java
// Assumes the app has a resource-server chain, /api/reports route,
// and @MockitoBean JwtDecoder jwtDecoder in the test class.
when(jwtDecoder.decode("malformed-test-token"))
        .thenThrow(new BadJwtException("invalid test token"));

mvc.perform(get("/api/reports")
            .header(HttpHeaders.AUTHORIZATION,
                    "Bearer malformed-test-token"))
        .andExpect(status().isUnauthorized());

verify(jwtDecoder).decode("malformed-test-token");
```

Required imports are `org.springframework.security.oauth2.jwt.BadJwtException`, `org.springframework.http.HttpHeaders`, Mockito `when/verify`, and `JwtDecoder`. `@MockitoBean` is available in Spring Framework 6.2+; on older versions, use a compatible test bean override mechanism.

This test proves **the bearer filter forwards the token string to the decoder and rejects when the decoder fails**. To prove cryptographic validation, use a real decoder with test keys and issuer/audience/clock validators; do not call a mocked-decoder test "signature verified".

**Essential triad for a Resource Server:**
- Missing/malformed/expired Bearer → 401.
- Accepted Bearer lacking authority → 403.
- Accepted Bearer with sufficient authority → 200.

If you only have 401 for bad tokens and 200 for good tokens, you have not proved the API blocks **valid tokens with insufficient permissions**.

### 8.3. Opaque tokens and introspection

`opaqueToken()` / `mockOpaqueToken()` construct a principal from simulated introspection and typically do not call a real introspection endpoint. Use them for positive/negative scope checks after `Authentication`.

To test inactive/invalid tokens, send `Authorization: Bearer ...` through the Resource Server and control `OpaqueTokenIntrospector` or `ReactiveOpaqueTokenIntrospector` in tests. Verify the introspector is invoked and responses match 401/403 per policy; introspection infrastructure failures need their own contract rather than assuming every failure behaves like an invalid token.

### 8.4. OAuth2/OIDC Login

| Goal | Suitable tool | Negative cases |
| --- | --- | --- |
| Endpoints after OAuth2 Login | `oauth2Login()` / `mockOAuth2Login()` | Logged-in user lacking authority |
| Endpoints after OIDC Login | `oidcLogin()` / `mockOidcLogin()` | Valid OidcUser lacking business permission |
| Real authorization-code callback | MockMvc/WebTestClient + IdP stub | `access_denied`, `invalid_grant`, callback replay |
| OIDC state/nonce validation | Real authorization request/session and token validation | State mismatch, wrong nonce |
| Outbound OAuth2 client | Authorized client manager/repository + HTTP stub | Missing token/scope, token endpoint failure |

`oidcLogin()` does not execute redirects, token exchanges, or ID token validation. If "replayed callback does not create a new login" is a P0 requirement, you must create the authorization request, preserve state and session, and simulate the callback/token endpoint. Mock-principal tests answer a different question.

### 8.5. Do not forget object authorization after having a scope

A `SCOPE_documents.read` token may allow reading documents **for the current tenant**, not documents belonging to all tenants. Add cases with a valid, sufficiently scoped token accessing the wrong owner or tenant; read the trusted ID claim from the principal and compare against the real resource in the service/query.

## 9. WebFlux: same mindset, using WebTestClient

Spring WebFlux uses `SecurityWebFilterChain` and the Reactor Context rather than Servlet `MockMvc`. A minimal configuration for testing roles:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive
        .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveNegativeSecurityConfig {
    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(exchange -> exchange
                        .pathMatchers("/api/admin").hasRole("ADMIN")
                        .pathMatchers("/api/**").authenticated()
                        .anyExchange().permitAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

Assume a WebFlux application has a `GET /api/me` controller returning `Mono<String>` with the principal name and `GET /api/admin` returning admin content. Tests:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveSecurityNegativeTest {
    @Autowired
    ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setup() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void anonymousCannotReadProfile() {
        client.get()
                .uri("/api/me")
                .exchange()
                .expectStatus().isUnauthorized();
    }

    @Test
    void aliceCanReadProfile() {
        client.mutateWith(mockUser("alice").roles("USER"))
                .get()
                .uri("/api/me")
                .exchange()
                .expectStatus().isOk()
                .expectBody(String.class).isEqualTo("alice");
    }

    @Test
    void ordinaryUserCannotReadAdmin() {
        client.mutateWith(mockUser("alice").roles("USER"))
                .get()
                .uri("/api/admin")
                .exchange()
                .expectStatus().isForbidden();
    }

    @Test
    void adminCanReadAdmin() {
        client.mutateWith(mockUser("root").roles("ADMIN"))
                .get()
                .uri("/api/admin")
                .exchange()
                .expectStatus().isOk();
    }
}
```

This test template requires a **Spring Boot WebFlux context** containing the corresponding configuration and two controller endpoints; do not mix the Servlet sample app into the same context. `bindToApplicationContext(...)` and `apply(springSecurity())` integrate the WebFlux security chain; bare `bindToController(...)` does not prove Spring Security filters execute.

For a state-changing WebFlux API with CSRF enabled:

```java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

// Assumes POST /api/actions exists.
client.mutateWith(mockUser("alice"))
        .post().uri("/api/actions")
        .exchange().expectStatus().isForbidden();

client.mutateWith(mockUser("alice"))
        .mutateWith(csrf())
        .post().uri("/api/actions")
        .exchange().expectStatus().isOk();
```

This is an extension snippet requiring a matching POST endpoint rule. For stateless Bearer APIs not relying on cookies, the CSRF policy may differ; do not treat "missing CSRF must always return 403" as a universal rule across all HTTP services.

For Reactive method security, use a proxied Spring bean and `StepVerifier` with `ReactiveSecurityContextHolder.withAuthentication(...)` to verify `AccessDeniedException`. Helpers `mockJwt()`/`mockOidcLogin()` do not replace decoder/token exchange tests.

## 10. Negative tests must reach the intended denial layer

A `403` can be **the right status code for the wrong reason**:

```text
Request -> CSRF -> Authentication -> HTTP authorization
        -> Controller -> Method authorization -> Repository/Side effect
```

If Bob calls DELETE without CSRF, `CsrfFilter` blocks first and the test remains green even if the ownership check is removed. **Intentionally break only one condition at a time**, keeping all earlier preconditions valid.

| Boundary under test | Required setup | Evidence |
| --- | --- | --- |
| Authentication | Valid HTTP method and CSRF | 401/redirect; no Authentication created |
| Role | Authenticated, valid CSRF if needed | Missing exact authority → 403 |
| Ownership | Route permitted, fixture exists | Wrong owner → 403/404 matching policy |
| CSRF | Principal with sufficient permission | Missing/invalid token → 403 |
| Bearer decoding | Matching route and Authorization header | Decoder/introspector invoked, bad token → 401 |
| OAuth2 callback | Real session/authorization request | Invalid/replayed state rejected; no unintended token endpoint call |
| Denied write | Controlled repository and gateway | 403 + zero data/outbound mutations |

**Test review hint:** if someone removes `hasRole("ADMIN")` or `@PostAuthorize`, the corresponding negative case **must fail**. This mirrors mutation testing thinking and checks whether a test truly protects an invariant rather than merely executing lines of code.

Never use `@AutoConfigureMockMvc(addFilters = false)` for security regressions. With manually configured MockMvc, apply `springSecurity()` or the matching security filter chain. A standalone controller test does not prove filter blocking behavior.

## 11. Bringing mandatory negative cases into CI

You do not need to run the entire heavy TLS/IdP/Redis integration suite on every commit, yet **P0 negative cases must have a reliable execution path and never be skipped at merge time**.

| Test layer | Examples | Cadence |
| --- | --- | --- |
| Unit/security policy | Role/tenant policy, authority conversion | Every PR |
| Servlet/Reactive integration | 200/401/403, IDOR, CSRF, filter/method chain | Every PR |
| Authentication integration | JWT decoder, opaque introspector, OAuth2 stub callback | Relevant PRs and regular CI |
| External store | Session, remember-me, authorized client in Redis/JDBC | CI with appropriate infrastructure |
| End-to-end/transport | mTLS, proxy trust, browser OAuth2 login | Specialized/risk-based CI |

### Tagging with `@Tag` to identify security negatives

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("security-negative")
@Test
void regularUserCannotReadAdminReport() throws Exception {
    mvc.perform(get("/api/admin/report")
                    .with(user("alice").roles("USER")))
            .andExpect(status().isForbidden());
}
```

This is a tagging example, not a request to duplicate the test from section 5. Add the method inside a test class that has `MockMvc mvc` and the corresponding imports. Do not use this tag to **exclude all positive tests** from the default `test` task.

Gradle Kotlin DSL example when the project uses the Java plugin, JUnit Jupiter, and the `test` source set:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.register<Test>("securityNegativeTest") {
    description = "Runs mandatory security denial regressions"
    group = "verification"

    testClassesDirs = sourceSets["test"].output.classesDirs
    classpath = sourceSets["test"].runtimeClasspath

    useJUnitPlatform {
        includeTags("security-negative")
    }
}
```

A dedicated task is useful for fast runs or categorizing reports. The general `test` task should still run positive, negative, and other unit tests. Adjust configuration for multi-module projects or custom source sets.

### GitHub Actions pipeline illustration

```yaml
name: Security regression

on:
  pull_request:
  push:
    branches: [main]

jobs:
  tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
          cache: gradle

      - name: Run mandatory security negatives
        run: ./gradlew securityNegativeTest --no-daemon

      - name: Run all tests
        run: ./gradlew test --no-daemon

      - name: Save JUnit reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: security-test-results
          path: '**/build/test-results/**/*.xml'
```

This is an **illustrative workflow in the lesson**, not creating a real CI file in this task. To deploy it, you need the right Gradle wrapper/tasks, JDK, and permissions; verify/pin action versions per supply chain policy. Never put `continue-on-error: true` on mandatory security tests. You can optimize duplicate runs of negative cases across both tasks once you guarantee the merge gate never skips them.

## 12. Test isolation, accurate data, and "false green" bugs

Negative cases are only trustworthy if their fixtures and environments are controlled:

- **Session/cookie:** never accidentally reuse a `MockHttpSession`, remember-me cookie, or OAuth2 state from another test.
- **SecurityContext:** do not place `@WithMockUser` on the whole class if anonymous tests are needed. If manually setting context on threads, clear it per lifecycle.
- **Authorized clients:** delete by `registrationId`/`principalName`; `SecurityContextHolder.clearContext()` does not remove persisted data.
- **Database:** use dedicated owner/tenant fixtures and cleanup; `@Transactional` on the test thread does not guarantee rolling back work performed by another HTTP server/thread.
- **Clock:** test token expiry with a test `Clock`/deterministic time, avoiding `Thread.sleep()` and reliance on the CI system clock.
- **External systems:** use a test server/stub or mock at the right boundary, never depending on a production IdP or real secrets.
- **Parallel tests:** give each test its own ID/namespace, avoiding static mutable sessions/tokens and `deleteAll()` on shared stores.
- **Infrastructure errors:** HTTP 500 from a DB failure is not evidence that authorization worked.
- **Data fixture:** if Bob gets 404 for document `a-1`, there must be a positive control proving **Alice still reads `a-1` successfully**; otherwise 404 could simply mean the document does not exist.

An anti-pattern is relaxing `status().isForbidden()` to `status().is4xxClientError()` just to make a test pass. Doing so lets an error response from another layer be mistaken for proper protection.

Other mistakes:
1. Using `jwt()` to claim the JWT signature was verified.
2. Using `opaqueToken()` to claim real HTTP introspection ran.
3. Using `oidcLogin()` to claim OIDC state/nonce/code exchange was verified.
4. Omitting CSRF from a negative write test and assuming 403 came from the ownership rule.
5. Testing an empty list without proving valid data remains present.
6. Checking only 403 and ignoring side effects.
7. Accidentally testing a public endpoint due to misconfigured matchers/filter chains.
8. Running negative cases only manually without putting them in mandatory CI.

## 13. Checklist and exercises

### New-endpoint review checklist

- [ ] Clearly states **who**, what **action**, which **object/tenant**, and which rule applies.
- [ ] Has a **positive control** with the right principal, authority, and fixture.
- [ ] Has an **anonymous negative** matching the real entry point: 401 or redirect.
- [ ] Has an **authenticated but insufficient role/authority/scope** case.
- [ ] Has a **wrong owner/tenant** case, with an actually existing document.
- [ ] Has valid/invalid/missing CSRF cases when the endpoint/browser needs CSRF protection.
- [ ] Denied writes do not mutate DB, events, gateways, or external state.
- [ ] Tests traverse the real `SecurityFilterChain`/`SecurityWebFilterChain` and method proxy.
- [ ] If real credentials/tokens are required, decoder/introspector/login flows are tested separately.
- [ ] Data, sessions, clocks, stubs, and cleanup do not depend on test order.
- [ ] P0 negatives live in a **mandatory CI gate**.
- [ ] Temporarily removing a critical rule causes at least one matching negative test to turn red.

### Exercise 1 — Admin positive/negative

Using MockMvc, write `ROLE_ADMIN → 200`, `ROLE_USER → 403`, unprefixed `ADMIN` → 403, `SCOPE_admin` → 403. Put the three denied cases into one parameterized test and keep the success test separate.

### Exercise 2 — IDOR/BOLA

Create `a-1` owned by Alice and `b-1` owned by Bob. Write Alice reads `a-1`, Bob reads `b-1`, Alice is denied `b-1`, and Bob is denied `a-1`. If the contract chooses 404 to hide existence, explain how to prevent false positives when fixtures lack records.

### Exercise 3 — CSRF and filter order

For `POST /api/actions`, write Alice with CSRF → 200, Alice without CSRF → 403, Alice with invalid CSRF → 403, anonymous with valid CSRF → 401. Explain why anonymous without CSRF can be blocked at the CSRF filter before authentication.

### Exercise 4 — Denied side effects

Add a DELETE command and repository. When Bob tries to delete `a-1`, the test both asserts denial and re-queries `a-1` to prove it is unchanged. For an outbound action, verify the mock gateway was never called.

### Exercise 5 — JWT at two layers

One test uses `jwt().authorities(...)` for missing `SCOPE_reports.read` → 403. Another test sends `Authorization: Bearer malformed-test-token` through a mocked `JwtDecoder` → 401. Clearly distinguish the authentication and authorization boundaries.

### Exercise 6 — WebFlux and CI

Port the admin 200/403 pair to `WebTestClient` with `springSecurity()`. Tag the P0 case with `@Tag("security-negative")`. Configure CI to run it before merge. Try removing the admin rule on a practice branch: which tests must fail?

### References

- [Spring Security — MockMvc Test Support](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — MockMvc Request Post Processors](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/request-post-processors.html)
- [Spring Security — Reactive Test Support](https://docs.spring.io/spring-security/reference/reactive/test/index.html)
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [JUnit 5 — Parameterized Tests](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parameterized-tests)

**Conclusion:** A trustworthy security test suite does not merely ask "does an authorized user get 200?" — it proves **unauthenticated users, users lacking permission, or users accessing the wrong data are properly denied**, without triggering side effects. Negative cases need positive controls, exact preconditions, assertions at the right layer, and isolated data. Put critical invariants into **mandatory CI** so future code changes never accidentally widen access.
