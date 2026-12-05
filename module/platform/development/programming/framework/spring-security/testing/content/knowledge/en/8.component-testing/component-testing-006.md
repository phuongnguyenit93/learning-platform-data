# Authentication or Authorities Converters from Input Data

## 1. Why Test Converters?

A Spring Security application can receive authentication data from many sources: HTTP headers, login forms, JWT bearer tokens, or user attributes returned by an OAuth2/OIDC provider. Before the system verifies identity or permissions, that raw input usually needs to be **converted into types Spring Security understands**.

For example:

- An `X-API-Key` header can be converted into an unauthenticated `Authentication` token for `AuthenticationManager` to handle.
- A decoded and verified JWT can be converted into a `JwtAuthenticationToken`.
- A `scope` or `permissions` claim can be converted into a list of `GrantedAuthority`.
- Authorities from an OAuth2/OIDC user can be normalized via `GrantedAuthoritiesMapper`.

Conversion bugs are often hard to spot if you only test controllers: a valid claim can be dropped silently, a permission name can receive the wrong prefix, or untrusted input can be turned into elevated privileges. Component tests let you pinpoint exactly which input produces which `Authentication` and which authorities.

This lesson belongs to the **Component Testing** chapter of the **SPRING_SECURITY_TESTING** module. The overall goal of the module is to verify real authentication, authorization, and HTTP protection using `spring-security-test` on Servlet and Reactive applications, with `MockMvc`, `WebTestClient`, `@WithMockUser`, `SecurityContext`, and simulated JWT/OAuth2/OIDC. This lesson focuses on converters while clarifying the boundaries between conversion, authentication, and authorization.

After this lesson, you will be able to:

- Distinguish `AuthenticationConverter`, `JwtAuthenticationConverter`, `JwtGrantedAuthoritiesConverter`, and `GrantedAuthoritiesMapper`.
- Test converting an HTTP request into an unauthenticated `Authentication`.
- Verify that JWT claims are mapped properly into authorities and principal names.
- Write custom converters, test missing/malformed inputs, and avoid granting privileges from untrusted inputs.
- Write corresponding tests on Servlet and Reactive stacks, and understand the limits of `jwt()`/`@WithMockUser`.

## 2. Three Boundaries to Keep Distinct

From raw input to an access decision, there are typically three stages:

1. **Conversion:** interpret requests, tokens, or claims into `Authentication` and/or `GrantedAuthority` objects.
2. **Authentication:** verify proof such as passwords, API keys, or token signatures/claims. Success produces an authenticated `Authentication`.
3. **Authorization:** use the trusted identity and authorities to decide whether the caller may access a resource.

~~~mermaid
flowchart TD
    A["Input data: HTTP header / JWT / OAuth2 attributes"] --> B["Converter"]
    B --> C["Unauthenticated Authentication or mapped authorities"]
    C --> D["AuthenticationManager / Provider / Resource Server"]
    D --> E{"Valid proof?"}
    E -- "No" --> F["Authentication failure"]
    E -- "Yes" --> G["Authenticated Authentication"]
    G --> H["AuthorizationManager / access rule"]
    H --> I{"Permitted?"}
    I -- "Yes" --> J["Execute endpoint"]
    I -- "No" --> K["Access denied"]
~~~

Not every converter sits in front of `AuthenticationManager` in the same way. `JwtAuthenticationConverter` typically runs **after** the resource server has decoded/verified the JWT to build the principal and authorities. Meanwhile, an `AuthenticationConverter` attached to a filter can create an unauthenticated token from a request and pass it to the manager. Identify the exact converter role before writing tests.

| Component | Input | Output | Verifies Proof? |
| --- | --- | --- | --- |
| `AuthenticationConverter` (Servlet) | `HttpServletRequest` | `Authentication` or `null` | Usually no; extracts/interprets input only |
| `ServerAuthenticationConverter` (Reactive) | `ServerWebExchange` | `Mono<Authentication>` | Usually no; extracts/interprets input only |
| `JwtGrantedAuthoritiesConverter` | `Jwt` already built by resource server/test | `Collection<GrantedAuthority>` | No; maps claims into authorities |
| `JwtAuthenticationConverter` | `Jwt` | `AbstractAuthenticationToken` (usually `JwtAuthenticationToken`) | Does not verify signature; turns claims into principal/authorities |
| `GrantedAuthoritiesMapper` | `Collection<GrantedAuthority>` | Normalized `Collection<GrantedAuthority>` | No; transforms authority collections |

**Core rule:** a converter must never mark client-supplied credentials as trusted on its own. Verification must be performed by `AuthenticationManager`, a provider, or the resource server.

## 3. AuthenticationConverter: Converting a Request into an Unauthenticated Token

In Servlet apps, `org.springframework.security.web.authentication.AuthenticationConverter` has a simple contract:

~~~java
public interface AuthenticationConverter {
    Authentication convert(HttpServletRequest request);
}
~~~

A converter can read the `X-API-Key` header and create an API-key token. If the request carries no data for this mechanism, the converter returns `null` so the filter does not initiate authentication via this path.

Minimal API key token example:

~~~java
import java.util.List;

import org.springframework.security.authentication.AbstractAuthenticationToken;

final class ApiKeyAuthenticationToken extends AbstractAuthenticationToken {

    private final String apiKey;

    ApiKeyAuthenticationToken(String apiKey) {
        super(List.of());
        this.apiKey = apiKey;
    }

    @Override
    public Object getCredentials() {
        return this.apiKey;
    }

    @Override
    public Object getPrincipal() {
        return null;
    }
}
~~~

This token holds the API key in credentials and starts unauthenticated. A dedicated `AuthenticationProvider` must then verify the key against a trusted store and return a successful token with the proper principal and authorities. The converter must never assign `ROLE_ADMIN` merely because a request included a self-asserted role header.

Servlet converter:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.authentication.AuthenticationConverter;

final class ApiKeyAuthenticationConverter implements AuthenticationConverter {

    @Override
    public Authentication convert(HttpServletRequest request) {
        String apiKey = request.getHeader("X-API-Key");
        if (apiKey == null || apiKey.isBlank()) {
            return null;
        }
        return new ApiKeyAuthenticationToken(apiKey);
    }
}
~~~

This is an input-extraction example. Production code must define policies for duplicate headers, whitespace, key length, encoding, and caller origin; never log API keys.

### Testing the Converter Directly

`MockHttpServletRequest` lets you test the converter without starting a server:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.core.Authentication;

import static org.assertj.core.api.Assertions.assertThat;

class ApiKeyAuthenticationConverterTest {

    private final ApiKeyAuthenticationConverter converter =
            new ApiKeyAuthenticationConverter();

    @Test
    void convertsApiKeyHeaderIntoUnauthenticatedToken() {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.addHeader("X-API-Key", "test-key-only");

        Authentication result = converter.convert(request);

        assertThat(result).isInstanceOf(ApiKeyAuthenticationToken.class);
        assertThat(result.isAuthenticated()).isFalse();
        assertThat(result.getCredentials()).isEqualTo("test-key-only");
    }

    @Test
    void returnsNullWhenApiKeyHeaderIsMissing() {
        MockHttpServletRequest request = new MockHttpServletRequest();

        assertThat(converter.convert(request)).isNull();
    }

    @Test
    void returnsNullWhenApiKeyHeaderIsBlank() {
        MockHttpServletRequest request = new MockHttpServletRequest();
        request.addHeader("X-API-Key", "   ");

        assertThat(converter.convert(request)).isNull();
    }
}
~~~

These three cases verify three facts: valid input turns into the right token type; the token remains unauthenticated; and requests without matching data do not produce a token. They do not verify whether the API key itself is valid—that requires a provider test or an HTTP test passing through the filter.

### Wiring the Converter into AuthenticationFilter

In Servlet apps, `AuthenticationFilter` can pair an `AuthenticationConverter` with an `AuthenticationManager`. Illustrative configuration:

~~~java
AuthenticationFilter apiKeyFilter =
        new AuthenticationFilter(authenticationManager, apiKeyConverter);

http.addFilterBefore(apiKeyFilter, UsernamePasswordAuthenticationFilter.class);
~~~

This assumes `authenticationManager` and `apiKeyConverter` are already created and the filter has appropriate success/failure handlers, security context repository, and matchers configured. Applications with multiple authentication filters must clearly define which filter handles which requests. In integration tests, also test requests without an API key to confirm other login mechanisms still work as designed.

## 4. JWT and Converting Claims into Authorities

In an OAuth2 Resource Server, a decoder processes the JWT before a converter maps the principal and authorities. Two common classes:

- `JwtGrantedAuthoritiesConverter`: converts `scope`/`scp` claims into `GrantedAuthority`. By default, scopes become authorities prefixed with `SCOPE_`.
- `JwtAuthenticationConverter`: creates a `JwtAuthenticationToken`, delegates to the authorities converter, and picks a claim as the principal name. By default, the principal name usually comes from the `sub` claim.

Example token constructed in a test:

~~~java
import java.time.Instant;
import org.springframework.security.oauth2.jwt.Jwt;

Jwt jwt = Jwt.withTokenValue("fake-token-for-test")
        .header("alg", "none")
        .subject("lan")
        .claim("scope", "reports.read reports.write")
        .issuedAt(Instant.now())
        .expiresAt(Instant.now().plusSeconds(300))
        .build();
~~~

`Jwt` in tests is a Java object already holding claims; building it via the builder **does not verify a JWT signature**. It is suitable for testing conversion logic. Real token verification requires testing `JwtDecoder`/validators or a resource server configured with real verification.

### Testing the Default JwtGrantedAuthoritiesConverter

~~~java
import java.util.Collection;
import java.util.List;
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
                .subject("lan")
                .claim("scope", "reports.read reports.write")
                .build();

        Collection<GrantedAuthority> result = converter.convert(jwt);

        assertThat(result)
                .extracting(GrantedAuthority::getAuthority)
                .containsExactlyInAnyOrder(
                        "SCOPE_reports.read",
                        "SCOPE_reports.write");
    }

    @Test
    void supportsScpClaimWhenScopeClaimIsAbsent() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("lan")
                .claim("scp", List.of("reports.read", "reports.write"))
                .build();

        Collection<GrantedAuthority> result = converter.convert(jwt);

        assertThat(result)
                .extracting(GrantedAuthority::getAuthority)
                .containsExactlyInAnyOrder(
                        "SCOPE_reports.read",
                        "SCOPE_reports.write");
    }

    @Test
    void returnsNoAuthoritiesWhenScopeClaimsAreAbsent() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("lan")
                .build();

        assertThat(converter.convert(jwt)).isEmpty();
    }
}
~~~

`JwtGrantedAuthoritiesConverter` accepts standard scope claim formats: a space-delimited `scope` string or a `scp` collection. If an application uses another claim name, prefix, or format, configure the converter and write tests matching the actual data contract.

### Custom Claim Mapping

Many systems issue custom claims such as:

~~~json
{
  "sub": "lan",
  "permissions": ["REPORT_READ", "REPORT_EXPORT"]
}
~~~

Never assume `permissions` is automatically understood by Spring Security like `scope`. You can create a custom converter:

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

import org.springframework.core.convert.converter.Converter;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

final class PermissionsClaimConverter
        implements Converter<Jwt, Collection<GrantedAuthority>> {

    @Override
    public Collection<GrantedAuthority> convert(Jwt jwt) {
        Object raw = jwt.getClaims().get("permissions");
        if (!(raw instanceof Collection<?> values)) {
            return List.of();
        }

        List<GrantedAuthority> authorities = new ArrayList<>();
        for (Object value : values) {
            if (value instanceof String permission
                    && !permission.isBlank()) {
                authorities.add(
                        new SimpleGrantedAuthority("PERM_" + permission));
            }
        }
        return authorities;
    }
}
~~~

This converter accepts only a collection of strings and ignores wrong types or blank entries. The `PERM_` prefix is an illustrative application choice; if `AuthorizationManager` requires `REPORT_READ`, the converter must map to that exact name instead of adding an incompatible prefix.

Test:

~~~java
import java.util.Collection;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

import static org.assertj.core.api.Assertions.assertThat;

class PermissionsClaimConverterTest {

    private final PermissionsClaimConverter converter =
            new PermissionsClaimConverter();

    @Test
    void mapsKnownPermissionStringsToAuthorities() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("lan")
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
    void ignoresUnexpectedTypesAndBlankValues() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("lan")
                .claim("permissions",
                        List.of("REPORT_READ", "", 123))
                .build();

        Collection<GrantedAuthority> result = converter.convert(jwt);

        assertThat(result)
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("PERM_REPORT_READ");
    }

    @Test
    void returnsEmptyCollectionWhenClaimIsMissingOrWrongType() {
        Jwt missing = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("lan")
                .build();
        Jwt wrongType = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("lan")
                .claim("permissions", "REPORT_READ")
                .build();

        assertThat(converter.convert(missing)).isEmpty();
        assertThat(converter.convert(wrongType)).isEmpty();
    }
}
~~~

These tests express a clear policy: a mistyped claim must not be coerced into permissions. If malformed data should fail authentication rather than return an empty collection, change the converter to throw an appropriate exception and add a test for that behavior.

### Plugging the Authorities Converter into JwtAuthenticationConverter

To have the JWT converter build a full authentication token and principal:

~~~java
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.core.Authentication;
import org.springframework.security.oauth2.jwt.Jwt;

JwtAuthenticationConverter authenticationConverter =
        new JwtAuthenticationConverter();
authenticationConverter.setJwtGrantedAuthoritiesConverter(
        new PermissionsClaimConverter());
authenticationConverter.setPrincipalClaimName("sub");

Authentication authentication = authenticationConverter.convert(jwt);
~~~

Tests should assert both the principal name and authorities:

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
    void createsJwtAuthenticationWithMappedPermissions() {
        Jwt jwt = Jwt.withTokenValue("test-token")
                .header("alg", "none")
                .subject("lan")
                .claim("permissions", List.of("REPORT_READ"))
                .build();

        JwtAuthenticationConverter converter =
                new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(
                new PermissionsClaimConverter());

        Authentication result = converter.convert(jwt);

        assertThat(result).isNotNull();
        assertThat(result.getName()).isEqualTo("lan");
        assertThat(result.getAuthorities())
                .extracting(GrantedAuthority::getAuthority)
                .containsExactly("PERM_REPORT_READ");
    }
}
~~~

`JwtAuthenticationConverter` only converts an existing `Jwt` into a resource-server authentication token. Never use this test to conclude that a JWT was signed by a trusted issuer or has not expired; those checks happen in the decoder/validator prior to conversion.

## 5. GrantedAuthoritiesMapper for OAuth2/OIDC

When logging in via OAuth2/OIDC, Spring Security can obtain authorities from `OAuth2User` or `OidcUser` objects. `GrantedAuthoritiesMapper` lets you normalize that authority collection—for instance, adding internal roles or filtering out authorities that do not fit application policy.

Contract:

~~~java
public interface GrantedAuthoritiesMapper {
    Collection<? extends GrantedAuthority> mapAuthorities(
            Collection<? extends GrantedAuthority> authorities);
}
~~~

Example mapper keeping only whitelisted internal permissions:

~~~java
import java.util.Collection;
import java.util.Set;
import java.util.stream.Collectors;

import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.authority.mapping.GrantedAuthoritiesMapper;

final class ExternalAuthoritiesMapper implements GrantedAuthoritiesMapper {

    private static final Set<String> ALLOWED = Set.of(
            "REPORT_READ", "REPORT_EXPORT");

    @Override
    public Collection<? extends GrantedAuthority> mapAuthorities(
            Collection<? extends GrantedAuthority> authorities) {
        return authorities.stream()
                .map(GrantedAuthority::getAuthority)
                .filter(ALLOWED::contains)
                .map(name -> new SimpleGrantedAuthority("PERM_" + name))
                .collect(Collectors.toSet());
    }
}
~~~

Here the mapper accepts only two allowed permissions. In practice, never blindly trust every authority sent by an external provider: explicitly specify which claims/attributes are trusted, which permissions map through, and which are dropped.

Test:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.assertj.core.api.Assertions.assertThat;

class ExternalAuthoritiesMapperTest {

    private final ExternalAuthoritiesMapper mapper =
            new ExternalAuthoritiesMapper();

    @Test
    void mapsOnlyAuthoritiesWhitelistedByApplication() {
        var input = List.of(
                new SimpleGrantedAuthority("REPORT_READ"),
                new SimpleGrantedAuthority("REPORT_EXPORT"),
                new SimpleGrantedAuthority("ROLE_ADMIN"),
                new SimpleGrantedAuthority("UNKNOWN"));

        var result = mapper.mapAuthorities(input);

        assertThat(result)
                .extracting(GrantedAuthority::getAuthority)
                .containsExactlyInAnyOrder(
                        "PERM_REPORT_READ",
                        "PERM_REPORT_EXPORT");
    }

    @Test
    void emptyInputProducesNoAuthorities() {
        assertThat(mapper.mapAuthorities(List.of())).isEmpty();
    }
}
~~~

The mapper can be registered in OAuth2 Login/OIDC configuration via the `userAuthoritiesMapper(...)` option on the login configuration. Testing the mapper directly proves the transformation rules; an OAuth2/OIDC integration test is still needed to confirm the right mapper is wired and the right authorities reach `SecurityContext`.

## 6. Testing Conversion in Reactive Applications

In WebFlux, a converter receives a `ServerWebExchange` and returns `Mono<Authentication>` via `ServerAuthenticationConverter`. API key example analogous to Servlet:

~~~java
import org.springframework.security.core.Authentication;
import org.springframework.security.web.server.authentication.ServerAuthenticationConverter;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

final class ReactiveApiKeyAuthenticationConverter
        implements ServerAuthenticationConverter {

    @Override
    public Mono<Authentication> convert(ServerWebExchange exchange) {
        String apiKey = exchange.getRequest()
                .getHeaders()
                .getFirst("X-API-Key");

        if (apiKey == null || apiKey.isBlank()) {
            return Mono.empty();
        }
        return Mono.just(new ApiKeyAuthenticationToken(apiKey));
    }
}
~~~

The Reactive converter reuses the unauthenticated token from Section 3. You can test it with `MockServerWebExchange` and `StepVerifier`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

class ReactiveApiKeyAuthenticationConverterTest {

    private final ReactiveApiKeyAuthenticationConverter converter =
            new ReactiveApiKeyAuthenticationConverter();

    @Test
    void convertsHeaderToUnauthenticatedToken() {
        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/")
                        .header("X-API-Key", "test-key-only")
                        .build());

        StepVerifier.create(converter.convert(exchange))
                .assertNext(authentication -> {
                    assertThat(authentication)
                            .isInstanceOf(ApiKeyAuthenticationToken.class);
                    assertThat(authentication.isAuthenticated()).isFalse();
                    assertThat(authentication.getCredentials())
                            .isEqualTo("test-key-only");
                })
                .verifyComplete();
    }

    @Test
    void emitsEmptyWhenHeaderIsMissing() {
        var exchange = MockServerWebExchange.from(
                MockServerHttpRequest.get("/").build());

        StepVerifier.create(converter.convert(exchange))
                .verifyComplete();
    }
}
~~~

`MockServerWebExchange`, `MockServerHttpRequest`, and `StepVerifier` come from Spring WebFlux/Reactor test dependencies. This test verifies header extraction and token creation. To test real authentication, wire the converter into `AuthenticationWebFilter`/`ReactiveAuthenticationManager` and use `WebTestClient` bound to the application's filter chain.

For Reactive JWTs, converting `Jwt` into authorities can use a synchronous converter wrapped for Reactive use or a Reactive converter suited to your Spring Security version. Keep the same contract: claim mapping must match application policy, and never skip resource-server signature/issuer/audience verification.

## 7. HTTP Testing and the Limits of Mock Helpers

### Servlet with MockMvc

Once a converter is wired into `AuthenticationFilter` or a resource server, `MockMvc` can verify requests running through the entire filter chain. For example, if the API key filter is registered and a valid API key is verified by the provider, a request carrying the header can receive `200`, while a missing or invalid key is rejected per the application's entry point/handler:

~~~java
mockMvc.perform(get("/api/private/report")
                .header("X-API-Key", "test-key-only"))
        .andExpect(status().isOk());

mockMvc.perform(get("/api/private/report")
                .header("X-API-Key", "invalid-test-key"))
        .andExpect(status().isUnauthorized());
~~~

This is an illustrative test body requiring matching `MockMvc`, endpoint, filter, manager, and provider setup. If the converter returns `null` when the header is missing, the request may fall through to another authentication mechanism or be rejected; the result depends on `SecurityFilterChain`.

### Simulated JWT Does Not Test Default Converters

`spring-security-test` offers `jwt()` for MockMvc and a corresponding helper for WebTestClient. These helpers pre-build a `JwtAuthenticationToken`/authenticated context to test authorization rules. If you need to prove a custom `JwtGrantedAuthoritiesConverter` is invoked, you should:

- Test the converter directly as in Section 4; and/or
- Configure the resource server with the custom converter, send a request through the filter chain, and verify the mapped authorities.

Do not conclude a converter works just because a `jwt().authorities(...)` test passes: that test may supply authorities directly without running claim conversion.

### Simulated OAuth2/OIDC

`oauth2Login()` and `oidcLogin()` help construct a principal/authorities for testing post-login application behavior. If the application uses a `GrantedAuthoritiesMapper`, test the mapper directly and include an integration test confirming the mapper is applied. Simulated helpers do not verify redirects, callbacks, ID token signatures, or communication with a real Identity Provider.

## 8. Common Converter Mistakes

**Marking the token as authenticated inside the converter.** Input arriving from a request is still untrusted. A converter only extracts data and creates an unauthenticated token; a provider or manager verifies credentials and returns the authenticated result.

**Granting authorities from self-asserted client headers.** A header like `X-Role: ADMIN` is not proof of authority. Authorities must come from verified data, such as a trusted account record or claims of a JWT already verified by a decoder.

**Confusing JwtAuthenticationConverter with JwtDecoder.** The converter maps an existing `Jwt`; the decoder verifies and creates the `Jwt` from a raw token. Building a `Jwt` with the test builder does not prove signatures, issuer, audience, or expiration were verified.

**Using the wrong claim or prefix.** `scope: "reports.read"` typically becomes `SCOPE_reports.read`. If an access rule checks `hasAuthority("reports.read")`, it will not match. Assert exact final authority values explicitly.

**Assuming every claim is a string.** Claims can be missing, mistyped, or contain invalid items. Converters need a clear policy—skip, return an empty list, or fail—and tests must cover every branch.

**Overlooking duplicate entries.** A claim might list the same permission multiple times. If returning a collection, decide whether to deduplicate and test that contract.

**Dropping or mis-mapping the principal name.** A converter might map authorities properly yet pull `Authentication.getName()` from the wrong claim. This breaks auditing, ownership checks, and business logs. Test both principal and authorities.

**Using mock helpers to claim the converter ran.** `@WithMockUser`, `jwt()`, or `oauth2Login()` can pre-populate identity and permissions. They are suited for authorization tests; to test conversion, call the converter or run the real filter flow.

**Conflating Servlet and Reactive.** `AuthenticationConverter` returns `Authentication`; `ServerAuthenticationConverter` returns `Mono<Authentication>`. Reactive tests must verify both emitted items and publisher completion/error signals.

**Exposing credentials in outputs or logs.** Input tokens should live only where needed for authentication. Never print API keys or bearer tokens, and never include them in assertion messages or diagnostic logs.

## 9. Practice Exercises

1. Write an `AuthenticationConverter` that reads the `X-Client-Token` header, returns `null` if missing, and builds an unauthenticated token if present. Verify that the token holds no authorities before provider verification.
2. Write a provider that checks simulated API keys against a trusted map. Test that a valid key returns a principal and authority while an invalid key is rejected. Combine the converter with the provider to test the full flow.
3. Replace the `scope` claim with a collection claim `permissions`. Use `PermissionsClaimConverter` to build authorities and test missing claims, wrong types, blank strings, and duplicate permissions.
4. Configure `JwtAuthenticationConverter` to use the `preferred_username` claim as the principal. Test that `Authentication.getName()` matches the expected username and authorities match.
5. Add a `GrantedAuthoritiesMapper` for OAuth2/OIDC that retains only whitelisted internal permissions. Verify that an unlisted authority cannot turn into an admin role.
6. Run a `jwt()` test to verify endpoint authorization and compare it with a real resource-server test using a custom converter. Explain why the two tests provide different kinds of evidence.
7. Write a `ServerAuthenticationConverter` test for WebFlux with and without the header, then use `WebTestClient` to verify requests passing through the filter chain.

A strong converter test suite verifies **which inputs are accepted, which Authentication/authorities objects are created, and which data remains untrusted**. Combining component tests with filter/HTTP tests catches both authority-mapping errors and integration mistakes before they corrupt access decisions.
