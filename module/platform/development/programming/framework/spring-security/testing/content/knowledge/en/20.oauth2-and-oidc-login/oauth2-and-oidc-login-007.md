# Custom Principals in OAuth2 and OIDC Applications

> **Chapter:** OAuth2 and OIDC Login  
> **Module:** `SPRING_SECURITY_TESTING`  
> **Objective:** Design and verify a principal containing an internal identity after OAuth2/OIDC login while preserving standard identity provider details. This lesson uses `spring-security-test`, `MockMvc`, `WebTestClient`, and allow/deny checks; it distinguishes tests using a mock `SecurityContext` from tests verifying real user mapping.

An application accepting login via Google, Microsoft Entra ID, or an OpenID Provider knows the user through `sub`, name, email, and other claims. Yet application business logic often needs `localUserId`, account status, internal roles, organization/tenant, or permissions tied to the application's own data. That is when you need a **custom principal**: an object representing the authenticated user that controllers and authorization mechanisms can use without losing OAuth2/OIDC semantics.

A common mistake is writing a `@WithMockUser(username = "alice", roles = "ADMIN")` test, seeing the endpoint return `200`, and concluding that principal creation after OIDC login works properly. That test supplies a Spring Security `User` principal; it does not run `OidcUserService`, does not link the user to an internal account table, and does not check the provider's identity. Verifying everything thoroughly requires separating those goals clearly.

## 1. Which Principal Appears After Login?

The flows below have different principal types and integration points:

| Authentication Mechanism | Common `Authentication` | Principal / Key Data | Creation / Customization Point |
| --- | --- | --- | --- |
| Username/password | `UsernamePasswordAuthenticationToken` | `UserDetails` | `UserDetailsService`, `AuthenticationProvider` |
| OAuth2 Login (non-OIDC) | `OAuth2AuthenticationToken` | `OAuth2User`, attributes from UserInfo endpoint | `OAuth2UserService<OAuth2UserRequest, OAuth2User>` |
| OIDC Login | `OAuth2AuthenticationToken` | `OidcUser` with ID Token and optionally UserInfo | `OAuth2UserService<OidcUserRequest, OidcUser>` |
| Resource Server accepting Bearer JWT | `JwtAuthenticationToken` | `Jwt`, claims, and authorities | `JwtDecoder`, `JwtAuthenticationConverter` |
| Test with `@WithMockUser` | Usually `UsernamePasswordAuthenticationToken` | Spring Security Test `User` | Test listener creating `SecurityContext` |

**OIDC is an identity layer on top of OAuth2.** With OIDC login, `OidcUser` provides methods such as `getIdToken()`, `getUserInfo()`, `getClaims()`, and `getAuthorities()`. A plain `OAuth2User` does not guarantee an ID Token or an OIDC-compliant `sub` claim.

In applications that only authenticate Bearer JWTs, the `oauth2Login().userInfoEndpoint(...)` callback never runs. To customize the principal or authorities for a Resource Server, design it at `JwtAuthenticationConverter` or an equivalent mechanism—do not mix the two flows.

### 1.1. Example Business Requirements

An order-management application has endpoints `GET /api/me` and `GET /api/orders`:

- The IdP authenticates the user and returns `iss = https://idp.example.test/tenant-a`, `sub = oidc-42`.
- The internal account store maps the `(iss, sub)` pair to `localUserId = member-17`.
- The internal account has the `READER` role and is active.
- Controller `/api/me` returns `localUserId`; `/api/orders` requires `ROLE_READER`.
- If the account is locked or lacks the role, the system must deny access at the appropriate layer.

Do not use email as the primary identifier key: email can change, be unverified, be recycled, or collide across providers. With OIDC, the **issuer + subject pair** is a safer foundation for linking identities. For non-OIDC OAuth2, use a stable provider-defined user identifier together with the provider/registration identifier; understand each provider's specification.

### 1.2. Data Flow

```mermaid
flowchart TD
    A["Browser → OAuth2/OIDC Login"] --> B["Provider returns authorization code"]
    B --> C["Spring Security exchanges code for tokens"]
    C --> D["Verify ID Token / fetch UserInfo"]
    D --> E["Standard OidcUserService"]
    E --> F["Custom AppOidcUserService"]
    F --> G["Look up local account by (iss, sub)"]
    G -->|Disabled| H["Login failure"]
    G -->|Active| I["AppOidcPrincipal<br/>localUserId + OIDC claims + authorities"]
    I --> J["OAuth2AuthenticationToken / SecurityContext"]
    J --> K{"Endpoint requires ROLE_READER?"}
    K -->|Missing role| L["403 Forbidden"]
    K -->|Authorized| M["Controller receives localUserId"]
```

Note that in web applications using `oauth2Login()`, an unauthenticated request is usually **redirected to the login page (302)** rather than returning `401` by default like a Resource Server Bearer endpoint. Actual behavior depends on the entry point and per-endpoint configuration.

## 2. Rules for Designing an Internal Principal

A well-designed principal has these properties:

1. **Preserve verified identity data.** An OIDC principal should preserve the ID Token, UserInfo, and claim accessors. Replacing `OidcUser` with an incompatible POJO can break other parts of Spring Security or code using the OIDC API.
2. **Add internal identity separately.** `localUserId` is the application's business key; `sub` is the identifier scoped to the issuer. They do not need to be the same.
3. **Create only trustworthy authorities.** `ROLE_READER` and `ROLE_ADMIN` should originate from internal policy or a verified source with explicit mapping. Do not trust a self-asserted `role=ADMIN` claim merely because it appears in JSON.
4. **Do not use email or display name to validate account linking.** Read name/email for display; link accounts using a trusted provider key.
5. **Keep the principal compact enough for the session.** Avoid stuffing JPA entities, HTTP connections, secrets, or heavy objects into it. Never serialize or log raw ID Tokens, access tokens, or the full principal out to an API.
6. **Consider authority updates.** Authorities captured at login time can become stale when an admin changes roles. If immediate revocation is required, implement a session/authority refresh mechanism or check permissions per request.

In particular, `DefaultOidcUser.getName()` is usually derived from `sub`. You can store `localUserId` separately and let `getName()` keep its OIDC meaning. Do not change `getName()` semantics in one place while implicitly assuming the rest of the application uses the same key.

## 3. Building a Custom OIDC Principal

### 3.1. Internal Account Model

Suppose an identity-linking table has a unique key `(issuer, subject)` pointing to an internal account:

```java
public record LocalAccount(
        String id,
        Set<String> roles,
        boolean enabled) {}

public interface LocalAccountService {
    LocalAccount resolveOidc(String issuer, String subject);
    LocalAccount resolveOAuth2(String provider, String providerUserId);
}
```

The `resolveOidc` contract can look up or auto-provision on first login according to your policy. If the application auto-provisions accounts, specify clearly when creation is allowed, tenant boundaries, email verification, and safeguards against mis-linking. Having `enabled=false` means the system rejects login even though the IdP authenticated the user.

### 3.2. Extending `DefaultOidcUser` to Preserve the OIDC API

`DefaultOidcUser` already implements `OidcUser`. When only adding a local ID, subclassing is a concise approach:

```java
public final class AppOidcPrincipal extends DefaultOidcUser {
    private final String localUserId;

    public AppOidcPrincipal(
            Collection<? extends GrantedAuthority> authorities,
            OidcIdToken idToken,
            OidcUserInfo userInfo,
            String localUserId) {
        super(authorities, idToken, userInfo, "sub");
        this.localUserId = Objects.requireNonNull(localUserId);
    }

    public String getLocalUserId() {
        return localUserId;
    }
}
```

`super(..., "sub")` specifies that the principal name is taken from the `sub` claim. `userInfo` may not be returned by the provider if the UserInfo endpoint is not called; code using the principal must tolerate this. Use `getLocalUserId()` when querying the database account.

These types live in `org.springframework.security.oauth2.core.oidc` and `org.springframework.security.oauth2.core.oidc.user`, along with `GrantedAuthority` from Spring Security Core. If the application needs many internal fields, consider an immutable structure or a composition class implementing `OidcUser` in full rather than creating endless subclasses. Whichever approach you pick, standard OIDC accessors must retain their behavior.

Do not return `AppOidcPrincipal` directly as JSON from a controller: the subclass still contains `idToken` and many claims. Convert it into a DTO containing only fields the application permits to expose.

### 3.3. Mapping the Authentication Result to an Internal Account

Instead of reimplementing token receipt and claim decoding, **delegate standard OIDC user loading to `OidcUserService`**, then merge internal data:

```java
public final class AppOidcUserService
        implements OAuth2UserService<OidcUserRequest, OidcUser> {

    private final OAuth2UserService<OidcUserRequest, OidcUser> delegate;
    private final LocalAccountService accounts;

    public AppOidcUserService(
            OAuth2UserService<OidcUserRequest, OidcUser> delegate,
            LocalAccountService accounts) {
        this.delegate = delegate;
        this.accounts = accounts;
    }

    @Override
    public OidcUser loadUser(OidcUserRequest request)
            throws OAuth2AuthenticationException {

        OidcUser providerUser = delegate.loadUser(request);
        String issuer = providerUser.getIdToken().getClaimAsString("iss");
        String subject = providerUser.getSubject();

        LocalAccount local = accounts.resolveOidc(issuer, subject);
        if (local == null || !local.enabled()) {
            throw new OAuth2AuthenticationException(
                new OAuth2Error("local_account_disabled"));
        }

        Set<GrantedAuthority> authorities = new LinkedHashSet<>();
        authorities.addAll(providerUser.getAuthorities());

        for (String role : local.roles()) {
            // Internal roles are stored as READER, ADMIN without ROLE_
            authorities.add(
                new SimpleGrantedAuthority("ROLE_" + role));
        }

        return new AppOidcPrincipal(
            authorities,
            providerUser.getIdToken(),
            providerUser.getUserInfo(),
            local.id());
    }
}
```

The code above intentionally retains authorities supplied by Spring Security (such as `OIDC_USER` and scope authorities), then adds internal roles. In a real system, restrict `role` values to an allowlist, validate data from the roles table, and avoid double-prefixing like `ROLE_ROLE_ADMIN`. If policy requires using internal authorities only, select deliberately rather than always merging every authority from the IdP.

Do not access claims **before** `delegate.loadUser(request)` completes. The standard step also performs necessary checks and UserInfo interactions. Rewriting OIDC user loading from scratch easily misses claim compatibility and UserInfo checks.

### 3.4. Registering in `SecurityFilterChain`

```java
@Configuration
@EnableMethodSecurity
class SecurityConfig {
    @Bean
    OAuth2UserService<OidcUserRequest, OidcUser> appOidcUserService(
            LocalAccountService accounts) {
        return new AppOidcUserService(
            new OidcUserService(), accounts);
    }

    @Bean
    SecurityFilterChain security(
            HttpSecurity http,
            OAuth2UserService<OidcUserRequest, OidcUser> appOidcUserService)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .requestMatchers("/api/orders").hasRole("READER")
                .anyRequest().authenticated())
            .oauth2Login(oauth2 -> oauth2.userInfoEndpoint(
                info -> info.oidcUserService(appOidcUserService)))
            .build();
    }
}
```

This example uses `oauth2Login()` for a Servlet web application with a configured OIDC `ClientRegistration` (client ID, client secret if needed, redirect URI, authorization/token/JWK/UserInfo endpoints). Never copy real client secrets into test fixtures. For stateful session-based APIs, keep the default CSRF policy or configure it intentionally; do not disable CSRF just to test `GET`.

`userInfoEndpoint().oidcUserService(...)` affects OIDC only. For non-OIDC OAuth2 login, use `userService(...)` separately; do not expect `AppOidcUserService` to be called for social login accounts that do not use OpenID Connect.

## 4. Reading the Custom Principal in Controllers and Method Security

After a successful login, Spring Security places an `OAuth2AuthenticationToken` in `SecurityContext`; `getPrincipal()` is the `AppOidcPrincipal` returned by the service.

```java
public record MeResponse(String localUserId, String providerSubject) {}

@RestController
class MeController {

    @GetMapping("/api/me")
    MeResponse me(@AuthenticationPrincipal AppOidcPrincipal principal) {
        return new MeResponse(
            principal.getLocalUserId(),
            principal.getName());
    }

    @GetMapping("/api/orders")
    @PreAuthorize("hasRole('READER')")
    List<String> orders() {
        return List.of("order-001");
    }
}
```

Here, `@AuthenticationPrincipal` obtains the authenticated principal instead of reading the session manually or calling the IdP directly. The DTO only includes local ID and subject for illustration; in production, consider whether the subject should be exposed.

`hasRole("READER")` checks for `ROLE_READER`. With `@EnableMethodSecurity`, `@PreAuthorize` takes effect alongside rules in the HTTP filter chain. Without enabling method security, that annotation does nothing on its own.

If a request is authenticated through another mechanism (such as a Resource Server JWT), the principal may be a `Jwt` instead of `AppOidcPrincipal`. Endpoints supporting multiple authentication mechanisms need an appropriate abstraction or conversion layer; never cast the principal without guarding the authentication type.

## 5. Testing Principal Mapping with Unit Tests

This test **actually runs `AppOidcUserService.loadUser`**: it mocks the IdP dependency at the `delegate` boundary and mocks the internal account store, while the principal-mapping logic runs for real.

Create an ID Token strictly for unit tests:

```java
static OidcIdToken fakeIdToken() {
    Instant now = Instant.now();
    return new OidcIdToken(
        "id-token-for-unit-test",
        now,
        now.plusSeconds(600),
        Map.of(
            "iss", "https://idp.example.test/tenant-a",
            "sub", "oidc-42",
            "aud", List.of("test-client"),
            "iat", now.getEpochSecond(),
            "exp", now.plusSeconds(600).getEpochSecond()));
}
```

In a unit test, `id-token-for-unit-test` is only a fixture; it **does not have a valid signature**. We are testing the mapping logic after `delegate` returns the user, not claiming to have verified JWT signatures or the OIDC callback.

```java
@Test
void mapsIssuerAndSubjectToLocalAccount() {
    OidcIdToken idToken = fakeIdToken();
    OidcUser fromProvider = new DefaultOidcUser(
        Set.of(new OidcUserAuthority(idToken)), idToken, "sub");

    OAuth2UserService<OidcUserRequest, OidcUser> delegate =
        request -> fromProvider;
    LocalAccountService accounts = mock(LocalAccountService.class);

    when(accounts.resolveOidc(
            "https://idp.example.test/tenant-a", "oidc-42"))
        .thenReturn(new LocalAccount(
            "member-17", Set.of("READER"), true));

    AppOidcUserService service =
        new AppOidcUserService(delegate, accounts);
    OidcUserRequest request = mock(OidcUserRequest.class);

    OidcUser result = service.loadUser(request);

    assertInstanceOf(AppOidcPrincipal.class, result);
    AppOidcPrincipal principal = (AppOidcPrincipal) result;
    assertEquals("member-17", principal.getLocalUserId());
    assertEquals("oidc-42", principal.getName());
    assertEquals(idToken, principal.getIdToken());
    assertTrue(principal.getAuthorities().stream()
        .anyMatch(a -> a.getAuthority().equals("ROLE_READER")));
    verify(accounts).resolveOidc(
        "https://idp.example.test/tenant-a", "oidc-42");
}
```

Key imports: `OidcIdToken`, `OidcUser`, `DefaultOidcUser`, `OidcUserAuthority`, `OAuth2UserService`, `OidcUserRequest`, `LocalAccountService`, Mockito `mock/when/verify`, and JUnit `assertInstanceOf/assertEquals/assertTrue`. In production codebases, `fakeIdToken()` should exist only in tests.

Testing the rejection path directly in the mapper layer:

```java
@Test
void rejectsDisabledLocalAccount() {
    OidcIdToken token = fakeIdToken();
    OidcUser fromProvider = new DefaultOidcUser(
        Set.of(new OidcUserAuthority(token)),
        token, "sub");
    LocalAccountService accounts = mock(LocalAccountService.class);

    when(accounts.resolveOidc(
            "https://idp.example.test/tenant-a", "oidc-42"))
        .thenReturn(new LocalAccount("member-17", Set.of(), false));

    var service = new AppOidcUserService(
        request -> fromProvider, accounts);

    assertThrows(OAuth2AuthenticationException.class,
        () -> service.loadUser(mock(OidcUserRequest.class)));
}
```

In a production test suite, you can also assert the error code `local_account_disabled`, verify `resolveOidc` is called once, and confirm no principal is created when the account is disabled.

Additional unit test cases to include: local account not found, empty roles, two issuers sharing the same `sub`, changing email does not change mapping, invalid role rejected, and delegation preserves ID Token/UserInfo. If policy permits auto-registration, test account-creation transactions and the unique `(issuer, subject)` constraint so concurrent callbacks do not create duplicates.

## 6. MockMvc: Testing Endpoints Accepting the Custom Principal

In web tests, we want to confirm `@AuthenticationPrincipal AppOidcPrincipal` works and the filter chain enforces internal permissions. You do not need to mock an OIDC authorization code callback for that goal; use `oidcLogin().oidcUser(...)` from `spring-security-test`.

Test-only principal helper:

```java
static AppOidcPrincipal testPrincipal(boolean reader) {
    OidcIdToken token = fakeIdToken();
    Set<GrantedAuthority> authorities = new LinkedHashSet<>();
    authorities.add(new OidcUserAuthority(token));
    if (reader) {
        authorities.add(new SimpleGrantedAuthority("ROLE_READER"));
    }
    return new AppOidcPrincipal(
        authorities, token, null, "member-17");
}
```

In an application with `SecurityFilterChain` and a valid test OIDC client registration:

```java
@SpringBootTest
@AutoConfigureMockMvc(addFilters = true)
class CustomOidcPrincipalMvcIT {
    @Autowired MockMvc mvc;

    @Test
    void meEndpointReadsLocalUserId() throws Exception {
        mvc.perform(get("/api/me")
                .with(oidcLogin().oidcUser(testPrincipal(true))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.localUserId")
                .value("member-17"))
            .andExpect(jsonPath("$.providerSubject")
                .value("oidc-42"));
    }

    @Test
    void readerCanOpenOrders() throws Exception {
        mvc.perform(get("/api/orders")
                .with(oidcLogin().oidcUser(testPrincipal(true))))
            .andExpect(status().isOk());
    }

    @Test
    void missingReaderRoleIsForbidden() throws Exception {
        mvc.perform(get("/api/orders")
                .with(oidcLogin().oidcUser(testPrincipal(false))))
            .andExpect(status().isForbidden());
    }
}
```

Common static imports:

```java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
```

What these tests mean:

- `oidcLogin().oidcUser(principal)` injects a pre-authenticated OIDC principal into the test. This verifies **principal type, local ID content, 200/403 status, and authorization**.
- `@AutoConfigureMockMvc(addFilters = true)` keeps the application's Servlet filters active. Requests are still checked for authorities and HTTP protections.
- These tests **do not call `AppOidcUserService.loadUser()`**, do not go through an IdP redirect, do not exchange an authorization code for tokens, and do not verify a real ID Token.

If you use `@WithMockUser` on `GET /api/me`, the default principal is `User` rather than `AppOidcPrincipal`. With `@AuthenticationPrincipal AppOidcPrincipal`, Spring may pass `null` when types mismatch (or throw an error if strict type checking is enabled). Therefore, tests for a custom principal must supply **the exact type**.

### 6.1. `@WithSecurityContext` for Reusable Fixtures

Many test suites prefer a custom annotation such as `@WithAppOidcUser(localUserId = "member-17")`. You can build `@WithSecurityContext(factory = ...)` to create an `OAuth2AuthenticationToken` holding `AppOidcPrincipal` inside `SecurityContext`.

Core idea for the factory:

```java
SecurityContext context = SecurityContextHolder.createEmptyContext();
AppOidcPrincipal principal = testPrincipal(true);

OAuth2AuthenticationToken authentication =
    new OAuth2AuthenticationToken(
        principal,
        principal.getAuthorities(),
        "test-oidc");

context.setAuthentication(authentication);
return context;
```

This snippet shows only the core body of `WithSecurityContextFactory.createSecurityContext(...)`, **not a complete factory class**. When implementing it, declare the annotation, factory class, and corresponding configuration fields. Check that `registrationId` matches the test client registration needed by endpoints if code also uses an authorized client.

A fixture annotation makes tests concise to read, but it remains a **mock authenticated principal**. It cannot replace mapper unit tests or callback integration tests.

## 7. WebTestClient on WebFlux

In Reactive applications, WebFlux uses `SecurityWebFilterChain`, and an OIDC principal can likewise be accessed in handlers after OAuth2/OIDC login. For tests bound directly to the application context, apply the Spring Security test configurer:

```java
WebTestClient client = WebTestClient
    .bindToApplicationContext(applicationContext)
    .apply(SecurityMockServerConfigurers.springSecurity())
    .configureClient()
    .build();
```

Then provide the exact custom principal to the request:

```java
client.mutateWith(
        SecurityMockServerConfigurers.mockOidcLogin()
            .oidcUser(testPrincipal(true)))
    .get()
    .uri("/api/me")
    .exchange()
    .expectStatus().isOk()
    .expectBody()
    .jsonPath("$.localUserId").isEqualTo("member-17");

client.mutateWith(
        SecurityMockServerConfigurers.mockOidcLogin()
            .oidcUser(testPrincipal(false)))
    .get()
    .uri("/api/orders")
    .exchange()
    .expectStatus().isForbidden();
```

This illustration assumes the application has WebFlux `/api/me` and `/api/orders` handlers equivalent to the Servlet ones, with a rule requiring `ROLE_READER` and WebFlux security loaded from the context. If using `WebTestClient.bindToServer()` against a real running server, `mutateWith(mockOidcLogin())` cannot carry a mock principal from the test suite over to the server; you must log in over HTTP or use a controlled test mechanism supported by the server.

Just like Servlet, `mockOidcLogin()` establishes an authenticated state to test endpoints. **It does not execute the authorization-code flow, token exchange, ID Token signature verification, or `OidcUserService` mapping.** To test those parts, build a mock IdP at the HTTP layer.

## 8. Non-OIDC OAuth2 Login Case

Not every provider supports OIDC. For pure OAuth2 login, Spring Security uses `OAuth2User` and `DefaultOAuth2UserService`. We can use a composition-based principal to retain attributes from the provider:

```java
public final class AppOAuth2Principal implements OAuth2User {
    private final OAuth2User delegate;
    private final String localUserId;
    private final Set<GrantedAuthority> authorities;

    public AppOAuth2Principal(
            OAuth2User delegate,
            String localUserId,
            Set<GrantedAuthority> authorities) {
        this.delegate = delegate;
        this.localUserId = localUserId;
        this.authorities = Set.copyOf(authorities);
    }

    public String getLocalUserId() {
        return localUserId;
    }

    @Override
    public String getName() {
        return delegate.getName();
    }

    @Override
    public Map<String, Object> getAttributes() {
        return delegate.getAttributes();
    }

    @Override
    public Collection<? extends GrantedAuthority> getAuthorities() {
        return authorities;
    }
}
```

Wiring into `OAuth2UserService`:

```java
@Bean
OAuth2UserService<OAuth2UserRequest, OAuth2User> appOAuth2UserService(
        LocalAccountService accounts) {
    DefaultOAuth2UserService delegate = new DefaultOAuth2UserService();

    return request -> {
        OAuth2User remote = delegate.loadUser(request);
        String provider = request.getClientRegistration()
            .getRegistrationId();
        String providerUserId = remote.getName();

        // Link by provider and stable user ID, not by email.
        LocalAccount local =
            accounts.resolveOAuth2(provider, providerUserId);
        if (local == null || !local.enabled()) {
            throw new OAuth2AuthenticationException(
                new OAuth2Error("local_account_disabled"));
        }

        Set<GrantedAuthority> roles = new LinkedHashSet<>();
        roles.addAll(remote.getAuthorities());
        local.roles().forEach(role -> roles.add(
            new SimpleGrantedAuthority("ROLE_" + role)));

        return new AppOAuth2Principal(remote, local.id(), roles);
    };
}
```

The `resolveOAuth2(String provider, String providerUserId)` method was declared in `LocalAccountService` in section 3. `remote.getName()` is stable only if `ClientRegistration`/`userNameAttributeName` and provider mappings are configured properly; do not assume a display username is a permanent key.

Register this service in the DSL:

```java
.oauth2Login(oauth2 -> oauth2.userInfoEndpoint(info -> info
    .userService(appOAuth2UserService)
    .oidcUserService(appOidcUserService)))
```

Both services live in the user info configuration section, yet serve **two distinct flows**. For pure OAuth2, test endpoints with `oauth2Login().oauth2User(customOAuth2Principal)` in MockMvc; for OIDC, use `oidcLogin().oidcUser(customOidcPrincipal)`. Never force an `OAuth2User` into `OidcUser`.

## 9. How Testing Real OAuth2/OIDC Login Differs from Principal Tests

Tests using `oidcLogin()` or `mockOidcLogin()` intentionally bypass several protocol steps. If the product requires verifying the **end-to-end callback**, simulate an OpenID Provider at the HTTP layer:

1. Configure a test `ClientRegistration` pointing to the mock IdP's authorization, token, JWKS, and UserInfo endpoints.
2. Start at `/oauth2/authorization/{registrationId}` and preserve the session along with the generated `state`.
3. Send the callback to `/login/oauth2/code/{registrationId}` with a valid `code` and `state`; the mock IdP returns an access token and an ID Token signed with a test key.
4. Verify the client checks relevant constraints, including `state`, `nonce` (in OIDC), issuer, audience, signature, and expiration where applicable.
5. Let `AppOidcUserService` run for real; you may mock the **internal account store** to control data and assert that the exact `(iss, sub)` pair was queried.
6. After the callback, reuse the same login session to call `/api/me` and `/api/orders`; verify local ID, authorities, and denied states.

This is a protocol integration test and takes more setup than a controller test. Do not try to replace it by injecting `SecurityContext` directly. Conversely, when you only need to check an authorization branch, there is no need to boot a mock IdP and run the entire callback.

You can use an HTTP stub like WireMock or MockWebServer for external calls. When mocking at the HTTP layer, the application's ID Token/UserInfo validators and `OidcUserService` still run; configure them according to your specific Spring Security version.

### Suggested Test Matrix

| Goal | Tool | Required Evidence |
| --- | --- | --- |
| Mapping `iss + sub → localUserId` | Unit test for `AppOidcUserService` with mocked delegate and repository | Right lookup called; principal returned with right type/ID |
| Denying disabled accounts | Unit test for mapper | Appropriate `OAuth2AuthenticationException` thrown |
| Controller reading custom principal | `MockMvc.with(oidcLogin().oidcUser(...))` | `@AuthenticationPrincipal` populated; right DTO returned |
| Internal roles protecting endpoints | MockMvc or WebTestClient with custom principal | Role present → `200`; missing → `403` |
| Session preserving principal after callback | Browser-session integration test | Subsequent requests use the same principal |
| OIDC callback processing real tokens and UserInfo | HTTP stub IdP + real OAuth2 client | Protocol, token validation, and mapper all execute |
| Bearer JWT using custom authorities | Resource Server test with `JwtAuthenticationConverter` | JWT authorities mapped properly without relying on `OidcUserService` |

## 10. Common Pitfalls and Diagnostics

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| `@AuthenticationPrincipal AppOidcPrincipal` is `null` | Using `@WithMockUser` or logging in via a different flow | Supply the right `OidcUser` type in tests; branch principal handling for other mechanisms |
| IdP login succeeds, yet `/api/orders` returns `403` | Principal lacks `ROLE_READER` or wrong role prefix | Check local role mapping, `hasRole`, and authorities list |
| Controller tests pass, yet production lacks local ID | Tests use `oidcLogin().oidcUser(...)`, skipping mapper | Add mapper unit tests and callback integration tests |
| One person gets two internal accounts | Linked by email or only by `sub` without issuer | Link by provider/issuer + subject and enforce a unique constraint |
| OIDC UserInfo lost after customization | Replaced `OidcUser` with POJO, or forgot to pass UserInfo to wrapper | Preserve the `OidcUser` API and `getUserInfo()` |
| API returns sensitive ID Token/claims | Controller returns principal directly | Use a response DTO restricted to public fields |
| Roles in session do not update | Authorities captured once at login | Design session refresh/revalidation when permissions change |
| Test expects `401` but receives `302` | `oauth2Login` triggers redirect to login | Assert the configured login entry point and authentication mechanism |
| `AppOidcUserService` is never called | Only testing mock principals, or using pure OAuth2 / Resource Server | Check the real flow and `oidcUserService` registration point |
| Principal mocked, yet authorization does not run | Test builds `MockMvc` without security or disables filters | Use `@AutoConfigureMockMvc(addFilters=true)` / `springSecurity()` |

When investigating, inspect the runtime principal with controlled assertions such as `assertInstanceOf(AppOidcPrincipal.class, authentication.getPrincipal())`. Avoid logging `toString()` of full ID Tokens, access tokens, or provider attributes. Experiments involving passwords, tokens, or callbacks should use test-only accounts and keys.

## 11. Practice Exercise

Build the two endpoints `GET /api/me` and `GET /api/orders`. Configure OAuth2/OIDC login in a Servlet application; after login, the principal retains `OidcIdToken` and `OidcUserInfo` and adds `localUserId` keyed by `(issuer, subject)`. The `READER` role comes from an internal store and protects `/api/orders`.

Perform the following checks:

1. Unit-test the mapper with two different issuers sharing the same `sub`, confirming they are not cross-linked.
2. Unit-test disabled, non-existent, or role-less internal accounts.
3. MockMvc-test that the custom principal returns the right DTO and `/api/orders` returns `200` with `ROLE_READER` and `403` without it.
4. Run an equivalent `WebTestClient` test in a Reactive application using `mockOidcLogin().oidcUser(...)` to supply the custom principal.
5. Write at least one OIDC callback integration test with an IdP stub to verify `AppOidcUserService` is actually called after provider authentication.
6. Compare `@WithMockUser`, `oidcLogin()`, and a real callback to explain precisely what each test verifies.

**Completion criteria:** Learners distinguish OIDC identity from internal accounts, do not rely on email for account linking, preserve the OIDC API in custom principals, verify roles properly with Spring Security Test, and do not equate mock principals with real OAuth2/OIDC authentication.

**Key takeaway:** A custom principal is **the outcome of authentication combined with application-side account mapping**. `@WithMockUser` and `oidcLogin()` tests are great for verifying controllers and access control; `OidcUserService` tests prove account-linking rules; and callback/IdP-stub tests fully verify the real login path.
