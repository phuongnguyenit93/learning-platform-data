# Wrong Principal Type When Using a Regular User for an OAuth2 Controller

A Spring Security test can authenticate successfully and still fail when the controller receives the principal. For example, the test declares `@WithMockUser(username = "alice")` and calls an endpoint taking `@AuthenticationPrincipal OAuth2User user`. The test has a valid `Authentication`, but the actual principal is `org.springframework.security.core.userdetails.User` (a `UserDetails`), **not an `OAuth2User`**. As a result, Spring MVC cannot pass that object into the typed parameter. The outcome can be a `null` argument, a `NullPointerException` when the controller accesses attributes, or a `ClassCastException` if strict type checking is enabled.

This lesson belongs to the **Troubleshooting** chapter of the `SPRING_SECURITY_TESTING` module, which focuses on verifying real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive stacks. We will diagnose principal mismatches using `MockMvc`, `@WithMockUser`, `SecurityContext`, and the `oauth2Login()`/`oidcLogin()` post-processors; then compare with `jwt()`, `WebTestClient`, `mockOAuth2Login()`, and `mockOidcLogin()`. The goal is to establish the **right Authentication type, the right principal, and the right test scope**, rather than altering assertions to mask errors.

> **Rule of thumb:** If a controller expects `OAuth2User`, mock an **OAuth2 login principal**; if a controller expects `OidcUser`, mock an **OIDC login principal**. `@WithMockUser` and `user()` only supply a regular user, no matter how many roles or authorities you assign.

## 1. Symptom: Logged In, Yet the Principal Is Still Wrong

Consider the controller:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AccountController {
    @GetMapping("/account/me")
    String me(@AuthenticationPrincipal OAuth2User user) {
        return user.getAttribute("email");
    }
}
```

The test looks reasonable:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.test.context.support.WithMockUser;

@Test
@WithMockUser(username = "alice", roles = "USER")
void accountProfile_canReadEmail() throws Exception {
    mockMvc.perform(get("/account/me"))
            .andExpect(status().isOk());
}
```

However, if the request reaches the controller, the `user` parameter may be `null` because `@AuthenticationPrincipal` ignores principals of an incompatible type by default. Calling `user.getAttribute("email")` then throws `NullPointerException`. This is **not necessarily an unauthenticated-user error**: Spring Security may have authenticated the test user, but the *principal type* does not match the controller contract.

Common variants:

| Symptom | Likely cause |
|---|---|
| `user == null` even though `Authentication.isAuthenticated() == true` | Principal from `@WithMockUser` is `UserDetails`, not `OAuth2User`. |
| `NullPointerException` at `user.getAttributes()` | Resolver returned `null` due to type mismatch; controller dereferences immediately. |
| `ClassCastException` during argument resolution | Controller sets `@AuthenticationPrincipal(errorOnInvalidType = true)` and the actual principal has the wrong type. |
| HTTP 403 before reaching the controller | Security filter/method security denied the authority; not yet proof of a principal mismatch. |
| HTTP 401 or 302 to login | Request is unauthenticated per entry point; fix authentication before checking principal type. |
| `principal.getAttribute("email") == null` | Correct `OAuth2User` type, but the `email` attribute wasn't mocked or the provider didn't supply that claim. |
| `OidcUser` is null when using `oauth2Login()` | Only mocked a regular `OAuth2User`, while the controller requires an OIDC principal. |
| `Jwt` is null when using `oidcLogin()` | Controller expects a Resource Server Access Token JWT, not an OIDC login principal. |

**Do not change the parameter to `Object principal` or cast manually just to make the test green.** That can bypass the controller's type contract and prolong a mismatch between the production login mechanism and tests.

## 2. Three Layers to Distinguish: Authentication, Principal, and Authorities

In Spring Security:

- `SecurityContext` holds the request's `Authentication`.
- `Authentication.getPrincipal()` returns the object representing the user/token. Its type depends on the **authentication mechanism**.
- `Authentication.getAuthorities()` holds authorities used for `hasRole`/`hasAuthority`; it **does not change the principal's type**.
- `@AuthenticationPrincipal` attempts to extract `Authentication.getPrincipal()` and inject it into the controller parameter. It **does not construct an `OAuth2User` from a username**.

```mermaid
flowchart TD
    A["Test supplies identity"] --> B{"Which mock mechanism is used?"}
    B -- "@WithMockUser or user()" --> C["UsernamePasswordAuthenticationToken"]
    C --> D["principal: UserDetails"]
    B -- "oauth2Login()" --> E["OAuth2AuthenticationToken"]
    E --> F["principal: OAuth2User"]
    B -- "oidcLogin()" --> G["OAuth2AuthenticationToken"]
    G --> H["principal: OidcUser"]
    B -- "jwt()" --> I["JwtAuthenticationToken"]
    I --> J["principal: Jwt"]
    D --> K{"@AuthenticationPrincipal OAuth2User?"}
    F --> K
    H --> K
    J --> K
    K -- "Matching type" --> L["Controller receives OAuth2User"]
    K -- "Wrong type" --> M["null or ClassCastException depending on annotation"]
```

Reference matrix in **Spring Security Test for Servlet/MockMvc**:

| Test helper | Typical Authentication | Actual principal | Suitable endpoint |
|---|---|---|---|
| `@WithMockUser` | `UsernamePasswordAuthenticationToken` | `UserDetails`, usually `User` | `@AuthenticationPrincipal UserDetails` or general role/authority checks. |
| `.with(user("alice"))` | `UsernamePasswordAuthenticationToken` | `UserDetails` | Regular authenticated Servlet user tests. |
| `.with(oauth2Login())` | `OAuth2AuthenticationToken` | `OAuth2User` | `@AuthenticationPrincipal OAuth2User`. |
| `.with(oidcLogin())` | `OAuth2AuthenticationToken` | `OidcUser`, which is also `OAuth2User` | `@AuthenticationPrincipal OidcUser` or `OAuth2User`. |
| `.with(jwt())` | `JwtAuthenticationToken` | `Jwt` | `@AuthenticationPrincipal Jwt`, resource server. |
| `.with(authentication(custom))` | Whatever Authentication the test builds | Whatever `custom.getPrincipal()` returns | Suitable only when building the exact Authentication/principal contract yourself. |

**Important inheritance relationship:** `OidcUser extends OAuth2User`. Therefore, an endpoint expecting `OAuth2User` can normally accept a principal from `oidcLogin()`. The reverse is **not true**: a regular `DefaultOAuth2User` is not an `OidcUser` and has no ID Token.

### Right Role Does Not Mean Right Principal

A call like:

```java
mockMvc.perform(get("/account/me")
        .with(user("alice")
                .authorities(
                        new SimpleGrantedAuthority("PROFILE_READ"))));
```

may pass the HTTP filter's `hasAuthority("PROFILE_READ")` check, yet `@AuthenticationPrincipal OAuth2User` still has the wrong type. **Authorization** and **principal resolution** are two separate steps. HTTP 403 typically means authorization was not satisfied; a subsequent cast/null error means the request reached the MVC controller, but the principal was incompatible.

## 3. How Does @AuthenticationPrincipal Handle the Wrong Type?

In Spring MVC, `AuthenticationPrincipalArgumentResolver` reads the principal from the `Authentication` provided by `SecurityContextHolder`. With the annotation:

```java
@GetMapping("/account/me")
String me(@AuthenticationPrincipal OAuth2User user) {
    // ...
}
```

When the actual type is not assignable to `OAuth2User`, the default `errorOnInvalidType=false` causes the resolver to **return `null`**. This explains why an NPE inside the controller can mask the underlying cause.

For clearer diagnostics, you can enable:

```java
@GetMapping("/account/me")
String me(
        @AuthenticationPrincipal(errorOnInvalidType = true)
        OAuth2User user) {
    return user.getAttribute("email");
}
```

With a regular user, the resolver throws `ClassCastException` because the principal is not of the required type. This surfaces a **misconfigured test setup** earlier, though failures must be handled intentionally if the production endpoint accepts multiple authentication mechanisms. Do not misreport this programming error as "the client sent a bad token" if an authentication filter already accepted the request.

Another approach is to accept `Authentication`:

```java
@GetMapping("/account/authentication-kind")
String authenticationKind(Authentication authentication) {
    return authentication.getClass().getSimpleName()
            + "/" + authentication.getPrincipal()
                    .getClass().getSimpleName();
}
```

This is useful on a **test-only diagnostic controller**; avoid accidentally exposing an endpoint that lets outsiders probe production authentication configuration. When you prefer not to add an endpoint, set a breakpoint or inspect `SecurityContextHolder.getContext().getAuthentication()` directly in the appropriate test/handler.

### Authentication Is Not the Same as @AuthenticationPrincipal

An `Authentication authentication` parameter in Spring MVC gives you the **`Authentication` object**, whereas `@AuthenticationPrincipal OAuth2User` extracts **`authentication.getPrincipal()`**. Thus, an endpoint reading `authentication.getName()` can work with `@WithMockUser`, while another endpoint accessing `user.getAttributes()` fails. Do not conclude the principal is OAuth2/OIDC just because `authentication.getName()` has a value.

## 4. Proving Which Principal Type @WithMockUser Creates

Before changing controllers or test post-processors, you can verify with a small test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.security.test.context.support.WithMockUser;

import static org.assertj.core.api.Assertions.assertThat;

@Test
@WithMockUser(username = "alice", authorities = "PROFILE_READ")
void withMockUserProvidesUserDetails_notOAuth2User() {
    var authentication = SecurityContextHolder.getContext()
            .getAuthentication();
    Object principal = authentication.getPrincipal();

    assertThat(authentication.isAuthenticated()).isTrue();
    assertThat(authentication.getName()).isEqualTo("alice");
    assertThat(principal).isInstanceOf(UserDetails.class);
    assertThat(principal).isNotInstanceOf(OAuth2User.class);
}
```

This is a method **inside a Spring TestContext/JUnit test class** configured with `spring-security-test`. `@WithMockUser` requires `WithSecurityContextTestExecutionListener`; with standard Spring Boot Test, the listener is registered automatically. Do not run this method as a standalone Java class without test configuration.

Similarly, `SecurityMockMvcRequestPostProcessors.user()` attaches a regular user to the Servlet request; it does not create an `OAuth2AuthenticationToken`. Escalating roles:

```java
.with(user("alice").roles("USER", "ADMIN"))
```

still does not turn the principal into an `OAuth2User`. If the controller expects `email`, `sub`, or `attributes` claims from an OAuth2 provider, switch to the test helper for the **right mechanism** instead of adding roles.

## 5. Clear OAuth2 and OIDC Controller Example

Let's define two endpoints with distinct contracts:

- `GET /account/me`: takes `OAuth2User`, returns the mocked or provider-supplied ID and email.
- `GET /account/oidc`: requires `OidcUser`, accesses OIDC-specific claims and ID Token.

```java
import org.springframework.security.core.Authentication;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

record ProfileResponse(String id, String email, String authType) {}
record OidcProfileResponse(String subject, String email) {}

@RestController
class ProfileController {
    @GetMapping("/account/me")
    ProfileResponse me(
            @AuthenticationPrincipal(errorOnInvalidType = true)
            OAuth2User user,
            Authentication authentication) {
        return new ProfileResponse(
                user.getName(),
                user.getAttribute("email"),
                authentication.getClass().getSimpleName());
    }

    @GetMapping("/account/oidc")
    OidcProfileResponse oidc(
            @AuthenticationPrincipal(errorOnInvalidType = true)
            OidcUser user) {
        return new OidcProfileResponse(
                user.getSubject(),
                user.getEmail());
    }
}
```

Both methods intentionally use `errorOnInvalidType=true` so type mismatches fail loudly. In real systems, ensure the authentication policy aligns: an endpoint requiring an OIDC principal should not be allowed with just a `UsernamePasswordAuthenticationToken` unless the controller explicitly handles it.

### HTTP Authorization Is Independent of Principal Type

Example protecting both endpoints with the `PROFILE_READ` authority:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ProfileHttpSecurity {
    @Bean
    SecurityFilterChain profileChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/account/me", "/account/oidc")
                            .hasAuthority("PROFILE_READ")
                        .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

This config chooses HTTP Basic as the **entry point** so anonymous requests receive 401 in the example. It **does not** enable real OAuth2 login redirects: the tests in the next section use `oauth2Login()`/`oidcLogin()` to simulate the **post-login state**. Production interactive OAuth2/OIDC login requires configuring `oauth2Login()`, `ClientRegistrationRepository`, and related components; do not use a post-login test to conclude that redirect/callback/token exchange were verified.

## 6. Proper MockMvc: oauth2Login() Creates an OAuth2User

`SecurityMockMvcRequestPostProcessors.oauth2Login()` from `spring-security-test` creates an `OAuth2AuthenticationToken` with an `OAuth2User` principal for the request. If the controller relies on `getAttributes()`, supply data matching the provider contract in use along with the required authorities.

### 6.1. Building a Principal with DefaultOAuth2User

```java
import java.util.List;
import java.util.Map;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.oauth2.core.user.OAuth2User;

static OAuth2User profileUser(
        String id,
        String email,
        String authority) {
    return new DefaultOAuth2User(
            List.of(new SimpleGrantedAuthority(authority)),
            Map.of("id", id, "email", email),
            "id");
}
```

The final `"id"` argument is the **name attribute key**: `getName()` reads its value from `attributes["id"]`. On other providers, the key may be `sub`, `login`, or a key normalized by a custom `OAuth2UserService`. If the mock principal lacks that name key, constructing `DefaultOAuth2User` or calling `getName()` can fail. Do not guess one universal key for all providers.

### 6.2. Testing All 200/403/401 Branches

The example below assumes a Spring Boot application scanning `ProfileController` and `ProfileHttpSecurity` from section 5, with `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-security-oauth2-client`, `spring-boot-starter-test`, and `spring-security-test` dependencies.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OAuth2ProfileMvcTest {
    @Autowired
    MockMvc mvc;

    @Test
    void oauth2UserWithReadAuthority_isResolvedByController()
            throws Exception {
        mvc.perform(get("/account/me")
                        .with(oauth2Login()
                                .oauth2User(profileUser(
                                        "provider-user-42",
                                        "alice@example.test",
                                        "PROFILE_READ"))))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id")
                        .value("provider-user-42"))
                .andExpect(jsonPath("$.email")
                        .value("alice@example.test"))
                .andExpect(jsonPath("$.authType")
                        .value("OAuth2AuthenticationToken"));
    }

    @Test
    void oauth2PrincipalWithoutReadAuthority_isForbidden()
            throws Exception {
        mvc.perform(get("/account/me")
                        .with(oauth2Login()
                                .oauth2User(profileUser(
                                        "provider-user-42",
                                        "alice@example.test",
                                        "PROFILE_WRITE"))))
                .andExpect(status().isForbidden());
    }

    @Test
    void anonymousRequest_doesNotReachProtectedController()
            throws Exception {
        mvc.perform(get("/account/me"))
                .andExpect(status().isUnauthorized());
    }
}
```

The `profileUser(...)` helper from section 6.1 must reside **inside the test class** or an imported test utility. The test uses `@SpringBootTest` and `@AutoConfigureMockMvc` to run against the real `SecurityFilterChain`, rather than `MockMvcBuilders.standaloneSetup(...)` without filters and concluding authorization works.

**Three outcomes signify three distinct things:**

1. **200:** `PROFILE_READ` is satisfied, `OAuth2User` has the right type, and the name attribute and email are read successfully by the controller.
2. **403:** the test still uses the **right OAuth2 principal type**, but lacks the authority. This isolates authorization from principal-type errors.
3. **401:** no Authentication is present when the HTTP Basic entry point requires login, so the controller is never invoked.

The 401/403 codes depend on the active filter chain policy. With form login, anonymous requests typically receive 302 to the login page; with a custom entry point, the code may differ. Crucially, do not equate a 403 result with `@AuthenticationPrincipal` returning null.

### 6.3. Using oauth2Login().attributes() When Only Claims Need Customization

When you do not need to customize the entire `OAuth2User`, Spring Security Test supports configuring the default attributes:

```java
mvc.perform(get("/account/me")
        .with(oauth2Login()
                .attributes(attributes -> {
                    attributes.put("id", "provider-user-42");
                    attributes.put("email", "alice@example.test");
                })));
```

This snippet illustrates customizing **attributes**. To test `/account/me` under section 5's config, you must also grant the `PROFILE_READ` authority, e.g., via `.authorities(...)` on the OAuth2 login post-processor or a custom `OAuth2User` as in the complete example above. If the post-processor's default name attribute key is not `id`, `getName()` may not return `provider-user-42`; when precise identity assertions are needed, a custom `DefaultOAuth2User` with an explicit key is clearer.

Do not just add an `email` claim and call the test successful if the endpoint needs to verify the **actual provider ID**. `getName()`, `getAttribute("sub")`, and `getAttribute("email")` have different semantics; choose according to your application's actual mapping.

## 7. OIDC: Use oidcLogin() When the Controller Demands OidcUser

OIDC is the user-identity layer built atop OAuth2. `OidcUser` adds an ID Token along with standard OIDC claims such as `sub` and `email`. A regular `DefaultOAuth2User` principal lacks an ID Token and cannot be cast to `OidcUser`.

For the endpoint:

```java
@GetMapping("/account/oidc")
OidcProfileResponse oidc(
        @AuthenticationPrincipal(errorOnInvalidType = true)
        OidcUser user) {
    return new OidcProfileResponse(
            user.getSubject(),
            user.getEmail());
}
```

Use `SecurityMockMvcRequestPostProcessors.oidcLogin()`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@Test
void oidcLoginExposesOidcPrincipalAndIdTokenClaims()
        throws Exception {
    mvc.perform(get("/account/oidc")
                    .with(oidcLogin()
                            .idToken(token -> token
                                    .claim("sub", "oidc-subject-77")
                                    .claim("email", "alice@example.test"))
                            .authorities(new SimpleGrantedAuthority(
                                    "PROFILE_READ"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.subject")
                    .value("oidc-subject-77"))
            .andExpect(jsonPath("$.email")
                    .value("alice@example.test"));
}
```

This snippet is a test method inside **a class with `MockMvc mvc` and a Spring context** like section 6. On the same endpoint, `oauth2Login()` only supplies a regular `OAuth2User`; `@AuthenticationPrincipal OidcUser` will not receive the right type. Just because the helper name "OAuth2 login" sounds close to "OIDC login" does not make the two principals identical.

**Do not equate an OIDC ID Token with a Resource Server JWT access token.** An ID Token proves user identity to the client, whereas a Bearer access token authorizes API calls with its own issuer/audience/scopes. `oidcLogin()` creates a mocked OIDC principal for **post-login** controller tests; it does not verify ID Token signature validation, `nonce`, authorization code exchange, or the UserInfo endpoint.

### Does OAuth2User Accept OidcUser?

Yes, because `OidcUser` extends `OAuth2User`. A controller declaring `@AuthenticationPrincipal OAuth2User` can work with both `oauth2Login()` and `oidcLogin()` if it only uses `OAuth2User` methods. However, a controller calling `OidcUser.getIdToken()` must be tested with a real OIDC principal. Changing the controller signature to the supertype just to accept a mismatched mock can hide OIDC-specific properties.

### The email Claim May Be Absent

Not every provider always returns an `email` claim, and the email may be unverified. A test providing a full `email` only covers the happy path; add cases for missing or unverified email if your application has fallback logic:

```java
import java.time.Instant;
import java.util.Map;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;

Instant now = Instant.now();
OidcIdToken idToken = new OidcIdToken(
        "fixture-only-id-token",
        now,
        now.plusSeconds(300),
        Map.of("sub", "oidc-subject-77"));

// Test uses oidcLogin().idToken(idToken).
// ID Token intentionally has sub but no email.
assertThat(idToken.getClaims()).doesNotContainKey("email");
```

This is a fixture **inside a test class**, not a valid ID Token verified by an IdP. With `oidcLogin().idToken(idToken)`, the controller must handle `getEmail() == null` per product contract rather than assuming email is always present. If you need to verify real ID Token structure/claim validation, test the protocol handler with a genuinely signed token and validator rather than relying on this fixture.

## 8. JWT Resource Server: jwt() Is Not Equivalent to oauth2Login()

An application may also have a controller like:

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;

@GetMapping("/api/token-subject")
String tokenSubject(@AuthenticationPrincipal Jwt jwt) {
    return jwt.getSubject();
}
```

This endpoint expects a `Jwt` from a `JwtAuthenticationToken` produced by an OAuth2 Resource Server. `@WithMockUser` is unsuitable, and `oauth2Login()` and `oidcLogin()` are **also the wrong type**, even though an OIDC ID Token is typically a JWT underneath.

For MockMvc, use:

```java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;

mvc.perform(get("/api/token-subject")
        .with(jwt().jwt(token -> token
                .subject("resource-user-42"))))
        .andExpect(status().isOk())
        .andExpect(content().string("resource-user-42"));
```

This snippet assumes the endpoint is protected by Spring Security and permits the test JWT Authentication; if the chain requires `SCOPE_*`, grant the matching authority. `jwt()` **does not decode or verify the signature of a real bearer token**, nor does it validate issuer/audience/expiry with the production `JwtDecoder`. Signature tests require sending a genuinely signed JWT via the `Authorization: Bearer ...` header against a real decoder/test JWKS server according to the test's goal.

## 9. @AuthenticationPrincipal(expression = ...) Also Needs the Right Type

A controller may access a claim using Spring Expression Language:

```java
@GetMapping("/account/email")
String email(
        @AuthenticationPrincipal(
                expression = "attributes['email']")
        String email) {
    return email;
}
```

The expression `attributes['email']` is evaluated **on the principal**, not on `Authentication`. If the principal is `DefaultOAuth2User`, the `attributes` property is valid. If the test uses `@WithMockUser`, the principal is a `UserDetails` without an OAuth2User `attributes` map: evaluating the expression can fail rather than simply returning `null`.

With OIDC, you might read `email` via `OidcUser.getEmail()` or attributes depending on the contract. With a JWT Resource Server, you can use an expression on `Jwt` matching its claim API, rather than copying `attributes['email']` verbatim from `OAuth2User`. Each principal type has its own properties and methods; the test must match the type the controller actually expects.

**Syntax note:** `errorOnInvalidType` checks the **final result type** after applying the expression. It is not a mechanism that automatically converts a `UserDetails` into an `OAuth2User`, nor does it resolve a nonexistent SpEL property.

## 10. Systematic Diagnostic Workflow: Is the Bug in the Filter, Principal, or Claims?

When an OAuth2 controller "does not see the user," do not randomly tweak multiple security configs and re-run on luck. Determine **which layer the request stopped at**.

```mermaid
flowchart TD
    A["Test /account/me fails"] --> B{"First HTTP response/exception?"}
    B -- "401 or login redirect" --> C["Check whether Authentication reached the request"]
    B -- "403" --> D["Check SecurityFilterChain and authorities before controller"]
    B -- "NPE or ClassCastException" --> E["Inspect Authentication.getPrincipal().getClass()"]
    B -- "200 but wrong email/id" --> F["Check attributes, ID Token, name attribute key"]
    E --> G{"Is principal OAuth2User/OidcUser?"}
    G -- No --> H["Replace @WithMockUser with oauth2Login/oidcLogin"]
    G -- Yes --> F
    H --> I["Re-run positive + negative tests"]
    C --> I
    D --> I
    F --> I
```

### Step 1 — Confirm the Test Passes Through the Real Filter Chain

With `@SpringBootTest` and `@AutoConfigureMockMvc`, Spring Boot automatically wires security filters into `MockMvc`. If building the client manually, use a context with Spring Security:

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.context.WebApplicationContext;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

import static org.springframework.security.test.web.servlet.setup
        .SecurityMockMvcConfigurers.springSecurity;

@Autowired
WebApplicationContext webApplicationContext;

MockMvc mvc;

@BeforeEach
void setUp() {
    mvc = MockMvcBuilders
            .webAppContextSetup(webApplicationContext)
            .apply(springSecurity())
            .build();
}
```

This snippet is a **member inside a test class**, not a standalone class. With `@WebMvcTest`, make sure the Spring MVC slice imports the security config under test. If the test configuration uses `@AutoConfigureMockMvc(addFilters = false)`, you may accidentally bypass security filters and receive HTTP 200 even when production requires 401/403.

`MockMvcBuilders.standaloneSetup(controller)` is fine for simple MVC unit tests, but **does not automatically set up `SecurityFilterChain` and Spring Security argument resolution like the real environment**. To test Spring Security Test integration, prefer `webAppContextSetup(...).apply(springSecurity())` or the equivalent Spring Boot setup.

### Step 2 — Separate Authentication from Authorization

First mock the right principal type **and** grant a valid authority. If the request returns 200, keep the same principal and remove/change the authority to expect 403. That proves the filter chain enforces permissions.

If you only change `@WithMockUser(roles="ADMIN")` to `@WithMockUser(roles="USER")` and the controller continues throwing an NPE, you still haven't fixed the **principal type**. Conversely, fixing `OAuth2User` to the right type and getting 403 indicates a security rule is denying access before the controller.

### Step 3 — Inspect the Request's Authentication at the Right Time

When debugging, observe:

```java
Authentication authentication =
        SecurityContextHolder.getContext().getAuthentication();

System.out.println(authentication.getClass().getName());
System.out.println(authentication.getPrincipal().getClass().getName());
System.out.println(authentication.getAuthorities());
```

Use this snippet **only in a safe location handling the Servlet request or inside a test with a valid context**. Do not assume reading `SecurityContextHolder` from the test thread **after** `mockMvc.perform(...)` will always show the request's Authentication: the filter chain may have cleared `SecurityContext` at the end of the request. When needed, use a debugger, a test-only interceptor/handler, or assertions within request scope.

Do not log raw access tokens, ID Tokens, bearer cookies, private emails, or full sensitive claims to CI pipelines. For type errors, **class names and authority names** are usually enough to identify the wrong branch; enable debug logging only temporarily and keep data limited.

### Step 4 — Check Where Claims Are Created and Read

For `OAuth2User`, set the attribute name matching how the application reads it:

```java
OAuth2User principal = new DefaultOAuth2User(
        List.of(new SimpleGrantedAuthority("PROFILE_READ")),
        Map.of(
                "id", "provider-user-42",
                "email", "alice@example.test"),
        "id");

assertThat(principal.getName())
        .isEqualTo("provider-user-42");
assertThat(principal.<String>getAttribute("email"))
        .isEqualTo("alice@example.test");
```

In production, user attributes may pass through a custom `OAuth2UserService` to normalize email and ID. The `oauth2Login()` test post-processor does not call an HTTP UserInfo endpoint or execute your production service's custom mapping. If you need to test that converter/mapper logic itself, write direct unit tests for `OAuth2UserService` and integration tests through a real login flow with an IdP stub.

### Step 5 — Match the HTTP Result to the Root Exception

| Observation from test | What to check next |
|---|---|
| `status().isUnauthorized()` | Is `SecurityContext` present? Are the Authorization header/cookie/entry point correct? |
| `status().isForbidden()` | Do the authorities in `OAuth2AuthenticationToken` match `hasAuthority`/`hasRole` rules? |
| Servlet exception from `ClassCastException` | `@AuthenticationPrincipal(errorOnInvalidType=true)` with a wrong `UserDetails`/`Jwt` principal? |
| `NullPointerException` at `getAttribute` | `OAuth2User` parameter resolved to null? Check default behavior and Authentication type. |
| Null email while `user.getName()` is right | Email claim missing or unmapped; this is **not necessarily a principal type mismatch**. |
| OIDC `getIdToken()` missing | Test used regular `oauth2Login` instead of `oidcLogin`, or custom OidcUser test lacks token. |
| Test returns 200 when security should block | Using `standaloneSetup`/`addFilters=false` or security config excluded from slice? |

A good HTTP test suite needs **both allowed and denied cases**. If every request returns 403, you don't know if the principal is right yet; if every request returns 200, security filters might not be active.

## 11. WebFlux: Use Reactive mockOAuth2Login()/mockOidcLogin()

On WebFlux, controllers can still accept `@AuthenticationPrincipal OAuth2User` or `OidcUser`, but attaching authentication to `WebTestClient` differs from Servlet. **Do not use** `MockMvc`'s `SecurityMockMvcRequestPostProcessors.oauth2Login()` for Reactive requests.

| Servlet/MockMvc | WebFlux/WebTestClient |
|---|---|
| `.with(oauth2Login())` | `.mutateWith(mockOAuth2Login())` |
| `.with(oidcLogin())` | `.mutateWith(mockOidcLogin())` |
| `.with(jwt())` | `.mutateWith(mockJwt())` |
| `.with(user("alice"))` | `.mutateWith(mockUser("alice"))` |
| `MockMvcBuilders...apply(springSecurity())` | `WebTestClient.bindToApplicationContext(context).apply(springSecurity())` |
| Per-request Servlet `SecurityContextHolder` | Reactive `SecurityContext` in Reactor context |

### Illustrative SecurityWebFilterChain and Reactive Controller

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveProfileSecurity {
    @Bean
    SecurityWebFilterChain profileChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/reactive/account/**")
                            .hasAuthority("PROFILE_READ")
                        .anyExchange().denyAll())
                .httpBasic(Customizer.withDefaults())
                .build();
    }
}
```

```java
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
class ReactiveProfileController {
    @GetMapping("/reactive/account/me")
    Mono<ProfileResponse> me(
            @AuthenticationPrincipal(errorOnInvalidType = true)
            OAuth2User user) {
        return Mono.just(new ProfileResponse(
                user.getName(),
                user.getAttribute("email"),
                "ReactiveOAuth2User"));
    }
}
```

Here `ProfileResponse` is the record from section 5, reused in the Reactive example. Just like Servlet, the method requires `OAuth2User`, so regular `mockUser()` does not produce the right principal even with sufficient authorities.

### WebTestClient with the Right OAuth2 Principal

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.mockOAuth2Login;
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.springSecurity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
class ReactiveOAuth2ProfileTest {
    @Autowired ApplicationContext context;

    WebTestClient client;

    @BeforeEach
    void setUp() {
        client = WebTestClient.bindToApplicationContext(context)
                .apply(springSecurity())
                .configureClient()
                .build();
    }

    @Test
    void oauth2UserIsCorrectlyResolved() {
        client.mutateWith(mockOAuth2Login()
                        .oauth2User(profileUser(
                                "provider-user-42",
                                "alice@example.test",
                                "PROFILE_READ")))
                .get()
                .uri("/reactive/account/me")
                .exchange()
                .expectStatus().isOk()
                .expectBody()
                .jsonPath("$.id")
                .isEqualTo("provider-user-42")
                .jsonPath("$.email")
                .isEqualTo("alice@example.test");
    }
}
```

This test pattern assumes the Spring Boot app **runs WebFlux** with the Reactive controller and security chain above; do not mix in a Servlet controller/`SecurityFilterChain` and expect identical behavior. The `profileUser` helper from section 6.1 must be placed in the test class or an importable utility.

If the controller requires `OidcUser`, switch to `mockOidcLogin()` and provide the necessary ID Token/UserInfo claims. With `WebTestClient.bindToServer()` hitting a real HTTP server, `mockOAuth2Login()` attached to the test client **does not inject a SecurityContext into the server**; you must perform a real login or send a valid server session/cookie/token.

In Reactive code, manually calling `SecurityContextHolder.getContext().setAuthentication(...)` on the JUnit thread does not guarantee the principal appears inside the Reactor pipeline. Use `SecurityMockServerConfigurers` or `ReactiveSecurityContextHolder.withAuthentication(...)` for isolated Publisher unit tests.

## 12. When Many OAuth2 Tests Are Needed: Reusable Fixtures That Preserve Type

If dozens of test classes use `DefaultOAuth2User`, do not copy hard-to-read attribute maps everywhere. You can build a shared **test fixture factory**:

```java
import java.util.List;
import java.util.Map;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.oauth2.core.user.OAuth2User;

final class OAuth2UserFixtures {
    private OAuth2UserFixtures() {}

    static OAuth2User reader(String providerId) {
        return new DefaultOAuth2User(
                List.of(new SimpleGrantedAuthority("PROFILE_READ")),
                Map.of(
                        "id", providerId,
                        "email", providerId + "@example.test"),
                "id");
    }

    static OAuth2User withoutProfilePermission(String providerId) {
        return new DefaultOAuth2User(
                List.of(new SimpleGrantedAuthority("PROFILE_WRITE")),
                Map.of(
                        "id", providerId,
                        "email", providerId + "@example.test"),
                "id");
    }
}
```

Then:

```java
mvc.perform(get("/account/me")
        .with(oauth2Login().oauth2User(
                OAuth2UserFixtures.reader("user-42"))))
        .andExpect(status().isOk());
```

Fixtures should express **meaningful authentication mechanisms and permissions**. Do not create a factory that grants `ROLE_ADMIN` or every `SCOPE_*` to every user, as negative tests can easily turn into false positives.

### Using @WithSecurityContext If Custom Annotations Are Required

When a project wants annotation syntax across many methods, you can create a meta-annotation with `@WithSecurityContext` and a `WithSecurityContextFactory` returning the right `OAuth2AuthenticationToken`:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.List;
import java.util.Map;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.client.authentication
        .OAuth2AuthenticationToken;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.test.context.support.WithSecurityContext;
import org.springframework.security.test.context.support
        .WithSecurityContextFactory;

@Target({ElementType.METHOD, ElementType.TYPE})
@Retention(RetentionPolicy.RUNTIME)
@WithSecurityContext(factory =
        WithTestOAuth2UserFactory.class)
@interface WithTestOAuth2User {
    String id() default "provider-user-42";
}

final class WithTestOAuth2UserFactory
        implements WithSecurityContextFactory<WithTestOAuth2User> {
    @Override
    public SecurityContext createSecurityContext(
            WithTestOAuth2User annotation) {
        var user = new DefaultOAuth2User(
                List.of(new SimpleGrantedAuthority("PROFILE_READ")),
                Map.of(
                        "id", annotation.id(),
                        "email", "alice@example.test"),
                "id");

        var authentication = new OAuth2AuthenticationToken(
                user,
                user.getAuthorities(),
                "test");
        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(authentication);
        return context;
    }
}
```

In a Spring TestContext with `WithSecurityContextTestExecutionListener`, a test method can use:

```java
@Test
@WithTestOAuth2User(id = "provider-user-77")
void profileCanReadAuthenticatedOAuth2Principal()
        throws Exception {
    mvc.perform(get("/account/me"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id")
                    .value("provider-user-77"));
}
```

The factory above handles **Authentication and principal**, and does not automatically create an `OAuth2AuthorizedClient` or token data stored in an authorized-client repository. If the controller also uses `@RegisteredOAuth2AuthorizedClient`, create the corresponding fixture or use a post-processor that provides the appropriate authorized-client state. Do not turn a simple annotation into an unverified simulation of the entire OAuth2 protocol.

**Choose an appropriate level of simplicity:** For 1–2 tests, `.with(oauth2Login())` or `.with(oidcLogin())` is much clearer than building a custom annotation. Only use a factory when there is a consistent, reusable fixture contract and the factory itself has been tested.

## 13. Switching to the Right Principal Type Does Not Mean the Login Protocol Was Tested

A post-login controller test needs an Authentication of the right type; it **cannot** verify the OAuth2/OIDC steps that a browser and authorization server perform.

| Goal | Suitable test | What remains unproven if only mocking the principal |
|---|---|---|
| Controller reads `OAuth2User` and email | `MockMvc.with(oauth2Login())` | HTTP redirect to IdP, callback, token exchange. |
| Controller reads `OidcUser` and ID Token claims | `MockMvc.with(oidcLogin())` | `nonce`, ID Token signature, issuer/audience, claim validation. |
| API endpoint reads JWT access token | `MockMvc.with(jwt())` | JWT signature, JWKS rotation, real bearer authentication. |
| Method security after OAuth2 login | Keep real bean; `oauth2Login()` and 200/403 assertions | Whether the OAuth2 client/IdP actually creates a user like the mock. |
| Real OAuth2 login flow | HTTP login redirect + callback with test IdP | Only proven when going through real filters and HTTP endpoints in tests. |
| Custom `OAuth2UserService` mapping | Unit test user service + mock IdP integration | Passing attribute maps via `oauth2Login()` skips service mapping. |

For a real OAuth2 flow, you must verify session-bound `state`, valid/invalid callbacks, token endpoint responses, provider errors, cookies/`SecurityContext` after callback, and only then call the controller endpoint. For OIDC, you must also check ID Token/`nonce`/claim validation. Clearly separate **post-login tests** from **login protocol tests**; both have distinct goals and should coexist in a regression suite.

### What If a Controller Accepts Multiple Authentication Mechanisms?

If the same endpoint accepts form login, OAuth2 login, and bearer JWT, `@AuthenticationPrincipal OAuth2User` is too narrow a contract. Do not coerce both `UserDetails` and `Jwt` into `OAuth2User` just to keep one controller:

- Normalize identity via a **domain principal adapter** at the security layer, produced consistently from each authentication mechanism.
- Or have the controller take `Authentication` and delegate to a dedicated service converting each subtype into an internal `CurrentUser`, with tests for unsupported branches.
- Or split routes/controllers by authentication mechanism if security policies and claim contracts differ.

Avoid scattering `instanceof` checks across many controllers without clearly defining which principals are accepted and where trusted data originates. With JWT/OIDC, the `sub` claim should be scoped with the right issuer/tenant when mapping to an internal user; two different providers can issue the same `sub` string.

## 14. Minimum Test Matrix to Prevent Regressions

| Test case | Mock mechanism | Expected principal | Outcome |
|---|---|---|---|
| A. Valid OAuth2 profile | `oauth2Login()` + `PROFILE_READ` | `OAuth2User` | **200**, correct ID/email. |
| B. OAuth2 insufficient authority | `oauth2Login()` + `PROFILE_WRITE` | `OAuth2User` | **403**, protected business logic not invoked. |
| C. Unauthenticated | No post-processor | No valid principal | **401** with the example Basic entry point. |
| D. Regular user in OAuth2 controller | `@WithMockUser` + sufficient authority | `UserDetails`, wrong type | Mismatch evidence: `null` or exception, **do not** treat as a valid 200 test. |
| E. Valid OIDC profile | `oidcLogin()` + `PROFILE_READ` | `OidcUser` | **200**, subject/email per fixture. |
| F. Regular OAuth2 calling OIDC-only controller | `oauth2Login()` | `OAuth2User`, not OidcUser | Type mismatch detected, cannot read ID Token. |
| G. JWT Resource Server | `jwt()` with right claim/authority | `Jwt` | Controller receives JWT, not OAuth2User. |
| H. Missing `email` attribute | OAuth2/OIDC fixture without email | Right type, missing data | Controller handles missing claim per contract, no accidental NPE. |
| I. Wrong `nameAttributeKey` | `DefaultOAuth2User` mapped wrongly | `OAuth2User` without expected name | Caught by ID/provider mapping tests. |
| J. Reactive OAuth2 profile | `mockOAuth2Login()` | `OAuth2User` in Reactor context | **200** when authorized, 403 when lacking authority. |
| K. Real login protocol | HTTP redirect/callback with test IdP | Authentication created by login filter | Verifies `state`/`nonce`/token/claims as required. |

Adapt this matrix to your real security policy rather than assuming every project uses `PROFILE_READ` or HTTP Basic. However, keep at least one **right type + right authority** case, one **right type + missing authority** case, and one check proving **a regular principal type does not fit the OAuth2 controller**. With only negative cases, a filter blocking all requests could create a false-green suite.

## 15. Troubleshooting Checklist

- [ ] Read the controller signature: `@AuthenticationPrincipal OAuth2User`, `OidcUser`, `Jwt`, or `UserDetails`?
- [ ] Identified the exact `Authentication.getClass()` and `Authentication.getPrincipal().getClass()` inside the request?
- [ ] Not confusing `@WithMockUser`/`user()` with an `OAuth2User`, even when authorities match.
- [ ] Servlet OAuth2 controllers use `SecurityMockMvcRequestPostProcessors.oauth2Login()` or a properly typed custom `OAuth2AuthenticationToken`.
- [ ] OIDC-only controllers use `oidcLogin()` with required ID Token claims; not regular `OAuth2User`.
- [ ] Resource Server controllers expecting JWT use `jwt()`, not `oidcLogin()` in place of a Bearer Access Token.
- [ ] If using `DefaultOAuth2User`, the name attribute key is accurate and attributes follow the provider contract.
- [ ] Distinguished 401/302 (unauthenticated), 403 (insufficient authority), and NPE/ClassCastException (wrong principal type).
- [ ] `MockMvc` is wired to the real Spring Security filter chain; filters are not disabled and the MVC slice isn't missing config.
- [ ] If using `@AuthenticationPrincipal(expression = ...)`, the expression matches the real principal type.
- [ ] Have both an authorized case returning 200 and an unauthorized case being rejected; did not just tweak the mock to pass one request.
- [ ] Not reading `SecurityContextHolder` at the wrong time and mistaking it for missing request Authentication.
- [ ] Reactive tests use `WebTestClient` with `mockOAuth2Login()/mockOidcLogin()` and Reactor context, not Servlet post-processors.
- [ ] Separated post-login controller tests from real OAuth2/OIDC login protocol and JWT/ID Token signature tests.
- [ ] No raw tokens/sensitive claims logged during debugging; fixtures contain no production credentials.

**Conclusion:** A wrong principal type error does not necessarily come from not being logged in. `@WithMockUser` authenticates a regular user with `UserDetails`, whereas OAuth2/OIDC controllers require `OAuth2User` or `OidcUser` with matching claims. Fix the **test authentication mechanism** with `oauth2Login()` or `oidcLogin()`, preserve intentional authorization rules, test both 200 and 403 branches, and use `jwt()` only when the endpoint is genuinely a Resource Server. Having the right principal type makes controller tests trustworthy; verifying the real protocol requires a separate test suite.
