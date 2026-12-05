# JwtAuthenticationConverter or Custom Authority Converters

## 1. From a Verified JWT to an Application Authentication

In an OAuth2 Resource Server application, clients send a JWT access token in the `Authorization: Bearer ...` header. Spring Security decodes and verifies the token first, then converts the JWT claims into an `Authentication` object for `SecurityContext`. This conversion step determines the principal's name and which `GrantedAuthority` permissions the user receives.

For example, a token might contain:

~~~json
{
  "sub": "user-42",
  "preferred_username": "lan",
  "scope": "reports.read reports.export",
  "permissions": ["REPORT_READ", "REPORT_EXPORT"],
  "roles": ["REPORT_ANALYST"]
}
~~~

The application may want the principal name to be `lan`, scopes to become `SCOPE_reports.read`, and permissions to become `PERM_REPORT_READ`. If the converter maps the wrong claim or prefix, legitimate users can be denied access; if the converter accidentally grants overly broad permissions, the system may permit unintended actions.

Spring Security provides `JwtAuthenticationConverter` to turn a `Jwt` into a `JwtAuthenticationToken`, and `JwtGrantedAuthoritiesConverter` to map scopes to authorities. When your system uses custom claim structures, you can implement a custom authority converter and plug it into `JwtAuthenticationConverter`.

This lesson belongs to the **Component Testing** chapter of the **SPRING_SECURITY_TESTING** module. The module verifies real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC mechanisms. This lesson dives into converting JWT claims into principals and authorities while distinguishing converter tests from token signature verification tests.

After this lesson, you will be able to:

- Describe where `JwtAuthenticationConverter` sits in the Resource Server flow.
- Configure the default principal claim and authorities claim.
- Write a `Converter<Jwt, Collection<GrantedAuthority>>` for `permissions` or `roles` claims.
- Combine default scopes with custom business permissions without producing duplicate authorities.
- Test missing, mistyped, blank, and unsupported claim values.
- Wire the converter into a Servlet `SecurityFilterChain` or Reactive `SecurityWebFilterChain`.
- Understand why tests using `jwt()` can bypass the configured converter.

## 2. Where the Converter Sits in the JWT Authentication Flow

`JwtAuthenticationConverter` is not a JWT decoder. It receives a `Jwt` object already constructed by `JwtDecoder` and converts the claims inside that token into an `Authentication`.

~~~mermaid
flowchart TD
    A["HTTP Authorization: Bearer token"] --> B["BearerTokenAuthenticationFilter"]
    B --> C["JwtDecoder"]
    C --> D{"Signature, issuer, audience, expiration valid?"}
    D -- "No" --> E["Authentication failure / 401"]
    D -- "Yes" --> F["Verified Jwt"]
    F --> G["JwtAuthenticationConverter"]
    G --> H["Principal + GrantedAuthority"]
    H --> I["JwtAuthenticationToken"]
    I --> J["SecurityContext"]
    J --> K["AuthorizationManager / method security"]
    K --> L["Allow or deny request"]
~~~

Each step has its own responsibility:

| Component | Responsibility | What to Test |
| --- | --- | --- |
| `JwtDecoder` | Decodes and verifies the token, signature, issuer, expiration, and configured validators | Valid tokens are accepted; tokens with bad signature/issuer/expiration are rejected |
| `JwtAuthenticationConverter` | Converts `Jwt` into `AbstractAuthenticationToken` | Principal name and authorities list |
| `JwtGrantedAuthoritiesConverter` | Converts scope claims into authorities | Claim name, delimiter, and prefix |
| Custom converter | Converts custom claims such as `permissions`, `roles`, `groups` | Missing/mistyped inputs and policy-aligned mapping |
| `AuthorizationManager` | Uses produced authorities to decide access | Endpoints are permitted or denied |

**A test building `Jwt` with the builder tests only the conversion step.** It does not test signatures or issuers because the test already supplies a constructed JWT object. To verify real tokens, test the decoder/validators or send a bearer token through a Resource Server with a suitable decoder.

## 3. Default JwtAuthenticationConverter

`JwtAuthenticationConverter` normally uses two defaults:

- The default principal claim is `sub`.
- Authorities come from `scope` or `scp` via `JwtGrantedAuthoritiesConverter`; the default prefix is `SCOPE_`.

Example:

~~~java
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

JwtGrantedAuthoritiesConverter authoritiesConverter =
        new JwtGrantedAuthoritiesConverter();

JwtAuthenticationConverter authenticationConverter =
        new JwtAuthenticationConverter();
authenticationConverter.setJwtGrantedAuthoritiesConverter(
        authoritiesConverter);
~~~

With token:

~~~json
{
  "sub": "user-42",
  "scope": "reports.read reports.export"
}
~~~

Default authorities correspond to:

| Claim | GrantedAuthority |
| --- | --- |
| `reports.read` | `SCOPE_reports.read` |
| `reports.export` | `SCOPE_reports.export` |

Thus, access rules can use:

~~~java
http.authorizeHttpRequests(authorize -> authorize
        .requestMatchers("/api/reports/**")
            .hasAuthority("SCOPE_reports.read")
        .requestMatchers("/api/exports/**")
            .hasAuthority("SCOPE_reports.export")
        .anyRequest().authenticated());
~~~

Authority names must match exactly. `hasAuthority("reports.read")` is not equivalent to `hasAuthority("SCOPE_reports.read")`. `hasRole("ADMIN")` checks `ROLE_ADMIN` by default and does not automatically match `SCOPE_ADMIN`.

### Changing the Principal Name Claim

If the Identity Provider issues `preferred_username`, the application can use that claim as the principal name:

~~~java
JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
converter.setPrincipalClaimName("preferred_username");
~~~

Then `Authentication.getName()` reads `preferred_username` instead of `sub`. Ensure this claim is present in tokens and has stable semantics in your application. If the system relies on `sub` as a unique identifier for auditing or ownership checks, do not change the principal name merely because usernames are easier to read.

## 4. Testing the Default JwtGrantedAuthoritiesConverter

Test directly with `Jwt.withTokenValue(...)` to verify scopes map to authorities with the right prefix:

~~~java
import java.util.Collection;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

import static org.assertj.core.api.Assertions.assertThat;

class JwtGrantedAuthoritiesConverterTest {

    private final JwtGrantedAuthoritiesConverter converter =
            new JwtGrantedAuthoritiesConverter();

    @Test
    void mapsSpaceDelimitedScopeClaimToScopeAuthorities() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .claim("scope", "reports.read reports.export")
                .build();

        Collection<GrantedAuthority> result = converter.convert(jwt);

        assertThat(result)
                .extracting(GrantedAuthority::getAuthority)
                .containsExactlyInAnyOrder(
                        "SCOPE_reports.read",
                        "SCOPE_reports.export");
    }

    @Test
    void supportsScpClaimWhenScopeClaimIsAbsent() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .claim("scp", java.util.List.of(
                        "reports.read", "reports.export"))
                .build();

        Collection<GrantedAuthority> result = converter.convert(jwt);

        assertThat(result)
                .extracting(GrantedAuthority::getAuthority)
                .containsExactlyInAnyOrder(
                        "SCOPE_reports.read",
                        "SCOPE_reports.export");
    }

    @Test
    void returnsNoAuthoritiesWhenScopeClaimsAreMissing() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .build();

        assertThat(converter.convert(jwt)).isEmpty();
    }
}
~~~

These tests verify the behavior of the default converter. If your project changes the claim name or prefix, construct the converter with that configuration and adjust assertions. Do not treat this as a full JWT pipeline check, because the test token does not represent a signed token.

## 5. Custom Converter for the permissions Claim

Many Identity Providers issue business permissions in a dedicated claim rather than `scope`. For example:

~~~json
{
  "sub": "user-42",
  "preferred_username": "lan",
  "permissions": [
    "REPORT_READ",
    "REPORT_EXPORT"
  ]
}
~~~

We can implement `Converter<Jwt, Collection<GrantedAuthority>>`:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.List;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

final class PermissionsClaimAuthoritiesConverter
        implements Converter<Jwt, Collection<GrantedAuthority>> {

    private static final String CLAIM_NAME = "permissions";
    private static final String AUTHORITY_PREFIX = "PERM_";

    @Override
    public Collection<GrantedAuthority> convert(Jwt jwt) {
        Object claim = jwt.getClaims().get(CLAIM_NAME);
        if (!(claim instanceof Collection<?> values)) {
            return List.of();
        }

        LinkedHashSet<GrantedAuthority> authorities = new LinkedHashSet<>();
        for (Object value : values) {
            if (value instanceof String permission
                    && !permission.isBlank()) {
                authorities.add(new SimpleGrantedAuthority(
                        AUTHORITY_PREFIX + permission));
            }
        }
        return new ArrayList<>(authorities);
    }
}
~~~

This converter defines a clear contract:

- Missing or non-collection claims produce no authorities.
- Only non-blank string elements are accepted.
- Objects or numbers are never coerced into permission names.
- Adds the `PERM_` prefix to separate business permissions from scopes.
- Deduplicates authorities while preserving input order.

Examples:

| `permissions` Value | Result |
| --- | --- |
| `["REPORT_READ", "REPORT_EXPORT"]` | `PERM_REPORT_READ`, `PERM_REPORT_EXPORT` |
| `["REPORT_READ", "", 123]` | Only `PERM_REPORT_READ` |
| Claim missing | Empty collection |
| `"REPORT_READ"` (single string instead of collection) | Empty collection |

If the Identity Provider schema dictates that a mistyped claim must fail authentication, throw an exception instead of returning an empty collection. Pick an explicit policy and test it. Never coerce malformed data into high-privilege permissions.

### Testing the Custom Converter

~~~java
import java.util.Collection;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

import static org.assertj.core.api.Assertions.assertThat;

class PermissionsClaimAuthoritiesConverterTest {

    private final PermissionsClaimAuthoritiesConverter converter =
            new PermissionsClaimAuthoritiesConverter();

    @Test
    void mapsPermissionNamesToApplicationAuthorities() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .claim("permissions",
                        List.of("REPORT_READ", "REPORT_EXPORT"))
                .build();

        Collection<GrantedAuthority> result = converter.convert(jwt);

        assertThat(result)
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly(
                        "PERM_REPORT_READ",
                        "PERM_REPORT_EXPORT");
    }

    @Test
    void ignoresBlankAndUnexpectedElements() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .claim("permissions",
                        List.of("REPORT_READ", "", 123, "  "))
                .build();

        assertThat(converter.convert(jwt))
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("PERM_REPORT_READ");
    }

    @Test
    void removesDuplicatePermissions() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .claim("permissions",
                        List.of("REPORT_READ", "REPORT_READ"))
                .build();

        assertThat(converter.convert(jwt))
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("PERM_REPORT_READ");
    }

    @Test
    void returnsEmptyWhenClaimIsMissingOrHasWrongType() {
        Jwt missing = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .build();
        Jwt wrongType = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .claim("permissions", "REPORT_READ")
                .build();

        assertThat(converter.convert(missing)).isEmpty();
        assertThat(converter.convert(wrongType)).isEmpty();
    }
}
~~~

These assertions verify the exact produced authorities without depending on raw token strings or signatures. In production, the `permissions` claim must come from a token verified by a trusted decoder; the converter does not verify the claim issuer itself.

## 6. Combining Default Scopes with Custom Permissions

An application may need both OAuth2 scopes and business permissions. We can combine two converters and deduplicate authorities:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.LinkedHashSet;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;

final class CombinedJwtAuthoritiesConverter
        implements Converter<Jwt, Collection<GrantedAuthority>> {

    private final Converter<Jwt, Collection<GrantedAuthority>> scopes =
            new JwtGrantedAuthoritiesConverter();
    private final Converter<Jwt, Collection<GrantedAuthority>> permissions =
            new PermissionsClaimAuthoritiesConverter();

    @Override
    public Collection<GrantedAuthority> convert(Jwt jwt) {
        LinkedHashSet<GrantedAuthority> result = new LinkedHashSet<>();
        Collection<GrantedAuthority> scopeAuthorities = scopes.convert(jwt);
        Collection<GrantedAuthority> permissionAuthorities =
                permissions.convert(jwt);

        if (scopeAuthorities != null) {
            result.addAll(scopeAuthorities);
        }
        if (permissionAuthorities != null) {
            result.addAll(permissionAuthorities);
        }
        return new ArrayList<>(result);
    }
}
~~~

Test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jwt.Jwt;

import static org.assertj.core.api.Assertions.assertThat;

class CombinedJwtAuthoritiesConverterTest {

    @Test
    void combinesScopeAndBusinessPermissions() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .claim("scope", "reports.read")
                .claim("permissions", java.util.List.of("REPORT_EXPORT"))
                .build();

        var result = new CombinedJwtAuthoritiesConverter().convert(jwt);

        assertThat(result)
                .extracting(authority -> authority.getAuthority())
                .containsExactlyInAnyOrder(
                        "SCOPE_reports.read",
                        "PERM_REPORT_EXPORT");
    }
}
~~~

Separating `SCOPE_` and `PERM_` prefixes helps access rules express clearly what kind of permission is required. For example, an endpoint can require both an API scope and a business permission via a combined manager or method security expression. Never treat a general scope as an administrative business permission unless the token contract explicitly defines it that way.

## 7. Plugging the Converter into JwtAuthenticationConverter

Once the authorities converter is ready, configure `JwtAuthenticationConverter` to build the complete token:

~~~java
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;

JwtAuthenticationConverter authenticationConverter =
        new JwtAuthenticationConverter();
authenticationConverter.setPrincipalClaimName("preferred_username");
authenticationConverter.setJwtGrantedAuthoritiesConverter(
        new CombinedJwtAuthoritiesConverter());
~~~

Test both principal and authorities:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;

import static org.assertj.core.api.Assertions.assertThat;

class JwtAuthenticationConverterComponentTest {

    @Test
    void createsAuthenticationWithExpectedPrincipalAndAuthorities() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("user-42")
                .claim("preferred_username", "lan")
                .claim("scope", "reports.read")
                .claim("permissions", List.of("REPORT_EXPORT"))
                .build();

        JwtAuthenticationConverter converter =
                new JwtAuthenticationConverter();
        converter.setPrincipalClaimName("preferred_username");
        converter.setJwtGrantedAuthoritiesConverter(
                new CombinedJwtAuthoritiesConverter());

        Authentication result = converter.convert(jwt);

        assertThat(result).isNotNull();
        assertThat(result.getName()).isEqualTo("lan");
        assertThat(result.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactlyInAnyOrder(
                        "SCOPE_reports.read",
                        "PERM_REPORT_EXPORT");
    }
}
~~~

This is the core component test of the lesson: it verifies an input `Jwt` maps to the expected principal and authorities. It does not check whether the Resource Server actually uses this converter instance; add configuration/HTTP tests for that.

## 8. Configuring the Converter in a Servlet Resource Server

In `SecurityFilterChain`, supply the converter to the JWT DSL:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class JwtResourceServerConfiguration {

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter() {
        JwtAuthenticationConverter converter =
                new JwtAuthenticationConverter();
        converter.setPrincipalClaimName("preferred_username");
        converter.setJwtGrantedAuthoritiesConverter(
                new CombinedJwtAuthoritiesConverter());
        return converter;
    }

    @Bean
    SecurityFilterChain resourceServerChain(
            HttpSecurity http,
            JwtAuthenticationConverter jwtAuthenticationConverter)
            throws Exception {
        http.authorizeHttpRequests(authorize -> authorize
                .requestMatchers("/api/reports/**")
                    .hasAuthority("SCOPE_reports.read")
                .requestMatchers("/api/export/**")
                    .hasAuthority("PERM_REPORT_EXPORT")
                .anyRequest().authenticated());

        http.oauth2ResourceServer(resourceServer -> resourceServer
                .jwt(jwt -> jwt
                        .jwtAuthenticationConverter(
                                jwtAuthenticationConverter)));

        return http.build();
    }
}
~~~

The application still needs a `JwtDecoder` configured with an issuer URI, JWK Set URI, or suitable key. The converter runs only after the decoder builds the `Jwt`. In integration tests, verify that a token with scope `reports.read` accesses the read endpoint and a token missing that scope is denied.

### jwt() Tests Do Not Automatically Test Custom Converters

`spring-security-test` provides the `jwt()` request post-processor to construct a simulated `JwtAuthenticationToken`. This is a great tool for testing authorization:

~~~java
mockMvc.perform(get("/api/reports/42")
        .with(jwt().authorities(
                new SimpleGrantedAuthority("SCOPE_reports.read"))))
    .andExpect(status().isOk());
~~~

However, when a test supplies authorities directly via `jwt().authorities(...)`, those authorities are pre-built. The test does not prove `CombinedJwtAuthoritiesConverter` read claims and produced them. Depending on how the post-processor is used, `jwt()` can create a simulated authentication directly instead of running the Resource Server's full decoding and converter pipeline.

Use `jwt()` to test authorization rules, and test the converter directly as in Sections 4–7. To verify that the converter is invoked inside the filter chain, send a bearer token through the Resource Server with a suitable test decoder, or use a test `JwtDecoder` returning a `Jwt` with the needed claims. When mocking the decoder, the test verifies filter/converter integration, not real JWT signatures.

## 9. Testing Configuration over HTTP with a Test Decoder

An integration test can exercise the real `BearerTokenAuthenticationFilter` and `JwtAuthenticationConverter` while providing a test decoder returning a known JWT. The idea:

1. Configure a test `JwtDecoder` to accept a test token and return a `Jwt` containing `sub`, `preferred_username`, `scope`, and `permissions`.
2. Send a request with header `Authorization: Bearer test-token`.
3. Let the Resource Server run the filter chain and invoke the configured converter.
4. Verify the endpoint is permitted or denied based on the generated authorities.

Example test setup with Mockito (requires a test decoder bean in the context):

~~~java
@MockBean
JwtDecoder jwtDecoder;

@BeforeEach
void stubDecoder() {
    Jwt jwt = Jwt.withTokenValue("test-token")
            .header("alg", "none")
            .subject("user-42")
            .claim("preferred_username", "lan")
            .claim("scope", "reports.read")
            .claim("permissions", List.of("REPORT_EXPORT"))
            .build();
    given(jwtDecoder.decode("test-token")).willReturn(jwt);
}

@Test
void bearerRequestUsesConfiguredJwtAuthenticationConverter()
        throws Exception {
    mockMvc.perform(get("/api/export/report")
                    .header("Authorization", "Bearer test-token"))
            .andExpect(status().isOk());
}
~~~

This snippet is an illustrative sample requiring imports for Mockito BDD (`given`), `JwtDecoder`, `List`, and mock-bean configuration matching your Spring Boot version. In newer Spring Boot versions, the mock bean annotation may be replaced by the corresponding test-bean API. The crucial point is that the request passes through the bearer filter with the stubbed decoder, causing the resource server's converter to run. Because the decoder is mocked, this test does not prove real token signatures are valid.

## 10. Reactive Resource Server

In WebFlux, the synchronous `JwtAuthenticationConverter` can be wrapped as a Reactive converter using `ReactiveJwtAuthenticationConverterAdapter`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.ReactiveJwtAuthenticationConverterAdapter;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveJwtResourceServerConfiguration {

    @Bean
    SecurityWebFilterChain reactiveResourceServerChain(
            ServerHttpSecurity http) {
        JwtAuthenticationConverter delegate =
                new JwtAuthenticationConverter();
        delegate.setPrincipalClaimName("preferred_username");
        delegate.setJwtGrantedAuthoritiesConverter(
                new CombinedJwtAuthoritiesConverter());

        var reactiveConverter =
                new ReactiveJwtAuthenticationConverterAdapter(delegate);

        return http.authorizeExchange(exchanges -> exchanges
                        .pathMatchers("/api/reports/**")
                            .hasAuthority("SCOPE_reports.read")
                        .pathMatchers("/api/export/**")
                            .hasAuthority("PERM_REPORT_EXPORT")
                        .anyExchange().authenticated())
                .oauth2ResourceServer(resourceServer -> resourceServer
                        .jwt(jwt -> jwt
                                .jwtAuthenticationConverter(
                                        reactiveConverter)))
                .build();
    }
}
~~~

The adapter brings the synchronous converter's result into the Reactive pipeline. The application still needs an appropriate Reactive decoder/issuer per configuration. Never use Servlet `SecurityFilterChain` or `MockMvc` as a substitute for testing `SecurityWebFilterChain`.

With `WebTestClient`, you can use simulated JWTs to test Reactive authorization. As with Servlet, when authorities are provided directly, that test does not prove the custom converter mapped claims. To test mapping, call the converter directly or send a bearer token through the Reactive Resource Server with an appropriate test decoder.

## 11. Common Pitfalls

**Confusing the converter with the decoder.** `JwtAuthenticationConverter` does not verify signatures or issuers. It only converts an existing `Jwt` into an `Authentication`.

**Using the wrong claim schema.** An Identity Provider may issue `scope` as a string, `scp` as a list, or custom permission claims. Confirm the actual data shape and test missing/mistyped cases.

**Forgetting the authority prefix.** `JwtGrantedAuthoritiesConverter` adds `SCOPE_` by default. A rule requiring `reports.read` will not match `SCOPE_reports.read`.

**Changing the principal claim without testing missing data.** If configured for `preferred_username` and a token omits that claim, the principal name may fail audit or business expectations. Check the token contract and define an explicit fallback decision.

**Merging roles and scopes into one namespace.** API scopes and business roles/permissions carry distinct meanings. Using distinct prefixes prevents a scope from accidentally satisfying a role rule.

**Accepting any claim string as a permission.** Custom converters must check types, blanks, duplicates, and supported permissions. Signed tokens still require policy-driven mapping.

**Using jwt().authorities(...) to conclude a custom converter works.** Authorities are pre-built in the test post-processor. Test the converter directly or go through the bearer filter with a test decoder.

**Testing only the converter without authorization.** Correct mapping does not guarantee endpoints check the right authority. Add tests for both allowed and denied endpoints.

**Testing only authorization without mapping.** `@WithMockUser` or `jwt()` can skip claim mapping. Keep component tests for the converter.

**Mixing up Servlet and Reactive.** WebFlux requires Reactive adapters/converters and `SecurityWebFilterChain`; `MockMvc` is for Servlet only.

## 12. Practice Exercises

1. Build a test JWT with `sub`, `preferred_username`, and `scope`. Configure `JwtAuthenticationConverter` to use `preferred_username` and assert `Authentication.getName()`.
2. Write a converter for a collection `permissions` claim. Test valid permissions, missing claim, mistyped claim, blank entries, and duplicates.
3. Combine `JwtGrantedAuthoritiesConverter` with the permissions converter. Verify the result includes both `SCOPE_...` and `PERM_...` with no duplicates.
4. Configure a Servlet Resource Server using the custom converter. Write component tests for mapping and HTTP tests for allowed/denied endpoints.
5. Write a `jwt()` test passing authorities directly, then explain why it does not prove claim mapping works.
6. Configure `ReactiveJwtAuthenticationConverterAdapter` for WebFlux and test the same permission policy with `WebTestClient`.
7. Separate decoder tests verifying signature/issuer/expiration from converter tests. State clearly what evidence each test provides.

A complete JWT test suite proves **tokens are verified properly, claims map to the right principal and authorities, and authorization uses those authorities accurately**. Separating these three test layers catches Resource Server configuration errors while keeping component tests fast, clear, and reliable.
