# Checking Built-In Helpers Before Simulating a Specialized Mechanism

> **Chapter:** Specialized Mechanisms  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Goal:** Before manually constructing a `SecurityContext`, mocking filters, writing custom test annotations, or simulating a specialized authentication mechanism, review the built-in helpers in `spring-security-test`. This lesson distinguishes Servlet/`MockMvc` from Reactive/`WebTestClient`, user/JWT/OAuth2/OIDC states, CSRF, and the boundaries that helpers **do not** verify. Learners build an allowed/denied test matrix and decide accurately when to test real converters, providers, filters, token endpoints, or protocols.

## 1. The Problem: Over-Mocking Can Bypass the Exact Mechanism Under Test

Suppose an API protects `GET /api/reports/quarterly`. The real application accepts a Bearer JWT, verifies the signature via JWKS, reads the `scope` claim, maps it to authority `SCOPE_reports:read`, and decides access. A test writes:

```java
@Test
@WithMockUser(roles = "ADMIN")
void reportIsAccessible() throws Exception {
    mvc.perform(get("/api/reports/quarterly"))
        .andExpect(status().isOk());
}
```

The test may pass, yet tells you nothing about whether the JWT decoder worked, whether `scope` mapped properly to authorities, whether expired tokens are rejected, or whether the API accidentally allowed `ADMIN` instead of the defined scope.

Writing a fake filter that sets `SecurityContextHolder.getContext().setAuthentication(...)` can likewise cause tests to skip the real Bearer token filter. In such cases, **the more you simulate, the less evidence you get about the real authentication mechanism**.

Design principles:

1. Identify **the contract to prove**: controller handling a principal, HTTP authorization, authentication filter, token validation, login protocol, or data access.
2. Find the **built-in helper** matching the mechanism and Servlet/Reactive platform.
3. Keep **real components** at the boundary under test; mock only what lies outside that boundary.
4. Whenever a helper pre-populates authentication, state explicitly that it **does not test how authentication was created**.
5. Create new specialized helpers or mocks only when built-in tools cannot represent the contract; add real protocol tests when needed.

### 1.1. Decision Flow

```mermaid
flowchart TD
    A["Need to test a security mechanism"] --> B{"Primary goal?"}
    B -->|Authorization with existing user| C["Use user/authentication helper"]
    B -->|Authorization with existing JWT/OAuth2/OIDC| D["Use principal-matched helper"]
    B -->|Filter validating credentials/tokens| E["Send real HTTP request in test"]
    B -->|Specialized protocol| F["Mock server/fixture at protocol boundary"]
    C --> G["Keep real security chain and authorization"]
    D --> G
    E --> H["Keep real converter/provider/decoder/filter"]
    F --> H
    G --> I["Allowed, denied, anonymous, side-effect cases"]
    H --> I
    I --> J["Assess gaps before writing custom helpers"]
```

## 2. Catalog of Core Helpers on Servlet and Reactive

Many helpers in Spring Security Test share similar names yet have different APIs because they hook into **two distinct HTTP stacks**.

| Purpose | Servlet / MockMvc | Reactive / WebTestClient | Nature of simulation |
| --- | --- | --- | --- |
| Enable Spring Security integration on test client | `SecurityMockMvcConfigurers.springSecurity()` | `SecurityMockServerConfigurers.springSecurity()` | Connects test client to the security chain |
| Authenticated user | `user("alice")` | `mockUser("alice")` | Installs an already-authenticated principal/authorities |
| Custom Authentication | `authentication(authentication)` | `mockAuthentication(authentication)` | Installs a pre-built `Authentication` |
| Anonymous | `anonymous()` or `@WithAnonymousUser` | `@WithAnonymousUser` or request without mock identity | No authenticated user |
| TestContext annotations | `@WithMockUser`, `@WithUserDetails`, `@WithSecurityContext` | `@WithMockUser`, `@WithSecurityContext` when Reactor Context integration is active | Populates SecurityContext for the test |
| JWT resource server | `jwt()` | `mockJwt()` | Mocked JWT principal/authorities; does not decode Bearer header |
| Opaque bearer token | `opaqueToken()` | `mockOpaqueToken()` | Principal from simulated introspection |
| OAuth2 Login | `oauth2Login()` | `mockOAuth2Login()` | Post-login OAuth2 principal |
| OIDC Login | `oidcLogin()` | `mockOidcLogin()` | Post-login OIDC principal |
| Existing OAuth2 authorized client | `oauth2Client()` | `mockOAuth2Client()` in supported versions | Prepares authorized client; does not fetch tokens itself |
| Valid CSRF | `csrf()` | `csrf()` | Satisfies CSRF checks on test requests |
| Real HTTP Basic over request | `httpBasic("alice", "password")` | HTTP Authorization Basic header on WebTestClient | Sends credentials into filter; does not pre-authenticate |
| Real form login over request | `formLogin()` or matching POST form | POST login form with WebTestClient | Runs filter/manager when configured |

Helper names and overloads can vary across Spring Security versions. When adding a helper to a project, verify the exact `spring-security-test` artifact and version in use, especially for less common mechanisms. **Never invent helper names** by guessing analogies from Servlet.

### 2.1. Two Groups of Helpers Not to Confuse

**Group 1 — pre-populating an existing authentication state:** `user()`, `jwt()`, `opaqueToken()`, `oauth2Login()`, `oidcLogin()`, and their Reactive counterparts. They suit testing controller/method security **after authentication**. They never prove passwords, signatures, introspection, or callbacks.

**Group 2 — constructing protocol-faithful HTTP requests:** `httpBasic()`, POST form login, Bearer headers holding real tokens, session cookies, API key headers, or certificates over TLS connections. This group can traverse real filters/decoders/providers, though coverage still depends on how test servers, credential stores, keys, and endpoints are wired.

For instance, `with(httpBasic("alice", "wrong"))` **sends invalid credentials**; it does not make Alice authenticated. Conversely, `with(user("alice"))` **installs an Authentication directly**; it does not check passwords.

## 3. Baseline Setup: Helpers Matter Only When the Security Chain Is Active

### 3.1. Servlet: MockMvc Integrated with Spring Security

Example with Spring Boot and the real filter chain:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class ReportHttpSecurityIT {

    @Autowired MockMvc mvc;

    @Test
    void anonymousCannotReadReport() throws Exception {
        mvc.perform(get("/api/reports/quarterly"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void viewerCannotReadAdminReport() throws Exception {
        mvc.perform(get("/api/reports/admin")
                .with(user("alice").roles("VIEWER")))
            .andExpect(status().isForbidden());
    }
}
```

Both statuses assume a configuration whose HTTP entry point returns `401` for anonymous requests and where `/api/reports/admin` requires a higher role than VIEWER. If the app redirects anonymous users to form/OAuth2 login, expect `302` instead of `401`. Never hardcode expected statuses without checking the security configuration.

If configuring MockMvc manually without Boot:

```java
MockMvc mvc = MockMvcBuilders
    .webAppContextSetup(webApplicationContext)
    .apply(SecurityMockMvcConfigurers.springSecurity())
    .build();
```

When using `MockMvcBuilders.standaloneSetup(controller)` and attaching only mocked principals, you **do not automatically get the production SecurityFilterChain**. That may be a valid controller unit test, yet it proves nothing about HTTP access control.

### 3.2. Reactive: WebTestClient and the WebFilter Chain

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();
```

This client binds to the WebFlux application context with the corresponding security filters. Request-scoped identity test:

```java
client.mutateWith(
        SecurityMockServerConfigurers.mockUser("alice")
            .roles("VIEWER"))
    .get()
    .uri("/api/reports/admin")
    .exchange()
    .expectStatus().isForbidden();
```

`@WithMockUser` also works within Reactive Spring TestContext, provided Reactor Context support is active. A `SecurityContextHolder` on the JUnit thread does not automatically become the principal for every `Mono/Flux`, and `WebTestClient.bindToServer()` sending HTTP over the network never carries test annotations to the server.

## 4. Comparing `user()`, `@WithMockUser`, and `authentication()` Before Creating a Custom `SecurityContext`

When a service depends solely on username and authorities, use the simplest helper:

```java
mvc.perform(get("/api/reports/quarterly")
        .with(user("alice")
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports:read"))))
    .andExpect(status().isOk());
```

If multiple tests share an identity, `@WithMockUser` cuts repetition:

```java
@Test
@WithMockUser(
    username = "alice",
    authorities = "SCOPE_reports:read")
void userWithScopeCanRead() throws Exception {
    mvc.perform(get("/api/reports/quarterly"))
        .andExpect(status().isOk());
}
```

For specialized principals, you can supply `Authentication` directly:

```java
Authentication auth = new UsernamePasswordAuthenticationToken(
    new InternalPrincipal("agent-17", "tenant-a"),
    "N/A",
    List.of(new SimpleGrantedAuthority("ROLE_INTERNAL")));

mvc.perform(get("/internal/reports/summary")
        .with(authentication(auth)))
    .andExpect(status().isOk());
```

In this example, `InternalPrincipal` is an application-specific type, which can be declared as:

```java
public record InternalPrincipal(
    String agentId,
    String tenantId
) {}
```

This snippet is valid only when `/internal/reports/summary` exists and `SecurityFilterChain` accepts `ROLE_INTERNAL`. It does not verify how the app authenticates agents. If production requires an `ApiKeyAuthenticationToken` carrying extra metadata or custom `isAuthenticated` semantics, construct **that exact token type** in tests when testing code that inspects that token.

### 4.1. Checking Exact Role vs. Authority Strings

```java
@WithMockUser(roles = "REPORTER")
// Creates authority ROLE_REPORTER.

@WithMockUser(authorities = "SCOPE_reports:read")
// Creates authority SCOPE_reports:read.
```

`hasRole("REPORTER")` checks with the default role prefix; `hasAuthority("SCOPE_reports:read")` checks the exact authority string. If tests use `roles = "ADMIN"` for every happy path, they may not represent runtime identities using real scopes/permissions.

**Choice:** If the goal is HTTP authorization with an existing user, use `user()`, `@WithMockUser`, or `mockUser()`. If the goal is how HTTP Basic, API keys, or JWTs produce the user, send real protocol requests through active authentication filters/providers.

## 5. JWT: Use `jwt()`/`mockJwt()` for Authorization Tests, Not Signature Checks

For a Resource Server protecting `GET /api/reports/quarterly` with `SCOPE_reports:read`, MockMvc can construct the token/principal:

```java
@Test
void jwtPrincipalWithReadScopeCanAccess() throws Exception {
    mvc.perform(get("/api/reports/quarterly")
            .with(jwt()
                .jwt(token -> token
                    .subject("alice")
                    .claim("scope", "reports:read")
                    .claim("tenant_id", "tenant-a"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_reports:read"))))
        .andExpect(status().isOk());
}
```

Testing insufficient permissions:

```java
@Test
void authenticatedJwtWithoutReadScopeIsForbidden()
        throws Exception {
    mvc.perform(get("/api/reports/quarterly")
            .with(jwt()
                .jwt(token -> token.subject("alice"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_profile"))))
        .andExpect(status().isForbidden());
}
```

These are two **authorization tests using a pre-built `JwtAuthenticationToken`**. Calling `.authorities(...)` assigns authorities directly and does not prove the app's `JwtGrantedAuthoritiesConverter` parses the `scope` claim properly. Nor does it invoke `JwtDecoder` or verify JWS signatures, `kid`, `iss`, `aud`, or `exp`.

### 5.1. When You Must Test the Real Converter

Build a `Jwt` with the right claims and invoke the **real converter**:

```java
Jwt jwt = Jwt.withTokenValue("fixture-only")
    .header("alg", "RS256")
    .subject("alice")
    .claim("scope", "reports:read reports:write")
    .build();

Collection<GrantedAuthority> authorities =
    jwtGrantedAuthoritiesConverter.convert(jwt);

assertTrue(authorities.stream()
    .map(GrantedAuthority::getAuthority)
    .anyMatch("SCOPE_reports:read"::equals));
```

`jwtGrantedAuthoritiesConverter` must be the exact converter used in your application or the specific converter chain component under test; never instantiate a different converter and conclude production configuration works. This test does not verify signatures.

### 5.2. When You Must Test Decoder and Validation

Send an `Authorization: Bearer <signed-test-jwt>` header to the HTTP endpoint with the real `SecurityFilterChain`; configure `JwtDecoder` or `ReactiveJwtDecoder` against a local public JWKS or fixture key:

- Valid signature, issuer/audience/timestamps → authentication succeeds; authorization runs next.
- Bad signature or unknown `kid` → `401`.
- Expired token, before `nbf`, or invalid issuer/audience per validator → `401`.
- Valid token lacking authority → `403`.

To verify real validation, **never substitute `jwt()` or `mockJwt()` for a real Bearer token**. If the app has not configured an audience validator, do not assume Spring Security validates audience automatically; tests must exercise your active validators.

### 5.3. Reactive Equivalent

```java
client.mutateWith(
        SecurityMockServerConfigurers.mockJwt()
            .jwt(token -> token
                .subject("alice")
                .claim("tenant_id", "tenant-a"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_reports:read")))
    .get()
    .uri("/api/reports/quarterly")
    .exchange()
    .expectStatus().isOk();
```

When testing Reactor Context, verify the controller reads principal/authorities from the reactive pipeline properly; never rely on ThreadLocal `SecurityContextHolder` inside an asynchronous `Mono`.

## 6. Opaque Tokens: Built-In Helper or Real Introspection?

A Resource Server can accept **opaque bearer tokens**. It must call an introspection endpoint or an `OpaqueTokenIntrospector` to learn whether the token is active, its subject, and its authorities. On MockMvc:

```java
@Test
void opaquePrincipalCanReadReport() throws Exception {
    mvc.perform(get("/api/reports/quarterly")
            .with(opaqueToken()
                .attributes(attributes -> {
                    attributes.put("sub", "alice");
                    attributes.put("scope", "reports:read");
                })
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_reports:read"))))
        .andExpect(status().isOk());
}
```

WebFlux uses `SecurityMockServerConfigurers.mockOpaqueToken()` to simulate the principal and authorities. These tests work well when the controller reads attributes from an already-introspected opaque-token principal.

However, they **do not send tokens to an introspection endpoint** and cannot catch tokens marked `active=false`. When you need to test authentication:

1. Keep the real Bearer filter and `OpaqueTokenIntrospector` or reactive introspector.
2. Run a local introspection endpoint returning JSON `{"active":true,"sub":"alice","scope":"reports:read"}`.
3. Send the Bearer token in real test HTTP requests.
4. For `active=false` or introspection errors, assert `401`; for active tokens lacking scope, assert `403`.
5. Test client authentication, timeout/caching policies, and ensure raw tokens are never logged.

Never mock `OpaqueTokenIntrospector.introspect(...)` and claim the HTTP introspection protocol was verified. Mocking the introspector fits only tests of components **downstream** of introspection.

## 7. OAuth2/OIDC Login: Principal Helpers Differ from Callbacks

On Servlet:

```java
@Test
void loggedInOidcUserCanAccessOwnProfile()
        throws Exception {
    mvc.perform(get("/api/profile")
            .with(oidcLogin()
                .authorities(new SimpleGrantedAuthority(
                    "ROLE_MEMBER"))))
        .andExpect(status().isOk());
}
```

On WebFlux:

```java
client.mutateWith(
        SecurityMockServerConfigurers.mockOidcLogin()
            .authorities(new SimpleGrantedAuthority(
                "ROLE_MEMBER")))
    .get()
    .uri("/api/profile")
    .exchange()
    .expectStatus().isOk();
```

`oauth2Login()`/`mockOAuth2Login()` prepare an OAuth2 principal; `oidcLogin()`/`mockOidcLogin()` prepare an OIDC principal with matching structure. This is the proper way to test controllers using `@AuthenticationPrincipal OAuth2User` or `OidcUser` **after login**.

**Limitation:** These tests do not execute authorization endpoint redirects, verify `state`, PKCE, `code` callbacks, token endpoints, UserInfo endpoints, or ID Token signatures/nonces. Never conclude "OIDC Login is secure" solely because a helper builds an OIDC principal.

### 7.1. Principals with Issuer, Subject, and Internal Accounts

For apps mapping OIDC accounts, the linkage key should be the `issuer + subject` pair. Never treat display email as a permanently immutable identifier. If a controller expects a custom `AppOidcPrincipal` carrying `localUserId` and internal authorities, do not assume the helper produces that class:

```java
OidcIdToken idToken = new OidcIdToken(
    "fixture-id-token",
    Instant.now().minusSeconds(10),
    Instant.now().plusSeconds(600),
    Map.of(
        "iss", "https://idp.example.test",
        "sub", "subject-17",
        "aud", List.of("portal-client")));

OidcUser user = new DefaultOidcUser(
    List.of(new SimpleGrantedAuthority("ROLE_MEMBER")),
    idToken);

mvc.perform(get("/api/profile")
        .with(oidcLogin().oidcUser(user)))
    .andExpect(status().isOk());
```

This is a **post-authentication** fixture, not a signed ID Token. When code requires a custom principal, construct that exact class/contract in tests and write dedicated tests for the app's mapping service. Never use default `@WithMockUser` if the controller casts the principal to `OidcUser`.

### 7.2. When You Must Test Real Callbacks

Run a local mock IdP exposing authorization, token, JWKS, and UserInfo endpoints; retain the session, extract `state` from the redirect, and submit the corresponding callback. For OIDC, issue an ID Token signed with a test key and verify issuer/audience/nonce per configuration. Only then does the test observe the real OAuth2/OIDC protocol.

If a test only checks which role protects `GET /api/profile`, a full callback flow is overkill; `oidcLogin()` plus separate mapper unit tests are leaner while keeping boundaries explicit.

## 8. OAuth2 Client: A Mocked Authorized Client Does Not Test Token Acquisition

An app may handle a user request while acting as an **OAuth2 client** calling an external service. `oauth2Client()` or its Reactive counterpart prepares an existing `OAuth2AuthorizedClient` to test code consuming that registration/token. It does not prove:

- The token endpoint receives the right `grant_type=client_credentials` or `refresh_token`.
- The client authenticates properly via Basic, post, or private-key JWT.
- Access tokens are keyed properly by `registrationId + principalName`.
- Expired access tokens refresh accurately per provider/clock skew.
- Resource API `401 invalid_token` or `403 insufficient_scope` responses are handled properly.

When token acquisition/refresh is the goal, keep the real `OAuth2AuthorizedClientManager` or `ReactiveOAuth2AuthorizedClientManager` and provider; stub the token endpoint and downstream API over local HTTP. Verify HTTP method, path, body, response, request count, authorized-client store, and error handling.

Do not confuse `@WithMockUser(username="alice")` or `mockOAuth2Login()` with obtaining an access token for an outbound client. Those are two separate architectural roles.

## 9. CSRF, HTTP Basic, and Form Login: Compare Before Mocking Login

User/JWT/OIDC helpers skip the authentication step. When you need to test **credential validation**, send HTTP requests and keep real filters/providers active.

### 9.1. HTTP Basic Sends Credentials Rather Than Pre-Setting a User

```java
@Test
void invalidBasicPasswordMustBeRejected() throws Exception {
    mvc.perform(get("/api/reports/quarterly")
            .with(httpBasic("alice", "wrong-password")))
        .andExpect(status().isUnauthorized());
}
```

This snippet assumes `httpBasic` is enabled, a real user store/password encoder (or compatible fixture) exists, and `alice` does not have password `wrong-password`. It verifies the configured authentication provider/filter, unlike `with(user("alice"))`.

Form login also requires the right HTTP method, content type, parameters, and CSRF policy:

```java
mvc.perform(post("/login")
        .with(csrf())
        .param("username", "alice")
        .param("password", "test-password"))
    .andExpect(status().is3xxRedirection());
```

This is a fragment for an app with standard form login; redirect target and status depend on the success handler. A `302` response alone does not prove Alice's session was saved properly; inspect the cookie/session and subsequent requests. `formLogin()` is a convenient builder helper when the version and login URL align.

### 9.2. CSRF Must Be Tested Separately from Roles

For protected POSTs in session-based applications:

```java
@Test
@WithMockUser(roles = "EDITOR")
void missingCsrfIsForbidden() throws Exception {
    mvc.perform(post("/api/reports")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"name\":\"quarterly\"}"))
        .andExpect(status().isForbidden());
}

@Test
@WithMockUser(roles = "EDITOR")
void editorWithCsrfCanCreate() throws Exception {
    mvc.perform(post("/api/reports")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"name\":\"quarterly\"}"))
        .andExpect(status().isCreated());
}
```

The happy path assumes the controller returns `201 Created` and dependencies are stubbed. When testing **missing role**, you must include `csrf()` so a CSRF `403` does not mask the authorization failure:

```java
@Test
@WithMockUser(roles = "VIEWER")
void viewerWithValidCsrfIsStillForbidden()
        throws Exception {
    mvc.perform(post("/api/reports")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"name\":\"quarterly\"}"))
        .andExpect(status().isForbidden());
}
```

On WebFlux, use `client.mutateWith(SecurityMockServerConfigurers.csrf())` for POST requests in context-bound tests. `csrf()` creates neither a principal nor permissions, and does not test the browser's real CSRF cookie/header round-trip. If an app accepts only header Bearer tokens without ambient cookie credentials, CSRF policy may differ; align tests with the real chain rather than forcing every API to enable/disable CSRF identically.

## 10. When No Built-In Helper Exists for a Specialized Mechanism: Pick the Simulation Level

Not every mechanism has a built-in helper across every Spring Security version—for instance, custom API keys, HMAC-signed requests, mTLS client certificates, SAML2 SSO, WebAuthn/passkeys, or pre-authentication headers from a trusted reverse proxy. Never guess that `mockMyMechanism()` exists.

| Mechanism | When testing post-auth permissions only | When testing the real mechanism |
| --- | --- | --- |
| Custom API key | `authentication(customAuth)` or custom `@WithSecurityContext` | Send API key header; keep real filter/converter/verifier |
| HMAC-signed request | Pre-built principal/authorities | Send body, timestamp, nonce, and signature; test canonicalization/replay |
| mTLS / X.509 | Matching Authentication or request fixture per test infra support | Perform real TLS handshake with test cert, truststore, and client-auth |
| SAML2 | App's post-login principal/authentication, or helper if version supports | Test-key-signed SAML response, ACS endpoint, issuer/audience/InResponseTo checks |
| Pre-auth from reverse proxy | Custom Authentication with matching principal | Verify trust boundary: only trusted proxies may supply headers |
| Opaque token | `opaqueToken()` / `mockOpaqueToken()` | Bearer header + real introspection client/endpoint |
| Custom JWT claims/tenant | `jwt()` / `mockJwt()` with right claim types | Real converter/decoder and DB membership policy |

### 10.1. API Key Case: Test the Filter via HTTP Headers

Suppose the app has a real `ApiKeyFilter` reading `X-API-Key`, calling `ApiKeyVerifier`, and populating the security context when valid. To test the filter, **do not** use `@WithMockUser` as the primary path:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class InternalKeySecurityIT {

    @Autowired MockMvc mvc;
    @MockitoBean ApiKeyVerifier verifier;

    @Test
    void validApiKeyGivesAccess() throws Exception {
        when(verifier.verify("key-test-valid"))
            .thenReturn(Optional.of(
                new InternalIdentity("agent-17", "ROLE_INTERNAL")));

        mvc.perform(get("/internal/reports/summary")
                .header("X-API-Key", "key-test-valid"))
            .andExpect(status().isOk());

        verify(verifier).verify("key-test-valid");
    }

    @Test
    void invalidApiKeyIsRejected() throws Exception {
        when(verifier.verify("key-test-invalid"))
            .thenReturn(Optional.empty());

        mvc.perform(get("/internal/reports/summary")
                .header("X-API-Key", "key-test-invalid"))
            .andExpect(status().isUnauthorized());
    }
}
```

This example is an **application-dependent test skeleton**: `ApiKeyVerifier`, `InternalIdentity`, `ApiKeyFilter`, and the endpoint must be defined, with the filter registered in `SecurityFilterChain` returning `401` on bad keys. The fixture mocks only the verifier, never the filter under test.

If the goal is verifying secret hashing/comparison inside the verifier, do not mock the verifier in that test. Use a real test key store and cover revoked, expired, rotated, under-scoped, and cross-tenant keys. Never print API keys in assertion failures or CI output.

### 10.2. HMAC Case: Do Not Check Only Header Presence

For requests carrying an `X-Signature` header, a pre-built mock Authentication proves nothing about body-tampering or replay protection. Add negative cases:

- Valid signature over body A → allowed.
- Same signature over body B → rejected.
- Timestamp outside window → rejected.
- Reused nonce → rejected per replay policy.
- Wrong signature algorithm or encoding → rejected.
- Missing header or revoked key → rejected.

HMAC calculation must use fixed test keys, never production secrets. When the verifier reads the raw request body, tests must verify byte-level canonicalization and encoding; two Jackson DTOs with equal values do not guarantee identical signed bytes.

### 10.3. mTLS Case: A Request Attribute Is Not a TLS Handshake

A Servlet test can place a certificate in a request attribute or supply an X.509 `Authentication` to verify logic **after the certificate is accepted**. Yet that does not test the TLS handshake, client certificate trust chain, hostname, expiry, key usage, or whether a reverse proxy preserves the trust boundary.

If the requirement is "only clients holding a certificate issued by the test CA may connect," test an HTTPS server with a real truststore/client-auth and valid, expired, and untrusted test certificates. Never treat a client-supplied `X-Client-Cert` header as proof of mTLS.

### 10.4. SAML2 or WebAuthn Cases

These are multi-step protocols with strict binding constraints. Check whether your Spring Security Test version provides specialized helpers; if not, choose between a custom Authentication fixture for **post-login** authorization tests and a controlled local integration test running real responses/protocols.

For SAML2, verify signatures, issuer, audience, `InResponseTo`, ACS URL, and timestamps. For WebAuthn/passkeys, verify challenge, RP ID, origin, signature, counter/policy, and browser ceremony. Never construct a principal manually and claim the protocol was verified.

## 11. Custom `@WithSecurityContext`: When It Makes Sense and How to Avoid Contract Mismatch

When many tests need a runtime-accurate custom principal, rather than copy-pasting Authentication construction, define a custom annotation via `@WithSecurityContext`:

```java
@Retention(RetentionPolicy.RUNTIME)
@Target({ ElementType.METHOD, ElementType.TYPE })
@WithSecurityContext(factory = WithInternalActorFactory.class)
public @interface WithInternalActor {
    String id() default "agent-17";
    String tenant() default "tenant-a";
}
```

Factory:

```java
public final class WithInternalActorFactory
        implements WithSecurityContextFactory<WithInternalActor> {

    @Override
    public SecurityContext createSecurityContext(
            WithInternalActor annotation) {
        InternalPrincipal principal = new InternalPrincipal(
            annotation.id(), annotation.tenant());

        Authentication authentication =
            new UsernamePasswordAuthenticationToken(
                principal,
                "N/A",
                List.of(new SimpleGrantedAuthority(
                    "ROLE_INTERNAL")));

        SecurityContext context =
            SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

Usage:

```java
@Test
@WithInternalActor(id = "agent-42", tenant = "tenant-b")
void internalActorCanReadOwnTenant() throws Exception {
    mvc.perform(get("/internal/reports/summary"))
        .andExpect(status().isOk());
}
```

Here `@WithInternalActor` is a **post-authentication** test helper, not an API-key/mTLS authentication filter. It requires the Spring TestContext / Spring Security Test listener. For Reactive services, integrate with Reactor Context; for network-bound `WebTestClient`, annotations do not propagate to a remote server.

Because this example builds a `UsernamePasswordAuthenticationToken` whose principal is `InternalPrincipal`, it fits only if app code reads that exact type without demanding a custom `Authentication` subclass. If runtime uses an `ApiKeyAuthenticationToken` with key IDs or custom scopes, the factory must reflect that exact runtime contract to avoid false-green tests.

### 11.1. Never Have the Factory Return a Shared Global Context

Avoid storing a mutable `SecurityContext` in a static field and returning it to every test; if Test A mutates authorities or identity, Test B can accidentally share the mutated object. Always allocate a fresh context via `SecurityContextHolder.createEmptyContext()` and let Spring TestContext manage lifecycle and cleanup.

When you need real user profiles from `UserDetailsService`, consider `@WithUserDetails` in Servlet tests. However, WebFlux typically uses `ReactiveUserDetailsService`: `@WithUserDetails` does not automatically switch to reactive lookup. When testing real user lookup, send credentials through the filter/reactive authentication manager and keep the real service type.

## 12. Minimal Test Matrix Without Masking 401 Behind 403

Consider `GET /api/reports/quarterly` requiring `SCOPE_reports:read` and `POST /api/reports` requiring `ROLE_EDITOR` with CSRF when session-based.

| Identity / credential | Permission | CSRF if POST | Expected | Component proved |
| --- | --- | --- | --- | --- |
| No identity | — | Irrelevant for GET | `401` or redirect | Authentication entry point |
| Mocked authenticated principal | Missing scope | GET needs none | `403` | Authorization matcher |
| Mocked authenticated principal | Matching scope | GET needs none | `200` | Authorization / controller |
| Bearer JWT invalid signature, real decoder | Claimed scope ignored | GET | `401` | JWT validation |
| Bearer JWT valid signature | Missing scope | GET | `403` | Validation + authorization |
| Session user `ROLE_EDITOR` | Has role | Missing CSRF | `403` | CsrfFilter / WebFilter |
| Session user `ROLE_VIEWER` | Missing role | Valid CSRF | `403` | POST authorization |
| Session user `ROLE_EDITOR` | Has role | Valid CSRF | `2xx` | HTTP policy + business logic |
| Invalid API key, real filter | Unauthenticated | GET | `401` | API-key verifier / filter |
| Valid API key, missing role | Missing | GET | `403` | Authentication + authorization |
| Mocked OIDC principal | Sufficient role | GET | `200` | Principal / authorization, not callback |
| Inactive opaque token, real introspection | — | GET | `401` | Introspection |

Exact statuses depend on your entry point and application contract; OAuth2 Login may redirect, while stateless APIs usually return 401. More important than the status code is **zero side effects when denied**, no cross-tenant data leakage, no token/secret leakage, and keeping real filters active.

### 12.1. Verifying No Side Effects

```java
@Test
@WithMockUser(roles = "VIEWER")
void forbiddenPostMustNotWrite() throws Exception {
    mvc.perform(post("/api/reports")
            .with(csrf())
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"name\":\"quarterly\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(reportWriter);
}
```

This test assumes `reportWriter` is a mocked dependency of the controller and `ROLE_VIEWER` is denied. `csrf()` is supplied **intentionally** to ensure the test exercises role checks rather than CSRF. On Reactive, use `WebTestClient` and verify error publishers or WebFilter responses; when testing method security, subscribe via `StepVerifier`.

### 12.2. Same Username Across Different Mechanisms

Test `alice` across three paths:

1. `@WithMockUser(username="alice")`: verifies authorization with test-provided authorities.
2. `jwt()` or `mockJwt()` with `sub="alice"`: verifies code handling a `Jwt` principal.
3. Bearer JWT signed with a real test key: verifies decoder, validators, and converter per policy.

These three tests are **not redundant duplication** if you clearly document the three distinct contracts. Conversely, three tests all using `@WithMockUser` under different method names add zero evidence about JWTs.

## 13. When Writing a Custom Helper, Test the Helper's Own Quality

If no built-in helper fits, custom fixtures/helpers require appropriate verification of their own:

- **Identity fidelity:** principal type, name, issuer/subject, tenant, and authorities match runtime.
- **Authentication fidelity:** `isAuthenticated` state, credential handling, and exception types do not falsely simulate an "authenticated" state.
- **Request fidelity:** accurate method, path, headers, cookies, body, media type, charset, and URL encoding.
- **Protocol fidelity:** token responses, state/nonce, refresh rotation, HMAC canonicalization, or mTLS handshakes are tested at the right layer.
- **Lifecycle:** SecurityContext, session, Reactor Context, mocks, token stores, and fixtures are cleaned up after each test.
- **Positive + negative:** cover allowed cases, missing credentials, wrong credentials, wrong roles/scopes, expired tokens, and tampered requests.
- **Isolation:** run two distinct users/tenants plus anonymous; never reuse an authorized client or context from a prior test.
- **Failure transparency:** failures pass through real handlers instead of swallowing exceptions and returning fake success.

Never apply `lenient()` or `any()` to every argument of repositories, tenant resolvers, and security providers when testing permissions and data isolation. When arguments are part of the policy, assert them explicitly.

## 14. Decision Checklist Before Every Specialized Test

| Step | Question | Practical decision |
| --- | --- | --- |
| 1 | Am I testing "already authenticated" or "how authentication happens"? | Identity helper for the former; real HTTP/protocol for the latter |
| 2 | Am I running Servlet or WebFlux? | Choose MockMvc/Servlet post-processors or WebTestClient/Reactive configurers |
| 3 | Is the runtime principal `UserDetails`, `Jwt`, `OAuth2User`, `OidcUser`, or custom? | Pick the matching helper/Authentication so controllers are not tested with the wrong type |
| 4 | Does Spring Security Test offer an official helper? | Check your version and prefer built-in helpers before writing custom ones |
| 5 | Does the helper bypass converters, decoders, providers, or filters I need to test? | If yes, test real components or HTTP stubs instead |
| 6 | Is the security chain applied to the test client? | `springSecurity()` or Boot test filters on the right context |
| 7 | Are 401/403 cases masked by CSRF or another matcher? | Separate authentication, authorization, and CSRF cases |
| 8 | Are there unintended data writes/side effects on rejection? | Verify no interactions; inspect DB/events/audit as needed |
| 9 | Does the test depend on a live IdP or production secrets? | Use local mock servers and test keys/credentials |
| 10 | Can I explain precisely what the test proves? | State the test boundary clearly in method names and assertions |

## 15. Comprehensive Practice Exercise

Build a reporting API with three path-scoped authentication mechanisms: JWT Bearer for `/api/**`, OIDC Login for `/ui/**`, and an internal API key for `/internal/**`. Each zone has a platform-appropriate `SecurityFilterChain` or `SecurityWebFilterChain`. Write tests across levels:

1. **JWT authorization:** use `jwt()`/`mockJwt()` to test allowed and denied scopes; note explicitly that signatures are not verified.
2. **JWT authentication:** use a test key/JWKS and real Bearer headers to test `401` on bad signatures, expired tokens, or wrong issuers, and `403` on valid tokens lacking scopes.
3. **OIDC principal:** use `oidcLogin()` or `mockOidcLogin()` to verify the controller receives the right subject, issuer, and internal roles.
4. **OIDC callback:** use an HTTP IdP stub with `state` and a test-key-signed ID Token to test the protocol flow; never substitute `@WithMockUser`.
5. **API key:** first use `authentication(customAuth)` for unit authorization tests; then keep the real filter active and send `X-API-Key` to test valid/invalid/revoked keys.
6. **CSRF:** in the session-backed zone, POST with valid role but missing token → 403; missing role with valid token → 403; both valid → success.
7. **Reactive:** repeat applicable cases with WebTestClient, `springSecurity()`, `mockJwt()`, and `mockOidcLogin()`; use `StepVerifier` for services returning `Mono/Flux`.
8. **Isolation:** test Alice/Bob across tenants without sharing contexts/authorized clients; confirm zero side effects on rejection.
9. **Cost comparison:** tally real vs. mocked components per test; do not spin up a real IdP just to check a role, yet never mock the filter when testing token validation.

**Completion criteria:** ability to explain precisely **which helper was chosen, which parts the helper bypasses, which security components still run for real, and what evidence confirms requests are allowed or denied**. Introduce new custom helpers only when standard helpers cannot express the contract, not out of habit of setting `SecurityContext` manually.

**Key takeaway:** `spring-security-test` supplies rich helpers for authenticated identities on both Servlet and Reactive stacks. **Check built-in helpers first** to avoid redundant test scaffolding; **never use principal-injecting helpers** to claim credentials, signatures, introspection, or OAuth2/OIDC protocols were verified. The most trustworthy security tests state their real-vs-mocked boundary explicitly, keep the target filters/converters/providers intact, and pair positive, negative, and side-effect assertions.
