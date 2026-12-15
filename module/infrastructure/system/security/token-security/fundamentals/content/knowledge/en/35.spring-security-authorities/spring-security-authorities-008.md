# Custom Authorities Converter in Spring Security

## 1. Problem: A Valid Token Does Not Mean Sufficient Permissions

In an API using Spring Security as an **OAuth 2.0 Resource Server**, authentication answers *is this access token accepted?*, while authorization answers *which actions is the token's subject permitted to perform?*. The two questions are related but handled at distinct stages.

After a JWT passes signature and validity checks, Spring Security typically extracts `scope` or `scp` into `GrantedAuthority` instances. However, an identity provider (IdP) may place permissions into `roles`, `app_roles`, `realm_access.roles`, or a custom application claim. In that case, a **custom authorities converter** is the component that transforms verified claims into permission names understood by the application.

Lesson objectives:

- Explain the converter's position in the access-token authentication and authorization chain.
- Distinguish `SCOPE_...`, `ROLE_...`, and internal authority names; configure corresponding `hasAuthority` and `hasRole` expressions.
- Configure converters for single claims and combine multiple claims via `DelegatingJwtGrantedAuthoritiesConverter`.
- Map roles against an allowlist, handle missing/mistyped claims, and avoid unintentionally broadening privileges.
- Identify differences when a resource server uses opaque access tokens and introspection.
- Test mapping rules while protecting the system against expired, stolen, or replayed tokens.

### Where Does the Converter Fit?

```mermaid
flowchart TD
    A["Client sends access token"] --> B["Resource Server receives Bearer token"]
    B --> C{"Validate token"}
    C -->|"JWT: signature, time, issuer, audience"| D["Verified claims"]
    C -->|"Opaque: introspection, active"| D
    C -->|"Invalid token"| E["401 Unauthorized"]
    D --> F["Map claims to GrantedAuthority"]
    F --> G["Authentication in SecurityContext"]
    G --> H{"Authorization rules"}
    H -->|"Sufficient permissions"| I["Execute API"]
    H -->|"Missing permissions"| J["403 Forbidden"]
```

With a JWT Resource Server, `JwtDecoder` performs verification/validation, `JwtAuthenticationConverter` builds `Authentication`, and the nested converter builds the `GrantedAuthority` set. The converter **does not** verify signatures, check token revocation, or decide access to a specific record. Therefore, never decode a JWT payload manually in a controller and treat its values as authorities.

In OAuth 2.0/OIDC, the input to an API is normally an **access token** with a matching audience. An **ID token** proves login to a client, while a **refresh token** is used with the authorization server to request new access tokens; do not feed either of those token types into API authority mapping.

## 2. The Authorities Model and Default Behavior

A `GrantedAuthority` is a permission represented by Spring Security as a string, commonly via `SimpleGrantedAuthority`. Example:

| Verified Data | Authority in Spring Security | How to Check |
| --- | --- | --- |
| Scope `orders.read` | `SCOPE_orders.read` | `hasAuthority("SCOPE_orders.read")` |
| Scope `orders.write` | `SCOPE_orders.write` | `hasAuthority("SCOPE_orders.write")` |
| App role `order_reader` | `ROLE_ORDER_READER` (application convention) | `hasRole("ORDER_READER")` |
| App role `order_admin` | `ROLE_ORDER_ADMIN` (application convention) | `hasAuthority("ROLE_ORDER_ADMIN")` |

Two common pitfalls:

1. `hasAuthority("ROLE_ORDER_ADMIN")` matches the exact string. `hasRole("ORDER_ADMIN")` normally prepends the default `ROLE_` prefix before matching; do not pass `ROLE_ORDER_ADMIN` to `hasRole` when using the default convention.
2. `SCOPE_orders.write` does not imply `ROLE_ORDER_ADMIN`, nor does `ROLE_ORDER_ADMIN` imply `SCOPE_orders.write`. If an operation requires **both**, the authorization expression must express a logical AND.

In default JWT configuration, Spring Security typically reads `scope` (space-separated string) or `scp` (usually a list) and prepends `SCOPE_`. Example:

```json
{
  "sub": "user-42",
  "scope": "orders.read orders.write"
}
```

The resulting authorities are `SCOPE_orders.read` and `SCOPE_orders.write`. If the JWT also contains `app_roles`, Spring Security **does not** automatically interpret business roles inside that claim by default. That is why a custom converter is needed.

> **Design principle:** Clearly define *claim source*, *claim format*, *who is permitted to issue the claim*, *the recognized allowlist of values*, and *the target authority*. A claim named something like `roles` is not automatically trustworthy for granting administrative privileges.

## 3. Simple Case: Changing the Claim or Prefix

If an IdP issues a flat claim like `roles: ["READER", "ADMIN"]` and all values are approved for that exact API, `JwtGrantedAuthoritiesConverter` can be configured directly:

```java
JwtGrantedAuthoritiesConverter roles = new JwtGrantedAuthoritiesConverter();
roles.setAuthoritiesClaimName("roles");
roles.setAuthorityPrefix("ROLE_");

JwtAuthenticationConverter authenticationConverter =
        new JwtAuthenticationConverter();
authenticationConverter.setJwtGrantedAuthoritiesConverter(roles);
```

Then `READER` becomes `ROLE_READER`. However, replacing it this way reads only the `roles` claim; default scopes may no longer be added to `Authentication`. In addition, this code accepts every role string emitted by the IdP. When roles are sensitive, multiple claims must be combined, or role names must map to internal permissions, write a dedicated converter and enforce an **allowlist**.

## 4. Complete Example: Combining Scopes and API Roles

Suppose an `orders-api` service accepts access tokens only from `https://idp.example.org`. The IdP has agreed to issue an `app_roles` claim dedicated to this service:

```json
{
  "iss": "https://idp.example.org",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 1810000000,
  "scope": "orders.read orders.write",
  "app_roles": ["order_reader", "order_admin", "unknown_role"]
}
```

This is an **illustrative payload**; a real access token also contains headers, a signature, and other claims per the IdP contract. In this example:

- `orders.read` → `SCOPE_orders.read`.
- `orders.write` → `SCOPE_orders.write`.
- `order_reader` → `ROLE_ORDER_READER`.
- `order_admin` → `ROLE_ORDER_ADMIN`.
- `unknown_role` is ignored; no arbitrary authority is generated.

### 4.1. Declaring Resource Server and Audience

With Spring Boot, you can use the `spring-boot-starter-security` and `spring-boot-starter-oauth2-resource-server` starters. Illustrative configuration:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://idp.example.org
          audiences:
            - orders-api
```

`issuer-uri` verifies the issuer and retrieves signature-verification configuration. `audiences` requires the JWT to target this API. Spring Security handles signatures and timing checks such as `exp` and `nbf` during JWT validation; audience configuration must be declared explicitly per the token contract. The converter below **runs only on JWTs already accepted by the decoder**.

### 4.2. Writing a Converter with an Allowed Role List

Java 17+, Spring Security 6/7 (Servlet stack) example:

```java
import java.util.Collection;
import java.util.LinkedHashSet;
import java.util.Set;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.convert.converter.Converter;
import org.springframework.http.HttpMethod;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.authentication.DelegatingJwtGrantedAuthoritiesConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {

    @Bean
    Converter<Jwt, Collection<GrantedAuthority>> jwtAuthoritiesConverter() {
        JwtGrantedAuthoritiesConverter scopes = new JwtGrantedAuthoritiesConverter();
        scopes.setAuthoritiesClaimName("scope");
        scopes.setAuthorityPrefix("SCOPE_");

        Converter<Jwt, Collection<GrantedAuthority>> appRoles = jwt -> {
            Set<GrantedAuthority> mapped = new LinkedHashSet<>();
            Object raw = jwt.getClaim("app_roles");

            // Missing claim or wrong type: grant no extra roles.
            if (!(raw instanceof Collection<?> values)) {
                return mapped;
            }

            for (Object value : values) {
                if (!(value instanceof String role)) {
                    continue;
                }
                // Recognize only roles agreed with the IdP for orders-api.
                switch (role) {
                    case "order_reader" ->
                            mapped.add(new SimpleGrantedAuthority("ROLE_ORDER_READER"));
                    case "order_admin" ->
                            mapped.add(new SimpleGrantedAuthority("ROLE_ORDER_ADMIN"));
                    default -> {
                        // Ignore unknown roles; do not construct ROLE_<token value>.
                    }
                }
            }
            return mapped;
        };

        // Combine authorities from multiple claims and deduplicate values.
        return new DelegatingJwtGrantedAuthoritiesConverter(scopes, appRoles);
    }

    @Bean
    JwtAuthenticationConverter jwtAuthenticationConverter(
            Converter<Jwt, Collection<GrantedAuthority>> jwtAuthoritiesConverter) {
        JwtAuthenticationConverter converter = new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(jwtAuthoritiesConverter);
        return converter;
    }

    @Bean
    SecurityFilterChain apiSecurityFilterChain(
            HttpSecurity http, JwtAuthenticationConverter converter) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .requestMatchers("/api/admin/**")
                    .hasRole("ORDER_ADMIN")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(jwt -> jwt.jwtAuthenticationConverter(converter))
            );
        return http.build();
    }
}
```

Here:

- The `scopes` converter reads the `scope` string. Because the claim name `scope` is explicitly specified, if the actual system only issues `scp`, you must adjust the configuration accordingly or design a converter that reads both; do not assume `scp` is still handled automatically.
- The `appRoles` converter validates the collection type and maps only the two allowed values. Wrong types, missing claims, non-string elements, or roles outside the allowlist **never receive extra permissions**.
- `DelegatingJwtGrantedAuthoritiesConverter` invokes each component converter in sequence and merges their results. Adding roles thus preserves existing scopes.
- `JwtAuthenticationConverter` builds the `JwtAuthenticationToken` for the request, including the mapped authorities. `SecurityFilterChain` uses the authorities to decide whether to permit the HTTP endpoint.
- `anyRequest().denyAll()` is an illustrative default-deny choice; real applications must declare the endpoints intended to be served.

Note: the HTTP rule for `POST /api/orders/**` checks the write scope, whereas the `/api/admin/**` rule checks the admin role. If an action requires both simultaneously, enforce both conditions, such as in a service:

```java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
public class OrderApprovalService {

    @PreAuthorize("hasAuthority('SCOPE_orders.write') and hasRole('ORDER_ADMIN')")
    public void approve(String orderId) {
        // Order approval business logic.
    }
}
```

`@EnableMethodSecurity` in the preceding configuration enables `@PreAuthorize` handling. Having the *approve* permission still does not prove the user may operate on **every** order: checking tenant, owner, or order state remains part of business policy.

## 5. When Claims Are Complex: Nested Roles and Name Normalization

Some IdPs place roles in nested structures, for instance:

```json
{
  "resource_access": {
    "orders-api": {
      "roles": ["order_reader", "order_admin"]
    },
    "billing-api": {
      "roles": ["billing_admin"]
    }
  }
}
```

Read roles only for the **exact client/resource** trusted by the API. You can extract the collection from this structure with explicit type checks:

```java
Object raw = jwt.getClaim("resource_access");
if (raw instanceof java.util.Map<?, ?> resources
        && resources.get("orders-api") instanceof java.util.Map<?, ?> app
        && app.get("roles") instanceof Collection<?> values) {
    // Iterate over values and map via an allowlist as in Section 4.
}
```

Do not turn every role in `realm_access.roles` or roles belonging to all clients into `ROLE_ADMIN` for the application. An "admin" in another system does not imply admin privileges in `orders-api`.

Normalization rules should be written as an explicit contract table, e.g., `order_reader -> ROLE_ORDER_READER`. Avoid `"ROLE_" + role.toUpperCase()` concatenation over unbounded input; that can open new privileges if the IdP adds a role the API has not reviewed. Never strip spaces, alter casing, or infer unknown roles without a clear requirement and matching tests.

If you only need to rename the claim or prefix, prefer the built-in `JwtGrantedAuthoritiesConverter`; to combine claims, use `DelegatingJwtGrantedAuthoritiesConverter`; if complex structural validation/normalization is required, add a custom `Converter<Jwt, Collection<GrantedAuthority>>` following the agreed contract.

## 6. Opaque Tokens Use a Different Extension Point

A **JWT** is usually verified locally by the resource server using public keys before converting verified claims. An **opaque access token** is a string the resource server does not interpret directly; the resource server calls the authorization server's **introspection endpoint** to learn whether the token is still `active` and retrieve attributes/scopes.

With opaque tokens, `JwtAuthenticationConverter` **does not run automatically** because the input is not a `Jwt`. To customize authorities, typically wrap `OpaqueTokenIntrospector`: call the delegate to validate the token, obtain the authenticated `OAuth2AuthenticatedPrincipal`, and return a new principal with mapped authorities.

Processing idea:

```java
OAuth2AuthenticatedPrincipal verified = delegate.introspect(token);

Set<GrantedAuthority> authorities =
        new LinkedHashSet<>(verified.getAuthorities());
// Read custom attributes from verified.getAttributes(), filter via allowlist,
// then add the required SimpleGrantedAuthority instances.

return new DefaultOAuth2AuthenticatedPrincipal(
        verified.getName(), verified.getAttributes(), authorities);
```

This snippet belongs **inside a custom `OpaqueTokenIntrospector`** with a pre-configured `delegate`; it is not a standalone class. Never bypass `delegate.introspect(token)` or trust client-sent claims. When introspection determines the token is inactive, the request must fail before authority mapping.

Choosing between JWT and opaque tokens affects revocation strategy: locally verified JWTs typically experience revocation lag until token expiry unless extra checks are implemented; opaque introspection can reflect authorization server revocation close to request time (depending on caching and implementation). Converters **do not solve token revocation** for either token type.

## 7. Testing Mapping Rules

Because a converter is a data transformation function, it can be unit-tested directly without spinning up an HTTP server. JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.oauth2.jwt.Jwt;

class ApiSecurityConfigTest {

    @Test
    void mapsScopeAndOnlyAllowedAppRoles() {
        Jwt jwt = Jwt.withTokenValue("unit-test-token")
                .header("alg", "RS256")
                .claim("sub", "user-42")
                .claim("scope", "orders.read orders.write")
                .claim("app_roles", List.of("order_reader", "unknown_role"))
                .build();

        Set<String> authorities = new ApiSecurityConfig()
                .jwtAuthoritiesConverter()
                .convert(jwt)
                .stream()
                .map(GrantedAuthority::getAuthority)
                .collect(Collectors.toSet());

        assertEquals(Set.of(
                "SCOPE_orders.read",
                "SCOPE_orders.write",
                "ROLE_ORDER_READER"), authorities);
    }
}
```

`Jwt.withTokenValue(...)` in a unit test only constructs a `Jwt` object to test the conversion function; **it does not prove a valid signature**. Signatures, issuer, audience, expiration, and 401/403 flows must be verified at the integration level with `JwtDecoder`/resource server.

Minimum test matrix:

| Input / Condition | Expectation |
| --- | --- |
| Both `scope` and `app_roles` valid | Merges scopes and valid roles without losing scope permissions |
| Missing `app_roles` | Adds no roles; existing scopes remain |
| `app_roles` is a string instead of a list | Adds no roles; application does not throw 500 due to casting |
| Role outside the allowlist | Role is ignored |
| Has `order_admin` yet lacks `orders.write` | Method requiring both conditions denies access |
| JWT with invalid signature, wrong `aud`, expired | Rejected during validation (typically 401), before converter |
| Valid JWT missing target permission | Typically 403 |

When diagnosing authorization failures, inspect in order: did the validator accept the token; which claims and data types did the application actually receive; which authorities did the converter emit; what exact string does `hasRole`/`hasAuthority` expect. Log only necessary authority names in secure environments; never log raw access tokens or refresh tokens.

## 8. Security Boundaries to Uphold

1. **Trusted source:** Map claims only from access tokens that passed signature/issuer/audience verification or valid introspection results. Never trust arbitrary headers like `X-Roles` or unverified JWT content sent by clients.
2. **Least privilege:** Enforce allowlists and per-API naming conventions. Never grant unknown roles automatically; never treat an identity group as system admin without explicit policy.
3. **Scopes and roles have different meanings:** Scopes generally describe permissions granted to a client in an OAuth 2.0 context; roles describe business roles. Sensitive operations may require scope, role, and specific resource checks simultaneously.
4. **Token lifecycle:** Prefer short-lived access tokens, TLS transport, secure token storage, and keeping tokens out of logs and URLs. Stolen tokens can be replayed while still valid; use revocation/introspection strategies or sender-constrained tokens (e.g., DPoP, mTLS) when required by the threat model. Refresh token rotation is managed by the authorization server, outside converter responsibility.
5. **Do not confuse authentication with authorization:** The converter only prepares data for `AuthorizationManager` or method security decisions. Never grant permissions based on `sub`, email domain, or username without an approved policy.

### Key Takeaways

A custom authorities converter is **the adapter between an IdP's claim contract and Spring Security's authorization language**. The right design is: validate tokens first; map scopes/roles explicitly with an allowlist; enforce authorization rules at endpoints and business logic; and test both valid and malformed inputs.

### References

- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html)
- [JwtGrantedAuthoritiesConverter — API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/JwtGrantedAuthoritiesConverter.html)
- [DelegatingJwtGrantedAuthoritiesConverter — API](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/authentication/DelegatingJwtGrantedAuthoritiesConverter.html)
- [Spring Security — Method Security](https://docs.spring.io/spring-security/reference/servlet/authorization/method-security.html)
- [Spring Security — OAuth 2.0 Resource Server Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
