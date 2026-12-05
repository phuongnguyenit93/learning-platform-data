# Rerunning Real Authentication Cases and Authorization Matrices After Migration

Upgrading Spring Boot, Spring Security, or migrating an application from Servlet to Reactive is not just fixing deprecated APIs and waiting for the project to compile. An application can start cleanly and `@WithMockUser` tests can remain green while **real passwords are no longer verified**, a JWT decoder uses the wrong issuer, a request matcher no longer covers legacy URLs, or authorities map differently than before. Such discrepancies are especially dangerous because they alter access control without causing compile-time errors.

This lesson belongs to the **Migration and Upgrades** chapter of the **SPRING_SECURITY_TESTING** module. The module covers verifying authentication, authorization, and real HTTP protection using `spring-security-test` on Servlet and Reactive apps, via `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, simulated JWT/OAuth2/OIDC, and allow/deny cases. This lesson focuses on **rerunning a real authentication flow with test credentials** and **re-testing the full authorization matrix after migration**, rather than relying solely on mock principals or happy paths.

> **Core takeaway:** after migration, re-verify two independent gates: **authentication** (*who signed in, through which mechanism, and were credentials verified?*) and **authorization** (*what may that identity do, and on which resources?*). A test suite checking only one gate does not prove the system remains secure.

## 1. "Rerunning" means preserving the old contract and checking the new system

A rigorous migration plan needs a **baseline** on the old version. The baseline records API expectations prior to migration: status codes, redirects, cookies/sessions, HTTP headers, and especially access permissions. When moving to the new version, keep the same critical scenarios and rerun them against the new implementation.

```mermaid
flowchart TD
    A[Pre-migration version] --> B[Lock security contract]
    B --> C[User, role, token, resource fixtures]
    C --> D[Run baseline tests and record results]
    D --> E[Migrate framework/configuration]
    E --> F[Rerun real-auth tests]
    F --> G[Rerun authorization matrix]
    G --> H{Results match contract?}
    H -->|No| I[Classify regression or intentional change]
    I --> J[Fix code or approve new contract]
    J --> F
    H -->|Yes| K[CI gates and infrastructure tests]
```

**Do not blindly compare every minor detail:** some changes are acceptable, such as changing an unauthorized REST API response from an HTML redirect to JSON 401, or retiring a legacy endpoint. However, every difference must have a **documented reason and controlled expectation update**, never a silent assertion edit just to turn tests green.

A minimal baseline record includes:

| Field | Example value | Role |
| --- | --- | --- |
| Feature | Create order | Protected action |
| HTTP method/path | `POST /api/orders` | Security matcher boundary |
| Identity | Alice (reader), Bob (writer) | Distinguish subjects |
| Authentication mechanism | HTTP Basic, LDAP, JWT, OIDC | How credentials are verified |
| Credential | Synthetic fixture password/token | Test input data |
| Expected permission | `SCOPE_orders.read` / `SCOPE_orders.write` | Authorization policy |
| Status/response | 201, 401, 403, redirect, or JSON error | HTTP contract |
| Side effects | Whether OrderService/DB is invoked | Prevent unauthorized actions |
| Session/cookie | Present/absent and lifecycle | Login continuity |
| Version | Before/after migration | Result traceability |

## 2. Upgrade areas likely to shift the security contract

When upgrading Spring Security 5.x → 6.x or Spring Boot 2.x → 3.x, review commonly affected areas. Items below are **regression checkpoints**, not a claim that all of them change in every upgrade:

| Area | What to confirm post-migration | Key regression case |
| --- | --- | --- |
| **Java/Jakarta** | `javax.servlet.*` replaced by `jakarta.servlet.*` in Spring Framework 6/Boot 3 | Custom filters/controllers still execute and stay in chain |
| **SecurityFilterChain** | Bean-based `SecurityFilterChain` replacing legacy `WebSecurityConfigurerAdapter` | All legacy URLs still route to the right chain |
| **Request matching** | `authorizeHttpRequests`, `requestMatchers`, servlet path, matcher order | Allowed/blocked URLs match baseline |
| **Method security** | `@EnableMethodSecurity` / `@EnableReactiveMethodSecurity` and proxies | `@PreAuthorize` actually executes |
| **Authority mapping** | `ROLE_`, `SCOPE_`, JWT claims, and converters | Roles/scopes neither escalate nor vanish |
| **CSRF/CORS** | Unsafe-method rules and CORS preflight | `403` for the right reason; `OPTIONS` not misblocked |
| **Session/SecurityContext** | Context save/restore, login/logout, session fixation | Post-logout old session cannot regain access |
| **Password encoding** | `PasswordEncoder`, `{bcrypt}`/delegating prefixes, legacy hashes | Valid credentials accepted; invalid rejected |
| **JWT Resource Server** | Decoder, JWK, issuer/audience, clock skew | Bad signature/issuer/audience/expired tokens return 401 |
| **OAuth2/OIDC Login** | Client registration, redirect URI, state/nonce, authorized clients | Real flow works; bad tokens do not establish login |
| **LDAP** | User search, bind DN/password, group-to-authority | Wrong password 401; missing group 403 |
| **Reactive** | `SecurityWebFilterChain` and Reactor Context | No lost or leaked `Authentication` across subscriptions |

Never treat "application starts" as a substitute for any security check. A security chain missing `.authorizeHttpRequests(...)` can still compile and boot the server.

## 3. Designing the authorization matrix before writing tests

Suppose an app has three endpoints:

- `GET /api/orders/{id}`: user must hold `SCOPE_orders.read`.
- `POST /api/orders`: must hold `SCOPE_orders.write` and valid CSRF per the example policy.
- `GET /api/admin/audit`: must hold `ROLE_ADMIN`.

There are five identity states:

| Identity fixture | Authentication state | Authorities | Meaning |
| --- | --- | --- | --- |
| Anonymous | No Authentication | — | Must not access protected endpoints |
| Alice | Valid password | `SCOPE_orders.read` | Read-only |
| Bob | Valid password | `SCOPE_orders.read`, `SCOPE_orders.write` | Read and write |
| Charlie | Valid password | `ROLE_AUDITOR` | Authenticated, lacks order scopes |
| Admin | Valid password | `ROLE_ADMIN` | Accesses audit, does not automatically hold order scopes |

URL-level regression matrix:

| Request | Anonymous | Alice | Bob | Charlie | Admin |
| --- | --- | --- | --- | --- | --- |
| `GET /api/orders/o-1` | 401 | 200 | 200 | 403 | 403 |
| `POST /api/orders`, **with CSRF** | 401/403 depending on CSRF processing | 403 | 201 | 403 | 403 |
| `POST /api/orders`, **without CSRF** | 403 under sample config | 403 | 403 | 403 | 403 |
| `GET /api/admin/audit` | 401 | 403 | 403 | 403 | 200 |

**Note on the anonymous POST column:** if the CSRF filter runs before authentication and the request already carries a valid CSRF token, the HTTP entry point handles the unauthenticated state (e.g., 401). Without a CSRF token, the request may stop at **403 due to CSRF** before authentication is checked. To verify anonymous 401 on POST, supply valid CSRF; to verify CSRF itself, omit the token in a separate test.

This matrix is **URL-level only**. If Alice's GET can read Bob's order merely because Alice holds the read scope, the app still lacks **object/tenant-level** checks. Maintain a second matrix for object ownership at the service/repository layer.

The `/api/admin/audit` route is an **app-wide matrix extension**. The mini-app in section 5 intentionally implements only the two orders endpoints, so `anyRequest().denyAll()` denies the audit route; to run the Admin=200 case, add the audit controller and a `hasRole("ADMIN")` rule to your matching production/test config.

## 4. How does real authentication differ from a mock principal?

In Spring Security Test, all common tools are useful, yet none replaces another:

| Tool | Exercises real credential checks? | Best used for |
| --- | --- | --- |
| `@WithMockUser` | **No** | Methods/controllers given a synthetic Authentication |
| `MockMvc.with(user("alice"))` | **No** | HTTP authorization with a synthetic principal |
| `MockMvc.with(jwt())` | **Does NOT check JWT signature** | JWT authorities/claims per fixture |
| `WebTestClient.mutateWith(mockJwt())` | **Does NOT check JWT signature** | Reactive Resource Server authorization |
| `oauth2Login()` / `mockOAuth2Login()` | **Does NOT run authorization code flow** | Post-login controllers |
| `MockMvc.with(httpBasic("alice", "password"))` | **Yes**, when chain uses a real `AuthenticationProvider` | HTTP Basic via `AuthenticationManager` |
| `MockMvc.perform(formLogin().with(csrf()))` | **Yes**, when using real form filter/provider | Form login, handlers, sessions |
| Bearer token **signed with test key** in HTTP header | **Yes**, when real decoder/validator is configured | Signature, issuer, audience, expiry |
| LDAP bind against embedded test server | **Yes** | DN search, bind, password/group mapping |
| OAuth2/OIDC flow with test provider | **Yes** within scope of provider stub | State, redirect, code/token exchange, ID Token |

In this table, "real" means **the authentication pipeline executes** with credentials and infrastructure **controlled by the test**. It never means putting production accounts or secrets into tests. Likewise, an HTTP Basic test with in-memory users verifies the Basic pipeline and password encoder—**it does not verify production LDAP/OIDC**.

## 5. Servlet example: protected controller after migration

Below is a mini-application for hands-on practice. It runs on Java 17+, Spring Boot 3.4+/Spring Security 6.x, and JUnit 5. Independent classes can live in their own Java files; snippets use the shown imports or IDE-resolved imports.

```java
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record OrderInput(String sku) {}
record OrderView(String id, String owner) {}

interface OrderService {
    OrderView find(String id, String requester);
    OrderView create(String sku, String requester);
}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    OrderView find(@PathVariable String id, Authentication auth) {
        return orders.find(id, auth.getName());
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @RequestBody OrderInput input, Authentication auth) {
        OrderView created = orders.create(input.sku(), auth.getName());
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }
}
```

The controller passes the authenticated identity to the service. In production, `OrderService.find` must enforce access checks **on the specific order**; URL scopes alone do not enforce owner/tenant isolation. This example tests the HTTP boundary first before going down to the DB.

### Post-migration SecurityFilterChain

```java
import org.springframework.context.annotation.*;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class MigratedOrderSecurity {

    @Bean
    SecurityFilterChain orderSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(registry -> registry
                .requestMatchers(HttpMethod.GET, "/api/orders/*")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .httpBasic(Customizer.withDefaults())
            .formLogin(AbstractHttpConfigurer::disable)
            // Keep CSRF enabled to test POST in this example.
            .build();
    }
}
```

This configuration allows GET for Alice and Bob, POST for Bob, blocks Charlie, and requires Authentication on protected endpoints. It uses **HTTP Basic** with a 401 challenge; form login is disabled to avoid HTML redirects in the API matrix. If testing form login, use a separate class/config rather than mixing two entry-point expectations in one ambiguous test.

**Migration checkpoints to compare:** `requestMatchers` ordering; method-specific rules; `/api/orders/*` vs `/api/orders/**`; servlet path/context path if present; matchers for endpoints outside this sample. Never change `anyRequest().denyAll()` to `permitAll()` just to make a test pass.

## 6. Real user fixtures for AuthenticationManager

To test credentials over HTTP Basic without external infrastructure, create a **test-only** `UserDetailsService` and `PasswordEncoder`. They are still invoked through Spring Security's `BasicAuthenticationFilter → AuthenticationManager → DaoAuthenticationProvider`.

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.core.userdetails.*;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;

@TestConfiguration(proxyBeanMethods = false)
class TestPasswordIdentity {

    @Bean
    PasswordEncoder testPasswordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    UserDetailsService testUsers(PasswordEncoder encoder) {
        UserDetails alice = User.withUsername("alice")
            .password(encoder.encode("alice-password"))
            .authorities("SCOPE_orders.read")
            .build();

        UserDetails bob = User.withUsername("bob")
            .password(encoder.encode("bob-password"))
            .authorities("SCOPE_orders.read", "SCOPE_orders.write")
            .build();

        UserDetails charlie = User.withUsername("charlie")
            .password(encoder.encode("charlie-password"))
            .authorities("ROLE_AUDITOR")
            .build();

        return new InMemoryUserDetailsManager(alice, bob, charlie);
    }
}
```

This test **does not** use `@WithMockUser` to prove passwords. It uses dedicated test credentials verified by BCrypt in the provider. However, it **does not test production user repositories, LDAP binds, or OIDC providers**: if your real app uses those, add integration tests against the corresponding provider.

To avoid accidentally loading another production `SecurityFilterChain` into the mini-app, an isolated Spring Boot test context can configure:

```java
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Import;

@SpringBootConfiguration
@EnableAutoConfiguration
@Import({MigratedOrderSecurity.class, OrderController.class})
class MigrationMiniApplication {
}
```

For real migrations in an existing Spring Boot codebase, **prefer using the production configuration being upgraded** and swapping only the user store/provider **under a test profile**. The mini-app here illustrates syntax and HTTP flow; testing only a test-copied security config does not prove the production configuration migrated cleanly.

## 7. MockMvc integration: sending username/password for real authentication

In the test class below, `httpBasic(...)` puts an Authorization header on the request. Unlike `user(...)`, it does not pre-build Authentication. The precondition is that the real `SecurityFilterChain` is active and `AuthenticationManager` actually uses the fixture `UserDetailsService`/`PasswordEncoder`.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest(classes = MigrationMiniApplication.class)
@AutoConfigureMockMvc
@Import(TestPasswordIdentity.class)
class RealBasicAuthenticationRegressionTest {

    @Autowired MockMvc mvc;
    @MockitoBean OrderService orders;

    @Test
    void correctPasswordAuthenticatesAliceAndReturnsHerIdentity()
            throws Exception {
        when(orders.find("o-1", "alice"))
            .thenReturn(new OrderView("o-1", "alice"));

        mvc.perform(get("/api/orders/o-1")
                .with(httpBasic("alice", "alice-password")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.owner").value("alice"));

        verify(orders, times(1)).find("o-1", "alice");
        verifyNoMoreInteractions(orders);
    }

    @Test
    void wrongPasswordIsRejectedBeforeBusiness() throws Exception {
        mvc.perform(get("/api/orders/o-1")
                .with(httpBasic("alice", "incorrect")))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orders);
    }

    @Test
    void unknownUserIsRejected() throws Exception {
        mvc.perform(get("/api/orders/o-1")
                .with(httpBasic("unknown", "guess")))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orders);
    }

    @Test
    void anonymousGetIsRejected() throws Exception {
        mvc.perform(get("/api/orders/o-1"))
            .andExpect(status().isUnauthorized());

        verifyNoInteractions(orders);
    }

    @Test
    void authenticatedWithoutReadScopeGets403() throws Exception {
        mvc.perform(get("/api/orders/o-1")
                .with(httpBasic("charlie", "charlie-password")))
            .andExpect(status().isForbidden());

        verifyNoInteractions(orders);
    }
}
```

Illustrative outcomes:

| Scenario | Password checked by provider? | Expectation |
| --- | --- | --- |
| Alice valid password | Yes | 200, owner Alice |
| Alice wrong password | Yes, mismatch | 401, service not called |
| Non-existent user | Lookup attempted, user absent | 401, service not called |
| Anonymous | No credentials | 401, service not called |
| Charlie valid password lacking read scope | Yes, authentication succeeds | 403, service not called |

In this MVC test, `@MockitoBean` mocks the **business service**, not `AuthenticationManager`. Thus the real authentication flow executes while we verify business logic never runs on denied paths. `@MockitoBean` fits Spring Framework 6.2+/Spring Boot 3.4+; older versions should use the corresponding mock-bean API.

## 8. Running the POST matrix: write permission and CSRF are two separate conditions

Add to `RealBasicAuthenticationRegressionTest`:

```java
@Test
void readerWithValidCsrfStillCannotWrite() throws Exception {
    mvc.perform(post("/api/orders")
            .with(httpBasic("alice", "alice-password"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"BOOK-1\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(orders);
}

@Test
void writerWithValidCsrfCanWrite() throws Exception {
    when(orders.create("BOOK-1", "bob"))
        .thenReturn(new OrderView("o-2", "bob"));

    mvc.perform(post("/api/orders")
            .with(httpBasic("bob", "bob-password"))
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"BOOK-1\"}"))
        .andExpect(status().isCreated())
        .andExpect(jsonPath("$.owner").value("bob"));

    verify(orders, times(1)).create("BOOK-1", "bob");
    verifyNoMoreInteractions(orders);
}

@Test
void writerWithoutCsrfGets403BeforeController() throws Exception {
    mvc.perform(post("/api/orders")
            .with(httpBasic("bob", "bob-password"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"BOOK-1\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(orders);
}

@Test
void anonymousPostWithCsrfCannotWrite() throws Exception {
    mvc.perform(post("/api/orders")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"sku\":\"BOOK-1\"}"))
        .andExpect(status().isUnauthorized());

    verifyNoInteractions(orders);
}
```

Never use a single missing-CSRF `403` to conclude role/scope permissions are enforced. **Reader + valid CSRF** must get `403` for lacking `SCOPE_orders.write`. **Writer + valid CSRF** must succeed. **Writer without CSRF** must be blocked by CSRF. These are three distinct conditions; keep all three independent assertions after upgrading.

Stateless APIs accepting only bearer tokens may configure CSRF differently from cookie/session web apps. During upgrades, never toggle CSRF out of habit: preserve the policy matching the application's threat model with transparent tests for that configuration.

## 9. Do not turn "real auth" into mocks after migration

A common anti-pattern when fixing tests for a new version:

```java
// Do NOT use this to prove passwords were verified.
mvc.perform(get("/api/orders/o-1")
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("SCOPE_orders.read"))))
    .andExpect(status().isOk());
```

That snippet remains useful in a **fast suite** checking HTTP authorization. Yet it bypasses password encoders, user lookups, LDAP binds, and login flows. If migration breaks `UserDetailsService` or `AuthenticationProvider`, this test can still pass.

In the **real-auth suite**, replace with:

```java
mvc.perform(get("/api/orders/o-1")
        .with(httpBasic("alice", "alice-password")))
    .andExpect(status().isOk());
```

Keep both **valid password** and **wrong password**. Testing only that valid credentials succeed fails to catch an "allow-all" misconfigured provider. If a post-migration wrong-password test returns 200, that is a critical failure.

Even with real HTTP Basic, note one key limit: an in-memory fixture only tests the Basic pipeline and `DaoAuthenticationProvider`. If production uses LDAP/JDBC/OIDC, include tests running through **that provider**.

## 10. HTTP Basic vs form login and session regressions

A system may use form login instead of HTTP Basic. In that case, "real authentication" should cover:

1. Submitting `POST /login` with test username/password and valid CSRF if CSRF is enabled.
2. Asserting success/failure handlers respond per the **real contract** (usually redirect, or customized 204/401 for APIs).
3. Retaining the HTTP session/cookie issued after login.
4. Sending the next request **without `@WithMockUser`/`user(...)` and without resending passwords**; confirming `SecurityContext` is restored from the session.
5. Logging out/invalidating and reusing the old session: private endpoints must deny access.
6. Signing in Alice and Bob on separate sessions, interleaving requests, and confirming zero identity leakage.

Example with `MockMvc` in a **different configuration with form login enabled**, using real HTTP requests:

```java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

MvcResult result = mvc.perform(post("/login")
        .with(csrf())
        .param("username", "alice")
        .param("password", "alice-password"))
    .andExpect(status().is3xxRedirection())
    .andReturn();

MockHttpSession session =
    (MockHttpSession) result.getRequest().getSession(false);

// Only after obtaining a valid session:
mvc.perform(get("/api/orders/o-1").session(session))
    .andExpect(status().isOk());
```

This snippet is a **skeleton**: it requires a form login filter, a session policy allowing `SecurityContext` persistence, and stubbed service/real data for `o-1`. Do not run it inside section 5's mini-app because that mini-app **disables** form login. A complete test must assert the session is non-null, verify identity/ownership, and include a wrong-password case rather than checking a generic redirect alone.

**Sensitive migration point:** changes to `SecurityContext` saving, filter ordering, session fixation strategy, or logout handlers can let POST login succeed while the next request becomes anonymous. Two-request session tests catch this far better than checking login status alone.

## 11. Real JWTs after upgrade: must pass through signature and validators

With an OAuth2 Resource Server, you cannot prove the decoder works using MockMvc's `.with(jwt())` or WebTestClient's `mockJwt()`. Both supply a synthetic Authentication, skipping bearer-token parsing and verification.

For real JWT integration, you need:

- A test-only RSA/EC key pair or test-only JWKS server.
- JWTs **signed** with the test private key, sent in the `Authorization: Bearer ...` HTTP header.
- A real Spring Security `JwtDecoder` / `ReactiveJwtDecoder` configured with the test public key/JWK.
- Validators for signature, expiry, issuer, and **audience if required by policy**.
- Real claims → authorities converter; testing `scope`/`scp` and the `SCOPE_` prefix.
- A matrix of valid/invalid tokens + allow/deny access.

### Example: creating an RS256 JWT fixture with Nimbus

```java
import java.security.interfaces.RSAPrivateKey;
import java.time.Instant;
import java.util.Date;
import com.nimbusds.jose.*;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jwt.*;

static String signedToken(
        RSAPrivateKey key, String subject, String scope,
        Instant now) throws Exception {
    JWTClaimsSet claims = new JWTClaimsSet.Builder()
        .subject(subject)
        .issuer("https://issuer.example.test")
        .audience("orders-api")
        .issueTime(Date.from(now))
        .expirationTime(Date.from(now.plusSeconds(300)))
        .claim("scope", scope)
        .build();

    SignedJWT jwt = new SignedJWT(
        new JWSHeader(JWSAlgorithm.RS256), claims);
    jwt.sign(new RSASSASigner(key));
    return jwt.serialize();
}
```

In test fixtures, generate an RSA key pair with `KeyPairGenerator` (e.g., 2048-bit) and pass only the **public key** to the decoder. When testing an invalid signature, sign the token with a **different** key pair and send it to the decoder trusting the original public key.

### Example: decoder with issuer and audience validators

```java
import java.security.interfaces.RSAPublicKey;
import org.springframework.security.oauth2.core.*;
import org.springframework.security.oauth2.jwt.*;

static JwtDecoder testDecoder(RSAPublicKey publicKey) {
    NimbusJwtDecoder decoder =
        NimbusJwtDecoder.withPublicKey(publicKey).build();

    OAuth2TokenValidator<Jwt> issuerAndTime =
        JwtValidators.createDefaultWithIssuer(
            "https://issuer.example.test");

    OAuth2TokenValidator<Jwt> audience = jwt ->
        jwt.getAudience().contains("orders-api")
            ? OAuth2TokenValidatorResult.success()
            : OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token", "Invalid audience", null));

    decoder.setJwtValidator(
        new DelegatingOAuth2TokenValidator<>(
            issuerAndTime, audience));
    return decoder;
}
```

When using a JWT resource server, `SecurityFilterChain` must include `.oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))` and a real `JwtDecoder` bean. The test sends the token via:

```java
import org.springframework.http.HttpHeaders;

String bearer = signedToken(
    testPrivateKey, "alice", "orders.read", Instant.now());

mvc.perform(get("/api/orders/o-1")
        .header(HttpHeaders.AUTHORIZATION, "Bearer " + bearer))
    .andExpect(status().isOk());
```

This snippet is **part of a dedicated JWT test**, not runnable under section 5's HTTP Basic mini-app unless Resource Server/`JwtDecoder` is configured. It also needs fixture data/service stubs so HTTP 200 is meaningful.

**JWT regression matrix:**

| Token | Authentication | Authorization | Typical expected result |
| --- | --- | --- | --- |
| Validly signed RS256, valid iss/aud/exp, sufficient scope | Pass | Pass | 200/2xx |
| Token signed with untrusted key | Signature fails | Does not reach controller | 401 |
| Expired token | Expiry validator fails | Does not reach controller | 401 |
| Wrong issuer | Issuer validator fails | Does not reach controller | 401 |
| Wrong audience when audience check enabled | Audience validator fails | Does not reach controller | 401 |
| Valid JWT missing `SCOPE_orders.read` | Pass | Authority fails | 403 |
| Missing bearer token | Unauthenticated | — | 401/entry point per API |
| `alg` rejected by decoder | Fail | — | 401 |

**Caution:** merely setting `issuer-uri` or a public-key decoder does not guarantee audience validation per your contract. If the system requires audience validation, confirm the real validator is wired and verify wrong-audience tests fail with 401. Never test a wrong audience, get 200, and edit the matrix to expect 200.

## 12. LDAP and password migration: test real bind and group mapping

If the app uses LDAP or Active Directory, `@WithMockUser("alice")` only checks permissions after an Authentication already exists. Migration can break:

- LDAP URL / base DN, group search base, user search filter.
- LDAP bind DN, password encoder/manager, handling of locked accounts.
- Group membership → `ROLE_...`; case differences, prefixes, nested groups.
- Filter chain behavior for HTTP Basic or form login when the LDAP server is unavailable.

Use a test LDAP server (UnboundID embedded, OpenLDAP container, or a dedicated test environment) with synthetic users and groups:

| LDAP fixture | Password | Group | Expected |
| --- | --- | --- | --- |
| Alice | Valid | readers | GET read 200, POST write 403 |
| Bob | Valid | writers | POST write 2xx if group is mapped |
| Alice | Wrong | readers | 401 |
| Unknown user | Any | — | 401 |

Integration example via `httpBasic(...)`, **with `AuthenticationProvider` connected to a real test LDAP server**:

```java
mvc.perform(get("/api/ldap-profile")
        .with(httpBasic("alice", "alice-test-password")))
    .andExpect(status().isOk());

mvc.perform(get("/api/ldap-profile")
        .with(httpBasic("alice", "wrong-password")))
    .andExpect(status().isUnauthorized());
```

The endpoint and server in this snippet belong to a **dedicated LDAP integration environment**, not section 5's in-memory Basic mini-app. Add tests confirming LDAP groups map to the exact authorities used by HTTP/method security. If the password is valid yet permissions are insufficient, the result must be **403 after authentication**, not 401.

Never test against production LDAP or real employee accounts. Test servers must use dedicated fixtures, random/loopback ports where possible, and proper entry cleanup.

## 13. OAuth2/OIDC Login: re-test the real flow, not just mock principals

For OAuth2 Client or OIDC Login, migration can break:

- `ClientRegistration`, `registrationId`, redirect URIs, and endpoint discovery.
- `state` / PKCE verifier parameters, callback handling, and token exchange.
- OIDC ID Token: `iss`, `aud`, `nonce`, signature, and expiration.
- UserInfo mapping and `@AuthenticationPrincipal` receiving the right `OAuth2User`/`OidcUser`.
- Authorized-client persistence, refresh tokens, and isolation between Alice and Bob.
- Post-login/logout sessions or account switching.

Keep `oauth2Login()` / `mockOAuth2Login()` / `oidcLogin()` / `mockOidcLogin()` in the fast suite for controllers and identity mapping. Yet the integration suite needs a **test-owned authorization/OIDC server** or a stub exercising full protocol behavior.

Typical OIDC integration test plan:

1. Hit login endpoint → verify redirect to the test provider's authorization endpoint.
2. Track correlation `state` and callback; confirm invalid `state` is rejected.
3. Provider returns a test authorization code → application exchanges it at the token endpoint.
4. Provider issues an ID Token signed with a test key containing valid issuer/audience/nonce/exp → login succeeds.
5. Send follow-up request with the session/cookie from login → principal and claims match.
6. Test ID Token with bad signature/wrong issuer/wrong nonce → **must not** establish a valid login session.
7. Alice and Bob log in on separate sessions → never reuse each other's authorized client or access token.
8. Logout/revoke authorized client → old tokens cannot be reused if prohibited by policy.

This is a **system scenario**, not something a `mockOidcLogin()` snippet can replace. Exact HTTP statuses/redirects depend on login entry points and error handlers; tests must match the baseline contract.

## 14. Request matchers and security chains must be rerun on real URLs

A matcher bug can be worse than a runtime exception. Suppose during migration a developer edits:

```java
// Intent: only POST /api/orders needs write scope.
.requestMatchers(HttpMethod.POST, "/api/orders")
    .hasAuthority("SCOPE_orders.write")
```

but accidentally adds `.anyRequest().permitAll()`, or alters a wildcard so a new sensitive endpoint falls outside the matcher. Bob's happy path stays green; only negative tests catch the weakened policy.

Include tests for:

- **HTTP methods**: GET/POST/PUT/PATCH/DELETE/OPTIONS on the same path do not share permissions automatically.
- **Static paths and path variables**: `/api/orders`, `/api/orders/123`, `/api/orders/123/items`.
- **Trailing slashes and encoding**: behavior depends on MVC/WebFlux path matchers and server normalization.
- **Servlet path/context path**: post-migration apps may mount under a different prefix.
- **Multiple `SecurityFilterChain`s**: `securityMatcher` + `@Order` must align; no "default chain" may silently allow requests.
- **`DispatcherType` FORWARD/ERROR**: check permissions on forward/error dispatches if the app uses them.
- **CORS preflight**: browser `OPTIONS` must not behave like a write request, nor may CORS become an authorization bypass.

Whenever a new URL appears in the target version, add **at least one deny test** before writing the happy path. Default-deny for undeclared routes is normally safer than default-permit in sensitive REST APIs.

## 15. Roles and scopes after migration: avoid wrong grants via prefixes

Spring Security commonly uses:

- `hasRole("ADMIN")` checking `ROLE_ADMIN` under the default role prefix.
- `hasAuthority("ROLE_ADMIN")` checking the exact authority string.
- JWT Resource Server mapping `scope` or `scp` to `SCOPE_...` via the default converter, though apps can supply custom converters.

Reference mapping table:

| Source | Input value | Expected application authority | Rule |
| --- | --- | --- | --- |
| Database role | ADMIN | `ROLE_ADMIN` | `hasRole("ADMIN")` |
| LDAP group | `cn=editors` | `ROLE_EDITORS` | `hasRole("EDITORS")` |
| JWT scope | `orders.read` | `SCOPE_orders.read` | `hasAuthority("SCOPE_orders.read")` |
| Custom JWT claim | `permissions=["ORDER_WRITE"]` | Per application-defined converter | Per custom contract |

**Do not assume `role` or `permissions` claims in a JWT automatically become `GrantedAuthority`** unless the production converter maps them. `.with(jwt().authorities(...))` skips the converter step, so include an integration test with a real bearer token to verify post-migration mapping.

A useful test pair:

1. Real token with `scope=orders.read` → GET allowed, POST 403.
2. Real token with `scope=orders.write` → POST allowed (with CSRF per policy), without implying read scope unless granted.

If migration switches rules from `ROLE_` to `SCOPE_`, update the matrix per reviewed security design—never just edit test strings to pass.

## 16. Object-level authorization and real data after migration

HTTP role/scope matrices only guard **action types**. They do not guarantee **specific record** protection. For instance, Alice holds `SCOPE_orders.read` yet must not view Bob's order.

Design an additional resource-level matrix:

| Identity | Resource | API permission | Expectation | Side effects |
| --- | --- | --- | --- | --- |
| Alice | Alice's order | read | 200 | No data modified |
| Alice | Bob's order | read | 403 **or** 404 per contract | Bob's data not leaked |
| Bob | Bob's order | read | 200 | No data modified |
| Charlie | Alice's order | no read | 403 | Sensitive read logic not invoked |
| Bob | Create Bob's order | write | 201 | Owner is Bob |
| Bob | Tries sending `owner="alice"` in body | write | Ignored/rejected per contract | Never creates cross-owner order |

In an MVC test with a mocked `OrderService`, you only prove the controller passed `auth.getName()`; you cannot prove the repository or query filtered by tenant. Therefore, after migration, run **an integration test with the real service/repository** where Alice's and Bob's data both exist to verify zero cross-reads/cross-writes.

A service returning `404` instead of `403` for a non-owned resource may be an intentional anti-enumeration policy. Lock the contract before comparing against baseline; do not treat 404 as a bug if intentional.

## 17. Negative tests must verify business logic did not execute

After an upgrade, an endpoint might return 403 yet have already invoked the service before denying. That is dangerous for write operations.

In MockMvc with `@MockitoBean OrderService`:

```java
mvc.perform(post("/api/orders")
        .with(httpBasic("alice", "alice-password"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"BOOK-1\"}"))
    .andExpect(status().isForbidden());

verifyNoInteractions(orders);
```

In the success case, verify the collaborator is called exactly once with **the current owner**:

```java
when(orders.create("BOOK-1", "bob"))
    .thenReturn(new OrderView("o-2", "bob"));

mvc.perform(post("/api/orders")
        .with(httpBasic("bob", "bob-password"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"sku\":\"BOOK-1\"}"))
    .andExpect(status().isCreated());

verify(orders, times(1)).create("BOOK-1", "bob");
```

If the app places `@PreAuthorize` on a service, requests reach **the service proxy** before being blocked ahead of the method body. In that case, verify side-effecting collaborators **inside the method** (repositories, message publishers) were not invoked rather than assuming the proxy was never entered. In WebFlux, `StepVerifier` verifies the security error on the publisher and confirms downstream collaborators were never subscribed to or called.

## 18. Reactive migration: check both WebFilter and method security

If migration includes Servlet → WebFlux, tests change tools while **the contract matrix** stays intact:

| Servlet | Reactive | Still must be verified |
| --- | --- | --- |
| `MockMvc` | `WebTestClient` | HTTP responses and principals |
| `SecurityFilterChain` | `SecurityWebFilterChain` | URL rules and authentication entry points |
| `HttpSecurity` | `ServerHttpSecurity` | CSRF, CORS, authorize exchanges |
| `@WithMockUser` / `user()` | `mockUser()` | Simulated principals/authorities |
| `jwt()` | `mockJwt()` | Authorization with synthetic JWT |
| `SecurityContextHolder` | `ReactiveSecurityContextHolder` | Per-subscription context |
| Servlet method security | `@EnableReactiveMethodSecurity` | Proxy and `@PreAuthorize` rules |

Example **mock-context** `WebTestClient` (fast suite):

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

WebTestClient reader = baseClient.mutateWith(
    mockUser("alice").authorities(
        new SimpleGrantedAuthority("SCOPE_orders.read")));

reader.get().uri("/api/orders/o-1")
    .exchange()
    .expectStatus().isOk();
```

This requires `baseClient` bound to a Reactive context containing `SecurityWebFilterChain` with `apply(springSecurity())` applied, plus an endpoint/service fixture returning the response. This sample **does not** verify real LDAP/JWT credentials.

For direct Reactive method security tests:

```java
import static org.springframework.security.core.context
    .ReactiveSecurityContextHolder.withAuthentication;

Authentication alice =
    UsernamePasswordAuthenticationToken.authenticated(
        "alice", null,
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));

StepVerifier.create(
        orderServiceReactive.read("o-1")
            .contextWrite(withAuthentication(alice)))
    .expectNextMatches(order -> order.owner().equals("alice"))
    .verifyComplete();
```

This requires a Reactive service bean proxied by `@EnableReactiveMethodSecurity`, test data, and a compatible publisher. To test real bearer tokens in WebFlux, **do not** use `mockJwt()`; send an HTTP Authorization Bearer header via `WebTestClient` bound to a Resource Server using a real `ReactiveJwtDecoder`.

## 19. Sample full regression matrix by authentication mechanism

A practical table for major migrations can organize checks as follows:

| ID | Mechanism | Input | Expected | Proof path |
| --- | --- | --- | --- | --- |
| BASIC-01 | Basic | Valid username/password | 200 | Real filter + provider |
| BASIC-02 | Basic | Wrong password | 401 | Provider rejects; service not called |
| BASIC-03 | Basic | Non-existent user | 401 | User lookup fails |
| AUTHZ-01 | Scope | Read-only Alice → POST + CSRF | 403 | Authenticated, insufficient permission |
| AUTHZ-02 | Scope | Bob writes → POST + CSRF | 201 | Owner Bob; service called once |
| CSRF-01 | CSRF | Bob writes → POST missing CSRF | 403 | Not confused with missing role |
| URL-01 | Matcher | Undeclared URL | 403/401 per chain | Default deny |
| JWT-01 | JWT | Valid signature / sufficient scope | 2xx | Real decoder + converter |
| JWT-02 | JWT | Bad signature / expired / wrong issuer | 401 | Real validator |
| JWT-03 | JWT | Valid token missing scope | 403 | Real authorization |
| LDAP-01 | LDAP | Valid password, matching group | 2xx | LDAP bind + group search |
| LDAP-02 | LDAP | Wrong password | 401 | LDAP bind fails |
| LDAP-03 | LDAP | Valid password, missing group | 403 | Authentication succeeds, missing role |
| OIDC-01 | OIDC | Valid code + ID token | Login succeeds | Callback/session/claims |
| OIDC-02 | OIDC | Wrong state/nonce/issuer | No valid session created | Negative protocol test |
| SESSION-01 | Session | Logout then reuse old cookie | Access denied | Session persistence/revocation |
| TENANT-01 | Object | Alice requests Bob's order | 403/404 | Real service/repository |
| REACT-01 | Reactive | Alice/Bob across two subscriptions | No principal mixing | Reactor context |
| SIDE-01 | Side effect | Denied POST | No DB/queue writes | Verify or DB assertion |

**Not every app uses all of Basic, LDAP, JWT, and OIDC.** Pick rows matching production mechanisms; maintain at least one **valid-credential** and one **invalid-credential** test for each real mechanism. Authorization branches must cover both allow and deny.

## 20. Organizing test suites in CI before and after migration

Split into at least two tiers:

- **Fast security tests:** MockMvc/WebTestClient with synthetic principals, converter tests, method security, and pure logic. Runs fast on every pull request.
- **Real-auth / infrastructure tests:** HTTP Basic through providers, test-signed JWTs with real decoders, embedded LDAP, OIDC provider stubs, real databases, and sessions. Runs in CI with infrastructure and acts as a **required check** when protecting sensitive flows.

A JUnit 5 example:

```java
import org.junit.jupiter.api.Tag;

@Tag("real-auth")
class RealBasicAuthenticationRegressionTest {
    // Cases from sections 7 and 8.
}

@Tag("infra")
class LdapBindRegressionIT {
    // Runs against embedded LDAP/test server and synthetic credentials.
}
```

Do not just slap tags on classes and assume CI runs them. Gradle `test` or `integrationTest` needs matching filters, or a dedicated `realAuthTest` task if needed. For major version transitions, negative tests for JWT signatures, wrong passwords, group roles, and tenant crossings should be **pre-merge gates**, not skippable nightly tests.

In the pipeline, retain per-task artifacts/reports and print **executed, failed, and skipped** test counts. A job returning exit code 0 after discovering zero tests is not proof of a successful migration. When using Testcontainers/LDAP stubs, missing infrastructure must **explicitly fail** required jobs rather than silently auto-skipping.

## 21. Running baseline and target against equivalent data without sharing state

For a fair comparison between two versions:

1. **Lock the same security contract** and the same principal/authority list.
2. **Provision equivalent synthetic data** in both environments; never use production DB/LDAP as fixtures.
3. **Never share mutable databases/schemas**, session stores, Redis namespaces, or OAuth2 authorized-client repositories between parallel suites.
4. **Use non-production test keys/issuers**; issue JWTs with controlled timestamps (or a test `Clock`) to prevent mid-run expiry flakiness.
5. **Record expected vs actual** per case, covering both HTTP status and side effects.
6. **Classify deltas**: intentional breaking change; config bug; authority-mapping bug; missing test; environment mismatch.
7. **Fix and rerun the entire matrix**, not only the failed test.
8. **Run both individually and as a full suite** to catch leftover state from earlier tests.

Sample comparison table:

| Case | Baseline | First post-migration run | Decision |
| --- | --- | --- | --- |
| JWT wrong issuer | 401 | 200 | **Security regression**, inspect validator |
| Bob lacks write scope | 403 | 403 | PASS, also verify CSRF to confirm exact cause |
| LDAP Alice valid password | 200 | 401 | Connection/bind/search/group bug; investigate |
| Alice reads Bob's order | 404 | 200 | **Data leak**, block release |
| Form login success | 302 | 204 | Accept only if API contract change was approved |

Never "fix" a security regression by relaxing rules or deleting assertions. An application returning fewer errors post-migration is not necessarily healthier—it may simply be allowing too much.

## 22. Quick diagnostics when outcomes diverge from baseline

| Symptom | Common cause | Where to check first |
| --- | --- | --- |
| All credentials return 401 | Provider/decoder not registered, wrong password encoder, bad LDAP URL | `AuthenticationManager`, selected chain, fixtures |
| Wrong password returns 200 | Test uses `@WithMockUser`/`user()` or overly permissive provider | Confirm request carries real credentials and hits real provider |
| User has role yet gets 403 | `ROLE_`/`SCOPE_` prefix, converter, group mapping | `Authentication.getAuthorities()` in test |
| All POSTs return 403 | Missing CSRF token, changed CSRF policy | Check CSRF filter before concluding missing scope |
| Anonymous receives 302 instead of 401 | Form login entry point enabled | Chain/entry point, browser vs API contract |
| Wrong-audience JWT gets 200 | Audience validator not enabled | `JwtDecoder` and `OAuth2TokenValidator` |
| Valid JWT scope still gets 403 | Converter drops scope or wrong prefix | JWT claim mapping |
| Method-security test passes even without `@PreAuthorize` | Bean bypasses proxy or test only asserts success | `@EnableMethodSecurity`, negative test |
| Bob reads Alice's order | Missing owner/tenant predicate or bad cache key | Service/repository and auth principal |
| Follow-up request after login becomes anonymous | Session/security context not saved/restored | Session policy, `SecurityContextRepository` |
| Isolated test passes, full suite fails | Leftover DB/LDAP data, mocks, tokens/sessions | Isolation, fixtures, and cleanup |
| CI green yet no JWT/LDAP tests ran | Tag/source set/task filtered or skipped | Gradle discovery/reports/executed counts |

Avoid "fixing" errors by raising timeouts or adding infinite retries when the true root cause is a wrong key, wrong issuer, filter order, stale data, or widened permissions. Confirm every fix with the corresponding **negative test**.

## 23. Hands-on exercise: migrating without losing authentication or authorization

Suppose you upgrade a document-management API from an older Spring Security version to a newer one. The application uses HTTP Basic for internal APIs, JWT for external APIs, PostgreSQL for document storage, and a WebFlux reporting endpoint.

Execute these steps:

1. Capture the baseline for `GET /api/documents/{id}`, `POST /api/documents`, and an admin endpoint across anonymous, reader, writer, and admin; record 401/403/2xx and side effects.
2. Migrate configuration to `SecurityFilterChain` and `authorizeHttpRequests` for the target version; keep method/path rules unchanged without explicit approval.
3. Write **real HTTP Basic** tests: valid credentials 200/201, wrong password 401, non-existent user 401, authenticated missing scope 403.
4. Separate POSTs with and without CSRF; ensure insufficient-permission 403s are not masked by CSRF 403s.
5. Write a JWT integration test: valid test-signed token accepted, bad signature/expired/wrong issuer/wrong audience return 401, valid token missing scope returns 403.
6. Test real claims → authorities mapping through the converter post-migration; do not substitute `jwt().authorities(...)`.
7. Seed two documents owned by Alice and Bob in a test DB; verify Alice cannot read Bob's document and Bob cannot write under Alice's ownership.
8. Test a `@PreAuthorize`-guarded method; confirm repositories/message publishers **are never called** when unauthorized.
9. For the WebFlux endpoint, use `WebTestClient` for HTTP and `StepVerifier + contextWrite` for Reactive method security; confirm contexts across two subscriptions never bleed into each other.
10. If production uses LDAP/OIDC, add real bind/callback tests using an isolated test server rather than relying solely on `@WithMockUser` or `mockOidcLogin()`.
11. Rerun the exact same matrix pre- and post-migration with equivalent fixtures; build a delta table and classify every difference.
12. Wire both fast tests and real-auth tests into CI gates; confirm zero tests are skipped or missed by discovery.

**Completion criteria:** distinguish "mocked Authentication" from "verified credentials," build HTTP and object-level authorization matrices, verify 401/403/CSRF for the right reasons, prove business logic never executes when denied, detect broken decoder/group/authority mappings post-upgrade, and never accept security regressions just to turn tests green.

### References

- [Spring Security — Migration](https://docs.spring.io/spring-security/reference/migration/index.html): version upgrade guides and breaking-change notes.
- [Spring Security — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): filter chains, authentication, and exception translation.
- [Spring Security — Servlet Testing with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): Spring Security integration and request post-processors.
- [Spring Security — OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): JWT decoders, validation, and authority mapping.
- [Spring Security — LDAP Authentication](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/ldap.html): bind, user search, and group authorities.
- [Spring Security — Reactive Testing](https://docs.spring.io/spring-security/reference/reactive/test/index.html): WebTestClient and mock security.
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html): `@EnableMethodSecurity` and `@PreAuthorize`.
- [Spring Framework — TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html): context lifecycle and integration test isolation.
