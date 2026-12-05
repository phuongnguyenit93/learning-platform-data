# Customizing Attributes, Authorities, and Identifying Attributes in OAuth2/OIDC Login

## 1. Real-World Problem and Objectives

A Spring Security application allows users to log in through an Identity Provider (IdP). After login, the application needs to display a name, look up an internal account, and decide who can view reports or administer the system. However, the data returned by the IdP may not match the application's user model:

- Provider A returns `sub`, `name`, and `email`; Provider B also returns `user_name` or `employee_id`.
- Permissions may live in the access token's `scope`, an `app_roles` claim in the ID Token, UserInfo, or an internal system.
- One screen wants to display `preferred_username`, while a stable identifier key should rely on `iss` and `sub`.
- Controllers and the authorization layer must test cases with permissions, missing permissions, missing claims, and multiple providers.

In the **SPRING_SECURITY_TESTING** module, we use `spring-security-test` to verify these scenarios at the HTTP level. The focus of this lesson is **OAuth2/OIDC login on Servlet with MockMvc**, while also showing the Reactive/WebFlux equivalent with WebTestClient. The lesson does not assume that a mock principal went through an authorization code exchange with an IdP.

After this lesson, learners will be able to:

1. Distinguish `OAuth2User.getAttributes()`, `OidcIdToken`/`OidcUserInfo` claims, and `Authentication.getAuthorities()`.
2. Choose the principal's identifying attribute while keeping the internal account linking key safe.
3. Construct OAuth2/OIDC principals with custom attributes, claims, and authorities in tests.
4. Use MockMvc to verify access allowed or denied based on the authorities actually attached to `Authentication`.
5. Test claim-to-authority mapping logic separately; understand why mock `oauth2Login()`/`oidcLogin()` does not automatically test the entire production mapping pipeline.

## 2. Three Things Not to Confuse

### 2.1. Attributes and OIDC Claims Are User Data

In OAuth2 Login without OpenID Connect, the principal is typically `OAuth2User`. Data received from UserInfo is represented as a `Map<String, Object>`:

```java
String providerId = user.getAttribute("sub");
String displayName = user.getAttribute("name");
String email = user.getAttribute("email");
```

In OIDC, the principal is `OidcUser` (which is also an `OAuth2User`). It can access each source separately:

```java
String subject = oidcUser.getIdToken().getSubject();
String issuer = oidcUser.getIdToken().getIssuer().toString();
String email = oidcUser.getEmail();

// UserInfo may not be present in some configurations.
OidcUserInfo info = oidcUser.getUserInfo();
String department = info == null ? null : info.getClaimAsString("department");
```

The **ID Token** proves identity to the OIDC client; the **access token** is used when calling protected resources. Do not use an access token in place of an ID Token to prove OIDC login. The fact that a claim exists in `getAttributes()` does not mean it has been chosen as the identifying key or as an authority in Spring Security.

### 2.2. Authorities Are the Input to Authorization Decisions

Spring Security applications typically check `GrantedAuthority#getAuthority()` strings:

| Component | Example | Meaning in the Application |
| --- | --- | --- |
| Attribute | `email = "user@example.test"` | Profile information; does not automatically grant permissions |
| ID Token claim | `app_roles = ["report-viewer"]` | Data source usable for mapping once trusted and validated |
| Scope-derived authority | `SCOPE_profile` | Authority representing a scope; not synonymous with an admin role |
| Role authority | `ROLE_REPORT_VIEWER` | String checked by `hasRole("REPORT_VIEWER")` |
| Custom authority | `reports:read` | Used directly with `hasAuthority("reports:read")` |

`hasRole("ADMIN")` looks for `ROLE_ADMIN` by default; `hasAuthority("ADMIN")` looks for the exact string `ADMIN`. An attribute named `role` or an `app_roles` claim **does not automatically become** `ROLE_*`. Explicit mapping is required.

### 2.3. The Principal Name Is Not Necessarily a Durable Identifier

`Authentication.getName()` in OAuth2 Login usually comes from `OAuth2User.getName()`. `DefaultOAuth2User` uses the configured `nameAttributeKey`; `DefaultOidcUser` usually uses `sub` by default but can take another claim name.

| Value | Suitable For | Warning |
| --- | --- | --- |
| `preferred_username`, `user_name` | Display or getting a login name per IdP contract | Can change over time |
| `email` | Contact, display | Can change or be reassigned; `email_verified` does not guarantee immutability |
| `sub` | Identifying the subject within an OIDC issuer/client context | Do not treat `sub` as unique across all IdPs |
| `iss` + `sub` | OIDC identity linking key in systems using multiple issuers | Requires verifying the ID Token in a real flow and accounting for multi-client/pairwise subject data conventions |
| Internal user ID | Authorization and internal data after linking | Must be mapped from a verified IdP identity |

When a company uses multiple IdPs, storing only `sub` can cause identifier collisions across two issuers. In OIDC, a common design is to link by the **issuer + subject** pair and map it to an internal user ID. Changing `getName()` to `preferred_username` for display **should not automatically change the account linking key**.

## 3. Mapping Flow in a Real Application

```mermaid
flowchart LR
    A["OAuth2/OIDC provider"] --> B["Authorization Code + token"]
    B --> C["OAuth2UserService / OidcUserService"]
    C --> D["OAuth2User / OidcUser"]
    D --> E["GrantedAuthoritiesMapper"]
    E --> F["OAuth2AuthenticationToken"]
    F --> G["SecurityContext"]
    G --> H["Authorization rules"]
```

Configuration points serve different purposes:

| Need | Configuration Point |
| --- | --- |
| Choose the principal name for OAuth2 UserInfo | `ClientRegistration.providerDetails.userInfoEndpoint.userNameAttributeName` |
| Add, normalize, or filter attributes after calling UserInfo | `OAuth2UserService<OAuth2UserRequest, OAuth2User>` |
| Customize the OIDC user from ID Token and UserInfo | `OAuth2UserService<OidcUserRequest, OidcUser>`, typically delegating to `OidcUserService` |
| Transform authorities from data already on the principal | `GrantedAuthoritiesMapper` |
| Look up permissions from another system using an access token | Delegating `OAuth2UserService`/`OidcUserService`, with clear timeouts and error policies |
| Simulate an authenticated HTTP request in tests | `oauth2Login()` and `oidcLogin()` from `spring-security-test` |

Example of choosing a UserInfo attribute as the principal name for the `partner` provider (placed in Spring Boot configuration):

```yaml
spring:
  security:
    oauth2:
      client:
        provider:
          partner:
            user-name-attribute: user_name
```

This configuration must sit on the `ClientRegistration` tied to the appropriate provider, and the `user_name` claim must actually be returned. It applies primarily to the OAuth2 UserInfo principal name; for OIDC, check how `OidcUserService` builds `DefaultOidcUser` and prefer the durable identifier `sub` for account linking.

A Servlet `SecurityFilterChain` can protect two endpoints by authority as follows:

```java
@Bean
SecurityFilterChain security(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/api/profile/admin")
                .hasAuthority("ROLE_ADMIN")
            .requestMatchers("/api/profile/**")
                .authenticated()
            .anyRequest().permitAll())
        .oauth2Login(Customizer.withDefaults())
        .build();
}
```

To try a mapping strategy in the **real login flow**, you can register a `GrantedAuthoritiesMapper`:

```java
@Bean
GrantedAuthoritiesMapper appAuthorities() {
    return sourceAuthorities -> {
        Set<GrantedAuthority> mapped =
            new LinkedHashSet<>(sourceAuthorities);

        for (GrantedAuthority source : sourceAuthorities) {
            if (source instanceof OidcUserAuthority oidc) {
                // Only use this claim when the IdP is trusted
                // and the issuer/client contract defines app_roles.
                Object claim = oidc.getIdToken().getClaim("app_roles");
                if (claim instanceof Collection<?> roles
                        && roles.contains("report-viewer")) {
                    mapped.add(new SimpleGrantedAuthority(
                        "ROLE_REPORT_VIEWER"));
                }
            }
        }
        return mapped;
    };
}
```

The mapper above preserves existing authorities and only adds `ROLE_REPORT_VIEWER` when a valid claim contains an allowed value. If mapping permissions for multiple tenants, verify the issuer, client, and tenant that the application accepts; **do not map admin privileges merely because the string "admin" appears in an arbitrary attribute**.

In Spring Security Servlet, you can wire the mapper explicitly with:

```java
http.oauth2Login(oauth2 -> oauth2
    .userInfoEndpoint(userInfo -> userInfo
        .userAuthoritiesMapper(appAuthorities())));
```

Here `appAuthorities()` represents the defined mapper bean/method. In an application with its own configuration, inject the mapper bean rather than instantiating a duplicate outside the container. For mappings that call external APIs or databases, use an appropriate `OAuth2UserService`/`OidcUserService`, enforce timeouts, and handle errors according to policy.

## 4. Preparing Endpoints for Testing with MockMvc

Suppose a Servlet Spring Boot application has `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-client`, `spring-boot-starter-test`, and `spring-security-test`. In Spring Boot 3.x, you can declare:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-security'
    implementation 'org.springframework.boot:spring-boot-starter-oauth2-client'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.security:spring-security-test'
}
```

In the test context, at least one `ClientRegistration` is needed (a mock provider dedicated to tests can be declared) so the application's `oauth2Login()` can initialize. For example:

```yaml
# application-test.yml: mock addresses, no IdP calls when using mock login
spring:
  security:
    oauth2:
      client:
        registration:
          demo:
            client-id: demo-client
            client-secret: test-only
            authorization-grant-type: authorization_code
            redirect-uri: "{baseUrl}/login/oauth2/code/{registrationId}"
            scope: profile
        provider:
          demo:
            authorization-uri: https://idp.example.test/authorize
            token-uri: https://idp.example.test/token
            user-info-uri: https://idp.example.test/userinfo
            user-name-attribute: sub
```

These are mock settings for the test, **not a real IdP**. With Spring Boot 4.x, starters for MVC testing may be split into separate modules and the `@AutoConfigureMockMvc` auto-configuration import package differs from Boot 3; use the API corresponding to your project's version.

Create endpoints to observe identity and permissions:

```java
@RestController
class ProfileController {

    @GetMapping("/api/profile/name")
    String name(Authentication authentication) {
        return authentication.getName();
    }

    @GetMapping("/api/profile/external-id")
    String externalId(@AuthenticationPrincipal OAuth2User user) {
        return user.getAttribute("external_id");
    }

    @GetMapping("/api/profile/oidc-sub")
    String oidcSubject(@AuthenticationPrincipal OidcUser user) {
        return user.getIdToken().getSubject();
    }

    @GetMapping("/api/profile/admin")
    String admin() {
        return "admin access granted";
    }
}
```

The controller above only acts as a probe in this lesson. Every `/api/profile/**` endpoint requires login per the `SecurityFilterChain` in section 3; `/api/profile/admin` additionally requires `ROLE_ADMIN`. In a real system, you can place equivalent requirements at method security using `@PreAuthorize`.

## 5. MockMvc: Simulating OAuth2 Login with Custom Attributes

Instead of creating a `UsernamePasswordAuthenticationToken` with `@WithMockUser`, use `oauth2Login()` so the request carries an `OAuth2User` principal and an `OAuth2AuthenticationToken`. The following tests use `@SpringBootTest`, `@AutoConfigureMockMvc`, and the configuration from sections 3–4:

```java
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.user.DefaultOAuth2User;
import org.springframework.security.oauth2.core.user.OAuth2User;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oauth2Login;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OAuth2ProfileTest {
    @Autowired MockMvc mvc;

    @Test
    void customAttributeIsAvailableToController() throws Exception {
        mvc.perform(get("/api/profile/external-id")
                .with(oauth2Login()
                    .attributes(attrs ->
                        attrs.put("external_id", "person-104"))))
            .andExpect(status().isOk())
            .andExpect(content().string("person-104"));
    }

    @Test
    void merelyAddingUserNameAttributeDoesNotChangePrincipalName()
            throws Exception {
        // The default test helper still selects "sub" as the name attribute.
        mvc.perform(get("/api/profile/name")
                .with(oauth2Login()
                    .attributes(attrs ->
                        attrs.put("user_name", "alice.remote"))))
            .andExpect(status().isOk())
            .andExpect(content().string("user"));
    }

    @Test
    void customNameAttributeUsesConfiguredKey() throws Exception {
        OAuth2User custom = new DefaultOAuth2User(
            AuthorityUtils.createAuthorityList("SCOPE_profile"),
            Map.of("user_name", "alice.remote",
                   "external_id", "person-104"),
            "user_name"
        );

        mvc.perform(get("/api/profile/name")
                .with(oauth2Login().oauth2User(custom)))
            .andExpect(status().isOk())
            .andExpect(content().string("alice.remote"));
    }

    @Test
    void adminAuthorityGrantsAccess() throws Exception {
        mvc.perform(get("/api/profile/admin")
                .with(oauth2Login().authorities(
                    new SimpleGrantedAuthority("ROLE_ADMIN"))))
            .andExpect(status().isOk())
            .andExpect(content().string("admin access granted"));
    }

    @Test
    void scopeDoesNotImplyAdminRole() throws Exception {
        mvc.perform(get("/api/profile/admin")
                .with(oauth2Login().authorities(
                    new SimpleGrantedAuthority("SCOPE_profile"))))
            .andExpect(status().isForbidden());
    }
}
```

**Analyzing the assertions:**

- `attributes(...)` adds/edits data on the mock principal; the controller genuinely reads it from `@AuthenticationPrincipal OAuth2User`.
- Having `user_name` in attributes **does not automatically change** `OAuth2User.getName()`; the third example must construct a `DefaultOAuth2User` with the identifying key `user_name`.
- `authorities(...)` creates the authority set for the test request. `ROLE_ADMIN` satisfies `hasAuthority("ROLE_ADMIN")`; `SCOPE_profile` does not.
- `oauth2Login()` also provides a mock `OAuth2AuthorizedClient` in the test repository for code that retrieves an authorized client; do not infer that the mock access token was verified by an IdP.

If a controller only uses `Principal#getName()` without depending on the OAuth2 API, `@WithMockUser` is still suitable for a simple authorization test. When code uses `OAuth2User`, `OidcUser`, or custom claims, use the OAuth2/OIDC helper matching the principal type.

## 6. MockMvc: OIDC Login with ID Token, UserInfo, and Principal Name

With OIDC, claim sources must be clearly distinguished: the ID Token carries `sub` and identity-authentication claims; UserInfo returns additional profile data. `oidcLogin()` in `spring-security-test` lets you customize each part:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.user.DefaultOidcUser;
import org.springframework.security.oauth2.core.oidc.user.OidcUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.oidcLogin;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OidcProfileTest {
    @Autowired MockMvc mvc;

    @Test
    void subjectComesFromMockIdToken() throws Exception {
        mvc.perform(get("/api/profile/oidc-sub")
                .with(oidcLogin().idToken(id ->
                    id.claim("sub", "issuer-subject-204"))))
            .andExpect(status().isOk())
            .andExpect(content().string("issuer-subject-204"));
    }

    @Test
    void userInfoCanContainExtraAttributes() throws Exception {
        mvc.perform(get("/api/profile/external-id")
                .with(oidcLogin()
                    .userInfo(info ->
                        info.claim("external_id", "staff-902"))))
            .andExpect(status().isOk())
            .andExpect(content().string("staff-902"));
    }

    @Test
    void explicitOidcUserChoosesDisplayNameClaim() throws Exception {
        OidcIdToken token = OidcIdToken.withTokenValue("id-token-for-test")
            .claim("sub", "issuer-subject-204")
            .claim("preferred_username", "alice.display")
            .build();
        OidcUser custom = new DefaultOidcUser(
            AuthorityUtils.createAuthorityList("SCOPE_openid"),
            token,
            "preferred_username");

        mvc.perform(get("/api/profile/name")
                .with(oidcLogin().oidcUser(custom)))
            .andExpect(status().isOk())
            .andExpect(content().string("alice.display"));

        mvc.perform(get("/api/profile/oidc-sub")
                .with(oidcLogin().oidcUser(custom)))
            .andExpect(status().isOk())
            .andExpect(content().string("issuer-subject-204"));
    }
}
```

The last two assertions show that **principal name** and **ID Token subject** are two separate concepts. For non-OIDC OAuth2 Login, use `DefaultOAuth2User`; for OIDC, use `DefaultOidcUser` to keep the ID Token, UserInfo, and name claim consistent.

When testing combinations of claims, create transparent fixtures:

| Case | Fixture | What to Assert |
| --- | --- | --- |
| Has `preferred_username` | Add claim to ID Token | Display name is right when custom principal selects this claim |
| Missing `preferred_username` | ID Token has only `sub` | Application has a clear fallback; does not cause 500 |
| Has `external_id` in UserInfo | Use `userInfo(info -> info.claim(...))` | Controller reads the expected value |
| `email_verified=false` | ID Token or UserInfo sets false | Business logic does not treat the email as verified |
| `app_roles` has wrong type | Claim is a string instead of an array | Mapping does not grant unexpected authorities |
| Two issuers with same `sub` | Two fixtures with different `iss` | Account linking distinguishes the two identities |

Mocking an ID Token with `idToken(...)` **does not run JWT signature, issuer, audience, nonce, or token endpoint verification**. Those checks belong in tests of the real OAuth2/OIDC authentication flow or an IdP integration environment.

## 7. Testing Claim → Authority Logic Separately

This is a boundary where false "green" tests are easily written. Suppose production has a mapper that reads `app_roles` and grants `ROLE_REPORT_VIEWER`. The following test:

```java
mvc.perform(get("/api/profile/admin")
        .with(oidcLogin().authorities(
            new SimpleGrantedAuthority("ROLE_ADMIN"))))
    .andExpect(status().isOk());
```

only proves that the endpoint allows an `Authentication` that **already has** `ROLE_ADMIN`. It **does not prove** that the production mapper converted the claim into an authority, because `oidcLogin()` sets a mock `SecurityContext` and skips calling `OidcUserService`/`GrantedAuthoritiesMapper` from real login.

For the mapper in section 3, test it directly:

```java
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.mapping.GrantedAuthoritiesMapper;
import org.springframework.security.oauth2.core.oidc.OidcIdToken;
import org.springframework.security.oauth2.core.oidc.user.OidcUserAuthority;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
class MappingAssertions {

    // Inject the real mapper bean from the application context.
    @Autowired GrantedAuthoritiesMapper mapper;

    @Test
    void trustedClaimMapsToLocalReportAuthority() {
        OidcIdToken id = OidcIdToken.withTokenValue("test-id-token")
            .claim("sub", "user-104")
            .claim("app_roles", List.of("report-viewer"))
            .build();

        var mapped = mapper.mapAuthorities(
            List.of(new OidcUserAuthority(id, null)));

        assertThat(mapped)
            .extracting(GrantedAuthority::getAuthority)
            .contains("ROLE_REPORT_VIEWER");
    }

    @Test
    void unrecognizedClaimMustNotGrantReportAuthority() {
        OidcIdToken id = OidcIdToken.withTokenValue("test-id-token")
            .claim("sub", "user-105")
            .claim("app_roles", List.of("unknown"))
            .build();

        var mapped = mapper.mapAuthorities(
            List.of(new OidcUserAuthority(id, null)));

        assertThat(mapped)
            .extracting(GrantedAuthority::getAuthority)
            .doesNotContain("ROLE_REPORT_VIEWER");
    }
}
```

The test snippet uses `@SpringBootTest` to obtain the real mapper bean from the application context configured in section 3. To run faster, you can extract the mapping logic into a plain Java class and unit-test it directly without starting the entire Spring container.

For non-OIDC OAuth2, the mapper can receive `OAuth2UserAuthority` and read `getAttributes()`. For OIDC, the mapper can receive `OidcUserAuthority` to read `getIdToken()`/`getUserInfo()`. In some cases scopes are also represented as `SCOPE_*` authorities. Do not assume every authority passed into the mapper is an `OidcUserAuthority`.

Safe practice rules:

1. Only read roles/permissions from issuers, clients, tokens, and claims that the application trusts; define an allowlist of values.
2. Do not treat `scope=openid` or `email_verified=true` as admin privileges.
3. Preserve necessary authorities; avoid accidentally dropping scopes when replacing the authority list.
4. When claims are missing, have the wrong data type, or the permission store errors out, apply a fail-closed policy that grants no extra authorities.
5. Test the mapping output **and** test HTTP authorization when `Authentication` carries the resulting authorities.

## 8. When to Customize OAuth2UserService or OidcUserService

`GrantedAuthoritiesMapper` receives the generated authorities and can inspect data in `OAuth2UserAuthority`/`OidcUserAuthority`. However, when you must call a company authorization API with an access token or normalize a multi-IdP model, consider a custom `OAuth2UserService`:

```java
OAuth2UserService<OAuth2UserRequest, OAuth2User> customUserService =
    request -> {
        OAuth2User delegate =
            new DefaultOAuth2UserService().loadUser(request);

        Map<String, Object> attrs =
            new HashMap<>(delegate.getAttributes());

        // Assume the IdP contract includes a trusted external_id.
        // Validate type/format, then normalize into an internal attribute.
        Object raw = attrs.get("external_id");
        if (raw instanceof String value && !value.isBlank()) {
            attrs.put("linked_external_id", value);
        }

        return new DefaultOAuth2User(
            delegate.getAuthorities(), attrs, "sub");
    };
```

Register with:

```java
http.oauth2Login(oauth2 -> oauth2
    .userInfoEndpoint(userInfo -> userInfo
        .userService(customUserService)));
```

This example only illustrates the structure. For production readiness, ensure the key claim chosen (here `sub`) always exists, verify whether the attribute source is trusted, handle UserInfo errors, and never silently reassign to another user. For IdPs using a different key, select the key based on `ClientRegistration` rather than hardcoding `"sub"`.

In OIDC, do not replace `OidcUser` with `DefaultOAuth2User`, as doing so loses the ID Token/UserInfo API that controllers may need. Delegate to `OidcUserService` and rebuild a `DefaultOidcUser` with `OidcIdToken`, `OidcUserInfo`, and the desired principal name. Tests with `oidcLogin().oidcUser(...)` verify **downstream behavior of the customized principal**; to test the service itself, test the service with valid requests/responses or a mock IdP exposing token and UserInfo endpoints.

## 9. Reactive/WebFlux Equivalent with WebTestClient

In an application using `SecurityWebFilterChain`, do not copy `HttpSecurity`, `MockMvc`, or `SecurityMockMvcRequestPostProcessors` verbatim into WebFlux. `spring-security-test` provides appropriate mutators for `WebTestClient`:

```java
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockOAuth2Login;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockOidcLogin;

// client is already configured with springSecurity().
client.mutateWith(mockOAuth2Login()
        .attributes(attrs ->
            attrs.put("external_id", "person-104")))
    .get().uri("/api/profile/external-id")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("person-104");

client.mutateWith(mockOAuth2Login()
        .authorities(new SimpleGrantedAuthority("SCOPE_profile")))
    .get().uri("/api/profile/admin")
    .exchange()
    .expectStatus().isForbidden();

client.mutateWith(mockOidcLogin()
        .idToken(id -> id.claim("sub", "oidc-person-204")))
    .get().uri("/api/profile/oidc-sub")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class).isEqualTo("oidc-person-204");
```

These are **test-call patterns** that require corresponding WebFlux controllers/routes and a `WebTestClient` wired with Spring Security (e.g., `WebTestClient.bindToApplicationContext(context).apply(springSecurity()).configureClient().build()`). The snippet is not meant to run inside the Servlet `MockMvc` application from earlier sections.

| Servlet | Reactive |
| --- | --- |
| `SecurityFilterChain` + `HttpSecurity` | `SecurityWebFilterChain` + `ServerHttpSecurity` |
| `MockMvc` | `WebTestClient` |
| `oauth2Login()`, `oidcLogin()` request post-processors | `mockOAuth2Login()`, `mockOidcLogin()` mutators |
| `.with(oauth2Login().attributes(...))` | `.mutateWith(mockOAuth2Login().attributes(...))` |
| `.andExpect(status().isForbidden())` | `.expectStatus().isForbidden()` |

Both stacks can verify authorization decisions for requests with mocked authentication, but neither goes through the OIDC authorization code flow on its own.

## 10. Recommended Test Case Suite

| Case | Test Input | Expected Outcome |
| --- | --- | --- |
| OAuth2 with custom attribute | `attributes(external_id=...)` | Controller reads the provider ID properly |
| Custom principal name | `DefaultOAuth2User` with `nameAttributeKey=user_name` | `Authentication.getName()` follows `user_name` |
| Only adding `user_name` | Add attribute while keeping default name key | Principal name does not change unexpectedly |
| OIDC subject | `oidcLogin().idToken(sub=...)` | `OidcUser.getIdToken().getSubject()` is right |
| OIDC with UserInfo | `userInfo(...)` | Claim is read from the expected source |
| OIDC display name differs from subject | `DefaultOidcUser` selects `preferred_username` | `getName()` and `getIdToken().getSubject()` differ, both right |
| Has authority | `ROLE_ADMIN` | Admin endpoint allows access |
| Missing authority | Only `SCOPE_profile` | Admin endpoint returns 403 |
| Valid role claim | Mapper receives `app_roles=["report-viewer"]` | Produces `ROLE_REPORT_VIEWER` |
| Invalid role claim | Empty, wrong type, or unknown value claim | Does not grant `ROLE_REPORT_VIEWER` |
| Missing identifier info | Missing configured key, missing `sub`, or issuer | Rejects or returns a controlled error per policy |
| Same `sub`, different issuer | Two fixtures with different `iss` | Account linking does not confuse accounts |
| Cross-tenant role | Matching role string but mismatched tenant | Does not receive permissions of another tenant |
| Different client registration | `clientRegistration(...)` per target client | Authorized client and client-aware logic stay consistent |

For endpoints protected with method security, add at least one case covering `@PreAuthorize`. For endpoints requiring login, add an anonymous case; the expected status may be a redirect (login entry point) or 401 depending on configuration—do not assume all must be 403.

## 11. Common Mistakes When Writing Tests

**1. Using `@WithMockUser` for a controller expecting `OidcUser`.** The mock principal is a different type, so the controller does not receive valid OIDC data. Use `oidcLogin()` or configure a specific `OidcUser`.

**2. Putting `app_roles` in attributes and expecting `hasRole` to allow access.** Claims do not automatically generate `GrantedAuthority`. Test the mapper separately; then build an `Authentication` with the expected authorities and test HTTP authorization.

**3. Adding `user_name` and assuming `getName()` changes immediately.** You must configure the name attribute on the provider or build `DefaultOAuth2User`/`DefaultOidcUser` with the desired key.

**4. Changing `getName()` to email and using email as the internal identifier.** Emails can change. For OIDC, use `iss` + `sub` after verifying the real token and link it to an internal user ID.

**5. Testing only the granted-permission case.** Without a missing-permission case, you will not catch bugs that mis-map `SCOPE_*` to `ROLE_*` or grant overly broad default permissions.

**6. Using `oauth2Login()` to conclude the callback endpoint verifies token signatures properly.** The test helper skips code exchange, UserInfo calls, and IdP verification. You need an integration test with a mock authorization server or appropriate IdP environment.

**7. Replacing the entire authority collection with a new list.** This can drop valid scopes and other authorities. Define a clear policy—preserve, add, or remove each kind—and test both source and resulting authorities.

**8. Reading claims without type checking.** An IdP may change schemas or omit claims. Do not cast directly to `(List<String>)` on unchecked data; validate types and fail safely.

**9. Mixing OAuth2 Login with Resource Server JWT.** `oauth2Login()`/`oidcLogin()` are for user login; `jwt()` or `mockJwt()` in tests are for Resource Server bearer JWTs. They create different `Authentication` types and flows.

## 12. Practice Exercises

**Exercise 1 — Normalize profile.** Create an endpoint returning `external_id` from `OAuth2User`; write `oauth2Login().attributes(...)` tests for present, missing, and wrong-typed values. Do not log full tokens or personal data.

**Exercise 2 — Choose identifying name.** Create a `DefaultOAuth2User` with both `sub` and `user_name`, configuring `nameAttributeKey=user_name`. Add a test that only adds the attribute to prove the principal name has not changed.

**Exercise 3 — OIDC subject and display name.** Create a `DefaultOidcUser` from an ID Token containing `sub` and `preferred_username`. Assert `getName()` reflects the display name while `getIdToken().getSubject()` remains the original subject.

**Exercise 4 — Application authorities.** Write a `GrantedAuthoritiesMapper` that grants `ROLE_REPORT_VIEWER` only when the `app_roles` claim is valid. Unit-test present role, missing role, and wrong type; HTTP-test the protected endpoint with and without the authority.

**Exercise 5 — Compare Servlet and Reactive.** Use `MockMvc` with `oauth2Login()` and `WebTestClient` with `mockOAuth2Login()` on two equivalent apps/fixtures. Verify denied access clearly produces 403, rather than only testing a public endpoint returning 200.

Passing criteria: tests demonstrate **attribute/claim values**, **principal name**, **mapped authorities**, and **allow or deny access decisions**. Learners can explain accurately which parts are `SecurityContext` mocks and which parts must be verified via a real IdP/authorization code flow.

## 13. References

- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `oauth2Login()`, `oidcLogin()`, claims, authorities, and custom principals.
- [Spring Security — Advanced OAuth2 Login Configuration (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/login/advanced.html): `GrantedAuthoritiesMapper` and `OAuth2UserService`/`OidcUserService`.
- [Spring Security — Testing OAuth 2.0 with WebTestClient](https://docs.spring.io/spring-security/reference/reactive/test/web/oauth2.html): `mockOAuth2Login()`, `mockOidcLogin()` in Reactive.
- [Spring Security — Advanced OAuth2 Login Configuration (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/login/advanced.html): mapping authorities in WebFlux.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): `iss`, `sub`, `aud` claims, ID Token, and OIDC identity properties.
